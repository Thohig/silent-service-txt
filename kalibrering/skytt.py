"""Skyttebotarna med orakel: spelar scenarier och letar buggar (2026-11-23).

Lägen:
- ja:     ja-boten (svarar ja på varje förslag efter 20 s), som kontroll.py
- skjut:  ja-boten som också skjuter (`eld`/`salva` växelvis) på varje säker lösning som inte är ett
          handelsfartyg, och upprepar ordern en gång (går förbi torpedrummets frågor); går själv till
          skjutdjup och skjutfart
- lyssna: som skjut, men avstår när torpedrummet frågar om ett långt skott (anfallsförslaget tas av
          ja-boten) och skjuter också på god lösning de första 5 min i skjutläget
- nej:    svarar nej på varje förslag efter 20 s (kaptenen som säger nej till länsningen: handprovet 2026-12-20
          hittade "farligt mycket vatten" var 2–4:e s med passiva boten, oraklets larm upprepar)

Varje spel följs av oraklet (`orakel.py`, larm mot sanningen). Rapportflödet skrivs som JSON-rader till
logs/skytt/<läge>/<scenario>-<frö>.jsonl (typ, roll, slag, data, text, egen ubåts sanna läge; botens
order som typ "KAPTEN"; sist utfallet, skotten och larmen), så att loggarna kan sökas som data.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/skytt.py [läge] [scenarier|alla] [frön] [minuter]
Standard: skjut, alla, frön 0-7, 180 min. Frön som 0-7 eller 1,4,9. NPROC=n processer.
Sammanfattningen: larmen per typ (med det första exemplets sammanhang), skotten, utfallen.

Provköraren för haven (VK1, 2026-12-23; med `ut=` eller `mot=` läggs spelen också in i mätdatabasen, `databas.py`, aldrig i Actions):
    PYTHONHASHSEED=0 uv run python kalibrering/skytt.py haven [läge=snabbt|fullt] [hav=nord3,norska,clyde,karibien,bjorno,giuk]
        [skede=fred,kris,krig,hem] [bot=ja,nej,passiv,slump,stavfel,borta,sänder] [frön=1-4] [timmar=3] [ut=fil.json] [mot=<commit>]
    … haven uppdrag=duell,svansen,… [skede=krig] [bot=ja] [frön=1-24] [timmar=4]
    … haven övergång=alla [uppdrag=…] [steg=order,råd,framme,svar] …     # hytten, utloggning, vila och sparande mitt i uppdraget (`overgangar.py`)
    … haven ihop fil.json … [ut=alla.json] [ute=utlagd.json,…]    # `ute`: bara nya larm mot den utlagda versionen är röda (`jamforelse.py`)
Världens hav och passen som servern öppnar dem, med epoken i `skede`; larmen är `orakel.HavsOrakel`. Botarna: ja, nej, passiv,
slump (kaptenens egna order ur `slump`, ja på vartannat råd), stavfel (som slump, men varannan rad är felstavad, också ur hytten med
starpom i befälet), sänder (som ja, men går också upp och sänder på egen hand, var 25:e minut: ingen annan bot sände i passen, och en
pejlad sändning där fällde havet) och borta (två båtar i rummet där kaptenerna loggar ut och in,
starpom har befälet, `varldsorakel.py`). läge=snabbt är varje hav och pass med varje bot (skedet växlar), fullt varje hav,
skede och bot med fler frön och uppdragen mot utan uppdrag. `skede=hem` (bara haven, inte passen): krisen löses efter en kvart och
staben kallar hem alla, så att vägen ut spelas; snabbt läge har ett sådant spel per hav med ja-boten. `uppdrag=`: samma sparade läge spelas med uppdraget och utan, och
förlusterna jämförs per frö (larmet `uppdraget_förlorar`). `mot=`: samma prov med dagens verktyg på en äldre commit (i ett eget
arbetsträd, som tas bort efteråt). Äkta fynd som
väntar på sin rättelse står i `KNOWN` och räknas för sig; antalet nya larm per 20 speltimmar står sist, och felkoden är 1 när
det finns några.
"""
import sys as _sys
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[1]
_sys.path.insert(0, str(ROOT))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import json
import math
import os
import random
import re
import sys
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from sim.events import ReportDelivered
from sim.game import Game
from sim.reports import Quality
from sim.scenario import SCENARIOS, build_scenario
from sim.stations.sonar_room import SonarRoom
from sim.weapons import Torpedo
from facitmatt import Facitmatt, report as facit_report
from orakel import HavsOrakel, Orakel

OUT = ROOT / "logs" / "skytt"
JA_EFTER_S = 20
SHOT_GAP_S = 240          # samma mål högst så ofta
IN_POSITION_S = 300       # lyssna: skjut på god lösning så länge efter "vi är i skjutläge"
RESULT_S = 1200           # så länge efter skottet räknas en sänkning som skottets


def _truth_of(g, designation):
    sensor = g.station(SonarRoom).sensor
    for v in g.world.contacts:
        if v.side != "own" and getattr(v, "is_ship", False) and sensor.designation_of(v.id) == designation:
            return v
    return None


def run(args):
    mode, key, seed, minutes = args
    (OUT / mode).mkdir(parents=True, exist_ok=True)
    log = open(OUT / mode / f"{key}-{seed}.jsonl", "w")
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    orakel = Orakel(g)
    seen: list[str] = []
    due: list[int] = []
    state = {"arrived_t": -10**9, "n": 0, "limit_t": -10**9}

    def write(rec):
        print(json.dumps(rec, ensure_ascii=False, default=str), file=log)

    def on(e):
        r = e.report
        o = g.world.own.state
        seen.append(r.type)
        write({"t": g.now, "klocka": g.clock_str(), "typ": r.type, "roll": r.role, "slag": r.kind,
               "data": r.data, "text": r.text,
               "egen": [round(o.x, 4), round(o.y, 4), round(o.depth), round(o.course), round(o.speed, 1)]})
        if r.kind == "suggest":
            due.append(g.now + JA_EFTER_S)
        if r.type == "nav.attack.arrived":
            state["arrived_t"] = g.now

    def captain(cmd, note=""):
        write({"t": g.now, "klocka": g.clock_str(), "typ": "KAPTEN", "text": cmd + note})
        g.command(cmd)

    g.bus.subscribe(ReportDelivered, on)
    shots, last_shot = [], {}
    o = g.world.own.state
    try:
        for _ in range(minutes * 60):
            if g.over:
                break
            g.tick()
            orakel.tick()
            if due and g.now >= due[0]:
                due.pop(0)
                if g.active_suggestion():
                    captain("nej" if mode == "nej" else "ja", f" ({g.active_suggestion()[0]})")
            for s in shots:                                   # skottens utfall
                if "res" not in s and s["_v"] is not None:
                    if s["_v"].sunk:
                        s["res"] = "träff"
                    elif g.now - s["t"] > RESULT_S:
                        sunk = [x for x in g.world.contacts if x.sunk and x.id not in s["_sunk0"]
                                and getattr(x, "is_ship", False)]
                        s["res"] = "sänkt annat" if sunk else "miss"
            if mode in ("ja", "nej") or g.now % 10:
                continue
            in_pos = mode == "lyssna" and g.now - state["arrived_t"] < IN_POSITION_S
            for tr in list(g.knowledge.tracks.values()):
                sol = tr.solution
                if sol is None or not tr.held or tr.sunk or tr.civil or tr.friendly:
                    continue
                if not (sol.quality == Quality.SAKER or (in_pos and sol.quality >= Quality.GOD)):
                    continue
                if g.now - last_shot.get(tr.designation, -10**9) < SHOT_GAP_S:
                    continue
                if o.depth > 95 or o.speed > 12:
                    if g.now - state["limit_t"] > 60:
                        state["limit_t"] = g.now
                        parts = (["djup 60"] if o.depth > 95 else []) + (["fart 8"] if o.speed > 12 else [])
                        captain(", ".join(parts), f" (för skott på {tr.designation})")
                    continue
                last_shot[tr.designation] = g.now
                order = f"salva {tr.designation}" if state["n"] % 2 else f"eld {tr.designation}"
                state["n"] += 1
                v = _truth_of(g, tr.designation)
                before = {id(c) for c in g.world.contacts}
                rec = {"t": g.now, "klocka": g.clock_str(), "mål": tr.designation, "order": order,
                       "klass": tr.classification, "kvalitet": sol.quality.label,
                       "avstånd_lösning": round(sol.range_nm, 2)}
                if v is not None:
                    rec.update(slag=v.kind, sida=v.side,
                               avstånd_sant=round(math.hypot(v.state.x - o.x, v.state.y - o.y), 2))
                for _ in range(2):
                    n0 = len(seen)
                    captain(order, f" ({tr.classification}, {sol.range_nm:.1f} nm, {sol.quality.label})")
                    if mode == "lyssna":
                        for _ in range(8):
                            g.tick()
                            orakel.tick()
                        if "torp.long_shot" in seen[n0:]:
                            rec["res"] = "avstod (långt)"
                            break
                    if any(isinstance(c, Torpedo) and c.side == "own" and id(c) not in before
                           for c in g.world.contacts):
                        break
                fired = [c for c in g.world.contacts
                         if isinstance(c, Torpedo) and c.side == "own" and id(c) not in before]
                if not fired and "res" not in rec:
                    rec["res"] = "ej skjuten"
                rec["_v"] = v if fired else None
                rec["_sunk0"] = {x.id for x in g.world.contacts if x.sunk}
                shots.append(rec)
                break
    except Exception:
        orakel.larm.append(("undantag", g.clock_str(), traceback.format_exc().splitlines()[-1],
                            traceback.format_exc().splitlines()[-12:]))
    for s in shots:
        s.setdefault("res", "pågår")
        s.pop("_v", None)
        s.pop("_sunk0", None)
    out = (g.world.outcome or {}).get("outcome") or "pågår"
    larm = [{"typ": k, "klocka": c, "text": t, "sammanhang": ctx} for k, c, t, ctx in orakel.larm]
    write({"utfall": out, "minuter": g.now // 60, "skott": shots, "larm": larm})
    log.close()
    return {"key": key, "seed": seed, "out": out, "mins": g.now // 60, "shots": shots, "larm": larm}


def summary(mode, rows) -> None:
    by_kind = defaultdict(list)
    for r in rows:
        for a in r["larm"]:
            by_kind[a["typ"]].append((r["key"], r["seed"], a))
    print(f"\n=== {mode}: {len(rows)} spel")
    if not by_kind:
        print("inga larm")
    for kind, items in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        games = sorted({(k, s) for k, s, _ in items})
        print(f"\n## larm {kind}: {len(items)} i {len(games)} spel: "
              + ", ".join(f"{k} {s}" for k, s in games[:12]) + (" …" if len(games) > 12 else ""))
        texts = Counter(a["text"] for _, _, a in items)
        for t, n in texts.most_common(4):
            print(f"   {n}× {t[:200]}")
        k, s, a = items[0]
        print(f"   sammanhang ({k} {s} {a['klocka']}):")
        for line in a["sammanhang"][-6:]:
            print(f"     {line[:190]}")
    shots = [s for r in rows for s in r["shots"]]
    fired = [s for s in shots if s["res"] not in ("ej skjuten", "avstod (långt)")]
    if shots:
        print(f"\n## skott: {len(shots)} försök, {len(fired)} avfyrade, avstod "
              f"{sum(s['res'] == 'avstod (långt)' for s in shots)}: {dict(Counter(s['res'] for s in fired))}")
    outs = defaultdict(Counter)
    for r in rows:
        outs[r["key"]][r["out"]] += 1
    print("\n## utfall")
    for k, c in outs.items():
        print(f"   {k:13} {dict(c)}")


# ---------------------------------------------------------------------- haven (VK1)
SEAS = ("nord3", "norska", "clyde", "karibien")
PASSES = ("bjorno", "giuk")
PHASES = ("fred", "kris", "krig")
HOME, HOME_S = "hem", 15 * 60               # kris, och så långt in överenskommelsen och hemkallelsen
SEA_BOTS = ("ja", "nej", "passiv", "slump", "stavfel", "borta", "sänder")
FORE_S, OFFER_S = 20 * 60, 3 * 3600         # uppdraget mot utan: så länge patrull före, och så länge försöker staben
# uppdragen per hav (`uppdrag.py`, `norska.py`, `isuppdrag.py`): metoden i skådeplatsen som lägger ut det, och skedet det prövas i när
# inget annat sägs: krig, eller det farligaste där staben kan ge det
TASKS = {"svansen": ("norska", "_tail_task", "krig"), "duell": ("norska", "_duel_task", "krig"),
         "inspelning": ("clyde", "_record_task", "krig"), "fyrar": ("clyde", "_lights_task", "krig"),
         "frakt": ("karibien", "_freight_task", "kris"),            # i krig har Moskva vänt fraktfartygen
         "linjen": ("karibien", "_line_task", "krig"), "jagad": ("karibien", "_hunted_task", "krig"), "råken": ("nord3", "_ice_task", "krig")}
# äkta fynd som väntar på sin rättelse (rådens ordning, TMA): larmen räknas för sig, så att nattens körning bara blir röd av nytt.
# (typ, texten, varför). Stryk raden när felet är rättat
# Råd som krockar står par för par, i den ordning de kom, med fallen i `docs/TODO.md` (Provkörarens fynd): ett annat par är nytt
KNOWN = (
    ("råd_", r"off\.suggest\.shake .*radio\.suggest\.task_report", "upp för rapporten några minuter efter jakten (`SIGN_REPORT_S`: lösningen åldras)"),
    ("fiende_vid_inträdet", r"(destroyer|patrol) på 5[.,]", "inom kravet vid inträdet (Clyde: 5 nm, `entry.FIRM`), eller på väg förbi strax efter"),
    ("säker_men_fel", "", "TMA:s kända andel säkra lösningar som är fel (CLAUDE.md, ~0,5 %)"),
    ("råd_", r"plot\.suggest .*off\.suggest\.freight_course", "kursen till fraktfartyget när plottets ben fått sina fem minuter (`freighter.LEG_S`; tio gav mer tid som jagad)"),
    ("råd_", r"radio\.suggest\.leave .*nav\.suggest\.lights", "ned från sändningsplatsen och upp för nästa fyr strax efter (fyrarna frö 22, `docs/TODO.md`)"),
    ("råd_om_slut", r"samma sekund som det blev klart", "rådet om uppdraget i samma sekund som det blev klart (ST7: bevakningens post)"),
    ("samma_råd", r"trim\.heave 'djup 25'", "i grov sjö medan radion behöver masterna (linjen krig frö 5): en längre titt är mätt utan vinst (`docs/TODO.md`)"),
)
_TYPE = re.compile(r"\b(?:first|nav|sonar|plot|off|radio|eng|torp|dc|trim|passage)\.[a-z_.]+")
LOSS_P = 0.01                               # så osannolik ska förlustskillnaden vara av slump för ett larm
FALSE_PER_H = 20
LOST = ("lost", "sunk", "grounded", "crushed")


def sea_game(area: str, seed: int, phase: str) -> Game:
    """Havet eller passet med en båt som just gått in."""
    if area in PASSES:
        from passet import pass_game            # inte i commits före V4
        return pass_game(area, seed, "ut" if seed % 2 else "in", phase)
    from varld import epoch_game
    return epoch_game(area, seed, 2, "kris" if phase == HOME else phase)


def called_home(g: Game):
    """Körs varje sekund: efter `HOME_S` är krisen löst och världen nära sitt slut, som lobbyn säger det till havet."""
    w, told = g.world, []

    def keep():
        if told or w.time < HOME_S:
            return
        told.append(w.time)
        now = w.epoch.base_s + w.time
        w.epoch.led = True
        g.scenario.theatre.world_state(w, {
            "w": now, "lage": "avtal", "steg": [{"lage": "avtal", "w": now, "batar": [], "skott": 0, "sankt": 0}],
            "slut_w": now + 6 * 3600, "nyheter": [], "namn": [], "slut_nara": True})
    return keep


class Whims:
    """Kaptenen som ger egna order: en ur `ORDERS` var 4–20:e minut, och ja på vartannat råd."""
    ORDERS = ("kurs {kurs}", "kurs {kurs}", "babord 60", "styrbord 90", "fart {fart}", "fart {fart}", "djup {djup}", "djup {djup}",
              "smygmotor", "turbin", "periskopdjup", "periskop", "begär uppdrag", "sänd rapport", "rapport", "skenmål", "fart 0",
              "lägg oss på botten", "radar", "ytläge", "vak", "back 3", "reparera", "anfall S-1", "följ S-1", "lyssna")

    def __init__(self, seed):
        self.rng = random.Random(f"slump:{seed}")
        self.next, self.due = 0, []

    def begin(self, g):
        self.next = g.now + 60

    def feed(self, g, e):
        if e.report.kind == "suggest" and e.report.data.get("order") and self.rng.random() < 0.5:
            self.due.append(g.now + JA_EFTER_S)

    def step(self, g):
        if self.due and g.now >= self.due[0]:
            self.due.pop(0)
            if g.active_suggestion():
                g.command("ja")
        if g.now >= self.next:
            r = self.rng
            self.next = g.now + r.randint(240, 1200)
            g.command(r.choice(self.ORDERS).format(kurs=f"{r.randrange(360):03d}", fart=r.choice((3, 5, 8, 12, 18)),
                                                   djup=r.choice((18, 30, 60, 100, 150, 200, 250))))


class Typist(Whims):
    """Kaptenen som stavar fel på varannan rad (en bokstav borta, dubbel, utbytt eller två i fel ordning, ett mellanslag borta eller
    för mycket), svarar ja på frågan "Menade ni …?", och går till hytten och tillbaka: där har starpom befälet. Felstavade order hade
    fällt klockan i hytten (`Station.on_order` på en order som inte finns)."""
    ORDERS = (*Whims.ORDERS, "gå hytten", "gå hytten", "gå maskinrummet", "gå centralen", "gå centralen", "starpom har befälet", "jag har befälet",
              "direktiv normal", "direktiv håll undan", "direktiv tyst", "direktiv patrullera", "direktiv följ S-1", "ring starpom", "djup 60, fart 5",
              "kurs mot S-1", "vad gör vi", "hjälp radion", "avbryt")
    LETTERS = "abcdefghijklmnoprstuvyåäö"

    def __init__(self, seed):
        super().__init__(seed)
        self.rng = random.Random(f"stavfel:{seed}")

    def slip(self, text: str) -> str:
        """Raden med ett skrivfel."""
        r, i = self.rng, self.rng.randrange(len(text))
        kind = r.randrange(6)
        if kind == 0 and len(text) > 1:
            return text[:i] + text[i + 1:]
        if kind == 1:
            return text[:i] + text[i] + text[i:]
        if kind == 2 and i + 1 < len(text):
            return text[:i] + text[i + 1] + text[i] + text[i + 2:]
        if kind == 3:
            return text.replace(" ", "", 1)
        if kind == 4:
            return text[:i] + " " + text[i:]
        return text[:i] + r.choice(self.LETTERS) + text[i + 1:]

    def typed(self, g, text: str) -> None:
        g.command(self.slip(text) if self.rng.random() < 0.5 else text)

    def step(self, g):
        if self.due and g.now >= self.due[0]:
            self.due.pop(0)
            if g.active_suggestion():
                self.typed(g, "ja")
        if g.now >= self.next:
            r = self.rng
            self.next = g.now + r.randint(60, 480)
            self.typed(g, r.choice(self.ORDERS).format(kurs=f"{r.randrange(360):03d}", fart=r.choice((3, 5, 8, 12, 18)),
                                                       djup=r.choice((18, 30, 60, 100, 150, 200, 250))))


class Answer:
    """Ja- och nej-boten: svarar på varje råd efter 20 s; passiv svarar aldrig."""

    def __init__(self, bot):
        self.bot, self.due = bot, []

    def begin(self, g):
        pass

    def feed(self, g, e):
        if self.bot != "passiv" and e.report.kind == "suggest" and e.report.data.get("order"):
            self.due.append(g.now + JA_EFTER_S)

    def step(self, g):
        if self.due and g.now >= self.due[0]:
            self.due.pop(0)
            if g.active_suggestion():
                g.command(self.bot)


class Transmitter(Answer):
    """Ja-boten som också går upp och sänder på egen hand, var `EVERY_S`: hela rapporten, den korta och begäran om uppdrag i tur
    och ordning, också från samma plats, och ja på radiomannens fråga."""
    EVERY_S, ORDERS = 25 * 60, ("sänd rapport", "sänd kort rapport", "begär uppdrag")

    def __init__(self):
        super().__init__("ja")
        self.next, self.n = 0, 0

    def begin(self, g):
        self.next = g.now + 10 * 60

    def step(self, g):
        if g.active_question() is not None:
            g.command("ja")
            return
        super().step(g)
        if g.now < self.next or g.now % 30 or g.knowledge.hunted(g.now):
            return
        if g.boat.state.depth > 17.5:
            if g.now % 300 == 0:
                g.command("fart 4, periskopdjup")
            return
        g.command(self.ORDERS[self.n % len(self.ORDERS)])
        self.n, self.next = self.n + 1, g.now + self.EVERY_S


def sea_bot(bot: str, seed: int):
    if bot == "sänder":
        return Transmitter()
    return Whims(seed) if bot == "slump" else Typist(seed) if bot == "stavfel" else Answer(bot)


def outs_of(r: dict) -> list[str]:
    """Utfallen i spelet: ett, eller med två båtar i rummet (`borta`) vart och ett av dem ("lost, pågår")."""
    return r["out"].split(", ")


def lost(r: dict) -> bool:
    """Förlorades någon av båtarna i spelet?"""
    return any(x in LOST for x in outs_of(r))


def _pair(a: dict) -> list[str]:
    """De två råden i ett larm om råd som krockar."""
    return _TYPE.findall(a["text"])[:2]


def known(a: dict) -> str | None:
    """Varför larmet är ett känt fynd (None: det är nytt)."""
    return next((why for typ, text, why in KNOWN if a["typ"].startswith(typ) and re.search(text, a["text"])), None)


def _larm(items) -> list[dict]:
    return [{"typ": k, "klocka": c, "text": t, "sammanhang": ctx} for k, c, t, ctx in items]


def _play(g: Game, cap, oracle, seconds: int, write=None, keep=None, meter=None) -> None:
    """Spela `seconds` med kaptenen, oraklet och facitmätaren; ett undantag blir ett larm. `keep()` körs varje sekund."""
    def heard(e):
        cap.feed(g, e)
        if write is not None:
            r, o = e.report, g.boat.state
            write({"t": g.now, "klocka": g.clock_str(), "typ": r.type, "roll": r.role, "slag": r.kind, "data": r.data,
                   "text": r.text, "egen": [round(o.x, 4), round(o.y, 4), round(o.depth), round(o.course), round(o.speed, 1)]})
    g.bus.subscribe(ReportDelivered, heard)
    if write is not None:
        plain = g.command

        def command(text, *a, **kw):
            write({"t": g.now, "klocka": g.clock_str(), "typ": "KAPTEN", "text": text})
            return plain(text, *a, **kw)
        g.command = command
    end = g.now + seconds
    try:
        while g.now < end and not g.over:
            g.tick()
            if keep is not None:
                keep()
            if oracle is not None:
                oracle.tick()
            if meter is not None:
                meter.tick()
            cap.step(g)
    except Exception:
        lines = traceback.format_exc().splitlines()
        if oracle is None:
            raise
        oracle.larm.append(("undantag", g.clock_str(), lines[-1], lines[-12:]))


def run_sea(job) -> dict:
    """Ett spel i ett hav eller pass (`job`: hav, skede, bot, frö, timmar)."""
    area, phase, bot, seed, hours = job
    base = {"key": f"{area} {phase} {bot}", "seed": seed, "shots": []}
    if bot == "borta":
        import varldsorakel
        r = varldsorakel.run((2, hours, seed, "ja", True, True, area, phase))
        larm = [{**a, "text": f"{a['båt']}: {a['text']}" if a.get("båt") else a["text"]} for a in r["larm"]]
        return {**base, "out": ", ".join(sorted(set(r["outs"].values()))), "mins": 2 * r["mins"], "larm": larm}
    folder = OUT / "haven"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / f"{area}-{phase}-{bot}-{seed}.jsonl", "w") as f:
        def write(rec):
            print(json.dumps(rec, ensure_ascii=False, default=str), file=f)
        g = sea_game(area, seed, phase)
        oracle, cap = HavsOrakel(g, says_yes=bot == "ja"), sea_bot(bot, seed)
        meter = Facitmatt(g)
        cap.begin(g)
        t0 = g.now
        _play(g, cap, oracle, int(hours * 3600), write, called_home(g) if phase == HOME else None, meter)
        out = (g.world.boat_outcome(g.boat.id) or g.world.outcome or {}).get("outcome") or "pågår"
        larm = _larm(oracle.larm)
        facit = meter.facit()
        write({"utfall": out, "minuter": (g.now - t0) // 60, "larm": larm, "facit": facit, "exempel": meter.exempel})
    return {**base, "out": out, "mins": (g.now - t0) // 60, "larm": larm, "mått": oracle.measure, "facit": facit}


def offer(g: Game, kind: str):
    """Staben ger båten uppdraget `kind` nu, och telegrammet kommer genast. None: det går inte här och nu."""
    from sim.stations.radio import RadioStation
    th, w = g.scenario.theatre, g.world
    make, a = getattr(th, TASKS[kind][1]), th.assignment(g.boat)
    t = make(w, g.boat) if kind in ("svansen", "duell", "jagad") else \
        make(w, g.boat, a, now=True) if kind == "inspelning" else make(w, g.boat, a)
    if t is None:
        return None
    th._give(a, t)
    for m in th.deliver(w, g.boat):
        g.station(RadioStation).relayed(m)
    return t


def run_pair(job) -> dict:
    """Samma läge med uppdraget och utan (`job`: uppdrag, skede, bot, frö, timmar): förlorades båten? Raden säger också när staben
    aldrig kunde ge det (`ej_givet`)."""
    kind, phase, bot, seed, hours = job
    g = sea_game(TASKS[kind][0], seed, phase)

    def alone(g):
        a = g.scenario.theatre.assignment(g.boat)

        def keep():
            a.entry, a.next_at = False, 10**9       # inga andra uppdrag
        return keep
    cap = sea_bot(bot, seed)
    cap.begin(g)
    keep = alone(g)
    keep()
    _play(g, cap, None, FORE_S, keep=keep)
    state, waited = None, 0
    while waited < OFFER_S and not g.over:
        state = json.dumps(g.to_state())
        if offer(g, kind) is not None:
            break
        state = None
        _play(g, cap, None, 300, keep=keep)
        waited += 300
    row = {"key": f"{kind} {phase} {bot}", "seed": seed, "mins": 0, "larm": [], "shots": []}
    if state is None:
        return {**row, "out": "gick inte att ge", "ej_givet": True}
    for name in ("med", "utan"):
        x = Game.from_state(json.loads(state))
        keep = alone(x)
        if name == "med" and offer(x, kind) is None:
            return {**row, "out": "gick inte att ge", "ej_givet": True}
        oracle, cap = HavsOrakel(x, says_yes=bot == "ja"), sea_bot(bot, seed)
        oracle.entered_t = -10**9
        cap.begin(x)
        t0 = x.now
        meter = Facitmatt(x) if name == "med" else None
        _play(x, cap, oracle, int(hours * 3600), keep=keep, meter=meter)
        row[name] = bool(x.boat.sunk)
        row["mins"] += (x.now - t0) // 60
        if name == "med":
            row["larm"], row["mått"] = _larm(oracle.larm), oracle.measure
            row["facit"] = meter.facit()
            row["mins_med"] = (x.now - t0) // 60
    row["out"] = f"med {'sänkt' if row['med'] else 'kvar'}, utan {'sänkt' if row['utan'] else 'kvar'}"
    return row


def pair_verdict(rows: list[dict]) -> tuple[int, int, float]:
    """(förluster med uppdraget, utan, sannolikheten att skillnaden är slump): parvis, ensidigt teckentest på fröna som skiljer."""
    a, b = sum(r["med"] for r in rows), sum(r["utan"] for r in rows)
    worse = sum(r["med"] and not r["utan"] for r in rows)
    n = worse + sum(r["utan"] and not r["med"] for r in rows)
    p = sum(math.comb(n, k) for k in range(worse, n + 1)) / 2 ** n if n else 1.0
    return a, b, p


def pair_larm(rows: list[dict]) -> list[str]:
    by, tried = defaultdict(list), Counter(r["key"] for r in rows if "med" in r or r.get("ej_givet"))
    for r in rows:
        if "med" in r:
            by[r["key"]].append(r)
    out = []
    for key, n in sorted(tried.items()):
        items = by[key]
        if len(items) < n:
            print(f"   {key}: {len(items)} av {n} gick att ge")
        if not items:
            continue
        a, b, p = pair_verdict(items)
        print(f"   {key}: förlorade {a}/{len(items)} med uppdraget, {b}/{len(items)} utan (p {p:.3f})".replace(".", ","))
        if a > b and p < LOSS_P:
            out.append(f"{key}: {a}/{len(items)} mot {b}/{len(items)}")
    return out


def night_seed() -> int:
    """Övergångarnas frö i fullt läge: dagen på året (UTC), så att varje natt prövar ett nytt. Med `frön=` väljer man själv."""
    return time.gmtime().tm_yday


def needs_seeds(a: dict) -> bool:
    """Jämförs fullt läge med en annan commit måste fröna stå där: annars tar övergångarna dagens nummer i varje körning för sig, och
    körs de på var sin sida om midnatt (UTC) är det inte samma spel."""
    return bool(a.get("mot")) and a.get("läge") == "fullt" and not any(a.get(k) for k in ("frön", "bot", "uppdrag", "övergång"))


def sea_plan(a: dict) -> list[tuple]:
    """Spelen: ("spel", hav, skede, bot, frö, timmar), ("par", uppdrag, skede, bot, frö, timmar) eller ("över", …) (`overgangar.plan`)."""
    words = lambda k: [x for x in a[k].split(",") if x]       # noqa: E731
    seeds = seeds_of(a["frön"]) if a["frön"] else None
    hours = float(a["timmar"]) if a["timmar"] else None
    if a.get("övergång"):
        import overgangar
        ways = [] if a["övergång"] == "alla" else words("övergång")
        return overgangar.plan(words("uppdrag"), words("hav"), words("skede"), words("steg"), ways, seeds or [1], a["läge"] == "fullt")
    if a["uppdrag"]:
        return [("par", k, ph, b, s, hours or 4.0) for k in words("uppdrag") for ph in words("skede") or [TASKS[k][2]]
                for b in words("bot") or ["ja"] for s in seeds or range(1, 25)]
    areas, phases, bots = words("hav") or [*SEAS, *PASSES], words("skede"), words("bot") or list(SEA_BOTS)
    if a["läge"] == "fullt":
        plan = [("spel", ar, ph, b, s, hours or 6.0) for ar in areas for ph in phases or (*PHASES, HOME) for b in bots for s in seeds or (1, 2)
                if ph != HOME or ar in SEAS and b != "borta"]
        if a["bot"]:
            return plan
        import overgangar
        way = [x for x in phases if x != HOME]
        walks = overgangar.plan([], areas, way, [], [], seeds or [night_seed()], True) if way or not phases else []     # inte för vägen hem
        return plan + [("par", k, ph, "ja", s, 4.0) for k, (ar, _, ph) in TASKS.items() if ar in areas for s in range(1, 25)] + walks
    plan = []
    for i, ar in enumerate(areas):
        for j, b in enumerate(bots):
            for ph in phases or (PHASES[(i + j) % 3],):
                if ph != HOME or ar in SEAS and b != "borta":
                    plan += [("spel", ar, ph, b, s, hours or 3.0) for s in seeds or (1,)]
        if ar in SEAS and "ja" in bots and not phases:
            plan += [("spel", ar, HOME, "ja", s, hours or 3.0) for s in seeds or (1,)]
    # de dyra haven först, så att processerna slutar ungefär samtidigt
    order = {"clyde": 0, "norska": 1, "karibien": 1}
    return sorted(plan, key=lambda j: (order.get(j[1], 2), j[3] != "borta"))


def _job(j) -> dict | list[dict]:
    try:
        if j[0] == "över":
            import overgangar
            return overgangar.run(j[1:])
        return run_pair(j[1:]) if j[0] == "par" else run_sea(j[1:])
    except Exception:                       # havet gick inte att bygga: ett larm, och de andra spelen går vidare
        lines = traceback.format_exc().splitlines()
        over = {"över": True, "saknas": "undantag"} if j[0] == "över" else {}       # hela uppdraget: ingen övergång är prövad
        return {"key": " ".join(j[1:4]), "seed": j[4], "shots": [], "out": "undantag", "mins": 0, **over,
                "larm": _larm([("undantag", "00:00:00", lines[-1], lines[-12:])])}


def measures(rows: list[dict]) -> None:
    """Måtten bredvid larmen (`HavsOrakel.measure`), skede och bot för sig: samma frön före och efter en ändring av råden går att jämföra."""
    by = defaultdict(list)
    for r in rows:
        if "mått" in r:
            by[" ".join(r["key"].split()[1:]) if "med" not in r else "uppdrag"].append(r)
    if by:
        print("\n## måtten: spel, förlorade, jagad andel av tiden, råd per timme, uppdragsråd, undandragna av jakten, klara uppgifter, vraket medan jagad")
    for key, rs in sorted(by.items()):
        m = {k: sum(r["mått"][k] for r in rs) for k in rs[0]["mått"]}
        hours = sum(r.get("mins_med", r["mins"]) for r in rs) / 60 or 1
        gone = sum(r["med"] if "med" in r else lost(r) for r in rs)
        print(f"   {key:14} {len(rs):4} {gone:4} {m['jagad'] / hours / 36:6.1f} % {m['råd'] / hours:6.1f} {m['uppdragsråd']:6} {m['undandragna']:4} "
              f"{m['klara']:4} {m['vrak_jagad']:4}".replace(".", ","))


def sea_report(rows: list[dict]) -> int:
    """Sammanfattningen; svarar antalet nya larm (de kända fynden, `KNOWN`, står för sig)."""
    old = Counter(why for r in rows for a in r["larm"] if (why := known(a)))
    rows = [{**r, "larm": [a for a in r["larm"] if known(a) is None]} for r in rows]
    summary("haven", rows)
    crossed = Counter(" > ".join(_pair(a)) for r in rows for a in r["larm"] if a["typ"] in ("råd_vänds", "råd_mot_varandra"))
    if crossed:
        print("\n## råden som krockar, par för par")
        for pair, n in crossed.most_common(15):
            print(f"   {n:4} {pair}")
    measures(rows)
    facit_report(rows)
    if old:
        print("\n## kända fynd (`KNOWN`)")
        for why, n in old.most_common():
            print(f"   {n:4} {why}")
    untried = 0
    if any(r.get("över") for r in rows):
        import overgangar
        untried = overgangar.missing(rows)
    hours = sum(r["mins"] for r in rows) / 60
    n = sum(len(r["larm"]) for r in rows)
    pairs = []
    if any("med" in r or r.get("ej_givet") for r in rows):
        print("\n## uppdraget mot utan uppdraget, från samma läge")
        pairs = pair_larm(rows)
        for text in pairs:
            print(f"## larm uppdraget_förlorar: {text}")
    if hours:
        print(f"\n{n} nya larm på {hours:.0f} speltimmar: {n / hours * FALSE_PER_H:.2f} per {FALSE_PER_H} h".replace(".", ","))
    return n + len(pairs) + untried


def against(commit: str, argv: list[str], a: dict) -> int:
    """Samma prov på en äldre commit: ett eget arbetsträd med spelet därifrån och dagens botar och orakel."""
    import databas
    import shutil
    import signal
    import subprocess
    import tempfile
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))         # arbetsträdet tas bort också då
    if subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", commit], cwd=ROOT, check=True)      # Actions: en grund kopia
    sha = subprocess.run(["git", "rev-parse", f"{commit}^{{commit}}"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    tmp, rules, started = _Path(tempfile.mkdtemp(prefix="haven-")), databas.version(), time.time()
    tree, out = tmp / "spel", _Path(a["ut"]).resolve() if a["ut"] else tmp / "rader.json"
    subprocess.run(["git", "worktree", "add", "--detach", "-q", str(tree), commit], cwd=ROOT, check=True)
    try:
        for name in ("orakel.py", "facitmatt.py", "skytt.py", "varldsorakel.py", "varld.py", "passet.py", "overgangar.py", "databas.py"):
            shutil.copyfile(ROOT / "kalibrering" / name, tree / "kalibrering" / name)
        code = subprocess.run([sys.executable, str(tree / "kalibrering" / "skytt.py"), "haven", *argv, f"ut={out}"], cwd=tree,
                              env={**os.environ, databas.ENV: "av"}).returncode         # raderna läggs in här, med rätt version
        if out.exists() and out.stat().st_mtime >= started - 2:
            databas.spara(out, commit=sha, regler=rules, plats=databas.here(), läge=a["läge"], timmar=a["timmar"], körning=run_name(a))
        return code
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=ROOT)
        shutil.rmtree(tmp, ignore_errors=True)


def run_name(a: dict) -> str:
    """Körningens namn i mätdatabasen (`databas.py`)."""
    return f"{_Path(a['ut']).stem if a['ut'] else 'mot'} {time.strftime('%Y-%m-%d %H:%M:%S')}"


def sea_main(argv: list[str]) -> int:
    files = [x for x in argv if "=" not in x and x != "ihop"]
    a = {"läge": "snabbt", "hav": "", "skede": "", "bot": "", "frön": "", "timmar": "", "uppdrag": "", "ut": "", "mot": "", "delar": "", "frö": "",
         "övergång": "", "steg": "", "ute": ""}
    if "--ut" in argv:                              # som `varld.py` i Actions (`matning.yml`)
        i = argv.index("--ut")
        argv = [*argv[:i], f"ut={argv[i + 1]}", *argv[i + 2:]]
        files = [x for x in argv if "=" not in x and x != "ihop"]
    for x in argv:
        k, eq, v = x.partition("=")
        if eq and k not in a:
            raise SystemExit(f"okänt argument {x!r}: {', '.join(a)}")
        if eq:
            a[k] = v
    if a["mot"] and "ihop" not in argv:
        if needs_seeds(a):
            raise SystemExit("läge=fullt mot=… behöver frön=… (samma i båda körningarna): annars följer övergångarnas frö dagens datum")
        return against(a["mot"], [x for x in argv if not x.startswith(("mot=", "ut="))], a)
    import databas
    t0, version = time.time(), None
    place = {databas.here()}                        # var spelen är spelade; för `ihop` det filerna säger
    read = lambda names: [r for f in names for r in json.loads(_Path(f).read_text())["rows"]]      # noqa: E731
    if "ihop" in argv:
        rows = read(files)
        place = {p for f in (*files, *a["ute"].split(",")) if f and (p := json.loads(_Path(f).read_text()).get("plats"))}
        if len(place) > 1:
            print("Mac och Linux skiljer sig i sista decimalen: körningarna går inte att slå ihop eller jämföra")
            return 2
    else:
        allowed = {"hav": (*SEAS, *PASSES), "skede": (*PHASES, HOME), "bot": SEA_BOTS, "uppdrag": TASKS, "läge": ("snabbt", "fullt")}
        if a["övergång"]:
            import overgangar
            allowed |= {"övergång": ("alla", *overgangar.SÄTT), "steg": overgangar.STEG, "skede": PHASES, "uppdrag": overgangar.UPPDRAG}
        for k, known in allowed.items():
            if bad := [x for x in a[k].split(",") if x and x not in known]:
                raise SystemExit(f"okänt {k} {', '.join(bad)}: {', '.join(known)}")
        plan = sea_plan(a)
        if a["delar"] and a["frö"]:                 # Actions: jobbet `frö` av `delar` (`matning_ci.sea_plan`)
            plan = plan[int(a["frö"]) - 1::int(a["delar"])]
        version = databas.version() if a["ut"] else None
        with ProcessPoolExecutor(int(os.environ.get("NPROC", os.cpu_count() or 4))) as ex:
            rows = [r for x in ex.map(_job, plan, chunksize=1) for r in (x if isinstance(x, list) else [x])]
    n = sea_report(rows)
    if a["ut"]:
        _Path(a["ut"]).parent.mkdir(parents=True, exist_ok=True)
        _Path(a["ut"]).write_text(json.dumps({"rows": rows, **{"plats": p for p in place}}, ensure_ascii=False, default=str))
    if version is not None:                         # aldrig i Actions, och ett fel där fäller inget
        databas.spara(rows, commit=version, plats=databas.here(), läge=a["läge"], timmar=a["timmar"], körning=run_name(a))
    if a["ute"]:
        import jamforelse
        return jamforelse.report(rows, read(x for x in a["ute"].split(",") if x))
    print(f"\n{time.time() - t0:.0f} s; loggarna i {OUT / 'haven'}/", file=sys.stderr)
    return 1 if n and not a["frö"] else 0           # delarna i Actions: sammanslagningen avgör


def seeds_of(arg: str) -> list[int]:
    if "-" in arg:
        a, b = arg.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in arg.split(",")]


def main() -> int:
    a = sys.argv[1:]
    if a[:1] in (["haven"], ["ihop"]):
        return sea_main(a if a[0] == "ihop" else a[1:])
    mode = a[0] if a else "skjut"
    keys = list(SCENARIOS) if len(a) < 2 or a[1] == "alla" else a[1].split(",")
    seeds = seeds_of(a[2]) if len(a) > 2 else list(range(8))
    minutes = int(a[3]) if len(a) > 3 else 180
    t0 = time.time()
    with ProcessPoolExecutor(int(os.environ.get("NPROC", os.cpu_count() or 4))) as ex:
        rows = list(ex.map(run, [(mode, k, s, minutes) for k in keys for s in seeds], chunksize=1))
    summary(mode, rows)
    print(f"\n{time.time() - t0:.0f} s; loggarna i {OUT / mode}/", file=sys.stderr)
    return 1 if any(r["larm"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
