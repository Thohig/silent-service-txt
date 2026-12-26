"""Att spara världen (`sim/state.py`, M2): formen, och ett spel som sparas mitt i och läses in ger samma
rapporter framåt som om det aldrig sparats (samma mått som `kalibrering/fingeravtryck.py`)."""
from __future__ import annotations

import collections
import dataclasses
import enum
import functools
import json
import math
import random

import numpy as np
import pytest

from sim import state as st
from sim.events import ReportDelivered, TransferOrdered
from sim.game import Game
from sim.scenario import build_scenario


# ------------------------------------------------------------------ hjälp
@pytest.fixture(autouse=True)
def _test_classes_may_be_loaded(monkeypatch):
    """Klasserna här står i testmodulen; en sparfil får annars bara ha klasser i `sim/`."""
    monkeypatch.setattr(st, "_ALLOWED", st._ALLOWED | {__name__.split(".")[0]})


def roundtrip(root):
    """Spara, genom JSON (som en fil), och läs in."""
    return st.load(json.loads(json.dumps(st.save(root), allow_nan=False)))


class Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


@dataclasses.dataclass(frozen=True)
class Key:
    name: str
    n: int


class Colour(enum.Enum):
    RED = 1
    BLUE = 2


class Cached:
    def __init__(self):
        self.calls = 0

    @functools.cached_property
    def grid(self):
        self.calls += 1
        return [1, 2, 3]


class Skipping:
    SAVE_SKIP = {"cache": None}

    def __init__(self):
        self.kept, self.cache = 1, [9]


def double(x):
    return 2 * x


# ------------------------------------------------------------------ formen
def test_values_round_trip_with_their_types():
    v = {"t": (1, 2.5, "a"), "s": {3, 1, 2}, "fs": frozenset({"a"}), "ints": {1: "x", 2: "y"},
         "dollar": {"$r": 3}, "dd": collections.defaultdict(list, {"a": [1]}),
         "cnt": collections.Counter("abca"), "q": collections.deque([1, 2], maxlen=5),
         "e": Colour.BLUE, "np": np.float64(0.1), "npb": np.bool_(True), "inf": math.inf, "ninf": -math.inf,
         "cls": Thing, "fn": double, "none": None, "nested": [[(1,), {"k": [2]}]]}
    out = roundtrip(Thing(v=v)).v
    assert out == {**v, "np": out["np"]}
    assert type(out["np"]) is np.float64 and out["np"] == np.float64(0.1)
    assert type(out["npb"]) is np.bool_
    assert type(out["t"]) is tuple and type(out["fs"]) is frozenset
    assert out["dd"].default_factory is list and out["q"].maxlen == 5
    assert type(out["cnt"]) is collections.Counter and out["cnt"]["a"] == 2
    assert out["e"] is Colour.BLUE and out["cls"] is Thing and out["fn"] is double
    assert math.isnan(roundtrip(Thing(x=math.nan)).x)


def test_dict_order_is_kept_and_sets_are_sorted():
    """Dictens ordning består; mängder sparas sorterade, så att samma läge blir samma fil oavsett
    PYTHONHASHSEED."""
    d = {"b": 1, "a": 2, "c": 3}
    out = roundtrip(Thing(d=d, keys={5: 0, 1: 0, 3: 0}))
    assert list(out.d) == ["b", "a", "c"] and list(out.keys) == [5, 1, 3]
    saved = st.save(Thing(s={"b", "c", "a"}, fs=frozenset({3, 1, 2})))["objects"][0]["s"]
    assert saved == {"s": {"$s": ["a", "b", "c"]}, "fs": {"$fs": [1, 2, 3]}}


def test_shared_objects_and_lists_stay_shared_and_cycles_work():
    shared = []
    a = Thing(items=shared)
    b = Thing(items=shared, other=a)
    a.other = b                                   # en cykel
    out = roundtrip([a, b])
    a2, b2 = out
    assert a2.other is b2 and b2.other is a2
    assert a2.items is b2.items
    a2.items.append(1)
    assert b2.items == [1]


def test_frozen_dataclasses_as_keys_and_in_sets_hash_right():
    k = Key("S-1", 3)
    out = roundtrip(Thing(by={k: "a"}, seen={k}, again=k))
    assert out.by[Key("S-1", 3)] == "a" and Key("S-1", 3) in out.seen
    assert out.again is next(iter(out.seen))


def test_random_continues_where_it_was():
    r = random.Random(7)
    r.random()
    r.gauss(0, 1)                                 # gauss_next sparas också
    r2 = roundtrip(Thing(r=r)).r
    assert [r.random() for _ in range(5)] + [r.gauss(0, 1)] == [r2.random() for _ in range(5)] + [r2.gauss(0, 1)]


def test_numpy_arrays_round_trip():
    a = np.arange(12, dtype=np.float64).reshape(3, 4) / 7
    z = np.zeros((50, 50))                        # packas med zlib
    out = roundtrip(Thing(a=a, z=z, i=np.array([1, 2], dtype=np.int32)))
    assert out.a.dtype == a.dtype and (out.a == a).all() and out.a.flags.writeable
    assert (out.z == 0).all() and out.i.dtype == np.int32


def test_bound_methods_point_at_the_loaded_object():
    c = Cached()
    out = roundtrip(Thing(owner=c, cb=c.__init__))
    assert out.cb.__self__ is out.owner


def test_caches_and_skipped_fields_are_not_saved():
    c = Cached()
    assert c.grid == [1, 2, 3]
    state = st.save(c)
    assert "grid" not in state["objects"][0]["s"]
    c2 = st.load(state)
    assert c2.grid == [1, 2, 3] and c2.calls == 2
    s2 = roundtrip(Skipping())
    assert s2.kept == 1 and s2.cache is None


def test_lambdas_cannot_be_saved_and_the_field_is_named():
    with pytest.raises(st.StateError, match=r"Thing\.f: .*lambda"):
        st.save(Thing(f=lambda: 1))
    with pytest.raises(st.StateError, match="inbyggd"):
        st.save(Thing(f=[].append))


def test_only_sim_classes_can_be_loaded():
    state = st.save(Thing(x=1))
    state["objects"][0]["c"] = "os:system"
    with pytest.raises(st.StateError, match="får inte läsas"):
        st.load(state)


@pytest.mark.parametrize("root,objects", [
    ({"$nt": "builtins:eval", "v": ["1 + 41"]}, []),                     # ett anrop med argument ur filen
    ({"$nt": "sim.state:importlib.import_module", "v": ["os"]}, []),       # genom en annan modul
    ({"$fn": "builtins:exec"}, []),
    ({"$c": "builtins:breakpoint"}, []),
    ({"$dc": "builtins:print", "v": []}, []),
    ({"$r": 0}, [{"c": "builtins:breakpoint", "box": []}]),
    ({"$r": 0}, [{"c": "sim.state:StateError", "s": {}}]),                  # ett undantag är inget objekt
    ({"$r": 0}, [{"c": "builtins:list", "random": {"v": 3, "mt": "", "g": None}}]),
    ({"$g": "sim.state:sys"}, []),
    ({"$e": "sim.state:StateError", "n": "x"}, []),
    ({"$bm": {"$r": 0}, "f": "sim.state:save"}, [{"c": "sim.sea:Sea", "s": {}}]),
    ({"$r": 0}, [{"c": "sim.sea:Sea", "s": {"_after_load": {"$c": "sim.state:_Saver"}}}]),   # en krok ur filen
    ({"$r": 0}, [{"c": "sim.sea:Sea", "s": {"to_state": {"$fn": "sim.state:save"}}}]),       # en metod skuggad
    ({"$r": 0}, [{"c": "sim.sea:Sea", "s": {"__class__": {"$c": "sim.game:Game"}}}]),
])
def test_a_crafted_file_cannot_run_code(root, objects):
    """En sparfil kan komma från nätet (M5): den får bara nämna klasser, funktioner och konstanter i `sim/`
    (och behållarna, slumpen och numpy), och varje namn måste vara av det slag platsen kräver."""
    with pytest.raises(st.StateError):
        st.load({"format": "k114", "version": st.FORMAT_VERSION, "root": root, "objects": objects})


def test_a_crafted_file_cannot_swap_a_stations_method():
    """En station läser sina fält själv (`Station.load_state`): inte heller där får ett fält skugga en metod
    (sonar som `designate` med en klass som skapar filer med namn ur filen)."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    state = json.loads(json.dumps(g.to_state()))
    sonar = next(o for o in state["objects"] if o["c"] == "sim.sonar:SonarStation")
    Game.from_state(json.loads(json.dumps(state)))
    sonar["s"]["designate"] = {"$c": "sim.truthlog:TruthLog"}
    with pytest.raises(st.StateError, match="designate"):
        Game.from_state(state)


class Maker:
    @classmethod
    def make(cls):
        return []


def test_what_cannot_be_read_back_is_not_saved():
    """Det som inte går att läsa in sparas inte heller: en bunden klassmetod, en metod utanför `sim/`, en
    sammansatt numpy-dtype."""
    for bad in (Maker.make, random.Random(1).choice, collections.defaultdict(Maker.make),
                np.zeros(2, dtype=[("x", "f8"), ("y", "i4")])):
        with pytest.raises(st.StateError):
            st.save(Thing(f=bad))


@dataclasses.dataclass(frozen=True)
class GroupKey:
    name: str
    members: frozenset


class Group:
    pass


def test_a_cycle_through_a_hashed_key_is_an_error_not_a_crash():
    g = Group()
    k = GroupKey("a", frozenset({g}))
    g.index = {k: 1}
    errors = 0
    for root in ([g, k], [k, g], Thing(k=k, g=g), Thing(g=g, k=k)):
        try:                                      # beror på vilken som står först i tabellen
            out = roundtrip(root)
        except st.StateError as e:                # nyckeln först: den skulle hashas innan den är ifylld
            assert "cykel" in str(e)
            errors += 1
            continue
        g2 = out[0] if isinstance(out, list) and out[0].__class__ is Group else (out[1] if isinstance(out, list) else out.g)
        assert list(g2.index.values()) == [1] and g2 in next(iter(g2.index)).members
    assert errors


class SkipList:
    SAVE_SKIP = {"cache": []}

    def __init__(self):
        self.cache = [1]


def test_a_reset_value_is_each_objects_own():
    a, b = roundtrip([SkipList(), SkipList()])
    a.cache.append(1)
    assert b.cache == [] and SkipList.SAVE_SKIP == {"cache": []}


def test_an_object_array_keeps_its_fortran_order():
    a = np.asfortranarray(np.array([[Key("a", 1), 2], [3, 4]], dtype=object))
    out = roundtrip(Thing(a=a)).a
    assert out.flags.f_contiguous and not out.flags.c_contiguous and out[0, 0] == Key("a", 1) and out[1, 0] == 3


class Pair(collections.namedtuple("Pair", "a b")):
    pass


Point = collections.namedtuple("Point", "items n")


class Flags(enum.Flag):
    A = 1
    B = 2


class Base:
    def go(self):
        return "base"

    def __hidden(self):
        return "hidden"

    def keep(self):
        self.private = self.__hidden


class Sub(Base):
    def go(self):
        return "sub"

    def keep_super(self):
        self.cb = super().go


def test_namedtuples_object_arrays_and_factories_keep_lists_shared():
    shared = []
    arr = np.empty(2, dtype=object)
    arr[0], arr[1] = shared, 3
    holder = Thing(items=shared)
    out = roundtrip([holder, Thing(p=Point(shared, 0)), Thing(a=arr)])
    out[0].items.append(1)
    assert out[1].p.items == [1] and out[2].a[0] == [1]


def test_tuple_keys_with_objects_are_filled_before_hashing():
    k = Key("S-1", 3)
    nested = Key("S-2", 4)
    out = roundtrip(Thing(d={(k, 2): "a"}, s={(nested, 1)}, fs=frozenset({(k,)})))
    assert out.d[(Key("S-1", 3), 2)] == "a" and (Key("S-2", 4), 1) in out.s


def test_bound_methods_keep_their_function_also_super_and_private():
    a = Sub()
    a.keep()
    a.keep_super()
    out = roundtrip(a)
    assert out.cb() == "base" and out.private() == "hidden"


def test_flags_and_fortran_arrays_round_trip():
    f = np.asfortranarray(np.arange(6.0).reshape(2, 3))
    out = roundtrip(Thing(f=Flags.A | Flags.B, none=Flags(0), arr=f))
    assert out.f == Flags.A | Flags.B and out.none == Flags(0)
    assert out.arr.flags.f_contiguous and not out.arr.flags.c_contiguous and (out.arr == f).all()


def test_frozen_constants_in_module_tables_stay_the_same_object():
    """En torped i vattnet och en som skjuts efter inläsningen delar spec med `TORPEDO_TYPES`, som förut."""
    from sim.weapons import MK37, TORPEDO_TYPES
    out = roundtrip(Thing(spec=TORPEDO_TYPES["SET-53"], mk=MK37))
    assert out.spec is TORPEDO_TYPES["SET-53"] and out.mk is MK37
    state = st.save(Thing(spec=TORPEDO_TYPES["SET-53"]))
    assert state["objects"][0]["s"]["spec"] == {"$g": "sim.weapons:TORPEDO_TYPES", "k": "SET-53"}


def test_version_and_migrations(monkeypatch):
    state = st.save(Thing(x=1))
    with pytest.raises(st.StateError, match="nyare"):
        st.load({**state, "version": st.FORMAT_VERSION + 1})
    with pytest.raises(st.StateError, match="K-114"):
        st.load({**state, "format": "annat"})

    def rename(s):                                # version N → N + 1: fältet x heter nu y
        for o in s["objects"]:
            if "s" in o and "x" in o["s"]:
                o["s"]["y"] = o["s"].pop("x")
        return s
    monkeypatch.setitem(st.MIGRATIONS, st.FORMAT_VERSION, rename)
    monkeypatch.setattr(st, "FORMAT_VERSION", st.FORMAT_VERSION + 1)
    old = {**state, "version": st.FORMAT_VERSION - 1}
    assert st.load(old).y == 1


def _as_version_2(state: dict) -> dict:
    """Ett hav som koden före 7.6 sparade det: båtarnas gamla namn, ingen `HarborOfficer`, `PassageStation`,
    `ManeuverTrialOfficer` eller `FirstMissionOfficer` och ingen prenumeration på `TransferOrdered` (7.7)."""
    import json
    text = json.dumps(state)
    for old, new in st._V2_NAMES.items():
        text = text.replace(new, old)
    state = json.loads(text)
    objs = state["objects"]
    gone = {i for i, o in enumerate(objs) if o["c"].endswith((":HarborOfficer", ":PassageStation", ":ManeuverTrialOfficer", ":FirstMissionOfficer"))}
    assert gone
    for o in objs:
        if o["c"] == "sim.game:Game":
            o["s"]["stations"] = [r for r in o["s"]["stations"] if r["$r"] not in gone]
        if o["c"] == "sim.events:EventBus":
            pairs = o["s"]["handlers"]["$d"]
            for pair in pairs:
                pair[1] = [h for h in pair[1] if h["$bm"].get("$r") not in gone]
            o["s"]["handlers"]["$d"] = [p for p in pairs if p[0] != {"$c": "sim.events:TransferOrdered"}]
    for i in gone:                                  # numren står kvar: en tom låda i stället
        objs[i] = {"c": "builtins:list", "box": []}
    return {**state, "version": 2}


def test_an_area_saved_before_the_harbour_gets_the_new_names_and_the_station():
    """Granskningen av 7.6: kaptenen på K-119 omtalades som B-130 av staben, och `rundtur` gav "Kapten?"."""
    import copy
    from sim.events import Boarded, ReportDelivered
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    from sim.stations import DEFAULT_STATIONS
    scs = world_patrol_room(random.Random(1), boats=2)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=1, sea=sea) for sc in scs]
    games[0].knowledge.friendly_boats.append("B-130")
    old = _as_version_2(sea.to_state())
    assert "K-119" in str(old) and "B-130" not in str(old)
    before = copy.deepcopy(old)
    new = Sea.from_state(old)
    assert old == before                            # filens dict är orörd
    a, b = new.games
    assert [g.scenario.boat_name for g in new.games] == ["B-59", "B-130"]
    assert "B-130" in b.secret_order and "B-130" in b.scenario.secret_order and "K-1" not in b.secret_order
    assert all("K-1" not in t for t in b.scenario.outcome_text.values())
    assert a.knowledge.friendly_boats == ["B-130"]
    for g in new.games:
        assert [type(x) for x in g.stations] == DEFAULT_STATIONS
    out: list = []
    b.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    b.command("rundtur")
    b.bus.publish(Boarded(b.now))
    for _ in range(40):
        a.tick()
        b.tick()
    types = [r.type for r in out]
    assert types.count("tour.stop") == 1 and types.count("brief.patrol") == 1
    assert Sea.from_state(new.to_state()).games[1].scenario.boat_name == "B-130"


@pytest.mark.parametrize("station", [False, True])
def test_a_harbour_saved_before_the_crossings_hears_the_staffs_order_once(station):
    """Granskningen av 7.7: kunskapen hörde aldrig ordern i ett hav sparat före överfarten, och hamnen fick stabens
    telegram var 10:e sekund. `station`: havet har stationen men inte prenumerationen."""
    import json
    from sim.goals import TrialGoal
    from sim.scenario.hamnen import harbor_room
    from sim.sea import Sea
    scs = harbor_room(random.Random(3), boats=2)
    sea = Sea(scs[0].world)
    for sc in scs:
        Game(sc, seed=3, sea=sea)
    sea.rest(1)
    old = json.loads(json.dumps(sea.to_state()))
    ordered = {"$c": "sim.events:TransferOrdered"}
    if station:
        old["version"] = 3
        for o in old["objects"]:
            if o["c"] == "sim.events:EventBus":
                o["s"]["handlers"]["$d"] = [p for p in o["s"]["handlers"]["$d"] if p[0] != ordered]
    else:
        old = _as_version_2(old)
    assert ordered not in [p[0] for o in old["objects"] if o["c"] == "sim.events:EventBus"
                           for p in o["s"]["handlers"]["$d"]]
    new = Sea.from_state(old)
    g = new.games[0]
    texts: list = []
    g.bus.subscribe(ReportDelivered, lambda e: texts.append(e.report.data.get("text", "")))
    g.world.goal(TrialGoal).finish(g.boat.id, g.now + 1)
    for _ in range(120):
        g.tick()
    assert g.knowledge.transfer == "norska"
    assert sum("PROVTUREN GODK" in str(t) for t in texts) == 1
    again = Sea.from_state(new.to_state())
    for x in again.games:
        assert [h.__self__ for h in x.bus._handlers[TransferOrdered]] == [x.knowledge]


@pytest.mark.parametrize("later", [False, True])
def test_a_sea_saved_before_the_trial_gets_its_station(later):
    """Hav sparade före H2 (sparformat 4) saknar manöverprovets station, och före FU1 (7) det första uppdragets: de läggs till,
    hör larmen, och ordet går."""
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    from sim.stations import DEFAULT_STATIONS
    from sim.events import PhotoTaken, TelegramReceived
    from sim.stations.first_mission import FirstMissionOfficer
    from sim.stations.maneuver_trial import ManeuverTrialOfficer
    scs = world_patrol_room(random.Random(2), boats=2)
    sea = Sea(scs[0].world)
    for sc in scs:
        Game(sc, seed=2, sea=sea)
    old = json.loads(json.dumps(sea.to_state()))
    objs = old["objects"]
    gone = {i for i, o in enumerate(objs) if o["c"].endswith((":ManeuverTrialOfficer", ":FirstMissionOfficer")[later:])}
    assert len(gone) == (2 if later else 4)
    for o in objs:
        if o["c"] == "sim.game:Game":
            o["s"]["stations"] = [r for r in o["s"]["stations"] if r["$r"] not in gone]
        if o["c"] == "sim.events:EventBus":
            for pair in o["s"]["handlers"]["$d"]:
                pair[1] = [h for h in pair[1] if h["$bm"].get("$r") not in gone]
    for i in gone:
        objs[i] = {"c": "builtins:list", "box": []}
    old["version"] = 7 if later else 4
    new = Sea.from_state(old)
    for g in new.games:
        assert [type(x) for x in g.stations] == DEFAULT_STATIONS
        xo, fresh = g.station(FirstMissionOfficer), FirstMissionOfficer(sea.games[0])
        assert {k: v for k, v in vars(xo).items() if k in vars(fresh)}.keys() == vars(fresh).keys()
        for name in ("wanted", "step", "skipped", "wrong", "asked_t", "alarm_t", "masts_s", "found"):
            assert getattr(xo, name) == getattr(fresh, name), name
        for event, how in ((ReportDelivered, xo._on_report), (PhotoTaken, xo._on_photo), (TelegramReceived, xo._on_telegram)):
            assert g.bus._handlers[event].count(how) == 1
    a, b = new.games
    a.command("manöverprov")
    for _ in range(10):
        a.tick()
        b.tick()
    assert a.station(ManeuverTrialOfficer).step is not None and b.station(ManeuverTrialOfficer).step is None


# ------------------------------------------------------------------ hela spel
class YesBot:
    """Ja-boten ur `fingeravtryck.py`: svarar ja 20 s efter varje förslag och antecknar allt som syns, med
    tiden: rapporterna, läget varje minut, vyerna var 5:e minut och, med `states`, hela sparfilen varje minut."""

    def __init__(self, g: Game, due: list[int] | None = None, states: bool = False):
        self.g, self.due, self.log, self.states, self.reports = g, list(due or ()), [], states, 0
        g.bus.subscribe(ReportDelivered, self.on)

    def on(self, e: ReportDelivered) -> None:
        r = e.report
        self.reports += 1
        self.log.append((self.g.now, repr((r.role, r.type, sorted(r.data.items(), key=lambda kv: kv[0]), r.text))))
        if r.kind == "suggest":
            self.due.append(self.g.now + 20)

    def run(self, seconds: int) -> None:
        g = self.g
        for _ in range(seconds):
            if g.over:
                break
            g.tick()
            if self.due and g.now >= self.due[0]:
                self.due.pop(0)
                if g.active_suggestion():
                    g.command("ja")
            if g.now % 60 == 0:
                s = g.boat.state
                self.log.append((g.now, repr((s.x, s.y, s.depth, s.course, s.speed))))
                if self.states:
                    self.log.append((g.now, json.dumps(g.to_state(), allow_nan=False)))
            if g.now % 300 == 0:
                snap = dataclasses.replace(g.status(), changing=tuple(sorted(g.status().changing)))
                self.log.append((g.now, repr((snap, g.chart(), g.profile(), g.sonar(), g.systems()))))


def _same(a: list, b: list, what: str) -> None:
    for i, (x, y) in enumerate(zip(a, b)):
        assert x == y, f"{what}: rad {i} (t = {x[0]} s) skiljer"
    assert len(a) == len(b), f"{what}: {len(a)} rader mot {len(b)}"


def same_forward(key: str, seed: int, save_at: int, forward: int, when=None,
                 orders: tuple[tuple[int, str], ...] = ()) -> tuple[int, int]:
    """Spelet sparat efter `save_at` s (eller första sekunden `when(game)` är sant) och inläst ger samma
    rapporter, lägen och vyer i `forward` s som det som fortsatte utan att sparas, och samma tillstånd
    (allt, sparat: världen, kunskapen, stationerna, slumpen) varje minut. `orders`: (sekunder efter start,
    order) före sparandet. Spelet får inte ha slutat när det sparas, och rapporter ska komma efteråt.
    Svarar (rapporter jämförda, sparfilens byte)."""
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    a = YesBot(g)
    start, plan = g.now, sorted(orders)
    for _ in range(save_at):
        while plan and g.now - start >= plan[0][0]:
            g.command(plan.pop(0)[1])
        if when is not None and when(g):
            break
        a.run(1)
    assert when is None or when(g), f"{key} frö {seed}: det som skulle sparas hände inte på {save_at} s"
    assert not g.over, f"{key} frö {seed}: spelet slutade före {save_at} s"
    saved_t = g.now
    text = json.dumps(g.to_state(), allow_nan=False)
    g2 = Game.from_state(json.loads(text))
    assert g2.now == g.now and g2.world is g2.sea.world and g2.boat is g2.world.boats[0]
    assert json.dumps(g2.to_state(), allow_nan=False) == text
    b = YesBot(g2, a.due, states=True)
    a.log.clear()
    a.states, a.reports = True, 0
    a.run(forward)
    b.run(forward)
    assert g.now == g2.now > saved_t
    _same(a.log, b.log, f"{key} frö {seed}, sparat vid {saved_t} s")
    assert a.reports == b.reports > 0, f"{key} frö {seed}: inga rapporter att jämföra efter {saved_t} s"
    return a.reports, len(text)


def test_a_saved_game_gives_the_same_reports_forward():
    n, _ = same_forward("kuba", 1, 300, 300, orders=((50, "periskopdjup"), (150, "sänd rapport")))
    assert n >= 5


# ------------------------------------------------------------------ världen (2.2)
def test_the_world_goes_on_the_same():
    """Hela sanningen (fartygen, AI:erna, vädret, spridarna, slumpen) är densamma minut för minut."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    a = YesBot(g)
    a.run(300)
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    b = YesBot(g2, a.due)
    for _ in range(5):
        a.run(60)
        b.run(60)
        assert json.dumps(st.save(g.world)) == json.dumps(st.save(g2.world))


def test_the_world_saved_alone_is_only_truth():
    """Världen når inga båtars spel: sanningen sparas utan kunskap och stationer."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    for _ in range(60):
        g.tick()
    classes = {o["c"].split(":")[0] for o in st.save(g.world)["objects"]}
    assert not classes & {"sim.game", "sim.knowledge", "sim.events", "sim.tma"}
    assert not any(c.startswith("sim.stations") for c in classes)


@pytest.mark.slow
@pytest.mark.parametrize("key", ["arktis", "clyde", "konvoj", "krig", "sundet", "duell"])
def test_the_world_goes_on_the_same_in_every_sea(key):
    """Isen (Arktis, duellen), trafiken och fisket (Clyde, sundet), konvojen och flyget, krigsskådeplatsen."""
    same_forward(key, 1, 600, 600)


@pytest.mark.slow
def test_torpedoes_in_the_water_are_saved():
    from sim.weapons import Torpedo
    same_forward("duell-torped", 0, 600, 300,
                 when=lambda g: any(isinstance(c, Torpedo) for c in g.world.contacts))


@pytest.mark.slow
def test_depth_charges_in_the_water_are_saved():
    same_forward("jagad", 0, 1200, 300, when=lambda g: bool(g.world.charges))


# ------------------------------------------------------------------ båten (2.3)
def _reachable(state: dict, start: int) -> set[int]:
    """Objekten i sparfilen som nås från objekt `start` (genom pekare)."""
    seen, todo = {start}, [start]

    def refs(v):
        if isinstance(v, dict):
            if "$r" in v:
                yield v["$r"]
            else:
                for x in v.values():
                    yield from refs(x)
        elif isinstance(v, list):
            for x in v:
                yield from refs(x)
    while todo:
        o = state["objects"][todo.pop()]
        for n in refs({k: v for k, v in o.items() if k != "c"}):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def _index(state: dict, cls: str) -> int:
    return next(i for i, o in enumerate(state["objects"]) if o["c"] == cls)


def _tags(v) -> set[str]:
    """Klasserna, funktionerna och konstanterna som står i ett objekt utan egen rad i tabellen
    (`$c`, `$e`, `$nt`, `$dc`, `$fn`, `$g`, en bunden metods `f`)."""
    out: set[str] = set()
    if isinstance(v, dict):
        for k, x in v.items():
            if k in ("$c", "$e", "$nt", "$dc", "$fn", "$g") and isinstance(x, str):
                out.add(x)
            elif k == "f" and "$bm" in v:
                out.add(x)
            else:
                out |= _tags(x)
    elif isinstance(v, list):
        for x in v:
            out |= _tags(x)
    return out


@pytest.mark.parametrize("key", ["jagad", *(pytest.param(k, marks=pytest.mark.slow)
                                           for k in ("ovning-kort", "konvoj-kort", "sundet-in"))])
def test_saved_knowledge_never_points_at_the_truth(key):
    """Designprincip 3 också i sparfilen: kunskapens del delar inga objekt med världen och har inga
    sanningens klasser, varken som objekt eller som namn i dem (uppräkningar, konstanter, metoder)."""
    from test_import_boundaries import TRUTH
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    YesBot(g).run(120)
    assert any(t.solution for t in g.knowledge.tracks.values()), "provet behöver lösningar i plottet"
    state = st.save(g.sea)
    know = _reachable(state, _index(state, "sim.knowledge:Knowledge"))
    world = _reachable(state, _index(state, "sim.world:World"))
    assert not know & world
    names = {state["objects"][i]["c"] for i in know}
    for i in know:
        names |= _tags({k: v for k, v in state["objects"][i].items() if k != "c"})
    mods = {n.split(":")[0] for n in names}
    assert "sim.tma" in mods and "sim.knowledge" in mods
    assert not {m for m in mods if m.split(".")[1] in TRUTH}, mods      # som importtestet: sim.<modul>


@pytest.mark.slow
def test_plot_solutions_and_the_report_queue_go_on_the_same():
    """Sparat när plottet har lösningar, rapporter väntar i kön och ett förslag står obesvarat."""
    def busy(g):
        return len(g.queue) > 0 and g.active_suggestion() is not None and \
            any(t.solution is not None for t in g.knowledge.tracks.values())
    same_forward("ovning-kort", 1, 600, 300, when=busy)


@pytest.mark.slow
def test_a_convoy_plot_goes_on_the_same():
    """Konvojen i plottet: sicksackens ben, grupperna och eskortens lösningar."""
    same_forward("konvoj-kort", 1, 900, 900,
                 when=lambda g: len(g.queue) > 0 and len(g.knowledge.tracks) >= 5)


# ------------------------------------------------------------------ stationerna (2.4)
def test_every_station_saves_its_own_state():
    """Kroken i `Station`: varje station lämnar sina fält, utan sina cachar (`SAVE_SKIP`), och tar dem
    tillbaka; `Game` känner ingen enskild station."""
    from sim.stations import NavigationStation
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    YesBot(g).run(120)
    nav = g.station(NavigationStation)
    nav.chart_items()                             # djupkurvorna ritade (en cache)
    assert nav._contour_items is not None and "_contour_items" not in nav.save_state()
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    for s1, s2 in zip(g.stations, g2.stations):
        assert type(s1) is type(s2) and s2.game is g2
        assert set(s1.save_state()) == set(s2.save_state()), type(s1).__name__
    assert g2.station(NavigationStation)._contour_items is None
    assert g2.chart() == g.chart()


def test_starpom_in_command_goes_on_the_same():
    """Starpom har befälet och beslutar om förslagen när spelet sparas."""
    same_forward("kuba", 1, 300, 420, orders=((60, "starpom har befälet"),))


@pytest.mark.slow
def test_steering_a_torpedo_and_reloading_go_on_the_same():
    """Navigatören följer och anfaller (`Steering`), en torped är i vattnet och tuben laddas om."""
    from sim.stations.torpedo_room.station import TorpedoRoom
    same_forward("konvoj-kort", 1, 120, 900, orders=((30, "följ S-1"), (35, "eld S-3"), (38, "ja")),
                 when=lambda g: bool(g.station(TorpedoRoom).in_water))


@pytest.mark.slow
def test_an_attack_in_progress_goes_on_the_same():
    """Navigatören styr mot skjutläget (`Attack`) när spelet sparas."""
    from sim.stations import NavigationStation
    from sim.stations.navigation.tasks import Attack
    same_forward("konvoj-kort", 1, 300, 600, orders=((30, "anfall S-1"),),
                 when=lambda g: isinstance(g.station(NavigationStation).steer, Attack))


@pytest.mark.slow
def test_a_navigation_fix_in_progress_goes_on_the_same():
    """Ett pågående uppdrag hos navigatören (`NavTask`) när spelet sparas."""
    from sim.stations import NavigationStation
    same_forward("kuba", 1, 300, 600, orders=((50, "periskopdjup"), (150, "fix")),
                 when=lambda g: bool(g.station(NavigationStation).tasks))


@pytest.mark.slow
def test_a_report_on_the_air_goes_on_the_same():
    """Radion sänder (antennen uppe) när spelet sparas."""
    same_forward("kuba", 1, 300, 600, orders=((50, "periskopdjup"), (150, "sänd rapport")),
                 when=lambda g: g.boat.sys.transmit_until > g.now)


# ------------------------------------------------------------------ alla scenarier och migreringen (2.5)
def _scenario_keys() -> list[str]:
    from sim.scenario import SCENARIOS
    return list(SCENARIOS)


def checkpoints(key: str, seed: int, forward: int = 600, cap: int = 2400) -> list[int]:
    """Spelet utan avbrott till slutet (högst `cap` s), sparat varje hel minut. Tre av sparfilerna (den första,
    den sista med minst 5 min kvar och en mitt emellan) läses in och spelas `forward` s eller till slutet:
    samma rapporter, lägen, vyer och samma sparfil varje minut som spelet som aldrig avbröts, och samma slut.
    Svarar tidpunkterna (s efter start)."""
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    a = YesBot(g, states=True)
    start, saves = g.now, {}
    while not g.over and g.now - start < cap + forward:   # sparat högst `cap` s in, spelat `forward` s förbi
        a.run(1)
        if g.now % 60 == 0 and not g.over and g.now - start <= cap:
            text = next(x for t, x in reversed(a.log) if t == g.now and x.startswith("{"))   # minutens sparfil
            saves[g.now] = (text, list(a.due))
    end = g.now
    times = sorted(t for t in saves if t <= end - min(forward, 300))
    assert len(times) >= 3, f"{key} frö {seed}: för kort spel ({end - start} s)"
    first, last = times[0], times[-1]
    mid = min(times[1:-1], key=lambda t: abs(t - (first + last) / 2))
    for t in (first, mid, last):
        text, due = saves[t]
        g2 = Game.from_state(json.loads(text))
        b = YesBot(g2, due, states=True)
        b.run(forward)
        assert g2.now == min(t + forward, end), f"{key} frö {seed}, sparat vid {t} s: slutade vid {g2.now} s"
        _same([e for e in a.log if t < e[0] <= g2.now], b.log, f"{key} frö {seed}, sparat vid {t} s")
    return [t - start for t in (first, mid, last)]


@pytest.mark.slow
@pytest.mark.parametrize("key", _scenario_keys())
def test_every_scenario_saved_at_three_times_goes_on_the_same(key):
    """Varje scenario (de korta efter överlämnandet), sparat 1 min in, mot slutet och mitt emellan."""
    first, mid, last = checkpoints(key, 2)
    assert first <= 60 and first < mid < last


@pytest.mark.slow
@pytest.mark.parametrize("save_at", [60, 600, 1500])
def test_two_boats_in_one_sea_go_on_the_same(save_at):
    """Övningsduellen (`duell-ovning`, två båtar i samma värld via `sim/sea.py`): havet sparat med båda
    spelen går vidare lika för båda båtarna."""
    from sim.sea import Sea, open_room
    games = open_room("duell-ovning", 2)
    bots = [YesBot(g) for g in games]
    for _ in range(save_at):
        for b in bots:
            b.run(1)
    text = json.dumps(games[0].to_state(), allow_nan=False)
    assert text == json.dumps(games[1].to_state(), allow_nan=False)   # samma hav
    sea2 = Sea.from_state(json.loads(text))
    assert len(sea2.games) == 2 and sea2.games[1].boat is sea2.world.boats[1]
    bots2 = [YesBot(g, b.due, states=True) for g, b in zip(sea2.games, bots)]
    for b in bots:
        b.log.clear()
        b.states = True
    for _ in range(600):
        for b1, b2 in zip(bots, bots2):
            b1.run(1)
            b2.run(1)
    assert not games[0].over and games[0].now == sea2.games[0].now == save_at + 600
    for n, (b1, b2) in enumerate(zip(bots, bots2)):
        assert b1.log
        _same(b1.log, b2.log, f"båt {n}, sparat vid {save_at} s")


def test_a_version_1_file_is_migrated():
    """En riktig sparfil i version 1 (slumpen som en lista med 625 tal), skriven av koden i M2.1."""
    from pathlib import Path
    v1 = json.loads((Path(__file__).parent / "data" / "state_v1.json").read_text())
    assert v1["version"] == 1
    r, pair, box = st.load(v1)
    assert v1["objects"][0]["random"][0] == 3          # filen som lämnades in skrivs inte om
    assert pair == (1, 2.5) and box["k"] is r
    assert [r.random() for _ in range(3)] == [0.30019070745889276, 0.9644390424048109, 0.09607195088098441]
    assert r.gauss(0, 1) == 0.9417513575273374         # gauss_next följde med


def _to_v1(state: dict) -> dict:
    """Tillbaka till version 1 (bara för provet): slumpen som lista."""
    out = json.loads(json.dumps(state))
    out["version"] = 1
    for o in out["objects"]:
        if isinstance(o.get("random"), dict):
            rs = o["random"]
            o["random"] = [rs["v"], list(st._mt_ints(rs["mt"])), rs["g"]]
    return out


def test_a_whole_game_in_version_1_migrates_and_plays_on_the_same():
    """Ett spel sparat i version 1 blir efter migreringen exakt den fil version 2 skriver, och spelar vidare
    likadant."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    a = YesBot(g)
    a.run(50)
    g.command("periskopdjup")
    a.run(100)
    g.command("sänd rapport")
    a.run(150)
    state = json.loads(json.dumps(g.to_state()))
    old = _to_v1(state)
    assert st.migrate(old) == state
    g2 = Game.from_state(old)
    b = YesBot(g2, a.due, states=True)
    a.log.clear()
    a.states, a.reports = True, 0
    a.run(300)
    b.run(300)
    _same(a.log, b.log, "kuba frö 1 i version 1")
    assert a.reports == b.reports > 0


@dataclasses.dataclass
class Grown:
    a: int
    b: list = dataclasses.field(default_factory=list)
    c: str = "ny"


def test_an_older_file_gets_new_dataclass_fields_with_their_defaults():
    state = st.save(Grown(1, [2], "x"))
    del state["objects"][0]["s"]["b"], state["objects"][0]["s"]["c"]     # sparat innan fälten fanns
    g = st.load(state)
    assert (g.a, g.b, g.c) == (1, [], "ny")


# ------------------------------------------------------------------ världspatrullen (M3.5)
@pytest.mark.slow
def test_a_long_world_patrol_saved_after_six_hours_goes_on_the_same():
    """Världspatrullen (`karibien`) sparad efter sex timmar: kalendern, rörelserna, staben per båt och
    beredskapen går vidare som om den aldrig avbrutits."""
    n, size = same_forward("karibien", 4, 6 * 3600, 2400)   # frö 3 förloras före 6 h efter krisen (3.13)
    assert n > 0 and size < 3_000_000


@pytest.mark.slow
def test_a_world_patrol_with_two_boats_is_saved_with_both():
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(2), boats=2)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=2, sea=sea) for sc in scs]
    bots = [YesBot(g) for g in games]
    for _ in range(2 * 3600):
        for b in bots:
            b.run(1)
    text = json.dumps(games[0].to_state(), allow_nan=False)
    sea2 = Sea.from_state(json.loads(text))
    th2 = sea2.games[0].scenario.theatre
    assert th2 is sea2.games[1].scenario.theatre and set(th2.assignments) == {"OWN", "OWN2"}
    bots2 = [YesBot(g, b.due, states=True) for g, b in zip(sea2.games, bots)]
    for b in bots:
        b.log.clear()
        b.states = True
    for _ in range(600):
        for b1, b2 in zip(bots, bots2):
            b1.run(1)
            b2.run(1)
    for n, (b1, b2) in enumerate(zip(bots, bots2)):
        _same(b1.log, b2.log, f"båt {n}")


def test_a_boat_saved_before_the_signal_lamp_hears_that_it_is_followed():
    """Hav sparade före ytlägets regler (sparformat 5) saknar kunskapens prenumeration på `LampSeen`: båten fick aldrig
    veta att jagaren följer den."""
    from sim.events import LampSeen
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(2), boats=2)
    sea = Sea(scs[0].world)
    for sc in scs:
        Game(sc, seed=2, sea=sea)
    old = json.loads(json.dumps(sea.to_state()))
    lamp = {"$c": "sim.events:LampSeen"}
    for o in old["objects"]:
        if o["c"] == "sim.events:EventBus":
            o["s"]["handlers"]["$d"] = [p for p in o["s"]["handlers"]["$d"] if p[0] != lamp]
    assert "_on_lamp" not in json.dumps(old)
    old["version"] = 5
    new = Sea.from_state(old)
    for g in new.games:
        g.bus.publish(LampSeen(g.now, "S-1"))
        assert g.knowledge.followed(g.now)
    for x in Sea.from_state(new.to_state()).games:              # sparat och läst igen: en gång, inte två
        assert [h.__self__ for h in x.bus._handlers[LampSeen]] == [x.knowledge]


# ------------------------------------------------------------------ prenumerationerna (ST1)
def _heard(g: Game) -> list[tuple[str, list[str]]]:
    """Spelets egna prenumerationer i bussens ordning: händelsen och metoderna, med objektet de hör till."""
    from sim.events import _saved_handler
    return [(t.__name__, [f"{type(h.__self__).__name__}.{h.__func__.__qualname__}" for h in hs if _saved_handler(h)])
            for t, hs in g.bus._handlers.items() if any(map(_saved_handler, hs))]


def _strip(state: dict, gone) -> dict:
    """Sparfilen utan prenumerationerna som `gone(händelsen, metoden)` säger, som om de kommit till senare."""
    old = json.loads(json.dumps(state))
    for o in old["objects"]:
        if o["c"] == "sim.events:EventBus":
            pairs = [[k, [h for h in hs if not gone(k["$c"].split(":")[1], h["f"].split(":")[1])]]
                     for k, hs in o["s"]["handlers"]["$d"]]
            o["s"]["handlers"]["$d"] = [p for p in pairs if p[1]]
    return old


def _world_with_a_staff_boat():
    """Ett rum i världen: en kapten på engelska, en båt med starpom i befälet och en medbåt med botkaptenen."""
    from sim.net import Room
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(2), boats=3)
    sea = Sea(scs[0].world)
    room = Room("varld", 2, games=[Game(sc, seed=2, sea=sea) for sc in scs])
    room.seats[0].connect()
    room.seats[0].speak("en")
    room.seats[1].hand_over()
    room.rest(2)
    room.staff_in(2, "st1")
    for _ in range(5):
        for g in sea.games:
            g.tick()
    return sea, room


def test_a_new_game_saved_and_loaded_has_the_same_subscriptions_in_the_same_order():
    """Ingen kommer till, ingen dubbleras och ordningen är densamma, hur många gånger havet än sparas och läses."""
    from sim.net import Room
    from sim.sea import Sea
    sea, room = _world_with_a_staff_boat()
    before = [_heard(g) for g in sea.games]
    assert room.seats[1].starpom and "Botkapten.Botkapten.hor" in dict(before[2])["ReportDelivered"]
    for _ in range(3):
        sea = Sea.from_state(json.loads(json.dumps(sea.to_state())))
        assert [_heard(g) for g in sea.games] == before
        again = Room("varld", 2, games=sea.games)           # platserna kopplar på sig själva igen, och sparas inte
        again.seats[0].connect()
        again.seats[0].speak("en")
        assert set(again.bots) == {2} and [_heard(g) for g in sea.games] == before


def test_a_boat_from_an_older_file_hears_what_came_later():
    """Hav sparade före utläggning 10 (sparformat 7) saknar stabens lägesbild, och före utläggning 9 det `PassageStation` hör:
    prenumerationerna sparas som de var, och ingen migrering lade till dem."""
    from sim.events import SituationReported
    from sim.sea import Sea
    from sim.stations.passage import PassageStation
    sea, _ = _world_with_a_staff_boat()
    late = {("SituationReported", "Knowledge._on_situation"), ("ReportDelivered", "PassageStation._on_delivered")}
    old = _strip(sea.to_state(), lambda event, method: (event, method) in late)
    assert "_on_situation" not in json.dumps(old) and "_on_delivered" in json.dumps(old)        # plottets, kvar
    old["version"] = 7
    new = Sea.from_state(old)
    for _ in range(2):
        for g in new.games:
            assert g.bus._handlers[SituationReported] == [g.knowledge._on_situation]
            assert g.bus._handlers[ReportDelivered].count(g.station(PassageStation)._on_delivered) == 1
            assert g.bus._handlers[ReportDelivered][-1] == g.station(PassageStation)._on_delivered      # sist
        new = Sea.from_state(json.loads(json.dumps(new.to_state())))


def test_every_subscription_missing_in_a_file_comes_back_but_the_logbook():
    """Vilken som helst av kunskapens, stationernas, spelets och botkaptenens får saknas. Loggboken kopplas på när kaptenen
    tar befälet, så den läggs aldrig till vid en inläsning. (Botkaptenen känns igen på att han lyssnar på rapporterna.)"""
    from sim.sea import Sea
    sea, _ = _world_with_a_staff_boat()
    want = [{t: sorted(hs) for t, hs in _heard(g)} for g in sea.games]
    state = sea.to_state()
    for odd in (0, 1):
        n = iter(range(10**6))
        new = Sea.from_state(_strip(state, lambda event, method: not method.startswith("Logbook.") and method != "Botkapten.hor"
                                      and next(n) % 2 == odd))
        assert [{t: sorted(hs) for t, hs in _heard(g)} for g in new.games] == want
    bare = Sea.from_state(_strip(state, lambda event, method: method.startswith("Logbook.")))
    assert not any("Logbook" in m for g in bare.games for _, hs in _heard(g) for m in hs)


def test_a_game_saved_during_the_watch_before_the_captain_has_no_logbook_yet():
    g = Game(build_scenario("kuba-kort", random.Random(1)), seed=1, warm_up=False)
    assert g.warmup_pending
    new = roundtrip(g)
    assert _heard(new) == _heard(g) and not any("Logbook" in m for _, hs in _heard(new) for m in hs)
    new.warm_up()
    assert sum(m.startswith("Logbook.") for _, hs in _heard(new) for m in hs) == 2


def test_a_method_overridden_since_the_file_is_not_heard_twice():
    """En station som fått en egen version av en ärvd metod: dagens metod på samma plats, inte båda."""
    from sim.events import EventBus, OrderIssued
    from sim.stations.base import Station
    from sim.stations.starpom import FirstOfficer
    xo = object.__new__(FirstOfficer)
    assert FirstOfficer._on_order_issued is not Station._on_order_issued
    bus, fresh = EventBus(), EventBus()
    bus.subscribe(OrderIssued, Station._on_order_issued.__get__(xo))
    bus.subscribe(OrderIssued, xo._on_issued)
    fresh.subscribe(OrderIssued, xo._on_order_issued)
    bus.add_missing(fresh)
    assert bus._handlers[OrderIssued] == [xo._on_order_issued, xo._on_issued]


def test_coupling_the_stations_changes_nothing_but_the_bus():
    """Inläsningen kopplar dem på en tom buss för att se vad som saknas: `attach` får bara prenumerera."""
    from sim.events import EventBus
    sea, _ = _world_with_a_staff_boat()
    before = json.dumps(sea.to_state())
    for g in sea.games:
        g._couple(EventBus())
    assert json.dumps(sea.to_state()) == before
