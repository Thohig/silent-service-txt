"""Engelskan (docs/ENGELSKA.md): allt spelaren ser och hör av besättningen, på engelska.

Spelet självt räknar, minns och formulerar på svenska; inget i det beror på språket. Vid gränsen mot en spelare som valt
engelska (`net.Seat`, en `Tolk` per plats) formuleras rapporterna om ur sin `type` och `data` med de engelska fraserna
(`fras_*.py`, en modul per station), och det som är färdig svensk text i `data` översätts med ordboken (`ord_*.py`,
`ordbok.py`). Vyernas svenska ord går som de är över nätet: klienten har samma ordbok och översätter det den visar.

De engelska orderna (`order.py`) blir de svenska innan de tolkas, så båda språken gäller alltid.
"""
from __future__ import annotations

import dataclasses
import importlib
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from ..reports import Report

SPRAK = ("sv", "en")
FRASMODULER = ("allmant",)
ORDMODULER = ("order", "platser", "vyer")

Fras = Callable[[dict[str, Any]], str]


def giltigt(v: object) -> str:
    """Språket en klient begärt; allt annat (också en äldre klient, som inte säger något) är svenska."""
    return v if isinstance(v, str) and v in SPRAK else "sv"


@lru_cache(maxsize=1)
def fraser() -> dict[str, Fras]:
    """De engelska fraserna, per rapporttyp."""
    ut: dict[str, Fras] = {}
    for m in FRASMODULER:
        ut.update(importlib.import_module(f"{__name__}.fras_{m}").PHRASES)
    return ut


@lru_cache(maxsize=1)
def ord() -> dict[str, str]:
    """Ordboken: svensk text (med `{}`) till engelsk."""
    ut: dict[str, str] = {}
    for m in ORDMODULER:
        ut.update(importlib.import_module(f"{__name__}.ord_{m}").ORD)
    return ut


@lru_cache(maxsize=1)
def _ordbok():
    from .ordbok import Ordbok
    return Ordbok(ord())


def tr(text: str) -> str:
    """Färdig svensk text på engelska (ordboken); det som saknas står kvar."""
    return _ordbok()(text)


def saknas(text: str) -> tuple[str, ...]:
    """Det i texten som ordboken inte har."""
    return _ordbok().saknas(text)


def formulera(r: Report) -> None:
    """Rapportens text, vem som talar och tabellen på engelska (`phrases.render` med lang="en")."""
    fras = fraser().get(r.type)
    order = r.data.get("order")
    r.text = fras(r.data) if fras else tr(r.text.removesuffix(f" [ja: {order}]"))
    if order:
        r.text += f" [yes: {tr(order)}]"
    r.speaker = tr(r.speaker)
    if r.table is not None:
        r.table = [[tr(c) for c in rad] for rad in r.table]
    if r.table_header is not None:
        r.table_header = [tr(h) for h in r.table_header]
    # färdig text som klienten visar eller läser upp bredvid raden: telegrammets remsa, starpoms läsning
    if byt := {k: tr(v) for k in ("text", "read_aloud") if isinstance(v := r.data.get(k), str)}:
        r.data = {**r.data, **byt}


class Tolk:
    """En plats som valt engelska: händelserna på väg till klienten. Spelets egna objekt ändras aldrig."""
    MINNE = 40

    def __init__(self) -> None:
        self._sagt: dict[str, str] = {}         # rapporterna nyss, svenska → engelska (det som upprepar dem)

    def event(self, e: Any) -> Any:
        from .. import phrases
        from ..events import ReportDelivered
        if not isinstance(e, ReportDelivered):
            return e
        sv = e.report
        r = dataclasses.replace(sv)
        if isinstance(t := r.data.get("text"), str) and t in self._sagt:
            r.data = {**r.data, "text": self._sagt[t]}
        phrases.render(r, None, lang="en")
        self._sagt[sv.text] = r.text
        while len(self._sagt) > self.MINNE:
            del self._sagt[next(iter(self._sagt))]
        return dataclasses.replace(e, report=r)
