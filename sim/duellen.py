"""Vilken ubåt staben söker i Norska havets dueller (9.6), och när en rapport om den duger.

En fråga med ett svar: radion ombord (när ska rapporten föreslås?) och staben (`norska.py`, är uppdraget löst?) läser samma
funktion, på samma uppgifter: klassningen och läget som står i rapporten, och platsen i ordern. Aldrig sanningen."""
from __future__ import annotations

from .geo import distance

TAIL = "svansen"                # skuggaren akterut ska skakas av
DUEL = "duell"                  # den amerikanska ubåten i en ruta
EXERCISE = "övningsduell"       # en annan spelares båt, med övningstorpeder
DUELS = frozenset({DUEL, EXERCISE})
QUARRY_NM = 10.0                # den amerikanska så nära platsen i ordern: rutan är ± 4 nm, och har den hört oss följer den efter
OUR_CLASS = "Projekt 627"
NUCLEAR = "ubåt, atomdriven"
LIKELY = "trolig ubåt"
KEPT_S = 2 * 3600               # så gammalt får fyndet vara när det rapporteras: jagarna driver oss ofta ned i en timme emellan


def is_quarry(kind: str, classification: str, x: float, y: float, place: tuple[float, float]) -> bool:
    """Är kontakten den vi söker, så långt ljudet säger, och nära platsen i ordern? Den amerikanska kräver sonars sista steg: "trolig
    ubåt" kan vara vems som helst. I övningen räcker det, där båda ska mötas: är det fel ubåt säger staben det."""
    if distance(x, y, *place) > QUARRY_NM:
        return False
    if kind == EXERCISE:
        return OUR_CLASS in classification or classification == LIKELY
    return NUCLEAR in classification and "sovjetisk" not in classification


def may_be_rival(classification: str) -> bool:
    """Kan kontakten vara en av våra ubåtar, som båten i övningen? Allt som är eller kan vara en ubåt, utom en främmande."""
    from .knowledge import foreign_submarine
    return ("ubåt" in classification or "undervattens" in classification) and not foreign_submarine(classification)


def awaits_answer(order_tasks: frozenset[str], contacts) -> bool:
    """Svarar staben genast på rapporten? När den bär en ubåt och ordern är en duell, eller ett fartyg och ordern är det första
    uppdraget (FU1)."""
    return "första" in order_tasks and bool(contacts) or bool(order_tasks & DUELS) and any("ubåt" in c.classification for c in contacts)
