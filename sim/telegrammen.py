"""Telegrammen som radion tagit emot, för en klient som laddat om sidan: loggen bor i sidan och är då tom (M4.14, SM1).

Bara det mottagna (`Knowledge.telegrams`): stabens telegram, Radio Moskva och talet från Washington. Aldrig våra egna rapporter, som inte
står där, och ingen text som en kapten skrivit: signalerna mellan båtarna är färdiga ord (`sim/signaler.py`). Inget nytt sparas."""
from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .events import TelegramReceived

KINDS = ("telegram", "broadcast", "washington")     # det som visas: ett nytt slag måste läggas till här
LAST = 60                                           # så många av de senaste (en patrull på flera dygn har hundratals)


@dataclass(frozen=True)
class Telegram:
    """En remsa i loggboken: när den kom, slaget, mottagningsnumret ombord och texten."""
    t: int
    kind: str
    number: int
    text: str


def received(telegrams: Iterable[TelegramReceived], waiting: Collection[object] = ()) -> tuple[Telegram, ...]:
    """De senaste, äldst först. `waiting`: numren vars rapport ännu inte sagts (radiomannen kommer med dem strax)."""
    return tuple(Telegram(e.t, e.kind, e.number, e.text) for e in telegrams if e.kind in KINDS and e.number not in waiting)[-LAST:]
