"""Att spara världen: ett pågående spel som JSON och tillbaka (`docs/PLAN_VARLDEN_D3.md`, M2).

Formen är en objektgraf i ren JSON, inte `pickle`: varje objekt står en gång i en tabell med sin klass som
namn (`"sim.world:World"`) och sina fält som JSON-värden, och pekare mellan objekten är `{"$r": n}`. Så
överlever den kodändringar: ett omdöpt fält eller en flyttad klass är en migrering av dicten
(`MIGRATIONS`), aldrig ett brott mot ett binärt format, och filen går att läsa och söka i för hand.

    state = save(root)          # {"format": "k114", "version": …, "root": …, "objects": [...]}
    root = load(state)          # samma graf, med samma identiteter (delade objekt är delade)

Värdena:
- `None`, `bool`, `int`, `str` och ändliga `float` som de är; `inf`/`nan` som `{"$f": "inf"}`;
- `list` som lista; `tuple`, `set`, `frozenset`, `deque` och `dict` med andra nycklar än strängar
  (eller nycklar som börjar med `$`) som `{"$t": …}`, `{"$s": …}`, `{"$fs": …}`, `{"$q": …}`, `{"$d": [[k, v], …]}`;
  ordningen är den som gällde när det sparades (dictens och mängdens); `Counter` och `OrderedDict` som `$dc`;
  en lista, dict eller mängd som flera objekt delar står i tabellen (`box`), så att den förblir delad;
- klasser, uppräkningar, funktioner på modulnivå och bundna metoder som namn (`$c`, `$e`, `$fn`, `$bm`);
- `random.Random` med hela sitt tillstånd (`getstate`), numpy-arrayer som bytes i base64 (packade med zlib när det lönar sig), numpys skalärer
  med sin typ (`np.float64` blir inte `float`: talen i rapporterna ska bli desamma);
- objekt på modulnivå i `sim/` (konstanter, `CommandSpec`) som namn (`$g`), så att identiteten består;
- övriga objekt i tabellen: `__dict__` (och `__slots__`).

Krokarna en klass kan ha (allt annat sparas av sig självt, nya fält också):
- `SAVE_SKIP`: fält som inte sparas (härledda, cachar, filer). Som tuple bygger `_after_load()` dem igen;
  som dict (`{"_cache": None}`) börjar fältet om med värdet;
- `_save_state() -> dict` och `_load_state(state)`: klassens egen form (stationerna, `Station.save_state`);
- `_after_load()`: anropas när hela grafen är inläst, i tabellens ordning.

Det som läses in får bara vara klasser och funktioner i `sim/` (och ett fåtal i standardbiblioteket och
numpy, `_ALLOWED`): en sparfil kör aldrig godtycklig kod.
"""
from __future__ import annotations

import base64
import collections
import enum
import functools
import importlib
import math
import random
import sys
import types
import zlib
from typing import Any, Callable

import numpy as np

FORMAT = "k114"
FORMAT_VERSION = 1

# moduler utanför sim/ vars klasser och funktioner får stå i en sparfil
_ALLOWED = {"builtins", "random", "collections", "numpy", "math", "operator", "re"}

# version N → N + 1: en funktion som skriver om dicten (`migrate`)
MIGRATIONS: dict[int, Callable[[dict], dict]] = {}


class StateError(ValueError):
    """Sparfilen går inte att läsa: fel format, för ny version, eller en klass som inte får läsas."""


# ------------------------------------------------------------------ namn
def _tag(obj: Any) -> str:
    """`modul:qualname` för en klass eller funktion."""
    mod = getattr(obj, "__module__", None) or "builtins"
    qual = obj.__qualname__
    if "<locals>" in qual or "<lambda>" in qual:
        raise StateError(f"{qual} i {mod} går inte att spara (lokal funktion eller lambda): "
                         "gör den till en metod eller en funktion på modulnivå")
    return f"{mod}:{qual}"


def _allowed(mod: str) -> bool:
    return mod == "sim" or mod.startswith("sim.") or mod.split(".")[0] in _ALLOWED


def _resolve(tag: str) -> Any:
    mod, _, qual = tag.partition(":")
    if not _allowed(mod):
        raise StateError(f"{tag} får inte läsas ur en sparfil")
    try:
        obj: Any = importlib.import_module(mod)
        for part in qual.split("."):
            obj = getattr(obj, part)
    except (ImportError, AttributeError) as e:
        raise StateError(f"{tag} finns inte (behövs en migrering?)") from e
    return obj


_GLOBALS: dict[int, tuple[str, Any]] = {}
_GLOBALS_FROM = 0        # antalet moduler när registret byggdes (en ny modul i sim/: bygg om)


def _globals() -> dict[int, tuple[str, Any]]:
    """Objekt på modulnivå i `sim/` (instanser av klasser, inte moduler, funktioner eller behållare)."""
    global _GLOBALS, _GLOBALS_FROM
    if len(sys.modules) != _GLOBALS_FROM:
        _GLOBALS, _GLOBALS_FROM = {}, len(sys.modules)
        for name, mod in list(sys.modules.items()):
            if mod is None or not (name == "sim" or name.startswith("sim.")):
                continue
            for attr, v in list(vars(mod).items()):
                if _is_instance(v) and getattr(v, "__module__", None) is not None:
                    _GLOBALS.setdefault(id(v), (f"{name}:{attr}", v))
    return _GLOBALS


_PLAIN = (type(None), bool, int, float, str, list, tuple, dict, set, frozenset, bytes, complex)


def _is_instance(v: Any) -> bool:
    """Ett objekt som hör hemma i tabellen (inte ett värde, en klass, en modul eller en funktion)."""
    return not isinstance(v, (*_PLAIN, type, types.ModuleType, types.FunctionType,
                              types.BuiltinFunctionType, types.MethodType, enum.Enum, np.generic,
                              collections.deque))


# ------------------------------------------------------------------ spara
_DICTS = (collections.Counter, collections.OrderedDict)
_BOXES = (list, dict, set, collections.defaultdict, collections.deque, *_DICTS)


def _children(v: Any):
    """Det ett värde eller objekt pekar på, för genomgången som hittar delade behållare."""
    t = type(v)
    if t in (list, tuple, set, frozenset, collections.deque):
        return v
    if t in (dict, collections.defaultdict, *_DICTS):
        return [*v.keys(), *v.values()]
    if isinstance(v, types.MethodType):
        return (v.__self__,)
    if isinstance(v, (np.ndarray, random.Random)) or not _is_instance(v):
        return ()
    if isinstance(v, tuple):              # namedtuple
        return v
    return (v._save_state() if hasattr(v, "_save_state") else _fields(v)).values()


def _shared_boxes(root: Any, keep: list) -> set[int]:
    """Listor, dictar och mängder som nås från mer än ett ställe: de står i tabellen, så att två objekt
    som delar en lista fortfarande delar den efter inläsningen."""
    seen_objs: set[int] = set()
    boxes: dict[int, int] = {}
    stack = [root]
    while stack:
        v = stack.pop()
        t = type(v)
        if t in _BOXES:
            n = boxes.get(id(v), 0)
            boxes[id(v)] = n + 1
            keep.append(v)
            if n:
                continue
        elif _is_instance(v) or isinstance(v, types.MethodType):
            if id(v) in seen_objs or id(v) in _globals():
                continue
            seen_objs.add(id(v))
            keep.append(v)
        elif t is not tuple and t is not frozenset:
            continue
        stack.extend(_children(v))
    return {k for k, n in boxes.items() if n > 1}


class _Saver:
    def __init__(self) -> None:
        self.ids: dict[int, int] = {}
        self.objs: list[Any] = []
        self.out: list[Any] = []
        self.keep: list[Any] = []     # håller objekten vid liv medan id() används
        self.shared: set[int] = set()

    def ref(self, obj: Any) -> dict:
        n = self.ids.get(id(obj))
        if n is None:
            g = _globals().get(id(obj))
            if g is not None and g[1] is obj:
                return {"$g": g[0]}
            n = self.ids[id(obj)] = len(self.objs)
            self.objs.append(obj)
            self.keep.append(obj)
        return {"$r": n}

    def run(self, root: Any) -> dict:
        self.shared = _shared_boxes(root, self.keep)
        root_enc = self.enc(root)
        i = 0
        while i < len(self.objs):         # bredden först: inga djupa rekursioner längs listor av objekt
            self.out.append(self.obj(self.objs[i]))
            i += 1
        return {"format": FORMAT, "version": FORMAT_VERSION, "root": root_enc, "objects": self.out}

    def obj(self, o: Any) -> dict:
        cls = type(o)
        tag = _tag(cls)
        if cls in _BOXES:
            return {"c": tag, "box": self.enc(o, boxed=False),
                    **({"m": o.maxlen} if cls is collections.deque else {})}
        if isinstance(o, random.Random):
            version, internal, gauss = o.getstate()
            return {"c": tag, "random": [version, list(internal), gauss]}
        if isinstance(o, np.ndarray):
            if o.dtype == object:
                return {"c": tag, "dtype": "object", "shape": list(o.shape),
                        "items": [self.enc(x) for x in o.ravel().tolist()]}
            raw = np.ascontiguousarray(o).tobytes()
            packed = zlib.compress(raw, 6)
            z = len(packed) < 0.9 * len(raw)        # packat när det lönar sig (isens fält, rutnät)
            return {"c": tag, "dtype": o.dtype.str, "shape": list(o.shape), **({"z": True} if z else {}),
                    "b64": base64.b64encode(packed if z else raw).decode("ascii")}
        if not _allowed(cls.__module__.split(":")[0]) or cls.__module__ in ("builtins", "collections") or \
                (not hasattr(o, "__dict__") and not any("__slots__" in k.__dict__ for k in cls.__mro__[:-1])):
            raise StateError(f"{tag} går inte att spara (inbyggd typ utan fält)")
        if hasattr(o, "_save_state"):
            state = o._save_state()
        else:
            state = _fields(o)
        out = {}
        for k, v in state.items():
            try:
                out[k] = self.enc(v)
            except StateError as e:
                raise StateError(f"{cls.__qualname__}.{k}: {e}") from None
        return {"c": tag, "s": out}

    def enc(self, v: Any, boxed: bool = True) -> Any:
        t = type(v)
        if boxed and t in _BOXES and id(v) in self.shared:
            return self.ref(v)
        if v is None or t is bool or t is int or t is str:
            return v
        if t is float:
            return v if math.isfinite(v) else {"$f": repr(v)}
        if isinstance(v, enum.Enum):
            return {"$e": _tag(t), "n": v.name}
        if isinstance(v, np.generic):
            return {"$np": v.dtype.str, "v": self.enc(v.item())}
        if t is list:
            return [self.enc(x) for x in v]
        if t is tuple:
            return {"$t": [self.enc(x) for x in v]}
        if t is dict:
            if all(type(k) is str and not k.startswith("$") for k in v):
                return {k: self.enc(x) for k, x in v.items()}
            return {"$d": [[self.enc(k), self.enc(x)] for k, x in v.items()]}
        if t is collections.defaultdict:
            return {"$dd": self.enc(v.default_factory),
                    "v": [[self.enc(k), self.enc(x)] for k, x in v.items()]}
        if t in _DICTS:
            return {"$dc": _tag(t), "v": [[self.enc(k), self.enc(x)] for k, x in v.items()]}
        if t is set:
            return {"$s": [self.enc(x) for x in v]}
        if t is frozenset:
            return {"$fs": [self.enc(x) for x in v]}
        if t is collections.deque:
            return {"$q": [self.enc(x) for x in v], "m": v.maxlen}
        if isinstance(v, type):
            return {"$c": _tag(v)}
        if isinstance(v, types.MethodType):
            return {"$bm": self.enc(v.__self__), "n": v.__func__.__name__}
        if isinstance(v, (types.FunctionType, types.BuiltinFunctionType)):
            if isinstance(v, types.BuiltinFunctionType) and v.__self__ is not None and \
                    not isinstance(v.__self__, types.ModuleType):
                raise StateError(f"{v!r} går inte att spara (metod på en inbyggd behållare): gör den till "
                                 "en metod i klassen")
            return {"$fn": _tag(v)}
        if isinstance(v, tuple) and hasattr(v, "_fields"):           # namedtuple
            return {"$nt": _tag(t), "v": [self.enc(x) for x in v]}
        if isinstance(v, (bytes, complex)) or isinstance(v, (list, dict, set, tuple, float, int, str)):
            raise StateError(f"{t.__qualname__} går inte att spara som värde")
        return self.ref(v)


def _fields(o: Any) -> dict[str, Any]:
    """Objektets fält: `__dict__` och `__slots__`, utan klassens `SAVE_SKIP` och utan cachar
    (`functools.cached_property`, som räknas igen när de behövs: sjökortets rutnät i Clyde)."""
    skip = set()
    for k in type(o).__mro__:
        skip.update(k.__dict__.get("SAVE_SKIP", ()))
        skip.update(name for name, v in k.__dict__.items() if isinstance(v, functools.cached_property))
    out = {k: v for k, v in getattr(o, "__dict__", {}).items() if k not in skip}
    for k in type(o).__mro__:
        for name in k.__dict__.get("__slots__", ()):
            if name not in ("__dict__", "__weakref__") and name not in skip and hasattr(o, name):
                out[name] = getattr(o, name)
    return out


def save(root: Any) -> dict:
    """Grafen som når från `root`, som en JSON-vänlig dict."""
    return _Saver().run(root)


# ------------------------------------------------------------------ läsa in
class _Loader:
    def __init__(self, state: dict) -> None:
        self.src: list[dict] = state["objects"]
        self.objs: list[Any] = [None] * len(self.src)
        self.filled = [False] * len(self.src)
        self.filling = [False] * len(self.src)
        self.classes: dict[str, Any] = {}

    def cls(self, tag: str) -> Any:
        c = self.classes.get(tag)
        if c is None:
            c = self.classes[tag] = _resolve(tag)
        return c

    def run(self, root_enc: Any) -> Any:
        for i, d in enumerate(self.src):          # skalen först, så att pekarna går att lösa
            cls = self.cls(d["c"])
            if "random" in d:
                r = cls.__new__(cls)
                version, internal, gauss = d["random"]
                r.setstate((version, tuple(internal), gauss))
                self.objs[i], self.filled[i] = r, True
            elif "box" in d:
                self.objs[i] = collections.deque(maxlen=d["m"]) if cls is collections.deque else \
                    collections.defaultdict() if cls is collections.defaultdict else cls()
            elif "dtype" in d:
                if d["dtype"] == "object":
                    self.objs[i] = np.empty(d["shape"], dtype=object)
                else:
                    buf = base64.b64decode(d["b64"])
                    if d.get("z"):
                        buf = zlib.decompress(buf)
                    self.objs[i] = np.frombuffer(buf, dtype=np.dtype(d["dtype"])).reshape(d["shape"]).copy()
                    self.filled[i] = True
            else:
                self.objs[i] = cls.__new__(cls)
        for i in range(len(self.src)):
            self.fill(i)
        root = self.dec(root_enc)
        for o in self.objs:
            hook = getattr(o, "_after_load", None)
            if hook is not None and not isinstance(o, (np.ndarray, random.Random)):
                hook()
        return root

    def fill(self, i: int) -> None:
        if self.filled[i] or self.filling[i]:
            return
        self.filling[i] = True
        d, o = self.src[i], self.objs[i]
        if "box" in d:
            v = self.dec(d["box"])
            if isinstance(o, dict):
                if isinstance(o, collections.defaultdict):
                    o.default_factory = v.default_factory
                for k, x in v.items():
                    dict.__setitem__(o, k, x)
            elif isinstance(o, set):
                o.update(v)
            else:
                o.extend(v)
        elif "items" in d:
            flat = o.reshape(-1)
            for k, x in enumerate(d["items"]):
                flat[k] = self.dec(x)
        else:
            state = {k: self.dec(v) for k, v in d["s"].items()}
            if hasattr(o, "_load_state"):
                o._load_state(state)
            else:
                for k, v in state.items():
                    object.__setattr__(o, k, v)
            for k in type(o).__mro__:              # SAVE_SKIP som dict: fältet börjar om med värdet
                skip = k.__dict__.get("SAVE_SKIP")
                if isinstance(skip, dict):
                    for name, v in skip.items():
                        object.__setattr__(o, name, v)
        self.filled[i] = True
        self.filling[i] = False

    def key(self, x: Any) -> Any:
        """Ett värde som ska hashas (mängd, nyckel): objektet måste vara ifyllt först."""
        if type(x) is dict and "$r" in x:
            self.fill(x["$r"])
        return self.dec(x)

    def dec(self, v: Any) -> Any:
        t = type(v)
        if t is list:
            return [self.dec(x) for x in v]
        if t is not dict:
            return v
        if not v or not next(iter(v)).startswith("$"):
            return {k: self.dec(x) for k, x in v.items()}
        if "$r" in v:
            return self.objs[v["$r"]]
        if "$t" in v:
            return tuple(self.dec(x) for x in v["$t"])
        if "$f" in v:
            return float(v["$f"])
        if "$e" in v:
            return self.cls(v["$e"])[v["n"]]
        if "$np" in v:
            return np.dtype(v["$np"]).type(self.dec(v["v"]))
        if "$d" in v:
            return {self.key(k): self.dec(x) for k, x in v["$d"]}
        if "$dd" in v:
            dd = collections.defaultdict(self.dec(v["$dd"]))
            for k, x in v["v"]:
                dd[self.key(k)] = self.dec(x)
            return dd
        if "$dc" in v:
            out = self.cls(v["$dc"])()
            for k, x in v["v"]:
                dict.__setitem__(out, self.key(k), self.dec(x))
            return out
        if "$s" in v:
            return {self.key(x) for x in v["$s"]}
        if "$fs" in v:
            return frozenset(self.key(x) for x in v["$fs"])
        if "$q" in v:
            return collections.deque((self.dec(x) for x in v["$q"]), v["m"])
        if "$c" in v:
            return self.cls(v["$c"])
        if "$g" in v:
            return self.cls(v["$g"])
        if "$fn" in v:
            return self.cls(v["$fn"])
        if "$bm" in v:
            return getattr(self.dec(v["$bm"]), v["n"])
        if "$nt" in v:
            return self.cls(v["$nt"])(*(self.dec(x) for x in v["v"]))
        raise StateError(f"okänt värde i sparfilen: {sorted(v)}")


def migrate(state: dict) -> dict:
    """Skriv om en äldre sparfil till dagens version, en version i taget."""
    if state.get("format") != FORMAT:
        raise StateError("inte en sparfil från K-114")
    v = state.get("version")
    if not isinstance(v, int) or v > FORMAT_VERSION:
        raise StateError(f"sparfilens version {v} är nyare än koden ({FORMAT_VERSION})")
    while v < FORMAT_VERSION:
        if v not in MIGRATIONS:
            raise StateError(f"ingen migrering från version {v}")
        state = MIGRATIONS[v](state)
        v += 1
        state["version"] = v
    return state


def load(state: dict) -> Any:
    """Grafen ur en sparad dict (efter `migrate`)."""
    state = migrate(state)
    return _Loader(state).run(state["root"])
