"""Havet är aldrig tyst (M3b 3.9): fiskelägena efter kalendern och handeln i lederna i världspatrullen."""
import dataclasses
import json
import random

import pytest

from sim import state as st
from sim.area import KARIBIEN, KARIBIEN_KRIG, Calendar, Event, Ground
from sim.entities import Vessel
from sim.fishing import Fisherman, FishingFleet
from sim.geo import distance
from sim.scenario import build_scenario
from sim.ship import ShipState
from sim.traffic import MerchantAI, TrafficDef, TrafficGenerator

DAY = 24 * 3600


def test_the_grounds_add_fishing_trips_and_move_nothing_else_in_the_calendar():
    bare = dataclasses.replace(KARIBIEN, grounds=())
    for seed in range(6):
        cal = KARIBIEN.calendar(random.Random(seed), 2 * DAY)
        other = [e for e in cal.events if e.kind != "fiske"]
        assert other == bare.calendar(random.Random(seed), 2 * DAY).events
        trips = [e for e in cal.events if e.kind == "fiske"]
        for g in KARIBIEN.grounds:
            mine = [e for e in trips if e.where == g.name]
            assert mine and all(e.stay_s > 0 and e.t + e.stay_s > 0 for e in mine)


def test_night_boats_are_out_at_night_and_day_boats_by_day():
    """Ett fiskeläge med bara nattbåtar: ute kl 02 varje natt, inte kl 12 (start kl 06.30, klockan ur kalendern)."""
    g = Ground("prov", box=(0, 0, 1, 1), home=(0, -5), night=(2, 2), jitter_s=1800)
    area = dataclasses.replace(KARIBIEN, routes=(), anchorages=(), grounds=(g,))
    cal = area.calendar(random.Random(1), 3 * DAY)
    start = area.start_clock

    def out(clock: int, day: int) -> int:
        t = day * DAY + clock - start
        return sum(e.t <= t < e.t + e.stay_s for e in cal.events)
    for day in range(2):
        assert out(2 * 3600, day + 1) == 2 and out(12 * 3600, day) == 0


def test_a_fisherman_goes_out_trawls_on_its_ground_goes_home_and_is_removed_far_from_the_boats():
    sc = build_scenario("karibien", random.Random(1))
    w = sc.world
    w.contacts = [v for v in w.contacts if v.side == "own"]
    w.ais, w.spawners = [], []
    boat = w.boats[0]
    boat.state.x, boat.state.y, boat.state.speed = 55.0, 55.0, 0.0
    boat.state.order_speed(0)
    ground = Ground("prov", box=(10.0, 10.0, 14.0, 14.0), home=(0.0, 0.0))
    fleet = FishingFleet()
    v = fleet.sail(w, Event(w.time, "fiske", "prov", 0.5, stay_s=3 * 3600), ground)
    ai = fleet.boats[0]
    assert ai.phase == "out" and distance(v.state.x, v.state.y, 0, 0) < 1
    phases, inside = set(), 0
    for _ in range(6 * 3600):
        w.tick()
        fleet.step(w)
        phases.add(ai.phase)
        if ai.phase == "fishing":
            inside += 10 - 1 <= v.state.x <= 14 + 1 and 10 - 1 <= v.state.y <= 14 + 1
        if v not in w.contacts:
            break
    assert phases == {"out", "fishing", "home"} and inside > 3600
    assert v not in w.contacts and ai not in w.ais and not fleet.boats


def test_a_fisherman_already_out_at_start_lies_on_its_ground():
    sc = build_scenario("karibien", random.Random(2))
    w = sc.world
    ground = Ground("prov", box=(10.0, 10.0, 14.0, 14.0), home=(0.0, 0.0))
    fleet = FishingFleet()
    v = fleet.sail(w, Event(w.time - 5 * 3600, "fiske", "prov", 0.3, stay_s=8 * 3600), ground)
    assert fleet.boats[0].phase == "fishing" and 10 <= v.state.x <= 14 and 10 <= v.state.y <= 14
    assert fleet.sail(w, Event(w.time - 20 * 3600, "fiske", "prov", 0.3, stay_s=3600), ground) is None


def test_merchants_out_of_the_world_are_removed_but_the_scenarios_keep_theirs():
    sc = build_scenario("karibien", random.Random(1))
    w = sc.world
    gen = next(s for s in w.spawners if isinstance(s, TrafficGenerator))
    assert gen.tdef.remove_out_nm is not None and KARIBIEN_KRIG.traffic.remove_out_nm is None
    boat = w.boats[0]
    far = Vessel("HX", "merchant", ShipState(x=w.size_nm + 10, y=30.0, course=90, speed=10), side="neutral")
    near = Vessel("HY", "merchant", ShipState(x=-8.0, y=boat.state.y, course=270, speed=10), side="neutral")
    boat.state.x = 2.0
    for v in (far, near):
        w.contacts.append(v)
        w.ais.append(MerchantAI(v, random.Random(1), None, (0, 0), False, 10))
    gen._remove_gone(w)
    assert far not in w.contacts and near in w.contacts      # nära båten: kvar
    keep = TrafficGenerator(TrafficDef(lanes=()), random.Random(1))
    w.contacts.append(far)
    keep.step(w)
    assert far in w.contacts


def _civil_inside(w) -> tuple[int, int]:
    s = w.size_nm
    inside = [v for v in w.contacts if not v.sunk and -1 <= v.state.x <= s + 1 and -1 <= v.state.y <= s + 1]
    return (sum(v.kind == "fishing" for v in inside), sum(v.kind == "merchant" for v in inside))


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(1, 5))
def test_the_world_is_never_empty_of_fishermen_and_merchants(seed):
    """Varje timme under ett dygn, flera frön: fiskebåtar och handelsfartyg i området; havet fylls inte (de som
    gått ut tas bort)."""
    sc = build_scenario("karibien", random.Random(seed))
    w = sc.world
    counts = []
    for _ in range(24):
        for _ in range(3600):
            w.tick()
        counts.append((*_civil_inside(w), len(w.contacts)))
    fishing = [f for f, _, _ in counts]
    merchants = [m for _, m, _ in counts]
    assert min(fishing) >= 1 and sum(fishing) / len(fishing) >= 4, counts
    assert min(merchants) >= 3, counts
    assert max(n for _, _, n in counts) < 90, counts


def test_the_fleet_is_saved_with_the_world():
    sc = build_scenario("karibien", random.Random(3))
    w = sc.world
    for _ in range(600):
        w.tick()
    th = sc.theatre
    assert th.fleet.boats
    w2 = st.load(json.loads(json.dumps(st.save(w))))
    ids = [a.vessel.id for a in th.fleet.boats]
    th2 = next(s for s in w2.spawners if hasattr(s, "fleet"))
    assert [a.vessel.id for a in th2.fleet.boats] == ids
    assert all(a.vessel in w2.contacts and a in w2.ais for a in th2.fleet.boats)
