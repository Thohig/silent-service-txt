"""Områdenas fasta kort som statiska filer (planens 7.5, `sim/chartfile.py`): filen är sjökortets land, djupkurvor, vrak
och fyrar, och en klient som har den får bara numren över rummet; annars skickas allt som förut."""
import dataclasses
import json
import random
import re
import sys
import tracemalloc
from pathlib import Path

import pytest

from server.omrade import Area, area_path
from sim import chartfile, wire
from sim.area import AREAS
from sim.chart import Mark, Track
from sim.chartfile import DECIMALS, dump, file_name, fixed_chart, for_game, valid_name
from sim.game import Game
from sim.net import Room
from sim.remote import ChartItems, ChartTable
from sim.scenario.varld import WORLD_SCENARIOS, build_world
from sim.sea import open_room
from sim.seabed import Firth
from sim.stations.navigation.bottom import contour_items

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import kortfiler  # noqa: E402

KEY = "spelarens-nyckel-0123456789"
STATIC = {"land", "coast", "contour", "contour_label", "wreck", "light"}


def _read(text):
    """Filen tillbaka till delar, som klienten gör (web/client/src/kortfil.ts)."""
    out = []
    for g in json.loads(text)["grupper"]:
        for xy in g["xy"]:
            if g["typ"] == "Mark":
                out.append(Mark(*xy, **g["falt"]))
            else:
                out.append(Track(tuple(zip(xy[::2], xy[1::2])), **g["falt"]))
    return out


def _rounded(item):
    r = lambda c: round(c, DECIMALS)  # noqa: E731
    if isinstance(item, Mark):
        return dataclasses.replace(item, x=r(item.x), y=r(item.y))
    return dataclasses.replace(item, points=tuple((r(x), r(y)) for x, y in item.points))


def test_every_fixed_area_has_a_file_with_its_whole_chart():
    fixed = [k for k in AREAS if fixed_chart(k) is not None]
    assert {"karibien", "clyde", "kola", "nord3", "norska"} <= set(fixed)
    for key in fixed:
        f = fixed_chart(key)
        assert valid_name(f.name) == f.name and f.name.rpartition("-")[0] == key
        assert json.loads(f.text)["antal"] == len(f.items) == len(f.ids)            # inga dubbletter
        assert _read(f.text) == [_rounded(i) for i in f.items]
    styles = {i.style for i in fixed_chart("clyde").items}
    assert styles == STATIC


def test_the_last_decimal_does_not_change_the_name():
    """Pages och servern räknar kortet var för sig: sista decimalen kan skilja mellan datorer."""
    rng = random.Random(1)

    def shake(c):
        return c * (1 + rng.uniform(-1e-12, 1e-12))
    for key in ("karibien", "clyde"):
        f = fixed_chart(key)
        shaken = tuple(dataclasses.replace(i, x=shake(i.x), y=shake(i.y)) if isinstance(i, Mark) else
                       dataclasses.replace(i, points=tuple((shake(x), shake(y)) for x, y in i.points)) for i in f.items)
        assert shaken != f.items and file_name(key, dump(shaken)) == f.name


@pytest.mark.parametrize("scenario,area", WORLD_SCENARIOS.items())
def test_the_file_is_the_worlds_chart(scenario, area):
    """Det fasta kortet är precis det sjökortet visar i världens områden: samma delar i samma ordning."""
    g = Game(build_world(scenario, random.Random(5)), seed=5, truth_log=None)
    f = fixed_chart(area)
    assert for_game(f.name, g) is f
    assert tuple(i for i in g.chart().items if getattr(i, "style", None) in STATIC) == f.items


def test_a_chart_that_is_not_the_boats_is_not_used():
    g = Game(build_world("karibien", random.Random(5)), seed=5, truth_log=None)
    name = fixed_chart("karibien").name
    old = "karibien-" + "0" * 12
    for wrong in (None, "", 7, ["karibien"], "../x", "karibien", old, fixed_chart("clyde").name, "atlantis-" + "0" * 12):
        assert for_game(wrong, g) is None
    g.knowledge.bathymetry = dataclasses.replace(g.knowledge.bathymetry, base=g.knowledge.bathymetry.base + 1)
    assert for_game(name, g) is None                        # ett sparat hav med ett äldre kort
    duel = open_room("duell-ovning", 3)[0]                  # kortet dras ur fröet: ingen fil
    assert all(for_game(fixed_chart(k).name, duel) is None for k in ("nord3", "kola"))


def test_only_the_numbers_go_when_the_client_has_the_chart(tmp_path):
    f = fixed_chart("karibien")
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=7, now=0.0)
    out = a.enter(1, KEY, None, f.name)
    assert json.loads(out[0][2])["hello"]["kort"] == f.name
    packet = wire.loads(out[1][2])["push"]["views"]["chart"]
    assert not [e for e in packet["new"] if getattr(e[1], "style", None) in STATIC]
    table, game = ChartTable(f.items), a.room.games[0]
    assert table.unpack(packet) == game.chart()
    small = len(out[1][2])
    game.command("kurs 090")
    for _ in range(3):                                      # och inte senare heller
        game.tick()
        packet = wire.loads(a.conns[1].push())["push"]["views"]["chart"]
        assert not [e for e in packet["new"] if getattr(e[1], "style", None) in STATIC]
        assert table.unpack(packet) == game.chart()
    a.leave(1)
    for name in (None, "karibien-" + "0" * 12):             # utan filen, eller med en äldre: allt skickas
        out = a.enter(2, KEY, None, name)
        assert "kort" not in json.loads(out[0][2])["hello"]
        assert ChartTable().unpack(wire.loads(out[1][2])["push"]["views"]["chart"]) == game.chart()
        assert len(out[1][2]) > small + 400_000
        a.leave(2)


def test_the_fixed_parts_keep_their_numbers_when_the_tables_forget(monkeypatch):
    """Gallringen (`pruned`) och omstarten (`reset`) gäller bara det som skickats: filens delar har kvar sina nummer."""
    f = fixed_chart("clyde")
    room = Room("clyde-varld", 5, games=[Game(build_world("clyde-varld", random.Random(5)), seed=5, truth_log=None)])
    view = room.games[0].chart()
    monkeypatch.setattr(ChartItems, "LIMIT", len(f.items) + len(view.items) + 300)
    monkeypatch.setattr(ChartItems, "PRUNE_SLACK", -len(f.items) - len(view.items))    # gallra i varje sändning
    items, table = ChartItems(f), ChartTable(f.items)
    resets = 0
    for n in range(400):
        moved = dataclasses.replace(view, items=view.items + [Mark(n, 1.0, "@", "own")])
        packet = wire.loads(wire.dumps(items.pack(moved)))
        assert packet["pruned"] and len(packet["new"]) < 100
        resets += packet["reset"]
        assert table.unpack(packet) == moved
    assert resets >= 1


@pytest.fixture
def one_sea():
    """Som i områdets process: ett hav, så att kortets delar är samma objekt i filen och hos båtarna (`contour_items` minns fyra kort)."""
    contour_items.cache_clear()
    fixed_chart.cache_clear()
    yield
    fixed_chart.cache_clear()


def test_boats_in_the_same_sea_share_the_fixed_chart(one_sea):
    """Minnet per kapten (UT3): kortets delar och nummer finns en gång i havet (Clyde ~32 000 delar, förut 5,5 MB per båt)."""
    f = fixed_chart("clyde")
    view = Game(build_world("clyde-varld", random.Random(5)), seed=5, truth_log=None).chart()
    ids = dict(f.ids)
    ChartItems(f).pack(view)                                # det som räknas en gång per hav
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        boats = [ChartItems(f) for _ in range(4)]
        packets = [b.pack(view)["ids"] for b in boats]
        assert tracemalloc.get_traced_memory()[0] - before < 4 * 500_000
    finally:
        tracemalloc.stop()
    assert packets[0] == packets[1] and f.ids == ids        # det delade ändras aldrig


def test_the_boats_old_parts_are_forgotten_whatever_the_size_of_the_chart(one_sea):
    """Det som fallit ur vyn glöms efter båtens egna delar: förut fick ~33 000 gamla ligga kvar per båt i Clyde."""
    f = fixed_chart("clyde")
    view = Game(build_world("clyde-varld", random.Random(5)), seed=5, truth_log=None).chart()
    items, table = ChartItems(f), ChartTable(f.items)
    own = len(view.items) - len(f.items)
    for n in range(12):
        moved = dataclasses.replace(view, items=view.items + [Mark(n, k / 100, "@", "own") for k in range(100)])
        assert table.unpack(items.pack(moved)) == moved
        assert len(items.ids) <= 2 * (own + 100) + ChartItems.PRUNE_SLACK
    assert len(items.by_id.map) <= 2 * len(items.ids) + 2 * ChartItems.PRUNE_SLACK + 200


def test_a_fixed_part_that_left_the_view_gets_a_new_number_after_pruning(monkeypatch):
    """Klienten glömmer vid `pruned` allt som inte är med, också kortets delar: kommer en tillbaka skickas den."""
    f = fixed_chart("karibien")
    monkeypatch.setattr(ChartItems, "PRUNE_SLACK", 0)
    view = Game(build_world("karibien", random.Random(5)), seed=5, truth_log=None).chart()
    gone = f.items[3]
    less = dataclasses.replace(view, items=[i for i in view.items if i != gone])
    items, table, other = ChartItems(f), ChartTable(f.items), ChartItems(f)
    marks = [Mark(n, 2.0, "@", "own") for n in range(3 * len(view.items))]
    for v in (view, dataclasses.replace(view, items=view.items + marks), less, view, less, view):
        assert table.unpack(items.pack(v)) == v
    assert items.ids[gone] >= len(f.items) and not items.base
    assert not other.pack(view)["pruned"] and other.base is f.ids and len(f.ids) == len(f.items)     # de andra båtarna märker inget


def test_the_same_firth_shares_its_grid():
    """Botten och kortet ur sparfilen är andra objekt än områdets, med samma rutnät (6 MB)."""
    a = next(x for x in fixed_chart("clyde").chart.features if isinstance(x, Firth))
    b = dataclasses.replace(a)
    assert a is not b and a._grid[1] is b._grid[1]


def test_the_site_gets_a_file_per_area_and_the_list(tmp_path):
    (tmp_path / "kort").mkdir()
    (tmp_path / "kort" / "karibien-gammal.json").write_text("{}")
    out = kortfiler.build(tmp_path)
    names = json.loads((out / "kort.json").read_text())
    assert names == {k: fixed_chart(k).name for k in AREAS if fixed_chart(k)}
    assert {p.name for p in out.iterdir()} == {"kort.json"} | {f"{n}.json" for n in names.values()}
    assert all((out / f"{n}.json").read_text(encoding="utf-8") == fixed_chart(k).text for k, n in names.items())
    assert re.fullmatch(r"[a-z0-9-]+", names["karibien"]) and chartfile.HASH_CHARS == 12
