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
from sim.events import ReportDelivered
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


def test_dict_and_set_order_is_kept():
    d = {"b": 1, "a": 2, "c": 3}
    out = roundtrip(Thing(d=d, keys={5: 0, 1: 0, 3: 0}))
    assert list(out.d) == ["b", "a", "c"] and list(out.keys) == [5, 1, 3]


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


# ------------------------------------------------------------------ hela spel
class YesBot:
    """Ja-boten ur `fingeravtryck.py`: svarar ja 20 s efter varje förslag och antecknar allt som syns."""

    def __init__(self, g: Game, due: list[int] | None = None):
        self.g, self.due, self.log = g, list(due or ()), []
        g.bus.subscribe(ReportDelivered, self.on)

    def on(self, e: ReportDelivered) -> None:
        r = e.report
        self.log.append(repr((self.g.now, r.role, r.type, sorted(r.data.items(), key=lambda kv: kv[0]), r.text)))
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
                self.log.append(repr((s.x, s.y, s.depth, s.course, s.speed)))
            if g.now % 300 == 0:
                snap = dataclasses.replace(g.status(), changing=tuple(sorted(g.status().changing)))
                self.log.append(repr((snap, g.chart(), g.profile(), g.sonar(), g.systems())))


def same_forward(key: str, seed: int, save_at: int, forward: int) -> tuple[int, int]:
    """Spelet sparat efter `save_at` s och inläst ger samma rapporter, lägen och vyer i `forward` s som
    det som fortsatte utan att sparas. Svarar (rader jämförda, sparfilens byte)."""
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    a = YesBot(g)
    a.run(save_at)
    text = json.dumps(g.to_state(), allow_nan=False)
    g2 = Game.from_state(json.loads(text))
    assert g2.now == g.now and g2.world is g2.sea.world and g2.boat is g2.world.boats[0]
    b = YesBot(g2, a.due)
    a.log.clear()
    a.run(forward)
    b.run(forward)
    for i, (x, y) in enumerate(zip(a.log, b.log)):
        assert x == y, f"{key} frö {seed}, sparat vid {save_at} s: rad {i} skiljer"
    assert len(a.log) == len(b.log)
    return len(a.log), len(text)


def test_a_saved_game_gives_the_same_reports_forward():
    n, _ = same_forward("kuba", 1, 300, 300)
    assert n > 5
