"""Världens områden på servern: en process per aktivt område (`docs/historik/VARLDEN.md` § 10, planens M5.1).

Ett område utan båtar har ingen process, bara en sparfil (`<datamapp>/omraden/<nyckel>.json.gz`, `server/sparande.py`
med säkerhetskopiorna och arkivet, M5.5). Lobbyn (`server/app.py`) startar områdets process när en båt går in
(`{"op": "enter", "area": "karibien"}`), och ber den spara och stänga när den sista går. Processen läser sparfilen om
den finns (`Sea.from_state`, `sim/state.py`), eller den senaste säkerhetskopia som går att läsa, annars bygger den
området ur ett frö. Världen börjar om (en ny epok, `Area._new_epoch`) när havets tid är slut eller alla båtar slutat,
och vid en driftsättning som inte går att migrera: filens epok är äldre än kodens (`sim.state.EPOCH`), eller ingen fil
går att läsa. Den gamla världen står kvar i arkivet, och kaptenerna som hade en båt där får veta det i hälsningen
(`epoch_end`).

Delarna:
- `Area`: området i en process, utan nät och utan processer (testerna kör den direkt): rummet (`sim.net.Room`) med
  båtarna, anslutningarna som nummer, klockan (`sim.net.Clock`) och sparandet. Båten hör till spelarens nyckel
  (`server/spelare.py`, M5.2): den sparas med havet som nyckelns SHA-256, så att spelaren får tillbaka sin båt också
  efter att området stängts, och ingen annan nyckel får den. Platsens egen nyckel (`Seat.token`, rummens) går aldrig
  till klienten här.
- `main` (`python -m server.omrade NYCKEL FIL FRÖ`): processen. Order på stdin, en JSON-rad per meddelande
  (`enter` med `player`, `msg`, `leave`, `close`); svaren på stdout som ramar (`frame`): en rubrik `"<anslutning> <sort> <längd>\\n"`
  och sedan texten, sorterna `o` (skicka till anslutningen), `e` (fel: stäng anslutningen), `f` och `k` (en båt har lämnat området, eller kommit in,
  `server/overfarter.py`), `t` (en frånvarande kaptens plats har gått till en annan, `server/overgivna.py`), `b` (kaptenen på
  anslutningen har förlorat sin plats och inte fått veta det: ingen ny båt, lobbyn säger det), `w` (området är
  fullt: båten väntar vid kanten), `l` (området är laddat, med havets tid: lobbyn startar nästa), `g` (havets tid, var `SAY_SEA_S`), `p` (pulsen, var `BEAT_S`: processen går, med
  dess last och antalet medbåtar, `server/medbatar.py`), `q` och `s` (en order är
  verkställd, eller låg för länge i röret och gavs inte, `server/forbindelse.py`), `m` (kaptenerna har röstat för att en båt omplaceras, `server/omplacering.py`) och `x` (sparat, stänger).
  Allt annat som skrivs till stdout går till stderr. Tar stdin slut (lobbyn borta) eller kommer SIGTERM/SIGINT:
  spara och sluta. Området sparas också när en kapten går, strax efter att en fått en ny båt och var 5:e spelminut (`SAVE_EVERY_GAME_S`), så att en
  process som dödas (minnet, systemd) bara förlorar det senaste. En rad som inte går att läsa hoppas över; faller
  klockan sparas området och processen slutar. Faller den igen, inom två spelminuter, öppnas havet nästa gång ur kopian från
  före det första fallet (`Area._go_back`). Hänger den dödar lobbyn processen, och det räknas som ett fall (`AreaProcess._note_hang`).
- `AreaProcess` och `Areas`: lobbyns sida, en process per område.

Felsökningen (planens V3): rummet för en journal (`Room.journal`: order, kaptenen in och ut, starpom, vilan, nya båtar,
takten) och kaptenernas markeringar (`fel <text>`, `Room.note`), som sparas med området. En markering sparar området
genast och lägger en kopia i `omraden/fel/` (`sparande.Store.mark_copy`). `kalibrering/spela_upp.py` öppnar filen och
spelar upp havet som servern spelade det.

Händelseloggen (planens A2, `server/handelser.py`): processen skriver `<datamapp>/logg/<område>.jsonl`: kaptenerna in
och ut (med spelarnyckelns och adressens hash, som lobbyn skickar med `enter`), `fel`, epoken, och det `Watch` läser ur
sanningen efter varje steg (skarpa skott, sänkningar, hemkallelser, krisen). `k114-admin batar` frågar processen
(`AreaProcess.ask`, svaret som ram av sorten `a`), och `starta-om` byter huvudfilen mot en kopia (`Areas.restart`).

Inga namn eller adresser i filen: havet, båtarna och ägarnas nycklar som SHA-256 (`docs/historik/FLERSPEL.md` § 4). Av
kaptenernas egen text står där bara det uppspelningen behöver (SP1): orderna i journalen, bara så långt bak som den äldsta
kopian (`_forget_text`), utan det som inte är order (`CommandRegistry.readable`), och början av `fel`-texten
(`sim.net.MARK_CHARS`). Arkivet har ingen av dem (`sparande.without_text`). Fröet går aldrig
till klienten: det bygger havets sanning (kalendern, konvojerna, botten). Hälsningens `seed` är ett eget nummer
(`Area.public`, telegrammets nummer).
"""
from __future__ import annotations

import asyncio
import contextlib
import gc
import json
import math
import os
import random
import secrets
import shutil
import signal
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Awaitable, Callable, Container, Iterable, Iterator

from sim.epok import AGREEMENT, INCIDENT_GAP_S
from sim import paret
from sim.net import CABIN_LEAVE_S, IDLE_LEAVE_S, MARK_CHARS, SHARED_SCALE_CAP, Clock, Room, Seat
from sim.overfart import AREA_NAMES, PASS_AREAS
from sim.ownship import boat_name
from sim.sea import Sea
from sim.state import EPOCH
from sim.weapons import Torpedo

from . import felplats, forbindelse, handelser, intradet, sparande
from .berattelser import pack
from .handelser import EventLog, Stay, Watch, short
from .last import SHORT_S, Load
from .medbatar import Crew, Governor, from_env
from .omplacering import Moves
from .spelare import NO_KEY, owner, valid_key
from .varldslaget import PEACE_END, REBUILD_AWAY_S, REBUILD_BEHIND_S, owners_of

FORMAT = "k114-omrade"
VERSION = 9                     # 2 (M5.2): båten hör till spelarens nyckel (`owner`), inte till platsens; 3 (M5.5): epoken;
                                # 4 (M5.5 rättat): skälet per tidigare ägare (`former`); 5 (V3): rummets journal och
                                # kaptenernas markeringar (`fel`), för `kalibrering/spela_upp.py`; 6 (7.7): överfarterna;
                                # 7 (7.10): `seen` är när kaptenen senast var ombord (förut när han gick in), och `fransagna`;
                                # 8 (7.8): hur den förra epoken slutade (`forra`), dagen havet började (`start`), kaptenernas
                                # nummer i epoken (`kaptener`); 9 (V1): händelserna till världens läge (`handelser`), och
                                # `epoch` är världens nummer (`server/varldslaget.py`)
CLOSE_TIMEOUT_S = 20.0          # så länge väntar lobbyn på att ett område sparat och stängt när den själv stänger (`AreaProcess.close`)
START_TIMEOUT_S = 20.0          # så länge väntar lobbyn högst på att ett område laddats innan den startar nästa (V2): det tar någon
                                # sekund, och ett som hänger ska inte hålla kvar den som vill in i ett annat (S4)
ASK_TIMEOUT_S = 60.0            # lobbyns fråga om en spelares båt: processen kan behöva starta och läsa filen först
BEAT_S = 5.0                   # så ofta säger processen att den går, också när havet står still (ramen `p`)
ALIVE_S = 8.0                  # hörs den inte så länge hänger den: inget livstecken till klienterna (under forbindelse.LIFE_S)
# En process som inte hörts på så länge hänger för gott: lobbyn dödar den, och havet öppnas igen ur sin fil. En långsam gör det
# inte: den hörs mellan varje steg av klockan, och en sparning eller ett nytt hav tar sekunder. Räknat i lobbyns egna
# varv (`AreaProcess._quiet`), så att en dator i viloläge eller en lobby som själv stått still inte är processens tystnad.
HUNG_S = 60.0
LOAD_HUNG_S = 180.0            # … medan den läser in havet: då säger den inget förrän det är klart
WATCH_S = 1.0                  # så ofta ser lobbyn efter
SLOW_LAP = 1.5                 # tog lobbyns egna varv så många gånger längre under tystnaden var datorn långsam: inget fel i havet
SAY_SEA_S = 30                 # så många spelsekunder går havet innan processen säger var det är (ramen `g`)
SAVE_EVERY_GAME_S = 300.0       # området sparas under spelet var 5:e spelminut (en process kan dö utan att hinna spara)
SAVE_MIN_REAL_S = 30.0          # … men högst var 30:e verklig sekund (i hög tidskomprimering)
SAVES_GAP_S = 600.0             # så glest antecknas sparningarna i filen (`Area._forget_text`)
MARK_SAVE_GAP_S = 30.0          # en markering (`fel`) sparar genast, men högst var 30:e verklig sekund: fler går med nästa


# ---------------------------------------------------------------------- områdena
# Världens områden (`sim.area.AREAS`) som går att gå in i, med högst `BOATS` båtar var (M5.4), och högst
# `MAX_WORLD_BOATS` anslutna kaptener i alla områdena tillsammans (7.10; lasten mätt i docs/SERVER.md). Taket räknar dem som
# är inne (anslutningarna), som menyn, inte båtarna: en båt vars kapten är borta håller bara sin plats i sitt område.
# De står i menyn i den här ordningen, och en ny båt börjar i det hav spelaren väljer (H2). En spelare har en båt i
# världen åt gången: lobbyn frågar innan han lämnar den för ett annat hav (`app.Server._elsewhere`).
WORLD_AREAS = ("karibien", "clyde", "nord3", "norska")
# Verkstaden (H2): hamnen från 7.6, Kolafjorden med åtta båtar vid kajen och provturen, går bara att öppna på en lokal
# server med miljövariabeln satt (`K114_HAMNEN=1`), och menyn visar den bara i utvecklingsläget mot en sådan server. Den
# riktiga servern sätter den aldrig; där stänger lobbyn en hamn som blivit kvar i datamappen (`server/hamnen.py`).
HARBOR = "kola"
HARBOR_ENV = "K114_HAMNEN"
# Områdena i klientens meny (planens 5.6, `web/exportera.py` ⇒ `ord.json` `meny.omraden`): raden och beskrivningen.
# Epoken, havets datum och kaptenerna inne frågar menyn servern om (`Areas.status`, `/k114/omraden`).
SEA_RULES = ("Upp till åtta kaptener, en båt var, och havet går vidare också när ni inte är ombord. Loggar ni ut tar starpom "
             "befälet, och båten väntar på er; är havet fullt kan er plats gå till en annan kapten när ni varit borta i ett "
             "dygn. Har ingen varit i havet på åtta timmar kan staben ha flyttat er till världens dag. "
             "Patrullen är två dygn från det ni går in. ")
# hur världen börjar, samma för alla haven (V1, `epok.WORLD_DAY`; testet jämför)
FROM_PEACE = ("Alla hav har samma läge: världen börjar i fred den 21 oktober, krisen kommer den 22 och är löst den 28, om den "
              "inte blir krig före det.")
AREA_MENU = {
    HARBOR: ("Hamnen – Poljarnyj (verkstad)", "Hamnen: kajen i Poljarnyj och Kolafjorden, oktober 1962",
             "Här börjar en ny båt. Starpom visar er runt vid kajen om ni vill. Sedan går ni ut genom fjorden, dyker, "
             "tar en fix, går till provdjup och tar kontakt med ett eget bevakningsfartyg: ungefär två timmar i "
             "spelets tid, fortare med tidskomprimering. Bara övningstorpeder ombord, och inga fiender. Upp till åtta "
             "kaptener, en båt var vid samma kaj."),
    "karibien": ("Karibien", "Karibien: kvadraterna norr om Kuba, oktober 1962",
                 "USA:s flotta norr om Kuba, i fred, kris och krig. Styrkor, konvojer och fiendens jakt går efter sin "
                 "egen tidtabell, och fienden minns det ni gör. " + SEA_RULES + FROM_PEACE),
    "clyde": ("Firth of Clyde", "Firth of Clyde: Skottlands västkust, oktober 1962",
              "Polarisbåtarna går ut från Holy Loch och in igen, och patrullbåtarna vaktar firthen. Så länge det är fred "
              "lyssnar ni och rapporterar, och avfyrar inget. " + SEA_RULES + FROM_PEACE),
    "nord3": ("Barents hav – under isen", "Barents hav: kvadraten Nord-3 under packisen, oktober 1962",
              "Isen ligger över er hela tiden. Amerikanska atomubåtar patrullerar, och ni sänder från vakar och råkar. "
              + SEA_RULES + FROM_PEACE),
    "norska": ("Norska havet", "Norska havet: väster om Nordnorge, oktober 1962",
               "NATO:s styrkor går över havet mot Nordnorge, i krig med konvojer, och jaktubåtar följer "
               "efter er akterifrån. " + SEA_RULES + FROM_PEACE),
}
# Mätningen av lasten med flera områden (planens 5.6, `kalibrering/omraden_last.py`): så många kopior av Karibien
# (`karibien_prov1` …, samma hav ur ett eget frö) går också att gå in i när miljövariabeln är satt. Bara för mätningen
# på den egna datorn; servern sätter den aldrig.
PROV_ENV = "K114_PROVOMRADEN"
PROV_PREFIX = "karibien_prov"
BOATS = 8
PASS_BOATS = 4                  # platserna i ett pass mellan haven (V4)
MAX_WORLD_BOATS = 12
# Tolv kaptener behöver minst 1 GB; tjänsten har `MemoryMax=1536M` (mätt, docs/SERVER.md § 6). Tjänstfilen läggs in av `deploy/installera.sh`
# som root, inte av utläggningen: är minnesgränsen lägre (den förra var 256M) gäller taket från före 7.10.
WORLD_MEMORY = 1 << 30
LOW_MEMORY_BOATS = 8
# Passen mellan haven (V4, `overfart.PASS_AREAS`): egna processer och sparfiler, men inga hav att välja. In kommer bara en båt
# med en överfart, eller den som redan har sin båt där. När den sista båten lämnat passet kastas det (`Area._behind`).
# (namnet, rubriken och beskrivningen till "Fortsätt i …" i menyn)
PASS_MENU = {
    "bjorno": ("Björnöpassagen", "Björnöpassagen: mellan Barents hav och Norska havet, oktober 1962",
               "Er båt är på väg genom passet. Fienden kan ha hydrofoner tvärs det, och bevakningsfartyg och flyg finns där. Djupt och "
               "långsamt hörs ni minst. Loggar ni ut tar starpom befälet, och båten väntar på er."),
    "giuk": ("Färö-Islandspassagen", "Färö-Islandspassagen: mellan Norska havet och Atlanten, oktober 1962",
             "Er båt är på väg genom passet mellan Island och Färöarna. Fienden kan ha hydrofoner på ryggen tvärs det, och "
             "bevakningsfartyg och flyg finns där. Djupt och långsamt hörs ni minst. Loggar ni ut tar starpom befälet, och båten väntar på er."),
}
AREA_FULL = "området är fullt"
NO_AREA = "det finns inget sådant område"
# början är en av klientens slutgiltiga (`anslutning.ts`): den som inte har någon båt i passet går in i världen i menyn
NOT_HERE = f"{NO_AREA} att börja i: ni har ingen båt i {{}}. Gå in i världen i menyn"
# en klientsida från före H2 frågar efter hamnen (dess `SLUTGILTIGA` känner början: den försöker inte igen)
HARBOR_CLOSED = f"{NO_AREA}: hamnen är stängd. Ladda om sidan och gå in i världen"
LEFT_BOAT = "servern tog er ur spelet: ni har lämnat båten för ett annat hav"      # en annan flik (`Area.give_up`)
NO_ANSWER = "servern hann inte svara, försök igen om en stund"
ON_ITS_WAY = "båten är på väg till ett annat hav, försök igen om en stund"      # klienten försöker igen av sig själv
OLD_WORLD_S = 60 * 60.0        # verklig tid: så länge spelar kaptenerna i ett öppet hav klart när världen tagit slut (V1)
WORLD_EVERY_S = 5.0            # verklig tid: så ofta säger ett öppet hav sin världstid och sina händelser till lobbyn (V1)
RESTART_AFTER_S = 15 * 60.0    # verklig tid: så länge får kaptenerna i ett hav som är slut läsa slutrapporten (7.8)
ABANDONED_S = 24 * 3600.0       # verklig tid: så länge är platsen säker för en kapten som är borta, också i ett fullt hav
ARRIVED_KEPT = 200              # så många överfarters nummer minns ett område (en packning som skickas igen)
WORLD_FULL = "världen är full, försök senare"
# kaptenerna som var kvar när världen började om, och den som vill in medan de läser slutrapporten (7.8): till menyn, båda
# med samma början (`SLUTGILTIGA` i `web/client/src/anslutning.ts`: klienten går inte in igen av sig själv)
SEA_OVER = "epoken är slut: en ny epok börjar, gå in igen i menyn"
SEA_ENDING = "epoken är slut: kaptenerna i havet läser slutrapporten, och världen börjar om inom {n} min"
OLD_WORLD = ("epoken är slut: kaptenerna i det här havet är kvar i den förra världen, högst {n} min till. Gå in i "
             "världen i menyn, så skickar staben er till ett annat hav")
# hur epoken slutade (`forra`, `former`): utfallet i sanningen → skälet; annars "havet" (ett hav utan epok, från före 7.8)
ENDS = {"epoch_over": "krigsslut"}
RESTARTING = "området startas om: gå in igen om en stund"          # `k114-admin starta-om` (klienten försöker igen)
# planens A3: en kapten som inte rört något på `IDLE_LEAVE_S` (klienten försöker inte igen: `web/client/src/anslutning.ts`)
IDLE_LEFT = f"ingen order och ingen tangent på {int(IDLE_LEAVE_S // 60)} minuter: starpom har befälet, och båten väntar på er"
CABIN_LEFT = IDLE_LEFT.replace(f"{int(IDLE_LEAVE_S // 60)} minuter", f"{int(CABIN_LEAVE_S // 60)} minuter")       # … och i hytten (UT2)
# havet öppnas ur en äldre kopia när klockan fallit så många gånger i rad (S2) …
FALLS_BACK = 2
FALL_NEAR_S = 120                       # … inom så många spelsekunder från förra gången, eller från att det öppnades


def next_fall(old: dict | None, t: float, opened: float | None, now: float) -> dict:
    """Minnet efter ett fall till: klockan föll, eller lobbyn dödade processen för att den hängde (`AreaProcess._note_hang`).
    t: havets tid; opened: havets tid när det öppnades, None: det hängde medan det lästes in. Långt från det förra börjar räkningen om.
    Inläsningen räknas för sig (`hangt`): en enda långsam är aldrig samma fel som att klockan föll, och rör inte det minnet."""
    old = old or {"hav": int(t), "i_rad": 0, "fore": now, "hangt": 0, "hangt_fore": now, "provar": None}
    if opened is None:
        if (trying := old["provar"]) is not None:       # kopian hängde också: nästa äldre
            return {**old, "fore": trying, "hangt_fore": trying, "provar": None}
        return {**old, "hangt": old["hangt"] + 1, "hangt_fore": old["hangt_fore"] if old["hangt"] else now}
    again = old["i_rad"] > 0 and (abs(t - old["hav"]) <= FALL_NEAR_S or t - opened <= FALL_NEAR_S)
    return {"hav": int(t), "i_rad": old["i_rad"] + 1 if again else 1, "fore": old["fore"] if again else now,
            "hangt": 0, "hangt_fore": now, "provar": None}


# till den som inte går in igen genast (V2): när staben flyttar båten (`Area._behind`)
_MOVED = f". Är alla borta i {int(REBUILD_AWAY_S // 3600)} timmar kan staben flytta den till världens dag"
IDLE_LEFT, CABIN_LEFT = IDLE_LEFT + _MOVED, CABIN_LEFT + _MOVED

# det som kan gå fel i en sparfil som går att läsa men har fel form (en bugg i det som skrev den)
SHAPE_ERRORS = (ValueError, KeyError, TypeError, AttributeError)


def harbor_open() -> bool:
    """Är verkstadens hamn öppen (`HARBOR_ENV`)?"""
    return os.environ.get(HARBOR_ENV, "") not in ("", "0")


def world_areas() -> tuple[str, ...]:
    """Områdena som går att gå in i: `WORLD_AREAS`, hamnen om `HARBOR_ENV` är satt, och mätningens kopior om `PROV_ENV` är det."""
    try:
        n = max(0, min(8, int(os.environ.get(PROV_ENV) or 0)))
    except ValueError:
        n = 0
    return WORLD_AREAS + ((HARBOR,) if harbor_open() else ()) + tuple(f"{PROV_PREFIX}{i}" for i in range(1, n + 1))


def all_areas() -> tuple[str, ...]:
    """Alla områden som lobbyn kan ha en process för: haven som går att välja (`world_areas`) och passen mellan dem (V4).
    Här letar lobbyn efter en spelares båt; menyn, omplaceringen och utläggningsprovet har bara `world_areas`."""
    return world_areas() + PASS_AREAS


def boats_of(key: str) -> int:
    """Platserna i området: `BOATS` i haven, `PASS_BOATS` i passen."""
    return PASS_BOATS if key in PASS_AREAS else BOATS


def memory_limit(proc: Path = Path("/proc/self/cgroup"), root: Path = Path("/sys/fs/cgroup")) -> int | None:
    """Tjänstens minnesgräns i byte (systemd:s `MemoryMax`, cgroup v2), eller None: ingen gräns, eller inte Linux."""
    try:
        path = next(row[3:] for row in proc.read_text().splitlines() if row.startswith("0::"))
        return int((root / path.lstrip("/") / "memory.max").read_text())
    except (OSError, StopIteration, ValueError):        # ValueError: "max", ingen gräns
        return None


def area_def_key(key: str) -> str:
    """Havsområdet (`sim.area.AREAS`) bakom ett område: mätningens kopior är Karibien."""
    return "karibien" if key.startswith(PROV_PREFIX) else key


MONTHS = ("januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober",
          "november", "december")


def area_date(key: str) -> str:
    """Dagen då områdets hav började före 7.8 (`AreaDef.date`)."""
    from sim.area import AREAS
    return AREAS[area_def_key(key)].date


def start_date(key: str) -> str:
    """Dagen då ett nytt hav börjar: världens första (`epok.EPOCH_AREAS`), i hamnen områdets."""
    from sim.area import AREAS
    from sim.epok import EPOCH_AREAS
    k = area_def_key(key)
    return EPOCH_AREAS.get(k, AREAS[k]).date


def start_clock(key: str) -> int:
    """Klockslaget när ett nytt hav börjar: världens första ögonblick i havets tid (V1), i hamnen områdets."""
    from sim.area import AREAS
    from sim.epok import EPOCH_AREAS
    k = area_def_key(key)
    return EPOCH_AREAS.get(k, AREAS[k]).start_clock


def sea_date(key: str, sea_s: int, began: str | None = None, clock: int | None = None) -> str:
    """Havets datum efter `sea_s` spelsekunder ("29 oktober"), ur dagen och klockslaget det började (`began`, `clock`;
    annars `start_date` och `start_clock`)."""
    import datetime
    day, month, year = (began or start_date(key)).split()
    start = datetime.date(int(year), MONTHS.index(month.lower()) + 1, int(day))
    d = start + datetime.timedelta(days=sea_day(key, sea_s, clock) - 1)
    return f"{d.day} {MONTHS[d.month - 1]}"


def sea_day(key: str, sea_s: int, clock: int | None = None) -> int:
    """Havets dygn efter `sea_s` spelsekunder, 1 den första dagen: räknat som `sea_date`, efter klockan (dygnet
    byter vid midnatt, inte 24 h efter starten 06.30), så att dygnet och datumet i menyn alltid hör ihop."""
    return int(((start_clock(key) if clock is None else clock) + sea_s) // 86400) + 1


class AreaFull(Exception):
    """Lobbyns nej: området eller världen har så många båtar som servern bär."""


class NoAnswer(AreaFull):
    """Området svarade inte i tid (eller dog under frågan): spelaren kan ha fått, eller få, en båt där."""

    def __init__(self) -> None:
        super().__init__(NO_ANSWER)


class SeaHangs(NoAnswer):
    """Havets process hörs inte (`AreaProcess.hangs`): inget har skickats till den, så spelaren kan inte ha fått en båt där."""


def build_area(key: str, rng: random.Random, state: dict | None = None, number: int | None = None) -> list:
    """Områdets scenarier, ett per båt i samma värld: världspatrullen (`sim/scenario/varld.py`). `state`: världens läge ur
    lobbyn (V1), som havet följer; det börjar på världens dag (V2). `number`: världens nummer för ett hav för sig (UT7)."""
    from sim.area import AREAS
    from sim.epok import EPOCH_AREAS
    from sim.scenario.varld import world_patrol_room
    k = area_def_key(key)
    return world_patrol_room(rng, AREAS[k], boats=boats_of(k), epoch=k in EPOCH_AREAS and BOATS > 1, led=state is not None,
                             state=state, number=number)


def data_dir() -> Path:
    """Var områdena sparas: systemd:s `STATE_DIRECTORY` på servern, annars `~/.local/state/k114`."""
    if state := os.environ.get("STATE_DIRECTORY"):
        return Path(state.split(":")[0])
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "k114"


def area_path(root: Path, key: str) -> Path:
    return sparande.area_file(root, key)


def renew_boat(room: Room, n: int, bag: dict | None = None):
    """Plats n i rummet får en ny båt i samma hav efter en som slutat (`Sea.renew`, `Room.renew`), dragen ur rummets frö,
    platsen och världens tid: servern (`Area._renew`) och uppspelningen (`kalibrering/spela_upp.py`) får samma båt.
    `bag` (7.7): båten kommer från ett annat område, och tar också en ledig båts plats."""
    from sim.scenario.inpassering import bring_log
    from sim.scenario.varld import renewed_boat
    old = room.games[n]
    sea, t = old.sea, old.world.time
    boat, sc = renewed_boat(old.scenario, random.Random(f"{room.seed}:{n}:{t}"), n, old.boat, bag)
    seed = random.Random(f"{room.seed}:{n}:{t}:spel").randrange(1 << 31)
    game = sea.renew(n, boat, _GameMaker(sc, seed, sea), idle=bag is not None)
    bring_log(game, bag)
    room.renew(n, game, bag)
    game.log(f"NY BÅT: {boat.id} på plats {n} efter {old.boat.id}")
    return game


def staff_place(room: Room) -> int:
    """En plats till i rummet, åt en medbåt (M10.2): efter kaptenernas `boats_of`, som hon aldrig tar av. Båten dras som i
    `renew_boat`, och uppspelningen (`kalibrering/spela_upp.py`) får samma. Platsens nummer."""
    from sim.scenario.varld import renewed_boat
    first, n = room.games[0], len(room.games)
    sea, t = first.sea, first.world.time
    boat, sc = renewed_boat(first.scenario, random.Random(f"{room.seed}:{n}:{t}"), n)
    seed = random.Random(f"{room.seed}:{n}:{t}:spel").randrange(1 << 31)
    game = sea.extend(boat, _GameMaker(sc, seed, sea))
    room.extend(game)
    game.log(f"NY PLATS: {boat.id} på plats {n}, en medbåt")
    return n


class _GameMaker:
    """Spelet åt en ny båt (`Sea.renew`)."""

    def __init__(self, scenario, seed: int, sea: Sea) -> None:
        self.scenario, self.seed, self.sea = scenario, seed, sea

    def __call__(self):
        from sim.game import Game
        return Game(self.scenario, seed=self.seed, sea=self.sea)


# ---------------------------------------------------------------------- området i en process
class Area:
    """Ett område: rummet med båtarna, anslutningarna (nummer från lobbyn) och sparfilen."""

    def __init__(self, key: str, path: Path, seed: int, now: float | None = None, world: dict | None = None,
                 staff: int = 0) -> None:
        """world: världens läge ur lobbyn (`varldslaget.WorldState.message`): havet är då ett av dem i den gemensamma världen
        (V1), och `epoch` är dess nummer. None: havet är för sig och avgör sitt läge själv (testerna, hamnen). staff: medbåtarna
        åt en ensam kapten (M10.2, processen: `medbatar.from_env`), bara i världens hav."""
        if key not in all_areas():
            raise KeyError(f"okänt område {key!r}")
        self.key, self.path = key, Path(path)
        self.store = sparande.Store(self.path, key)
        self.epoch = 1                              # världens epok i området: räknas upp varje gång världen börjar om
        self.world = world                          # världens läge som havet följer (`world_state`)
        self.next_world: dict | None = None         # den nya världens läge, medan kaptenerna här spelar klart i den gamla …
        self.over_t: float | None = None            # … och sedan när (verklig tid): högst `OLD_WORLD_S`
        # händelserna till lobbyn (`world_up`): {id, slag, i, t, bat, kapten, skott, sankt, vikt, rev, kvitt}, och hur många av
        # epokens händelser och uppgångar som gåtts igenom. Sparas innan de skickas
        self.reports: list[dict] = []
        self.counted = [0, 0, 0]     # epokens händelser, uppgångarna och kamraternas bragder (KM1)
        self._up_t, self._up_w, self._up_boats, self._unsaved = -1e9, -1, {}, False
        # när området sparades och journalens löpnummer då (glest, `_forget_text`): hur långt bak orderna behövs
        self.saves: list[list] = []
        self.went_back: Path | None = None          # havet öppnades ur en äldre kopia: filen fäller eller hänger klockan (S2, `_go_back`)
        self._fall: dict | None = None              # när klockan föll senast (`fell`), tills havet gått vidare
        self.rebuilt = False                        # havet byggdes om på världens dag när det öppnades (V2, `_rebuild`)
        # ägarna (SHA-256) i tidigare epoker som inte fått veta att deras värld slutat, med skälet ("havet",
        # "driftsattning"): en kapten som är borta under två epoker får veta det när han kommer tillbaka
        self.former: dict[str, str] = {}
        self.why: str | None = None                 # varför den senaste epoken slutade
        self.last: dict | None = None               # hur den förra epoken slutade: {epok, skal, datum}, för menyn (7.8)
        self.ended_t: float | None = None           # när havet tog slut (verklig tid): `RESTART_AFTER_S` senare börjar det om
        # kaptenerna för epoken (7.8, `Room.captain`): ägaren → numret. Samma adress är samma kapten: lobbyn, som lever när
        # processen stänger, skickar nycklarna från samma nät (`Guard.same`); adressens hash står aldrig i sparfilen
        self.captains: dict[str, str] = {}
        self._addr_captain: dict[str, str] = {}
        self.conns: dict[int, Seat] = {}
        self.stays: dict[int, Stay] = {}             # per anslutning: besöket, för händelseloggen (dötiden, S1)
        self.addrs: dict[int, str | None] = {}       # anslutningens adress som saltad hash (lobbyn, `Guard.address`)
        # händelseloggen (planens A2, `server/handelser.py`): `<datamapp>/logg/<område>.jsonl`, bredvid `omraden/`
        self.events = EventLog(self.path.parent.parent, key)
        self.owners: list[str | None] = []          # per båt: ägarens nyckel som SHA-256 (`spelare.owner`), eller None
        self.seen: list[float | None] = []          # per båt: när den senast hade sin kapten (verklig tid)
        # hälsningens nummer (telegrammets): aldrig fröet, som bygger hela havet (kalendern, konvojerna, botten)
        self.public = secrets.randbelow(1_000_000)
        # kaptenerna som var ombord när filen sparades (området stängdes medan de spelade): `_captains_gone`
        self._gone: list[Seat] = []
        self.held: dict[str, float] = {}            # platserna åt inbjudna kamrater (BK1): nyckelns SHA-256 → till (unix-tid). Sparas inte, och syns inte i läget
        # planens A3: ägarna (SHA-256) till båtar som kallats hem för att ha sänkt en egen båt (`Watch`), till lobbyn
        # i nästa `frame` (ramen `h`): lobbyn låter dem vänta på en ny båt, och spärrar den som gjort det två gånger
        self.recalled: list[str] = []
        # överfarterna (7.7): båtarna som lämnat området och som lobbyn inte kvitterat (id → {id, owner, bag}), vilka som
        # ska skickas i nästa `frame`, och numren på de som kommit in hit
        self.posts: dict[str, dict] = {}
        self.arrived: list[str] = []
        self.load = Load()                          # lasten (ST5): bara siffror, inget ur havet
        # kaptenerna vars plats gått till en annan (`_evict`) och som lobbyn inte kvitterat: numret → {id, spelare, bat, ev. slut}
        self.taken: dict[str, dict] = {}
        self._ends: list[dict] = []                 # båtarna som slutat, till lobbyn (ramen `n`, SF1)
        self._end_told: set[str] = set()            # … och båtarna (id) den fått dem för; sparas (`slut_sagda`)
        # båtarna (id) vars slut kaptenen läst till sista bladet, eller som lobbyn har ett besked om (`_lost_away`; sparas, `slut_klara`)
        self._end_done: set[str] = set()
        self._end_aboard: set[str] = set()          # … och de som hade sin kapten ombord när de slutade (sparas, `slut_ombord`)
        self._end_nrs: dict[str, str] = {}          # båten (id) → numret som beskedet om dess slut får (`_end_nr`; sparas för dem som slutat, `slut_nr`)
        self._unkept = False                        # beskeden om den förra världen är inte sparade än: den gamla huvudfilen gäller (`_end_epoch`)
        self.acks: set[int] = set()                 # anslutningarna vars klient säger till när slutet är läst (`end_seen`)
        # skyttarna med skarpa torpeder i vattnet när filen sparades (`Watch.shooters`): `Watch` läser dem när den börjar
        self.shooters: dict[str, dict] = {}
        self.moves = Moves(self)                    # omplaceringarna (planens A4)
        self.room = self._open(seed)
        self.moves.opened()
        if self.world is not None:
            self.room.world_state(self._orders(self.world))
        self._post_conn: dict[str, int] = {}
        self._unsent: list[str] = list(self.posts)      # utan kvittens när området stängdes: en gång till
        self._untold: list[str] = list(self.taken)
        self.clock = Clock(self.room.step, self.conns.values, now=now)
        self._saved_game_t = self.room.games[0].now
        self._saved_real_t = time.monotonic()
        self._mark_saved_t = -1e9
        self._new_boat = False                      # en helt ny båt som inte är sparad än (`save_due`)
        self.world_full = False                     # världen har så många kaptener som den tar (lobbyn, ordern `fullt`)
        self._save_tried_t = -1e9                   # när havet senast sparades eller försöktes (det öppna: inte än)
        self._write_summary()
        self.watch = Watch(self)
        self.crew = Crew(self, staff if key not in (*PASS_AREAS, HARBOR) else 0)
        if self.rebuilt:                            # sist: tills det nya havet är skrivet gäller den gamla filen
            try:
                self.store.keep_rebuilt()
                self.save()
            except OSError as e:                    # den gamla filen gäller än: nästa sparning, eller nästa öppning
                print(f"{key}: kunde inte spara det ombyggda havet: {felplats.tell(e)}", file=sys.stderr)
        if self.went_back is not None:              # … och likadant här
            fall, taken = self._fall, self.store.taken_at(self.went_back)
            try:
                self.store.keep_fallen()
                self.save()
                self.store.write_fall({**fall, "i_rad": min(fall["i_rad"], 1), "fore": min(fall["fore"], taken), "hangt": 0,
                                       "provar": None} if fall["i_rad"] else None)
            except OSError as e:
                print(f"{key}: kunde inte spara havet ur kopian: {felplats.tell(e)}", file=sys.stderr)
        elif self.rebuilt:
            self.store.write_fall(None)             # ett annat hav
        elif self._unkept:
            self._save_notices()
        self._opened_t = self.room.games[0].now
        self._fall = self.store.read_fall()
        # dog processen medan kaptenen läste slutet får han beskedet innan någon går in, annars fick han en ny båt utan ett ord
        self._lost_away()
        if self._fall is not None and self._fall["hangt"]:      # det gick att läsa in: filen är hel, datorn var långsam
            self._fall = {**self._fall, "hangt": 0} if self._fall["i_rad"] else None
            self.store.write_fall(self._fall)

    def addr_of(self, n: int) -> str | None:
        """Adressen (hashen) till kaptenen som är inne på båt n, eller None."""
        return next((self.addrs.get(c) for c, s in self.conns.items() if s.n == n), None)

    def _open(self, seed: int) -> Room:
        """Området ur sparfilen, eller ur den senaste säkerhetskopia som går att läsa; annars börjar en ny epok
        (`_new_epoch`): havets tid är slut, epoken i filen är äldre än kodens (`sim.state.EPOCH`), eller ingen fil
        går att läsa eller migrera efter en driftsättning."""
        store = self.store
        if (room := self._go_back(seed)) is not None:
            return room
        first: dict | None = None                   # huvudfilens område, också om havet inte gick att läsa
        tried = False
        for path in store.candidates():
            tried = True
            try:
                raw = sparande.read(path)
            except sparande.READ_ERRORS as e:
                print(f"{path}: {felplats.tell(e)}", file=sys.stderr)
                continue
            if first is None and isinstance(raw, dict):
                first = raw
            try:
                state = migrate(raw)                # också formen: en fil med fel form är som en trasig
            except SHAPE_ERRORS as e:
                print(f"{path}: {felplats.tell(e)}", file=sys.stderr)
                continue
            if self.world is not None and state["epoch"] < self.world["nummer"]:       # havet hör till en värld som är slut
                return self._new_epoch(seed, state, self._world_why(), unread=self._world_ends(state))
            if state["code_epoch"] < EPOCH:         # en ändring som inte går att migrera: kopiorna är äldre än så
                return self._new_epoch(seed, state, "driftsattning")
            try:
                sea = Sea.from_state(state["sea"])
            except Exception as e:                  # en klass eller ett fält som koden inte längre känner
                print(f"{path}: {felplats.tell(e)}", file=sys.stderr)
                continue
            if len(sea.games) < boats_of(self.key):              # ett hav byggt för färre båtar (före M5.4) får inga fler
                return self._new_epoch(seed, state, "driftsattning")
            if self.world is None and (sea.world.outcome is not None or all(g.over for g in sea.games)):
                return self._new_epoch(seed, state, _why_over(sea.world), sea.world)    # slut, eller alla båtar klara
            if path not in store.files():
                for bad in store.files():           # huvudfilen gick inte att läsa: den står kvar i arkivet
                    print(f"{bad}: läst ur kopian {path.name} i stället", file=sys.stderr)
                    store.set_aside(bad, "olasbar")
            if self._behind(sea, state):
                rows, unread = self._boats_to_move(sea, state), self._ends_unread(sea, state)
                began = sea_date(self.key, state.get("sea_s") or 0, state.get("start"), _began_clock(self.key, state))
                raw = first = sea = state["sea"] = None     # det gamla havet ur minnet innan det nya byggs
                gc.collect()
                room = self._rebuild(state, rows, began)
                self.taken |= unread                # sparas med det nya havet
                return room
            return self._resume(state, sea)
        if not tried:                               # ett område som aldrig funnits (eller vars fil tagits bort)
            self.epoch = max(store.epochs(), default=0) + 1 if self.world is None else self.world["nummer"]
            return self._build(seed)
        return self._new_epoch(seed, first, "driftsattning")

    # ------------------------------------------------------------------ ett fel som består (S2)
    def fell(self, e: Exception | None = None) -> None:
        """Klockan föll: minns det, så att nästa öppning vet om felet består (`_go_back`). Läget sparas som förut efteråt. Felet e
        blir en händelse med platsen i koden (ST2), aldrig med felets text."""
        t, old = self.room.games[0].now, self._fall
        self._fall = next_fall(old, t, self._opened_t, self.store.now())
        try:
            self.store.write_fall(self._fall)       # först: det styr nästa öppning
        finally:
            self.events.write("fallen", omrade=self.key, hav=int(t), fel=type(e).__name__ if e is not None else None,
                              plats=felplats.place(e) if e is not None else None, anrop=felplats.calls(e) or None if e is not None else None)

    def _go_back(self, seed: int) -> Room | None:
        """Har klockan fallit `FALLS_BACK` gånger i rad består felet i filen, och ingen kapten kom in i havet mer: då öppnas den
        nyaste kopian från före det första fallet. Faller den också tas nästa äldre. Ingen båt försvinner (`_reconcile`), och
        filen som faller ligger kvar i arkivet. Hänger filen medan den läses in och havets tid är slut börjar den nya epoken. None: öppna som vanligt (inget har fallit, ingen kopia finns, eller havet ska
        ändå byggas om eller börja om)."""
        store, fall = self.store, self.store.read_fall()
        if fall is None or max(fall["i_rad"], fall["hangt"]) < FALLS_BACK or not (main := store.files()):
            return None
        hung, times = fall["hangt"] >= FALLS_BACK, max(fall["i_rad"], fall["hangt"])
        summary = store.read_summary() or {}
        over = hung and self.world is None and summary.get("over")      # filen läses inte, och ingen kopia behövs
        older = store.backups_before(min(t for n, t in ((fall["i_rad"], fall["fore"]), (fall["hangt"], fall["hangt_fore"]))
                                         if n >= FALLS_BACK))
        if not older and not over:
            print(f"{self.key}: klockan har fallit eller hängt {times} gånger i rad, och ingen kopia är äldre", file=sys.stderr)
            return None
        try:
            bad = migrate(sparande.read(main[0]))
            if self.world is not None and bad["epoch"] < self.world["nummer"] or bad["code_epoch"] < EPOCH:
                return None                         # havet ska börja om: läs inte in det
            # hängde det medan det lästes in läses det inte igen: båtarna ur platserna och läget bredvid filen
            sea = None if hung else Sea.from_state(bad["sea"])
        except Exception as e:                      # går inte att läsa: kopiorna, som vanligt
            print(f"{main[0]}: {felplats.tell(e)}", file=sys.stderr)
            return None
        if summary.get("over") and not over if sea is None else sea.world.outcome is not None or self._behind(sea, bad):
            return None
        if over:
            return self._new_epoch(seed, bad, (summary.get("forra") or {}).get("skal") or "havet")
        if sea is None:
            names, gone = summary.get("owners"), {p["owner"] for p in bad["posts"]}
            boats = {s["owner"]: ((names or {}).get(s["owner"]), s["seen"], None) for s in bad["seats"]
                     if s["owner"] is not None and s["owner"] not in gone and (names is None or s["owner"] in names)}
            unread = {}
        else:
            boats, unread = self._live_boats(sea, bad), self._ends_unread(sea, bad)
        sea = bad["sea"] = None                     # det ena havet ur minnet innan det andra läses
        gc.collect()
        for path in older:
            try:
                state = migrate(sparande.read(path))
                if state["epoch"] != bad["epoch"] or state["code_epoch"] < EPOCH:
                    continue
                store.write_fall({**fall, "provar": store.taken_at(path)})      # hänger den också tar nästa öppning en äldre
                sea = Sea.from_state(state["sea"])
            except Exception as e:
                print(f"{path}: {felplats.tell(e)}", file=sys.stderr)
                continue
            if sea.world.outcome is not None or len(sea.games) < boats_of(self.key):
                continue
            state["sea"] = None
            room = self._resume(state, sea, copy=False)
            self._reconcile(room, bad, boats)
            self.taken |= unread
            self.went_back, self._fall = path, fall
            now = room.games[0].now
            self.events.write("aterstalld", omrade=self.key, epok=self.epoch, kopia=path.name, hav=int(now), fallen=fall["hav"])
            print(f"{self.key}: klockan har fallit eller hängt {times} gånger i rad (hav {fall['hav']}): öppnat ur {path.name} (hav {now})",
                  file=sys.stderr)
            return room
        store.write_fall(fall)                      # ingen kopia gick att läsa
        return None

    @staticmethod
    def _live_boats(sea: Sea, state: dict) -> dict[str, tuple[str, float | None, dict | None]]:
        """De levande båtarna med ägare: ägaren → (namnet, när den senast hade sin kapten, packningen eller None när just den båten är
        det som är trasigt: kaptenen får då en ny)."""
        from sim.scenario.inpassering import rebuilt
        out = {}
        for s, g in zip(state["seats"], sea.games):
            if s["owner"] is None or g.over:
                continue
            try:
                bag = rebuilt(g)
            except Exception as e:
                print(f"{g.boat.id}: går inte att packa: {felplats.tell(e)}", file=sys.stderr)
                bag = None
            out[s["owner"]] = (g.scenario.boat_name, s["seen"], bag)
        return out

    def _reconcile(self, room: Room, bad: dict, boats: dict[str, tuple[str, float | None, dict | None]]) -> None:
        """Kopian är äldre än filen som faller: vem som har en båt här, överfarterna, beskeden och omröstningarna är filens, som lobbyn
        och de andra haven känner dem. En båt som finns i båda är kvar där kopian har den. En som kommit in sedan dess får en plats med
        sitt skick, som när havet byggs om. En som lämnat havet eller slutat finns inte kvar."""
        done, told, aboard = self._end_done, self._end_told, self._end_aboard
        self._carry(bad)
        for r in self.reports:                      # händelserna är ur det andra havet: bara att skicka klart
            r["i"] = -1
        self.reports = [r for r in self.reports if r["kvitt"] < r["rev"]]
        self._end_done, self._end_told, self._end_aboard = (done | set(bad.get("slut_klara", ())), told | set(bad.get("slut_sagda", ())),
                                                            aboard | set(bad.get("slut_ombord", ())))
        left = dict(boats)
        for n, (o, g) in enumerate(zip(list(self.owners), list(room.games))):
            if o is None:
                continue
            if not g.over and o in left and left[o][0] in (None, g.scenario.boat_name):
                self.seen[n] = left.pop(o)[1]
                continue
            if not g.over:
                room.give_up(n)
                self._empty_seat(room, n)
            self.owners[n] = self.seen[n] = None
        placed = []
        for h, (name, seen, bag) in left.items():
            free = [i for i in self.captains_seats_of(room) if self.owners[i] is None]
            n = next((i for i in free if room.games[i].scenario.boat_name == name), free[-1])
            self._empty_seat(room, n, bag)
            self.owners[n], self.seen[n] = h, seen
            placed.append(n)
        self._moved_out(room, placed)
        self._gone = [s for s in room.seats if s.claimed and not s.starpom]

    @staticmethod
    def _empty_seat(room: Room, n: int, bag: dict | None = None) -> None:
        """En ny båt på platsen, ledig eller med packningen `bag`."""
        sea = room.games[n].sea
        if n not in sea.resting:
            sea.rest(n)
        if bag is None and not room.games[n].over:
            return                                  # redan en ledig båt
        renew_boat(room, n, bag)

    def _resume(self, state: dict, sea: Sea, copy: bool = True) -> Room:
        room = Room(self.key, state["seed"], games=sea.games, shared_cap=SHARED_SCALE_CAP)
        for seat, s in zip(room.seats, state["seats"]):
            seat.claimed, seat.starpom = s["claimed"], s["starpom"]
            if seat.starpom:        # vilan räknas från när starpom tog befälet (en äldre fil: nu)
                seat.starpom_t = s.get("starpom_t", room.games[seat.n].now)
        seats = state["seats"][:len(room.seats)]
        pad = [None] * (len(room.seats) - len(seats))        # fler båtar än filen kände
        self.owners = [s["owner"] for s in seats] + pad
        self.seen = [s["seen"] for s in seats] + pad
        self._carry(state)
        room.journal, room.journal_seq = list(state["journal"]), state["journal_seq"]
        room.marks = [{**m, "text": str(m.get("text", ""))[:MARK_CHARS]} for m in state["marks"]]     # hela texten före SP1
        for row in room.journal:
            if row[3] == "fel" and isinstance(row[4], str):
                row[4] = row[4][:MARK_CHARS]
        self.saves = [list(x) for x in state.get("sparade") or ()]
        self.counted = [*state["handelser"]["raknade"], int(state.get("raknade_bragder") or 0)]
        self.shooters = dict(state.get("skyttar") or {})
        # en fil från före SF1 säger inget: de som redan slutat har setts, eller sagts på annat sätt
        self._end_told = set(state.get("slut_sagda", [g.boat.id for g in room.games if g.over]))
        self._end_done = set(state.get("slut_klara", self._end_told))
        self._end_nrs = dict(state.get("slut_nr", {}))
        self._end_aboard = set(state.get("slut_ombord", ()))
        self._gone = [s for s in room.seats if s.claimed and not s.starpom]
        if copy:
            self.store.backup(sparande.BACKUP_OPEN_GAP_S)        # filen som lästes, innan den skrivs om
        return room

    def _carry(self, state: dict) -> None:
        """Det i filen som inte är havet: samma område, också när havet byggs om (V2)."""
        self.public = state.get("public", self.public)
        self.epoch, self.former, self.why = state["epoch"], dict(state["former"]), state["why"]
        self.last, self.captains = state["forra"], dict(state["kaptener"])
        self._crossings(state)
        self.reports = [dict(r) for r in [*state["handelser"]["rader"], *(state.get("kamrater") or [])]]
        self.moves.load(state.get("omplaceringar"))

    # ------------------------------------------------------------------ på världens dag (V2)
    def _behind(self, sea: Sea, state: dict) -> bool:
        """Ska havet byggas om på världens dag? När det ligger minst `REBUILD_BEHIND_S` efter världens datum och ingen kapten
        varit där på `REBUILD_AWAY_S` (verklig tid), och inget står kvar att avgöra i det: en spelares skarpa torped i
        vattnet, en båt som staben är på väg att kalla hem (`goals.PeaceShot`, `NuclearFired`, `PeaceBroken`, `OwnBoatSunk`, eller
        ett sänkt neutralt fartyg: kaptenen ska se sin slutrapport), eller en som just lämnat havet och inte är packad (`_departures`). Då byggs det om nästa gång."""
        world = sea.world
        ep = world.epoch
        if self.world is not None and self.key in PASS_AREAS and world.outcome is None and not any(
                s["owner"] is not None and (not g.over or (world.boat_outcome(g.boat.id) or {}).get("outcome") == "transferred")
                for s, g in zip(state["seats"], sea.games)):
            return True                             # den sista båten har lämnat passet (V4): ett nytt på världens dag
        if self.world is None or ep is None or world.outcome is not None or \
                self.world["w"] - ep.base_s - world.time < REBUILD_BEHIND_S:
            return False
        if time.time() - max((s["seen"] for s in state["seats"] if s["seen"] is not None), default=0.0) < REBUILD_AWAY_S:
            return False
        if any(isinstance(v, Torpedo) and v.side == "own" and not v.spec.exercise and not v.done for v in world.contacts):
            return False
        m, neutral = world.mission, {v.id for v in world.neutral_ships if v.sunk}
        tried = {*ep.peace_shots, *m.get("nuclear_by", {}), *m.get("peace_broken_by", {}),
                 *(shooter for shooter, _ in m.get("boats_torpedoed", {}).values()),
                 *(boat for vid, boat in m.get("sunk_by", {}).items() if vid in neutral)}
        return not any(s["owner"] is not None and (
            g.boat.id in tried and not g.over or (world.boat_outcome(g.boat.id) or {}).get("outcome") == "transferred")
            for s, g in zip(state["seats"], sea.games))

    @staticmethod
    def _boats_to_move(sea: Sea, state: dict) -> list[tuple[str, float | None, dict]]:
        """De levande båtarna med ägare: (ägaren, när den senast hade sin kapten, packningen)."""
        from sim.scenario.inpassering import rebuilt
        return [(s["owner"], s["seen"], rebuilt(g)) for s, g in zip(state["seats"], sea.games)
                if s["owner"] is not None and not g.over]

    def _end_boat(self, g) -> None:
        """Båten slutar med världen. Går slutrapporten inte att bygga får hennes kapten beskedet utan facit, och de andra sina som vanligt."""
        try:
            g.end_with_world()
        except Exception as e:
            print(f"{self.key}: slutrapporten för {g.boat.id}: {felplats.tell(e)}", file=sys.stderr)

    def _ends_unread(self, sea: Sea, state: dict) -> dict[str, dict]:
        """Sluten som ingen läst i ett hav som ska byggas om (processen dog medan kaptenen läste) eller hör till en värld som är slut
        (`_world_ends`): beskeden överlever havet."""
        ended = sea.world.outcome is not None
        if not ended and (self.key in PASS_AREAS or "slut_klara" not in state):
            return {}
        out, aboard = {}, state.get("slut_ombord", ())
        done = state.get("slut_klara", [g.boat.id for g in sea.games if g.over])        # en fil från före SF1
        for s, g in zip(state["seats"], sea.games):
            if s["owner"] is None:
                continue
            self._end_boat(g)
            try:
                how = (g.world.boat_outcome(g.boat.id) or {}).get("outcome")
                if g.over and g.boat.id not in done and how not in ("transferred", "quit"):
                    id = state.get("slut_nr", {}).get(g.boat.id) or secrets.token_hex(8)
                    out[id] = self._end_post(id, s["owner"], g, g.boat.id in aboard)
            except Exception as e:                  # bara den kaptenen blir utan besked
                print(f"{self.key}: slutet för {g.boat.id}: {felplats.tell(e)}", file=sys.stderr)
        return out

    def _world_ends(self, state: dict) -> dict[str, dict]:
        """Världen slutade medan havet var stängt (VS1): båtarna i filen slutade med den, där de låg, och kaptenerna får beskedet med facit
        och dagarna. Görs när havet öppnas första gången i den nya världen, inte när världen slutar: då läses inget hav in. Går filen
        inte att läsa får de bara veta varför, som förut (`WorldState.why`). Försöket räknas som en hängning innan filen läses, och lobbyn räknar
        en till om processen hänger: en fil som hänger prövas en gång, en som dödar processen `FALLS_BACK` gånger, och sedan börjar havet om utan den."""
        if state["code_epoch"] < EPOCH or all(s["owner"] is None for s in state["seats"]):
            return {}
        fall = self.store.read_fall()
        if fall is not None and fall["hangt"] >= FALLS_BACK:
            print(f"{self.key}: havet ur den förra världen går inte att läsa in: bara varför", file=sys.stderr)
            return {}
        try:
            self.store.write_fall(next_fall(fall, int(state.get("sea_s") or 0), None, self.store.now()))
        except OSError as e:
            print(f"{self.key}: kunde inte minnas försöket: {felplats.tell(e)}", file=sys.stderr)
        try:
            sea = Sea.from_state(state["sea"])
            state["sea"] = {}                       # det gamla havet ur minnet innan det nya byggs
            sea.world.end("epoch_over")
            return self._ends_unread(sea, state)
        except Exception as e:
            print(f"{self.key}: sluten i den förra världen: {felplats.tell(e)}", file=sys.stderr)
            return {}
        finally:
            sea = None
            gc.collect()

    def _save_notices(self) -> None:
        """Beskeden om den förra världen står i det nya havets fil innan lobbyn får dem, och först då är den gamla filen borta."""
        self._unkept = False
        try:
            self.save()
            self.store.write_fall(None)
        except OSError as e:
            print(f"{self.key}: kunde inte spara beskeden om den förra världen: {felplats.tell(e)}", file=sys.stderr)

    def _rebuild(self, state: dict, rows: list[tuple[str, float | None, dict]], began: str) -> Room:
        """Ett nytt hav på världens dag, med båtarna på områdets inträdesplatser (V2). Skick, last, namn, patrulltid och stabens
        order om ett annat område följer med (`inpassering.rebuilt`), och `seen` är oförändrad: annars räknades en
        frånvarande aldrig som borta (`_abandoned`). Plotten, loggboken, uppgiften och journalen börjar om. Fröet följer av
        det gamla och av dagen: dör processen innan filen är skriven blir det samma hav nästa gång. Sparas sist i `__init__`."""
        world = self.world
        seed = random.Random(f"{state['seed']}:ombyggd:{world['w']}").randrange(1_000_000)
        room = self._build(seed)
        self._end_told, self._end_done, self._end_aboard, self._end_nrs = set(), set(), set(), {}      # båtarna i det nya havet har samma id:n
        self._carry(state)
        for r in self.reports:                      # händelserna är från det gamla havet: bara att skicka klart
            r["i"] = -1
        self.reports = [r for r in self.reports if r["kvitt"] < r["rev"]]
        home = [g.scenario.boat_name for g in room.games]
        rows = sorted(rows, key=lambda row: row[2]["name"] not in home)     # först de som har en plats med sitt namn
        for h, seen, bag in rows:
            free = [i for i, o in enumerate(self.owners) if o is None]
            n = next((i for i in free if home[i] == bag["name"]), free[-1])
            renew_boat(room, n, bag)
            self.owners[n], self.seen[n] = h, seen
        self._moved_out(room, range(len(room.games)))
        room.journal.clear()                        # uppspelningen börjar i det nya havets fil
        self.saves = []
        self.rebuilt = True
        now = sea_date(self.key, 0, room.games[0].world.epoch.start, room.games[0].start_clock)
        self.events.write("ombyggd", omrade=self.key, epok=self.epoch, fran=began, till=now, batar=len(rows))
        print(f"{self.key}: ombyggt från {began} till {now}, {len(rows)} båtar", file=sys.stderr)
        return room

    @staticmethod
    def _moved_out(room: Room, seats: Iterable[int]) -> None:
        """Båtarna som är omplacerade (A4) och inte ute än: starpom för dem dit staben sagt."""
        for n in seats:
            g, seat = room.games[n], room.seats[n]
            bag = g.scenario.arrival
            if bag is not None and bag.get("moved") and bag.get("transfer"):
                g.sea.wake(n, fresh=True)
                seat.claimed, seat.starpom, seat.starpom_t = True, True, g.now
                room.move_out(n, bag["transfer"], bag["moved"])

    def _new_epoch(self, seed: int, old: dict | None, why: str, world=None, unread: dict[str, dict] | None = None) -> Room:
        """Världen börjar om (`docs/historik/VARLDEN.md` § 6 och § 9): havets tid är slut (`_why_over`), eller en driftsättning
        som inte går att migrera ("driftsattning": staben kallar hem alla båtar). Filen och kopiorna går till arkivet,
        och kaptenerna som hade en båt i den gamla världen får veta det när de kommer tillbaka (`former`). unread: beskeden om deras slut (`_world_ends`)."""
        try:
            prev = migrate(old) if old is not None else None
        except SHAPE_ERRORS:
            prev = None
        epoch = max([prev["epoch"] if prev else 0] + self.store.epochs()) or 1
        former = dict(prev["former"]) if prev else {}       # de som inte fått veta att en äldre epok slutat
        owners = [s["owner"] for s in prev["seats"]] if prev else []
        if prev:
            self._crossings(prev)                   # en båt som lämnat den gamla världen är fortfarande på väg
        self.taken |= unread or {}
        sea_s = prev.get("sea_s") if prev else None
        date = _ended_date(self.key, world) if world is not None else \
            sea_date(self.key, sea_s, prev.get("start"), _began_clock(self.key, prev)) if isinstance(sea_s, int) and prev.get("start") else None
        return self._end_epoch(seed, epoch, former, owners, why, date)

    def _crossings(self, state: dict) -> None:
        self.posts, self.arrived = {p["id"]: p for p in state["posts"]}, list(state["arrived"])
        self.taken = {p["id"]: p for p in state["fransagna"]}

    def _end_epoch(self, seed: int, epoch: int, former: dict[str, str], owners: list[str | None],
                   why: str, date: str | None = None) -> Room:
        """Epoken `epoch` är slut: arkivet, och kaptenerna (`owners`) får veta det med skälet; i den gemensamma världen säger
        lobbyn det, var de än går in (`WorldState.why`). Går världen vidare utan det här havet (filen gick inte att läsa) vet
        bara området det. Finns det besked till lobbyn (`taken`) står den gamla huvudfilen kvar tills de är sparade med det nya havet
        (`_save_notices`): dör processen däremellan slutar samma epok igen."""
        if self.world is None or epoch >= self.world["nummer"]:
            former = {**former, **{o: why for o in owners if o}}
        where, self._fall = None, None
        self.epoch = epoch + 1 if self.world is None else self.world["nummer"]
        room = self._build(seed)                    # före arkivet: dör processen medan den bygger slutar samma epok igen, med beskeden (VS1)
        self._unkept = bool(self.taken)
        try:
            where = self.store.end_epoch(epoch, keep=self._unkept)
            if not self._unkept:
                self.store.write_fall(None)
        except OSError as e:                        # den gamla filen ligger kvar tills det nya havet sparas över den
            print(f"{self.key}: kunde inte arkivera epok {epoch}: {felplats.tell(e)}", file=sys.stderr)
        print(f"{self.key}: epok {epoch} slut ({why}){f', arkiverad i {where}' if where else ''}", file=sys.stderr)
        self.former, self.why, self.reports, self.counted, self.saves = former, why, [], [0, 0, 0], []
        self.last = {"epok": epoch, "skal": why, "datum": date}
        self.ended_t, self.captains, self._addr_captain = None, {}, {}
        self._ends, self._end_told, self._end_done, self._end_aboard, self._end_nrs = [], set(), set(), set(), {}      # samma id:n i den nya världen, andra båtar
        self.events.write("epok", omrade=self.key, epok=self.epoch, skal=why, datum=date)
        return room

    def _sea_over(self) -> bool:
        """Havets tid är slut, eller alla båtar har slutat: världen börjar om (som när området öppnas). I den gemensamma
        världen slutar den bara för alla haven på en gång: platserna efter båtar som slutat förnyas (`_renew`)."""
        return self.room.games[0].world.outcome is not None or \
            self.world is None and all(g.over for g in self.room.games)

    # ------------------------------------------------------------------ den gemensamma världen (V1, server/varldslaget.py)
    def _world_why(self) -> str:
        """Varför den förra världen slutade, ur lobbyns läge."""
        return ((self.world or {}).get("forra") or {}).get("skal") or "havet"

    @staticmethod
    def _orders(msg: dict) -> dict:
        """Det i världens läge som ändrar havet, för rummet och dess journal."""
        return {**{k: msg[k] for k in ("lage", "steg", "nyheter", "slut_w", "slut_nara")}, "namn": list(msg.get("namn") or ()),
                "kamrater": list(msg.get("kamrater") or ()), "bragder": list(msg.get("bragder") or ()),
                "varningar": list(msg.get("varningar") or ())}

    def world_state(self, msg: dict) -> list[tuple[int, str, str]]:
        """Ordern `varlden`: hela läget. Samma eller äldre `rev` gör inget, utom att namnen i de andra haven kan vara nya. Är det en ny värld (`nummer`) hör havet till den
        gamla: är någon inne spelar han klart (`_ending`), annars börjar det om nu."""
        if self.world is None or msg["rev"] <= (self.next_world or self.world)["rev"]:
            if self.next_world is not None:
                if msg["rev"] == self.next_world["rev"]:        # samma nya värld, som gått vidare medan de här spelar klart:
                    self.next_world = msg                       # havet byggs på dess dag när de är färdiga
            elif self.world is not None and msg["rev"] == self.world["rev"] and \
                    any(msg.get(k) != self.world.get(k) for k in ("namn", "kamrater")):
                self.world = msg
                self.room.world_state(self._orders(msg))
            return []
        if msg["nummer"] > self.epoch:
            self.next_world = msg
            if self.over_t is None:
                self.over_t = time.time()
            if not self.conns:
                return self._restart() + self._notices()
            self._lost_away()                       # slutade havet av sig självt vet lobbyn det nu
            self._write_summary()
            return self.ends() + self._notices()
        self.world = msg
        self.room.world_state(self._orders(msg))
        return []

    def _collect(self) -> bool:
        """Epokens nya händelser och uppgångar, och de som vuxit (fler skott, en träff), till `reports`. En båt som ingen kapten
        haft räknas inte. Sant om något ändrades."""
        ep, new = self.room.games[0].world.epoch, False
        for i in range(self.counted[0], len(ep.incidents)):
            x = ep.incidents[i]
            if x.boat in ep.captains:
                self.reports.append({"id": secrets.token_hex(8), "slag": "skott", "i": i, "t": x.t, "bat": boat_name(x.boat),
                                     "kapten": x.who, "skott": 0, "sankt": 0, "vikt": 1, "rev": 0, "kvitt": 0})
        for i in range(self.counted[1], len(ep.calms)):
            c, new = ep.calms[i], True
            self.reports.append({"id": secrets.token_hex(8), "slag": "lugn", "i": i, "t": c["t"], "bat": boat_name(c["boat"]),
                                 "rev": 1, "kvitt": 0})
        deeds = self.room.games[0].scenario.theatre.deeds
        for i, d in enumerate(deeds[self.counted[2]:], self.counted[2]):
            if not d.id:                            # havets egna; de andras kom från lobbyn
                new = True
                self.reports.append({"id": secrets.token_hex(8), "slag": "kamrat", "i": i, "t": d.t, "bat": d.boat, "vad": d.what,
                                     "fartyg": d.ship, "nr": d.boat_id, "rev": 1, "kvitt": 0})
        self.counted = [len(ep.incidents), len(ep.calms), len(deeds)]
        for r in self.reports:
            if r["slag"] == "skott" and r["i"] >= 0:            # -1: ur havet före en ombyggnad (V2)
                x = ep.incidents[r["i"]]
                now = {"skott": x.shots, "sankt": x.sunk, "vikt": x.weight}
                if any(r[k] != v for k, v in now.items()):
                    r.update(now, rev=r["rev"] + 1)
                    new = True
        t, last = self.room.games[0].world.time, {x.boat: i for i, x in enumerate(ep.incidents)}     # det som kan växa än
        self.reports = [r for r in self.reports if r["kvitt"] < r["rev"] or r["slag"] == "skott"
                        and r["i"] >= 0 and last[ep.incidents[r["i"]].boat] == r["i"] and t - ep.incidents[r["i"]].last_t <= 2 * INCIDENT_GAP_S]
        return new

    def world_up(self, now: bool = False) -> list[tuple[int, str, str]]:
        """Ramen `v` till lobbyn: världens nummer, havets världstid, båtarna som har en ägare (V2) och händelserna som inte är kvitterade, högst var
        `WORLD_EVERY_S` (`now`: genast). En ny händelse sparas med havet innan den skickas."""
        real = time.monotonic()
        if self.world is None or self.next_world is not None or not now and real - self._up_t < WORLD_EVERY_S:
            return []
        self._up_t = real
        self._unsaved |= self._collect()
        if self._unsaved:
            try:
                self.save()
            except Exception as e:                      # inget är sagt som inte är sparat: nästa gång
                print(f"{self.key}: kunde inte spara händelsen: {felplats.tell(e)}", file=sys.stderr)
                return []
            self._unsaved = False
        waiting = sorted((r for r in self.reports if r["kvitt"] < r["rev"]), key=lambda r: r["t"])
        w = self._world_t()
        boats, quiet = self.owners_live(), self.quiet()
        if not waiting and w == self._up_w and (boats, quiet) == self._up_boats:
            return []
        self._up_w, self._up_boats = w, (boats, quiet)
        seen = self._seen_live(boats)
        return [(-1, "v", json.dumps({"nummer": self.epoch, "w": w, "handelser": [
            {k: v for k, v in r.items() if k not in ("i", "kvitt", "t")} for r in waiting],
            "batar": {h: [name, seen[h]] for h, name in boats.items()}, "tysta": quiet}, ensure_ascii=False))]

    def quiet(self) -> list[str]:
        """Båtarna som är förlorade utan att staben märkt det än (KM1): för de andra haven är de kvar här till dess."""
        world = self.room.games[0].world
        th = self.room.games[0].scenario.theatre
        return sorted({boat_name(b) for b in th.unheard_boats(world)}) if th is not None and world.epoch is not None else []

    def _seen_live(self, boats: dict[str, str]) -> dict[str, float]:
        """När ägarna till `boats` (`owners_live`) senast var ombord (unix-tid); en båt på väg ut: nu."""
        now = time.time()
        return {h: now for h in boats} | {o: self.last_seen(n, now) or 0.0 for n, (o, g) in
                                          enumerate(zip(self.owners, self.room.games)) if o in boats and not g.over}

    def pace(self, cap: int | None) -> None:
        """Ordern `varldstakt` (V2): så fort får havet gå högst, eller None. Varken i journalen eller i filen: takten som
        havet gick i står där (`takt`), och lobbyn säger taket igen när området öppnas."""
        self.room.world_cap = cap

    def _world_t(self) -> int:
        """Havets världstid W."""
        world = self.room.games[0].world
        return world.epoch.base_s + int(world.time)

    def acked(self, got: list) -> None:
        """Lobbyn har händelserna i sin fil: [[id, revisionen], …]."""
        revs = {str(i): int(n) for i, n in got}
        for r in self.reports:
            r["kvitt"] = max(r["kvitt"], revs.get(r["id"], 0))

    def _old_world_left(self) -> float:
        """Så länge till får den gamla världen gå (verklig tid, s), med slutrapporten."""
        return max(0.0, OLD_WORLD_S + RESTART_AFTER_S - (time.time() - (self.over_t or time.time())))

    def _restart(self) -> list[tuple[int, str, str]]:
        """Världen börjar om medan området är öppet: havet är slut och kaptenerna som såg slutet har gått eller haft
        `RESTART_AFTER_S` på sig (7.8). Den gamla världen sparas och arkiveras, de som är kvar får `SEA_OVER` (och
        `epoch_end` när de kommer tillbaka), och ett nytt hav byggs ur ett frö som följer av det gamla."""
        out = [(c, "e", SEA_OVER) for c in self.conns]
        for c, seat in self.conns.items():
            self._log_out(c, seat, "epok")
            self.room.release(seat)
        self.conns.clear()
        self.addrs.clear()
        if self.world is not None:                  # beskeden till dem som var borta, eller inte läst klart (VS1): sparade med den gamla världen …
            if self.room.games[0].world.outcome is None:
                self.room.end_world()
            self._lost_away(True)
        out += self.ends()
        try:
            self.save()
        except OSError as e:                        # en full disk (L12): världen börjar om ändå, och den senaste filen är arkivets
            print(f"{self.key}: kunde inte spara den gamla världen: {felplats.tell(e)}", file=sys.stderr)
        cap = self.room.world_cap
        seed = random.Random(f"{self.room.seed}:epok{self.epoch}").randrange(1_000_000)
        world = self.room.games[0].world
        why = _why_over(world)
        if self.next_world is not None:
            self.world, self.next_world, self.over_t = self.next_world, None, None
            why = self._world_why()
        self.room = self._end_epoch(seed, self.epoch, self.former, self.owners, why, _ended_date(self.key, world))
        if self.world is not None:
            self.room.world_state(self._orders(self.world))
        self.room.world_cap = cap
        self.moves.restart()
        self.clock = Clock(self.room.step, self.conns.values, now=self.clock.last)
        self._saved_game_t = self.room.games[0].now
        if self._unkept:                            # … och med den nya
            self._save_notices()
        self._write_summary()
        return out

    def _restart_due(self) -> bool:
        """Ska havet som är slut börja om nu: ingen kapten kvar, eller `RESTART_AFTER_S` sedan slutet?"""
        return not self.conns or self.ended_t is not None and time.time() - self.ended_t >= RESTART_AFTER_S

    def _ending(self) -> list[tuple[int, str, str]]:
        """Efter varje steg: tog havet slut nu börjar klockan, och när den gått ut börjar världen om. Har den gemensamma
        världen tagit slut får kaptenerna här spela klart: tills deras patruller är slut, högst `OLD_WORLD_S`."""
        if self.next_world is not None and self.room.games[0].world.outcome is None and (
                time.time() - (self.over_t or 0.0) >= OLD_WORLD_S
                or all(self.room.games[s.n].over for s in self.conns.values())):
            self.room.end_world()
        if not self._sea_over():
            self.ended_t = None
            return []
        if self.ended_t is None:
            self.ended_t = time.time()
            self._write_summary()                   # menyn: när världen börjar om
        return self._restart() if self.conns and self._restart_due() else []

    def _captain(self, h: str, addr: str | None, same: list[str] | None = None) -> str:
        """Kaptenens nummer i epoken (7.8): spelarens, annars det som adressen eller en annan nyckel från samma nät (`same`)
        har, annars ett nytt."""
        who = self.captains.get(h) or (self._addr_captain.get(addr) if addr else None) or \
            next((self.captains[o] for o in same or () if o in self.captains), None) or \
            f"K{len(set(self.captains.values())) + 1}"
        self.captains[h] = who
        if addr:
            self._addr_captain.setdefault(addr, who)
        return who

    def _build(self, seed: int) -> Room:
        from sim.game import Game
        scenarios = build_area(self.key, random.Random(seed), self.world, self.epoch if self.world is None else None)
        sea = Sea(scenarios[0].world)
        room = Room(self.key, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scenarios],
                    shared_cap=SHARED_SCALE_CAP)
        for n in range(len(room.games)):
            sea.rest(n)         # ingen har tagit båtarna: de väntar utanför havet och kostar inget (`Seat.connect`)
        room.journal, room.marks = [], []
        self.owners = [None] * len(room.seats)
        self.seen = [None] * len(room.seats)
        return room

    # ------------------------------------------------------------------ anslutningarna
    def enter(self, c: int, player: str | None = None, addr: str | None = None,
              chart: str | None = None, crossing: dict | None = None, ended: str | None = None,
              offers: list[str] | None = None, tell: bool = True,
              barred: float | None = None, same: list[str] | None = None,
              captain: str | None = None,
              staff: dict | None = None, avoid: list[float] | None = None, sprak: str | None = None,
              host: str | None = None) -> list[tuple[int, str, str]]:
        """En spelare går in med sin nyckel (`spelare.py`), som klienten skapat och sparat innan. Båten som hör till
        nyckeln, annars en båt som ingen äger, som då blir spelarens. Ingen annan nyckel får en båt som har en ägare.
        Utan nyckel (eller en som inte ser ut som en) går ingen in: servern skapar aldrig nyckeln själv, för en båt
        som gavs till en nyckel som aldrig nådde webbläsaren vore borta för gott. addr: adressens saltade hash
        (lobbyn), för händelseloggen och omplaceringens ja (A4), aldrig i sparfilen. chart: det fasta kort klienten har ur sin fil (`sim/chartfile.py`, 7.5).
        crossing: båten som kommer med honom från ett annat område (7.7, `{id, bag}`): in på en ledig plats, eller ramen
        `w` om området är fullt (lobbyn försöker igen). Har han redan en båt i havet här är det den, och den andra väntar.
        ended: varför kaptenens förra båt är borta när området inte vet det (lobbyn: hamnen stängde, `server/hamnen.py`).
        offers: det starpom inte erbjudit spelaren förut (klienten minns, H2).
        same: spelarna (nycklarnas SHA-256) som gått in från samma nät, för epoken en och samma kapten (`_captain`).
        staff: staben valde havet (IN1, `intradet.py`): `skal` står i en ny båts order, `bytt` varför det inte är havet i menyn,
        `ledig` att han aldrig får en frånvarande kaptens plats här (ett annat hav har kanske en ledig): då är svaret `AREA_FULL`.
        sprak: språket kaptenen valt (`net.Seat.speak`).
        captain: kaptenens nummer i den gemensamma världen (lobbyn, V1); utan det räknar området själv.
        host: kaptenen (nyckelns SHA-256) som bjudit in honom (BK1): en ny båt går in bredvid hans.
        avoid: platsen där hans förra båt slutade här (SF1, `server/nybat.py`): en ny båt går in långt därifrån.
        barred: när den som staben nyss omplacerat får begära och rösta igen (unix-tid, lobbyns spärrlista, A4).
        Har hans plats gått till en annan (`taken`) och lobbyn inte kvitterat får han ingen ny båt utan att veta varför:
        ramen `b`, efter beskedet självt (`t`). Har han en levande båt, här, på väg hit eller i ett annat hav (tell False,
        lobbyn), är beskedet gammalt och stryks.
        En överfart vars nummer området känner kvitteras alltid, också när båten är borta: annars gällde den för gott."""
        key = valid_key(player)
        if key is None:
            return [(c, "e", NO_KEY)]
        h = owner(key)
        ask = tell and crossing is None
        if lost := self._taken_from(h):
            if ask and h not in self.owners_live():
                return [*self._notices(), (c, "b", "")]
            for i in lost:
                del self.taken[i]
        out: list[tuple[int, str, str]] = []
        if self.next_world is not None and h not in self.owners_live():     # världen är slut, och havet är kvar i den gamla
            if not self.conns:
                out += self._restart()
                if ask and self._taken_from(h):
                    return [*out, *self._notices(), (c, "b", "")]
            elif crossing is not None:
                return [(c, "w", crossing["id"])]
            else:
                return [(c, "e", OLD_WORLD.format(n=max(1, math.ceil(self._old_world_left() / 60))))]
        reclaim = not (staff or {}).get("ledig")            # staben valde havet för att det hade en ledig plats (IN1)
        n = self._boat_for(h, reclaim)
        if self.key in PASS_AREAS and n is None and (crossing is None or crossing["id"] in self.arrived):
            out += [self._receipt(crossing["id"])] if crossing is not None else []
            if not any(p["owner"] == h for p in self.posts.values()):
                return out + [(c, "e", NOT_HERE.format(AREA_NAMES[self.key]))]
        if crossing is not None and crossing["id"] in self.arrived:     # lobbyn fick aldrig kvittensen
            out.append(self._receipt(crossing["id"]))
        if self._sea_over():
            if self._restart_due():
                out += self._restart()
                if ask and self._taken_from(h):
                    return [*out, *self._notices(), (c, "b", "")]
                n = self._boat_for(h, reclaim)
            elif n is None and crossing is None:            # de som är inne läser slutrapporten (7.8)
                left = RESTART_AFTER_S - (time.time() - (self.ended_t or time.time()))
                return out + [(c, "e", SEA_ENDING.format(n=max(1, math.ceil(left / 60))))]
        came = False
        if crossing is not None and crossing["id"] not in self.arrived and (n is None or self.room.games[n].over
                                                                            or self.owners[n] is None):
            n = self._arrive(crossing["bag"])
            if n is None:
                return out + [(c, "w", crossing["id"])]
            came = True
        if not came and any(p["owner"] == h for p in self.posts.values()):      # lobbyn har inte tagit emot den än
            return out + [(c, "e", ON_ITS_WAY)]
        if n is None:
            return out + [(c, "e", AREA_FULL)]
        seat = self.room.seats[n]
        if seat.connected:
            return out + [(c, "e", "båten har redan en kapten")]
        if captain is not None:
            self.captains[h] = captain
        self.room.captain(n, captain or self._captain(h, addr, same))
        if avoid and self.owners[n] is None and not came:
            self.room.avoid(n, [float(v) for v in avoid[:2]])
        if host is not None and self.owners[n] is None and not came and (at := self._seat_of(host)) is not None:
            self.room.beside(n, at)
        self.held.pop(h, None)
        self.room.take(token=seat.token, chart=chart)
        seat.speak(sprak)
        new = self.owners[n] is None
        self.owners[n] = h
        self.seen[n] = time.time()
        self.conns[c] = seat
        self.addrs[c] = addr
        self.moves.entered(n, new or came, barred)
        g = self.room.games[n]
        self._new_boat = self._new_boat or new
        if came:
            self.arrived = [*self.arrived, crossing["id"]][-ARRIVED_KEPT:]
            self.save()                                     # först havet med båten, sedan kvittensen
            out.append(self._receipt(crossing["id"]))
        elif self._untold:                                  # platsen är tagen från en frånvarande (`_evict`)
            try:
                self.save()
            except OSError as e:
                print(f"{self.key}: kunde inte spara den tagna platsen: {felplats.tell(e)}", file=sys.stderr)
        elif new:
            self._write_summary()                           # lobbyn läser om det finns en plats (`Areas.place_free`)
        out += self._notices()                              # först havet, sedan beskedet till lobbyn
        self.events.write("in", omrade=self.key, hav=int(g.world.time), bat=n, id=g.boat.id, spelare=short(h),
                          adress=short(addr), ny=True if new else None)
        self.stays[c] = Stay(g)
        ended = self.former.pop(h, None) or ended
        if staff and staff.get("skal") and new and not g.over:
            self.room.sent_here(n, str(staff["skal"]))
        if offers and not g.over:
            self.room.offer(n, offers)
        out.append((c, "o", self._hello(seat, key, new, ended, staff.get("bytt") if staff else None)))
        if first := seat.push():
            out.append((c, "o", first))
        return out

    def _taken_from(self, h: str) -> list[str]:
        """Numren på spelarens besked som lobbyn inte kvitterat."""
        return [i for i, p in self.taken.items() if p["spelare"] == h]

    @staticmethod
    def _receipt(id: str) -> tuple[int, str, str]:
        """Ramen till lobbyn: båten med överfarten `id` har kommit in."""
        return -1, "k", json.dumps({"id": id})

    def _boat_for(self, h: str, reclaim: bool = True) -> int | None:
        """Båten åt nyckeln med SHA-256 `h`: dess båt som är kvar i havet; annars (ny spelare, båten sänkt eller
        patrullen slut, ett hav som börjat om) en ledig båt, som ingen ägt, eller i ett fullt område platsen vars kapten
        varit borta längst (`_reclaim`, inte utan `reclaim`); annars dess båt som är slut (kaptenen ser slutet); None: området är fullt."""
        mine = [i for i, o in enumerate(self.owners) if o is not None and secrets.compare_digest(o, h)]
        live = [i for i in mine if not self.room.games[i].over]
        if live:
            return live[0]
        if self.key in PASS_AREAS:                  # dit kommer man bara med en överfart (V4)
            return None
        free = None
        if self._all_held(h, reclaim):              # resten hålls åt inbjudna kamrater (BK1)
            return mine[-1] if mine else None
        if self.room.games[0].world.outcome is None:        # världen går: en båt som ingen haft
            free = next((i for i in self.captains_seats() if self.owners[i] is None and not self.room.games[i].over), None)
            if free is None:
                free = self._renew(mine)
            if free is None and not mine and reclaim:
                free = self._reclaim()
        if free is not None:
            return free
        return mine[-1] if mine else None

    # ------------------------------------------------------------------ inbjudna kamrater (BK1, `inbjudan.py`)
    def _open_seats(self, reclaim: bool = True) -> int:
        """Så många nya kaptener kan få en båt nu (`_boat_for`: lediga, slutade och, med `reclaim`, övergivna)."""
        n, now = 0, time.time()
        for i in self.captains_seats():
            g, on = self.room.games[i], self.room.seats[i].connected
            n += self.owners[i] is None or g.over and not on \
                or reclaim and not on and now - (self.seen[i] or now) >= ABANDONED_S
        return n

    def _all_held(self, h: str | None, reclaim: bool = True) -> bool:
        """Hålls platserna som finns kvar åt andra än `h`?"""
        now = time.time()
        self.held = {g: t for g, t in self.held.items() if t > now}
        others = sum(g != h for g in self.held)
        return others > 0 and self._open_seats(reclaim) <= others

    def hold(self, h: str, seconds: float) -> bool:
        """Håll en plats åt spelaren så länge. Falskt: ingen finns. Bara i minnet; lobbyn säger det igen när havet öppnas (`Areas._opened`)."""
        if h not in self.owners_live():
            if self.next_world is not None and self.conns or self._sea_over() and not self._restart_due():
                return False
            if not self._sea_over() and self._open_seats() <= sum(g != h for g in self.held):
                return False
            self.held[h] = time.time() + seconds
        return True

    def _seat_of(self, h: str) -> int | None:
        """Platsen där spelaren har sin båt i havet, eller None."""
        return next((i for i, o in enumerate(self.owners) if o == h and not self.room.games[i].over), None)

    def release(self, h: str) -> None:
        """Platsen som hölls åt spelaren är fri: inbjudan gäller inte längre."""
        self.held.pop(h, None)

    def company(self, h: str, guest: str | None = None) -> dict:
        """Till lobbyn: båten som spelaren seglar ihop med (eller None), och om havet har en plats åt en ny kapten (`guest`: en plats som hålls åt honom räknas)."""
        n = self._seat_of(h)
        g = self.room.games[n] if n is not None else None
        c = g.scenario.theatre._company(g.boat.id) if g is not None and hasattr(g.scenario.theatre, "_company") else None
        return {"par": boat_name(c.mate(g.boat.id)) if c is not None else None, "plats": not self._all_held(guest) and self._open_seats() > 0}

    def pair(self, host: str, guest: str, new: bool) -> str | None:
        """De två seglar ihop (`net.Room.pair`); None, eller varför det inte går (`paret.REFUSALS`)."""
        a, b = self._seat_of(host), self._seat_of(guest)
        if a is None or b is None:
            return paret.NOT_IN
        if a != b and self.company(host)["par"] == boat_name(self.room.games[b].boat.id):       # det förra svaret nådde inte lobbyn
            return None
        return self.room.pair(a, b, new)

    def ask_area(self, h: str, to: str, boat: str | None = None) -> str | None:
        """Kamraten vill till havet där den som bjöd in (`boat`) är: som om han själv begärt det, men staben svarar genast. Svaret är
        `paret.MAY`, `ALREADY` (han har redan order dit: är den inte sänd skyndas den på) eller `MAY_NOT` (hemkallad eller på väg åt ett annat håll: då sägs inget här,
        lobbyn avslutar mötet), eller None: han har ingen båt här."""
        n = self._seat_of(h)
        if n is None:
            return None
        g = self.room.games[n]
        may = g.scenario.theatre.may_go(g.boat, to) if g.scenario.theatre is not None else paret.MAY
        if may == paret.MAY:
            self.room.ask_area(n, to)
        if may != paret.MAY_NOT and boat is not None:
            self.room.comrade_word(n, paret.WAITS, boat, to)
        return may

    def comrade_word(self, h: str, what: str, boat: str, sea: str) -> bool:
        """Stabens ord till kamraten om den som bjöd in (`paret.COMRADE_WORDS`)."""
        n = self._seat_of(h)
        if n is not None:
            self.room.comrade_word(n, what, boat, sea)
        return n is not None

    def captains_seats(self) -> range:
        """Kaptenernas platser. De efter dem är medbåtarnas (`staff_place`): ingen kapten sätts där."""
        return self.captains_seats_of(self.room)

    def captains_seats_of(self, room: Room) -> range:
        return range(min(boats_of(self.key), len(room.games)))

    def owners_live(self) -> dict[str, str]:
        """Spelarna (nyckelns SHA-256) som har en båt här nu → båtens namn: i havet, eller på väg ut och inte mottagen av
        lobbyn. En spelare har en båt i världen åt gången (H2): lobbyn frågar här innan han får en i ett annat hav."""
        out = {p["owner"]: str(p["bag"].get("name", "")) for p in self.posts.values()}
        if self.room.games[0].world.outcome is None:
            out |= {o: g.scenario.boat_name for o, g in zip(self.owners, self.room.games) if o is not None and not g.over}
        return out

    def give_up(self, h: str) -> list[tuple[int, str, str]]:
        """Spelaren har valt ett annat hav och lämnar båten här (H2): patrullen är avbruten, och platsen får genast en ny,
        ledig båt. Är någon inne med båten (en annan flik) stängs den anslutningen."""
        out = []
        for i in [i for i, p in self.posts.items() if p["owner"] == h]:
            del self.posts[i]
        self._unsent = [i for i in self._unsent if i in self.posts]
        for n, o in enumerate(self.owners):
            g = self.room.games[n]
            if o != h or g.over:
                continue
            for c in [c for c, s in self.conns.items() if s.n == n]:
                out.append((c, "e", LEFT_BOAT))
                self.leave(c, grace=False, why="lamnad")
            self.events.write("lamnad", omrade=self.key, hav=int(g.world.time), bat=n, id=g.boat.id, spelare=short(h))
            self.watch.left(n)
            self.room.give_up(n)
            renew_boat(self.room, n)
            self.owners[n] = self.seen[n] = None
        self.save()
        return out

    def _arrive(self, bag: dict) -> int | None:
        """En plats åt båten som kommer från ett annat område (7.7): helst den lediga båten med samma namn, annars en
        annan ledig, annars en vars patrull är slut, annars en övergiven (`_abandoned`; aldrig i ett pass, där räknar lobbyn ut
        vägen åt den som inte får plats, `Crossings.past`). None: området är fullt, och båten väntar vid kanten."""
        games = self.room.games
        if games[0].world.outcome is not None:
            return None
        if self._all_held(None):                    # platsen är lovad en inbjuden kamrat (BK1): vänta vid kanten
            return None
        seats = self.captains_seats()
        idle = [i for i in seats if self.owners[i] is None and not games[i].over]
        done = [i for i in seats if (g := games[i]).over and not self.room.seats[i].connected and i in g.sea.resting]
        n = next((i for i in idle if games[i].scenario.boat_name == bag["name"]), None)
        if n is None:
            n = idle[-1] if idle else min(done, key=lambda i: self.seen[i] or 0.0) if done else None
        if n is None and self.key not in PASS_AREAS and (n := self._abandoned()) is not None:
            self._evict(n)
        if n is not None:
            renew_boat(self.room, n, bag)
            self.owners[n], self.seen[n] = None, None
        return n

    def _departures(self) -> list[tuple[int, str, str]]:
        """Båtarna som lämnat området för en överfart (utfallet `transferred`, 7.7): packade, sparade med området och
        skickade till lobbyn (ramen `f`), med anslutningen som kaptenen har. Platsen har ingen ägare längre."""
        from sim.scenario.inpassering import pack
        by_seat = {s.n: c for c, s in self.conns.items()}
        for n, g in enumerate(self.room.games):
            if self.owners[n] is None or not g.over or \
                    (g.world.boat_outcome(g.boat.id) or {}).get("outcome") != "transferred":
                continue
            id = secrets.token_hex(8)
            bag = pack(g)
            self.posts[id] = {"id": id, "owner": self.owners[n], "bag": bag}
            self._unsent.append(id)
            self.events.write("overfart", omrade=self.key, hav=int(g.world.time), bat=n, id=g.boat.id,
                              spelare=short(self.owners[n]), till=bag["to"])
            self._post_conn[id] = by_seat.get(n, -1)
            self.owners[n] = None
            self.seen[n] = time.time()
        if not self._unsent:
            return []
        try:
            self.save()
        except OSError as e:                        # lobbyn får båten ändå: dess fil är den som gäller sedan
            print(f"{self.key}: kunde inte spara överfarten: {felplats.tell(e)}", file=sys.stderr)
        out = [(self._post_conn.pop(i, -1), "f", json.dumps(self.posts[i])) for i in self._unsent if i in self.posts]
        self._unsent = []
        return out

    def _lost_away(self, now: bool = False) -> None:
        """Båtarna vars patrull slutat medan kaptenen var borta (V4 i passen, SF1 i alla haven): lobbyn får beskedet (`taken`,
        med `slut` och facit), eller innan han läst slutet till sista bladet: laddar han om sidan ligger det kvar i menyn. Klienten
        kvitterar det (`end_seen`); en äldre klient har sett det om han var ombord. Lobbyn får också veta var varje båt slutade (ramen `n`,
        `server/nybat.py`; inte den som själv avbrutit). Slutar hela havet med den gemensamma världen (VS1) är det likadant för alla båtarna, också dem som vilar, när lobbyn sagt att
        världen är slut (`next_world`; `now`: nu ändå, havet börjar om): då vet den också varför. Ett hav för sig (hamnen) säger det själv (`former`). I ett pass har platsen sedan ingen ägare: passet kastas när den sista båten lämnat det.
        I haven står ägaren kvar tills platsen får en ny båt, som förut."""
        in_pass, gone = self.key in PASS_AREAS, False
        if self.room.games[0].world.outcome is not None:
            if self.world is None and not in_pass:
                return
            gone = self._note_aboard()
            if self.world is not None and self.next_world is None and not now:
                if gone:                            # innan lobbyn hör slutet (`world_up`)
                    self._save_end()
                return
            for o, g in zip(self.owners, self.room.games):
                if o is not None:
                    self._end_boat(g)               # en båt som vilar, eller vars hav stod still, märker det inte själv
        ids = {g.boat.id for g in self.room.games}
        old = {s.n for c, s in self.conns.items() if c not in self.acks}        # platserna med en äldre klient
        for n, g in enumerate(self.room.games):
            if self.owners[n] is None or not g.over:
                continue
            how = (g.world.boat_outcome(g.boat.id) or {}).get("outcome")
            if how == "transferred":                    # `_departures`
                continue
            if g.boat.id not in self._end_told:
                self._end_told = {*self._end_told, g.boat.id} & ids
                if self.room.seats[n].connected or not self._with_world(g) and any(s.n == n for s in self._gone):
                    self._end_aboard = {*self._end_aboard, g.boat.id} & ids
                if how != "quit":
                    self._ends.append({"id": self._end_nr(g.boat.id), "epok": self.epoch, "spelare": self.owners[n],
                                       "x": g.boat.state.x, "y": g.boat.state.y, "bat": g.boat.id,
                                       **({"varld": True} if self._with_world(g) else {})})
            seen = g.boat.id in self._end_done or n in old or how == "quit" and not in_pass
            if self.room.seats[n].connected and not seen:
                continue                                # han läser det: klienten säger till, annars går han
            self._end_done = {*self._end_done, g.boat.id} & ids
            if self.room.seats[n].connected:
                continue
            if not seen:
                id = self._end_nr(g.boat.id)
                self.taken[id] = self._end_post(id, self.owners[n], g, g.boat.id in self._end_aboard)
                self._untold.append(id)
                gone = True
            if in_pass:
                self.owners[n], self.seen[n], gone = None, time.time(), True
        if gone:
            self._save_end()

    def _save_end(self) -> None:
        try:
            self.save()
        except OSError as e:
            print(f"{self.key}: kunde inte spara den förlorade båten: {felplats.tell(e)}", file=sys.stderr)

    def _note_aboard(self) -> bool:
        """Havet slutade med den gemensamma världen: kaptenerna som är inne och ska läsa slutet (`slut_ombord`). Sant om någon är ny. Sparas genast:
        dör processen medan de läser får de beskedet ändå, för lobbyn räknar dem inte till dem som var borta."""
        if self.world is None:
            return False
        new = {g.boat.id for c, s in self.conns.items() if c in self.acks and self.owners[s.n] is not None and self._with_world(g := self.room.games[s.n])
               and g.boat.id not in self._end_done} - self._end_aboard
        self._end_aboard = self._end_aboard | new
        return bool(new)

    def _end_nr(self, boat: str) -> str:
        """Numret på båtens slut: klienten får det med båten (`_hello`) och säger vilket slut kaptenen läst. Slumpat, så att det inte säger något
        om havet. Sparas bara för båtarna som slutat: läses en kopia in där båten lever är nästa slut ett annat."""
        return self._end_nrs.setdefault(boat, secrets.token_hex(8))

    @staticmethod
    def _with_world(g) -> bool:
        """Slutade båten med hela havet, och inte för sig?"""
        return g.world.outcome is not None and g.boat.id not in g.world.boat_outcomes

    @staticmethod
    def _end_post(id: str, h: str | None, g, aboard: bool) -> dict:
        """Beskedet till lobbyn om en båt som slutat och vars slut kaptenen inte läst klart, med patrullen dag för dag (`dagar`, LB4).
        `varld`: båten slutade med världen (VS1), och lobbyn vet varför."""
        how = (g.world.boat_outcome(g.boat.id) or {}).get("outcome")
        return {"id": id, "spelare": h, "bat": g.scenario.boat_name, "slut": "forlorad" if how == "lost" else "slut",
                **({"varld": True} if Area._with_world(g) else {}), **({"ombord": True} if aboard else {}), **({"facit": f} if (f := (g.ending or {}).get("facit")) else {}),
                **({"dagar": d} if f and (d := pack(g)) else {})}

    def end_seen(self, c: int) -> None:
        """Kaptenen har läst slutet till sista bladet (`forbindelse.seen_end`)."""
        if (seat := self.conns.get(c)) is not None and (g := self.room.games[seat.n]).over and g.boat.id not in self._end_done:
            self._end_done.add(g.boat.id)
            if g.boat.id in self._end_aboard and self._with_world(g):       # filen säger att han läser: annars fick han beskedet om processen dog
                self._save_end()

    def received(self, id: str) -> None:
        """Lobbyn har överfarten i sin fil."""
        self.posts.pop(id, None)

    def told(self, id: str) -> None:
        """Lobbyn har beskedet i sin fil (`server/overgivna.py`)."""
        self.taken.pop(id, None)

    def ends(self) -> list[tuple[int, str, str]]:
        """Var båtarna slutade, till lobbyn (ramen `n`), en gång var."""
        out = [(-1, "n", json.dumps(p)) for p in self._ends]
        self._ends = []
        return out

    def unread(self) -> list[tuple[int, str, str]]:
        """Kaptenen gick: läste han inte klart slutet får lobbyn beskedet."""
        self._lost_away()
        return self.ends() + self._notices()

    def _notices(self) -> list[tuple[int, str, str]]:
        """Beskeden till lobbyn om platserna som gått till en annan (ramen `t`), en gång var."""
        out = [(-1, "t", json.dumps(self.taken[i])) for i in self._untold if i in self.taken]
        self._untold = []
        return out

    def _renew(self, mine: list[int]) -> int | None:
        """Ingen båt är ledig: en båt som slutat (och inte har sin kapten kvar, som ser slutet) ersätts av en ny,
        ledig båt i samma hav (`Sea.renew`). Ett område har `BOATS` båtar i havet samtidigt, inte under havets
        livstid: förut stängde sju båtar som slutat och en frånvarande ägare området för gott. Nyckelns egen båt
        först, annars den som slutat längst sedan."""
        done = [i for i in self.captains_seats() if (g := self.room.games[i]).over
                and not self.room.seats[i].connected and i in g.sea.resting]
        if not done:
            return None
        own = [i for i in done if i in mine]
        n = own[-1] if own else min(done, key=lambda i: self.seen[i] or 0.0)
        renew_boat(self.room, n)
        self.owners[n] = None
        self.seen[n] = None
        return n

    def _reclaim(self) -> int | None:
        """Ingen båt är ledig och ingen är slut: platsen åt en ny kapten efter den som varit borta längst (`_abandoned`),
        med en ny båt. I hamnen (verkstaden) först en båt som ligger kvar förtöjd, hur länge kaptenen än varit borta
        (7.6): den har inget att förlora. Kaptenerna som var ombord när området stängdes (`_gone`) sist av dem."""
        n = None
        if area_def_key(self.key) == HARBOR:
            gone = {s.n for s in self._gone}
            left = [i for i, g in enumerate(self.room.games)
                    if g.boat.sys.moored and not g.over and not self.room.seats[i].connected]
            n = min(left, key=lambda i: (i in gone, self.seen[i] or 0.0), default=None)
        if n is None:
            n = self._abandoned()
            if n is None:
                return None
            self._evict(n)
        renew_boat(self.room, n)
        self.owners[n] = self.seen[n] = None
        return n

    # ------------------------------------------------------------------ övergivna båtar (7.10)
    def last_seen(self, n: int, now: float | None = None) -> float | None:
        """När båt n senast hade sin kapten ombord (unix-tid): nu, om han är inne. None: ingen har haft den."""
        return (time.time() if now is None else now) if self.room.seats[n].connected else self.seen[n]

    def _abandoned(self) -> int | None:
        """Båten vars kapten varit borta längst, minst `ABANDONED_S` i verklig tid (också medan havet stod still och
        servern var nere), eller None. Frågas bara när området är fullt: annars rörs ingen båt. En ansluten kaptens
        aldrig. Bara en båt som vilar utanför havet (`Room.tend`) tas. Är någon inne går havet, och en övergiven båt som
        är kvar i det går till vila på det vanliga sättet; är ingen det står havet still och den kom aldrig dit, så då
        går den till vila här, med samma steg, innan den tas."""
        now, seats = time.time(), self.room.seats
        left = [i for i, g in enumerate(self.room.games)
                if self.owners[i] is not None and not g.over and not seats[i].connected
                and now - (self.seen[i] or now) >= ABANDONED_S]
        n = min((i for i in left if seats[i].resting), key=lambda i: self.seen[i], default=None)
        if n is None and left and self.empty:
            n = min(left, key=lambda i: self.seen[i])
            if not seats[n].starpom:                # ombord när området stängdes, och havet har inte gått sedan dess
                self.room.release(seats[n])
                seats[n].hand_over()
            self.room.rest(n)
        return n

    def _evict(self, n: int) -> None:
        """Kaptenen på plats n har varit borta för länge, och platsen går till en annan: patrullen är avbruten (aldrig
        förlorad), som när en kapten lämnar båten för ett annat hav, och ägaren får veta det av lobbyn när han kommer."""
        g, h = self.room.games[n], self.owners[n]
        self.events.write("overgiven", omrade=self.key, hav=int(g.world.time), bat=n, id=g.boat.id, spelare=short(h),
                          borta_h=round((time.time() - self.seen[n]) / 3600, 1))
        id = secrets.token_hex(8)
        self.taken[id] = {"id": id, "spelare": h, "bat": g.scenario.boat_name}
        self._untold.append(id)
        self.watch.left(n)
        self.room.give_up(n)
        self.owners[n] = self.seen[n] = None

    def place_from(self) -> float:
        """När någon tidigast kan få en plats här (unix-tid; 0: nu), för lobbyn (`Areas.place_free`). Platserna som hålls åt inbjudna (BK1) räknar
        lobbyn själv bort (`Areas._free_from`): de står aldrig på disk."""
        games = self.room.games
        if self.next_world is not None:                     # de som är inne spelar klart i den gamla världen (V1)
            return time.time() + self._old_world_left() if self.conns else 0.0
        if self._sea_over():                                # de som är inne läser slutrapporten (7.8)
            return (self.ended_t or time.time()) + RESTART_AFTER_S if self.conns else 0.0
        seats = self.captains_seats()
        if any(self.owners[i] is None or games[i].over and not self.room.seats[i].connected for i in seats):
            return 0.0
        now = time.time()
        if self.key in PASS_AREAS:                          # där tas ingen frånvarande kaptens plats
            return now + ABANDONED_S
        return min(self.last_seen(i, now) or now for i in seats) + ABANDONED_S

    def _hello(self, seat: Seat, key: str, new: bool, ended: str | None = None, changed: str | None = None) -> str:
        msg = json.loads(seat.hello())
        msg["hello"]["area"] = self.key
        msg["hello"]["seed"] = self.public                  # fröet bygger havets sanning: aldrig till klienten
        msg["hello"]["player"] = key                        # spelarens nyckel, samma som klienten gick in med
        msg["hello"]["token"] = ""                          # platsens nyckel gäller inte: båten hör till spelaren
        msg["hello"]["new_boat"] = new                      # båten blev spelarens nu (klienten skriver ut ordern)
        msg["hello"]["epoch"] = self.epoch
        msg["hello"]["slutnr"] = self._end_nr(self.room.games[seat.n].boat.id)
        if ended:                                           # spelarens båt var i en värld som slutat sedan sist
            msg["hello"]["epoch_end"] = ended
        if changed:                                         # havet i menyn gick inte längre (IN1)
            msg["hello"]["bytt"] = changed
        return json.dumps(msg)

    def message(self, c: int, text: str, lop: int | None = None, got: float | None = None) -> list[tuple[int, str, str]]:
        """En order från anslutningen c. lop: klientens löpnummer; ramen `q` säger lobbyn att ordern är verkställd, före
        svaret så att kvittensen följer med det (`server/forbindelse.py`). got: när lobbyn tog emot ordern
        (`time.monotonic`, samma klocka i alla processer på datorn); har den legat längre än `LATE_S` i röret, för att
        processen hängt, ges den inte, och ramen `s` säger lobbyn det. None: en äldre sida, ordern gäller alltid."""
        seat = self.conns.get(c)
        if seat is None:
            return []
        if got is not None and time.monotonic() - got > forbindelse.LATE_S:
            late = {"spelare": self.owners[seat.n], "lop": lop, "order": json.loads(text)["a"][0]}
            return [(c, "s", json.dumps(late, ensure_ascii=False))]
        # den senaste markeringen före ordern: en ny syns på att den sista är en annan (inte på längden, som står
        # still när rummet har sina `MARKS_KEPT`)
        last = self.room.marks[-1] if self.room.marks else None
        try:
            args = json.loads(text).get("a")
            had = None
            if args and isinstance(args[0], str):
                had = self.moves.before(seat.n, args[0])    # en begäran om omplacering (A4): får han?
            seat.handle(text)
            if had is not None:
                self.moves.after(seat.n, had, self.addrs.get(c))
        except Exception as e:                              # vad som helst från klienten stänger bara den
            print(f"{self.key}: anslutning {c}: {felplats.tell(e)}", file=sys.stderr)
            return [(c, "e", "felaktigt meddelande")]
        new = bool(self.room.marks) and self.room.marks[-1] is not last
        if self.room.marks is not None and (new or seat.noted):
            if new:
                m = self.room.marks[-1]
                self.events.write("fel", omrade=self.key, hav=int(m.get("t", 0)), bat=seat.n, id=m.get("id"),
                                  nr=self.room.journal_seq, spelare=short(self.owners[seat.n]),
                                  adress=short(self.addrs.get(c)))
            self._marked()
        done = [(c, "q", str(lop))] if lop is not None else []
        out = seat.push()                                   # "Jest …" direkt
        return [*done, (c, "o", out)] if out else done

    def touch(self, c: int) -> None:
        """Klientens närvaro (`sim.net.PRESENCE_OP`, planens A3): kaptenen på anslutning c rörde något."""
        seat = self.conns.get(c)
        if seat is not None:
            seat.touch()

    def _idle(self) -> list[tuple[int, str, str]]:
        """Kaptenerna som inte rört något på `IDLE_LEAVE_S` (planens A3) lämnar befälet åt starpom genast, samma väg
        som en utloggning utan väntan (`leave`), och anslutningen stängs med `IDLE_LEFT`. Båten är kvar hans. Den som är i
        hytten får vara kvar till `CABIN_LEAVE_S` (UT2, `Seat.gone_idle`), om inte havet eller världen är full av kaptener."""
        out = []
        crowded = self.world_full or len(self.conns) >= boats_of(self.key)
        for c, seat in list(self.conns.items()):
            if seat.gone_idle(crowded):
                out.append((c, "e", CABIN_LEFT if seat.untouched_s >= CABIN_LEAVE_S else IDLE_LEFT))
                self.leave(c, grace=False, why="overksam")
        return out

    def recall_own(self, n: int | None, who: str | None = None) -> None:
        """Båten på plats n har kallats hem för skott mot stabens order (`handelser.RECALLED`, `Watch`): ägaren till
        lobbyn (planens A3). `who`: ägaren när båten sköt, om platsen sedan fått en ny båt."""
        h = who or (self.owners[n] if n is not None and n < len(self.owners) else None)
        if h:
            self.recalled.append(h)

    def _marked(self) -> None:
        """En kapten skrev `fel`: området sparas genast, och en kopia läggs i `omraden/fel/` (läget när det skrevs).
        Högst var `MARK_SAVE_GAP_S` sekund: en kapten som skriver `fel` om och om igen ska inte hålla området i sparandet."""
        real = time.monotonic()
        if real - self._mark_saved_t < MARK_SAVE_GAP_S:
            return
        self._mark_saved_t = real
        try:
            self.save()
            self.store.mark_copy()
        except Exception as e:                              # spelet går vidare; markeringen står i nästa sparning
            print(f"{self.key}: kunde inte spara markeringen: {felplats.tell(e)}", file=sys.stderr)

    def leave(self, c: int, grace: bool = True, why: str | None = None) -> None:
        """Kaptenen går (loggar ut = går till hytten, `docs/historik/VARLDEN.md` § 7). Är han den siste i området tar starpom
        befälet genast och havet står still tills någon kommer (lobbyn sparar och stänger); spelar andra väntar havet
        `GRACE_S` på honom, sedan för starpom båten och efter `REST_AFTER_S` vilar den (`sim/net.py`).
        grace False: havet väntar inte, starpom tar befälet genast. Lobbyn säger det när anslutningen var kort eller
        adressen nyss fått vänta (`server/granser.py`, `Guard.grace`, planens A1): en spelare som går in och ut ska
        inte kunna hålla havet för de andra. why: varför, för händelseloggen ("sparkad": `k114-admin sparka`)."""
        seat = self.conns.pop(c, None)
        if seat is not None:
            self._log_out(c, seat, why, grace=grace)
        self.addrs.pop(c, None)
        if seat is not None and self.room.games[seat.n].over and c not in self.acks:
            self._end_done.add(self.room.games[seat.n].boat.id)     # en äldre klient visade det
        self.acks.discard(c)
        if seat is not None and seat not in self.conns.values():
            self.room.release(seat)
            self.seen[seat.n] = time.time()
            if (self.empty or not grace) and not seat.starpom:
                seat.hand_over()

    def _log_out(self, c: int, seat: Seat, why: str | None, grace: bool = True) -> None:
        g = self.room.games[seat.n]
        stay = self.stays.pop(c, None)
        self.events.write("ut", omrade=self.key, hav=int(g.world.time), bat=seat.n, id=g.boat.id,
                          spelare=short(self.owners[seat.n]), adress=short(self.addrs.get(c)), skal=why,
                          vantan=False if not grace else None, **(stay.close() if stay is not None else {}))

    def log_closed(self) -> None:
        """Processen slutar med kaptener inne (en driftsättning, lobbyn borta): deras besök i händelseloggen. Bara loggen:
        platserna sparas som de är, så att den som kommer tillbaka direkt har kvar befälet (`_captains_gone`)."""
        for c, seat in list(self.conns.items()):
            if c in self.stays:
                self._log_out(c, seat, "stangd")

    def boats(self) -> list[dict]:
        """Båtarna för `k114-admin batar`: platsen, båtens id, vem som för den (`Seat.who`), ägaren och adressen
        (hasharnas början), och när den senast hade sin kapten."""
        out = []
        for n, seat in enumerate(self.room.seats):
            g = self.room.games[n]
            out.append({"bat": n, "id": g.boat.id, "lage": seat.who, "slut": bool(g.over) or None,
                        "medbat": True if seat.staffed else None,
                        "spelare": short(self.owners[n]), "adress": short(self.addr_of(n)),
                        "sedd": handelser.stamp(self.last_seen(n)) if self.last_seen(n) else None,
                        "anslutning": next((c for c, s in self.conns.items() if s.n == n), None)})
        return out

    def _captains_gone(self) -> None:
        """Kaptenerna som var ombord när filen sparades och inte kommit tillbaka när havet ska gå är borta (området
        stängdes medan de spelade: lobbyn stängdes eller driftsattes, processen fick SIGTERM eller dödades): som om de
        gått när området stängdes (`leave` för den siste) tar starpom befälet. Förut stod deras platser som tagna utan
        starpom och utan `left_t`, och havet stod still tills alla som varit ombord kommit tillbaka (`Room.manned`).
        Det sker först här, när havet ska gå, så att den som kommer tillbaka direkt har kvar befälet, och i journalen
        (`ut`, `starpom`) så att uppspelningen (`kalibrering/spela_upp.py`) gör detsamma."""
        room = self.room
        for seat in self._gone:
            if room.seats[seat.n] is seat and seat.claimed and not seat.starpom and not seat.connected:
                room.release(seat)
                if not room.games[seat.n].over and not seat.resting:
                    seat.hand_over()
        self._gone = []

    @property
    def empty(self) -> bool:
        return not self.conns

    def frame(self, now: float | None = None) -> list[tuple[int, str, str]]:
        """Ett steg av klockan och sändningarna."""
        if self._gone:
            self._captains_gone()
        by_seat = {id(s): c for c, s in self.conns.items()}
        out = [(by_seat[id(seat)], "o", out) for seat, out in self.clock.frame(now) if id(seat) in by_seat]
        self.crew.poll()                            # medbåtarna (M10.2)
        self.watch.poll()                           # händelseloggen: skott, sänkningar, hemkallelser, krisen
        for stay in self.stays.values():
            stay.poll()
        out += self.moves.poll()
        out += self._departures()
        self._lost_away()
        out += self.world_up(now=self.world is not None and self.ended_t is None and self._sea_over())
        out += self._ending()
        out += self._idle()
        return out + self.recalls() + self.ends() + self._notices()

    def recalls(self) -> list[tuple[int, str, str]]:
        """Hemkallelserna till lobbyn, inte till en anslutning (ramen `h`), en gång var."""
        out = [(-1, "h", json.dumps({"spelare": h})) for h in self.recalled]
        self.recalled = []
        return out

    def save_due(self, real: float | None = None) -> bool:
        """Dags att spara under spelet: `SAVE_EVERY_GAME_S` spelsekunder och `SAVE_MIN_REAL_S` sekunder sedan sist. En helt ny båt
        sparas genast, inom samma `SAVE_MIN_REAL_S`: dog processen före nästa sparning fick kaptenen en annan båt, och två nya
        kaptener kunde få varandras båtnamn."""
        real = time.monotonic() if real is None else real
        if self._new_boat and real - self._save_tried_t >= SAVE_MIN_REAL_S:
            return True
        return (self.room.games[0].now - self._saved_game_t >= SAVE_EVERY_GAME_S
                and real - self._saved_real_t >= SAVE_MIN_REAL_S)

    # ------------------------------------------------------------------ sparfilen
    def _forget_text(self) -> None:
        """Före varje sparning (SP1): orderna i journalen från före den äldsta filen som en uppspelning kan börja ur stryks
        (`Store.oldest_start`; en kopia har minst raderna från den senaste sparningen före sin tid)."""
        now = self.store.now()
        oldest = self.store.oldest_start()
        if oldest is not None and (old := [x for x in self.saves if x[0] <= oldest]):
            self.room.forget_orders(old[-1][1])
            self.saves = self.saves[len(old) - 1:]
        if not self.saves or now - self.saves[-1][0] >= SAVES_GAP_S:
            self.saves.append([now, self.room.journal_seq])

    def _head(self) -> dict:
        room, now = self.room, time.time()
        return {"format": FORMAT, "version": VERSION, "key": self.key, "seed": self.room.seed,
                "saved": now, "public": self.public, "sea_s": room.games[0].world.time,
                "journal": room.journal or [], "journal_seq": room.journal_seq, "marks": room.marks or [], "sparade": self.saves,
                "posts": list(self.posts.values()), "arrived": self.arrived, "fransagna": list(self.taken.values()), "slut_sagda": sorted(self._end_told),
                "slut_klara": sorted(self._end_done), "slut_ombord": sorted(self._end_aboard),
                "slut_nr": {b: nr for b, nr in self._end_nrs.items() if b in self._end_told},
                "epoch": self.epoch, "code_epoch": EPOCH, "former": self.former, "why": self.why,
                "omplaceringar": self.moves.state(), "forra": self.last,
                "handelser": {"rader": [r for r in self.reports if r["slag"] != "kamrat"], "raknade": self.counted[:2]},
                # KM1, för sig: också den förra versionen läser filen
                "kamrater": [r for r in self.reports if r["slag"] == "kamrat"], "raknade_bragder": self.counted[2],
                "kaptener": self.captains, "start": self._start(), "start_klocka": self._start_clock(), "skyttar": self.watch.shooters(),
                "seats": [{"owner": o, "seen": self.last_seen(s.n, now), "claimed": s.claimed, "starpom": s.starpom,
                           "starpom_t": s.starpom_t} for s, o in zip(room.seats, self.owners)]}

    def _start(self) -> str:
        """Dagen då havet började ("26 OKTOBER 1962"): epokens, eller områdets i ett hav från före 7.8."""
        from sim.area import AREAS
        epoch = self.room.games[0].world.epoch
        return epoch.start if epoch is not None else AREAS[area_def_key(self.key)].date

    def _start_clock(self) -> int:
        """Klockslaget då havet började."""
        return self.room.games[0].start_clock

    def to_state(self) -> dict:
        return {**self._head(), "sea": self.room.games[0].sea.to_state()}

    def state_parts(self) -> Iterator[str]:
        """`to_state` som JSON-text i bitar (samma fil): havet kodas ett objekt i taget (`Sea.state_text`). Som dict
        stod hela havet i minnet var gång området sparades, och det var hälften av processens minne (planens 5.6:
        8 båtar efter 6 h 242 MB, varav ~120 MB sparandet)."""
        head = json.dumps(self._head(), separators=(",", ":"))
        yield head[:-1] + ',"sea":'
        yield from self.room.games[0].sea.state_text()
        yield "}"

    def save(self) -> None:
        """Hela området till filen, packat och atomärt (en halv fil blir aldrig kvar), med säkerhetskopior
        (`server/sparande.py`), och läget bredvid."""
        self._save_tried_t = t0 = time.monotonic()
        self._forget_text()
        size = self.store.save(self.state_parts())
        self._new_boat = False
        self._saved_game_t, self._saved_real_t = self.room.games[0].now, time.monotonic()
        if self._fall is not None and self._saved_game_t > self._fall["hav"] + FALL_NEAR_S:
            self._fall = None                       # havet gick förbi stället där klockan föll
            self.store.write_fall(None)
        self._write_summary()
        if self.load.saved(s := time.monotonic() - t0, size):
            self.events.write("sparning_lang", omrade=self.key, hav=int(self.room.games[0].now), ms=round(s * 1000), kb=round(size / 1024))
            print(f"{self.key}: att spara tog {s:.1f} s ({size >> 10} kB): havet stod still", file=sys.stderr)

    def log_load(self, least_s: float = 0.0) -> None:
        """Raden `last` i händelseloggen (ST5): lasten sedan den förra raden."""
        if (row := self.load.hour(least_s)) is not None:
            self.events.write("last", omrade=self.key, hav=int(self.room.games[0].now), **row)

    def summary(self) -> dict:
        """Läget som menyn visar innan man går in (planens 5.6): epoken, kodens epok, havets tid och slut, och om
        havet är slut (världen börjar då om, `_restart_due`; `forra` är då epoken som just slutat). `owners` är för lobbyn (`Areas.boat_of`)
        och `plats_fran` (`place_from`) för `Areas.place_free`: de går aldrig ut (`Areas.status` säger bara om en plats är ledig nu).
        `pa_vag`: båtarna som lämnat havet och som lobbyn inte kvitterat (`WorldState._collect_posts`).
        `vilar`: `_captains_rest`, för provet efter utläggningen (U2). `varld` (V1): havets världstid och världens läge som det
        senast hörde det: ur det återskapar lobbyn en `varldslaget.json` som försvunnit, också ödet (`odets_tal`, UT7: går aldrig ut). `slut_olast`: spelarna som inte läst
        klart sin båts slut, eller vars besked lobbyn inte kvitterat (`Areas.unread`). `slut_med_varlden` (VS1): de som var borta när havet slutade med
        världen; de står inte i `owners` längre, och lobbyn ska veta att de inte fått veta varför (`WorldState._former`)."""
        world, over = self.room.games[0].world, self._sea_over()
        last = {"epok": self.epoch, "skal": _why_over(world), "datum": _ended_date(self.key, world)} if over else self.last
        return {"epoch": self.epoch, "code_epoch": EPOCH, "sea_s": int(world.time), "sea_end_s": world.sea_end,
                "over": over, "owners": (owners := self.owners_live()), "pa_vag": list(self.posts.values()), "sedda": self._seen_live(owners), "tysta": self.quiet(),
                "plats_fran": self.place_from(), "slut_olast": self._unread_owners(), "slut_med_varlden": self._ended_with_world(),
                "vilar": self._captains_rest(), "start": self._start(), "start_klocka": self._start_clock(), "forra": last,
                **({"varld": {"w": self._world_t(), **{k: self.world[k] for k in ("rev", "lage", "steg")},
                             **{k: self.world[k] for k in ("odet_fran", "odets_tal") if k in self.world}}}
                   if self.world is not None else {}),
                "lage": world.epoch.phase if world.epoch is not None else None,
                "omstart_t": self.ended_t + RESTART_AFTER_S if self.ended_t is not None else None}

    def _unread_owners(self) -> list[str]:
        out = {p["spelare"] for p in self.taken.values()}
        if self.room.games[0].world.outcome is None or self.world is not None:
            old = {s.n for c, s in self.conns.items() if c not in self.acks}
            out |= {o for n, (o, g) in enumerate(zip(self.owners, self.room.games)) if o is not None and g.over and n not in old
                    and g.boat.id not in self._end_done
                    and (g.world.boat_outcome(g.boat.id) or {}).get("outcome") not in ("transferred", "quit")}
        return sorted(out)

    def _ended_with_world(self) -> list[str]:
        return sorted({o for n, (o, g) in enumerate(zip(self.owners, self.room.games)) if o is not None and self._with_world(g)
                       and not self.room.seats[n].connected and g.boat.id not in self._end_done} if self.world is not None else ())

    def _captains_rest(self) -> bool:
        """Ligger ingen kaptens båt kvar i havet? En som gör det går vidare under starpom så snart någon annan går in."""
        return not any(o is not None and not g.over and n not in g.sea.resting
                       for n, (o, g) in enumerate(zip(self.owners, self.room.games)))

    def _write_summary(self) -> None:
        try:
            self.store.write_summary(self.summary())
        except OSError as e:                                # menyn klarar sig utan läget
            print(f"{self.key}: kunde inte skriva läget: {felplats.tell(e)}", file=sys.stderr)


def _why_over(world) -> str:
    """Varför havet är slut (`ENDS`); var krisen löst slutade världen i fred (E3)."""
    if world.epoch is not None and world.epoch.phase == AGREEMENT and (world.outcome or {}).get("outcome") == "epoch_over":
        return PEACE_END
    return ENDS.get((world.outcome or {}).get("outcome"), "havet")


def _began_clock(key: str, state: dict) -> int:
    """Klockslaget då havet i en sparfil eller ett läge började; före V1 alltid områdets."""
    from sim.area import AREAS
    c = state.get("start_klocka")
    return c if isinstance(c, int) else AREAS[area_def_key(key)].start_clock


def _ended_date(key: str, world) -> str:
    """Havets datum när det tog slut."""
    from sim.area import AREAS
    adef = world.epoch.adef if world.epoch is not None else AREAS[area_def_key(key)]
    return sea_date(key, int((world.outcome or {}).get("t", world.time)), adef.date, adef.start_clock)


def migrate(state: dict) -> dict:
    """En sparfil i en äldre version till den här; ValueError om den inte går (området börjar då om).

    1 ⇒ 2 (M5.2): platsens nyckel (`token`, som klienten fick i hälsningen) blir båtens ägare, så att samma sträng
    som spelarens nyckel tar tillbaka båten; en plats som ingen tagit har ingen ägare.
    2 ⇒ 3 (M5.5): världens epok i området (den första), kodens epok när filen skrevs, och ingen tidigare epok.
    3 ⇒ 4 (M5.5 rättat): de tidigare ägarna med skälet var för sig (`former`, förut en lista och ett skäl).
    4 ⇒ 5 (V3): rummets journal (tom: den börjar nu) och markeringarna.
    5 ⇒ 6 (7.7): överfarterna, ut och in (inga än).
    6 ⇒ 7 (7.10): `seen` var när kaptenen gick in om han var ombord när filen sparades, och saknades i de äldsta: då
    gäller när filen sparades, så att ingen räknas som borta längre än han varit. Inga har förlorat sin plats.
    7 ⇒ 8 (7.8): hur den förra epoken slutade är okänt, och kaptenerna har inga nummer än. Havet i filen har ingen epok och
    går till sin tid är slut.
    8 ⇒ 9 (V1): inga händelser till världens läge. Havet är från före den gemensamma världen, som har ett högre nummer: det
    arkiveras när det öppnas av en lobby.

    Formen prövas också (`_check`): en fil som går att läsa men har fel form ger ValueError, inte ett KeyError
    längre fram, så att området läser nästa kopia i stället för att inte gå att öppna."""
    if not isinstance(state, dict) or state.get("format") != FORMAT:
        raise ValueError("sparfilen är inget område")
    try:
        if state.get("version") == 1:
            state["seats"] = [{"owner": owner(s["token"]) if s["claimed"] else None, "seen": None,
                               "claimed": s["claimed"], "starpom": s["starpom"]} for s in state["seats"]]
            state["version"] = 2
        if state.get("version") == 2:
            state.update(epoch=1, code_epoch=1, former={}, why=None, version=4)
        if state.get("version") == 3:
            state.update(former={o: state.get("why") or "driftsattning" for o in state["former"]}, version=4)
        if state.get("version") == 4:
            state.update(journal=[], journal_seq=0, marks=[], version=5)
        if state.get("version") == 5:
            state.update(posts=[], arrived=[], version=6)
        if state.get("version") == 6:
            saved = state.get("saved")
            saved = float(saved) if isinstance(saved, (int, float)) else time.time()
            for s in state["seats"]:
                if s["owner"] is not None and (s["seen"] is None or s["claimed"] and not s["starpom"]):
                    s["seen"] = max(s["seen"] or 0.0, saved)
            state.update(fransagna=[], version=7)
        if state.get("version") == 7:
            state.update(forra=None, kaptener={}, version=8)
        if state.get("version") == 8:
            state.update(handelser={"rader": [], "raknade": [0, 0]}, version=9)
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"sparfilen har fel form ({type(e).__name__}: {e})") from None
    if state.get("version") != VERSION:
        raise ValueError("sparfilen är inget område i den här versionen")
    _check(state)
    return state


def _check(state: dict) -> None:
    """ValueError om områdets fält inte har den form som `Area` läser (havet prövas av `Sea.from_state`)."""
    def bad(what: str) -> ValueError:
        return ValueError(f"sparfilen har fel form: {what}")
    for k in ("seed", "epoch", "code_epoch", "journal_seq"):
        if not isinstance(state.get(k), int) or isinstance(state.get(k), bool):
            raise bad(k)
    if not isinstance(state.get("sea"), dict):
        raise bad("sea")
    former = state.get("former")
    if not isinstance(former, dict) or not all(isinstance(o, str) and isinstance(w, str) for o, w in former.items()):
        raise bad("former")
    if state.get("why") is not None and not isinstance(state["why"], str):
        raise bad("why")
    if not isinstance(state.get("journal"), list) or not all(isinstance(r, list) and len(r) == 5
                                                               for r in state["journal"]):
        raise bad("journal")
    if not isinstance(state.get("marks"), list) or not all(isinstance(m, dict) for m in state["marks"]):
        raise bad("marks")
    if not isinstance(state.get("posts"), list) or not all(
            isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("owner"), str)
            and isinstance(p.get("bag"), dict) for p in state["posts"]):
        raise bad("posts")
    if not isinstance(state.get("arrived"), list) or not all(isinstance(i, str) for i in state["arrived"]):
        raise bad("arrived")
    taken = state.get("fransagna")
    if not isinstance(taken, list) or not all(
            isinstance(p, dict) and all(isinstance(p.get(k), str) for k in ("id", "spelare", "bat")) for p in taken):
        raise bad("fransagna")
    last = state.get("forra")
    if last is not None and not (isinstance(last, dict) and isinstance(last.get("epok"), int)
                                 and isinstance(last.get("skal"), str)):
        raise bad("forra")
    if not isinstance(state.get("kaptener"), dict) or not all(isinstance(w, str) for w in state["kaptener"].values()):
        raise bad("kaptener")
    def rows(value, *kinds: str) -> bool:
        return isinstance(value, list) and all(
            isinstance(r, dict) and isinstance(r.get("id"), str) and r.get("slag") in kinds
            and all(isinstance(r.get(k), int) for k in ("i", "t", "rev", "kvitt")) for r in value)

    told = state.get("handelser")
    if not isinstance(told, dict) or not isinstance(told.get("raknade"), list) or len(told["raknade"]) != 2 or \
            not all(isinstance(n, int) for n in told["raknade"]) or not rows(told.get("rader"), "skott", "lugn"):
        raise bad("handelser")
    saves = state.get("sparade") or []              # får saknas (före SP1)
    if not isinstance(saves, list) or not all(isinstance(x, list) and len(x) == 2 and all(
            isinstance(v, (int, float)) for v in x) for x in saves):
        raise bad("sparade")
    if not rows(state.get("kamrater", []), "kamrat") or not isinstance(state.get("raknade_bragder", 0), int):      # får saknas (KM1)
        raise bad("kamrater")
    shooters = state.get("skyttar") or {}           # får saknas (före 2026-12-22)
    if not isinstance(shooters, dict) or not all(
            isinstance(s, dict) and isinstance(s.get("bat"), int) and isinstance(s.get("spelare"), str)
            for s in shooters.values()):
        raise bad("skyttar")
    seats = state.get("seats")
    if not isinstance(seats, list):
        raise bad("seats")
    for s in seats:
        if (not isinstance(s, dict) or not all(k in s for k in ("owner", "seen", "claimed", "starpom"))
                or not (s["owner"] is None or isinstance(s["owner"], str))
                or not (s["seen"] is None or isinstance(s["seen"], (int, float)))):
            raise bad("seats")


# ---------------------------------------------------------------------- ramarna mellan processerna
def frame(c: int, kind: str, text: str) -> bytes:
    data = text.encode()
    return f"{c} {kind} {len(data)}\n".encode() + data


async def read_frame(reader: asyncio.StreamReader) -> tuple[int, str, str] | None:
    """Nästa ram, eller None när processen stängt."""
    head = await reader.readline()
    if not head:
        return None
    c, kind, n = head.decode().split()
    data = await reader.readexactly(int(n))
    return int(c), kind, data.decode()


# ---------------------------------------------------------------------- processen
async def _run(key: str, path: Path, seed: int, out) -> None:
    """Första raden på stdin är världens läge (`varlden`, V1), och området byggs efter det. Den läses med samma läsare som
    sedan läser orderna: lobbyn skickar `enter` direkt efter, och ett vanligt `readline` på stdin hade svalt den. Är första
    raden något annat är havet för sig (hamnen, testerna), och raden är dess första order."""
    reader = asyncio.StreamReader(limit=1 << 20)
    await asyncio.get_running_loop().connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), sys.stdin)
    first, world = await reader.readline(), None
    try:
        msg = json.loads(first)
        if msg.get("op") == "varlden":
            first, world = b"", msg
    except (ValueError, AttributeError):
        pass
    await _serve(Area(key, path, seed, world=world, staff=from_env()), out, reader, first)


async def _serve(area: Area, out, reader: asyncio.StreamReader, first: bytes = b"") -> None:
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    def emit(items) -> None:
        try:
            for c, kind, text in items:
                out.write(frame(c, kind, text))
            if items:
                out.flush()
        except (BrokenPipeError, ConnectionResetError):
            stop.set()                              # lobbyn är borta: spara och sluta

    def save() -> None:
        try:
            area.save()
        except Exception as e:                      # en fil som inte gick att skriva: spelet går vidare
            print(f"{area.key}: kunde inte spara: {felplats.tell(e)}", file=sys.stderr)

    async def orders() -> None:
        try:
            line = first
            while line := line or await reader.readline():
                row, line = line, b""
                try:
                    msg = json.loads(row)
                    op = msg.get("op")
                    if op == "enter":
                        if msg.get("kvitterar"):
                            area.acks.add(int(msg["c"]))
                        emit(area.enter(int(msg["c"]), msg.get("player"), msg.get("addr"), msg.get("kort"),
                                        msg.get("overfart"), msg.get("slut"), msg.get("erbjud"),
                                        bool(msg.get("besked", True)), msg.get("omplacerad"), msg.get("samma"), msg.get("kapten"),
                                        msg.get("staben"), msg.get("undvik"), msg.get("sprak"), msg.get("vard")))
                    elif op == "hall":              # en plats åt en inbjuden kamrat (BK1); utan fråga: havet öppnades igen
                        ok = area.hold(str(msg["spelare"]), float(msg["s"]))
                        if "q" in msg:
                            emit([(int(msg["q"]), "a", json.dumps({"ok": ok}))])
                    elif op == "slapp":             # … som inte behövs längre
                        area.release(str(msg["spelare"]))
                    elif op == "sallskap":          # … vem spelaren seglar ihop med, och om det finns plats
                        emit([(int(msg["q"]), "a", json.dumps(area.company(str(msg["spelare"]), msg.get("gast")), ensure_ascii=False))])
                    elif op == "ihop":              # … båda är inne
                        emit([(int(msg["q"]), "a", json.dumps({"svar": area.pair(str(msg["vard"]), str(msg["gast"]), bool(msg["ny"]))},
                                                              ensure_ascii=False))])
                    elif op == "begaran":           # … och kamratens båt ska hit
                        emit([(int(msg["q"]), "a", json.dumps({"svar": area.ask_area(str(msg["spelare"]), str(msg["till"]), msg.get("bat"))}))])
                    elif op == "kamrat":            # … och stabens ord till kamraten
                        emit([(int(msg["q"]), "a", json.dumps({"ok": area.comrade_word(str(msg["spelare"]), str(msg["ord"]), str(msg["bat"]), str(msg["till"]))}))])
                    elif op == "varlden":           # världens läge (V1)
                        emit(area.world_state(msg))
                    elif op == "varldstakt":        # taket för takten (V2)
                        area.pace(msg["tak"])
                    elif op == "fullt":             # är världen full av kaptener (UT2)?
                        area.world_full = bool(msg["ja"])
                    elif op == "medbatar":          # taket för medbåtarna när lasten är hög (M10.3)
                        area.crew.cap = msg["tak"]
                    elif op == "kvitto_handelser":  # lobbyn har händelserna
                        area.acked(msg["handelser"])
                    elif op == "omplacera":         # lobbyn har spärrat kaptenen och valt området (A4)
                        area.moves.go(str(msg["spelare"]), str(msg["till"]), float(msg["tid"]))
                    elif op == "kvitto":            # lobbyn har överfarten (7.7)
                        area.received(str(msg["id"]))
                    elif op == "kvitto_plats":      # … och beskedet till den som förlorat sin plats (7.10)
                        area.told(str(msg["id"]))
                    elif op == "msg":
                        emit(area.message(int(msg["c"]), str(msg["text"]), msg.get("lop"), msg.get("t")))
                    elif op == "slutsett":          # kaptenen har läst slutet (SF1)
                        area.end_seen(int(msg["c"]))
                    elif op == "touch":
                        area.touch(int(msg["c"]))
                    elif op == "leave":
                        area.leave(int(msg["c"]), bool(msg.get("grace", True)), msg.get("why"))
                        emit(area.unread())         # nu: ett tomt område stänger direkt
                        save()                      # kaptenen gick: det han gjort är sparat
                    elif op == "batar":                # k114-admin: svaret går till frågan (q < 0)
                        emit([(int(msg["q"]), "a", json.dumps(area.boats(), ensure_ascii=False))])
                    elif op == "har":                   # lobbyn: har spelaren en båt här (H2)?
                        emit([(int(msg["q"]), "a", json.dumps({"bat": area.owners_live().get(msg["spelare"])}))])
                    elif op == "lamna":                 # … och nu har han lämnat den för ett annat hav
                        emit(area.give_up(str(msg["spelare"])))
                        emit(area.recalls())            # nu: ett tomt område stänger direkt efter svaret
                        emit([(int(msg["q"]), "a", "{}")])
                    elif op == "close":
                        break
                except Exception as e:              # en rad som inte går att läsa: nästa
                    print(f"{area.key}: en order från lobbyn: {felplats.tell(e)}", file=sys.stderr)      # aldrig raden
        finally:
            stop.set()                              # stäng, eller lobbyn är borta: alltid sparat

    emit([(-1, "l", str(int(area.room.games[0].now))), *area.unread()])                           # laddat: lobbyn får starta nästa

    async def clock() -> None:
        beat = last = time.monotonic()
        area.load.start()
        said = area.room.games[0].now
        try:
            while True:
                await asyncio.sleep(0.05)
                now = time.monotonic()
                area.load.meter.gap(now - last)
                last = now
                if now - beat >= BEAT_S:
                    beat = now
                    row = area.load.beat()
                    if area.load.due():
                        area.log_load()
                        row |= area.load.since()    # raden står i loggen: pulsen räknar inte samma timme en gång till
                    emit([(-1, "p", json.dumps({**row, "medbatar": len(area.crew.live())}))])
                emit(area.frame())
                if abs((t := area.room.games[0].now) - said) >= SAY_SEA_S:
                    said = t
                    emit([(-1, "g", str(int(t)))])
                if area.save_due():
                    save()
        except asyncio.CancelledError:
            raise
        except Exception as e:                      # klockan föll: spara det som är och stäng
            stop.set()                              # först: havet stängs vad som än händer här
            print(f"{area.key}: klockan: {felplats.tell(e)}", file=sys.stderr)
            try:
                area.fell(e)
            except Exception as why:
                print(f"{area.key}: kunde inte minnas fallet: {felplats.tell(why)}", file=sys.stderr)

    tasks = [asyncio.ensure_future(orders()), asyncio.ensure_future(clock())]
    await stop.wait()
    for t in tasks:
        t.cancel()
    area.log_closed()
    save()
    area.log_load(SHORT_S)
    emit(area.world_up(now=True))
    emit([(-1, "x", "")])


def main(argv: list[str] | None = None) -> None:
    key, path, seed = (argv or sys.argv[1:])[:3]
    out = os.fdopen(os.dup(1), "wb")                # ramarna; print och annat i sim/ går till stderr
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    felplats.quiet()
    asyncio.run(_run(key, Path(path), int(seed), out))


# ---------------------------------------------------------------------- lobbyns sida
Send = Callable[[int, str, str], Awaitable[None]]


class AreaProcess:
    """Ett områdes process sedd från lobbyn: order in, ramar ut till `deliver(anslutning, sort, text)`."""

    # en ny båt efter slutet (SF1): satta av `Areas._opened`
    finished: Callable[[str, dict], None] | None = None
    avoid: Callable[[str, str], list[float] | None] | None = None

    def __init__(self, key: str, path: Path, seed: int, deliver: Send,
                 recalled: Callable[[str], None] | None = None,
                 departed: Callable[[int, dict], bool] | None = None, arrived: Callable[[str], None] | None = None,
                 taken: Callable[[str, dict], bool] | None = None,
                 moved: Callable[[str, str], tuple[str, float]] | None = None,
                 barred: Callable[[str], float | None] | None = None,
                 same: Callable[[str], list[str]] | None = None, world=None,
                 heard: Callable[[str, dict], list] | None = None) -> None:
        """recalled(ägaren): en båt i området har kallats hem för att ha sänkt en egen båt (planens A3). departed(anslutningen
        eller -1, överfarten): en båt har lämnat området (7.7), sant när lobbyn har den i sin fil; arrived(numret): en har
        kommit in. taken(området, {id, spelare, bat}): ägarens plats har gått till en annan (7.10), sant när det står i lobbyns fil.
        moved(området, ägaren): kaptenerna har röstat för att hans båt omplaceras (A4), svaret är dit den ska och när han får
        komma tillbaka; barred(ägaren): när den som omplacerats får begära och rösta igen.
        world (`varldslaget.WorldState`), heard(området, ramen `v`): den gemensamma världen (V1); None: havet är för sig."""
        self.world, self.heard = world, heard
        self.cap: int | None = None                 # taket för takten som processen fick det senast (V2)
        self.full = False                           # … och om världen är full (`tell_full`)
        self.beat: Callable[[str, dict], None] | None = None    # pulsens innehåll: lasten och medbåtarna (M10.3)
        self.staff = 0                              # medbåtarna i havet, som pulsen senast sade det
        self.load: dict | None = None               # … och hela pulsen (ST5, `k114-admin last`)
        self.loaded = asyncio.Event()               # processen har läst eller byggt sitt hav (V2), eller är borta
        self.number: int | None = None              # världens nummer i havet, som processen sade det senast
        self.key, self.path, self.seed, self.deliver = key, path, seed, deliver
        self.recalled, self.departed, self.arrived, self.taken = recalled, departed, arrived, taken
        self.moved, self.barred, self.same = moved, barred, same
        self.conns: set[int] = set()
        self.sprak: dict[int, str] = {}             # anslutningarna som inte är svenska (`Areas.sprak`)
        # anslutningarna som har en båt (hälsningen har kommit), inte de som väntar vid kanten eller just fått nej:
        # bara de räknas mot områdets `BOATS`
        self.aboard: set[int] = set()
        self.captains: dict[int, str] = {}          # anslutningen → spelaren (nyckelns SHA-256)
        self.proc: asyncio.subprocess.Process | None = None
        self.heard_t = time.monotonic()             # när processen senast hördes av (vilken ram som helst)
        self.sea_t = self.opened_t = 0              # havets tid som processen sade den senast, och när det öppnades
        self.closing = False
        self.asking = 0                             # lobbyns frågor som väntar på svar: området stängs inte under dem
        self.entering: dict[int, str] = {}          # som `captains`, de som processen inte svarat ännu (`Areas._known`)
        self.done = asyncio.Event()
        self._reader: asyncio.Task | None = None
        self._asks: dict[int, asyncio.Future] = {}   # `ask`: frågorna (nummer < -1) som väntar på svar
        self._ask_ids = 1

    async def start(self) -> None:
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "server.omrade", self.key, str(self.path), str(self.seed),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            cwd=str(Path(__file__).resolve().parents[1]), limit=1 << 20, start_new_session=True)
        self._reader = asyncio.ensure_future(self._read())
        self._watcher = asyncio.ensure_future(self._watch())
        self.tell()                                 # första raden: världens läge

    def tell(self) -> None:
        """Ordern `varlden`: världens hela läge. Processen gör inget med ett den redan har."""
        if self.world is not None:
            if self.number is None:
                self.number = self.world.number     # havet byggs i den här världen
            self._send(self.world.message(self.key))

    def tell_pace(self) -> None:
        """Ordern `varldstakt`, bara när taket ändrats."""
        cap = self.world.pace(self.key) if self.world is not None and not self.old_world else None
        if cap != self.cap:
            self.cap = cap
            self._send({"op": "varldstakt", "tak": cap})

    def tell_full(self, full: bool) -> None:
        """Ordern `fullt`, bara när det ändrats: då får en kapten som somnat i hytten lämna plats (`Area._idle`)."""
        if full != self.full:
            self.full = full
            self._send({"op": "fullt", "ja": full})

    def tell_staff(self, cap: int | None) -> None:
        """Ordern `medbatar`: taket för dem (`medbatar.Governor`), None: inget."""
        self._send({"op": "medbatar", "tak": cap})

    @property
    def alive(self) -> bool:
        """Processen går: den har hörts av nyss (`BEAT_S`)."""
        return not self.done.is_set() and time.monotonic() - self.heard_t < ALIVE_S

    @property
    def hangs(self) -> bool:
        """Processen har läst in sitt hav men hörs inte: lobbyn skickar ingen dit och väntar inte på svar. Den kan vara långsam
        och komma tillbaka; efter `HUNG_S` dödas den (`_watch`). Medan havet läses in är den alltid tyst."""
        return self.loaded.is_set() and not self.done.is_set() and not self.alive

    async def _watch(self) -> None:
        """Se efter att processen hörs: frågorna till en som hänger får inget svar (`Areas._ask`), och är den tyst för länge dödas
        den. `done` kommer först när den är borta, och ingen ny startas dessförinnan (`Areas._opened`): aldrig två på en fil."""
        seen, quiet, last, real, laps, clock = self.heard_t, 0.0, time.monotonic(), 0.0, 0, time.time()
        while not self.done.is_set():
            await asyncio.sleep(WATCH_S)
            now, wall = time.monotonic(), time.time()
            if self.heard_t == seen:                # väggklockan går också i viloläge, den andra gör det inte alltid
                quiet, real, laps = self._quiet(quiet, now - last), real + max(now - last, wall - clock), laps + 1
            else:
                quiet, real, laps = 0.0, 0.0, 0
            seen, last, clock = self.heard_t, now, wall
            if self.hangs:
                self._no_answers()
            if quiet >= (HUNG_S if self.loaded.is_set() else LOAD_HUNG_S) and self.proc is not None \
                    and self.proc.returncode is None:
                print(f"{self.key}: processen har inte hörts på {quiet:.0f} s: den dödas, och havet öppnas ur filen",
                      file=sys.stderr, flush=True)
                self.closing = True
                self.proc.kill()
                if self._slow(real, laps):
                    print(f"{self.key}: datorn var långsam: det räknas inte som ett fel i havet", file=sys.stderr, flush=True)
                else:
                    self._note_hang()
                return

    @staticmethod
    def _slow(real: float, laps: int) -> bool:
        """Var datorn långsam under tystnaden? Då tog också lobbyns egna varv lång tid (eller så vilade datorn)."""
        return real > SLOW_LAP * laps * WATCH_S

    def _note_hang(self) -> None:
        """Processen dödades för att den hängde: minns det som när klockan faller (`Area.fell`), så att ett fel som sitter i filen ger
        en äldre kopia (`Area._go_back`). Innan `done`: ingen ny process har startat än."""
        store = sparande.Store(self.path, self.key)
        try:
            if self.loaded.is_set():
                t, opened = self.sea_t, self.opened_t
            else:
                t, opened = int((store.read_summary() or {}).get("sea_s") or 0), None
            store.write_fall(next_fall(store.read_fall(), t, opened, store.now()))
        except Exception as e:
            print(f"{self.key}: kunde inte minnas att havet hängde: {felplats.tell(e)}", file=sys.stderr, flush=True)

    @staticmethod
    def _quiet(quiet: float, dt: float) -> float:
        """Tystnaden efter ett varv till på `dt` s. Ett långt varv är lobbyns eget (den stod still, eller datorn vilade)."""
        return quiet + min(dt, 2 * WATCH_S)

    def _no_answers(self) -> None:
        for fut in self._asks.values():
            if not fut.done():
                fut.set_result(None)
        self._asks.clear()

    @property
    def old_world(self) -> bool:
        """Spelar kaptenerna klart i en värld som är slut?"""
        return self.world is not None and self.number is not None and self.number < self.world.number

    async def _read(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        try:
            while (f := await read_frame(self.proc.stdout)) is not None:
                c, kind, text = f
                self.heard_t = time.monotonic()
                self.entering.pop(c, None)
                if kind == "a":
                    fut = self._asks.pop(c, None)
                    if fut is not None and not fut.done():
                        fut.set_result(json.loads(text))
                elif kind == "l":
                    self.sea_t = self.opened_t = int(text)
                    self.loaded.set()
                elif kind == "g":
                    self.sea_t = int(text)
                elif kind == "p" and text:
                    self.load = row = json.loads(text)
                    self.staff = int(row.get("medbatar", 0))
                    if self.beat is not None:
                        self.beat(self.key, row)
                elif kind == "v":
                    try:
                        self.number = json.loads(text)["nummer"]
                        if self.heard is not None and (acks := self.heard(self.key, json.loads(text))):
                            self._send({"op": "kvitto_handelser", "handelser": acks})
                    except Exception as e:
                        print(f"{self.key}: världens läge: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind == "h":
                    h = json.loads(text).get("spelare")
                    if self.recalled is not None and isinstance(h, str):
                        try:
                            self.recalled(h)
                        except Exception as e:      # lobbyn går vidare; raden står i områdets logg
                            print(f"{self.key}: hemkallelsen: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind == "n":                   # en båts patrull är slut (SF1)
                    try:
                        if self.finished is not None:
                            self.finished(self.key, json.loads(text))
                    except Exception as e:
                        print(f"{self.key}: slutet: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind == "m":
                    try:
                        h = str(json.loads(text)["spelare"])
                        if self.moved is not None:
                            to, until = self.moved(self.key, h)
                            self._send({"op": "omplacera", "spelare": h, "till": to, "tid": until})
                    except Exception as e:
                        print(f"{self.key}: omplaceringen: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind == "t":
                    try:
                        post = json.loads(text)
                        if self.taken is not None and self.taken(self.key, post):
                            self._send({"op": "kvitto_plats", "id": post["id"]})
                    except Exception as e:
                        print(f"{self.key}: den tagna platsen: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind in ("f", "k"):
                    try:
                        post = json.loads(text)
                        if kind == "k" and self.arrived is not None:
                            self.arrived(str(post["id"]))
                        elif kind == "f" and self.departed is not None and self.departed(c, post):
                            self._send({"op": "kvitto", "id": post["id"]})
                    except Exception as e:
                        print(f"{self.key}: överfarten: {felplats.tell(e)}", file=sys.stderr, flush=True)
                elif kind == "s":                   # en för sen order: kaptenen ska veta det också om han bytt förbindelse
                    await self.deliver(c, kind, text)
                elif c >= 0 and c in self.conns:
                    if kind == "o":
                        self.aboard.add(c)
                    elif kind == "e":
                        self.aboard.discard(c)
                    await self.deliver(c, kind, text)
        except (asyncio.IncompleteReadError, ValueError):
            pass
        finally:
            await self.proc.wait()
            for fut in self._asks.values():
                if not fut.done():
                    fut.set_result(None)
            self._asks.clear()
            for c in list(self.conns):              # processen dog: anslutningarna får veta det
                await self.deliver(c, "e", "området stängdes")
            self.conns.clear()
            self.aboard.clear()
            self.captains.clear()
            self.done.set()
            self.loaded.set()

    def _send(self, msg: dict) -> None:
        if self.proc is None or self.proc.stdin is None or self.proc.stdin.is_closing():
            return
        try:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        except (BrokenPipeError, ConnectionResetError):
            pass

    def enter(self, c: int, player: str | None, addr: str | None = None, chart: str | None = None,
              crossing: dict | None = None, ended: str | None = None, offers: list[str] | None = None,
              tell: bool = True, staff: dict | None = None, acks: bool = False, host: str | None = None) -> None:
        """addr: adressens saltade hash (`Guard.address`), för händelseloggen. chart: klientens fasta kort. crossing: båten
        som kommer från ett annat område (7.7). ended, offers, tell, staff: `Area.enter`. acks: `Area.acks`."""
        self.conns.add(c)
        msg = {"op": "enter", "c": c, "player": player, "addr": addr, "kort": chart, "slut": ended, "erbjud": offers,
               "besked": tell, **({"kvitterar": True} if acks else {})}
        if staff is not None:
            msg["staben"] = staff
        if host is not None:
            msg["vard"] = host                      # kaptenen som bjöd in (BK1)
        if c in self.sprak:                         # kaptenen har valt engelska
            msg["sprak"] = self.sprak[c]
        if valid_key(player):
            me = self.captains[c] = self.entering[c] = owner(player)
            if self.barred is not None and (until := self.barred(me)) is not None:
                msg["omplacerad"] = until
            if self.avoid is not None and (at := self.avoid(me, self.key)) is not None:
                msg["undvik"] = at                  # SF1: där hans förra båt slutade
            same = self.same(me) if self.same is not None else []
            if self.world is not None:
                msg["kapten"] = self.world.captain(me, same)
            elif same:
                msg["samma"] = same
        self.tell()
        if crossing is not None:
            msg["overfart"] = {"id": crossing["id"], "bag": crossing["bag"]}
        self._send(msg)

    async def ask(self, op: str, timeout: float = 10.0, **more):
        """En fråga till områdets process (`k114-admin`, "batar"; lobbyn, "har" och "lamna"); svaret, eller None om
        processen inte svarar (en som hänger: genast). Processen läser i tur och ordning: svaret gäller efter allt som skickats före."""
        if self.done.is_set() or self.proc is None or self.hangs:
            return None
        self._ask_ids += 1
        q = -self._ask_ids
        fut = asyncio.get_running_loop().create_future()
        self._asks[q] = fut
        self._send({"op": op, "q": q, **more})
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            self._asks.pop(q, None)
            return None

    def message(self, c: int, text: str, lop: int | None = None, got: float | None = None) -> None:
        self._send({"op": "msg", "c": c, "text": text, **({"lop": lop} if lop is not None else {}),
                    **({"t": got} if got is not None else {})})

    def touch(self, c: int) -> None:
        """Klientens närvaro (planens A3)."""
        self._send({"op": "touch", "c": c})

    def end_seen(self, c: int) -> None:
        """Kaptenen har läst slutet till sista bladet (SF1)."""
        self._send({"op": "slutsett", "c": c})

    def leave(self, c: int, grace: bool = True, why: str | None = None) -> bool:
        """Anslutningen är borta; True om den var den sista (lobbyn stänger då området). grace, why: `Area.leave`."""
        if c not in self.conns:
            return False
        self.conns.discard(c)
        self.aboard.discard(c)
        self.captains.pop(c, None)
        self._send({"op": "leave", "c": c, "grace": grace, "why": why})
        return not self.conns

    async def wind_down(self) -> bool:
        """Spara och stäng när den siste gått. Sant när processen är borta; falskt om den slutade höras: den kan vara långsam och får
        spara klart, och hänger den dödas den som andra efter `HUNG_S` (`_watch`). Den står då kvar i `Areas.open` som stängande."""
        self._shut_down()
        await self.gone()
        return self.done.is_set()

    async def gone(self) -> None:
        """Vänta tills processen är borta, men bara medan den hörs. En som läser in sitt hav är alltid tyst: `CLOSE_TIMEOUT_S`."""
        end = time.monotonic() + CLOSE_TIMEOUT_S
        while not self.done.is_set() and (self.alive or not self.loaded.is_set() and time.monotonic() < end):
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.done.wait(), WATCH_S)

    async def close(self) -> None:
        """Spara och stäng; vänta tills processen är borta, och döda den om den inte svarar: lobbyn stänger, eller filen ska bytas."""
        self._shut_down()
        try:
            await asyncio.wait_for(self.done.wait(), CLOSE_TIMEOUT_S)
        except asyncio.TimeoutError:
            if self.proc is not None and self.proc.returncode is None:
                self.proc.kill()
            await self.done.wait()

    def _shut_down(self) -> None:
        self.closing = True
        self._send({"op": "close"})
        if self.proc is not None and self.proc.stdin is not None:
            try:
                self.proc.stdin.close()
            except (BrokenPipeError, ConnectionResetError):
                pass


class Areas:
    """Lobbyns områden: högst en process per område, startad när en båt går in och stängd när den sista gått, och
    högst `boats_of` kaptener per område och `MAX_WORLD_BOATS` i alla."""

    def __init__(self, root: Path, deliver: Send, rng: random.Random | None = None,
                 recalled: Callable[[str], None] | None = None,
                 departed: Callable[[int, dict], bool] | None = None, arrived: Callable[[str], None] | None = None,
                 taken: Callable[[str, dict], bool] | None = None,
                 moved: Callable[[str, str], tuple[str, float]] | None = None,
                 barred: Callable[[str], float | None] | None = None,
                 same: Callable[[str], list[str]] | None = None, world=None) -> None:
        """world: den gemensamma världen (`varldslaget.WorldState`, V1); None: haven är för sig (testerna)."""
        self.world = world
        self.root = Path(root)
        self.deliver = deliver
        self.recalled, self.departed, self.arrived, self.taken = recalled, departed, arrived, taken
        self.moved, self.barred, self.same = moved, barred, same
        # en ny båt efter slutet (SF1, `server/nybat.py`): finished(området, {spelare, x, y, bat}) och avoid(ägaren, området)
        self.finished: Callable[[str, dict], None] | None = None
        self.avoid: Callable[[str, str], list[float] | None] | None = None
        self.holds: Callable[[str | None], dict[str, float]] = lambda key: {}      # platserna åt inbjudna (BK1, `Invitations.seats`)
        self.rng = rng or random.Random()
        self.turns = intradet.Turns(self.root)      # havet som står på tur för en ny båt (UT9)
        self.open: dict[str, AreaProcess] = {}
        self.sprak: dict[int, str] = {}             # anslutningens språk när det inte är svenska (lobbyn)
        # ett lås per hav: ett som hänger, startar eller stänger stoppar aldrig dem som vill in i de andra
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._starts = asyncio.Lock()               # ett hav i taget startas (V2)
        self.governor = Governor(from_env())        # lasten (M10.3): taket för medbåtarna i alla hav
        self._loading: AreaProcess | None = None    # processen som startades senast: nästa väntar tills den är laddad (V2)
        limit = memory_limit()
        self.low_memory = limit is not None and limit < WORLD_MEMORY
        if self.low_memory:
            print(f"minnesgränsen är {limit >> 20} MB: högst {LOW_MEMORY_BOATS} kaptener i världen i stället för "
                  f"{MAX_WORLD_BOATS} (kör deploy/installera.sh igen, docs/SERVER.md § 5)", file=sys.stderr, flush=True)

    @property
    def max_boats(self) -> int:
        """Taket för kaptenerna i världen: `MAX_WORLD_BOATS`, eller det förra om tjänsten inte har minnet för det."""
        return min(MAX_WORLD_BOATS, LOW_MEMORY_BOATS) if self.low_memory else MAX_WORLD_BOATS

    def boats(self) -> int:
        """Kaptenerna i alla områdena (anslutningarna, också de som väntar vid kanten), och platserna som hålls åt inbjudna (BK1)."""
        return sum(len(p.conns) for p in self.open.values() if not p.done.is_set()) + len(self._held(None))

    def _held(self, key: str | None) -> set[str]:
        """De inbjudna som en plats hålls åt (i havet, eller i alla) och som inte redan räknas som anslutna."""
        if not (held := set(self.holds(key))):
            return held
        return held - {h for p in self.open.values() if not p.done.is_set() for h in p.captains.values()}

    def full(self, key: str, h: str | None) -> str | None:
        """`AREA_FULL` eller `WORLD_FULL` om en ny båt åt `h` inte får plats, med platserna som hålls."""
        return self._full(key, h)

    def aboard(self, h: str) -> str | None:
        """Havet där spelaren är inne med sin båt nu."""
        return next((k for k, p in self.open.items() if not p.done.is_set() and any(p.captains.get(c) == h for c in p.aboard)), None)

    async def company(self, key: str, h: str, guest: str | None = None) -> dict:
        """`Area.company`; ett stängt hav öppnas inte för det: där är ingen inne, och läget bredvid filen säger om det finns plats."""
        if not self._is_open(key):
            return {"par": None, "plats": self.place_free(key, guest)}
        got = await self._ask(key, "sallskap", h, gast=guest)
        if not isinstance(got, dict):
            raise NoAnswer
        return got

    async def hold(self, key: str, h: str, seconds: float) -> bool:
        """Håll en plats åt en inbjuden (`Area.hold`). Ett stängt hav får veta det när det öppnas (`_opened`)."""
        if self._full(key, h) is not None:
            return False
        if not self._is_open(key):
            return self.place_free(key, h)
        got = await self._ask(key, "hall", h, s=seconds)
        if not isinstance(got, dict):
            raise NoAnswer
        return got["ok"]

    def release(self, key: str, h: str) -> None:
        """Släpp platsen (`Area.release`). Ett stängt hav vet inget om den."""
        if self._is_open(key):
            self.open[key]._send({"op": "slapp", "spelare": h})

    def _free_from(self, key: str, s: dict, h: str | None = None) -> float | None:
        """När en ny kapten (`h`) tidigast får en plats enligt läget bredvid filen (`plats_fran`), när platserna som hålls åt andra (BK1) är borträknade."""
        at, held = s.get("plats_fran"), len(self._held(key) - {h})
        if not held or not isinstance(at, (int, float)) or s.get("over") or not isinstance(owners := s.get("owners"), dict):
            return at
        now, seen = time.time(), s.get("sedda") or {}
        times = sorted([0.0] * (BOATS - len(owners)) + [(seen.get(o) or now) + ABANDONED_S for o in owners])
        return max(at, times[held] if held < len(times) else now + ABANDONED_S)

    def _full(self, key: str, h: str | None) -> str | None:
        """Varför spelaren `h` inte får plats, eller None. Den som tappat nätet räknas inte mot sig själv: hans förra anslutning står
        kvar tills servern märker att den är död, och området säger då att båten har en kapten (klienten försöker igen)."""
        p, held = self.open.get(key), len(self._held(key) - {h})
        if p is not None and not p.closing and not p.done.is_set() and len(p.aboard) + held >= boats_of(key) and \
                not any(p.captains.get(c) == h for c in p.aboard):
            return AREA_FULL
        mine = sum(p.captains.get(c) == h for p in self.open.values() if not p.done.is_set() for c in p.conns) + (h in self._held(None))
        return WORLD_FULL if self.boats() - mine >= self.max_boats else None

    async def enter(self, key: str, c: int, player: str | None, addr: str | None = None,
                    chart: str | None = None, crossing: dict | None = None, ended: str | None = None,
                    offers: list[str] | None = None, tell: bool = True,
                    check: Callable[[], None] | None = None,
                    staff: dict | None = None, acks: bool = False, host: str | None = None) -> AreaProcess:
        """AreaFull: området har `BOATS` kaptener ombord, eller världen `max_boats` anslutna. De som väntar vid områdets kant
        efter en överfart har ingen båt där och räknas inte mot områdets: annars stängde de ute en ägare från hans egen båt.
        Resten avgör området (`Area.enter`: egna båtar, lediga och övergivna). tell: `Area.enter`. check: anropas när
        processen går, precis före ordern till den, och får säga nej (ett undantag). SeaHangs: havet hörs inte, och han är
        inte insläppt."""
        if key not in all_areas():
            raise KeyError(key)
        h = owner(player) if valid_key(player) else None
        async with self._locks[key]:
            if (why := self._full(key, h)) is not None:
                raise AreaFull(why)
            p = await self._opened(key)
            if p.hangs:
                raise SeaHangs
            try:
                if (why := self._full(key, h)) is not None:     # världen kan ha blivit full medan havet startade
                    raise AreaFull(why)
                if check is not None:
                    check()
            except BaseException:
                await self._idle_closed(key, p)
                raise
            p.enter(c, player, addr, chart, crossing, ended, offers, tell, staff, acks, host)
            return p

    async def _opened(self, key: str) -> AreaProcess:
        """Områdets process, startad om den inte går (havets lås hålls). SeaHangs: den förra stänger men hörs inte, och två får
        aldrig ha samma fil."""
        p = self.open.get(key)
        if p is not None and (p.closing or p.done.is_set()):
            if not await p.wind_down():             # ett område som håller på att stänga sparas färdigt först
                raise SeaHangs
            p = None
        if p is None:
            world = self._shared(key)
            if world is not None:                   # det stängda havet kan ha hunnit längst: först dess tid, sedan ordern
                rev = world.rev
                world.read_sea(key, sparande.Store(area_path(self.root, key), key).read_summary())
                if world.rev != rev:
                    self.tell_world()
                world.note_gap("oppnas", key)
            async with self._starts:
                if self._loading is not None:       # ett hav i taget läses in: minnet är som störst då
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(self._loading.loaded.wait(), START_TIMEOUT_S)
                p = AreaProcess(key, area_path(self.root, key), self.rng.randrange(1_000_000), self.deliver,
                                self.recalled, self.departed, self.arrived, self.taken, self.moved, self.barred, self.same,
                                world, self._heard)
                p.finished, p.avoid = self.finished, self.avoid
                p.beat = self._beat
                p.sprak = self.sprak
                await p.start()
                if self.governor.cap is not None:
                    p.tell_staff(self.governor.cap)
                self._loading = p
                self.open[key] = p
                for h, left in self.holds(key).items():     # platserna åt inbjudna, före den första som går in
                    p._send({"op": "hall", "spelare": h, "s": left})
            p.tell_pace()
        return p

    # ------------------------------------------------------------------ den gemensamma världen (V1)
    def _shared(self, key: str):
        """Världen, om området är ett av dess hav."""
        return self.world if self.world is not None and key in self.world.areas else None

    def _beat(self, key: str, row: dict) -> None:
        """Ett havs puls (M10.3): lasten, och ett nytt tak för medbåtarna till alla när det ändras. Och till det havet om världen är
        full av kaptener (UT2)."""
        if (p := self.open.get(key)) is not None and not p.done.is_set():
            p.tell_full(self.boats() >= self.max_boats)
        for k in [k for k in self.governor.load if not self._is_open(k)]:
            self.governor.closed(k)
        self.governor.heard(key, row)
        if self.governor.step():
            for p in self.open.values():
                if not p.done.is_set():
                    p.tell_staff(self.governor.cap)

    def load(self) -> dict[str, dict | None]:
        """De öppna havens senaste puls (ST5); None: ingen än."""
        return {k: p.load for k, p in self.open.items() if not p.done.is_set()}

    def staff(self) -> int:
        """Medbåtarna i alla öppna hav."""
        return sum(p.staff for p in self.open.values() if not p.done.is_set())

    def plays(self, key: str) -> bool:
        """Går passet att spela på den här servern (V4)? Inte om tjänsten har för lite minne: då räknas det ut."""
        return key not in PASS_AREAS or not self.low_memory

    def _heard(self, key: str, msg: dict) -> list:
        """Ett öppet hav har sagt sin tid och sina händelser: kvittenserna, och ett nytt läge till alla om det ändrats."""
        acks, changed = self.world.heard(key, msg)
        if changed:
            self.tell_world()
        for p in self.open.values():
            if not p.done.is_set():
                p.tell_pace()
                if p.old_world and not changed:     # det byggs om på världens dag när kaptenerna spelat klart: dagen nu
                    p.tell()
        return acks

    def tell_world(self) -> None:
        for p in self.open.values():
            if not p.done.is_set():
                p.tell()

    def alive(self, key: str) -> bool:
        """Går havet? Livstecknet till klienterna (`forbindelse.Link.alive`)."""
        p = self.open.get(key)
        return p is not None and p.alive

    def _is_open(self, key: str) -> bool:
        p = self.open.get(key)
        return p is not None and not p.done.is_set()

    def in_old_world(self, key: str) -> bool:
        """Spelar kaptenerna i det öppna havet klart i en värld som är slut (`Area._ending`)?"""
        return self._shared(key) is not None and self._is_open(key) and self.open[key].old_world

    def _summary(self, key: str) -> dict | None:
        """Läget bredvid områdets fil; None också när området är stängt och hör till en värld som är slut (`_old`)."""
        s = sparande.Store(area_path(self.root, key), key).read_summary()
        return None if s is not None and self._old(key, s) else s

    def _old(self, key: str, s: dict | None, closed: bool = False) -> bool:
        """Hör det stängda havet till en värld som är slut? Då finns inga båtar där, och det börjar om när det öppnas.
        closed: läget är från innan havet öppnades (det läses in nu)."""
        world = self._shared(key)
        return world is not None and (closed or not self._is_open(key)) and s is not None and \
            not (isinstance(s.get("epoch"), int) and s["epoch"] >= world.number)

    async def _idle_closed(self, key: str, p: AreaProcess) -> None:
        """Stäng området igen om ingen är inne och ingen fråga väntar (havets lås hålls)."""
        if not p.conns and not p.asking and await p.wind_down() and self.open.get(key) is p:
            del self.open[key]

    async def _ask(self, key: str, op: str, h: str, **more):
        """Fråga området om spelaren `h`, också ett stängt: processen startas, svarar, sparar och stänger. None: inget svar."""
        async with self._locks[key]:
            try:
                p = await self._opened(key)
            except SeaHangs:                        # den stänger men hörs inte: inget svar, som från en som hänger
                return None
            p.asking += 1                           # svaret väntas in utan låset: området stängs inte under tiden
        try:
            return await p.ask(op, ASK_TIMEOUT_S, spelare=h, **more)
        finally:
            p.asking -= 1
            async with self._locks[key]:
                await self._idle_closed(key, p)

    async def boat_of(self, key: str, h: str, known: Container[str] = ()) -> str | None:
        """Namnet på båten som spelaren `h` (nyckelns SHA-256) har i området, eller None (H2). Ett stängt område svarar med
        läget bredvid sparfilen (`Area.summary`), eller öppnas en gång om läget är från före H2 (eller borta); ett öppet vars process
        inte hörs svarar också med läget (`_silent`), och ett som läses in säger så genast vem som ingen båt har. NoAnswer: det går inte att veta. known: numren på
        överfarterna som lobbyn redan har. Dog processen före kvittensen står båten kvar i lägets `pa_vag`, och då är den inte där."""
        p = self.open.get(key)
        if p is not None and not p.loaded.is_set() and (s := self._silent(p, h)) is not None and self._known(s, h, known) is None:
            return None                             # den kan hänga: han väntar bara om han har en båt där
        if p is not None and p.closing:             # ett område som stänger skriver sitt läge först, om det inte hänger då
            await p.gone()
        if (p := self.open.get(key)) is None or p.done.is_set():
            store = sparande.Store(area_path(self.root, key), key)
            s = store.read_summary()
            if self._old(key, s):
                return None
            if s is not None and isinstance(s.get("owners"), dict):
                return self._known(s, h, known)
            if not store.candidates():
                return None
        elif not p.alive and (s := self._silent(p, h)) is not None:
            return self._known(s, h, known)
        got = await self._ask(key, "har", h)
        if not isinstance(got, dict):
            p = self.open.get(key)
            if p is not None and not p.done.is_set() and not p.alive and (s := self._silent(p, h)) is not None:
                return self._known(s, h, known)     # den slutade höras medan vi frågade
            raise NoAnswer                          # hellre ett nej än två båtar åt samma spelare
        return got.get("bat")

    @staticmethod
    def _known(s: dict, h: str, known: Container[str]) -> str | None:
        """Spelarens båt enligt havets läge, utom en som gått vidare med en överfart som lobbyn redan har."""
        name = s["owners"].get(h)
        sailed = any(p.get("owner") == h and p.get("id") in known and (p.get("bag") or {}).get("name") == name
                     for p in s.get("pa_vag") or ())
        return None if sailed else name

    def _silent(self, p: AreaProcess, h: str) -> dict | None:
        """Läget bredvid filen för ett hav vars process inte hörs, eller None om det inte säger om spelaren har en båt där: varje ny
        ägare står i läget innan han får sin hälsning (`Area.enter`), så bara den som processen inte svarat ännu kan saknas. Han kan
        få en båt när den kommer tillbaka, och får därför ingen i ett annat hav förrän den svarat eller är borta."""
        if h in p.entering.values():
            return None
        store = sparande.Store(area_path(self.root, p.key), p.key)
        s = store.read_summary()
        if s is None and not store.candidates() and h not in p.captains.values():
            return {"owners": {}}                   # havet har aldrig sparats: där finns bara de som gått in nu
        if s is None or not isinstance(s.get("owners"), dict):
            return None
        return s | {"owners": {}} if not p.loaded.is_set() and self._old(p.key, s, closed=True) else s

    def unheard(self, key: str) -> bool:
        """Är havet öppet men hörs inte, också medan det läses in (`AreaProcess.hangs` säger då inget)? Ingen kan lämna en båt där
        nu; ett hav som bara är långsamt att läsa in svarar nästa gång klienten försöker."""
        p = self.open.get(key)
        return p is not None and not p.done.is_set() and not p.alive

    async def unread(self, h: str) -> bool:
        """Slutade spelarens båt i ett hav som sedan stängdes utan att han läst slutet (processen dog, datorn startade om)? Havet
        öppnas en gång och lämnar beskedet till lobbyn, innan han får en ny båt i ett annat hav. Likadant om världen slutade medan han
        hade sin båt där och han inte fått veta det (VS1, `Area._world_ends`). Sant om något hav hade ett."""
        found = False
        for key in all_areas():
            p = self.open.get(key)
            if p is not None and not p.closing and not p.done.is_set():
                continue                            # det har redan lämnat beskedet (`Area.unread`)
            s = sparande.Store(area_path(self.root, key), key).read_summary()
            if s is None:
                continue
            unread = isinstance(s.get("slut_olast"), list) and h in s["slut_olast"]
            if unread or self._old(key, s) and h in owners_of(s) and self.world.why(h) is not None:
                await self._ask(key, "har", h)      # beskedet kommer före svaret
                found = True
        return found

    def place_free(self, key: str, h: str | None = None) -> bool:
        """Finns det en plats i området åt en båt som väntar vid kanten (`Area.place_from`, ur läget bredvid filen), eller åt en ny kapten (`h`)?"""
        p = self.open.get(key)
        if p is not None and not p.done.is_set() and len(p.aboard) >= boats_of(key):
            return False
        s = sparande.Store(area_path(self.root, key), key).read_summary()
        if self._old(key, s):
            return True
        at = self._free_from(key, s, h) if s is not None else None
        return isinstance(at, (int, float)) and time.time() >= at

    def has_room(self, key: str) -> bool:
        """Kan en omplacerad båt gå in i området nu (A4)? Ett område som ingen öppnat än har plats."""
        store = sparande.Store(area_path(self.root, key), key)
        return self.place_free(key) or key not in self.open and store.read_summary() is None and not store.candidates()

    async def give_up(self, key: str, h: str) -> None:
        """Spelaren `h` lämnar sin båt i området (`Area.give_up`)."""
        if await self._ask(key, "lamna", h) is None:
            raise NoAnswer

    async def leave(self, p: AreaProcess, c: int, grace: bool = True, why: str | None = None) -> None:
        if p.leave(c, grace, why):
            async with self._locks[p.key]:
                if not p.closing:
                    await self._idle_closed(p.key, p)

    async def restart(self, key: str, copy: str | None = None) -> dict[str, Any]:
        """Starta om området från en säkerhetskopia (`k114-admin starta-om`, planens A2): kaptenerna inne får
        `RESTARTING` (klienten går in igen av sig själv), området sparas och stängs, huvudfilen läggs i arkivet
        (`ersatt`) och kopian (`copy`: namnet i `omraden/kopior/` eller `omraden/fel/`; None: den nyaste kopian som inte är samma som
        huvudfilen efter stängningen, `Store.older_backup`: sparandet tar ofta en kopia, och den vore samma hav) blir
        huvudfil. Nästa båt som går in öppnar den (`Area._open`). ValueError: inget sådant område eller ingen sådan kopia."""
        if key not in all_areas():
            raise ValueError("det finns inget sådant område")
        store = sparande.Store(area_path(self.root, key), key)
        async with self._locks[key]:
            p = self.open.get(key)
            kicked = 0
            if p is not None:
                for c in list(p.conns):
                    kicked += 1
                    await self.deliver(c, "e", RESTARTING)
                await p.close()
                if self.open.get(key) is p:
                    del self.open[key]
            copies = store.backups() + store.marked()
            if copy is None:
                src = store.older_backup()
                if src is None:
                    raise ValueError("området har ingen säkerhetskopia som är äldre än huvudfilen")
            else:
                src = next((c for c in copies if c.name == copy), None)
                if src is None:
                    raise ValueError(f"ingen kopia {copy!r} (k114-admin kopior {key})")
            aside = [str(store.set_aside(f, "ersatt").name) for f in store.files()]
            tmp = store.path.with_name(store.path.name + ".tmp")
            shutil.copy2(src, tmp)
            os.replace(tmp, store.path)
            if (world := self._shared(key)) is not None:
                world.forget(key)                          # kopian är äldre: havet ligger inte främst längre
            store.write_fall(None)                         # … och fallen i klockan hör till den gamla filen
            store.summary_path.unlink(missing_ok=True)     # läget hör till den gamla filen: menyn ser det när någon gått in
        return {"omrade": key, "kopia": src.name, "arkiverad": aside, "kaptener": kicked}

    async def close_all(self) -> None:
        for p in list(self.open.values()):
            await p.close()
        self.open.clear()

    def status(self) -> dict[str, Any]:
        """Områdena som menyn visar dem innan man går in (planens 5.6, `/k114/omraden`): per område epoken, om världen
        börjar om (`"havet"`, `"driftsattning"`), havets tid, dygn (`dygn`, `dygn_av`, räknade som datumet) och datum,
        och kaptenerna ombord nu; och kaptenerna i alla områdena mot taket. Ett hav som är slut med kaptener inne börjar
        om när den siste gått, senast `RESTART_AFTER_S` efter slutet: den som har en båt i det ser slutet. `ledig`: en båt som ingen har, så att den som går in inte tar en frånvarande kaptens plats (7.10); provet efter
        utläggningen (U2) läser den, menyn inte. Saknas i ett läge från före 7.10. `vilar`: området är stängt och
        ingen kaptens båt ligger kvar i havet, så att den som går in inte sätter en frånvarandes båt i rörelse; också bara för provet. Säger läget det
        inte (från före fältet) är svaret ja bara när ingen har en båt där. `plats_kl` (SP3): alla platser är tagna fast alla kaptener
        inte är inne, och unix-tiden då den som varit borta längst tidigast mister sin (`Area.place_from`); aldrig vem.
        `lage` (7.8): fred, kris eller krig; `forra`: hur den förra epoken slutade ({epok, skal, datum}); `borjar_om_kl`: när
        ett slutat hav med kaptener kvar senast börjar om; `nasta`: hur en ny värld börjar ({datum, lage}). Ur läget bredvid sparfilen (`Area.summary`), utan att öppna området. Inga spelare och inga nycklar.
        `varlden` (V1, `WorldState.status`): den gemensamma världens nummer, datum och läge, om den snart är slut och hur den
        förra slutade. `gammal_varld`: kaptenerna i havet spelar klart den förra världen, och ingen annan släpps in.
        Ett stängt hav har världens läge; hör det till en värld som är slut är det tomt (`ny`).
        `staben` (IN1, `intradet.offer`): haven i den ordning staben helst skickar en ny båt dit, med skälet.
        `batar`, `pa_vag` och `i_pass` (V3, V4, `WorldState.map_boats`): båtarnas namn per hav, på väg och i passen, till menyns
        världskarta."""
        from sim.epok import EPOCH_AREAS, next_start
        out = []
        for key in world_areas():
            store = sparande.Store(area_path(self.root, key), key)
            p = self.open.get(key)
            inne = len(p.aboard) if p is not None and not p.done.is_set() else 0
            row: dict[str, Any] = {"nyckel": key, "kaptener": inne, "platser": BOATS}
            if p is not None and not p.done.is_set() and p.staff:     # datorstyrda (M10.2): aldrig bland kaptenerna
                row["medbatar"] = p.staff
            if (k := area_def_key(key)) in EPOCH_AREAS:
                row["nasta"] = dict(zip(("datum", "lage"), next_start()))
            if self.in_old_world(key):              # de som är inne spelar klart den förra världen: ingen annan får en båt
                row["gammal_varld"] = True
            s, world = self._summary(key), self._shared(key)
            if s is not None and "plats_fran" in s:
                at = self._free_from(key, s)        # med platserna som hålls åt inbjudna (BK1): aldrig hur länge de hålls
                row["ledig"] = inne < BOATS and at == 0 and not self.in_old_world(key)
                closed = p is None or p.done.is_set()       # är området öppet är läget i filen äldre än havet
                row["vilar"] = closed and s.get("vilar", not s.get("owners")) is True
                if inne < BOATS and at > time.time() and not (s.get("over") or self.in_old_world(key)):
                    row["plats_kl"] = at       # platserna hör till kaptener som är borta (SP3)
            if s is not None and isinstance(s.get("epoch"), int):
                restart = ("driftsattning" if not isinstance(s.get("code_epoch"), int) or s["code_epoch"] < EPOCH
                           else "havet" if s.get("over") else None)
                began = s["start"] if isinstance(s.get("start"), str) else area_date(key)       # före 7.8
                c0 = _began_clock(key, s)
                sea_s = s.get("sea_s") if isinstance(s.get("sea_s"), int) else 0
                end = s.get("sea_end_s") if isinstance(s.get("sea_end_s"), int) else None
                row |= {"epok": s["epoch"], "borjar_om": restart, "havet_s": sea_s, "havet_slut_s": end,
                        "datum": sea_date(key, sea_s, began, c0), "dygn": sea_day(key, sea_s, c0),
                        "dygn_av": sea_day(key, end - 1, c0) if end else None, "lage": s.get("lage"),
                        "forra": s.get("forra")}
                if world is not None and not self._is_open(key):
                    row["lage"] = world.phase
                    for k in ("datum", "dygn", "dygn_av"):      # havet flyttas till världens dag: dess gamla säger inget (V2)
                        del row[k]
                if restart == "havet" and inne and isinstance(s.get("omstart_t"), (int, float)):
                    row["borjar_om_kl"] = int(s["omstart_t"])       # unix-tid: klienten visar klockslaget (7.8)
            elif store.candidates() and not self._old(key, store.read_summary()):                # en fil från före 5.6, utan läge: epoken syns när någon gått in
                row |= {"epok": None, "borjar_om": None}
            else:                                   # ingen har varit här (eller filen är borta): en ny värld
                row |= {"epok": world.number if world is not None else max(store.epochs(), default=0) + 1, "borjar_om": None, "ny": True, "ledig": True,
                        "vilar": True}
                if world is None:
                    row["datum"] = sea_date(key, 0)
            out.append(row)
        if self.world is None:
            return self._with_staff({"omraden": out, "kaptener": self.boats(), "max": self.max_boats})
        seas, sailing = self.world.map_boats()          # världskartan (V3): ur det lobbyn redan vet, inget hav öppnas
        for row in out:
            if row["nyckel"] in seas:
                row["batar"] = seas[row["nyckel"]]
        passes = [{"nyckel": k, "batar": seas[k]} for k in PASS_AREAS if seas.get(k)]       # de är inga hav att välja (V4)
        return self._with_staff({"omraden": out, "kaptener": self.boats(), "max": self.max_boats, "varlden": self.world.status(),
                                 "pa_vag": sailing, **({"i_pass": passes} if passes else {})})

    def _with_staff(self, status: dict[str, Any]) -> dict[str, Any]:
        return status | {"staben": intradet.offer(status, self.turns)}

    def health(self) -> dict[str, Any]:
        live = [p for p in self.open.values() if not p.done.is_set()]
        return {"omraden": len(live), "i_omraden": sum(len(p.conns) for p in live), "medbatar": self.staff()}


if __name__ == "__main__":
    main()
