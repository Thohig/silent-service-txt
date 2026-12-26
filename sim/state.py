"""Att spara världen: ett pågående spel som JSON och tillbaka (`docs/historik/PLAN_VARLDEN_D3.md`, M2).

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
  dictens ordning är den som gällde när det sparades, mängder sorteras när det går; `Counter` och `OrderedDict` som `$dc`;
  en lista, dict eller mängd som flera objekt delar står i tabellen (`box`), så att den förblir delad;
- klasser, uppräkningar (`{"$e": klass, "n": namn}`; sammansatta `Flag` med `"v"`), funktioner på modulnivå och
  bundna metoder (`{"$bm": objektet, "f": funktionen}`, också ärvda och privata) som namn (`$c`, `$e`, `$fn`, `$bm`);
  `namedtuple` som `$nt`, `defaultdict` som `$dd` med sin fabrik;
- `random.Random` med hela sitt tillstånd (`getstate`; från version 2 som base64, 3,4 kB per ström), numpy-arrayer
  som bytes i base64 (packade med zlib när det lönar sig, med sin ordning, C eller F; vyer som delar minne med en
  annan array blir egna kopior), numpys skalärer
  med sin typ (`np.float64` blir inte `float`: talen i rapporterna ska bli desamma);
- frysta dataklasser som är konstanter i `sim/` (direkt på modulnivå eller i en dict, lista eller tuple där:
  `TORPEDO_TYPES["SET-53"]`, `CommandSpec`) som namn (`{"$g": "sim.weapons:TORPEDO_TYPES", "k": "SET-53"}`), så att
  identiteten består;
- övriga objekt i tabellen: `__dict__` (och `__slots__`).

Krokarna en klass kan ha (allt annat sparas av sig självt, nya fält också; saknar en äldre sparfil ett fält
som en dataklass fått sedan, får det sitt standardvärde):
- `SAVE_SKIP`: fält som inte sparas (härledda, cachar, filer). Som tuple bygger `_after_load()` dem igen;
  som dict (`{"_cache": None}`) börjar fältet om med värdet;
- `_save_state() -> dict` och `_load_state(state)`: klassens egen form (stationerna, `Station.save_state`);
- `_after_load()`: anropas när hela grafen är inläst, i tabellens ordning.

Det som läses in får bara vara klasser och funktioner i `sim/` (`_ALLOWED`) och de få behållarna utanför
(`_FOREIGN`): namnet slås upp utan att gå genom andra moduler, det funna ska höra hemma i `sim/`, och varje
namn prövas mot sin sort (en `$nt` ska vara en tuple, ett objekt en vanlig klass i `sim/` utan egen `__new__`,
en bunden metod en metod i objektets klass). En sparfil kör aldrig godtycklig kod.
"""
from __future__ import annotations

import base64
import collections
import copy
import dataclasses
import enum
import functools
import importlib
import json
import math
import random
import re
import sys
import types
import zlib
from typing import Any, Callable, Iterator

import numpy as np

FORMAT = "k114"
FORMAT_VERSION = 8
# Världens epok (planens M5.5, `server/omrade.py`): höj den när en ändring i `sim/` inte går att migrera (en ny klass
# med fält som en äldre sparfil saknar och som inte är en dataklass, ett system som byggts om). Världarna som sparats
# med en lägre epok slutar när de öppnas efter driftsättningen ("staben kallar hem alla båtar") och börjar om.
EPOCH = 2                       # 2 (V1 och V2, docs/historik/PLAN_EN_VARLD.md): de fyra haven är en värld, med gemensamt läge och datum

# paket vars klasser och funktioner en sparfil får nämna (testerna lägger till sin egen modul)
_ALLOWED = {"sim"}
# det enda utanför dem som en sparfil får nämna: behållarna, slumpen och numpys array
_FOREIGN = {"builtins:list", "builtins:dict", "builtins:set", "builtins:frozenset", "builtins:tuple",
            "builtins:int", "builtins:float", "builtins:str", "builtins:bool",
            "collections:defaultdict", "collections:deque", "collections:Counter", "collections:OrderedDict",
            "random:Random", "numpy:ndarray"}


def _mt_text(internal: tuple[int, ...]) -> str:
    """Mersenne Twisterns 625 tal (624 ord och läget) som base64: 3,4 kB i filen i stället för 7."""
    return base64.b64encode(np.array(internal, dtype="<u4").tobytes()).decode("ascii")


def _mt_ints(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in np.frombuffer(base64.b64decode(text), dtype="<u4"))


def _v1_to_v2(state: dict) -> dict:
    """Version 1 → 2: slumpens tillstånd som base64 (`_mt_text`) i stället för en lista med 625 tal."""
    for o in state["objects"]:
        if isinstance(o.get("random"), list):
            version, internal, gauss = o["random"]
            o["random"] = {"v": version, "mt": _mt_text(tuple(internal)), "g": gauss}
    return state


# version N → N + 1: en funktion som skriver om dicten (`migrate`)
_V2_NAMES = dict(zip(("K-114", "K-119", "K-121", "K-133", "K-115", "K-42", "K-50", "K-52"),
                     ("B-59", "B-130", "B-4", "B-57", "B-85", "B-133", "B-139", "B-116")))
_V2_NAME = re.compile(r"\bK-(?:114|119|121|133|115|42|50|52)\b")


def _renamed(v: Any) -> Any:
    """Värdet med båtarnas gamla namn bytta, i text och nycklar; det som inte ändras är samma objekt (inget kopieras)."""
    if type(v) is str:
        return _V2_NAME.sub(lambda m: _V2_NAMES[m[0]], v) if "K-" in v else v
    if type(v) is list:
        new = [_renamed(x) for x in v]
        return new if any(a is not b for a, b in zip(new, v)) else v
    if type(v) is dict:
        out = {_renamed(k): _renamed(x) for k, x in v.items()}
        return out if any(a is not b or out[a] is not v[b] for a, b in zip(out, v)) else v
    return v


def _v2_to_v3(state: dict) -> dict:
    """Version 2 → 3 (7.6): i världens områden (`World.separate`) heter båtarna B-59, B-130 … i stället för K-114,
    K-119 … (`ownship.BOAT_NAMES`): scenariot, ordern, sluttexterna, loggboken och det plottet vet om de andra. Och
    spel som saknar hamnens station (`HarborOfficer`) får den, först bland stationerna."""
    from .broadcasts import order_day
    objects = list(state["objects"])
    if any(o["c"] == "sim.world:World" and o["s"].get("separate") for o in objects):
        objects = [_renamed(o) for o in objects]
    tag = "sim.stations.harbor_officer:HarborOfficer"
    for g in _games_without(objects, tag):
        order = objects[g]["s"].get("secret_order")
        _add_station(objects, g, tag, {
            "order_day": order_day(order) if order else None,
            "stop": None, "stop_t": 0, "answered_t": None, "offered_t": None, "toured": False, "briefed_t": None,
            "_patrol_t": None, "_unknown_t": -10**9}, (("OrderIssued", "_on_order_issued"), ("Boarded", "_on_boarded")))
    return {**state, "objects": objects}


def _v3_to_v4(state: dict) -> dict:
    """Version 3 → 4 (7.7): spelen får överfartens station (`PassageStation`), så att båtarna i ett hav som sparats före
    överfarten också kan gå vidare till nästa område, och kunskapen hör stabens order dit (`TransferOrdered`): bussens
    prenumerationer sparas som de var, så utan den nya blev ordern aldrig känd ombord."""
    objects = list(state["objects"])
    tag = "sim.stations.passage:PassageStation"
    heard = "sim.knowledge:Knowledge._on_transfer"
    for g in [i for i, o in enumerate(objects) if o["c"] == "sim.game:Game"]:
        _subscribe(objects, g, objects[g]["s"]["knowledge"], heard, "TransferOrdered")
    for g in _games_without(objects, tag):
        _add_station(objects, g, tag, {"leaving": None, "arrived_t": None},
                     (("OrderIssued", "_on_order_issued"), ("Boarded", "_on_boarded")))
    return {**state, "objects": objects}


def _v4_to_v5(state: dict) -> dict:
    """Version 4 → 5 (H2): spelen får manöverprovets station (`ManeuverTrialOfficer`), som också hör besättningens larm."""
    objects = list(state["objects"])
    tag = "sim.stations.maneuver_trial:ManeuverTrialOfficer"
    for g in _games_without(objects, tag):
        _add_station(objects, g, tag, {"step": None, "step_t": 0, "order": None, "given_t": None, "started_t": 0,
                                       "before": None, "alarm_t": -10**9},
                     (("OrderIssued", "_on_order_issued"), ("ReportDelivered", "_on_report")))
    return {**state, "objects": objects}


def _v5_to_v6(state: dict) -> dict:
    """Version 5 → 6 (aldrig slut i ytläge): kunskapen hör signallampan från jagaren som följer oss (`LampSeen`). Utan
    prenumerationen fick båtar ur äldre sparfiler aldrig veta att de följs, och besättningen tjatade om dykning."""
    objects = list(state["objects"])
    for g in [i for i, o in enumerate(objects) if o["c"] == "sim.game:Game"]:
        _subscribe(objects, g, objects[g]["s"]["knowledge"], "sim.knowledge:Knowledge._on_lamp", "LampSeen")
    return {**state, "objects": objects}


def _v6_to_v7(state: dict) -> dict:
    """Version 6 → 7 (H4): mässen, kortspelet och sömnen är borta. Starpoms fält för dem tas bort, kortleken och mässens
    order blir tomma order som inget pekar på, och rapporterna om dem i kön stryks. Ett klockslag kaptenen bett bli väckt
    blir tiden till det klockslaget (`cabin.Spool`). Platsen (mässen, kojerna ⇒ hytten) rättar `CabinMixin.load_state`."""
    objects = list(state["objects"])
    for i, o in enumerate(objects):
        if _gone(o["c"]):
            objects[i] = {"c": "sim.orders:Unknown", "s": {"text": "", "reason": ""}}
        elif o["c"] == "sim.game:Game" and "_ordered" in o["s"]:        # senaste ordern av varje slag, med klassen som nyckel
            _put(objects, i, "_ordered", lambda v: {"$d": [p for p in v["$d"] if not _gone(p[0].get("$c", ""))]} if "$d" in v else v)
        elif o["c"] == "sim.reports:ReportQueue":
            _put(objects, i, "_heap", lambda heap: sorted(
                (e for e in heap if not str(_fields(objects, e["$t"][3])["type"]).startswith(_GONE_REPORTS)),
                key=lambda e: e["$t"][:3]))        # sorterad är den fortfarande en hög
        elif o["c"] == "sim.stations.starpom:FirstOfficer":
            s = {k: v for k, v in o["s"].items() if k not in _GONE_FIELDS}
            wake = o["s"].get("wake_at")
            if wake is not None and s.get("in_command") and s.get("captain_at") in ("cabin", "mess", "kojer") and s.get("spool") is None:
                s["spool"] = {"$r": len(objects)}
                objects.append({"c": "sim.stations.cabin:Spool",
                                "s": {"what": "clock", "t": wake, "name": "", "known": {"$t": []}, "nearest": None, "paused": False}})
            objects[i] = {**o, "s": s}
    return {**state, "objects": objects}


def _v7_to_v8(state: dict) -> dict:
    """Version 7 → 8 (FU1): spelen får det första uppdragets station (`FirstMissionOfficer`)."""
    objects = list(state["objects"])
    tag = "sim.stations.first_mission:FirstMissionOfficer"
    for g in _games_without(objects, tag):
        _add_station(objects, g, tag, {
            "wanted": False, "step": None, "step_t": 0, "begun_t": 0, "ice": False, "order": None, "asked_t": -10**9, "part": "", "asked_n": 0,
            "skipped": {"$t": []}, "target": None, "wrong": {"$t": []}, "leg_t": None, "looks": 0, "sent_t": None, "reply_t": None,
            "photo": None, "fast": False, "loud": False, "found": False, "leg_quality": None, "masts_s": 0, "alarm_t": -10**9,
            "clear_t": None, "idle_t": 0, "solved": False, "away": False, "back_t": None},
            (("OrderIssued", "_on_order_issued"), ("TelegramReceived", "_on_telegram"), ("PhotoTaken", "_on_photo"), ("ReportDelivered", "_on_report")))
    return {**state, "objects": objects}


_GONE_CLASSES = frozenset({"sim.durak:Durak", "sim.stations.starpom:Sleep", "sim.stations.starpom:WakeAt"})
_GONE_REPORTS = ("mess.", "xo.mess", "xo.sleep", "xo.wake_at")
_GONE_FIELDS = frozenset({"cards", "cards_played", "cards_lost", "dealt_t", "cards_wait_s", "sleeping", "wake_at",
                          "talk_wait_s", "talk_seat_s", "talk_said", "talk_count", "up_t"})


def _gone(tag: str) -> bool:
    return tag in _GONE_CLASSES or tag.startswith("sim.stations.mess:")


def _fields(objects: list, ref: dict) -> dict:
    return objects[ref["$r"]]["s"]


def _games_without(objects: list, tag: str) -> list[int]:
    """Spelen i tabellen som saknar stationen `tag`."""
    out = []
    for g in [i for i, o in enumerate(objects) if o["c"] == "sim.game:Game"]:
        v = objects[g]["s"]["stations"]
        stations = objects[v["$r"]]["box"] if type(v) is dict else v
        if not any(objects[r["$r"]]["c"] == tag for r in stations):
            out.append(g)
    return out


def _put(objects: list, owner: int, key: str, change: Callable[[Any], Any]) -> None:
    """Byt fältet `key` (också när det är en delad behållare i tabellen) utan att röra den gamla dicten."""
    v = objects[owner]["s"][key]
    if type(v) is dict and "$r" in v:
        box = objects[v["$r"]]
        objects[v["$r"]] = {**box, "box": change(box["box"])}
    else:
        objects[owner] = {**objects[owner], "s": {**objects[owner]["s"], key: change(v)}}


def _subscribe(objects: list, g: int, who: dict, func: str, event: str) -> None:
    """Prenumerationen `func` (metoden på objektet `who`) på händelsen, sist på spelets buss, om den inte redan finns."""
    key, h = {"$c": f"sim.events:{event}"}, {"$bm": who, "f": func}

    def add(v: dict) -> dict:
        pairs = [list(p) for p in v["$d"]] if "$d" in v else []
        pair = next((p for p in pairs if p[0] == key), None)
        if pair is None:
            pairs.append([key, [h]])
        elif h not in pair[1]:
            pair[1] = [*pair[1], h]
        return {"$d": pairs}
    _put(objects, objects[g]["s"]["bus"]["$r"], "handlers", add)


def _add_station(objects: list, g: int, tag: str, fields: dict, events: tuple[tuple[str, str], ...]) -> None:
    """Lägg till en ny station i spelet `g` (först bland stationerna, med sina prenumerationer sist på bussen). Bara
    `objects` ändras: de gamla dictarna rörs inte."""
    me = {"$r": len(objects)}
    objects.append({"c": tag, "s": {"game": {"$r": g}, "_suggested": {}, "_unanswered": {}, **fields}})
    _put(objects, g, "stations", lambda v: [me, *v])
    for event, method in events:
        _subscribe(objects, g, me, f"{tag}.{method}", event)


# En migrering från version 2 och framåt ändrar inte dicten den får (områdena är stora, och minnet tar slut): den ger en
# ny med det oförändrade delat. Version 1 skrivs om i en kopia (`migrate`).
MIGRATIONS: dict[int, Callable[[dict], dict]] = {1: _v1_to_v2, 2: _v2_to_v3, 3: _v3_to_v4,
                                                 4: _v4_to_v5, 5: _v5_to_v6, 6: _v6_to_v7, 7: _v7_to_v8}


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
    return mod.split(".")[0] in _ALLOWED


def _resolve(tag: str, constant: bool = False) -> Any:
    """Namnet i sparfilen, slaget upp i koden. Bara i `sim/` (och `_FOREIGN`), och aldrig genom en annan
    modul: en sparfil ska inte kunna nå `builtins:eval` eller `sim.state:importlib`."""
    mod, _, qual = tag.partition(":")
    if not (_allowed(mod) or tag in _FOREIGN) or not qual:
        raise StateError(f"{tag} får inte läsas ur en sparfil")
    try:
        obj: Any = importlib.import_module(mod)
        for part in qual.split("."):
            if isinstance(obj, types.ModuleType) and obj.__name__ != mod:
                raise StateError(f"{tag} får inte läsas ur en sparfil (genom en annan modul)")
            if part.startswith("__") and not part.endswith("__") and isinstance(obj, type) \
                    and not hasattr(obj, part):
                part = f"_{obj.__name__.lstrip('_')}{part}"      # en privat metod (`__go` ⇒ `_Cls__go`)
            obj = getattr(obj, part)
    except (ImportError, AttributeError) as e:
        raise StateError(f"{tag} finns inte (behövs en migrering?)") from e
    if isinstance(obj, types.ModuleType):
        raise StateError(f"{tag} är en modul")
    home = getattr(obj, "__module__", None)
    if constant and type(obj) in (dict, list, tuple):
        return obj                    # behållaren med konstanterna (`_globals`): modulen är redan prövad
    if tag not in _FOREIGN and not (isinstance(home, str) and _allowed(home)):
        raise StateError(f"{tag} får inte läsas ur en sparfil (hör till {home})")
    return obj


_GLOBALS: dict[int, tuple[dict, Any]] = {}
_GLOBALS_FROM = 0        # antalet moduler när registret byggdes (en ny modul i sim/: bygg om)


def _frozen(v: Any) -> bool:
    params = getattr(type(v), "__dataclass_params__", None)
    return params is not None and params.frozen and _is_instance(v)


def _globals() -> dict[int, tuple[dict, Any]]:
    """Konstanter på modulnivå i `sim/`: frysta dataklasser direkt i modulen (`weapons.MK37`) eller i en
    dict, lista eller tuple där (`TORPEDO_TYPES["SET-53"]`, `CLYDE_LIGHTS[2]`). De sparas som namn
    (`{"$g": "sim.weapons:TORPEDO_TYPES", "k": "SET-53"}`), så att en torped i vattnet och en som skjuts
    efter inläsningen delar samma spec, som förut. Bara frysta: det som ändras sparas med sitt värde, och
    likaså en fryst konstant djupare ned eller i en klass (lika efter inläsningen, men inte samma objekt)."""
    global _GLOBALS, _GLOBALS_FROM
    if len(sys.modules) != _GLOBALS_FROM:
        _GLOBALS, _GLOBALS_FROM = {}, len(sys.modules)
        for name, mod in sorted(sys.modules.items()):
            if mod is None or not _allowed(name):
                continue
            for attr, v in list(vars(mod).items()):
                if attr.startswith("__"):
                    continue
                if _frozen(v):
                    _register(name, {"$g": f"{name}:{attr}"}, v)
                elif type(v) is dict:
                    for k, x in v.items():
                        if type(k) in (str, int) and _frozen(x):
                            _register(name, {"$g": f"{name}:{attr}", "k": k}, x)
                elif type(v) in (list, tuple):
                    for k, x in enumerate(v):
                        if _frozen(x):
                            _register(name, {"$g": f"{name}:{attr}", "k": k}, x)
    return _GLOBALS


def _register(module: str, name: dict, v: Any) -> None:
    """Konstanten under sitt namn; importeras den till flera moduler gäller den där klassen bor
    (`sim.weapons:TORPEDO_TYPES`, inte torpedrummets import av den)."""
    if id(v) not in _GLOBALS or module == type(v).__module__:
        _GLOBALS[id(v)] = (name, v)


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
    if t is collections.defaultdict:
        return [v.default_factory, *v.keys(), *v.values()]
    if t in (dict, *_DICTS):
        return [*v.keys(), *v.values()]
    if isinstance(v, types.MethodType):
        return (v.__self__,)
    if isinstance(v, tuple):              # namedtuple
        return v
    if isinstance(v, np.ndarray):
        return v.ravel().tolist() if v.dtype == object else ()
    if isinstance(v, random.Random) or not _is_instance(v):
        return ()
    return (v._save_state() if hasattr(v, "_save_state") else fields(v)).values()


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
        elif t is not tuple and t is not frozenset and not isinstance(v, tuple):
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
                return dict(g[0])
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

    def text(self, root: Any) -> Iterator[str]:
        """Samma JSON som `json.dumps(run(root), separators=(",", ":"))`, i bitar: ett objekt i taget kodas och
        släpps, så att hela tabellen aldrig står i minnet som Python-objekt (8 båtar efter 6 h: ~140 MB)."""
        dumps = json.JSONEncoder(separators=(",", ":")).encode
        self.shared = _shared_boxes(root, self.keep)
        root_enc = self.enc(root)
        yield (f'{{"format":{dumps(FORMAT)},"version":{dumps(FORMAT_VERSION)},"root":{dumps(root_enc)},'
               f'"objects":[')
        i = 0
        while i < len(self.objs):
            yield ("," if i else "") + dumps(self.obj(self.objs[i]))
            i += 1
        yield "]}"

    def obj(self, o: Any) -> dict:
        cls = type(o)
        tag = _tag(cls)
        if cls in _BOXES:
            return {"c": tag, "box": self.enc(o, boxed=False),
                    **({"m": o.maxlen} if cls is collections.deque else {})}
        if isinstance(o, random.Random):
            version, internal, gauss = o.getstate()
            return {"c": tag, "random": {"v": version, "mt": _mt_text(internal), "g": gauss}}
        if isinstance(o, np.ndarray):
            if o.dtype.names is not None or o.dtype.subdtype is not None:
                raise StateError(f"en array med sammansatt dtype ({o.dtype}) går inte att spara")
            # Fortran-ordningen följer med (isens fält): samma minneslayout ⇒ samma avrundning i summor
            fortran = o.ndim > 1 and o.flags.f_contiguous and not o.flags.c_contiguous
            if o.dtype == object:
                return {"c": tag, "dtype": "object", "shape": list(o.shape), **({"order": "F"} if fortran else {}),
                        "items": [self.enc(x) for x in o.ravel(order="F" if fortran else "C").tolist()]}
            raw = o.tobytes(order="F" if fortran else "C")
            packed = zlib.compress(raw, 6)
            z = len(packed) < 0.9 * len(raw)        # packat när det lönar sig (isens fält, rutnät)
            return {"c": tag, "dtype": o.dtype.str, "shape": list(o.shape), **({"z": True} if z else {}),
                    **({"order": "F"} if fortran else {}),
                    "b64": base64.b64encode(packed if z else raw).decode("ascii")}
        if not _allowed(cls.__module__.split(":")[0]) or cls.__module__ in ("builtins", "collections") or \
                (not hasattr(o, "__dict__") and not any("__slots__" in k.__dict__ for k in cls.__mro__[:-1])):
            raise StateError(f"{tag} går inte att spara (inbyggd typ utan fält)")
        if hasattr(o, "_save_state"):
            state = o._save_state()
        else:
            state = fields(o)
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
            if v.name is None or "|" in v.name or v.name not in t.__members__:
                return {"$e": _tag(t), "v": self.enc(v.value)}    # en sammansatt Flag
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
            return {"$s": [self.enc(x) for x in _ordered(v)]}
        if t is frozenset:
            return {"$fs": [self.enc(x) for x in _ordered(v)]}
        if t is collections.deque:
            return {"$q": [self.enc(x) for x in v], "m": v.maxlen}
        if isinstance(v, type):
            return {"$c": _tag(v)}
        if isinstance(v, types.MethodType):
            # funktionen med sitt fulla namn, inte bara metodens: `super().go` och privata `__go` blir rätt
            if not isinstance(v.__func__, types.FunctionType) or isinstance(v.__self__, type):
                raise StateError(f"{v!r} går inte att spara (inte en metod i Python på ett objekt)")
            name = _tag(v.__func__)
            if _resolve(name) is not v.__func__:     # går inte att läsa tillbaka (lokal klass, utanför sim/)
                raise StateError(f"{v!r} går inte att spara ({name} hittas inte under sitt namn)")
            return {"$bm": self.enc(v.__self__), "f": name}
        if isinstance(v, types.BuiltinFunctionType):
            raise StateError(f"{v!r} går inte att spara (inbyggd funktion eller metod på en inbyggd "
                             "behållare): gör den till en metod i klassen")
        if isinstance(v, types.FunctionType):
            return {"$fn": _tag(v)}
        if isinstance(v, tuple) and hasattr(v, "_fields"):           # namedtuple
            return {"$nt": _tag(t), "v": [self.enc(x) for x in v]}
        if isinstance(v, (bytes, complex)) or isinstance(v, (list, dict, set, tuple, float, int, str)):
            raise StateError(f"{t.__qualname__} går inte att spara som värde")
        return self.ref(v)


def _ordered(v: set | frozenset) -> list:
    """En mängds element sorterade när de går att sortera (strängar, tal): en mängd strängar itererar i
    en ordning som beror på dess historik och på PYTHONHASHSEED, och spelet beror aldrig på den
    (fingeravtrycket). Sorterat blir samma läge samma fil."""
    try:
        return sorted(v)
    except TypeError:
        return list(v)


def fields(o: Any) -> dict[str, Any]:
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


def save_text(root: Any) -> Iterator[str]:
    """`save(root)` som JSON-text i bitar (`json.dumps(save(root), separators=(",", ":"))` lagt ihop), utan att hela
    dicten byggs: för stora hav på servern (`server/sparande.py` `write_parts`)."""
    return _Saver().text(root)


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

    def _of(self, tag: str, ok: Callable[[Any], bool]) -> Any:
        """Namnet, om det är av rätt slag (en klass, en funktion …); annars StateError."""
        c = self.cls(tag)
        if not ok(c):
            raise StateError(f"{tag} är inte av det slag som sparfilen säger")
        return c

    def _global(self, v: dict) -> Any:
        """En konstant på modulnivå (`_globals`), direkt eller i en dict, lista eller tuple."""
        mod = v["$g"].partition(":")[0]
        if not _allowed(mod):
            raise StateError(f"{v['$g']} får inte läsas ur en sparfil")
        obj = self.classes.get(v["$g"])
        if obj is None:
            obj = self.classes[v["$g"]] = _resolve(v["$g"], constant=True)
        if "k" in v:
            if type(obj) not in (dict, list, tuple):
                raise StateError(f"{v['$g']} är ingen behållare")
            try:
                obj = obj[v["k"]]
            except (KeyError, IndexError, TypeError) as e:
                raise StateError(f"{v['$g']}[{v['k']!r}] finns inte (behövs en migrering?)") from e
        if not _frozen(obj):
            raise StateError(f"{v['$g']} är ingen fryst konstant")
        return obj

    def run(self, root_enc: Any) -> Any:
        for i, d in enumerate(self.src):          # skalen först, så att pekarna går att lösa
            cls = self.cls(d["c"])
            kind = "random" if "random" in d else "box" if "box" in d else "array" if "dtype" in d else "obj"
            if not isinstance(cls, type) or not _KINDS[kind](cls):
                raise StateError(f"{d['c']} går inte att läsa som {kind}")
            if "random" in d:
                r = cls.__new__(cls)
                rs = d["random"]
                r.setstate((rs["v"], _mt_ints(rs["mt"]), rs["g"]))
                self.objs[i], self.filled[i] = r, True
            elif "box" in d:
                self.objs[i] = collections.deque(maxlen=d["m"]) if cls is collections.deque else \
                    collections.defaultdict() if cls is collections.defaultdict else cls()
            elif "dtype" in d:
                if d["dtype"] == "object":
                    self.objs[i] = np.empty(d["shape"], dtype=object, order="F" if d.get("order") == "F" else "C")
                else:
                    dtype = np.dtype(d["dtype"])
                    if dtype.hasobject:
                        raise StateError("en array med objekt står som bytes")
                    buf = base64.b64decode(d["b64"])
                    if d.get("z"):
                        buf = zlib.decompress(buf)
                    order = "F" if d.get("order") == "F" else "C"
                    self.objs[i] = np.frombuffer(buf, dtype=dtype).reshape(d["shape"], order=order).copy(order=order)
                    self.filled[i] = True
            else:
                self.objs[i] = cls.__new__(cls)
        for i in range(len(self.src)):
            self.fill(i)
        root = self.dec(root_enc)
        for o in self.objs:
            hook = getattr(type(o), "_after_load", None)     # klassens, aldrig ett fält ur filen
            if hook is not None and not isinstance(o, (np.ndarray, random.Random)):
                hook(o)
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
            flat = o.ravel(order="F" if d.get("order") == "F" else "C")      # en vy: skrivs in i arrayen
            for k, x in enumerate(d["items"]):
                flat[k] = self.dec(x)
        else:
            check_fields(type(o), d["s"])
            state = {k: self.dec(v) for k, v in d["s"].items()}
            if hasattr(type(o), "_load_state"):
                o._load_state(state)
            else:
                for k, v in state.items():
                    object.__setattr__(o, k, v)
                _defaults(o, state)
            for k in type(o).__mro__:              # SAVE_SKIP som dict: fältet börjar om med värdet
                skip = k.__dict__.get("SAVE_SKIP")
                if isinstance(skip, dict):
                    for name, v in skip.items():
                        object.__setattr__(o, name, copy.deepcopy(v))   # var och en sin egen
        self.filled[i] = True
        self.filling[i] = False

    def key(self, x: Any) -> Any:
        """Ett värde som ska hashas (mängd, nyckel): varje objekt det når måste vara ifyllt först, också inuti
        en tuple och genom en fryst dataklass fält (hashen räknas ur dem)."""
        seen: set[int] = set()
        todo = [x]
        while todo:
            v = todo.pop()
            if type(v) is list:
                todo.extend(v)
            elif type(v) is dict:
                n = v.get("$r")
                if type(n) is int and len(v) == 1:
                    if n not in seen:
                        seen.add(n)
                        if self.filling[n] and type(self.objs[n]).__hash__ is not object.__hash__:
                            raise StateError(f"{self.src[n]['c']} är nyckel i ett av sina egna fält och "
                                             "hashas ur fälten (en cykel genom en nyckel)")
                        self.fill(n)
                        d = self.src[n]
                        todo.append(d.get("s", d.get("box", d.get("items"))))
                else:
                    todo.extend(v.values())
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
            cls = self._of(v["$e"], lambda c: isinstance(c, type) and issubclass(c, enum.Enum))
            return cls(self.dec(v["v"])) if "v" in v else cls[v["n"]]
        if "$np" in v:
            return np.dtype(v["$np"]).type(self.dec(v["v"]))
        if "$d" in v:
            return {self.key(k): self.dec(x) for k, x in v["$d"]}
        if "$dd" in v:
            factory = self.dec(v["$dd"])
            if factory is not None and not (isinstance(factory, type) or
                                            isinstance(factory, (types.FunctionType, types.MethodType))):
                raise StateError("defaultdict utan en klass eller funktion som fabrik")
            dd = collections.defaultdict(factory)
            for k, x in v["v"]:
                dd[self.key(k)] = self.dec(x)
            return dd
        if "$dc" in v:
            out = self._of(v["$dc"], lambda c: c in _DICTS)()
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
            return self._of(v["$c"], lambda c: isinstance(c, type))
        if "$g" in v:
            return self._global(v)
        if "$fn" in v:
            return self._of(v["$fn"], lambda f: isinstance(f, types.FunctionType))
        if "$bm" in v:
            owner = self.dec(v["$bm"])
            fn = self._of(v["f"], lambda f: isinstance(f, types.FunctionType))
            holder = owner if isinstance(owner, type) else type(owner)
            if not any(x is fn or getattr(x, "__func__", None) is fn
                       for k in holder.__mro__ for x in k.__dict__.values()):
                raise StateError(f"{v['f']} är ingen metod i {holder.__qualname__}")
            return types.MethodType(fn, owner)
        if "$nt" in v:
            cls = self._of(v["$nt"], lambda c: isinstance(c, type) and issubclass(c, tuple) and hasattr(c, "_fields"))
            return cls(*(self.dec(x) for x in v["v"]))
        raise StateError(f"okänt värde i sparfilen: {sorted(v)}")


def check_fields(cls: type, state: dict) -> None:
    """Fälten ur en sparfil är data: inget av dem får skugga en metod, egenskap eller klass i klassen (då
    kunde filen byta en metod mot något annat anropbart i `sim/` och spelet anropa det), och inget är
    Pythons eget (`__x__`). Fält med standardvärden i klassen (dataklasser, `__slots__`) går bra."""
    for k in state:
        if type(k) is not str or k.startswith("__"):
            raise StateError(f"{cls.__qualname__}: fältet {k!r} får inte läsas ur en sparfil")
        for c in cls.__mro__:
            if k in c.__dict__:
                a = c.__dict__[k]
                if callable(a) or isinstance(a, (property, classmethod, staticmethod, functools.cached_property)):
                    raise StateError(f"{cls.__qualname__}.{k} är en metod i klassen, inget fält")
                break


def _sim_object(cls: type) -> bool:
    """Ett vanligt objekt i tabellen: en klass i `sim/`, ingen metaklass, inget undantag och inget som ärver
    en inbyggd typs `__new__` (skalet skapas med `cls.__new__(cls)`, utan argument ur filen)."""
    if not _allowed(cls.__module__) or issubclass(cls, (type, BaseException, tuple, enum.Enum)):
        return False
    return all(k.__dict__.get("__new__") is None or _allowed(k.__module__) for k in cls.__mro__[:-1])


_KINDS: dict[str, Callable[[type], bool]] = {
    "random": lambda c: issubclass(c, random.Random),
    "box": lambda c: c in _BOXES,
    "array": lambda c: c is np.ndarray,
    "obj": _sim_object,
}


def _defaults(o: Any, state: dict) -> None:
    """En äldre sparfil saknar ett fält som en dataklass fått sedan: standardvärdet (en migrering behövs
    bara för fält utan standardvärde, och i klasser som inte är dataklasser)."""
    for f in getattr(type(o), "__dataclass_fields__", {}).values():
        if f.name in state or f._field_type is not dataclasses._FIELD:
            continue
        if f.default is not dataclasses.MISSING:
            object.__setattr__(o, f.name, f.default)
        elif f.default_factory is not dataclasses.MISSING:
            object.__setattr__(o, f.name, f.default_factory())


def migrate(state: dict) -> dict:
    """Skriv om en äldre sparfil till dagens version, en version i taget."""
    if state.get("format") != FORMAT:
        raise StateError("inte en sparfil från K-114")
    v = state.get("version")
    if not isinstance(v, int) or v > FORMAT_VERSION:
        raise StateError(f"sparfilens version {v} är nyare än koden ({FORMAT_VERSION})")
    if v < 2:
        state = copy.deepcopy(state)          # `_v1_to_v2` skriver om dicten: inte den som lämnades in
    while v < FORMAT_VERSION:
        if v not in MIGRATIONS:
            raise StateError(f"ingen migrering från version {v}")
        state = MIGRATIONS[v](state)
        v += 1
        state = {**state, "version": v}
    return state


def load(state: dict) -> Any:
    """Grafen ur en sparad dict (efter `migrate`)."""
    state = migrate(state)
    return _Loader(state).run(state["root"])
