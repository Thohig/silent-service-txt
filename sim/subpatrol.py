"""Andra ubåtar i området (sanning, M3b 3.12): B-36 och en amerikansk jaktubåt på egen patrull, efter kalendern.

Kalendern (`area.Calendar`, händelserna "ubåt", `area.SubPatrol`) säger när en ubåt kommer in i området och hur länge
den stannar; `SubFleet` lägger ut den (på väg in eller redan i sin ruta, efter hur länge sedan den gick in) och tar
bort den när den gått ut ur området långt från båtarna. Ingen läggs ut för en viss båt.

- **B-36** (`foxtrot.Foxtrot`, `FoxtrotAI`; i Norska havet, 7.4, är det B-94: namnet är `area.SubPatrol.name`): sovjetisk, neutral för torpedrummet. Snorklar in i rutan och ut igen
  (`FoxtrotAI.transit_kn`), smyger på batteriet i rutan och snorklar var 80–120:e minut. Staben meddelar var den
  patrullerar när den gått in (`campaign.FriendlySub`): sänks den är patrullen slut (neutralt fartyg).
- **Jaktubåten** (`PatrolSSN`, en `arctic.SubmarineAI` med rutan i stället för drivstationen): amerikansk, tystare än
  vi och med bättre sonar. Hör den oss följer och dokumenterar den (`roe` "observe", som i Arktis) högst
  `TRAIL_MAX_S`, bryter sedan och lyssnar inte efter oss på `DEAF_S`; att den har oss höjer beredskapen som när en
  jagare har oss (`campaign.WorldTheatre._seen`). Den skjuter bara med skäl (`SubFleet.step`): i krig när
  vi sänkt ett fartyg i området (`campaign.WorldTheatre._ssn_weapons_free`), och alltid när den hört oss skjuta
  (`provoked`). I fred aldrig utan att vi skjutit först.

**B-36 hålls nere** (som B-59 och B-36 i oktober 1962): snorklar den inom `SNORKEL_RADAR_NM` från en jagare som
patrullerar (patrullen, eskorten, ankarplatsens vakt; inte jaktgrupperna) kan jagarens radar se snorkeln (`SNORKEL_P`,
efter avståndet), och flyget inom `AIR_RADAR_NM` leder dit den närmaste lediga jagaren. Jagaren går dit, söker och pingar,
får kontakt nära (`HOLD_CONTACT_NM`) och fäller övningsladdningar med undervattenstelefonens signal att gå upp
(insatsreglerna "signal" medan den håller B-36, `HoldDown`; skarpa igen när den släpper). B-36 går djupt och
snorklar inte förrän jagaren släppt (`HOLD_S`, sedan `HIDE_AFTER_S`). Laddningarna skadar bara våra båtar (som
alla laddningar, `weapons._step_charges`): det är pingarna, signalerna och detonationerna i fjärran vi hör. Datumet
på B-36 är jagarens `held_datum`: med det har den inte oss (`World._hunting_us`), hur nära B-36 vi än är, och
beredskapen stiger inte av det. Får jagaren själv en av våra båtar (ett eget datum: pingar, utkik, pejling) släpper
den B-36 och jagar oss med skarpa regler. Staben säger det vid nästa tillfälle när jagaren hållit B-36 `HELD_NEWS_S`
(`news`, `HeldNews`, telegrammet `campaign.HELD_TEXT`).

Sonar och plottet klassar dem som i duellen (`submarine`, `foxtrot`; ubåt i undervattensläge, q = 30 i TMA).
"""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Any

from dataclasses import dataclass

from .arctic import US_SUB_BASE, DriftStation, EnemySub, SubDatum, SubmarineAI
from .enemy import Datum, DestroyerAI
from .foxtrot import TRANSIT_KN as FOXTROT_TRANSIT_KN
from .foxtrot import Foxtrot, FoxtrotAI
from .geo import bearing_to, distance
from .ship import ShipState

if TYPE_CHECKING:
    from .area import SubPatrol
    from .world import World

SSN_PATROL_KN = 5.0             # i rutan: tyst, lyssnar
SSN_TRANSIT_KN = 12.0           # in i och ut ur området
SSN_DEPTH_M = 150.0
SSN_MAX_KN = 25                 # Skipjack: fortare än Skate i duellen, inte fortare än vi (28 kn)
SSN_LEG_NM = 3.0                # nästa punkt i rutan minst så långt bort
TRAIL_MAX_S = 90 * 60           # följer och dokumenterar så länge (utan skäl att skjuta) …
DEAF_S = 60 * 60                # … och lyssnar sedan inte efter oss så länge (återgår till sin patrull)
SHADOW_NM = (2.0, 3.0)          # jaktubåten som följt en båt på överfarten (7.7): så långt akter om den vid inträdet …
SHADOW_BOX_NM = 6.0             # … rutan den söker i om den tappar båten …
SHADOW_STAY_S = 6 * 3600        # … och så länge
OUT_NM = 5.0                    # utanför området så här långt (och långt från båtarna): borta
REMOVE_NM = 12.0
# B-36 hålls nere
SNORKEL_RADAR_NM = 8.0          # jagarens radar ser snorkeln högst så här långt …
SNORKEL_P = 0.3                 # … med den här sannolikheten per prövning (var 10:e s) nära, linjärt mot 0 vid gränsen
AIR_RADAR_NM = 15.0             # flygets radar ser snorkeln så här långt (samma sannolikhet) …
AIR_VECTOR_NM = 40.0            # … och leder dit den närmaste lediga jagaren inom så här långt
HOLD_S = 90 * 60                # jagaren håller B-36 så länge …
HIDE_AFTER_S = 30 * 60          # … och B-36 ligger djupt och snorklar inte så länge till
HOLD_CONTACT_NM = 1.5           # pingarna når B-36 på djupet så här långt (kontakt med sannolikheten nedan)
HOLD_CONTACT_P = 0.5
HOLD_FIX_SIGMA_NM = 1.0         # radarfixet på snorkeln (jagaren går dit)
HELD_NEWS_S = 10 * 60           # staben får veta det när jagaren hållit B-36 så länge (inte en som släpps genast)
HELD_AGAIN_S = 6 * 3600        # i världen: hålls samma båt nere igen inom så lång tid säger staben inget nytt


@dataclass
class HoldDown:
    """En jagare som håller B-36 nere: dess insatsregler före (återställs när den släpper) och till när; sedan när,
    var B-36 snorklade, och om staben fått veta det."""
    b36: FoxtrotAI
    dd: DestroyerAI
    roe: str
    until: int
    fix: tuple[float, float]
    t0: int = 0
    at: tuple[float, float] = (0.0, 0.0)
    told: bool = False


@dataclass(frozen=True)
class HeldNews:
    """Att B-36 (`name`: båten i det här området) hållits nere (för staben): var och när."""
    vessel_id: str
    x: float
    y: float
    t: int
    name: str = "B-36"


class PatrolSSN(SubmarineAI):
    """En amerikansk jaktubåt som patrullerar en ruta (se modulens text)."""

    def __init__(self, vessel: EnemySub, rng: random.Random, box: tuple[float, float, float, float],
                 until: int, exit: tuple[float, float]):
        x0, y0, x1, y1 = box
        super().__init__(vessel, rng, DriftStation("PAT", (x0 + x1) / 2, (y0 + y1) / 2))
        self.box = box
        self.until = until
        self.exit = exit
        self.state = "patrol"
        self.target: tuple[float, float] | None = None
        self.trail_t: int | None = None         # följer oss sedan dess (utan skäl att skjuta)
        self.deaf_until = -1
        self.provoked = False                   # har hört oss skjuta

    def leaving(self, now: int) -> bool:
        return now >= self.until

    def _inside(self) -> bool:
        s = self.vessel.state
        x0, y0, x1, y1 = self.box
        return x0 <= s.x <= x1 and y0 <= s.y <= y1

    def _listen(self, world: World) -> None:
        if world.time < self.deaf_until or (self.leaving(world.time) and self.roe != "attack"):
            return
        super()._listen(world)

    def step(self, world: World) -> None:
        if self.vessel.sunk:
            return
        super().step(world)
        now = world.time
        if self.state != "trail":
            self.trail_t = None
            return
        if self.trail_t is None:
            self.trail_t = now
        if self.roe != "attack" and (now - self.trail_t >= TRAIL_MAX_S or self.leaving(now)):
            # dokumenterat: bryter och går tillbaka till sin patrull
            self.state, self.datum, self.datums, self.trail_t = "patrol", None, [], None
            self.deaf_until = now + DEAF_S
            self._heard_for = 0
            world.mission["us_sub_broke_off"] = world.mission.get("us_sub_broke_off", 0) + 1

    def _patrol(self, world: World, now: int) -> None:
        s = self.vessel.state
        s.order_depth(SSN_DEPTH_M)
        if self.leaving(now):
            s.order_speed(SSN_TRANSIT_KN)
            s.order_course(bearing_to(s.x, s.y, *self.exit))
            return
        if not self._inside():
            x0, y0, x1, y1 = self.box
            s.order_speed(SSN_TRANSIT_KN)
            s.order_course(bearing_to(s.x, s.y, (x0 + x1) / 2, (y0 + y1) / 2))
            self.target = None
            return
        if self.target is None or distance(s.x, s.y, *self.target) < 0.3:
            x0, y0, x1, y1 = self.box
            for _ in range(10):
                t = (self.rng.uniform(x0, x1), self.rng.uniform(y0, y1))
                if distance(s.x, s.y, *t) >= SSN_LEG_NM:
                    break
            self.target = t
        s.order_speed(SSN_PATROL_KN)
        s.order_course(bearing_to(s.x, s.y, *self.target))


class SubFleet:
    """Ubåtarna i området efter kalendern (se modulens text)."""

    _held_told: dict[str, int] = {}             # när staben senast berättat att båten hålls nere (klassvärde: äldre sparfiler)

    def __init__(self) -> None:
        self.n = 0
        self.ais: list[Any] = []                # FoxtrotAI eller PatrolSSN, i området eller på väg ut
        self.holds: list[HoldDown] = []
        self.news: list[HeldNews] = []          # för staben (campaign tar dem)

    def enter(self, world: World, ev, sp: SubPatrol) -> Any | None:
        """Lägg ut händelsens ubåt: på väg in från `sp.entry` eller i sin ruta, efter hur länge sedan den gick in.
        None: dess tid i området är redan slut."""
        now = world.time
        until = ev.t + ev.stay_s
        if until <= now:
            return None
        rng = random.Random(ev.seed)
        x0, y0, x1, y1 = sp.box
        ex, ey = sp.entry
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        kn = FOXTROT_TRANSIT_KN if sp.kind == "foxtrot" else SSN_TRANSIT_KN
        run = kn * max(0, now - ev.t) / 3600.0
        f = min(1.0, run / max(0.1, distance(ex, ey, cx, cy)))
        if f < 1.0 and not (x0 <= ex + (cx - ex) * f <= x1 and y0 <= ey + (cy - ey) * f <= y1):
            x, y = ex + (cx - ex) * f, ey + (cy - ey) * f           # på väg in
        else:
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)         # i rutan
        course = bearing_to(x, y, cx, cy) if (x, y) != (cx, cy) else rng.uniform(0, 360)
        ai_rng = random.Random(rng.random())
        self.n += 1
        if sp.kind == "foxtrot":
            v = Foxtrot(f"B36-{self.n}", x, y, course)
            ai = FoxtrotAI(v, ai_rng, sp.box, now)
            ai.transit_kn, ai.until, ai.exit = FOXTROT_TRANSIT_KN, until, sp.entry
            ai.name = sp.name
        else:
            v = EnemySub(f"SSN-{self.n}", ShipState(x=x, y=y, course=course, speed=SSN_PATROL_KN, depth=SSN_DEPTH_M,
                                                     turn_rate=1.5, accel=0.05, max_speed=SSN_MAX_KN, max_depth=300),
                         base=US_SUB_BASE)
            ai = PatrolSSN(v, ai_rng, sp.box, until, sp.entry)
        world.contacts.append(v)
        world.ais.append(ai)
        self.ais.append(ai)
        world.mission.setdefault("world_subs", []).append({"kind": sp.kind, "t": now, "until": until})
        return ai

    def shadow(self, world: World, boat, rng: random.Random) -> PatrolSSN | None:
        """En jaktubåt som följt båten på överfarten (7.7): akter om den, i dess spår. None: ingen plats i vattnet."""
        o, size = boat.state, world.size_nm
        for _ in range(12):
            r, a = rng.uniform(*SHADOW_NM), math.radians(o.course + 180 + rng.uniform(-25, 25))
            x, y = o.x + r * math.sin(a), o.y + r * math.cos(a)
            sb = world.env.seabed
            if sb is None or sb.depth_at(x, y) > SSN_DEPTH_M + 20:
                break
        else:
            return None
        self.n += 1
        v = EnemySub(f"SSN-{self.n}", ShipState(x=x, y=y, course=o.course, speed=SSN_PATROL_KN, depth=SSN_DEPTH_M,
                                                turn_rate=1.5, accel=0.05, max_speed=SSN_MAX_KN, max_depth=300),
                     base=US_SUB_BASE)
        box = (max(0.0, o.x - SHADOW_BOX_NM), max(0.0, o.y - SHADOW_BOX_NM),
               min(size, o.x + SHADOW_BOX_NM), min(size, o.y + SHADOW_BOX_NM))
        ai = PatrolSSN(v, random.Random(rng.random()), box, world.time + SHADOW_STAY_S, (x, y))
        ai.state, ai.datum = "trail", SubDatum(o.x, o.y, o.depth, 0.5, world.time)
        ai.datums = [ai.datum]
        world.contacts.append(v)
        world.ais.append(ai)
        self.ais.append(ai)
        return ai

    def step(self, world: World, attack: bool, destroyers: list[DestroyerAI] = (), aircraft=None) -> None:
        """Jaktubåtarnas insatsregler (`attack`: krig och något sänkt; annars bara om de hört oss skjuta), B-36 som
        hålls nere av `destroyers` (de som patrullerar), och de som gått ut ur området långt från båtarna tas bort (ett
        vrak ligger kvar)."""
        self._holds(world, destroyers, aircraft)
        size = world.size_nm
        for ai in list(self.ais):
            v, s = ai.vessel, ai.vessel.state
            if v.sunk:
                self.ais.remove(ai)
                continue
            if isinstance(ai, PatrolSSN):
                if ai.roe == "evade":           # den hörde oss skjuta (`SubmarineAI._listen`)
                    ai.provoked = True
                ai.roe = "attack" if attack or ai.provoked else "observe"
            out = not (-OUT_NM <= s.x <= size + OUT_NM and -OUT_NM <= s.y <= size + OUT_NM)
            if ai.leaving(world.time) and out and \
                    all(distance(b.state.x, b.state.y, s.x, s.y) > REMOVE_NM for b in world.boats):
                self.ais.remove(ai)
                if v in world.contacts:
                    world.contacts.remove(v)
                if ai in world.ais:
                    world.ais.remove(ai)

    def _holds(self, world: World, destroyers, aircraft) -> None:
        now = world.time
        for h in list(self.holds):
            dd, b = h.dd, h.b36
            # jagaren har själv fått en av våra båtar: datumet på B-36 (`held_datum`) räknas inte (`_hunting_us`)
            ours = any(world._hunting_us(dd, boat=boat) for boat in world.boats)
            if dd.vessel.sunk or b.vessel.sunk or now >= h.until or ours:
                self.holds.remove(h)
                dd.roe, dd.held_datum = h.roe, None
                if not ours and not dd.vessel.sunk:
                    dd.datum, dd.state = None, "patrol"
                continue
            ds, bs = dd.vessel.state, b.vessel.state
            if distance(ds.x, ds.y, bs.x, bs.y) < HOLD_CONTACT_NM:
                if b.rng.random() < HOLD_CONTACT_P:         # pingarna når B-36
                    dd.datum = Datum(bs.x + b.rng.gauss(0, 0.03), bs.y + b.rng.gauss(0, 0.03),
                                     max(15.0, bs.depth + b.rng.gauss(0, 30)), 0.08, now)
                    dd.held_datum = dd.datum
                    dd.last_contact_t = now
            elif dd.datum is None or distance(ds.x, ds.y, *h.fix) > HOLD_CONTACT_NM:
                dd.datum = Datum(*h.fix, 50.0, HOLD_FIX_SIGMA_NM, now)     # på väg till radarfixet
                dd.held_datum = dd.datum
                dd.state = "prosecute"
            if not h.told and now - h.t0 >= HELD_NEWS_S:
                h.told = True
                if world.epoch is None or now - self._held_told.get(b.vessel.id, -10**9) >= HELD_AGAIN_S:
                    self._held_told = {**self._held_told, b.vessel.id: now}
                    self.news.append(HeldNews(b.vessel.id, *h.at, h.t0, b.name))
                world.mission["b36_held"] = world.mission.get("b36_held", 0) + 1
        held = {id(h.b36) for h in self.holds}
        busy = {id(h.dd) for h in self.holds}
        for b in self.friendly():
            bs = b.vessel.state
            if id(b) in held or not b.vessel.snorkel_up:
                continue
            free = [dd for dd in destroyers if id(dd) not in busy and not dd.vessel.sunk and dd.state == "patrol"
                    and dd.datum is None]
            spotter = None
            for dd in free:
                ds = dd.vessel.state
                r = distance(ds.x, ds.y, bs.x, bs.y)
                if r < SNORKEL_RADAR_NM and b.rng.random() < SNORKEL_P * (1.0 - r / SNORKEL_RADAR_NM):
                    spotter = dd
                    break
            if spotter is None and aircraft is not None and not aircraft.vessel.gone and aircraft.state == "search":
                ps = aircraft.vessel.state
                r = distance(ps.x, ps.y, bs.x, bs.y)
                if r < AIR_RADAR_NM and b.rng.random() < SNORKEL_P * (1.0 - r / AIR_RADAR_NM):
                    near = [(distance(dd.vessel.state.x, dd.vessel.state.y, bs.x, bs.y), i) for i, dd in enumerate(free)]
                    near = [x for x in near if x[0] < AIR_VECTOR_NM]
                    if near:
                        spotter = free[min(near)[1]]
                        world.mission["b36_air"] = world.mission.get("b36_air", 0) + 1
            if spotter is None:
                continue
            dd = spotter
            fix = (bs.x + b.rng.gauss(0, 0.3), bs.y + b.rng.gauss(0, 0.3))
            self.holds.append(HoldDown(b, dd, dd.roe, now + HOLD_S, fix, now, (bs.x, bs.y)))
            busy.add(id(dd))
            dd.roe = "signal"
            dd.start_hunt(*fix, 50.0, HOLD_FIX_SIGMA_NM, t=now)
            dd.held_datum = dd.datum
            b.hide_until = now + HOLD_S + HIDE_AFTER_S

    def friendly(self) -> list[Any]:
        """B-36 i området (för stabens telegram)."""
        return [ai for ai in self.ais if isinstance(ai, FoxtrotAI) and not ai.vessel.sunk]
