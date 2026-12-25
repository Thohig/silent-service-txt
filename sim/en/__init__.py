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
import re
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from ..reports import Report

SPRAK = ("sv", "en")
FRASMODULER = ("allmant", "navigation", "befal", "forsta", "maskin", "overfart", "plott", "radio", "rundtur", "sonar", "torped", "utkik")
ORDMODULER = ("order", "platser", "vyer", "befal", "maskin", "navigation", "overfart", "radio", "rum", "rundtur", "scenarier", "slutrapport",
              "sonar", "torped", "utkik", "varlden", "meny", "klient",
              "hytten", "staben", "slutet", "sidorna", "sjokortet", "lagesbilden")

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
    if "mast_risk" in r.data or "change" in r.data:
        from .fras_allmant import changed, mast_risk
        if (risk := r.data.get("mast_risk")) is not None:
            r.text = f"{r.text} {mast_risk(risk)}"
        if (change := r.data.get("change")) is not None:
            r.text = changed(r.text, change)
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


def _stympat(text: str, spel: Any) -> str:
    """Ett stympat telegram (`radio.common.garble`) på engelska: originalet hos radion, utan samma ord. Orden hittas med
    `telegramord.py`; siffror och namn som de står. Det ordet inte har på engelska (att, en) lämnar inget efter sig. Bara det
    färdiga går till klienten."""
    hel = next((h for st in spel.stations if (h := getattr(st, "_garbled_whole", {}).get(text))), None)
    if hel is None:                     # originalet borta: inget gissas
        return re.sub(r"[^\s░]+", lambda m: "░" * len(m[0]), text)
    en = tr(hel)
    traffar = list(re.finditer(r"\S+", en))
    bara = [m[0].strip(".,:;()?!").upper() for m in traffar]
    n = len(hel.split(" "))
    borta: set[int] = set()
    svenska = hel.split(" ")
    for i, (w, o) in enumerate(zip(text.split(" "), svenska)):
        if w == o:
            continue
        for d in o.split("\n"):
            borta.update(_samma_ord(d.strip(".,:;()?!").upper(), bara, i / n, borta,
                                    svenska[i + 1].strip(".,:;()?!") if i + 1 < n else ""))
    if not borta and traffar:           # bara småord utan motsvarighet: något ska ändå märkas av bruset
        i = next(i for i, (w, o) in enumerate(zip(text.split(" "), hel.split(" "))) if w != o)
        kvar = [j for j, w in enumerate(bara) if not any(c.isdigit() for c in w)] or [0]
        borta.add(min(kvar, key=lambda j: abs(j / len(bara) - i / n)))
    for j in sorted(borta, reverse=True):
        m = traffar[j]
        en = en[:m.start()] + "░" * len(m[0]) + en[m.end():]
    return en


def _samma_ord(svenskt: str, engelska: list[str], lage: float, tagna: set[int], nasta: str = "") -> tuple[int, ...]:
    """Platserna där det svenska ordet står i den engelska texten, närmast samma läge i meningen (0–1).
    `nasta`: ordet efter, för det som heter olika före olika ord ("till ankars" är "at anchor")."""
    from .telegramord import HELA, ORD as PAR, engelska as slag
    if not svenskt:
        return ()
    prov = [((svenskt,), True), *((alt, False) for alt in PAR.get(f"{svenskt} {nasta}".lower()) or slag(svenskt) or ())]
    if not any(c.isalpha() for c in svenskt):
        prov = prov[:1]
        prov.append(((tr(svenskt),), True))                      # decimalkommat
    for alt, exakt in prov:
        platser = [j for j in range(len(engelska) - len(alt) + 1)
                   if not tagna & set(range(j, j + len(alt)))
                   and all(engelska[j + k] == a if exakt or a in HELA else engelska[j + k].startswith(a) for k, a in enumerate(alt))]
        if platser:
            j = min(platser, key=lambda j: abs(j / len(engelska) - lage))
            return tuple(range(j, j + len(alt)))
    return ()


class Tolk:
    """En plats som valt engelska: händelserna och vyerna på väg till klienten (`vard`: platsens `GameHost`). Spelets egna
    objekt ändras aldrig."""

    def __init__(self, vard: Any = None) -> None:
        self.vard = vard

    def _citat(self, text: str, som: Callable[[str], str] = str) -> str | None:
        """En rapport som en annan text citerar (`som`: så som den förkortas), på engelska; None om den är borta."""
        r = next((r for r in reversed(getattr(self.vard, "citerbara", ())) if som(r.text) == text), None)
        if r is None:
            return None if saknas(text) else tr(text)
        en = dataclasses.replace(r, data=self._skalen(r.data))
        formulera(en)
        return som(en.text)

    def _skalen(self, data: dict[str, Any]) -> dict[str, Any]:
        """Starpoms skäl (`reasons`): ett larm där är en citerad rapport, också när rapporten själv citeras i slutrapporten."""
        if not (skal := data.get("reasons")):
            return data
        return {**data, "reasons": [
            {**d, "text": self._citat(d["text"]) or "see the log."} if d.get("kind") == "alarm" else d for d in skal]}

    def text(self, text: str) -> str:
        """Ett helt telegram, som i rapporten om det (`formulera`)."""
        return tr(text)

    def event(self, e: Any) -> Any:
        from .. import phrases
        from ..events import GameEnded, ReportDelivered
        if isinstance(e, GameEnded):
            return dataclasses.replace(e, summary=self._slut(e.summary))
        if not isinstance(e, ReportDelivered):
            return e
        r = dataclasses.replace(e.report)
        text = r.data.get("text")
        if isinstance(text, str) and "░" in text and self.vard is not None:
            r.data = {**r.data, "text": _stympat(text, self.vard.game)}
        if r.type == "order.suggestion_repeat":             # `förslag`: det väntande förslaget är en citerad rapport
            r.data = {**r.data, "text": self._citat(text) or "see the log."}
        r.data = self._skalen(r.data)
        phrases.render(r, None, lang="en")
        return dataclasses.replace(e, report=r)

    def _lapp(self, text: str, skal: dict[str, Any] | None) -> str:
        """En lapp på kaptenens skrivbord: ur skälet när starpom ringde, annars ordboken."""
        from .fras_befal import reason_text
        if skal is None:
            return "See the log." if saknas(text) else tr(text)
        return reason_text({**skal, "text": self._citat(skal["text"]) or "see the log."} if skal["kind"] == "alarm" else skal)

    def _slut(self, s: dict[str, Any]) -> dict[str, Any]:
        """Slutrapportens händelser är besättningens rader; allt annat i den har klientens ordbok. En rad från före en
        omstart av servern finns inte kvar att formulera om, och står då inte med."""
        from ..logbook import _short
        if not (session := s.get("session")) or "events" not in session:
            return s
        rader = [(k, en) for k, t in session["events"] if (en := self._citat(t, _short))]
        return {**s, "session": {**session, "events": rader}}

    def vyer(self, vyer: dict[str, Any]) -> dict[str, Any]:
        """Det två vyer har av en rapports fria text (allt annat i vyerna är ord, som klientens ordbok har): förslaget
        starpom frågar om (telefonen, hytten), lapparna på skrivbordet och vakthavandes kallelse, ur samma data som de svenska."""
        from .fras_befal import suggestion_why
        status, rum = vyer.get("status"), vyer.get("rooms")
        stationer = self.vard.game.stations
        if getattr(status, "decision_why", None):
            varfor = next((a.get("why") for st in stationer if (a := getattr(st, "asking", None))), None)
            status = dataclasses.replace(status, decision_why=suggestion_why(varfor))
        if getattr(status, "notes", None):
            data = {t: d for st in stationer for t, d in getattr(st, "note_data", ())}
            status = dataclasses.replace(status, notes=tuple((kl, self._lapp(t, data.get(t))) for kl, t in status.notes))
        if getattr(rum, "call", None):
            data = next((d for st in stationer if (d := getattr(st, "call_data", None))), None)
            if data:
                rum = dataclasses.replace(rum, call=fraser()["off.call_room"](data))
        return {**vyer, "status": status, "rooms": rum}
