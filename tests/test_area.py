"""Havsområdena och kalendern (`sim/area.py`, M3)."""
import json
import random

from sim import state as st
from sim.area import AREAS, KARIBIEN, KARIBIEN_KRIG, Calendar

DAY = 24 * 3600


def test_the_war_patrol_builds_its_sea_from_the_area():
    from sim.scenario import build_scenario
    sc = build_scenario("krig", random.Random(1))
    env = sc.world.env
    assert (env.lat, env.lon) == KARIBIEN_KRIG.place and env.clock_start == KARIBIEN_KRIG.start_clock
    assert sc.area_name == KARIBIEN_KRIG.name and sc.world.size_nm == KARIBIEN_KRIG.size_nm


def test_the_same_seed_gives_the_same_calendar_and_another_seed_another():
    a = KARIBIEN.calendar(random.Random(3), 3 * DAY)
    b = KARIBIEN.calendar(random.Random(3), 3 * DAY)
    c = KARIBIEN.calendar(random.Random(4), 3 * DAY)
    assert a.events == b.events and a.events != c.events


def test_every_route_and_anchorage_has_its_events_spaced_by_its_rules():
    for seed in range(8):
        cal = KARIBIEN.calendar(random.Random(seed), 3 * DAY)
        assert [e.t for e in cal.events] == sorted(e.t for e in cal.events)
        for r in KARIBIEN.routes:
            ts = [e.t for e in cal.events if e.where == r.name]
            assert ts and all(e.kind == r.kind for e in cal.events if e.where == r.name)
            assert all(r.every_s[0] <= b - a <= r.every_s[1] for a, b in zip(ts, ts[1:]))
        for a in KARIBIEN.anchorages:
            ev = [e for e in cal.events if e.where == a.name]
            assert ev and all(e.kind == "foto" and a.stay_s[0] <= e.stay_s <= a.stay_s[1] for e in ev)
            assert all(y.t - x.t >= x.stay_s + a.every_s[0] for x, y in zip(ev, ev[1:]))   # en i taget


def test_a_longer_horizon_only_adds_events_at_the_end():
    """Kalendern för ett dygn är början av kalendern för tre: ingen händelse flyttas av horisonten."""
    short = KARIBIEN.calendar(random.Random(5), DAY).events
    long = KARIBIEN.calendar(random.Random(5), 3 * DAY).events
    assert [e for e in long if e.t < DAY] == short


def test_due_gives_each_event_once_in_order():
    cal = KARIBIEN.calendar(random.Random(2), DAY)
    seen = []
    for t in range(0, DAY, 600):
        seen += cal.due(t)
    seen += cal.due(DAY)
    assert seen == cal.events and cal.due(DAY) == []


def test_the_calendar_is_saved_and_goes_on():
    cal = KARIBIEN.calendar(random.Random(2), DAY)
    cal.due(6 * 3600)
    cal2 = st.load(json.loads(json.dumps(st.save(cal))))
    assert cal2.events == cal.events and cal2.next_i == cal.next_i
    assert cal2.due(DAY) == cal.due(DAY)


def test_the_areas_are_registered_by_key():
    assert AREAS["karibien"] is KARIBIEN and AREAS["karibien-krig"] is KARIBIEN_KRIG
    assert KARIBIEN.size_nm > KARIBIEN_KRIG.size_nm
