"""Flygets bojfält i världens områden (sanning, D1): ubåtsjaktflyget lägger ut sonarbojar medan det söker.

Flygplanet (`air.AircraftAI`) fäller sedan förut en liten ring bojar när det redan har ett läge att gå på (jagarens
datum, en pejling). Här fäller det dem när det söker utan läge, så att plasken är ett tecken på att fienden söker
innan jagarna kommer. Ett fält per flygning, bara när det finns skäl:

- **ett tecken** på en ubåt yngre än `SIGN_KEEP_S` (en pejling eller en sänkning, `WorldTheatre._search`; fiendens bild,
  aldrig vårt sanna läge): en ring kring platsen, så vid som en ubåt som smyger undan hunnit, en gång per tecken;
- annars, när beredskapen är minst ökad (`LINE_LEVEL`): en linje tvärs över en slumpvis plats i området.

Fältet är sökandet före jakten: har en jagare ett läge på en ubåt läggs inget (flygplanet går dit ändå, och det höll
det annars kvar över den som just kommit undan: en tredjedel fler av planets egna utslag, kalibrering/README.md).

Bojarna fälls från sökhöjden och slår hårdare i än de som fälls lågt över ett läge (`FIELD_SPLASH_LEVEL`): sonar hör
dem några sjömil. De lyssnar passivt i `BUOY_LIFE_S`, så länge flygplanet är kvar och tar emot dem. Hör en boj en båt
`HITS` gånger i rad får flygplanet ett grovt läge vid bojen och ger det till jagarna (`AircraftAI._detect`).

Egen slumpström ur kalendern, så att inget annat i havet flyttas och en äldre sparfil får bojarna utan migrering.
Bara `campaign.WorldTheatre` har ett bojfält: scenarierna är som förut.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from . import acoustics, facit
from .air import BUOY_DEPTH_M, BUOY_LIFE_S, Sonobuoy
from .enemy import DestroyerAI
from .entities import Transient
from .geo import distance

if TYPE_CHECKING:
    from .air import AircraftAI
    from .campaign import WorldTheatre
    from .world import World

FIELD_BUOYS = 6                 # bojar i ett fält
SIGN_KEEP_S = 3 * 3600          # så länge är ett tecken värt ett fält
SIGN_KN = 4.0                   # ringen: en ubåt som smyger undan i den farten …
RING_NM = (2.0, 7.0)            # … minst och högst så långt från platsen
LINE_LEVEL = 1.5                # utan tecken: bara när beredskapen är ökad (`campaign.NOTICE_AT`)
LINE_STEP_NM = 2.0              # linjen: så långt mellan bojarna
EDGE_NM = 1.0                   # bojarna läggs så långt innanför områdets kant
DROP_NM = 0.5                   # så nära punkten fälls bojen (flyget går 0,5 nm på ett steg)
FIELD_SPLASH_LEVEL = 155.0      # dB: från 300 m i stället för 60 (acoustics.BUOY_SPLASH_LEVEL 135)
FIELD_DT = 12.0                 # dB: en glest avlyssnad boj; ringen kring ett läge har air.BUOY_DT 8
HITS = 3                        # så många lyssningar i rad innan operatören tror på det
CONTACT_SIGMA_NM = 1.0
CONTACT_GAP_S = 20 * 60         # samma fält ger högst en kontakt så ofta


@dataclass
class BuoySearch:
    """Bojfältet: det senaste tecknet på en ubåt, planet för flygplanet uppe nu och bojarna i vattnet."""
    rng: random.Random | None = None
    sign: tuple[int, float, float, float] | None = None     # (tid, x, y, sigma): fiendens bild
    plane_id: str | None = None                             # flygplanet planen gäller
    points: list[tuple[float, float]] | None = None         # kvar att fälla; None: inget fält planerat än
    buoys: list[Sonobuoy] = field(default_factory=list)
    hits: dict[str, int] = field(default_factory=dict)      # bojens id → lyssningar i rad med en båt
    contact_t: int = -10**9
    count: int = 0

    def step(self, world: World, theatre: WorldTheatre) -> None:
        """Ett steg (`theatre.STEP_S`)."""
        if theatre.air is None:
            return
        now = world.time
        self._expire(world)
        ai = theatre.air.current
        if ai is None or ai.vessel.gone or ai.state == "leave":
            return
        if ai.vessel.id != self.plane_id:
            self.plane_id, self.points = ai.vessel.id, None
        if ai.datum is not None or self._hunting(world):
            self.hits.clear()
            return                                  # de har ett läge: jakten, inte sökandet
        self._listen(world, ai)
        if self.points is None:
            if self.rng is None:
                self.rng = random.Random("bojar " + " ".join(f"{e.t}:{e.seed}" for e in theatre.calendar.events[:8]))
            self.points = self._plan(world, theatre.area, theatre.readiness.at(now))
        self._lay(world, ai)

    # ------------------------------------------------------------------ var
    @staticmethod
    def _hunting(world: World) -> bool:
        """Har någon jagare ett läge på en ubåt (inte det på B-36 som en grupp håller nere, `held_datum`)?"""
        return any(isinstance(ai, DestroyerAI) and not ai.vessel.sunk and ai.datum is not None
                   and ai.datum != getattr(ai, "held_datum", None) for ai in world.ais)

    def note(self, t: int, x: float, y: float, sigma: float) -> None:
        self.sign = (t, x, y, sigma)

    def _plan(self, world: World, size: float, level: float) -> list[tuple[float, float]]:
        """Punkterna i den ordning flygplanet tar dem; tom utan skäl att lägga ett fält."""
        rng = self.rng
        a0, turn = rng.uniform(0.0, 360.0), rng.choice((-1, 1))
        cx, cy = rng.uniform(0.15, 0.85) * size, rng.uniform(0.15, 0.85) * size
        if self.sign is not None and world.time - self.sign[0] <= SIGN_KEEP_S:
            t, cx, cy, sigma = self.sign
            self.sign = None                        # ett fält per tecken: nästa flygning söker någon annanstans
            r = min(RING_NM[1], max(RING_NM[0], sigma + SIGN_KN * (world.time - t) / 3600.0))
            pts = [self._at(cx, cy, r, a0 + turn * 360.0 * i / FIELD_BUOYS) for i in range(FIELD_BUOYS)]
        elif level >= LINE_LEVEL:
            pts = [self._at(cx, cy, (i - (FIELD_BUOYS - 1) / 2) * LINE_STEP_NM, a0) for i in range(FIELD_BUOYS)]
        else:
            return []
        return [(x, y) for x, y in pts if EDGE_NM <= x <= size - EDGE_NM and EDGE_NM <= y <= size - EDGE_NM
                and world.env.bottom_at(x, y) > BUOY_DEPTH_M]

    @staticmethod
    def _at(x: float, y: float, r: float, bearing: float) -> tuple[float, float]:
        a = math.radians(bearing)
        return x + r * math.sin(a), y + r * math.cos(a)

    # ------------------------------------------------------------------ fälla och lyssna
    def _lay(self, world: World, ai: AircraftAI) -> None:
        if not self.points:
            return
        p = ai.vessel.state
        if distance(p.x, p.y, *self.points[0]) <= DROP_NM:
            self._drop(world, ai, *self.points.pop(0))
        if self.points:
            ai.waypoint = self.points[0]

    def _drop(self, world: World, ai: AircraftAI, x: float, y: float) -> None:
        self.count += 1
        b = Sonobuoy(f"{ai.vessel.id}F{self.count}", x, y, False, world.time + BUOY_LIFE_S)
        world.contacts.append(b)
        self.buoys.append(b)
        world.emit(Transient("buoy", x, y, 1.0, FIELD_SPLASH_LEVEL, b.id, world.time, high=True))
        world.mission["war_field_buoys"] = world.mission.get("war_field_buoys", 0) + 1

    def _expire(self, world: World) -> None:
        for b in [b for b in self.buoys if world.time >= b.expire_t]:
            b.sunk = True
            if b in world.contacts:
                world.contacts.remove(b)
            self.buoys.remove(b)
            self.hits.pop(b.id, None)

    def _listen(self, world: World, ai: AircraftAI) -> None:
        for b in self.buoys:
            if self._hears(world, b):
                self.hits[b.id] = self.hits.get(b.id, 0) + 1
            else:
                self.hits.pop(b.id, None)
        heard = [b for b in self.buoys if self.hits.get(b.id, 0) >= HITS]
        if not heard or world.time - self.contact_t < CONTACT_GAP_S:
            return
        self.contact_t = world.time
        b = heard[0].state
        self.note(world.time, b.x, b.y, CONTACT_SIGMA_NM)
        world.mission["war_field_contacts"] = world.mission.get("war_field_contacts", 0) + 1
        ai._detect(world, b.x, b.y, 100.0, CONTACT_SIGMA_NM, "bojfält", world.nearest_boat(b.x, b.y).id)

    def _hears(self, world: World, b: Sonobuoy) -> bool:
        x, y = b.state.x, b.state.y
        noise = world.env.noise_at(x, y)
        for boat in world.boats:
            o = boat.state
            r = distance(x, y, o.x, o.y)
            if boat.sunk or r > 10.0:
                continue
            tl = acoustics.transmission_loss(r, BUOY_DEPTH_M, o.depth, world.env) + world.land_loss(x, y, o.x, o.y)
            if boat.radiated_level(world.env) - tl - noise - FIELD_DT + self.rng.gauss(0.0, 2.0) > 0:
                facit.found(world, boat, "boj")
                return True
        return False
