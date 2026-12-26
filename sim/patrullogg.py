"""Patrullens logg (LB1): det besättningen rapporterat, sparat med båten, så att loggen finns kvar efter en omladdad sida, en ny inloggning,
en omstart av servern och en överfart.

Raderna kommer bara ur `ReportDelivered` (`Logbook`), aldrig ur sanningen. Kaptenens order sparas inte (SP1, docs/SERVER.md § 3): kvittensen
("Jest, kurs 090") säger vad som gjordes, och citatet i "förstod inte «…»" stryks. En rad är en färdig JSON-text, med rapportens svenska text
och dess `data`, så att engelskan kan formulera om den vid gränsen (`net.Seat`, `en.Tolk`): den delar inget med spelet, och är billig att spara.

Taket är `MAX_ROWS` per båt. De `RECENT` senaste står kvar vad de än är; av de äldre går rutinen först och det viktigaste sist (`weight`): samma
slags larm räknas högst en gång i kvarten (`Logbook.events`), så att en lång jakt inte tränger ut patrullens första dag.

När patrullen är slut blir raderna berättelsen dag för dag (`sim/berattelse.py`, LB2). Det den räknar står i `marks`, för raderna gallras.
"""
from __future__ import annotations

import base64
import json
import zlib
from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from . import phrases, wire
from .reports import Quality, Report, without_quote
from .telegrammen import KINDS, Telegram

MAX_ROWS = 400
RECENT = 150
SLACK = 50              # så många över taket innan loggen gallras (inte för varje rad)
SKIP_TYPES = frozenset({"system.help", "order.suggestion_repeat"})      # svaret på en fråga om spelet, och en rad som redan står här
MARKS = 1000            # så många räknade händelser (`COUNTED`) loggen håller
BURST_S = 60            # samma sak så tätt räknas ihop
_NOT_KEPT = ("read_aloud", "advice")        # telegrammets text en gång till, och besättningens egen nivå

# rapporterna som berättelsen räknar: nya kontakter, stridslarm, skott, träffar …
COUNTED = frozenset({"sonar.new_contact", "sonar.explosion", "torp.fired", "torp.run.hit", "radio.sent", "radio.message", "off.battle_stations",
                     "damage", "damage.more"})
# hur mycket en rapport betyder för patrullen; ett annat larm är 1 och resten 0. Fem: det som avgör den. Fyra: det vi gjorde, och angreppen
WEIGHT: dict[str, int] = {
    **dict.fromkeys(("torp.fired", "torp.run.hit", "torp.own_boat", "sonar.torpedo", "sonar.breakup", "damage", "council.raised", "crisis.war",
                     "radio.task_done", "ice.collision", "bottom.collision", "collision", "net.caught", "trawl.caught", "reactor.scram",
                     "surfaced"), 5),
    **dict.fromkeys(("radio.sent", "off.photo.done", "sonar.record.done", "sonar.explosion", "sonar.splash", "torp.run.silent", "torp.run.timeout",
                     "plot.convoy.found", "passage.arrived", "passage.passed", "nav.record.arrived", "radio.company.answer", "first.done",
                     "trial.done"), 4),
    **dict.fromkeys(("sonar.ping.fast", "off.battle_stations", "off.periscope.contact", "off.periscope.hit", "bridge.contact", "bridge.hit",
                     "sonar.buoy.ring", "radio.kennedy", "fire.out", "dc.leak_held", "reactor.online", "off.tail_free"), 3),
    **dict.fromkeys(("sonar.new_contact", "sonar.nuclear", "sonar.ping.first", "sonar.dip", "off.esm.air", "broach", "radio.moscow",
                     "nav.station.arrived"), 2)}
ALWAYS = 5              # så tungt räknas varje gång, också tätt inpå förra
EARLIER = "earlier_sea"  # i `data` på en rad från ett tidigare hav (platsen i `PatrolLog.seas`): klockslaget jämförs inte med det här havets
TASK = "UPPGIFT "       # stabens telegram om en uppgift (`dispatch.py`): tråden i patrullen

Row = tuple[int, int, str]      # när, hur viktig (`weight`), raden som JSON
Mark = tuple[int, str, int, int]        # när, rapportens typ, antal, och vilket hav (platsen i `PatrolLog.seas`)


def weight(r: Report) -> int:
    """Så viktig är rapporten för patrullen, 0–5: för gallringen och för berättelsens urval."""
    if r.type == "radio.message":
        return 4 if TASK in str(r.data.get("text", "")) else 1
    if r.type == "sonar.explosion" and r.data.get("practice"):
        return 2
    return 0 if r.kind == "suggest" else WEIGHT.get(r.type, 1 if r.alarm or "telegram" in r.data else 0)


@dataclass
class PatrolLog:
    rows: list[Row] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)
    # haven båten varit i, i ordning, med det här sist; tom så länge hon bara varit i ett. Ett hav som byggts om står en gång till.
    # Klockan kan gå bakåt mellan två av dem, också över midnatt: raderna står i den ordning de sades, aldrig sorterade på tiden
    seas: list[str] = field(default_factory=list)

    @property
    def here(self) -> int:
        return max(len(self.seas) - 1, 0)

    # --- skriva ---------------------------------------------------------------
    def report(self, t: int, r: Report, repeated: bool) -> None:
        """`repeated`: samma slags händelse nyss (`Logbook`), och bara det tyngsta räknas då som viktigt."""
        if r.type in SKIP_TYPES:
            return
        if r.type in COUNTED:
            typ = "practice" if r.type == "sonar.explosion" and r.data.get("practice") else r.type
            t0, n = t, r.data.get("count", 1) if r.type == "damage.more" else 1
            if self.marks and self.marks[-1][1::2] == (typ, self.here) and t - self.marks[-1][0] < BURST_S:      # en fällning: en rad med antalet
                t0, _, before, _ = self.marks.pop()
                n += before
            self.marks.append((t0, typ, n, self.here))
            del self.marks[:-MARKS]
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
        w = weight(r)
        self._add(t, 0 if repeated and w < ALWAYS and "telegram" not in data else w, row)

    def _add(self, t: int, w: int, row: dict[str, Any]) -> None:
        self.rows.append((t, w, _text(row)))
        if len(self.rows) >= MAX_ROWS + SLACK:
            self._trim()

    def _trim(self) -> None:
        old, new = self.rows[:-RECENT], self.rows[-RECENT:]
        out = set(sorted(range(len(old)), key=lambda i: (old[i][1], i))[:len(self.rows) - MAX_ROWS])      # det lättaste går, det äldsta först
        self.rows = [row for i, row in enumerate(old) if i not in out] + new

    def clear(self) -> None:
        self.rows, self.marks, self.seas = [], [], []

    # --- läsa -----------------------------------------------------------------
    def read(self, telegrams: Iterable[Any]) -> Iterator[tuple[int, Report]]:
        """Raderna som rapporter, äldst först, med telegrammens text ur `telegrams` (`Knowledge.telegrams`). En rad som en ny version av
        spelet inte kan läsa hoppas över."""
        texts = {(e.kind, e.number): e.text for e in telegrams}
        for t, _, text in self.rows:
            try:
                row = json.loads(text)
                r = _report(t, row)
            except (ValueError, KeyError, TypeError, AttributeError, ImportError):
                continue
            if "text" not in r.data and _numbered(r.data):
                r.data["text"] = texts.get((r.data["telegram_kind"], r.data["telegram"]), "")
            if "o" in row:
                r.data[EARLIER] = row["o"]
            yield t, r

    # --- vägen runt (LB3) -----------------------------------------------------
    def pack(self, base: int, telegrams: Iterable[Any], garbled: dict[str, str], sea: str = "") -> str:
        """Loggen i packningen till ett annat hav (`scenario/inpassering.py`): tiderna räknade från den 1 oktober (`base`: havets början),
        telegrammens text med, och allt packat, för raderna går genom lobbyn och dess fil. `garbled`: de stympade telegrammens hela text
        hos radion, som engelskan görs ur (`en._stympat`). `sea`: det här havets namn."""
        texts = {(e.kind, e.number): e.text for e in telegrams}
        out = []
        for t, w, text in self.rows:
            row = json.loads(text)
            if "d" in row and "text" not in row["d"] and _numbered(row["d"]):
                row["d"]["text"] = texts.get((row["d"]["telegram_kind"], row["d"]["telegram"]), "")
            out.append([t + base, w, _text({"o": self.here, **row})])
        packed = _text({"rows": out, "marks": [[t + base, *mark] for t, *mark in self.marks], "seas": self.seas or [sea], "garbled": garbled})
        return base64.b64encode(zlib.compress(packed.encode(), 6)).decode("ascii")

    def bring(self, packed: str, base: int, sea: str = "") -> dict[str, str]:
        """Raderna ur packningen, före dem som redan står här, i det här havets tid; ger `garbled` tillbaka. Klockslagen är de som gällde
        när raderna sades: går det här havets klocka efter ligger de framför nu, och därför är de märkta med sitt hav (`o`, `EARLIER`).
        `sea`: det här havets namn."""
        old = json.loads(zlib.decompress(base64.b64decode(packed)))
        self.seas = [*old["seas"], sea]
        self.rows = [(t - base, w, text) for t, w, text in old["rows"]] + self.rows
        self.marks = [(t - base, typ, n, o) for t, typ, n, o in old["marks"]] + [(t, typ, n, self.here) for t, typ, n, _ in self.marks]
        return old.get("garbled", {})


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
def sea_of(r: Report, seas: Sequence[str]) -> tuple[int, str]:
    """Havet där raden sades: platsen i `PatrolLog.seas`, och namnet (tomt när båten bara varit i ett hav)."""
    n = r.data.get(EARLIER, max(len(seas) - 1, 0))
    return n, seas[n] if n < len(seas) else ""


def for_client(rows: Iterable[tuple[int, Report]], render: Callable[[int, Report], Report | None] | None = None,
               seas: Sequence[str] = ()) -> list[dict[str, Any]]:
    """Raderna som ren JSON med det loggen visar (`web/client/src/vyer/logg.ts`), aldrig hela `data`. `render`: engelskan; en rad som den
    inte kan utelämnas. `seas` (`PatrolLog.seas`): har båten varit i flera hav har den första raden ur vart och ett dess namn (`hav`)."""
    out: list[dict[str, Any]] = []
    several, before = len(set(seas)) > 1, None
    for t, r in rows:
        earlier, sea = EARLIER in r.data, sea_of(r, seas)[1]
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
                    **({"fore": 1} if earlier else {}), **({"hav": sea} if several and sea != before else {}),
                    **({"table": r.table, "table_header": r.table_header} if r.table else {})})
        before = sea
    return out


def not_in(telegrams: Iterable[Telegram], rows: Collection[tuple[int, Report]]) -> tuple[Telegram, ...]:
    """Telegrammen som inte står i raderna (`Game.telegrams`): ur en sparfil från före loggen, eller gallrade ur den."""
    have = {(r.data["telegram_kind"], r.data["telegram"], r.data["text"]) for _, r in rows if _numbered(r.data)}
    return tuple(m for m in telegrams if (m.kind, m.number, m.text) not in have)
