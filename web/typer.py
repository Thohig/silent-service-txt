"""Webbklientens typer ur spelets dataklasser: det som går över tråden (`sim/wire.py`) som TypeScript.

    uv run python web/typer.py            # skriver web/client/src/kontrakt.ts
    uv run python web/typer.py --kolla    # säger till (kod 1) om filen inte stämmer med dataklasserna

Rötterna är vyerna och händelserna i `sim/protocol.py` (`GameView`, `UI_EVENTS`); allt de når följs. Hur ett
värde ser ut i klienten efter `wire.ts`: en dataklass blir ett objekt med fälten och `_typ` (klassens namn),
en tupel och en mängd blir en lista, en uppräkning blir sitt värde. `tests/test_klientkontrakt.py` vaktar att
filen är aktuell, så att en ändrad dataklass inte tyst bryter klienten.
"""
from __future__ import annotations

import dataclasses
import enum
import importlib
import sys
import types
import typing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "client" / "src" / "kontrakt.ts"

VIEWS = {   # GameView-anropet → dataklassen det ger
    "status": "sim.game:StatusSnapshot",
    "chart": "sim.chart:ChartView",
    "profile": "sim.profile:ProfileView",
    "sonar": "sim.sonar_view:SonarView",
    "systems": "sim.systems:SystemsView",
    "overview": "sim.overview:OverviewView",
    "rooms": "sim.rooms:RoomsView",
    "world_map": "sim.world_map:WorldMapView",
    "telegrams": "sim.telegrammen:Telegram",
    "periscope_picture": "sim.periscope:PeriscopePicture",
    "heard_contacts": "sim.knowledge:HeardContact",
    "report": "sim.reports:Report",
}


def _load(name: str) -> type:
    module, _, qual = name.partition(":")
    obj: typing.Any = importlib.import_module(module)
    for part in qual.split("."):
        obj = getattr(obj, part)
    return obj


def roots() -> list[type]:
    from sim import events, protocol
    return [_load(n) for n in VIEWS.values()] + [getattr(events, n) for n in protocol.UI_EVENTS]


class Contract:
    def __init__(self) -> None:
        self.classes: dict[type, dict[str, typing.Any]] = {}
        self.enums: dict[str, type[enum.Enum]] = {}

    def add(self, cls: type) -> None:
        if cls in self.classes:
            return
        hints = typing.get_type_hints(cls, vars(importlib.import_module(cls.__module__)))
        fields = {f.name: hints[f.name] for f in dataclasses.fields(cls)}
        self.classes[cls] = fields
        for t in fields.values():
            self._follow(t)

    def _follow(self, t: typing.Any) -> None:
        if typing.get_origin(t) is not None:
            for a in typing.get_args(t):
                self._follow(a)
        elif isinstance(t, type) and dataclasses.is_dataclass(t):
            self.add(t)
        elif isinstance(t, type) and issubclass(t, enum.Enum):
            self.enums[t.__qualname__] = t

    def ts(self, t: typing.Any) -> str:
        if t is type(None) or t is None:
            return "null"
        if t is typing.Any or t is object:
            return "unknown"
        if t is bool:
            return "boolean"
        if t in (int, float):
            return "number"
        if t is str:
            return "string"
        if t in (list, tuple, set, frozenset):
            return "unknown[]"
        if t is dict:
            return "Record<string, unknown>"
        origin, args = typing.get_origin(t), typing.get_args(t)
        if origin in (typing.Union, types.UnionType):
            parts = [self.ts(a) for a in args]
            return " | ".join(dict.fromkeys(parts))
        if origin is typing.Literal:
            return " | ".join(repr(a) if not isinstance(a, str) else f'"{a}"' for a in args)
        if origin is tuple:
            if len(args) == 2 and args[1] is Ellipsis:
                return f"{self._arr(args[0])}[]"
            return "[" + ", ".join(self.ts(a) for a in args) + "]"
        if origin in (list, set, frozenset):
            return f"{self._arr(args[0])}[]" if args else "unknown[]"
        if origin is dict:
            return f"Record<string, {self.ts(args[1])}>" if args else "Record<string, unknown>"
        if isinstance(t, type) and dataclasses.is_dataclass(t):
            return t.__qualname__
        if isinstance(t, type) and issubclass(t, enum.Enum):
            return t.__qualname__
        raise TypeError(f"ingen TypeScript-typ för {t!r}")

    def _arr(self, t: typing.Any) -> str:
        s = self.ts(t)
        return f"({s})" if " | " in s else s

    def render(self) -> str:
        names = [c.__qualname__ for c in self.classes]
        dup = {n for n in names if names.count(n) > 1}
        if dup:
            raise ValueError(f"samma klassnamn i två moduler: {sorted(dup)}")
        out = ["// Genererad av web/typer.py ur spelets dataklasser. Ändra inte för hand: kör",
               "// `uv run python web/typer.py` (tests/test_klientkontrakt.py vaktar att den är aktuell).", ""]
        for name, e in sorted(self.enums.items()):
            values = " | ".join(repr(m.value) if not isinstance(m.value, str) else f'"{m.value}"' for m in e)
            out.append(f"export type {name} = {values};")
            members = ", ".join(f"{m.name}: {m.value!r}" for m in e)
            out.append(f"export const {name} = {{ {members} }} as const;")
            out.append("")
        for cls in sorted(self.classes, key=lambda c: c.__qualname__):
            out.append(f"/** {cls.__module__}:{cls.__qualname__} */")
            out.append(f"export interface {cls.__qualname__} {{")
            out.append(f'  _typ: "{cls.__qualname__}";')
            for name, t in self.classes[cls].items():
                out.append(f"  {name}: {self.ts(t)};")
            out.append("}")
            out.append("")
        out.append("/** Klassnamnet på tråden (`modul:Klass`) → `_typ`. */")
        out.append("export const KLASSER: Record<string, string> = {")
        for cls in sorted(self.classes, key=lambda c: c.__qualname__):
            out.append(f'  "{cls.__module__}:{cls.__qualname__}": "{cls.__qualname__}",')
        out.append("};")
        out.append("")
        return "\n".join(out)


def generate() -> str:
    c = Contract()
    for r in roots():
        c.add(r)
    return c.render()


def main() -> int:
    text = generate()
    if "--kolla" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print(f"{OUT.relative_to(ROOT)} stämmer inte med dataklasserna: kör `uv run python web/typer.py`")
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
