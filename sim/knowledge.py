"""Kunskap: det besättningen vet.

Byggs enbart av sensorhändelser på bussen, aldrig av World. Det gör att
gränsen mellan sanning och kunskap hålls av strukturen: kunskapslagret har
ingen referens till världen.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from .events import (AirRadarHeard, BearingObserved, ChargeHeard, InterceptHeard, BridgeSighted, ClassificationChanged, ContactDetected,
                     ConvoyAssessed, ContactLost, ContactSunk, EventBus, FriendlyBoatReported, HuntSigns, IceSounded, LampSeen, OpeningNotFound,
                     PeriscopeBlocked, PeriscopeSighted, PhotoTaken, PositionReported, RecordingMade, SituationReported,
                     DeadlineMoved, ListeningExercise, NuclearOrderRead, TasksOrdered, TelegramReceived, TorpedoExercise,
                     TransferOrdered,
                     TorpedoInWater)
from .icemap import IceMap
from .lagesomrade import MOST, SituationArea, stage
from .periscope import MAST_KINDS, PeriscopePicture
from .seabed import Seabed
from .environment import Almanac, TidalStream
from .reports import Quality
from . import tma
from .geo import angle_diff
from .tma import HUNTER_MANEUVER_Q, BearingObs, Solution, solve
from .world_map import WorldPicture
from .zigzag import ConvoyEstimate, LegFix


@dataclass(frozen=True)
class HeardContact:
    """En kontakt sonar hör just nu, som bakgrundsljudet behöver den (`Game.heard_contacts`)."""
    designation: str
    classification: str
    bearing: float
    se: float                  # signalöverskottet i senaste bäringen, dB
    warship: bool              # klassad (minst god) som jagare eller ubåt


def heard_contacts(tracks) -> tuple[HeardContact, ...]:
    """De hållna kontakterna med en bäring, ur plottets spår."""
    return tuple(HeardContact(tr.designation, tr.classification, tr.observations[-1].bearing,
                              tr.observations[-1].se, tr.warship)
                 for tr in tracks if tr.held and tr.observations)


def _ship_like(tr: "ContactTrack") -> bool:
    """Ett hållet fartyg som kan gå i konvoj: inte civilt, inte en ubåt, inte isljud eller drivstationen."""
    c = tr.classification or ""
    return tr.held and tr.sunk_t is None and not tr.civil and not submerged_submarine(c) and \
        not any(w in c for w in ("isljud", "isskruvning", "drivstation", "isstation", "ubåt", "torped", "bevakningsfartyg"))


# sonarns ord för typen -> slaget i utkikens bild (`SightedObject.kind`); "ship": känt ord, ingen egen form
TYPE_KINDS = (("jagare", "destroyer"), ("handelsfartyg", "merchant"), ("bevakningsfartyg", "guardship"),
              ("patrullbåt", "patrol"), ("trupptransport", "transport"), ("tankfartyg", "tanker"),
              ("till ankars", "moored"), ("Polaris", "ssbn"), ("fiskebåt", "fishing"), ("trålare", "fishing"),
              ("ubåt", "ship"))
BIG_KINDS = ("transport", "tanker")     # slagen som sonar hör som "ytfartyg, stort" innan typen är klar

OWN_BOAT_NM = 10.0      # staben har en av våra båtar så nära kontakten: plottet säger det, och torpedrummet frågar före skottet (7.0)


def classified_type(classification: str) -> tuple[str, str] | None:
    """Typen i en klassning: (slag i bilden, ord), eller None när den bara säger att det är ett fartyg."""
    parts = classification.split(", ")
    for word in [p for p in parts if p.startswith("trolig")] + parts[:1]:
        for needle, kind in TYPE_KINDS:
            if needle in word:
                return kind, "ubåt" if word.startswith("ubåt på") else word
    return None


def same_but_soviet(a: str, b: str) -> bool:
    """Säger två klassningar samma slag, men bara den ena att det är sovjetiskt? Inte bevakningsfartyget: det är vårt
    vilket ord det än får (`ContactTrack.friendly`), och där säger sonars sista steg mer än ögat."""
    kind, other = classified_type(a), classified_type(b)
    return kind is not None and other is not None and kind[0] == other[0] != "guardship" \
        and ("sovjetisk" in a) != ("sovjetisk" in b)


@dataclass
class ContactTrack:
    designation: str
    first_t: int
    classification: str = "okänd kontakt"
    class_quality: Quality = Quality.DALIG
    observations: list[BearingObs] = field(default_factory=list)
    solution: Solution | None = None
    held: bool = True
    tma_from_t: int = -10**9       # plottlaget använder bara bäringar efter denna tid
    legs: list[LegFix] = field(default_factory=list)   # avslutade ben (sicksack)
    turns: list[int] = field(default_factory=list)     # när plottet märkt att målet girat
    leg_sol: Solution | None = None                    # benets senaste användbara lösning
    sunk_t: int | None = None                          # när sonar hörde den sjunka
    ref_sol: Solution | None = None    # lösningen hoppet jämförs med (högst var JUMP_DT_S)
    jump_t: int = -10**9               # senast lösningen hoppade mer än JUMP_SIGMA
    # Det bortgallrade (Knowledge.on_bearing, OBS_KEEP_S): det de som läser hela historiken behöver. Ett spår som
    # inte gallrats (och äldre sparfiler, som har hela listan) har standardvärdena.
    pruned_n: int = 0                  # så många bäringar har gallrats bort
    pruned_ping_t: int | None = None   # senaste gallrade bäringen från en ping
    pruned_look_t: int | None = None   # senaste gallrade periskoptitten med kurs
    own_course0: float | None = None   # egen kurs vid spårets första bäring, när den gallrats
    pruned_own_turned: bool = False    # har vi girat mer än OWN_TURN_DEG från den bland de gallrade
    seen_kind: str = ""                # som utkiken senast såg fartyget, mer än lanternorna (`SightedObject.kind`)
    seen_label: str = ""               # … och hans ord
    photo_t: int | None = None         # när vi fotograferade fartyget (9.3), bästa bildens kvalitet …
    photo_quality: Quality | None = None
    ship_name: str = ""                # … och namnet i fören, om det gick att läsa
    comrade: str = ""                  # en av våra båtar som gett sitt namn med signallampan (KM3b)

    @property
    def tag(self) -> str:
        """Beteckningen som den står på kortet: "S-3", eller "S-3, B-59" när signallampan gett namnet."""
        return f"{self.designation}, {self.comrade}" if self.comrade else self.designation

    def known_type(self) -> tuple[str, str] | None:
        """Typen vi känner när bara lanternorna syns: (slag i bilden, ord). Det utkiken sett tidigare, annars sonars
        klassning med sitt ord ("trolig jagare"); None när ingen vet mer än att det är ett fartyg."""
        if self.seen_kind in MAST_KINDS:            # masterna då, hela båten nu
            return "ship", "ubåt"
        if self.seen_kind:
            return self.seen_kind, self.seen_label
        return classified_type(self.classification)

    def improves(self, classification: str, quality: Quality) -> bool:
        """Är en ny klassning bättre än spårets? Typen går före kvaliteten: ett ord utan typ (radarns, sonars "ytfartyg,
        stort …") ersätter aldrig en typ, och en typ ersätter det. Så också med "sovjetisk" när de säger samma slag:
        sonars "trolig ubåt" tar inte bort att vi sett en av våra (`same_but_soviet`). Annars den säkrare; vid lika kvalitet är en
        undervattenskontakt mer än ett fartyg (torpedrummets fråga om egna båtar). Gäller ögat och sonar lika."""
        typed, was_typed = classified_type(classification) is not None, classified_type(self.classification) is not None
        if typed != was_typed:
            return typed
        if same_but_soviet(classification, self.classification):
            return "sovjetisk" in classification
        if quality != self.class_quality:
            return quality > self.class_quality
        return not typed and submerged_submarine(classification) and not submerged_submarine(self.classification)

    def classified_with(self, classification: str, quality: Quality) -> tuple[str, Quality]:
        """Spårets klassning och kvalitet med en ny klassning till (spårets egna när den inte tillför något). Säger den
        ena en transport eller tanker och den andra ett stort fartyg, eller båda samma slag och bara den ena att det är
        sovjetiskt, stöder de varandra: den högre kvaliteten gäller, i vilken ordning de än kom."""
        old = (self.classification, self.class_quality)
        new = (classification, quality)
        best, other = (new, old) if self.improves(classification, quality) else (old, new)
        kind = classified_type(best[0])
        if kind is not None and kind[0] in BIG_KINDS and classified_type(other[0]) is None and "stort" in other[0] \
                or same_but_soviet(best[0], other[0]):
            return best[0], max(best[1], other[1])
        return best

    def n_bearings(self) -> int:
        """Alla bäringar spåret fått, också de gallrade."""
        return self.pruned_n + len(self.observations)

    def last_ping_t(self) -> int | None:
        """När senaste bäringen från en ping togs, också bland de gallrade; None om ingen."""
        for o in reversed(self.observations):
            if o.source == "ping":
                return o.t
        return self.pruned_ping_t

    def last_look_t(self) -> int | None:
        """Senaste periskoptitten med kurs (målets vinkel på bogen), också bland de gallrade; None om ingen."""
        for o in reversed(self.observations):
            if o.course_obs is not None:
                return o.t
        return self.pruned_look_t

    def own_turned(self) -> bool:
        """Har vi girat mer än OWN_TURN_DEG från kursen vid spårets första bäring (`tma.own_maneuvered` över
        hela historiken)?"""
        if self.own_course0 is None:
            return tma.own_maneuvered(self.observations, OWN_TURN_DEG)
        return self.pruned_own_turned or any(
            abs(angle_diff(o.own_course, self.own_course0)) > OWN_TURN_DEG for o in self.observations)

    def prune(self, t_last: int) -> int:
        """Gallra bort bäringar äldre än OBS_KEEP_S före t_last, i klumpar (när den äldsta är OBS_PRUNE_SLACK_S
        äldre än så), men aldrig de OBS_KEEP_LAST senaste eller de OBS_KEEP_SONAR senaste sonarbäringarna
        (alla, om spåret har färre).
        Sammanfattningen av det gallrade förs in i fälten ovan. Returnerar hur många som gallrades."""
        obs = self.observations
        cut = t_last - OBS_KEEP_S
        if not obs or obs[0].t >= cut - OBS_PRUNE_SLACK_S:
            return 0
        k = 0
        while k < len(obs) and obs[k].t < cut:
            k += 1
        k = min(k, len(obs) - OBS_KEEP_LAST)
        n_sonar = 0
        for i in range(len(obs) - 1, -1, -1):
            if obs[i].source == "sonar":
                n_sonar += 1
                k = min(k, i)  # färre än OBS_KEEP_SONAR sonarbäringar: alla stannar
                if n_sonar == OBS_KEEP_SONAR:
                    break
        if k <= 0:
            return 0
        gone = obs[:k]
        if self.own_course0 is None:
            self.own_course0 = gone[0].own_course
        for o in gone:
            if o.source == "ping":
                self.pruned_ping_t = o.t
            if o.course_obs is not None:
                self.pruned_look_t = o.t
            if not self.pruned_own_turned and abs(angle_diff(o.own_course, self.own_course0)) > OWN_TURN_DEG:
                self.pruned_own_turned = True
        self.pruned_n += k
        del obs[:k]
        return k

    @property
    def civil(self) -> bool:
        """Klassad (minst god) som handelsfartyg."""
        return self.class_quality >= Quality.GOD and "handelsfartyg" in self.classification

    @property
    def warship(self) -> bool:
        """Klassad (minst god) som örlogsfartyg: jagare eller ubåt."""
        c = self.classification
        return self.class_quality >= Quality.GOD and ("jagare" in c or "ubåt" in c)

    @property
    def benign(self) -> bool:
        """Säkert klassad som isljud, drivstationen, handelsfartyg eller fiskebåt: inget hot (en fiskebåt räknades
        som hot, och vakthavande föreslog att vänta på mörkret för den)."""
        c = self.classification
        return self.class_quality >= Quality.GOD and \
            ("isljud" in c or "isskruvning" in c or "drivstation" in c or "isstation" in c or "fiskebåt" in c or self.civil)

    @property
    def freighter(self) -> bool:
        """Ett sovjetiskt fraktfartyg: utkiken har sett flaggan (9.3)."""
        return "handelsfartyg" in self.classification and "sovjetisk" in self.classification

    @property
    def friendly(self) -> bool:
        """Klassad som eget bevakningsfartyg (övningsmålet ordern nämner) eller den sovjetiska spaningstrålaren:
        inget hot, men plottet räknar på det."""
        return "bevakningsfartyg" in self.classification or "sovjetisk" in self.classification

    @property
    def threat(self) -> bool:
        """En hållen kontakt som kan vara ett fiendefartyg."""
        return self.held and not self.benign and not self.friendly and self.sunk_t is None

    @property
    def sunk(self) -> bool:
        return self.sunk_t is not None

    @property
    def last_bearing(self) -> float | None:
        return self.observations[-1].bearing if self.observations else None


# Kunskapens bäringar gallras (ContactTrack.prune): ett spår behåller den senaste timmen, räknat från sin senaste
# bäring. Alla som läser bäringarna läser ett fönster på högst så långt bakåt (tests/test_knowledge_prune.py vaktar
# fönstren), eller sammanfattningen av det gallrade. Utan gallring växte sparfilen med patrullen: 6 h i världspatrullen
# 2,4 MB per båt, 61 % bäringar (M3, kontrollpunkt B).
OBS_KEEP_S = 3600
OBS_PRUNE_SLACK_S = 600        # gallra i klumpar: när den äldsta är så mycket äldre än timmen
OBS_KEEP_LAST = 15             # de senaste bäringarna gallras aldrig (plottets tabell, plot.TABLE_ROWS)
OBS_KEEP_SONAR = 6             # inte heller de senaste sonarbäringarna (sonar_room.SMOOTH_OBS, utan tidsgräns)
# Ett tappat spår får ingen ny bäring att gallras vid, så det behöll sin sista timme för alltid (S10: 18 av 30 MB i ett hav på dygn 4,5, och
# havet står still medan det sparas). Plottet gallrar dem (`Knowledge.prune_lost`), när också den sista bäringen är äldre än timmen: då når
# inget fönster dem längre, och de senaste (OBS_KEEP_LAST) räcker till tabellen. Bara kaptenens fråga om en så gammal kontakt (`S-5`,
# `resolve`) räknar på mindre än förut: kvaliteten är dålig i båda fallen.
LOST_PRUNE_S = 600
OWN_TURN_DEG = 20.0            # egen gir som tma.own_maneuvered räknar

HUNT_JOIN_S = 15 * 60          # tystare än så mellan två tecken: en ny jakt
DROP_GAP_S = 45                # bomber tätare än så hör till samma fällning
HUNTED_WINDOW_S = 300          # så länge efter senaste tecknet räknar vi med att de har oss
FOLLOWED_S = 600               # signallampan sågs så nyligen: de följer oss (den blinkar var 3:e min)
TORPEDO_ALARM_S = 60           # så länge efter senaste bäringen på en fientlig torped
WAYPOINT_DRIFT_KN = 0.3          # isdrift åt okänt håll: så växer osäkerheten
WAYPOINT_MOTION_KN = 2.0         # ett mål som rör sig: fel i meddelad kurs och fart, sicksack
# Övningens bevakningsfartyg går ben på 2,5–4,5 nm (15–30 min) mellan slumpade punkter: girar, men inte som en
# sicksack (q = 30 och regeln om osedda girar gjorde lösningen för sällan god för torpedövningen)
PATROL_MANEUVER_Q = 10.0
GROUP_MIN = 2                  # så många andra fartyg ...
GROUP_DEG = 25.0               # ... inom så här många grader i bäring ...
GROUP_RECENT_S = 300           # ... hörda så nyss: målet går i grupp (konvoj) och sicksackar
HUNTER_PING_S = 300            # ett mål som pingat så nyss räknas som jagande
# En lösning som flyttat sig mer än JUMP_SIGMA (förra lösningen, framräknad, mot den nya, i deras
# sammanlagda σ) sedan den förra (minst JUMP_DT_S gammal) har inte satt sig: ett steg lägre i
# kvalitet i JUMP_HOLD_S. Likaså en lösning byggd över en lucka i bäringarna på mer än GAP_S som
# slutade för mindre än GAP_HOLD_S sedan: målet kan ha girat i luckan. Mätt 2026-11-23 (ja-boten,
# 7 scenarier × 8 frön): hopp > 1σ ⇒ säker grovt fel 13 % (annars 1,2 %), god 33 % (6 %).
# GAP_S 600 ⇒ 180 (2026-11-24): övningens bevakningsfartyg girade 150° i en lucka på 6 min och
# kallades säkert 3 s efter att sonar hörde det igen; goda grovt fel 5,2 % ⇒ 3,2 %, säkra lika många.
JUMP_SIGMA = 1.0
JUMP_DT_S = 20
JUMP_HOLD_S = 120
GAP_S = 180
# Säker kräver bäringar över minst SURE_MIN_SPAN_S, om inget avstånd mätts i fönstret (periskop, radar, aktiv
# sonar): korta lösningar på konvojens fartyg kallades säkra på 0,7–1,2 nm när de låg på 2,8–3,7 (konvoj frö 1,
# 4, 5; ett nära långsamt mål och ett avlägset snabbt ger samma bäringar). Mätt 2026-11-24 (ja-boten, 7 scenarier,
# 8 frön): säkra på 8–20 min grovt fel ~10 %, på över 20 min 0 %.
SURE_MIN_SPAN_S = 1200
# God kräver bäringar över minst GOOD_MIN_SPAN_S, om inget avstånd mätts i fönstret: brytpunktstestet behöver 5 min
# före giren och 5 efter (`tma.SPLIT_AGES_S`), så på kortare tid kan plottet inte pröva om målet girat.
GOOD_MIN_SPAN_S = 600
# En jagare som pingar utan att jaga oss söker: den går sina ben men girar oftare än ett handelsfartyg
# (krig frö 61: en pingande patrulljagare kallades säker på 1,4 nm, sant 4,0). Mätt 2026-11-25 (ja-boten,
# övning/kuba/konvoj-kort/sundet/krig-kort/konvoj, 8 frön): goda grovt fel 4,7 % ⇒ 4,1 %, > 3σ 6,5 % ⇒ 5,5 %,
# konvojens goda grovt fel 10,3 % ⇒ 5,3 %; säkra 232 ⇒ 242, grovt fel 0,4 % som förut. Att kräva att bäringarna
# täcker 10 eller 15 min före säker gjorde ingen skillnad (säkra grovt fel 0,4 % ⇒ 0,4/0,5 %) och togs bort.
PINGER_MANEUVER_Q = 10.0
GAP_HOLD_S = 300


@dataclass
class Waypoint:
    """Ett mål vi känner läget på, t.ex. drivstationen (beräknade koordinater)."""
    name: str
    x: float
    y: float
    sigma0: float
    t: int
    source: str = "radio"
    motion: tuple[float, float] | None = None    # (kurs, fart) om målet rör sig

    def sigma(self, now: int) -> float:
        if self.source == "kortet":
            return self.sigma0                  # står still på botten
        drift = WAYPOINT_DRIFT_KN if self.motion is None else WAYPOINT_MOTION_KN
        return self.sigma0 + drift * max(0, now - self.t) / 3600.0

    def at(self, now: int) -> tuple[float, float]:
        """Läget nu: det meddelade, framräknat med meddelad kurs och fart."""
        if self.motion is None:
            return self.x, self.y
        c, v = self.motion
        dt_h = max(0, now - self.t) / 3600.0
        return (self.x + v * dt_h * math.sin(math.radians(c)),
                self.y + v * dt_h * math.cos(math.radians(c)))


AIR_CLOSE = ("stark", "mycket stark")    # flygradarns styrka då masterna kan synas


def hunter_class(classification: str | None) -> bool:
    """Sonars klassning (vilket steg som helst) säger ett fartyg som kan jaga oss: jagare, patrullbåt eller ubåt i
    undervattensläge. Plottets manöver är larm bara för dem, och deras klassning och lösning hörs alltid
    (handprovet 2026-12-20, talnivån)."""
    c = classification or ""
    return "jagare" in c or "patrullbåt" in c or submerged_submarine(c)


def submerged_submarine(classification: str | None) -> bool:
    """En ubåt i undervattensläge (sonars klassning): den manövrerar i tre dimensioner och
    girar när den söker eller anfaller oss, så plottet räknar med giren som för ett sicksackande mål
    (duell-kort: goda lösningar på ubåten var grovt fel i 69 %, kursen > 90° fel i 56 %)."""
    c = classification or ""
    return "undervattens" in c or ("ubåt" in c and "ytläge" not in c)


FOREIGN_SUBS = ("Polaris", "atomdriven", "amerikansk")   # säkert klassad: sonarmannen hade känt igen vår egen klass


def foreign_submarine(classification: str | None) -> bool:
    """Säger klassningen en ubåt som inte är en av våra? ("Trolig ubåt" kan vara vems som helst.)"""
    c = classification or ""
    return "ubåt" in c and "sovjetisk" not in c and any(w in c for w in FOREIGN_SUBS)


@dataclass
class Hunt:
    """En jakt på oss som besättningen uppfattat den: från första tecknet till det senaste (`HUNT_JOIN_S` emellan är
    samma jakt), och fällningarna under den, [tid, skarp, kvalitet, mot oss] (en serie bomber är en fällning)."""
    t0: int
    last: int
    drops: list[list] = field(default_factory=list)
    drop_t: int = -10**9            # senaste bomben

    def on_charge(self, e: ChargeHeard) -> None:
        """Sonar och maskin bedömer samma serie var för sig: den säkraste bedömningen gäller, men "långt bort" aldrig mot
        att den föll mot oss (nära enligt sonar, eller en övningsladdning som känns i skrovet)."""
        ours = e.near or not e.real and e.source == "maskin"
        if e.t - self.drop_t > DROP_GAP_S:
            self.drops.append([e.t, e.real, e.quality, ours])
        elif (ours, e.quality) > (self.drops[-1][3], self.drops[-1][2]):
            self.drops[-1][1:] = [e.real, e.quality, ours]
        self.drop_t = e.t

    @property
    def signals(self) -> int:
        """Fällningar mot oss bedömda som övningsladdningar."""
        return sum(ours and not real for _, real, _, ours in self.drops)

    @property
    def real(self) -> int:
        """Skarpa fällningar mot oss, med minst god kvalitet."""
        return sum(real and ours and q >= Quality.GOD for _, real, q, ours in self.drops)


@dataclass
class Knowledge:
    tracks: dict[str, ContactTrack] = field(default_factory=dict)
    ice: IceMap = field(default_factory=IceMap)
    waypoints: dict[str, Waypoint] = field(default_factory=dict)
    bathymetry: Seabed | None = None     # det gamla sjökortets djupkurvor (inte sanningen)
    tide_table: TidalStream | None = None   # tidvattentabellen (förutsägelse, inte sanningen)
    almanac: Almanac | None = None          # sol och måne för platsen och datumet (D4)
    lights: tuple = ()                      # fyrlistan (seabed.Lighthouse), Clyde
    # farleden enligt sjökortet (beräknade koordinater, i gångriktningen) och vart den leder
    fairway: tuple[tuple[float, float], ...] = ()
    fairway_to: str | None = None
    best_photo: Quality | None = None    # bästa spaningsfotot hittills
    recorded: set = field(default_factory=set)   # kontakter sonar har en färdig inspelning av
    recorded_t: int = -10**9             # när den senaste inspelningen blev klar
    hunt_t: int = -10**9                 # senast sonar hörde att fienden har oss
    hunt_why: str = ""                    # … och på vad: "ping", "splash", "torpedo", "doors" eller "guns"
    pinged_t: int = -10**9               # senast det tecknet var deras aktiva sonar (snabb pingtakt)
    torpedo_t: int = -10**9              # senaste bäringen på en fientlig torped
    torpedo_astern_until: int = -10**9   # en torped tappad i döda sektorn: troligen kvar till dess
    doors_t: int = -10**9                # senast sonar hörde fienden öppna torpedrören
    periscope: PeriscopePicture | None = None   # utkikens senaste bild
    bridge: PeriscopePicture | None = None      # bryggans bild just nu (None: ingen på bryggan)
    listening: bool = False              # lyssningsövning pågår: plottet tar in vårt eget fartyg
    torpedo_exercise: bool = False       # torpedövning pågår: skjutlösning på vårt eget fartyg
    periscope_blocked: tuple[int, str] | None = None   # (tid, skäl) när periskopet inte kom upp
    air_radar: tuple[int, str | None] | None = None   # radarvarnarens senaste svep: (tid, flygradarns styrka)
    intercept: InterceptHeard | None = None   # senaste radiospaningen
    air_close_t: int | None = None       # senast radarvarnaren hörde flygradar nära (stark, mycket stark)
    convoy: ConvoyEstimate | None = None   # plottets bild av en konvoj
    telegrams: list[TelegramReceived] = field(default_factory=list)   # det radion tagit emot
    order_tasks: frozenset[str] = frozenset()   # vad ordern kräver (Scenario.tasks, TasksOrdered)
    order_tasks_t: int = 0                      # när ordern senast byttes (TasksOrdered)
    order_until: int | None = None              # … och hur länge den gäller, om telegrammet säger det (9.6)
    transfer: str | None = None                 # området staben skickar oss till (TransferOrdered, 7.7)
    task_place: str | None = None               # positionen den senaste uppgiften gäller
    photo_t: int | None = None                  # senaste spaningsfotot
    # vad ordern och telegrammen säger om kärnladdningen och kriget: (tid, nuclear, war, källa)
    nuclear_orders: list[tuple[int, str | None, bool | None, str]] = field(default_factory=list)
    charges: list[ChargeHeard] = field(default_factory=list)   # sjunkbomberna som besättningen bedömt dem
    shelled_t: int = -10**9                     # när jagarens kanoner senast sköt på oss i ytläge
    followed_t: int = -10**9                    # … och när en som följer oss utan att skjuta senast signalerade med lampan
    hunts: list[Hunt] = field(default_factory=list)            # jakterna på oss (B1)
    # de andra av våra båtar som staben meddelat i området (7.0): namnen; läget är positionen med samma namn
    friendly_boats: list[str] = field(default_factory=list)
    fleet: WorldPicture = field(default_factory=WorldPicture)       # världens läge och båtarna enligt staben (V3)
    situations: dict[str, SituationArea] = field(default_factory=dict)      # stabens lägesbild (RA3): områdets nummer → området

    def __post_init__(self) -> None:
        """Kortets vrak är kända platser ("kurs mot vraket"): läget som kortet anger, med kortets fel."""
        wrecks = getattr(self.bathymetry, "wrecks", ()) if self.bathymetry is not None else ()
        for i, w in enumerate(wrecks):
            name = "vraket" if len(wrecks) == 1 else f"vrak {i + 1}"
            self.waypoints.setdefault(name, Waypoint(name, w.x, w.y, max(0.1, self.bathymetry.accuracy_nm * 0.3), 0,
                                                     source="kortet"))
    def attach(self, bus: EventBus) -> None:
        bus.subscribe(ContactDetected, self._on_detected)
        bus.subscribe(BearingObserved, self._on_bearing)
        bus.subscribe(ClassificationChanged, self._on_classified)
        bus.subscribe(ContactLost, self._on_lost)
        bus.subscribe(ContactSunk, self._on_sunk)
        bus.subscribe(IceSounded, self._on_ice_sounded)
        bus.subscribe(OpeningNotFound, self._on_opening_not_found)
        bus.subscribe(PositionReported, self._on_position)
        bus.subscribe(TelegramReceived, self._on_telegram)
        bus.subscribe(TasksOrdered, self._on_tasks)
        bus.subscribe(DeadlineMoved, self._on_deadline)
        bus.subscribe(TransferOrdered, self._on_transfer)
        bus.subscribe(FriendlyBoatReported, self._on_friendly_boat)
        bus.subscribe(SituationReported, self._on_situation)
        bus.subscribe(ChargeHeard, self._on_charge)
        bus.subscribe(NuclearOrderRead, self._on_nuclear_order)
        bus.subscribe(HuntSigns, self._on_hunt)
        bus.subscribe(LampSeen, self._on_lamp)
        bus.subscribe(TorpedoInWater, self._on_torpedo)
        bus.subscribe(PhotoTaken, self._on_photo)
        bus.subscribe(RecordingMade, self._on_recording)
        bus.subscribe(PeriscopeSighted, self._on_periscope)
        bus.subscribe(BridgeSighted, self._on_bridge)
        bus.subscribe(ConvoyAssessed, self._on_convoy)
        bus.subscribe(AirRadarHeard, self._on_air_radar)
        bus.subscribe(InterceptHeard, self._on_intercept)
        bus.subscribe(PeriscopeBlocked, self._on_periscope_blocked)
        bus.subscribe(ListeningExercise, self._on_listening)
        bus.subscribe(TorpedoExercise, self._on_torpedo_exercise)

    # --- händelser ------------------------------------------------------------
    # (metoder och inga lambdor: bussens prenumerationer sparas med världen, `sim/state.py`)
    def _on_bearing(self, e: BearingObserved) -> None:
        self.on_bearing(e.obs)

    def _on_lost(self, e: ContactLost) -> None:
        self.on_lost(e.designation)

    def _on_ice_sounded(self, e: IceSounded) -> None:
        self.ice.on_sounding(e.obs)

    def _on_telegram(self, e: TelegramReceived) -> None:
        if e.world is not None:
            self.fleet.hear(e.t, e.world)
        if e.kind != "order":               # ordern vid inträdet är inget telegram (V3)
            self.telegrams.append(e)

    def _on_charge(self, e: ChargeHeard) -> None:
        self.charges.append(e)
        if (h := self.hunt_now(e.t)) is not None:
            h.on_charge(e)

    def _on_nuclear_order(self, e: NuclearOrderRead) -> None:
        self.nuclear_orders.append((e.t, e.nuclear, e.war, e.source))

    def _on_recording(self, e: RecordingMade) -> None:
        self.recorded.add(e.designation)
        self.recorded_t = e.t

    def _on_convoy(self, e: ConvoyAssessed) -> None:
        self.convoy = e.estimate

    def _on_intercept(self, e: InterceptHeard) -> None:
        self.intercept = e

    def _on_periscope_blocked(self, e: PeriscopeBlocked) -> None:
        self.periscope_blocked = (e.t, e.reason)

    def _on_listening(self, e: ListeningExercise) -> None:
        self.listening = e.active

    def _on_torpedo_exercise(self, e: TorpedoExercise) -> None:
        self.torpedo_exercise = e.active

    def _on_friendly_boat(self, e: FriendlyBoatReported) -> None:
        """Staben meddelar en annan av våra båtar (7.0): in i området, eller ut (då glöms läget)."""
        if not e.staff or e.present:    # världskartan är kaptenernas båtar: en medbåt med en borta båts namn tar bort den
            self.fleet.here(e.t, e.name, e.present and not e.staff)
        if e.present:
            if e.name not in self.friendly_boats:
                self.friendly_boats.append(e.name)
        else:
            if e.name in self.friendly_boats:
                self.friendly_boats.remove(e.name)
            self.waypoints.pop(e.name, None)

    def maybe_comrade(self, tr: ContactTrack, now: int, own: tuple[float, float], radius_nm: float = OWN_BOAT_NM) -> str | None:
        """Kan kontakten vara en av våra båtar som staben meddelat? Bara det som kan vara en ubåt, och bara ur lösningen (eller
        bäringen) mot stabens läge med dess osäkerhet. Båtens namn, eller None."""
        c = tr.classification
        if tr.friendly or not self.friendly_boats or not ("ubåt" in c or "undervattens" in c or tr.class_quality < Quality.OSAKER):
            return None
        sol = tr.solution
        if sol is not None and sol.quality >= Quality.OSAKER:
            dt = (now - sol.t) / 3600.0
            return self.friendly_boat_near(now, radius_nm, point=(sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt))
        if tr.last_bearing is not None:
            return self.friendly_boat_near(now, radius_nm, ray=(*own, tr.last_bearing))
        return None

    def friendly_boat_near(self, now: int, radius_nm: float, point: tuple[float, float] | None = None,
                           ray: tuple[float, float, float] | None = None) -> str | None:
        """En av våra båtar som staben meddelat (7.0, torpedrummets fråga) med sitt meddelade läge inom `radius_nm`
        (och lägets σ, högst lika mycket till) från platsen `point`, eller från bäringslinjen `ray` (x, y, bäring)
        när plottet bara har en bäring. Annars None."""
        for name in self.friendly_boats:
            wp = self.waypoints.get(name)
            if wp is None:
                continue
            wx, wy = wp.at(now)
            reach = radius_nm + min(wp.sigma(now), radius_nm)
            if point is not None:
                d = math.hypot(wx - point[0], wy - point[1])
            elif ray is not None:
                ox, oy, b = ray
                ux, uy = math.sin(math.radians(b)), math.cos(math.radians(b))
                along = (wx - ox) * ux + (wy - oy) * uy
                d = abs((wx - ox) * uy - (wy - oy) * ux) if along > 0 else math.hypot(wx - ox, wy - oy)
            else:
                continue
            if d <= reach:
                return name
        return None

    def _on_situation(self, e: SituationReported) -> None:
        held = {k: a for k, a in self.situations.items() if stage(a, e.t) is not None} | {str(e.area.n): e.area}
        self.situations = dict(sorted(held.items(), key=lambda i: i[1].t)[-MOST:])

    def _on_tasks(self, e: TasksOrdered) -> None:
        self.order_tasks, self.order_tasks_t = frozenset(e.tasks), e.t
        self.order_until = e.until

    def _on_deadline(self, e: DeadlineMoved) -> None:
        self.order_until = e.until

    def _on_transfer(self, e: TransferOrdered) -> None:
        self.transfer = e.area

    def _on_air_radar(self, e: AirRadarHeard) -> None:
        self.air_radar = (e.t, e.strength)
        if e.strength in AIR_CLOSE:
            self.air_close_t = e.t

    def nuclear_order(self) -> tuple[str, int, str]:
        """Den senaste ordern om kärnladdningen: (nuclear, tid, källa). Utan något läst gäller
        order_only (marinens grundregel: bara på order från Moskva)."""
        for t, nuclear, _war, source in reversed(self.nuclear_orders):
            if nuclear is not None:
                return nuclear, t, source
        return "order_only", 0, "ordern"

    def at_war(self) -> tuple[bool, int | None, str | None]:
        """Om ordern eller ett telegram sagt att det är krig: (krig, tid, källa)."""
        for t, _nuclear, war, source in reversed(self.nuclear_orders):
            if war is not None:
                return war, t, source
        return False, None, None

    def air_close_now(self) -> bool:
        """Hörde radarvarnaren flygradar nära i sitt senaste svep (det gäller bara på periskopdjup)?"""
        return self.air_radar is not None and self.air_radar[1] in AIR_CLOSE and \
            self.air_radar[0] == self.air_close_t
    def _on_periscope(self, e: PeriscopeSighted) -> None:
        self.periscope = e.picture
        self._note_types(e.picture)

    def _note_types(self, pic: PeriscopePicture | None) -> None:
        """Typerna utkiken såg, mer än lanternorna: spåret minns dem till natten (`ContactTrack.known_type`)."""
        for o in pic.ships() if pic is not None else ():
            if o.visible != "ljus" and (tr := self.tracks.get(o.designation)) is not None:
                tr.seen_kind, tr.seen_label = o.kind, o.label

    def _on_bridge(self, e: BridgeSighted) -> None:
        """Utryms bryggan blir dess sista bild periskopbilden (om den är nyare): det
        senaste vi såg ovanför ytan."""
        last = self.bridge
        self.bridge = e.picture
        self._note_types(e.picture)
        if e.picture is None and last is not None and \
                (self.periscope is None or last.t > self.periscope.t):
            self.periscope = last

    def _on_photo(self, e: PhotoTaken) -> None:
        if (tr := self.tracks.get(e.target)) is not None:       # ett fartyg till sjöss, inte ankarplatsen (9.3)
            tr.photo_t, tr.ship_name = e.t, e.ship or tr.ship_name
            tr.photo_quality = max(e.quality, tr.photo_quality or e.quality)
            return
        self.photo_t = e.t
        if self.best_photo is None or e.quality > self.best_photo:
            self.best_photo = e.quality

    def _on_hunt(self, e: HuntSigns) -> None:
        self.hunt_t, self.hunt_why = e.t, e.reason
        if e.reason == "ping":
            self.pinged_t = e.t
        if e.reason == "doors":
            self.doors_t = e.t
        if e.reason == "guns":
            self.shelled_t = e.t
        h = self.hunt_now(e.t)
        if h is None:
            self.hunts.append(Hunt(e.t, e.t))
        else:
            h.last = e.t

    def _on_lamp(self, e: LampSeen) -> None:
        self.followed_t = e.t

    def _on_torpedo(self, e: TorpedoInWater) -> None:
        if e.kind == "astern":
            self.torpedo_astern_until = max(self.torpedo_astern_until, e.until or e.t)
        elif e.kind == "lost":
            self.torpedo_astern_until = -10**9     # tystnade där vi hör: den är borta
        else:
            self.torpedo_t = e.t

    def _on_detected(self, e: ContactDetected) -> None:
        known = e.designation in self.tracks
        tr = self.on_detection(e.designation, e.t)
        tr.classification, tr.class_quality = tr.classified_with(e.classification, e.quality) if known else \
            (e.classification, e.quality)

    def _on_classified(self, e: ClassificationChanged) -> None:
        if (tr := self.tracks.get(e.designation)) and (e.name or not tr.comrade):       # lampans namn står kvar
            tr.classification, tr.class_quality, tr.comrade = e.classification, e.quality, e.name

    def _on_position(self, e: PositionReported) -> None:
        old = self.waypoints.get(e.name)
        new = Waypoint(e.name, e.x, e.y, e.sigma, e.t_pos, e.source, e.motion)
        if e.task:
            self.task_place = e.name
        if old is None or new.sigma(e.t) <= old.sigma(e.t):
            self.waypoints[e.name] = new

    def station_track(self) -> ContactTrack | None:
        """Den kontakt sonaren klassat som drivstationen, om någon."""
        cands = [t for t in self.tracks.values() if "drivstation" in t.classification]
        return max(cands, key=lambda t: t.observations[-1].t if t.observations else -1,
                   default=None)

    def _on_opening_not_found(self, e: OpeningNotFound) -> None:
        for o in self.ice.openings:
            if o.no == e.no:
                o.dropped = True

    def on_detection(self, designation: str, t: int) -> ContactTrack:
        tr = self.tracks.get(designation)
        if tr is None:
            tr = ContactTrack(designation, first_t=t)
            self.tracks[designation] = tr
        elif not tr.held:
            # återfunnen: lösningen är från när vi tappade den (kanske en timme sedan). Plottet
            # räknar om ur bäringarna vid nästa omräkning; till dess finns ingen lösning att visa.
            tr.solution = None
        tr.held = True
        return tr

    def _on_sunk(self, e: ContactSunk) -> None:
        if (tr := self.tracks.get(e.designation)) is not None and tr.sunk_t is None:
            tr.sunk_t = e.t
            tr.held = False

    def on_lost(self, designation: str) -> None:
        if tr := self.tracks.get(designation):
            tr.held = False

    def on_bearing(self, obs: BearingObs) -> ContactTrack | None:
        tr = self.tracks.get(obs.designation)
        if tr is not None:
            tr.observations.append(obs)
            tr.prune(obs.t)
        return tr

    def prune_lost(self, now: int) -> int:
        """Gallra spåren som varit tappade längre än timmen (OBS_KEEP_S). Returnerar hur många bäringar som gallrades."""
        return sum(tr.prune(now) for tr in self.tracks.values()
                   if not tr.held and len(tr.observations) > OBS_KEEP_LAST and now - tr.observations[-1].t > OBS_KEEP_S)

    # --- frågor ---------------------------------------------------------------
    def torpedo_alarm(self, now: int, window: int = TORPEDO_ALARM_S) -> bool:
        """Hör sonar en fientlig torped (nyss), eller går den troligen kvar akterut i döda sektorn?
        Då är undanmanövern det enda som gäller."""
        return now - self.torpedo_t <= window or now <= self.torpedo_astern_until

    def hunted(self, now: int, window: int = HUNTED_WINDOW_S) -> bool:
        """Har fienden troligen kontakt med oss (tecken hörda nyligen)?"""
        return now - self.hunt_t <= window

    def followed(self, now: int) -> bool:
        """Följer de oss i ytläge utan att skjuta (signallampan nyss, ingen eld sedan dess)? Att de har oss är då ingen
        nyhet, och ingen föreslår att vi ska undan för det."""
        return now - self.followed_t <= FOLLOWED_S and self.shelled_t < self.followed_t

    def hunt_now(self, now: int) -> Hunt | None:
        """Jakten som pågår, eller None."""
        h = self.hunts[-1] if self.hunts else None
        return h if h is not None and now - h.last <= HUNT_JOIN_S else None

    def charged_close(self, now: int, window: int = 300) -> bool:
        """Skarpa sjunkbomber nära oss nyligen (sonar eller maskin): jagaren har ett bra läge på oss."""
        return any(c.real and c.near and now - c.t <= window for c in self.charges)

    def charged_t(self) -> int:
        """När de senaste skarpa sjunkbomberna föll, nära eller inte."""
        return max((c.t for c in self.charges if c.real), default=-10**9)

    def last_seen_t(self, designations) -> int | None:
        """När vi senast fick en bäring på någon av kontakterna, av vem det än var; None utan någon bäring."""
        return max((tr.observations[-1].t for d in designations if (tr := self.tracks.get(d)) is not None and tr.observations), default=None)

    def threat_held(self) -> bool:
        return any(t.threat for t in self.tracks.values())

    def zigzags(self, tr: ContactTrack) -> bool:
        """Plottet vet att målet sicksackar: konvojfartyg och dess eskort (som väver framför och på
        flankerna), eller två märkta girar."""
        c = self.convoy
        return (c is not None and c.contains(tr.designation)) \
            or len(tr.turns) >= 2

    def grouped(self, tr: ContactTrack, t_now: int) -> bool:
        """Går målet i grupp, innan plottet vet att det är en konvoj? Minst GROUP_MIN andra hållna fartyg
        (inte civila, inte ubåtar eller is) hörda inom GROUP_DEG i bäring de senaste GROUP_RECENT_S. Konvojens
        fartyg och eskort sicksackar från början (konvoj: goda lösningar grovt fel 17 % innan konvojen var känd)."""
        if self.convoy is not None or not _ship_like(tr) or not tr.observations:
            return False                # känd konvoj: medlemskapet avgör (zigzags)
        b = tr.observations[-1].bearing
        n = 0
        for other in self.tracks.values():
            if other is tr or not _ship_like(other) or not other.observations:
                continue
            o = other.observations[-1]
            if t_now - o.t <= GROUP_RECENT_S and abs(angle_diff(o.bearing, b)) <= GROUP_DEG:
                n += 1
                if n >= GROUP_MIN:
                    return True
        return False

    def hunting(self, tr: ContactTrack, t_now: int) -> bool:
        """Jagar målet oss? Ett mål som pingar medan vi är jagade (snabb pingtakt, plask) girar hela
        tiden; en jagare som pingar i lugn patrull går sina ben."""
        return self.hunted(t_now) and any(
            o.source == "ping" and o.t >= t_now - HUNTER_PING_S and o.t >= tr.tma_from_t
            for o in tr.observations)

    def track(self, designation: str) -> ContactTrack | None:
        return self.tracks.get(_normalize(designation))

    def resolve(self, designation: str, t_now: int,
                own_now: tuple[float, float]) -> Solution | None:
        tr = self.tracks.get(_normalize(designation))
        if tr is None:
            return None
        obs = [o for o in tr.observations if o.t >= tr.tma_from_t]
        q = HUNTER_MANEUVER_Q if self.hunting(tr, t_now) else \
            tma.ZIGZAG_MANEUVER_Q if self.zigzags(tr) or submerged_submarine(tr.classification) or \
            self.grouped(tr, t_now) else PATROL_MANEUVER_Q if tr.friendly else \
            PINGER_MANEUVER_Q if (p := tr.last_ping_t()) is not None and p >= tr.tma_from_t else None
        # varmstart från förra lösningen på samma ben (inte efter en omstart)
        prev = tr.solution
        warm = (prev.t_ref, tuple(prev.state)) if prev is not None \
            and prev.t_ref - prev.span_s >= tr.tma_from_t else None
        sol = solve(obs, t_now=t_now, own_now=own_now, maneuver_q=q, warm=warm)
        if sol is not None:
            sol = self._settled(tr, sol, obs, t_now)
        tr.solution = sol
        return sol

    def _settled(self, tr: ContactTrack, sol: Solution, obs: list[BearingObs],
                 t_now: int) -> Solution:
        """Kvaliteten ett steg lägre (god och säker) när lösningen inte satt sig: ett hopp från
        den förra eller en lång lucka i bäringarna nyss (se JUMP_SIGMA)."""
        ref = tr.ref_sol
        if ref is not None and t_now - ref.t >= JUMP_DT_S:
            if t_now - ref.t <= 6 * JUMP_DT_S:
                h = (t_now - ref.t_ref) / 3600.0
                px, py = ref.state[0] + ref.state[2] * h, ref.state[1] + ref.state[3] * h
                if math.hypot(px - sol.x, py - sol.y) > \
                        JUMP_SIGMA * math.hypot(ref.range_sigma, sol.range_sigma):
                    tr.jump_t = t_now
            tr.ref_sol = sol
        elif ref is None:
            tr.ref_sol = sol
        ts = [o.t for o in obs[-tma.MAX_OBS:]]
        ts = [t for t in ts if t >= ts[-1] - tma.MAX_SPAN_S]
        gap_end = max((b for a, b in zip(ts, ts[1:]) if b - a > GAP_S), default=None)
        unsettled = t_now - tr.jump_t <= JUMP_HOLD_S or \
            (gap_end is not None and t_now - gap_end < GAP_HOLD_S)
        if unsettled and sol.quality >= Quality.GOD:
            sol = replace(sol, quality=Quality(int(sol.quality) - 1))
        span = ts[-1] - ts[0]
        if sol.quality >= Quality.GOD and span < SURE_MIN_SPAN_S and \
                not any(o.range_nm is not None for o in obs if o.t >= ts[0]):
            # för kort för att vara säker, eller god, utan ett avstånd
            sol = replace(sol, quality=min(sol.quality, Quality.GOD if span >= GOOD_MIN_SPAN_S else Quality.OSAKER))
        return sol


def _normalize(designation: str) -> str:
    d = designation.strip().upper().replace(" ", "")
    if d.startswith("S") and not d.startswith("S-"):
        d = "S-" + d[1:]
    return d
