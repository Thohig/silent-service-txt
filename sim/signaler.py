"""De färdiga signalerna mellan båtarna (KM3) och signallampans räckvidd (KM3b). Aldrig fri text mellan spelare.

Med radio (`stations/radio/signals.py`): `signal B-59 jagad` är en vanlig kortvågssändning till staben, som för den vidare; den är framme
vid mottagarens nästa sambandstid (`SignalsMixin` i `WorldTheatre`, sanning). Med lampan (`stations/lamp.py`): båda i ytläge, framme på
några sekunder. Orden är desamma."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .geo import bearing_to, distance
from .medbatar import is_staff
from .orders import CommandSpec, DESIG, Order, desig
from .ownship import boat_name
from .radiogram import RadioMessage

if TYPE_CHECKING:
    from .world import World

EVERY_S = 600                   # högst en signal med radio så ofta till samma båt
LAMP_EVERY_S = 20               # … och med lampan
KEEP_S = 6 * 3600               # en signal som inte nått fram på så lång tid sänds inte vidare
KEEP_N = 3                      # högst så många signaler från samma båt väntar på en mottagare

LAMP_DAY_F = 0.3                # lampan läses på dagen så stor del av sikten (10 nm: 3 nm) …
LAMP_NIGHT_F = 2.4              # … och på natten längre än en mörk båt syns (2,5 nm: 6 nm)
LAMP_DAY_NM, LAMP_NIGHT_NM = 3.0, 6.0    # aldrig längre än i klart väder
LAMP_FOG_F = 1.5                # i dimman på natten: ljuset når lite längre än sikten
LAMP_SEEN_NM = 8.0              # en fiende ser blinket på natten högst så långt bort


@dataclass(frozen=True)
class Signal:
    word: str                   # som kaptenen skriver den
    text: str                   # i telegrammet
    said: str                   # som utkiken läser den


SIGNALS: dict[str, Signal] = {s.word: s for s in (
    Signal("jagad", "VI ÄR JAGADE", "vi är jagade"),
    Signal("behöver hjälp", "BEHÖVER HJÄLP", "behöver hjälp"),
    Signal("kommer till er", "KOMMER TILL ER", "kommer till er"),
    Signal("konvoj i sikte", "KONVOJ I SIKTE", "konvoj i sikte"),
    Signal("jag anfaller", "JAG ANFALLER", "jag anfaller"),
    Signal("håll undan", "HÅLL UNDAN", "håll undan"),
    Signal("klart", "KLART", "klart"),
    Signal("tack", "TACK", "tack"),
)}
ALIAS = {"jagade": "jagad", "vi är jagade": "jagad", "hjälp": "behöver hjälp", "hjalp": "behöver hjälp", "behover hjalp": "behöver hjälp",
         "kommer": "kommer till er", "vi kommer": "kommer till er", "konvoj": "konvoj i sikte", "anfaller": "jag anfaller",
         "vi anfaller": "jag anfaller", "undan": "håll undan", "hall undan": "håll undan", "klar": "klart"}
OFF, ON, UNKNOWN = "av", "på", "?"
WORDS_SV = ", ".join(SIGNALS)


@dataclass(frozen=True)
class SendSignal(Order):
    """En färdig signal till en av våra båtar: med namnet (`boat`) eller en kontakt i sikte (`contact`, lampan). `what`: signalen, None
    bara anropet, `OFF`/`ON` stänger av och slår på signalerna från båten, `UNKNOWN` ett ord som inte finns."""
    boat: str | None = None
    contact: str | None = None
    what: str | None = None


def signal_word(s: str | None) -> str | None:
    if s is None:
        return None
    from .en.order import SIGNAL            # de engelska orden: båda språken gäller alltid i orderraden
    s = s.strip().lower()
    s = SIGNAL.get(s, s)
    if s in ("av", "tyst"):
        return OFF
    if s in ("på", "pa"):
        return ON
    s = ALIAS.get(s, s)
    return s if s in SIGNALS else UNKNOWN


def _build(m: re.Match) -> Order:
    d = desig(m[1])
    return SendSignal(None if d else f"B-{int(m[2])}", d, signal_word(m[3]))


SPEC = CommandSpec(rf"(?:signalera|signal|signaler)(?: till)? (?:{DESIG}|[bk][- ]?(\d+))(?: (.+))?", _build,
                   "signal B-59 jagad, signalera S-3 (en av våra båtar, i världen)")


def lamp_nm(light: Any, fog: float | None) -> float:
    """Så långt läses signallampan nu, ur sikten: längre på natten än på dagen, kortare i dis och grov sjö."""
    if fog is not None:
        return min(fog, LAMP_DAY_NM) if light.daylight else min(LAMP_FOG_F * fog, LAMP_NIGHT_NM)
    return LAMP_DAY_F * light.visibility_nm if light.daylight else LAMP_NIGHT_F * light.visibility_nm


@dataclass(frozen=True)
class SignalItem:
    """En signal i mottagarens kö, med avsändarens läge ur dess rapport."""
    boat_id: str
    what: str
    t: int
    at: tuple[float, float, float]


class SignalsMixin:
    """Staben för signalerna vidare (`uppdrag.TaskingMixin` ärver)."""

    def _read_signals(self, world: World) -> None:
        from .uppdrag import TaskReply
        sent = world.mission.get("signals", [])
        for r in sent[self._signals_read:]:
            a = self.assignments.get(r["from"])
            to = next((b for b in self.assignments if boat_name(b) == r["to"] and self._at_sea(world, b) and b != r["from"]), None)
            if a is None:
                continue
            if to is None or is_staff(world, to):
                why = "GÅR UNDER STABENS BEFÄL OCH SVARAR INTE PÅ SIGNALER" if to is not None else "NÅS INTE AV STABEN"
                a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. {r['to']} {why}. ER SIGNAL ÄR INTE FRAMFÖRD."))
                continue
            queue = self.assignments[to].queue
            waiting = [i for i in queue if isinstance(i, SignalItem) and i.boat_id == r["from"]]
            if len(waiting) >= KEEP_N:
                queue.remove(waiting[0])
            queue.append(SignalItem(r["from"], r["what"], r["t"], tuple(r["pos"])))
        self._signals_read = len(sent)

    def _signal_message(self, world: World, boat: Any, a: Any, item: SignalItem) -> RadioMessage | None:
        from .theatre import _compass
        if world.time - item.t > KEEP_S:
            return None
        name, (x, y, sig) = boat_name(item.boat_id), item.at
        ox, oy, words = self._origin(world, boat, a)
        at = f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        return RadioMessage(f"FRÅN HUVUDSTABEN. SIGNAL FRÅN {name} KL {self._clock(item.t)}: {SIGNALS[item.what].text}. DESS LÄGE VAR DÅ {at}.",
                            {}, (name, x, y, max(sig, 0.5), item.t), signal=(name, item.what))
