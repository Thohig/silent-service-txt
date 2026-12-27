"""Passiv sonar: sonaroperatören är bryggan mellan sanning och kunskap.

Operatören "lyssnar" på världen (sanning) men lämnar bara ifrån sig brusiga
bäringar, upptäckter, klassificeringar, förluster och hörda transienter
(pingar, plask, detonationer, undervattenstelefon). Aldrig avstånd.

Sensorn håller också reda på beteckningar (S-1, S-2 …), så att periskop,
radar och aktiv sonar kan knyta sina observationer till samma kontakt.
"""
from __future__ import annotations

from typing import Any

import bisect
import math
import random
from dataclasses import dataclass, field

from .crew import CrewMember
from . import acoustics
from .geo import angle_diff, bearing_to, norm360
from .reports import Quality
from .tma import BearingObs
from .entities import Vessel
from .wildlife import ANIMALS
from .world import World

OBS_INTERVAL = 5           # sekunder mellan loggade bäringar till plottet
LOSE_AFTER = 120           # sekunder utan hörbar signal innan kontakten förloras
OWN_LOSE_AFTER = 60        # egen torped: sekunder tyst innan operatören tappar den
OWN_TURN_DEG = 20.0        # så mycket måste en egen torped svänga för att det ska höras
OWN_END_WAIT = 2           # sekunder att vänta på detonation när en torped tystnar
INCOMING_LOSE_AFTER = 15   # fientlig torped: så länge tyst innan den räknas som tappad
NOISE_LOG_S = 5            # vattenfallets brus läses av så här ofta (`_log_noise`)
NOISE_KEEP_S = 3600        # och minns en timme bakåt, som vattenfallet (`sonar_view.KEEP_S`)
# Döda sektorn akterut (`OwnShip.baffle_deg`, halva bredden): skrovet skymmer bogsonarn och skruven
# bullrar. Förlusten är skrovets plus skruvens per knop över smygfart; kanten tonar över BAFFLE_EDGE_DEG.
BAFFLE_HULL_DB = 12.0
BAFFLE_SCREW_DB_PER_KN = 1.5
BAFFLE_QUIET_KN = 4.0
BAFFLE_MAX_DB = 25.0
BAFFLE_EDGE_DEG = 10.0

# Klassificeringsstadier per typ: (ackumulerad lyssning, text)
_CLASS_STAGES = {
    "destroyer": ["okänd kontakt", "ytfartyg", "ytfartyg, tvåskruv, trolig jagare",
                  "jagare, ångturbiner, två axlar"],
    "merchant": ["okänd kontakt", "ytfartyg", "ytfartyg, enskruv, troligt handelsfartyg",
                 "handelsfartyg, diesel, en axel"],
    "guardship": ["okänd kontakt", "ytfartyg", "ytfartyg, tvåskruv, troligt bevakningsfartyg",
                  "bevakningsfartyg, ångturbiner, två axlar"],
    "patrol": ["okänd kontakt", "ytfartyg", "ytfartyg, tvåskruv, snabbgående, trolig patrullbåt",
               "patrullbåt, diesel, två axlar"],
    "transport": ["okänd kontakt", "ytfartyg", "ytfartyg, stort, två axlar, långsamt varvtal",
                  "stort fartyg, ångturbiner, två axlar, trolig trupptransport"],
    "tanker": ["okänd kontakt", "ytfartyg", "ytfartyg, stort, enskruv, tungt lastat",
               "tankfartyg, ångturbin, en axel"],
    "moored": ["okänd kontakt", "svagt maskinbuller, stillaliggande",
               "hjälpmaskiner, troligen fartyg till ankars", "fartyg till ankars, hjälpmaskiner"],
    "submarine": ["okänd kontakt", "möjlig undervattenskontakt", "trolig ubåt",
                  "ubåt, atomdriven"],
    "ssbn": ["okänd kontakt", "ytfartyg, en axel", "ubåt i ytläge, en axel, trolig Polarisbåt",
             "Polarisubåt i ytläge, atomdriven, en axel"],
    "fishing": ["okänd kontakt", "ytfartyg, litet", "ytfartyg, diesel, trolig fiskebåt",
                "fiskebåt, diesel, en axel"],
    # en annan spelares båt (7.0): som en ubåt i dag, och i sista steget känner sonarmannen igen sin egen klass
    "sub627": ["okänd kontakt", "möjlig undervattenskontakt", "trolig ubåt",
               "ubåt, atomdriven, sovjetisk (Projekt 627)"],
    "foxtrot": ["okänd kontakt", "möjlig undervattenskontakt", "trolig ubåt, diesel",
                "ubåt, diesel-elektrisk, tre axlar, sovjetisk (Projekt 641)"],
    "spytrawler": ["okänd kontakt", "ytfartyg, litet", "ytfartyg, diesel, trolig trålare",
                   "trålare, diesel, en axel, dieselgeneratorer"],
    "station": ["okänd kontakt", "maskinbuller, stillaliggande", "dieselgenerator, trolig drivstation",
                "dieselgenerator, drivstation på isen"],
    # en främmande station på isen (världens T-3, 7.2): generatorn låter inte som våra, och navigatören tar den aldrig
    # för Nord-7 (`Knowledge.station_track`)
    "foreign_station": ["okänd kontakt", "maskinbuller, stillaliggande", "dieselgenerator, trolig isstation",
                        "dieselgenerator, främmande isstation"],
    "ice": ["okänd kontakt", "bredbandigt brus, ingen tydlig maskin", "trolig isskruvning",
            "isljud, ingen maskin"],
}
_CLASS_THRESHOLDS = [0.0, 40.0, 250.0, 900.0]
ANIMAL_CALL_S = 3           # ett läte från ett djur räknas som så många sekunders lyssning


@dataclass
class Detection:
    designation: str
    bearing: float
    classification: str
    quality: Quality


@dataclass
class Lost:
    designation: str


@dataclass
class TransientHeard:
    kind: str                 # ping, splash, explosion, uwt, breakup, launch, echosounder
    bearing: float
    se: float
    designation: str | None   # om källan är en känd kontakt
    rl: float = 0.0           # mottagen nivå (dB): vad hydrofonen mätte, utan källans storlek
    own_weapon: bool = False  # ljudet kom från en egen torped
    nuclear: bool = False     # en kärnladdning (källnivån): ingen vanlig detonation, hur nära den än är
    high: bool = False           # en boj fälld från hög höjd: ett tyngre plask


@dataclass
class OwnTorpedo:
    """Operatören följer en egen torped.

    no är ordningsnumret i avfyrningsordning (1, 2, …). Torpedrummet räknar
    sina avfyringar på samma sätt och knyter numret till en tub.
    kind: running (bäring), turned (har svängt), lost (hörs inte längre),
    detonated (detonation från torpeden), dud (smäll mot ett skrov utan detonation),
    silent (tystnade utan detonation).
    """
    no: int
    kind: str
    bearing: float | None
    se: float = 0.0


@dataclass
class ClassificationUpdate:
    designation: str
    classification: str
    quality: Quality


@dataclass
class IncomingTorpedo:
    """Operatören hör en fientlig torped (högvarviga skruvar, omisskännliga).

    no: ordningsnumret ombord (torped 1, 2 …), aldrig sanningens id.
    kind: new (först hörd), bearing (ny bäring), lost (hörs inte längre), regained (hörs igen
    efter att ha tappats: samma torped, ingen ny).
    """
    no: int
    kind: str
    bearing: float | None
    se: float = 0.0
    level: float | None = None    # mottagen nivå (dB) vid hydrofonerna, utan vårt eget brus


@dataclass
class AnimalHeard:
    """Ett läte från djur (`sim/wildlife.py`): operatören hör att ingen maskin låter, och vad det är när han lyssnat nog.

    no: ordningsnumret ombord, aldrig sanningens id. quality: ur den samlade lyssningen, med kontakternas trösklar.
    """
    no: int
    kind: str                 # whale, shrimp
    bearing: float
    se: float
    quality: Quality


SonarEvent = (Detection | Lost | ClassificationUpdate | BearingObs | TransientHeard | OwnTorpedo
              | IncomingTorpedo | AnimalHeard)


@dataclass
class _Tracking:
    """Operatörens inre minne per ljudkälla (dolt för resten av spelet)."""
    audible_for: int = 0
    silent_for: int = 0
    designation: str | None = None
    held: bool = False
    listening: float = 0.0
    class_stage: int = 0
    fluct: float = 0.0
    last_obs_t: int = -10**9


@dataclass
class _Incoming:
    """Operatörens minne av en fientlig torped."""
    no: int
    held: bool = False
    silent_for: int = 0
    last_obs_t: int = -10**9
    last_bearing: float | None = None
    ended: bool = False


@dataclass
class _OwnTrack:
    """Operatörens minne av en egen torped."""
    no: int
    launch_course: float
    held: bool = True
    silent_for: int = 0
    last_obs_t: int = -10**9
    last_bearing: float | None = None
    turned: bool = False
    done_t: int | None = None
    ended: bool = False


@dataclass
class SonarStation:
    operator: CrewMember
    rng: random.Random
    _tracks: dict[str, _Tracking] = field(default_factory=dict)
    _next_number: int = 1
    _own: dict[str, _OwnTrack] = field(default_factory=dict)
    _own_count: int = 0
    _incoming: dict[str, _Incoming] = field(default_factory=dict)
    _incoming_count: int = 0
    background: float = 0.0       # senast hörda bakgrundsbrus, dB
    under_ice: bool = False       # bruset kommer från isen
    animal_rng: random.Random | None = None      # bäringsbruset för djuren: en egen ström, så att inget annat flyttas
    _animals: dict[str, tuple[int, float]] = field(default_factory=dict)     # djuren: (nummer, samlad lyssning)
    boat: Any = None              # båten vi lyssnar från (`OwnShip`); None: världens första (tester)
    # bruset i vattenfallet (SB1): (tid, havet eller isen dB, vi själva dB), en punkt när något av dem ändrats
    noise_log: list[tuple[int, int, int]] = field(default_factory=list)

    def me(self, world: World):
        """Båten sonaren sitter i."""
        return world._boat(self.boat)

    def threshold(self, world: World) -> float:
        """Operatörens tröskel, sämre om sonaren är skadad."""
        return self.operator.detection_threshold() + (1.0 - self.me(world).sys.health["sonar"]) * 15.0

    def signal_excess(self, world: World, v: Vessel, t: _Tracking, heard=None) -> float:
        """SE inkl. operatörens tröskel, döda sektorn och långsam fluktuation. heard: `World.hydrophones`,
        en gång per svep."""
        return world.raw_signal_excess(v, boat=self.me(world), heard=heard) - self.threshold(world) + t.fluct \
            - baffle_loss(world, v.state.x, v.state.y, self.me(world))

    def bearing_sigma(self, se: float) -> float:
        return self.operator.bearing_sigma() * (1.0 + 1.5 / (1.0 + max(se, 0.0)))

    def designate(self, vessel_id: str) -> str:
        """Ge (eller hämta) beteckning för en ljudkälla."""
        t = self._tracks.setdefault(vessel_id, _Tracking())
        if t.designation is None:
            t.designation = f"S-{self._next_number}"
            self._next_number += 1
        return t.designation

    def designation_of(self, vessel_id: str) -> str | None:
        t = self._tracks.get(vessel_id)
        return t.designation if t else None

    def holds(self, designation: str) -> bool:
        """Hör operatören maskinerna på kontakten nu?"""
        return any(t.held and t.designation == designation for t in self._tracks.values())

    def _log_noise(self, world: World) -> None:
        """Vattenfallets brus: bakgrunden och vårt eget brus i hela dB, de två talen som tröskeln redan räknar med. Aldrig något
        om fartygen: `World.masking_noise` hör inte hit, för ett handelsfartyg som dränker en bäring kan vara ohört."""
        t, log = world.time, self.noise_log
        if log and t % NOISE_LOG_S:
            return
        n = bisect.bisect_right(log, t - NOISE_KEEP_S, key=lambda p: p[0])
        if n > 1:
            del log[:n - 1]                     # den sista före gränsen står kvar: den gäller i början av vattenfallet
        levels = (round(self.background), round(self.me(world).self_noise()))
        if not log or log[-1][1:] != levels:
            log.append((t, *levels))

    def update(self, world: World, own_xy: tuple[float, float]) -> list[SonarEvent]:
        events: list[SonarEvent] = []
        # Bakgrundsbruset operatören hör i lurarna (havet eller isen).
        self.background = world.background_at_own(boat=self.me(world))
        self.under_ice = world.env.ice is not None
        self._log_noise(world)
        me = self.me(world)
        # de andra båtarna: ubåtar som alla andra; de förtöjda vid kajen (7.6) ligger med maskin i hamndrift och hörs inte
        others = [b for b in world.boats if b is not me and not b.sys.moored]
        heard = world.hydrophones(me)                       # bruset och det som kan dölja, en gång för svepet
        for v in [*world.contacts, *others]:
            other = any(v is b for b in others)
            if v.side == "own" and not other and (v.kind != "torpedo" or v.owner_id in (None, me.id)):
                if v.kind == "torpedo":
                    events += self._own_torpedo(world, v)
                continue
            if v.kind == "torpedo":
                events += self._enemy_torpedo(world, v)
                continue
            # de andra båtarna har sina egna klassningssteg (7.0), och den främmande isstationen (7.2)
            kind = "sub627" if other else (v.sonar_kind or v.kind)
            t = self._tracks.setdefault(v.id, _Tracking())
            t.fluct = 0.95 * t.fluct + self.rng.gauss(0.0, 0.5)
            se = self.signal_excess(world, v, t, heard)
            audible = se > 0.0

            if audible:
                t.audible_for += 1
                t.silent_for = 0
            else:
                t.silent_for += 1
                t.audible_for = 0

            if not t.held:
                if t.audible_for >= self.operator.detection_time():
                    t.held = True
                    first = t.designation is None
                    self.designate(v.id)
                    if first:
                        t.listening = 0.0
                        t.class_stage = 0
                    events.append(Detection(
                        designation=t.designation,
                        bearing=self._noisy_bearing(world, v, se),
                        classification=_CLASS_STAGES.get(kind, ["okänd kontakt"])[t.class_stage],
                        quality=Quality(t.class_stage),
                    ))
                continue

            if t.silent_for >= LOSE_AFTER:
                t.held = False
                events.append(Lost(t.designation))
                continue

            if audible:
                t.listening += se * self.operator.effective_skill()
                stages = _CLASS_STAGES.get(kind, ["okänd kontakt"])
                new_stage = max(i for i, th in enumerate(_CLASS_THRESHOLDS[: len(stages)])
                                if t.listening >= th)
                if new_stage > t.class_stage:
                    t.class_stage = new_stage
                    events.append(ClassificationUpdate(
                        t.designation, stages[new_stage], Quality(new_stage)))

                if world.time - t.last_obs_t >= OBS_INTERVAL:
                    t.last_obs_t = world.time
                    events.append(self._obs(world, v, se, own_xy, t.designation))

        events += self._transients(world, own_xy)
        return events

    def _obs(self, world: World, v: Vessel, se: float, own_xy, designation: str,
             sigma: float | None = None, source: str = "sonar") -> BearingObs:
        sig = self.bearing_sigma(se) if sigma is None else sigma
        return BearingObs(
            t=world.time,
            bearing=norm360(world.true_bearing(v, boat=self.me(world)) + self.rng.gauss(0.0, sig)),
            sigma=sig, own_x=own_xy[0], own_y=own_xy[1],
            own_course=self.me(world).state.course, se=se, designation=designation, source=source)

    def _own_torpedo(self, world: World, v: Vessel) -> list[SonarEvent]:
        """Följ en egen torped: bäring, sväng, tappad och tystnad."""
        tr = self._own.get(v.id)
        if tr is None:
            self._own_count += 1
            tr = self._own[v.id] = _OwnTrack(self._own_count, v.state.course)
        if tr.ended:
            return []
        if getattr(v, "done", False):
            # Torpeden har slutat gå. En detonation hörs nästa tick (_transients);
            # hörs ingen tystnade den utan att detonera.
            if tr.done_t is None:
                tr.done_t = world.time
            elif world.time - tr.done_t >= OWN_END_WAIT:
                tr.ended = True
                if tr.held:
                    return [OwnTorpedo(tr.no, "silent", tr.last_bearing)]
            return []
        out: list[SonarEvent] = []
        se = world.raw_signal_excess(v, boat=self.me(world)) - self.threshold(world)
        if se > 0:
            tr.silent_for = 0
            tr.held = True
            if world.time - tr.last_obs_t >= OBS_INTERVAL:
                tr.last_obs_t = world.time
                tr.last_bearing = self._noisy_bearing(world, v, se)
                out.append(OwnTorpedo(tr.no, "running", tr.last_bearing, se))
            if not tr.turned and abs(angle_diff(v.state.course, tr.launch_course)) > OWN_TURN_DEG:
                tr.turned = True
                tr.last_bearing = self._noisy_bearing(world, v, se)
                out.append(OwnTorpedo(tr.no, "turned", tr.last_bearing, se))
        else:
            tr.silent_for += 1
            if tr.held and tr.silent_for >= OWN_LOSE_AFTER:
                tr.held = False
                out.append(OwnTorpedo(tr.no, "lost", tr.last_bearing))
        return out

    def _received(self, world: World, v: Vessel) -> float:
        """Nivån torpedljudet når hydrofonerna med (operatören läser den ur förstärkningen,
        oberoende av vårt eget brus)."""
        return v.radiated_level(world.env) - world.tl_to_own(v.state.x, v.state.y, v.depth, boat=self.me(world))

    def _enemy_torpedo(self, world: World, v: Vessel) -> list[SonarEvent]:
        """En fientlig torped: hörs genast (inget att klassa), bäring tätt, tappad när den tystnat."""
        tr = self._incoming.get(v.id)
        if tr is None:
            tr = self._incoming[v.id] = _Incoming(0)
        if tr.ended:
            return []
        out: list[SonarEvent] = []
        se = -1.0 if getattr(v, "done", False) else world.raw_signal_excess(v, boat=self.me(world)) - self.threshold(world) \
            - baffle_loss(world, v.state.x, v.state.y, self.me(world))
        if se > 0:
            tr.silent_for = 0
            if not tr.held:
                tr.held = True
                kind = "regained"           # samma torped hörs igen (efter döda sektorn), ingen ny
                if tr.no == 0:
                    self._incoming_count += 1
                    tr.no = self._incoming_count
                    kind = "new"
                tr.last_obs_t = world.time
                tr.last_bearing = self._noisy_bearing(world, v, se)
                return [IncomingTorpedo(tr.no, kind, tr.last_bearing, se, self._received(world, v))]
            if world.time - tr.last_obs_t >= OBS_INTERVAL:
                tr.last_obs_t = world.time
                tr.last_bearing = self._noisy_bearing(world, v, se)
                out.append(IncomingTorpedo(tr.no, "bearing", tr.last_bearing, se,
                                           self._received(world, v)))
        else:
            tr.silent_for += 1
            if tr.held and tr.silent_for >= INCOMING_LOSE_AFTER:
                tr.held = False
                out.append(IncomingTorpedo(tr.no, "lost", tr.last_bearing))
            if getattr(v, "done", False) and not tr.held:
                tr.ended = True
        return out

    def _transients(self, world: World, own_xy) -> list[SonarEvent]:
        out: list[SonarEvent] = []
        me = self.me(world)
        noise = acoustics.power_sum(world.background_at_own(boat=me), me.self_noise())
        dt = self.threshold(world)
        o = me.state
        for tr in world.transients:
            if tr.source_id == me.id:
                continue
            rl = tr.level - world.tl_to_own(tr.x, tr.y, tr.depth, boat=me)
            se = rl - noise - dt - baffle_loss(world, tr.x, tr.y, me)
            if se <= 0:
                continue
            true_b = bearing_to(o.x, o.y, tr.x, tr.y)
            if tr.kind in ANIMALS:
                out += self._animal(tr, true_b, se)
                continue
            sig = self.bearing_sigma(se)
            desig = self.designation_of(tr.source_id)
            track = self._tracks.get(tr.source_id)
            heard_b = norm360(true_b + self.rng.gauss(0, sig))
            own_t = self._own.get(tr.source_id)
            if own_t is not None and tr.kind in ("explosion", "dud") and not own_t.ended:
                own_t.ended = True
                out.append(OwnTorpedo(own_t.no, "detonated" if tr.kind == "explosion" else "dud",
                                      heard_b, se))
            out.append(TransientHeard(tr.kind, heard_b, se,
                                      desig if track and track.held else None, rl,
                                      own_weapon=own_t is not None,
                                      nuclear=tr.kind == "explosion" and tr.level >= acoustics.EXPLOSION_NUCLEAR,
                                      high=tr.high))
            # en ping ger en skarp bäring på en känd kontakt
            if tr.kind == "ping" and track is not None and track.held and desig:
                src = next((v for v in world.contacts if v.id == tr.source_id), None)
                if src is not None:
                    out.append(self._obs(world, src, se, own_xy, desig,
                                         sigma=self.operator.bearing_sigma() * 0.5, source="ping"))
        return out

    def _animal(self, tr, true_b: float, se: float) -> list[SonarEvent]:
        """Ett läte från djur: samlad lyssning ger kvaliteten, som för en kontakt."""
        if self.animal_rng is None:             # en sonar ur en äldre sparfil
            return []
        no, listened = self._animals.get(tr.source_id, (len(self._animals) + 1, 0.0))
        listened += se * self.operator.effective_skill() * ANIMAL_CALL_S
        self._animals[tr.source_id] = no, listened
        quality = Quality(max(i for i, th in enumerate(_CLASS_THRESHOLDS) if listened >= th))
        return [AnimalHeard(no, tr.kind, norm360(true_b + self.animal_rng.gauss(0.0, self.bearing_sigma(se))), se, quality)]

    def _noisy_bearing(self, world: World, v: Vessel, se: float) -> float:
        return norm360(world.true_bearing(v, boat=self.me(world)) + self.rng.gauss(0.0, self.bearing_sigma(se)))

    def held_designations(self) -> list[str]:
        return [t.designation for t in self._tracks.values() if t.held and t.designation]


def baffle_loss(world: World, x: float, y: float, boat=None) -> float:
    """Hur mycket sämre sonar hör en källa i (x, y) för att den ligger i döda sektorn akterut (dB).
    Noll utanför sektorn och när båten inte har någon (`OwnShip.baffle_deg` 0)."""
    b = world._boat(boat)
    half = b.baffle_deg
    if half <= 0:
        return 0.0
    o = b.state
    off_stern = abs(angle_diff(bearing_to(o.x, o.y, x, y), norm360(o.course + 180.0)))
    if off_stern >= half + BAFFLE_EDGE_DEG:
        return 0.0
    full = min(BAFFLE_MAX_DB, BAFFLE_HULL_DB
               + BAFFLE_SCREW_DB_PER_KN * max(0.0, abs(o.speed) - BAFFLE_QUIET_KN))
    if off_stern <= half:
        return full
    return full * (half + BAFFLE_EDGE_DEG - off_stern) / BAFFLE_EDGE_DEG
