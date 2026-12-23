"""Skådeplatsen i ett pass mellan världens hav (V4, sanning): Björnöpassagen (`area.BJORNO`) och
passagen mellan Island och Färöarna (`area.GIUK`).

Passet är ett mellansteg på överfarten (`overfart.PASS_LEGS`), inget hav att patrullera. `PassTheatre` är
`campaign.WorldTheatre` utan staben: inga uppgifter, inga konvojer, ingen patrulltid, ingen hemkallelse och ingen
omplacering. Ordern är given när båten går in (gå igenom och ut på andra sidan) och gäller från första sekunden.

Bevakningen (`PassLine`) är en hydrofonlinje tvärs passet (`harbor.HydrophoneLine`, varje båt hörs för sig), ett eller två
bevakningsfartyg efter världens läge, och ett flygplan i taget. Hör linjen en båt får fartygen veta var efter `REACT_S`, sedan
på nytt var `REPEAT_S` så länge den hörs, och flyget sätts in dit. Den som hörts eller jagats i passet (`heard`) är väntad i
nästa hav (`WorldTheatre._arrived`); det kostar en jakt, inte båten.

Att det låg fasta linjer just här i oktober 1962 är spelets antagande: källorna har den norska anläggningen vid Andøya
i drift 1963 och linjerna mellan Grönland, Island och Storbritannien 1966 (`docs/system/scenarier.md`). Därför säger ordern att de är osäkra.

Kaptenen får veta att kriget brutit ut utan att gå upp: telegrammen kommer på långvåg genast (`urgent`, `stations/passage.py`).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .campaign import AIR_GAP_S, NOTICE_AT, STEP_S, Assignment, CrisisNews, WorldTheatre
from .enemy import DestroyerAI
from .entities import Vessel
from .epok import LAGEN
from .geo import bearing_to
from .harbor import HydrophoneLine, PatrolBoatAI, phone_line
from .overfart import LINE_MARK
from .ship import ShipState
from .theatre import AIR_SINK_SIGMA_NM, HunterGroup

if TYPE_CHECKING:
    from .radiogram import RadioMessage
    from .world import World

REACT_S = 180                       # från att linjen hört en båt tills fartygen vet det …
REPEAT_S = 300                      # … och så ofta får de ett nytt läge medan den hörs
GUARD_KN = 12.0
GUARD_LEASH_NM = 7.0                # fartygen släpper en jakt så här långt från sin ruta: linjen är det de bevakar

GUARD_PATTERNS = 3                  # så många fällningar med skarpa gör ett fartyg innan det bryter: att bli hörd ska kosta en jakt, inte båten
GUARD_REST_S = 4 * 3600             # … och så länge är det borta från jakten: ungefär så lång tid tar det att gå igenom


@dataclass(frozen=True)
class PassLine:
    """Bevakningen i ett pass: linjen (x0, y0, x1, y1), avståndet mellan hydrofonerna, deras djup och brusgolvet;
    bevakningsfartygen i den ordning de sätts in (sorten och rutan), och hur många de är i varje läge."""
    line: tuple[float, float, float, float]
    ships: tuple[tuple[str, tuple[float, float, float, float]], ...]
    spacing_nm: float = 2.0         # smygmotor 5 kn på 200 m hörs på knappt 0,2 nm (`kalibrering/README.md`)
    depth_m: float = 40.0
    floor_db: float = 60.0
    noise_nm: float = 2.0           # närmare än så dränker ett fartyg hydrofonen; med 5 dövade bevakningen sin egen linje
    guards: tuple[tuple[str, int], ...] = (("fred", 1), ("kris", 1), ("krig", 2), ("avtal", 1))
    mark_sigma_nm: float = 1.5      # så osäkert läge ordern ger


LINES: dict[str, PassLine] = {
    "bjorno": PassLine((12.0, 0.5, 12.0, 23.5), (("patrol", (8.0, 3.0, 16.0, 13.0)), ("destroyer", (7.0, 8.0, 17.0, 20.0)))),
    "giuk": PassLine((0.5, 12.0, 23.5, 12.0), (("patrol", (3.0, 8.0, 13.0, 16.0)), ("destroyer", (8.0, 7.0, 20.0, 17.0)))),
}


@dataclass
class Heard:
    """En båt som linjen hört: första och senaste gången, och platsen då (sann, med hydrofonens osäkerhet)."""
    first_t: int
    t: int
    x: float
    y: float
    depth: float
    sigma: float
    told_t: int | None = None       # när fartygen senast fick veta det


@dataclass
class PassTheatre(WorldTheatre):
    phones: HydrophoneLine | None = None
    heard: dict[str, Heard] = field(default_factory=dict)       # båtens id → när linjen hörde den
    chased: list[str] = field(default_factory=list)             # båtar som fartygen eller flyget haft

    @property
    def watch(self) -> PassLine:
        return LINES[self.adef.key]

    def populate(self, world: World) -> None:
        """Linjen och bevakningsfartygen på sina platser."""
        w = self.watch
        self.phones = HydrophoneLine(phone_line(*w.line, w.spacing_nm), random.Random(self.rng.random()), depth_m=w.depth_m,
                                     per_boat=True, floor_db=w.floor_db, noise_nm=w.noise_nm)
        super().populate(world)
        self._guards(world, in_place=True)

    def _guards(self, world: World, in_place: bool = False) -> None:
        """Så många bevakningsfartyg som läget säger: de som saknas går in (`in_place`: är redan där). Ett sänkt ersätts
        inte, och de går inte hem: passet är kort."""
        w = self.watch
        want = dict(w.guards)["krig" if self.at_war else world.epoch.phase if world.epoch is not None else "fred"]
        while len(self.pickets) < want:
            i = len(self.pickets)
            kind, box = w.ships[i]
            rng = random.Random(self.rng.random())
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            x, y = (cx + rng.uniform(-2, 2), cy + rng.uniform(-2, 2)) if in_place else (cx, -3.0)
            small = kind == "patrol"
            v = Vessel(f"PV{i + 1}", kind,
                       ShipState(x=x, y=y, course=rng.uniform(0, 360) if in_place else bearing_to(x, y, cx, cy),
                                 speed=GUARD_KN, turn_rate=4.0 if small else 2.0, accel=0.5 if small else 0.3,
                                 max_speed=24 if small else 32), side="enemy", has_radar=True)
            ai = (PatrolBoatAI if small else DestroyerAI)(v, random.Random(rng.random()), area=self.area,
                                                         patrol_speed=GUARD_KN, leash_nm=GUARD_LEASH_NM, box=box)
            self.world_rules(ai)
            ai.quiet_patrol = True
            world.contacts.append(v)
            world.ais.append(ai)
            self.pickets.append(HunterGroup([v], [ai], 10**9))

    def world_rules(self, ai: DestroyerAI) -> None:
        super().world_rules(ai)
        ai.patterns = GUARD_PATTERNS

    def _broken_off(self, world: World) -> None:
        """Ett fartyg som brutit jakten tar upp nya efter `GUARD_REST_S`, med passets förråd. Med havens timme anföll det
        samma skadade båt en gång till, och det var där båtarna gick förlorade."""
        for g in self.pickets:
            for ai in g.ais:
                if ai.gave_up_t is not None and world.time - ai.gave_up_t >= GUARD_REST_S:
                    ai.gave_up_t, ai.patterns = None, GUARD_PATTERNS

    # ------------------------------------------------------------------ larmet
    def alarm(self, world: World, x: float, y: float, depth: float, sigma: float, source: str, boat=None) -> None:
        """Linjen hör båten (`HydrophoneLine.listen`, var tionde sekund så länge den hörs)."""
        h = self.heard.get(boat.id)
        if h is None:
            self.heard[boat.id] = Heard(world.time, world.time, x, y, depth, sigma)
            world.mission["pass_heard"] = world.mission.get("pass_heard", 0) + 1
            self.readiness.rise(world.time, "pejlad")
        else:
            h.t, h.x, h.y, h.depth, h.sigma = world.time, x, y, depth, sigma

    def _pass_on(self, world: World) -> None:
        """Det linjen hört når fartygen och flyget."""
        now = world.time
        for h in self.heard.values():
            if h.told_t is None and now < h.first_t + REACT_S or \
                    h.told_t is not None and (h.t <= h.told_t or now < h.told_t + REPEAT_S):
                continue
            h.told_t = now
            x, y = h.x + self.rng.gauss(0, h.sigma * 0.7), h.y + self.rng.gauss(0, h.sigma * 0.7)
            self._search(world, x, y, h.sigma)
            self._cue_air(world, x, y, h.sigma + 0.5)

    def _search(self, world: World, fx: float, fy: float, sigma: float, level: float | None = None) -> None:
        """En pejling, en sänkning eller linjen: bevakningsfartygen får platsen; ingen jaktgrupp kommer hit."""
        self.buoys.note(world.time, fx, fy, sigma)
        for g in self.pickets:
            for ai in g.ais:
                if not ai.vessel.sunk:
                    ai._set_datum(world, fx, fy, 50.0, max(0.3, sigma))

    def detected(self, world: World, boat) -> bool:
        """Vet fienden att båten gått igenom?"""
        return boat.id in self.heard or boat.id in self.chased or any(world._hunting_us(ai, boat=boat) for ai in world.ais)

    # ------------------------------------------------------------------ staben: bara ordern vid inträdet och krigsutbrottet
    def _staff(self, world: World) -> None:
        self.subs.news = []

    def _world_ends(self, a: Assignment) -> None:
        """Världen är snart slut: båten går vidare, och staben i nästa hav kallar hem den."""

    def moved_out(self, boat, to: str) -> None:
        """Ingen omplacering ur ett pass."""

    def _arrived(self, world: World, boat, a: Assignment, bag: dict) -> None:
        a.transfer, a.bound = bag.get("final") or bag.get("transfer"), bag.get("bound")
        a.used, a.requested = bag["fired"], bool(bag.get("requested"))
        a.recall_queued = True
        if bag.get("detected"):             # följde någon med ut ur havet före är de beredda också här
            self.chased.append(boat.id)
            self.readiness.rise(world.time, "pejlad")

    def boarded(self, world: World, boat) -> None:
        super().boarded(world, boat)
        self.assignment(boat).entry = False

    def order_may_wait(self, boat) -> bool:
        return False

    def standing_orders(self, world: World, boat) -> list[RadioMessage]:
        return []

    def urgent(self, world: World, boat) -> list[RadioMessage]:
        """Det kaptenen måste få veta genast (kris, krig och överenskommelsen): på långvåg, utan mast."""
        a = self.assignment(boat)
        a.queue = [i for i in a.queue if isinstance(i, CrisisNews) and i.kind in LAGEN]
        return self.deliver(world, boat) if a.queue else []

    def _comrades_message(self, world: World, boat, a: Assignment) -> None:
        """Båtarna i de andra haven (V3) står i ordern in i passet; här sänds bara det viktiga (`urgent`). Nästa hav säger det nya."""
        return None

    def _deeds_message(self, world: World, boat, a: Assignment) -> None:
        """Nyheterna om kamraterna (KM1) väntar också till nästa hav: annars kom de ihop med det viktiga."""
        return None

    def new_phase(self, world: World, phase: str, text: str) -> None:
        super().new_phase(world, phase, text)
        self._guards(world)

    def marks(self, world: World) -> list[tuple]:
        return [self.line_mark(world.time)]

    def line_mark(self, now: int) -> tuple | None:
        x0, y0, x1, y1 = self.watch.line
        return (LINE_MARK, (x0 + x1) / 2, (y0 + y1) / 2, self.watch.mark_sigma_nm, now)

    def brief(self, world: World, scenario):
        from .scenario.passen import pass_scenario
        return pass_scenario(world, scenario)

    # ------------------------------------------------------------------ steget
    def step(self, world: World) -> None:
        self.phones.listen(world, self.alarm)
        self._hunt_consequences(world)              # en sändning pejlas här också; `_search` är fartygens
        if world.time % STEP_S:
            return
        if world.epoch is not None:
            world.epoch.step(world, self)
        self._spawn_due(world)
        self._boat_torpedoes(world)
        self._staff(world)
        self._sinkings(world)
        self._seen(world)
        for x, y in self._sunk_search:
            self._search(world, x, y, AIR_SINK_SIGMA_NM)
        self._sunk_search = []
        self._pass_on(world)
        level = self.readiness.at(world.time)
        if self.air.current is None and self.air.next_t >= 0:
            self.air.next_t = min(self.air.next_t, world.time + int(AIR_GAP_S / (1.0 + level)))
        for g in self.pickets:
            for ai in g.ais:
                ai.quiet_patrol = level < NOTICE_AT[0]
        self.buoys.step(world, self)
        self._broken_off(world)
        self._calm_down(world)
        for b in world.boats:
            if b.id not in self.chased and any(world._hunting_us(ai, boat=b) for ai in world.ais):
                self.chased.append(b.id)
