"""Fiendens beteende: en amerikansk jagare i karantäntjänst, 1962.

Jagaren är en del av sanningen. Den har egna sensorer och bygger en
"datum": sin bild av var ubåten finns, med en osäkerhet.

Sensorer:
- aktiv skrovsonar (pingar; språngskiktet skyddar ubåten)
- passiv lyssning (svag i egen fart, men hör transienter som pingar,
  torpedutskjutningar och nödblåsning)
- radar/utkik mot periskop, master och ubåt i ytläge
- radarvarnare och pejling mot ubåtens radar och kortvågsradio

Tillstånd: patrol -> prosecute (söker kring datum) -> attack (håller
kontakt, fäller sjunkbomber) och evade (undanmanöver mot torped).

Insatsregler (roe): "signal" fäller signalsjunkbomber och uppmanar via
undervattenstelefon ubåten att gå till ytan. Om ubåten agerar fientligt
(torped) blir reglerna "lethal": skarpa sjunkbomber. Med `escalate_after`
går jagaren över till skarpa efter så många övningsanfall utan att ubåten
gått upp.

En båt i ytläge (`_against_surfaced`): jagaren som själv ser den går mot den. Med skarpa regler skjuter
den med sina kanoner från `GUN_NM` (de första `GUN_RANGING_S` träffar ingen salva, sedan växer träffsannolikheten,
`gun_hit_probability`) och rammar när den kommer nära. Med signalregler följer den båten på `FOLLOW_NM` och signalerar
med lampan utan att skjuta eller fälla. Dyker båten jagas den som vanligt. Patrullen slutar aldrig av ytläget.

Skrovsonaren ser inte brantare än DEAD_ZONE_DEG nedåt: en djup ubåt tappas
i slutet av anfallet, som då går på förutsagt läge. Efter detonationer nära
jagaren är sonaren döv en stund. Med `leash_nm` släpper jagaren jakten när
datumet ligger så långt utanför dess område.

Jagare i samma grupp (`partners`) delar sina fix över radio: en partner
utan bättre bild får datumet med större osäkerhet.

Varje jagarkapten har ett temperament (`Temperament`): metodisk (som förut), envis
(söker längre och saktare, lyssnar bättre) eller ivrig (stänger och söker fort, hör sämre,
anfaller på sämre datum och ger upp tidigare). Det dras ur en egen ström, så att jagarens
övriga slump inte flyttas. Ubåten får veta det bara genom vad besättningen hör (plottet).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import acoustics, facit
from .entities import Emission, Transient, Vessel
from .environment import MOON_SIL_DEG, MOON_SIL_LIGHT, radar_clutter_f, sea_ping_loss_db
from .geo import angle_diff, bearing_to, distance, norm360
from .seabed import bottom_clutter, shallow_reverb
from .signaler import LAMP_SEEN_NM
from .weapons import Decoy, Torpedo, drop_charges, fire_guns
from .weather import RAIN_RADAR_F

if TYPE_CHECKING:
    from .world import World

DT_PASSIVE = 6.0
DT_ACTIVE = 10.0
PING_INTERVAL = {"patrol": 30, "prosecute": 15, "attack": 8, "evade": 30}
DATUM_TIMEOUT = 900
SHADOW_PERIOD_S = 90 * 60   # i patrull: skugga spaningstrålaren så länge av varje sådan period
SHADOW_ON_S = 30 * 60
SHADOW_NM = 1.0
# Pejlnätet mot vår kortvåg (radio.py): under DF_MIN_S hinner de inte, över DF_SURE_S alltid;
# felet krymper med längden (1,5 nm för 30 s, som förut).
DF_MIN_S = 10.0
DF_SURE_S = 25.0
DF_SIGMA_30S_NM = 1.5
DF_SIGMA_MIN_NM = 0.7
DF_SIGMA_MAX_NM = 3.0
ATTACK_COOLDOWN = 240


def df_probability(duration: float) -> float:
    """Sannolikheten att pejlnätet får ett fix på en kortvågssändning så här lång (s)."""
    return min(1.0, max(0.0, (duration - DF_MIN_S) / (DF_SURE_S - DF_MIN_S)))


def df_sigma(duration: float) -> float:
    """Pejlfixets fel (nm, 1σ) för en sändning så här lång (s)."""
    return min(DF_SIGMA_MAX_NM, max(DF_SIGMA_MIN_NM, DF_SIGMA_30S_NM * math.sqrt(30.0 / duration)))
UWT_INTERVAL = 180
WAKE_NM = 0.3               # ubåt så nära ett handelsfartyg gömmer sig i dess kölvatten
WAKE_DEPTH_M = 100
WAKE_CLUTTER_DB = 12.0
DEAD_ZONE_DEG = 20.0        # skrovsonaren ser inte brantare nedåt: djup ubåt tappas nära
DEAF_S = 60                 # efter en detonation nära jagaren hör sonaren ingenting
DEAF_NM = 1.5
SHARED_SIGMA_NM = 0.4       # ett fix från en annan jagare, med navigationsfel och fördröjning


# En båt i ytläge som jagaren själv ser: kanonerna (skarpa regler) eller följet (signalregler)
SIGHT_FRESH_S = 60          # sedd i ytläge så nyligen: jagaren har den i sikte
GUN_SALVO_S = 10            # en salva så ofta
GUN_RANGING_S = 90          # inskjutningen: så länge missar allt (kaptenen hinner utrymma bryggan och dyka)
GUN_RAMP_S = 300            # … och så länge till innan elden ligger som bäst
GUN_LOST_S = 300            # tyst så länge: ny inskjutning
GUN_MISS_M = (100.0, 500.0)  # nedslagen: så långt från båten när elden ligger som bäst, och vid första salvan
GUN_HIT_P = 0.3             # per salva: nära, inskjuten, dagsljus och lugn sjö
FOLLOW_NM = 0.4             # följer båten på det här avståndet
FOLLOW_LEAD_S = 60          # … räknat från där båten är så långt fram i tiden
SIGNAL_NM = 2.0             # signallampan läses så här långt: jagaren är framme


def gun_hit_probability(r: float, firing_s: float, light: float, sea: int, reach: float) -> float:
    """Sannolikheten att en salva träffar en båt i ytläge på avståndet r (nm), `firing_s` sekunder efter den första.
    light: ljuset 0–1 (`Light.level`); reach: så långt når kanonerna."""
    if firing_s < GUN_RANGING_S or r >= reach:
        return 0.0
    ramp = 0.3 + 0.7 * min(1.0, (firing_s - GUN_RANGING_S) / GUN_RAMP_S)
    return GUN_HIT_P * (1.0 - r / reach) * ramp * (0.4 + 0.6 * light) * max(0.3, 1.0 - 0.12 * max(0, sea - 2))


MOON_GLITTER_F = 1.5        # plymen i månglittret: så mycket lättare att se

# Sökningen i en växande ring (M3b 3.11, `RingSearch`): bara jagare som fått en (världspatrullens jaktgrupper)
RING_LEAD_NM = 1.5          # jagaren styr mot en punkt så långt fram längs ringen
RING_LOST_R0_NM = 1.0       # en tappad kontakt: ringen börjar om kring den med den här radien
OVERTAKE_AFTER_S = 20 * 60  # `overtake_kn`: först när jagaren hållit ubåten så länge utan att komma åt att fälla


@dataclass
class RingSearch:
    """En jaktgrupps sökning kring en punkt (sanning, M3b 3.11): ringen börjar på `r0` vid `t0` och växer med den
    fart fienden tror att ubåten kan ha gått undan (`grow_kn`), högst `r_max`. Jagaren går runt den åt sitt håll
    (`turn`, +1 medurs) med långsam pingtakt (patrull), så att den hörs utan att jaga. Tappar den en kontakt börjar
    ringen om kring den (`restart`)."""
    x: float
    y: float
    t0: int
    r0: float
    grow_kn: float = 4.0
    turn: int = 1
    r_max: float = 20.0

    def radius(self, now: int) -> float:
        return min(self.r_max, self.r0 + self.grow_kn * max(0, now - self.t0) / 3600.0)

    def box(self, now: int) -> tuple[float, float, float, float]:
        r = self.radius(now) + 1.0
        return (self.x - r, self.y - r, self.x + r, self.y + r)

    def restart(self, x: float, y: float, now: int, r0: float = RING_LOST_R0_NM, grow_kn: float = 4.0,
                r_max: float = 20.0) -> None:
        """Ringen börjar om; utan `grow_kn` och `r_max` som en vanlig ring, också efter en tätare (RA5, `campaign.SPOT_GROW_KN`)."""
        self.x, self.y, self.t0, self.r0, self.grow_kn, self.r_max = x, y, now, r0, grow_kn, r_max


@dataclass(frozen=True)
class Temperament:
    """Jagarkaptenens sätt att jaga, som avvikelser från fartygets egna värden."""
    name: str
    close_add: float = 0.0      # kn till SPEED_CLOSE
    search_add: float = 0.0     # kn till SPEED_SEARCH
    ping_mult: float = 1.0      # pingintervallen gånger detta
    timeout_mult: float = 1.0   # DATUM_TIMEOUT gånger detta: så länge han söker på ett gammalt datum
    turn_s: int = 120           # sökgirarna kring datumet
    attack_sigma: float = 0.3   # datumet så här säkert (nm): han går in och fäller


TEMPERAMENTS = {
    "metodisk": Temperament("metodisk"),
    "envis": Temperament("envis", search_add=-2.0, timeout_mult=2.0, turn_s=90),
    "ivrig": Temperament("ivrig", close_add=5.0, search_add=4.0, ping_mult=0.8,
                         timeout_mult=0.67, attack_sigma=0.5),
}


def draw_temperament(rng: random.Random) -> Temperament:
    """Ett temperament ur fartygets ström utan att dra ur den (egen ström ur dess tillstånd)."""
    own = random.Random(repr(rng.getstate()[1][:8]))
    return TEMPERAMENTS[own.choice(sorted(TEMPERAMENTS))]


@dataclass
class Datum:
    x: float
    y: float
    depth: float
    sigma: float
    t: int
    vx: float = 0.0     # knop
    vy: float = 0.0

    def predict(self, now: int) -> tuple[float, float]:
        dt_h = (now - self.t) / 3600.0
        return self.x + self.vx * dt_h, self.y + self.vy * dt_h


class DestroyerAI:
    # fartygets förmåga; PatrolBoatAI (harbor.py) är mindre och svagare
    PING_LEVEL = acoustics.PING_LEVEL_SHIP
    SPEED_CLOSE = 22        # mot ett avlägset datum
    SPEED_SEARCH = 12       # söker kring datum
    SPEED_OPEN = 18         # efter fällningen
    SPEED_ATTACK = 15
    SPEED_EVADE = 30
    CHARGES = (3, 9)        # signal, skarpa
    PING_INTERVAL = PING_INTERVAL
    PATROL_MARGIN = 1.0     # så långt utanför patrullområdet innan den vänder
    MAST_NM = 4.0           # utkik och radar ser periskop och master så här långt
    MAST_P = 0.03           # sannolikhet per sekund att de upptäcks inom det

    DRAW_TEMPERAMENT = True     # hamnens patrullbåtar är alla lika (sundets kalibrering)
    # Världspatrullen (M3b 3.11) sätter dessa på sina jagare; scenarierna har dem inte (klassvärden, äldre sparfiler):
    search: RingSearch | None = None    # jaktgruppens ring kring pejlplatsen eller sänkningen
    overtake_kn: float | None = None    # i anfall minst så här mycket fortare än datumets fart (annars SPEED_ATTACK)
    held_t: int | None = None           # sedan dess har den haft ubåten utan att fälla (med `overtake_kn`)
    # Världspatrullen (förlusterna, 2026-12-20): jagaren ger upp en jakt den inte kommer någon vart med. `give_up_s`:
    # så länge den haft ubåten (prosecute eller attack) utan att komma in och fälla; `patterns`: fällningar med
    # skarpa kvar (förrådet). Då bryter den (`gave_up_t`), tar inga nya datum och går hem (krigsskådeplatsen).
    give_up_s: int | None = None
    patterns: int | None = None
    hunt_t: int | None = None           # jakten (eller senaste fällningen) började då
    gave_up_t: int | None = None
    # I fred (7.1, världens kustområden) för en fällning med signalladdningar inte jakten framåt: båten går inte upp för
    # dem, och efter `give_up_s` bryter jagaren (krigsskådeplatsen sätter den falsk; B-36 hålls nere som förut)
    practice_counts: bool = True
    # Ramning: med skarpa insatsregler och en färsk, skarp fix på en ubåt i ytläge eller med tornet över ytan
    # går jagaren rakt på den i full fart med förhåll i stället för att fälla. (Med 25 m rammade eskorten i
    # konvoj-mot ubåten på periskopdjup efter salvan i stället för att fälla: överlämnandet ändrades.)
    RAM_DEPTH_M = 12.0
    RAM_RANGE_NM = 2.5
    RAM_SIGMA_NM = 0.2
    RAM_FRESH_S = 20
    # Båten i ytläge (klassvärden: scenariernas och äldre sparfilers jagare har dem tills de ser en)
    GUN_NM = 4.5                        # kanonerna når så här långt (och aldrig längre än sikten)
    GUN_WEIGHT = 1.0                    # granaternas verkan (`damage.shell_hit`)
    sight_id: str | None = None         # båten den ser i ytläge, och när den senast sågs
    sight_t: int = -10**9
    guns_at: str | None = None          # båten elden är inskjuten på: dyker den, eller byter jagaren mål, börjar den om
    guns_from: int = -10**9             # inskjutningen började, senaste salvan, och eldens egen slump
    salvo_t: int = -10**9
    guns_rng: random.Random | None = None

    def __init__(self, vessel: Vessel, rng: random.Random, area: float = 20.0,
                 patrol_speed: float = 15.0, escalate_after: int | None = None,
                 leash_nm: float | None = None,
                 box: tuple[float, float, float, float] | None = None,
                 temperament: Temperament | None = None):
        self.vessel = vessel
        self.rng = rng
        self.temper = temperament or (draw_temperament(rng) if self.DRAW_TEMPERAMENT
                                      else TEMPERAMENTS["metodisk"])
        self.quiet_patrol = False   # lyssnar bara i patrull (fred, Clyde): pingar först när den söker
        self.area = area
        # patrullområdet (x0, y0, x1, y1); kvadraten om inget annat sägs
        self.box = box if box is not None else (0.0, 0.0, area, area)
        self.patrol_speed = patrol_speed
        self.state = "patrol"
        self.roe = "signal"
        self.datum: Datum | None = None
        self.held_datum: Datum | None = None     # datumet den fått på B-36 som hålls nere (subpatrol.py): inte vi
        self.fixes: list[tuple[int, float, float]] = []
        self.next_ping = rng.randint(0, 30)
        self.last_contact_t = -10**9
        self.evade_until = -1
        self.attack_ready_t = 0
        self.opening_until = -1
        self.next_uwt = 0
        self.next_search_turn = 0
        self.next_passive = 0
        self.seen_torpedoes: set[str] = set()
        self.attacks = 0
        self.escalate_after = escalate_after
        self.leash_nm = leash_nm
        self.deaf_until = -1
        self.partners: list[DestroyerAI] = []
        self.shadow: Vessel | None = None        # spaningstrålaren den skuggar en stund i taget (fishing.py)

    def start_hunt(self, x: float, y: float, depth: float, sigma: float, t: int = 0,
                   contact: bool = False) -> None:
        """Börja spelet mitt i jakten: datum på ubåten, ev. med färsk kontakt."""
        if self.gave_up_t is not None:
            return                  # har brutit och går hem
        self.datum = Datum(x, y, depth, sigma, t)
        self.state = "prosecute"
        if contact:
            self.last_contact_t = t
            self.fixes = [(t, x, y)]
            self.next_ping = t + 1

    # ------------------------------------------------------------------ status
    def aware(self) -> bool:
        return self.state in ("prosecute", "attack")

    def _noise(self, world: World) -> float:
        s = self.vessel.state
        return acoustics.power_sum(world.env.noise_at(s.x, s.y),
                                   acoustics.hull_sonar_self_noise(self.vessel.state.speed))

    def _noise_toward(self, world: World, noise: float, tgt: Vessel) -> float:
        """Brus i den riktning sonaren lyssnar: ett handelsfartyg i samma bäring dränker målet."""
        s = self.vessel.state
        mask = world.masking_noise(s.x, s.y, 5.0, tgt.state.x, tgt.state.y)
        return noise if mask is None else acoustics.power_sum(noise, mask)

    @staticmethod
    def _wake_clutter(world: World, tgt: Vessel) -> float:
        """Ekot från en ubåt under ett handelsfartygs kölvatten drunknar bland skrovekon
        och luftbubblor (dB avdrag)."""
        if tgt.depth > WAKE_DEPTH_M:
            return 0.0
        for m in world.neutral_ships:
            if not m.sunk and distance(m.state.x, m.state.y, tgt.state.x, tgt.state.y) < WAKE_NM:
                return WAKE_CLUTTER_DB
        return 0.0

    def _tl(self, world: World, x: float, y: float, depth: float) -> float:
        s = self.vessel.state
        return acoustics.transmission_loss(distance(s.x, s.y, x, y), 5.0, depth, world.env) \
            + world.land_loss(s.x, s.y, x, y)

    # ------------------------------------------------------------------ datum
    def _set_datum(self, world: World, x: float, y: float, depth: float, sigma: float,
                   fix: bool = False) -> None:
        now = world.time
        if self.gave_up_t is not None:
            return                  # har brutit och går hem
        if self._outside_leash(x, y):
            return                  # utanför vår sektor: följ inte efter
        if self.datum is not None and not fix and sigma > self.datum.sigma \
                and now - self.datum.t < 120:
            return          # behåll bättre färsk information
        vx = vy = 0.0
        if fix:
            self.fixes = [f for f in self.fixes if now - f[0] <= 180] + [(now, x, y)]
            if len(self.fixes) >= 2 and self.fixes[-1][0] - self.fixes[0][0] >= 30:
                t0, x0, y0 = self.fixes[0]
                dt_h = (now - t0) / 3600.0
                vx, vy = (x - x0) / dt_h, (y - y0) / dt_h
                sp = math.hypot(vx, vy)
                if sp > 30:
                    vx, vy = vx * 30 / sp, vy * 30 / sp
        self.datum = Datum(x, y, depth, sigma, now, vx, vy)
        if fix:
            for p in self.partners:
                p._shared_datum(now, self.datum)

    def _shared_datum(self, now: int, d: Datum) -> None:
        """En annan jagare i gruppen meddelar sitt fix över radio."""
        if self.vessel.sunk or self.gave_up_t is not None or self._outside_leash(d.x, d.y):
            return
        sigma = d.sigma + SHARED_SIGMA_NM
        mine = self.datum
        if mine is not None and now - mine.t < 120 and mine.sigma <= sigma:
            return
        self.datum = Datum(d.x, d.y, d.depth, sigma, now, d.vx, d.vy)

    def _datum_from_bearing(self, world: World, x: float, y: float, rel_err: float,
                            depth_guess: float = 100.0) -> None:
        s = self.vessel.state
        r = distance(s.x, s.y, x, y)
        b = math.radians(bearing_to(s.x, s.y, x, y) + self.rng.gauss(0, 2))
        r_est = max(0.2, r * math.exp(self.rng.gauss(0, rel_err)))
        self._set_datum(world, s.x + r_est * math.sin(b), s.y + r_est * math.cos(b),
                        depth_guess, rel_err * r + 0.3)

    def _noted(self, world: World, boat_id: str, how: str, station: bool = False, **more) -> None:
        """Facit (SF1): jagaren fann båten nu, om den tog emot läget. `station`: pejlnätet, inte jagaren själv."""
        if self.datum is None or self.datum.t != world.time:
            return
        boat = next((b for b in world.boats if b.id == boat_id), None)
        if boat is not None:
            facit.found(world, boat, how, None if station else self.vessel, **more)

    # ------------------------------------------------------------------ sensorer
    def _passive(self, world: World, noise: float) -> None:
        if world.time >= self.next_passive:
            self.next_passive = world.time + 10
            for tgt in [*world.boats, *[d for d in world.contacts if isinstance(d, Decoy)]]:
                if tgt.sunk:
                    continue
                se = tgt.radiated_level(world.env) - self._tl(world, tgt.state.x, tgt.state.y,
                                                              tgt.depth) - self._noise_toward(
                    world, noise, tgt) - DT_PASSIVE
                if se + self.rng.gauss(0, 2) > 0:
                    self._datum_from_bearing(world, tgt.state.x, tgt.state.y, 0.4,
                                             depth_guess=self.rng.gauss(100, 40))
                    self._noted(world, tgt.id, "hörde")
        friendly = {v.id for v in world.contacts if v.side == self.vessel.side}
        for tr in world.transients:
            if tr.source_id in friendly or tr.kind in ("splash", "uwt", "breakup"):
                continue
            hostile = tr.kind == "launch" and not tr.practice or (tr.kind == "explosion" and tr.source_id.startswith("T"))
            if tr.kind == "explosion" and not hostile:
                continue
            se = tr.level - self._tl(world, tr.x, tr.y, tr.depth) - noise - DT_PASSIVE
            if se <= 0:
                continue
            if hostile:
                self.roe = "lethal"
            if tr.kind in ("ping", "launch", "echosounder", "astern", "reload", "creak", "clatter", "repair",
                           "collision"):
                self._datum_from_bearing(world, tr.x, tr.y, 0.25 if tr.kind == "ping" else 0.3,
                                         depth_guess=max(20.0, tr.depth + self.rng.gauss(0, 40)))
                self._noted(world, tr.source_id, {"ping": "ping", "launch": "skott"}.get(tr.kind, "buller"))

    def glitter_factor(self, world: World, boat=None) -> float:
        """Utkiken ser plymen efter periskopet lättare i månglittret: på natten, när månen
        lyser nog och vi ligger åt månens håll sett från fartyget. Annars 1 (radarn)."""
        lt = world.env.light(world.time)
        if lt.daylight or lt.moon_light < MOON_SIL_LIGHT:
            return 1.0
        s, o = self.vessel.state, world._boat(boat).state
        b = bearing_to(s.x, s.y, o.x, o.y)
        return MOON_GLITTER_F if abs(angle_diff(b, lt.moon_az)) <= MOON_SIL_DEG else 1.0

    def _masts(self, world: World) -> None:
        for own in world.boats:
            self._masts_of(world, own)

    def _masts_of(self, world: World, own) -> None:
        """Utkiken och radarn mot en av båtarna: ytläge, torn eller master."""
        if own.sunk:
            return
        r = distance(self.vessel.state.x, self.vessel.state.y, own.state.x, own.state.y)
        sea = world.env.sea_state
        if own.surfaced or own.broached(world.time):     # i ytläge, eller tornet bröt ytan
            det_r = (6.0 + 4.0 * world.env.light(world.time).level) * radar_clutter_f(sea, True)
            p = 0.2                                     # dag 10, natt 6 nm i lugn sjö
        elif own.masts_up(world.time):
            det_r, p = self.MAST_NM * radar_clutter_f(sea), self.MAST_P * self.glitter_factor(world, own)
            if world.env.raining():
                det_r *= RAIN_RADAR_F           # regnklotter på radarn
        else:
            return
        if r < det_r and self.rng.random() < p:
            self._set_datum(world, own.state.x + self.rng.gauss(0, 0.05),
                            own.state.y + self.rng.gauss(0, 0.05), own.state.depth, 0.1, fix=True)
            self.last_contact_t = world.time
            self._noted(world, own.id, "ytläge" if own.surfaced else "torn" if own.broached(world.time) else "mast")
            if own.surfaced and (own.id == self.sight_id or world.time - self.sight_t > SIGHT_FRESH_S):
                self.sight_id, self.sight_t = own.id, world.time

    def _emissions(self, world: World) -> None:
        s = self.vessel.state
        for em in world.emissions:
            if not any(em.source_id == b.id for b in world.boats):
                continue
            r = distance(s.x, s.y, em.x, em.y)
            if em.kind == "radar" and r < 25:
                self._datum_from_bearing(world, em.x, em.y, 0.3, depth_guess=15.0)
                self._noted(world, em.source_id, "radar")
            elif em.kind == "lamp" and r < LAMP_SEEN_NM and not world.env.light(world.time).daylight and world.env.fog_vis() is None \
                    and not world.land_between(s.x, s.y, em.x, em.y):       # vår signallampa på natten (KM3b): blinket syns långt
                self._datum_from_bearing(world, em.x, em.y, 0.3, depth_guess=5.0)
                self._noted(world, em.source_id, "signallampa")
            elif em.kind == "hf" and r < 200:
                # pejlnätet: en kort sändning hinner de inte pejla, en lång pejlas skarpare
                if self.rng.random() >= df_probability(em.duration):
                    continue
                sigma = df_sigma(em.duration)
                self._set_datum(world, em.x + self.rng.gauss(0, sigma),
                                em.y + self.rng.gauss(0, sigma), 15.0, sigma + 0.5)
                self._noted(world, em.source_id, "sändning", s=em.duration, station=True)

    def _threats(self, world: World, noise: float) -> None:
        s = self.vessel.state
        for t in world.contacts:
            if not isinstance(t, Torpedo) or t.done or t.side != "own":
                continue
            se = t.radiated_level(world.env) - self._tl(world, t.state.x, t.state.y,
                                                        t.depth) - noise - DT_PASSIVE
            if se <= 0:
                continue
            if not t.spec.exercise:         # en övningstorped gör ingen jagare skarp (ÖT), men den går undan för den
                self.roe = "lethal"
            self.evade_until = world.time + 180
            s.order_course(bearing_to(t.state.x, t.state.y, s.x, s.y))
            s.order_speed(self.SPEED_EVADE)
            if t.id not in self.seen_torpedoes:
                self.seen_torpedoes.add(t.id)
                lx, ly = t.launch_xy
                self._set_datum(world, lx + self.rng.gauss(0, 0.7), ly + self.rng.gauss(0, 0.7),
                                100.0, 1.0)
                if t.owner_id is not None:
                    self._noted(world, t.owner_id, "torpedbana")

    def _ping(self, world: World, noise: float) -> None:
        s = self.vessel.state
        now = world.time
        world.emit(Transient("ping", s.x, s.y, 5.0, self.PING_LEVEL, self.vessel.id, now))
        self.next_ping = now + round(self.PING_INTERVAL[self.state] * self.temper.ping_mult) \
            + self.rng.randint(0, 3)
        echoes = []
        for tgt in [*world.boats, *[d for d in world.contacts if isinstance(d, Decoy)]]:
            if tgt.sunk or self._in_dead_zone(tgt):
                continue
            tl = self._tl(world, tgt.state.x, tgt.state.y, tgt.depth)
            se = acoustics.active_excess(self.PING_LEVEL, tl, tgt.target_strength,
                                         self._noise_toward(world, noise, tgt), DT_ACTIVE) \
                - self._wake_clutter(world, tgt) - bottom_clutter(world, tgt) \
                - shallow_reverb(world, tgt.state.x, tgt.state.y) \
                - sea_ping_loss_db(world.env.sea_state) \
                + self.rng.gauss(0, 3)
            if se > 0:
                echoes.append((tgt, se))
        if not echoes:
            return
        if self.datum is not None and len(echoes) > 1:
            px, py = self.datum.predict(now)
            tgt = min(echoes, key=lambda e: distance(px, py, e[0].state.x, e[0].state.y))[0]
        else:
            tgt = max(echoes, key=lambda e: e[1])[0]
        if now - self.last_contact_t > 120:
            world.mission["enemy_contacts"] = world.mission.get("enemy_contacts", 0) + 1
            if any(b is tgt for b in world.boats):
                world.tally("enemy_contacts", tgt.id)       # slutrapporten per båt (`World.separate`)
        self.last_contact_t = now
        self._set_datum(world, tgt.state.x + self.rng.gauss(0, 0.03),
                        tgt.state.y + self.rng.gauss(0, 0.03),
                        max(15.0, tgt.depth + self.rng.gauss(0, 35)), 0.08, fix=True)
        self._noted(world, tgt.id, "eko")

    def _in_dead_zone(self, tgt: Vessel) -> bool:
        s = self.vessel.state
        r_m = distance(s.x, s.y, tgt.state.x, tgt.state.y) * 1852.0
        return r_m < tgt.depth / math.tan(math.radians(DEAD_ZONE_DEG))

    def _outside_leash(self, px: float, py: float) -> bool:
        if self.leash_nm is None:
            return False
        m = self.leash_nm
        x0, y0, x1, y1 = self.box
        return not (x0 - m <= px <= x1 + m and y0 - m <= py <= y1 + m)

    def _beyond_leash(self, now: int) -> bool:
        if self.datum is None:
            return False
        return self._outside_leash(*self.datum.predict(now))

    # ------------------------------------------------------------------ beslut
    def step(self, world: World) -> None:
        if self.vessel.sunk:
            return
        noise = self._noise(world)
        s = self.vessel.state
        for tr in world.transients:
            if tr.kind == "explosion" and distance(s.x, s.y, tr.x, tr.y) < DEAF_NM:
                self.deaf_until = world.time + DEAF_S
        if world.time < self.deaf_until:
            self._masts(world)
            self._emissions(world)
            self._decide(world)
            return
        self._passive(world, noise)
        self._masts(world)
        self._emissions(world)
        self._threats(world, noise)
        if world.time >= self.next_ping and not (self.quiet_patrol and self.state == "patrol"):
            self._ping(world, noise)
        self._decide(world)

    def ramming(self, now: int) -> bool:
        return now - getattr(self, "ram_t", -10**9) <= 1

    def _ram(self, world: World) -> bool:
        """Rakt på ubåten i full fart, med förhåll (datumets fart), när den ligger grunt och vi ser den."""
        now, s, d = world.time, self.vessel.state, self.datum
        if self.roe != "lethal" or d is None or now - self.last_contact_t > self.RAM_FRESH_S or \
                d.sigma > self.RAM_SIGMA_NM or d.depth > self.RAM_DEPTH_M:
            return False
        px, py = d.predict(now)
        r = distance(s.x, s.y, px, py)
        if r > self.RAM_RANGE_NM:
            return False
        lead_s = r / max(self.SPEED_EVADE, 1.0) * 3600.0
        ax, ay = d.predict(now + int(lead_s))
        s.order_speed(self.SPEED_EVADE)
        s.order_course(bearing_to(s.x, s.y, ax, ay))
        self.ram_t = now
        return True

    # ------------------------------------------------------------------ båten i ytläge
    def surfaced_boat(self, world: World):
        """Båten jagaren själv ser i ytläge (`_masts_of`), eller None: då jagar den som vanligt. Gäller också en jagare
        som brutit jakten (`gave_up_t`, inget datum): dyker båten går den hem igen."""
        if self.sight_id is None or world.time - self.sight_t > SIGHT_FRESH_S:
            return None
        return next((b for b in world.boats if b.id == self.sight_id and b.surfaced and not b.sunk
                     and not self._outside_leash(b.state.x, b.state.y)), None)

    def _against_surfaced(self, world: World, boat) -> None:
        """Mot båten i ytläge: kanonerna och rammen med skarpa regler, annars följer jagaren den och signalerar."""
        now, s, o = world.time, self.vessel.state, boat.state
        self.state = "attack"
        self.held_t = None
        if self.hunt_t is not None:
            self.hunt_t = now           # den har båten framför sig: `_giving_up` räknas från att den dyker
        r = distance(s.x, s.y, o.x, o.y)
        if self.roe == "lethal":
            self._shoot(world, boat, r)
            if now < self.opening_until:
                s.order_speed(self.SPEED_OPEN)
            elif not self._ram(world):
                s.order_speed(self.SPEED_CLOSE + self.temper.close_add)
                s.order_course(bearing_to(s.x, s.y, o.x, o.y))
            return
        self._follow(boat)
        if r > SIGNAL_NM or world.land_between(s.x, s.y, o.x, o.y):
            return
        if now >= self.next_uwt:
            self.next_uwt = now + UWT_INTERVAL
            world.emit_em(Emission("lamp", s.x, s.y, self.vessel.id, now, target=boat.id))
        if world.epoch is not None:
            world.epoch.went_up(world, boat.id)         # framme vid båten, utan ett skott (B1)

    def _follow(self, boat) -> None:
        """Följer båten på `FOLLOW_NM`, åt det håll jagaren redan ligger: vägen dit korsar aldrig båten. Avståndet räknas
        också från där båten är om `FOLLOW_LEAD_S`, så att jagaren hinner undan när båten vänder mot den."""
        s, o = self.vessel.state, boat.state
        k, a = o.speed * FOLLOW_LEAD_S / 3600.0, math.radians(o.track)
        x, y = min(((o.x, o.y), (o.x + k * math.sin(a), o.y + k * math.cos(a))),
                   key=lambda p: distance(s.x, s.y, *p))
        off = distance(s.x, s.y, x, y) - FOLLOW_NM
        if abs(off) <= 0.1:
            s.order_course(o.track)
            s.order_speed(o.speed)
            return
        s.order_course(bearing_to(s.x, s.y, x, y) if off > 0 else bearing_to(x, y, s.x, s.y))
        s.order_speed(min(self.SPEED_CLOSE + self.temper.close_add, o.speed + min(16.0, 20.0 * abs(off))))

    def _shoot(self, world: World, boat, r: float) -> None:
        """En salva när båten är inom räckhåll och i sikte. Slumpen ur en egen ström (som `draw_temperament`)."""
        now, s, o = world.time, self.vessel.state, boat.state
        light = world.env.light(now)
        if now - self.salvo_t < GUN_SALVO_S or r > min(self.GUN_NM, light.visibility_nm) or \
                world.land_between(s.x, s.y, o.x, o.y):
            return
        if self.guns_rng is None:
            self.guns_rng = random.Random("kanoner" + repr(self.rng.getstate()[1][:8]))
        if self.guns_at != boat.id or now - self.salvo_t > GUN_LOST_S:
            self.guns_at, self.guns_from = boat.id, now
        self.salvo_t = now
        p = gun_hit_probability(r, now - self.guns_from, light.level, world.env.sea_state, self.GUN_NM)
        near, far = GUN_MISS_M
        off = near + (far - near) * max(0.0, 1.0 - (now - self.guns_from) / (GUN_RANGING_S + GUN_RAMP_S))
        miss = None if self.guns_rng.random() < p else off * self.guns_rng.uniform(0.6, 1.0)
        fire_guns(world, self.vessel, boat, miss, self.guns_rng, self.GUN_WEIGHT)

    def _attack_speed(self, now: int) -> float:
        """Farten in mot datumet: SPEED_ATTACK, eller med `overtake_kn` fortare än ubåten när jagaren hållit den
        `OVERTAKE_AFTER_S` utan att fälla (annars kom en jagare i 15 kn aldrig ikapp en ubåt i 13–15 kn på djupet och
        följde den i timmar, M3b 3.11)."""
        if self.overtake_kn is None or self.datum is None:
            return self.SPEED_ATTACK
        if self.held_t is None:
            self.held_t = now
        if now - self.held_t < OVERTAKE_AFTER_S:
            return self.SPEED_ATTACK
        v = math.hypot(self.datum.vx, self.datum.vy) + self.overtake_kn
        return min(self.vessel.state.max_speed, max(self.SPEED_ATTACK, v))

    def _ring(self, now: int) -> None:
        """Sök utåt i jaktgruppens ring: mot en punkt `RING_LEAD_NM` fram längs ringen åt sitt håll."""
        rs, s = self.search, self.vessel.state
        self.box = rs.box(now)
        r = rs.radius(now)
        b = bearing_to(rs.x, rs.y, s.x, s.y) if distance(rs.x, rs.y, s.x, s.y) > 0.05 else 0.0
        tb = math.radians(b + rs.turn * min(60.0, math.degrees(RING_LEAD_NM / max(r, 0.5))))
        tx, ty = rs.x + r * math.sin(tb), rs.y + r * math.cos(tb)
        s.order_speed(self.SPEED_SEARCH + self.temper.search_add + 3.0)
        s.order_course(bearing_to(s.x, s.y, tx, ty))

    def _aim(self, now: int) -> tuple[float, float]:
        """Punkten jagaren går mot och fäller på: där den tror att ubåten är nu (i passen med förhåll, `passteatern`)."""
        return self.datum.predict(now)

    def _giving_up(self, world: World) -> bool:
        """`give_up_s`/`patterns` (världspatrullen): har jagaren haft ubåten så länge utan att komma in och fälla, eller
        fällt sina skarpa, bryter den jakten. Tiden räknas från första anfallet (färsk kontakt; en jaktgrupp som söker
        kring en pejling har inte båten) så länge den har ett datum. True när den bryter nu."""
        if self.give_up_s is None and self.patterns is None:
            return False
        now = world.time
        if self.datum is None or self.state not in ("prosecute", "attack"):
            self.hunt_t = None
            return False
        if self.hunt_t is None:
            if self.state != "attack":
                return False        # söker på en pejling eller ett gammalt datum: har inte båten än
            self.hunt_t = now
        spent = self.patterns is not None and self.patterns <= 0 and now >= self.opening_until
        if not spent and (self.give_up_s is None or now - self.hunt_t < self.give_up_s):
            return False
        self.gave_up_t = now
        self.datum, self.state, self.held_t, self.hunt_t = None, "patrol", None, None
        key = "enemy_spent" if spent else "enemy_gave_up"
        world.mission[key] = world.mission.get(key, 0) + 1
        return True

    def _decide(self, world: World) -> None:
        now, s = world.time, self.vessel.state
        boat = self.surfaced_boat(world)
        if boat is None and self.guns_at is not None:
            self.guns_at = None             # båten dök: ny inskjutning om den kommer upp igen
        if now < self.evade_until:
            self.state = "evade"
            return
        if self.state == "evade":
            self.state = "prosecute" if self.datum else "patrol"
        if self._beyond_leash(now):
            self.datum = None               # utanför vår sektor: släpp jakten
            self.state = "patrol"
        if self.datum is not None and now - self.datum.t > DATUM_TIMEOUT * self.temper.timeout_mult:
            if self.search is not None and self.last_contact_t > self.search.t0:
                self.search.restart(*self.datum.predict(now), now)      # tappad: ringen om kring den
            self.datum = None
            self.state = "patrol"
        if self.datum is None and self.held_t is not None:
            self.held_t = None
        if boat is not None:
            self._against_surfaced(world, boat)
            return
        if self.datum is None and self.state in ("prosecute", "attack"):
            self.state = "patrol"           # hade brutit jakten, och båten i ytläge dök
        if self._giving_up(world):
            return

        fresh = now - self.last_contact_t <= 40
        if self.state == "patrol" and self.datum is not None:
            self.state = "prosecute"

        if self.state == "prosecute":
            if fresh and self.datum.sigma < self.temper.attack_sigma:
                self.state = "attack"
            else:
                px, py = self._aim(now)
                d = distance(s.x, s.y, px, py)
                if d > 1.0:
                    s.order_speed(self.SPEED_CLOSE + self.temper.close_add)
                    s.order_course(bearing_to(s.x, s.y, px, py))
                else:
                    s.order_speed(self.SPEED_SEARCH + self.temper.search_add)
                    if now >= self.next_search_turn:
                        self.next_search_turn = now + self.temper.turn_s
                        s.order_course(norm360(s.course + 90))
                return

        if self.state == "attack":
            if now < self.opening_until:
                s.order_speed(self.SPEED_OPEN)
                return
            if self._ram(world):
                return
            if now - self.last_contact_t > 90:
                self.state = "prosecute"
                return
            px, py = self._aim(now)
            s.order_speed(self._attack_speed(now))
            s.order_course(bearing_to(s.x, s.y, px, py))
            if self.roe == "signal" and now >= self.next_uwt:
                self.next_uwt = now + UWT_INTERVAL
                world.emit(Transient("uwt", s.x, s.y, 5.0, acoustics.UWT_LEVEL, self.vessel.id, now))
            if distance(s.x, s.y, px, py) < 0.12 and now >= self.attack_ready_t:
                practice = self.roe == "signal"
                drop_charges(world, self.vessel, px, py, self.datum.depth,
                             n=self.CHARGES[0] if practice else self.CHARGES[1],
                             practice=practice)
                self.attacks += 1
                if self.held_t is not None:
                    self.held_t = None
                if self.hunt_t is not None and (self.practice_counts or not practice):
                    self.hunt_t = now               # kom in och fällde: jakten går framåt
                if self.patterns is not None and not practice:
                    self.patterns -= 1
                if practice and self.escalate_after is not None \
                        and self.attacks >= self.escalate_after:
                    self.roe = "lethal"
                self.attack_ready_t = now + ATTACK_COOLDOWN
                self.opening_until = now + 90
            return

        if self.search is not None:
            self._ring(now)
            return
        # patrull (en stund i taget: skugga den sovjetiska spaningstrålaren, fishing.py)
        sh = self.shadow
        if sh is not None and not sh.sunk and now % SHADOW_PERIOD_S >= SHADOW_PERIOD_S - SHADOW_ON_S:
            r = distance(s.x, s.y, sh.state.x, sh.state.y)
            if r > SHADOW_NM:
                s.order_speed(self.patrol_speed)
                s.order_course(bearing_to(s.x, s.y, sh.state.x, sh.state.y))
            else:
                s.order_speed(max(3.0, sh.state.speed))
                s.order_course(sh.state.course)
            return
        s.order_speed(self.patrol_speed)
        m = self.PATROL_MARGIN
        x0, y0, x1, y1 = self.box
        if not (x0 - m <= s.x <= x1 + m and y0 - m <= s.y <= y1 + m):
            if "course" not in s.changing():
                c = bearing_to(s.x, s.y, (x0 + x1) / 2, (y0 + y1) / 2)
                s.order_course(norm360(c + self.rng.uniform(-40, 40)))
