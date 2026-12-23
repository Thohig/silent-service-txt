"""Radio Moskva ombord: vad radiomannen hör på kortvåg, efter datumet i ordern.

Bara stämning, aldrig information om läget: sändningarna följer kalendern i oktober 1962.
Den 28 oktober följer spelets historia (kriget har börjat) och Moskva sänder inget; från den 29 sänder Moskva igen
(världspatrullen går över midnatt, och radiomannen hör dagens sändningar, `broadcasts_for` med dagen nu).
Ryskan är det rösten läser; svenskan står i loggen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Broadcast:
    from_day: int           # gäller från denna dag i oktober (till nästa)
    ru: str                 # tom: bara bärvåg, ingen sändning
    sv: str


BROADCASTS = [
    Broadcast(1, "Говорит Москва. Труженики села завершают уборку урожая.",
              "Här är Moskva. Lantbrukarna avslutar skörden."),
    Broadcast(1, "Говорит Москва. Передаём концерт по заявкам моряков Северного флота.",
              "Här är Moskva. Önskekonsert för sjömännen i Norra flottan."),
    Broadcast(22, "Говорит Москва. Правительство Соединённых Штатов объявило морскую блокаду Кубы.",
              "Här är Moskva. USA:s regering har utlyst sjöblockad mot Kuba."),
    Broadcast(22, "Говорит Москва. Заявление ТАСС: блокада — это акт пиратства.",
              "Här är Moskva. TASS förklarar: blockaden är sjöröveri."),
    Broadcast(24, "Говорит Москва. Американские корабли останавливают суда в открытом море.",
              "Här är Moskva. Amerikanska örlogsfartyg stoppar fartyg på öppet hav."),
    Broadcast(24, "Говорит Москва. Советский народ требует: руки прочь от Кубы!",
              "Här är Moskva. Sovjetfolket kräver: händerna bort från Kuba!"),
    Broadcast(27, "Говорит Москва. Над Кубой сбит американский самолёт-разведчик.",
              "Här är Moskva. Ett amerikanskt spaningsplan har skjutits ned över Kuba."),
    Broadcast(27, "Внимание. Говорит Москва. Слушайте важное правительственное сообщение.",
              "Uppmärksamhet. Här är Moskva. Lyssna på ett viktigt meddelande från regeringen …"),
    Broadcast(28, "", "Bara bärvåg. Moskva sänder ingenting."),
    Broadcast(29, "Говорит Москва. Заявление Советского правительства: агрессия против Кубы встретит решительный отпор.",
              "Här är Moskva. Sovjetregeringen förklarar: angreppet på Kuba ska mötas med beslutsamt motstånd."),
    Broadcast(29, "Говорит Москва. Советские суда возвращаются в родные порты.",
              "Här är Moskva. De sovjetiska fartygen återvänder till sina hemmahamnar."),
    Broadcast(30, "Говорит Москва. Трудящиеся всего мира протестуют против войны в Карибском море.",
              "Här är Moskva. Arbetare i hela världen protesterar mot kriget i Karibiska havet."),
    Broadcast(30, "Говорит Москва. Передаём музыку.",
              "Här är Moskva. Vi sänder musik."),
]


def order_day(order: str) -> int | None:
    """Dagen räknad från oktober ur orderns DATUM-rad ("DATUM: 24 OKTOBER 1962" ⇒ 24, "2 NOVEMBER 1962" ⇒ 33)."""
    m = re.search(r"DATUM:\s*(\d+)\s+(OKTOBER|NOVEMBER)", order.upper())
    return int(m.group(1)) + (31 if m.group(2) == "NOVEMBER" else 0) if m else None


def day_words(day: int) -> str:
    """Dagen räknad från oktober som den skrivs: "27 oktober", "2 november" för 33."""
    return f"{day} oktober" if day <= 31 else f"{day - 31} november"


def first_day(scenario) -> int | None:
    """Dagen i oktober när havet började (simtid 0): orderns, utom för en båt som gick in senare i världens epok (7.8),
    vars order har dagens datum (`Scenario.start_day`)."""
    return scenario.start_day if scenario.start_day is not None else order_day(scenario.secret_order or "")


def day_now(order: int | None, start_clock: int, now: int) -> int | None:
    """Dagen i oktober nu: orderns dag och de midnätter som gått sedan start."""
    return None if order is None else order + (start_clock + now) // 86400


def broadcasts_for(day: int | None) -> list[Broadcast]:
    """Sändningarna den dagen: de senaste som börjat gälla."""
    day = day or 1
    start = max(b.from_day for b in BROADCASTS if b.from_day <= day)
    return [b for b in BROADCASTS if b.from_day == start]
