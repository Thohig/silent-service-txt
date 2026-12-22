"""Periskopbilden: det utkiken såg vid senaste svepet (kunskap, inte sanning).

Vakthavande bygger en `PeriscopePicture` när svepet är klart och publicerar den
som `PeriscopeSighted`. `Knowledge.periscope` håller den senaste bilden, som
periskopvyn ritar. Inget här läser världen: hjälpfunktionerna räknar bara på
det utkiken mätte (avstånd, bedömd kurs) och på kända fartygstyper.

Synlig del: ögat sitter lågt i periskopet, så på långt håll döljs skrovet bakom
horisonten. Geografisk sikt i nm ≈ 2,08·√(höjd i m) för både öga och mål.
Vinkel på bogen (`aob`): bäringen från målet till oss mätt från målets bog,
positiv om vi ser dess styrbordssida. Dess osäkerhet följer av hur mycket av
fartyget som syns; på natten syns bara lanternorna.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .geo import angle_diff, norm360
from .reports import Quality

EYE_PERISCOPE_M = 1.5          # periskopets öga över vattnet på periskopdjup
EYE_BRIDGE_M = 8.0             # tornets brygga i ytläge
HORIZON_K = 2.08               # nm per √m (geografisk sikt med normal refraktion)

# fartygstyp -> (skrov, överbyggnad, mast) i meter över vattnet
HEIGHTS: dict[str, tuple[float, float, float]] = {
    "destroyer": (6.0, 14.0, 30.0),
    "merchant": (7.0, 16.0, 28.0),
    "moored": (7.0, 16.0, 28.0),
    "patrol": (2.5, 5.0, 9.0),
    "guardship": (5.0, 12.0, 25.0),
    "transport": (9.0, 22.0, 34.0),
    "tanker": (5.0, 13.0, 26.0),
    "ssbn": (1.5, 7.5, 10.0),        # Polarisbåt i ytläge: lågt däck, tornet
    "fishing": (2.0, 5.0, 10.0),
    "spytrawler": (2.5, 6.0, 18.0),  # antennerna
    "sub627": (1.5, 7.0, 9.0),       # en annan båt (Projekt 627A) i ytläge: lågt däck, tornet
    "sub627_masts": (0.0, 0.0, 2.5), # en annan båt på periskopdjup: bara masterna över vattnet
    "foxtrot": (1.5, 7.0, 9.5),      # Projekt 641 i ytläge
    "foxtrot_snorkel": (0.0, 0.0, 2.5),  # samma båt när den snorklar: snorkeln och periskopet
}
DEFAULT_HEIGHTS = (6.0, 14.0, 25.0)
# bara master över vattnet: inget skrov, inga lanternor, och de syns på kort håll (`detectable`)
MAST_KINDS = frozenset({"sub627_masts", "foxtrot_snorkel"})
# det utkiken kallar ett fartyg när bara lanternorna syns och plottet inte vet typen: (slag i bilden, ord)
UNKNOWN_SHIP = ("ship", "okänt fartyg")

# synlig del -> vinkel på bogen, 1σ i grader
AOB_SIGMA = {"helt": 8.0, "överbyggnad": 15.0, "mastoppar": 30.0, "ljus": 25.0}
TWILIGHT_AOB_F = 1.6           # en siluett i skymning eller månljus: kursen svårare att bedöma
SECTOR_HALF_DEG = 16.0         # en kort titt (periskop 047) ser så här långt åt sidorna


@dataclass(frozen=True)
class Optic:
    """En förstoring: synfält och hur väl man mäter med den. Låg för att söka, hög för att mäta
    (stadimetern); attackperiskop från tiden hade ungefär 1,5× och 6×."""
    key: str                    # "låg" eller "hög"
    power: float                # förstoring
    half_fov: float             # synfältets halva bredd, grader
    bearing_sigma: float        # grader
    range_rel: float            # avståndets σ = range_rel · r + range_abs
    range_abs: float
    aob_f: float                # kursbedömningens σ gånger detta


MAST_RADAR_NM = 2.0            # vår radar får eko från en annan båts master så här långt


@dataclass(frozen=True)
class BoatSighting:
    """En annan båt i samma hav (`World.boats`) som den ser ut för ögat och radarn: i ytläge hela
    båten (`sub627`), på periskopdjup bara masterna (`sub627_masts`); under ytan ingenting. Också en
    kontakt som bara visar masterna (en Foxtrot som snorklar, `Vessel.shows_as`). Har
    samma id som båten, så att sonar och optiken ger samma beteckning."""
    id: str
    kind: str
    state: object
    has_radar: bool = False            # dess radar sveper just nu (radarvarnaren)
    side: str = "other"
    sunk: bool = False
    gone: bool = False
    is_ship: bool = True
    depth: float = 0.0                 # det som syns ligger i vattenytan


def boats_in_view(world, boat) -> list[BoatSighting]:
    """De andra båtarna som syns ovan ytan från `boat` (sanning: bara sensorerna frågar)."""
    out = []
    t = world.time - 1          # som de stod förra sekunden: den andra båtens stationer kan gå efter våra
    for b in world.boats:
        if b is boat or b.sunk or b.sys.moored:         # de förtöjda vid kajen (7.6) hör till hamnen: ingen kontakt
            continue
        if b.surfaced or b.broached(t):
            kind = "sub627"
        elif b.masts_up(t):
            kind = "sub627_masts"
        else:
            continue
        out.append(BoatSighting(b.id, kind, b.state, has_radar=b.sys.radar_until > t))
    return out


def above_water(world, boat) -> list:
    """Kontakterna som ögat och radarn har att se från `boat` (sanning: bara sensorerna frågar): fartygen som de ser
    ut ovanför ytan (`Vessel.shows_as`), aldrig det som ligger under den; flyg, torpeder och annat som det är; sist
    de andra båtarna. Avstånd, sikt och ljus prövar den som tittar."""
    out = []
    for v in world.contacts:
        if v.is_ship:
            kind = v.shows_as()
            if kind is None:
                continue
            if kind != v.kind:
                v = BoatSighting(v.id, kind, v.state, has_radar=v.has_radar, side=v.side, sunk=v.sunk,
                                 gone=getattr(v, "gone", False))
        out.append(v)
    return out + boats_in_view(world, boat)


LOW = Optic("låg", 1.5, SECTOR_HALF_DEG, 1.0, 0.15, 0.05, 1.5)
HIGH = Optic("hög", 6.0, SECTOR_HALF_DEG / 4, 0.5, 0.08, 0.03, 1.0)
OPTICS = {"låg": LOW, "hög": HIGH}
CARRY_S = 600                  # föremål utanför en kort titt finns kvar i bilden så här länge
SIDELIGHT_ARC = 112.5          # lanternorna syns från rakt förut till 22,5° akter om tvärs


def horizon_nm(height_m: float) -> float:
    return HORIZON_K * math.sqrt(max(0.0, height_m))


def hidden_height_m(range_nm: float, eye_m: float) -> float:
    """Så mycket av ett mål på detta avstånd som ligger under horisonten."""
    beyond = range_nm - horizon_nm(eye_m)
    return 0.0 if beyond <= 0 else (beyond / HORIZON_K) ** 2


def visible_part(kind: str, range_nm: float, eye_m: float, wave_m: float = 0.0) -> str:
    """helt, överbyggnad eller mastoppar, ur avstånd och ögonhöjd; vågtopparna (wave_m)
    skymmer lika mycket till."""
    hull, sup, _mast = HEIGHTS.get(kind, DEFAULT_HEIGHTS)
    hidden = hidden_height_m(range_nm, eye_m) + wave_m
    if hidden < 0.5 * hull:
        return "helt"
    if hidden < sup:
        return "överbyggnad"
    return "mastoppar"


DETECT_ARCMIN = 1.5            # skenbar höjd × förstoring som behövs för att se ett fartyg
MAST_ARCMIN = 4.5              # … och en ensam smal mast (snorkel, periskop): tre gånger så nära
MAST_SEEN_NM = 4.0             # längre bort aldrig, som jagarens utkik mot våra (`enemy.DestroyerAI.MAST_NM`)


def exposed_height_m(kind: str, range_nm: float, eye_m: float) -> float:
    """Så mycket av fartyget (till masttoppen) som syns över horisonten."""
    return HEIGHTS.get(kind, DEFAULT_HEIGHTS)[2] - hidden_height_m(range_nm, eye_m)


def apparent_arcmin(height_m: float, range_nm: float) -> float:
    """Skenbar höjd i bågminuter."""
    return math.degrees(height_m / max(range_nm * 1852.0, 1.0)) * 60.0


def detectable(kind: str, range_nm: float, eye_m: float, power: float,
               wave_m: float = 0.0) -> bool:
    """Syns fartyget i en optik med denna förstoring? Det som ligger under horisonten aldrig;
    annars om dess skenbara höjd över horisonten gånger förstoringen är minst DETECT_ARCMIN.
    Med hög förstoring (6×) är det ungefär allt över horisonten, med låg (1,5×) tappas små
    och avlägsna fartyg (en patrullbåt bortom ~7 nm, mastoppar vid horisonten). Bara master (`MAST_KINDS`)
    är smala och syns på kort håll: i sjögång 3 ~1,2 nm i låg och ~3,5 nm i hög förstoring."""
    h = exposed_height_m(kind, range_nm, eye_m) - wave_m
    masts = kind in MAST_KINDS
    if h <= 0 or masts and range_nm > MAST_SEEN_NM:
        return False
    return apparent_arcmin(h, range_nm) * power >= (MAST_ARCMIN if masts else DETECT_ARCMIN)


# sjögången: signifikant våghöjd (m) per Beaufort 0–7 (öppet hav, utvecklad sjö, förenklat)
WAVE_M = (0.0, 0.1, 0.3, 0.6, 1.0, 2.0, 3.0, 4.0)


def wave_height_m(beaufort: int) -> float:
    return WAVE_M[min(max(int(beaufort), 0), len(WAVE_M) - 1)]


def wave_period_s(beaufort: int) -> float:
    """Sjöns period (s): längre vågor i hårdare vind."""
    return 5.0 + min(max(int(beaufort), 0), 7)


def crest_m(beaufort: int, t: int) -> float:
    """Vågtoppen vid periskopet just nu (m över medelytan): höga toppar sköljer över okularet.
    Toppen kommer en kvarts period efter sjöns sug (båten dras upp i vågdalen)."""
    h = wave_height_m(beaufort)
    return 0.8 * h * math.sin(2 * math.pi * t / wave_period_s(beaufort) - math.pi / 2)


def sea_sigma_f(beaufort: int) -> float:
    """Bedömningarna i grov sjö: avståndet (stadimetern mot en gungande horisont) och kursen
    har så här mycket större σ; 1 till och med Beaufort 3, sedan 10 % per steg."""
    return 1.0 + 0.1 * max(0, int(beaufort) - 3)


# händelser utkiken kan se: hur högt de når (m) och hur länge de syns (s). Ett plask från en
# sonoboj eller en sjunkbomb i vattnet, en vattenpelare från en sjunkbomb, eld och rök från en träff
EVENT_HEIGHT_M = {"splash": 5.0, "column": 25.0, "hit": 60.0}
EVENT_S = {"splash": 6, "column": 10, "hit": 60}
FLASH_NM = 12.0                # en explosion syns på natten så här långt (blixten)


def event_visible(kind: str, range_nm: float, eye_m: float, wave_m: float = 0.0) -> bool:
    """Syns händelsen över horisonten och vågorna? Det som når högre än horisonten skymmer
    plus vågtopparna syns; ett lågt plask försvinner alltså fort med avståndet och i grov sjö."""
    return EVENT_HEIGHT_M[kind] - hidden_height_m(range_nm, eye_m) > wave_m


def aob_quality(sigma_deg: float) -> Quality:
    if sigma_deg <= 10:
        return Quality.GOD
    if sigma_deg <= 20:
        return Quality.OSAKER
    return Quality.DALIG


def angle_on_bow(bearing_to_target: float, target_course: float) -> float:
    """Vinkel på bogen: + styrbord, − babord (vi ser målets styrbords-/babordssida)."""
    return angle_diff(norm360(bearing_to_target + 180.0), target_course)


def lights(aob: float) -> tuple[str, ...]:
    """Lanternorna vi ser vid denna vinkel på bogen."""
    if abs(aob) <= SIDELIGHT_ARC:
        return ("topp", "grön" if aob > 0 else "röd")
    return ("akter",)


def range_quality(range_nm: float, sigma_nm: float) -> Quality:
    rel = sigma_nm / max(range_nm, 0.01)
    if rel <= 0.1:
        return Quality.SAKER
    if rel <= 0.25:
        return Quality.GOD
    if rel <= 0.5:
        return Quality.OSAKER
    return Quality.DALIG


@dataclass
class Judgement:
    """Utkikens bedömningsfel för ett föremål (i σ), fasta en stund så att bilden
    inte fladdrar. Varje fält skalas med sensorns egen σ."""
    t: int
    bearing: float
    range_rel: float
    range_abs: float
    course: float
    speed: float


class Judges:
    """Bedömningarna per föremål. En ny dras när den gamla är hold_s gammal, eller
    inte är yngre än `since` (när periskopet hissades: varje titt är en ny bedömning)."""

    def __init__(self, hold_s: int):
        self.hold_s = hold_s
        self._j: dict[str, Judgement] = {}

    def get(self, key: str, now: int, rng, since: int = -10**9) -> tuple[Judgement, bool]:
        """Bedömningen för key; sant om den är ny (dragen nu)."""
        j = self._j.get(key)
        if j is not None and now - j.t < self.hold_s and j.t > since:
            return j, False
        g = rng.gauss
        j = Judgement(now, g(0, 1), g(0, 1), g(0, 1), g(0, 1), g(0, 1))
        self._j[key] = j
        return j, True


@dataclass(frozen=True)
class SightedObject:
    """Ett föremål i periskopet, som utkiken bedömde det."""
    kind: str                       # siluett: destroyer, merchant, patrol, moored, aircraft, station, net;
                                    # "ship" när bara lanternorna syns och typen inte är känd (UNKNOWN_SHIP)
    label: str                      # ord i rapporten: "jagare", "handelsfartyg", "okänt fartyg" …
    bearing: float                  # sann bäring (beräknad)
    range_nm: float
    range_quality: Quality
    designation: str | None = None  # plottets beteckning (S-1 …), om fartyg
    visible: str = "helt"           # helt, överbyggnad, mastoppar, ljus
    aob: float | None = None        # vinkel på bogen, + styrbord
    aob_quality: Quality = Quality.DALIG
    course: float | None = None
    speed: float | None = None
    lights: tuple[str, ...] = ()
    detail: str = ""                # t.ex. "lågt" för flyg, "grinden öppen" för nätet
    seen_t: int = -1                # när utkiken såg det (äldre än bilden: från ett tidigare svep)


@dataclass(frozen=True)
class IceBearing:
    """Isen i en riktning: avstånd till kanten (None = öppet så långt vi ser), vall."""
    bearing: float
    edge_nm: float | None
    ridged: bool = False


@dataclass(frozen=True)
class LandBearing:
    """Land i en riktning: avstånd till stranden, bedömt med ögat (bryggan, periskopet)."""
    bearing: float
    range_nm: float


# händelser utkiken ser (SightedObject.kind) utöver fartyg, flyg och ljus
EVENT_KINDS = ("splash", "column", "hit", "wake")


@dataclass(frozen=True)
class PeriscopePicture:
    t: int
    day: bool
    visibility_nm: float
    own_course: float               # vår kurs när bilden togs (för remsans "rätt förut")
    eye: str                        # "periskop" eller "brygga"
    objects: tuple[SightedObject, ...] = ()
    sector: float | None = None     # kort titt mot denna bäring (± SECTOR_HALF_DEG), annars runt
    ice: tuple[IceBearing, ...] = ()
    land: tuple[LandBearing, ...] = ()
    # himlen som utkiken ser den: ljusfasen (dag, skymning, nautisk, natt), gryning eller
    # skymning, solen (höjd, azimut) och månen (höjd, azimut, belyst andel, tilltagande)
    phase: str = ""
    morning: bool = False
    sun: tuple[float, float] | None = None
    moon: tuple[float, float, float, bool] | None = None
    sea_state: int = 3              # sjögången utkiken ser (Beaufort)
    power: str = "låg"              # periskopets förstoring när bilden togs (låg, hög)
    cloud: float = 0.0              # molntäcket 0–1 som utkiken ser det (skymmer månen och stjärnorna)
    weather: str | None = None      # "rain" eller "fog" just nu (sim/weather.py Showers.kind), annars None

    def ships(self) -> list[SightedObject]:
        return [o for o in self.objects if o.designation is not None]


def sky_of(light, env=None) -> dict:
    """Himlen ur ljuset (`environment.Light`) till bildens fält, med molnen; med `env` också regnet
    eller dimman (`Environment.showers`) som utkiken ser."""
    out = {"phase": light.phase, "morning": light.morning,
           "sun": (light.sun_elev, light.sun_az),
           "moon": (light.moon_elev, light.moon_az, light.moon_frac, light.waxing),
           "cloud": light.cloud}
    if env is not None and env.showers is not None:
        out["weather"] = env.showers.kind
    return out


def in_sector(bearing: float, sector: float | None) -> bool:
    return sector is None or abs(angle_diff(bearing, sector)) <= SECTOR_HALF_DEG


def carried(prev: PeriscopePicture | None, now: int, looked,
            fresh: list[SightedObject]) -> list[SightedObject]:
    """Föremål från förra bilden där okularet inte har varit (looked(bäring) falskt)
    och som inte syns nu: de ritas som äldre (seen_t)."""
    if prev is None:
        return []
    seen = {o.designation for o in fresh if o.designation}
    return [o for o in prev.objects
            if not looked(o.bearing) and 0 <= o.seen_t and now - o.seen_t <= CARRY_S
            and (o.designation is None or o.designation not in seen)]
