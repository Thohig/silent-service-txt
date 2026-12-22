"""Firth of Clyde i världen (7.1 (3), `area.CLYDE`, `scenario/varld.py`, `campaign.WorldTheatre`).

Fred, 20 oktober 1962: havet är områdets (fast kort, tidvattnet, molnen, bevakningen, fisket, trafiken), kalendern
lägger ut Polarisbåtarna ut ur och in i Holy Loch, patrullerna och jaktgrupperna kommer från områdets baser och fäller
bara signalladdningar, och den som sänker något i fred kallas hem utan att världen slutar för de andra."""
import dataclasses
import json
import random

import pytest

from sim.area import CLYDE, Calendar, Event
from sim.campaign import ASSIGNABLE, WorldTheatre
from sim.enemy import DestroyerAI
from sim.entities import Emission
from sim.events import ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.goals import PeaceBroken
from sim.harbor import HarborDefense, PatrolBoatAI
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import WORLD_SCENARIOS, build_world, world_patrol_room
from sim.stations.council import NuclearCouncil
from sim.stations.daylight import LightWatch
from sim.stations.navigation import NavigationStation
from sim.stations.starpom import FirstOfficer
from sim.stations.trim import TrimStation

DAY = 24 * 3600
STEP = 10


def _game(seed: int = 1) -> Game:
    return Game(build_world("clyde-varld", random.Random(seed)), seed=seed)


def test_clyde_world_is_the_area_in_peace_and_not_in_the_menu():
    assert WORLD_SCENARIOS["clyde-varld"] == "clyde" and "clyde-varld" not in SCENARIOS
    g = _game(1)
    w, th = g.world, g.scenario.theatre
    assert isinstance(th, WorldTheatre) and th.adef is CLYDE and not th.at_war and w.open_ended
    assert not g.scenario.at_war and w.goal(PeaceBroken) is not None
    assert w.size_nm == CLYDE.size_nm and w.env.lights == CLYDE.lights and g.scenario.light_list == CLYDE.lights
    # samma fasta kort som scenariot (7.1 (2))
    sc = build_scenario("clyde", random.Random(5))
    assert w.env.seabed == sc.world.env.seabed and g.scenario.chart_seabed == sc.chart_seabed
    assert w.env.tide is not None and g.scenario.tide_table is not None and w.env.clouds is not None
    assert [p[0] for p in g.scenario.known_positions] == ["Holy Loch"]
    assert th.air is None and not any(type(s).__name__ == "HeloPatrol" for s in w.spawners)
    guard = [s for s in w.spawners if isinstance(s, HarborDefense)]
    assert len(guard) == 1 and len(guard[0].boats) == len(CLYDE.guard.boxes)
    kinds = [v.kind for v in w.contacts]
    assert kinds.count("fishing") == 3 and kinds.count("moored") == 1
    assert "FRED" in g.scenario.secret_order and "SÖDER OM PLADDA" in g.scenario.secret_order


def test_the_boats_start_in_the_mouth_in_deep_water():
    for seed in range(8):
        scs = world_patrol_room(random.Random(seed), CLYDE, boats=3)
        w = scs[0].world
        for b in w.boats:
            s = b.state
            assert 10.0 < s.x < 27.0 and 1.0 <= s.y <= 12.5                 # söder om bevakningen
            assert w.env.seabed.depth_at(s.x, s.y) > 100.0, f"frö {seed}"


def test_the_calendar_sends_polaris_boats_out_and_in_by_the_rules():
    for seed in range(6):
        cal = CLYDE.calendar(random.Random(seed), 4 * DAY)
        for tr in CLYDE.transits:
            ts = [e.t for e in cal.events if e.kind == "transit" and e.where == tr.name]
            assert ts and tr.first_s[0] <= ts[0] <= tr.first_s[1]
            assert all(tr.every_s[0] <= b - a <= tr.every_s[1] for a, b in zip(ts, ts[1:]))
    # Karibien har inga, och dess kalender är som förut
    from sim.area import KARIBIEN
    assert not any(e.kind == "transit" for e in KARIBIEN.calendar(random.Random(1), 2 * DAY).events)


def _transit(g: Game, name: str = "ut"):
    th = g.scenario.theatre
    tr = next(t for t in CLYDE.transits if t.name == name)
    th._transit(g.world, Event(g.now, "transit", name, 0.5), tr)
    return th.tasks[-1]


def test_a_polaris_boat_is_a_movement_the_staff_tells_of_but_never_gives():
    g = _game(2)
    th = g.scenario.theatre
    t = _transit(g)
    v = t.targets[0]
    assert t.kind == "ssbn" and t.kind not in ASSIGNABLE and v.kind == "ssbn" and v in g.world.contacts
    assert distance(v.state.x, v.state.y, *CLYDE.transits[0].route[0]) < 0.01
    a = th.assignment(g.boat)
    assert th._choose(g.world, g.boat, a) is None           # aldrig en uppgift (förrän uppdragen, M9)
    for _ in range(600):                                     # den går ut ur Holy Loch
        g.tick()
    intel = th._intel(g.world, g.boat, a)
    assert [i.n for i in intel] == [t.n]
    m = th._intel_message(g.world, g.boat, a, intel[0])
    assert "POLARIS" in m.text and "UTGÅENDE" in m.text and "UTOM RÄCKHÅLL" not in m.text
    assert m.waypoint[0] == t.name
    assert th._intel(g.world, g.boat, a) == []               # en gång


def test_an_inbound_polaris_boat_is_gone_when_it_is_in_holy_loch():
    g = _game(3)
    th = g.scenario.theatre
    t = _transit(g, "in")
    ai = t.ais[0]
    for _ in range(60):                     # börjar utanför området, till havs: inte borta för det
        g.tick()
    assert t.result is None and not th._inside(t.targets[0].state.x, t.targets[0].state.y, 5.0)
    ai.route = ai.route[-1:]                                 # sista biten
    b = g.world.boats[0]                                     # en båt i övre firthen håller den kvar i världen
    b.state.x, b.state.y = 21.0, 27.0
    v = t.targets[0]
    v.state.x, v.state.y = ai.route[0][0], ai.route[0][1] - 0.2
    for _ in range(300):
        g.tick()
    assert ai.state == "gone" and t.result == "borta"
    # förtöjd vid depåfartyget: ligger still i Holy Loch (förut gick den vidare i 10 kn, ut ur sjön och ned i firthen
    # så länge en båt var nära)
    at = (v.state.x, v.state.y)
    for _ in range(1800):
        g.tick()
    assert v.state.speed == 0.0 and v.kind == "moored" and v in g.world.contacts
    assert distance(v.state.x, v.state.y, *at) < 0.01


def test_patrols_come_from_the_bases_into_the_firth_and_only_warn_in_peace():
    g = _game(1)
    th = g.scenario.theatre
    w = g.world
    guard = next(s for s in w.spawners if isinstance(s, HarborDefense))
    th._patrol(w, 0.0)
    assert not th.patrols and all(b.quiet_patrol for b in guard.boats)       # i lugn bara bevakningen, tyst
    th.readiness.rise(g.now, "sänkt", 5)
    level = th.readiness.at(g.now)
    assert CLYDE.patrol.base + int(level / CLYDE.patrol.step) >= CLYDE.patrol.max
    for _ in range(CLYDE.patrol.max + 1):
        th._patrol(w, level)
    assert len(th.patrols) == CLYDE.patrol.max
    for p in th.patrols:
        ai, v = p.ais[0], p.vessels[0]
        assert isinstance(ai, PatrolBoatAI) and ai.roe == "signal" and not ai.quiet_patrol
        assert ai.box in CLYDE.patrol.boxes and (v.state.x, v.state.y) in CLYDE.patrol.bases
    assert not any(b.quiet_patrol for b in guard.boats)                      # bevakningen pingar också
    for p in th.patrols:                     # på väg ut till sina rutor
        p.vessels[0].state.x, p.vessels[0].state.y = (p.ais[0].box[0] + p.ais[0].box[2]) / 2, p.ais[0].box[1]
    th.readiness.level, th.readiness.floor = 0.0, 0.0
    th._patrol(w, 0.0)
    leaving = [p for p in th.patrols if p.leaving]
    assert leaving and all(distance(*p.ais[0].box[:2], *min(CLYDE.patrol.bases, key=lambda b: distance(
        p.vessels[0].state.x, p.vessels[0].state.y, *b))) < 0.5 for p in leaving)   # hem till närmaste basen
    p = leaving[0]                           # framme i hamn: borta, fast båten är nära
    bx, by = (p.ais[0].box[0] + p.ais[0].box[2]) / 2, (p.ais[0].box[1] + p.ais[0].box[3]) / 2
    p.vessels[0].state.x, p.vessels[0].state.y = bx, by
    g.boat.state.x, g.boat.state.y = bx, by - 3.0
    th._patrol(w, 0.0)
    assert p not in th.patrols and p.vessels[0] not in w.contacts


def test_a_hunting_group_comes_from_the_nearest_base_not_over_land():
    g = _game(1)
    th = g.scenario.theatre
    o = g.boat.state
    g.world.emissions.append(Emission("hf", o.x, o.y, g.boat.id, g.now, duration=60.0))
    th._hunt_consequences(g.world)
    assert th.hunters
    for v, ai in zip(th.hunters[0].vessels, th.hunters[0].ais):
        assert ai.roe == "signal"
        assert min(distance(v.state.x, v.state.y, *b) for b in CLYDE.patrol.bases) < 1.0
        assert g.world.env.seabed.depth_at(v.state.x, v.state.y) > 0


def test_in_peace_the_hunters_hold_a_boat_down_and_then_give_up():
    """Signalladdningar för inte jakten framåt i fred: efter `PEACE_GIVE_UP_S` med båten under sig bryter
    jaktgruppen och går hem; bevakningen tar upp jakter igen efter vilan. I krig som förut."""
    from sim.campaign import PEACE_GIVE_UP_S, PICKET_REST_S
    from sim.enemy import DestroyerAI, Datum
    g = _game(2)
    th = g.scenario.theatre
    o = g.boat.state
    g.world.emissions.append(Emission("hf", o.x, o.y, g.boat.id, g.now, duration=60.0))
    th._hunt_consequences(g.world)
    ai = th.hunters[0].ais[0]
    assert ai.give_up_s == PEACE_GIVE_UP_S and not ai.practice_counts and DestroyerAI.practice_counts
    guard = th._guard_boats(g.world)
    assert guard and all(b.give_up_s == PEACE_GIVE_UP_S and not b.practice_counts for b in guard)
    ai.datum, ai.state, ai.hunt_t = Datum(o.x, o.y, 100.0, 0.1, g.now), "attack", g.now - PEACE_GIVE_UP_S
    ai.last_contact_t = g.now
    assert ai._giving_up(g.world) and ai.gave_up_t == g.now
    th._broken_off(g.world)
    assert th.hunters[0].leaving
    b = guard[0]
    b.gave_up_t = g.now - PICKET_REST_S
    th._broken_off(g.world)
    assert b.gave_up_t is None
    k = Game(build_scenario("karibien", random.Random(1)), seed=1).scenario.theatre
    k._send_patrol(Game(build_scenario("karibien", random.Random(1)), seed=1).world)
    assert "practice_counts" not in vars(k.patrols[-1].ais[0])         # i krig orört


def test_sinking_in_peace_recalls_the_shooter_and_the_world_goes_on():
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(4), CLYDE, boats=2)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=4, sea=sea) for sc in scs]
    w = scs[0].world
    shooter = w.boats[1].id
    victim = next(v for v in w.enemy_ships if v.kind == "moored")
    victim.sunk = True
    w.mission.setdefault("sunk_by", {})[victim.id] = shooter
    for _ in range(60):
        for g in games:
            if not g.over:
                g.tick()
    assert w.outcome is None
    assert w.boat_outcomes[shooter]["outcome"] == "peace_broken"
    assert w.boats[0].id not in w.boat_outcomes


def test_in_peace_the_guard_goes_back_to_signal_charges_an_hour_after_the_last_shot():
    """Ett skott gör bevakningen skarp (`DestroyerAI.roe`); förut för gott, så att den fällde skarpt mot de andra båtarna
    långt efter att skytten kallats hem. En timme utan torped i vattnet går den som inte har någon båt tillbaka."""
    from sim.campaign import PEACE_LETHAL_S
    from sim.enemy import Datum
    from sim.weapons import TORPEDO_TYPES, Torpedo
    g = _game(5)
    th, w = g.scenario.theatre, g.world
    pb1, pb2 = next(s for s in w.spawners if isinstance(s, HarborDefense)).boats[:2]
    assert pb1.roe == pb2.roe == "signal"
    t = Torpedo("T1", TORPEDO_TYPES["53-61"], 18.0, 20.0, 0.0, w.time)
    t.owner_id = w.boats[0].id
    w.contacts.append(t)
    pb1.roe = pb2.roe = "lethal"                          # hörde skottet
    th._boat_torpedoes(w)
    shot = w.time
    t.done = True
    pb2.datum = Datum(18.0, 20.0, 60.0, 0.5, shot)        # jagar en båt: förblir skarp
    w.time = shot + PEACE_LETHAL_S - STEP
    th._calm_down(w)
    assert pb1.roe == "lethal"
    w.time = shot + PEACE_LETHAL_S
    th._calm_down(w)
    assert pb1.roe == "signal" and pb2.roe == "lethal"


def test_in_war_the_area_stays_lethal_after_a_shot():
    from sim.campaign import PEACE_LETHAL_S
    sc = build_world("karibien", random.Random(1))
    th, w = sc.theatre, sc.world
    assert th.at_war
    ai = next(a for a in w.ais if isinstance(a, DestroyerAI))
    ai.roe = "lethal"
    w.time += 2 * PEACE_LETHAL_S
    th._calm_down(w)
    assert ai.roe == "lethal"


def test_the_world_keys_agree_and_the_clyde_world_can_be_measured_in_actions():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
    import matning_ci
    import varld
    assert set(matning_ci.WORLD_KEYS) == set(WORLD_SCENARIOS)
    p = matning_ci.plan({"läge": "varld", "timmar": 24, "botar": ["ja"], "frön": [1, 2], "scenario": "clyde-varld"})
    assert p["args"] == "timmar=24 botar=ja scenario=clyde-varld"
    assert matning_ci.plan({"timmar": 24, "botar": ["ja"]})["args"] == "timmar=24 botar=ja"    # Karibien som förut
    assert varld.parse_args(["timmar=2", "scenario=clyde-varld"])["key"] == "clyde-varld"
    with pytest.raises(SystemExit):
        matning_ci.plan({"läge": "varld", "scenario": "clyde"})


def test_moored_merchants_leave_port_in_the_world_but_not_in_the_scenario():
    from sim.traffic import MerchantAI
    g = _game(1)
    w = g.world
    tr = next(s for s in w.spawners if hasattr(s, "tdef") and hasattr(s, "until"))
    assert tr.tdef.moored_gone_s is not None and tr.tdef.remove_out_nm is not None
    sc = build_scenario("clyde", random.Random(1))
    assert next(s for s in sc.world.spawners if hasattr(s, "until")).tdef.moored_gone_s is None
    ai = next(a for a in w.ais if isinstance(a, MerchantAI))
    ai.state, ai.moored_t = "moored", -tr.tdef.moored_gone_s
    ai.vessel.state.x, ai.vessel.state.y = 23.4, 33.8                 # Greenock, långt från båten
    tr._remove_gone(w)
    assert ai not in w.ais and ai.vessel not in w.contacts


def test_karibien_still_has_its_war_and_its_destroyers():
    """Karibien går som förut: krig, jagare från söder, skarpt (fingeravtrycket visar resten)."""
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    th = g.scenario.theatre
    assert th.at_war and th.adef.patrol is None and th._roe() == "lethal"
    th._send_patrol(g.world)
    v = th.patrols[-1].vessels[0]
    assert v.kind == "destroyer" and v.state.y == -3.0 and th.patrols[-1].ais[0].roe == "lethal"


def test_the_clyde_world_saves_and_loads_to_the_same_game():
    g = _game(6)
    for _ in range(120):
        g.tick()
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    for _ in range(120):
        g.tick()
        g2.tick()
    a, b = g.to_state(), g2.to_state()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


@pytest.mark.slow
@pytest.mark.parametrize("seed", (1, 2, 3))               # ett frö var: 6–10 min i ett (tests/tider.py)
def test_a_night_in_the_clyde_world_brings_contacts_and_a_polaris_boat(seed):
    """Över tre frön, med ja-boten: något händer (kontakter, telegram), en Polarisbåt går ut ur Holy Loch och staben
    säger det (i varje spel; förut minst två av tre), och ingen av områdets patrullbåtar eller jagare har gått på land."""
    from sim.events import ReportDelivered
    from sim.stations.radio.station import RadioStation
    g = _game(seed)
    due: list[int] = []
    g.bus.subscribe(ReportDelivered, lambda e: e.report.kind == "suggest" and due.append(g.now + 20))
    for _ in range(8 * 3600):
        if g.over:
            break
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")
    th = g.scenario.theatre
    assert any(t.kind == "ssbn" for t in th.tasks), f"frö {seed}"
    assert any("POLARIS" in m for m in g.station(RadioStation).delivered), f"frö {seed}"
    sb = g.world.env.seabed
    for v in g.world.contacts:
        if v.kind in ("patrol", "destroyer") and not v.sunk:
            assert sb.depth_at(v.state.x, v.state.y) > -5.0 or not th._inside(v.state.x, v.state.y, 0.0), \
                f"frö {seed}: {v.id} på land"


def _shallow(g: Game, lo: float, hi: float) -> None:
    """Lägg båten på periskopdjup där navigatören går med på lo–hi meter, ur kortet (och besticket där båten är)."""
    nav, st, sb = g.station(NavigationStation), g.boat.state, g.world.env.seabed
    st.depth = st.ordered_depth = 17.0
    st.speed = st.ordered_speed = 2.0
    for i in range(4, 80):
        for j in range(4, 80):
            x, y = i * g.world.size_nm / 84, j * g.world.size_nm / 84
            if sb.depth_at(x, y) < 45.0:
                continue
            st.x, st.y = nav.est_x, nav.est_y = x, y
            limit = nav.depth_limit()
            if limit is not None and lo <= limit <= hi:
                return
    raise AssertionError("inget sådant vatten i Clyde")


def _leave_after_report(g: Game):
    """Sänd den korta rapporten; radions förslag att lämna platsen, eller None."""
    log: list = []
    g.bus.subscribe(ReportDelivered, lambda e: log.append(e.report))
    g.command("sänd kort rapport")
    for _ in range(90):
        g.tick()
    assert any(r.type == "radio.sent" for r in log)
    return next((r for r in log if r.type == "radio.suggest.leave"), None)


def test_the_radio_never_sends_us_into_the_bottom_after_the_report():
    """Frö 8 (botkaptenen, M10.1): "djup 100, fart 4" på 50 m vatten, och 37 s efter ja gick båten på grund."""
    g = _game(8)
    _shallow(g, 18, 30)                       # under antenndjupet kommer vi inte: bara farten
    r = _leave_after_report(g)
    assert r is not None and r.data["depth"] is None
    assert r.data["order"].startswith("fart ") and "djup" not in r.data["order"]
    assert "skiktet" not in r.text and "för grunt" in r.text and "скачка" not in r.speech
    g.command("ja")
    for _ in range(120):
        g.tick()
    assert g.boat.state.depth < 20.0 and not g.over


def test_the_radio_takes_the_depth_the_navigator_agrees_to_and_names_the_layer_only_below_it():
    for lo, hi, below in ((40, 50, False), (90, 90, True), (110, 400, True)):      # skiktet på 60 m
        g = _game(8)
        _shallow(g, lo, hi)
        r = _leave_after_report(g)
        assert r is not None and 40 <= r.data["depth"] <= min(100, hi), (lo, hi)
        assert r.data["depth"] <= g.station(NavigationStation).depth_limit() + 10      # vi har gått några kablar
        assert r.data["order"].startswith(f"djup {r.data['depth']}, fart ")
        assert f"djup {r.data['depth']}" in r.text
        assert ("under skiktet" in r.text) == below == ("под слой скачка" in r.speech) == (r.data["depth"] > 60)


def test_starpom_and_the_light_watch_keep_above_the_bottom_too():
    """Rådets "djup 150" och "vänta på mörkret" går genom `Station.dive_depth` som de andra."""
    for lo, hi, want in ((18, 18, None), (30, 30, "djup 30"), (100, 400, "djup 40")):
        g = _game(8)
        _shallow(g, lo, hi)
        g.boat.state.depth = g.boat.state.ordered_depth = 0.0
        g.knowledge.threat_held = lambda: True
        watch, got = g.station(LightWatch), []
        watch.suggest = lambda *a, order=None, **k: got.append(order)
        watch._minutes_until = lambda *a: 40
        lt = g.knowledge.almanac.light(12 * 3600)
        watch._soon(g.knowledge.almanac, dataclasses.replace(lt, sun_elev=5.0), 0)
        assert got == ([want] if want else [])
    for lo, hi, want in ((18, 18, False), (40, 60, True), (100, 140, True)):        # djup 150: test_war_council
        g = _game(8)
        _shallow(g, lo, hi)
        fo, got = g.station(FirstOfficer), []
        limit = fo.dive_depth(150)
        fo.suggest = lambda *a, order=None, **k: got.append(order)
        g.station(NuclearCouncil)._hold()
        assert got == ([f"djup {limit}"] if want else [])


def test_the_trimmer_asks_for_speed_when_the_water_is_too_shallow_to_go_deeper():
    for lo, hi, want in ((18, 18, "fart"), (100, 400, "djup 25")):
        g = _game(8)
        _shallow(g, lo, hi)
        trim, own, got = g.station(TrimStation), g.boat, []
        trim.suggest = lambda *a, order=None, **k: got.append(order)
        own.heave_amp_m = 30.0                # så grov sjö att ingen fart räcker
        trim._heave_advice()
        assert len(got) == 1 and got[0].startswith(want)
