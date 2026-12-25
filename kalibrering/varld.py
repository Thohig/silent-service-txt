"""Världspatrullen (karibien, M3): passiv bot, ja-boten och verktygsboten; beredskapen timme för timme.

Botarna är krigspatrullens (`krig.py`): ja svarar ja på förslagen 20 s efter; verktyg svarar också ja och gör det
kaptenen gör själv (periskop var 4:e min, `anfall` på konvojen i ordern, salva mot klassad transport/tanker ≤ 3 nm
med god lösning, sedan djupt bort en kvart). Undvik (2026-12-20, mätningen av jakten) är ja-boten som när fienden har
oss går under skiktet på smygmotorn i 3 kn och säger nej till att springa på turbinen. Botkapten (M10.1) är medbåtarnas
kapten, `sim/botkapten/`: han spelar genom snittet som en spelare, och rapporten säger också grundstötningar, isen,
tjat (`Upkeep`), hans svar och kostnaden per båt.

Användning (från repots rot):
  uv run python kalibrering/varld.py [timmar=24] [botar=passiv,ja,verktyg] [frön=8] [scenario=karibien|clyde-varld|barents-varld|norska-varld]
  uv run python kalibrering/varld.py spara FIL timmar [frö=1] [bot=ja]     # spela, spara, läs in, spela lika länge
                                                                          # till: samma rapporter som utan avbrott?
  uv run python kalibrering/varld.py riktmärke [timmar=24] [botar=passiv,ja,verktyg] [frön=8] [scenario=karibien]
  uv run python kalibrering/varld.py takt [timmar=24] [botar=passiv,ja,verktyg] [frön=8] [scenario=karibien] [skede=fred,kris,krig]
  uv run python kalibrering/varld.py [riktmärke] ... --ut FIL.json          # rådatan också som JSON
  uv run python kalibrering/varld.py ihop FIL.json ... [frön=1-16] [botar=…]  # slå ihop: samma rapport som en körning

`takt` (M9, 9.2) är tiden mellan händelserna i väggtid i tid 10 (`server/dotid.py`: kontakt, order, telegram, förslag, larm)
i havet som på servern: åtta båtar, en kapten som går in och sju som vilar, och epoken i `skede` (fred, kris, krig; flera ger en mätning var).
Målen är median högst 5 min och 95:e percentilen högst 15 min, för tiden med och utan uppdrag. Dessutom "tomt": tiden i
havet utan både kontakt och uppdrag mer än 30 speltidsminuter i sträck. Med `medbatar=0,3` (M10.3) samma hav utan och med
medbåtar, hur ofta spelaren märker dem (`kalibrering/medbatar.py`) och vad rapporterna leder till (`kalibrering/rapporterna.py`).

Argumenten kan också ges med namn i vilken ordning som helst: `timmar=6 botar=ja frön=1-16 scenario=krig`. Fröna: ett
tal N är 1–N som förut, `3,7,9` en lista, `1-16` ett intervall, `frö=3` bara frö 3. `ihop` läser filerna från `--ut`
(t.ex. ett frö per jobb i GitHub Actions, `matning_ci.py`) och skriver exakt samma rapport som om allt körts i en
process; med `frön=`/`botar=` säger den på stderr vilka frön som saknas och slutar med felkod.

Skriver per bot: utfallen, uppgifterna, sänkta, rapporterna, pejlingar, flyget vid sambandstiderna (3.10),
jaktgrupper (under isen jaktubåtarnas sökningar, 7.2), beredskapen var 3:e timme (median och högst över fröna), tiden till första förslaget och första
kontakten, riktmärket, ubåtarna i området (3.12: hur många som gått in, hur många sonar gett en beteckning, jaktubåtens
följningar, brott och skott, B-36 nerhållen), och samma per frö.

Riktmärket (M3b, 3.14): något värt kaptenens uppmärksamhet är en ny kontakt (första rapporten som nämner en ny
beteckning, S-n), ett telegram från staben (`radio.message`; inte Radio Moskva) eller ett förslag från besättningen
som inte är rutin (`ROUTINE_SUGGESTIONS`: initiativen efter tystnad och skötseln efter klockan, fix, döda sektorn,
skiktet, laddning, sambandets förvarning på långvåg, rundblicken före lägesrapporten) och inte samma förslag (typ och order) igen, inom 30 min eller utan att
något annat räknats sedan (besättningens tjat när kaptenen inte svarar). Händelser inom
en minut efter föregående är samma stund. Måttet är luckorna mellan stunderna i speltid, med början och slut
(överlämnandet och spelets slut): median, 90:e percentilen och andelen speltid i luckor över 30 min, och medianen
vägd efter tid (luckan en slumpvis sekund ligger i: täta stunder i en strid drar inte ned den); inom parentes den
del av speltiden i långa luckor då fienden hade oss (`Knowledge.hunted`, jakten som inte ger något nytt). `riktmärke`
kör bara det, också för andra scenarier (krig som jämförelse); botarna är desamma.

Kaptenens beslut 2026-12-19, "att vara jagad är inte dötid": tiden då fienden har oss (`Knowledge.hunted`, minut för
minut) räknas inte i luckorna; en jakt bryter en lucka som en stund. Den jagade tiden står på en egen rad (andelen av
speltiden), med riktmärket som det var före beslutet (jakten i luckorna) som jämförelse. Jakterna ur sanningen
(`Hunts`): hur många som slutar med att båten kommer undan, går förlorad eller pågår vid tidens slut.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import random
import re
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from kalibrering import dotid, medbatar, rapporterna
from sim.area import AREAS
from sim.botkapten import Botkapten
from sim.epok import CRISIS, CRISIS_W, END_W, PEACE, PHASES, WAR, WAR_W
from sim.events import ReportDelivered
from sim.game import Game
from sim.reports import Quality
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import WORLD_SCENARIOS, build_world, world_patrol_room
from sim.sea import Sea

KEY = "karibien"
JA_EFTER_S = 20

# Riktmärket (M3b, 3.14), se modulens text
MOMENT_S = 60               # händelser så här nära föregående stund är samma stund
REPEAT_S = 30 * 60          # samma förslag (typ, order) igen inom så här lång tid räknas inte
LONG_GAP_S = 30 * 60        # luckorna som räknas som dötid
TELEGRAM_TYPES = frozenset({"radio.message"})       # stabens telegram (och svar); Radio Moskva är radio.moscow
# Förslag som är skötsel och inte något i världen: vakthavandes initiativ efter tystnad (stationernas
# idle_proposals) och det som kommer efter klockan (fix, döda sektorn, skiktet, laddningen, sambandets förvarning).
ROUTINE_SUGGESTIONS = frozenset({
    "nav.suggest.search", "nav.suggest.fix", "nav.suggest.fix_now", "nav.suggest.starfix", "nav.suggest.bfix",
    "nav.suggest.test_depth", "nav.suggest.area", "off.suggest.look", "sonar.suggest.clear_baffles",
    "sonar.baffles.clear", "sonar.baffles.speed", "sonar.suggest.layer", "sonar.suggest.layer_moved", "sonar.suggest.slow",
    "eng.suggest.cavitation", "torp.suggest.reload", "trim.suggest", "trim.suggest.speed",
    "radio.prewarn_vlf", "radio.cable.fast", "radio.garbled", "radio.suggest.intercept", "radio.suggest.look"})
_DESIGNATION = re.compile(r"^S-\d+$")


def _designations(x, out: set[str]) -> set[str]:
    """Alla beteckningar (S-n) någonstans i rapportens data (också svepens tabeller och listor)."""
    if isinstance(x, str):
        if _DESIGNATION.match(x):
            out.add(x)
    elif isinstance(x, dict):
        for v in x.values():
            _designations(v, out)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            _designations(v, out)
    return out


class Attention:
    """Riktmärket: stunderna värda kaptenens uppmärksamhet. `feed(t, report)` med speltid från överlämnandet,
    `known` är beteckningarna som fanns redan då (uppvärmningen)."""

    def __init__(self, known=()):
        self.seen: set[str] = set(known)
        self.last_suggest: dict[tuple, tuple[float, int]] = {}    # (typ, order) -> (t, händelser då)
        self.events: list[tuple[float, str]] = []         # (t, "kontakt" | "telegram" | "förslag")
        self.moments: list[float] = []
        self.hunted: list[float] = []         # minuterna (t) då kunskapen säger att fienden har oss (`Captain.step`)

    def feed(self, t: float, r) -> None:
        kinds = []
        new = _designations(r.data, set()) - self.seen
        if new:
            self.seen |= new
            kinds.append("kontakt")
        if r.type in TELEGRAM_TYPES:
            kinds.append("telegram")
        key = None
        if r.kind == "suggest" and r.type not in ROUTINE_SUGGESTIONS:
            key = (r.type, r.data.get("order"))
            last_t, n_then = self.last_suggest.get(key, (-10 ** 9, -1))
            # upprepat: samma förslag inom 30 min, eller utan att något annat hänt sedan (tjatet utan svar)
            if t - last_t >= REPEAT_S and len(self.events) + len(kinds) > n_then:
                kinds.append("förslag")
        for k in kinds:
            self.events.append((t, k))
        if key is not None:
            self.last_suggest[key] = (t, len(self.events))
        if kinds and (not self.moments or t - self.moments[-1] >= MOMENT_S):
            self.moments.append(t)

    def gaps_all(self, end: float) -> list[float]:
        """Luckorna mellan stunderna, från överlämnandet (0) till spelets slut (`end`), med jakten i (som före
        kaptenens beslut 2026-12-19)."""
        pts = [0.0, *[t for t in self.moments if t <= end], float(end)]
        return [b - a for a, b in zip(pts, pts[1:]) if b > a]

    def _hunted_spans(self, end: float) -> list[tuple[float, float]]:
        """Minuterna då fienden hade oss, ihopslagna till sträckor [a, b) inom spelet."""
        out: list[list[float]] = []
        for t in sorted(self.hunted):
            a, b = float(t), min(float(end), t + 60.0)
            if a >= end:
                break
            if out and a <= out[-1][1]:
                out[-1][1] = max(out[-1][1], b)
            else:
                out.append([a, b])
        return [(a, b) for a, b in out]

    def gaps(self, end: float) -> list[float]:
        """Luckorna: tiden utan stunder och utan jakt (kaptenens beslut 2026-12-19: att vara jagad är inte
        dötid). En stund eller en jakt bryter luckan; tiden som jagad räknas inte i någon lucka."""
        busy = [(t, t) for t in self.moments if t <= end] + self._hunted_spans(end)
        busy.sort()
        out, at = [], 0.0
        for a, b in busy:
            if a > at:
                out.append(a - at)
            at = max(at, b)
        if end > at:
            out.append(float(end) - at)
        return out

    def hunted_s(self, end: float) -> float:
        """Speltiden (s) då fienden hade oss."""
        return sum(b - a for a, b in self._hunted_spans(end))

    def summary(self, end: float) -> dict:
        return {"gaps": self.gaps(end), "gaps_all": self.gaps_all(end), "end": float(end),
                "hunted": self.hunted_s(end),
                "counts": dict(Counter(k for _, k in self.events)), "moments": len(self.moments)}


def percentile(xs: list[float], p: float) -> float:
    """p-percentilen (0–100) med linjär interpolation, som numpy.percentile."""
    s = sorted(xs)
    if not s:
        return float("nan")
    i = (len(s) - 1) * p / 100
    lo = int(i)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def time_weighted_median(gaps: list[float]) -> float:
    """Luckan som en slumpvis vald sekund av speltiden ligger i, i median: väger luckorna efter längden. Täta
    stunder i en strid drar ned den vanliga medianen men inte den här."""
    total, acc = sum(gaps), 0.0
    for g in sorted(gaps):
        acc += g
        if acc >= total / 2:
            return g
    return float("nan")


def attention_stats(summaries: list[dict]) -> dict:
    """Luckorna ur flera spel ihop: median och 90:e percentilen (min), andelen speltid i luckor över 30 min,
    medianen vägd efter tid (min), stunder per timme och händelserna per slag per dygn."""
    gaps = [x for s in summaries for x in s["gaps"]]
    gaps_all = [x for s in summaries for x in s.get("gaps_all", s["gaps"])]
    total = sum(s["end"] for s in summaries)
    counts = sum((Counter(s["counts"]) for s in summaries), Counter())
    return {"median": statistics.median(gaps) / 60 if gaps else float("nan"),
            "p90": percentile(gaps, 90) / 60, "tw": time_weighted_median(gaps) / 60,
            "long": sum(g for g in gaps if g > LONG_GAP_S) / total if total else 0.0,
            "hunted": sum(s.get("hunted", 0.0) for s in summaries) / total if total else 0.0,
            "long_all": sum(g for g in gaps_all if g > LONG_GAP_S) / total if total else 0.0,
            "tw_all": time_weighted_median(gaps_all) / 60 if gaps_all else float("nan"),
            "per_h": sum(s["moments"] for s in summaries) / (total / 3600) if total else 0.0,
            "per_day": {k: counts[k] / (total / 86400) for k in ("kontakt", "telegram", "förslag")} if total else {}}


def _fmt_attention(a: dict) -> str:
    d = a["per_day"]
    return (f"lucka median {a['median']:.0f} min, p90 {a['p90']:.0f} min, i luckor > 30 min "
            f"{100 * a['long']:.0f} %, vägd efter tid {a['tw']:.0f} min, "
            f"{a['per_h']:.1f} stunder/h "
            f"(per dygn: kontakter {d.get('kontakt', 0):.0f}, telegram {d.get('telegram', 0):.0f}, "
            f"förslag {d.get('förslag', 0):.0f})")


def _fmt_hunted(a: dict) -> str:
    """Den jagade tiden, som en egen rad (den räknas inte i luckorna), och riktmärket som det var före beslutet."""
    return (f"jagade {100 * a.get('hunted', 0.0):.0f} % av speltiden; med jakten i luckorna: "
            f"i luckor > 30 min {100 * a.get('long_all', 0.0):.0f} %, vägd {a.get('tw_all', float('nan')):.0f} min")


HUNT_JOIN_S = 15 * 60       # jakter med kortare uppehåll än så är samma jakt
HUNT_SAMPLE_S = 10


class Hunts:
    """Jakterna ur sanningen (mätningen, inte spelet): en jakt är tiden då någon jagare (inte flyget) har båten
    (`World._hunting_us`), med uppehåll under 15 min ihop. Den räknas bara om någon av dem kom i anfall (hade färsk
    kontakt och gick in för att fälla). Slutet: `undan` (ingen har oss på 15 min och båten lever), `förlorad`
    (spelet slutade med båten förlorad under jakten) eller `pågår` (tiden tog slut)."""

    def __init__(self):
        self.cur: list | None = None        # [start, senast, anfall]
        self.done: list[tuple[float, float, str]] = []    # (start, längd, slut), bara jakter med anfall

    def step(self, t: float, has: bool, attack: bool) -> None:
        c = self.cur
        if c is not None and t - c[1] > HUNT_JOIN_S:
            self._close("undan")
            c = None
        if has:
            if c is None:
                self.cur = [t, t, attack]
            else:
                c[1], c[2] = t, c[2] or attack

    def _close(self, how: str) -> None:
        a, b, attack = self.cur
        self.cur = None
        if attack:
            self.done.append((a, b - a, how))

    def finish(self, t: float, lost: bool) -> list[tuple[float, float, str]]:
        if self.cur is not None:
            if t - self.cur[1] > HUNT_JOIN_S:
                self._close("undan")
            else:
                self.cur[1] = t
                self._close("förlorad" if lost else "pågår")
        return self.done


def hunt_sample(g: Game) -> tuple[bool, bool]:
    """(har oss, i anfall): någon jagare som har båten, och om någon av dem anfaller."""
    from sim.enemy import DestroyerAI
    w, has, attack = g.world, False, False
    for ai in w.ais:
        if isinstance(ai, DestroyerAI) and w._hunting_us(ai, boat=g.boat):
            has = True
            attack = attack or ai.state == "attack"
    return has, attack


def hunt_stats(rows: list[dict]) -> dict:
    eps = [e for r in rows for e in r.get("chases", [])]
    how = Counter(e[2] for e in eps)
    away = [e[1] / 60 for e in eps if e[2] == "undan"]
    return {"n": len(eps), "undan": how["undan"], "förlorad": how["förlorad"], "pågår": how["pågår"],
            "median_undan": statistics.median(away) if away else float("nan"),
            "längst": max((e[1] / 60 for e in eps), default=0.0)}


def _fmt_hunts(rows: list[dict]) -> str:
    h = hunt_stats(rows)
    ended = h["undan"] + h["förlorad"]
    share = f"{100 * h['undan'] / ended:.0f} %" if ended else "–"
    return (f"jakter med anfall: {h['n']}, undan {h['undan']} ({share} av de avgjorda), förlorad {h['förlorad']}, "
            f"pågår {h['pågår']}; undan efter median {h['median_undan']:.0f} min, längsta {h['längst']:.0f} min")


class Captain:
    """Botarna: passiv, ja eller verktyg (se modulens text). `feed(e)` tar rapporterna, `step(g)` varje sekund."""

    def __init__(self, bot: str):
        self.bot, self.due, self.st = bot, [], {"phase": "search", "t_fire": None}
        self.first_suggest = self.first_contact = None
        self.start = 0
        self.attention = Attention()

    def begin(self, g: Game) -> None:
        """Överlämnandet: tiden räknas härifrån, och kontakterna från uppvärmningen är inte nya."""
        self.start = g.now
        self.attention = Attention(g.knowledge.tracks)

    def feed(self, g: Game, e) -> None:
        r = e.report
        self.attention.feed(g.now - self.start, r)
        if r.kind == "suggest" and self.first_suggest is None:
            self.first_suggest = g.now - self.start
        if r.type == "sonar.new_contact" and self.first_contact is None:
            self.first_contact = g.now - self.start
        if self.bot in ("ja", "verktyg", "undvik") and r.kind == "suggest" and r.data.get("order"):
            self.due.append(g.now + JA_EFTER_S)

    def step(self, g: Game) -> None:
        if (g.now - self.start) % 60 == 0 and g.knowledge.hunted(g.now):
            self.attention.hunted.append(g.now - self.start)
        if self.due and g.now >= self.due[0]:
            self.due.pop(0)
            sug = g.active_suggestion()
            if sug and self.bot == "undvik" and g.knowledge.hunted(g.now) and "turbin" in sug[0]:
                g.command("nej")            # undviker: smyger, springer inte
            elif sug:
                g.command("ja")
        if self.bot == "undvik":
            self._evade(g)
            return
        if self.bot != "verktyg":
            return
        from sim.stations.navigation import NavigationStation
        k, t, o, st = g.knowledge, g.now, g.boat.state, self.st
        if st["phase"] == "escape":
            if t - st["t_fire"] == 5:
                g.command("turbin, djup 200, fart 12")
                g.command(f"kurs {round((o.course + 180) % 360):03d}")
            elif t - st["t_fire"] >= 15 * 60 and not k.hunted(t):
                g.command("smygmotor, fart 4, djup 60")
                st["phase"] = "search"
            return
        if t % 240 == 0 and o.depth <= 19:
            g.command("periskop")
        if t % 300 == 150 and o.depth > 19 and not k.hunted(t) and \
                not g.station(NavigationStation).under_ice():     # under isen (7.2): inte mot isen
            g.command("periskopdjup")
        if "anfall" in k.order_tasks and k.convoy and t % 120 == 0 and \
                g.station(NavigationStation).goal != "attack":
            g.command(f"anfall {k.convoy.members[0]}")
        if t % 30 == 0 and "anfall" in k.order_tasks:
            for tr in k.tracks.values():
                sol = tr.solution
                big = "trupptransport" in tr.classification or "tankfartyg" in tr.classification
                if big and tr.held and sol and sol.quality >= Quality.GOD and sol.range_nm <= 3.0 \
                        and t - sol.t < 60:
                    g.command(f"salva {tr.designation}")
                    g.command(f"salva {tr.designation}")
                    st["phase"], st["t_fire"] = "escape", t
                    break


    def _evade(self, g: Game) -> None:
        """Undvik-boten (mätningen, 2026-12-20): som ja-boten, men när fienden har oss går den under skiktet på
        smygmotorn i 3 kn (en gång när jakten börjar, och igen om turbinen eller farten kommit tillbaka) och säger
        nej till att springa på turbinen; sonars undanmanövrer i djup tar den."""
        k, o, s = g.knowledge, g.boat.state, g.boat.sys
        hunted = k.hunted(g.now)
        if not hunted:
            self.st["evading"] = False
            return
        if g.now % 30:
            return
        if not self.st.get("evading"):
            self.st["evading"] = True
            from sim.stations.sonar_room import SonarRoom
            layer = g.station(SonarRoom).layer_depth()      # som sonar mätt det (badytermografen)
            depth = max(150, round((layer or 90) + 60, -1))
            g.command(f"smygmotor, fart 3, djup {depth}")
        elif g.boat.power and (s.propulsion == "turbine" or o.ordered_speed > 4):
            g.command("smygmotor, fart 3")


NAG_S = 20 * 60             # samma förslag (order) så här många gånger på så lång tid är tjat (som `orakel.py`)
NAG_N = 4
STOP_JOIN_S = 300           # stötar mot samma grund räknas en gång


class Upkeep:
    """Botkaptenens skötsel (M10.1), ur sanningen: stötar mot botten och is (`OwnShip.hull_stop`), och tjat: samma
    förslag, fjärde gången på 20 min, räknat en gång per 20 min. Och hans egen tid, mätt runt `step`."""

    def __init__(self, seed: int):
        self.captain = Botkapten.ny(seed)
        self.stops: list[tuple[int, str]] = []
        self.said: dict[str, list[int]] = {}
        self.nags: Counter = Counter()
        self.nag_t: dict[str, int] = {}
        self.suggestions = 0
        self.cost_s = 0.0

    def feed(self, t: int, r) -> None:
        order = r.data.get("order")
        if r.kind != "suggest" or not order:
            return
        self.suggestions += 1
        ts = self.said[order] = [x for x in self.said.get(order, []) if t - x <= NAG_S] + [t]
        if len(ts) >= NAG_N and t - self.nag_t.get(order, -10 ** 9) > NAG_S:
            self.nag_t[order] = t
            self.nags[order] += 1

    def step(self, g: Game) -> None:
        t0 = time.perf_counter()
        self.captain.step(g)
        self.cost_s += time.perf_counter() - t0
        stop = g.boat.sys.hull_stop
        if stop is not None and stop[2] in ("bottom", "ice") and (
                not self.stops or self.stops[-1][1] != stop[2] or stop[0] - self.stops[-1][0] > STOP_JOIN_S):
            self.stops.append((stop[0], stop[2]))
        elif stop is not None and self.stops and stop[2] == self.stops[-1][1]:
            self.stops[-1] = (stop[0], stop[2])

    def summary(self, seconds: int) -> dict:
        k = self.captain
        return {"style": k.stil.namn, "ground": sum(w == "bottom" for _, w in self.stops),
                "ice": sum(w == "ice" for _, w in self.stops), "suggestions": self.suggestions,
                "nags": dict(self.nags), "answers": dict(k.svar), "ms": 1000 * self.cost_s / max(1, seconds)}


def _fmt_upkeep(rows: list[dict]) -> str:
    u = [r["upkeep"] for r in rows]
    answers, nags = Counter(), Counter()
    for x in u:
        answers.update(x["answers"])
        nags.update(x["nags"])
    hours = sum(r["hours"] for r in rows)
    worst = ", ".join(f"{o} {n}" for o, n in nags.most_common(4))
    return (f"skötseln: på grund {sum(x['ground'] for x in u)}, mot isen {sum(x['ice'] for x in u)}; förslag "
            f"{sum(x['suggestions'] for x in u) / hours:.1f}/h, tjat {sum(nags.values())}" + (f" ({worst})" if worst else "")
            + f"; svar ja {answers['ja']}, nej {answers['nej']}, egna order {answers['egna']}; "
            f"{statistics.mean(x['ms'] for x in u):.3f} ms per båt och spelsekund")


def subs_summary(g: Game) -> dict:
    """Ubåtarna i området (3.12): hur många gånger någon gått in, hur många sonar fått en beteckning på (B-36 och
    jaktubåten, ur sanningen: fartygens id), och jaktubåtens följningar, brott och skott."""
    from sim.stations.sonar_room import SonarRoom
    m = g.world.mission
    tracks = g.station(SonarRoom).sensor._tracks
    heard = [vid for vid, t in tracks.items() if t.designation and vid.startswith(("B36-", "SSN-"))]
    return {"in": len(m.get("world_subs", [])), "b36": sum(v.startswith("B36-") for v in heard),
            "ssn": sum(v.startswith("SSN-") for v in heard), "trail": m.get("us_sub_contact", 0),
            "broke": m.get("us_sub_broke_off", 0), "fired": m.get("us_fired", 0), "held": m.get("b36_held", 0)}


def crisis_summary(g: Game) -> dict:
    """Krisens kalender (3.13): händelserna som skett, fraktfartygen som vände på Moskvas order, jagarna på
    blockadlinjen som sonar gett en beteckning (ur sanningen: fartygens id), och krisens telegram som radion tagit emot."""
    from sim.stations.radio.station import RadioStation
    from sim.stations.sonar_room import SonarRoom
    m = g.world.mission
    tracks = g.station(SonarRoom).sensor._tracks
    keys = ("BLOCKADLINJEN", "ATT VÄNDA", "HÖGSTA BEREDSKAP", "HUVUDSTYRKAN")
    return {"events": len(m.get("crisis", [])), "turned": m.get("crisis_turned", 0),
            "line": sum(1 for vid, t in tracks.items() if t.designation and vid.startswith("BL")),
            "told": sum(1 for t in g.station(RadioStation).delivered if any(k in t for k in keys))}


def _fmt_crisis(rows: list[dict]) -> str:
    s = Counter()
    for r in rows:
        s.update(r.get("crisis", {}))
    return (f"krisen: händelser {s['events']}, vände på order {s['turned']}, linjens jagare hörda {s['line']}, "
            f"krisens telegram mottagna {s['told']}")


def _fmt_subs(rows: list[dict]) -> str:
    s = Counter()
    for r in rows:
        s.update(r.get("subs", {}))
    return (f"ubåtar: inne {s['in']}, hörda B-36 {s['b36']} / jaktubåten {s['ssn']}, jaktubåten följde {s['trail']} "
            f"(bröt {s['broke']}), sköt {s['fired']}; B-36 nerhållen {s['held']}")


def build(key: str, seed: int):
    """Scenariot, eller världspatrullen i ett område som inte står i menyn (`WORLD_SCENARIOS`, 7.1: clyde-varld)."""
    if key in WORLD_SCENARIOS and key not in SCENARIOS:
        return build_world(key, random.Random(seed))
    return build_scenario(key, random.Random(seed))


def run(args):
    bot, seed, hours, *rest = args
    key = rest[0] if rest else KEY
    g = Game(build(key, seed), seed=seed)
    cap = Captain(bot)
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    upkeep = Upkeep(seed) if bot == "botkapten" else None
    if upkeep is not None:
        upkeep.captain.ta_befal(g)
        g.bus.subscribe(ReportDelivered, lambda e: upkeep.feed(e.t, e.report))
    th = g.scenario.theatre
    curve, patrols = [], []
    hunts = Hunts()
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        if upkeep is not None:
            upkeep.step(g)
        if (g.now - cap.start) % HUNT_SAMPLE_S == 0:
            hunts.step(g.now - cap.start, *hunt_sample(g))
        if (g.now - cap.start) % 3600 == 0:
            curve.append(round(th.readiness.at(g.now), 2))
            patrols.append(len([p for p in th.patrols if not p.leaving]))
    m = g.world.mission
    lost = (g.world.outcome or {}).get("outcome") == "lost"
    a = th.assignment(g.boat)
    return {
        "seed": seed, "bot": bot, "out": (g.world.outcome or {}).get("outcome") or "pågår",
        "hours": round((g.now - cap.start) / 3600, 1),
        "tasks": [f"{x['kind'][0]}:{x['result']}" for x in a.done], "given": a.n,
        "intel": len(getattr(a, "told_of", ())),
        "sunk": len(m.get("war_sunk", [])), "tons": sum(s["tons"] for s in m.get("war_sunk", [])),
        "df": m.get("war_df", 0), "hunts": th._hunter_n + m.get("war_sub_search", 0), "reports": m.get("reports_sent", 0),
        "rhythm_air": m.get("war_rhythm_air", 0), "rises": Counter(w for _, w, _ in th.readiness.log),
        "curve": curve, "patrols": patrols, "max": max(curve, default=0.0),
        "first_suggest": cap.first_suggest, "first_contact": cap.first_contact,
        "moves": len(th.tasks), "notices": th.notice, "attention": cap.attention.summary(g.now - cap.start),
        "subs": subs_summary(g), "crisis": crisis_summary(g),
        "chases": hunts.finish(g.now - cap.start, lost),
        **({"upkeep": upkeep.summary(g.now - cap.start)} if upkeep is not None else {}),
    }


def run_attention(args):
    """Bara riktmärket, för vilket scenario som helst (krig som jämförelse)."""
    key, bot, seed, hours = args
    g = Game(build(key, seed), seed=seed)
    cap = Captain(bot)
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    hunts = Hunts()
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        if (g.now - cap.start) % HUNT_SAMPLE_S == 0:
            hunts.step(g.now - cap.start, *hunt_sample(g))
    lost = (g.world.outcome or {}).get("outcome") == "lost"
    return {"seed": seed, "bot": bot, "out": (g.world.outcome or {}).get("outcome") or "pågår",
            "hours": round((g.now - cap.start) / 3600, 1), "attention": cap.attention.summary(g.now - cap.start),
            "subs": subs_summary(g), "crisis": crisis_summary(g), "chases": hunts.finish(g.now - cap.start, lost)}


# Takten (M9, 9.2), se modulens text
TAKT_MEDIAN_S, TAKT_P95_S = 5 * 60, 15 * 60         # målen i väggtid
EMPTY_S = 30 * 60           # så länge får en båt vara utan kontakt och uppdrag (speltid)
PHASE_W = {PEACE: 0, CRISIS: CRISIS_W + 86400, WAR: WAR_W + 12 * 3600}      # världstiden där havet börjar


def epoch_game(area: str, seed: int, boats: int = 8, phase: str = PEACE) -> Game:
    """Havet som servern öppnar det i läget `phase`, med en kapten: den första båten har gått in, de andra vilar."""
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    sea.wake(0, fresh=True)
    return games[0]


class Quiet:
    """Minut för minut: har båten ett uppdrag (mottaget, inte avgjort), och hör den någon?"""

    def __init__(self) -> None:
        self.task: list[bool] = []
        self.empty: list[bool] = []

    def sample(self, g: Game) -> None:
        a, k = g.scenario.theatre.assignment(g.boat), g.knowledge
        task = a.told_t is not None and a.task is not None
        self.task.append(task)
        self.empty.append(not task and not k.hunted(g.now) and not any(
            t.held and (not t.benign or "handelsfartyg" in t.classification) for t in k.tracks.values()))

    def empty_runs(self) -> list[int]:
        """Sträckorna utan kontakt och uppdrag (s)."""
        out, n = [], 0
        for e in [*self.empty, False]:
            if e:
                n += 60
            elif n:
                out.append(n)
                n = 0
        return out

    def split(self, spans: list[tuple[float, float]]) -> tuple[list[float], list[float]]:
        """Luckorna med uppdrag (när luckan började) och utan."""
        with_, without = [], []
        for a, b in spans:
            i = min(int(a // 60), len(self.task) - 1)
            (with_ if self.task and self.task[i] else without).append(b - a)
        return with_, without


def run_takt(args):
    key, bot, seed, hours, phase, crew = args
    g = epoch_game(WORLD_SCENARIOS[key], seed, phase=phase)
    cap = Captain(bot)
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    dt, quiet, hunted = dotid.follow(g, start=cap.start), Quiet(), 0
    rigg = medbatar.Rigg(g, crew, seed) if crew is not None else None
    answers = rapporterna.Answers(g)
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        if (g.now - cap.start) % 60 == 0:
            quiet.sample(g)
            if g.knowledge.hunted(g.now):
                dt.busy(g.now - cap.start)
                hunted += 60
        g.tick()
        cap.step(g)
        if rigg is not None:
            rigg.step()
        answers.step()
    end = g.now - cap.start
    a = g.scenario.theatre.assignment(g.boat)
    with_, without = quiet.split(dt.spans(end, dotid.STRICT))
    return {"seed": seed, "bot": bot, "phase": phase, "hours": round(end / 3600, 1),
            "out": (g.world.boat_outcome(g.boat.id) or {}).get("outcome") or "pågår",
            "tasks": [f"{x['kind']}:{x['result']}" for x in a.done], "given": a.n, "dotid": dt.summary(end),
            "gaps_task": with_, "gaps_free": without, "task_s": 60 * sum(quiet.task), "empty": quiet.empty_runs(),
            **({"crew": crew, "hunted_s": hunted, "marks": rigg.summary(), "answers": answers.summary()} if rigg is not None else {})}


def _fmt_wall(gaps: list[float]) -> str:
    if not gaps:
        return "–"
    w = [g / dotid.TID / 60 for g in gaps]
    return f"median {statistics.median(w):.1f} min, p95 {percentile(w, 95):.1f} min, längsta {max(w):.1f} min"


def report_takt(rows: list[dict], key: str, hours: float) -> None:
    if any("crew" in r for r in rows):
        return medbatar.report(rows)
    for phase, b in dict.fromkeys((r["phase"], r["bot"]) for r in rows):
        mine = [r for r in rows if (r["phase"], r["bot"]) == (phase, b)]
        gaps = [x for r in mine for x in r["dotid"]["gaps_strict"]]
        total = sum(r["dotid"]["end"] for r in mine)
        ok = statistics.median(gaps) / dotid.TID <= TAKT_MEDIAN_S and percentile(gaps, 95) / dotid.TID <= TAKT_P95_S
        print(f"\n{key} {phase} {b}, {len(mine)} frön, {hours:g} h: "
              + ", ".join(f"{k} {v}" for k, v in Counter(r["out"] for r in mine).items()))
        print(f"  takten i väggtid (tid {dotid.TID}): {_fmt_wall(gaps)}; {'inom målet' if ok else 'ÖVER MÅLET'}")
        print(f"    med uppdrag ({100 * sum(r['task_s'] for r in mine) / total:.0f} % av tiden): "
              + _fmt_wall([x for r in mine for x in r["gaps_task"]]))
        print("    utan uppdrag: " + _fmt_wall([x for r in mine for x in r["gaps_free"]]))
        empty = [x for r in mine for x in r["empty"]]
        long = [x for x in empty if x > EMPTY_S]
        print(f"  tomt (ingen kontakt, inget uppdrag) > {EMPTY_S // 60} min: {len(long)} gånger, "
              f"{100 * sum(long) / total:.0f} % av tiden, längsta {max(empty, default=0) / 60:.0f} speltidsminuter")
        print(f"  uppgifter {sum(r['given'] for r in mine)} "
              f"{dict(sorted(Counter(x for r in mine for x in r['tasks']).items()))}")
        print("  händelser: " + dotid.fmt_counts(dotid.stats([r["dotid"] for r in mine])))
        for r in mine:
            print(f"   {r['seed']:2d} {r['out']:12s} {r['hours']:5.1f} h  {_fmt_wall(r['dotid']['gaps_strict'])}; "
                  f"uppg {r['given']}, tomt längst {max(r['empty'], default=0) / 60:.0f}")


def report_attention(rows: list[dict], key: str, hours: float) -> None:
    for b in dict.fromkeys(r["bot"] for r in rows):
        mine = [r for r in rows if r["bot"] == b]
        print(f"\n{key} {b}, {len(mine)} frön, {hours} h: "
              + ", ".join(f"{k} {v}" for k, v in Counter(r["out"] for r in mine).items()))
        att = attention_stats([r["attention"] for r in mine])
        print("  riktmärket:", _fmt_attention(att))
        print("  " + _fmt_hunted(att))
        print("  " + _fmt_hunts(mine))
        print("  " + _fmt_subs(mine))
        print("  " + _fmt_crisis(mine))
        for r in mine:
            one = attention_stats([r["attention"]])
            print(f"   {r['seed']:2d} {r['out']:12s} {r['hours']:5.1f} h  " + _fmt_attention(one)
                  + f"; jagade {100 * one['hunted']:.0f} %")


def _min(s):
    return "–" if s is None else f"{s / 60:.0f}"


def report(rows: list[dict], hours: int, key: str = KEY) -> None:
    for b in dict.fromkeys(r["bot"] for r in rows):
        mine = [r for r in rows if r["bot"] == b]
        print(f"\n{key} {b}, {len(mine)} frön, {hours} h: "
              + ", ".join(f"{k} {v}" for k, v in Counter(r["out"] for r in mine).items()))
        print("  uppgifter givna:", sum(r["given"] for r in mine), " underrättelser:",
              sum(r.get("intel", 0) for r in mine), " avgjorda:",
              dict(sorted(Counter(x for r in mine for x in r["tasks"]).items())))
        print("  sänkta:", sum(r["sunk"] for r in mine), "(", sum(r["tons"] for r in mine), "ton )  pejlade:",
              sum(r["df"] for r in mine), " rapporter:", sum(r.get("reports", 0) for r in mine),
              " flyg vid sambandstiden:", sum(r.get("rhythm_air", 0) for r in mine),
              " jaktgrupper:", sum(r["hunts"] for r in mine),
              " tecken:", dict(sum((r["rises"] for r in mine), Counter())))
        print("  beredskapen (median / högst över fröna) per timme:")
        n = max(len(r["curve"]) for r in mine)
        line = []
        for h in range(n):
            vals = [r["curve"][h] for r in mine if len(r["curve"]) > h]
            line.append(f"{h + 1}h {statistics.median(vals):.1f}/{max(vals):.1f}")
        for i in range(0, len(line), 6):
            print("    " + "  ".join(line[i:i + 6]))
        print("  första förslag (min, median):", _min(statistics.median(
                  [r["first_suggest"] for r in mine if r["first_suggest"] is not None] or [None]) if any(
                  r["first_suggest"] is not None for r in mine) else None),
              " första kontakt:", _min(statistics.median(
                  [r["first_contact"] for r in mine if r["first_contact"] is not None]) if any(
                  r["first_contact"] is not None for r in mine) else None))
        att = attention_stats([r["attention"] for r in mine])
        print("  riktmärket:", _fmt_attention(att))
        print("  " + _fmt_hunted(att))
        print("  " + _fmt_hunts(mine))
        print("  " + _fmt_subs(mine))
        print("  " + _fmt_crisis(mine))
        if all("upkeep" in r for r in mine):
            print("  " + _fmt_upkeep(mine))
        for r in mine:
            h = Counter(e[2] for e in r.get("chases", []))
            print(f"   {r['seed']:2d} {r['out']:12s} {r['hours']:5.1f} h  jakter undan {h['undan']} / "
                  f"förlorad {h['förlorad']} / pågår {h['pågår']}, jagade "
                  f"{100 * attention_stats([r['attention']])['hunted']:.0f} %  uppg {r['given']} {r['tasks']}  "
                  f"sänkta {r['sunk']} rapp {r.get('reports', 0)} pejl {r['df']} jakt {r['hunts']}  ber högst {r['max']:.1f}, "
                  f"patruller högst {max(r['patrols'], default=0)}  förslag {_min(r['first_suggest'])} min, "
                  f"kontakt {_min(r['first_contact'])} min")


def save_and_continue(path: str, hours: float, seed: int, bot: str) -> None:
    """Spela `hours`, spara till `path`, läs in och spela båda lika länge till: samma rapporter?"""
    g = Game(build_scenario(KEY, random.Random(seed)), seed=seed)
    cap = Captain(bot)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
    text = json.dumps(g.to_state(), allow_nan=False)
    _Path(path).write_text(text)
    print(f"sparat efter {hours} h ({g.clock_str()}): {len(text) / 1e3:.0f} kB i {path}")
    g2 = Game.from_state(json.loads(_Path(path).read_text()))
    cap2 = Captain(bot)
    cap2.due, cap2.st = list(cap.due), dict(cap.st)
    logs = ([], [])
    for gg, c, log in ((g, cap, logs[0]), (g2, cap2, logs[1])):
        gg.bus.subscribe(ReportDelivered, lambda e, gg=gg, c=c, log=log: (c.feed(gg, e),
                                                                           log.append((gg.now, e.report.text))))
    for _ in range(int(hours * 3600)):
        for gg, c in ((g, cap), (g2, cap2)):
            if not gg.over:
                gg.tick()
                c.step(gg)
    same = logs[0] == logs[1]
    print(f"fortsatt {hours} h till: {len(logs[0])} rapporter, {'samma' if same else 'SKILJER'}; "
          f"utfall {g.world.outcome} / {g2.world.outcome}")


FORMAT = 1                   # rådatans version (--ut, ihop)


def parse_seeds(spec: str, single: bool = False) -> list[int]:
    """Fröna: `8` är 1–8 (som förut), `3,7,9` en lista och `1-16` ett intervall (också blandat: `1-4,9`).
    `single` (`frö=3`): ett tal är just det fröet."""
    if single or "," in spec or "-" in spec:
        out: set[int] = set()
        for part in spec.split(","):
            a, _, b = part.partition("-")
            out.update(range(int(a), int(b or a) + 1))
        return sorted(out)
    return list(range(1, 1 + int(spec)))


def parse_args(argv: list[str]) -> dict:
    """Argumenten: läget först (`riktmärke`, `ihop`), sedan som förut på sina platser (timmar botar frön
    [scenario]) eller med namn (`timmar=`, `botar=`, `frön=`, `frö=`, `scenario=`), och `--ut FIL`.
    I `ihop` är de positionella argumenten filerna."""
    a = list(argv)
    mode = "varld"
    if a and a[0] in ("riktmärke", "takt", "ihop"):
        mode = a.pop(0)
    out, named, pos = None, {}, []
    while a:
        x = a.pop(0)
        if x == "--ut":
            out = a.pop(0)
        elif x.startswith("--ut="):
            out = x[len("--ut="):]
        elif "=" in x and x.split("=", 1)[0] in ("timmar", "botar", "frön", "frö", "scenario", "skede", "medbatar"):
            k, v = x.split("=", 1)
            named[k] = v
        else:
            pos.append(x)
    files = pos if mode == "ihop" else []
    if mode == "ihop":
        pos = []
    names = ["timmar", "botar", "frön", "scenario"] if mode in ("riktmärke", "takt") else ["timmar", "botar", "frön"]
    if len(pos) > len(names):
        raise SystemExit(f"för många argument: {pos[len(names):]}")
    for k, v in zip(names, pos):
        named.setdefault(k, v)
    hours = float(named.get("timmar", 24))
    if mode != "riktmärke" and hours.is_integer():
        hours = int(hours)                     # som förut: "24 h" i rapporten, riktmärket "24.0 h"
    if "frö" in named:
        seeds = parse_seeds(named["frö"], single=True)
    else:
        seeds = parse_seeds(named.get("frön", "8"))
    key = named.get("scenario", KEY)
    phases = named.get("skede", PEACE).split(",")
    if any(x not in PHASES for x in phases) or "skede" in named and mode not in ("takt", "ihop"):
        raise SystemExit(f"skede {named['skede']!r}: {', '.join(PHASES)}, bara med takt")
    crews = [int(x) for x in named["medbatar"].split(",")] if "medbatar" in named else [None]
    if crews != [None] and (mode not in ("takt", "ihop") or any(not 0 <= n <= 6 for n in crews)):
        raise SystemExit("medbatar: 0–6, bara med takt")
    if mode in ("riktmärke", "takt") and "botkapten" in named.get("botar", ""):
        raise SystemExit("botkapten mäts i standardläget (riktmärket står i dess rapport)")
    if mode in ("varld", "takt") and key not in WORLD_SCENARIOS:
        raise SystemExit(f"standardläget mäter bara världspatrullerna ({', '.join(WORLD_SCENARIOS)}); "
                         "andra scenarier med riktmärke")
    return {"mode": mode, "hours": hours, "bots": named.get("botar", "passiv,ja,verktyg").split(","),
            "seeds": seeds, "key": key, "phases": phases, "crews": crews, "out": out, "files": files,
            "given": {k for k in named if k != "frö"} | ({"frön"} if "frö" in named else set())}


def _normal(rows: list[dict]) -> list[dict]:
    """Raderna som de blir genom JSON (listor, inte tupler; `rises` en Counter igen), så att en körning och en
    sammanslagning skriver samma rapport."""
    rows = json.loads(json.dumps(rows))
    for r in rows:
        if "rises" in r:
            r["rises"] = Counter(r["rises"])
    return rows


def measure(args: dict, parallel: bool = True) -> list[dict]:
    """Spelen: alla botar mot alla frön (parallellt i processer)."""
    if args["mode"] == "riktmärke":
        fn, jobs = run_attention, [(args["key"], b, s, args["hours"]) for b in args["bots"] for s in args["seeds"]]
    elif args["mode"] == "takt":
        fn, jobs = run_takt, [(args["key"], b, s, args["hours"], p, n) for b in args["bots"] for p in args["phases"]
                              for n in args["crews"] for s in args["seeds"]]
    else:
        fn, jobs = run, [(b, s, args["hours"], args["key"]) for b in args["bots"] for s in args["seeds"]]
    if parallel and len(jobs) > 1:
        with ProcessPoolExecutor() as ex:
            return list(ex.map(fn, jobs))
    return [fn(j) for j in jobs]


def print_report(mode: str, rows: list[dict], key: str, hours) -> None:
    if mode == "riktmärke":
        report_attention(rows, key, hours)
    elif mode == "takt":
        report_takt(rows, key, hours)
    else:
        report(rows, hours, key)


def save_rows(path: str, args: dict, rows: list[dict]) -> None:
    data = {"format": FORMAT, "mode": args["mode"], "hours": args["hours"], "key": args["key"],
            "bots": args["bots"], "seeds": args["seeds"], "rows": rows}
    _Path(path).parent.mkdir(parents=True, exist_ok=True)
    _Path(path).write_text(json.dumps(data, ensure_ascii=False))


def merge(files: list[str], expect: dict | None = None) -> tuple[dict, list[dict], list[str]]:
    """Rådatan ur flera körningar (`--ut`) ihop, i samma ordning som en körning (botarna i sin ordning, fröna
    stigande). `expect` (botar, frön, timmar, scenario ur argumenten) säger vad som borde finnas: det som saknas
    kommer tillbaka som text (`saknas`), till exempel ett frö vars jobb misslyckades."""
    if not files and expect is None:
        raise SystemExit("ihop: inga filer")
    metas, rows = [], {}
    for f in files:
        d = json.loads(_Path(f).read_text())
        if d.get("format") != FORMAT:
            raise SystemExit(f"{f}: okänt format {d.get('format')}")
        metas.append(d)
        for r in d["rows"]:
            k = (r["bot"], r.get("phase"), r.get("crew"), r["seed"])
            if k in rows:
                raise SystemExit(f"{f}: {r['bot']} frö {r['seed']} finns redan i en annan fil")
            rows[k] = r
    meta = dict(metas[0]) if metas else {"mode": None, "hours": None, "key": None, "bots": [], "seeds": []}
    for d in metas[1:]:
        for k in ("mode", "hours", "key"):
            if d[k] != meta[k]:
                raise SystemExit(f"filerna skiljer sig: {k} {meta[k]!r} och {d[k]!r}")
    bots = list(dict.fromkeys(b for d in metas for b in d["bots"]))
    missing: list[str] = []
    if expect is not None:
        if metas:
            for k, name in (("hours", "timmar"), ("key", "scenario"), ("mode", "läge")):
                if k in expect and expect[k] != meta[k]:
                    raise SystemExit(f"filerna har {name} {meta[k]!r}, argumenten {expect[k]!r}")
        bots = list(expect.get("bots") or bots)
        for s in expect.get("seeds") or []:
            gone = [b for b in bots if not any(k[0] == b and k[-1] == s for k in rows)]
            if gone:
                missing.append(f"frö {s} ({', '.join(gone)})" if len(gone) < len(bots) else f"frö {s}")
    order = {b: i for i, b in enumerate(bots)}
    merged = sorted((r for r in rows.values() if r["bot"] in order), key=lambda r: (order[r["bot"]], PHASES.index(r.get("phase", PEACE)), r.get("crew") or 0, r["seed"]))
    meta["bots"] = bots
    meta["seeds"] = sorted({r["seed"] for r in merged})
    return meta, _normal(merged), missing


def main(argv: list[str], parallel: bool = True) -> int:
    if argv and argv[0] == "spara":
        save_and_continue(argv[1], float(argv[2]), int(argv[3]) if len(argv) > 3 else 1,
                          argv[4] if len(argv) > 4 else "ja")
        return 0
    args = parse_args(argv)
    if args["mode"] == "ihop":
        g = args["given"]
        expect = {}
        if "botar" in g:
            expect["bots"] = args["bots"]
        if "frön" in g:
            expect["seeds"] = args["seeds"]
        if "timmar" in g:
            expect["hours"] = args["hours"]
        if "scenario" in g:
            expect["key"] = args["key"]
        meta, rows, missing = merge(args["files"], expect if expect else None)
        if rows:
            if args["out"]:
                save_rows(args["out"], meta, rows)
            print_report(meta["mode"], rows, meta["key"], meta["hours"])
        if missing:
            print("\nsaknas: " + ", ".join(missing), file=sys.stderr)
            return 1
        return 0 if rows else 1
    rows = _normal(measure(args, parallel))
    if args["out"]:
        save_rows(args["out"], args, rows)
    print_report(args["mode"], rows, args["key"], args["hours"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
