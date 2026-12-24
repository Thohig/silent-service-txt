"""Kaptenernas egna ord i ett sparat hav (SP1, docs/SERVER.md § 3): `strip` stryker dem ur JSON-texten (`Sea.state_text`) utan att
läsa in havet, för arkivet och de gamla kopiorna (`server/sparande.py`).

Ett hav som sparas nu har inga: spelet minns en order utan dem (`Game.own_words`), och en rapport som väntar på leverans sparas
utan citatet (`reports.without_quote`). Filer från före det har dem i det besättningen minns: förslagen som getts, frågan som
väntar på svar, telefonordern till starpom och hans lapp om den, den senaste `kurs mot` och rapporterna i kön.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Callable

from .orders import UNREADABLE, CommandRegistry, Unknown, split_orders
from .reports import text_without_orders, without_phone_order, without_quote

# Ett citationstecken efter ett omvänt snedstreck står inne i en sträng: aldrig ett fält
_FIELD = re.compile(r'(?<!\\)"(suggested_at|phone_orders|question|suggestion|ordered|notes|note_data)":'
                    r'|\{"c":"sim\.(?:reports:Report|stations\.navigation\.common:SteerTo)",')
_PLACES = re.compile(r'(?<!\\)"waypoints":(?=\{)')
_read = json.JSONDecoder().raw_decode


@lru_cache(maxsize=1)
def _registry() -> CommandRegistry:
    from .game import build_registry
    from .stations import DEFAULT_STATIONS
    return build_registry(DEFAULT_STATIONS)


def strip(text: str) -> tuple[str, int]:
    """Havets JSON-text utan kaptenernas egna ord, och hur många ställen som ändrades. Platserna som någon båt i havet känner
    står kvar: dem har besättningen sagt."""
    known = {"banken", UNREADABLE}
    for m in _PLACES.finditer(text):
        known |= {name.lower() for name in _read(text, m.end())[0]}

    @lru_cache(maxsize=None)
    def clean(order: str) -> str:
        if any(isinstance(o := _registry().parse(p), Unknown) and not o.reason for p in split_orders(order)):
            return order                        # ingen order: ett annat fält med samma namn
        return _registry().own_words(order, lambda name: name if name in known else UNREADABLE)

    out, at, n = [], 0, 0
    for m in _FIELD.finditer(text):
        if m.start() < at:                      # inne i det som nyss lästes
            continue
        start = m.end() if m[1] else m.start()
        try:
            old, end = _read(text, start)
        except ValueError:
            continue
        new = _field(m[1], old, clean) if m[1] else _object(old, clean)
        if new != old:
            out += [text[at:start], json.dumps(new, separators=(",", ":"))]
            at, n = end, n + 1
    return "".join([*out, text[at:]]) if n else text, n


def _field(key: str, v: Any, clean: Callable[[str], str]) -> Any:
    """Ett fält i spelet, i starpom eller i ett samtal: formen är sparfilens (`sim/state.py`, en tuple är `{"$t": […]}`)."""
    if key == "ordered":
        return clean(v) if isinstance(v, str) else v
    if not isinstance(v, dict):
        return v
    row = v.get("$t")
    if key == "notes":                          # lapparna på skrivbordet: (tiden, texten)
        return {"$t": [{"$t": [x["$t"][0], without_phone_order(x["$t"][1], clean)]} for x in row]} if row else v
    if key == "note_data":                      # samma lappar: (texten, skälet), som engelskan formulerar om
        return {"$t": [{"$t": [without_phone_order(x["$t"][0], clean), _calls(x["$t"][1], clean)]} for x in row]} if row else v
    if key == "suggested_at":
        new: dict[str, Any] = {}
        for order, t in v.items():
            order = order if order.startswith("$") else clean(order)
            new[order] = max(t, new.get(order, t)) if isinstance(t, int) else t
        return new
    if key == "phone_orders":
        return {slot: {"$t": [x["$t"][0], clean(x["$t"][1])]} if isinstance(x, dict) and "$t" in x else x for slot, x in v.items()}
    if row is None or not isinstance(row[0], str):
        return v
    if key == "question":
        return {"$t": [clean(row[0]), *row[1:]]}
    return {"$t": [clean(row[0]), row[1].replace(row[0], clean(row[0])), *row[2:]]}


def _object(o: dict, clean: Callable[[str], str]) -> dict:
    s = o.get("s")
    if not isinstance(s, dict):
        return o
    if o["c"].endswith(":SteerTo"):
        name = s.get("name")
        return {**o, "s": {**s, "name": ""}} if name and clean(f"kurs mot {name}") != f"kurs mot {name}" else o
    if not isinstance(s.get("data"), dict):
        return o
    s = without_quote(s)
    data = _calls(s["data"], clean)
    if s.get("type") == "order.did_you_mean":
        data = {**data, "order": clean(data["order"])}
    return {**o, "s": {**s, "data": data, "text": text_without_orders(s, clean)}}


def _calls(v: Any, clean: Callable[[str], str]) -> Any:
    """Rapportens data med kaptenens order i starpoms samtal."""
    if isinstance(v, dict):
        return {k: clean(x) if k == "ordered" and isinstance(x, str) else _calls(x, clean) for k, x in v.items()}
    return [_calls(x, clean) for x in v] if isinstance(v, list) else v
