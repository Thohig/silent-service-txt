"""Spelaren i världen (planens M5.2): en anonym nyckel, ingen inloggning och inga personuppgifter.

Nyckeln är 128 slumpade bitar som webbläsaren själv skapar och sparar i `localStorage` innan den första gången går in
(`web/client/src/anslutning.ts`, `iOmradet`, `k114.spelare`, en nyckel per server), och skickar sedan varje gång
(`{"op": "enter", "area": …, "player": …}`). Båten hör till nyckeln: den som kommer tillbaka med den får samma båt, och
ingen annan får den (`server/omrade.py`, `Area.enter`). Servern skapar aldrig nyckeln: en båt som gavs till en nyckel
som aldrig nådde webbläsaren (en gammal sida, en stängd flik) vore bunden för gott. Utan nyckel: `NO_KEY`.

Servern sparar aldrig själva nyckeln, bara dess SHA-256 (`owner`): en sparfil som kommer ut räcker inte för att ta
någons båt. Ingen adress, inget namn och ingen tid utöver när båten senast hade sin kapten (`seen`) står bredvid.
"""
from __future__ import annotations

import hashlib
import re
import secrets

KEY_BYTES = 16                  # klientens `nySpelarNyckel`: 22 tecken base64url
# det 16 slumpade byte i base64url ger (22 tecken), med marginal; allt annat är ingen nyckel
_KEY = re.compile(r"[A-Za-z0-9_-]{16,64}")
NO_KEY = "ingen spelarnyckel: ladda om sidan"     # en sida som inte skapar nyckeln själv (före rättelsen av 5.2)


def new_key() -> str:
    """En nyckel som klienten skulle skapa (testerna och verktygen); servern ger aldrig ut en."""
    return secrets.token_urlsafe(KEY_BYTES)


def valid_key(key: object) -> str | None:
    """Nyckeln om den ser ut som en, annars None (då går ingen in: `NO_KEY`)."""
    return key if isinstance(key, str) and _KEY.fullmatch(key) else None


def owner(key: str) -> str:
    """Det som sparas om nyckeln: dess SHA-256, aldrig nyckeln själv."""
    return hashlib.sha256(key.encode()).hexdigest()
