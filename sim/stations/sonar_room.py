"""Sonarrummet: passiv lyssning, transienter, aktiv sonar och förslag.

Sensorn (sim/sonar.py) är bryggan mellan sanning och kunskap. Stationen
publicerar sensorns utdata som händelser på bussen. Kunskapslagret,
plottlaget och torpedrummet lyssnar utan att känna till sonaren.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..advice import EVASIONS, EVERYTHING, HOLD_S, MASTS_M, Concern, Level, MastRisk
from .. import acoustics, phrases, rooms
from ..crew import Role
from ..entities import Transient
from ..duellen import TAIL
from ..events import (BearingObserved, ChargeHeard, ClassificationChanged, ContactDetected, ContactSunk, HuntSigns,
                      ContactLost, OwnSoundMade, OwnTorpedoHeard, SoundHeard)
from ..fmt import fmt_course, nm
from .. import russian as R
from ..russian import ru
from ..geo import angle_diff, circular_mean, norm360
from ..orders import CommandSpec, Order
from ..ljudminnet import pack, unpack
from ..profile import EVENT_PRIO, HeardEvent
from ..profile import Level as DepthLine
from ..reports import Quality
from ..sonar_view import (held_by_kind, KEEP_S as WATERFALL_KEEP_S, SONAR_SOURCES, BearingTrace, ContactLine,
                          HeardMark, LostMark, OwnMark, bearing_drift, track_kind)
from ..systems import INFO, OK, WARN, Gauge
from ..sonar import (AnimalHeard, ClassificationUpdate, Detection, IncomingTorpedo, Lost, OwnTorpedo,
                     SonarStation, TransientHeard)
from ..knowledge import hunter_class, submerged_submarine
from ..tma import BearingObs
from ..wildlife import ANIMALS
from .animals import AnimalsMixin
from .base import Proposal, Station
from .baffles import BafflesMixin
from .incoming import IncomingMixin
from .layer import LayerMixin
from .navigation.common import SetDepth
from .recording import RecordingMixin
from .sweep import SweepCalls

BEARING_REPORT_DELTA = 5.0
LISTEN_ABOVE_M = 15.0       # … och så långt över det lyssnar vi efter fartyg
LAYER_CLEAR_M = 20.0       # så långt under språngskiktet måste vi för att gömma oss
DIP_REPORT_S = 300         # doppingsonaren: en rad per ny doppunkt (bäringen i 30°-steg), högst så ofta
DIP_NEW_DEG = 15.0         # ... och larm bara första doppet, när den flyttat så här mycket i bäring eller kommit närmare
DIP_FRESH_S = 900          # ... eller när den inte hörts på så länge (en ny helikopter, eller samma igen)
FOGHORN_REPORT_S = 900     # mistluren från samma fartyg (eller bäring) sägs högst så ofta
CLASS_BATCH_S = 5          # klassningar samlas på en rad tills ingen ny kommit på så länge …
CLASS_BATCH_MAX_S = 20     # … högst så länge
LOST_BATCH_S = 20          # tappade (och åter hörda) kontakter samlas på en rad tills ingen ny kommit på så länge,
CONVOY_SAY_S = 600          # "hör N av M i konvojen" högst så här ofta (tappad helt, hörd igen: alltid)
LOST_BATCH_MAX_S = 60      # ... högst så länge; en som hörs igen innan raden sagts nämns inte (krig-kort frö 61:
                           # konvojen vid hörgränsen gav fyra rader "har tappat" på 50 s, 5 s förut)
BEARING_REPORT_MAX_AGE = 300
BEARING_MIN_GAP_S = 60       # samma kontakts bäring ropas inte oftare (jakt nära: annars var 5:e s)
SMOOTH_OBS = 6
FAST_PING_S = 13
SLOW_PING_S = 20            # så här långt mellan pingarna två gånger i rad: takten har minskat
PING_SAME_DEG = 8.0         # okända pingar inom så här många grader räknas som samma pingare
PING_DRIFT_DEG_PER_S = 0.4  # ... plus så här mycket per sekund sedan förra pingen (pingaren rör sig)
PING_SAME_MAX_DEG = 20.0
PING_DRIFT_NEAR_DEG_PER_S = 1.5     # starka pingar (≥ PING_NEAR_RL): pingaren är nära och svänger fort
PING_SAME_MAX_NEAR_DEG = 60.0
UWT_FIRST_S = 120           # undervattenstelefonen: första gången, sedan dubbelt så länge emellan
UWT_MAX_S = 1800
UWT_RESET_S = 1800          # tyst så här länge: nästa är en ny omgång
CLOSE_FIRST_S = 300         # "pingarna är mycket starka": samma glesning per pingare
CLOSE_MAX_S = 1800
CLOSE_RESET_S = 2400
PING_KNOWN_S = 900          # en känd pingare som tappats som kontakt känns igen på bäringen så länge efter den senaste pingen då också
                            # maskinerna hördes (`q["known"]`); pingarna utan maskiner förlänger inte tiden (`_forget_names`)
PING_SMOOTH = 0.5           # ny ping väger så här mycket i pingarens bäring
PING_RATE_GAIN = 0.5        # ny drift väger så här mycket i pingarens skattade drift
PING_RATE_MAX = 2.0         # pingarens bäringsdrift (°/s, ur pingarna) som grinden räknar med, högst
PING_RATE_HORIZON_S = 30    # driften räknas fram högst så här långt; ett längre uppehåll börjar om bäringen
                            # (en gammal drift över 6 min gav 38° fel, en nära passages −1,7°/s över 91 s 55°)
PING_LEVEL_DEG_PER_DB = 3.0 # två pingare i grinden: nivån skiljer dem (en dB väger som tre grader)
PING_LEVEL_SMOOTH = 0.5     # ny ping väger så här mycket i pingarens nivå
PING_MIN_GAP_S = 6          # en pingare pingar inte tätare (jagaren högst var 6:e s) utom dubbelpingen vid ett
                            # (var 4: två eskorter 9° isär som pingade med 4 s mellanrum blev en pingare med
                            # falsk drift, och "Någon söker" kom tre gånger på 46 s, konvoj frö 63)
PING_DOUBLE_DB = 2.0        # nytt datum, på samma nivå och bäring: två pingar på en sekund som skiljer sig mer
                            # är två pingare (krig-kort frö 17: två jagare 5° och 4 dB isär, en sekund emellan,
                            # blev en pingare i snabb takt med 2°/s drift; "Någon söker" 15 gånger på 10 min)
# Så starka pingar (mottagen nivå, dB) kommer från en jagare nära nog att jaga oss: en jagarping
# på 230 dB når hit på ~8 nm (~5,5 nm genom skiktet). Svagare pingar i snabb takt jagar något
# långt bort: sonar säger det, men inget stridslarm (HuntSigns) och inget förslag om att undvika.
SLOW_AFTER_BACK_S = 1800        # sonar föreslog den gamla farten igen: så länge ber den inte om låg fart
PINGER_FRESH_S = 120         # så färsk ping räcker för bäringen bort från pingaren (`pinger_bearing`)
PING_NEAR_RL = 142.0
# Styrkan som avstånd (spaningen, `ping_within`): med skiktets avdrag är pingaren inom så här många sjömil (nm, dB). Mätt 2026-12-24
# (3 700 pingar från jagare, Norska havet och Karibien i krig): 142 dB under skiktet 3,6–4,5 nm, 148 dB 2,0–2,6; över skiktet sju dB till.
PING_RANGE_DB = ((0.8, 165.0), (3.0, 154.0), (5.0, 149.0))
NEAR_LAYER_NM, NEAR_LAYER_S = 3.0, 60       # i världen: en så nära pingare, nyss hörd, är skäl för skiktet också när den inte är ny …
NEAR_LAYER_EVERY_S = 600                    # … och så tätt får rådet komma igen när båten gått upp över skiktet sedan det förra
LAYER_EVERY_S = 1800        # rådet om skiktet
SPLASH_HEARD_S = 120        # hördes plasken så nyss har rådet om laddningarna redan kommit
# Svaga pingar (under PING_NEAR_RL) i en jakt: är pingaren långt bort har den inte oss längre. Styrkan ensam säger
# inte det: hamnens patrullbåt (196 dB) är lika svag på 0,3 nm som jagaren på 8 nm, och den svänger ut ur sitt anfall
# i minuter. Operatören går därför på hur jakten började: kom pingarna aldrig säkert nära (`_ping_near`, ett skikt
# över gränsen) är jakten över efter HUNT_FAR_PINGS svaga i rad (en avlägsen eskort på gränsen höll oss förut
# "jagade" i timmar, M3b 3.11, och de svaga ger inga jakttecken); har de varit säkert nära är de svaga pingarna
# jakttecken som förut, och jakten är över först efter HUNT_FAR_SURE_S utan en enda nära ping (sundet-in frö 0: tre
# svaga pingar i rad släppte jakten mitt i patrullbåtens anfall på 0,3 nm).
HUNT_FAR_PINGS = 3
HUNT_FAR_SURE_S = 1800
# Är pingarna en och samma sändares (`_pace_up`)? Mätt 2026-12-26 (6 800 pingpar från jagare som har oss): utanför 0,6 nm skiljer två pingar
# i rad mindre än 1,3 dB i 98 % av fallen; närmare än så ändras styrkan fort (patrullbåtens 196 dB når
# aldrig PACE_CLOSE_RL: därför också pingarna som stiger eller faller hela vägen).
PACE_DB = 1.5
PACE_CLOSE_RL, PACE_CLOSE_DB = 158.0, 6.0
PACE_KNOWN_DB = 3.0         # … och så mycket när besättningen redan vet att de jagar oss: nära ändras den lilla båtens styrka fort
PACE_JITTER_S = 3           # så ojämnt pingar en jagare i lugn takt
PACE_KEPT_S = 75            # så länge minns operatören pingarna för taktens skull
PING_KEPT_S = 900           # så länge minns operatören en stark ping (`ping_within`)
PING_LAYER_DB = 7.0         # operatörens tumregel för vad skiktet tar av en ping
PING_FAR_REPORT_S = 900     # en avlägsen jakt från samma pingare rapporteras inte oftare
# I världen (P1, en båt som gått in i ett område, `mission["boarded_t"]`): eskorterna i området pingar jämt, 12–40 nm
# bort, och en ny kapten fick 4–9 pingrapporter den första halvminuten (20 av 20 hav i Karibien). Sonar lyssnar en stund
# efter inträdet och säger de avlägsna pingarna en gång, samlade (`sonar.ping.summary`); sedan bara en avlägsen ping i en
# ny riktning, en som blivit starkare eller kommit nära. Nära pingar larmar som förut.
ENTRY_LISTEN_S = 60         # så länge lyssnar sonar när kaptenen kommit tillbaka efter vilan
BOARD_LISTEN_S = 110        # … och efter inträdet: tills stabens första order kommit (`passage.ORDERS_S`, 90 s). Styrkan den gäller läggs
#                             ut då, och dess eskort pingar några sekunder senare: förut en rad till strax efter sammanfattningen
FAR_SAME_DEG = 20.0         # avlägsna pingar inom så här många grader är samma riktning, som redan sagts
FAR_TOLD_S = 1800           # en sagd riktning som inte hörts på så länge är glömd: nästa ping där är ny
FAR_STRONGER_DB = 6.0       # så mycket starkare än när riktningen sades: sonar säger det
# Avlägsna pingar räknas inte som en ökad takt i världen: två eskorter i samma bäring som pingar var 15–30:e s ger
# korta mellanrum, jämna nog att likna en enda jagare i anfall, och "De jagar något långt bort" kom i 13 av 36 pingrapporter
# den första minuten (Karibien, frö 1–5; i alla utom en var det två eller tre fartyg). Takten och styrkan skiljer dem inte.
BUOY_FIELD_N = 3             # så många plask …
BUOY_FIELD_S = 20 * 60       # … på så lång tid är ett mönster, som sägs en gång
ICE_REPORT_S = 1800          # knakande is rapporteras inte oftare
PROFILE_KEEP_S = 3 * 3600    # djupprofilen minns hörda ljud så här länge
# Djupprofilens symboler för hörda ljud (och våra egna): (symbol, stil)
HEARD_SYMBOL = {
    "ping": ("◦", "heard_ping"), "splash": ("↓", "heard_splash"),
    "explosion": ("✱", "heard_explosion"), "practice": ("*", "heard_practice"),
    "buoy": ("⊥", "heard_buoy"), "buoy_ping": ("◎", "heard_buoy"),
    "uwt": ("~", "heard_other"), "breakup": ("×", "heard_explosion"),
}
# djuren (`animals.py`): bara i vattenfallet, medan sonar lyssnar på dem
ANIMAL_SYMBOL = ("≈", "heard_other")
OWN_SYMBOL = {"ping": ("!", "own_sound"), "launch": ("»", "own_sound"),
              "decoy": ("o", "own_sound"), "blow": ("↑", "own_sound"),
              "astern": ("◂", "own_sound"), "reload": ("¤", "own_sound"),
              "clatter": ("≡", "own_sound"), "repair": ("h", "own_sound"),
              "collision": ("X", "own_sound")}


# Kollisionskurs (stående bäring, stigande styrka) medan vi är grunda nog att ett fartyg når oss: sonar ropar
# och föreslår djupet ned. Ett fartyg som passerar vid sidan drar i bäring; det som kommer rakt på står still.
PING_FELT_S = 45            # avdelningarna: en stark ping så nyligen hörs genom skrovet
BANG_FELT_S = 12            # … en detonation eller vårt eget skott
SCREWS_FELT_S = 60          # … och propellrarna (så starka som COLLIDE_SE)
COLLIDE_DEPTH_M = 30        # grundare köl än så (tornet når upp i ett ytfartygs djupgående)
COLLIDE_SE = 28.0           # så stark signal …
COLLIDE_RISE_DB = 3.0       # … som stigit så mycket …
COLLIDE_WINDOW_S = 60       # … det senaste så här långa fönstret (minst halva) …
COLLIDE_BEARING_DEG = 6.0   # … med bäringen inom så här många grader
COLLIDE_DIVE_M = 40
COLLIDE_EVERY_S = 300
CONTACTS_NAMED = 2          # systemtavlan: så här många kontakter nämns vid namn
LINE_AFTER_LOST_S = 300     # en tappad kontakt står kvar i sonarvyns lista så här länge


def contacts_text(held: list[str], threats: int) -> str:
    """Systemtavlans rad: antalet och hur många som är hot; beteckningarna bara när de är
    få (panelen är smal, listan står i huvudraden och sonarvyn)."""
    if not held:
        return "inga"
    hot = f"{threats} hot" if threats else ""
    if len(held) <= CONTACTS_NAMED:
        return ", ".join(held) + (f" ({hot})" if hot else "")
    return f"{len(held)}" + (f" ({hot})" if hot else "")


def _recent(marks: list, now: int) -> list:
    """Vattenfallets märken från den senaste timmen."""
    if marks and marks[0].t < now - WATERFALL_KEEP_S:
        return [m for m in marks if m.t >= now - WATERFALL_KEEP_S]
    return marks


@dataclass(frozen=True)
class ActivePing(Order):
    pass


@dataclass(frozen=True)
class BelowLayer(Order):
    """"under skiktet": sonar väljer djupet ur språngskiktet, botten och skrovet (`SonarRoom.resolve`)."""


def _src(d: dict) -> str:
    return f" från {d['designation']}" if d.get("designation") else ""


def _far(d: dict) -> str:
    return "långt bort" if d.get("sure") else "troligen långt bort"


def _and_list(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " och " + xs[-1]


def _only_pings(d: dict) -> str:
    """Kontakten är tappad på passiv sonar men pingarna känns igen: säg det, så att det inte låter
    som att vi har den igen."""
    return f" Maskinerna på {d['designation']} hör vi inte, bara pingarna." if d.get("lost") else ""


# Sjunkbombernas klassning (KV2): sonaren hör bara den mottagna nivån. En signalladdning ger
# 195 dB vid källan, en skarp 230: en signalladdning nära låter som en skarp flera sjömil bort.
# Starkare än en signalladdning kan låta (närmast CHARGE_MIN_M) är skarpt, säkert. Annars avgör
# avståndet till den som fällde den (plottets lösning), med kvalitet ur avståndets osäkerhet;
# utan avstånd: "troligen signalladdningar, eller skarpa långt bort", osäker.
CHARGE_SIGNAL_DB = acoustics.EXPLOSION_PRACTICE
CHARGE_REAL_DB = acoustics.EXPLOSION_REAL
CHARGE_MIN_M = 50.0
CHARGE_MARGIN_DB = 4.0
CHARGE_TL_SIGMA_Q = (4.0, 9.0, 17.0)     # osäkerheten i dB under detta: säker, god, osäker
NEAR_SE = 110                            # så starkt: nära
SHAKE_RL = 173.0                         # mottagen nivå (dB) då en sjunkbomb skakar båten: en skarp på ~550 m

CONTACT_NOTE_S = 30          # så ofta antecknas att vi hör något (världens takt, 9.2)
AMBIENT_EVERY_S = 60        # havsbruset läses av så här ofta
AMBIENT_REPORT_DB = 2.0     # så stor ändring säger sonaren till om

def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " och " + items[-1]


def _layer_new(d: dict) -> str:
    """Det nya som är skälet till rådet om skiktet, och att vi ligger (ovanför det)."""
    new = d.get("new") or ""
    return "De pingar nära, och vi ligger" if new == "ping" else "Någon pingar långt bort, och vi ligger" if new == "far" else \
        f"{new} är ny, och vi ligger" if new else "Vi ligger"


def _layer_new_ru(d: dict) -> str:
    new = d.get("new") or ""
    return "Гидролокатор рядом. " if new == "ping" else "Далёкий гидролокатор. " if new == "far" else \
        f"Новый контакт, {R.contact(new)}. " if new else ""


PHRASES = {
    "sonar.rain": lambda d: (f"Kapten, sonar. Regn på ytan, det smattrar i lurarna: havsbruset har ökat cirka "
                             f"{abs(d['db']):.0f} dB. Vi hör sämre, kontakterna hörs kortare.") if d["on"] else
    "Kapten, sonar. Regnet har slutat, vi hör längre igen.",
    "sonar.trawling": lambda d: f"Kapten, sonar. {d['designation']} trålar, vinscharna och vajrarna hörs. "
    "Trålen hänger några hundra meter akterom den, en bit ned: håll undan akterom den.",
    "sonar.foghorn": lambda d: f"Kapten, sonar. Mistlur i bäring {fmt_course(d['bearing'])}"
    + (f", från {d['designation']}" if d.get("designation") else "") + ". Ett fartyg i dimma däruppe.",
    "sonar.ambient": lambda d: f"Kapten, sonar. Havsbruset har {'ökat' if d['db'] > 0 else 'minskat'} "
    f"cirka {abs(d['db']):.0f} dB. " + ("Vi hör sämre, kontakterna hörs kortare." if d["db"] > 0
                                        else "Vi hör längre nu."),
    "sonar.new_contact": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! Ny kontakt i bäring {fmt_course(d['bearing'])}. "
    f"Betecknas {d['designation']}. {d['classification'][:1].upper()}{d['classification'][1:]}.",
    "sonar.classified": lambda d: f"{d['designation']} klassas som {d['classification']}.",
    "sonar.classified.many": lambda d: "Kapten, sonar. Klassningar: " + "; ".join(
        f"{_and(g['designations'])} är {g['classification']}" for g in d["groups"]) + ".",
    "sonar.bearing": lambda d: f"{d['designation']}, bäring {fmt_course(d['bearing'])}, "
    f"{d['strength']} signal" + {1: ", bäringen drar höger", -1: ", bäringen drar vänster"}
    .get(d.get("drift", 0), "") + ".",
    "sonar.lost": lambda d: f"Kapten, sonar. Har tappat {d['designation']}"
    + (f", sista bäring {fmt_course(d['last_bearing'])}" if d.get("last_bearing") is not None else "")
    + ".",
    "sonar.lost.many": lambda d: "Kapten, sonar. Har tappat "
    + _and([c["designation"] + (f" ({fmt_course(c['last_bearing'])})" if c.get("last_bearing")
                                is not None else "") for c in d["contacts"]]) + ".",
    "sonar.regained": lambda d: f"{d['designation']} hörs igen, bäring {fmt_course(d['bearing'])}.",
    "sonar.convoy.lost": lambda d: "Kapten, sonar. Har tappat konvojen"
    + (f", sista bäring {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "") + ".",
    "sonar.convoy.regained": lambda d: "Kapten, sonar. Konvojen hörs igen"
    + (f", bäring {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "")
    + (f", {d['held']} av {d['total']} fartyg." if d["total"] > 1 else "."),
    "sonar.convoy.count": lambda d: f"Kapten, sonar. Konvojen hörs {'svagare' if d['lost'] else 'bättre'}: "
    f"vi hör {d['held']} av {d['total']} fartyg.",
    "sonar.regained.many": lambda d: "Kapten, sonar. "
    + _and([f"{c['designation']} ({fmt_course(c['bearing'])})" for c in d["contacts"]]) + " hörs igen.",
    "sonar.ping.first": lambda d: f"Kapten, sonar! Aktiv sonar i bäring {fmt_course(d['bearing'])}"
    f"{_src(d)}. Någon söker." + (f" Svaga pingar, {_far(d)}." if d.get("far") else ""),
    "sonar.ping.fast": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! Pingtakten{_src(d)} har ökat kraftigt. "
    "De har troligen kontakt med oss!" + _only_pings(d),
    "sonar.ping.fast_far": lambda d: f"Kapten, sonar. Pingtakten{_src(d)} har ökat, men pingarna är svaga. "
    f"De jagar något {_far(d)}, inte oss." + _only_pings(d),
    "sonar.ping.slow": lambda d: f"Pingtakten{_src(d)} har minskat igen." + _only_pings(d),
    "sonar.ping.summary": lambda d: f"Kapten, sonar. Sedan vi kom in hör jag aktiv sonar i "
    f"{'bäring' if len(d['bearings']) == 1 else 'bäringarna'} {_and_list([fmt_course(b) for b in d['bearings']])}. "
    f"Svaga pingar, {_far(d)}: de söker, troligen inte efter oss.",
    "sonar.ping.stronger": lambda d: (
        f"{ru('Tovarisjtj komandir')}, sonar! Pingarna i bäring {fmt_course(d['bearing'])}{_src(d)} är starka nu. "
        "Pingaren är nära." if d.get("near") else
        f"Kapten, sonar. Pingarna i bäring {fmt_course(d['bearing'])}{_src(d)} är starkare nu, men fortfarande svaga, "
        f"{_far(d)}."),
    "sonar.collision_course": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! Propellrarna från {d['designation']} "
    f"i bäring {fmt_course(d['bearing'])} blir starkare och bäringen står still: han kommer rakt över oss!"
    + (f" Föreslår djup {d['depth']}, under hans köl!" if d.get("depth") else ""),
    "sonar.ping.close": lambda d: f"Pingarna{_src(d)} är mycket starka nu, kapten. "
    "Jag hör dem genom skrovet." + _only_pings(d),
    "sonar.splash": lambda d: f"Kapten, sonar! Plask i vattnet, bäring {fmt_course(d['bearing'])}"
    + (", nära!" if d.get("near") else ".") + " Sjunkbomber!",
    "sonar.explosion": lambda d: (
        (f"Små detonationer i bäring {fmt_course(d['bearing'])}. Troligen signalsjunkbomber"
         + (", eller skarpa långt bort." if d.get("quality", 3) <= Quality.OSAKER else "."))
        if d.get("practice") else
        f"Detonation i bäring {fmt_course(d['bearing'])}" + (", mycket nära!" if d.get("near") else "!")
        + (" Skarpa laddningar." if d.get("quality", 0) >= Quality.GOD else "")),
    "sonar.nuclear": lambda d: f"Kapten! Enorm detonation i bäring {fmt_course(d['bearing'])}. "
    "Hela hydrofonen är mättad.",
    "sonar.uwt": lambda d: f"Undervattenstelefon i bäring {fmt_course(d['bearing'])}. "
    + ("De sänder fortfarande, samma uppmaning." if d.get("again") else
       "Morse, upprepat. Jag tror de uppmanar oss att gå till ytan."),
    "sonar.breakup": lambda d: f"Brytningsljud i bäring {fmt_course(d['bearing'])}{_src(d)}. "
    "Skott som ger vika. Ett fartyg sjunker, kapten.",
    "sonar.buoy": lambda d: f"Kapten, sonar. Tungt plask i bäring {fmt_course(d['bearing'])}, som släppt från hög höjd, "
    "inget motorljud. Troligen en sonoboj från ett flygplan som söker." if d.get("high") else
    f"Kapten, sonar. Små plask i bäring {fmt_course(d['bearing'])}, "
    "inget motorljud. Troligen sonobojar från ett flygplan. De lyssnar efter oss.",
    "sonar.buoy.ring": lambda d: f"Kapten, sonar! Lätt plask i bäring {fmt_course(d['bearing'])}, släppt lågt. "
    "Flyget lägger sonobojar kring ett läge: de tror sig ha en ubåt här.",
    "sonar.buoy.field": lambda d: f"Kapten, sonar. Fler plask, bäring "
    + _and([fmt_course(b) for b in d["bearings"]]) + ". Flyget lägger ut sonobojar i ett mönster"
    + ("." if d.get("hunted") else ": de söker en ubåt här. Hör en boj oss ropar de hit jagarna."),
    "sonar.dip": lambda d: f"Helikoptern doppar igen, bäring {fmt_course(d['bearing'])}"
    + (", mycket starka." if d.get("near") else ".") if d.get("again") else
    f"{ru('Tovarisjtj komandir')}, sonar! Korta ljusa pingar i bäring "
    f"{fmt_course(d['bearing'])}, från en fast punkt" + (", mycket starka" if d.get("near") else "")
    + ". Inget motorljud: doppingsonar från en helikopter. Den flyttar sig mellan doppen.",
    "sonar.buoy_ping": lambda d: f"Kapten, sonar! Korta ljusa pingar i bäring "
    f"{fmt_course(d['bearing'])}, från en fast punkt. Aktiv sonoboj.",
    "sonar.suggest.quiet": lambda d: "Kapten, sonar. Föreslår smygmotor, så hör bojarna oss sämre.",
    "sonar.ice": lambda d: f"Knakande isljud i bäring {fmt_course(d['bearing'])}"
    + (", starkt. Isen skruvar sig nära." if d.get("near") else ". Isen skruvar sig."),
    "sonar.active.none": lambda d: "Aktiv sonar: inga ekon.",
    "sonar.active.echo": lambda d: f"Aktiv sonar: eko {d['designation']} i bäring "
    f"{fmt_course(d['bearing'])}, avstånd {nm(d['range'])} sjömil.",
    "sonar.active.refused": lambda d: f"Kapten, {d['reason']}.",
    "sonar.suggest.layer": lambda d: f"Kapten, sonar. {_layer_new(d)} ovanför språngskiktet på "
    f"{d['layer']:.0f} meter. Föreslår djup {d['depth']:.0f}, under skiktet hörs vi sämre.",
    "sonar.layer.go": lambda d: f"Språngskiktet ligger på {d['layer']:.0f} meter. {d['depth']:.0f} meter tar oss under det.",
    "sonar.layer.already": lambda d: f"Språngskiktet ligger på {d['layer']:.0f} meter. "
    + (f"Vi är redan på väg ned till {d['depth']:.0f}, under det." if d["down"]
       else f"Vi är redan under det, beordrat djup {d['depth']:.0f}."),
    "sonar.layer.refused": lambda d: "Kapten, sonar. " + {
        "none": lambda: "Det finns inget språngskikt här att gå under.",
        "bottom": lambda: "Vi är på väg ned mot botten." if d.get("down") else "Vi ligger på botten.",
        "shallow": lambda: f"Det är för grunt här för att gå under språngskiktet, det ligger på {d['layer']:.0f} meter.",
        "hull": lambda: f"Skrovet tål inte att vi går under språngskiktet, det ligger på {d['layer']:.0f} meter.",
    }[d["why"]](),
    "sonar.suggest.depth_change": lambda d: f"Kapten, sonar. Föreslår djupändring till "
    f"{d['depth']:.0f} meter, " + ("så att laddningarna är inställda på fel djup!"
                                    if d.get("cause") == "charges" else "så att de tappar ekot!"),
    "sonar.suggest.slow": lambda d: f"Kapten, sonar. Vi hör dåligt i {d['speed']:.0f} knop. "
    "Föreslår fart 4.",
}
phrases.register(PHRASES)


STRENGTH_RU = {"svag": "слабый", "tydlig": "чёткий", "stark": "сильный"}


def _ru_src(d: dict) -> str:
    return f" от {R.contact(d['designation'], True)}" if d.get("designation") else ""


def _ru_far(d: dict) -> str:
    return "далеко" if d.get("sure") else "видимо, далеко"


SHIP_RU = ("судно", "судна", "судов")


def _ru_only_pings(d: dict) -> str:
    return " Шумов винтов не слышно, только посылки." if d.get("lost") else ""


def _ru_and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " и " + xs[-1]


def _ru_cap(s: str) -> str:
    return s[:1].upper() + s[1:]


RU_PHRASES = {
    "sonar.rain": lambda d: f"{R.CAPTAIN}, акустик. " + ("Дождь на поверхности, слышимость хуже." if d["on"]
                                                         else "Дождь кончился, слышимость лучше."),
    "sonar.trawling": lambda d: f"{R.CAPTAIN}, акустик. {_ru_cap(R.contact(d['designation']))} тралит. "
    "Не подходите к нему с кормы.",
    "sonar.foghorn": lambda d: f"{R.CAPTAIN}, акустик. Туманный горн, пеленг {R.course(d['bearing'])}. "
    "Наверху туман.",
    "sonar.ambient": lambda d: f"{R.CAPTAIN}, акустик. Шумы моря "
    + ("усилились, слышимость хуже." if d["db"] > 0 else "ослабли, слышимость лучше."),
    "sonar.active.refused": lambda d: f"{R.CAPTAIN}, акустик. Выполнить не могу.",
    "sonar.new_contact": lambda d: f"{R.CAPTAIN}, акустик! Новый контакт, пеленг "
    f"{R.course(d['bearing'])}, {R.contact(d['designation'])}. "
    f"{_ru_cap(R.classification(d['classification']))}.",
    "sonar.classified": lambda d: f"{_ru_cap(R.contact(d['designation']))}: "
    f"{R.classification(d['classification'])}.",
    "sonar.classified.many": lambda d: f"{R.CAPTAIN}, акустик. Классификация: " + "; ".join(
        ", ".join(R.contact(x) for x in g["designations"]) + f" — {R.classification(g['classification'])}"
        for g in d["groups"]) + ".",
    "sonar.bearing": lambda d: f"{_ru_cap(R.contact(d['designation']))}, пеленг "
    f"{R.course(d['bearing'])}, сигнал {STRENGTH_RU.get(d['strength'], '')}"
    + {1: ", пеленг смещается вправо", -1: ", пеленг смещается влево"}.get(d.get("drift", 0), "")
    + ".",
    "sonar.lost": lambda d: f"{R.CAPTAIN}, акустик. {_ru_cap(R.contact(d['designation']))} потеряна"
    + (f", последний пеленг {R.course(d['last_bearing'])}" if d.get("last_bearing") is not None
       else "") + ".",
    "sonar.lost.many": lambda d: f"{R.CAPTAIN}, акустик. Потеряны: "
    + ", ".join(R.contact(c["designation"]) for c in d["contacts"]) + ".",
    "sonar.convoy.lost": lambda d: f"{R.CAPTAIN}, акустик. Конвой потерян"
    + (f", последний пеленг {R.course(d['bearing'])}" if d.get("bearing") is not None else "") + ".",
    "sonar.convoy.regained": lambda d: f"{R.CAPTAIN}, акустик. Конвой снова слышен"
    + (f", пеленг {R.course(d['bearing'])}" if d.get("bearing") is not None else "") + ".",
    "sonar.convoy.count": lambda d: f"{R.CAPTAIN}, акустик. Конвой слышен {'хуже' if d['lost'] else 'лучше'}: "
    f"{R.count(d['held'], SHIP_RU)} из {d['total']}.",
    "sonar.regained": lambda d: f"{_ru_cap(R.contact(d['designation']))} снова слышна, пеленг "
    f"{R.course(d['bearing'])}.",
    "sonar.regained.many": lambda d: f"{R.CAPTAIN}, акустик. Снова слышны: "
    + ", ".join(R.contact(c["designation"]) for c in d["contacts"]) + ".",
    "sonar.ping.first": lambda d: f"{R.CAPTAIN}, акустик! Работа гидролокатора, пеленг "
    f"{R.course(d['bearing'])}{_ru_src(d)}. "
    + (f"Посылки слабые, {_ru_far(d)}." if d.get("far") else "Нас ищут."),
    "sonar.ping.fast": lambda d: f"{R.CAPTAIN}, акустик! Темп посылок{_ru_src(d)} резко возрос. "
    "Видимо, они нас обнаружили!" + _ru_only_pings(d),
    "sonar.ping.fast_far": lambda d: f"{R.CAPTAIN}, акустик. Темп посылок{_ru_src(d)} возрос, "
    f"но посылки слабые. Ищут кого-то {_ru_far(d)}, не нас." + _ru_only_pings(d),
    "sonar.ping.slow": lambda d: f"Темп посылок{_ru_src(d)} снова снизился." + _ru_only_pings(d),
    "sonar.ping.summary": lambda d: f"{R.CAPTAIN}, акустик. Слышу работу гидролокаторов, "
    f"{'пеленг' if len(d['bearings']) == 1 else 'пеленги'} {_ru_and([R.course(b) for b in d['bearings']])}. "
    f"Посылки слабые, {_ru_far(d)}: ищут, видимо, не нас.",
    "sonar.ping.stronger": lambda d: (
        f"{R.CAPTAIN}, акустик! Посылки, пеленг {R.course(d['bearing'])}{_ru_src(d)}, сильные. Он близко."
        if d.get("near") else
        f"{R.CAPTAIN}, акустик. Посылки, пеленг {R.course(d['bearing'])}{_ru_src(d)}, сильнее, но всё ещё слабые, "
        f"{_ru_far(d)}."),
    "sonar.collision_course": lambda d: f"{R.CAPTAIN}, акустик! Шум винтов {R.contact(d['designation'], genitive=True)} "
    "усиливается, пеленг не меняется: идёт прямо на нас!"
    + (f" Предлагаю глубину {R.count(d['depth'], R.METER)}!" if d.get("depth") else ""),
    "sonar.ping.close": lambda d: f"Посылки{_ru_src(d)} очень сильные, товарищ командир. "
    "Слышно через корпус." + _ru_only_pings(d),
    "sonar.splash": lambda d: f"{R.CAPTAIN}, акустик! Всплески, пеленг {R.course(d['bearing'])}"
    + (", близко!" if d.get("near") else ".") + " Глубинные бомбы!",
    "sonar.explosion": lambda d: (
        f"Слабые взрывы, пеленг {R.course(d['bearing'])}. Видимо, сигнальные заряды."
        + (" Или боевые, далеко." if d.get("quality", 3) <= Quality.OSAKER else "")
        if d.get("practice") else
        f"Взрыв, пеленг {R.course(d['bearing'])}" + (", очень близко!" if d.get("near") else "!")),
    "sonar.nuclear": lambda d: f"{R.CAPTAIN}! Мощнейший взрыв, пеленг {R.course(d['bearing'])}. "
    "Гидрофоны забиты.",
    "sonar.uwt": lambda d: f"Звукоподводная связь, пеленг {R.course(d['bearing'])}. "
    + ("Всё ещё передают то же." if d.get("again") else "Морзе, повторяют. Думаю, требуют всплыть."),
    "sonar.breakup": lambda d: f"Шумы разрушения корпуса, пеленг {R.course(d['bearing'])}"
    f"{_ru_src(d)}. Переборки не выдерживают. Судно тонет, товарищ командир.",
    "sonar.buoy": lambda d: f"{R.CAPTAIN}, акустик. Тяжёлый всплеск, пеленг {R.course(d['bearing'])}, "
    "сброшен с высоты. Видимо, самолёт ищет и ставит буи." if d.get("high") else
    f"{R.CAPTAIN}, акустик. Слабые всплески, пеленг "
    f"{R.course(d['bearing'])}, шума винтов нет. Видимо, самолёт ставит буи. Нас слушают.",
    "sonar.buoy.ring": lambda d: f"{R.CAPTAIN}, акустик! Лёгкий всплеск, пеленг "
    f"{R.course(d['bearing'])}, сброшен низко. Самолёт ставит буи вокруг точки: думают, что лодка здесь.",
    "sonar.buoy.field": lambda d: f"{R.CAPTAIN}, акустик. Ещё всплески, пеленги "
    + _ru_and([R.course(b) for b in d["bearings"]]) + ". Самолёт ставит поле буёв"
    + ("." if d.get("hunted") else ": ищут здесь лодку. Услышат нас, вызовут эсминцы."),
    "sonar.dip": lambda d: f"Вертолёт снова опустил станцию, пеленг {R.course(d['bearing'])}"
    + (", очень сильно." if d.get("near") else ".") if d.get("again") else
    f"{R.CAPTAIN}, акустик! Короткие высокие посылки, пеленг {R.course(d['bearing'])}, "
    "из одной точки. Шума винтов нет: опускаемая станция вертолёта.",
    "sonar.buoy_ping": lambda d: f"{R.CAPTAIN}, акустик! Короткие высокие посылки, пеленг "
    f"{R.course(d['bearing'])}, из неподвижной точки. Активный буй.",
    "sonar.suggest.quiet": lambda d: f"{R.CAPTAIN}, акустик. Предлагаю перейти на электромотор, "
    "тогда буи нас хуже услышат.",
    "sonar.ice": lambda d: f"Треск льда, пеленг {R.course(d['bearing'])}"
    + (", сильный. Лёд торосится рядом." if d.get("near") else ". Лёд торосится."),
    "sonar.active.none": lambda d: "Активный поиск: эха нет.",
    "sonar.active.echo": lambda d: f"Активный поиск: эхо от {R.contact(d['designation'], True)}, "
    f"пеленг {R.course(d['bearing'])}, дистанция {R.dec(d['range'], R.MILE)}.",
    "sonar.suggest.layer": lambda d: f"{R.CAPTAIN}, акустик. {_layer_new_ru(d)}Мы над слоем скачка, он на глубине "
    f"{R.count(d['layer'], R.METER)}. Предлагаю глубину {R.count(d['depth'], R.METER)}, "
    "под слоем нас хуже слышно.",
    "sonar.layer.go": lambda d: f"Слой скачка на глубине {R.count(d['layer'], R.METER)}. "
    f"Глубина {R.count(d['depth'], R.METER)}, будем под слоем.",
    "sonar.layer.already": lambda d: f"Слой скачка на глубине {R.count(d['layer'], R.METER)}. "
    + ("Уже идём под слой." if d["down"] else "Мы уже под слоем."),
    "sonar.layer.refused": lambda d: f"{R.CAPTAIN}, акустик. " + {
        "none": "Слоя скачка здесь нет.",
        "bottom": "Ложимся на грунт." if d.get("down") else "Лежим на грунте.",
        "shallow": "Здесь слишком мелко, под слой не уйти.",
        "hull": "Корпус не выдержит, под слой не уйти.",
    }[d["why"]],
    "sonar.suggest.depth_change": lambda d: f"Предлагаю сменить глубину на "
    f"{R.count(d['depth'], R.METER)}, " + ("чтобы бомбы были установлены на неверную глубину!"
                                          if d.get("cause") == "charges" else "чтобы они потеряли эхо!"),
    "sonar.suggest.slow": lambda d: f"{R.CAPTAIN}, акустик. На ходу {R.count(d['speed'], R.KNOT)} "
    "слышим плохо. Предлагаю ход четыре узла.",
}
phrases.register_ru(RU_PHRASES)


CALL_SOON_S = 20            # en ping så här tätt efter plasken ändrar inte skälet för rådet
DOORS_S = 60                # torpedluckorna hörda så nyligen
ECHO_NEWS_S = 600           # ekot borta så här länge: nästa är något nytt (rådens ordning, `sim/advice.py`)
CHARGES_NEWS_S = 300        # laddningar igen efter så här lång tid: skäl för ett nytt djup; tidigare när vi är framme på
CHARGES_AT_DEPTH_M = 15.0   # det beordrade djupet (så nära): då är de inställda på det (på väg dit är de
# det inte), men högst så här ofta
CHARGES_AGAIN_S = 120


class SonarRoom(AnimalsMixin, IncomingMixin, RecordingMixin, BafflesMixin, LayerMixin, Station):
    REACHES_WORLD = True        # hydrofonerna och aktiv sonar (sensor)
    role = Role.SONAR
    # helikopterns senaste dopp som sagts: (tid, bäring, mycket starka); klassvärde för äldre sparfiler
    _dip_last: tuple[int, float, bool] | None = None
    # flygets bojar i världen (D1): plasken som hörts, (tid, bäring); klassvärde för äldre sparfiler
    _buoys_heard: tuple[tuple[int, float], ...] = ()
    # detonationerna genom skrovet: (tid, skakade båten); klassvärde för äldre sparfiler
    bangs: tuple[tuple[int, bool], ...] = ()
    # i världen (P1): inträdet sonar senast lyssnat efter, när lyssnandet slutar, de avlägsna pingarna det hört
    # [bäring, nivå, säker], och de sagda riktningarna [bäring, nivå, senast hörd]; klassvärden för äldre sparfiler
    _entry_seen: int | None = None
    _entry_until: int | None = None
    _entry_heard: list | None = None
    _far_told: list | None = None
    # "under skiktet" på väg genom `Game.command`: skiktet och djupet sonar valde (aldrig kvar efter ordern)
    _under: dict | None = None
    heard_ping_t: int = -1      # senaste pingen, också från en avlägsen pingare
    _ping_levels: tuple[tuple[int, float], ...] = ()     # de starkaste pingarna nyss: (tid, nivå med skiktets avdrag) (`ping_within`)
    _near_ping_t: int = -1     # senaste pingen från en nära pingare (`mast_risks`; klassvärde)
    _back_t: int = -10**9      # när sonar senast föreslog den gamla farten efter lyssnandet akterut (`baffles.py`)
    _layer_for: str = ""       # det nya som fick sonar att föreslå skiktet (`_suggest_layer`; klassvärde)
    # jakten (`stations/evasion.py`): det sonar senast hörde som ber om ett råd (tid, "ping" eller "charges"), när
    # laddningarna och ekot började i den här omgången; klassvärden för äldre sparfiler
    evade_call: tuple[int, str] = (-10**9, "")
    _under_layer_t: int = -10**9            # när båten senast var under språngskiktet (`_near_pinger_watch`)
    _charges_t: int = -10**9
    _echo_t: int = -10**9
    _echo_last: int = -10**9
    HELP_GROUP = "spaning"
    COMMANDS = [
        CommandSpec(r"(?:(?:gå |ga )?(?:ned |ner )?)?under (?:språng|sprang)?skiktet", lambda m: BelowLayer()),
        CommandSpec(r"aktiv sonar|pinga|ping|aktiv", lambda m: ActivePing(), "aktiv sonar"),
    ]

    def __init__(self, game):
        super().__init__(game)
        self._collide_hist: dict[str, list] = {}
        self.sensor = SonarStation(self.member, game.rng_for("sonar"), boat=game.boat,
                                   animal_rng=game.rng_for("sonar:animals"))
        self._incoming_init()
        self._recording_init()
        self._baffles_init()
        self._last_called: dict[str, tuple[float, int]] = {}
        self._pings: dict[str, dict] = {}
        self._unknown_pingers = 0
        self._last_sound: dict[str, int] = {}
        self._uwt_gap: tuple[int, int] = (UWT_FIRST_S, -1)    # (väntan till nästa, senast sagd)
        self.heard: list[HeardEvent] = []          # för djupprofilen
        self.marks: list[HeardMark] = []           # för vattenfallet (med bäring)
        self.lost: list[LostMark] = []
        self.own_marks: list[OwnMark] = []
        self._ambient: float | None = None         # havsbruset sonaren senast sagt (dB)
        self._lost_batch: list[tuple[str, float | None]] = []   # tappade, ännu inte sagda
        self._rain = False
        self._class_batch: list[tuple[str, str, Quality]] = []    # klassningar, ännu inte sagda
        self._class_t = self._class_last = 0
        self._regained_batch: list[tuple[str, float]] = []      # hörda igen, ännu inte sagda (som de tappade)
        self._regained_t = self._regained_last = 0
        self._lost_t = self._lost_last = 0
        self._convoy_said_t = -10**9            # senaste raden om hur många av konvojen vi hör

    # --- sparat ------------------------------------------------------------------
    def save_state(self) -> dict:
        """Ljuden packade (`sim/ljudminnet.py`), i egna fält: `heard` och `marks` står tomma, så att också en äldre version läser filen."""
        return {**super().save_state(), "heard": [], "marks": [], "packed_sounds": {"heard": pack(self.heard), "marks": pack(self.marks, ("bearing",))}}

    def load_state(self, state: dict) -> None:
        state = dict(state)
        packed = state.pop("packed_sounds", {})
        super().load_state(state)
        # ljud i listorna: en fil från före packningen, eller från en äldre version som läst en packad och hört mer sedan dess
        self.heard = unpack(HeardEvent, packed.get("heard", {})) + self.heard
        self.marks = unpack(HeardMark, packed.get("marks", {}), ("bearing",)) + self.marks

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(SoundHeard, self._note_heard)
        bus.subscribe(OwnSoundMade, self._note_own)
        bus.subscribe(ContactLost, self._note_lost)

    # --- djupprofilen ------------------------------------------------------------
    def _note(self, e: HeardEvent) -> None:
        # Ett ljud per sekund: en sekund hamnar alltid i en enda kolumn (terminalen) eller ruta (webben), och där
        # vinner det med högst `EVENT_PRIO`, det senare vid lika. Bilden blir densamma och pingarna ~14 % färre.
        if self.heard and self.heard[-1].t == e.t:
            if EVENT_PRIO.get(e.kind, 0) >= EVENT_PRIO.get(self.heard[-1].kind, 0):
                self.heard[-1] = e
            return
        self.heard.append(e)
        cutoff = self.now - PROFILE_KEEP_S
        if self.heard[0].t < cutoff:
            self.heard = [h for h in self.heard if h.t >= cutoff]

    def _note_heard(self, e: SoundHeard) -> None:
        kind = "practice" if e.kind == "explosion" and e.practice else e.kind
        if kind in ANIMALS:
            self.marks = _recent([*self.marks, HeardMark(e.t, kind, e.bearing, *ANIMAL_SYMBOL, None)], self.now)
            return
        if kind not in HEARD_SYMBOL:
            return
        sym, style = HEARD_SYMBOL[kind]
        near = e.se > (110 if kind == "explosion" else 45 if kind == "splash" else 75)
        self._note(HeardEvent(e.t, kind, sym, style, near))
        self.marks.append(HeardMark(e.t, kind, e.bearing, sym, style, e.designation))
        self.marks = _recent(self.marks, self.now)

    def _note_own(self, e: OwnSoundMade) -> None:
        if e.kind in OWN_SYMBOL:
            sym, style = OWN_SYMBOL[e.kind]
            self._note(HeardEvent(e.t, "own_" + e.kind, sym, style))
            self.own_marks.append(OwnMark(e.t, e.kind, sym))
            self.own_marks = _recent(self.own_marks, self.now)

    def _note_lost(self, e: ContactLost) -> None:
        tr = self.game.knowledge.track(e.designation)
        if tr is None or tr.last_bearing is None:
            return
        self.lost.append(LostMark(e.t, e.designation, tr.last_bearing))
        self.lost = _recent(self.lost, self.now)

    def profile_items(self) -> list:
        items: list = list(self.heard)
        layer = self.layer_depth()
        if layer is not None:
            items.append(DepthLine(layer, "språngskikt", "layer", "─"))
        return items

    # --- sonarvyn -----------------------------------------------------------------
    def sonar_items(self) -> list:
        """Vattenfallet: varje kontakts bäringar som vi tagit dem, det vi hört och tappat,
        och en rad per kontakt med klassning och bäringsdrift (operatörens egen räkning)."""
        cutoff = self.now - WATERFALL_KEEP_S
        items: list = [*self.marks, *self.lost, *self.own_marks, *self.torpedo_traces()]
        for tr in self.game.knowledge.tracks.values():
            obs = [o for o in tr.observations if o.t >= cutoff and o.source in SONAR_SOURCES]
            if not obs:
                continue
            kind = track_kind(tr)
            items.append(BearingTrace(tr.designation,
                                      tuple((o.t, o.bearing, o.se) for o in obs), kind, tr.held))
            if not tr.held and self.now - obs[-1].t > LINE_AFTER_LOST_S:
                continue
            sol = tr.solution
            drift = bearing_drift([(o.t, o.bearing) for o in obs if o.source == "sonar"],
                                  self.now) if tr.held else None
            items.append(ContactLine(tr.designation, tr.classification, tr.class_quality,
                                     obs[-1].bearing, drift,
                                     sol.quality if sol is not None else None, kind, tr.held))
        return items

    def sonar_noise(self) -> tuple:
        return tuple(self.sensor.noise_log)

    # --- systemtavlan ------------------------------------------------------------
    def system_items(self) -> list:
        held = self.held_designations()
        k = self.game.knowledge
        threats = [d for d in held if (tr := k.track(d)) is not None and tr.threat]
        noise, ice = self.background()
        items = [Gauge("SONAR", "Kontakter", contacts_text(held, len(threats)),
                       WARN if threats else INFO if held else OK),
                 Gauge("SONAR", "Bakgrund", f"{noise:.0f} dB" + (", isbrus" if ice else ""), INFO)]
        if self.own.sys.health["sonar"] < 0.5:
            items.append(Gauge("SONAR", "Aktiv sonar", "ur bruk, skadad", WARN))
        return items

    def held_designations(self) -> list[str]:
        return self.sensor.held_designations()

    def room_items(self, at: str) -> list:
        """Det som hörs genom skrovet utan hörlurar: starka pingar, sjunkbomber, propellrar tätt inpå, eget skott.
        Aldrig bäring, avstånd eller vem; det säger sonar i centralen."""
        out: list = []
        if any(p["last"] is not None and self.now - p["last"] <= PING_FELT_S and p.get("rl", 0.0) >= PING_NEAR_RL
               for p in self._pings.values()):
            out.append(rooms.sense("ping"))
        recent = [e for e in self.heard[-20:] if self.now - e.t <= BANG_FELT_S]
        bangs = [b for b in self.bangs if self.now - b[0] <= BANG_FELT_S]
        if bangs:
            near = any(shook for _, shook in bangs)
            out += [rooms.sense("charge", {"near": near}), rooms.Cue("dan", 1.0 if near else 0.4, bangs[-1][0])]
        if at != "torpedrum" and any(e.kind == "own_launch" for e in recent):     # där syns det på tuberna
            out.append(rooms.sense("launch"))
        if any(tr.held and tr.observations and self.now - tr.observations[-1].t <= SCREWS_FELT_S and
               tr.observations[-1].se >= COLLIDE_SE for tr in self.game.knowledge.tracks.values()):
            out.append(rooms.sense("screws"))
        return out

    def heard_as(self, vessel_id: str) -> str | None:
        return self.sensor.designation_of(vessel_id)

    def status_fields(self) -> dict:
        """Kontakterna sonar håller (hot först, ur kunskapens klassning) och bruset i lurarna."""
        held, kinds = held_by_kind(self.held_designations(), self.game.knowledge.track)
        bearings = []
        for d in held:
            tr = self.game.knowledge.track(d)
            bearings.append(tr.last_bearing if tr is not None else None)
        return {"contacts_held": held, "contact_kinds": kinds, "contact_bearings": tuple(bearings),
                "sea_noise": self.sensor.background, "under_ice": self.sensor.under_ice}

    def background(self) -> tuple[float, bool]:
        """Bakgrundsbruset i lurarna: (dB, kommer från isen)."""
        return self.sensor.background, self.sensor.under_ice


    # --- order -------------------------------------------------------------------
    def on_order(self, order: Order) -> None:
        under, self._under = self._under, None
        if isinstance(order, ActivePing):
            self._active_ping()
        elif isinstance(order, BelowLayer):
            what, data = self._layer_order()
            self.say(f"sonar.layer.{what}", data, kind="ack")
        elif (isinstance(order, SetDepth) and under is not None
              and self.own.state.ordered_depth == under["depth"]):     # navigatören tog emot ordern (inte under nödblåsningen)
            self.say("sonar.layer.go", under, kind="ack")

    def _active_ping(self) -> None:
        world, own = self.world, self.own
        if own.sys.health["sonar"] < 0.3:
            self.say("sonar.active.refused", {"reason": "sonaren är skadad"})
            return
        o = own.state
        world.emit(Transient("ping", o.x, o.y, o.depth, acoustics.PING_LEVEL_OWN, own.id, self.now))
        self.game.bus.publish(OwnSoundMade(self.now, "ping"))
        world.mission["own_pings"] = world.mission.get("own_pings", 0) + 1
        noise = acoustics.power_sum(world.background_at_own(boat=self.own), own.self_noise())
        own_xy = self.game.own_position_estimate()
        rng = self.sensor.rng
        echoes = []
        for v in world.contacts:
            if v.side == "own" or v.sunk or not v.is_ship:
                continue
            tl = world.tl_to_own(v.state.x, v.state.y, v.depth, boat=self.own)
            se = acoustics.active_excess(acoustics.PING_LEVEL_OWN, tl, v.target_strength,
                                         noise, self.sensor.threshold(world)) + rng.gauss(0, 2)
            if se <= 0:
                continue
            r = world.true_range(v, boat=self.own)
            desig = self.sensor.designate(v.id)
            r_meas = max(0.05, r + rng.gauss(0, 0.02 * r + 0.02))
            obs = BearingObs(self.now, norm360(world.true_bearing(v, boat=self.own) + rng.gauss(0, 1.0)), 1.0,
                             own_xy[0], own_xy[1], o.course, se=se, designation=desig,
                             range_nm=r_meas, range_sigma=0.02 * r + 0.02, source="aktiv")
            if self.game.knowledge.tracks.get(desig) is None:       # den mätta bäringen: plottet får aldrig den sanna
                self.game.bus.publish(ContactDetected(self.now, desig, obs.bearing, "eko, okänd typ", Quality.DALIG))
            self.game.bus.publish(BearingObserved(self.now, obs))
            echoes.append({"designation": desig, "bearing": obs.bearing, "range": r_meas})
        if not echoes:
            self.say("sonar.active.none")
        calls = SweepCalls(self, "active")       # många ekon: en rad och en tabell
        for e in echoes:
            calls.add("sonar.active.echo", e, kind="contact", quality=Quality.SAKER)
        calls.flush(force=True)

    # --- löpande -----------------------------------------------------------------
    def _ambient_watch(self) -> None:
        """Havsbruset i hydrofonerna (vädret): sonaren säger till när det ändrats märkbart.
        Inte under isen (där är det isens brus, som ändras med platsen)."""
        if self.world.env.ice is not None:
            return
        n = self.world.background_at_own(boat=self.own)
        rain = self.world.env.raining()
        if rain != self._rain:                      # regnet börjar eller slutar: sonar hör smattret
            self._rain = rain
            if self._ambient is not None:
                self.say("sonar.rain", {"on": rain, "db": n - self._ambient})
            self._ambient = n
            return
        if self._ambient is None:
            self._ambient = n
        elif abs(n - self._ambient) >= AMBIENT_REPORT_DB:
            self.say("sonar.ambient", {"db": n - self._ambient})
            self._ambient = n

    def _mark_recorded(self, designation: str) -> None:
        """Inspelningen klar (recording.py): sanningens bokföring för uppdragsmålet, vilket
        fartyg bandet har. Rapporterna nämner bara beteckningen."""
        for v in self.world.contacts:
            if self.sensor.designation_of(v.id) == designation:
                self.world.mission.setdefault("recorded", []).append(v.id)
                if self.world.epoch is not None:        # stabens uppdrag (9.4): vems band, och när
                    self.world.mission.setdefault("recordings", []).append({"id": v.id, "boat": self.own.id, "t": self.now})
                return

    def has_contact(self) -> bool:
        """Hör vi ett fartyg just nu (också ett handelsfartyg, inte isen eller drivstationen)? Världens takt (`sim/uppdrag.py`)."""
        return any(t.held and (not t.benign or "handelsfartyg" in t.classification)
                   for t in self.game.knowledge.tracks.values())

    def update(self) -> None:
        bus = self.game.bus
        if self._entry_check() is False and self._entry_until is not None:
            self._entry_until = None
            self._entry_summary()
        if self.now % AMBIENT_EVERY_S == 0:
            self._ambient_watch()
        self._layer_watch()
        self._recording_watch()
        self._baffles_watch()
        if self.world.epoch is not None:
            self._near_pinger_watch()
        self._animals_watch()
        if self.world.epoch is not None and self.now % CONTACT_NOTE_S == 0 and self.has_contact():
            self.world.mission.setdefault("contact_t", {})[self.own.id] = self.now
        own_xy = self.game.own_position_estimate()
        for ev in self.sensor.update(self.world, own_xy):
            match ev:
                case Detection():
                    known = self.game.knowledge.tracks.get(ev.designation)
                    bus.publish(ContactDetected(self.now, ev.designation, ev.bearing,
                                                ev.classification, ev.quality))
                    self._last_called[ev.designation] = (ev.bearing, self.now)
                    if any(d == ev.designation for d, _ in self._lost_batch):
                        # tappad och hörd igen innan det sagts: ingenting att säga
                        self._lost_batch = [x for x in self._lost_batch if x[0] != ev.designation]
                        continue
                    if known is not None:
                        if not self._regained_batch:
                            self._regained_t = self.now
                        self._regained_batch.append((ev.designation, ev.bearing))
                        self._regained_last = self.now
                        continue
                    self.say("sonar.new_contact",
                             {"designation": ev.designation, "bearing": ev.bearing,
                              "classification": ev.classification},
                             kind="contact", quality=ev.quality, alarm=True)
                    if not self._suggest_layer(ev.designation):
                        self.later("_suggest_layer")
                case ClassificationUpdate():
                    tr = self.game.knowledge.tracks.get(ev.designation)
                    if "fiskebåt" in ev.classification and ev.quality >= Quality.GOD and \
                            self._dedupe(f"trawl{ev.designation}", 10**9):
                        # vinscharna och vajrarna hörs: han trålar (en gång per båt)
                        self.say("sonar.trawling", {"designation": ev.designation}, kind="contact",
                                 extra_delay=CLASS_BATCH_S + 2)
                    if tr is not None and not tr.improves(ev.classification, ev.quality):
                        # utkiken har redan sett typen, eller radarn att det är ett fartyg: ingen rad, men ett stort
                        # fartyg i lurarna gör transporten i månljuset säkrare
                        new = tr.classified_with(ev.classification, ev.quality)
                        if new != (tr.classification, tr.class_quality):
                            bus.publish(ClassificationChanged(self.now, ev.designation, *new))
                        continue
                    bus.publish(ClassificationChanged(self.now, ev.designation,
                                                      ev.classification, ev.quality))
                    # samlas några sekunder: konvojen klassades på sex rader samma minut (kaos krig frö 91)
                    self._class_batch = [x for x in self._class_batch if x[0] != ev.designation]
                    if not self._class_batch:
                        self._class_t = self.now
                    self._class_batch.append((ev.designation, ev.classification, ev.quality))
                    self._class_last = self.now
                case Lost():
                    bus.publish(ContactLost(self.now, ev.designation))
                    tr = self.game.knowledge.tracks.get(ev.designation)
                    if tr is not None and tr.sunk:
                        continue        # den sjönk: brytningsljudet är redan rapporterat
                    if any(d == ev.designation for d, _ in self._regained_batch):
                        # hörd igen och tappad innan det sagts: ingenting att säga
                        self._regained_batch = [x for x in self._regained_batch if x[0] != ev.designation]
                        continue
                    if not self._lost_batch:
                        self._lost_t = self.now
                    self._lost_batch.append((ev.designation, tr.last_bearing if tr else None))
                    self._lost_last = self.now
                    if self.own.state.speed > 6 and not self.game.knowledge.hunted(self.now) \
                            and not self.own.bridge_open:   # i ytläge ser bryggan
                        if not self._suggest_slow():
                            self.later("_suggest_slow")
                case AnimalHeard():
                    self._on_animal(ev)
                case BearingObs():
                    bus.publish(BearingObserved(self.now, ev))
                    if ev.source == "sonar":
                        self._maybe_call_bearing(ev.designation)
                        self._collision_watch(ev)
                case TransientHeard():
                    self._on_sound(ev)
                case IncomingTorpedo():
                    self._on_incoming(ev)
                case OwnTorpedo():
                    # Torpedrummet rapporterar egna torpeder med tubnummer.
                    q = Quality.GOD if ev.se >= 6 else Quality.OSAKER
                    bus.publish(OwnTorpedoHeard(self.now, ev.no, ev.kind, ev.bearing, q, ev.se))
        if self._class_batch and (self.now - self._class_last >= CLASS_BATCH_S
                                  or self.now - self._class_t >= CLASS_BATCH_MAX_S):
            self._say_classified()
        if self._lost_batch and (self.now - self._lost_last >= LOST_BATCH_S
                                 or self.now - self._lost_t >= LOST_BATCH_MAX_S):
            self._say_lost()
        if self._regained_batch and (self.now - self._regained_last >= LOST_BATCH_S
                                     or self.now - self._regained_t >= LOST_BATCH_MAX_S):
            self._say_regained()

    def _collision_watch(self, ev: BearingObs) -> None:
        """Stående bäring och stigande styrka medan vi ligger grunt: han kommer rakt på oss."""
        hist = self._collide_hist.setdefault(ev.designation, [])
        hist.append((self.now, ev.se, ev.bearing))
        while hist and self.now - hist[0][0] > COLLIDE_WINDOW_S:
            hist.pop(0)
        st = self.own.state
        if st.depth > COLLIDE_DEPTH_M or hist[-1][0] - hist[0][0] < COLLIDE_WINDOW_S / 2:
            return
        tr = self.game.knowledge.tracks.get(ev.designation)
        if tr is not None and submerged_submarine(tr.classification):
            return
        lo = min(se for _, se, _ in hist)
        drift = max(abs(angle_diff(b, hist[-1][2])) for _, _, b in hist)
        if ev.se < COLLIDE_SE or ev.se - lo < COLLIDE_RISE_DB or drift > COLLIDE_BEARING_DEG:
            return
        depth = self.dive_depth(COLLIDE_DIVE_M)
        data = {"designation": ev.designation, "bearing": ev.bearing}
        if depth is not None and st.ordered_depth < depth:
            self.suggest(f"collide:{ev.designation}", "sonar.collision_course", {**data, "depth": depth},
                         order=f"djup {depth}", cooldown=COLLIDE_EVERY_S, alarm=True, level=Level.SAVE)
        elif self._dedupe(f"collide:{ev.designation}", COLLIDE_EVERY_S):
            self.say("sonar.collision_course", data, kind="contact", alarm=True)

    def _convoy_split(self, batch: list) -> tuple[list, list]:
        """Delar en samlad rad i konvojens fartyg (konvojen känd i plottet) och de andra."""
        c = self.game.knowledge.convoy
        if c is None:
            return [], batch
        return [x for x in batch if c.contains(x[0])], [x for x in batch if not c.contains(x[0])]

    def _convoy_count(self) -> tuple[int, int]:
        """Konvojens fartyg som hörs nu, och alla som inte sjunkit."""
        c, tracks = self.game.knowledge.convoy, self.game.knowledge.tracks
        alive = [tracks[d] for d in (*c.members, *c.escorts) if d in tracks and tracks[d].sunk_t is None]
        return sum(1 for tr in alive if tr.held), len(alive)

    def _say_convoy(self, part: list, lost: bool) -> None:
        """Konvojen som en enhet (2026-11-24: konvojen vid hörgränsen gav en rad per fartyg): tappad helt
        eller hörd igen sägs alltid, annars hur många vi hör, högst var CONVOY_SAY_S."""
        held, total = self._convoy_count()
        bearings = [b for _, b in part if b is not None]
        bearing = circular_mean(bearings) if bearings else None
        if lost and held == 0:
            self.say("sonar.convoy.lost", {"bearing": bearing}, kind="contact")
        elif not lost and held == len(part):
            self.say("sonar.convoy.regained", {"bearing": bearing, "held": held, "total": total},
                     kind="contact")
        elif self.now - self._convoy_said_t >= CONVOY_SAY_S:
            self.say("sonar.convoy.count", {"held": held, "total": total, "lost": lost}, kind="contact")
        else:
            return
        self._convoy_said_t = self.now

    def _say_classified(self) -> None:
        """Klassningarna: en rad för en, en samlad rad för flera (konvojen), grupperade efter klassning."""
        batch, self._class_batch = self._class_batch, []
        # mellanstegen är rutin för talet, utom när de säger ett fartyg som kan jaga oss; det slutliga steget hörs
        # alltid (handprovet 2026-12-20: tre steg per kontakt på nivån viktigt)
        routine = {} if any(q >= Quality.SAKER or hunter_class(c) for _, c, q in batch) else {"routine": True}
        if len(batch) == 1:
            d, c, q = batch[0]
            self.say("sonar.classified", {"designation": d, "classification": c, **routine}, kind="contact",
                     quality=q)
            return
        groups: dict[str, list[str]] = {}
        for d, c, _ in batch:
            groups.setdefault(c, []).append(d)
        self.say("sonar.classified.many", {"groups": [{"designations": ds, "classification": c}
                                                      for c, ds in groups.items()], **routine},
                 kind="contact", quality=min(q for *_, q in batch))

    def _say_lost(self) -> None:
        """De tappade kontakterna: en rad för en, en samlad rad för flera (t.ex. under skiktet)."""
        batch, self._lost_batch = self._lost_batch, []
        convoy, batch = self._convoy_split(batch)
        if convoy:
            self._say_convoy(convoy, lost=True)
        if not batch:
            return
        if len(batch) == 1:
            d, b = batch[0]
            self.say("sonar.lost", {"designation": d, "last_bearing": b}, kind="contact")
        else:
            self.say("sonar.lost.many", {"contacts": [{"designation": d, "last_bearing": b}
                                                      for d, b in batch]}, kind="contact")

    def regain_unsaid(self, designation: str) -> bool:
        """Hörs kontakten igen utan att det är sagt ännu? Raderna samlas (`LOST_BATCH_S`), och den som väntar på beskedet väntar så länge
        (`freighter._heard_since`)."""
        return any(d == designation for d, _ in self._regained_batch)

    def _say_regained(self) -> None:
        """Kontakterna som hörs igen: en rad för en, en samlad rad för flera (vi kom under skiktet
        eller ur döda sektorn: krig-kort gav sex rader samma minut)."""
        batch, self._regained_batch = self._regained_batch, []
        convoy, batch = self._convoy_split(batch)
        if convoy:
            self._say_convoy(convoy, lost=False)
        if not batch:
            return
        if len(batch) == 1:
            d, b = batch[0]
            self.say("sonar.regained", {"designation": d, "bearing": b}, kind="contact")
        else:
            self.say("sonar.regained.many", {"contacts": [{"designation": d, "bearing": b} for d, b in batch]},
                     kind="contact")

    def idle_proposals(self) -> list[Proposal]:
        st, layer = self.own.state, self.layer_depth()
        held = self.game.knowledge.threat_held()
        out = []
        d = self._below_layer(layer) if layer is not None else None
        if held and d is not None and st.ordered_depth < layer \
                and not self._up_for_radio() and not self.own.surfaced and not self.own.bridge_open and not self._layer_unwanted() \
                and not self._layer_known():
            out.append(Proposal(2, "idle_layer", "sonar.suggest.layer",
                                f"djup {d:.0f}", {"layer": layer, "depth": d}, level=self._layer_level()))
        # inte under jakt: då vill maskin springa (Kuba frö 31: fart 4, och 25 s senare fart 16)
        if not held and st.ordered_speed > 6 and not self.own.bridge_open and \
                not self.game.knowledge.hunted(self.now) and not self.game.recalled():
            out.append(Proposal(4, "idle_slow", "sonar.suggest.slow", "fart 4",
                                {"speed": st.ordered_speed}, level=Level.LEARN))
        return out

    def _depth_limit(self) -> float | None:
        """Navigatörens gräns mot botten (sjökortet och ekolodet) och skrovets (provdjupet − 20 m, sänkt av
        skadorna: jagad frö 84 föreslog djup 170 när provdjupet var 160)."""
        from .navigation import NavigationStation
        try:
            lim = self.game.station(NavigationStation).depth_limit()
        except KeyError:
            lim = None
        return self.hull_depth() if lim is None else min(lim, self.hull_depth())

    @staticmethod
    def _hiding_depth(layer: float) -> float:
        """60 meter under skiktet, i hela tiotal: samma djup i alla råd."""
        return 10.0 * math.ceil((layer + 60) / 10)

    def _below_layer(self, layer: float) -> float | None:
        """Djup under skiktet som botten tillåter, eller None om det inte finns plats."""
        if self.own.sys.settle or self.own.sys.on_bottom:
            return None                     # vi ligger på (eller går ned mot) botten
        d = self._hiding_depth(layer)
        lim = self._depth_limit()
        if lim is not None:
            d = min(d, lim)
        return d if d >= layer + LAYER_CLEAR_M else None

    # --- "under skiktet": kaptenen säger vart, sonar väljer djupet --------------------
    def _layer_order(self) -> tuple[str, dict]:
        """Vad "under skiktet" blir nu, ur det besättningen vet (språngskiktet, kortet och ekolodet, skrovet):
        ("go", djupet), ("already", …) eller ("refused", varför)."""
        layer = self.layer_depth()
        if layer is None:
            return "refused", {"why": "none"}
        if self.own.sys.settle or self.own.sys.on_bottom:
            return "refused", {"why": "bottom", "layer": layer, "down": not self.own.sys.on_bottom}
        st = self.own.state
        if st.ordered_depth >= layer + LAYER_CLEAR_M:
            return "already", {"layer": layer, "depth": st.ordered_depth, "down": st.depth < layer}
        d = self._below_layer(layer)
        if d is None:
            hull = self.hull_depth() < layer + LAYER_CLEAR_M
            return "refused", {"why": "hull" if hull else "shallow", "layer": layer}
        return "go", {"layer": layer, "depth": int(d)}

    def resolve(self, order: Order) -> Order:
        """`under skiktet` blir en vanlig djuporder: navigatören svarar, frågar och säger ifrån som för `djup 120`."""
        self._under = None
        if isinstance(order, BelowLayer):
            what, data = self._layer_order()
            if what == "go":
                self._under = data
                return SetDepth(data["depth"])
        return order

    def _up_for_radio(self) -> bool:
        """Ligger vi uppe för ett sambandstillfälle som inte är avklarat? Då föreslår sonar
        inte skiktet, så länge fienden inte har oss."""
        from .radio import RadioStation
        try:
            radio = self.game.station(RadioStation)
        except KeyError:
            return False
        return radio.needs_mast() and not self.game.knowledge.hunted(self.now)

    def _suggest_slow(self) -> bool:
        """Vi hör dåligt i farten. Falskt: rådet får vänta (`Station.later`)."""
        if self.now - self._back_t < SLOW_AFTER_BACK_S:
            return True             # sonar bad själv om den gamla farten efter lyssnandet
        if self.game.recalled():
            return True             # hemkallade: navigatören håller farten ut, och ångrade "fart 4" några sekunder efter kaptenens ja
        v = self.own.state.speed
        return v <= 6 or self.own.bridge_open or self.suggest(
            "slow", "sonar.suggest.slow", {"speed": v}, order="fart 4", cooldown=600, level=Level.LEARN) or \
            self.waits is None

    def mast_risks(self) -> list[MastRisk]:
        return super().mast_risks() + ([MastRisk("ping", self._near_ping_t)] if self._near_ping_t >= 0 else [])

    def mast_errand(self) -> str:
        """Rådet som tog oss upp och vars ärende pågår (fixen, titten, sambandet), annars tomt: en ny kontakt som inte har oss
        är inget skäl att vända på halva vägen. När fixen är tagen får vi gå ned igen."""
        from .navigation import NavigationStation
        up = next((f for f in self.game.followed if f.axis == "depth" and f.new <= MASTS_M and self.now - f.t < HOLD_S
                   and f.level >= Level.MISSION), None)
        return "" if up is None or self.game.station(NavigationStation).fix_taken() else up.mark

    def _awaits_staff(self) -> bool:
        """Väntar radion på stabens svar, med antennen uppe?"""
        from .radio import RadioStation
        try:
            return self.game.station(RadioStation).awaits_reply()
        except KeyError:
            return False

    def listening_depth(self) -> int | None:
        """Djupet strax över språngskiktet, där fartygen hörs längst, om vi ligger under det (None: vi hör dem lika bra här)."""
        layer = self.layer_depth()
        return round(layer - LISTEN_ABOVE_M) if layer is not None and self.own.state.ordered_depth >= layer else None

    def _layer_unwanted(self) -> bool:
        """Vill uppdraget ha oss över skiktet? Inspelningen: under det hörs målet sämre. Svansen: vakthavande smyger på 50 meter,
        där skuggaren på djupet hör oss sämst (9.6). Det första uppdraget (FU1): fartyget hörs längst ovanför det."""
        k = self.game.knowledge
        return "inspelning" in k.order_tasks or bool(k.order_tasks & {TAIL, "första"}) and not k.hunted(self.now)

    def _layer_level(self) -> Level:
        """Skiktet är ett sätt att komma undan den som jagar oss, pingar nära eller är ett hot; för en avlägsen sökare
        eller en kontakt utan hot avbryter vi inte fixen."""
        k, new = self.game.knowledge, self._layer_for
        if k.hunted(self.now) or new == "ping":
            return Level.ESCAPE
        if self.mast_errand() or self._awaits_staff():
            return Level.LEARN
        return self.precaution() if self._layer_threat() else Level.LEARN

    def _layer_threat(self) -> bool:
        """Är det nya som rådet gäller ett hot: kontakten själv, eller (när den är borta ur plottet) något annat vi håller?"""
        k, new = self.game.knowledge, self._layer_for
        tr = k.tracks.get(new)
        return tr.threat if tr is not None else new != "far" and k.threat_held()

    def _layer_waits(self) -> bool:
        """Väntar rådet på uppdragets steg vid masterna (titten, bilderna, fyrarna)? Det som inte är ett hot, ett handelsfartyg eller en
        avlägsen sökare, tar oss inte ned från svepet. Steget släppte masterna när periskopet såg en patrullbåt inom fem sjömil
        (`StepMixin.step_now`), och då kom rådet som väntat: "S-1 är ny", om fraktfartyget under sovjetisk flagg, och djup 110 mitt i
        fotograferingen. Örlogsfartyget är vakthavandes sak (`_ship_at_the_anchorage`); jakten, pingarna och ett hot går före som förut."""
        k = self.game.knowledge
        if k.hunted(self.now) or k.torpedo_alarm(self.now) or self._layer_for == "ping" or self._layer_threat():
            return False
        step = self.game.mission_step()
        return step is not None and step.up and self.own.state.ordered_depth <= MASTS_M

    def _near_pinger_watch(self) -> None:
        """Pingar någon inom tre sjömil medan vi ligger över skiktet? Rådet om skiktet kom bara för en ny pingare: båten som gått upp igen
        (för rapporten, kabeln eller sjöns skull) låg kvar på 25–40 meter mitt bland dem, och ingen föreslog något förrän de hade oss.
        Ärendet uppe får gå klart, och har de oss gäller jaktens råd."""
        k, layer = self.game.knowledge, self.layer_depth()
        if layer is None:
            return
        if self.own.state.depth > layer:
            self._under_layer_t = self.now
        if self.now % 10 or self.own.state.ordered_depth >= layer or not self.ping_within(NEAR_LAYER_NM, NEAR_LAYER_S) or \
                k.hunted(self.now) or k.torpedo_alarm(self.now) or self.mast_errand() or self._awaits_staff():
            return
        step, asked = self.game.step(), self._suggested.get("layer")
        if step is not None and step.up:
            return
        again = asked is not None and self._under_layer_t > asked
        self._suggest_layer("ping", NEAR_LAYER_EVERY_S if again else LAYER_EVERY_S)

    def _suggest_layer(self, cause: str | None = None, cooldown: int = LAYER_EVERY_S) -> bool:
        """Falskt: rådet får vänta (`Station.later`), annars givet eller inget att föreslå. cause: det nya som är skälet,
        kontakten, "ping" (en nära pingare: då är skiktet ett sätt att komma undan) eller "far"; None: samma som nyss."""
        if cause is not None:
            self._layer_for = cause
        layer, st = self.layer_depth(), self.own.state
        if self._layer_unwanted():
            return True             # vi ska lyssna, inte gömma oss
        if self.own.surfaced or self.own.bridge_open:
            return True             # i ytläge med folk på bryggan: att dyka är vakthavandes och bryggans sak
        if layer is not None and st.ordered_depth < layer \
                and not (self._up_for_radio() and not self._cable_waits()):
            d = self._below_layer(layer)
            if d is None:
                return True
            if self._layer_known():
                return True
            if self._layer_waits():
                return False
            after = "nav.suggest.fix"
            if self._layer_for == "ping" and self.world.epoch is not None:
                after = (after, "trim.heave")       # djup 25 för sjöns skull står inte fast mot dem som pingar nära: djupare suger det ännu mindre
            if self.suggest("layer", "sonar.suggest.layer", {"layer": layer, "depth": d, "new": self._layer_for},
                            order=f"djup {d:.0f}", cooldown=cooldown, level=self._layer_level(),
                            follows="" if self.mast_errand() else after):
                self._layer_told = st.ordered_depth
                return True
            return self.waits is None
        return True

    def _cable_waits(self) -> bool:
        """I världen: pingar någon inom tre sjömil får flytkabeln på 30–40 meter vänta till nästa sambandstid. Med masterna uppe går ärendet klart."""
        return self.world.epoch is not None and self._layer_for == "ping" and self.own.state.ordered_depth > MASTS_M and \
            self.ping_within(NEAR_LAYER_NM, NEAR_LAYER_S)

    def _dedupe(self, key: str, window: int) -> bool:
        if self.now - self._last_sound.get(key, -10**9) < window:
            return False
        self._last_sound[key] = self.now
        return True

    def classify_charge(self, ev: TransientHeard) -> tuple[bool, Quality]:
        """Skarp eller signalladdning ur den mottagna nivån och vad plottet vet om avståndet
        till den som fällde den. (skarp, kvalitet)."""
        signal_max = CHARGE_SIGNAL_DB - 20 * math.log10(CHARGE_MIN_M) + CHARGE_MARGIN_DB
        if ev.rl >= signal_max:
            return True, Quality.SAKER
        tr = self.game.knowledge.track(ev.designation) if ev.designation else None
        sol = tr.solution if tr is not None else None
        if sol is not None and sol.quality >= Quality.OSAKER:
            r_m = max(sol.range_nm * 1852.0, CHARGE_MIN_M)
            s_m = sol.range_sigma * 1852.0
            tl = 20 * math.log10(r_m)
            real = abs(ev.rl - (CHARGE_REAL_DB - tl)) < abs(ev.rl - (CHARGE_SIGNAL_DB - tl))
            spread = 20 * math.log10((r_m + s_m) / max(r_m - s_m, CHARGE_MIN_M))
            a, b, c = CHARGE_TL_SIGMA_Q
            q = Quality.SAKER if spread < a else Quality.GOD if spread < b else \
                Quality.OSAKER if spread < c else Quality.DALIG
            return real, q
        return False, Quality.OSAKER

    def _on_sound(self, ev: TransientHeard) -> None:
        bus = self.game.bus
        d = {"bearing": ev.bearing, "designation": ev.designation}
        detail = ""
        if ev.kind == "ping":
            # okända pingare hålls isär på bäringen: två jagare i skärm är inte en snabb pingare
            # bäringen brusar ett par grader per ping och pingaren rör sig: närmaste inom grinden
            # en ping utan beteckning kan också vara en känd pingare som sonar just tappat som
            # kontakt: den behåller sin nyckel (annars "Någon söker" igen mitt i jakten). Hörs maskinerna på den
            # kända kontakten är pingen utan beteckning någon annans
            self._forget_names()
            unknown, best = None, None
            for k, q in self._pings.items():
                if not k.startswith("okänd") and (
                        ev.designation or q["last"] is None or self.now - q["last"] > PING_KNOWN_S or self.sensor.holds(k)):
                    continue
                since = self.now - q["last"] if q["last"] is not None else 0
                # där pingaren borde vara nu efter sin egen bäringsdrift (ett nära fartyg som passerar
                # drar 0,8°/s: sundet frö 51 gav fem "Någon söker" och fem stridslarm på två minuter)
                expected = norm360(q.get("bearing", ev.bearing)
                                   + q.get("rate", 0.0) * min(since, PING_RATE_HORIZON_S))
                off = abs(angle_diff(expected, ev.bearing))
                if since < PING_MIN_GAP_S and (off > PING_SAME_DEG or
                                               abs(ev.rl - q.get("rl", ev.rl)) > PING_DOUBLE_DB):
                    continue                    # så tätt och så olika: en annan pingare
                if ev.rl >= PING_NEAR_RL:
                    # en nära pingare kan svänga fort i bäring (245 → 326 på 90 s förbi oss)
                    gate = min(PING_SAME_MAX_NEAR_DEG, PING_SAME_DEG + PING_DRIFT_NEAR_DEG_PER_S * since)
                else:
                    gate = min(PING_SAME_MAX_DEG, PING_SAME_DEG + PING_DRIFT_DEG_PER_S * since)
                # två jagare nära samma bäring: operatören skiljer dem på styrkan (jagad-kort frö 51
                # slog ihop dem, och den som passerade över oss blev "Någon söker" igen)
                cost = off + PING_LEVEL_DEG_PER_DB * abs(ev.rl - q.get("rl", ev.rl))
                if off <= gate and (best is None or cost < best):
                    unknown, best = k, cost
            if unknown is None and not ev.designation:
                self._unknown_pingers += 1
            key = ev.designation or unknown or f"okänd{self._unknown_pingers}"
            if not key.startswith("okänd"):
                d["designation"] = key           # den kända pingaren, också när kontakten tappats
                tr = self.game.knowledge.tracks.get(key)
                if tr is not None and not tr.held:
                    d["lost"] = True             # vi hör bara pingarna, inte maskinerna
            if key not in self._pings and unknown and ev.designation and unknown.startswith("okänd"):
                self._pings[key] = self._pings.pop(unknown)      # samma pingare, nu identifierad
            p = self._pings.setdefault(key, {"last": None, "fast": False, "close_t": -10**9,
                                             "slow_n": 0, "hunting": False})
            if ev.designation:
                p["known"] = self.now
            if ev.designation or self.sensor.holds(p.get("was", "")):
                p.pop("was", None)              # den har ett namn igen, eller så hörs den det var, och pingen är inte dess
            p["rl"] = ev.rl if "rl" not in p else p["rl"] + PING_LEVEL_SMOOTH * (ev.rl - p["rl"])
            # utjämnad bäring: en enstaka brusig ping drar inte iväg grinden
            if "bearing" not in p or p["last"] is None or self.now - p["last"] > PING_RATE_HORIZON_S:
                p["bearing"] = ev.bearing
                p.pop("rate", None)
            else:
                dt = max(1, self.now - p["last"]) if p["last"] is not None else 1
                expected = norm360(p["bearing"] + p.get("rate", 0.0) * dt)
                new = norm360(expected + PING_SMOOTH * angle_diff(ev.bearing, expected))
                if dt >= PING_MIN_GAP_S:        # bäringsbruset över en sekund är ingen drift
                    rate = angle_diff(new, p["bearing"]) / dt      # driften ur den utjämnade bäringen
                    rate = rate if "rate" not in p else (1 - PING_RATE_GAIN) * p["rate"] + PING_RATE_GAIN * rate
                    p["rate"] = max(-PING_RATE_MAX, min(PING_RATE_MAX, rate))
                p["bearing"] = new
            near, sure = self._ping_near(ev.rl)
            self.heard_ping_t = self.now
            if near:
                self._near_ping_t = self.now
                self._note_ping(ev.rl)
            world = self._in_world()
            # lyssnar ännu: också i sekunden då lyssnandet slutar, innan `update` sagt sammanfattningen (världens tick
            # går före stationerna), annars kom pingen både ensam och i sammanfattningen
            listening = world and (self._entry_check() or self._entry_until is not None)
            fresh = p["last"] is None or self.now - p["last"] > 900
            if fresh:
                # en ny pingare (eller samma efter ett långt uppehåll): den förra jakten är över
                p["fast"] = p["hunting"] = False
                p["slow_n"] = 0
                p.pop("was", None)
                if near:
                    self.say("sonar.ping.first", d, kind="contact", alarm=True)
                    if world:
                        p["near_said"] = self.now
                elif not world:     # svaga pingar: någon söker långt bort, inget larm (i världen: `_far_ping`)
                    self.say("sonar.ping.first", {**d, "far": True, "sure": sure}, kind="contact",
                             quality=Quality.GOD if sure else Quality.OSAKER)
                if near or not world:
                    if not self._suggest_layer("ping" if near else "far"):
                        self.later("_suggest_layer")
            else:
                interval = self.now - p["last"]
                # en missad ping ger ett långt mellanrum: minskad takt först efter två i rad
                p["slow_n"] = p["slow_n"] + 1 if interval >= SLOW_PING_S else 0
                # i världen blandas flera avlägsna pingare i samma bäring: deras takt räknas inte (ovan)
                short = self._pace_up(p, ev.rl) and (near or not world)
                if short and not p["fast"]:
                    p["fast"] = True
                    detail = "fast"
                    # den jagar något, men långt bort: inte oss (en gång per jakt, högst var 15:e min)
                    if not near and self.now - p.get("far_t", -10**9) > PING_FAR_REPORT_S:
                        p["far_t"] = self.now
                        self.say("sonar.ping.fast_far", {**d, "sure": sure}, kind="contact",
                                 quality=Quality.GOD if sure else Quality.OSAKER)
                elif p["slow_n"] >= 2 and p["fast"]:
                    if p["hunting"]:    # en avlägsen jakt som ebbar ut är inget att ropa om
                        self.say("sonar.ping.slow", d, kind="contact")
                    p["fast"] = p["hunting"] = False
                if p["fast"] and near and not p["hunting"]:
                    # snabb takt och starka pingar: de har troligen kontakt med oss
                    p["hunting"], p["hunt_t"] = True, self.now
                    self.say("sonar.ping.fast", d, kind="contact", alarm=True)
                    self._call_evade("ping")
            hunted = p["hunting"]
            if p["hunting"]:
                # svaga pingar i jakten (HUNT_FAR_PINGS, HUNT_FAR_SURE_S ovan)
                if near:
                    p["far_n"], p["near_t"] = 0, self.now
                    if sure:
                        p["sure_t"] = self.now
                else:
                    p["far_n"] = p.get("far_n", 0) + 1
                sure_hunt = p.get("sure_t", -1) >= p.get("hunt_t", 0)
                if p["far_n"] >= HUNT_FAR_PINGS and (
                        not sure_hunt or self.now - p.get("near_t", self.now) >= HUNT_FAR_SURE_S):
                    p["hunting"] = p["fast"] = False
                elif near or sure_hunt:
                    bus.publish(HuntSigns(self.now, "ping"))
            if ev.se > 75 and self.now - p["close_t"] > p.get("close_gap", CLOSE_FIRST_S):
                # glesare för varje gång under samma jakt (2,5 h med samma rad var 5:e min förut)
                p["close_gap"] = CLOSE_FIRST_S if self.now - p["close_t"] > CLOSE_RESET_S \
                    else min(p.get("close_gap", CLOSE_FIRST_S) * 2, CLOSE_MAX_S)
                p["close_t"] = self.now
                self.say("sonar.ping.close", d, kind="contact")
            if world:
                self._far_ping(ev, d, p, near, sure, listening, hunted)
            p["last"] = self.now
            p["heard"] = [*(h for h in p.get("heard", ()) if self.now - h[0] <= PACE_KEPT_S), (self.now, self._ping_level(ev.rl))]
        elif ev.kind == "splash":
            if self._dedupe("splash", 20):
                self.say("sonar.splash", {**d, "near": ev.se > 45}, kind="contact", alarm=True)
                bus.publish(HuntSigns(self.now, "splash"))
                self._call_evade("charges")
        elif ev.kind == "explosion":
            # genom skrovet, ur den mottagna nivån utan avdrag för vårt eget buller: tryckvågen är lika stark i full fart
            # (profilens `HeardEvent.near` räknar med bullret och har en tröskel per slag)
            shook = ev.rl > SHAKE_RL and not ev.own_weapon and not ev.nuclear
            self.bangs = (*(b for b in self.bangs if self.now - b[0] <= BANG_FELT_S), (self.now, shook))
            if ev.se > 160 and ev.nuclear:     # en vanlig torped i vårt eget skrov är ingen kärnladdning (7.0)
                if self._dedupe("nuclear", 60):
                    self.say("sonar.nuclear", d, kind="contact", alarm=True)
            elif ev.own_weapon:
                pass                    # torpedrummet rapporterar sina egna träffar
            else:
                real, q = self.classify_charge(ev)
                practice = not real
                near = ev.se > NEAR_SE
                bus.publish(ChargeHeard(self.now, real, q, near, "sonar", ev.bearing))
                if real and (near or shook) and self.world.epoch is not None and \
                        self.now - self._last_sound.get("splash", -10**9) > SPLASH_HEARD_S and \
                        abs(self.own.state.depth - self.own.state.ordered_depth) <= CHARGES_AT_DEPTH_M:
                    self._call_evade("charges")     # plasken hördes inte (vår egen fart): laddningarna är ändå inställda på vårt djup
                if self._dedupe("explosion", 10):
                    self.say("sonar.explosion", {**d, "practice": practice, "near": near,
                                                 "quality": q.value}, kind="contact",
                             alarm=not practice, quality=q)
        elif ev.kind == "foghorn":
            if self._dedupe(f"foghorn{ev.designation or round(ev.bearing, -1)}", FOGHORN_REPORT_S):
                self.say("sonar.foghorn", d, kind="contact")
        elif ev.kind == "dip_ping":
            # doppingsonaren: en fast punkt nära oss som flyttar sig mellan doppen (en rad per ny punkt)
            if self._dedupe(f"dip{round(ev.bearing / 30)}", DIP_REPORT_S):
                near, _ = self._ping_near(ev.rl)
                # hela förklaringen och larm vid första doppet, larm igen när den flyttat > DIP_NEW_DEG eller kommit
                # närmare (mycket starka); annars en kort rad (handprovet 2026-12-20: 7–10 larm per helikopter med
                # samma långa mening, var 6:e min i 45–60 min)
                last = self._dip_last
                first = last is None or self.now - last[0] > DIP_FRESH_S
                moved = not first and abs(angle_diff(ev.bearing, last[1])) > DIP_NEW_DEG
                closer = not first and near and not last[2]
                alarm = first or moved or closer
                self.say("sonar.dip", {**d, "near": near, **({} if first else {"again": True}),
                                       **({} if alarm else {"routine": True})}, kind="contact", alarm=alarm)
                self._dip_last = (self.now, ev.bearing, near)
                self._call_evade("ping")
            if ev.rl >= PING_NEAR_RL:
                bus.publish(HuntSigns(self.now, "ping"))
        elif ev.kind == "buoy":
            if self.on_world_patrol:
                self._world_buoy(d, ev.high)
            elif self._dedupe("buoy", 300):
                self.say("sonar.buoy", d, kind="contact", alarm=True)
                self._quiet_for_buoys("quiet")
        elif ev.kind == "buoy_ping":
            if self._dedupe("buoy_ping", 600):
                self.say("sonar.buoy_ping", d, kind="contact", alarm=True)
                self._call_evade("ping")
        elif ev.kind == "ice":
            if self._dedupe("ice", ICE_REPORT_S):
                self.say("sonar.ice", {**d, "near": ev.se > 25}, kind="contact",
                         quality=Quality.GOD if ev.se > 10 else Quality.OSAKER)
        elif ev.kind == "doors":
            if self._dedupe("doors", 60):
                self._on_doors(ev.bearing)
        elif ev.kind == "uwt":
            gap, last = self._uwt_gap
            if self.now - last > UWT_RESET_S:
                gap = UWT_FIRST_S                   # en ny omgång: säg det som första gången
            if self.now - last >= gap or last < 0:
                again = 0 <= last and self.now - last <= UWT_RESET_S
                self._uwt_gap = (min(gap * 2, UWT_MAX_S) if again else UWT_FIRST_S, self.now)
                self.say("sonar.uwt", {**d, "again": again}, kind="contact")
            else:
                self._uwt_gap = (gap, last)
        elif ev.kind == "breakup":
            if self._dedupe(f"breakup{ev.designation}", 60):
                # brytningsljudet följer på detonationen; rapportera det efter den
                self.say("sonar.breakup", d, kind="contact", alarm=True, extra_delay=6)
            if ev.designation:
                # den sjunker: dess pingar finns inte mer (andras pingar i samma bäring är inte dess)
                self._pings.pop(ev.designation, None)
                bus.publish(ContactSunk(self.now, ev.designation))
        practice = ev.kind == "explosion" and not ev.own_weapon and ev.se <= 160 and \
            not self.classify_charge(ev)[0]
        bus.publish(SoundHeard(self.now, ev.kind, ev.bearing, ev.designation, practice, detail,
                               se=ev.se))

    # --- i världen: flygets bojfält (D1, sim/buoys.py) --------------------------------
    def _world_buoy(self, d: dict, high: bool) -> None:
        """Två sorters plask, med var sin spärr. Lätt, från låg höjd: ringen kring ett läge (`air._drop_pattern`), alltid larm,
        också mitt i ett fält och fast oftast bara en av bojarna hörs. Tungt, från hög höjd: sökfältet (`buoys.py`), först
        ett plask, sedan en gång mönstret med bäringarna; resten av det fältet är tyst."""
        now = self.now
        if not high:
            if self._dedupe("buoy_ring", 300):
                self.say("sonar.buoy.ring", d, kind="contact", alarm=True)
                self._quiet_for_buoys("quiet_ring")
            return
        heard = (*(h for h in self._buoys_heard if now - h[0] <= BUOY_FIELD_S), (now, d["bearing"]))
        self._buoys_heard = heard
        if now - self._last_sound.get("buoy_field", -10**9) < BUOY_FIELD_S:
            return
        if len(heard) >= BUOY_FIELD_N:
            self._dedupe("buoy_field", BUOY_FIELD_S)
            self.say("sonar.buoy.field", {"bearings": [b for _, b in heard],
                                          "hunted": self.game.knowledge.hunted(now)}, kind="contact")
        elif self._dedupe("buoy", 300):
            self.say("sonar.buoy", {**d, "high": True}, kind="contact", alarm=True)
            self._quiet_for_buoys("quiet")

    def buoys_near_t(self) -> int:
        """Senast bojar sagts nära oss: ringen kring ett läge, eller pingande bojar (inte sökfältet från hög höjd)."""
        keys = ("buoy_ring", "buoy_ping") if self.on_world_patrol else ("buoy", "buoy_ping")
        return max(self._last_sound.get(key, -10**9) for key in keys)

    def _quiet_for_buoys(self, key: str) -> None:
        if self.own.sys.propulsion == "turbine":
            self.suggest(key, "sonar.suggest.quiet", order="smygmotor", cooldown=900, level=Level.ESCAPE)

    # --- i världen: de avlägsna pingarna (P1) ----------------------------------------
    def _in_world(self) -> bool:
        """Båten har gått in i ett av världens områden (`Sea.wake`): de avlägsna pingarna sägs samlade."""
        return self.own.id in self.world.mission.get("boarded_t", ())

    def _entry_check(self) -> bool:
        """Lyssnar sonar efter inträdet nu? Ett nytt inträde (en ny båt, en båt från ett annat område, eller kaptenen
        tillbaka efter vilan, `Sea.wake`) börjar lyssnandet om."""
        m = self.world.mission
        boarded, woke = m.get("boarded_t", {}).get(self.own.id, -1), m.get("woke_t", {}).get(self.own.id, -1)
        t, span = max(boarded, woke), BOARD_LISTEN_S if boarded >= woke else ENTRY_LISTEN_S
        if t >= 0 and t != self._entry_seen:
            self._entry_seen = t
            if self.now - t < span:
                self._entry_until, self._entry_heard, self._far_told = t + span, [], []
        return self._entry_until is not None and self.now < self._entry_until

    def _entry_summary(self) -> None:
        """Lyssnandet efter inträdet är över: de avlägsna pingarna på en rad, riktningarna och hur långt bort. Inget hört:
        inget sagt."""
        heard, self._entry_heard = self._entry_heard or [], None
        dirs: list[list] = []           # [bäring, nivå, säker]
        group = []                      # riktningen varje ping räknades till
        for b, rl, sure in heard:
            got = next((x for x in dirs if abs(angle_diff(b, x[0])) <= FAR_SAME_DEG), None)
            if got is None:
                dirs.append(got := [b, rl, sure])
            else:
                got[1], got[2] = max(got[1], rl), got[2] and sure
            group.append(got)
        if not dirs:
            return
        dirs.sort(key=lambda x: x[0])
        sure = all(x[2] for x in dirs)
        # varje hörd bäring är sagd, inte bara riktningens första: en eskort i riktningens kant blev annars "ny" av bruset
        self._far_told = [[b, x[1], self.now, x[0]] for (b, _, _), x in zip(heard, group)]
        self.say("sonar.ping.summary", {"bearings": [round(x[0]) for x in dirs], "sure": sure},
                 kind="contact", quality=Quality.GOD if sure else Quality.OSAKER)
        self._suggest_layer("far")

    def _far_ping(self, ev: TransientHeard, d: dict, p: dict, near: bool, sure: bool, listening: bool,
                  hunted: bool = False) -> None:
        """En ping i världen: under lyssnandet antecknas de avlägsna; sedan sägs en avlägsen ping bara i en ny riktning,
        när den blivit starkare (`FAR_STRONGER_DB`) eller när en pingare som hörts avlägsen kommit nära (`p["told"]`; en
        ny nära pingare har redan larmat med `sonar.ping.first`, en som jagar oss med `sonar.ping.fast`). Samma avlägsna
        eskorter upprepas inte. En svag ping från jagaren som jagar oss (`hunted`: jakten gällde när pingen kom, t.ex.
        när vi gått under skiktet) är ingen ny avlägsen sökare: jaktens egna regler gäller som i uppdragen."""
        if near:
            # en gång per FAR_TOLD_S: en pingare på gränsen växlar mellan nära och avlägsen från ping till ping
            if p.get("told") and not p["hunting"] and self.now - p.get("near_said", -10**9) > FAR_TOLD_S:
                p["near_said"] = self.now
                self.say("sonar.ping.stronger", {**d, "near": True}, kind="contact", alarm=True)
            return
        if hunted:
            return
        p["told"] = True
        if listening:
            self._entry_heard.append([ev.bearing, ev.rl, sure])
            return
        told = self._far_told if self._far_told is not None else []
        self._far_told = told = [x for x in told if self.now - x[2] <= FAR_TOLD_S]
        got = min((x for x in told if abs(angle_diff(ev.bearing, x[0])) <= FAR_SAME_DEG),
                  key=lambda x: abs(angle_diff(ev.bearing, x[0])), default=None)
        if got is None:
            told.append([ev.bearing, ev.rl, self.now, ev.bearing])
            self.say("sonar.ping.first", {**d, "far": True, "sure": sure}, kind="contact",
                     quality=Quality.GOD if sure else Quality.OSAKER)
            self._suggest_layer("far")
            return
        # hela riktningen (bäringarna som sades som en, x[3]): bruset gör att nästa ping kan ligga närmast en annan av dem.
        # Bäringarna står kvar: pingar strax utanför skulle annars dra dem med sig
        same = [x for x in told if x[3] == got[3] or abs(angle_diff(ev.bearing, x[0])) <= FAR_SAME_DEG]
        for x in same:
            x[2] = self.now
        if ev.rl >= got[1] + FAR_STRONGER_DB:
            for x in same:
                x[1] = max(x[1], ev.rl)
            self.say("sonar.ping.stronger", {**d, "sure": sure}, kind="contact",
                     quality=Quality.GOD if sure else Quality.OSAKER)
            self._suggest_layer("far")

    def _forget_names(self) -> None:
        """Pingare vars maskiner ingen hört på `PING_KNOWN_S`: bäringen ensam säger inte längre vem det är (kontakten kan ha gått sin väg och
        någon annan pinga där), så sonar släpper beteckningen. Pingaren är densamma i övrigt: takten, styrkan och jakten går vidare, och
        inget sägs på nytt. Hörs maskinerna igen får den beteckningen tillbaka. `was` minns den: sonar säger den inte, men radion ska veta att
        pingaren inte är ny (`hunting_pingers`)."""
        for k, q in list(self._pings.items()):
            # utan "known" (en äldre sparfil): räkna från den senaste pingen
            if not k.startswith("okänd") and q["last"] is not None and self.now - q["last"] <= PING_KNOWN_S and \
                    self.now - q.setdefault("known", q["last"]) > PING_KNOWN_S:
                self._unknown_pingers += 1
                q["was"] = k
                self._pings[f"okänd{self._unknown_pingers}"] = self._pings.pop(k)

    def _ping_near(self, rl: float) -> tuple[bool, bool]:
        """Är pingaren nära nog att jaga oss? Operatören bedömer på styrkan (mottagen nivå), med
        tumregeln att skiktet tar PING_LAYER_DB när vi ligger under det. Ger (nära, säker): säker
        när styrkan är minst ett skikt från gränsen, så att ett felbedömt skikt inte ändrar svaret."""
        level = self._ping_level(rl)
        return level >= PING_NEAR_RL, abs(level - PING_NEAR_RL) >= PING_LAYER_DB

    def _ping_level(self, rl: float) -> float:
        ld = self.layer_depth()
        return rl + (PING_LAYER_DB if ld is not None and self.own.state.depth > ld else 0.0)

    def _note_ping(self, rl: float) -> None:
        level = self._ping_level(rl)            # en svagare ping säger inget nytt så länge en starkare gäller
        self._ping_levels = (*(p for p in self._ping_levels if self.now - p[0] < PING_KEPT_S and p[1] > level), (self.now, level))

    def _pace_up(self, p: dict, rl: float) -> bool:
        """Pingar en och samma sändare tätt? Två eskorter i nästan samma bäring blir en pingare i `_pings`, och mellanrummen mellan den enas
        och den andras pingar såg ut som en jagare i anfall (AN2). Operatören skiljer dem på styrkan (med skiktets avdrag, så att ett dyk
        inte gör en sändare till två): bara mellanrummet till en ping av samma styrka räknas. Är de lika starka avgör takten: kommer pingen
        i den lugna takt som redan hördes är den däremellan troligen någon annans, och operatören väntar på nästa ping (högst `FAST_PING_S`);
        två täta mellanrum i rad räcker. Lika starka i lika lugn takt går inte att skilja från en i anfall. Den som är mycket nära men svag
        (hamnens patrullbåt) ändrar styrkan fort: tre täta pingar i rad som stiger eller faller hela vägen är en som närmar sig eller går förbi.
        Vet besättningen redan att vi är jagade räcker två med ungefär samma styrka: den tredje kommer kanske aldrig."""
        level, heard = self._ping_level(rl), p.get("heard", ())
        tol = PACE_CLOSE_DB if level >= PACE_CLOSE_RL else PACE_DB
        same = [t for t, x in heard if abs(x - level) <= tol and self.now - t >= PING_MIN_GAP_S]
        if same and self.now - same[-1] <= FAST_PING_S:
            if len(same) >= 2 and same[-1] - same[-2] <= FAST_PING_S:
                return True
            if not any(t - before > FAST_PING_S and abs((self.now - t) - (t - before)) <= PACE_JITTER_S for before, t in zip(same, same[1:-1])):
                return True
        if heard and level < PACE_CLOSE_RL and PING_MIN_GAP_S <= self.now - heard[-1][0] <= FAST_PING_S and \
                abs(level - heard[-1][1]) <= PACE_KNOWN_DB and self.game.knowledge.hunted(self.now):
            return True
        if len(heard) < 2:
            return False
        (t0, a), (t1, b) = heard[-2:]
        return all(PING_MIN_GAP_S <= gap <= FAST_PING_S for gap in (t1 - t0, self.now - t1)) and (a < b < level or a > b > level)

    def ping_within(self, nm: float, seconds: int) -> bool:
        """Har en ping de senaste `seconds` varit så stark att pingaren är inom `nm` (0,8, 3 eller 5)? Tumregeln `PING_RANGE_DB`: styrkan
        säger det också när plottets lösning just börjat om."""
        db = dict(PING_RANGE_DB)[nm]
        return any(self.now - t < seconds and level >= db for t, level in self._ping_levels)

    def pingers_within(self, nm: float, seconds: int) -> list[str]:
        """Kontakterna vars pingar de senaste `seconds` är så starka att de är inom `nm` (3 eller 5), samma tumregel som `ping_within`."""
        db = dict(PING_RANGE_DB)[nm]
        return [d for d, p in self._pings.items() if not d.startswith("okänd") and p["last"] is not None and self.now - p["last"] < seconds
                and p.get("rl", 0.0) >= db]

    def pinger_bearing(self) -> float | None:
        """Bäringen till den starkaste pingaren de senaste två minuterna, None om ingen hörs."""
        heard = [p for p in self._pings.values() if p["last"] is not None and self.now - p["last"] <= PINGER_FRESH_S and "bearing" in p]
        return max(heard, key=lambda p: p.get("rl", 0.0))["bearing"] if heard else None

    def hunting_pingers(self, since: int | None = None) -> list[str]:
        """Kontakterna som pingar mot oss nu (med `since` också de som gjort det sedan dess, fast takten gått ned), så långt sonar vet vilka de är. En pingare som sonar släppt beteckningen på räknas som den den
        senast var: för den som frågar om jägaren är ny (radion) eller om en tappad kontakt är en vi inte söker upp (`baffles._astern_lost_watch`),
        aldrig för en rapport som säger vem det är."""
        names = (p.get("was") if d.startswith("okänd") else d for d, p in self._pings.items()
                 if p["hunting"] or since is not None and p.get("hunt_t", -10**9) >= since)
        return [d for d in names if d is not None]

    def _call_evade(self, cause: str) -> None:
        """De har oss: vakthavande väger sonars djup mot maskins fart och ger ett råd (`stations/evasion.py`)."""
        t, last = self.evade_call
        if self.now - t <= CALL_SOON_S and last == "charges" and cause == "ping":
            return                      # plasken strax före väger tyngre
        st = self.own.state
        if cause == "charges" and (self.now - self._charges_t >= CHARGES_NEWS_S or
                                   self.now - self._charges_t >= CHARGES_AGAIN_S and
                                   abs(st.depth - st.ordered_depth) <= CHARGES_AT_DEPTH_M):
            self._charges_t = self.now
        if cause == "ping" and self.now - self._echo_last > ECHO_NEWS_S:
            self._echo_t = self.now
        if cause == "ping":
            self._echo_last = self.now
        self.evade_call = (self.now, cause)
        self.game.invalidate_views()

    def concerns(self) -> list[Concern]:
        k, now, out = self.game.knowledge, self.now, super().concerns()
        if k.torpedo_alarm(now):
            out.append(Concern(Level.SAVE, "torpedo", k.torpedo_t, EVERYTHING))
        elif now - k.doors_t <= DOORS_S:
            out.append(Concern(Level.SAVE, "doors", k.doors_t, EVERYTHING))
        if now - self._charges_t <= CHARGES_NEWS_S:
            out.append(Concern(Level.ESCAPE, "charges", self._charges_t))
        if now - self._echo_t <= ECHO_NEWS_S:
            out.append(Concern(Level.ESCAPE, "echo", self._echo_t, last=self._echo_last, answers=EVASIONS))
        return out

    def evasive_target(self) -> float | None:
        """Ett nytt djup att byta till för att gömma sig (skiktet, eller långt från nuvarande)."""
        st = self.own.state
        if self.own.sys.settle or self.own.sys.on_bottom:
            return None
        layer = self.layer_depth()
        if layer is not None and st.ordered_depth < layer:
            d = self._hiding_depth(layer)
        elif st.ordered_depth < 200:
            d = min(st.ordered_depth + 80, 280)
        elif st.ordered_speed > acoustics.cavitation_speed(st.ordered_depth - 80):
            d = min(st.ordered_depth + 60, 280)     # grundare skulle vi kavitera i den här farten
        else:
            d = st.ordered_depth - 80
            if layer is not None:
                # uppåt bara till under skiktet: över det hör jagaren oss igen
                d = max(d, self._hiding_depth(layer))
                if abs(d - st.ordered_depth) < 20:
                    d = min(st.ordered_depth + 60, 280)
        lim = self._depth_limit()
        if lim is not None and d > lim:
            d = lim
            if abs(d - st.ordered_depth) < 20:
                return None                 # botten ger inget utrymme att byta djup
        return d

    def _maybe_call_bearing(self, designation: str) -> None:
        tr = self.game.knowledge.tracks.get(designation)
        if tr is None or not tr.observations:
            return
        recent = [o for o in tr.observations if o.source == "sonar"][-SMOOTH_OBS:]
        if not recent:
            return
        bearing = circular_mean([o.bearing for o in recent])
        prev, prev_t = self._last_called.get(designation, (None, -10**9))
        delta = angle_diff(bearing, prev) if prev is not None else 0.0
        if abs(delta) < BEARING_REPORT_DELTA and self.now - prev_t < BEARING_REPORT_MAX_AGE:
            return
        if self.now - prev_t < BEARING_MIN_GAP_S:
            return
        self._last_called[designation] = (bearing, self.now)
        se = sum(o.se for o in recent) / len(recent)
        self.say("sonar.bearing",
                 {"designation": designation, "bearing": bearing,
                  "strength": "svag" if se < 2 else "tydlig" if se < 6 else "stark",
                  "drift": 0 if abs(delta) < 2 else (1 if delta > 0 else -1)},
                 kind="contact")
