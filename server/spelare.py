"""Spelaren i världen (planens M5.2): en anonym nyckel, ingen inloggning och inga personuppgifter.

Nyckeln är 128 slumpade bitar (`new_key`) som servern ger i hälsningen första gången och webbläsaren sparar i
`localStorage` (`web/client/src/anslutning.ts`, `k114.spelare`). Båten hör till nyckeln: den som kommer tillbaka med
den får samma båt, och ingen annan får den (`server/omrade.py`, `Area.enter`).

Servern sparar aldrig själva nyckeln, bara dess SHA-256 (`owner`): en sparfil som kommer ut räcker inte för att ta
någons båt. Ingen adress, inget namn och ingen tid utöver när båten senast hade sin kapten (`seen`) står bredvid.
"""
from __future__ import annotations

import hashlib
import re
import secrets

KEY_BYTES = 16
# det `secrets.token_urlsafe(16)` ger (22 tecken), med marginal; allt annat är ingen nyckel och ger en ny
_KEY = re.compile(r"[A-Za-z0-9_-]{16,64}")


def new_key() -> str:
    return secrets.token_urlsafe(KEY_BYTES)


def valid_key(key: object) -> str | None:
    """Nyckeln om den ser ut som en, annars None (klienten får då en ny)."""
    return key if isinstance(key, str) and _KEY.fullmatch(key) else None


def owner(key: str) -> str:
    """Det som sparas om nyckeln: dess SHA-256, aldrig nyckeln själv."""
    return hashlib.sha256(key.encode()).hexdigest()
