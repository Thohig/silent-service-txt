"""Kriget som ingen spelare styr (UT7, sanning): när och varför det bryter ut, och varningarna före.

Under krisen kan kriget komma av sig själv: en händelse vid karantänlinjen, på Atlanten eller i luften över Kuba. Händelserna är
spelets påhitt (i verkligheten löstes krisen den 28 oktober); de nämner ingen verklig person och aldrig någon spelares båt.

**Lotten** (`plan`) dras ur världens nummer och på servern ett hemligt tal (`WorldState.secret`: numret syns i menyn och koden är
offentlig, så utan talet gick ödet att räkna ut) med en egen ström: utfallet är bestämt när världen börjar, och samma efter en omstart,
en backning och en inläsning. Den rörs aldrig av vad spelare och medbåtar gör. Lobbyn läser den för alla hav på en gång
(`server/varldslaget.py`), ett hav utan lobby själv (`epok.Epoch.number`). `WAR_ODDS` är hur ofta, per dag.

**Varningen** kommer `WARNED_S` före utbrottet, ur staben och Radio Moskva. Den kommer lika ofta de dagar kriget inte kommer
(`FALSE_WARNINGS`), på samma klockslag, så att en varning aldrig säger mer än att det kan gå hur som helst.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

from .broadcasts import Broadcast

WORLD_DAY = 21                      # världens start: den 21 oktober klockan 19.00 UTC (`epok.py`)
WORLD_UTC_S = 19 * 3600


def utc(day: int, hour: int, minute: int = 0) -> int:
    """Världstiden W för ett klockslag i UTC den dagen i oktober."""
    return (day - WORLD_DAY) * 86400 + hour * 3600 + minute * 60 - WORLD_UTC_S


# hur stor del av alla världar som går till krig den dagen, om spelarna inte tippat det dessförinnan. Resten löses den 28
WAR_ODDS = {24: 0.15, 25: 0.10, 26: 0.10, 27: 0.25}
HOURS = {24: (16, 22), 25: (12, 20), 26: (10, 20), 27: (17, 22)}        # mellan de klockslagen (UTC)
WARNED_S = (2 * 3600, 5 * 3600)     # så långt före utbrottet låter staben och Moskva läget hårdna
FALSE_WARNINGS = 1.0                # så många varningar utan krig per varning med: 1,0 ⇒ hälften av dem stämmer, varje dag
SILENT_S = 3600                     # så länge tiger Moskva efter utbrottet …
WARNING = "varning"                 # varningens slag i telegramkön (`campaign.CrisisNews`): dagens telegram tar inte bort den
CAUSE_S = 12 * 3600                 # … och så länge (minst dygnet ut) säger Moskva varför


@dataclass(frozen=True)
class Cause:
    """En händelse som utlöser kriget: stabens mening, Moskvas sändning och orden i slutrapporten."""
    key: str
    day: int
    staff: str
    moscow: Broadcast
    report: str


@dataclass(frozen=True)
class Warned:
    """En dag då läget hårdnar: stabens telegram och Moskvas sändning."""
    staff: str
    moscow: Broadcast


CAUSES = {c.key: c for c in (
    Cause("linjen", 24, "ETT SOVJETISKT LASTFARTYG HAR SÄNKTS VID KARANTÄNLINJEN.",
          Broadcast(24, "Говорит Москва. Советское грузовое судно потоплено в районе блокады.",
                    "Här är Moskva. Ett sovjetiskt lastfartyg har sänkts i blockadområdet."),
          "ett sovjetiskt lastfartyg sänktes vid karantänlinjen"),
    Cause("tankfartyget", 25, "AMERIKANSKA ÖRLOGSFARTYG HAR ÖPPNAT ELD MOT ETT SOVJETISKT TANKFARTYG PÅ VÄG TILL KUBA.",
          Broadcast(25, "Говорит Москва. Американские корабли открыли огонь по советскому танкеру.",
                    "Här är Moskva. Amerikanska örlogsfartyg har öppnat eld mot ett sovjetiskt tankfartyg."),
          "amerikanska örlogsfartyg öppnade eld mot ett sovjetiskt tankfartyg på väg till Kuba"),
    Cause("atlanten", 26, "SOVJETISKA OCH AMERIKANSKA ÖRLOGSFARTYG HAR BESKJUTIT VARANDRA PÅ ATLANTEN.",
          Broadcast(26, "Говорит Москва. В Атлантике идёт бой между советскими и американскими кораблями.",
                    "Här är Moskva. Strid pågår mellan sovjetiska och amerikanska örlogsfartyg på Atlanten."),
          "sovjetiska och amerikanska örlogsfartyg besköt varandra på Atlanten"),
    Cause("luftvarnet", 27, "AMERIKANSKT FLYG HAR ANFALLIT LUFTVÄRNET PÅ KUBA.",
          Broadcast(27, "Говорит Москва. Американская авиация нанесла удар по Кубе.",
                    "Här är Moskva. Amerikanskt flyg har anfallit Kuba."),
          "amerikanskt flyg anföll luftvärnet på Kuba"),
    Cause("luftstriden", 27, "SOVJETISKT OCH AMERIKANSKT FLYG HAR DRABBAT SAMMAN ÖVER KUBA.",
          Broadcast(27, "Говорит Москва. Над Кубой идёт воздушный бой.",
                    "Här är Moskva. En luftstrid pågår över Kuba."),
          "sovjetiskt och amerikanskt flyg drabbade samman över Kuba"),
)}
BLAME = Broadcast(24, "Говорит Москва. Советское правительство заявляет: ответственность за войну несут Соединённые Штаты.",
                  "Här är Moskva. Sovjetregeringen förklarar: ansvaret för kriget bär USA.")
_READY = "LÄGET KAN ÄNDRAS PÅ NÅGRA TIMMAR. MISSA INGET SAMBANDSTILLFÄLLE. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR."
WARNINGS = {
    24: Warned(f"FRÅN HUVUDSTABEN. SPÄNNINGEN VID KARANTÄNLINJEN ÖKAR. {_READY}",
               Broadcast(24, "Говорит Москва. Американские корабли угрожают советским судам в Атлантике.",
                         "Här är Moskva. Amerikanska örlogsfartyg hotar sovjetiska fartyg på Atlanten.")),
    25: Warned(f"FRÅN HUVUDSTABEN. AMERIKANSKA ÖRLOGSFARTYG FÖLJER VÅRA HANDELSFARTYG TÄTT. {_READY}",
               Broadcast(25, "Говорит Москва. Советское правительство предупреждает: нападение на советские суда означает войну.",
                         "Här är Moskva. Sovjetregeringen varnar: ett angrepp på sovjetiska fartyg betyder krig.")),
    26: Warned(f"FRÅN HUVUDSTABEN. FÖRHANDLINGARNA GÅR TRÖGT. FLOTTORNA LIGGER NÄRA VARANDRA PÅ ATLANTEN. {_READY}",
               Broadcast(26, "Говорит Москва. Вооружённые Силы Советского Союза приведены в полную готовность.",
                         "Här är Moskva. Sovjetunionens väpnade styrkor är i högsta beredskap.")),
    27: Warned(f"FRÅN HUVUDSTABEN. USA SAMLAR FLYG OCH TRUPPER MOT KUBA. {_READY}",
               Broadcast(27, "Говорит Москва. Кубинский народ готов отразить вторжение.",
                         "Här är Moskva. Kubas folk är berett att slå tillbaka en invasion.")),
}
# det som ännu inte är inspelat (`web/spela_in_radio.py` på Macen): bara text tills dess
BROADCASTS = (*(c.moscow for c in CAUSES.values()), BLAME, *(w.moscow for w in WARNINGS.values()))


@dataclass(frozen=True)
class Plan:
    """En världs öde, om spelarna inte tippar kriget före: utbrottet (världstid, händelsen) och varningarna (dag, världstid)."""
    war_w: int | None
    cause: str | None
    warnings: tuple[tuple[int, int], ...]


@lru_cache(maxsize=64)
def plan(number: int, secret: str = "") -> Plan:
    """Ödet för världen med numret, och på servern dess hemliga tal. Lika många dragningar per dag vad de än blir: en ändrad dag flyttar inte de andra."""
    rng = random.Random(f"kriget utan spelarna {number}" + (f" {secret}" if secret else ""))
    fate, before, warnings = rng.random(), 0.0, []
    for day, odds in WAR_ODDS.items():
        a, b = HOURS[day]
        at = utc(day, a) + rng.randrange((b - a) * 60 + 1) * 60
        warned = at - rng.randrange(WARNED_S[0] // 60, WARNED_S[1] // 60 + 1) * 60
        cause = rng.choice([c.key for c in CAUSES.values() if c.day == day])
        false = rng.random()
        if before <= fate < before + odds:
            return Plan(at, cause, (*warnings, (day, warned)))
        before += odds
        if false < odds * FALSE_WARNINGS / (1.0 - before):      # av världarna där krisen fortsätter
            warnings.append((day, warned))
    return Plan(None, None, tuple(warnings))


def why_text(key: str) -> str:
    """Slutrapportens ord om händelsen, eller en från en senare version som den heter."""
    return CAUSES[key].report if key in CAUSES else key
