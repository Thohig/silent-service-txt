"""Krigsskådeplatsen i världen (sanning): det som rör sig efter kalendern, och stabens order per båt.

Krigspatrullen (`theatre.Theatre`) lägger ut en uppgift i taget för sin båt. I världen (`docs/historik/VARLDEN.md` § 4,
`scenario/varld.py`) är det tvärtom: det som rör sig finns oavsett båtarna, och staben väljer ur det.

- **Kalendern** (`area.Calendar`, dragen ur områdets frö): konvojerna och styrkorna avgår längs rutterna och
  fartygen ankrar på ankarplatsen när tiden kommer, var båtarna än är. Det som redan var på väg när området
  började läggs ut så långt fram på sin rutt som det hunnit. Det som lämnat området tas bort när ingen båt
  är nära (`Movement`, `Theatre.tasks`).
- **Staben** ger varje båt order för sig (`Assignment`, en per båt-id), strax före båtens sambandstillfälle:
  det båten hinner först fram till efter tillfället (`REACH_KN`, inom `REACH_S`, med målet kvar i området) och
  inte redan haft, med stabens fel i läget som i krigspatrullen. Staben räknar från sin bild av båtens läge
  (`Assignment.known`: där den satte båten, sedan det båten rapporterat), aldrig från sanningen; telegrammet
  säger "om ert läge kl …" när bilden är gammal. Det som går förbi utom räckhåll blir en underrättelse
  (`Intel`): läget, kursen och farten, en gång per rörelse och båt, utan uppgift. Missar båten tillfället och
  hinner inte längre fram dras uppgiften tillbaka (och blir en underrättelse). Telegrammen numreras per båt.
- **Avgörandet** per båt och uppgift läser sanningen som i krigspatrullen (`_judge`); det skrivs i
  `mission["war_tasks"]` med båtens id.
- **Hemkallelsen** per båt: när båtens torpeder nästan är slut, skrovet skadat eller patrullen
  (`TheatreDef.recall_after_s`) är slut.
- **Följderna** (jaktgrupp efter pejling, flyg efter sänkning) gäller alla båtar.
- **Sambandstiderna** (3.10): ordern väntar en lägesrapport vid `report_windows`. Pejlas båten vid sambandstiderna
  (två gånger i rad, `RHYTHM_N`) lär sig fienden rytmen: flyget kommer till den senaste pejlplatsen strax före nästa
  sambandstid (`RHYTHM_LEAD_S`), och staben varnar en gång. En sambandstid utan pejling glömmer en (`Rhythm`).
- **Pejlplatsen** (RA5, `pejlplatsen.py`, bara med epok): pejlas en båt flera gånger från samma plats, eller länge, lägger
  nätet ihop fixen och jaktgruppen söker i en tätare ring kring platsen, längre, och vid den tydligaste kommer en andra
  grupp (`_spot`, `_search`, `_second`). En kort sändning från en ny plats är som förut.
- **Fiskebåtarna** (3.9): kalenderns fiskeresor (händelserna "fiske", `area.Ground`) lägger `fishing.FishingFleet` ut;
  de är inga rörelser för staben och tas bort när de kommit hem långt från båtarna.
- **Krisens kalender** (3.13): kalenderns kris-händelser (`area.Crisis`) på fasta dagar: blockadlinjen dras och
  flyttas (jagare på linjen, `pickets`, som stoppar fraktfartygen mot Kuba), fartygen vänder (`traffic.turn_soviet`),
  beredskapen höjs (`Readiness.floor`), huvudstyrkan går (en avgång som de andra). Staben säger det till alla båtar
  (`CrisisNews`), räknat från sin bild av båtens läge.
- **Kustområdena** (7.1, Clyde): fartyg på fasta vägar efter kalendern (händelserna "transit", `area.Transit`:
  Polarisbåtarna ut ur och in i Holy Loch) är rörelser som staben bara ger underrättelser om, aldrig uppgifter (förrän
  uppdragen kommer, M9); patrullerna, och jaktgrupperna efter en pejling, kommer från områdets baser och patrullerar dess
  rutor (`area.PatrolDef`), och den fasta bevakningen (`area.GuardDef`) lyssnar bara i lugn. I fred (`at_war` falskt)
  fäller områdets jagare och patrullbåtar signalladdningar (`roe` "signal"), skarpt först om vi skjuter.
- **Ubåtarna** (3.12): kalenderns ubåtspatruller (händelserna "ubåt", `area.SubPatrol`) lägger `subpatrol.SubFleet`
  ut: B-36, som staben meddelar alla båtar när den gått in (`FriendlySub`), och en amerikansk jaktubåt som följer
  och dokumenterar och skjuter bara med skäl: i krig när vi sänkt något i området (fria vapen mot ubåtar,
  `_ssn_weapons_free`) eller när den hört oss skjuta. De är inga rörelser för staben.
- **Epoken** (7.8, `sim/epok.py`, bara haven på servern): fred, kris och krig, efter kalendern eller tippat av spelarna.
  Skådeplatsen gör det i havet (`new_phase`, `crisis_event`) och skriver ordern åt den som går in (`brief`); i fred och
  kris är konvojerna örlogsstyrkor som staben bara vill ha rapporter om.
- **Uppläggen** (9.1, `scenario/varldsupplagg.py`): ett scenarios styrkor som lagts ut runt en båt är rörelser som de
  andra (`Task.setup`), men staben ger dem bara till den båten (`_reserved`). Dess jagare är gäster (`guests`) som går
  hem som jaktgrupperna.
- **Uppdragen** (9.2, `uppdrag.py`, bara med epok): vad en båt utan uppdrag får, ordern åt den som går in, kaptenens begäran och
  trafiken mot en båt som inget hör. Där väljer staben högst en timmes gång bort, och aldrig samma mål åt två båtar.
- **Under isen** (7.2, Barents, `area.AreaDef.ice`): inga jagare och inget flyg. Beredskapen styr jaktubåtarna i stället:
  efter en pejling eller en sänkning leder fienden den närmaste jaktubåten i området till platsen, där den söker i en
  ruta kring sin bild av platsen så länge beredskapen säger (`_sub_search`, `SubSearch`), och går sedan tillbaka till sin
  patrull. Finns ingen i området kommer en in från områdets ubåtspatrull (högst var `HUNT_GAP_S`, som jaktgrupperna).
  Stabens telegram om beredskapen talar om ubåtar under isen (`ICE_NOTICES`).
"""
from __future__ import annotations

import dataclasses
import math
import random
from dataclasses import dataclass, field
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from . import facit, skiktet
from .area import AreaDef, Calendar, Crisis, Event, Readiness
from .bevis import Evidence, EvidenceMixin
from .buoys import BuoySearch
from .convoy import Convoy, ConvoyDef, ConvoyShip, make_convoy, make_escorts
from .duellen import DUEL, TAIL
from .epok import AGREEMENT, CRISIS, CRISIS_FLOOR, LAGEN, WAR, way as phases_to
from .enemy import DestroyerAI, RingSearch, df_probability, df_sigma
from .entities import Vessel
from .entry import entries_for, neighbours, place, place_beside
from .fishing import FishingFleet
from .harbor import HarborDefense
from .geo import bearing_to, distance
from .knowledge import FOREIGN_SUBS
from .ownship import boat_name
from .overfart import AREA_NAMES, LEGS, ONWARD, TASK, next_step
from .kamrater import SILENT, ComradesMixin, Deed
from .lagesbilden import Picture, PictureMixin, PictureNews
from .world_map import FleetBoat, FleetWord, fleet_text
from .overfart import leg as way
from .pejlplatsen import SPOT_S, Fix, center, same_place, weight
from .radiogram import RadioMessage
from .medbatar import SILENT_WINDOWS, WAYS as STAFF_WAYS, beside, draws_hunters, give_way, is_staff, players
from .reports import Quality
from .norska import DUEL_MAX_S
from .paret import Company, CompanyWord
from .samarbete import COOP_KINDS, DECOY, DECOY_MAX_S, CoopAsk, Pair
from .svaret import QUIET, ConfirmAsk, FollowUp, FollowWord
from .signaler import SignalItem
from .ship import ShipState
from .subpatrol import HeldNews, PatrolSSN, SubFleet
from .traffic import turn_soviet
from .theatre import (AIR_SINK_SIGMA_NM, CLEAR_S, FOTO_MAX_S, HULL_RECALL, HUNT_FAR_NM, HUNT_GAP_S, REMOVE_NM, SIGMA_NM, STEP_S,
                      TASK_MAX_S, TONNAGE, TORPEDO_RESERVE, HunterGroup, Task, Theatre, _compass)
from .undan import make_way
from .uppdrag import FIRST, FREIGHT, HUNT_MAX_S, HUNTED, OWN_KINDS, PACE_REACH_S, RECORD, TaskingMixin, TaskReply
from .utbrottet import WARNING
from .weapons import Torpedo

if TYPE_CHECKING:
    from .world import World

OUT_NM = 5.0                # det som gått så här långt ut ur området är borta
DEPART_RUN_NM = 1.0         # en avgång som hunnit längre än så (på väg när området började) prövas mot `OUT_NM`;
                            # en ny går alltid (förut föll en ny avgång bort när sidledsspridningen la starten
                            # strax utanför `OUT_NM`: 29 av 200 på 16 frön och ett dygn)
# vad staben ger (3.8): det båten hinner fram till från stabens bild av vårt läge, efter nästa sambandstillfälle
REACH_S = 4 * 3600          # framme inom så här lång tid efter tillfället …
REACH_KN = 8.0              # … i så här många knop (under kavitationen på 60 m) …
REACH_NM = 4.0              # … så här nära målet (konvojen eller styrkan i området, ankarplatsen)
FOTO_LEFT_S = 3600          # ankarplatsen: fartygen ligger kvar minst så här länge när båten är framme
INTEL_LEFT_S = 30 * 60      # en underrättelse om det som är kvar i området minst så här länge
STAFF_DRIFT_KN = 4.0        # stabens bild av vårt läge blir så här mycket osäkrare (nm per timme sedan rapporten)
OWN_KNOWN_NM = 5.0          # så osäker: telegrammet räknar läget "om er", annars "om ert läge kl …", och inget anfall ur kalendern (UT6)
FRESH_S = 30 * 60           # så länge efter att ett upplägg lagts ut runt båten gäller ordern som den är: styrkan är där
DESCRIBE = {"anfall": "KONVOJ MED TRUPPTRANSPORTER OCH TANKER UNDER ESKORT",
            "spaning": "LANDSTIGNINGSSTYRKA UNDER ESKORT", "foto": "FIENTLIGA FARTYG TILL ANKARS",
            "ssbn": "AMERIKANSK UBÅT AV TYP POLARIS"}
HOME_NM = 0.6               # kustområdena (7.1): så nära sin bas är en jagare eller patrullbåt som gått hem i hamn
HOME_FAR_NM = 30.0          # öppet hav: så långt utanför området styr den som går hem
# skarpa skott i ett annat av världens hav (V1): högst ett telegram per så lång tid (i fred och kris, i krig)
COMRADE_GONE_S = 1800           # så länge måste en båt i ett annat hav saknas innan staben säger att den inget vet (V3)
ELSEWHERE_GAP_S = {False: 3 * 3600, True: 6 * 3600}
ELSEWHERE_TEXT = {False: "FRÅN HUVUDSTABEN. SKARPA SKOTT HAR FALLIT I {area}. FIENDENS STRIDSKRAFTER ÄR PÅ SIN VAKT. "
                         "VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR.",
                  True: "FRÅN HUVUDSTABEN. VÅRA UBÅTAR ÄR I STRID I {area}."}
NEWS_KEPT = 50
ASSIGNABLE = ("anfall", "spaning", "foto")   # det staben ger som uppgift; resten (7.1: "ssbn") blir underrättelser
INTEL_SIGMA_NM = {**SIGMA_NM, "ssbn": 1.0}  # stabens fel i läget i en underrättelse (1σ)
TRANSIT_WORDS = {"ut": "UTGÅENDE", "in": "INGÅENDE"}   # vart fartyget på fast väg är på väg (`area.Transit.name`)
CONVOY_KN = {"anfall": (10.0, 12.0), "spaning": (13.0, 15.0)}
SHIPS = {                   # (sort, kolumn, rad); skapas nya för varje konvoj (`_ships`)
    "anfall": (("transport", -1, 0), ("tanker", 1, 0), ("transport", 0, 1), ("transport", 0, 2)),
    "spaning": (("transport", -1, 0), ("transport", 1, 0)),
}


def _ships(kind: str) -> tuple[ConvoyShip, ...]:
    """Konvojens fartyg, egna objekt (delade konstanter i en modultabell blir kopior när världen sparas,
    och då skulle sparfilen före och efter en inläsning skilja sig)."""
    return tuple(ConvoyShip(*s) for s in SHIPS[kind])

# telegrammen i fred och kris (7.8): inga fiender och inga anfall
PEACE_WORDS = (("LANDSTIGNINGSSTYRKA UNDER ESKORT", "AMERIKANSK ÖRLOGSSTYRKA MED JAGARE"),
               ("FIENTLIGA FARTYG", "AMERIKANSKA FARTYG"),
               ("ANFALL FÅR SKE FÖRST NÄR RAPPORTEN ÄR SÄND.", "ANFALL FÅR INTE SKE."),
               ("FARTYGEN FÅR ANGRIPAS.", "ANFALL FÅR INTE SKE."))


def _peaceful(text: str) -> str:
    for war, peace in PEACE_WORDS:
        text = text.replace(war, peace)
    return text


NAME = {"anfall": "konvoj", "spaning": "styrkan", "foto": "ankarplatsen", "ssbn": "polaris",
        "jagare": "jagarna", "jaktubåt": "jaktubåten", "följ": "målet", "bevakning": "posten",
        "frakt": "fraktfartyget", "linjen": "linjejagaren", "jagad": "förföljarna",
        "inspelning": "passagen", "första": "fartyget", "fyrar": "fyrplatsen", "råken": "råkplatsen",
        "spanaren": "konvojen", "avledning": "avledningsplatsen", "svansen": "skuggaren", "duell": "jaktrutan", "övningsduell": "mötesplatsen"}
UNTOLD = ("jagare", "jaktubåt")     # uppläggens jägare (9.1): staben säger inget om dem förrän de blir uppdrag (9.3–9.6)
PATROL = "patrol"           # i kön: ingen ny uppgift, fortsätt patrullera (ordern blir patrull)

# beredskapen (`area.Readiness`) och vad den styr
PATROL_CHECK_S = 10 * 60    # så ofta ses patrullerna över
PATROL_BASE = 1             # jagare som patrullerar området i lugn …
PATROL_MAX = 4              # … och högst, en till för varje `PATROL_STEP` i beredskapen
PATROL_STEP = 1.5
SEEN_GAP_S = 60 * 60        # att jägarna får oss höjer beredskapen högst så här ofta
PATROL_BOX_NM = 30.0        # varje patrull söker i en ruta så stor (sidan)
PATROL_KN = 15.0
AIR_GAP_S = 4 * 3600        # flyget kommer senast så här länge efter förra, delat med 1 + beredskapen
HUNT_FASTER = 0.5           # jaktgruppens spärrtid delas med 1 + detta · beredskapen …
HUNT_CLOSER = 0.15          # … och den kommer så mycket närmare per steg (högst 60 %)
# Fienden söker (M3b 3.11): jaktgruppen efter en pejling eller en sänkning söker i en växande ring kring platsen
SEARCH_BASE_S = 90 * 60     # så länge den söker (från att den sänts) i lugn …
SEARCH_PER_LEVEL_S = 60 * 60    # … och så mycket längre per steg i beredskapen
SEARCH_MAX_S = 6 * 3600
SEARCH_GROW_KN = 4.0        # ringen växer som en ubåt som smyger undan
# Långa eller täta sändningar från samma plats (RA5, `pejlplatsen.py`): någon håller till där. Ringen växer saktare och stannar kring
# platsen, och de söker längre (per steg i `pejlplatsen.weight`); den som gått därifrån är utanför den fortare än förut.
SPOT_GROW_KN = 2.0
SPOT_RING_NM = 8.0
SPOT_LONGER_S = 60 * 60
SPOT_SECOND_S = 20 * 60         # vid den tydligaste platsen kommer en andra grupp, så här långt efter den första
# Områdets jagare kan gå in så mycket fortare än ubåten när de hållit den länge utan att fälla
# (`DestroyerAI.overtake_kn`, `enemy.OVERTAKE_AFTER_S`; 12 kn räcker från dödzonen kring en djup ubåt, 0,4 nm på
# 280 m, till fällningen inom de 90 s utan kontakt). Av (None): med 12 kn gick 7–8 av 8 spel förlorade för båda
# botarna (3.11, `kalibrering/HISTORIK.md`); ett beslut för användaren.
OVERTAKE_KN: float | None = None
# Jakten går att undkomma (förlusterna, 2026-12-20; kaptenen: "det ska vara möjligt att undkomma"): områdets jagare
# (patrullerna och jaktgrupperna) bryter en jakt de inte kommer någon vart med och går hem (`DestroyerAI.give_up_s`,
# `patterns`). Förut följde en patrull båten i 15 kn i timmar och fällde var 4:e min när den kom ikapp, tills skrovet brast.
GIVE_UP_S = 30 * 60         # så länge en jagare har båten utan att komma in och fälla
PATTERNS = 6                # fällningar med skarpa i förrådet (9 bomber var)
PICKET_REST_S = 60 * 60     # en jagare på blockadlinjen som brutit går tillbaka till sin plats och fyller förrådet
# I fred (7.1, Clyde) fäller områdets jagare och patrullbåtar bara signalladdningar, och en sådan fällning för inte jakten
# framåt (`DestroyerAI._giving_up`): har de hållit båten nere så här länge utan att den gått upp bryter de. Förut låg en
# jaktgrupp över ja-boten på botten i Clyde i hela natten. Den fasta bevakningen tar upp jakter igen efter `PICKET_REST_S`.
PEACE_GIVE_UP_S = 2 * 3600
# I fred blir en jagare som hört ett skott skarp (`DestroyerAI`, roe "lethal") och förut var den det för gott: den fasta
# bevakningen fällde då skarpt mot de andra båtarna, som aldrig skjutit, långt efter att skytten kallats hem. En timme
# utan egna torpeder i vattnet går den som inte har någon båt tillbaka till signalladdningar (`_calm_down`).
PEACE_LETHAL_S = 60 * 60
NOTICE_AT = (1.5, 3.0)      # stabens telegram: ökad, stark (hysteres `NOTICE_HYST`)
NOTICE_HYST = 0.5
HELD_TEXT = ("FRÅN HUVUDSTABEN. {name} RAPPORTERAR KL {clock}: HÅLLS NERE AV JAGARE {at}. "
             "FIENDEN SIGNALERAR MED ÖVNINGSLADDNINGAR ATT UBÅTEN SKA GÅ UPP.")
FRIENDLY_TEXT = ("FRÅN HUVUDSTABEN. {name} (PROJEKT 641) PATRULLERAR {at} DE NÄRMASTE {hours} TIMMARNA. "
                 "SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR.")
# de andra spelarnas båtar (7.0): staben meddelar var och en när en annan av våra båtar gått in och när den lämnat
FRIEND_BOAT_TEXT = ("FRÅN HUVUDSTABEN. {name} HAR GÅTT IN I {area} OCH PATRULLERAR {at}. "
                    "SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR.")
FRIEND_BOAT_GONE = "FRÅN HUVUDSTABEN. {name} HAR LÄMNAT {area}."
# medbåtarna (M10.2, `medbatar.py`): ett telegram om allt nytt om dem, och aldrig utan att det står vem som för dem
STAFF_BOATS_HERE = "UNDER STABENS BEFÄL PATRULLERAR I {area}: {boats}. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR."
STAFF_BOATS_POST = "NY POST UNDER STABENS BEFÄL: {boats} {words}."
POST_TOLD_SIGMA_NM = 1.5            # så nära sin post är en medbåt, för plottet
STAFF_BOATS_GONE = "{names} UNDER STABENS BEFÄL HAR LÄMNAT {area}."
STAFF_BOATS_SILENT = "{names} UNDER STABENS BEFÄL HAR INTE SVARAT VID TVÅ SAMBANDSTILLFÄLLEN."
# och när en av dem rapporterat en kontakt (7.6 (g)): det båten sänt (`dispatch.SentReport`), aldrig sanningen
FRIEND_REPORT_TEXT = "FRÅN HUVUDSTABEN. {name} RAPPORTERAR KL {clock}: {what} {at}{motion}."
FRIEND_REPORT_MAX_S = 2 * 3600      # en äldre rapport förs inte vidare
FRIEND_CONTACT_MAX_S = 3600         # … inte heller en kontakt vars lösning var äldre än så när rapporten skrevs
FRIEND_REPORT_SIGMA_NM = 1.5        # läget i telegrammet, och så mycket osäkrare per timme som lösningen var gammal
FRIEND_REPORT_DRIFT_KN = 4.0
OWN_SUB_NEAR_NM = 5.0               # en rapporterad ubåt så nära en egen båt (eller 2σ) kan vara den: förs inte vidare
FRIEND_REPORT_WORDS = (("jagare", "JAGARE"), ("patrullbåt", "PATRULLBÅT"), ("ubåt", "UBÅT"),
                       ("tankfartyg", "TANKFARTYG"), ("transport", "TRANSPORTFARTYG"))    # klassningen → telegrammets ord
CONVOY_WORDS = ("KONVOJ", "TANKFARTYG", "TRANSPORTFARTYG", "JAGARE")
RHYTHM_N = 2                # pejlade vid så många sambandstider i rad: fienden väntar på oss vid nästa
RHYTHM_LEAD_S = 15 * 60     # flyget sätts in så långt före sambandstiden …
RHYTHM_SIGMA_NM = 6.0       # … och söker kring den senaste pejlplatsen så vitt
RHYTHM_SPAN_S = (10 * 60, 30 * 60)   # en pejling så långt före och efter sambandstiden räknas till den
RHYTHM_TEXT = ("FRÅN HUVUDSTABEN. FIENDENS FLYG SÖKER I {area} VID ERA SAMBANDSTIDER. "
               "SÄND LÄGESRAPPORTEN VID ETT TIDIGARE TILLFÄLLE.")
# krisens kalender (3.13): jagarna på blockadlinjen och stabens telegram
LINE_NAME = "blockadlinjen"     # på kortet, också medan den är karantänens
PICKET_PER_NM = 1 / 18.0    # en jagare per så här lång bit av linjen (minst en)
PICKET_HALF_NM = 2.0        # varje jagare patrullerar en ruta så här långt på var sida om linjen
PICKET_KN = 12.0
PICKET_LEASH_NM = 6.0       # och släpper en jakt så här långt från sin ruta
CRISIS_TEXT = {
    "linje": ("FRÅN HUVUDSTABEN. USA HAR GJORT KARANTÄNEN TILL BLOCKAD. BLOCKADLINJEN GÅR FRÅN {a} TILL {b}. "
              "JAGARE BEVAKAR LINJEN OCH STOPPAR ALLA FARTYG MOT KUBA."),
    "linje2": ("FRÅN HUVUDSTABEN. BLOCKADLINJEN HAR DRAGITS NÄRMARE KUBA. DEN GÅR NU FRÅN {a} TILL {b}. "
               "JAGARNA HAR GÅTT TILL DEN NYA LINJEN."),
    "vänd": ("FRÅN HUVUDSTABEN. MOSKVA HAR BEORDRAT ALLA SOVJETISKA HANDELSFARTYG PÅ VÄG MOT KUBA ATT VÄNDA. "
             "FARTYG SOM VÄNDER HEM I {area} ÄR EGNA."),
    "beredskap": ("FRÅN HUVUDSTABEN. FIENDENS STRIDSKRAFTER ÄR I HÖGSTA BEREDSKAP. FLER JAGARE OCH FLYG I {area} "
                  "FRÅN I KVÄLL, OCH JAKTGRUPPERNA KOMMER FORTARE EFTER EN PEJLING."),
    "styrka": ("FRÅN HUVUDSTABEN. HUVUDSTYRKAN FÖR LANDSTIGNINGEN PÅ KUBA HAR LÄMNAT SINA HAMNAR. "
               "DEN VÄNTAS GÅ GENOM {area} I NATT."),
}
# en båt gick upp på jagarnas signaler (B1)
CALM_TEXT = ("FRÅN HUVUDSTABEN. {name} GICK UPP TILL YTAN I {area} SEDAN FIENDENS JAGARE SIGNALERAT MED "
             "ÖVNINGSLADDNINGAR. INGEN SKÖT. LÄGET I OMRÅDET ÄR LUGNARE.")
NOTICES = (
    "FRÅN HUVUDSTABEN. UBÅTSJAKTVERKSAMHETEN I {area} HAR MINSKAT.",
    "FRÅN HUVUDSTABEN. ÖKAD UBÅTSJAKTVERKSAMHET I {area}: FLYG OCH JAGARE SÖKER EFTER UBÅTAR.",
    "FRÅN HUVUDSTABEN. STARK UBÅTSJAKTVERKSAMHET I {area}. FIENDEN HAR FÖRSTÄRKT MED FLER JAGARE "
    "OCH FLYG. SÄND BARA DET NÖDVÄNDIGA.",
)

ICE_NOTICES = (             # under isen (7.2): jaktubåtarna, inga jagare eller flyg
    "FRÅN HUVUDSTABEN. DEN AMERIKANSKA UBÅTSVERKSAMHETEN I {area} HAR MINSKAT.",
    "FRÅN HUVUDSTABEN. ÖKAD AMERIKANSK UBÅTSVERKSAMHET I {area}: UBÅTAR SÖKER UNDER ISEN.",
    "FRÅN HUVUDSTABEN. STARK AMERIKANSK UBÅTSVERKSAMHET I {area}. FIENDEN LEDER SINA UBÅTAR TILL VARJE "
    "PEJLING. SÄND BARA DET NÖDVÄNDIGA.",
)
SUB_SEARCH_MARGIN_NM = 1.0  # under isen: jaktubåten söker i en ruta så här mycket större än fixets osäkerhet (1σ)


@dataclass
class SubSearch:
    """En jaktubåt som fienden lett till en pejling eller sänkning under isen (7.2): den söker i rutan `box` till
    `until` och går sedan tillbaka till sin egen ruta `home`."""
    ai: PatrolSSN
    home: tuple[float, float, float, float]
    until: int
    since: int = -10**9                 # när den leddes hit (RA5: den andra kommer tidigast `SPOT_SECOND_S` efter)
    boat: str | None = None             # som `HunterGroup.boat` och `longer`
    longer: int = 0


def _searching(out: list, boat: str | None, spot: int) -> list:
    """Vilka av sökningarna (den nyaste sist) flyttar till pejlingen? Den som redan söker båten, annars den nyaste; är platsen
    tydlig (RA5) alla som söker båten. En annan båts sökning får vara i fred när det finns en att välja."""
    own = [s for s in out if s.boat == boat]
    return own if spot and own else (own or out)[-1:]


def _extend(g: HunterGroup | SubSearch, until: int, spot: int, boat: str | None) -> None:
    """Sökningen fortsätter till `until`. Söker den nu en annan båt räknas tiden den förras tydliga plats gav (RA5) bort."""
    if g.boat != boat:
        g.until, g.boat, g.longer = g.until - g.longer, boat, 0
    if until >= g.until:
        g.until, g.longer = until, SPOT_LONGER_S * spot


@dataclass(frozen=True)
class Notice:
    """Ett telegram från staben utan uppgift (beredskapen): bara text."""
    text: str


@dataclass(frozen=True)
class ElsewhereNews:
    """Skarpa skott i ett annat av världens hav (V1), utan båtens namn: bara text, och det nyaste ersätter det förra."""
    text: str


@dataclass(frozen=True)
class StaffWarning:
    """Stabens varning till en båt (3.10, fienden har lärt sig sambandstiderna): bara text, och den byter inte
    beredskapens telegram (`Notice`) i kön."""
    text: str


@dataclass
class Rhythm:
    """Det fienden vet om en båts sambandstider (sanning, 3.10): pejlingar vid sambandstiderna i rad och var den
    senaste var. `n` ≥ `RHYTHM_N`: flyget väntar på båten vid nästa."""
    n: int = 0
    heard: list[int] = field(default_factory=list)      # pejlade sändningar (tid), sedan förra sambandstiden
    datum: tuple[float, float] | None = None
    warned: bool = False


@dataclass(frozen=True)
class FriendlySub:
    """B-36 har gått in i området (3.12): staben säger var den patrullerar (rutans mitt, med rutans storlek som
    osäkerhet) och hur länge. Texten skrivs när radion tar emot den; ingen text om den inte är kvar."""
    vessel_id: str


@dataclass(frozen=True)
class FriendlyBoat:
    """En annan spelares båt (7.0): `present` när den gått in i området (staben säger var den patrullerar, ur sin
    egen bild av båten, `_staff_picture`, aldrig dess faktiska läge), annars att den lämnat området."""
    boat_id: str
    present: bool = True


@dataclass(frozen=True)
class StaffBoats:
    """Det nya om medbåtarna sedan båten senast hörde något (M10.2): de som gått in, lämnat området, och tystnat (båtarnas id)."""
    here: tuple[str, ...] = ()
    gone: tuple[str, ...] = ()
    silent: tuple[str, ...] = ()
    posts: tuple[str, ...] = ()         # … och de som fått en ny post (rutornas uppdelning)


@dataclass(frozen=True)
class FriendReport:
    """En annan spelares båt har rapporterat en kontakt eller en konvoj (7.6 (g)): det den sände, med dess eget fel.
    Staben för det vidare till de båtar som vet att den är i området."""
    boat_id: str
    t: int
    what: str
    x: float
    y: float
    course: float | None = None
    speed: float | None = None
    sigma: float = FRIEND_REPORT_SIGMA_NM


@dataclass(frozen=True)
class CrisisNews:
    """Stabens telegram om en händelse i krisens kalender (3.13). `line` för blockadlinjen (ändarna räknas från stabens
    bild av vårt läge när radion tar emot telegrammet); `moved`: linjen har flyttats."""
    kind: str
    line: tuple[float, float, float, float] | None = None
    moved: bool = False
    text: str = ""              # områdets egen text (`area.Crisis.text`, 7.4); tomt: `CRISIS_TEXT`


@dataclass(frozen=True)
class Intel:
    """En underrättelse (3.8): rörelsen `n` (Task.n) går förbi utom räckhåll för båten. Texten skrivs när radion
    tar emot den, med läget då."""
    n: int


@dataclass(frozen=True)
class Transfer:
    """Ordern till ett annat område (7.7, `sim/overfart.py`): grannen `area`, målet `final` (samma, eller längre bort på
    vägen), och om kaptenen begärt det."""
    area: str
    final: str
    asked: bool = False


@dataclass(frozen=True)
class AreaReply:
    """Stabens nej på kaptenens begäran om ett nytt område (7.7)."""
    text: str


AT_BOAT = (HUNTED, TAIL)        # läggs ut vid båten: nåbara också när tillfället missades (`_missed`)


@dataclass
class Assignment:
    """Stabens order till en båt (sanning: staben här är krigsskådeplatsens, inte `headquarters.py`)."""
    boat_id: str
    task: Task | None = None        # det staben gett båten och som inte är avgjort
    n: int = 0                      # uppgifternas nummer för båten (telegrammet)
    told_t: int | None = None       # när radion tog emot den
    rested_s: int = 0               # så länge har båten vilat sedan dess, för fristen (L8, `vilan.py`)
    queue: list[Any] = field(default_factory=list)     # Task eller "recall": sänds vid nästa tillfälle
    next_at: int | None = None
    slot: int | None = None         # sambandstillfället som uppgiften i kön väntar på (`_staff`)
    given: list[int] = field(default_factory=list)     # rörelserna båten haft (Task.n)
    done: list[dict] = field(default_factory=list)
    recall_queued: bool = False
    recalled: bool = False
    free: bool = False              # uppgiften är avgjord och ordern säger det inte än
    # stabens bild av båtens läge (x, y, σ nm, tid): där den började, sedan det båten rapporterat
    known: tuple[float, float, float, int] | None = None
    told_of: list[int] = field(default_factory=list)   # rörelserna båten fått en underrättelse om (Task.n)
    subs_told: list[str] = field(default_factory=list) # B-36 som staben meddelat båten (fartygets id, 3.12)
    posts_told: dict[str, int] = field(default_factory=dict)    # medbåtens id → när hon fick posten båten hört om (M10.3)
    boats_told: list[str] = field(default_factory=list)  # de andra spelarnas båtar staben meddelat (båtens id, 7.0)
    asked: str | None = None        # området kaptenen begärt och staben inte svarat om (7.7)
    transfer: str | None = None     # området staben skickat båten till (ordern kan ligga i kön)
    used: int = 0                   # torpederna som gått åt före det här området (7.7)
    bound: str | None = None        # målet längre bort: ordern vidare ges i nästa område
    requested: bool = False         # kaptenen har begärt resan: passen på vägen spelas (V4), annars räknar starpom ut dem
    stands: bool = False            # hemkallelsen eller ordern vidare gällde redan vid inträdet: telegrammen genast (`standing_orders`)
    entry: bool = False             # har gått in och ska få sin första uppgift (9.2, `_entry_task`)
    # uppdragen (9.2, `uppdrag.py`): slaget kaptenen begärt ("" vilket som helst), det förra slaget, tiden på posten
    asked_task: str | None = None
    last: str = ""
    post_s: int = 0                 # … eller sedan någon hade båten (9.3, jagad)
    had: bool = False               # jagad: har de haft den sedan ordern?
    # det båten fått veta om båtarna i de andra haven (V3): namnet → [havet, målet eller None]. None: inget än
    comrades: dict[str, list] | None = None
    deeds_n: int = 0                # så många av havets bragder är sagda (KM1, `kamrater.py`), och telegrammen om dem det senaste dygnet
    deeds_t: list[int] = field(default_factory=list)
    asked_now: bool = False         # … på en inbjudan (BK1): svaret genast
    hurry: bool = False             # kön sänds genast på långvåg (KM2: ordern efter frågan)
    ice_told_t: int = -10**9        # då platsen i ordern om råken senast prövades mot båtens läge (9.5)
    first: bool = False             # uppgiften är det första uppdraget (FU1, `forsta.py`): staben svarar på rapporten
    quiet_t: int = -1               # då avgjordes senast en uppgift där rapporten har ett eget svar (`svaret.QUIET`)
    unheard: bool = False           # tillfället gick förbi utan att båten hörde ordern: inget nytt anfall förrän den hört något (UT6)


@dataclass
class WorldTheatre(TaskingMixin, ComradesMixin, PictureMixin, EvidenceMixin, Theatre):
    """Krigsskådeplatsen som motor för ett område (se modulens text). `tasks` är rörelserna i havet."""
    adef: AreaDef | None = None
    calendar: Calendar = field(default_factory=Calendar)
    assignments: dict[str, Assignment] = field(default_factory=dict)
    _torpedoes: dict[str, list[str]] = field(default_factory=dict)   # båtens id → dess torpeder
    readiness: Readiness = field(default_factory=Readiness)
    patrols: list[HunterGroup] = field(default_factory=list)
    notice: int = 0                     # stabens senaste telegram om beredskapen (index i NOTICES)
    _aware: set = field(default_factory=set)        # jägare som har en båt (fartygets id)
    _patrol_n: int = 0
    _seen_t: int = -10**9
    _sunk_n: int = 0
    fleet: FishingFleet = field(default_factory=FishingFleet)     # fiskebåtarna efter kalendern (3.9)
    report_windows: tuple[int, ...] = ()        # sambandstiderna med lägesrapport (3.10)
    rhythm: dict[str, Rhythm] = field(default_factory=dict)       # båtens id → det fienden vet om tiderna
    fixes: dict[str, list[Fix]] = field(default_factory=dict)     # båtens id → nätets fix de senaste timmarna (RA5)
    _rhythm_i: int = 0                          # nästa sambandstid som inte prövats
    _sunk_search: list = field(default_factory=list)    # sänkningar (x, y) som jaktgruppen ska söka kring (3.11)
    subs: SubFleet = field(default_factory=SubFleet)    # ubåtarna efter kalendern (3.12)
    at_war: bool = False                        # scenariots `at_war` (varld.py sätter båda); fred: jaktubåten skjuter
                                                # bara om den hört oss skjuta
    pickets: list[HunterGroup] = field(default_factory=list)    # jagarna på blockadlinjen (3.13)
    line: tuple[float, float, float, float] | None = None       # blockadlinjen nu
    crisis_log: list[tuple[int, str]] = field(default_factory=list)   # krisens händelser som skett (tid, namn)
    entered: list[str] = field(default_factory=list)    # båtarna som varit i havet (id; de lediga har inte det, 7.0)
    _transit_of: dict[int, str] = field(default_factory=dict)   # rörelsens nummer → vägen (`area.Transit.name`, 7.1)
    _shot_t: int = -10**9                       # senast en båts torped var i vattnet (`_calm_down`)
    sub_searches: list[SubSearch] = field(default_factory=list)  # jaktubåtarna som söker under isen (7.2)
    guests: list[HunterGroup] = field(default_factory=list)      # jagarna i världens upplägg (9.1): går hem som de andra
    arrivals: dict[str, dict] = field(default_factory=dict)      # båtens id → packningen (`overfart.resolve`, 7.7)
    _asked_n: int = 0                           # så många begäran om nytt område har staben läst
    _relayed: int = 0                           # så många av båtarnas rapporter har staben läst (`_relay`, 7.6)
    buoys: BuoySearch = field(default_factory=BuoySearch)        # flygets bojfält medan det söker (D1)
    # världens läge ur lobbyn (V1, `world_state`): nyheterna från andra hav som lästs, havet som nästa telegram gäller (det
    # väntar på sin tid) och när det förra kom, och om världen snart är slut (alla båtar kallas hem)
    news_read: list[str] = field(default_factory=list)
    news_held: str | None = None
    news_t: int = -10**9
    world_ending: bool = False
    soviet_turned: bool = False     # Moskva hade beordrat fartygen att vända innan havet började (`already`)
    names_away: list[str] = field(default_factory=list)     # båtarna i världens andra hav och på väg mellan dem (V2)
    # … och var de är (V3, världskartan): [namnet, havet, målet eller None]. `comrades_gone`: namnet → när staben senast
    # hörde talas om en båt som inte står där längre
    comrades: list[list] = field(default_factory=list)
    comrades_gone: dict[str, int] = field(default_factory=dict)
    # bragderna (KM1, `kamrater.py`): havets egna och de andra havens, sänkta fartyg som setts, sänkningar som båten inte rapporterat
    # ([båten, fartyget, tiden]), rapporterna som lästs för dem, och förlorade båtar som staben märkt att den inte hör av
    deeds: list[Deed] = field(default_factory=list)
    deed_ships: list[str] = field(default_factory=list)
    unreported: list[list] = field(default_factory=list)
    unsaid: list[list] = field(default_factory=list)    # lösta uppdrag som båten inte rapporterat efter: [båten, när det löstes]
    _deeds_read: int = 0
    silent: list[str] = field(default_factory=list)
    # uppdragen (9.2, `uppdrag.py`), per båt-id: senaste upplägget, och när båten senast hade en kontakt eller ett uppdrag
    setup_t: dict[str, int] = field(default_factory=dict)
    record_t: int = -10**9      # när staben senast lät en Polarisbåt lägga ut för ett uppdrags skull (9.4)
    quiet_t: dict[str, int] = field(default_factory=dict)
    trader_n: int = 0
    pairs: list[Pair] = field(default_factory=list)     # de gemensamma uppdragen (KM2, `samarbete.py`)
    _coop_read: int = 0                         # så många svar på dem har staben läst
    companies: list[Company] = field(default_factory=list)      # de som valt att segla ihop (BK2, `paret.py`)
    _company_read: int = 0                      # så många svar är lästa för dem
    followups: list[FollowUp] = field(default_factory=list)      # det staben gjort av rapporterna (RA1, RA2, `svaret.py`)
    _answers_read: int = 0                      # så många rapporter har staben läst för det
    _signals_read: int = 0                      # så många av kaptenernas signaler (KM3) har staben läst
    _task_asked_n: int = 0                      # så många begäran om uppdrag har staben läst
    picture: Picture = field(default_factory=Picture)           # lägesbilden (RA3, `lagesbilden.py`)
    evidence: Evidence = field(default_factory=Evidence)        # bilderna och banden (RA4, `bevis.py`)

    @property
    def under_ice(self) -> bool:
        """Området ligger under packisen (7.2, `AreaDef.ice`): inga jagare eller flyg, jaktubåtarna söker."""
        return self.adef is not None and self.adef.ice is not None

    # ------------------------------------------------------------------ rörelserna
    def populate(self, world: World) -> None:
        """Det kalendern lagt ut före start (det som redan är på väg), framräknat till nu."""
        self._spawn_due(world)

    def _spawn_due(self, world: World) -> None:
        for ev in self.calendar.due(world.time):
            if ev.kind == "fiske":
                self.fleet.sail(world, ev, next(g for g in self.adef.grounds if g.name == ev.where))
            elif ev.kind == "kris":
                self._crisis(world, ev, next(c for c in self.adef.crisis if c.name == ev.where))
            elif ev.kind == "ubåt":
                sp = next(p for p in self.adef.subs if p.name == ev.where)
                self.subs.enter(world, ev, sp)
            elif ev.kind == "transit":
                self._transit(world, ev, next(tr for tr in self.adef.transits if tr.name == ev.where))
            elif ev.kind == "foto":
                a = next(a for a in self.adef.anchorages if a.name == ev.where)
                if ev.t + ev.stay_s > world.time:
                    self._anchor(world, ev, a.at)
            else:
                r = next(r for r in self.adef.routes if r.name == ev.where)
                self._depart(world, ev, r)

    def _depart(self, world: World, ev: Event, route) -> None:
        if not self.at_war and ev.kind == "anfall":     # fred och kris (7.8): örlogsstyrkor som övar, inga konvojer
            ev = dataclasses.replace(ev, kind="spaning")
        rng = random.Random(ev.seed)
        base = bearing_to(*route.start, *route.end) + rng.uniform(-5.0, 5.0)
        ux, uy = math.sin(math.radians(base)), math.cos(math.radians(base))
        side = rng.gauss(0.0, route.side_nm)
        speed = rng.uniform(*CONVOY_KN[ev.kind])
        run = speed * max(0, world.time - ev.t) / 3600.0      # så långt den hunnit
        cx = route.start[0] + side * uy + run * ux
        cy = route.start[1] - side * ux + run * uy
        if run > DEPART_RUN_NM and not self._inside(cx, cy, OUT_NM):
            return                                           # redan förbi och ute (en ny avgång går alltid)
        n = len(self.tasks) + 1
        before = (len(world.contacts), len(world.ais), len(world.spawners))
        convoy = make_convoy(world, ConvoyDef(start=(cx, cy), base_course=base, speed=speed,
                                              ships=_ships(ev.kind)), rng, prefix=f"U{n}K")
        for ai in make_escorts(world, convoy, rng, prefix=f"U{n}E"):
            ai.overtake_kn = OVERTAKE_KN
            ai.roe = self._roe()
        self.tasks.append(Task(n, ev.kind, f"{NAME[ev.kind]} {n}", world.time, list(convoy.vessels),
                               world.contacts[before[0]:], world.ais[before[1]:],
                               world.spawners[before[2]:]))

    def _anchor(self, world: World, ev: Event, at: tuple[float, float]) -> None:
        rng = random.Random(ev.seed)
        n = len(self.tasks) + 1
        ax, ay = at
        targets = []
        for i in range(3):
            v = Vessel(f"U{n}A{i + 1}", "moored",
                       ShipState(x=ax + rng.uniform(-0.3, 0.3), y=ay + rng.uniform(-0.3, 0.3),
                                 course=rng.uniform(0, 360), speed=0.0), side="enemy")
            targets.append(v)
            world.contacts.append(v)
        g = Vessel(f"U{n}G1", "destroyer",
                   ShipState(x=ax + 1.5, y=ay, course=0.0, speed=10.0, turn_rate=2.0, accel=0.3,
                             max_speed=32), side="enemy", has_radar=True)
        h = 2.5
        guard = DestroyerAI(g, random.Random(rng.random()), area=self.area, patrol_speed=10.0,
                            leash_nm=4.0, box=(ax - h, ay - h, ax + h, ay + h))
        self.anchor_rules(guard)
        world.contacts.append(g)
        world.ais.append(guard)
        task = Task(n, "foto", f"{NAME['foto']} {n}", world.time, targets, targets + [g], [guard], [])
        task.t_done = ev.t + ev.stay_s          # då lättar de (rörelsen är slut)
        self.tasks.append(task)

    def _transit(self, world: World, ev: Event, tr) -> None:
        """Ett fartyg på fast väg (7.1, `area.Transit`): från vägens början, går genast (`clyde.TransitAI`)."""
        from .clyde import TransitAI
        n = len(self.tasks) + 1
        (x0, y0), (x1, y1) = tr.route[0], tr.route[1]
        v = Vessel(f"U{n}P1", tr.kind, ShipState(x=x0, y=y0, course=bearing_to(x0, y0, x1, y1), speed=0.0,
                                                 turn_rate=1.5, accel=0.05, max_speed=16),
                   side="enemy", has_radar=True)
        ai = TransitAI(v, tr.route, ev.t, speed=tr.speed_kn, slow_legs=tr.slow_legs, slow_speed=tr.slow_kn,
                       moor=tr.moor)
        world.contacts.append(v)
        world.ais.append(ai)
        task = Task(n, tr.kind, f"{NAME[tr.kind]} {n}", world.time, [v], [v], [ai], [])
        task.t_done = None
        self.tasks.append(task)
        self._transit_of[n] = tr.name

    def _give_up_s(self) -> int:
        """Så länge områdets jagare håller en båt innan de bryter: i krig utan att komma in och fälla, i fred utan att
        båten gått upp (`PEACE_GIVE_UP_S`)."""
        return GIVE_UP_S if self.at_war else PEACE_GIVE_UP_S

    def _guard_boats(self, world: World) -> list:
        """Den fasta bevakningens båtar (7.1, `area.GuardDef`, `harbor.HarborDefense`)."""
        return [b for sp in world.spawners if isinstance(sp, HarborDefense) for b in sp.boats]

    def anchor_rules(self, ai: DestroyerAI) -> None:
        """… och för ankarplatsens vakt: den lyssnar bara tills den söker, och bryter inte (kopplet håller den där)."""
        ai.roe = self._roe()
        ai.quiet_patrol = True
        ai.overtake_kn = OVERTAKE_KN

    def world_rules(self, ai: DestroyerAI) -> None:
        """Världens regler för en jagare eller patrullbåt som jagar i området: insatsreglerna, och när den bryter."""
        ai.roe = self._roe()
        ai.overtake_kn = OVERTAKE_KN
        ai.give_up_s, ai.patterns = self._give_up_s(), PATTERNS
        if not self.at_war:
            ai.practice_counts = False   # fred: signalladdningar för inte jakten framåt

    def adopt_guard(self, world: World) -> None:
        """Den fasta bevakningen i världen (7.1): bryter en jakt som de andra jagarna och tar upp nya efter en vila
        (`_broken_off`); i scenarierna har den inga sådana gränser."""
        for b in self._guard_boats(world):
            b.give_up_s, b.patterns = self._give_up_s(), PATTERNS
            if self.at_war:
                b.roe = self._roe()
            else:
                b.practice_counts = False   # fred: signalladdningar för inte jakten framåt

    def _gone_home(self, world: World, g: HunterGroup) -> bool:
        """En grupp som går hem tas ur världen när ingen båt är nära, eller (kustområdena, 7.1) när den är framme vid
        sin bas: där ligger den i hamn (förut låg de kvar vid basen i inloppet så länge en båt var inom 15 nm). I öppet hav
        (`PatrolDef.harbor` falskt, 7.4) finns ingen hamn: där avgör bara avståndet."""
        if not self._near_any(world, g.vessels, []):
            return True
        pd = self.adef.patrol if self.adef is not None else None
        if pd is None or not pd.bases or not pd.harbor:
            return False
        return all(v.sunk or min(distance(v.state.x, v.state.y, *b) for b in pd.bases) < HOME_NM for v in g.vessels)

    def _roe(self) -> str:
        """Insatsreglerna för områdets jagare och patrullbåtar: skarpt i krig, i fred signalladdningar (skarpt först
        om vi skjuter, `enemy.DestroyerAI`)."""
        return "lethal" if self.at_war else "signal"

    def _home_box(self, ai) -> tuple[float, float, float, float]:
        """Dit en jagare eller patrullbåt som går hem styr: områdets närmaste bas (7.1), i öppet hav
        `HOME_FAR_NM` förbi den (`PatrolDef.harbor` falskt, 7.4), annars långt bort åt nordost."""
        pd = self.adef.patrol if self.adef is not None else None
        if pd is not None and pd.bases:
            s = ai.vessel.state
            bx, by = min(pd.bases, key=lambda b: distance(s.x, s.y, *b))
            if not pd.harbor:       # rakt ut från kartkanten, åt basens håll
                ex, ey = min(max(bx, 0.0), self.area), min(max(by, 0.0), self.area)
                d = distance(ex, ey, bx, by) or 1.0
                bx, by = bx + HOME_FAR_NM * (bx - ex) / d, by + HOME_FAR_NM * (by - ey) / d
            return (bx - 0.3, by - 0.3, bx + 0.3, by + 0.3)
        far = self.area + HOME_FAR_NM
        return (far, far, far + 1, far + 1)

    # ------------------------------------------------------------------ krisens kalender
    def _crisis(self, world: World, ev: Event, c: Crisis) -> None:
        """En händelse i krisens kalender (3.13): havet ändras, och staben säger det till alla båtar."""
        self.crisis_log.append((world.time, c.name))
        world.mission.setdefault("crisis", []).append(c.name)
        news: CrisisNews | None = None
        if c.kind == "linje":
            moved = self.line is not None and self.line != c.line
            self._draw_line(world, c.line, ev.seed)
            news = CrisisNews("linje", c.line, moved, c.text)
        elif c.kind == "vänd":
            world.mission["crisis_turned"] = world.mission.get("crisis_turned", 0) + turn_soviet(world)
            news = CrisisNews("vänd")
        elif c.kind == "beredskap":
            self._raise_notice(self.readiness.raise_floor(world.time, c.level))
            news = CrisisNews("beredskap", text=c.text)
        elif c.kind == "styrka":
            r = next(r for r in self.adef.routes if r.name == c.route)
            self._depart(world, Event(ev.t, "spaning", r.name, ev.seed), r)
            news = CrisisNews("styrka", text=c.text)
        for b in world.all_boats:                   # också de som vilar: telegrammet väntar på dem
            if news is not None and not b.sunk:
                self.assignment(b).queue.append(news)

    def _raise_notice(self, level: float) -> None:
        """Stabens telegram om beredskapen: krisens händelse säger det, ingen `Notice` till."""
        while self.notice + 1 < len(NOTICES) and level >= NOTICE_AT[self.notice]:
            self.notice += 1

    def crisis_event(self, world: World, c: Crisis, t: int, seed: float) -> None:
        """En händelse ur epokens kalender (7.8, `epok.Epoch.step`): som krisens kalender i ett hav utan epok."""
        self._crisis(world, Event(t, "kris", c.name, seed), c)

    def already(self, world: World, name: str, c: Crisis | None = None, seed: float = 0.0) -> None:
        """Det som skett innan ett hav med epok börjar mitt i krisen eller kriget (`epok.Epoch.open`, K1, V2): läget själv
        (beredskapens golv), eller en av dess händelser `c`: linjens jagare är på plats och beredskapen höjd; styrkor som gått
        in och fartyg som vänt är borta sedan länge. Inga telegram: ordern säger det, och linjen står på kortet (`line_mark`)."""
        self.crisis_log.append((world.time, name))
        world.mission.setdefault("crisis", []).append(name)
        if c is None:
            self.readiness.raise_floor(world.time, CRISIS_FLOOR)
        elif c.kind == "linje":
            self._draw_line(world, c.line, seed, in_place=True)
        elif c.kind == "vänd":
            self.soviet_turned = True               # trafiken läggs ut efteråt (`world_patrol_room`)
        elif c.kind == "beredskap":
            self._raise_notice(self.readiness.raise_floor(world.time, c.level))

    def line_mark(self, now: int) -> tuple | None:
        """Blockad- eller karantänlinjen på kortet: (namn, mitten x, y, osäkerheten, tiden), som telegrammet ger den."""
        if self.line is None:
            return None
        x0, y0, x1, y1 = self.line
        return (LINE_NAME, (x0 + x1) / 2, (y0 + y1) / 2, distance(x0, y0, x1, y1) / 2, now)

    def new_phase(self, world: World, phase: str, text: str) -> None:
        """Världens epok går över i kris eller krig (7.8): beredskapen, i krig fiendens order (skarpt, och jakterna och
        jaktubåtarna efter krigets regler), och stabens telegram till alla båtar, också de som vilar."""
        self.crisis_log.append((world.time, phase))
        world.mission.setdefault("crisis", []).append(phase)
        self.readiness.lower_floor(CRISIS_FLOOR)        # krigets beredskap är dess egen, inte den svarta lördagens (E3)
        self.readiness.raise_floor(world.time, CRISIS_FLOOR)
        if phase == AGREEMENT:
            self.stand_down(world)
        if phase == WAR:
            self.at_war = True
            # en jagare som håller B-36 nere fortsätter med signalladdningar (som i ett krigshav) och får krigets regler
            # när den släpper den, inte dem den hade i fred
            for h in self.subs.holds:
                h.roe = self._roe()
            holding = {id(h.dd) for h in self.subs.holds}
            for ai in world.ais:
                if isinstance(ai, DestroyerAI):
                    ai.practice_counts = True
                    if id(ai) not in holding:
                        ai.roe = self._roe()
                    if ai.give_up_s is not None:
                        ai.give_up_s = self._give_up_s()
        for b in world.all_boats:
            if not b.sunk:
                a = self.assignment(b)
                a.queue = [i for i in a.queue if not (isinstance(i, CrisisNews) and i.kind in ("dag", WARNING, *LAGEN))]
                a.queue.insert(0 if phase == WAR else len(a.queue), CrisisNews(phase, text=text))       # kriget läses först
                if phase == AGREEMENT:
                    self._world_ends(a)

    # ------------------------------------------------------------------ krisen dag för dag (E3, `krisdagar.py`)
    def crisis_day(self, world: World, floor: float | None, text: str | None, kind: str = "dag", drop: tuple[str, ...] = ()) -> None:
        """En av krisens dagar: beredskapen, och telegrammet i kön till alla båtar. Bara den nyaste dagens står där, och den säger
        det om beredskapen (ingen `Notice` till). `floor` None: läget hårdnar (UT7, `kind`
        `WARNING`), men fiendens beredskap är dagens. `drop`: slag som också går ur kön (`krisdagar.step`)."""
        if floor is not None:
            self._raise_notice(self.readiness.raise_floor(world.time, floor))
        old, news = ((kind, *drop), [CrisisNews(kind, text=text)]) if text is not None else (drop, [])
        for b in world.all_boats:
            if not b.sunk:
                a = self.assignment(b)
                a.queue = [i for i in a.queue if not (isinstance(i, CrisisNews) and i.kind in old)] + news

    def stand_down(self, world: World) -> None:
        """Krisen är löst: fiendens beredskap sjunker, och staben kallar hem alla båtar (`_world_ends`)."""
        self.readiness.lower_floor(0.0)
        self.readiness.calm(world.time)
        self.world_ending = True

    def urgent(self, world: World, boat, reach: bool = True) -> list[RadioMessage]:
        """Vändpunkten, kriget (`reach`: när antennen eller flytkabeln når upp, annars väntar det på nästa sambandstid, UT7) eller överenskommelsen, att en övning är slut (ÖT) och det gemensamma uppdragets order och rapporter (KM2) sänds genast på långvåg till alla båtar i havet i samma stund
        (`stations/passage.py`), med hemkallelsen om den hör till; resten av kön väntar på sambandstillfället."""
        a = self.assignment(boat)
        if not reach and any(isinstance(i, CrisisNews) and i.kind == WAR for i in a.queue):
            return []                               # inget annat får avslöja kriget före telegrammet om det (en inställd övning, UT7)
        if a.hurry:
            a.hurry = False
            return self.deliver(world, boat)
        p = self._pair_of(boat.id)
        turned = [i for i in a.queue if isinstance(i, CrisisNews) and i.kind in (WAR, AGREEMENT)
                  or isinstance(i, (TaskReply, FollowWord, ConfirmAsk, CompanyWord)) and i.urgent
                  or isinstance(i, FriendReport) and p is not None and p.state == "pågår" and i.boat_id == p.mate(boat.id)]
        if not turned:
            return []
        now = turned + ["recall"] * ("recall" in a.queue and any(isinstance(i, CrisisNews) for i in turned))
        a.queue = [i for i in a.queue if i not in now]
        if "recall" in now:
            self._recalled(world, boat, a)
        out = [(i, m) for i in now if (m := self._text(world, boat, a, i)) is not None]
        if out:
            a.unheard = False                       # nu hör den staben
        if any(isinstance(i, ConfirmAsk) for i, _ in out):
            self._confirm_heard(world, boat)
        for i, _ in out:
            if isinstance(i, CompanyWord):
                self._company_heard(world, boat, i)
        return [m for _, m in out]

    def world_state(self, world: World, state: dict[str, Any]) -> bool:
        """Världens läge ur lobbyn (V1, `server/varldslaget.py`; genom `net.Room.world_state`, i rummets journal): krisen och
        kriget (`Epoch.follow`), skotten i de andra haven, och hemkallelsen när världen snart är slut. Sant om havet
        ändrades; samma läge en gång till gör inget."""
        ep = world.epoch
        if ep is None or not ep.led:
            return False
        phase = ep.phase
        changed = ep.follow(world, self, state)
        for item in state["nyheter"]:
            if item["id"] in self.news_read:
                continue
            self.news_read = [*self.news_read, item["id"]][-NEWS_KEPT:]
            changed = True
            if item["hav"] != ep.key:
                self.readiness.hear(world.time)
                if ep.phase == phase:           # telegrammet om krisen eller kriget säger det annars
                    self.news_held = item["hav"]
        self._tell_elsewhere(world)
        if state["slut_nara"] and not self.world_ending:
            self.world_ending = changed = True
        if (names := list(state.get("namn") or ())) != self.names_away:
            self.names_away, changed = names, True
        if (boats := [list(b) for b in state.get("kamrater") or ()]) != self.comrades:
            now = {b[0] for b in boats}
            self.comrades_gone = {n: t for n, t in self.comrades_gone.items() if n not in now} | \
                {b[0]: world.time for b in self.comrades if b[0] not in now}
            self.comrades, changed = boats, True
        changed = self.hear_deeds(world, state.get("bragder") or []) or changed
        return changed

    # ------------------------------------------------------------------ båtarna i de andra haven (V3, `world_map.py`)
    def _here(self, world: World, boat) -> list[str]:
        """Namnen på de andra spelarnas båtar i det här havet (inte medbåtarna: världskartan är kaptenernas)."""
        return sorted(boat_name(b) for b in self._friend_boats(world) if b != boat.id and not is_staff(world, b))

    def order_word(self, world: World, boat) -> FleetWord:
        """Det ordern vid inträdet säger om världen: läget och alla våra andra båtar."""
        here = [FleetBoat(n, self.adef.key) for n in self._here(world, boat)]
        names = {b.name for b in here} | {boat_name(boat.id)}
        away = [FleetBoat(*b) for b in self.comrades if b[0] not in names]
        return FleetWord(world.epoch.phase if world.epoch is not None else None, (*here, *away))

    def _comrades_message(self, world: World, boat, a: Assignment) -> RadioMessage | None:
        """Det nya om båtarna i de andra haven sedan båten senast hörde något: ett telegram, högst ett per tillfälle. En båt som
        kommit hit eller gått härifrån har ett eget (`FriendlyBoat`); det här säger vart den gick. En som ingen vet något
        om nämns först när staben inte hört av den på `COMRADE_GONE_S`: mellan två hav kan den saknas ett ögonblick."""
        if world.epoch is None or not world.epoch.led:
            return None
        told, here = self._comrades_told(a), {*self._here(world, boat), boat_name(boat.id)}
        now = {b[0]: FleetBoat(*b) for b in self.comrades if b[0] not in here}
        new = tuple(b for n, b in now.items() if told.get(n) != [b.area, b.to])
        unheard = {boat_name(b) for b in self.unheard_boats(world)} | {d.boat for d in self.deeds[a.deeds_n:] if d.what == SILENT}
        gone = tuple(n for n in told if n not in now and n not in here and n not in unheard and
                     world.time - self.comrades_gone.get(n, world.time) >= COMRADE_GONE_S)
        if not new and not gone:
            return None
        return RadioMessage(f"FRÅN HUVUDSTABEN. {fleet_text(new, gone, told)}",
                            world=FleetWord(world.epoch.phase, new, gone))

    def _comrades_told(self, a: Assignment) -> dict[str, list]:
        """Det båten vet om de andra när telegrammen i kön lästs: en som gått in här är här, och en som staben säger har
        lämnat havet är borta från kartan, så att nästa ord om den är nytt. Bara den: har staben redan sagt att den är på väg
        härifrån eller i ett annat hav står den kvar där, som på kartan (`WorldPicture.here`)."""
        told = dict(a.comrades or {})
        for item in a.queue:
            if isinstance(item, FriendlyBoat):
                if item.present:
                    told[boat_name(item.boat_id)] = [self.adef.key, None]
                elif told.get(boat_name(item.boat_id)) == [self.adef.key, None]:
                    del told[boat_name(item.boat_id)]
            elif isinstance(item, StaffBoats):      # en medbåt med en borta båts namn: kaptenens båt är inte kvar på kartan
                for name in map(boat_name, item.here):
                    if told.get(name) == [self.adef.key, None]:
                        del told[name]
        return told

    def _missing_comrades(self, world: World) -> None:
        """Klockan för dem som staben saknar (`COMRADE_GONE_S`), också en som stod i ordern och försvann ur det här havet
        innan telegrammet om den hann fram. En båt som är här saknas inte."""
        here = {boat_name(b) for b in self._friend_boats(world)}
        away = {b[0] for b in self.comrades}
        told = {n for a in self.assignments.values() for n in a.comrades or ()}
        self.comrades_gone = {**{n: world.time for n in sorted(told - here - away)},
                              **{n: t for n, t in self.comrades_gone.items() if n not in here}}

    def phase_told(self, world: World, boat) -> tuple[str, int]:
        """Läget som båten fått veta, och när det tidigast kan ha sagts: det som väntar i kön är inte sagt (hav sparade före
        världskartan, `Game._recall_world`)."""
        ep, waits = world.epoch, {i.kind for i in self.assignment(boat).queue if isinstance(i, CrisisNews)}
        phase = [p for p in phases_to(ep.phase) if p not in waits or p == LAGEN[0]][-1]
        return phase, ep.phase_t if phase == ep.phase else next((s["t"] for s in ep.steps if s["phase"] == phase), 0)

    @staticmethod
    def _note_comrades(a: Assignment, word: FleetWord) -> None:
        told = {**(a.comrades or {}), **{b.name: [b.area, b.to] for b in word.boats}}
        a.comrades = {n: at for n, at in told.items() if n not in word.gone}

    def _tell_elsewhere(self, world: World) -> None:
        """Telegrammet om skotten i ett annat hav, högst ett per `ELSEWHERE_GAP_S`."""
        if self.news_held is None or world.time - self.news_t < ELSEWHERE_GAP_S[self.at_war]:
            return
        item = ElsewhereNews(ELSEWHERE_TEXT[self.at_war].format(area=AREA_NAMES[self.news_held].upper()))
        self.news_held, self.news_t = None, world.time
        for b in world.all_boats:
            if not b.sunk:
                a = self.assignment(b)
                a.queue = [i for i in a.queue if not isinstance(i, ElsewhereNews)] + [item]

    def calmed(self, world: World, boat_id: str) -> None:
        """En båt gick upp på jagarnas signaler i fred eller kris (B1, `epok.Epoch.step`): beredskapen sjunker till krisens
        golv, och staben säger det till de andra båtarna."""
        self.readiness.calm(world.time)
        text = CALM_TEXT.format(name=boat_name(boat_id), area=self.area_name.upper())
        for b in world.all_boats:
            if not b.sunk and b.id != boat_id:
                self.assignment(b).queue.append(StaffWarning(text))

    def brief(self, world: World, scenario):
        """Scenariot åt en båt som går in nu (`Sea.wake`): med en epok (7.8) ordern efter läget, annars oförändrat."""
        if world.epoch is None:
            return scenario
        from .scenario.varld import epoch_scenario
        return epoch_scenario(world, scenario)

    def marks(self, world: World) -> list[tuple]:
        """Det i ordern (`brief`) som kan ha flyttats sedan havet började: karantänlinjen på kortet (K1)."""
        mark = self.line_mark(world.time) if world.epoch is not None else None
        return [mark] if mark is not None else []

    def _message(self, world: World, item: Any, boat=None, n: int | None = None,
                 origin: tuple[float, float, str] | None = None) -> RadioMessage | None:
        m = super()._message(world, item, boat, n, origin)
        if m is None or self.at_war:
            return m
        return dataclasses.replace(m, text=_peaceful(m.text))

    def _draw_line(self, world: World, line: tuple[float, float, float, float], seed: float,
                   in_place: bool = False) -> None:
        """Blockadlinjen dras (eller flyttas): en jagare per `1/PICKET_PER_NM` nm, var och en i sin ruta längs linjen.
        De som redan bevakar en linje går till sin bit av den nya; de som saknas kommer in från norr, eller är
        redan där (`in_place`: linjen drogs innan havet började)."""
        self.line = line
        rng = random.Random(seed)
        x0, y0, x1, y1 = line
        length = distance(x0, y0, x1, y1)
        n = max(1, round(length * PICKET_PER_NM))
        h = PICKET_HALF_NM
        for i in range(n):
            ax, ay = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            bx, by = x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n
            box = (min(ax, bx) - h, min(ay, by) - h, max(ax, bx) + h, max(ay, by) + h)
            if i < len(self.pickets):
                for ai in self.pickets[i].ais:
                    ai.box = box
                    if in_place:                    # linjen flyttades innan havet började: de har hunnit dit
                        ai.vessel.state.x, ai.vessel.state.y = (ax + bx) / 2, (ay + by) / 2
                    if ai.datum is None:
                        ai.state = "patrol"
                continue
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            sx, sy = cx + rng.uniform(-3.0, 3.0), cy if in_place else self.area + 3.0
            course = bearing_to(x0, y0, x1, y1) if in_place else bearing_to(sx, sy, cx, cy)
            v = Vessel(f"BL{len(self.pickets) + 1}", "destroyer",
                       ShipState(x=sx, y=sy, course=course,
                                 speed=PICKET_KN, turn_rate=2.0, accel=0.3, max_speed=32),
                       side="enemy", has_radar=True)
            ai = DestroyerAI(v, random.Random(rng.random()), area=self.area, patrol_speed=PICKET_KN,
                             leash_nm=PICKET_LEASH_NM, box=box)
            self.world_rules(ai)
            world.contacts.append(v)
            world.ais.append(ai)
            self.pickets.append(HunterGroup([v], [ai], 10**9))

    def _crisis_message(self, world: World, boat, a: Assignment, item: CrisisNews) -> RadioMessage:
        area = self.area_name.upper()
        if item.kind != "linje":
            flags = {"war": True, "nuclear": "forbidden"} if item.kind == "krig" else {}
            word = FleetWord(item.kind) if item.kind in LAGEN else None
            return RadioMessage((item.text or CRISIS_TEXT[item.kind]).format(area=area), flags, world=word)
        ox, oy, words = self._origin(world, boat, a)
        x0, y0, x1, y1 = item.line

        def at(x: float, y: float) -> str:
            return f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))}"
        text = (item.text or CRISIS_TEXT["linje2" if item.moved else "linje"]).format(a=at(x0, y0), b=f"{at(x1, y1)} {words}")
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        return RadioMessage(text, {}, (LINE_NAME, mx, my, distance(x0, y0, x1, y1) / 2, world.time))

    def _inside(self, x: float, y: float, margin: float) -> bool:
        return -margin <= x <= self.area + margin and -margin <= y <= self.area + margin

    def _moves_on(self, world: World) -> None:
        """Rörelser som är slut: allt sänkt, konvojen ute ur området, ankarplatsens tid ute."""
        self._norska_home(world)
        for t in self.tasks:
            if t.result is not None:
                continue
            alive = [v for v in t.targets if not v.sunk]
            if t.kind in OWN_KINDS and (world.time >= (t.t_done or 0) or t.at is None and alive     # platsens uppdrag
                                        and not any(v in world.contacts for v in alive)):   # beror inte på fartyget
                t.result = "borta"
            elif t.at is not None:
                continue
            elif not alive:
                t.result = "sänkt"
            elif t.n in self._transit_of:   # fast väg (7.1): vägen slut (Polarisbåten ute till havs, eller i Holy
                if all(getattr(ai, "state", None) == "gone" for ai in t.ais):     # Loch); en ingående börjar utanför
                    t.result = "borta"
            elif t.kind == "foto" and world.time >= (t.t_done or 0):
                t.result = "borta"
            elif t.kind != "foto" and not any(self._inside(v.state.x, v.state.y, OUT_NM) for v in alive):
                t.result = "borta"

    # ------------------------------------------------------------------ staben
    def assignment(self, boat) -> Assignment:
        a = self.assignments.get(boat.id)
        if a is None:       # staben vet var den satte båten (överlämnandet), sedan bara det båten rapporterar
            a = self.assignments[boat.id] = Assignment(boat.id, known=(boat.state.x, boat.state.y, 0.0, 0), deeds_n=len(self.deeds))
        return a

    def _staff_picture(self, world: World, boat, a: Assignment) -> tuple[float, float, float]:
        """Där staben tror att båten är (x, y, σ nm nu): senaste rapportens läge (bestick och dess σ, som vi
        sände det), med `STAFF_DRIFT_KN` mer osäkerhet för varje timme sedan. Aldrig sanningen."""
        for r in reversed(world.mission.get("report_truth", [])):
            if r.get("boat") == boat.id and "pos" in r:
                if a.known is None or r["t"] > a.known[3]:
                    x, y, sig = r["pos"]
                    a.known = (x, y, sig, r["t"])
                break
        x, y, sig, t = a.known if a.known is not None else (boat.state.x, boat.state.y, 0.0, 0)
        return x, y, sig + STAFF_DRIFT_KN * max(0, world.time - t) / 3600.0

    def _astray(self, world: World, boat, a: Assignment) -> bool:
        """Vet staben inte var båten är på `OWN_KNOWN_NM` när? Då får den inget anfall på ett mål som den ska gå till (UT6)."""
        return self._staff_picture(world, boat, a)[2] > OWN_KNOWN_NM

    def _origin(self, world: World, boat, a: Assignment) -> tuple[float, float, str]:
        """Varifrån telegrammet räknar läget: stabens bild av båten, "OM ER" om den är säker nog, annars med
        tiden för det läge staben har."""
        x, y, sig = self._staff_picture(world, boat, a)
        if sig <= OWN_KNOWN_NM:
            return x, y, "OM ER"
        return x, y, f"OM ERT LÄGE KL {self._clock(a.known[3] if a.known else 0)}"

    @staticmethod
    def _plan(t: Task) -> tuple[float, float, float, float] | None:
        """Det staben vet om en rörelse (sanning, med stabens fel först i telegrammet): målens mitt, baskurs och
        fart (konvojens, inte sicksacken). None: inget kvar."""
        if t.at is not None:                # målet ur en rapport (RA1) rör sig
            return (*t.at, 0.0, 0.0) if t.origin is None or t.kind == STAFF_WAYS[1] else (*t.at, t.origin[5], t.origin[6])
        alive = [v for v in t.targets if not v.sunk]
        if not alive:
            return None
        mx = sum(v.state.x for v in alive) / len(alive)
        my = sum(v.state.y for v in alive) / len(alive)
        conv = next((s for s in t.spawners if isinstance(s, Convoy)), None)
        if t.kind == "foto":
            return mx, my, 0.0, 0.0
        if conv is not None:
            return mx, my, conv.base_course, conv.cdef.speed
        course, speed = t.moving()
        return mx, my, course, speed

    def _reach(self, world: World, t: Task, origin: tuple[float, float], start: int, limit: int | None = None,
               kn: float = REACH_KN, near: float = REACH_NM) -> int | None:
        """Hur länge efter `start` (sambandstillfället) båten i `origin` kan vara inom `near` från målet i
        `kn` knop (sekunder), med målet kvar i området; None: inte inom `limit` (`REACH_S`, med en epok `PACE_REACH_S`, 9.2).
        Ankarplatsen: fartygen ligger kvar `FOTO_LEFT_S` när båten är framme."""
        limit = limit or (REACH_S if world.epoch is None else PACE_REACH_S)
        plan = self._plan(t)
        if plan is None:
            return None
        mx, my, course, speed = plan
        ox, oy = origin
        if t.kind == "foto":
            tau = max(0.0, distance(ox, oy, mx, my) - near) / kn * 3600
            if tau > limit or start + tau + FOTO_LEFT_S > (t.t_done or 0):
                return None
            return int(tau)
        ux, uy = math.sin(math.radians(course)), math.cos(math.radians(course))
        lead = speed * (start - world.time) / 3600.0
        for k in range(limit // 60 + 1):
            run = lead + speed * k / 60.0
            tx, ty = mx + run * ux, my + run * uy
            if self._inside(tx, ty, 0.0) and distance(ox, oy, tx, ty) <= kn * k / 60.0 + near:
                return k * 60
        return None

    def _leaving(self, world: World, t: Task, start: int) -> bool:
        """Rörelsen är ute ur området (eller ankarplatsens fartyg har lättat) inom `INTEL_LEFT_S` efter `start`."""
        plan = self._plan(t)
        if plan is None:
            return True
        mx, my, course, speed = plan
        if t.kind == "foto":
            return start + INTEL_LEFT_S > (t.t_done or 0)
        run = speed * (start + INTEL_LEFT_S - world.time) / 3600.0
        return not self._inside(mx + run * math.sin(math.radians(course)),
                                my + run * math.cos(math.radians(course)), 0.0)

    def _window_after(self, now: int) -> int:
        """Sambandstillfället som staben väljer inför (då får båten telegrammet och kan gå)."""
        return next((w for w in self.windows if w >= now), now)

    @staticmethod
    def _reserved(world: World, t: Task, boat) -> bool:
        """Är rörelsen ett upplägg åt en annan båt (9.1), som fortfarande är till sjöss?"""
        return t.boat is not None and t.boat != boat.id and \
            any(b.id == t.boat and not b.sunk and world.boat_outcome(b.id) is None for b in world.all_boats)

    def _choose(self, world: World, boat, a: Assignment, kinds: tuple[str, ...] = ASSIGNABLE) -> Task | None:
        """Det båten hinner först fram till ur stabens bild av vårt läge, och inte redan haft (3.8). Med en epok aldrig det en
        annan båt har (9.2), och inget anfall när staben inte vet var båten är: konvojen kan redan vara förbi den (UT6)."""
        x, y, _ = self._staff_picture(world, boat, a)
        if world.epoch is not None and self._astray(world, boat, a):
            kinds = tuple(k for k in kinds if k != "anfall")
        start = self._window_after(world.time)
        best, best_tau = None, math.inf
        for t in self.tasks:
            if t.result is not None or t.n in a.given or t.kind not in kinds or self._reserved(world, t, boat) \
                    or self._taken(world, t, boat):
                continue
            tau = self._reach(world, t, (x, y), start)
            if tau is not None and tau < best_tau:
                best, best_tau = t, tau
        return best

    def _intel(self, world: World, boat, a: Assignment) -> list[Intel]:
        """Det som går förbi utom räckhåll för båten och som den inte hört om: underrättelser (3.8)."""
        x, y, _ = self._staff_picture(world, boat, a)
        start = self._window_after(world.time)
        out = []
        for t in self.tasks:
            if t.result is not None or t.n in a.given or t.n in a.told_of or t is a.task \
                    or t.origin is not None or t.kind in UNTOLD or t.kind in OWN_KINDS or self._recording(boat, t):
                continue
            if self._leaving(world, t, start):
                continue
            if t.kind in ASSIGNABLE and not self._reserved(world, t, boat) and not self._taken(world, t, boat) \
                    and self._reach(world, t, (x, y), start) is not None:
                continue                    # inom räckhåll: blir en uppgift (de andra är bara underrättelser)
            a.told_of.append(t.n)
            out.append(Intel(t.n))
        return out

    def _boat_torpedoes(self, world: World) -> None:
        for c in world.contacts:
            if isinstance(c, Torpedo):
                seen = self._torpedoes.setdefault(c.owner_id or "", [])
                if c.id not in seen:
                    seen.append(c.id)
                if c.side == "own" and not c.done:
                    self._shot_t = world.time

    def _calm_down(self, world: World) -> None:
        """Fred: områdets jagare och patrullbåtar som blivit skarpa av ett skott går tillbaka till signalladdningar en
        timme efter att den sista torpeden var i vattnet (`PEACE_LETHAL_S`), om de inte har en båt (`datum`). Skytten
        är då hemkallad eller har slutat skjuta; de andra båtarna har inte skjutit."""
        if self.at_war or world.time - self._shot_t < PEACE_LETHAL_S:
            return
        for ai in world.ais:
            if isinstance(ai, DestroyerAI) and ai.roe == "lethal" and ai.datum is None and not ai.vessel.sunk:
                ai.roe = self._roe()

    def _world_ends(self, a: Assignment) -> None:
        """Världen är snart slut (V1): båten kallas hem, inte vidare till nästa hav, vad dess egen tid än är. En order om ett
        annat område som redan är sänd gäller: staben där kallar hem den."""
        sent = a.transfer is not None and not any(isinstance(i, Transfer) for i in a.queue)
        if a.recalled or "recall" in a.queue or sent:
            return
        a.queue = [i for i in a.queue if not isinstance(i, Transfer)]
        a.transfer, a.bound, a.recall_queued = None, None, True
        if a.task is not None and a.told_t is None:          # inte sänd: ställs in tyst
            self._withdraw(a)
        a.queue.append("recall")

    def _recall_due_for(self, world: World, boat) -> bool:
        return self._spent(boat) or world.time >= self._recall_at(world, boat)

    def _spent(self, boat) -> bool:
        """Båten ska hem, inte vidare (7.7): torpederna slut eller skrovet illa däran."""
        fired = len(self._torpedoes.get(boat.id, ())) + self.assignment(boat).used
        return self.tdef.torpedoes - fired <= TORPEDO_RESERVE or boat.sys.hull < HULL_RECALL

    # ------------------------------------------------------------------ överfarten (7.7)
    def _read_requests(self, world: World) -> None:
        """Kaptenernas begäran om ett nytt område, sända med radion (`mission["area_requests"]`)."""
        asked = world.mission.get("area_requests", [])
        for r in asked[self._asked_n:]:
            if r["boat"] in self.assignments:
                a = self.assignments[r["boat"]]
                a.asked, a.asked_now = r["area"], r.get("now", False)
        self._asked_n = len(asked)

    def _answer(self, a: Assignment) -> None:
        """Svaret på kaptenens begäran, till nästa sambandstillfälle (på en inbjudan genast): ordern dit, till grannen på vägen, eller nej."""
        want, a.asked = a.asked, None
        a.hurry, a.asked_now = a.hurry or a.asked_now, False
        step = next_step(self.adef.key, want)
        if "recall" in a.queue or a.recalled:
            a.queue.append(AreaReply("FRÅN HUVUDSTABEN. NYTT OMRÅDE AVSLÅS. NI ÄR HEMKALLADE."))
        elif a.transfer is not None or step is None:
            a.queue.append(AreaReply("FRÅN HUVUDSTABEN. NYTT OMRÅDE AVSLÅS. TIDIGARE ORDER GÄLLER."))
        else:
            self._transfer(a, step, want, asked=True)

    def may_go(self, boat, want: str) -> str:
        """Kan staben ge båten order till `want` nu (en inbjudan, BK1)? `MAY`: ja. `ALREADY`: den har redan order dit. `MAY_NOT`: hemkallad, eller på
        väg åt ett annat håll."""
        from .paret import ALREADY, MAY, MAY_NOT
        a = self.assignment(boat)
        if self.world_ending or a.recalled or "recall" in a.queue:
            return MAY_NOT
        if (final := a.bound or a.transfer) is not None:
            return ALREADY if final == want else MAY_NOT
        return MAY_NOT if a.recall_queued or next_step(self.adef.key, want) is None else MAY

    def hurry_on(self, boat) -> None:
        """En inbjuden kamrat har redan order till havet (`ALREADY`): är den inte sänd kommer den genast. Är den på en genomresa som staben gav, och ordern
        vidare inte är skriven än, kommer den genast när den är det (`_staff`). Resan blir inte kaptenens egen (`requested`): passen räknas som förut."""
        a = self.assignment(boat)
        if any(isinstance(i, Transfer) for i in a.queue):
            a.hurry = True
        elif a.bound is not None and a.transfer is None:
            a.asked_now = True

    def _transfer(self, a: Assignment, step: str, final: str, asked: bool = False) -> None:
        a.transfer, a.recall_queued = step, True        # inget nytt i det här området
        a.bound = final if final != step else None
        a.requested = a.requested or asked
        if a.task is not None and a.told_t is None:     # inte sänd: ställs in tyst
            self._withdraw(a)
        a.queue.append(Transfer(step, final, asked))

    def moved_out(self, boat, to: str) -> None:
        """Staben omplacerar båten till grannen `to` (A4): dess uppgift här är inställd, och inget mer sänds till den."""
        a = self.assignment(boat)
        a.queue, a.transfer, a.bound, a.recall_queued, a.requested = [], to, None, True, False
        a.task = a.told_t = None

    def _transfer_message(self, item: Transfer, requested: bool = False) -> RadioMessage:
        leg, here = LEGS[(self.adef.key, item.area)], self.area_name.upper()
        # på en resa kaptenen begärt är havet på vägen ingen patrull som tagit slut
        head = "ER BEGÄRAN BEVILJAS." if item.asked else "RESAN FORTSÄTTER." if requested else f"PATRULLEN I {here} ÄR SLUT."
        on = f" OCH VIDARE MOT {AREA_NAMES[item.final].upper()}" if item.final != item.area else ""
        return RadioMessage(
            f"FRÅN HUVUDSTABEN. {head} GÅ TILL {AREA_NAMES[item.area].upper()}{on}. LÄMNA {here} VID "
            f"{leg.edge.upper()} I UNDERVATTENSLÄGE. RAPPORTERA INTE FÖRRÄN NI ÄR FRAMME.",
            {"tasks": (TASK,), "transfer": item.area})

    def _arrived(self, world: World, boat, a: Assignment, bag: dict) -> None:
        """Båten kom in från ett annat område (7.7): målet längre bort gäller, och hördes den på vägen är beredskapen
        höjd och en jaktubåt ligger akter om den."""
        a.bound = bag.get("bound")
        a.used = bag["fired"]
        a.requested = bool(bag.get("requested")) and (a.bound or bag.get("transfer")) is not None
        if (to := bag.get("transfer")) is not None:         # havet byggdes om med ordern given (V2): den ges igen
            self._transfer(a, to, a.bound or to)
            a.stands = True
        elif bag.get("recalled"):                           # och hemkallelsen
            a.recall_queued = a.stands = True
            a.queue.append("recall")
        if bag.get("detected"):
            self.readiness.rise(world.time, "pejlad")
            if not self.sub_searches:           # under isen söker jaktubåtarna redan (7.2)
                self.subs.shadow(world, boat, random.Random(f"skugga:{bag['seed']}"))

    def _recall_at(self, world: World, boat) -> int:
        """När staben kallar hem båten: `recall_after_s` efter båtens inträde (M5.4; 0 för de som började med havet),
        och så långt före båtens tidsgräns som patrullen annars har (havets sluttid, `World.boat_patrol_end`)."""
        at = world.boarded_t(boat.id) + self.tdef.recall_after_s - world.used_s(boat.id)
        end = world.boat_patrol_end(boat.id)
        if end is not None and world.patrol_end is not None:
            at = min(at, end - (world.patrol_end - self.tdef.recall_after_s))
        return at

    def entry_place(self, world: World, boat) -> tuple[float, float, float] | None:
        """Där en båt som ingen haft går in nu (`Sea.wake`, 7.9): (x, y, kurs), None där den ligger. Platsen valdes när
        havet eller båten skapades, och sedan dess har de andra båtarna och fienden gått någon annanstans."""
        st, bag = boat.state, self.arrivals.get(boat.id)
        leg = way(bag["from"], bag["to"]) if bag is not None and "from" in bag else None
        rng = random.Random(f"inträde:{boat.id}:{world.time}:{st.x:.4f}:{st.y:.4f}")     # rubbar ingen annans slump
        others = neighbours(world, boat)
        if world.epoch is not None:                         # inte mitt i en annan båts uppdrag heller (9.2)
            others = [*others, *self.busy_places(world, boat)]
        rest = (others, rng, entries_for(self.adef, leg), self.adef.apart_nm, self.adef.start_clear_nm)
        avoid = world.mission.get("avoid", {}).pop(boat.id, None)
        host = world.mission.get("beside", {}).pop(boat.id, None)
        if host is not None and (near := self._beside_host(world, boat, host, others, rest[1:], avoid)) is not None:
            return near
        got = place(world, st.x, st.y, st.course, *rest, avoid, firm=self.adef.clear_firm)
        if is_staff(world, boat.id):                        # en medbåt i rutan bredvid en spelares, inte i andra änden av havet
            got = beside(world, got, rest, self.adef.clear_firm)
        if self.adef.clear_firm:
            got = make_way(self, world, got, rest)
        return None if got[:2] == (st.x, st.y) else got

    def _beside_host(self, world: World, boat, host: str, others: list, rest: tuple, avoid: list[float] | None) -> tuple[float, float, float] | None:
        """Platsen bredvid kaptenen som bjöd in (BK1, `entry.place_beside`), eller None: båten finns inte i havet, eller ingen plats håller.
        Platsen för hans uppdrag räknas inte: det ska de två göra ihop."""
        at = next((b for b in (*world.boats, *world.resting) if b.id == host and not b.sunk), None)
        if at is None:
            return None
        a = self.assignments.get(host)
        plan = self._plan(a.task) if a is not None and a.task is not None and a.task.result is None else None
        crowd = [b for b in others if b is not at and (plan is None or (b.state.x, b.state.y) != (plan[0], plan[1]))]
        return place_beside(world, at.state, crowd, *rest, avoid)

    def boarded(self, world: World, boat) -> None:
        """En båt som ingen haft går in i området nu (`Sea.wake`, M5.4): det staben samlat åt den medan den låg ledig
        är gammalt. Kön töms (utom blockadlinjens senaste läge, som gäller), B-36 meddelas på nytt om den är kvar, och
        staben vet var den satte båten."""
        a = self.assignment(boat)
        line = [i for i in a.queue if isinstance(i, CrisisNews) and i.kind == "linje"][-1:]
        a.queue = line
        a.subs_told = []
        a.boats_told = []
        a.posts_told = {}
        self.picture.told.pop(boat.id, None)
        a.comrades = {b.name: [b.area, b.to] for b in self.order_word(world, boat).boats}      # de står i ordern (V3)
        a.next_at = None
        a.known = (boat.state.x, boat.state.y, 0.0, world.time)
        if (bag := self.arrivals.pop(boat.id, None)) is not None:
            self._arrived(world, boat, a, bag)
        if self.world_ending:
            self._world_ends(a)
            a.stands = True
        if world.epoch is not None:         # den första uppgiften läggs ut när den ges (`standing_orders`), inte under rundturen
            a.task, a.told_t, a.entry, a.deeds_n, a.first = None, None, True, len(self.deeds), False

    def order_may_wait(self, boat) -> bool:
        """Är det som väntar vid inträdet den första uppgiften (9.2)? Den kan vänta på starpoms rundtur och manöverprov; en
        hemkallelse eller en order om ett annat område gör det inte."""
        a = self.assignment(boat)
        return a.entry and not a.stands

    def standing_orders(self, world: World, boat) -> list[RadioMessage]:
        """Den första uppgiften (9.2), hemkallelsen eller ordern om ett annat område som gällde redan när båten gick in (havet
        byggdes om, eller världen är snart slut): telegrammen genast (`passage.py`), inte vid första sambandstillfället en timme senare. Avgjort vid inträdet: en
        order som staben ger efter det kommer vid sambandstillfället som alltid (genomresan som kaptenen begärt: genast, `_staff`)."""
        a = self.assignment(boat)
        if a.entry:
            a.entry = False
            if not self._company_entry(world, boat, a):     # seglar ihop med en annan (BK2)
                self._entry_task(world, boat, a)
            a.stands = a.stands or a.task is not None and a.told_t is None
        stands, a.stands = a.stands, False
        return self.deliver(world, boat) if stands else []

    def _judge_for(self, world: World, boat, a: Assignment) -> None:
        """Krigspatrullens avgörande (`Theatre._judge`) för båtens uppgift."""
        task, now, o = a.task, world.time, boat.state
        if self._judge_sent(world, boat, a):
            return
        sunk = [v for v in task.targets if v.sunk]
        alive = [v for v in task.targets if not v.sunk]
        if task.kind in (FREIGHT, RECORD, FIRST) and sunk:
            self._resolve_for(world, a, "missad")       # ett eget fartyg sänkt, eller målet före bandet: inget löst uppdrag
            return
        if task.kind in COOP_KINDS and a.told_t is not None:
            self._judge_coop(world, boat, a)
            return
        if task.kind in (HUNTED, TAIL) and alive and a.told_t is not None:
            self._judge_own(world, boat, a)     # så länge en av dem finns kvar gäller jakten, också om den andra är sänkt
            return
        if task.result == "borta":
            self._resolve_for(world, a, "sänkt" if sunk else "missad")
            return
        if a.told_t is None:
            # inte mottagen: bara det som är avgjort för alla (allt sänkt) drar tillbaka den här. Om båten hinner
            # fram avgör staben ur sin bild vid tillfället (`_staff`), aldrig ur sanningen: annars valdes samma
            # uppgift om och drogs tillbaka var 10:e s tills tillfället gick förlorat
            if not alive and task.at is None:
                self._withdraw(a)
            return
        if task.kind in OWN_KINDS and alive == task.targets:
            self._judge_own(world, boat, a)
            return
        hunted = any(world._hunting_us(ai, boat=boat) for ai in task.ais if isinstance(ai, DestroyerAI))
        if task.kind == "spaning" and a.told_t is not None:
            ids = {v.id for v in task.vessels}
            if any(c.get("id") in ids for r in world.mission.get("report_truth", [])
                   if r["t"] >= a.told_t and r.get("boat", boat.id) == boat.id for c in r["contacts"]):
                self._resolve_for(world, a, "rapporterad")
                return
        if task.kind == "foto" and a.told_t is not None:
            if any(p[0] >= a.told_t and p[1] >= int(Quality.OSAKER) and (len(p) < 3 or p[2] == boat.id)
                   for p in world.mission.get("photos", [])):
                self._resolve_for(world, a, "fotograferad")
                return
        if sunk and (not alive or now - world.mission.get("last_sink_t", 0) >= CLEAR_S and not hunted):
            if task.kind != "spaning" or not alive:
                self._resolve_for(world, a, "sänkt")
                return
        if task.kind != "foto" and alive and all(
                distance(o.x, o.y, v.state.x, v.state.y) > self.tdef.passed_nm
                and (o.x - v.state.x) * math.sin(math.radians(v.state.course))
                + (o.y - v.state.y) * math.cos(math.radians(v.state.course)) < 0
                for v in alive):
            self._resolve_for(world, a, "sänkt" if sunk else "missad")
            return
        limit = FOTO_MAX_S if task.kind == "foto" else TASK_MAX_S
        if a.told_t is not None and now - a.told_t - a.rested_s >= limit:
            self._resolve_for(world, a, "sänkt" if sunk else "missad")

    def _resolve_for(self, world: World, a: Assignment, result: str) -> None:
        task = a.task
        if a.told_t is None:                # telegrammet har inte nått båten: inget att avgöra
            self._withdraw(a)
            return
        sunk = self._ours(world, task, (a.boat_id,))
        if result == "sänkt" and not self._ours(world, task, self._pair_ids(a.boat_id)):
            result = "borta"                # en annan båt sänkte målet: varken löst eller missat, och ingen nyhet
        entry = {"n": a.n, "task": task.n, "kind": task.kind, "name": task.name, "boat": a.boat_id,
                 "given": self._clock(a.told_t) if a.told_t is not None else None,
                 "done": self._clock(world.time), "result": result,
                 "sunk": len(sunk), "tons": sum(TONNAGE.get(v.kind, 5000) for v in sunk)}
        a.done.append(entry)
        # sänkt avgörs när det lugnat sig: rapporten kan ha gått innan dess, men efter sänkningen
        self._solved(world, a.boat_id, result, world.mission.get("last_sink_t") if result == "sänkt" else None)
        world.mission.setdefault("war_tasks", []).append(entry)
        if task in a.queue:
            a.queue.remove(task)
        if task.kind in OWN_KINDS or task.origin is not None:       # bara den här båtens
            task.result = result
        if task.kind in QUIET or a.first:
            a.quiet_t = world.time
        a.task, a.told_t, a.first = None, None, False
        a.free = result != "inställd"       # säg "fortsätt patrullera" om inget nytt finns vid nästa

    @staticmethod
    def _ours(world: World, task: Task, boats: tuple[str, ...]) -> list:
        """Uppgiftens sänkta mål, utan dem en båt utanför `boats` sänkte (`sunk_by`, vems torped)."""
        by = world.mission.get("sunk_by", {})
        return [v for v in task.targets if v.sunk and by.get(v.id, boats[0]) in boats]

    def _missed(self, world: World, a: Assignment) -> bool:
        """Har tillfället som ordern väntade på gått förbi? Den läggs ut `PREP_S` före, och prövades förut igen vart 10:e s ända till
        tillfället: Svansen och "följ" drogs då tillbaka innan båten kunnat höra dem. Det som läggs ut vid båten prövas aldrig (staben
        vet inte var båten är nu, men styrkan är där). Bara med en epok: scenarierna är som förut."""
        if world.epoch is None:
            return True
        slot = self._window_after(world.time)
        passed, a.slot = a.slot is not None and slot > a.slot, slot
        a.unheard = a.unheard or passed
        return passed and a.task.kind not in AT_BOAT

    def _stale(self, world: World, boat, a: Assignment) -> bool:
        """Har ordern i kön hunnit bli gammal när båten hör den (UT6)? Ett tillfälle kan ha gått förbi, och båten kan ha sänt ett nyare
        läge: når den inte längre målet från stabens bild av den, eller vet staben inte var den är före ett anfall, är ordern omöjlig
        och avgjordes förut som missad inom några minuter."""
        t = a.task
        if world.epoch is None or t is None or a.told_t is not None or t not in a.queue or self.mates_task(boat.id):
            return False
        now = world.time
        if t.kind not in ASSIGNABLE or t.setup and now - t.t_spawn <= FRESH_S:
            return False
        x, y, sig = self._staff_picture(world, boat, a)
        if t.kind == "anfall" and sig > OWN_KNOWN_NM + STAFF_DRIFT_KN * FRESH_S / 3600.0:     # valet gjordes strax före tillfället
            return True
        if t.origin is not None:            # ur en rapport (`svaret.py`): målet där rapporten säger att det är nu
            return now - t.t_spawn > FRESH_S and not self._sent_reach(world, t, x, y)
        return all(self._reach(world, t, (x, y), start) is None for start in {now, self._window_after(now)})

    def _leaves(self, a: Assignment) -> bool:
        """Är båten på väg hem eller till ett annat hav? Då får den inget nytt i stället för en gammal order."""
        return self.world_ending or a.recall_queued or a.recalled or a.transfer is not None or a.bound is not None

    def _order_due(self, world: World, boat, a: Assignment) -> None:
        """Telegrammet når båten nu: en order som blivit gammal byts mot en ny, och finns ingen mot att fortsätta patrullera."""
        if not self._stale(world, boat, a):
            return
        self._withdraw(a)
        a.unheard = False                   # nu hör den staben
        ending = self._leaves(a)
        t = None if ending else self._pick(world, boat, a, attack=a.n > 0)
        if t is not None:
            self._give(a, t)
            give_way(self, world, a)
        elif not ending:
            a.queue.append(PATROL)

    def _withdraw(self, a: Assignment) -> None:
        """Uppgiften har inte nått båten: staben drar tillbaka den utan ett ord (numret återanvänds)."""
        if a.task.kind == DUEL:             # ubåten går hem (`_norska_home`): försöket räknas inte i takten
            self.setup_t.pop(a.boat_id, None)
        if a.task in a.queue:
            a.queue.remove(a.task)
        if a.task.n in a.given:
            a.given.remove(a.task.n)
        if a.task.kind in OWN_KINDS or a.task.origin is not None:
            a.task.result = "inställd"
        a.task, a.n, a.first = None, a.n - 1, False

    def _staff(self, world: World) -> None:
        now = world.time
        news, self.subs.news = self.subs.news, []
        friends = self._friend_boats(world)
        unheard = self.unheard_boats(world)
        first = self._relayed                           # rapporterna från och med den är nya
        relay = self._relay(world, friends)
        pictured = self._picture_step(world, friends, first)      # de som blev en lägesbild sägs i den (RA3)
        self._read_requests(world)
        self._read_task_requests(world)
        self._read_signals(world)
        if world.epoch is not None:
            self._missing_comrades(world)
            self._sent_moves(world)
            self._coop_step(world)
            self._company_step(world)
        for boat in world.all_boats:
            if boat.sunk:
                continue
            a = self.assignment(boat)
            resting = any(boat is r for r in world.resting)     # vilar: bara meddelandena, inget avgörs
            if a.task is not None and not resting:
                self._judge_for(world, boat, a)
            elif a.task is not None:
                self._rest_task(world, boat, a)
            if friends or a.boats_told:
                self._tell_boats(world, boat, a, friends, unheard, self.silent)
            for item in relay:
                if (item.boat_id in a.boats_told and (item not in pictured or is_staff(world, boat.id))
                        or self.mates(boat.id, item.boat_id)):        # den nyaste rapporten från båten gäller
                    a.queue = [i for i in a.queue if not (isinstance(i, FriendReport) and i.boat_id == item.boat_id)]
                    a.queue.append(item)
            self._picture_tell(world, boat, a)
            for ai in self.subs.friendly():         # B-36 har gått in i området: staben meddelar alla båtar
                if ai.vessel.id not in a.subs_told and not ai.leaving(now):
                    a.subs_told.append(ai.vessel.id)
                    a.queue.append(FriendlySub(ai.vessel.id))
            a.queue.extend(news)                    # och när den hållits nere
            if not resting and a.asked is not None:
                self._answer(a)
            if not resting and a.asked_task is not None:
                self._answer_task(world, boat, a)
            if self.world_ending and not resting:
                self._world_ends(a)
            if resting or a.recall_queued:
                continue
            if a.bound is not None:                 # på genomresa: staben skickar båten vidare (7.7)
                self._transfer(a, next_step(self.adef.key, a.bound), a.bound)
                a.hurry = a.hurry or a.requested or a.asked_now    # kaptenens egen resa, eller en kamrat väntar: genast på långvåg, efter den hemliga ordern (BK1)
                a.asked_now = False
                continue
            if self._recall_due_for(world, boat):
                on = ONWARD.get(self.adef.key) if world.separate else None
                if on is not None and not self._spent(boat) and not is_staff(world, boat.id):        # patrulltiden ute: vidare, inte hem (7.7)
                    self._transfer(a, on, on)
                    continue
                a.recall_queued = True
                if a.task is not None and a.told_t is None:          # inte sänd: ställs in tyst
                    self._withdraw(a)
                a.queue.append("recall")
                continue
            if a.task is not None and a.told_t is None and a.slot is None:
                a.slot = self._window_after(now)
            if a.next_at is None:
                a.next_at = self._next_slot(now)
            if a.next_at is not None and now >= a.next_at and not self._report_unread(world, boat.id):
                a.next_at = None
                if a.task is not None and a.told_t is None:
                    # tillfället missades: hinner båten inte längre fram dras uppgiften tillbaka (och blir en
                    # underrättelse nedan), annars sänds den igen med nytt läge
                    # (ett anfall också när staben inte längre vet var båten är: konvojen kan vara förbi, UT6)
                    x, y, _ = self._staff_picture(world, boat, a)
                    lost = world.epoch is not None and a.task.kind == "anfall" and self._astray(world, boat, a)
                    if self._missed(world, a) and (lost or self._reach(world, a.task, (x, y), self._window_after(now)) is None) \
                            or self._too_late(world, a.task, (x, y), self._window_after(now)):
                        self._withdraw(a)
                if a.task is None and not a.entry:      # den som gått in får sin första order av `standing_orders` (9.2)
                    c = self._company(boat.id)
                    t = self._company_pick(world, boat, a, c) if c is not None else self._choose(world, boat, a) if world.epoch is None else None if self._pair_of(boat.id) is not None \
                        or self._coop_offer(world, boat, a) else self._pick(world, boat, a)
                    if t is not None:
                        self._give(a, t)
                        give_way(self, world, a)
                    elif a.free and self._pair_of(boat.id) is None and not (c is not None and self._company_holds(world, c, boat.id)):
                        a.free = False
                        a.queue.append(PATROL)
                a.queue.extend(self._intel(world, boat, a))
        if world.epoch is not None:
            self._reads_reports(world)

    def _friend_boats(self, world: World) -> list[str]:
        """De spelarbåtar som är i området (7.0): har varit i havet (`entered`; en ledig båt som ingen tagit är inte
        där), inte sänkta och inte slutade. En vilande båt patrullerar för staben som förut."""
        for b in world.boats:
            if b.id not in self.entered:
                self.entered.append(b.id)
        if len(self.entered) < 2:
            return []
        return [b.id for b in world.all_boats if b.id in self.entered and not b.sunk
                and b.id not in world.boat_outcomes and world.outcome is None]

    def _relay(self, world: World, friends: list[str]) -> list[FriendReport]:
        """Rapporterna båtarna sänt sedan sist (`mission["reports"]`, och vem som sände i `report_truth`, samma ordning):
        det viktigaste i var och en, konvojen eller den främsta kontakten som kan vara fiendens. Ur det sända, aldrig ur
        sanningen; en rapport utan sådant förs inte vidare. Läget räknas fram till rapportens tid med rapporterad kurs och
        fart (lösningen kan vara gammal: kontakten är tappad), och en ubåt som kan vara en av våra nämns inte."""
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        n = min(len(reports), len(by))
        out = []
        for r, truth in zip(reports[self._relayed:n], by[self._relayed:n]):
            bid = truth.get("boat")
            if bid is None or world.time - r.t > FRIEND_REPORT_MAX_S:
                continue
            if (cv := r.convoy) is not None:
                out.append(FriendReport(bid, r.t, "KONVOJ", cv.x, cv.y, cv.course, cv.speed))
                continue
            if (first := next((f for c in r.contacts if (f := self._relayed_contact(world, friends, bid, r.t, c)) is not None), None)) is not None:
                out.append(first)
        self._relayed = n
        return out

    def _relayed_contact(self, world: World, friends: list[str], bid: str, t: int, c) -> FriendReport | None:
        """En kontakt i en rapport sänd vid t, så som staben för den vidare, eller None: den kan inte vara fiendens, eller är för gammal."""
        word = next((w for k, w in FRIEND_REPORT_WORDS if k in c.classification), None)
        age = max(0, t - c.t)
        if word is None or "sovjetisk" in c.classification or age > FRIEND_CONTACT_MAX_S:
            return None
        run, a = (c.speed or 0.0) * age / 3600.0, math.radians(c.course or 0.0)
        x, y = c.x + run * math.sin(a), c.y + run * math.cos(a)
        sig = FRIEND_REPORT_SIGMA_NM + FRIEND_REPORT_DRIFT_KN * age / 3600.0
        if word == "UBÅT" and not any(w in c.classification for w in FOREIGN_SUBS) \
                and self._may_be_ours(world, [b for b in friends if b != bid], x, y, sig):
            return None
        return FriendReport(bid, t, word, x, y, c.course, c.speed, sig)

    def _may_be_ours(self, world: World, friends: list[str], x: float, y: float, sig: float) -> bool:
        """Kan ubåten på (x, y) vara en av våra, så långt staben vet: en annan spelares båt (stabens bild av den,
        `_staff_picture`) eller B-36 (rutan den patrullerar, eller vägen in och ut)?"""
        for b in world.all_boats:
            if b.id in friends:
                bx, by, bs = self._staff_picture(world, b, self.assignment(b))
                if distance(x, y, bx, by) <= max(OWN_SUB_NEAR_NM, 2 * math.hypot(bs, sig)):
                    return True
        near = max(OWN_SUB_NEAR_NM, 2 * sig)
        for ai in self.subs.friendly():
            x0, y0, x1, y1 = ai.box
            if distance(x, y, min(max(x, x0), x1), min(max(y, y0), y1)) <= near:
                return True
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ex, ey = ai.exit if ai.exit is not None else (cx, cy)
            dx, dy = ex - cx, ey - cy
            f = min(1.0, max(0.0, ((x - cx) * dx + (y - cy) * dy) / ((dx * dx + dy * dy) or 1.0)))
            if distance(x, y, cx + f * dx, cy + f * dy) <= near:
                return True
        return False

    def _tell_boats(self, world: World, boat, a: Assignment, friends: list[str], unheard: Sequence[str] = (),
                    silent: Sequence[str] = ()) -> None:
        """Staben meddelar båten de andra spelarbåtarna som gått in eller lämnat området (7.0). En båt som lämnat
        innan telegrammet om den nått fram stryks ur kön utan ett ord. En förlorad båt säger staben inget om förrän den varit
        tyst länge (`unheard`), och då är det en nyhet om kamraterna (`silent`, KM1). Medbåtarna för sig (M10.2): de är aldrig
        en nyhet, och staben har sitt eget ord om dem."""
        if staff := [b for b in dict.fromkeys((*friends, *a.boats_told)) if b != boat.id and is_staff(world, b)]:
            self._tell_staff_boats(world, a, staff, friends)
            friends = [b for b in friends if b not in staff]
        for bid in friends:
            if bid != boat.id and bid not in a.boats_told:
                a.boats_told.append(bid)
                a.queue.append(FriendlyBoat(bid))
        for bid in [b for b in a.boats_told if b not in friends and b not in staff and b not in unheard]:
            a.boats_told.remove(bid)
            if FriendlyBoat(bid) in a.queue:
                a.queue.remove(FriendlyBoat(bid))
            elif bid not in silent:
                a.queue.append(FriendlyBoat(bid, present=False))

    def _tell_staff_boats(self, world: World, a: Assignment, staff: list[str], friends: list[str]) -> None:
        """Medbåtarna: allt nytt i ett telegram (`StaffBoats`). En som sänkts säger staben inget om förrän den missat två
        sambandstillfällen (`medbatar.SILENT_WINDOWS`)."""
        old = next((i for i in a.queue if isinstance(i, StaffBoats)), StaffBoats())
        here, gone, silent, posts = list(old.here), list(old.gone), list(old.silent), list(old.posts)
        for bid in staff:
            if bid in friends:
                if bid not in a.boats_told:
                    a.boats_told.append(bid)
                    here.append(bid)
                told = self._post_told(bid)
                if told is not None and a.posts_told.get(bid) != told:
                    a.posts_told[bid] = told
                    if bid not in posts:
                        posts.append(bid)
                continue
            if bid in posts:
                posts.remove(bid)
            if bid not in a.boats_told:
                continue
            if bid in here:                             # inte sagt än: inte ett ord
                here.remove(bid)
            elif world.boat_outcomes.get(bid, {}).get("outcome") == "lost":
                since = world.boat_outcomes[bid]["t"]
                if sum(since < w <= world.time for w in self.windows) < SILENT_WINDOWS:
                    continue
                silent.append(bid)
            else:
                gone.append(bid)
            a.boats_told.remove(bid)
        new = StaffBoats(tuple(here), tuple(gone), tuple(silent), tuple(posts))
        if new != old:
            a.queue = [i for i in a.queue if not isinstance(i, StaffBoats)] + ([new] if new != StaffBoats() else [])

    def _post_told(self, bid: str) -> int | None:
        """När medbåten fick posten hon har nu (None: ingen)."""
        o = self.assignments.get(bid)
        return o.told_t if o is not None and o.task is not None and o.task.kind == STAFF_WAYS[1] and o.task.at is not None else None

    def recall_now(self, world: World, boat) -> list[RadioMessage]:
        """Staben kallar hem en medbåt (M10.2, `medbatar.recall`): ordern genast, och inget annat i kön."""
        a = self.assignment(boat)
        if a.recalled:
            return []
        if a.task is not None and a.told_t is None:
            self._withdraw(a)
        a.recall_queued, a.entry, a.stands, a.queue = True, False, False, ["recall"]
        return self.deliver(world, boat)

    # ------------------------------------------------------------------ telegrammen
    def _for(self, world: World, boat) -> tuple[Any, Assignment]:
        boat = boat if boat is not None else world.boats[0]
        return boat, self.assignment(boat)

    def _text(self, world: World, boat, a: Assignment, item: Any) -> RadioMessage | None:
        if item == PATROL:
            return RadioMessage(f"FRÅN HUVUDSTABEN. INGEN NY UPPGIFT. FORTSÄTT PATRULLERA "
                                f"{self.area_name.upper()}.", {"tasks": ("patrull",)})
        if isinstance(item, Transfer):
            return self._transfer_message(item, a.requested)
        if isinstance(item, TaskReply) and item.tasks:
            return RadioMessage(item.text, {"tasks": item.tasks})
        if isinstance(item, TaskReply):
            return RadioMessage(item.text, ask_over=item.ask_over)
        if isinstance(item, (Notice, StaffWarning, AreaReply, ElsewhereNews)):
            return RadioMessage(item.text)
        if isinstance(item, ConfirmAsk):
            return self._confirm_message(world, boat, a, item)
        if isinstance(item, FollowWord):
            return self._follow_word(world, boat, a, item)
        if isinstance(item, CoopAsk):
            return self._ask_message(world, boat, item)
        if isinstance(item, CompanyWord):
            return self._company_message(world, boat, a, item)
        if isinstance(item, SignalItem):
            return self._signal_message(world, boat, a, item)
        if isinstance(item, FriendlySub):
            return self._friendly_message(world, boat, a, item)
        if isinstance(item, FriendlyBoat):
            return self._friend_boat_message(world, boat, a, item)
        if isinstance(item, StaffBoats):
            return self._staff_boats_message(world, boat, a, item)
        if isinstance(item, FriendReport):
            return self._friend_report_message(world, boat, a, item)
        if isinstance(item, PictureNews):
            return self._picture_message(world, boat, a, item)
        if isinstance(item, CrisisNews):
            return self._crisis_message(world, boat, a, item)
        if isinstance(item, HeldNews):
            ox, oy, words = self._origin(world, boat, a)
            at = f"CIRKA {round(distance(ox, oy, item.x, item.y))} SJÖMIL {_compass(bearing_to(ox, oy, item.x, item.y))} {words}"
            return RadioMessage(HELD_TEXT.format(name=item.name, clock=self._clock(item.t), at=at), {},
                                (item.name, item.x, item.y, 2.0, item.t))
        if isinstance(item, Intel):
            return self._intel_message(world, boat, a, item)
        if item == "recall":
            return self._message(world, item, boat)
        if item.origin is not None:
            return self._sent_message(world, boat, a, item) if item.result is None else None
        if item.kind in OWN_KINDS:
            m = self._own_message(world, boat, a, item)
            return self._with_mate(world, boat, item, m)
        m = self._message(world, item, boat, n=a.n, origin=self._origin(world, boat, a))
        if m is not None and item.kind == "foto" and world.epoch is not None and self.adef.key == "karibien":
            m = RadioMessage(m.text + " FARTYGEN HÖR TILL BASEN GUANTÁNAMO.", m.flags, m.waypoint, m.motion)
        if m is not None and any(o.task is item for o in self.assignments.values() if o is not a):
            m = RadioMessage(m.text + " EN EGEN UBÅT OPERERAR I OMRÅDET.", m.flags, m.waypoint, m.motion)
        return self._with_mate(world, boat, item, m)

    def _with_mate(self, world: World, boat, item: Task, m: RadioMessage | None) -> RadioMessage | None:
        """Ordern med det staben säger om båten vi gör det med (KM2)."""
        if m is None or not (words := self._coop_words(world, boat, item)):
            return m
        return dataclasses.replace(m, text=m.text + words)

    def _intel_message(self, world: World, boat, a: Assignment, item: Intel) -> RadioMessage | None:
        """Underrättelsen: var rörelsen är (med stabens fel, som uppgifternas telegram), kurs och fart, och att
        den är utom räckhåll (eller en annan båts uppgift). Positionen går till plottet (`waypoint`) men ger ingen uppgift."""
        t = next((x for x in self.tasks if x.n == item.n), None)
        plan = self._plan(t) if t is not None and t.result is None else None
        if plan is None:
            return None
        mx, my, course, speed = plan
        rng = random.Random(f"i{t.n}:{world.time}")     # samma telegram vid samma tid
        sig = INTEL_SIGMA_NM[t.kind]
        mx, my = mx + rng.gauss(0, sig), my + rng.gauss(0, sig)
        ox, oy, words = self._origin(world, boat, a)
        at = (f"KL {self._clock(world.time)} CIRKA {round(distance(ox, oy, mx, my))} SJÖMIL "
              f"{_compass(bearing_to(ox, oy, mx, my))} {words}")
        wp = (t.name, mx, my, sig, world.time)
        what = DESCRIBE[t.kind] if self.at_war else _peaceful(DESCRIBE[t.kind])
        head = f"FRÅN HUVUDSTABEN. UNDERRÄTTELSE. {what} {at}"
        # ett upplägg åt en annan båt (9.1) kan ligga inom räckhåll: då är det den andra båtens
        other = self._reserved(world, t, boat) or self._taken(world, t, boat)
        tail = "EN ANNAN BÅT HAR UPPGIFTEN." if other else "UTOM RÄCKHÅLL FÖR ER."
        if t.kind == "foto":
            return RadioMessage(head + ", BEVAKADE AV " + t.guard() + f". {tail}", {}, wp)
        c10 = int(round(course / 10.0) * 10) % 360
        v1 = int(round(speed))
        if t.kind not in ASSIGNABLE:       # fartyg på fast väg (7.1): vart den går, ingen räckvidd
            tail = f"{TRANSIT_WORDS.get(self._transit_of.get(t.n, ''), 'PÅ VÄG')}."
            if v1 < 1:
                return RadioMessage(head + f", {tail}", {}, wp)
        return RadioMessage(head + f", KURS CIRKA {c10:03d}, FART {v1} KNOP. {tail}", {}, wp,
                            (float(c10), float(v1)))

    def _friendly_message(self, world: World, boat, a: Assignment, item: FriendlySub) -> RadioMessage | None:
        """B-36 (3.12): rutan den patrullerar, räknad från stabens bild av vårt läge, och timmarna den har kvar.
        Positionen går till plottet (`waypoint`) med rutans storlek som osäkerhet."""
        ai = next((x for x in self.subs.friendly() if x.vessel.id == item.vessel_id), None)
        if ai is None or ai.leaving(world.time):
            return None
        x0, y0, x1, y1 = ai.box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sig = max(x1 - x0, y1 - y0) / 4
        ox, oy, words = self._origin(world, boat, a)
        at = f"CIRKA {round(distance(ox, oy, cx, cy))} SJÖMIL {_compass(bearing_to(ox, oy, cx, cy))} {words}"
        hours = max(1, round((ai.until - world.time) / 3600))
        return RadioMessage(FRIENDLY_TEXT.format(name=ai.name, at=at, hours=hours), {}, (ai.name, cx, cy, sig, world.time))

    def _friend_boat_message(self, world: World, boat, a: Assignment, item: FriendlyBoat) -> RadioMessage | None:
        """En annan spelares båt (7.0): var staben tror att den patrullerar (dess senaste rapport eller där staben
        satte den, med osäkerheten som växer), räknat från stabens bild av vårt läge; eller att den lämnat."""
        name, area = boat_name(item.boat_id), self.area_name.upper()
        if not item.present:
            if name in self._alive(world):      # en ny båt har namnet: den är här
                return None
            return RadioMessage(FRIEND_BOAT_GONE.format(name=name, area=area), friend=(name, False))
        other = next((b for b in world.all_boats if b.id == item.boat_id), None)
        if other is None:
            return None
        x, y, sig = self._staff_picture(world, other, self.assignment(other))
        ox, oy, words = self._origin(world, boat, a)
        at = f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        return RadioMessage(FRIEND_BOAT_TEXT.format(name=name, area=area, at=at), {},
                            (name, x, y, max(sig, 1.0), world.time), friend=(name, True))

    def _staff_boats_message(self, world: World, boat, a: Assignment, item: StaffBoats) -> RadioMessage | None:
        """Medbåtarna i ett telegram: lägena är stabens bild av dem, som för en spelares båt (`_friend_boat_message`)."""
        area, by_id = self.area_name.upper(), {b.id: b for b in world.all_boats}
        ox, oy, words = self._origin(world, boat, a)
        out, staff, here = [], [], []
        for bid in item.here:
            if (other := by_id.get(bid)) is None:
                continue
            x, y, sig = self._staff_picture(world, other, self.assignment(other))
            if self._post_told(bid) is not None:                # på väg till sin post: den säger mer
                (x, y), sig = self.assignments[bid].task.at, POST_TOLD_SIGMA_NM
            here.append(f"{boat_name(bid)} CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))}")
            staff.append((boat_name(bid), True, (x, y, max(sig, 1.0), world.time)))
        if here:
            out.append(STAFF_BOATS_HERE.format(area=area, boats=f"{', '.join(here)} {words}"))
        posts = []
        for bid in item.posts:
            if bid in item.here or self._post_told(bid) is None:        # redan sagt, eller avlöst innan telegrammet kom fram
                continue
            x, y = self.assignments[bid].task.at
            posts.append(f"{boat_name(bid)} CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))}")
            staff.append((boat_name(bid), True, (x, y, POST_TOLD_SIGMA_NM, world.time)))
        if posts:
            out.append(STAFF_BOATS_POST.format(boats=", ".join(posts), words=words))
        # en ny båt, ofta en spelares, har ärvt namnet: den är här och har inte tystnat
        alive = {boat_name(b) for b in self._friend_boats(world) if b not in (*item.gone, *item.silent)} | {c[0] for c in self.comrades}
        for which, text in ((item.gone, STAFF_BOATS_GONE), (item.silent, STAFF_BOATS_SILENT)):
            if names := [n for n in map(boat_name, which) if n not in alive]:
                out.append(text.format(names=" OCH ".join(filter(None, (", ".join(names[:-1]), names[-1]))), area=area))
                staff += [(n, False, None) for n in names]
        # de borta stryks före dem som är här, så att en levande båt med samma namn står kvar i kunskapen
        staff.sort(key=lambda s: s[1])
        return RadioMessage(f"FRÅN HUVUDSTABEN. {' '.join(out)}", staff=tuple(staff)) if out else None

    def _friend_report_message(self, world: World, boat, a: Assignment, item: FriendReport) -> RadioMessage:
        """En annan båts rapport (7.6 (g)): vad den sett, räknat från stabens bild av vårt läge, och läget till plottet."""
        name = boat_name(item.boat_id) + (" UNDER STABENS BEFÄL" if is_staff(world, item.boat_id) else "")
        ox, oy, words = self._origin(world, boat, a)
        at = f"CIRKA {round(distance(ox, oy, item.x, item.y))} SJÖMIL {_compass(bearing_to(ox, oy, item.x, item.y))} {words}"
        moving = item.course is not None and round(item.speed or 0) >= 1
        c10 = int(round((item.course or 0.0) / 10.0) * 10) % 360
        motion = f", KURS CIRKA {c10:03d}, FART {round(item.speed or 0)} KNOP" if moving else ""
        # spanarens konvoj (KM2) är vår: läget i vår order blir det nya. Har han fått en ny uppgift (GU3) är det något annat han ser
        ours = self.mates(boat.id, item.boat_id) and (self.assignments[item.boat_id].task is None or self._coop_task(self._pair_of(boat.id), item.boat_id) is not None) \
            and a.task is not None and a.task.kind == "anfall" and item.what in CONVOY_WORDS
        place = a.task.name if ours else f"{item.what.lower()} ({boat_name(item.boat_id)})"
        return RadioMessage(FRIEND_REPORT_TEXT.format(name=name, clock=self._clock(item.t), what=item.what, at=at,
                                                      motion=motion), {},
                            (place, item.x, item.y, item.sigma, item.t),
                            (float(c10), float(round(item.speed))) if moving else None)

    def pending(self, world: World, boat=None) -> list[RadioMessage]:
        boat, a = self._for(world, boat)
        self._ice_due(world, boat, a)
        # en gammal order byts först när båten hör staben (`deliver`), men något sänds: det kan stympas och missas som annars
        old = a.task if self._stale(world, boat, a) else None
        out = [m for item in a.queue
               if (m := self._text(world, boat, a, item) if old is None or item is not old else self._renewed(a)) is not None]
        return out + [m for m in (self._deeds_message(world, boat, a), self._comrades_message(world, boat, a)) if m is not None]

    def _renewed(self, a: Assignment) -> RadioMessage | None:
        """Början av telegrammet i stället för en gammal order: numret är detsamma, men vad det blir är inte bestämt."""
        return None if self._leaves(a) else RadioMessage(f"FRÅN HUVUDSTABEN. UPPGIFT {a.n}.")

    def deliver(self, world: World, boat=None) -> list[RadioMessage]:
        boat, a = self._for(world, boat)
        self._ice_due(world, boat, a)
        self._order_due(world, boat, a)
        out = []
        comrades = self._comrades_told(a)
        for item in a.queue:
            m = self._text(world, boat, a, item)
            if m is None:
                continue
            out.append(m)
            if isinstance(item, CompanyWord):
                self._company_heard(world, boat, item)
            if isinstance(item, (Notice, StaffWarning, Intel, FriendlySub, FriendlyBoat, StaffBoats, FriendReport, HeldNews,
                                 CrisisNews, AreaReply, TaskReply, ElsewhereNews, SignalItem, FollowWord, PictureNews, CompanyWord)) \
                    or item == PATROL:
                pass
            elif isinstance(item, ConfirmAsk):
                self._confirm_heard(world, boat)
            elif isinstance(item, CoopAsk):
                if (p := self._pair_of(boat.id)) is not None and p.n == item.n:
                    p.heard[boat.id] = world.time
            elif item == "recall":
                self._recalled(world, boat, a)
            elif isinstance(item, Transfer):
                if a.task is not None:
                    self._resolve_for(world, a, "inställd")
            else:
                a.told_t, a.rested_s = world.time, 0
                if item.kind == HUNTED:         # tiden räknas från telegrammet, också när det kom ett tillfälle för sent
                    item.t_done = world.time + HUNT_MAX_S + PACE_REACH_S
                elif item.kind == TAIL:
                    self._tail_told(world, item)
                elif item.kind in (DUEL, DECOY):        # telegrammet lovar tre timmar från nu, med stabens marginal som när ordern skrevs
                    item.t_done = world.time + (DUEL_MAX_S if item.kind == DUEL else DECOY_MAX_S) + 3600
                    for ai in self._tail_ais(world, item) if item.kind == DUEL else ():
                        ai.until = max(ai.until, item.t_done)       # ubåten stannar lika länge: annars gick den hem före klockslaget i telegrammet
        a.queue, a.unheard = [], False
        if comrades or a.comrades is not None:
            a.comrades = comrades
        if (m := self._deeds_message(world, boat, a)) is not None:
            self._deeds_told(world, a, m)
            out.append(m)
        if (m := self._comrades_message(world, boat, a)) is not None:
            self._note_comrades(a, m.world)
            out.append(m)
        return out

    def _recalled(self, world: World, boat, a: Assignment) -> None:
        """Båten har fått hemkallelsen."""
        a.recalled = True
        world.mission.setdefault("recalled_boats", []).append(boat.id)
        if a.task is not None:
            self._resolve_for(world, a, "inställd")

    # ------------------------------------------------------------------ steget
    def step(self, world: World) -> None:
        if self.tdef.hunt:
            self._hunt_consequences(world)
        if world.time % STEP_S:
            return
        if world.epoch is not None:
            world.epoch.step(world, self)
            skiktet.step(world, self.adef.key)          # språngskiktet över dygnet (UT4)
            self._tell_elsewhere(world)
        self._spawn_due(world)
        self._boat_torpedoes(world)
        self._moves_on(world)
        self._staff(world)
        self._pace(world)
        self._sinkings(world)
        self._note_deeds(world)
        self._evidence_step(world)
        self._seen(world)
        for x, y in self._sunk_search:      # efter `_seen`: beredskapen har stigit för sänkningen
            self._search(world, x, y, AIR_SINK_SIGMA_NM)
        self._sunk_search = []
        self._readiness_acts(world)
        self._rhythm_acts(world)
        self.buoys.step(world, self)
        self._broken_off(world)
        self._calm_down(world)
        self._cleanup(world)
        if self.sub_searches:
            self._sub_searches_done(world)
        self.fleet.step(world)
        self.subs.step(world, attack=self._ssn_weapons_free(),
                       destroyers=[ai for ai in world.ais if isinstance(ai, DestroyerAI) and ai.search is None
                                   and ai not in self._leaving_ais()],
                       aircraft=self.air.current if self.air is not None else None)

    def _ssn_weapons_free(self) -> bool:
        """Jaktubåten skjuter utan att själv ha hört oss skjuta (3.12): i krig, när vi sänkt ett fartyg i området (efter
        en sänkning är det fria vapen mot ubåtar). Stark beredskap räcker inte: med den sköt den 2 av 16 botar i sank
        på 24 h utan att någon hört den, på pejlingar och jakter som inte är något angrepp."""
        return self.at_war and bool(self._sunk_seen)

    def _leaving_ais(self) -> list:
        """Jagarna som går hem (patruller och jaktgrupper som är klara): de håller ingen B-36 nere."""
        return [ai for g in (*self.patrols, *self.hunters, *self.guests) if g.leaving for ai in g.ais]

    def _near_any(self, world: World, vessels: list, ais: list) -> bool:
        for b in world.boats:
            o = b.state
            if any(not v.sunk and distance(o.x, o.y, v.state.x, v.state.y) < REMOVE_NM for v in vessels):
                return True
            if any(world._hunting_us(ai, boat=b) for ai in ais if isinstance(ai, DestroyerAI)):
                return True
        return False

    def _broken_off(self, world: World) -> None:
        """En jagare som brutit en jakt (`DestroyerAI.gave_up_t`: inte kommit in på länge, eller fällt sitt förråd)
        går hem med sin grupp, patrull eller jaktgrupp; patrullen ersätts när beredskapen vill (`_patrol`). Blockadlinjens
        jagare går tillbaka till sin plats på linjen och tar upp jakter igen efter `PICKET_REST_S`."""
        rest = [ai for g in self.pickets for ai in g.ais]
        if self.adef is not None and self.adef.guard is not None:
            rest += self._guard_boats(world)        # bevakningen stannar i sin ruta (7.1)
        for ai in rest:                 # linjen: tillbaka till sin plats, efter en timme med fyllt förråd
            if ai.gave_up_t is not None and world.time - ai.gave_up_t >= PICKET_REST_S:
                ai.gave_up_t, ai.patterns = None, PATTERNS
        for g in (*self.patrols, *self.hunters, *self.guests):
            if g.leaving or not any(ai.gave_up_t is not None for ai in g.ais):
                continue
            g.leaving = True
            for ai in g.ais:
                ai.box = self._home_box(ai)
                ai.datum, ai.state, ai.search = None, "patrol", None
                if ai.gave_up_t is None:
                    ai.gave_up_t = world.time

    def _cleanup(self, world: World) -> None:
        held = {id(a.task) for a in self.assignments.values() if a.task is not None}
        for t in self.tasks:
            if t.result is None or t.removed or id(t) in held:
                continue
            if self._near_any(world, t.vessels, t.ais):
                continue
            t.removed = True
            if t.kind in UNTOLD:            # vraken ligger kvar, som kalenderns ubåt (`subpatrol`)
                self._remove(world, [v for v in t.vessels if not v.sunk], t.ais, t.spawners)
                continue
            self._remove(world, t.vessels, t.ais, t.spawners)
        for g in [*self.hunters, *self.guests]:
            if not g.leaving and world.time >= g.until and \
                    not any(world._hunting_us(ai, boat=b) for ai in g.ais for b in world.boats):
                g.leaving = True
                for ai in g.ais:
                    ai.box = self._home_box(ai)
                    ai.datum, ai.state, ai.search = None, "patrol", None
            if g.leaving and self._gone_home(world, g):
                if g in self.guests:            # rörelsen är slut också om de försvann inne i området
                    self.guests.remove(g)
                    for t in self.tasks:
                        if t.result is None and t.vessels == g.vessels:
                            t.result = "borta"
                    continue                    # tas bort med rörelsen
                self.hunters.remove(g)
                self._remove(world, g.vessels, g.ais, [])

    # ------------------------------------------------------------------ beredskapen
    def _seen(self, world: World) -> None:
        """Tecknen på oss som höjer beredskapen: att jägarna får en båt (högst en gång per `SEEN_GAP_S`, hur
        många de än är), ett flygplan som själv hittar en båt (en gång per plan), och det som sänkts. Bara spelarnas båtar
        räknas: hittar fienden en medbåt blir havet inte farligare för dem (M10.2)."""
        now = world.time
        for ai in world.ais:
            vid = ai.vessel.id
            if getattr(ai.vessel, "airborne", False):
                # listan saknas i en äldre sparfil och hos helikoptern: då räknas fyndet
                boats = getattr(ai, "found_boats", ())
                if getattr(ai, "found", False) and vid not in self._aware and \
                        (not boats or any(not is_staff(world, b) for b in boats)):
                    self._aware.add(vid)
                    self.readiness.rise(now, "flyg")
                continue
            # jagas en medbåt blir havet inte farligare för spelarna (M10.2)
            has = not ai.vessel.sunk and any(world._hunting_us(ai, boat=b) for b in players(world))
            if has and vid not in self._aware:
                self._aware.add(vid)
                if now - self._seen_t >= SEEN_GAP_S:
                    self._seen_t = now
                    self.readiness.rise(now, "sedd")
            elif not has:
                self._aware.discard(vid)
        sunk = len(self._sunk_seen)
        if sunk > self._sunk_n:
            self.readiness.rise(now, "sänkt", sunk - self._sunk_n)
            self._sunk_n = sunk

    def _readiness_acts(self, world: World) -> None:
        """Det beredskapen styr: patrullerna, hur fort flyget kommer igen, stabens telegram."""
        now = world.time
        level = self.readiness.at(now)
        if self.air is not None and self.air.current is None and self.air.next_t >= 0:
            self.air.next_t = min(self.air.next_t, now + int(AIR_GAP_S / (1.0 + level)))
        if now % PATROL_CHECK_S == 0:
            self._patrol(world, level)
        state = self.notice
        while state + 1 < len(NOTICES) and level >= NOTICE_AT[state]:
            state += 1
        while state > 0 and level < NOTICE_AT[state - 1] - NOTICE_HYST:
            state -= 1
        if state != self.notice:
            self.notice = state
            text = (ICE_NOTICES if self.under_ice else NOTICES)[state].format(area=self.area_name.upper())
            for b in world.all_boats:
                if b.sunk:
                    continue
                a = self.assignment(b)
                a.queue = [i for i in a.queue if not isinstance(i, Notice)] + [Notice(text)]

    def _rhythm_acts(self, world: World) -> None:
        """Sambandstiderna (3.10): efter varje sambandstid prövas om båten pejlades vid den (en till i rad, annars en
        mindre); strax före nästa sätts flyget in mot den senaste pejlplatsen för en båt fienden lärt känna."""
        now = world.time
        lo, hi = RHYTHM_SPAN_S
        while self._rhythm_i < len(self.report_windows) and now >= self.report_windows[self._rhythm_i] + hi:
            w = self.report_windows[self._rhythm_i]
            self._rhythm_i += 1
            for boat in world.boats:
                r = self.rhythm.setdefault(boat.id, Rhythm())
                if any(w - lo <= t <= w + hi for t in r.heard):
                    r.n += 1
                else:
                    r.n = max(0, r.n - 1)
                r.heard = [t for t in r.heard if t > w + hi]
                if r.n < RHYTHM_N:
                    r.warned = False
                elif not r.warned and not boat.sunk:
                    r.warned = True
                    self.assignment(boat).queue.append(StaffWarning(RHYTHM_TEXT.format(area=self.area_name.upper())))
        if self._rhythm_i >= len(self.report_windows) or self.air is None:
            return
        w = self.report_windows[self._rhythm_i]
        if not 0 <= now - (w - RHYTHM_LEAD_S) < STEP_S:      # en gång, i steget då det är dags
            return
        for boat in world.boats:
            r = self.rhythm.get(boat.id)
            if r is not None and r.n >= RHYTHM_N and r.datum is not None and not boat.sunk \
                    and draws_hunters(self, world, boat.id, *r.datum):
                if self.air_cue is None or now < self.air_cue[0]:
                    self.air_cue = (now, *r.datum, RHYTHM_SIGMA_NM)
                world.mission["war_rhythm_air"] = world.mission.get("war_rhythm_air", 0) + 1
                break

    def _patrol(self, world: World, level: float) -> None:
        """Så många jagare patrullerar området som beredskapen säger; de som blir över går hem. Kustområdena (7.1):
        efter områdets `PatrolDef`, och den fasta bevakningens båtar lyssnar bara i lugn de också. Under isen (7.2)
        patrullerar inga jagare."""
        if self.under_ice:
            return
        pd = self.adef.patrol if self.adef is not None else None
        if pd is None:
            want = min(PATROL_MAX, PATROL_BASE + int(level / PATROL_STEP))
        else:
            want = min(pd.max, pd.base + int(level / pd.step))
        active = [g for g in self.patrols if not g.leaving]
        quiet = level < NOTICE_AT[0]
        for g in active:            # i lugn lyssnar de bara; pingar när de söker eller beredskapen är ökad
            for ai in g.ais:
                ai.quiet_patrol = quiet
        if self.adef is not None and self.adef.guard is not None:
            for sp in world.spawners:
                for ai in getattr(sp, "boats", ()) if isinstance(sp, HarborDefense) else ():
                    ai.quiet_patrol = quiet
        if len(active) < want:
            self._send_patrol(world)
        elif len(active) > want:
            idle = [g for g in active if not any(ai.aware() for ai in g.ais)]
            if idle:
                g = idle[-1]
                g.leaving = True
                for ai in g.ais:
                    ai.box = self._home_box(ai)
                    ai.datum, ai.state = None, "patrol"
        for g in list(self.patrols):
            if g.leaving and self._gone_home(world, g):
                self.patrols.remove(g)
                self._remove(world, g.vessels, g.ais, [])

    def _send_patrol(self, world: World) -> None:
        """En jagare kommer in från Kubasidan (söder) och patrullerar en ruta i området. Kustområdena (7.1): från en
        av områdets baser till en av dess rutor (`area.PatrolDef`)."""
        self._patrol_n += 1
        rng = random.Random(self.rng.random())
        pd = self.adef.patrol if self.adef is not None else None
        if pd is not None:
            self._send_area_patrol(world, rng, pd)
            return
        side = PATROL_BOX_NM
        x0, y0 = rng.uniform(0.0, self.area - side), rng.uniform(0.0, self.area - side)
        sx = rng.uniform(0.2, 0.8) * self.area
        v = Vessel(f"PD{self._patrol_n}", "destroyer",
                   ShipState(x=sx, y=-3.0, course=bearing_to(sx, -3.0, x0 + side / 2, y0 + side / 2),
                             speed=PATROL_KN, turn_rate=2.0, accel=0.3, max_speed=32),
                   side="enemy", has_radar=True)
        ai = DestroyerAI(v, random.Random(rng.random()), area=self.area, patrol_speed=PATROL_KN,
                         box=(x0, y0, x0 + side, y0 + side))
        self.world_rules(ai)
        ai.quiet_patrol = self.readiness.at(world.time) < NOTICE_AT[0]
        world.contacts.append(v)
        world.ais.append(ai)
        self.patrols.append(HunterGroup([v], [ai], 10**9))

    def _send_area_patrol(self, world: World, rng: random.Random, pd) -> None:
        from .harbor import PatrolBoatAI
        box = rng.choice(pd.boxes)
        sx, sy = rng.choice(pd.bases)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        boat = pd.kind == "patrol"
        v = Vessel(f"PD{self._patrol_n}", pd.kind,
                   ShipState(x=sx, y=sy, course=bearing_to(sx, sy, cx, cy), speed=pd.speed_kn,
                             turn_rate=4.0 if boat else 2.0, accel=0.5 if boat else 0.3, max_speed=24 if boat else 32),
                   side="enemy", has_radar=True)
        cls = PatrolBoatAI if boat else DestroyerAI
        ai = cls(v, random.Random(rng.random()), area=self.area, patrol_speed=pd.speed_kn, box=box,
                 leash_nm=pd.leash_nm)
        self.world_rules(ai)
        ai.quiet_patrol = self.readiness.at(world.time) < NOTICE_AT[0]
        world.contacts.append(v)
        world.ais.append(ai)
        self.patrols.append(HunterGroup([v], [ai], 10**9))

    def _hunt_start(self, fx: float, fy: float, far: tuple[float, float]) -> tuple[float, float]:
        """Varifrån jaktgruppen kommer: i ett kustområde (7.1) från basen närmast platsen, inte från en slumpad bäring
        (som kunde ligga på land; inte i öppet hav, `PatrolDef.hunt_from_base` falskt, 7.4); dragningarna görs ändå, så
        att resten av strömmen är som i öppet hav."""
        sx, sy = super()._hunt_start(fx, fy, far)
        pd = self.adef.patrol if self.adef is not None else None
        if pd is None or not pd.bases or not pd.hunt_from_base:
            return sx, sy
        return min(pd.bases, key=lambda b: distance(fx, fy, *b))

    # ------------------------------------------------------------------ följderna
    def _hunt_consequences(self, world: World) -> None:
        """Som krigspatrullens, för varje båt i området."""
        now = world.time
        ids = {b.id for b in world.boats}
        for em in world.emissions:
            if em.kind != "hf" or em.source_id not in ids or (em.t, em.x) in self._seen_hf:
                continue
            self._seen_hf.add((em.t, em.x))
            if self.rng.random() >= df_probability(em.duration):
                continue
            sigma = df_sigma(em.duration)
            fx, fy = em.x + self.rng.gauss(0, sigma), em.y + self.rng.gauss(0, sigma)
            world.mission["war_df"] = world.mission.get("war_df", 0) + 1
            world.tally("war_df", em.source_id)         # slutrapporten per båt (M5.4)
            if (sender := next((b for b in world.boats if b.id == em.source_id), None)) is not None:
                facit.found(world, sender, "sändning", s=em.duration)
            if self.report_windows:
                r = self.rhythm.setdefault(em.source_id, Rhythm())
                r.heard.append(em.t)
                r.datum = (fx, fy)
            level = self.readiness.at(now)              # före pejlingen: så redo var de
            if not is_staff(world, em.source_id):
                self.readiness.rise(now, "pejlad")
            spot = 0
            if world.epoch is not None and not is_staff(world, em.source_id):
                fx, fy, sigma, spot = self._spot(world, em.source_id, Fix(now, fx, fy, sigma, em.duration))
            if draws_hunters(self, world, em.source_id, fx, fy):
                self._cue_air(world, fx, fy, sigma + 0.5)
                self._search(world, fx, fy, sigma, level, spot, em.source_id)
        self._air_follow(world)

    def _spot(self, world: World, boat_id: str, fix: Fix) -> tuple[float, float, float, int]:
        """Nätets nya fix med de förra från samma plats (RA5): platsen, dess fel och hur tydlig den är (`pejlplatsen.weight`).
        Fiendens bild: fixen, aldrig vårt sanna läge."""
        old = [f for f in self.fixes.get(boat_id, ()) if fix.t - f.t <= SPOT_S]
        self.fixes[boat_id] = [*old, fix]
        here = [*same_place(old, fix.x, fix.y, fix.t), fix]
        spot = weight(here)
        if world.epoch.phase not in (CRISIS, WAR):      # i fred och efter avtalet: en tätare och längre sökning, men ingen andra grupp
            spot = min(spot, 1)
        if spot:
            world.mission["war_spots"] = world.mission.get("war_spots", 0) + 1
        return (*center(here), spot) if spot else (fix.x, fix.y, fix.sigma, 0)

    def _sinkings(self, world: World) -> None:
        """Som krigspatrullens, och jaktgruppen till platsen (3.11; efter beredskapen, i steget)."""
        before = set(self._sunk_seen)
        super()._sinkings(world)
        for v in world.contacts:
            if v.id in self._sunk_seen and v.id not in before:
                self._sunk_search.append((v.state.x, v.state.y))

    def _search(self, world: World, fx: float, fy: float, sigma: float, level: float | None = None,
                spot: int = 0, boat: str | None = None) -> None:
        """Fienden söker (3.11) kring sin bild av platsen (pejlfixet eller sänkningen, inte vårt sanna läge): söker en
        jaktgrupp redan flyttar den sökningen hit och söker längre; annars kommer en ny (spärrtiden och avståndet
        efter beredskapen `level` före tecknet) och söker i en växande ring, åt var sitt håll, tills beredskapens tid
        gått (`SEARCH_BASE_S` + `SEARCH_PER_LEVEL_S` per steg, efter tecknet). `spot` (RA5): så tydlig är platsen vi sänt
        från; då stannar ringen kring den och de söker längre. `boat`: vems sändning det var (None: en sänkning)."""
        now = world.time
        self.buoys.note(now, fx, fy, sigma)
        if level is None:
            level = self.readiness.at(now)
        until = now + int(min(SEARCH_MAX_S, SEARCH_BASE_S + SEARCH_PER_LEVEL_S * self.readiness.at(now))) + SPOT_LONGER_S * spot
        ring = {"grow_kn": SPOT_GROW_KN, "r_max": SPOT_RING_NM} if spot else {"grow_kn": SEARCH_GROW_KN}
        if self.under_ice:
            self._sub_search(world, fx, fy, sigma, level, until, spot, boat)
            return
        active = [g for g in self.hunters if not g.leaving]
        if active:
            for g in _searching(active, boat, spot):
                _extend(g, until, spot, boat)
                for ai in g.ais:
                    if ai.search is not None:
                        ai.search.restart(fx, fy, now, sigma + 1.0, **ring)
                    if ai.datum is None and not ai.vessel.sunk:
                        ai.start_hunt(fx, fy, 50.0, sigma + 1.0, t=now)
            world.mission["war_search_moved"] = world.mission.get("war_search_moved", 0) + 1
            if not self._second(len(active), spot, now - self.last_hunt_t):
                return
        elif now - self.last_hunt_t < self._hunt_gap(level, spot):
            return
        self.last_hunt_t = now
        k = max(0.4, 1.0 - HUNT_CLOSER * level)
        self._send_hunters(world, fx, fy, sigma, far=(HUNT_FAR_NM[0] * k, HUNT_FAR_NM[1] * k))
        g = self.hunters[-1]
        g.until, g.boat, g.longer = until, boat, SPOT_LONGER_S * spot
        for i, ai in enumerate(g.ais):
            ai.search = RingSearch(fx, fy, now, sigma + 1.0, turn=1 if i % 2 == 0 else -1, **ring)
            self.world_rules(ai)

    def _hunt_gap(self, level: float, spot: int) -> float:
        """Så länge väntar nästa grupp: kortare med beredskapen, och när platsen är tydlig (RA5)."""
        return HUNT_GAP_S / (1.0 + HUNT_FASTER * level) / (1.0 + spot)

    def _second(self, out: int, spot: int, since: int) -> bool:
        """Kommer en andra grupp till den som söker? Bara vid den tydligaste platsen (RA5), `since` s efter den första."""
        return spot >= 2 and out == 1 and since >= SPOT_SECOND_S

    def _sub_search(self, world: World, fx: float, fy: float, sigma: float, level: float, until: int,
                    spot: int = 0, boat: str | None = None) -> None:
        """Under isen (7.2): fienden leder den närmaste jaktubåten i området till sin bild av platsen, där den patrullerar
        en ruta kring fixet till `until`; finns ingen kommer en in från områdets ubåtspatrull (spärrtiden efter
        beredskapen, som jaktgrupperna)."""
        now = world.time
        r = sigma + SUB_SEARCH_MARGIN_NM
        box = (fx - r, fy - r, fx + r, fy + r)
        out = [s for s in self.sub_searches if not s.ai.vessel.sunk and now < s.until]
        # en som redan söker flyttar sökningen hit och söker längre
        for s in _searching(out[::-1], boat, spot):
            s.ai.box, s.ai.target = box, None
            _extend(s, until, spot, boat)
            s.ai.until = max(s.ai.until, until)
        if out:
            world.mission["war_search_moved"] = world.mission.get("war_search_moved", 0) + 1
            if not self._second(len(out), spot, now - max(s.since for s in out)):
                return
        ssns = [ai for ai in self.subs.ais if isinstance(ai, PatrolSSN) and not ai.vessel.sunk
                and not ai.leaving(now) and all(ai is not s.ai for s in out)]
        if not ssns:
            sp = next((p for p in self.adef.subs if p.kind == "ssn"), None)
            if sp is None or now - self.last_hunt_t < self._hunt_gap(level, spot):
                return
            self.last_hunt_t = now
            ai = self.subs.enter(world, Event(now, "ubåt", sp.name, self.rng.random(), stay_s=until - now), sp)
            if ai is None:
                return
            ssns = [ai]
        ai = min(ssns, key=lambda a: distance(a.vessel.state.x, a.vessel.state.y, fx, fy))
        self.sub_searches.append(SubSearch(ai, ai.box, until, now, boat, SPOT_LONGER_S * spot))
        ai.box, ai.target = box, None
        ai.until = max(ai.until, until)
        world.mission["war_sub_search"] = world.mission.get("war_sub_search", 0) + 1

    def _sub_searches_done(self, world: World) -> None:
        """Jaktubåtarna vars sökning under isen är slut går tillbaka till sin egen ruta (7.2)."""
        for s in list(self.sub_searches):
            if s.ai.vessel.sunk or world.time >= s.until:
                s.ai.box, s.ai.target = s.home, None
                self.sub_searches.remove(s)

    def _air_follow(self, world: World) -> None:
        from .enemy import Datum
        now = world.time
        if self.air_cue is not None and self.air is not None:
            t0, x, y, sigma = self.air_cue
            cur = self.air.current
            if cur is None and self.air.next_t > t0:
                self.air.next_t = t0
            elif cur is not None and now >= t0 and not cur.vessel.gone and cur.state != "leave":
                if cur.datum is None or cur.datum.sigma > sigma or now - cur.datum.t > 600:
                    cur.datum = Datum(x, y, 50.0, sigma, now)
                self.air_cue = None
