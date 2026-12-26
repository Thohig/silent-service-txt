"""Patrullen dag för dag (LB2), sist i slutrapporten: ur båtens logg (`sim/patrullogg.py`), alltså bara det besättningen rapporterat.

Varje dag har några meningar om vad vi hörde, vad vi gjorde och hur det gick, de rapporter som betydde mest (`patrullogg.weight`), och resten av
dagens rader för den som vill bläddra. Byggs när slutet går till klienten (`net.Seat`), på spelarens språk, och sparas aldrig."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any

from .fmt import clock, count
from .patrullogg import MARKS, Mark, for_client, weight
from .reports import Report

TOP = 8                 # så många rapporter lyfts fram en dag …
TOP_LONG = 5            # … och på en patrull som är längre än så här många dagar
LONG_DAYS = 4
APART_S = 30 * 60       # samma slags rapport tätare än så är samma sak

Rows = list[tuple[int, Report]]


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " och " + items[-1]


def _counted(*what: tuple[int, str, str, bool]) -> list[str]:
    return [count(n, one, many, neuter) for n, one, many, neuter in what if n]


def sentences(c: Counter[str]) -> list[str]:
    """Dagen i högst tre meningar: vad vi hörde, vad vi gjorde, hur det gick. Inget räknat: inga meningar."""
    heard = _counted((c["sonar.new_contact"], "ny kontakt", "nya kontakter", False),
                     (c["sonar.explosion"], "skarp sjunkbomb", "skarpa sjunkbomber", False),
                     (c["practice"], "signalladdning", "signalladdningar", False))
    did = [f"{verb} {n}{after}" for verb, after, *what in (
        ("sköt", "", c["torp.fired"], "torped", "torpeder", False), ("räknade till", "", c["torp.run.hit"], "träff", "träffar", False),
        ("sände", " till staben", c["radio.sent"], "rapport", "rapporter", False)) for n in _counted(tuple(what))]
    came = _counted((c["radio.message"], "telegram från staben", "telegram från staben", True),
                    (c["off.battle_stations"], "stridslarm", "stridslarm", True),
                    (c["damage"] + c["damage.more"], "skaderapport", "skaderapporter", False))
    return [f"{start} {_and(items)}." for start, items in (("Vi hörde", heard), ("Vi", did), ("Det blev", came)) if items]


def chosen(rows: Rows, most: int = TOP) -> set[int]:
    """Vilka av dagens rader som lyfts fram (platserna i `rows`): det tyngsta först, och hellre olika slag än samma igen. Av samma slag
    tas den första, sedan den sista och därefter de mellan."""
    by_type: dict[str, list[int]] = {}
    for i, (t, r) in enumerate(rows):
        if weight(r) == 0:
            continue
        same = by_type.setdefault(r.type, [])
        if not same or abs(t - rows[same[-1]][0]) >= APART_S:       # ett annat havs klocka kan gå efter (LB3)
            same.append(i)
    ranked = []
    for same in by_type.values():
        for rank, i in enumerate([same[0], *same[:0:-1][:1], *same[1:-1]]):
            ranked.append((rank - weight(rows[i][1]), i))
    return {i for key, i in sorted(ranked)[:most] if key < 0}


def days(rows: Iterable[tuple[int, Report]], marks: Iterable[Mark], *, first: int | None, start_clock: int,
         render: Callable[[int, Report], Report | None] | None = None) -> list[dict[str, Any]]:
    """Dagarna, äldst först, som ren JSON: `dag` (räknad från oktober, None om ordern inte har något datum), `text` (meningarna), och `rader`
    som i loggen med klockslaget (`kl`) och `top` på de framlyfta. `first`: dagen när havet började. Inom en dag står raderna som de sades:
    efter en överfart till ett hav vars klocka går efter kan klockslagen backa."""
    by_day: dict[int, Rows] = {}
    for t, r in rows:
        by_day.setdefault((start_clock + t) // 86400, []).append((t, r))
    marks = list(marks)
    counts: dict[int, Counter[str]] = {}
    for t, typ, n in marks:
        counts.setdefault((start_clock + t) // 86400, Counter())[typ] += n
    if len(marks) >= MARKS:             # de äldsta är borta: den dagen är inte hel, och de före den har inga
        counts.pop((start_clock + marks[0][0]) // 86400, None)
    most = TOP if len(by_day) <= LONG_DAYS else TOP_LONG
    out = []
    for d in sorted(by_day):
        top = chosen(by_day[d], most)
        lines = []
        for i, row in enumerate(by_day[d]):
            for line in for_client([row], render):
                lines.append({**line, "kl": clock(start_clock + row[0])[:5], **({"top": 1} if i in top else {})})
        out.append({"dag": None if first is None else first + d, "text": sentences(counts.get(d, Counter())), "rader": lines})
    return out
