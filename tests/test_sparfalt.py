"""Sparfilens fält (ST1): ett nytt fält som en äldre fil saknar faller här med sitt namn (`tests/sparfalt.py`)."""
from __future__ import annotations

import dataclasses
import random
from typing import NamedTuple

import sparfalt

from sim.state import FORMAT_VERSION, MIGRATIONS


def test_every_saved_field_is_known_or_has_a_value_in_older_files():
    left = sparfalt.problems(sparfalt.needed(), sparfalt.read(), FORMAT_VERSION, MIGRATIONS)
    assert not left, "\n" + "\n".join(left)


def test_a_saved_sea_has_no_field_the_source_does_not_show():
    """Det som sätts utifrån syns inte i klassens metoder, men i filen."""
    from sim.game import Game
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(1), boats=2)
    sea = Sea(scs[0].world)
    for sc in scs:
        Game(sc, seed=1, sea=sea)
    for _ in range(30):
        for g in sea.games:
            g.tick()
    found, listed = sparfalt.classes(), sparfalt.read()
    tags = {cls: tag for tag, (cls, _) in found.items()}
    odd = set()
    for o in sea.to_state()["objects"]:
        if o["c"] in found and "s" in o and o["c"] != "sim.events:EventBus":        # bussen sparas i en egen form
            cls = found[o["c"]][0]
            known = set().union(*(listed["klasser"][tags[k]] for k in cls.__mro__ if k in tags))
            known |= set().union(*(sparfalt.packed(k) for k in cls.__mro__ if k in tags))
            odd |= {f"{o['c']}.{name}" for name in o["s"] if name not in known and sparfalt.bare(cls, name)
                    and f"{o['c']}.{name}" not in listed["migrerade"]}
        else:
            assert "s" not in o or o["c"] == "sim.events:EventBus", f"{o['c']} sparas men räknas inte (sparfalt.UNSAVED)"
    assert not odd, f"fält som sätts utanför klassen, utan värde i den: {sorted(odd)}"


# ------------------------------------------------------------------ vakten själv
class Plain:
    given = 0

    def __init__(self):
        self.old = self.new = self.given = 1


@dataclasses.dataclass
class Data:
    old: int
    new: int
    given: int = 0
    many: list = dataclasses.field(default_factory=list)


@dataclasses.dataclass(slots=True)
class Slots:
    old: int
    given: int = 0


class Packs:
    """Som `SonarRoom`: ett namn som bara står i filen."""
    def save_state(self):
        return {"old": 1}

    def load_state(self, state):
        self.__dict__.update(state)


class Reads(Packs):
    def save_state(self):
        return {**super().save_state(), "old": [], "tight": {"inner": 1}}

    def load_state(self, state):
        tight = state.pop("tight", {})
        super().load_state(state)
        self.old = tight


class Forgets(Packs):
    def save_state(self):
        return {**super().save_state(), "tight": 1, "strict": 2}

    def load_state(self, state):
        state.pop("strict")
        super().load_state(state)


class GivenMixin:
    def step(self):
        self.x = self.y = 1


class Host(GivenMixin):
    x = 0


class Heir(Plain):
    pass


class Point(NamedTuple):
    old: int
    new: int


def _needed(monkeypatch, *which, **own):
    here = {f"t:{c.__name__}": (c, own.get(c.__name__, set())) for c in which or (Plain, Data, Slots, GivenMixin, Host)}
    monkeypatch.setattr(sparfalt, "classes", lambda: here)
    return sparfalt.needed()


def test_only_fields_without_a_value_are_needed(monkeypatch):
    now = _needed(monkeypatch, Plain={"old", "new", "given"}, GivenMixin={"x", "y"})
    assert now == {"t:Plain": {"old", "new"}, "t:Data": {"old", "new"}, "t:Slots": {"old"}, "t:GivenMixin": {"y"}, "t:Host": set()}


def test_a_name_only_in_the_file_is_known_when_the_loading_takes_it_out_with_a_default():
    assert sparfalt.packed(Reads) == {"tight"} and sparfalt.packed(Packs) == set()
    assert sparfalt.written(Forgets) == {"tight", "strict"} and sparfalt.packed(Forgets) == set()    # blir ett fält, eller fattas i en äldre fil


def test_the_sonar_room_is_the_one_that_packs():
    from sim.stations.sonar_room import SonarRoom
    assert {cls: sparfalt.packed(cls) for cls, _ in sparfalt.classes().values() if sparfalt.packed(cls)} == {SonarRoom: {"packed_sounds"}}


def _to_9(state):
    return {**state, "new": "new"}


def test_a_new_field_falls_with_its_name_until_it_has_a_value_or_a_migration(monkeypatch):
    now = _needed(monkeypatch, Plain, Plain={"old", "new"})
    listed = {"klasser": {"t:Plain": {"old"}}, "migrerade": {}}
    left = sparfalt.problems(now, listed, 8, {})
    assert len(left) == 1 and left[0].startswith("t:Plain.new: nytt fält")
    listed["migrerade"]["t:Plain.new"] = 9
    assert "nämner inte" in sparfalt.problems(now, listed, 8, {})[0]                 # versionen är inte höjd
    assert not sparfalt.problems(now, listed, 9, {8: _to_9})
    assert "nämner inte" in sparfalt.problems(now, listed, 9, {8: _needed})[0]       # en annan migrering
    assert sparfalt.problems({}, {"klasser": {"t:Plain": set()}, "migrerade": {}}, 8, {})[0].startswith("t:Plain: klassen är borta")
    assert "ny klass" in sparfalt.problems(now, {"klasser": {}, "migrerade": {}}, 8, {})[0]


def test_the_script_never_puts_a_new_field_in_the_list(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sparfalt, "FILE", tmp_path / "f.json")
    sparfalt.write({"klasser": {"t:Plain": {"old", "gone"}, "t:Gone": {"x"}}, "migrerade": {}})
    _needed(monkeypatch, Plain, Data, Plain={"old", "new"})
    assert sparfalt.main() == 1 and "t:Plain.new: nytt fält" in capsys.readouterr().out
    assert sparfalt.read()["klasser"] == {"t:Plain": {"old"}, "t:Data": {"old", "new"}}


def _run(monkeypatch, tmp_path, listed, **migrated):
    """Vaktens svar före skriptet, och listan som skriptet lämnar."""
    monkeypatch.setattr(sparfalt, "FILE", tmp_path / "f.json")
    sparfalt.write({"klasser": listed, "migrerade": migrated})
    left = sparfalt.problems(sparfalt.needed(), sparfalt.read(), 8, {7: _to_9})
    return [x for x in left if "nytt fält" in x], sparfalt.main(), sparfalt.read()["klasser"]


def test_a_new_mixin_or_base_does_not_hide_a_new_field_in_a_known_class(monkeypatch, tmp_path):
    _needed(monkeypatch, GivenMixin, Host, GivenMixin={"x", "y"})                    # x har ett värde i Host
    left, code, after = _run(monkeypatch, tmp_path, {"t:Host": set()})
    assert len(left) == 1 and left[0].startswith("t:GivenMixin.y: nytt fält")
    assert code == 1 and after == {"t:GivenMixin": set(), "t:Host": set()}
    _needed(monkeypatch, Plain, Heir, Plain={"new"})                                 # en vanlig basklass
    left, code, _ = _run(monkeypatch, tmp_path, {"t:Heir": set()})
    assert len(left) == 1 and left[0].startswith("t:Plain.new: nytt fält") and code == 1


def test_a_field_that_only_moved_to_a_new_mixin_is_not_new(monkeypatch, tmp_path):
    _needed(monkeypatch, GivenMixin, Host, GivenMixin={"y"})
    assert _run(monkeypatch, tmp_path, {"t:Host": {"y"}}) == ([], 0, {"t:GivenMixin": {"y"}, "t:Host": set()})
    assert _run(monkeypatch, tmp_path, {}) == ([], 0, {"t:GivenMixin": {"y"}, "t:Host": set()})      # båda är nya


def test_a_field_the_base_already_has_is_not_new_in_the_heir(monkeypatch, tmp_path):
    from sim import state
    _needed(monkeypatch, Plain, Heir, Plain={"old", "new"}, Heir={"new"})
    left, code, _ = _run(monkeypatch, tmp_path, {"t:Plain": {"old", "new"}, "t:Heir": set()})
    assert not left and code == 0
    monkeypatch.setitem(state.MIGRATIONS, 7, _to_9)                                  # basens migrering ger det
    left, code, after = _run(monkeypatch, tmp_path, {"t:Plain": {"old"}, "t:Heir": set()}, **{"t:Plain.new": 8})
    assert not left and code == 0 and after == {"t:Plain": {"old"}, "t:Heir": set()}


def test_a_new_field_in_a_tuple_falls(monkeypatch, tmp_path):
    _needed(monkeypatch, Point)
    left, code, _ = _run(monkeypatch, tmp_path, {"t:Point": {"old"}})
    assert len(left) == 1 and left[0].startswith("t:Point.new: nytt fält") and code == 1
