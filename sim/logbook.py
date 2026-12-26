"""Loggboken: vad som hände under patrullen, sett från ubåten.

Loggboken byggs bara av det besättningen rapporterat (ReportDelivered) och
kaptenens order (OrderIssued), aldrig av sanningen. Den används för den korta
rapporten när spelet slutar, och raderna själva står i `log` (`sim/patrullogg.py`, LB1).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from .events import EventBus, OrderIssued, ReportDelivered
from .fmt import nm
from .orders import (AcceptSuggestion, AskSuggestion, DeclineSuggestion, Help, Quit,
                     SetTimeScale, Unknown)
from .patrullogg import PatrolLog
from .reports import Report

MAX_EVENTS = 8
SAME_EVENT_S = 900          # samma slags händelse räknas en gång per kvart
EVENT_TEXT_MAX = 100

# rapporter som alltid hör hemma bland viktiga händelser, även utan larm
_NOTABLE = {"sonar.new_contact", "torp.fired", "torp.run.hit", "torp.run.silent",
            "torp.run.timeout", "sonar.breakup", "radio.message", "radio.sent", "damage",
            "damage.more", "off.periscope.contact"}

CHOICE_S = 2 * 3600         # det båten gör så nära efter zampolitens fråga hör till den (B1; under samma jakt, `patrol_report`)
CHOICES = {"surfaced": "up", "torp.fired": "fired"}


def citerbar(r: Report) -> bool:
    """En händelse i slutrapporten (som svensk text; `en.Tolk` formulerar om den på engelska)."""
    return (r.alarm or r.type in _NOTABLE) and r.kind != "suggest"


def _choice(r: Report) -> str | None:
    """Vad rapporten säger att båten gjorde: `surfaced` kommer bara av nödblåsningen, en order till ytan ger djupet."""
    if r.type == "nav.depth.done" and r.data["depth"] < 1:
        return "up"
    return CHOICES.get(r.type)


@dataclass
class Logbook:
    clock: Callable[[int], str]
    start_t: int = 0
    # världen (7.7): timmarna till sjöss före det här området, patruller och överfarter, och när vi gick in i det
    sea: tuple[float, int] | None = None
    counts: Counter = field(default_factory=Counter)
    orders: int = 0
    events: list[tuple[int, str, str]] = field(default_factory=list)   # (t, typ, text)
    times: dict[str, list[int]] = field(default_factory=dict)          # rapportens typ → [första, senaste] (B1)
    log: PatrolLog = field(default_factory=PatrolLog)      # raderna, för en omladdad sida (LB1)
    choice: tuple[str, int] | None = None   # det båten gjorde efter zampolitens fråga: up eller fired, och när (B1)

    def first(self, key: str) -> int | None:
        return self.times[key][0] if key in self.times else None

    def last(self, key: str) -> int | None:
        return self.times[key][1] if key in self.times else None

    def attach(self, bus: EventBus) -> None:
        bus.subscribe(ReportDelivered, self._on_report)
        bus.subscribe(OrderIssued, self._on_order)

    def _on_order(self, e: OrderIssued) -> None:
        if not isinstance(e.order, (Unknown, Help, SetTimeScale, AskSuggestion, Quit,
                                    AcceptSuggestion, DeclineSuggestion)) \
                and not e.order.INSTRUMENT and e.by == "captain":
            self.orders += 1

    def _on_report(self, e: ReportDelivered) -> None:
        r = e.report
        # samma slags händelse tätt inpå varandra räknas en gång
        repeated = any(typ == r.type and e.t - t0 < SAME_EVENT_S for t0, typ, _ in self.events)
        event = citerbar(r) and not repeated
        self.log.report(e.t, r, repeated)
        key = r.type
        if r.type == "sonar.explosion":
            key = "sonar.explosion.practice" if r.data.get("practice") else "sonar.explosion.real"
        self.counts[key] += 1
        self.times.setdefault(key, [e.t, e.t])[1] = e.t
        if (did := _choice(r)) is not None and self.choice is None and (t := self.last("council.raised")) is not None and \
                e.t - t <= CHOICE_S:
            self.choice = (did, e.t)
        if r.type == "damage.more":
            # fler skador ur samma serie sjunkbomber på en rad (H1 (5)): räknas som skadorna de är
            self.counts["damage"] += r.data.get("count", 1)
        if event:
            self.events.append((e.t, r.type, r.text))

    # --- rapporten ------------------------------------------------------------
    def report(self, now: int, knowledge, lost: bool = False) -> dict:
        c = self.counts
        dur = now - self.start_t
        at_sea = []
        if self.sea is not None:                # överfarterna räknas inte som patrull (7.7)
            before, since = self.sea
            at_sea = [("Dygn till sjöss", nm(before / 24 + (now - since) / 86400))]
        rows: list[tuple[str, str]] = [
            *at_sea,
            ("Tid i befäl", f"{self.clock(self.start_t)[:5]}–{self.clock(now)[:5]} "
                            f"({dur // 3600} h {dur % 3600 // 60:02d} min)"),
            ("Order", f"{self.orders} givna, {_n(c['order.executing'], 'förslag', 'förslag')} "
                      "godkända"),
        ]
        tracks = sorted(knowledge.tracks.values(), key=lambda t: t.first_t)
        rows.append(("Kontakter", "; ".join(f"{t.designation} ({t.classification})"
                                            for t in tracks) or "inga"))
        fired = c["torp.fired"]
        if fired:
            misses = c["torp.run.silent"] + c["torp.run.timeout"]
            rows.append(("Torpeder", f"{fired} avfyrade, {_n(c['torp.run.hit'], 'träff', 'träffar')}, "
                                     f"{_n(misses, 'miss', 'missar')}"))
        if c["sonar.breakup"]:
            rows.append(("Fartyg som hörts sjunka", str(c["sonar.breakup"])))
        practice, real = c["sonar.explosion.practice"], c["sonar.explosion.real"]
        if practice or real:
            rows.append(("Sjunkbomber hörda", f"{_n(practice, 'signalladdning', 'signalladdningar')}, "
                                              f"{real} skarpa"))
        rows.append(("Skador", _n(c["damage"], "skaderapport", "skaderapporter") if c["damage"]
                     else "båten förlorad" if lost else "inga"))
        if c["radio.sent"] or c["radio.message"]:
            rows.append(("Radio", f"{_n(c['radio.sent'], 'rapport', 'rapporter')} sända, "
                                  f"{_n(c['radio.message'], 'meddelande', 'meddelanden')} mottagna"))
        events = self.events
        if len(events) > MAX_EVENTS:            # första och senaste händelserna
            half = MAX_EVENTS // 2
            events = events[:half] + events[-half:]
        return {
            "rows": rows,
            "events": [(self.clock(t)[:5], _short(text)) for t, _, text in events],
        }


def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _short(text: str) -> str:
    text = text.split(" [ja:")[0]
    return text if len(text) <= EVENT_TEXT_MAX else text[: EVENT_TEXT_MAX - 1].rstrip() + "…"
