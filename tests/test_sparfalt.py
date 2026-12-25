"""Sparfilens fält (ST1): ett nytt fält som en äldre fil saknar faller här med sitt namn (`tests/sparfalt.py`)."""
from __future__ import annotations

import dataclasses
import random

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


class GivenMixin:
    def step(self):
        self.x = self.y = 1


class Host(GivenMixin):
    x = 0


def _needed(monkeypatch, **own):
    here = {f"t:{c.__name__}": (c, own.get(c.__name__, set())) for c in (Plain, Data, Slots, GivenMixin, Host)}
    monkeypatch.setattr(sparfalt, "classes", lambda: here)
    return sparfalt.needed()


def test_only_fields_without_a_value_are_needed(monkeypatch):
    now = _needed(monkeypatch, Plain={"old", "new", "given"}, GivenMixin={"x", "y"})
    assert now == {"t:Plain": {"old", "new"}, "t:Data": {"old", "new"}, "t:Slots": {"old"}, "t:GivenMixin": {"y"}, "t:Host": set()}


def _to_9(state):
    return {**state, "new": "new"}


def test_a_new_field_falls_with_its_name_until_it_has_a_value_or_a_migration(monkeypatch):
    now = {"t:Plain": {"old", "new"}}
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
    monkeypatch.setattr(sparfalt, "needed", lambda: {"t:Plain": {"old", "new"}, "t:New": {"a"}})
    assert sparfalt.main() == 1 and "t:Plain.new: nytt fält" in capsys.readouterr().out
    assert sparfalt.read()["klasser"] == {"t:Plain": {"old"}, "t:New": {"a"}}
