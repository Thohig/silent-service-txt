"""Lägesbyggaren: en felsökningsfråga på en rad. Ställer upp ett läge, kör det framåt och skriver det man frågar om.

Ingång (en av):
  --scenario NYCKEL [--seed N] [--batar N]   ett scenario (också `karibien`; med --batar > 1 världspatrullen med
                                             N båtar i samma hav, som servern; rummen i `sim.scenario.ROOMS` också)
  --sparfil FIL                              `Game.to_state` (.json) eller ett områdes fil från servern
                                             (`omraden/<nyckel>.json.gz`, `server/sparande.py`)
  --fil LAGE.json                            allt nedan som JSON: {"scenario": "konvoj-kort", "seed": 5,
                                             "andringar": ["…"], "kor": "20m", "par": ["B1-DD9"], …}; argumenten
                                             på raden går före filen
Ändringar (-a, flera gånger; i tur och ordning, efter uppvärmningen):
  B2 = 2 nm 000 från B1, djup 120            placera en båt eller kontakt (sanningen, genast): `R nm [i] BBB från
                                             ENHET`, `x X y Y`, `kurs N`, `fart N`, `djup N`, `mot ENHET`
  +jagare DD9 = 3 nm 045 från B1, mot B1, fart 12, jakt B1, skarp
                                             ny kontakt med scenariernas AI: jagare, handel, fiske, foxtrot, ubåt
                                             (amerikansk jaktubåt); `jakt [ENHET]` jagaren har oss, `skarp` skarpa
                                             insatsregler, `tyst` lyssnar bara i patrull, `passiv` ingen AI
  B1 > kurs 180                              order till båten genom besättningen (`Game.command`), också `ja`
  5m B1 > djup 200                           … vid en tid räknad från körningens början (alla ändringar kan ha tid)
  bort H3 / rensa                            ta bort en kontakt / alla kontakter (spawnarna lägger ut nya)
  upplägg konvoj B1                          ett scenarios styrkor runt båten i världen (`sim/scenario/varldsupplagg.py`;
                                             båten får vara utelämnad): konvoj, styrkan, karantän, jagade,
                                             ankarplatsen, polaris, packisen, duellen, svansen
  sjö 5 / klocka 22:30 / vakna B3            sjögången (fast), klockan vid start (bara scenario), väck en vilande båt
                                             (`vakna alla`: ett områdes fil från servern har alla båtar i vila)
Körning och utskrift:
  --kor 20m        så länge (s, m, h: `90`, `90s`, `20m`, `1h30m`)
  --utan-uppvarmning   hoppa över vakten före kaptenen (korta varianter)
  --ja             ja-boten: ja 20 s efter varje förslag, alla båtar
  --bara B1,B2     rapporter bara från de båtarna; --tyst inga rapporter
  --par B1-B2      sanningen: avstånd, bäring, djup och fart mellan enheterna (flera: B1-B2,B1-DD9)
  --var 5m         … och plottet var 5:e minut (annars vid start och slut)
  --plott B1       båtens plott (`Knowledge.tracks`) med sanningen bredvid, i slutet (och med --var); `alla`
  --oversikt B1    översikten i text i slutet; --sjokort B1 sjökortets märken
  --spara FIL      läget efteråt (.json, .json.gz; ett områdes fil sparas som område); --sanning [FIL] sanningsloggen

Exempel (kalibrering/README.md, Lägesbyggaren):
  uv run python kalibrering/lage.py --scenario karibien --batar 2 -a "B2 = 2 nm 000 från B1" --kor 20m \\
      --par B1-B2 --var 5m --plott alla
Verktyget läser sanningen och kunskapen (som botarna); spelet ändras bara genom det som finns.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import argparse
import json
import math
import random
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

KINDS = {"jagare": "destroyer", "handel": "merchant", "fiske": "fishing", "foxtrot": "foxtrot", "ubåt": "submarine",
         "ubat": "submarine"}


class LageError(ValueError):
    """En ändring eller ett argument som inte går att förstå (eller använda i läget)."""


# ---------------------------------------------------------------------- tolkningen
def parse_time(text: str | int | float) -> int:
    """`90`, `90s`, `20m`, `1h30m`, `1,5h` ⇒ sekunder."""
    if isinstance(text, (int, float)):
        return int(text)
    s = text.strip().lower().replace(",", ".").lstrip("@")
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return int(float(s))
    parts = re.findall(r"(\d+(?:\.\d+)?)\s*([hms])", s)
    if not parts or re.sub(r"\d+(?:\.\d+)?\s*[hms]", "", s).strip():
        raise LageError(f"förstår inte tiden {text!r} (t.ex. 90, 90s, 20m, 1h30m)")
    return int(sum(float(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in parts))


@dataclass
class Place:
    """Var och hur en enhet ska ligga. Allt är valfritt; det som saknas står kvar."""
    rel: tuple[float, float, str] | None = None     # (avstånd nm, bäring, från enhet)
    xy: tuple[float, float] | None = None
    course: float | None = None
    toward: str | None = None                       # kurs mot enheten
    speed: float | None = None
    depth: float | None = None
    hunt: str | None = None                         # jagaren har den här (tom sträng: närmaste båt)
    lethal: bool = False
    quiet: bool = False
    passive: bool = False


@dataclass
class Change:
    op: str                     # place, new, order, remove, clear, sea, clock, wake, setup
    t: int = 0                  # sekunder efter körningens början
    unit: str = ""
    kind: str = ""              # för new: spelets slag (destroyer …)
    place: Place = field(default_factory=Place)
    text: str = ""              # order
    value: Any = None
    source: str = ""


_NUM = r"-?\d+(?:[.,]\d+)?"


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def parse_place(text: str, new: bool = False) -> Place:
    p = Place()
    s = text.strip()
    m = re.search(rf"({_NUM})\s*nm\s+(?:i\s+)?(\d{{1,3}}(?:[.,]\d+)?)\s*°?\s+från\s+(\S+?)(?=[,\s]|$)", s,
                  re.IGNORECASE)
    if m:
        p.rel = (_num(m.group(1)), _num(m.group(2)) % 360, m.group(3).upper())
        s = s[:m.start()] + s[m.end():]
    m = re.search(rf"\bx\s+({_NUM})\s*,?\s*y\s+({_NUM})", s, re.IGNORECASE)
    if m:
        p.xy = (_num(m.group(1)), _num(m.group(2)))
        s = s[:m.start()] + s[m.end():]
    tokens = [t for t in re.split(r"[,\s]+", s) if t]
    i = 0
    while i < len(tokens):
        w = tokens[i].lower()
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if w in ("kurs", "fart", "djup") and nxt is not None and re.fullmatch(_NUM, nxt):
            setattr(p, {"kurs": "course", "fart": "speed", "djup": "depth"}[w], _num(nxt))
            i += 2
        elif w == "mot" and nxt is not None:
            p.toward = nxt.upper()
            i += 2
        elif new and w == "jakt":
            if nxt is not None and re.fullmatch(r"[A-Za-zÅÄÖåäö]+\d*[-\w]*", nxt) and \
                    nxt.lower() not in ("skarp", "tyst", "passiv", "kurs", "fart", "djup", "mot"):
                p.hunt = nxt.upper()
                i += 2
            else:
                p.hunt = ""
                i += 1
        elif new and w in ("skarp", "tyst", "passiv"):
            setattr(p, {"skarp": "lethal", "tyst": "quiet", "passiv": "passive"}[w], True)
            i += 1
        else:
            raise LageError(f"förstår inte {tokens[i]!r} i {text!r}")
    if p.course is not None:
        p.course %= 360
    return p


def parse_change(text: str) -> Change:
    """En ändring som text (se modulens beskrivning) ⇒ `Change`."""
    src = text.strip()
    s = src
    t = 0
    # en tid först: `5m`, `1h30m`, `@300` (ett tal utan enhet bara med @)
    m = re.match(r"(@\d+(?:[.,]\d+)?|@?(?:\d+(?:[.,]\d+)?[hms])+)\s+(?=\S)", s)
    if m:
        t = parse_time(m.group(1))
        s = s[m.end():]
    low = s.lower()
    if m2 := re.fullmatch(r"(\S+)\s*>\s*(.+)", s):
        return Change("order", t, unit=m2.group(1).upper(), text=m2.group(2).strip(), source=src)
    if m2 := re.fullmatch(r"\+\s*(\S+)\s+(\S+)\s*=\s*(.+)", s):
        word = m2.group(1).lower()
        if word not in KINDS:
            raise LageError(f"okänt slag {m2.group(1)!r}, välj bland: {', '.join(k for k in KINDS if k != 'ubat')}")
        return Change("new", t, unit=m2.group(2).upper(), kind=KINDS[word],
                      place=parse_place(m2.group(3), new=True), source=src)
    if m2 := re.fullmatch(r"(\S+)\s*=\s*(.+)", s):
        return Change("place", t, unit=m2.group(1).upper(), place=parse_place(m2.group(2)), source=src)
    if m2 := re.fullmatch(r"bort\s+(\S+)", low):
        return Change("remove", t, unit=m2.group(1).upper(), source=src)
    if low == "rensa":
        return Change("clear", t, source=src)
    if m2 := re.fullmatch(r"sj[öo](?:gång)?\s+(\d)", low):
        return Change("sea", t, value=int(m2.group(1)), source=src)
    if m2 := re.fullmatch(r"klocka\s+(\d{1,2})[:.](\d{2})", low):
        if t:
            raise LageError("klockan sätts bara vid start")
        return Change("clock", 0, value=int(m2.group(1)) * 3600 + int(m2.group(2)) * 60, source=src)
    if m2 := re.fullmatch(r"vakna\s+(\S+)", low):
        return Change("wake", t, unit=m2.group(1).upper(), source=src)
    if m2 := re.fullmatch(r"upplägg\s+(\S+)(?:\s+(\S+))?", low):
        return Change("setup", t, unit=(m2.group(2) or "B1").upper(), text=m2.group(1), source=src)
    raise LageError(f"förstår inte ändringen {text!r}")


# ---------------------------------------------------------------------- läget
class Lage:
    """Havet och båtarnas spel, med namnen B1 … för båtarna."""

    def __init__(self, games: list, area_state: dict | None = None, seed: int = 0) -> None:
        self.games = games
        self.sea = games[0].sea
        self.world = self.sea.world
        self.area_state = area_state          # ett områdes fil: resten av den, för `spara`
        self.seed = seed
        self.reports: list[tuple[int, int, Any]] = []     # (båt, tid, rapport)

    # enheterna
    def boat_index(self, name: str) -> int | None:
        n = name.upper()
        if m := re.fullmatch(r"B(\d+)", n):
            k = int(m.group(1)) - 1
            return k if 0 <= k < len(self.games) else None
        for k, g in enumerate(self.games):
            if g.boat.id.upper() == n:
                return k
        return None

    def unit(self, name: str):
        k = self.boat_index(name)
        if k is not None:
            return self.games[k].boat
        for v in self.world.contacts:
            if v.id.upper() == name.upper():
                return v
        known = [f"B{k + 1}" for k in range(len(self.games))] + [v.id for v in self.world.contacts if not v.sunk]
        raise LageError(f"ingen enhet {name!r}; det finns: {', '.join(known[:40])}")

    def name_of(self, vessel) -> str:
        for k, g in enumerate(self.games):
            if g.boat is vessel or g.boat.id == getattr(vessel, "id", None):
                return f"B{k + 1}"
        return vessel.id

    # ändringarna
    def apply(self, ch: Change) -> str:
        """Gör ändringen; en rad om vad som gjordes."""
        if ch.op == "order":
            k = self.boat_index(ch.unit)
            if k is None:
                raise LageError(f"{ch.unit}: order går bara till båtarna (B1 …)")
            self.games[k].command(ch.text)
            return f"B{k + 1} > {ch.text}"
        if ch.op == "place":
            v = self.unit(ch.unit)
            self._place(v, ch.place)
            return f"{self.name_of(v)} = {self._where(v)}"
        if ch.op == "new":
            v = self._new(ch)
            word = next(w for w, k in KINDS.items() if k == v.kind)
            return f"+{word} {v.id} = {self._where(v)}"
        if ch.op == "remove":
            v = self.unit(ch.unit)
            if self.boat_index(ch.unit) is not None:
                raise LageError("en båt går inte att ta bort")
            self._remove(v)
            return f"bort {v.id}"
        if ch.op == "clear":
            n = len(self.world.contacts)
            for v in list(self.world.contacts):
                self._remove(v)
            return f"rensa: {n} kontakter borta"
        if ch.op == "sea":
            env = self.world.env
            env.sea_state = ch.value
            if env.weather is not None:
                env.weather.lo = env.weather.hi = ch.value
                env.weather.trend = ()
            return f"sjö {ch.value} (fast)"
        if ch.op == "wake":
            ks = list(self.sea.resting) if ch.unit == "ALLA" else [self.boat_index(ch.unit)]
            if not ks or any(k is None or k not in self.sea.resting for k in ks):
                raise LageError(f"{ch.unit} vilar inte")
            for k in ks:
                self.sea.wake(k, fresh=self.games[k].now == 0, stay=True)
            return "vakna " + ", ".join(f"B{k + 1}" for k in ks)
        if ch.op == "setup":
            return self._setup(ch)
        if ch.op == "clock":
            raise LageError("klockan sätts när läget byggs (bara ur ett scenario)")
        raise LageError(ch.op)

    def _setup(self, ch: Change) -> str:
        """Ett scenarios upplägg i världen runt båten (9.1)."""
        from sim.campaign import WorldTheatre
        from sim.scenario import varldsupplagg as vu
        k = self.boat_index(ch.unit)
        if k is None:
            raise LageError(f"{ch.unit}: ett upplägg läggs runt en båt (B1 …)")
        if ch.text not in vu.SETUPS:
            raise LageError(f"inget upplägg {ch.text!r}; det finns: {', '.join(vu.SETUPS)}")
        th = next((s for s in self.world.spawners if isinstance(s, WorldTheatre)), None)
        if th is None:
            raise LageError("uppläggen finns bara i världen (karibien, clyde-varld, barents-varld, norska-varld)")
        boat = self.games[k].boat
        if (why := vu.refusal(th, self.world, boat, ch.text)) is not None:
            raise LageError(f"upplägget {ch.text} går inte runt B{k + 1} nu: {why}")
        task = vu.lay_out(th, self.world, boat, ch.text)
        if task is None:
            return f"upplägg {ch.text}: ryms inte runt B{k + 1}, inget utlagt"
        return f"upplägg {ch.text} runt B{k + 1}: " + "; ".join(f"{v.id} ({v.kind}) {self._where(v)}" for v in task.vessels)

    def _xy(self, p: Place, v) -> tuple[float, float]:
        if p.rel is not None:
            r, b, ref = p.rel
            o = self.unit(ref).state
            return o.x + r * math.sin(math.radians(b)), o.y + r * math.cos(math.radians(b))
        if p.xy is not None:
            return p.xy
        return v.state.x, v.state.y

    def _place(self, v, p: Place) -> None:
        from sim.events import Relocated
        from sim.geo import bearing_to
        s = v.state
        x, y = self._xy(p, v)
        dx, dy = x - s.x, y - s.y
        s.x, s.y = x, y
        if p.toward is not None:
            o = self.unit(p.toward).state
            p.course = bearing_to(x, y, o.x, o.y)
        if p.course is not None:
            s.course = s.ordered_course = p.course % 360
        if p.speed is not None:
            s.speed = s.ordered_speed = p.speed
        if p.depth is not None:
            s.depth = s.ordered_depth = p.depth
        k = self.boat_index(getattr(v, "id", ""))
        if k is not None and self.games[k].boat is v and (dx or dy):
            g = self.games[k]
            g.bus.publish(Relocated(g.now, dx, dy))     # egna instrument: besticket följer med (som ur vilan)

    def _new(self, ch: Change):
        from sim.entities import Vessel
        from sim.geo import bearing_to
        from sim.ship import ShipState
        if any(v.id.upper() == ch.unit for v in self.world.contacts) or self.boat_index(ch.unit) is not None:
            raise LageError(f"{ch.unit} finns redan")
        p, w = ch.place, self.world
        ref = self.games[0].boat
        x, y = self._xy(p, ref)
        if p.toward is not None:
            o = self.unit(p.toward).state
            p.course = bearing_to(x, y, o.x, o.y)
        course = p.course if p.course is not None else 0.0
        rng = random.Random(f"lage:{self.seed}:{ch.unit}")
        kind = ch.kind
        ai = None
        if kind == "destroyer":
            from sim.enemy import DestroyerAI
            v = Vessel(ch.unit, "destroyer", ShipState(x=x, y=y, course=course, speed=p.speed if p.speed is not None
                                                       else 12.0, turn_rate=2.0, accel=0.3, max_speed=32),
                       side="enemy", has_radar=True)
            if not p.passive:
                ai = DestroyerAI(v, random.Random(rng.random()), area=w.size_nm, patrol_speed=v.state.speed or 12.0,
                                 box=(x - 5, y - 5, x + 5, y + 5))
                ai.quiet_patrol = p.quiet
                if p.lethal:
                    ai.roe = "lethal"
                if p.hunt is not None:
                    tgt = self.unit(p.hunt).state if p.hunt else w.nearest_boat(x, y).state
                    ai.start_hunt(tgt.x, tgt.y, tgt.depth, 0.3, t=w.time, contact=True)
        elif kind in ("merchant", "fishing"):
            from sim.traffic import MerchantAI
            sp = p.speed if p.speed is not None else (10.0 if kind == "merchant" else 4.0)
            v = Vessel(ch.unit, kind, ShipState(x=x, y=y, course=course, speed=sp, turn_rate=0.5, accel=0.03,
                                                max_speed=16), side="neutral")
            if not p.passive:
                far = (x + 200 * math.sin(math.radians(course)), y + 200 * math.cos(math.radians(course)))
                ai = MerchantAI(v, random.Random(rng.random()), far, (x, y), False, sp)
        elif kind == "foxtrot":
            from sim.foxtrot import Foxtrot, FoxtrotAI
            v = Foxtrot(ch.unit, x, y, course)
            if p.speed is not None:
                v.state.speed = v.state.ordered_speed = p.speed
            if not p.passive:
                ai = FoxtrotAI(v, random.Random(rng.random()), (x - 3, y - 3, x + 3, y + 3), w.time)
        elif kind == "submarine":
            from sim.arctic import EnemySub
            from sim.subpatrol import SSN_DEPTH_M, SSN_MAX_KN, SSN_PATROL_KN, PatrolSSN
            v = EnemySub(ch.unit, ShipState(x=x, y=y, course=course, speed=p.speed if p.speed is not None
                                            else SSN_PATROL_KN, depth=SSN_DEPTH_M, turn_rate=1.5, accel=0.05,
                                            max_speed=SSN_MAX_KN, max_depth=300))
            if not p.passive:
                ai = PatrolSSN(v, random.Random(rng.random()), (x - 4, y - 4, x + 4, y + 4), 10**9, (x, y))
        else:
            raise LageError(kind)
        if p.depth is not None:
            v.state.depth = v.state.ordered_depth = p.depth
        w.contacts.append(v)
        if ai is not None:
            w.ais.append(ai)
        return v

    def _remove(self, v) -> None:
        w = self.world
        if v in w.contacts:
            w.contacts.remove(v)
        w.ais[:] = [a for a in w.ais if getattr(a, "vessel", None) is not v]

    def _where(self, v) -> str:
        from sim.fmt import fmt_course
        s = v.state
        return f"x {s.x:.2f} y {s.y:.2f}, kurs {fmt_course(s.course)}, fart {s.speed:.1f}, djup {s.depth:.0f}"

    # utskrifterna
    def truth_line(self, a: str, b: str) -> str:
        from sim.fmt import fmt_course
        from sim.geo import bearing_to, distance
        va, vb = self.unit(a), self.unit(b)
        sa, sb = va.state, vb.state
        r = distance(sa.x, sa.y, sb.x, sb.y)
        brg = bearing_to(sa.x, sa.y, sb.x, sb.y)
        return (f"{a}-{b}: {r:.2f} nm i {fmt_course(brg)} | {a} k {fmt_course(sa.course)} {sa.speed:.1f} kn "
                f"{sa.depth:.0f} m | {b} k {fmt_course(sb.course)} {sb.speed:.1f} kn {sb.depth:.0f} m"
                + (" (sjunken)" if getattr(vb, "sunk", False) else ""))

    def plot_lines(self, k: int) -> list[str]:
        from sim.fmt import fmt_course
        from sim.geo import distance
        from sim.stations.sonar_room import SonarRoom
        g = self.games[k]
        try:
            sensor = g.station(SonarRoom).sensor
        except KeyError:
            sensor = None
        others = list(self.world.contacts) + [b for b in self.world.all_boats if b is not g.boat]
        id_of = {sensor.designation_of(v.id): v for v in others} if sensor else {}
        o = g.boat.state
        out = []
        for tr in sorted(g.knowledge.tracks.values(), key=lambda t: (len(t.designation), t.designation)):
            sol = tr.solution
            v = id_of.get(tr.designation)
            line = f"{tr.designation:6s} {tr.classification} ({tr.class_quality.label})" \
                   f"{'' if tr.held else ' tappad'}"
            if sol is not None:
                line += (f" | {sol.range_nm:.1f}±{sol.range_sigma:.1f} nm i {fmt_course(sol.bearing)}, "
                         f"k {fmt_course(sol.course)} {sol.speed:.0f} kn, {sol.quality.label}"
                         f" ({g.now - sol.t} s)")
            elif tr.observations:
                line += f" | bäring {fmt_course(tr.observations[-1].bearing)} ({g.now - tr.observations[-1].t} s)"
            if v is not None:
                vs = v.state
                line += (f" || sant: {self.name_of(v)} {v.kind} {distance(o.x, o.y, vs.x, vs.y):.1f} nm, "
                         f"k {fmt_course(vs.course)} {vs.speed:.0f} kn{' sjunken' if getattr(v, 'sunk', False) else ''}")
            out.append(line)
        return out or ["(plottet är tomt)"]

    def overview_lines(self, k: int) -> list[str]:
        from sim.fmt import fmt_course
        from sim.overview import ContactRow
        ov = self.games[k].overview()
        out = [f"översikten {ov.clock}"]
        for r in ov.contacts:
            assert isinstance(r, ContactRow)
            sol = (f" {r.range_nm:.1f} nm k {fmt_course(r.course)} {r.speed:.0f} kn ({r.quality.label})"
                   if r.range_nm is not None and r.quality is not None else "")
            out.append(f"  {r.designation:6s} {r.kind:8s} {r.classification} i {fmt_course(r.bearing)}"
                       f" ({r.bearing_age_s} s){sol}{'' if r.held else ' tappad'}")
        for ln in ov.lines:
            out.append(f"  [{ln.panel}] {ln.label}: {ln.text}" + ("" if ln.state == "ok" else f" ({ln.state})"))
        return out

    def chart_lines(self, k: int) -> list[str]:
        from sim.chart import Mark, Note
        from sim.fmt import fmt_course
        from sim.geo import bearing_to, distance
        cv = self.games[k].chart()
        ox, oy = cv.own
        out = [f"sjökortet {cv.clock} {cv.area_name}, eget bestick x {ox:.2f} y {oy:.2f}"]
        for it in cv.items:
            if isinstance(it, Mark) and it.label:
                out.append(f"  {it.label:10s} {it.symbol} {distance(ox, oy, it.x, it.y):5.1f} nm i "
                           f"{fmt_course(bearing_to(ox, oy, it.x, it.y))}"
                           + (f" ({it.quality.label})" if it.quality is not None else ""))
        for n in cv.notes:
            out.append(f"  not: {n.text}")
        return out

    def save(self, path: Path) -> None:
        from server import sparande
        state = self.sea.to_state()
        if self.area_state is not None:
            state = {**self.area_state, "sea": state}
        if path.suffix == ".gz":
            sparande.write(path, state)
        else:
            path.write_text(json.dumps(state, separators=(",", ":")))


# ---------------------------------------------------------------------- bygga
def build(scenario: str | None = None, seed: int = 1, boats: int = 1, save_file: str | None = None,
          warmup: bool = True, clock: int | None = None) -> Lage:
    from sim.game import Game
    from sim.sea import Sea
    if save_file:
        if clock is not None:
            raise LageError("klockan går inte att sätta i en sparfil")
        from server import sparande
        raw = sparande.read(Path(save_file))
        area = None
        if isinstance(raw, dict) and "sea" in raw and "seats" in raw:     # ett område från servern
            from server.omrade import migrate
            area = migrate(raw)
            raw = area["sea"]
        sea = Sea.from_state(raw)
        return Lage(sea.games, area_state=area, seed=area["seed"] if area else seed)
    if not scenario:
        raise LageError("ange --scenario eller --sparfil")
    from sim.scenario import ROOMS, build_scenario
    rng = random.Random(seed)
    if scenario in ROOMS:
        from sim.scenario import build_room
        scs = build_room(scenario, rng)
    elif boats > 1:
        from sim.area import AREAS
        from sim.scenario.varld import world_patrol_room
        key = "karibien" if scenario in ("karibien", "varld", "värld") else scenario
        if key not in AREAS:
            raise LageError(f"flera båtar finns bara i världen ({', '.join(AREAS)}), inte i {scenario!r}")
        scs = world_patrol_room(rng, AREAS[key], boats=boats)
    else:
        try:
            from sim.scenario.varld import WORLD_SCENARIOS, build_world
            scs = [build_world(scenario, rng) if scenario in WORLD_SCENARIOS else build_scenario(scenario, rng)]
        except KeyError as e:
            raise LageError(str(e.args[0])) from None
    for sc in scs:
        if not warmup:
            sc.warmup = None
        if clock is not None:
            sc.start_clock = clock
            sc.world.env.clock_start = clock
    sea = Sea(scs[0].world)
    return Lage([Game(sc, seed=seed, sea=sea) for sc in scs], seed=seed)


# ---------------------------------------------------------------------- köra
def run(lage: Lage, seconds: int, changes: list[Change], *, yes: bool = False, only: set[int] | None = None,
        quiet: bool = False, pairs: list[tuple[str, str]] = (), every: int | None = None, plots: list[int] = (),
        out=print) -> None:
    from sim.events import ReportDelivered
    games = lage.games
    multi = len(games) > 1
    t0 = lage.world.time
    due: dict[int, list[int]] = {k: [] for k in range(len(games))}

    def prefix(k: int, t: int) -> str:
        rel = t - t0
        return f"{'B' + str(k + 1) + ' ' if multi else ''}{games[k].clock_str(t)} +{rel // 60:02d}:{rel % 60:02d}"

    class Listener:          # en liten klass (inte en lambda): spelet kan sparas efteråt
        def __init__(self, k: int) -> None:
            self.k = k

        def __call__(self, e) -> None:
            g = games[self.k]
            lage.reports.append((self.k, g.now, e.report))
            if yes and e.report.kind == "suggest":
                due[self.k].append(g.now + 20)
            if quiet or (only is not None and self.k not in only):
                return
            r = e.report
            out(f"{prefix(self.k, g.now)} {r.speaker + ': ' if r.speaker else ''}{r.text}")
            if r.table:
                if r.table_header:
                    out("      " + " | ".join(r.table_header))
                for row in r.table:
                    out("      " + " | ".join(row))

    listeners = [Listener(k) for k in range(len(games))]
    for k, g in enumerate(games):
        g.bus.subscribe(ReportDelivered, listeners[k])

    def snapshot(label: str) -> None:
        if not pairs and not plots:
            return
        out(f"--- {label} {games[0].clock_str()} +{(lage.world.time - t0) // 60} min")
        for a, b in pairs:
            out("  sant " + lage.truth_line(a, b))
        for k in plots:
            out(f"  plottet B{k + 1}:")
            for ln in lage.plot_lines(k):
                out("    " + ln)

    pending = sorted((c for c in changes if c.t > 0), key=lambda c: c.t)
    snapshot("start")
    try:
        for step in range(1, seconds + 1):
            while pending and pending[0].t <= step - 1:
                c = pending.pop(0)
                out(f"{prefix(0, lage.world.time)} ÄNDRING {lage.apply(c)}")
            if all(g.over or k in lage.sea.resting for k, g in enumerate(games)):
                out("(alla båtar är klara eller vilar: väck dem med -a \"vakna B1\" eller \"vakna alla\")")
                break
            for k, g in enumerate(games):
                if not g.over and k not in lage.sea.resting:
                    g.tick()
            for k, g in enumerate(games):
                if due[k] and g.now >= due[k][0]:
                    due[k].pop(0)
                    if g.active_suggestion():
                        g.command("ja")
            if every and step % every == 0 and step < seconds:
                snapshot("läget")
    finally:
        for k, g in enumerate(games):       # spelet ska gå att spara efteråt (en prenumeration är ett fält)
            g.bus.unsubscribe(ReportDelivered, listeners[k])
    snapshot("slut")
    for k, g in enumerate(games):
        if g.over or g.world.outcome:
            out(f"B{k + 1}: slut ({g.world.boat_outcome(g.boat.id) or g.world.outcome})")


# ---------------------------------------------------------------------- raden
def _boats_arg(lage: Lage, text: str | list | None) -> list[int]:
    if not text:
        return []
    items = text if isinstance(text, list) else text.split(",")
    if any(str(i).lower() == "alla" for i in items):
        return list(range(len(lage.games)))
    out = []
    for i in items:
        k = lage.boat_index(str(i).strip())
        if k is None:
            raise LageError(f"ingen båt {i!r}")
        out.append(k)
    return out


def _pairs_arg(text: str | list | None) -> list[tuple[str, str]]:
    if not text:
        return []
    items = text if isinstance(text, list) else text.split(",")
    out = []
    for i in items:
        a, sep, b = str(i).strip().partition("-")
        if not sep or not a or not b:
            raise LageError(f"ett par skrivs A-B, inte {i!r}")
        out.append((a.upper(), b.upper()))
    return out


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lage.py", description="Lägesbyggaren (se filens början).")
    p.add_argument("--fil")
    p.add_argument("--scenario")
    p.add_argument("--seed", type=int)
    p.add_argument("--batar", type=int)
    p.add_argument("--sparfil")
    p.add_argument("--utan-uppvarmning", action="store_true", default=None)
    p.add_argument("-a", "--andring", action="append", default=None)
    p.add_argument("--kor")
    p.add_argument("--ja", action="store_true", default=None)
    p.add_argument("--bara")
    p.add_argument("--tyst", action="store_true", default=None)
    p.add_argument("--par")
    p.add_argument("--var")
    p.add_argument("--plott")
    p.add_argument("--oversikt")
    p.add_argument("--sjokort")
    p.add_argument("--spara")
    p.add_argument("--sanning", nargs="?", const="logs/truth-lage.log")
    return p


def options(argv: list[str]) -> dict[str, Any]:
    """Argumenten (och `--fil`) som en dict; raden går före filen."""
    ns = vars(parser().parse_args(argv))
    opts: dict[str, Any] = {}
    if ns.get("fil"):
        data = json.loads(Path(ns["fil"]).read_text())
        aliases = {"andringar": "andring", "ändringar": "andring", "kör": "kor", "båtar": "batar",
                   "översikt": "oversikt", "sjökort": "sjokort", "uppvarmning": None}
        for key, val in data.items():
            if key == "uppvarmning":
                opts["utan_uppvarmning"] = not val
                continue
            opts[aliases.get(key, key).replace("-", "_")] = val
    for key, val in ns.items():
        if val is not None and key != "fil":
            opts[key] = val
    return opts


def main(argv: list[str] | None = None, out=print) -> Lage:
    o = options(sys.argv[1:] if argv is None else argv)
    changes = [parse_change(c) for c in o.get("andring") or []]
    clock = next((c.value for c in changes if c.op == "clock"), None)
    lage = build(o.get("scenario"), int(o.get("seed") or 1), int(o.get("batar") or 1), o.get("sparfil"),
                 warmup=not o.get("utan_uppvarmning"), clock=clock)
    w = lage.world
    names = ", ".join(f"B{k + 1}={g.boat.id}" + (" (vilar)" if k in lage.sea.resting else "")
                      + (" (slut)" if g.over else "") for k, g in enumerate(lage.games))
    seed = f"frö {lage.seed}" if o.get("scenario") or lage.area_state else "sparfil"
    out(f"läget: {o.get('scenario') or o.get('sparfil')}, {seed}, {lage.games[0].clock_str()}, "
        f"t={w.time} s, sjö {w.env.sea_state}; {names}; {len(w.contacts)} kontakter")
    for c in changes:
        if c.op != "clock" and c.t == 0:
            out(f"ÄNDRING {lage.apply(c)}")
    if o.get("sanning"):
        from sim.truthlog import TruthLog
        lage.sea.truth_log = TruthLog(o["sanning"])
        for g in lage.games:
            g.truth_log = lage.sea.truth_log
        out(f"sanningsloggen: {o['sanning']}")
    seconds = parse_time(o.get("kor") or 0)
    run(lage, seconds, [c for c in changes if c.t > 0], yes=bool(o.get("ja")),
        only=set(_boats_arg(lage, o.get("bara"))) or None, quiet=bool(o.get("tyst")),
        pairs=_pairs_arg(o.get("par")), every=parse_time(o["var"]) if o.get("var") else None,
        plots=_boats_arg(lage, o.get("plott")), out=out)
    for k in _boats_arg(lage, o.get("oversikt")):
        out(f"B{k + 1}:")
        for ln in lage.overview_lines(k):
            out(ln)
    for k in _boats_arg(lage, o.get("sjokort")):
        out(f"B{k + 1}:")
        for ln in lage.chart_lines(k):
            out(ln)
    if lage.sea.truth_log is not None:
        lage.sea.truth_log.close()
        lage.sea.truth_log = None
        for g in lage.games:
            g.truth_log = None
    if o.get("spara"):
        lage.save(Path(o["spara"]))
        out(f"sparat: {o['spara']}")
    return lage


if __name__ == "__main__":
    try:
        main()
    except LageError as e:
        print(f"lage.py: {e}", file=sys.stderr)
        sys.exit(2)
