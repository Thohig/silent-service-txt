"""Barents i världen (7.2 (3), `area.NORD3`, `scenario/varld.py`, `campaign.WorldTheatre`).

Fred, 24 oktober 1962, under packisen i Nord-3: havet är områdets (fast kort, isen, isens ljudprofil, polarnatten),
drivstationerna Nord-7 och T-3 driver med isen, och kalendern lägger ut den amerikanska jaktubåten. Under isen finns
inga jagare och inget flyg: efter en pejling leder fienden jaktubåten dit i stället."""
import json
import random

import pytest

from sim.arctic import DriftStation
from sim.area import NORD3
from sim.campaign import ICE_NOTICES, NOTICE_AT, WorldTheatre
from sim.enemy import DestroyerAI
from sim.entities import Emission
from sim.environment import ArcticProfile
from sim.game import Game
from sim.geo import distance
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import WORLD_SCENARIOS, build_world, world_patrol_room
from sim.subpatrol import PatrolSSN


def _game(seed: int = 1) -> Game:
    return Game(build_world("barents-varld", random.Random(seed)), seed=seed)


def test_the_barents_world_is_nord3_under_the_ice_in_peace_and_not_in_the_menu():
    assert WORLD_SCENARIOS["barents-varld"] == "nord3" and "barents-varld" not in SCENARIOS
    g = _game(1)
    w, th = g.world, g.scenario.theatre
    assert isinstance(th, WorldTheatre) and th.adef is NORD3 and th.under_ice and not th.at_war and w.open_ended
    assert w.size_nm == NORD3.size_nm and isinstance(w.env.profile, ArcticProfile) and w.env.ice is not None
    # samma fasta kort som Arktis och duellen (7.2 (2))
    sc = build_scenario("arktis", random.Random(5))
    assert w.env.seabed == sc.world.env.seabed and g.scenario.chart_seabed == sc.chart_seabed
    stations = [v for v in w.contacts if isinstance(v, DriftStation)]
    assert sorted(v.id for v in stations) == ["NORD7", "T3"]
    assert [p[0] for p in g.scenario.known_positions] == ["Nord-7", "T-3"]
    assert th.air is None and not any(type(s).__name__ == "HeloPatrol" for s in w.spawners)
    assert not any(v.kind in ("destroyer", "patrol", "merchant", "fishing") for v in w.contacts)
    assert "FRED" in g.scenario.secret_order and "UNDER ISEN" in g.scenario.secret_order


def test_the_boats_start_under_the_ice_in_the_south_and_west():
    for seed in range(6):
        w = world_patrol_room(random.Random(seed), NORD3, boats=2)[0].world
        for b in w.boats:
            s = b.state
            assert s.x < 7.0 or s.y < 5.0                                   # utanför jaktubåtens ruta
            assert s.depth > w.env.ice.draft_at(s.x, s.y) + 20.0


def test_no_destroyers_patrol_under_the_ice_whatever_the_readiness():
    g = _game(2)
    th, w = g.scenario.theatre, g.world
    th.readiness.rise(w.time, "pejlad", 4)
    th._patrol(w, th.readiness.at(w.time))
    assert not th.patrols and not any(isinstance(ai, DestroyerAI) for ai in w.ais)


def test_a_df_fix_under_the_ice_leads_the_hunter_submarine_there_and_then_home():
    g = _game(3)
    th, w = g.scenario.theatre, g.world
    o = g.boat.state
    # en jaktubåt i området (kalendern lägger ut den; här direkt, och bara den)
    for other in list(th.subs.ais):
        th.subs.ais.remove(other)
        w.ais.remove(other)
        w.contacts.remove(other.vessel)
    sp = NORD3.subs[0]
    from sim.area import Event
    ai = th.subs.enter(w, Event(w.time, "ubåt", sp.name, 0.5, stay_s=12 * 3600), sp)
    home = ai.box
    th.rng = random.Random(0)
    for _ in range(40):                     # pejlingen lyckas inte alltid: försök tills den gjort det
        w.emissions.append(Emission("hf", o.x, o.y, g.boat.id, w.time, duration=60.0))
        th._hunt_consequences(w)
        w.time += 1
        if th.sub_searches:
            break
    assert th.sub_searches and th.sub_searches[0].ai is ai and not th.hunters
    x0, y0, x1, y1 = ai.box
    assert x0 < o.x < x1 and y0 < o.y < y1 and ai.box != home
    assert w.mission["war_sub_search"] == 1
    w.time = th.sub_searches[0].until
    th._sub_searches_done(w)
    assert ai.box == home and not th.sub_searches


def test_without_a_hunter_submarine_one_comes_in_after_a_df_fix():
    g = _game(4)
    th, w = g.scenario.theatre, g.world
    for ai in list(th.subs.ais):            # ingen jaktubåt i området just nu
        th.subs.ais.remove(ai)
        w.ais.remove(ai)
        w.contacts.remove(ai.vessel)
    th._search(w, 10.0, 10.0, 1.5)
    ssn = [ai for ai in th.subs.ais if isinstance(ai, PatrolSSN)]
    assert len(ssn) == 1 and th.sub_searches and th.sub_searches[0].ai is ssn[0]
    assert ssn[0].until >= th.sub_searches[0].until
    th._search(w, 12.0, 12.0, 1.5)          # en till pejling flyttar samma sökning
    assert len([ai for ai in th.subs.ais if isinstance(ai, PatrolSSN)]) == 1
    assert ssn[0].box[0] < 12.0 < ssn[0].box[2]


def test_the_staff_speaks_of_submarines_under_the_ice():
    g = _game(5)
    th, w = g.scenario.theatre, g.world
    th.readiness.rise(w.time, "pejlad", int(NOTICE_AT[0]) + 1)
    th._readiness_acts(w)
    texts = [i.text for i in th.assignment(g.boat).queue if hasattr(i, "text")]
    assert any(t == ICE_NOTICES[1].format(area=NORD3.name.upper()) for t in texts)
    assert not any("JAGARE" in t for t in texts)


def test_the_stations_drift_with_the_ice_and_stay_in_the_area_for_the_patrol():
    """Nord-7 och T-3 ligger uppströms: med isens drift (0,25 kn mot 200°) är de kvar i området patrullens 60 timmar.
    I världen driver de med isen (förut prövades bara konstanterna: utan `drifts_with_ice` gick testet ändå igenom)."""
    import math
    from sim.scenario.varld import LIMIT_S
    ice = NORD3.ice
    run = ice.drift_kn * LIMIT_S / 3600.0
    for c in NORD3.stations:
        ex, ey = c.x + run * math.sin(math.radians(ice.drift_set)), c.y + run * math.cos(math.radians(ice.drift_set))
        assert 0.0 < ex < NORD3.size_nm and 0.0 < ey < NORD3.size_nm
    g = _game(8)
    w = g.world
    start = {v.id: (v.state.x, v.state.y) for v in w.contacts if isinstance(v, DriftStation)}
    assert start == {c.id: (c.x, c.y) for c in NORD3.stations}
    for _ in range(600):
        g.tick()
    vx, vy = w.env.ice.drift_velocity()
    for v in w.contacts:
        if isinstance(v, DriftStation):
            x0, y0 = start[v.id]
            assert v.state.x == pytest.approx(x0 + vx * 600, abs=1e-6)
            assert v.state.y == pytest.approx(y0 + vy * 600, abs=1e-6)
            assert distance(x0, y0, v.state.x, v.state.y) == pytest.approx(ice.drift_kn * 600 / 3600, rel=1e-6)


def test_a_station_that_drifts_out_of_a_long_sea_is_laid_out_again_and_new_boats_are_told_where():
    """Med flera båtar lever havet en vecka (`SEA_S`), längre än stationerna är kvar i området (Nord-7 efter ~72 h): en
    station som drivit ut läggs ut igen där den började, och ordern för en båt som går in senare säger var de ligger
    nu, inte där de låg när havet började."""
    from sim.arctic import ForeignStation, IceCamps
    from sim.scenario.varld import renewed_boat
    rooms = world_patrol_room(random.Random(3), NORD3, boats=2)
    w = rooms[0].world
    camps = next(sp for sp in w.spawners if isinstance(sp, IceCamps))
    w.time = 80 * 3600
    nord7 = next(v for v in w.contacts if v.id == "NORD7")
    t3 = next(v for v in w.contacts if v.id == "T3")
    assert isinstance(t3, ForeignStation) and not isinstance(nord7, ForeignStation)
    nord7.state.x, nord7.state.y = 0.5, -0.1        # utdriven
    t3.state.x, t3.state.y = 9.0, 3.0               # på väg ut
    camps.step(w)
    ids = sorted(v.id for v in w.contacts if isinstance(v, DriftStation))
    assert ids == ["NORD7-2", "T3"]
    new = next(v for v in w.contacts if v.id == "NORD7-2")
    assert (new.state.x, new.state.y) == (7.0, 17.0) and not isinstance(new, ForeignStation)
    _boat, sc = renewed_boat(rooms[0], random.Random(4), 0)
    known = {k[0]: k[1:] for k in sc.known_positions}
    assert known["Nord-7"] == (7.0, 17.0, 0.1, w.time) and known["T-3"] == (9.0, 3.0, 0.1, w.time)
    assert len(sc.known_positions) == 2


def test_the_navigator_never_takes_the_american_t3_for_nord7():
    """Nära T-3 klassar sonar den som en främmande isstation, inte som drivstationen: navigatören styr mot Nord-7 på
    huvudstabens läge och säger aldrig att vi är vid Nord-7 (förut: "Styr på sonarbäringen mot Nord-7 (S-1)", mot
    T-3)."""
    from sim.events import ReportDelivered
    from sim.geo import bearing_to
    from sim.stations.navigation import NavigationStation
    g = _game(1)
    w = g.world
    nav = g.station(NavigationStation)
    t3 = next(v for v in w.contacts if v.id == "T3")
    o = g.boat.state
    o.x, o.y, o.course = t3.state.x, t3.state.y - 1.5, 0.0
    o.depth = o.ordered_depth = 100.0
    nav.est_x, nav.est_y = o.x, o.y
    texts: list[str] = []
    g.bus.subscribe(ReportDelivered, lambda e: texts.append(e.report.text))
    g.command("fart 4")
    for _ in range(600):
        g.tick()
    k = g.knowledge
    assert any("isstation" in tr.classification for tr in k.tracks.values())
    assert k.station_track() is None and not nav.near_station()
    g.command("drivstationen")
    g.tick()
    wp = k.waypoints["Nord-7"]
    to_wp = bearing_to(nav.est_x, nav.est_y, wp.x, wp.y)
    to_t3 = bearing_to(o.x, o.y, t3.state.x, t3.state.y)
    assert abs((o.ordered_course - to_wp + 180) % 360 - 180) < 2
    assert abs((o.ordered_course - to_t3 + 180) % 360 - 180) > 45
    assert not any("sonarbäringen mot Nord-7" in t or "Vi är vid Nord-7" in t for t in texts)


def test_in_the_world_the_navigator_does_not_propose_going_to_the_drift_station():
    """Nord-7 är en plats på kortet i världen, inget mål: navigatören föreslår inte att gå dit (förut efter 5 s och
    sedan var 15:e minut, och ja-boten drog båten dit). Beordrar kaptenen drivstationen gäller den som i Arktis."""
    from sim.events import ReportDelivered
    from sim.stations.navigation import NavigationStation
    from sim.stations.navigation.tasks import Station as StationSteer
    g = _game(1)
    nav = g.station(NavigationStation)
    types: list[str] = []
    g.bus.subscribe(ReportDelivered, lambda e: types.append(e.report.type))
    for _ in range(300):
        g.tick()
    assert "nav.suggest.station_go" not in types and not nav.station_task()
    g.command("drivstationen")
    assert isinstance(nav.steer, StationSteer) and nav.station_task()
    arktis = Game(build_scenario("arktis", random.Random(1)), seed=1)
    assert arktis.station(NavigationStation).station_task()


def test_the_barents_world_saves_and_loads_to_the_same_game():
    g = _game(6)
    th = g.scenario.theatre
    th._search(g.world, 10.0, 10.0, 1.5)    # en sökning under isen i det sparade
    for _ in range(120):
        g.tick()
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    for _ in range(120):
        g.tick()
        g2.tick()
    a, b = g.to_state(), g2.to_state()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_the_barents_world_can_be_measured_in_actions():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
    import matning_ci
    import varld
    p = matning_ci.plan({"läge": "varld", "timmar": 24, "botar": ["ja"], "frön": [1], "scenario": "barents-varld"})
    assert p["args"] == "timmar=24 botar=ja scenario=barents-varld"
    assert varld.parse_args(["timmar=2", "scenario=barents-varld"])["key"] == "barents-varld"


@pytest.mark.slow
def test_hours_under_the_ice_bring_the_hunter_submarine_and_no_one_is_caught_in_the_ice():
    """Över flera frön, med ja-boten: jaktubåten kommer in efter kalendern, och ingen båt har fastnat."""
    from sim.events import ReportDelivered
    for seed in (1, 2):
        g = _game(seed)
        due: list[int] = []
        types: list[str] = []
        g.bus.subscribe(ReportDelivered, lambda e, g=g, due=due: e.report.kind == "suggest" and due.append(g.now + 20))
        g.bus.subscribe(ReportDelivered, lambda e, types=types: types.append(e.report.type))
        touching, hour_ago = 0, None
        for _ in range(6 * 3600):
            if g.over:
                break
            g.tick()
            touching += g.boat.sys.ice_contact
            if g.now == 5 * 3600:
                hour_ago = (g.boat.state.x, g.boat.state.y)
            if due and g.now >= due[0]:
                due.pop(0)
                if g.active_suggestion():
                    g.command("ja")
        assert g.world.mission.get("world_subs"), f"frö {seed}"
        assert not g.over or g.world.outcome.get("outcome") != "lost", f"frö {seed}"
        # inte fast i isen: båten har inte legat mot isen länge och har rört sig den sista timmen (förut prövades
        # avståndet till en station < 25 nm, alltid sant i ett hav på 20 × 20 nm; frön 1–3: 0–39 s mot isen, 1,3–3,6 nm
        # i timmen)
        assert touching < 600, f"frö {seed}: {touching} s mot isen"
        o = g.boat.state
        # … eller ligger i en öppning (fix, samband): där ligger ja-boten kvar i timmar, och det är inte fast
        assert g.over or distance(*hour_ago, o.x, o.y) > 1.0 or g.world.env.ice.draft_at(o.x, o.y) < 1.5, f"frö {seed}"
        assert "nav.suggest.station_go" not in types, f"frö {seed}"


def test_the_way_out_under_the_ice_goes_below_the_keels():
    """Under isen och grundare än kölarna föreslår navigatören vägen ut på 60 m (förut på periskopdjup i 8 kn, och
    båten gick in i en isköl). Över öppet vatten som förut."""
    from sim.phrases import render
    from sim.stations.navigation import NavigationStation
    g = _game(7)
    nav = g.station(NavigationStation)
    g.boat.state.ordered_depth = 17.0
    nav.under_ice = lambda: True
    order, _ = nav.exit_order(270.0, 9.7)
    assert order.endswith(", djup 60") and nav.exit_depth() == 60
    g.boat.state.ordered_depth = 80.0
    assert nav.exit_depth() is None and "djup" not in nav.exit_order(270.0, 9.7)[0]
    nav.under_ice = lambda: False
    g.boat.state.ordered_depth = 17.0
    assert nav.exit_depth() is None
    from sim.reports import Report
    r = render(Report(0, "Navigatör", "nav.suggest.exit", {"course": 270.0, "dist": 9.7, "clear": False,
                                                          "area": "område Nord-3", "via": None, "speed": 8,
                                                          "depth": 60}), lambda t: "00.00")
    assert "Djup 60, under kölarna." in r.text
