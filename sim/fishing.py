"""Fiskeflottan (sanning): trålare på bankerna och en sovjetisk spaningstrålare. docs/system/hav.md, Fisket.

Varje fiskebåt (`clyde.FishingAI`) drar en trål: vajern går från aktern snett ned till trålen
`TRAWL_ASTERN_NM` akterut på `TRAWL_DEPTH_M` (en bottentrål på grunt vatten går nära botten). Går vi in i vajern
eller trålen fastnar vi (`Trawler.step`): propellern far illa, fiskebåten bromsas och fiskaren ropar på radion,
så att jagarna i närheten får ett ungefärligt läge (`TRAWL_ALARM_NM`, `TRAWL_ALARM_SIGMA_NM`). Fart framåt i en
stund sliter vajern (`TRAWL_BREAK_S`); trålen är då borta tills fiskaren satt ut en ny (`TRAWL_REPLACE_S`).

På natten lyser fiskebåtarna (`LIGHTS_NM`: periskopet och bryggan ser dem långt bortom nattsikten, inte i dimma).
Spaningstrålaren (`spytrawler`, sovjetisk, neutral för torpedrummet) skuggas en stund i taget av de amerikanska
jagarna (`DestroyerAI.shadow`).
"""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

from .clyde import FishingAI
from .entities import Transient, Vessel
from .geo import bearing_to, distance
from .ship import ShipState

if TYPE_CHECKING:
    from .world import World

TRAWL_ASTERN_NM = 0.25          # trålen går så långt akterom båten …
TRAWL_DEPTH_M = 60.0            # … på så här djupt (bottentrål: botten − 5 m om det är grundare)
TRAWL_MOUTH_M = 12.0            # trålöppningens höjd
TRAWL_HALF_WIDTH_M = 30.0       # vajrarna och trålen i sidled
TRAWL_DAMAGE = 0.15             # framdrivningen (propellern fångad)
TRAWL_SOUND_LEVEL = 145.0       # vajern som sliter i skrovet och vinschen som rusar
TRAWL_ALARM_NM = 12.0           # fiskaren ropar på radion: jagare inom så långt får ett läge
TRAWL_ALARM_SIGMA_NM = 0.5
TRAWL_BREAK_S = 30              # så länge med fart framåt (≥ TRAWL_BREAK_KN) innan vajern slits
TRAWL_BREAK_KN = 3.0
TRAWL_REPLACE_S = 20 * 60       # en sliten trål: så länge innan fiskaren har en ny ute
LIGHTS_NM = 6.0                 # fiskelamporna syns så långt på natten
SHADOW_NM = 1.0                 # jagaren håller sig så nära spaningstrålaren den skuggar


class Trawler(FishingAI):
    """En fiskebåt som trålar (FishingAI) med sin trål akterut."""

    def __init__(self, vessel: Vessel, rng: random.Random, box, depth_ok):
        super().__init__(vessel, rng, box, depth_ok)
        self.snagged_t: int | None = None
        self._pull_s = 0
        self.trawl_out_t = 0            # trålen i vattnet från denna tid (efter en sliten vajer)

    def _trawl_xy(self) -> tuple[float, float]:
        s = self.vessel.state
        c = math.radians(s.course)
        return s.x - TRAWL_ASTERN_NM * math.sin(c), s.y - TRAWL_ASTERN_NM * math.cos(c)

    def trawl(self, world: World) -> tuple[float, float, float]:
        """Trålens läge (x, y) och djup."""
        x, y = self._trawl_xy()
        depth = TRAWL_DEPTH_M
        if world.env.seabed is not None:
            depth = min(depth, world.env.seabed.depth_at(x, y) - 5.0)
        return x, y, max(depth, 5.0)

    def _fouls(self, world: World) -> bool:
        """Går vår ubåt genom vajern eller trålen? (vajern rak från aktern ned till trålen)"""
        s = self.vessel.state
        own = world.nearest_boat(s.x, s.y)
        o = own.state
        tx, ty = self._trawl_xy()           # djupet (bottnen under trålen) behövs bara när vi är nära
        dx, dy = tx - s.x, ty - s.y
        L2 = dx * dx + dy * dy
        f = max(0.0, min(1.0, ((o.x - s.x) * dx + (o.y - s.y) * dy) / L2)) if L2 > 0 else 0.0
        px, py = s.x + f * dx, s.y + f * dy
        if distance(o.x, o.y, px, py) * 1852.0 > TRAWL_HALF_WIDTH_M + 50.0:   # vår halva längd
            return False
        td = self.trawl(world)[2]
        wire_depth = f * td                         # vajern sjunker längs vägen ned till trålen
        keel = max(o.depth, 7.0)
        top = keel - 13.0                           # tornets topp
        if f >= 0.95:
            return top < td + TRAWL_MOUTH_M and keel > td
        return top < wire_depth < keel

    def step(self, world: World) -> None:
        if self.vessel.sunk:
            return
        s = self.vessel.state
        own = world.nearest_boat(s.x, s.y)
        if self.snagged_t is not None:
            # fast: fiskebåten bromsas, vi drar den; fart framåt sliter till slut vajern
            s.order_speed(0.0)
            if own.state.speed >= TRAWL_BREAK_KN and not own.state.astern:
                self._pull_s += 1
            if self._pull_s >= TRAWL_BREAK_S or own.sunk:
                self.snagged_t = None
                self._pull_s = 0
                self.trawl_out_t = world.time + TRAWL_REPLACE_S   # trålen är borta
                own.alert("trawl.free")
            return
        super().step(world)
        if not own.sunk and not own.surfaced and world.time >= self.trawl_out_t and self._fouls(world):
            self.snagged_t = world.time
            sys = own.sys
            sys.health["propulsion"] = max(0.0, sys.health["propulsion"] - TRAWL_DAMAGE)
            o = own.state
            o.speed = min(o.speed, 2.0)
            world.emit(Transient("trawl", o.x, o.y, o.depth, TRAWL_SOUND_LEVEL, own.id, world.time))
            own.alert("trawl.caught")
            for ai in world.ais:                    # fiskaren ropar på radion
                v = getattr(ai, "vessel", None)
                if v is None or v.side != "enemy" or not hasattr(ai, "_set_datum") or \
                        distance(v.state.x, v.state.y, s.x, s.y) > TRAWL_ALARM_NM:
                    continue
                ai._set_datum(world, o.x + ai.rng.gauss(0, TRAWL_ALARM_SIGMA_NM),
                              o.y + ai.rng.gauss(0, TRAWL_ALARM_SIGMA_NM), o.depth, TRAWL_ALARM_SIGMA_NM)


def add_fleet(world: World, seed: float, n: int, box: tuple[float, float, float, float], depth_ok,
              spy: bool = False) -> list[Vessel]:
    """Lägg ut n trålare i rutan (och en sovjetisk spaningstrålare). Egen slump ur seed: flottan flyttar inte
    resten av scenariots dragningar."""
    rng = random.Random(seed)
    out = []
    for i in range(n + (1 if spy else 0)):
        for _ in range(30):
            fx, fy = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
            if depth_ok(fx, fy):
                break
        is_spy = spy and i == n
        v = Vessel(f"AGI{i}" if is_spy else f"FV{i + 1}", "spytrawler" if is_spy else "fishing",
                   ShipState(x=fx, y=fy, course=rng.uniform(0, 360), speed=3.5, turn_rate=3.0, accel=0.2,
                             max_speed=10),
                   side="neutral")
        world.contacts.append(v)
        world.ais.append(Trawler(v, random.Random(rng.random()), box, depth_ok))
        out.append(v)
    return out


def lit_at_night(v: Vessel, r: float, day: bool, fog: float | None) -> bool:
    """Syns fartyget på sina lampor (fiskelampor på natten, inte i dimma)?"""
    return v.kind in ("fishing", "spytrawler") and not day and fog is None and r <= LIGHTS_NM


# ------------------------------------------------------------------ fiskelägena i världen (3.9)
TRANSIT_KN = (7.0, 9.0)         # fiskebåten på väg ut och hem
GONE_FAR_NM = 15.0              # hemma: tas bort först så här långt från alla båtar
PORT_NM = 1.0                   # så nära hemmahamnen ligger fiskebåten förtöjd (stilla)
PORT_MAX = 2                    # högst så många förtöjda per hamn; den som kom först går in i hamnen


class OpenWater:
    """Fiskelägena i världen ligger på djupt vatten (trålen går på `TRAWL_DEPTH_M`, eller nära botten där den är
    grundare): överallt i rutan duger. En klass och ingen lambda, så att den sparas med världen."""

    def __call__(self, x: float, y: float) -> bool:
        return True


class Fisherman(Trawler):
    """En fiskebåt på resa (3.9): från hemmahamnen ut till fiskeläget, trålar där till hemtiden och går hem.
    Trålen är i vattnet bara på fiskeläget."""

    def __init__(self, vessel: Vessel, rng: random.Random, box, home: tuple[float, float], until: int,
                 transit_kn: float):
        super().__init__(vessel, rng, box, OpenWater())
        self.home = home
        self.until = until
        self.transit_kn = transit_kn
        self.phase = "out"              # "out", "fishing", "home", "port" (förtöjd hemma, stilla)
        self.goal: tuple[float, float] | None = None
        self.port_t: int | None = None  # när den förtöjde hemma
        self.moor: tuple[float, float] | None = None    # där den ligger förtöjd (strömmen flyttar den inte)

    def _steam(self, world: World, x: float, y: float) -> None:
        s = self.vessel.state
        if world.time % 30 == 0 or s.ordered_speed != self.transit_kn:
            s.order_course(bearing_to(s.x, s.y, x, y))
            s.order_speed(self.transit_kn)

    def step(self, world: World) -> None:
        v, s = self.vessel, self.vessel.state
        if v.sunk:
            return
        if self.phase == "fishing" and world.time >= self.until and self.snagged_t is None:
            self.phase = "home"
        if self.phase == "out":
            if self.goal is None:
                x0, y0, x1, y1 = self.box
                self.goal = (self.rng.uniform(x0, x1), self.rng.uniform(y0, y1))
            if distance(s.x, s.y, *self.goal) < 0.5 or world.time >= self.until:
                self.phase = "fishing" if world.time < self.until else "home"
                self.target = None
            else:
                self._steam(world, *self.goal)
                return
        if self.phase == "home" and distance(s.x, s.y, *self.home) < PORT_NM:
            self.phase, self.port_t = "port", world.time
        if self.phase == "port":            # hemma: saktar in och ligger förtöjd tills den tas bort
            s.order_speed(0.0)
            if self.moor is None and s.speed < 0.3:
                self.moor = (s.x, s.y)
            if self.moor is not None:
                s.x, s.y = self.moor
                s.speed = 0.0
            return
        if self.phase == "home":
            self._steam(world, *self.home)
            return
        super().step(world)


class FishingFleet:
    """Fiskebåtarna i ett område (3.9, sanning): kalendern (`area.Calendar`, händelserna "fiske") skickar ut en båt
    i taget till sitt fiskeläge (`area.Ground`); hemma igen ligger den förtöjd, stilla, och tas bort när den är långt
    från båtarna eller när fler än `PORT_MAX` ligger vid samma hamn (den som kom först går in)."""

    def __init__(self) -> None:
        self.n = 0
        self.boats: list[Fisherman] = []

    def sail(self, world: World, ev, ground) -> Vessel | None:
        """Lägg ut händelsens båt: på väg ut, på fiskeläget eller på väg hem efter hur långt resan hunnit."""
        rng = random.Random(ev.seed)
        now = world.time
        until = ev.t + ev.stay_s
        if until <= now and not self._still_out(ev, ground, now):
            return None
        hx, hy = ground.home
        x0, y0, x1, y1 = ground.box
        gx, gy = rng.uniform(x0, x1), rng.uniform(y0, y1)
        transit = rng.uniform(*TRANSIT_KN)
        out_s = distance(hx, hy, gx, gy) / transit * 3600.0
        ai_rng = random.Random(rng.random())
        self.n += 1
        if now - ev.t < out_s:                          # på väg ut
            f = max(0.0, (now - ev.t) / out_s)
            x, y, phase = hx + (gx - hx) * f, hy + (gy - hy) * f, "out"
        elif now < until:                               # på fiskeläget
            x, y, phase = gx, gy, "fishing"
        else:                                           # på väg hem
            f = min(1.0, (now - until) / out_s)
            x, y, phase = gx + (hx - gx) * f, gy + (hy - gy) * f, "home"
        v = Vessel(f"FB{self.n}", "fishing",
                   ShipState(x=x, y=y, course=rng.uniform(0, 360), speed=3.5 if phase == "fishing" else transit,
                             turn_rate=3.0, accel=0.2, max_speed=10),
                   side="neutral")
        ai = Fisherman(v, ai_rng, ground.box, ground.home, until, transit)
        ai.phase, ai.goal = phase, (gx, gy)
        world.contacts.append(v)
        world.ais.append(ai)
        self.boats.append(ai)
        return v

    @staticmethod
    def _still_out(ev, ground, now: int) -> bool:
        """Hemtiden är passerad men båten kan vara på väg hem än (resan hem högst så lång som en resa ut i
        lägsta fart från rutans bortre hörn)."""
        hx, hy = ground.home
        x0, y0, x1, y1 = ground.box
        far = max(distance(hx, hy, x, y) for x in (x0, x1) for y in (y0, y1))
        return now < ev.t + ev.stay_s + far / TRANSIT_KN[0] * 3600.0

    def step(self, world: World) -> None:
        """Båtarna som kommit hem och är långt från alla båtar tas bort, och de som kom först till en hamn där
        fler än `PORT_MAX` ligger: annars växer flottan utan gräns medan en båt patrullerar nära hamnen."""
        moored: dict[tuple[float, float], list[Fisherman]] = {}
        for ai in list(self.boats):
            v, s = ai.vessel, ai.vessel.state
            if v.sunk:                  # vraket ligger kvar (det som sänkts räknas i slutrapporten)
                self.boats.remove(ai)
                continue
            if ai.phase != "port":
                continue
            if any(distance(s.x, s.y, b.state.x, b.state.y) < GONE_FAR_NM for b in world.boats):
                moored.setdefault(ai.home, []).append(ai)
                continue
            self._remove(world, ai)
        for there in moored.values():
            there.sort(key=lambda a: (a.port_t, a.vessel.id))
            for ai in there[:-PORT_MAX]:
                self._remove(world, ai)

    def _remove(self, world: World, ai: Fisherman) -> None:
        self.boats.remove(ai)
        if ai in world.ais:
            world.ais.remove(ai)
        if ai.vessel in world.contacts:
            world.contacts.remove(ai.vessel)
