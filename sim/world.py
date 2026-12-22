"""Sanningen: världens exakta tillstånd. Spelaren ser aldrig detta direkt.

Ett tick:
  1. transienter/emissioner från förra steget blir hörbara nu; vädret (`weather.py`) sätter sjögången
  2. alla fartyg rör sig (plus ström); isen driver och ubåten kan stöta i den
  3. egen ubåts system (reaktor, batteri, läckor, skrov)
  4. vapen (torpeder, sjunkbomber, skenmål)
  5. civil trafik (nya fartyg) och fiendens och handelsfartygens beteende
  6. lotsen: fartyg som är på väg upp på grunt vatten girar undan (`pilotage.py`)
  7. kontroll av spelslut
"""
from __future__ import annotations

import bisect
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, TypeVar

import numpy as np

from . import acoustics
from .entities import Emission, Transient, Vessel
from .environment import Environment
from .geo import angle_diff, bearing_to, distance
from .goals import Goal
from .ice import ice_contact, ice_sounds
from .collision import ship_contact
from .seabed import bottom_contact
from .ownship import OwnShip
from .pilotage import steer_clear
from .weapons import Torpedo, step_weapons

if TYPE_CHECKING:
    from .epok import Epoch

LAND_STEP_NM = 0.05         # land mellan två punkter: prov så här tätt längs linjen
LAND_BLOCK_DB = 60.0        # ljud genom ett berg: i praktiken inget
NO_DIVE_MARGIN_NM = 0.2     # förbudet gäller klart innanför mynningen
G = TypeVar("G", bound=Goal)

SURFACE_GRACE_S = 60        # i ytläge sedda av fienden: så länge innan uppdraget är förlorat
SINK_ENDING_DELAY = 45      # sekunder brytningsljud innan spelet slutar
HUNT_NEAR_NM = 1.0          # ett datum så nära oss räknas som att jägaren har oss
MASK_BEAM_DEG = 4.0         # ett neutralt fartygs brus döljer andra ljud inom så här många grader


@dataclass
class World:
    boats: list[OwnShip] = field(default_factory=list)      # spelarnas ubåtar (`OwnShip`), i ordning
    contacts: list[Vessel] = field(default_factory=list)
    env: Environment = field(default_factory=Environment)
    time: int = 0
    size_nm: float = 20.0
    rng: random.Random = field(default_factory=lambda: random.Random(0))
    ais: list[Any] = field(default_factory=list)
    charges: list[Any] = field(default_factory=list)
    transients: list[Transient] = field(default_factory=list)
    emissions: list[Emission] = field(default_factory=list)
    mission: dict[str, Any] = field(default_factory=dict)   # det som hänt (sänkt, foto, rapport …)
    goals: list[Goal] = field(default_factory=list)         # scenariots mål (`goals.py`)
    outcome: dict[str, Any] | None = None
    patrol_end: int | None = None
    # det som skickar in nya enheter under spelet (civil trafik, flyg); var och en har step(world)
    spawners: list[Any] = field(default_factory=list)
    # ett spel utan slut när alla fiender är sänkta (krigspatrullen: staben sänder nya uppgifter)
    open_ended: bool = False
    # båtar som vilar (kaptenen loggade ut medan andra spelade, `Sea.rest`): utanför havet, i sin ordning
    resting: list[OwnShip] = field(default_factory=list)
    # varje båt slutar för sig (världens områden med flera båtar, M5.4): en sänkt båt, en kapten som avbryter
    # patrullen, en båt tvingad på ytan eller hemma avslutar bara den båten (`boat_outcomes`); världen går vidare
    separate: bool = False
    boat_outcomes: dict[str, dict[str, Any]] = field(default_factory=dict)
    # havets egen sluttid (`separate`): `patrol_end` är då patrullens längd för varje båt räknat från dess inträde
    # (`mission["boarded_t"]`, `Sea.wake`), högst till `sea_end`, då havet slutar för alla
    sea_end: int | None = None
    epoch: Epoch | None = None              # världens epok (7.8, `sim/epok.py`): bara haven på servern
    _pending_t: list[Transient] = field(default_factory=list)
    _pending_e: list[Emission] = field(default_factory=list)

    @property
    def own(self) -> OwnShip:
        """Första båten. Bara för tester och verktyg med en båt: `sim/` tar båten som argument
        (`tests/test_boats.py` vaktar det)."""
        return self.boats[0]

    @property
    def all_boats(self) -> list[OwnShip]:
        """Alla båtarna, också de som vilar (`Sea.rest`): för det som gäller båten och inte havet (målen, stabens
        order). Det som hörs, syns och rör sig går över `boats`."""
        return [*self.boats, *self.resting]

    def _boat(self, boat: OwnShip | None) -> OwnShip:
        return boat if boat is not None else self.boats[0]

    def some_boat(self) -> OwnShip:
        """Båten som det som händer kring ubåten (isljud, trafik) läggs ut runt: den enda, annars en
        dragen ur världens ström (en båt drar inget, så att fröna inte flyttas)."""
        return self.boats[0] if len(self.boats) == 1 else self.rng.choice(self.boats)

    def boat_by_id(self, boat_id: str | None) -> OwnShip:
        """Båten med id:t (None: den första, som för torpeder från före `owner_id`)."""
        return next((b for b in self.boats if b.id == boat_id), self.boats[0])

    def nearest_boat(self, x: float, y: float) -> OwnShip:
        """Den båt som ligger närmast platsen (sänkta sist), för det som rör sig kring "ubåten"."""
        return min(self.boats, key=lambda b: (b.sunk, distance(b.state.x, b.state.y, x, y)))

    # --- utsändningar -----------------------------------------------------
    def emit(self, tr: Transient) -> None:
        self._pending_t.append(tr)

    def emit_em(self, em: Emission) -> None:
        self._pending_e.append(em)

    def end(self, outcome: str, **data: Any) -> None:
        """Utfallet. Med `separate` och en båt (`boat=`) gäller det bara den båten (`boat_outcomes`)."""
        if self.outcome is not None:
            return
        boat = data.get("boat")
        if self.separate and boat is not None:
            self.boat_outcomes.setdefault(boat, {"outcome": outcome, "t": self.time, **data})
            return
        self.outcome = {"outcome": outcome, "t": self.time, **data}

    def boarded_t(self, boat_id: str) -> int:
        """När båten gick in i havet (en ledig båt i ett område, `Sea.wake`); 0 för de som började med havet."""
        return self.mission.get("boarded_t", {}).get(boat_id, 0)

    def boat_patrol_end(self, boat_id: str) -> int | None:
        """Båtens tidsgräns: `patrol_end` räknat från inträdet, högst havets egen sluttid (`sea_end`)."""
        if self.patrol_end is None:
            return None
        end = self.boarded_t(boat_id) + self.patrol_end
        return min(end, self.sea_end) if self.sea_end is not None else end

    def tally(self, key: str, boat_id: str | None, n: int = 1) -> None:
        """Slutrapportens räknare per båt (`separate`, `mission["by_boat"]`): varje båt får sin egen slutrapport."""
        if self.separate and boat_id is not None:
            d = self.mission.setdefault("by_boat", {}).setdefault(boat_id, {})
            d[key] = d.get(key, 0) + n

    def boat_outcome(self, boat_id: str) -> dict[str, Any] | None:
        """Båtens utfall: dess eget (`separate`), annars världens."""
        return self.boat_outcomes.get(boat_id) or self.outcome

    @property
    def enemy_ships(self) -> list[Vessel]:
        return [v for v in self.contacts if v.side == "enemy" and v.is_ship]

    @property
    def neutral_ships(self) -> list[Vessel]:
        """Civila fartyg (inte isljud eller drivstationen)."""
        return [v for v in self.contacts if v.side == "neutral" and v.is_ship]

    # --- tick ---------------------------------------------------------------
    def tick(self, dt: int = 1) -> None:
        if self.outcome is not None:
            return
        self.transients, self._pending_t = self._pending_t, []
        self.emissions, self._pending_e = self._pending_e, []

        prevs = [(b.state.x, b.state.y, b.state.depth, b.state.course) for b in self.boats]
        boat_ids = {b.id for b in self.boats}
        env = self.env
        if env.weather is not None:
            env.weather.step(env, self.time)    # sjögången (sim/weather.py)
        if env.showers is not None:
            env.showers.step(self.time)         # regn och dimma (sim/weather.py)
        ice = env.ice
        for v in [*self.boats, *self.contacts]:
            if v.sunk or isinstance(v, Torpedo):
                continue
            if v.airborne:
                v.state.step(dt)            # flyget bryr sig inte om strömmen
                continue
            if v.drifts_with_ice and ice is not None:
                ivx, ivy = ice.drift_velocity()
                v.state.x += ivx * dt
                v.state.y += ivy * dt
                continue
            own = v.id in boat_ids
            if own and v.sys.on_bottom:
                continue                    # ligger stilla på botten
            if own and v.sys.moored and v.state.ordered_speed <= 0:
                continue                    # förtöjd vid kajen (7.6)
            if v.kind == "moored":
                continue                    # till ankars
            v.state.step(dt)
            if own and ice is not None and v.state.depth <= 1.0:
                # i ytläge i en vak eller råk: ubåten ligger fast i isen och driver med den
                ivx, ivy = ice.drift_velocity()
                v.state.x += ivx * dt
                v.state.y += ivy * dt
                continue
            cvx, cvy = env.current_at(v.state.x, v.state.y, self.time)
            v.state.x += cvx * dt
            v.state.y += cvy * dt
            if v.state.depth <= 0 and own:
                v.state.depth = 0.0
        if self.env.ice is not None:
            self.env.ice.advance(dt)
            for b, prev in zip(self.boats, prevs):
                ice_contact(self, b, prev, dt)
            ice_sounds(self)
        for b, prev in zip(self.boats, prevs):
            bottom_contact(self, b, prev)
        for b in self.boats:
            ship_contact(self, b)

        for b in self.boats:
            b.update(self, dt)
        step_weapons(self, dt)
        for sp in self.spawners:
            sp.step(self)
        for ai in self.ais:
            ai.step(self)
        steer_clear(self)
        self.time += dt
        self._check_outcome()

    def _check_outcome(self) -> None:
        if self.outcome is not None:
            return
        neutral_sunk = [v for v in self.neutral_ships if v.sunk]
        by = self.mission.get("sunk_by", {})
        if neutral_sunk and self.separate and all(by.get(v.id) for v in neutral_sunk):
            # världens områden (M5.4): patrullen avbryts för båten vars torped sänkte det civila fartyget
            for v in neutral_sunk:
                t0 = self.mission.setdefault("neutral_sunk_ts", {}).setdefault(v.id, self.time)
                if self.time - t0 >= SINK_ENDING_DELAY:
                    self.end("neutral_sunk", boat=by[v.id])
        elif neutral_sunk and not (self.epoch is not None and "nuclear_t" in self.mission):
            # (en kärnladdning avslutar epoken med sitt eget utfall, 7.8: `goals.NuclearFired`)
            self.mission.setdefault("neutral_sunk_t", self.time)
            if self.time - self.mission["neutral_sunk_t"] >= SINK_ENDING_DELAY:
                self.end("neutral_sunk")
            return
        enemies = self.enemy_ships
        if enemies and not self.open_ended and all(v.sunk for v in enemies):
            self.mission.setdefault("all_sunk_t", self.time)
            if self.time - self.mission["all_sunk_t"] >= SINK_ENDING_DELAY:
                self.end("sank")
            return
        for goal in sorted(self.goals, key=lambda g: g.RANK):
            if goal.check(self, boat=self.boats[0]):
                return
        if self.epoch is not None and self.sea_end is not None and self.time >= self.sea_end:
            self.end("epoch_over")           # en vecka efter krigsutbrottet (7.8): för alla, före båtarnas egna gränser
            return
        if self.separate:                    # varje båt för sig (M5.4)
            for b in list(self.boats):
                if b.id not in self.boat_outcomes:
                    self._forced(b, f"seen_surfaced_t:{b.id}")
                end = self.boat_patrol_end(b.id)
                if b.id not in self.boat_outcomes and end is not None and self.time >= end:
                    self.end("patrol_end", boat=b.id)      # båtens tid är ute, räknat från dess inträde
            if self.sea_end is not None and self.time >= self.sea_end:
                self.end("patrol_end")                     # havets tid är ute: för alla
            return
        if self._forced(self.boats[0], "seen_surfaced_t"):     # utfallet gäller världen (en båt)
            return
        if self.patrol_end is not None and self.time >= self.patrol_end:
            self.end("patrol_end")

    def _forced(self, lead: OwnShip, key: str) -> bool:
        """Båten i ytläge och sedd: ett ögonblick att dyka igen (utkiken ropar ut fartyget); ligger vi kvar är
        det slut (`forced`)."""
        if lead.surfaced:
            seen = any(not ai.vessel.sunk and getattr(ai, "can_force", True) and
                       (ai.aware() or self.true_range(ai.vessel, boat=lead) < 6.0) for ai in self.ais)
            if seen:
                t0 = self.mission.setdefault(key, self.time)
                if self.time - t0 >= SURFACE_GRACE_S:
                    if self.epoch is not None:
                        self.epoch.went_up(self, lead.id)
                    self.end("forced", **({"boat": lead.id} if self.separate else {}))
                    return True
            else:
                self.mission.pop(key, None)
        else:
            self.mission.pop(key, None)
        return False

    def goal(self, cls: type[G]) -> G | None:
        """Scenariots första mål av en viss sort (t.ex. övningsledaren som bockar av)."""
        return next((g for g in self.goals if isinstance(g, cls)), None)

    # --- sanningshjälp (sensorer, vapen, sanningslogg) ----------------------
    def _hunting_us(self, ai: Any, max_sigma: float | None = None, boat: OwnShip | None = None) -> bool:
        """En jägare som är medveten och vars datum ligger nära båten (inte ett skenmål).
        max_sigma: bara ett datum så skarpt räknas (annars räcker en grov pejling)."""
        if ai.vessel.sunk or not getattr(ai, "aware", lambda: False)():
            return False
        d = getattr(ai, "datum", None)
        if d is None:
            return True
        if d == getattr(ai, "held_datum", None):
            return False            # jagaren håller B-36 nere (subpatrol.py), den har inte oss
        if max_sigma is not None and d.sigma > max_sigma:
            return False
        px, py = d.predict(self.time)
        o = self._boat(boat).state
        return distance(o.x, o.y, px, py) <= max(HUNT_NEAR_NM, 3 * d.sigma)

    def _outside_area(self, margin: float, boat: OwnShip | None = None) -> bool:
        o = self._boat(boat).state
        return not (-margin <= o.x <= self.size_nm + margin
                    and -margin <= o.y <= self.size_nm + margin)

    def true_range(self, v: Vessel, boat: OwnShip | None = None) -> float:
        o = self._boat(boat).state
        return distance(o.x, o.y, v.state.x, v.state.y)

    def true_bearing(self, v: Vessel, boat: OwnShip | None = None) -> float:
        o = self._boat(boat).state
        return bearing_to(o.x, o.y, v.state.x, v.state.y)

    def _in_fjord(self, boat: OwnShip | None = None) -> bool:
        sb = self.env.seabed
        o = self._boat(boat).state
        return sb is not None and any(
            hasattr(f, "in_fjord") and bool(f.in_fjord(o.x, o.y, -NO_DIVE_MARGIN_NM))
            for f in sb.features)

    def land_between(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        """Ligger land mellan punkterna? Sanning: ljud och syn går inte genom berg."""
        sb = self.env.seabed
        if sb is None or not sb.has_land:
            return False
        r = distance(x0, y0, x1, y1)
        n = int(r / LAND_STEP_NM)
        if n < 2:
            return False
        t = np.arange(1, n) / n
        return bool((sb.depths(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t) <= 0).any())

    def land_loss(self, x0: float, y0: float, x1: float, y1: float) -> float:
        """Extra förlust (dB) när land ligger mellan källan och lyssnaren."""
        return LAND_BLOCK_DB if self.land_between(x0, y0, x1, y1) else 0.0

    def in_sight(self, x: float, y: float, boat: OwnShip | None = None) -> bool:
        """Kan vi se platsen från ubåten (inget land mellan)?"""
        o = self._boat(boat).state
        return not self.land_between(o.x, o.y, x, y)

    def tl_to_own(self, x: float, y: float, depth: float, boat: OwnShip | None = None) -> float:
        """Utbredningsförlusten från platsen till båtens hydrofoner."""
        o = self._boat(boat).state
        return acoustics.transmission_loss(distance(o.x, o.y, x, y), o.depth, depth, self.env) \
            + self.land_loss(o.x, o.y, x, y)

    def raw_signal_excess(self, v: Vessel, boat: OwnShip | None = None,
                          heard: Hydrophones | None = None) -> float:
        """SE vid båtens hydrofoner, utan operatörens tröskel – ren fysik.
        Ett högljutt neutralt fartyg i nästan samma bäring dränker signalen. heard: `hydrophones(båten)`, det
        som är detsamma för alla kontakter i samma ögonblick, räknat en gång för sonarens svep."""
        b = self._boat(boat)
        o = b.state
        tl = self.tl_to_own(v.state.x, v.state.y, v.depth, boat=b)
        if heard is None:
            noise = [self.background_at_own(boat=b), b.self_noise()]
        else:
            noise = [heard.background, heard.self_noise]
        mask = self.masking_noise(o.x, o.y, o.depth, v.state.x, v.state.y, exclude=(v.id,),
                                  maskers=heard.maskers if heard is not None else None)
        if mask is not None:
            noise.append(mask)
        return v.radiated_level(self.env) - tl - acoustics.power_sum(*noise)

    def hydrophones(self, boat: OwnShip) -> Hydrophones:
        """Det som är detsamma för alla kontakter båten lyssnar på i det här ögonblicket (`raw_signal_excess`)."""
        o = boat.state
        return Hydrophones(self.background_at_own(boat=boat), boat.self_noise(),
                           Maskers(self.maskers(o.x, o.y)))

    def maskers(self, lx: float, ly: float,
                sides: tuple[str, ...] = ("neutral",)) -> list[tuple[Vessel, float]]:
        """Fartygen som kan dölja andra ljud för en lyssnare i (lx, ly), med sin bäring därifrån, i
        kontakternas ordning (`masking_noise`)."""
        return [(m, bearing_to(lx, ly, m.state.x, m.state.y)) for m in self.contacts
                if m.side in sides and m.is_ship and not m.sunk]

    def masking_noise(self, lx: float, ly: float, ldepth: float, tx: float, ty: float,
                      exclude: tuple[str, ...] = (),
                      sides: tuple[str, ...] = ("neutral",),
                      maskers: Maskers | None = None) -> float | None:
        """Brus från fartyg (normalt neutrala handelsfartyg) som ligger nästan i samma
        bäring som målet, sett från lyssnaren. None om inget fartyg skymmer. maskers: `Maskers` för samma
        lyssnare i samma ögonblick, om de redan är räknade."""
        b = bearing_to(lx, ly, tx, ty)
        levels = []
        near = self.maskers(lx, ly, sides) if maskers is None else maskers.near(b)
        for m, bm in near:
            if m.id in exclude or abs(angle_diff(bm, b)) > MASK_BEAM_DEG:
                continue
            r = distance(lx, ly, m.state.x, m.state.y)
            levels.append(m.radiated_level(self.env)
                          - acoustics.transmission_loss(r, ldepth, m.depth, self.env))
        return acoustics.power_sum(*levels) if levels else None

    def background_at_own(self, boat: OwnShip | None = None) -> float:
        o = self._boat(boat).state
        return self.env.noise_at(o.x, o.y)


class Maskers:
    """`World.maskers` för en lyssnare, ordnade efter bäring: `near` ger de fartyg som kan ligga inom
    MASK_BEAM_DEG från en bäring (med en marginal; `masking_noise` prövar dem exakt som förut), i kontakternas
    ordning, så att bruset summeras i samma ordning."""
    MARGIN_DEG = 1e-3

    def __init__(self, items: list[tuple[Vessel, float]]) -> None:
        self.items = items
        self.order = sorted(range(len(items)), key=self._bearing)
        self.bearings = [items[k][1] for k in self.order]

    def _bearing(self, k: int) -> float:
        return self.items[k][1]

    def near(self, b: float) -> list[tuple[Vessel, float]]:
        w = MASK_BEAM_DEG + self.MARGIN_DEG
        lo, hi = b - w, b + w
        if lo < 0.0:
            spans = ((lo + 360.0, 360.0), (0.0, hi))
        elif hi >= 360.0:
            spans = ((lo, 360.0), (0.0, hi - 360.0))
        else:
            spans = ((lo, hi),)
        idx: list[int] = []
        for a, z in spans:
            idx.extend(self.order[bisect.bisect_left(self.bearings, a):bisect.bisect_right(self.bearings, z)])
        idx.sort()
        return [self.items[k] for k in idx]


@dataclass
class Hydrophones:
    """Båtens hydrofoner i ett ögonblick: bakgrundsbruset, eget brus och det som kan dölja (`World.hydrophones`)."""
    background: float
    self_noise: float
    maskers: Maskers
