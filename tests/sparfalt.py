"""Fälten i klasserna som kan stå i en sparfil (ST1): vilka som en äldre fil måste ha haft med.

    uv run python tests/sparfalt.py       # för in helt nya klasser i tests/sparfalt.json och stryk det som inte längre gäller

En sparfil bär fälten som de var. Ett fält som kom till senare finns inte i objekten ur en äldre fil, om det inte har
- ett värde i klassen (`tagit: int = 0` direkt i klassen, också en mixins värde i stationen som använder den),
- ett standardvärde i en dataklass (`sim.state._defaults`),
- `SAVE_SKIP`, eller
- en migrering (`sim.state.MIGRATIONS`), och då står det under `migrerade` i listan med versionen som ger det.

Listan `klasser` har fälten utan något av detta, i den klass som sätter dem: sådana som alla sparfiler redan har. Ett nytt fält i
en klass som finns i listan ska alltså få ett av de fyra, också när det kommer med en ny mixin eller basklass. Skriptet för aldrig
in det: då vore vakten borta. Ett fält som klassen redan har genom en basklass i listan är inte nytt.

En station kan också lägga till ett namn i filen som aldrig är ett fält (`SonarRoom.save_state`, ljuden packade). Det är inte nytt i
objektet, men en äldre fil saknar det: `load_state` ska ta bort det med ett standardvärde, `state.pop("namn", …)` (`packed`).

Fälten läses ur källan: tilldelningarna till `self` i klassens metoder, och dataklassernas fält. Det som sätts utifrån
(`batens_sak.fält = …`, `setattr`) syns inte där; `test_sparfalt.py` jämför därför också med ett sparat hav, och
`kalibrering/sparprov.py` läser den utlagda versionens filer.
"""
from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import json
import pkgutil
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = Path(__file__).with_suffix(".json")
sys.path.insert(0, str(ROOT))

import sim  # noqa: E402

# det här sparas aldrig: nätet och platserna, sparandet självt, engelskan (görs vid gränsen) och sanningsloggen
UNSAVED = ("sim.en", "sim.net", "sim.protocol", "sim.remote", "sim.state", "sim.truthlog", "sim.wire")


def _own(body: ast.ClassDef) -> set[str]:
    """Det klassens metoder tilldelar `self`, vad det än heter, också med `object.__setattr__(self, "x", …)`."""
    out: set[str] = set()
    for f in body.body:
        if not isinstance(f, ast.FunctionDef) or not f.args.args or \
                any(isinstance(d, ast.Name) and d.id in ("staticmethod", "classmethod") for d in f.decorator_list):
            continue
        me = f.args.args[0].arg
        for n in ast.walk(f):
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id == me:
                out.add(n.attr)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "__setattr__" and len(n.args) == 3 \
                    and isinstance(n.args[0], ast.Name) and n.args[0].id == me and isinstance(n.args[1], ast.Constant):
                out.add(n.args[1].value)
    return out


def classes() -> dict[str, tuple[type, set[str]]]:
    """Klasserna på modulnivå (och i andra klasser) i `sim/` som kan sparas, med det deras egna metoder tilldelar."""
    out: dict[str, tuple[type, set[str]]] = {}

    def walk(module, owner, node, qual: str) -> None:
        for c in node.body:
            if isinstance(c, ast.ClassDef):
                cls = getattr(owner, c.name)
                out[f"{module.__name__}:{qual}{c.name}"] = cls, _own(c)
                walk(module, cls, c, f"{qual}{c.name}.")

    for m in pkgutil.walk_packages(sim.__path__, "sim."):
        if not any(m.name == u or m.name.startswith(u + ".") for u in UNSAVED):
            module = importlib.import_module(m.name)
            walk(module, module, ast.parse(Path(module.__file__).read_text(encoding="utf-8")), "")
    return out


def _method(cls: type, name: str) -> ast.AST:
    f = cls.__dict__.get(name)
    return ast.parse(textwrap.dedent(inspect.getsource(f)) if f is not None else "")


def written(cls: type) -> set[str]:
    """Namnen som klassens egen `save_state` själv skriver i filen, utöver fälten den får av `super()`."""
    return {k.value for n in ast.walk(_method(cls, "save_state")) if isinstance(n, ast.Dict)
            and any(x is None and "save_state" in ast.dump(v) for x, v in zip(n.keys, n.values))
            for k in n.keys if isinstance(k, ast.Constant)}


def packed(cls: type) -> set[str]:
    """De av dem som klassens egen `load_state` tar bort ur filens fält med ett standardvärde: de blir aldrig fält, och får fattas."""
    popped = {n.args[0].value for n in ast.walk(_method(cls, "load_state")) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr == "pop" and len(n.args) == 2 and isinstance(n.args[0], ast.Constant)}
    return written(cls) & popped


def bare(cls: type, name: str) -> bool:
    """Saknas fältet i ett objekt av klassen ur en fil som inte har det?"""
    for k in cls.__mro__:
        if name in k.__dict__.get("SAVE_SKIP", ()):
            return False
    f = getattr(cls, "__dataclass_fields__", {}).get(name)
    own_form = hasattr(cls, "_load_state")              # då fyller inte `_defaults` i något: bara klassens värde räknas
    if f is not None and not own_form and (f.default, f.default_factory) != (dataclasses.MISSING, dataclasses.MISSING):
        return False
    owner = next((k for k in cls.__mro__ if name in k.__dict__), None)
    return owner is None or name in owner.__dict__.get("__slots__", ())


def bearers(found: dict[str, tuple[type, set[str]]], cls: type) -> list[type]:
    """Klasserna vars objekt får fälten som `cls` sätter: den själv och arvingarna."""
    heirs = [c for c, _ in found.values() if cls in c.__mro__[1:]]
    # en mixin står aldrig själv i en fil: värdet får stå i klasserna som använder den
    return heirs if heirs and "Mixin" in cls.__name__ else [cls, *heirs]


def needed() -> dict[str, set[str]]:
    """Klass → fälten som en sparfil måste ha, i den klass som sätter dem."""
    found = classes()
    out: dict[str, set[str]] = {}
    for tag, (cls, own) in found.items():
        names = own | {f.name for f in getattr(cls, "__dataclass_fields__", {}).values()
                       if f._field_type is dataclasses._FIELD and f.name in cls.__dict__.get("__annotations__", {})}
        if issubclass(cls, tuple) and hasattr(cls, "_fields"):
            out[tag] = set(cls._fields) - set(cls._field_defaults)
            continue
        out[tag] = {n for n in names if any(bare(c, n) for c in bearers(found, cls))}
    return out


def lacking(now: dict[str, set[str]], known: dict[str, set[str]], given: dict[str, set[str]]) -> dict[str, set[str]]:
    """Klass → fälten som äldre filer saknar: någon klass i listan (`known`) får fältet men har det inte i `given`, inte heller
    genom en basklass. En ny klass som ingen i listan ärver har inga sådana."""
    found = classes()
    tags = {cls: tag for tag, (cls, _) in found.items()}
    out = {}
    for tag, names in now.items():
        cls = found[tag][0]
        old = [c for c in bearers(found, cls) if tags[c] in known] if names - given.get(tag, set()) else []
        # en tupels fält ser alltid ut att ha ett värde i klassen
        out[tag] = {n for n in names for c in old if (issubclass(c, tuple) or bare(c, n))
                    and not any(n in given.get(tags.get(k), ()) for k in c.__mro__)}
    return out


def read() -> dict:
    d = json.loads(FILE.read_text(encoding="utf-8"))
    return {"klasser": {k: set(v.split()) for k, v in d["klasser"].items()}, "migrerade": d["migrerade"]}


def write(listed: dict) -> None:
    text = {"klasser": {k: " ".join(sorted(v)) for k, v in sorted(listed["klasser"].items())},
            "migrerade": dict(sorted(listed["migrerade"].items()))}
    FILE.write_text(json.dumps(text, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def problems(now: dict[str, set[str]], listed: dict, version: int, migrations: dict) -> list[str]:
    """Det som gör att en äldre sparfil inte går att läsa rätt, eller att listan inte stämmer."""
    known, moved, out = listed["klasser"], listed["migrerade"], []
    given = {t: known.get(t, set()) | {f.rpartition(".")[2] for f in moved if f.rpartition(".")[0] == t} for t in now}
    new = lacking(now, known, given)
    for tag in sorted(known.keys() - now.keys()):
        out.append(f"{tag}: klassen är borta eller har bytt namn. En äldre sparfil som har den går inte att läsa: gör en migrering, "
                   "och stryk den sedan med tests/sparfalt.py")
    for tag in sorted(now.keys() - known.keys()):
        out.append(f"{tag}: ny klass, för in den med tests/sparfalt.py")
    for tag in sorted(now):
        for name in sorted(new[tag]):
            out.append(f"{tag}.{name}: nytt fält som saknas i äldre sparfiler. Ge det ett värde i klassen, eller en migrering "
                       "och en rad under migrerade i tests/sparfalt.json")
        for name in sorted(known.get(tag, set()) - now[tag]):
            out.append(f"{tag}.{name}: fältet är borta eller har fått ett standardvärde, stryk det med tests/sparfalt.py")
    for field, v in sorted(moved.items()):
        tag, _, name = field.rpartition(".")
        if name not in now.get(tag, ()):
            out.append(f"{field}: står under migrerade men behövs inte längre, stryk det med tests/sparfalt.py")
        elif not 1 < v <= version or f'"{name}"' not in inspect.getsource(migrations[v - 1]):
            out.append(f"{field}: migreringen till version {v} nämner inte fältet")
    return out


def main() -> int:
    from sim.state import FORMAT_VERSION, MIGRATIONS
    now, listed = needed(), read() if FILE.exists() else {"klasser": {}, "migrerade": {}}
    known = listed["klasser"]
    new = lacking(now, known, known)
    write({"klasser": {t: names - new[t] for t, names in now.items()},
           "migrerade": {f: v for f, v in listed["migrerade"].items() if f.rpartition(".")[2] in now.get(f.rpartition(".")[0], ())}})
    for tag in sorted(known.keys() - now.keys()):
        print(f"{tag}: struken. Kan den stå i en äldre sparfil behövs en migrering")
    left = problems(now, read(), FORMAT_VERSION, MIGRATIONS)
    print("\n".join(left) or f"{FILE.name}: {len(now)} klasser")
    return 1 if left else 0


if __name__ == "__main__":
    raise SystemExit(main())
