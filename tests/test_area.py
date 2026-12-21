"""Havsområdena och kalendern (`sim/area.py`, M3)."""
import json
import random

from sim import state as st
from sim.area import (AREAS, CLYDE, KARIBIEN, KARIBIEN_KRIG, KOLA, KVADRAT7, KVADRAT12, NORD3, NORSKA_SVANSEN, Calendar)

DAY = 24 * 3600


def test_the_war_patrol_builds_its_sea_from_the_area():
    from sim.scenario import build_scenario
    sc = build_scenario("krig", random.Random(1))
    env = sc.world.env
    assert (env.lat, env.lon) == KARIBIEN_KRIG.place and env.clock_start == KARIBIEN_KRIG.start_clock
    assert sc.area_name == KARIBIEN_KRIG.name and sc.world.size_nm == KARIBIEN_KRIG.size_nm


def test_the_caribbean_squares_and_the_norwegian_sea_build_their_sea_from_the_area():
    """7.3 (1): kvadrat 7 (kuba), kvadrat 12 (konvoj), kvadrat 14 (krig) och Norska havet (svansen) är områden;
    scenarierna har dramat och tar platsen, klockan, vädret, trafiken, flyget och botten därifrån."""
    from sim.air import AirPatrol
    from sim.scenario import build_scenario
    from sim.traffic import TrafficGenerator
    assert AREAS["kvadrat-7"] is KVADRAT7 and AREAS["kvadrat-12"] is KVADRAT12 and AREAS["norska-svansen"] is NORSKA_SVANSEN
    for keys, area in ((("kuba", "kuba-kort"), KVADRAT7), (("konvoj", "konvoj-kort", "konvoj-mot"), KVADRAT12),
                       (("krig", "krig-kort"), KARIBIEN_KRIG), (("svansen-kort",), NORSKA_SVANSEN)):
        for key in keys:
            sc = build_scenario(key, random.Random(4))
            w, env = sc.world, sc.world.env
            assert (env.lat, env.lon) == area.place and env.clock_start == area.start_clock
            assert env.sea_state == area.sea_state and sc.area_name == area.name
            assert env.showers.rain_per_h == area.rain_per_h and env.showers.fog_per_h == area.fog_per_h
            assert w.size_nm <= area.size_nm and env.seabed is not None and sc.chart_seabed is not None
            assert sc.chart_seabed.accuracy_nm == area.chart_err_nm
            traffic = [s for s in w.spawners if isinstance(s, TrafficGenerator)]
            assert [t.tdef for t in traffic] == ([area.traffic] if area.traffic.lanes else [])
            assert any(isinstance(s, AirPatrol) for s in w.spawners) == (area.air is not None)
    kuba = build_scenario("kuba", random.Random(4)).world.env.weather
    assert kuba.trend == ((0, 3), (2 * 3600, 4))          # prognosen i ordern: tilltagande till 4
    tail = build_scenario("svansen-kort", random.Random(4)).world.env
    assert tail.background_noise == NORSKA_SVANSEN.background_noise and tail.night_visibility_nm == NORSKA_SVANSEN.night_visibility_nm
    assert tail.current_set == NORSKA_SVANSEN.current_set and tail.weather is None


def test_the_caribbean_squares_are_windows_of_one_fixed_chart_shared_with_the_world():
    """7.3 (2): Karibien har ett fast kort (världspatrullens, 60 × 60 nm), och kvadraterna 7, 12 och 14 är utsnitt ur det:
    samma botten och sjökort i varje frö och variant, och samma djup som världen på samma ställe. Norska havet har sitt
    eget fasta kort (svansens hav är mitten av världens, 7.4: `test_norska_varld.py`)."""
    import numpy as np
    from sim.scenario import build_scenario
    assert KARIBIEN.chart_seed is not None and NORSKA_SVANSEN.chart_seed is not None
    world = build_scenario("karibien", random.Random(3))
    assert world.world.env.seabed == build_scenario("karibien", random.Random(8)).world.env.seabed
    xs, ys = np.meshgrid(np.linspace(0, 20, 9), np.linspace(0, 20, 9))
    for keys, area in ((("kuba", "kuba-kort"), KVADRAT7), (("konvoj", "konvoj-kort", "konvoj-mot"), KVADRAT12),
                       (("krig", "krig-kort"), KARIBIEN_KRIG), (("svansen-kort",), NORSKA_SVANSEN)):
        scs = [build_scenario(k, random.Random(s)) for k in keys for s in (0, 5)]
        first = scs[0]
        for sc in scs[1:]:
            assert sc.world.env.seabed == first.world.env.seabed and sc.chart_seabed == first.chart_seabed
        assert first.chart_seabed != first.world.env.seabed       # kortet har sina fel
        if area.window is not None:
            key, x0, y0 = area.window
            assert key == "karibien" and x0 + area.size_nm <= KARIBIEN.size_nm and y0 + area.size_nm <= KARIBIEN.size_nm
            got = first.world.env.seabed.depths(xs, ys)
            assert np.allclose(got, world.world.env.seabed.depths(xs + x0, ys + y0))
            assert np.allclose(first.chart_seabed.depths(xs, ys), world.chart_seabed.depths(xs + x0, ys + y0))
            n = area.size_nm                                    # bara vraken i kvadraten står på dess kort
            assert all(0 <= w.x <= n and 0 <= w.y <= n for sb in (first.world.env.seabed, first.chart_seabed)
                       for w in sb.wrecks)
    # dramat dras fortfarande ur fröet
    assert len({build_scenario("kuba", random.Random(s)).world.contacts[0].state.x for s in (0, 1, 2)}) == 3


def test_clyde_builds_its_sea_from_the_area():
    """7.1 (1): Firth of Clyde är ett område; scenariot har dramat och tar havet därifrån."""
    from sim.harbor import HarborDefense, PatrolBoatAI
    from sim.scenario import build_scenario
    assert AREAS["clyde"] is CLYDE
    for key in ("clyde", "clyde-in"):
        sc = build_scenario(key, random.Random(2))
        w, env = sc.world, sc.world.env
        assert (env.lat, env.lon) == CLYDE.place and env.utc_offset_h == CLYDE.utc_offset_h
        assert w.size_nm == CLYDE.size_nm and env.lights == CLYDE.lights and sc.light_list == CLYDE.lights
        assert env.background_noise == CLYDE.background_noise and env.tide.flood_set == CLYDE.tide.flood_set
        assert CLYDE.tide.peak_kn[0] <= env.tide.peak_kn <= CLYDE.tide.peak_kn[1]
        assert CLYDE.clouds.cover[0] <= env.clouds.cover <= CLYDE.clouds.cover[1]
        guard = [s for s in w.spawners if isinstance(s, HarborDefense)]
        assert len(guard) == 1 and len(guard[0].boats) == len(CLYDE.guard.boxes)
        assert all(isinstance(b, PatrolBoatAI) and b.quiet_patrol for b in guard[0].boats)
        assert sum(v.kind == "fishing" for v in w.contacts) == sum(t.n for t in CLYDE.trawls)
    assert build_scenario("clyde", random.Random(2)).world.env.clock_start == CLYDE.start_clock


def test_clyde_has_a_fixed_chart_the_same_in_every_game():
    """7.1 (2): botten, land och sjökortet är desamma i varje frö och variant (statiska filer per område), medan
    tidvattnet och molnen fortfarande dras ur fröet."""
    from sim.scenario import build_scenario
    from sim.seabed import contours
    scs = [build_scenario(k, random.Random(s)) for k in ("clyde", "clyde-in") for s in (0, 1, 5)]
    first = scs[0]
    for sc in scs[1:]:
        assert sc.world.env.seabed == first.world.env.seabed and sc.chart_seabed == first.chart_seabed
    lines = [contours(sc.chart_seabed, 10, 0, 30, 35, (20, 50, 100)) for sc in scs[:2]]
    assert lines[0] == lines[1]
    assert len({sc.world.env.tide.peak_kn for sc in scs}) > 1 and len({sc.world.env.clouds.cover for sc in scs}) > 1
    assert first.chart_seabed != first.world.env.seabed       # kortet är det brittiska kortet, med sina små fel


def test_kola_builds_its_sea_from_the_area():
    """7.2 (1): Kolafjorden är ett område; övningen tar fjorden, tidvattnet och trafiken längs farleden därifrån."""
    from sim.scenario import build_scenario
    from sim.scenario.common import KOLA_PLACE
    from sim.traffic import TrafficGenerator
    assert AREAS["kola"] is KOLA and KOLA.place == KOLA_PLACE
    for key in ("ovning", "ovning-kort"):
        sc = build_scenario(key, random.Random(5))
        w, env = sc.world, sc.world.env
        assert (env.lat, env.lon) == KOLA.place and env.utc_offset_h == KOLA.utc_offset_h
        assert w.size_nm == KOLA.size_nm and sc.area_name == KOLA.name
        assert env.background_noise == KOLA.background_noise and env.current_set == KOLA.current_set
        assert env.tide.flood_set == KOLA.tide.flood_set
        assert KOLA.tide.peak_kn[0] <= env.tide.peak_kn <= KOLA.tide.peak_kn[1]
        traffic = [s for s in w.spawners if isinstance(s, TrafficGenerator)]
        assert len(traffic) == 1 and [ln.name for ln in traffic[0].tdef.lanes] == ["ut", "in"]
        # farleden följer fjorden i botten som dragits
        fj = env.seabed.features[0]
        assert abs(traffic[0].tdef.lanes[0].start[0] - fj.path[0][0]) < 0.5
    assert build_scenario("ovning", random.Random(5)).world.env.clock_start == KOLA.start_clock


def test_nord3_builds_its_sea_from_the_area():
    """7.2 (1): packisen i Nord-3 är ett område; Arktis och duellen tar isen, profilen och botten därifrån."""
    from sim.environment import ArcticProfile
    from sim.scenario import build_scenario
    from sim.scenario.common import ARCTIC_PLACE
    assert AREAS["nord3"] is NORD3 and NORD3.place == ARCTIC_PLACE
    for key, drift in (("arktis", 0.25), ("arktis-kort", 0.25), ("duell", 0.2), ("duell-kort", 0.2),
                       ("duell-torped", 0.2)):
        sc = build_scenario(key, random.Random(5))
        env = sc.world.env
        assert (env.lat, env.lon) == NORD3.place and isinstance(env.profile, ArcticProfile)
        assert env.ice is not None and env.ice.drift_set == NORD3.ice.drift_set and env.ice.drift_kn == drift
        assert env.background_noise == NORD3.background_noise and env.night_visibility_nm == 1.0
        assert sc.area_name == NORD3.name and env.seabed is not None and sc.chart_seabed is not None


def test_barents_has_fixed_charts_the_same_in_every_game():
    """7.2 (2): Kolafjorden och Nord-3 har var sitt fasta kort (samma botten och sjökort i varje frö och variant),
    medan tidvattnet, isen och dramat fortfarande dras ur fröet. Duellens korta hav är en del av samma kort."""
    from sim.scenario import build_scenario
    for keys, area in ((("ovning", "ovning-kort"), KOLA),
                       (("arktis", "arktis-kort", "duell", "duell-kort", "duell-torped"), NORD3)):
        assert area.chart_seed is not None
        scs = [build_scenario(k, random.Random(s)) for k in keys for s in (0, 3)]
        first = scs[0]
        for sc in scs[1:]:
            assert sc.world.env.seabed == first.world.env.seabed and sc.chart_seabed == first.chart_seabed
        assert first.chart_seabed != first.world.env.seabed       # kortet har sina fel
    tides = {build_scenario("ovning", random.Random(s)).world.env.tide.peak_kn for s in (0, 1, 2)}
    assert len(tides) > 1
    ice = [build_scenario("arktis", random.Random(s)).world.env.ice for s in (0, 1)]
    assert ice[0].draft.tolist() != ice[1].draft.tolist()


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


def test_the_fishing_fleet_in_square_7_is_drawn_from_the_seed_and_lies_on_the_bank():
    """Granskningen av 7.3: flottan seedades med `seabed.base`, som är en konstant sedan kvadrat 7 är ett utsnitt ur
    Karibiens fasta kort, så den var likadan i varje frö, och en trålare låg på 2 668 m. Nu dras den ur fröet och
    ligger på bankkanten i nordost (40–250 m)."""
    from sim.scenario import build_scenario
    places = set()
    for key in ("kuba", "kuba-kort"):
        for s in range(6):
            sc = build_scenario(key, random.Random(s))
            sb = sc.world.env.seabed
            fleet = [v for v in sc.world.contacts if v.kind in ("fishing", "spytrawler")]
            assert len(fleet) == 4
            assert all(40 < sb.depth_at(v.state.x, v.state.y) < 250 for v in fleet)
            places.add(tuple((round(v.state.x, 3), round(v.state.y, 3)) for v in fleet))
    assert len(places) == 6                    # olika i varje frö, samma i båda varianterna
