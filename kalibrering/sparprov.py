"""Provet före en utläggning av servern (steg U1): läser den nya koden sparfilerna från den utlagda versionen?

    uv run python kalibrering/sparprov.py --fran 9856930      # den utlagda commiten, mot koden i den här kopian
    uv run python kalibrering/sparprov.py                     # den commit som `pages.yml` senast lade ut (gh)

1. **Den gamla koden** (commiten, uppackad med `git archive` i en tillfällig mapp) bygger en datamapp som serverns: varje
   område den versionen har, spelat `--gammal` minuter med kaptener ombord, med starpom och i vila, två par som seglar ihop, order och torpeder
   på väg, en markering (`fel`), en båt på väg till vart och ett av grannområdena (`overfarter.json`) och en som lobbyn
   inte kvitterat. Inget kommer från den riktiga servern.
2. **Varje område, med den nya koden** (en process var): samma epok, samma båtar på samma plats med samma ägare,
   kaptenerna får sina båtar, havet spelar `--timmar` till i tid 10 med ja-botar och världsoraklet (`varldsorakel.py`),
   sparas och läses igen.
3. **Lobbyn, med den nya koden** (den riktiga servern på 127.0.0.1, alla filerna): den startar, menyns `/k114/omraden` har
   områdena, kaptenerna går in över websocket, och båtarna på väg kommer fram.

Ett område som inte längre finns: filen får inte stoppa servern, den ligger kvar orörd (på sin plats eller i arkivet), och kaptenen med båten där får ett
svar och en ny båt i ett öppet område. En båt på väg därifrån kommer fram, eller så får kaptenen en ny (en varning).

Börjar världen om faller provet, om inte `sim.state.EPOCH` höjts: då är det meningen, och provet ser att den gamla världen
arkiveras och att kaptenen får veta det. Larmen per båt (oraklets regel 7: tjat, låg fart kvar …) gäller spelet och
inte sparfilen, och är varningar; reglerna om havet, sanningens id:n och undantag fäller provet.

Felkod: 0 allt gick, 1 provet föll (lägg inte ut), 2 provet gick inte att köra (fel commit, de gamla filerna gick inte att bygga).

Filen körs också av den gamla koden (`--bygg`, `--samla`): finns den i den gamla commiten används den versionen, som passar den
koden (`--egen`: den här kopians, för ett läge som bara den bygger). Därför bara standardbiblioteket på modulnivå, och ändras `plan.json` ska äldre planer gå att läsa.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = "kalibrering/sparprov.py"
FRAME_S = 0.1                       # verkliga sekunder per steg: en spelsekund i tid 10
PUSH_S = 60                         # så länge i början och i slutet av varje spelad bit går sändningarna till kaptenerna
ALL_ABOARD_H = 1 / 3                # så länge spelar alla kaptenerna vidare i den nya koden (fem båtar kostar mest)
JA_S = 20                           # ja-boten svarar på ett förslag efter så här lång tid
STEP_TIMEOUT_S = 900                # ett område som hänger sig fäller provet
REPLY_S = 30.0                      # så länge väntar provets kapten på lobbyns svar
ERROR_LINE = re.compile(r"\b[A-Z]\w*(?:Error|Exception|Interrupt)\b|Traceback|kunde inte")


class CannotRun(Exception):
    """Provet gick inte att köra (felkod 2)."""


def open_area(key: str) -> bool:
    """Får en kapten utan båt gå in i området? Före H2 (hamnen) sa `omrade.open_area` det; sedan dess är alla
    områden i `world_areas()` öppna, och hamnen finns bara i verkstaden. Skriptet körs mot båda versionerna."""
    from server import omrade
    old = getattr(omrade, "open_area", None)
    return old(key) if old is not None else key in omrade.world_areas()


def _nobody() -> tuple:
    return ()


def _cmd(text: str) -> str:
    return json.dumps({"op": "command", "a": [text]})


# ---------------------------------------------------------------------- kaptenerna (i den gamla och den nya koden)
class Captains:
    """Ja-botar i ett område (`server.omrade.Area`): orderna går samma väg som spelarnas (`Area.message`)."""

    def __init__(self, area) -> None:
        self.a, self.now, self.seen, self.frames = area, area.clock.last, {}, []

    def step(self) -> None:
        a = self.a
        self.now += FRAME_S
        for c in list(a.conns):
            a.touch(c)
        self.frames += [f for f in a.frame(self.now) if f[1] != "o"]
        for c, seat in list(a.conns.items()):
            g = a.room.games[seat.n]
            if g.over:
                continue
            if g.now % 60 == 0 and a.room.scale() < 10 and self.seen.get((c, "tid")) != g.now:
                self.seen[c, "tid"] = g.now
                a.message(c, _cmd("tid 10"))
            sug = g.active_suggestion()
            if sug is None:
                self.seen.pop(c, None)
            elif self.seen.setdefault(c, g.now) <= g.now - JA_S:
                self.seen.pop(c)
                a.message(c, _cmd("ja"))

    def play(self, seconds: float, after=None) -> None:
        """Spela så många spelsekunder; `after()` varje gång havet gått. RuntimeError om havet står still."""
        world = self.a.room.games[0].world
        t0, end, still = world.time, world.time + seconds, 0
        clock = self.a.clock
        seats = clock.seats
        while world.time < end and world.outcome is None and self.a.conns:
            t = world.time
            # sändningarna till kaptenerna är halva tiden: bara i början och i slutet
            clock.seats = seats if t - t0 < PUSH_S or end - t < PUSH_S else _nobody
            try:
                self.step()
            finally:
                clock.seats = seats
            still = 0 if world.time > t else still + 1
            if world.time > t and after is not None:
                after()
            if still > 6000:                        # tio minuter i verklig tid
                raise RuntimeError(f"havet står still vid {t} s")


# ---------------------------------------------------------------------- den gamla koden: filerna
def _end_transferred(area, n: int, to: str, rng: random.Random) -> None:
    """Båten på plats n har lämnat området för `to` (som `stations/passage.py` avslutar den)."""
    from sim import overfart
    g = area.room.games[n]
    if area.key in passes():                        # ut ur ett spelat pass (V4)
        trip = overfart.through(area.key, to, g.scenario.arrival or {}, False, False, rng)
    elif to in passes():
        final = next(b for a, b in overfart.PASS_LEGS if a == to and b != area.key)
        trip = overfart.into(area.key, final, False, rng)
    else:
        trip = overfart.resolve(area.key, to, "fort", False, rng)
    g.world.end("transferred", boat=g.boat.id, trip=trip)


def _bag(frm: str, to: str, n: int, tmp: Path) -> dict:
    """Packningen för en båt som kommer från ett annat område, ur ett eget hav."""
    from server.omrade import Area, area_path
    from sim.scenario.inpassering import pack
    src = Area(frm, area_path(tmp, frm), seed=100 + n, now=0.0)
    _end_transferred(src, n, to, random.Random(f"{frm}{to}{n}"))
    return pack(src.room.games[n])


def _new_world() -> dict | None:
    """Läget i en ny gemensam värld (V1, `server/varldslaget.py`), eller None i en version som inte har någon."""
    try:
        from server.varldslaget import WorldState
    except ImportError:
        return None
    with tempfile.TemporaryDirectory(prefix="sparprov-") as d:
        return WorldState(Path(d), old_areas()).message()


def _pair_up(area, bots: Captains, owners: list[str]) -> bool:
    """Två par som seglar ihop (BK2), i ett hav i en version som har dem: ett som är slut genast (starpom och vila), och ett som får sitt gemensamma
    uppdrag (de två ombord). Falskt: versionen har inga par, eller så är det ett pass."""
    if not hasattr(area.room, "pair") or area.key in passes():
        return False
    bots.play(200)                                  # de har läst sin hemliga order och gått in
    for host, guest in (owners[2:4], owners[:2]):
        if (why := area.pair(host, guest, False)) is not None:
            raise RuntimeError(f"{area.key}: två kaptener gick inte att para ihop: {why}")
        if host == owners[2]:
            g = area.room.games[area.owners.index(host)]
            g.scenario.theatre.part_ways(g.world, g.boat.id)
    return True


def _pairs(area) -> list[dict]:
    """Paren i havet, som de sparas: båtarna, skedet och uppdragen de haft."""
    th = area.room.games[0].scenario.theatre
    return [{"batar": list(c.boats), "skede": c.state, "uppdrag": list(c.missions)} for c in getattr(th, "companies", ())]


def build(key: str, out: Path, minutes: float) -> None:
    """Ett områdes sparfil, och `<nyckel>.plan.json`: vad som ska finnas i den."""
    from server.omrade import BOATS, Area, area_path
    from server.spelare import new_key, owner
    from sim.state import EPOCH
    world = _new_world()                            # ett läge för sig; lobbyns fil görs sedan ur haven (`gather`)
    a = Area(key, area_path(out, key), seed=5, now=0.0, **({"world": world} if world else {}))
    into = [frm for frm, to in legs(key) if to == key]
    onward = [to for frm, to in legs(key) if frm == key]
    roles = ["ombord", "ombord", "starpom", "vila"]
    seats = 4 if key in passes() else 8
    if key in passes():                             # fyra platser: två går vidare medan två är kvar
        roles = roles[:2]
    keys, tmp = {}, Path(tempfile.mkdtemp(prefix="sparprov-"))

    def enter(c: int) -> None:
        keys[c] = new_key()
        crossing = None
        if not open_area(key):
            frm = into[c % len(into)]
            crossing = {"id": f"in-{key}-{c}", "bag": _bag(frm, key, c % 8 if seats == 8 else c % 4, tmp)}
        frames = a.enter(c, keys[c], crossing=crossing)
        if c not in a.conns:
            raise RuntimeError(f"{key}: kaptenen {c} kom inte in: {[f[1:] for f in frames][:2]}")

    try:
        for c in range(len(roles)):
            enter(c)
        bots = Captains(a)
        a.message(1, _cmd("djup 80, fart 8"))
        total = minutes * 60
        pairs = _pair_up(a, bots, [owner(keys[c]) for c in range(len(roles))])
        bots.play(max(60.0, total - 1200))
        if len(roles) > 2:
            a.message(3, _cmd("gå kojerna"))        # avdelning 2 som den hette före hytten (H4)
            bots.play(5)
            a.leave(3, grace=False)                 # vilar efter en kvart med starpom i befälet
        bots.play(1080)
        if len(roles) > 2:
            for text in ("starpom har befälet", "väck mig 04:30", "sov"):      # före hytten: kaptenen sover i kojen
                a.message(2, _cmd(text))
            bots.play(5)
            a.leave(2, grace=False)
        # en båt på väg till varje granne, och en till den första som lobbyn inte kvitterat
        posts, unsent = [], []
        for k, to in enumerate([*onward, *onward[:1]]):
            c = 10 + k
            enter(c)
            bots.play(5)
            n, h = a.conns[c].n, owner(keys[c])
            _end_transferred(a, n, to, random.Random(f"{key}{to}{k}"))
            for _ in range(200):                    # tills området packat båten
                bots.step()
                if post := next((p for p in a.posts.values() if p["owner"] == h), None):
                    break
            else:
                raise RuntimeError(f"{key}: båten till {to} packades aldrig")
            a.leave(c, grace=False)
            row = {"id": post["id"], "spelare": keys[c], "fran": key, "till": to, "namn": post["bag"]["name"]}
            if k < len(onward):
                a.received(post["id"])
                posts.append({**row, "post": post})
            else:
                unsent.append(row)
        bots.play(60)
        # mitt i något: en torped i vattnet om det finns något att skjuta på, skenmål, masten, en order i kön
        g = a.room.games[a.conns[1].n]
        for tr in list(g.knowledge.tracks)[:1]:
            for _ in range(2):
                a.message(1, _cmd(f"eld {tr}"))
        for text in ("skenmål", "periskopdjup", "kurs 200", "fel provets markering"):
            a.message(1, _cmd(text))
        a.message(0, _cmd("mässen"))                # före hytten: vid kortbordet, mitt i given (en senare version säger nej)
        bots.play(5)
        a.save()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    boats = []
    for c, role in enumerate(roles):
        n = a.owners.index(owner(keys[c]))
        g, seat = a.room.games[n], a.room.seats[n]
        s = g.boat.state
        boats.append({"plats": n, "spelare": keys[c], "roll": role, "lage": seat.who, "id": g.boat.id, "slut": bool(g.over),
                      "namn": g.scenario.boat_name, "x": s.x, "y": s.y, "djup": s.depth, "skrov": g.boat.sys.hull,
                      "kontakter": len(g.knowledge.tracks)})
    world = a.room.games[0].world
    plan = {"nyckel": key, "oppet": open_area(key), "epok": a.epoch, "kodens_epok": EPOCH, "platser": seats if key in passes() else BOATS,
            "varlden": world is not None, "havet_s": int(world.time), "batar": boats, "overfarter": posts, "okvitterade": unsent,
            "par": _pairs(a) if pairs else [], "markeringar": len(a.room.marks or []), "slut": world.outcome is not None}
    (out / f"{key}.plan.json").write_text(json.dumps(plan, ensure_ascii=False))


def gather(out: Path) -> None:
    """Lobbyns filer bredvid områdenas: båtarna på väg (framme för länge sedan), en hemkallad och en spärrad spelare."""
    from server.hemkallade import Recalls
    from server.overfarter import Crossings
    from server.sparrar import Bans
    from server.spelare import new_key, owner
    crossings = Crossings(out, clock=lambda: time.time() - 3600)
    plans = {p.name.split(".")[0]: json.loads(p.read_text()) for p in sorted(out.glob("*.plan.json"))}
    for plan in plans.values():
        for row in plan["overfarter"]:
            if not crossings.add(row.pop("post")):
                raise RuntimeError(f"överfarten {row['fran']}–{row['till']} gick inte att skriva")
    if _new_world() is not None:
        from server.varldslaget import WorldState
        WorldState(out, old_areas())                # som när lobbyns fil försvunnit: läget tas ur haven
    recalled, banned = new_key(), new_key()
    Recalls(out).add(owner(recalled))
    Bans(out).add("spelare", owner(banned), 86400, "provet")
    (out / "plan.json").write_text(json.dumps({"format": 1, "omraden": plans, "hemkallad": recalled, "sparrad": banned},
                                              ensure_ascii=False))


def old_areas() -> list[str]:
    """Områdena som får en fil: haven, och passen mellan dem i en version som har dem (V4)."""
    from server import omrade
    return list(omrade.WORLD_AREAS) + [k for k in passes() if k not in omrade.WORLD_AREAS]


def passes() -> tuple[str, ...]:
    """Passen i en version vars server kan öppna dem (`omrade.PASS_BOATS`)."""
    from server import omrade
    from sim import overfart
    return overfart.PASS_AREAS if hasattr(omrade, "PASS_BOATS") else ()


def legs(key: str) -> list[tuple[str, str]]:
    """Vägarna mellan områdena: ett pass har sina egna (`PASS_LEGS`), och haven räknar inte dem."""
    from sim import overfart
    return list(overfart.PASS_LEGS if key in passes() else overfart.LEGS)


# ---------------------------------------------------------------------- den nya koden: ett område
def _hello(frames, c: int) -> dict | None:
    for k, kind, text in frames:
        if k == c and kind == "o" and "hello" in (msg := json.loads(text)):
            return msg["hello"]
    return None


def _refusal(frames, c: int) -> str:
    return next((text for k, kind, text in frames if k == c and kind == "e"), "inget svar")


def _boats_moved(area, plan: dict) -> list[str]:
    """Det som inte stämmer mellan planen och området: båtarna, platserna och ägarna."""
    from server.spelare import owner
    bad = []
    for b in plan["batar"]:
        name, n = f"{b['namn']} ({b['roll']})", b["plats"]
        if n >= len(area.room.games) or area.owners[n] != owner(b["spelare"]):
            bad.append(f"{name}: har inte sin ägare kvar")
            continue
        g = area.room.games[n]
        s = g.boat.state
        if g.boat.id != b["id"] or bool(g.over) != b["slut"]:
            bad.append(f"{name}: är {g.boat.id}, slut {g.over} (var {b['id']}, slut {b['slut']})")
        elif max(abs(s.x - b["x"]), abs(s.y - b["y"]), abs(s.depth - b["djup"]), abs(g.boat.sys.hull - b["skrov"])) > 1e-6:
            bad.append(f"{name}: ligger på ({s.x:.3f}, {s.y:.3f}) {s.depth:.1f} m, låg på ({b['x']:.3f}, {b['y']:.3f}) "
                       f"{b['djup']:.1f} m")
        elif len(g.knowledge.tracks) != b["kontakter"]:
            bad.append(f"{name}: {len(g.knowledge.tracks)} kontakter i plottet, hade {b['kontakter']}")
    if plan.get("par") and (now := _pairs(area)) != plan["par"]:       # planer från före paren har inget
        bad.append(f"paren som seglar ihop är {now}, var {plan['par']}")
    return bad


def _goes_on(plan: dict) -> bool:
    """Ska världen gå vidare med den nya koden? Inte om kodens epok höjts, eller om haven inte har en gemensam värld än (V1)."""
    from sim.state import EPOCH
    return EPOCH <= plan["kodens_epok"] and bool(plan.get("varlden"))


def _new_epoch(area, ws, plan: dict, fel: list[str], varning: list[str]) -> None:
    """Världen började om: meningen bara om kodens epok höjts, eller när den gemensamma världen börjar."""
    from server.omrade import BOATS
    from server.spelare import owner
    from server.varldslaget import BEFORE
    from sim.state import EPOCH
    if _goes_on(plan):
        why = f" (platserna {plan['platser']} ⇒ {BOATS}: ett hav för färre båtar öppnas inte)" if BOATS > plan["platser"] else ""
        fel.append(f"världen började om, epok {plan['epok']} ⇒ {area.epoch}, utan att sim.state.EPOCH höjts{why}: "
                   "kaptenerna förlorar sina båtar")
        return
    varning.append("världen börjar om med meningen: " + (
        f"EPOCH {plan['kodens_epok']} ⇒ {EPOCH}" if EPOCH > plan["kodens_epok"] else "den första gemensamma världen"))
    if area.epoch != ws.number or area.epoch <= plan["epok"] or area.why != "driftsattning" or not area.store.epochs():
        fel.append(f"den nya epoken är {area.epoch} ({area.why}), arkivet {area.store.epochs()}")
    if not plan.get("varlden") and not (ws.root / BEFORE / "omraden" / area.path.name).exists():
        fel.append(f"havet från före den gemensamma världen finns inte i {BEFORE}/")
    for r in plan["okvitterade"]:                   # båten är på väg fast lobbyn aldrig kvitterade: annars får kaptenen två
        if r["id"] not in ws.crossings.posts and r["id"] not in ws.crossings.done:
            fel.append("en båt på väg som lobbyn inte kvitterat är borta när världen börjat om")
        elif ws.why(ws.crossings.posts[r["id"]]["owner"]) is not None:
            fel.append("kaptenen med en båt på väg får veta att den är borta")
    b = plan["batar"][0]
    frames = area.enter(1, b["spelare"], ended=ws.why(owner(b["spelare"])))
    if any(k == 1 and kind == "b" for k, kind, _ in frames):         # beskedet om hans patrull i den förra världen (VS1): som lobbyn, kvittera och gå in igen
        for id in list(area.taken):
            area.told(id)
        frames = area.enter(1, b["spelare"], ended=ws.why(owner(b["spelare"])))
    hello = _hello(frames, 1)
    if hello is None and plan["oppet"]:
        fel.append(f"kaptenen kom inte in i den nya världen: {_refusal(frames, 1)}")
    elif hello is not None and hello.get("epoch_end") != "driftsattning":
        fel.append("kaptenen fick inte veta att världen börjat om")


def check_area(root: Path, plan: dict, hours: float) -> dict:
    """Området ur den gamla filen i `root` (ändras), med koden här. {"fel": [...], "varning": [...], "text": …}."""
    from server import sparande
    from server.omrade import Area, area_path
    from server.overfarter import Crossings
    from server.varldslaget import WorldState
    key = plan["nyckel"]
    fel, varning, err = [], [], io.StringIO()
    text, t0 = "", time.monotonic()
    path = area_path(root, key)
    try:
        with contextlib.redirect_stderr(err):
            ws = WorldState(root, old_areas(), crossings=Crossings(root))
            area = Area(key, path, seed=77, now=0.0, world=ws.message())
            if area.epoch != plan["epok"] or area.why is not None:       # planens hav hade aldrig börjat om
                _new_epoch(area, ws, plan, fel, varning)
            else:
                _play(area, plan, hours, fel, varning)
                state = sparande.read(path)
                again = Area(key, path, seed=78, now=0.0, world=ws.message())
                if state["epoch"] != again.epoch or [g.boat.id for g in again.room.games] != \
                        [g.boat.id for g in area.room.games]:
                    fel.append("området gick inte att läsa igen efter att den nya koden sparat det")
                world = area.room.games[0].world
                text = f"epok {area.epoch}, {len(plan['batar'])} båtar kvar, spelat {(world.time - plan['havet_s']) / 3600:.1f} h"
            if open_area(key) != plan["oppet"]:
                varning.append("öppet för nya spelare" if open_area(key) else "inte längre öppet för nya spelare")
    except Exception:
        tb = traceback.format_exc().splitlines()
        fel.append("undantag: " + tb[-1])
        fel += ["  " + line.strip() for line in tb[-7:-1]]
    for line in dict.fromkeys(err.getvalue().splitlines()):
        if ERROR_LINE.search(line):
            fel.append(f"serverns logg: {line[:300]}")
    return {"omrade": key, "fel": fel, "varning": varning, "text": text, "s": round(time.monotonic() - t0, 1)}


def _play(area, plan: dict, hours: float, fel: list[str], varning: list[str]) -> None:
    from server.spelare import new_key
    sys.path.insert(1, str(ROOT / "kalibrering"))
    from varldsorakel import WorldOrakel
    fel += _boats_moved(area, plan)
    world = area.room.games[0].world
    if int(world.time) != plan["havet_s"]:
        fel.append(f"havets tid är {world.time} s, var {plan['havet_s']} s")
    if len(area.room.marks or []) != plan["markeringar"]:
        fel.append("markeringarna (`fel`) är inte kvar")
    lost = {r["id"] for r in plan["okvitterade"]} - set(area.posts)
    if lost:
        fel.append(f"{len(lost)} båt på väg som lobbyn inte kvitterat är borta ur filen")
    if fel:
        return
    for c, b in enumerate(plan["batar"]):
        frames = area.enter(c, b["spelare"])
        hello = _hello(frames, c)
        if hello is None:
            fel.append(f"{b['namn']} ({b['roll']}): kaptenen kom inte in: {_refusal(frames, c)}")
        elif (hello["new_boat"] and not b["slut"]) or hello.get("epoch_end") or hello["epoch"] != plan["epok"]:
            fel.append(f"{b['namn']} ({b['roll']}): kaptenen fick en ny båt eller en ny epok")
    if open_area(area.key):
        frames = area.enter(50, new_key())
        if _hello(frames, 50) is None:
            fel.append(f"en ny spelare kom inte in: {_refusal(frames, 50)}")
    if fel:
        return
    orakel = WorldOrakel(area.room)
    if 50 in area.conns:                            # den nya spelaren gick in nyss; de andra var redan i havet
        orakel.entered(area.conns[50].n)
    known = list(area.room.games)
    bots = Captains(area)

    def after() -> None:
        for n, g in enumerate(area.room.games):
            if n == len(known):                     # en plats till, åt en medbåt
                known.append(None)
            if known[n] is not g:                   # en ny båt på platsen
                known[n] = g
                orakel.attach(n)
        orakel.after_step()

    bots.play(min(hours, ALL_ABOARD_H) * 3600, after)
    for c in list(area.conns)[2:]:                  # sedan två kaptener; de andra går till starpom och vila
        area.leave(c, grace=False)
    bots.play(max(0.0, hours - ALL_ABOARD_H) * 3600, after)
    sent = {json.loads(text)["id"] for _, kind, text in bots.frames if kind == "f"}
    for r in plan["okvitterade"]:
        if r["id"] not in sent:
            fel.append(f"båten på väg till {r['till']} skickades inte till lobbyn igen")
    if area.epoch != plan["epok"]:
        fel.append(f"världen började om medan den spelades (epok {area.epoch})")
    if world.time < plan["havet_s"] + hours * 3600 - 60 and world.outcome is None:
        varning.append(f"alla kaptenerna lämnade havet efter {(world.time - plan['havet_s']) / 3600:.1f} h")
    fel += [f"oraklet: {a['typ']} {a['båt'] or ''} {a['klocka']}: {a['text'][:200]}" for a in orakel.larm]
    orakel.larm = []
    orakel.boat_larm()
    for typ, n in {a["typ"]: sum(b["typ"] == a["typ"] for b in orakel.larm) for a in orakel.larm}.items():
        first = next(a for a in orakel.larm if a["typ"] == typ)
        (fel if typ == "undantag" else varning).append(
            f"oraklet per båt: {typ} {n}, först {first['båt']} {first['klocka']}: {first['text'][:120]}")
    for c in list(area.conns):
        area.leave(c)
    area.save()


# ---------------------------------------------------------------------- den nya koden: lobbyn
class Lobby:
    """Den riktiga servern (`python -m server`) på 127.0.0.1 med datamappen `root`."""

    def __init__(self, root: Path) -> None:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.root = root
        self.lines: list[str] = []
        self._ip = 0
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "server", "--port", str(self.port), "--alla-origin", "--data", str(root)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        for line in self.proc.stdout:
            self.lines.append(line.rstrip())

    def get(self, what: str) -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/k114/{what}", timeout=10) as r:
            return json.loads(r.read())

    def wait_up(self) -> bool:
        end = time.monotonic() + REPLY_S
        while time.monotonic() < end and self.proc.poll() is None:
            try:
                self.get("halsa")
                return True
            except OSError:
                time.sleep(0.1)
        return False

    @contextlib.contextmanager
    def captain(self, area: str, player: str):
        """En kapten går in: (anslutningen, det första avgörande svaret, `{"hello": …}` eller `{"error": …}`). Var och en har
        sin egen adress, som genom Caddy, så att gränserna per adress inte räknar dem ihop."""
        from websockets.exceptions import ConnectionClosed
        from websockets.sync.client import connect
        self._ip += 1
        with connect(f"ws://127.0.0.1:{self.port}/k114", open_timeout=10, max_size=None, max_queue=None,
                     additional_headers={"X-Forwarded-For": f"10.9.{self._ip // 250}.{self._ip % 250 + 1}"}) as ws:
            ws.send(json.dumps({"op": "enter", "area": area, "player": player}))
            answer = {"error": f"inget svar på {REPLY_S:.0f} s"}
            end = time.monotonic() + REPLY_S
            try:
                while (left := end - time.monotonic()) > 0:
                    msg = json.loads(ws.recv(timeout=left))
                    if msg.get("overfart", {}).get("vantar"):
                        answer = {"error": "båten väntar vid kanten: " + msg["overfart"]["rader"][-1]}
                        break
                    if "hello" in msg or "error" in msg:
                        answer = msg
                        break
            except TimeoutError:
                pass
            except ConnectionClosed as e:
                answer = {"error": f"anslutningen stängdes utan svar ({e})"}
            yield ws, answer

    def close(self) -> int | None:
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(40)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
                return None
        self._reader.join(5)
        return self.proc.returncode


# svaren som betyder att något gick sönder, inte att lobbyn sade nej
BROKEN = ("felaktigt meddelande", "inget svar", "anslutningen stängdes", "området stängdes")


def _kept(root: Path, key: str, data: bytes) -> bool:
    """Ett borttaget områdes fil är orörd: på sin plats, eller i arkivet (hamnen efter H2, `server/hamnen.py`)."""
    from server.omrade import area_path
    path = area_path(root, key)
    files = [path, *path.parent.glob(f"arkiv/{key}-*/**/*")]
    return any(f.is_file() and f.read_bytes() == data for f in files)


def check_lobby(root: Path, plan: dict) -> dict:
    """Servern med alla de gamla filerna, och kaptenerna över websocket."""
    from server.hemkallade import Recalls
    from server.omrade import area_path, world_areas
    from server.spelare import owner
    fel, varning, t0 = [], [], time.monotonic()
    areas = plan["omraden"]
    now = (*world_areas(), *passes())
    # inte över websocket: svaret till en hemkallad är för långt för stängningens ram, och servern skriver ett undantag i loggen
    if Recalls(root).wait_until(owner(plan["hemkallad"])) is None or Recalls(root).wait_until(owner(plan["sparrad"])):
        fel.append("de hemkallade gick inte att läsa ur den gamla filen")
    gone = [k for k in areas if k not in now]
    before = {k: area_path(root, k).read_bytes() for k in gone}
    came = 0
    srv = Lobby(root)
    try:
        if not srv.wait_up():
            fel.append("servern startade inte med de gamla filerna")
        else:
            came = _visit(srv, plan, gone, fel, varning)
            srv.get("halsa")
    except Exception as e:
        fel.append(f"undantag: {type(e).__name__}: {e}")
    finally:
        code = srv.close()
    if code is None:
        fel.append("servern stängde inte på SIGTERM")
    for k, data in before.items():
        if not _kept(root, k, data):
            fel.append(f"{k}: filen för området som inte finns längre är ändrad eller borta")
    fel += [f"serverns logg: {line[:300]}" for line in dict.fromkeys(srv.lines) if ERROR_LINE.search(line)]
    return {"omrade": "lobbyn", "fel": fel, "varning": varning, "s": round(time.monotonic() - t0, 1), "borta": gone,
            "text": f"{came} kaptener inne, {sum(len(a['overfarter']) for a in areas.values())} båtar på väg"}


def _new_boat(srv: Lobby, player: str, fel: list[str], who: str) -> str | None:
    """Kaptenen går in i det första öppna området; dess nyckel, eller None (fel)."""
    from server.omrade import world_areas
    answers = []
    for area in (k for k in world_areas() if open_area(k)):
        with srv.captain(area, player) as (_, answer):
            if "hello" in answer:
                return answer["hello"]["area"]
            answers.append(f"{area}: {answer['error']}")
    fel.append(f"{who} sitter fast: kommer inte in i något öppet område ({'; '.join(answers)})")
    return None


def _visit(srv: Lobby, plan: dict, gone: list[str], fel: list[str], varning: list[str]) -> int:
    """Kaptenerna går in; hur många som kom in. En kapten per område är kvar hela tiden, så att processerna går."""
    areas, came = plan["omraden"], 0
    status = {r["nyckel"]: r for r in srv.get("omraden")["omraden"]}
    with contextlib.ExitStack() as aboard:
        for key, a in areas.items():
            if key in gone:
                continue
            same = _goes_on(a)
            row = status.get(key, {})
            if key in passes():                 # aldrig i menyns lista (V4)
                if row:
                    fel.append(f"{key}: passet står i menyns lista")
            elif (row.get("epok") != a["epok"] or row.get("borjar_om") is not None) if same else row.get("epok", 0) <= a["epok"]:
                fel.append(f"{key}: menyn visar epok {row.get('epok')}, börjar om {row.get('borjar_om')!r} (var epok {a['epok']})")
            for k, b in enumerate(a["batar"]):
                who = f"{key}: {b['namn']} ({b['roll']})"
                with contextlib.ExitStack() as visit:
                    ws, answer = (visit if k else aboard).enter_context(srv.captain(key, b["spelare"]))
                    h = answer.get("hello")
                    if h is None:
                        if same or answer["error"].startswith(BROKEN) or open_area(key):
                            fel.append(f"{who} kom inte in: {answer['error']}")
                        continue
                    if same and (h["area"] != key or h["new_boat"] or h.get("epoch_end") or h["epoch"] != a["epok"]):
                        fel.append(f"{who} fick inte sin båt: {h['area']}, epok {h['epoch']}, ny båt {h['new_boat']}")
                        continue
                    ws.send(_cmd("läget"))
                    if "push" not in json.loads(ws.recv(timeout=REPLY_S)):
                        fel.append(f"{who} fick inget svar på sin order")
                    came += 1
        rows = [r for a in areas.values() for r in a["overfarter"]]
        came += sum(_crossing(srv, r, gone, fel, varning) for r in rows)
        for key in gone:                            # efter båtarna på väg: de nya båtarna kan fylla ett område
            for b in areas[key]["batar"]:
                came += _left_behind(srv, key, b, fel)
            varning.append(f"{key} finns inte längre: filen är orörd, och kaptenerna med en båt där får en ny båt")
            if n := len(areas[key]["okvitterade"]):
                varning.append(f"{key}: {n} båt på väg därifrån som den gamla lobbyn aldrig kvitterade är borta (bara i filen)")
        # kvittenserna från områdenas processer, och båtarna som den gamla lobbyn inte hann kvittera
        on_the_way = {r["id"] for r in rows if not {r["fran"], r["till"]} & set(gone)}
        unsent = {r["id"] for a in areas.values() for r in a["okvitterade"]
                  if r["fran"] not in gone and r["till"] not in gone and _goes_on(a)}
        end = time.monotonic() + REPLY_S
        while time.monotonic() < end:
            left = {p["id"] for p in json.loads((Path(plan["mapp"]) / "overfarter.json").read_text())["overfarter"]}
            if not left & on_the_way and unsent <= left:
                break
            time.sleep(0.2)
        else:
            if left & on_the_way:
                fel.append(f"{len(left & on_the_way)} överfarter står kvar i lobbyns fil fast båten är framme")
            if unsent - left:
                fel.append(f"{len(unsent - left)} okvitterade båtar på väg kom aldrig till lobbyn")
        with srv.captain(next(k for k in status if open_area(k)), plan["sparrad"]) as (_, answer):
            if "error" not in answer or answer["error"].startswith(BROKEN):
                fel.append(f"spelaren som är spärrad i den gamla filen: {str(answer)[:80]}")
    return came


def _left_behind(srv: Lobby, key: str, b: dict, fel: list[str]) -> bool:
    """Kaptenen har sin båt i ett område som inte finns längre: ett riktigt svar, och en ny båt i ett öppet område."""
    who = f"{key} (finns inte längre): {b['namn']} ({b['roll']})"
    with srv.captain(key, b["spelare"]) as (_, answer):
        if "hello" in answer:
            return True
    if answer["error"].startswith(BROKEN):
        fel.append(f"{who}: lobbyn svarade {answer['error']!r}")
    return _new_boat(srv, b["spelare"], fel, who) is not None


def _crossing(srv: Lobby, r: dict, gone: list[str], fel: list[str], varning: list[str]) -> bool:
    """Båten på väg kommer fram. Går vägen till eller från ett område som inte finns längre räcker det att kaptenen inte
    fastnar (en varning om båten är borta)."""
    who = f"{r['namn']} på väg {r['fran']} ⇒ {r['till']}"
    with srv.captain(r["till"], r["spelare"]) as (_, answer):
        h = answer.get("hello")
    if h is not None and h["area"] == r["till"] and h["new_boat"] and _arrived(srv, r):
        return True
    if r["fran"] not in gone and r["till"] not in gone:
        fel.append(f"{who} kom inte fram: {answer.get('error', h and h['area'])}")
        return False
    if h is None and answer["error"].startswith(BROKEN):
        fel.append(f"{who}: lobbyn svarade {answer['error']!r}")
    area = h["area"] if h is not None else _new_boat(srv, r["spelare"], fel, who)
    if area is not None:
        varning.append(f"{who} är borta: kaptenen får en ny båt i {area}")
    return area is not None


def _arrived(srv: Lobby, r: dict) -> bool:
    """Har lobbyn fått kvittensen på att båten är inne? (Den kommer före hälsningen.)"""
    end = time.monotonic() + 3
    while time.monotonic() < end:
        if r["id"] in json.loads((srv.root / "overfarter.json").read_text())["framme"]:
            return True
        time.sleep(0.1)
    return False


# ---------------------------------------------------------------------- provet
def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True)


def deployed() -> str:
    """Commiten som `pages.yml` senast skickade till servern: den senaste körningen vars steg Skicka gick bra (också om sidan sedan
    inte publicerades). Commiten står i körningens namn (`run-name`): `headSha` är main när körningen startade, och kan vara nyare än
    den testade; körningarna före U1 har bara den."""
    def gh(*args: str):
        try:
            r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True)
        except FileNotFoundError:
            raise CannotRun("gh saknas: ange den utlagda commiten med --fran") from None
        if r.returncode:
            raise CannotRun(f"gh {' '.join(args[:2])}: {r.stderr.strip()} (ange den utlagda commiten med --fran)")
        return json.loads(r.stdout)
    for run in gh("run", "list", "--workflow", "pages.yml", "--branch", "main", "--status", "completed", "-L", "30",
                  "--json", "databaseId,headSha,displayTitle"):
        jobs = gh("run", "view", str(run["databaseId"]), "--json", "jobs")["jobs"]
        steps = [s for j in jobs if j["name"] == "server" for s in j.get("steps", [])]
        if any(s["name"] == "Skicka" and s["conclusion"] == "success" for s in steps):
            m = re.search(r"\b[0-9a-f]{40}\b", run["displayTitle"])
            return m[0] if m else run["headSha"]
    raise CannotRun("ingen utläggning av servern bland de 30 senaste körningarna av pages.yml: ange --fran")


def unpack(ref: str, to: Path) -> str:
    """Commiten `ref` uppackad i `to`; hela dess nummer. Hämtas från origin om den saknas (en grund utcheckning i Actions)."""
    r = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if r.returncode:
        git("fetch", "--quiet", "--depth", "1", "origin", ref)
        r = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if r.returncode:
        raise CannotRun(f"commiten {ref} finns inte (hela numret behövs om den ska hämtas från origin)")
    sha = r.stdout.decode().strip()
    tar = git("archive", "--format=tar", sha, "sim", "server", "kalibrering")
    if tar.returncode:
        raise CannotRun(f"git archive {sha[:9]}: {tar.stderr.decode().strip()}")
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(to, filter="data")
    return sha


def run_self(script: Path, cwd: Path, *args: str, python: str | None = None) -> str:
    """Skriptet i en egen process med koden i `cwd` (`-P`: skriptets egen mapp kommer aldrig före den); `python`: en annan än den här."""
    env = {**os.environ, "PYTHONPATH": str(cwd), "PYTHONHASHSEED": "0"}
    p = subprocess.Popen([python or sys.executable, "-P", str(script), *args], cwd=cwd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    _running.add(p)
    try:
        out, err = p.communicate(timeout=STEP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        p.terminate()                               # lobbyns prov stänger sin server på SIGTERM
        p.communicate()
        raise RuntimeError(f"inte klart på {STEP_TIMEOUT_S} s") from None
    finally:
        _running.discard(p)
    if p.returncode:
        raise RuntimeError("\n".join(err.strip().splitlines()[-12:]) or f"felkod {p.returncode}")
    return out


_running: set[subprocess.Popen] = set()


def _stop(*_) -> None:
    """SIGTERM: delprocesserna först, så att varken de eller lobbyns server blir kvar."""
    for p in list(_running):
        p.terminate()
    raise SystemExit(2)


def build_old(ref: str, tmp: Path, minutes: float, only: list[str] | None, own: bool = False,
              python: str | None = None) -> tuple[str, dict]:
    """Filerna från den gamla versionen i `tmp/data`, skrivna under `python`; commiten och planen."""
    code, data = tmp / "kod", tmp / "data"
    code.mkdir()
    data.mkdir()
    sha = unpack(ref, code)
    script = code / SELF if (code / SELF).exists() and not own else ROOT / SELF
    try:
        keys = [k for k in json.loads(run_self(script, code, "--omraden", python=python)) if not only or k in only]
        if not keys:
            raise RuntimeError(f"inget av områdena {only} finns i den versionen")
        with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
            list(ex.map(lambda k: run_self(script, code, "--bygg", k, "--mapp", str(data), "--gammal", str(minutes), python=python), keys))
        run_self(script, code, "--samla", "--mapp", str(data), python=python)
    except RuntimeError as e:
        raise CannotRun(f"de gamla filerna gick inte att bygga med {sha[:9]}:\n{e}") from None
    return sha, json.loads((data / "plan.json").read_text())


def _check_in_process(key: str, data: Path, tmp: Path, hours: float) -> dict:
    """`check_area` eller `check_lobby` i en egen process, på en egen kopia av filerna."""
    copy = tmp / f"prov-{key}"
    shutil.copytree(data, copy)
    t0 = time.monotonic()
    try:
        return json.loads(run_self(ROOT / SELF, ROOT, "--prova", key, "--mapp", str(copy), "--timmar", str(hours))
                          .splitlines()[-1])
    except (RuntimeError, ValueError, IndexError) as e:
        return {"omrade": key, "fel": [f"provet föll: {e}"], "varning": [], "text": "", "s": round(time.monotonic() - t0, 1)}


def report(row: dict) -> None:
    ok = "FEL" if row["fel"] else "ok"
    print(f"{ok:4}{row['omrade']:10} {row['s']:5.1f} s  {row['text']}", flush=True)
    for x in row["fel"]:
        print(f"      fel: {x}")
    for x in row["varning"]:
        print(f"      varning: {x}")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Provar att den nya koden läser sparfilerna från den utlagda versionen (docs/SERVER.md § 5)")
    p.add_argument("--fran", metavar="COMMIT", help="den utlagda versionen (standard: den pages.yml senast lade ut, med gh)")
    p.add_argument("--timmar", type=float, default=1.0, help="så länge spelas varje område vidare (spelets tid, standard 1; Actions kör 3)")
    p.add_argument("--egen", action="store_true", help="bygg de gamla filerna med den här kopians skript: nya lägen att pröva "
                   "(kaptenen i mässen och kojen) i en version som hade dem")
    p.add_argument("--python-gammal", metavar="PYTHON", help="tolken som bygger de gamla filerna, när servern går på en annan Python "
                   "än den här (en egen miljö: docs/SERVER.md § 5)")
    p.add_argument("--gammal", type=float, default=30.0, help="så många spelminuter har den gamla versionen gått (standard 30)")
    p.add_argument("--omrade", action="append", help="bara det området (flera gånger går)")
    p.add_argument("--behall", action="store_true", help="låt filerna ligga kvar, och skriv var")
    for flag in ("--bygg", "--prova", "--mapp"):    # delprocesserna
        p.add_argument(flag, help=argparse.SUPPRESS)
    for flag in ("--samla", "--omraden"):
        p.add_argument(flag, action="store_true", help=argparse.SUPPRESS)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if argv is None:
        signal.signal(signal.SIGTERM, _stop)
    if args.omraden:
        print(json.dumps(old_areas()))
        return 0
    if args.bygg:
        build(args.bygg, Path(args.mapp), args.gammal)
        return 0
    if args.samla:
        gather(Path(args.mapp))
        return 0
    if args.prova:
        root = Path(args.mapp)
        plan = {**json.loads((root / "plan.json").read_text()), "mapp": str(root)}
        row = check_lobby(root, plan) if args.prova == "lobbyn" else check_area(root, plan["omraden"][args.prova], args.timmar)
        print(json.dumps(row, ensure_ascii=False))
        return 0
    t0 = time.monotonic()
    tmp = Path(tempfile.mkdtemp(prefix="k114-"))
    try:
        ref = args.fran or deployed()
        sha, plan = build_old(ref, tmp, args.gammal, args.omrade, args.egen, args.python_gammal)
        from_new = run_self(ROOT / SELF, ROOT, "--omraden")
        keys = [k for k in plan["omraden"] if k in json.loads(from_new)]
        print(f"sparfilerna från {sha[:9]} ({', '.join(plan['omraden'])}), byggda på {time.monotonic() - t0:.0f} s, "
              f"läses med koden i {ROOT}", flush=True)
        with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
            jobs = [ex.submit(_check_in_process, k, tmp / "data", tmp, args.timmar) for k in [*keys, "lobbyn"]]
            rows = [j.result() for j in jobs]
        for row in rows:
            report(row)
        bad = [r["omrade"] for r in rows if r["fel"]]
        print(f"{'PROVET FÖLL: ' + ', '.join(bad) + '. Lägg inte ut.' if bad else 'De gamla sparfilerna går att läsa.'} "
              f"({time.monotonic() - t0:.0f} s)")
        return 1 if bad else 0
    except (CannotRun, RuntimeError) as e:
        print(f"provet gick inte att köra: {e}", file=sys.stderr)
        return 2
    finally:
        if args.behall:
            print(f"filerna: {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if not any(a in ("--bygg", "--samla") for a in sys.argv[1:]) and "PYTHONPATH" not in os.environ:
        sys.path.insert(0, str(ROOT))               # repots rot
    sys.exit(main())
