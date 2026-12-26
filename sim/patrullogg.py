"""Patrullens logg (LB1): det besättningen rapporterat, sparat med båten, så att loggen finns kvar efter en omladdad sida, en ny inloggning,
en omstart av servern och en överfart.

Raderna kommer bara ur `ReportDelivered` (`Logbook`), aldrig ur sanningen. Kaptenens order sparas inte (SP1, docs/SERVER.md § 3): kvittensen
("Jest, kurs 090") säger vad som gjordes, och citatet i "förstod inte «…»" stryks. En rad är en färdig JSON-text, med rapportens svenska text
och dess `data`, så att engelskan kan formulera om den vid gränsen (`net.Seat`, `en.Tolk`): den delar inget med spelet, och är billig att spara.

Taket är `MAX_ROWS` per båt. De `RECENT` senaste står kvar vad de än är; av de äldre går rutinen först och det viktiga sist: telegrammen, och
larmen och händelserna som slutrapporten citerar (`Logbook.events`: samma slag högst en gång i kvarten).
"""
from __future__ import annotations

import base64
import json
import zlib
from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any

from . import phrases, wire
from .reports import Quality, Report, without_quote
from .telegrammen import KINDS, Telegram

MAX_ROWS = 400
RECENT = 150
SLACK = 50              # så många över taket innan loggen gallras (inte för varje rad)
SKIP_TYPES = frozenset({"system.help", "order.suggestion_repeat"})      # svaret på en fråga om spelet, och en rad som redan står här
_NOT_KEPT = ("read_aloud", "advice")        # telegrammets text en gång till, och besättningens egen nivå

Row = tuple[int, bool, str]     # när, viktig, raden som JSON


@dataclass
class PatrolLog:
    rows: list[Row] = field(default_factory=list)

    # --- skriva ---------------------------------------------------------------
    def report(self, t: int, r: Report, important: bool) -> None:
        if r.type in SKIP_TYPES:
            return
        text, data = r.text, r.data
        if (clean := without_quote(r.__dict__)) is not r.__dict__:      # besättningen citerar kaptenen: raden utan hans ord
            said = replace(r, data=clean["data"])
            phrases.render(said, None)
            text, data = said.text, said.data
        data = {k: v for k, v in data.items() if k not in _NOT_KEPT}
        if _received(data):                 # texten står i kunskapen (`Knowledge.telegrams`): den hämtas när raden läses
            del data["text"]
        row = {"y": r.type, "x": text, "d": wire.encode(data), "s": r.speaker, "r": r.role, "k": r.kind}
        if r.quality is not None:
            row["q"] = int(r.quality)
        if r.alarm:
            row["a"] = 1
        if r.table:
            row["b"], row["h"] = r.table, r.table_header
        self._add(t, important or "telegram" in data, row)

    def _add(self, t: int, important: bool, row: dict[str, Any]) -> None:
        self.rows.append((t, important, _text(row)))
        if len(self.rows) >= MAX_ROWS + SLACK:
            self._trim()

    def _trim(self) -> None:
        old, new = self.rows[:-RECENT], self.rows[-RECENT:]
        room = MAX_ROWS - RECENT
        if (n := sum(row[1] for row in old)) >= room:
            old = [row for row in old if row[1]][n - room:]
        else:                               # rutinen som får plats: den senaste
            spare = len(old) - room         # så många rutinrader går
            out = []
            for row in old:
                if spare > 0 and not row[1]:
                    spare -= 1
                else:
                    out.append(row)
            old = out
        self.rows = old + new

    # --- läsa -----------------------------------------------------------------
    def read(self, telegrams: Iterable[Any]) -> Iterator[tuple[int, Report]]:
        """Raderna som rapporter, äldst först, med telegrammens text ur `telegrams` (`Knowledge.telegrams`). En rad som en ny version av
        spelet inte kan läsa hoppas över."""
        texts = {(e.kind, e.number): e.text for e in telegrams}
        for t, _, text in self.rows:
            try:
                r = _report(t, json.loads(text))
            except (ValueError, KeyError, TypeError, AttributeError, ImportError):
                continue
            if "text" not in r.data and _numbered(r.data):
                r.data["text"] = texts.get((r.data["telegram_kind"], r.data["telegram"]), "")
            yield t, r

    # --- vägen runt (LB3) -----------------------------------------------------
    def pack(self, base: int, telegrams: Iterable[Any]) -> str:
        """Loggen i packningen till ett annat hav (`scenario/inpassering.py`): tiderna räknade från den 1 oktober (`base`: havets början),
        telegrammens text med, och allt packat, för raderna går genom lobbyn och dess fil."""
        texts = {(e.kind, e.number): e.text for e in telegrams}
        out = []
        for t, important, text in self.rows:
            row = json.loads(text)
            if "d" in row and "text" not in row["d"] and _numbered(row["d"]):
                row["d"]["text"] = texts.get((row["d"]["telegram_kind"], row["d"]["telegram"]), "")
                text = _text(row)
            out.append([t + base, important, text])
        return base64.b64encode(zlib.compress(_text(out).encode(), 6)).decode("ascii")

    def bring(self, packed: str, base: int, now: int) -> None:
        """Raderna ur packningen, före dem som redan står här, i det här havets tid."""
        rows = json.loads(zlib.decompress(base64.b64decode(packed)))
        self.rows = [(min(t - base, now), bool(i), text) for t, i, text in rows] + self.rows


def _text(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _numbered(data: dict[str, Any]) -> bool:
    return data.get("telegram_kind") in KINDS and isinstance(data.get("telegram"), int)


def _received(data: dict[str, Any]) -> bool:
    """Ett mottaget telegram med nummer: ett stympat ("?") och våra egna rapporter står bara i raden."""
    return "text" in data and _numbered(data)


def _report(t: int, row: dict[str, Any]) -> Report:
    return Report(t, row["s"], row["y"], wire.decode(row["d"]), role=row["r"], quality=Quality(row["q"]) if "q" in row else None,
                  alarm="a" in row, kind=row["k"], text=row["x"], table=row.get("b"), table_header=row.get("h"))


# ---------------------------------------------------------------------- till klienten
def for_client(rows: Iterable[tuple[int, Report]], render: Callable[[int, Report], Report | None] | None = None) -> list[dict[str, Any]]:
    """Raderna som ren JSON med det loggen visar (`web/client/src/vyer/logg.ts`), aldrig hela `data`. `render`: engelskan; en rad som den
    inte kan utelämnas."""
    out = []
    for t, r in rows:
        if render is not None:
            try:
                en = render(t, r)
            except Exception:           # en fras som inte längre passar en gammal rad: hellre en rad mindre än en död förbindelse
                en = None
            if en is None:
                continue
            r = en
        data = {k: r.data[k] for k in ("hushed", "telegram", "telegram_kind", "text") if k in r.data and (k == "hushed" or "telegram" in r.data)}
        out.append({"t": t, "type": r.type, "kind": r.kind, "role": r.role, "speaker": r.speaker, "text": r.text, "alarm": r.alarm,
                    "quality": None if r.quality is None else int(r.quality), "data": data,
                    **({"table": r.table, "table_header": r.table_header} if r.table else {})})
    return out


def not_in(telegrams: Iterable[Telegram], rows: Collection[tuple[int, Report]]) -> tuple[Telegram, ...]:
    """Telegrammen som inte står i raderna (`Game.telegrams`): ur en sparfil från före loggen, eller gallrade ur den."""
    have = {(r.data["telegram_kind"], r.data["telegram"], r.data["text"]) for _, r in rows if _numbered(r.data)}
    return tuple(m for m in telegrams if (m.kind, m.number, m.text) not in have)
