"""Torpedrummet som rum (R2, `sim/stations/torpedo_room/compartment.py`): laddningen steg för steg, skottet, tråden."""
import random

import pytest

from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.torpedo_room import TorpedoRoom
from sim.stations.torpedo_room import compartment
from sim.stations.torpedo_room.common import RELOAD_QUIET_S, RELOAD_S, Running


def _room(key="kuba", seed=1):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    for _ in range(20):
        g.tick()
    g.command("gå 1")
    return g, g.station(TorpedoRoom)


def _view(g):
    g.invalidate_views()
    v = g.rooms()
    return {x.key: x.text for x in v.lines}, {c.name: c for c in v.cues}


def _run(st, tube=2, **kw):
    return Running(1, tube, "53-62T", None, 90.0, st.now, None, st.now + 600, **kw)


def test_the_tubes_and_racks_are_the_stations_own():
    g, st = _room()
    lines, cues = _view(g)
    for t in st.tubes:
        assert f"{t.n} " + {"T-5": "T-5 (kärnladdning)"}.get(t.load, t.load or "tom") in lines["torp.tubes"]
    assert str(st.inventory["53-61"]) + " 53-61" in lines["torp.racks"]
    assert set(cues) == {"torpedrum"}
    st.inventory = dict.fromkeys(st.inventory, 0)
    assert _view(g)[0]["torp.racks"] == "Ställen är tomma."


@pytest.mark.parametrize("quiet", [False, True])
def test_the_reload_goes_step_by_step_and_slower_in_silence(quiet):
    g, st = _room()
    total = RELOAD_QUIET_S if quiet else RELOAD_S
    t = st.tubes[0]
    t.load, t.loading, t.quiet, t.ready_t = None, "53-61", quiet, st.now + total
    seen = []
    for e in range(0, total, 5):
        t.ready_t = st.now + total - e
        lines, cues = _view(g)
        step = next(k for k in lines if k.startswith("torp.load."))
        seen += [step] if step not in seen else []
        if step == "torp.load.lift":
            assert cues["katting"].level == (0.4 if quiet else 1.0) and cues["katting"].t <= st.now
            assert ("trasor" in lines[step]) == quiet
        else:
            assert "katting" not in cues
        assert "laddas med 53-61" in lines["torp.tubes"]
    assert seen == ["torp.load.lift", "torp.load.in", "torp.load.set", "torp.load.check"]
    t.load, t.loading, t.ready_t = "53-61", None, st.now
    lines, cues = _view(g)
    assert "laddad" in lines["torp.load.done"] and cues["baklucka"].t == st.now
    t.ready_t = st.now - compartment.DONE_S - 1
    assert "torp.load.done" not in _view(g)[0]


def test_a_real_reload_ends_with_the_door():
    g, st = _room()
    st.tubes[0].load = None
    g.command("ladda tub 1 53-61")
    seen = set()
    for _ in range(RELOAD_QUIET_S + 30):
        g.tick()
        seen |= {k for k in _view(g)[0] if k.startswith("torp.load.")}
        if "torp.load.done" in seen:
            break
    assert seen == {f"torp.load.{s}" for s in ("lift", "in", "set", "check", "done")}


def test_the_shot_is_felt_and_the_tube_drains():
    g, st = _room()
    r = _run(st)
    st.in_water.append(r)
    lines, cues = _view(g)
    assert "Tryckluften" in lines["torp.shot"] and "tub 2" in lines["torp.shot"]
    assert cues["skott_inne"].t == st.now
    r.launch_t = st.now - compartment.SHOT_S - 1
    lines, cues = _view(g)
    assert "torp.drain" in lines and "torp.shot" not in lines and "skott_inne" not in cues
    # en salva: båda tuberna
    r.launch_t = st.now
    st.in_water.append(_run(st, tube=4))
    assert "tuberna 2 och 4" in _view(g)[0]["torp.shot"]


def test_the_drum_runs_while_the_wire_lives():
    g, st = _room()
    r = _run(st, wired=True)
    st.in_water.append(r)
    lines, cues = _view(g)
    assert "tub 2" in lines["torp.wire"] and "tradtrumma" in cues
    r.wired, r.wire_end_t = False, st.now
    lines, cues = _view(g)
    assert "torp.wire_off" in lines and "torp.wire" not in lines and "tradtrumma" not in cues


def test_the_room_is_only_seen_from_inside():
    g, st = _room()
    st.in_water.append(_run(st, wired=True))
    g.command("gå 5")
    lines, cues = _view(g)
    assert not any(k.startswith("torp.") for k in lines) and "tradtrumma" not in cues
