"""Rapporter från besättningen och kön som levererar dem med fördröjning.

En rapport bär strukturerad data (type + data), inte färdig text:
    station.say("sonar.bearing", {"designation": "S-1", "bearing": 47.2, ...})

Flödet:
    Report -> ReportQueue.submit()
           -> rapportfilter (kan ändra data, fördröja eller stoppa:
              krok för trötthet, lojalitet, sabotage)
           -> kö -> vid t_due: phrases.render() formulerar texten
           -> ReportDelivered på händelsebussen.

Eftersom filtren arbetar på data kan en sabotör ändra en bäring och texten
blir ändå korrekt formulerad.
"""
from __future__ import annotations

import heapq
import re
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Protocol

from .orders import UNREADABLE


class Quality(IntEnum):
    DALIG = 0
    OSAKER = 1
    GOD = 2
    SAKER = 3

    @property
    def label(self) -> str:
        return {0: "dålig", 1: "osäker", 2: "god", 3: "säker"}[self.value]


@dataclass
class Report:
    t_due: int
    speaker: str                       # visningsnamn, t.ex. "Sonar (Volkov)"
    type: str                          # meddelandetyp, t.ex. "sonar.bearing"
    # data["read_aloud"]: läses upp efter texten i svenskt tal men står inte i loggen;
    # data["telegram"] (+ "text", "telegram_kind"): loggen skriver remsan under raden
    data: dict[str, Any] = field(default_factory=dict)
    role: str = ""                     # besättningsroll som avsändare
    quality: Quality | None = None
    alarm: bool = False                # sätter tidskomprimering till 1x
    kind: str = "info"                 # ack, done, contact, solution, plot, suggest, info, system
    # fylls i av phrases.render() vid leverans:
    text: str = ""
    speech: str = ""                   # samma rapport på ryska, för den ryska rösten
    table: list[list[str]] | None = None
    table_header: list[str] | None = None
    rank: int = 1                      # hur viktig repliken är att höra (`phrases.speech_rank`), 0–2
    spoken: bool = False               # läses upp alls (`phrases.spoken`): besättningens egna repliker

    def _save_state(self) -> dict[str, Any]:
        """En rapport som väntar på leverans kan citera kaptenen: orden sparas inte (SP1, `without_quote`)."""
        return without_quote(dict(self.__dict__))


_NOT_UNDERSTOOD = re.compile(r'(?<=förstod inte ").*(?=")', re.DOTALL)


def without_quote(r: dict[str, Any]) -> dict[str, Any]:
    """Rapportens fält utan kaptenens egna ord (`kurs mot <ord>`, `förstod inte "<ord>"`); `r` ändras inte. Också fälten som
    de står i en sparfil (`sim/own_words.py`)."""
    data, quote = r["data"], None
    if r["type"] == "order.unknown" and (m := _NOT_UNDERSTOOD.search(data.get("reason") or "")):
        quote, data = m[0], {**data, "reason": _NOT_UNDERSTOOD.sub(UNREADABLE, data["reason"])}
    elif r["type"] == "nav.steer.none" and data["name"] not in ("banken", UNREADABLE):
        quote, data = data["name"], {**data, "name": UNREADABLE}
    elif r["type"] == "order.did_you_mean" and "text" in data:      # en sparfil från före rättelsen
        data = {k: v for k, v in data.items() if k != "text"}
    if data is r["data"]:
        return r
    return {**r, "data": data, "text": r["text"].replace(quote, UNREADABLE) if quote and r["text"] else r["text"]}


_PHONE_ORDER = re.compile(r"(?<=Ni beordrade ).*?(?= klockan \d\d.\d\d\. Det beslutet är ert\.)", re.DOTALL)


def without_phone_order(text: str, clean: Callable[[str], str]) -> str:
    """Starpoms ord om en telefonorder ("Ni beordrade … klockan …") med ordern som `clean` ger den."""
    return _PHONE_ORDER.sub(lambda m: clean(m[0]), text)


def text_without_orders(r: dict[str, Any], clean: Callable[[str], str]) -> str:
    """Den färdiga texten i en rapport som levererades samma sekund som en äldre version sparade havet, med kaptenens order som
    `clean` ger dem: i "Menade ni …?" och i starpoms samtal (där står ordern i en dict som kan vara delad: den läses ur texten)."""
    text = r["text"]
    if text and r["type"] == "order.did_you_mean":
        return text.replace(order := r["data"]["order"], clean(order))
    return without_phone_order(text, clean) if text and r["type"].startswith("xo.") else text


class ReportFilter(Protocol):
    """Krok: kan ändra, fördröja eller stoppa en rapport (returnera None)."""

    def __call__(self, report: Report) -> Report | None: ...


SUGGEST_AFTER_S = 6     # ett förslag går inte före en rapport som ligger så här nära i kön


@dataclass
class ReportQueue:
    """Rapporterna i tur och ordning efter t_due. Ett förslag går aldrig före en rapport som ligger
    nära det i kön: först "ny kontakt", sedan "föreslår smygmotor" (stationerna reagerar på
    händelser som ibland publiceras innan rapporten om dem är lagd)."""
    filters: list[ReportFilter | Callable[[Report], Report | None]] = field(default_factory=list)
    _heap: list[tuple[int, int, int, Report]] = field(default_factory=list)
    _seq: int = 0               # nästa löpnummer (ett tal och ingen itertools.count: kön sparas, `sim/state.py`)

    def submit(self, report: Report) -> None:
        r: Report | None = report
        for f in self.filters:
            r = f(r)
            if r is None:
                return
        if r.kind == "suggest":
            near = [q.t_due for _, _, _, q in self._heap
                    if q.kind != "suggest" and r.t_due <= q.t_due <= r.t_due + SUGGEST_AFTER_S]
            if near:
                r.t_due = max(near)
        else:
            if isinstance(r.data.get("telegram"), int):
                # telegrammen i nummerordning, även när fraserna fördröjs olika länge
                prev = [q.t_due for *_, q in self._heap if isinstance(q.data.get("telegram"), int)]
                if prev:
                    r.t_due = max(r.t_due, max(prev))
            moved = False
            for i, (t, k, n, q) in enumerate(self._heap):
                if q.kind == "suggest" and r.t_due - SUGGEST_AFTER_S <= t < r.t_due:
                    q.t_due = r.t_due
                    self._heap[i] = (r.t_due, k, n, q)
                    moved = True
            if moved:
                heapq.heapify(self._heap)
        self._seq += 1
        heapq.heappush(self._heap, (r.t_due, r.kind == "suggest", self._seq - 1, r))

    def queued(self) -> list[Report]:
        """Rapporterna som väntar på leverans (bara till läsning)."""
        return [q for *_, q in self._heap]

    def due(self, now: int) -> list[Report]:
        out: list[Report] = []
        while self._heap and self._heap[0][0] <= now:
            out.append(heapq.heappop(self._heap)[3])
        return out

    def __len__(self) -> int:
        return len(self._heap)

    def drop(self, pred: Callable[[Report], bool]) -> int:
        """Släpp köade rapporter som inte längre stämmer (t.ex. ett förslag som hunnit bli
        inaktuellt innan det levererats). Returnerar hur många."""
        keep = [e for e in self._heap if not pred(e[3])]
        n = len(self._heap) - len(keep)
        if n:
            self._heap = keep
            heapq.heapify(self._heap)
        return n

    def has_kind(self, kind: str) -> bool:
        """Finns en rapport av detta slag i kön (ännu inte levererad)?"""
        return any(r.kind == kind for *_, r in self._heap)
