"""Havet är aldrig tyst (M3b 3.9): fiskelägena efter kalendern och handeln i lederna i världspatrullen."""
import dataclasses
import json
import random

import pytest

from sim import state as st
from sim.area import KARIBIEN, KARIBIEN_KRIG, Calendar, Event, Ground
from sim.entities import Vessel
from sim.fishing import PORT_MAX, Fisherman, FishingFleet
from sim.geo import distance
from sim.scenario import build_scenario
from sim.ship import ShipState
from sim.traffic import MerchantAI, TrafficDef, TrafficGenerator

DAY = 24 * 3600


def test_the_grounds_add_fishing_trips_and_move_nothing_else_in_the_calendar():
    bare = dataclasses.replace(KARIBIEN, grounds=(), subs=())
    for seed in range(6):
        cal = KARIBIEN.calendar(random.Random(seed), 2 * DAY)
        # ubåtarna (3.12) och krisen (3.13) drar efter fiskelägena
        other = [e for e in cal.events if e.kind not in ("fiske", "ubåt", "kris")]
        assert other == [e for e in bare.calendar(random.Random(seed), 2 * DAY).events if e.kind != "kris"]
        trips = [e for e in cal.events if e.kind == "fiske"]
        for g in KARIBIEN.grounds:
            mine = [e for e in trips if e.where == g.name]
            assert mine and all(e.stay_s > 0 and e.t + e.stay_s > 0 for e in mine)


def test_night_boats_are_out_at_night_and_day_boats_by_day():
    """Ett fiskeläge med bara nattbåtar: ute kl 02 varje natt, inte kl 12 (start kl 06.30, klockan ur kalendern)."""
    g = Ground("prov", box=(0, 0, 1, 1), home=(0, -5), night=(2, 2), jitter_s=1800)
    area = dataclasses.replace(KARIBIEN, routes=(), anchorages=(), grounds=(g,), subs=())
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
    assert phases == {"out", "fishing", "home", "port"} and inside > 3600
    assert v not in w.contacts and ai not in w.ais and not fleet.boats


def test_fishermen_home_near_a_boat_lie_still_and_the_first_home_goes_in():
    """Hemma nära en båt: fiskebåten ligger förtöjd och stilla (styr inte runt i hamnen), och fler än `PORT_MAX`
    vid samma hamn ⇒ den som kom först tas bort, så att flottan inte växer medan båten ligger kvar."""
    sc = build_scenario("karibien", random.Random(1))
    w = sc.world
    w.contacts = [v for v in w.contacts if v.side == "own"]
    w.ais, w.spawners = [], []
    boat = w.boats[0]
    boat.state.x, boat.state.y, boat.state.speed = 0.0, 5.0, 0.0       # 5 nm från hamnen
    boat.state.order_speed(0)
    ground = Ground("prov", box=(0.0, 8.0, 1.0, 9.0), home=(0.0, 0.0))
    fleet = FishingFleet()
    for i in range(PORT_MAX + 2):
        fleet.sail(w, Event(w.time - 3 * 3600 + 600 * i, "fiske", "prov", 0.1 * (i + 1), stay_s=2 * 3600), ground)
    first = fleet.boats[0]
    for _ in range(3 * 3600):
        boat.state.x, boat.state.y = 0.0, 5.0
        w.tick()
        fleet.step(w)
    assert len(fleet.boats) == PORT_MAX and first not in fleet.boats and first.vessel not in w.contacts
    for ai in fleet.boats:
        s = ai.vessel.state
        assert ai.phase == "port" and s.speed == 0.0 and distance(s.x, s.y, 0, 0) < 1.0


@pytest.mark.slow
@pytest.mark.parametrize("seed", (1, 2))
def test_the_fleet_does_not_grow_while_a_boat_lies_off_the_fishing_port(seed):
    """Båten ligger kvar i kanalen, 12 nm från kustbankens hamn, i 48 h: flottan går upp och ned med dygnet men
    växer inte (förut 8 ⇒ 25 och 15 ⇒ 23), och högst `PORT_MAX` ligger förtöjda vid en hamn, stilla."""
    sc = build_scenario("karibien", random.Random(seed))
    w = sc.world
    b = w.boats[0]
    b.state.order_speed(0)
    sizes = []
    for _ in range(48):
        for _ in range(3600):
            b.state.x, b.state.y, b.state.speed = 30.0, 6.0, 0.0
            w.tick()
        sizes.append(len(sc.theatre.fleet.boats))
        port = [a for a in sc.theatre.fleet.boats if a.phase == "port"]
        homes = {a.home for a in port}
        assert all(sum(a.home == h for a in port) <= PORT_MAX for h in homes)
        assert all(a.vessel.state.speed == 0.0 for a in port if a.moor is not None)
        assert sum(a.moor is None for a in port) <= 1            # högst en som saktar in just nu
    assert max(sizes) <= 21 and max(sizes[24:]) <= max(sizes[:24]) + 5, (seed, sizes)   # förut 25, växande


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
