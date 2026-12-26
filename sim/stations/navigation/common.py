"""Navigatörens konstanter och order."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ...orders import Order

FIX_TIME_S = 120
CROSSING_FIX_SIGMA_NM = 1.5 # på väg genom ett pass eller mot kanten: upp för en fix först vid denna osäkerhet
FIX_MUST_SHOAL_NM = 1.2     # farligt vatten inom räckhåll: så osäkert får besticket vara innan fixen inte får vänta längre
FIX_MUST_NM = 3.0           # … och på öppet djupt vatten
FIX_MUST_LOOK_S = 2700      # så långt fram räknas farligt vatten
FIX_ASK_S = 60              # … uppe på periskopdjup: så länge på att fixen börjar, sedan gäller radarn som vanligt
ICE_FIX_ASK_S = 120         # uppe i en råk: så länge väntar vägen mot uppgiften på kaptenens svar om fixen (`ice_fix_first`)
FIX_FIRST_S = 420           # fixen som inte får vänta: så länge tar vi den före fartygsradarn, vars risk redan är sagd
IDLE_FIX_SIGMA_NM = 0.5     # vid tystnad: föreslå fix redan vid denna osäkerhet
SEARCH_LEG_S = 1800         # utan kontakt: nytt sökben efter så här lång rak kurs
DR_GROWTH_NM_PER_H = 0.5
RELOCATE_KN = 5.0           # starpoms gång undan ur vilan (Sea.wake): besticket osäkrare som för den tiden
DR_TICK_S = 600             # tidsstreck på besticket var 10:e minut på klockan
DR_LABEL_S = 1800           # klockslag vid strecket varje halvtimme
SOUNDER_INTERVAL_S = 5      # isekolodet lodar så här ofta
SAFE_ICE_DEPTH = 60         # under isen: djupare än de djupaste kölarna (≤ 45 m)
VAK_SPEED = 3.0             # fart mot en öppning
VAK_TIMEOUT_S = 1800
VAK_RUN_OUT_M = 250         # vaken bakom och närmare: gå ut så här långt innan vi vänder
DECEL_M_PER_S2 = 0.05 * 1852 / 3600
ICE_FIX_SIGMA_NM = 1.0      # under isen: stoppa för fix först vid denna osäkerhet
FIX_VAK_MAX_M = 1500        # gå inte längre än så för en fix
VAK_FAST_SPEED = 5.0        # långt till öppningen: gå fortare, sakta in sista biten
VAK_SLOW_M = 500
DOWN_ORDER_HOLD_S = 120     # kaptenen beordrade oss ned: så länge föreslår ingen masterna
VAK_CENTRED_M = 30          # så nära öppningens mitt: en omläggning dit flyttar oss inte
VAK_MEASURE_KN = 1.5        # "stoppa här" i fart: över råken så här sakta tills isekolodet ser dess slut
VAK_BACK_KN = 2.0           # sedan back till mitten (glidet från 1,5 kn ~12 m, från 5 kn ~130 m)
JUST_PASSED_S = 90          # vak: en öppning vi lämnade så nyss går vi tillbaka till, hur liten den än är
REPORT_OPENING_M = 60       # kortare öppningar nämns inte när vi passerar dem
STATION_NAME = "Nord-7"
STATION_ARRIVE_NM = 0.3     # framme vid huvudstabens position (plus dess osäkerhet)
STATION_NEAR_NM = 1.2       # så nära: ett stopp i öppet vatten är värt det
STATION_OVERHEAD_SE = 15.0  # generatorn så stark: vi är inom några kabellängder
STATION_SEARCH_R_NM = 0.3   # sökspiral runt stationen efter öppet vatten: startradie
STATION_SEARCH_GROW_NM_PER_H = 0.3
STATION_SEARCH_MAX_NM = 1.2
STATION_SEARCH_SPEED = 4.0
DR_TRACK_INTERVAL_S = 60    # navigatören prickar in besticket på kortet så här ofta
OWN_VECTOR_S = 360          # egen fartvektor på kortet: sex minuters gång
DEPTH_LOG_INTERVAL_S = 10   # djupprofilen: djupmätaren noteras så här ofta
PROFILE_KEEP_S = 3 * 3600   # så långt bakåt minns profilen
SHOAL_MARGIN_M = 30         # håll så här långt över botten enligt kortet
SHOAL_LOOK_MIN = 6          # navigatören tittar så många minuters gång framåt
SHOAL_LOOK_MIN_NM = 0.6     # men minst så långt (stigning 100 m tar ~7 min)
SHOAL_CHECK_S = 20
SHOAL_TURN_DEPTH_M = 30     # grundet tvingar oss upp grundare än så: hellre en gir dit det är djupt nog
SOUNDING_TRUST_S = 600      # en lodning räknas så här länge
BFIX_N = 9                  # fix mot botten: så många lodningar
BFIX_INTERVAL_S = 20        # med så här långt mellan
BFIX_MIN_SPEED = 2.0        # vi måste röra oss över botten
BFIX_FLAT = 0.8             # matchningen smalnar inte av mer än så: botten för flat
BFIX_GAIN = 2.0             # föreslå bara om besticket är så här mycket sämre än kortet
BFIX_RELIEF_M_PER_NM = 150  # föreslå bottenfix bara där kortet visar så här brant botten
PERISCOPE_FIX_SIGMA = 0.1
COAST_FIX_SIGMA = 0.05      # bäringar på landmärken: snabbare och bättre
STAR_FIX_S = 240            # stjärnfix: flera stjärnor med sextanten och räkning
STAR_FIX_SIGMA = 0.05       # stjärnor mot horisonten i skymning eller gryning
MOON_FIX_SIGMA = 0.15       # månen och några stjärnor mot månhorisonten en ljus natt
PERISCOPE_SEXTANT_F = 1.5   # genom periskopet (periskopsextant) sämre än på bryggan
STAR_SUN_HIGH = -3.0        # för ljust för stjärnorna över denna solhöjd
STAR_SUN_LOW = -11.0        # för mörkt för horisonten under denna (utan månen)
MOON_FIX_LIGHT = 0.4        # månljus som ger en horisont att mäta mot
STAR_SUGGEST_SIGMA = 0.25   # navigatören föreslår stjärnfix när besticket är sämre än så
COAST_FIX_S = 30
COAST_FIX_NIGHT_S = 45      # fyrar
LANDMARK_DAY_NM = 8.0
LANDMARK_NIGHT_NM = 5.0
# Fyrarna (scenarier med fyrlista, Clyde): på natten bara fyrar som syns ger fix
LIGHTS_FIX_SIGMA = 0.1      # två fyrar eller fler: korsbäring
ONE_LIGHT_FIX_SIGMA = 0.2   # en fyr: bäring och avstånd ur kimningen
LAND_MARK_STEP_NM = 0.25   # land på sjökortet: en prick per ruta
BANK_MIN_M = 60            # kurs mot banken: botten att lägga sig på enligt kortet, grundare än
BANK_MAX_M = 250           # provdjupet med marginal
BANK_LOOK_NM = 15
LAND_CLEAR_M = 21          # grundare än så framåt: inte ens periskopdjup går, gir i stället
LAND_TURNS = (30, 60, 90, 120, 150, 180)
LAND_SAFE_NM = 0.5          # en annan stations kursförslag får inte ha kortets land närmare än så
WATER_LOOK_NM = 1.0         # på kortets land: så långt letar navigatören efter vatten
FOLLOW_STEP_S = 15         # följ: ny kurs på kontaktens bäring så här ofta
WAIT_NAME = "Väntläget"    # punkten utanför grinden där vi väntar på ett fartyg in
WAIT_OUT_NM = 1.4          # så långt ut från nätet längs farleden (innanför patrullbåtens skärm)
WAIT_SIDE_NM = 0.35        # så långt vid sidan av leden (fartyget passerar nära, inte över oss)
WAIT_MIN_DEPTH_M = 40      # kortets djup vid väntläget minst så här
WAIT_STEP_S = 15
WAIT_ARRIVED_NM = 0.1
WAIT_TRANSIT_KN = 5.0      # dit i smygmotorns högsta fart ...
WAIT_QUIET_NM = 5.0        # ... tills vi är så här nära nätet,
WAIT_QUIET_KN = 3.0        # sedan så här tyst
WAIT_SUGGEST_S = 900
DIVE_ORDER = re.compile(r"(?:^|,\s*)(?:(?:djup|d)\s+[1-9]|periskopdjup|pd\b|antenndjup|botten)")
FAIRWAY_STEP_S = 15        # farleden: ny kurs mot nästa punkt så här ofta
FAIRWAY_RIGHT_NM = 0.15    # håll så här långt till styrbord om farledens mitt
FAIRWAY_TURN_NM = 0.25     # gir mot nästa ben så här långt före brytpunkten
FAIRWAY_SUGGEST_S = 600
BRIDGE_FIX_EVERY_S = 180   # i ytläge med land i sikte pejlar navigatören landmärken så här ofta
BRIDGE_FIX_QUIET_NM = 0.15 # mindre rättelse än så sägs inte
ATTACK_STEP_S = 30         # anfall: ny kurs mot skjutläget så här ofta
ATTACK_OFFSET_NM = 1.2     # skjutläget ligger så här långt från målets väg
ATTACK_LEAD_H = 4 / 60     # framme så här länge innan målet är tvärs
ATTACK_IN_POSITION_H = 8 / 60   # målet tvärs inom så här lång tid ...
ATTACK_IN_POSITION_NM = 2.5     # ... och vi så här nära dess väg: i skjutläge
ATTACK_PASSED_NM = 0.3          # vi ligger så här långt bakom målet: det har passerat
ATTACK_MAX_H = 1.5         # längre bort än så: vi hinner inte i praktiken
ATTACK_AGAIN_S = 1800       # rådet i skjutläget som fick vänta prövas högst så länge (och tills målet är tvärs)
ATTACK_DEPTH_MARGIN_M = 10  # i skjutläget: upp till så här mycket grundare än torpedrummets största skjutdjup
ATTACK_SUGGEST_S = 300     # mål känt: föreslå anfall så här ofta (obesvarat glesas ut)
ATTACK_SHOT_S = 300        # efter att målet skulle vara tvärs räknas anfallet som pågående så här länge
ATTACK_BLIND_S = 1800       # i världen: så länge styr vi mot en konvoj som ingen sett eller hört sedan dess …
ATTACK_BLIND_BASE_S = 3600  # … och så länge när plottet har dess baskurs. Det gäller en konvoj som periskopet
                            # håller: en som sonar tappat stryker plottet efter 30 (`plot.FORGET_S`), och då slutar anfallet
AWAY_ROOM_H = 0.5           # i världen: ingen kurs efter ett uppdragsmål som går ifrån oss när havet tar slut på den så snart
ATTACK_REST_S = 1200       # efter skjutläge: föreslå inte nytt anfall förrän efter så här länge
PATH_STEP_NM = 0.1         # vägsökningens rutnät
EXIT_RECALC_S = 20         # vägen ut räknas om så här ofta
TIDE_TABLE_ERR = 0.3        # tidvattentabellen kan ha så här stort fel (andel av farten)
EXIT_FIRST_SUGGEST_S = 150  # ut ur området: låt sonar och djup komma först
EXIT_TRANSIT_NM = 6.0       # hemkallade (krigspatrullen): så lång väg ut ger marschfart i förslaget
EXIT_TRANSIT_KN = 8
EXIT_QUIET_KN = 4           # hemkallade och stilla med hot i plottet: så här fort ut
EXIT_THREAT_SECTOR = 40     # en väg ut inom så många grader från en hotkontakt är inte fri
EXIT_THREAT_PENALTY_NM = 4.0
EXIT_DEEP_M = 300           # grundare än så enligt kortet kan vi inte springa djupt (220 m) ...
EXIT_SHALLOW_FACTOR = 1.0   # ... så den biten av vägen ut räknas så mycket längre
EXIT_SAMPLE_NM = 0.2
ASTERN_SLOW_KN = 2.0        # sakta back
UNSTICK_KN = 2.0            # loss från grund eller is: sakta åt andra hållet
UNSTICK_CLEAR_S = 90        # så länge efter tvärstoppet har vi backat loss: föreslå kurs bort
UNSTICK_AHEAD_KN = 5.0      # och fart framåt dit
UNSTICK_WINDOW_S = 120      # så länge efter ett tvärstopp föreslår navigatören att gå loss
ASTERN_LOUD_KN = 8.0        # omkastning från så här hög fart hörs långt (navigatören säger det)
SETTLE_SPEED = 1.0          # fart när vi går ned mot botten
SETTLE_DESCEND_KN = 1.5     # gå ned först när farten är nere i detta
SETTLE_EXTRA_M = 60         # sikta så här långt under kortets botten
SETTLE_SUGGEST_MAX_M = 280  # föreslå att lägga oss på botten bara grundare än så
SETTLE_AFTER_BOMBED_S = 1800  # bombade på botten: botten föreslås inte igen under jakten på så länge
                              # (jagad frö 61: bombade på botten, lättade, nytt förslag 9 min senare, sänkta där)
BOTTOM_WORDS = {"lera": "lerbotten", "sand": "sandbotten", "klippa": "klippbotten"}
CONTOUR_MARGIN_NM = 4.0     # djupkurvor så här långt utanför kvadraten
CONTOUR_LABEL_SPOTS = ((5, 5), (15, 5), (5, 15), (15, 15), (10, 10))   # andelar av kvadraten ×20


@dataclass(frozen=True)
class SteerTo(Order):
    name: str

    def remembered(self) -> Order:
        return SteerTo("")          # platsen skriver kaptenen fritt; vart vi styr vet `heading_for`


@dataclass(frozen=True)
class GoToWait(Order):
    pass


@dataclass(frozen=True)
class FollowFairway(Order):
    pass


@dataclass(frozen=True)
class FollowContact(Order):
    designation: str


@dataclass(frozen=True)
class AttackApproach(Order):
    designation: str


@dataclass(frozen=True)
class SetCourse(Order):
    course: int
    STANDING = True


@dataclass(frozen=True)
class TurnBy(Order):
    """Gir relativt beordrad kurs (`babord 30`, `styrbord 30`): navigatören räknar fram kursen
    (`NavigationStation.resolve`), så att kaptenen slipper räkna."""
    delta: int                    # grader, positivt styrbord


@dataclass(frozen=True)
class SetSpeed(Order):
    speed: float
    astern: bool = False         # back i maskin
    level: str | None = None     # "sakta", "halv", "full": navigatören räknar farten ur maskinen
    STANDING = True


@dataclass(frozen=True)
class SetDepth(Order):
    depth: int
    STANDING = True


@dataclass(frozen=True)
class TakeFix(Order):
    pass


@dataclass(frozen=True)
class StarFix(Order):
    """Astronomisk fix med sextanten: stjärnor i skymningen, månen en ljus natt."""


@dataclass(frozen=True)
class ReportPosition(Order):
    pass


@dataclass(frozen=True)
class EchoSounder(Order):
    pass


@dataclass(frozen=True)
class IceReport(Order):
    pass


@dataclass(frozen=True)
class GoToOpening(Order):
    no: int | None = None           # öppningens nummer på kortet; None: navigatören väljer


@dataclass(frozen=True)
class GoToStation(Order):
    pass


@dataclass(frozen=True)
class SearchLead(Order):
    """Till platsen där staben vill ha oss upp genom isen (9.5), och leta en råk där."""


@dataclass(frozen=True)
class SettleOnBottom(Order):
    pass


@dataclass(frozen=True)
class BottomFix(Order):
    pass
