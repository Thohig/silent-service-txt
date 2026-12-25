"""Skådeplatsen i ett pass mellan världens hav (V4, sanning): Björnöpassagen (`area.BJORNO`) och
passagen mellan Island och Färöarna (`area.GIUK`).

Passet är ett mellansteg på överfarten (`overfart.PASS_LEGS`), inget hav att patrullera. `PassTheatre` är
`campaign.WorldTheatre` utan staben: inga uppgifter, inga konvojer, ingen patrulltid, ingen hemkallelse och ingen
omplacering. Ordern är given när båten går in (gå igenom och ut på andra sidan) och gäller från första sekunden.

Bevakningen (`PassLine`) är en hydrofonlinje tvärs passet (`harbor.HydrophoneLine`, varje båt hörs för sig), ett eller två
bevakningsfartyg efter världens läge, och ett flygplan i taget. Hör linjen en båt får fartygen veta var efter `REACT_S`, sedan
på nytt var `REPEAT_S` så länge den hörs, och flyget sätts in dit. Den som hörts eller jagats i passet (`heard`) är väntad i
nästa hav (`WorldTheatre._arrived`); det kostar en jakt, inte båten. I krig: den som går fort (`FAST_KN`) hörs på flera sjömil: då får
fartygen kursen och farten också, lägger sig framför båten och följer den (`_Ahead`). Den som saktar tappar de igen.

Att det låg fasta linjer just här i oktober 1962 är spelets antagande: källorna har den norska anläggningen vid Andøya
i drift 1963 och linjerna mellan Grönland, Island och Storbritannien 1966 (`docs/system/scenarier.md`). Därför säger ordern att de är osäkra.

Kaptenen får veta att kriget brutit ut utan att gå upp: telegrammen kommer på långvåg genast (`urgent`, `stations/passage.py`).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from . import skiktet
from .campaign import AIR_GAP_S, NOTICE_AT, STEP_S, Assignment, CrisisNews, WorldTheatre
from .enemy import Datum, DestroyerAI
from .entities import Vessel
from .epok import LAGEN
from .geo import bearing_to, distance
from .harbor import HydrophoneLine, PatrolBoatAI, phone_line
from .overfart import LINE_MARK
from .pejlplatsen import Fix
from .ship import ShipState
from .theatre import AIR_SINK_SIGMA_NM, HunterGroup
from .weapons import SINK_RATE

if TYPE_CHECKING:
    from .radiogram import RadioMessage
    from .world import World

REACT_S = 180                       # från att linjen hört en båt tills fartygen vet det …
REPEAT_S = 300                      # … och så ofta får de ett nytt läge medan den hörs
GUARD_KN = 12.0
GUARD_LEASH_NM = 7.0                # fartygen släpper en jakt så här långt från sin ruta: linjen är det de bevakar

GUARD_PATTERNS = 3                  # så många fällningar med skarpa gör ett fartyg innan det bryter: att bli hörd ska kosta en jakt, inte båten
GUARD_REST_S = 4 * 3600             # … och så länge är det borta från jakten: ungefär så lång tid tar det att gå igenom

# I krig: hör linjen en båt i hög fart (`FAST_KN`) längre än `TRACK_S` räknar landstationen ut kurs och fart, och fartygen möter den
# längre fram i stället för att gå dit den var. Farten är deras skattning, och den ska vara över gränsen med felet borträknat:
# besättningens råd i passet (`stations/passage.PASS_RUN_KN`) ligger under den med marginal. En smygande båt hörs för nära och för kort: för den är allt som förut.
FAST_KN = 12.0
TRACK_S = 60
FAST_REPEAT_S = 60                  # kursen och farten på nytt så ofta medan den hörs
TRACK_ERR_F = 0.06                  # fel i kursen (radianer, 1σ) och farten (andel): så stor del av lägets osäkerhet genom vägen den hörts,
TRACK_ERR = (0.04, 0.35)            # … minst och högst: växer med avståndet till hydrofonen och krymper medan den hörs
KEEP_TRACK_S = 300                  # så länge efter att farten senast mättes gäller den för ett fartyg som själv får en ny kontakt
ECHO_SPAN_S = 90                    # ett fartygs egna ekon ger en fart först när de spänner så lång tid …
ECHO_ERR_NM = 0.09                  # … och de ligger så här fel: 5 knop såg ut som 16 på 30 sekunder
MEET_MAX_S = 3600                   # längre fram än så räknas ingen mötesplats
WAIT_S = 180                        # fartyget vill vara på plats så långt före båten …
WAIT_KN = 10.0                      # … och går så sakta när båten är inom `LISTEN_NM` på väg mot det: annars är sonaren döv
LISTEN_NM = 3.0
CATCH_KN = 4.0                      # har den kontakt akterifrån går den så mycket fortare än båten
CROSS_NM = 0.6                      # flera hydrofoner hör den snabba båten: läget ur deras bäringar är säkrare än en ensams
FAST_FREE = 5                       # så många fällningar på en båt som håller farten räknas inte av från förrådet (`GUARD_PATTERNS`)
STEADY_KN = 8.0                     # skiljer det nya ekot mindre än så håller båten kursen och farten …
STEADY_F = 0.2                      # … och då väger det nya så här mycket mot det gamla
CARPET_F = 4.0                      # kursen och farten är kända: en längre matta längs båtens väg, så många gånger fler laddningar
AIR_AHEAD_S = 600                   # flyget sätts in så långt fram längs kursen


class _Ahead:
    """Bevakningsfartyg som möter en snabb båt: styr mot mötespunkten och fäller med förhåll för laddningarnas sjunktid."""

    free: int = FAST_FREE
    war: bool = False                   # regeln gäller bara i krig (`PassTheatre.step`)
    measured_t: int | None = None       # när den höga farten senast mättes, av linjen eller fartygets egna ekon; None: den är inte snabb

    @property
    def CHARGES(self) -> tuple[int, int]:           # samma namn som klassvärdet i `DestroyerAI`
        practice, live = super().CHARGES
        return practice, round(live * CARPET_F) if self._fast() else live

    def _fast(self) -> bool:
        return self.war and self.measured_t is not None and self.datum is not None and \
            math.hypot(self.datum.vx, self.datum.vy) >= FAST_KN

    def track(self, now: int, vx: float, vy: float) -> None:
        """Linjens kurs och fart för läget fartyget just fick (0, 0: inte snabb)."""
        self.datum.vx, self.datum.vy = vx, vy
        self.measured_t = now if vx or vy else None

    def _echo_kn(self) -> float | None:
        """Farten de egna ekona visar med felet borträknat, None när de spänner för kort tid."""
        (t0, x0, y0), (t1, x1, y1) = self.fixes[0], self.fixes[-1]
        return (distance(x0, y0, x1, y1) - ECHO_ERR_NM) / (t1 - t0) * 3600.0 if t1 - t0 >= ECHO_SPAN_S else None

    def _set_datum(self, world: World, x: float, y: float, depth: float, sigma: float, fix: bool = False) -> None:
        """Ett nytt läge på en båt den vet är snabb. Säger det inget säkert om farten (en första ping, ett ljud, två ekon tätt) gäller
        den gamla i `KEEP_TRACK_S` från att den mättes, inte från förra kontakten. Den egna farten räknas när ekona räcker."""
        old, fast = self.datum, self._fast()
        super()._set_datum(world, x, y, depth, sigma, fix)
        d = self.datum
        if d is None or d is old or not self.war:
            return
        kn = self._echo_kn() if fix else None
        if kn is None:
            if not fast or d.t - self.measured_t > KEEP_TRACK_S:
                self.measured_t = None
            elif not self._steady(old, d):
                d.vx, d.vy = old.vx, old.vy         # två täta ekon som inte stämmer: den gamla farten
        elif kn < FAST_KN:
            self.measured_t = None                  # den går inte fort (längre)
        else:
            if fast and d.t - self.measured_t <= KEEP_TRACK_S:
                self._steady(old, d)
            self.measured_t = d.t

    @staticmethod
    def _steady(old: Datum, d: Datum) -> bool:
        """Rak kurs, samma fart och djup: beräkningen blir säkrare för varje eko. Ändrar båten något släpar den, och de fäller fel. Falskt
        när den nya farten inte stämmer med den gamla, eller saknas."""
        if not (d.vx or d.vy):
            return False
        d.depth = old.depth + STEADY_F * (d.depth - old.depth)
        if math.hypot(d.vx - old.vx, d.vy - old.vy) >= STEADY_KN:
            return False
        d.vx, d.vy = old.vx + STEADY_F * (d.vx - old.vx), old.vy + STEADY_F * (d.vy - old.vy)
        return True

    def _aim(self, now: int) -> tuple[float, float]:
        """Där laddningarna möter båten: med förhåll för vägen dit och för sjunktiden."""
        if not self._fast():
            return super()._aim(now)
        s, lead = self.vessel.state, self.datum.depth / SINK_RATE
        return self._meeting(now, max(8.0, s.speed), lead)[:2]

    def _meeting(self, now: int, kn: float, lead: float) -> tuple[float, float, bool]:
        """Första platsen på båtens kurs som fartyget når i `kn` senast `lead` sekunder före båten, och om den finns (annars där
        båten är om `MEET_MAX_S`)."""
        s = self.vessel.state
        for t in range(0, MEET_MAX_S + 1, 10):
            x, y = self.datum.predict(now + t)
            if distance(s.x, s.y, x, y) / kn * 3600.0 <= t - lead + 5:
                return x, y, True
        return x, y, False

    def _attack_speed(self, now: int) -> float:
        if not self._fast():
            return super()._attack_speed(now)
        s, (px, py) = self.vessel.state, self.datum.predict(now)
        toward = math.cos(math.radians(s.course)) * self.datum.vy + math.sin(math.radians(s.course)) * self.datum.vx < 0
        if toward or distance(s.x, s.y, px, py) < 0.05:
            return self.SPEED_ATTACK                # den kommer mot oss
        return min(s.max_speed, math.hypot(self.datum.vx, self.datum.vy) + CATCH_KN)

    def _decide(self, world: World) -> None:
        fast, left = self._fast(), self.patterns
        super()._decide(world)
        if fast and self.free > 0 and left is not None and self.patterns is not None and self.patterns < left:
            self.free, self.patterns = self.free - 1, left          # hög fart: de följer och fäller igen
        if self.state != "prosecute" or not self._fast():
            return
        now, s = world.time, self.vessel.state
        px, py = self.datum.predict(now)
        coming = (s.x - px) * self.datum.vx + (s.y - py) * self.datum.vy > 0
        if coming and distance(s.x, s.y, px, py) < LISTEN_NM:   # framför den: sakta, så att sonaren hör, och in i dess väg
            x, y, _ = self._meeting(now, WAIT_KN, 0.0)
            s.order_speed(WAIT_KN)
        else:                                       # ta plats framför den, eller efter den om den är förbi
            x, y, _ = self._meeting(now, s.max_speed * 0.9, WAIT_S)
            s.order_speed(s.max_speed)
        s.order_course(bearing_to(s.x, s.y, x, y))


class PassDestroyer(_Ahead, DestroyerAI):
    pass


class PassPatrol(_Ahead, PatrolBoatAI):
    pass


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
    err: tuple[float, float] | None = None      # landstationens fel i kursen och farten, i σ (`TRACK_ERR_F`)
    fast: bool = False              # går den fort nog att möta (`_velocity`)?
    told_t: int | None = None       # när fartygen senast fick veta det
    track: list[tuple[int, float, float]] = field(default_factory=list)     # de senaste fem minuterna: kursen och farten


@dataclass
class PassTheatre(WorldTheatre):
    COMPANY = False                 # ingen stab, och paret följer inte med till nästa hav (`paret.sail_together`)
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
            ai = (PassPatrol if small else PassDestroyer)(v, random.Random(rng.random()), area=self.area,
                                                         patrol_speed=GUARD_KN, leash_nm=GUARD_LEASH_NM, box=box)
            self.world_rules(ai)
            ai.quiet_patrol, ai.war = True, self.at_war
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
            h = self.heard[boat.id]
        else:
            h.t, h.x, h.y, h.depth, h.sigma = world.time, x, y, depth, sigma
        h.track = [p for p in h.track if world.time - p[0] <= REPEAT_S] + [(world.time, x, y)]

    def _velocity(self, h: Heard) -> tuple[float, float]:
        """Kursen och farten (vx, vy i knop) ur det linjen hört, eller (0, 0): i fred och kris, för kort tid eller för långsam."""
        if not self.at_war or not h.track:          # (utan spår: ett pass sparat före regeln)
            return 0.0, 0.0
        (t0, x0, y0), (t1, x1, y1) = h.track[0], h.track[-1]
        if t1 - t0 < TRACK_S:
            return 0.0, 0.0
        run = distance(x0, y0, x1, y1)
        if run / (t1 - t0) * 3600.0 * 2.0 < FAST_KN:
            return 0.0, 0.0                         # smyger: ingen skattning når dit, och ingen slump dras
        if h.err is None:                           # samma fel hela vägen: annars hoppar mötesplatsen varje minut
            h.err = self.rng.gauss(0, 1.0), self.rng.gauss(0, 1.0)
        f = min(TRACK_ERR[1], max(TRACK_ERR[0], TRACK_ERR_F * h.sigma / run))
        kn = run / (t1 - t0) * 3600.0 * (1.0 + f * h.err[1])
        if kn * (1.0 - f) < FAST_KN:
            return 0.0, 0.0
        b = math.radians(bearing_to(x0, y0, x1, y1)) + f * h.err[0]
        return kn * math.sin(b), kn * math.cos(b)

    def _pass_on(self, world: World) -> None:
        """Det linjen hört når fartygen och flyget."""
        now = world.time
        for h in self.heard.values():
            fast = h.fast
            if h.told_t is None and now < h.first_t + REACT_S or \
                    h.told_t is not None and (h.t <= h.told_t or now < h.told_t + (FAST_REPEAT_S if fast else REPEAT_S)):
                continue
            h.told_t = now
            vx, vy = self._velocity(h)
            h.fast = vx != 0.0 or vy != 0.0
            sigma = min(h.sigma, CROSS_NM) if h.fast else h.sigma
            x, y = h.x + self.rng.gauss(0, sigma * 0.7), h.y + self.rng.gauss(0, sigma * 0.7)
            self._search(world, x, y, sigma)
            self._meet(now, x, y, vx, vy)
            if h.fast:
                x, y = x + vx * AIR_AHEAD_S / 3600.0, y + vy * AIR_AHEAD_S / 3600.0
            self._cue_air(world, x, y, sigma + 0.5)

    def _meet(self, now: int, x: float, y: float, vx: float, vy: float) -> None:
        """Fartygen får kursen och farten också (inte det som själv har kontakt)."""
        for g in self.pickets:
            for ai in g.ais:
                d = ai.datum
                if isinstance(ai, _Ahead) and d is not None and d.t == now and d.x == x and d.y == y:     # (annars: äldre sparfil)
                    ai.track(now, vx, vy)

    def _spot(self, world: World, boat_id: str, fix: Fix) -> tuple[float, float, float, int]:
        """Ingen pejlplats (RA5) här: ingen jaktgrupp kan söka längre, och fartygen får varje fix för sig."""
        return fix.x, fix.y, fix.sigma, 0

    def _search(self, world: World, fx: float, fy: float, sigma: float, level: float | None = None, spot: int = 0,
                boat: str | None = None) -> None:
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

    def urgent(self, world: World, boat, reach: bool = True) -> list[RadioMessage]:
        """Det kaptenen måste få veta genast (kris, krig och överenskommelsen): på långvåg, utan mast. Här finns inga
        sambandstider att vänta på, så det kommer hur djupt båten än går."""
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
            skiktet.step(world, self.adef.key)          # språngskiktet över dygnet (UT4)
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
                ai.quiet_patrol, ai.war = level < NOTICE_AT[0], self.at_war
        self.buoys.step(world, self)
        self._broken_off(world)
        self._calm_down(world)
        for b in world.boats:
            if b.id not in self.chased and any(world._hunting_us(ai, boat=b) for ai in world.ais):
                self.chased.append(b.id)
