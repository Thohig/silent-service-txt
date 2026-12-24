"""Vad en fras läser ur `data` och vilken text den bär, ur bytekoden: så jämförs den svenska och den engelska frasen
utan att varje gren behöver spelas (tests/test_engelska.py).

    uv run python tests/engelska_falt.py sim/stations/trim.py …     # det som saknas eller skiljer för modulernas fraser
"""
from __future__ import annotations

import dis
import re
import sys
import types
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SVENSKA_TECKEN = re.compile("[åäöÅÄÖ]")
# Svenska ord utan å, ä, ö som inte finns på engelska (hela ord, gemener eller versal först)
SVENSKA_ORD = re.compile(
    r"\b(?:och|inte|kapten|kaptenen|vi|det|den|som|med|till|av|knop|meter|sjömil|kurs|djup|fart|inget|ingen|ett|jag|ni|"
    r"minuter|skrovet|torped|torpeder|ubåten|kontakt|avstånd|staben|babord|styrbord|nu|igen|eller|fartyg|jagare|"
    r"skiktet|botten|ordern|efter|mot|ur|oss|har|ska|kan|inom|ligger|under\s+oss|spaning|lyssnar)\b", re.I)


def _kod(f) -> list[types.CodeType]:
    ut, kvar = [], [f.__code__]
    while kvar:
        c = kvar.pop()
        ut.append(c)
        kvar += [k for k in c.co_consts if isinstance(k, types.CodeType)]
    return ut


def _funktioner(f) -> list:
    """Frasen och spelets egna funktioner den anropar (hjälpen i samma eller andra moduler), rekursivt."""
    sett, kvar, ut = set(), [f], []
    while kvar:
        g = kvar.pop()
        if id(g) in sett:
            continue
        sett.add(id(g))
        ut.append(g)
        for c in _kod(g):
            for n in c.co_names:
                v = g.__globals__.get(n)
                if isinstance(v, types.FunctionType) and v.__module__.startswith("sim.") \
                        and v.__module__ not in ("sim.en", "sim.en.ordbok", "sim.russian", "sim.fmt", "sim.en.tal", "sim.geo"):
                    kvar.append(v)
                elif isinstance(v, dict):
                    kvar += [x for x in v.values() if isinstance(x, types.FunctionType)]
    return ut


@lru_cache(maxsize=None)
def falt(f) -> frozenset[str]:
    """Nycklarna frasen läser: `d["x"]`, `d.get("x")` och `"x" in d`."""
    ut: set[str] = set()
    for g in _funktioner(f):
        for c in _kod(g):
            i = [x for x in dis.get_instructions(c) if x.opname not in ("CACHE", "EXTENDED_ARG")]
            for a, b in zip(i, i[1:]):
                if a.opname == "LOAD_CONST" and isinstance(a.argval, str) and b.opname == "BINARY_SUBSCR":
                    ut.add(a.argval)
                if a.opname == "LOAD_ATTR" and a.argval == "get" and b.opname == "LOAD_CONST" and isinstance(b.argval, str):
                    ut.add(b.argval)
            for a, b, e in zip(i, i[1:], i[2:]):
                if a.opname == "LOAD_CONST" and isinstance(a.argval, str) and e.opname == "CONTAINS_OP":
                    ut.add(a.argval)
    return frozenset(ut)


def texter(f) -> list[str]:
    """Textkonstanterna som kan nå spelaren: inte det som jämförs eller slås upp med."""
    ut = []
    for g in _funktioner(f):
        if not g.__module__.startswith("sim.en"):
            continue
        for c in _kod(g):
            i = [x for x in dis.get_instructions(c) if x.opname not in ("CACHE", "EXTENDED_ARG")]
            for a, b in zip(i, i[1:] + [None]):
                if a.opname in ("LOAD_CONST", "RETURN_CONST") and isinstance(a.argval, str) and a.argval != g.__doc__ \
                        and not (b and b.opname in ("COMPARE_OP", "CONTAINS_OP", "BINARY_SUBSCR", "KW_NAMES")):
                    ut.append(a.argval)
            for n in c.co_names:        # små tabeller i modulen: bara värdena
                v = g.__globals__.get(n)
                if isinstance(v, dict) and n.upper() == n:
                    ut += [x for y in v.values() for x in (y if isinstance(y, (list, tuple)) else (y,)) if isinstance(x, str)]
    return ut


def svenska(text: str) -> bool:
    return bool(SVENSKA_TECKEN.search(text) or SVENSKA_ORD.search(text))


def main(argv: list[str]) -> int:
    import inspect

    import sim.game  # noqa: F401  (stationerna registrerar sina fraser)
    from sim import en, phrases
    vagar = {str((ROOT / a).resolve()) for a in argv}
    n = 0
    for typ, sv in sorted(phrases.PHRASES.items()):
        if vagar and inspect.getsourcefile(sv) not in vagar:
            continue
        e = en.fraser().get(typ)
        if e is None:
            print(f"SAKNAS   {typ}")
        elif falt(e) != falt(sv):
            print(f"FÄLTEN   {typ}: tappat {sorted(falt(sv) - falt(e))}, extra {sorted(falt(e) - falt(sv))}")
        elif s := [t for t in texter(e) if svenska(t)]:
            print(f"SVENSKA  {typ}: {s}")
        else:
            continue
        n += 1
    print(f"{n} att göra")
    return 1 if n else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
