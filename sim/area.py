"""Havsområdena (sanning): platsen, havet och kalendern för ett område i världen (`docs/historik/VARLDEN.md` § 3).

Ett område är det som står kvar när situationen tas bort ur ett scenario (`docs/historik/PLAN_VARLDEN_D3.md` beslut 11):
platsen (latitud och longitud för solen och månen), storleken, sjögången och vädret, botten, den civila
trafiken och flyget. Krigspatrullen (`scenario/krig.py`) bygger sitt hav ur `KARIBIEN_KRIG`; världspatrullen
(`scenario/varld.py`) ur `KARIBIEN`, samma hav i större skala. Clyde (7.1) ur `CLYDE`; Barents (7.2) är två områden:
`KOLA` (Kolafjorden och övningsområdet utanför, `scenario/ovning.py`) och `NORD3` (packisen i Nord-3, `arktis` och
`duell`). Karibiens kvadrater (7.3) är var sitt område: `KVADRAT7` (`kuba`), `KVADRAT12` (`konvoj`) och `KARIBIEN_KRIG`
(`krig`). Norska havet (7.4) är `NORSKA`, och `svansen` spelar i mitten av det (`NORSKA_SVANSEN`).

**Kalendern** (`Calendar`) är det som rör sig i området oavsett båtarna: konvojernas och styrkornas
avgångar längs rutterna, fartygen som ligger på ankarplatserna och fiskebåtarnas resor till fiskelägena
(`Ground`, 3.9: nattfiskare ut på kvällen och hem på morgonen, dagbåtar tvärtom). Den dras en gång ur områdets frö när
området skapas, och krigsskådeplatsen (`theatre.WorldTheatre`) lägger ut det när tiden kommer. Ingen
händelse läggs ut för en viss båt, och ingen dras om under spelet.

**Krisens kalender** (`Crisis`, 3.13) är det som händer på fasta dagar och klockslag i oktober 1962, i spelets
historia (kriget från den 28): blockadlinjen dras genom området och flyttas, Moskva beordrar fartygen att vända,
beredskapen höjs, huvudstyrkan går mot Kuba. Den står i områdets definition, inte i fröet; bara händelsernas egen slump
(fartygens placering) dras, ur en egen ström sist i kalendern. Epoken i M7 bygger vidare på samma kalender.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

from typing import TYPE_CHECKING

from .air import AirDef
from .environment import TIDE_PERIOD_S, ArcticProfile, Clouds, Environment, TidalStream
from .clyde import POLARIS_ROUTE
from .entry import FIRM, NORTHEAST, Entry
from .seabed import CLYDE_HOLY_LOCH, CLYDE_LIGHTS, CLYDE_SIZE_NM, Lighthouse
from .traffic import Lane, TrafficDef
from .weather import Showers, Weather

if TYPE_CHECKING:
    from .ice import IceField
    from .seabed import Seabed
    from .world import World

OUT_OF_AREA_NM = 5.0        # handelsfartyg och fiskebåtar så här långt utanför området (och långt från båtarna) är borta
MOORED_GONE_S = 2 * 3600    # världen (7.1): ett handelsfartyg som förtöjt i hamn är borta efter så här lång tid


@dataclass(frozen=True)
class Route:
    """En rutt genom området (beräknade koordinater, nm): konvojerna (`anfall`) och styrkorna (`spaning`)
    går från start mot end, med `side_nm` spridning i sidled vid start (1σ)."""
    name: str
    start: tuple[float, float]
    end: tuple[float, float]
    kind: str                                   # "anfall" (konvoj) eller "spaning" (landstigningsstyrka)
    every_s: tuple[int, int]                    # tid mellan avgångarna (likformigt)
    side_nm: float = 3.0


@dataclass(frozen=True)
class Anchorage:
    """En ankarplats: fartyg kommer och ligger där en tid, bevakade av en jagare (`foto`)."""
    name: str
    at: tuple[float, float]
    every_s: tuple[int, int]                    # tid mellan ankringarna
    stay_s: tuple[int, int]                     # så länge de ligger där


@dataclass(frozen=True)
class Ground:
    """Ett fiskeläge (3.9): fiskebåtarna går ut från `home` (vid eller utanför kanten), trålar i rutan `box`
    (x0, y0, x1, y1) och går hem igen. `night` båtar fiskar natten med lampor (ut `night_out`, hem `night_home`,
    klockslag i sekunder efter midnatt, ±`jitter_s`), `day` båtar dagen (`day_out`, `day_home`). Antalen är
    (lägst, högst) och dras per dygn."""
    name: str
    box: tuple[float, float, float, float]
    home: tuple[float, float]
    night: tuple[int, int] = (0, 0)
    day: tuple[int, int] = (0, 0)
    night_out: int = 17 * 3600
    night_home: int = 6 * 3600
    day_out: int = 6 * 3600
    day_home: int = 17 * 3600
    jitter_s: int = 90 * 60


@dataclass(frozen=True)
class IceCamp:
    """En station på isen i världen (7.2 (3)): sanningens id, namnet på kortet och i ordern, läget vid start, och om
    den är främmande (`arctic.ForeignStation`: sonar tar den aldrig för vår drivstation). Den driver med isen
    (`arctic.DriftStation`); driver den ut ur området läggs en ny station ut där den började (`arctic.IceCamps`)."""
    id: str
    name: str
    x: float
    y: float
    foreign: bool = False


@dataclass(frozen=True)
class SubPatrol:
    """En ubåt som patrullerar i området efter kalendern (3.12): kommer in från `entry` (utanför kanten), patrullerar
    rutan `box` (x0, y0, x1, y1) i `stay_s` från att den gått in och går sedan ut samma väg. `kind` är "foxtrot"
    (sovjetisk; `name` är båtens namn i stabens telegram: B-36 vid Kuba, B-94 i Norska havet) eller "ssn" (amerikansk
    jaktubåt); en åt gången per patrull, `every_s` mellan dem."""
    name: str
    kind: str
    box: tuple[float, float, float, float]
    entry: tuple[float, float]
    every_s: tuple[int, int]
    stay_s: tuple[int, int]


@dataclass(frozen=True)
class Transit:
    """Ett fartyg som går en fast väg genom området efter kalendern (7.1, Clyde: Polarisbåtarna ut ur Holy Loch och in
    igen; `clyde.TransitAI`). `kind` är fartygets sort ("ssbn"); den första avgången efter `first_s`, sedan `every_s`
    mellan dem. `slow_legs` brytpunkter i `slow_kn` först (ut ur Holy Loch), sedan `speed_kn`."""
    name: str
    kind: str
    route: tuple[tuple[float, float], ...]
    first_s: tuple[int, int]
    every_s: tuple[int, int]
    speed_kn: float = 10.0
    slow_legs: int = 0
    slow_kn: float = 5.0
    moor: bool = False      # vägen slutar i hamn: förtöjd där (in i Holy Loch), annars ut ur området


@dataclass(frozen=True)
class PatrolDef:
    """Områdets patruller efter beredskapen i ett kustområde (7.1; utan den gäller Karibiens: jagare från söder i rutor
    på 30 nm, `campaign.PATROL_*`). `base` patrullerar i lugn (utöver den fasta bevakningen, `GuardDef`), en till för
    varje `step` i beredskapen upp till `max`. De kommer från och går hem till den närmaste av `bases` och patrullerar
    en av rutorna `boxes`. Jaktgrupperna efter en pejling kommer också från baserna (inte från en slumpad bäring,
    som skulle lägga dem på land). `kind`: "patrol" (patrullbåt, `harbor.PatrolBoatAI`) eller "destroyer". Öppet hav
    (7.4, Norska havet): `leash_nm` None (jakten har ingen gräns kring rutan), `hunt_from_base` falskt (jaktgruppen är
    redan till sjöss och kommer från en slumpad bäring, som i Karibien) och `harbor` falskt (baserna är punkter där
    jagarna går ut ur området, ingen hamn: den som går hem fortsätter förbi och tas bort först långt från båtarna)."""
    kind: str
    base: int
    max: int
    step: float
    bases: tuple[tuple[float, float], ...]
    boxes: tuple[tuple[float, float, float, float], ...]
    speed_kn: float = 9.0
    leash_nm: float | None = 4.0
    hunt_from_base: bool = True
    harbor: bool = True


@dataclass(frozen=True)
class Crisis:
    """En händelse i krisens kalender (3.13): på dagen `day` i oktober 1962, klockan `clock` (sekunder efter midnatt,
    områdets tid). `kind`:
    - "linje": blockadlinjen dras (eller flyttas) längs `line` (x0, y0, x1, y1); jagarna på linjen stoppar fartygen
      mot Kuba (`traffic.MerchantAI`), och staben säger var den går;
    - "vänd": Moskva beordrar de sovjetiska fraktfartygen mot Kuba att vända; inga nya går in;
    - "beredskap": fiendens beredskap höjs till minst `level` (`Readiness.floor`) och sjunker inte under den igen;
    - "styrka": en styrka avgår längs rutten `route` (som en avgång i kalendern, `kind` "spaning").
    `text`: områdets eget telegram från staben ({area} är områdets namn); tomt: `campaign.CRISIS_TEXT` (Kuba)."""
    name: str
    day: int
    clock: int
    kind: str
    line: tuple[float, float, float, float] | None = None
    route: str = ""
    level: float = 0.0
    text: str = ""


@dataclass(frozen=True)
class TideDef:
    """Tidvattnet i ett kustområde (7.1, Clyde): floden sätter mot `flood_set`; den starkaste farten (`peak_kn`,
    lägst och högst) och fasen dras ur fröet."""
    flood_set: float
    peak_kn: tuple[float, float]

    def draw(self, rng: random.Random) -> TidalStream:
        return TidalStream(flood_set=self.flood_set, peak_kn=rng.uniform(*self.peak_kn),
                           phase_s=rng.uniform(0, float(TIDE_PERIOD_S)))


@dataclass(frozen=True)
class CloudDef:
    """Molnen (7.1, Clyde): täcket `cover` (lägst, högst) med uppklarningar (`break_s` långa, `gap_s` emellan, den
    första efter `first_s`), dragna ur fröet."""
    cover: tuple[float, float]
    first_s: tuple[int, int]
    break_s: tuple[int, int]
    gap_s: tuple[int, int]

    def draw(self, rng: random.Random, horizon_s: int) -> Clouds:
        breaks = []
        t = rng.randint(*self.first_s)
        while t < horizon_s:
            dur = rng.randint(*self.break_s)
            breaks.append((t, t + dur))
            t += dur + rng.randint(*self.gap_s)
        return Clouds(cover=rng.uniform(*self.cover), breaks=tuple(breaks))


@dataclass(frozen=True)
class GuardDef:
    """Områdets fasta bevakning (7.1, Clyde): en hydrofonlinje (`phones`: x0, x1, y, avstånd mellan hydrofonerna) och
    patrullbåtar som patrullerar var sin ruta (x0, y0, x1, y1), tysta i fred (lyssnar, pingar först när de söker)."""
    phones: tuple[float, float, float, float] | None = None
    boxes: tuple[tuple[float, float, float, float], ...] = ()
    speed_kn: float = 6.0
    leash_nm: float = 2.0

    def populate(self, world: World, rng: random.Random) -> list:
        """Hydrofonerna och båtarna (`harbor.HarborDefense`) i världen; ger båtarnas AI."""
        from .entities import Vessel
        from .harbor import HarborDefense, HydrophoneLine, PatrolBoatAI, hydrophone_points
        from .ship import ShipState
        phones = None
        if self.phones is not None:
            x0, x1, y, spacing = self.phones
            phones = HydrophoneLine(hydrophone_points(x0, x1, y, spacing), random.Random(rng.random()))
        boats = []
        for i, box in enumerate(self.boxes, start=1):
            pb = Vessel(f"PB{i}", "patrol",
                        ShipState(x=rng.uniform(box[0], box[2]), y=rng.uniform(box[1], box[3]),
                                  course=rng.uniform(0, 360), speed=self.speed_kn, turn_rate=4.0, accel=0.5,
                                  max_speed=24),
                        side="enemy", has_radar=True)
            world.contacts.append(pb)
            boat = PatrolBoatAI(pb, random.Random(rng.random()), area=world.size_nm, patrol_speed=self.speed_kn,
                                box=box, leash_nm=self.leash_nm)
            boat.quiet_patrol = True            # fred: lyssnar, pingar först när den söker
            world.ais.append(boat)
            boats.append(boat)
        world.spawners.append(HarborDefense(hydrophones=phones, net=None, boats=boats))
        return boats


@dataclass(frozen=True)
class TrawlDef:
    """Fiskebåtar som trålar i en ruta hela tiden (7.1, Clyde; jfr fiskelägena `Ground`, som går ut och hem):
    `n` båtar i rutan (x0, y0, x1, y1), där vattnet är djupare än `min_depth_m`."""
    box: tuple[float, float, float, float]
    n: int
    min_depth_m: float = 30

    def populate(self, world: World, rng: random.Random, seabed: Seabed, first: int = 1) -> None:
        from .clyde import DepthBand, FishingAI
        from .entities import Vessel
        from .ship import ShipState
        box = self.box
        for i in range(self.n):
            for _ in range(30):
                fx, fy = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
                if seabed.depth_at(fx, fy) > self.min_depth_m:
                    break
            fb = Vessel(f"F{first + i}", "fishing", ShipState(x=fx, y=fy, course=rng.uniform(0, 360),
                                                              speed=3.5, turn_rate=3.0, accel=0.2,
                                                              max_speed=9),
                        side="neutral")
            world.contacts.append(fb)
            world.ais.append(FishingAI(fb, random.Random(rng.random()), box,
                                       DepthBand(seabed, self.min_depth_m)))


@dataclass(frozen=True)
class IceDef:
    """Packisen (7.2, Nord-3): isfältet (`ice.IceField`: iskölar, råkar, vakar) dras ur fröet och driver mot `drift_set`
    i `drift_kn`."""
    drift_set: float
    drift_kn: float
    size_nm: float = 20.0

    def draw(self, rng: random.Random, drift_kn: float | None = None) -> IceField:
        """Isfältet ur en egen ström dragen ur `rng` (`drift_kn`: en annan drift än områdets, duellens 0,2 kn)."""
        from .ice import IceField
        return IceField(random.Random(rng.random()), size_nm=self.size_nm, drift_set=self.drift_set,
                        drift_kn=self.drift_kn if drift_kn is None else drift_kn)


@dataclass(frozen=True)
class FairwayDef:
    """Farleden genom en fjord (7.2, Kolafjorden): fartygen går ut och in längs fjordens mittlinje (`seabed.Fjord.path`,
    dragen med botten), `keep_right_nm` till styrbord om mitten; ut till `out_nm` bortom kortets norra kant, in från
    `in_nm` bortom den."""
    keep_right_nm: float
    per_hour: float
    speed: tuple[float, float]
    out_nm: float
    in_nm: float
    width_nm: float

    def lanes(self, path: list[tuple[float, float]], size: float) -> tuple[Lane, Lane]:
        from .geo import offset_starboard
        out_pts = offset_starboard(path, self.keep_right_nm)
        in_pts = offset_starboard(list(reversed(path)), self.keep_right_nm)
        return (Lane("ut", start=out_pts[0], end=(out_pts[-1][0], size + self.out_nm), per_hour=self.per_hour,
                     speed=self.speed, via=tuple(out_pts[1:])),
                Lane("in", start=(in_pts[0][0], size + self.in_nm), end=in_pts[-1], per_hour=self.per_hour,
                     speed=self.speed, via=tuple(in_pts[:-1])))


_FIXED_SEABEDS: dict[tuple, tuple] = {}         # områdets nyckel → (definitionen, botten, kortet): de fasta korten


def date_day(date: str) -> int:
    """Dagen räknad från oktober ur områdets datum ("28 OKTOBER 1962" ⇒ 28, "2 NOVEMBER 1962" ⇒ 33)."""
    day, month = date.split()[:2]
    return int(day) + (31 if month == "NOVEMBER" else 0)


@dataclass(frozen=True)
class AreaDef:
    """Ett havsområde (sanning, fast): platsen, havet och det som går i det."""
    key: str
    name: str                                   # som besättningen säger det ("kvadrat 14")
    place: tuple[float, float]                  # (latitud, longitud): solen och månen
    size_nm: float
    start_clock: int                            # sekunder efter midnatt när området börjar
    date: str                                   # i ordern, "28 OKTOBER 1962"
    sea_state: int
    weather: tuple[int, int, int] | None        # (lägsta, högsta, prognosen) sjögång; None: fast (`sea_state`)
    rain_per_h: float
    fog_per_h: float
    traffic: TrafficDef
    air: AirDef | None                          # flyget; None: inget
    routes: tuple[Route, ...] = ()
    anchorages: tuple[Anchorage, ...] = ()
    grounds: tuple[Ground, ...] = ()
    subs: tuple[SubPatrol, ...] = ()
    crisis: tuple[Crisis, ...] = ()
    # kustområdena (7.1, Clyde): klockan (None: efter longituden), havsbruset och strömmen (None: havets), botten
    # (`seabed.AREA_SEABEDS`, och kortets fel), fyrarna, tidvattnet, molnen, den fasta bevakningen, trålarna och
    # lederna som slutar gå vid en viss tid (ledens namn, klockslag: färjan)
    utc_offset_h: float | None = None
    background_noise: float | None = None
    current_kn: float | None = None
    seabed: str = ""
    chart_seed: int | None = None               # fast kort (7.1): botten och kortet ur det här fröet, inte spelets
    chart_err_nm: float = 0.5
    chart_miss_p: float = 0.25
    lights: tuple[Lighthouse, ...] = ()
    tide: TideDef | None = None
    clouds: CloudDef | None = None
    guard: GuardDef | None = None
    trawls: tuple[TrawlDef, ...] = ()
    lane_until: tuple[tuple[str, int], ...] = ()
    # i världen (7.1, `scenario/varld.py`, `campaign.WorldTheatre`): krig eller fred (ordern, insatsreglerna), fartygen
    # på fasta vägar, patrullerna, fartygen som ligger förtöjda (x, y, kurs), platserna på kortet (namn, x, y), där
    # båtarna går in (7.9, `entry.Entry`; tomt: mitt i området), hur långt från varandra och från fientliga fartyg de
    # helst börjar, och om helikoptrarna flyger
    at_war: bool = True
    transits: tuple[Transit, ...] = ()
    patrol: PatrolDef | None = None
    moored: tuple[tuple[float, float, float], ...] = ()
    places: tuple[tuple[str, float, float], ...] = ()
    entries: tuple[Entry, ...] = ()
    apart_nm: float = 15.0
    start_clear_nm: float = 12.0
    staff_most: int | None = None       # högst så många medbåtar (M10.3); None: serverns antal
    helos: bool = True
    # Barents (7.2): havets ljudprofil ("arctic": `environment.ArcticProfile`, under isen; annars språngskiktet), strömmens
    # riktning, sikten i mörker (polarnatten), packisen och farleden genom fjorden
    profile: str = ""
    current_set: float | None = None
    night_visibility_nm: float | None = None
    ice: IceDef | None = None
    fairway: FairwayDef | None = None
    # stationerna på isen i världen (7.2 (3)): läget vid start; de driver med isen (`arctic.IceCamps`) och står i ordern
    # där de ligger när båten går in (`scenario/varld.py`)
    stations: tuple[IceCamp, ...] = ()
    # Karibien och Norska havet (7.3): prognosens senare steg efter `weather` ((simtid, sjögång), kvadrat 7: tilltagande)
    weather_later: tuple[tuple[int, int], ...] = ()
    # fast kort (7.3 (2)): ett utsnitt ur ett annat områdes fasta kort (områdets nyckel, origo x0, y0 där), som kvadraterna
    # ur Karibiens; och om botten dras sist i världen (Karibien: fröets ordning som förut)
    window: tuple[str, float, float] | None = None
    seabed_last: bool = False
    # havet hör till världen på servern (7.8, V1): dagen då den börjar, samma för alla haven (`epok.WORLD_DAY`; klockan är
    # där världens, inte `start_clock`). Tomt: havet har ingen epok. Ett hav som pågår minns sin egen dag (`epok.Epoch.start`)
    epoch_start: str = ""

    @property
    def clear_firm(self) -> bool:
        """Går `start_clear_nm` före avståndet till de andra båtarna (`entry.FIRM`)? Ur nyckeln, inte ett fält: ett hav som sparats
        före regeln har den också."""
        return self.key in FIRM

    def crisis_t(self, c: Crisis) -> int:
        """Simtiden för en händelse i krisens kalender (0 = när området börjar)."""
        return (c.day - date_day(self.date)) * 86400 + c.clock - self.start_clock

    def environment(self, clock_start: int | None = None, **extra) -> Environment:
        """Havet vid start: sjögången, vädret, regnet och dimman, platsen och klockan (`clock_start`: en annan
        starttid än områdets). `extra`: det som dragits ur fröet (botten, tidvattnet, molnen)."""
        from .scenario.common import _place
        kw = dict(extra)
        if self.weather is not None:
            lo, hi, fc = self.weather
            kw["weather"] = Weather(lo, hi, trend=((0, fc),) + self.weather_later)
        if self.background_noise is not None:
            kw["background_noise"] = self.background_noise
        if self.current_kn is not None:
            kw["current_kn"] = self.current_kn
        if self.lights:
            kw["lights"] = self.lights
        if self.current_set is not None:
            kw["current_set"] = self.current_set
        if self.night_visibility_nm is not None:
            kw["night_visibility_nm"] = self.night_visibility_nm
        if self.profile == "arctic":
            kw["profile"] = ArcticProfile()
        return Environment(showers=Showers(rain_per_h=self.rain_per_h, fog_per_h=self.fog_per_h),
                           clock_start=self.start_clock if clock_start is None else clock_start,
                           sea_state=self.sea_state, **_place(self.place, utc_offset_h=self.utc_offset_h), **kw)

    def make_seabed(self, rng: random.Random, size_nm: float | None = None,
                    start: tuple[float, float] | None = None) -> tuple[Seabed, Seabed]:
        """Botten och sjökortet (kortets fel `chart_err_nm`, berg som saknas `chart_miss_p`), ur samma ström. Med
        `chart_seed` (fast kort, 7.1) dras båda ur den i stället för fröet: samma land, djup och kort i varje spel och i
        världen, byggda en gång per process (`rng` används inte, men den som anropar drar den ändå, så att resten av
        fröet inte flyttas). `size_nm`: ett mindre hav än områdets (duellens korta variant), bara utan fast kort; det
        fasta kortet är alltid områdets. `start`: där båten börjar (Karibiens botten håller berget borta därifrån, 7.3).
        Med `window` (7.3 (2)) är botten och kortet ett utsnitt ur ett annat områdes fasta kort (kvadraterna ur Karibien);
        origo får ligga utanför det (7.4: Norska havet är svansens hav och havet runt det)."""
        if self.window is not None:
            key, x0, y0 = self.window
            got = _FIXED_SEABEDS.get((self.key, "utsnitt"))
            if got is None or got[0] != self:
                seabed, chart = AREAS[key].make_seabed(rng)
                n = self.size_nm
                got = tuple([self] + [replace(w, wrecks=tuple(v for v in w.wrecks if 0 <= v.x <= n and 0 <= v.y <= n))
                                      for w in (seabed.window(x0, y0), chart.window(x0, y0))])   # vraken i utsnittet
                _FIXED_SEABEDS[(self.key, "utsnitt")] = got
            return got[1], got[2]
        if self.chart_seed is not None:
            got = _FIXED_SEABEDS.get((self.key, self.size_nm))
            if got is None or got[0] != self:
                got = (self, *self._draw_seabed(random.Random(self.chart_seed), self.size_nm))
                _FIXED_SEABEDS[(self.key, self.size_nm)] = got
            return got[1], got[2]
        return self._draw_seabed(rng, self.size_nm if size_nm is None else size_nm, start)

    def _draw_seabed(self, rng: random.Random, size_nm: float,
                     start: tuple[float, float] | None = None) -> tuple[Seabed, Seabed]:
        from .seabed import AREA_SEABEDS
        draw = AREA_SEABEDS[self.seabed]
        seabed = draw(rng, size_nm) if start is None else draw(rng, size_nm, start=start)
        return seabed, seabed.chart_copy(rng, err_nm=self.chart_err_nm, miss_p=self.chart_miss_p)

    def make_fairway_traffic(self, rng: random.Random, seabed: Seabed):
        """Trafiken i fjorden (7.2, `fairway`): ut och in längs farleden i botten som dragits (fjordens mittlinje)."""
        from .traffic import TrafficGenerator
        lanes = self.fairway.lanes(list(seabed.features[0].path), self.size_nm)
        return TrafficGenerator(TrafficDef(lanes=lanes, initial=self.traffic.initial, width_nm=self.fairway.width_nm),
                                rng)

    def make_traffic(self, rng: random.Random, start_clock: int | None = None, world: bool = False):
        """Handelsfartygen (`clyde.ClydeTraffic`): lederna i `lane_until` slutar gå vid sitt klockslag (om det är
        inom tolv timmar från start, annars har de redan slutat). `world` (7.1): fartyg som lämnat området eller legat
        i hamn i `MOORED_GONE_S` tas bort när ingen båt är nära (scenariot är för kort för att det ska behövas)."""
        from dataclasses import replace
        from .clyde import ClydeTraffic
        tdef = self.traffic
        if world:
            tdef = replace(tdef, remove_out_nm=tdef.remove_out_nm or OUT_OF_AREA_NM, moored_gone_s=MOORED_GONE_S)
        start = self.start_clock if start_clock is None else start_clock
        names = [lane.name for lane in self.traffic.lanes]
        until = {}
        for name, clock in self.lane_until:
            t = (clock - start) % 86400
            until[names.index(name)] = t if t < 12 * 3600 else 0
        return ClydeTraffic(tdef, rng, until=until)

    def calendar(self, rng: random.Random, horizon_s: int) -> Calendar:
        return Calendar.draw(self, rng, horizon_s)


@dataclass(frozen=True)
class Event:
    """En händelse i kalendern: vid `t` (simtid) avgår något längs en rutt eller ankrar på en plats.
    `seed` ger händelsens egen slump (fartygens placering, farten), så att ingenting annat flyttas."""
    t: int
    kind: str                                   # "anfall", "spaning", "foto", "fiske", "ubåt", "transit" eller "kris"
    where: str                                  # rutten, ankarplatsen, fiskeläget, ubåtens patrull eller krisens
                                                # händelse (`Crisis.name`)
    seed: float
    stay_s: int = 0                             # ankarplatsen: så länge fartygen ligger där; fiskeläget: ute;
                                                # ubåten: i området


@dataclass
class Calendar:
    """Det som rör sig i området, dragit ur fröet en gång (sanning). `due(t)` ger det som börjar nu."""
    events: list[Event] = field(default_factory=list)
    next_i: int = 0

    @staticmethod
    def draw(adef: AreaDef, rng: random.Random, horizon_s: int) -> Calendar:
        """Avgångarna och ankringarna till `horizon_s` (den första kan vara före start, t < 0): rutterna
        först, sedan ankarplatserna, fiskelägena och sist ubåtarna, var och en med sin egen ström ur `rng` (en rutt
        till flyttar inte de andras tider, och fiskelägena och ubåtarna flyttar ingenting annat)."""
        events: list[Event] = []
        for r in adef.routes:
            rr = random.Random(rng.random())
            t = -rr.randint(0, r.every_s[1])        # den senaste avgången före start: kan vara på väg
            while t < horizon_s:
                events.append(Event(t, r.kind, r.name, rr.random()))
                t += rr.randint(*r.every_s)
        for a in adef.anchorages:
            ra = random.Random(rng.random())
            t = ra.randint(-a.stay_s[1], a.every_s[1] // 2)   # kan redan ligga där vid start
            while t < horizon_s:
                stay = ra.randint(*a.stay_s)
                events.append(Event(t, "foto", a.name, ra.random(), stay_s=stay))
                t += stay + ra.randint(*a.every_s)
        start = adef.start_clock
        for g in adef.grounds:
            rg = random.Random(rng.random())
            # varje dygn från dygnet före start: båtarna som gick ut i går kväll kan vara ute än
            for day in range(-1, horizon_s // 86400 + 2):
                midnight = day * 86400 - start             # simtid för dygnets midnatt
                for n, out, home in ((g.night, g.night_out, g.night_home + 86400),
                                     (g.day, g.day_out, g.day_home)):
                    for _ in range(rg.randint(*n)):
                        t_out = midnight + out + rg.randint(-g.jitter_s, g.jitter_s)
                        t_home = midnight + home + rg.randint(-g.jitter_s, g.jitter_s)
                        seed = rg.random()
                        if t_home > 0 and t_out < horizon_s and t_home > t_out:
                            events.append(Event(t_out, "fiske", g.name, seed, stay_s=t_home - t_out))
        for sp in adef.subs:
            rs = random.Random(rng.random())
            t = rs.randint(-sp.stay_s[1], sp.every_s[1] // 2)    # kan redan vara i området vid start
            while t < horizon_s:
                stay = rs.randint(*sp.stay_s)
                if t + stay > 0:
                    events.append(Event(t, "ubåt", sp.name, rs.random(), stay_s=stay))
                else:
                    rs.random()
                t += stay + rs.randint(*sp.every_s)
        for tr in adef.transits:      # fartygen på fasta vägar (7.1): egen ström var, bara i områden som har dem
            rt = random.Random(rng.random())
            t = rt.randint(*tr.first_s)
            while t < horizon_s:
                events.append(Event(t, "transit", tr.name, rt.random()))
                t += rt.randint(*tr.every_s)
        if adef.crisis:       # krisens kalender (3.13): fasta tider; egen ström sist, så att inget annat flyttas
            rc = random.Random(rng.random())
            for c in adef.crisis:
                t = adef.crisis_t(c)
                if t < horizon_s:
                    events.append(Event(t, "kris", c.name, rc.random()))
        events.sort(key=lambda e: (e.t, e.kind, e.where))
        return Calendar(events)

    def due(self, t: int) -> list[Event]:
        """Det som börjar vid eller före `t` och inte lagts ut än (varje händelse en gång)."""
        out = []
        while self.next_i < len(self.events) and self.events[self.next_i].t <= t:
            out.append(self.events[self.next_i])
            self.next_i += 1
        return out


# ------------------------------------------------------------------ beredskapen
READINESS_HALF_LIFE_S = 6 * 3600    # beredskapen halveras på så lång tid utan nya tecken …
READINESS_QUIET_S = 3 * 3600        # … och efter så många lugna timmar fortare, mot golvet (2026-12-20: förut stannade
READINESS_QUIET_HALF_LIFE_S = 90 * 60   # den kring 3,5 hela andra halvan av dygnet)
READINESS_MAX = 5.0
EVIDENCE_EASE = 0.85              # ett lugnande bevis (RA4) sänker det som är över golvet till så stor del
FAR_RISE, FAR_CAP = 0.5, 1.4      # striden i världens andra hav (V1): under `campaign.NOTICE_AT[0]`, där patrullerna pingar
FAR_RISES = {"annat hav": FAR_RISE, "skärper": FAR_RISE / 2}      # … och ett skärpande bevis (RA4)
RISE = {                            # så mycket stiger den för varje tecken på oss
    "sedd": 0.5,                    # en jagare eller eskort har oss (blir medveten)
    "flyg": 0.5,                    # flyget har hittat oss
    "pejlad": 1.0,                  # nätet pejlade en sändning
    "sänkt": 1.0,                   # ett fartyg sänkt (vart och ett)
    "skott": 1.0,                   # skarpt skott mot jagare som bara signalerat (B1, `epok.Epoch`)
}


@dataclass
class Readiness:
    """Fiendens beredskap i ett område (sanning, `docs/historik/VARLDEN.md` § 5): stiger när någon båt syns, pejlas
    eller sänker något, sjunker med speltiden (halveringstid `READINESS_HALF_LIFE_S`). Krigsskådeplatsen läser
    den (`campaign.WorldTheatre`: patrullerna, flyget, jaktgrupperna, stabens telegram). Besättningen får
    aldrig siffran, bara det den märker och det staben säger."""
    level: float = 0.0
    t: int = 0                          # då `level` gällde
    floor: float = 0.0                  # krisens kalender (3.13): nivån sjunker aldrig under den här
    far: float = 0.0                    # striden i världens andra hav (V1, `hear`), för sig: den flyttar inte `t`
    far_t: int = 0                      # då `far` gällde
    log: list[tuple[int, str, float]] = field(default_factory=list)   # (tid, varför, nivån efteråt)

    def at(self, t: int) -> float:
        """Nivån vid tiden t (efter `t`), med avklingningen sedan senast: halveringstiden `READINESS_HALF_LIFE_S` de
        första `READINESS_QUIET_S`, sedan `READINESS_QUIET_HALF_LIFE_S` (fienden slappnar av efter lugna timmar)."""
        own = self._own(t)
        return max(own, min(FAR_CAP, own + self._fading(self.far, t - self.far_t))) if self.far else own

    @staticmethod
    def _fading(level: float, dt: int) -> float:
        dt = max(0, dt)
        slow, fast = min(dt, READINESS_QUIET_S), max(0, dt - READINESS_QUIET_S)
        return level * 0.5 ** (slow / READINESS_HALF_LIFE_S + fast / READINESS_QUIET_HALF_LIFE_S)

    def _own(self, t: int) -> float:
        """Det som hänt i det här havet."""
        return max(self.floor, self._fading(self.level, t - self.t))

    def hear(self, t: int, why: str = "annat hav") -> None:
        """Skarpa skott i ett annat av världens hav (V1): något högre beredskap, som ensam aldrig når dit patrullerna
        pingar och blir fler (`FAR_CAP`), och som inte flyttar tiden för lugnet här. Ett skärpande bevis (RA4) höjer den mindre."""
        self.far, self.far_t = min(FAR_CAP, self._fading(self.far, t - self.far_t) + FAR_RISES[why]), t
        self.log.append((t, why, round(self.at(t), 3)))

    def ease(self, t: int) -> None:
        """Ett lugnande bevis (RA4, `bevis.py`): det som är över golvet blir lite mindre. Tiden för lugnet flyttas inte."""
        own = self._own(t)
        if own > self.floor:                    # `level` gällde vid `self.t`, och klingar av till det vi vill ha nu
            self.level *= (self.floor + (own - self.floor) * EVIDENCE_EASE) / own
        self.far *= EVIDENCE_EASE
        self.log.append((t, "lugnar", round(self.at(t), 3)))

    def rise(self, t: int, why: str, times: int = 1) -> float:
        self.level = min(READINESS_MAX, self._own(t) + RISE[why] * times)
        self.t = t
        self.log.append((t, why, round(self.level, 3)))
        return self.level

    def calm(self, t: int) -> float:
        """En båt gick upp på fiendens signaler (B1, `epok.Epoch.went_up`): beredskapen sjunker till golvet."""
        self.level, self.t, self.far = min(self.floor, self._own(t)), t, 0.0
        self.log.append((t, "lugn", round(self.level, 3)))
        return self.level

    def lower_floor(self, floor: float) -> None:
        """Golvet sjunker till högst `floor` (krisen är löst, eller blev krig, E3); nivån klingar av därifrån."""
        self.floor = min(self.floor, floor)

    def raise_floor(self, t: int, floor: float) -> float:
        """Krisens kalender (3.13): beredskapen höjs till minst `floor` och sjunker inte under den igen."""
        self.floor = max(self.floor, floor)
        self.level, self.t = min(READINESS_MAX, max(self.floor, self._own(t))), t
        self.log.append((t, "kris", round(self.level, 3)))
        return self.level


# ------------------------------------------------------------------ Karibien: kvadraterna, 24 och 28 oktober
# Kvadraterna norr om Kuba som scenarierna spelar i (7.3): var och en ett eget område med sin plats, sitt väder och sin
# trafik, och botten (`seabed.kuba_seabed`: djuphav med en bank längs ena sidan, ett berg och en ränna).
# Handelssjöfarten genom kvadraterna 7 och 12: lederna öster–väster och fraktfartygen mot Kuba (sovjetiska).
KUBA_TRAFFIC = TrafficDef(lanes=(
    Lane("västgående", start=(24.0, 15.0), end=(-4.0, 11.0), per_hour=0.7),
    Lane("östgående", start=(-4.0, 6.0), end=(24.0, 9.0), per_hour=0.7),
    Lane("mot Kuba", start=(8.0, 24.0), end=(12.0, -4.0), per_hour=0.4, speed=(9.0, 12.0),
         soviet=1.0),
), initial=3)
KUBA_AIR = AirDef()                 # ubåtsjaktflyg från Key West (västnordväst om kvadraten)

# Kvadrat 7 (`scenario/kuba.py`), 24 oktober: karantänen, fred. Ostlig vind 3, tilltagande till 4 under förmiddagen.
KVADRAT7 = AreaDef(
    key="kvadrat-7", name="kvadrat 7", place=(22.83, -70.64), size_nm=20.0,
    start_clock=4 * 3600 + 30 * 60, date="24 OKTOBER 1962",
    sea_state=3, weather=(2, 5, 3), weather_later=((2 * 3600, 4),), rain_per_h=0.25, fog_per_h=0.0,
    traffic=KUBA_TRAFFIC, air=KUBA_AIR,
    seabed="karibien", window=("karibien", 40.0, 40.0), chart_err_nm=0.5,     # nordöstra hörnet, med bankkanten
    at_war=False,
)

# Kvadrat 12 (`scenario/konvoj.py`), 28 oktober: krig, hård nordostlig vind 5, byig.
KVADRAT12 = AreaDef(
    key="kvadrat-12", name="kvadrat 12", place=(22.77, -71.14), size_nm=20.0,
    start_clock=6 * 3600 + 30 * 60, date="28 OKTOBER 1962",
    sea_state=5, weather=(4, 6, 5), rain_per_h=0.2, fog_per_h=0.08,
    traffic=KUBA_TRAFFIC, air=KUBA_AIR,
    seabed="karibien", window=("karibien", 12.0, 36.0), chart_err_nm=0.5,     # nordväst, öster om västra banken
)

# Krigspatrullens kvadrat 14 (30 nm, `scenario/krig.py`; den korta varianten 20 nm).
# Handelssjöfarten går igenom kvadraten öster–väster även i krig; flyget kommer från Florida.
KARIBIEN_KRIG = AreaDef(
    key="karibien-krig", name="kvadrat 14", place=(22.48, -70.77), size_nm=30.0,
    start_clock=6 * 3600 + 30 * 60, date="28 OKTOBER 1962",
    sea_state=4, weather=(3, 5, 4), rain_per_h=0.2, fog_per_h=0.08,
    traffic=TrafficDef(lanes=(
        Lane("västgående", start=(34.0, 22.0), end=(-4.0, 16.0), per_hour=0.6),
        Lane("östgående", start=(-4.0, 8.0), end=(34.0, 12.0), per_hour=0.6),
    ), initial=2),
    air=AirDef(entry=(-12.0, 26.0)),
    seabed="karibien", window=("karibien", 28.0, 14.0), chart_err_nm=0.5,     # östra halvan, med mittgrundet i väster
)

# Världspatrullen: kvadraterna 12–15 norr om Kuba som ett område, 60 × 60 nm (x österut, y norrut; platsen är mitten).
# Konvojerna och styrkorna kommer norrifrån från Atlanten och går mot Kuba (sydväst); en ankarplats vid
# banken i väster där transporterna väntar. Avgångarna står i kalendern (dragen ur fröet).
WORLD_SIZE_NM = 60.0
KARIBIEN = AreaDef(
    key="karibien", name="kvadraterna norr om Kuba", place=(22.5, -71.0), size_nm=WORLD_SIZE_NM,
    start_clock=6 * 3600 + 30 * 60, date="28 OKTOBER 1962",
    sea_state=4, weather=(3, 5, 4), rain_per_h=0.2, fog_per_h=0.08,
    # fast kort (7.3 (2), `seabed.karibien_seabed`): västra banken, kustbanken, bankkanten i nordost och mittgrundet,
    # som fiskelägena och ankarplatsen; kvadraterna 7, 12 och 14 är utsnitt ur det. Dras sist, som förut
    seabed="karibien", chart_seed=1942, chart_err_nm=0.5, seabed_last=True,
    # handeln (3.9): lederna genom området öster–väster, Gamla Bahamakanalen längs Kuba, leden från Florida mot
    # Windwardpassagen och fraktfartygen mot Kuba (en del sovjetiska, som stoppar för jagarna och vänder)
    traffic=TrafficDef(lanes=(
        Lane("västgående", start=(64.0, 42.0), end=(-4.0, 34.0), per_hour=0.6),
        Lane("östgående", start=(-4.0, 18.0), end=(64.0, 24.0), per_hour=0.6),
        Lane("kanalen västgående", start=(64.0, 8.0), end=(-4.0, 5.0), per_hour=0.3),
        Lane("kanalen östgående", start=(-4.0, 2.0), end=(64.0, 4.0), per_hour=0.3),
        Lane("Floridaleden söderut", start=(-4.0, 58.0), end=(64.0, 12.0), per_hour=0.25),
        Lane("Floridaleden norrut", start=(64.0, 16.0), end=(-4.0, 62.0), per_hour=0.25),
        Lane("mot Kuba", start=(64.0, 64.0), end=(24.0, -4.0), per_hour=0.25, soviet=0.5, speed=(9.0, 12.0)),
        # de sovjetiska fraktfartygen mot Kuba (3.13): tills Moskva beordrar dem att vända (krisens kalender) och
        # stoppar vid blockadlinjen; efter ordern går inga fler
        Lane("sovjetiska mot Kuba", start=(64.0, 56.0), end=(14.0, -4.0), per_hour=0.5, soviet=1.0,
             speed=(9.0, 12.0)),
    ), initial=8, remove_out_nm=OUT_OF_AREA_NM),
    # i lugn sällan (beredskapen kortar väntan, `campaign.AIR_GAP_S`)
    air=AirDef(first_s=(60 * 60, 3 * 3600), gap_s=(2 * 3600, 4 * 3600), entry=(-14.0, 40.0)),
    routes=(
        Route("nordost", start=(58.0, 64.0), end=(10.0, -4.0), kind="anfall",
              every_s=(3 * 3600, 6 * 3600)),
        Route("norr", start=(30.0, 64.0), end=(18.0, -4.0), kind="anfall",
              every_s=(4 * 3600, 8 * 3600)),
        Route("öster", start=(64.0, 36.0), end=(-4.0, 10.0), kind="spaning",
              every_s=(5 * 3600, 9 * 3600)),
    ),
    anchorages=(
        Anchorage("banken", at=(9.0, 30.0), every_s=(2 * 3600, 5 * 3600),
                  stay_s=(6 * 3600, 10 * 3600)),
    ),
    # fiskelägena (3.9): kubanska nattfiskare med lampor på västra banken och kustbanken, bahamiska dagbåtar på
    # bankkanten i nordost; några dagbåtar på de kubanska lägena också, och ett par båtar på grundet mitt i området
    grounds=(
        Ground("västra banken", box=(3.0, 18.0, 16.0, 42.0), home=(-6.0, 30.0), night=(2, 4), day=(1, 2)),
        Ground("kustbanken", box=(14.0, 3.0, 46.0, 13.0), home=(30.0, -6.0), night=(3, 5), day=(1, 3)),
        Ground("bankkanten", box=(38.0, 44.0, 58.0, 58.0), home=(66.0, 56.0), night=(0, 1), day=(2, 4)),
        Ground("mittgrundet", box=(22.0, 24.0, 38.0, 36.0), home=(30.0, -6.0), night=(1, 2), day=(1, 2)),
    ),
    # ubåtarna (3.12): B-36 i östra delen, som i oktober 1962, och en amerikansk jaktubåt i den norra, där konvojerna
    # och styrkorna kommer in från Atlanten. Båda är i området större delen av tiden, med uppehåll mellan patrullerna
    subs=(
        SubPatrol("B-36", "foxtrot", box=(34.0, 12.0, 56.0, 40.0), entry=(66.0, 26.0),
                  every_s=(2 * 3600, 6 * 3600), stay_s=(12 * 3600, 20 * 3600)),
        SubPatrol("jaktubåten", "ssn", box=(8.0, 28.0, 50.0, 56.0), entry=(30.0, 66.0),
                  every_s=(2 * 3600, 6 * 3600), stay_s=(10 * 3600, 16 * 3600)),
    ),
    # krisens kalender (3.13), spelets historia: kriget har börjat på morgonen den 28. Karantänen blir blockad, och
    # linjen dras tvärs över leden mot Kuba i norra delen; Moskva beordrar fraktfartygen att vända (som den 24 oktober
    # 1962); fiendens beredskap höjs (DEFCON 2 var satt den 24, nu i krig); huvudstyrkan för landstigningen går mot
    # Kuba natten till den 29; linjen dras närmare Kuba den 29
    crisis=(
        Crisis("blockadlinjen", 28, 8 * 3600, "linje", line=(24.0, 46.0, 60.0, 46.0)),
        Crisis("fartygen vänder", 28, 12 * 3600, "vänd"),
        Crisis("beredskapen", 28, 18 * 3600, "beredskap", level=1.5),
        Crisis("huvudstyrkan", 29, 30 * 60, "styrka", route="norr"),
        Crisis("linjen flyttas", 29, 12 * 3600, "linje", line=(20.0, 22.0, 60.0, 22.0)),
    ),
    epoch_start="21 OKTOBER 1962",      # världens första dag (V1), i fred
)

# ------------------------------------------------------------------ Firth of Clyde, fred 20 oktober
# Firthen från Pladda till Holy Loch (`seabed.clyde_seabed`, 40 × 40 nm, Pladda i (14, 4)): det `scenario/clyde.py`
# alltid haft, nu som ett område (7.1). Fred: bevakningen lyssnar, trafiken går upp till Greenock och ned, färjan
# Wemyss Bay–Rothesay på kvällen, fiskebåtar mellan Arran och Ayrshire. Brittisk sommartid (UTC+1) till 28 oktober.
CLYDE_UP_VIA = ((17.6, 8.0), (18.6, 16.0), (19.1, 21.5), (20.0, 25.5), (22.0, 30.5))
CLYDE = AreaDef(
    key="clyde", name="Firth of Clyde", place=(55.75, -4.95), size_nm=CLYDE_SIZE_NM,
    start_clock=21 * 3600 + 30 * 60, date="20 OKTOBER 1962",
    sea_state=3, weather=None, rain_per_h=0.3, fog_per_h=0.15,
    traffic=TrafficDef(lanes=(
        Lane("upp", start=(17.5, -4.0), end=(23.4, 33.8), per_hour=0.35, speed=(9.0, 12.0), moor=True,
             via=CLYDE_UP_VIA),
        Lane("ned", start=(23.4, 33.8), end=(17.0, -6.0), per_hour=0.35, speed=(9.0, 12.0),
             via=tuple(reversed(CLYDE_UP_VIA))),
        Lane("färjan", start=(21.9, 27.1), end=(18.0, 24.8), per_hour=1.0, speed=(10.0, 12.0), moor=True),
    ), initial=1, width_nm=0.1),
    air=None,
    utc_offset_h=1.0, background_noise=64.0, current_kn=0.0,
    seabed="clyde", chart_seed=1962, chart_err_nm=0.1, chart_miss_p=0.0, lights=CLYDE_LIGHTS,
    tide=TideDef(flood_set=355.0, peak_kn=(1.0, 1.4)),          # floden sätter uppför firthen
    clouds=CloudDef(cover=(0.75, 0.95), first_s=(20 * 60, 90 * 60), break_s=(10 * 60, 25 * 60),
                    gap_s=(80 * 60, 180 * 60)),
    # hydrofonlinjen tvärs västra rännan norr om Little Cumbrae, en patrullbåt där och en utanför Toward och Dunoon;
    # Largs-rännan är obevakad
    guard=GuardDef(phones=(17.3, 19.6, 19.3, 0.5), boxes=((17.6, 18.0, 19.6, 22.5), (19.6, 26.0, 22.2, 30.0))),
    trawls=(TrawlDef(box=(18.0, 4.0, 27.0, 14.0), n=3),),
    lane_until=(("färjan", 21 * 3600 + 45 * 60),),
    # i världen (7.1 (3)): fred. Polarisbåtarna går ut ur Holy Loch längs farleden och kommer in igen (den första
    # ut kring midnatt, som i scenariot); depåfartyget ligger i Holy Loch. Patrullbåtar från Greenock och från havet
    # när beredskapen stiger; båtarna går in i firthens mynning, från söder om Pladda upp till 6 nm från bevakningen. Åtta
    # platser med 5 nm emellan är vad det djupa vattnet rymmer (7.9)
    at_war=False,
    transits=(
        Transit("ut", "ssbn", POLARIS_ROUTE, first_s=(2 * 3600, 4 * 3600), every_s=(16 * 3600, 30 * 3600),
                slow_legs=2),
        Transit("in", "ssbn", tuple(reversed(POLARIS_ROUTE)), first_s=(8 * 3600, 20 * 3600),
                every_s=(16 * 3600, 30 * 3600), moor=True),
    ),
    patrol=PatrolDef("patrol", base=0, max=3, step=1.5, bases=((22.5, 31.5), (16.5, -4.0)),
                     boxes=((16.0, 4.0, 24.0, 10.0), (16.5, 10.0, 21.0, 15.0), (17.6, 18.0, 19.6, 22.5))),
    moored=((CLYDE_HOLY_LOCH[0] - 0.15, CLYDE_HOLY_LOCH[1] + 0.05, 290.0),),
    places=(("Holy Loch", *CLYDE_HOLY_LOCH),),
    entries=tuple(Entry(x, y, c, 0.25) for x, y, c in (
        (12.0, 1.5, 80.0), (17.5, 1.5, 10.0), (22.5, 3.0, 350.0), (15.0, 6.0, 20.0), (20.0, 7.5, 0.0),
        (25.0, 7.5, 340.0), (17.0, 12.0, 90.0), (22.5, 12.0, 270.0))),
    apart_nm=4.5, start_clear_nm=5.0,
    staff_most=1,       # litet hav: med tre blev jaktgruppen kvar längre och fick tag i spelaren också (mätt 2026-12-23)
    helos=False,
    epoch_start="21 OKTOBER 1962",      # världens första dag (V1), i fred
)

# ------------------------------------------------------------------ Barents: Kolafjorden, fred 8 oktober
# Kolafjorden från Poljarnyj ut till Barents hav och övningsområdet norr om mynningen (`seabed.kola_seabed`, 16 × 16 nm):
# det `scenario/ovning.py` alltid haft, nu som ett område (7.2). Moskvatid (UTC+3). Trafiken går ut och in längs farleden,
# på styrbords sida; tidvattnet sätter in i fjorden.
KOLA = AreaDef(
    key="kola", name="Kolafjorden", place=(69.2, 33.45), size_nm=16.0,
    start_clock=10 * 3600, date="8 OKTOBER 1962",
    sea_state=2, weather=None, rain_per_h=0.15, fog_per_h=0.05,
    traffic=TrafficDef(lanes=(), initial=0),
    air=None,
    utc_offset_h=3.0, background_noise=64.5, current_kn=0.1, current_set=270.0,      # 62 dB vid sjö 2
    seabed="kola", chart_seed=1952, chart_err_nm=0.2,       # fast kort (7.2 (2)): en fjord nära mitten av det som dras
    tide=TideDef(flood_set=190.0, peak_kn=(0.8, 1.2)),
    fairway=FairwayDef(keep_right_nm=0.2, per_hour=0.5, speed=(7.0, 10.0), out_nm=3.0, in_nm=2.0, width_nm=0.03),
    at_war=False, helos=False,
)

# ------------------------------------------------------------------ Barents: packisen i Nord-3, fred 24 oktober
# Under packisen i Nord-3 (`seabed.arctic_seabed`, 20 × 20 nm, djuphavsslätten med en rygg): det `scenario/arktis.py` och
# `scenario/duell.py` alltid haft, nu som ett område (7.2). Polarnatt; isen driver mot sydväst, ljudet går i isens profil
# (`ArcticProfile`, inget språngskikt). Inga fartyg på ytan och inget flyg.
# I världen (7.2 (3), `barents-varld`): fred. Den sovjetiska drivstationen Nord-7 och den amerikanska isön T-3 driver
# med isen genom området (en kvarts sjömil i timmen mot 200°: med dem uppströms i norr är de kvar i området i tre
# dygn, längre än en patrull; i ett hav med flera båtar läggs en ny station ut där den började när den drivit ut,
# `arctic.IceCamps`); en amerikansk jaktubåt patrullerar kring T-3 efter kalendern, och efter en pejling eller en sänkning leder
# fienden den dit (`campaign.WorldTheatre._sub_search`): under isen finns inga jagare och inget flyg. Båtarna går in
# i söder och väster, utanför jaktubåtens ruta och långt från T-3: åtta platser med 6 nm emellan ryms där (7.9).
NORD3 = AreaDef(
    key="nord3", name="område Nord-3", place=(85.0, 10.0), size_nm=20.0,
    start_clock=2 * 3600, date="24 OKTOBER 1962",
    sea_state=1, weather=None, rain_per_h=0.0, fog_per_h=0.1,
    traffic=TrafficDef(lanes=(), initial=0),
    air=None,
    background_noise=52.0, current_kn=0.1, current_set=150.0, night_visibility_nm=1.0,
    seabed="arctic", chart_seed=1962, chart_err_nm=0.8,     # fast kort (7.2 (2)); duellens korta hav är en del av det
    profile="arctic", ice=IceDef(drift_set=200.0, drift_kn=0.25),
    at_war=False, helos=False,
    subs=(SubPatrol("jaktubåten", "ssn", box=(8.0, 6.0, 18.0, 17.0), entry=(14.0, 26.0),
                    every_s=(2 * 3600, 6 * 3600), stay_s=(10 * 3600, 16 * 3600)),),
    stations=(IceCamp("NORD7", "Nord-7", 7.0, 17.0), IceCamp("T3", "T-3", 15.0, 18.0, foreign=True)),
    entries=tuple(Entry(x, y, c, 0.25) for x, y, c in (
        (1.5, 4.5, 60.0), (7.0, 1.5, 20.0), (12.5, 4.5, 340.0), (18.5, 2.0, 315.0), (6.5, 8.0, 45.0),
        (1.5, 11.5, 90.0), (6.5, 15.0, 120.0), (1.5, 18.5, 135.0))),
    apart_nm=5.5,
    epoch_start="21 OKTOBER 1962",      # världens första dag (V1), i fred
)

# ------------------------------------------------------------------ Norska havet, krig 28 oktober
# Djuphavet mellan Island och Nordnorge (60 × 60 nm, x österut, y norrut; platsen är mitten), med en rygg tvärs igenom
# (`seabed.arctic_seabed`), Norska strömmen mot nordost och långa nätter. Världens område (7.4, `norska-varld`): krig.
# NATO:s konvojer och landstigningsstyrkor går från Atlanten och Skottland mot Nordnorge; båtarna kommer in från
# nordost, på väg från Kola. Svansens hav (`NORSKA_SVANSEN`) är mitten av det.
NORSKA = AreaDef(
    key="norska", name="Norska havet", place=(67.5, 2.0), size_nm=60.0,
    start_clock=6 * 3600 + 30 * 60, date="28 OKTOBER 1962",
    sea_state=4, weather=(3, 6, 4), rain_per_h=0.25, fog_per_h=0.05,
    # neutral sjöfart, gles: leden längs Norge (malmen, Vita havet) och Island–Norge
    traffic=TrafficDef(lanes=(
        Lane("norrgående", start=(22.0, -4.0), end=(64.0, 52.0), per_hour=0.35),
        Lane("sydgående", start=(64.0, 58.0), end=(14.0, -4.0), per_hour=0.35),
        Lane("Islandsleden österut", start=(-4.0, 40.0), end=(64.0, 30.0), per_hour=0.2),
        Lane("Islandsleden västerut", start=(64.0, 36.0), end=(-4.0, 46.0), per_hour=0.2),
    ), initial=4, remove_out_nm=OUT_OF_AREA_NM),
    # spaningsflyget från Keflavik, i väster; i lugn sällan, som i Karibien
    air=AirDef(first_s=(60 * 60, 3 * 3600), gap_s=(2 * 3600, 4 * 3600), entry=(-14.0, 22.0)),
    routes=(
        Route("sydväst", start=(-4.0, 12.0), end=(64.0, 46.0), kind="anfall", every_s=(3 * 3600, 6 * 3600)),
        Route("söder", start=(16.0, -4.0), end=(58.0, 64.0), kind="anfall", every_s=(4 * 3600, 8 * 3600)),
        Route("väster", start=(-4.0, 34.0), end=(64.0, 14.0), kind="spaning", every_s=(5 * 3600, 9 * 3600)),
    ),
    # sillfisket: drivgarnsfiskarna på natten i nordväst (Islandssillen), norska båtar i sydost
    grounds=(
        Ground("sillfisket", box=(4.0, 36.0, 24.0, 56.0), home=(-6.0, 50.0), night=(3, 5), day=(1, 2)),
        Ground("norska fisket", box=(38.0, 6.0, 56.0, 24.0), home=(66.0, 12.0), night=(1, 3), day=(1, 3)),
    ),
    # B-94, en av Norra flottans dieselbåtar, i väster, och två amerikanska jaktubåtar som skuggar våra ubåtar på
    # väg ut (svansens hav): en i norr och en i söder. B-36 är vid Kuba
    subs=(
        SubPatrol("B-94", "foxtrot", box=(6.0, 14.0, 28.0, 38.0), entry=(30.0, 66.0),
                  every_s=(2 * 3600, 6 * 3600), stay_s=(12 * 3600, 20 * 3600)),
        SubPatrol("jaktubåten i norr", "ssn", box=(26.0, 32.0, 54.0, 54.0), entry=(-6.0, 44.0),
                  every_s=(2 * 3600, 6 * 3600), stay_s=(10 * 3600, 16 * 3600)),
        SubPatrol("jaktubåten i söder", "ssn", box=(18.0, 6.0, 48.0, 28.0), entry=(20.0, -6.0),
                  every_s=(4 * 3600, 8 * 3600), stay_s=(10 * 3600, 16 * 3600)),
    ),
    # krisens kalender: samma krig och samma dagar som i Karibien; ingen blockadlinje här, och huvudstyrkan går mot Norge
    crisis=(
        Crisis("beredskapen", 28, 18 * 3600, "beredskap", level=1.5),
        Crisis("huvudstyrkan", 29, 30 * 60, "styrka", route="söder",
               text="FRÅN HUVUDSTABEN. NATO:S HUVUDSTYRKA FÖR NORDNORGE HAR LÄMNAT SKOTTLAND. DEN VÄNTAS GÅ GENOM "
                    "{area} I NATT."),
    ),
    # jagarna kommer från Skottland och Norge (söder och öster) och går hem dit; öppet hav som i Karibien: ingen gräns
    # för en jakt, jaktgruppen efter en pejling är redan till sjöss, och ingen hamn vid kartkanten
    patrol=PatrolDef("destroyer", base=1, max=4, step=1.5, bases=((12.0, -4.0), (44.0, -4.0), (64.0, 20.0)),
                     boxes=((0.0, 0.0, 30.0, 30.0), (30.0, 0.0, 60.0, 30.0), (0.0, 30.0, 30.0, 60.0),
                            (30.0, 30.0, 60.0, 60.0), (15.0, 15.0, 45.0, 45.0)),
                     speed_kn=15.0, leash_nm=None, hunt_from_base=False, harbor=False),
    background_noise=60.0, current_kn=0.3, current_set=30.0, night_visibility_nm=1.5,
    # fast kort (7.4): svansens (7.3 (2)) med origo 15 nm in, så att ryggen och slätten fortsätter utanför det
    seabed="arctic", window=("norska-svansen", -15.0, -15.0), chart_err_nm=0.8,
    entries=NORTHEAST,
    helos=False,
    epoch_start="21 OKTOBER 1962",      # världens första dag (V1), i fred
)

# Norska havet på väg mot patrullområdet (`scenario/svansen.py`, 30 × 30 nm): mitten av världens område, natt, sjö 3. Inga
# fartyg på ytan och inget flyg: bara ubåten akterut.
NORSKA_SVANSEN = AreaDef(
    key="norska-svansen", name="Norska havet", place=NORSKA.place, size_nm=30.0,
    start_clock=2 * 3600 + 43 * 60, date="28 OKTOBER 1962",
    sea_state=3, weather=None, rain_per_h=0.15, fog_per_h=0.05,
    traffic=TrafficDef(lanes=(), initial=0),
    air=None,
    background_noise=60.0, current_kn=0.3, current_set=30.0, night_visibility_nm=1.5,
    seabed="arctic", chart_seed=1960, chart_err_nm=0.8,     # fast kort (7.3 (2)); världens (`NORSKA.window`) är samma
    helos=False,
)

# ------------------------------------------------------------------ passen mellan haven (V4)
# Björnöpassagen mellan Björnön och Nordnorge (24 × 24 nm): banken i norr, rännan i söder, fiskarna på banken och en gles led
# mellan Vita havet och Atlanten. Ett mellansteg på överfarten och inget hav att välja: bevakningen, hydrofonlinjen och ordern
# är `passteatern.PassTheatre`. Båten går in vid kanten den kom från (`overfart.PASS_LEGS`) och ut vid den andra.
BJORNO = AreaDef(
    key="bjorno", name="Björnöpassagen", place=(72.5, 19.5), size_nm=24.0,
    start_clock=6 * 3600, date="28 OKTOBER 1962",
    sea_state=3, weather=(2, 5, 3), rain_per_h=0.2, fog_per_h=0.05,
    traffic=TrafficDef(lanes=(
        Lane("leden västerut", start=(28.0, 10.5), end=(-4.0, 8.0), per_hour=1.0),
        Lane("leden österut", start=(-4.0, 6.0), end=(28.0, 8.5), per_hour=1.0),
    ), initial=2, width_nm=1.0, remove_out_nm=OUT_OF_AREA_NM),
    # spaningsflyget kommer söderifrån, från Nordnorge
    air=AirDef(first_s=(60 * 60, 3 * 3600), on_station_s=(45 * 60, 75 * 60), gap_s=(3 * 3600, 5 * 3600),
               entry=(8.0, -14.0)),
    background_noise=60.0, current_kn=0.3, current_set=60.0, night_visibility_nm=1.5,
    seabed="bjorno", chart_seed=1974, chart_err_nm=0.4,
    trawls=(TrawlDef(box=(3.0, 14.0, 21.0, 22.0), n=3),),
    apart_nm=3.5, start_clear_nm=6.0, helos=False,
    epoch_start="21 OKTOBER 1962",
)

# Det andra spelade passet (V4), mellan Island och Färöarna: linjen öst–väst över ryggen, fiske på den, och en handelsled som skär linjen
GIUK = AreaDef(
    key="giuk", name="Färö-Islandspassagen", place=(63.5, -10.5), size_nm=24.0,
    start_clock=6 * 3600, date="28 OKTOBER 1962",
    sea_state=3, weather=(2, 5, 3), rain_per_h=0.25, fog_per_h=0.05,
    traffic=TrafficDef(lanes=(
        Lane("leden mot nordost", start=(4.0, -4.0), end=(18.0, 28.0), per_hour=1.0),
        Lane("leden mot sydväst", start=(20.0, 28.0), end=(6.0, -4.0), per_hour=1.0),
    ), initial=2, width_nm=1.0, remove_out_nm=OUT_OF_AREA_NM),
    # spaningsflyget kommer västerifrån, från Keflavik
    air=AirDef(first_s=(60 * 60, 3 * 3600), on_station_s=(45 * 60, 75 * 60), gap_s=(3 * 3600, 5 * 3600),
               entry=(-14.0, 14.0)),
    background_noise=60.0, current_kn=0.4, current_set=50.0, night_visibility_nm=1.5,
    seabed="giuk", chart_seed=1975, chart_err_nm=0.4,
    trawls=(TrawlDef(box=(15.0, 9.0, 22.5, 16.0), n=3),),
    apart_nm=3.5, start_clear_nm=6.0, helos=False,
    epoch_start="21 OKTOBER 1962",
)

AREAS = {a.key: a for a in (KVADRAT7, KVADRAT12, KARIBIEN_KRIG, KARIBIEN, CLYDE, KOLA, NORD3, NORSKA, NORSKA_SVANSEN, BJORNO, GIUK)}
