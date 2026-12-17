"""Tråden: det spelet skickar till ett gränssnitt (ögonblicksbilder, vyer, rapporter, händelser) som
JSON och tillbaka till samma objekt.

Formen är vanlig JSON med märkta objekt: en dataklass blir {"__c": "modul:Klass", "f": {...}}, en
uppräkning {"__e": ..., "v": ...}, en tupel {"__t": [...]}, en frozenset {"__fs": [...]} och en dict
med nycklar som inte är text {"__d": [[k, v], ...]}. Bara klasser i `sim` läses tillbaka, så att en
meddelandetext aldrig kan skapa något annat (`decode`). Ingen `pickle`: formen ska gå att läsa i en
webbläsare och inte bindas till Pythons inre.
"""
from __future__ import annotations

import dataclasses
import importlib
import json
from enum import Enum
from typing import Any

import numpy as np

ALLOWED_PREFIX = "sim."


def encode(o: Any) -> Any:
    """Ett objekt som JSON-värde (dict, list, str, tal, bool, None)."""
    if o is None or isinstance(o, (bool, str)):
        return o
    if isinstance(o, Enum):
        return {"__e": _name(type(o)), "v": encode(o.value)}
    if isinstance(o, np.generic):
        return encode(o.item())
    if isinstance(o, (int, float)):
        return o
    if isinstance(o, tuple):
        return {"__t": [encode(v) for v in o]}
    if isinstance(o, list):
        return [encode(v) for v in o]
    if isinstance(o, (frozenset, set)):
        return {"__fs" if isinstance(o, frozenset) else "__s": [encode(v) for v in o]}
    if isinstance(o, dict):
        if all(isinstance(k, str) and not k.startswith("__") for k in o):
            return {k: encode(v) for k, v in o.items()}
        return {"__d": [[encode(k), encode(v)] for k, v in o.items()]}
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return {"__c": _name(type(o)),
                "f": {f.name: encode(getattr(o, f.name)) for f in dataclasses.fields(o)}}
    raise TypeError(f"kan inte skickas: {type(o).__qualname__}")


def decode(v: Any) -> Any:
    """Tillbaka från `encode`."""
    if isinstance(v, list):
        return [decode(x) for x in v]
    if not isinstance(v, dict):
        return v
    if "__c" in v:
        cls = _resolve(v["__c"])
        if not dataclasses.is_dataclass(cls):
            raise TypeError(f"inte en dataklass: {v['__c']}")
        obj = object.__new__(cls)
        for name, x in v["f"].items():
            object.__setattr__(obj, name, decode(x))     # också frysta och fält utan init
        return obj
    if "__e" in v:
        cls = _resolve(v["__e"])
        if not (isinstance(cls, type) and issubclass(cls, Enum)):
            raise TypeError(f"inte en uppräkning: {v['__e']}")
        return cls(decode(v["v"]))
    if "__t" in v:
        return tuple(decode(x) for x in v["__t"])
    if "__fs" in v:
        return frozenset(decode(x) for x in v["__fs"])
    if "__s" in v:
        return {decode(x) for x in v["__s"]}
    if "__d" in v:
        return {decode(k): decode(x) for k, x in v["__d"]}
    return {k: decode(x) for k, x in v.items()}


def dumps(o: Any) -> str:
    return json.dumps(encode(o), ensure_ascii=False, separators=(",", ":"))


def loads(s: str) -> Any:
    return decode(json.loads(s))


def _name(cls: type) -> str:
    return f"{cls.__module__}:{cls.__qualname__}"


def _resolve(name: str) -> Any:
    module, _, qual = name.partition(":")
    if not module.startswith(ALLOWED_PREFIX):
        raise TypeError(f"okänd klass i meddelandet: {name}")
    obj: Any = importlib.import_module(module)
    for part in qual.split("."):
        obj = getattr(obj, part)
    return obj
