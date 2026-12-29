"""Döda sektorn akterut i alla scenarier (2026-11-23) och det som följde: sonars gir för tappade
kontakter akterut, skydden för lyssningsgiren, vakthavandes nej till periskopdjup under stark radar,
navigatörens blick framåt med bestickets osäkerhet."""
import random
from types import SimpleNamespace

import pytest

from sim.events import ReportDelivered
from sim.game import Game
from sim.ownship import BAFFLE_DEG
from sim.reports import Quality
from sim.scenario import SCENARIOS, build_scenario
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.tasks import Attack
from sim.stations.officer import OfficerStation
from sim.stations.sonar_room import SonarRoom
from sim.tma import BearingObs


def _game(key="kuba", seed=1):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed, warm_up=False)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _run(g, n):
    for _ in range(n):
        g.tick()


def test_every_scenario_has_the_baffles():
    for key in SCENARIOS:
        g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
        assert g.world.own.baffle_deg == BAFFLE_DEG, key


def _lost_astern(g, designation="S-9"):
    """En kontakt som sonar tappade för en minut sedan, sista bäringen rakt akterut."""
    st = g.world.own.state
    st.course = st.ordered_course = 0.0
    st.speed = st.ordered_speed = 5.0
    st.depth = st.ordered_depth = 60.0
    g.knowledge.on_detection(designation, g.now)
    tr = g.knowledge.tracks[designation]
    ex, ey = g.own_position_estimate()
    tr.observations.append(BearingObs(g.now, 180.0, 1.0, ex, ey, 0.0, designation=designation))
    tr.classification, tr.class_quality = "stort fartyg, ångturbiner, två axlar", Quality.GOD
    tr.held = False
    return tr


def test_sonar_suggests_a_turn_for_a_contact_lost_astern_once():
    g, reports = _game()
    _lost_astern(g)
    _run(g, 90)
    sug = [r for r in reports if r.type == "sonar.suggest.astern_lost"]
    assert len(sug) == 1
    assert sug[0].data["order"] in ("kurs 090", "kurs 270")
    _run(g, 15 * 60)                                       # samma tappade kontakt: inte igen
    assert len([r for r in reports if r.type == "sonar.suggest.astern_lost"]) == 1


def test_no_astern_turn_while_the_navigator_steers():
    g, reports = _game()
    _lost_astern(g)
    g.station(NavigationStation).steer = Attack("S-1")
    g.station(SonarRoom)._astern_lost_watch()
    _run(g, 20)
    assert not any(r.type == "sonar.suggest.astern_lost" for r in reports)


def test_the_officer_says_no_to_periscope_depth_under_a_very_strong_radar():
    g, _ = _game()
    off = g.station(OfficerStation)
    st = g.world.own.state
    st.depth = st.ordered_depth = 60.0
    assert not off.vetoes("periskopdjup")
    off._esm_last["R1"] = ("mycket stark", g.now)
    assert off.vetoes("periskopdjup") and off.vetoes("fix")
    assert not off.vetoes("djup 100")
    g.world.time += 400                                    # radarn är inte längre färsk
    assert not off.vetoes("periskopdjup")


def test_the_navigator_looks_further_ahead_the_less_sure_the_dead_reckoning():
    g, _ = _game("clyde")
    nav = g.station(NavigationStation)
    st = g.world.own.state
    st.speed = 5.0
    sure = nav.chart_ahead(st.course)
    nav.last_fix_t = g.now - 4 * 3600                     # gammalt bestick: större osäkerhet
    unsure = nav.chart_ahead(st.course)
    assert nav.uncertainty() > 0.5
    assert unsure[0] <= sure[0]                            # minst lika grunt, för den ser längre


def test_no_turn_to_find_a_hunter_we_lost_astern():
    g, reports = _game()
    tr = _lost_astern(g)
    tr.classification = "trolig ubåt"
    _run(g, 90)
    assert not any(r.type == "sonar.suggest.astern_lost" for r in reports)


def _plain_ship(tr):
    """Klassad bara "ytfartyg", osäkert: inget `_dangerous` går på, och ingen handel."""
    tr.classification, tr.class_quality = "ytfartyg", Quality.OSAKER


def _pinger(g, key, **more):
    """En post i sonars minne över pingare, som `_on_sound` skriver den."""
    g.station(SonarRoom)._pings[key] = {"last": g.now, "fast": False, "hunting": False, "slow_n": 0, "close_t": -10**9, **more}


def _asked_for(reports, designation="S-9"):
    return [r for r in reports if r.type == "sonar.suggest.astern_lost" and r.data["designation"] == designation]


def test_a_plain_surface_ship_lost_astern_is_still_sought():
    """Kontrollen till testen nedan: det är inte klassningen "ytfartyg" som tystar rådet."""
    g, reports = _game()
    _plain_ship(_lost_astern(g))
    _run(g, 90)
    assert len(_asked_for(reports)) == 1


def test_no_turn_to_find_a_pinger_that_had_us():
    """Frakt karibien kris råd vila 363, båt 2: S-5 var klassad "ytfartyg", sonar sa "Pingtakten från S-5 har ökat kraftigt. De har troligen
    kontakt med oss!", vi gick undan, och sex minuter senare bad sonar om en gir för att höra S-5 igen. Jakten själv spärrar bara i
    `HUNTED_WINDOW_S`; här är den sedan länge över för båten (`k.hunt_t` är orörd), och det är sonars minne av kontakten som tystar."""
    g, reports = _game()
    tr = _lost_astern(g)
    _plain_ship(tr)
    _pinger(g, "S-9", hunt_t=g.now)                        # takten har gått ned igen, men sonar har sagt att den hade oss
    assert not g.knowledge.hunted(g.now)
    _run(g, 90)
    assert not _asked_for(reports)
    _run(g, 20 * 60)                                       # inte senare heller: ingen tidsgräns, och sonar har hunnit släppa namnet
    assert not _asked_for(reports)
    assert "S-9" not in g.station(SonarRoom)._pings and "S-9" in g.station(SonarRoom).hunting_pingers(since=0)


def test_no_turn_to_find_a_pinger_that_has_us_now_or_lost_its_name():
    g, reports = _game()
    _plain_ship(_lost_astern(g))
    _pinger(g, "S-9", hunting=True)                        # har oss nu, utan att tiden står kvar (äldre sparfil)
    _run(g, 90)
    assert not _asked_for(reports)

    g, reports = _game()
    _plain_ship(_lost_astern(g))
    _pinger(g, "okänd1", hunt_t=g.now, was="S-9")          # sonar har släppt beteckningen (`_forget_names`): samma pingare ändå
    _run(g, 90)
    assert not _asked_for(reports)


def test_a_pinger_that_never_had_us_is_still_sought():
    """Aktiv sonar är inte jakt: en som pingat i lugn takt eller långt bort har sonar aldrig sagt har oss."""
    g, reports = _game()
    _plain_ship(_lost_astern(g))
    _pinger(g, "S-9", fast=True)                           # snabb takt men svaga pingar: "den jagar något, långt bort"
    _run(g, 90)
    assert len(_asked_for(reports)) == 1


def test_another_contact_that_had_us_does_not_silence_the_turn():
    g, reports = _game()
    _plain_ship(_lost_astern(g))
    _pinger(g, "S-8", hunt_t=g.now)
    _pinger(g, "okänd1", hunt_t=g.now)                     # och en pingare sonar aldrig gav namn: luckan som står kvar (docs/TODO.md)
    _run(g, 90)
    assert len(_asked_for(reports)) == 1


def test_a_hunt_before_we_got_the_contact_was_the_same_pinger():
    """Pingaren hade oss innan vi hörde maskinerna: sonar sade det utan namn, och när kontakten kom bytte `_on_sound` nyckel på samma
    post ("samma pingare, nu identifierad"), så att `hunt_t` ligger före spårets `first_t`. Det är enda sättet att få den ordningen
    (en ping bär beteckning bara medan spåret hålls, och beteckningar återanvänds inte), så minnet frågas utan nedre gräns."""
    g, reports = _game()
    _run(g, 30)
    tr = _lost_astern(g)
    _plain_ship(tr)
    _pinger(g, "S-9", hunt_t=tr.first_t - 20)
    _run(g, 90)
    assert not _asked_for(reports)


def _hunted_then_lost(named: bool, late: bool = False):
    """Hela kedjan genom sonars egna öron: täta starka pingar tills sonar säger att de har oss, sedan tappas kontakten akterut och
    jaktens fönster (`HUNTED_WINDOW_S`) går ut. Med `late` hörs maskinerna först efter att sonar sagt att de har oss: pingaren får namnet
    då, takten går ned och sonar säger "Pingtakten från S-9 har minskat igen"."""
    from sim.knowledge import HUNTED_WINDOW_S
    from sim.sonar import TransientHeard
    from sim.stations.sonar_room import PING_NEAR_RL
    g, reports = _game()
    for ai in g.world.ais:                                 # scenariots egna jagare tiger under provet
        if hasattr(ai, "next_ping"):
            ai.next_ping = 10**9
    sonar = g.station(SonarRoom)
    if not late:
        g.knowledge.on_detection("S-9", g.now)
    for _ in range(6):
        sonar._on_sound(TransientHeard("ping", 180.0, 20.0, "S-9" if named and not late else None, rl=PING_NEAR_RL + 10))
        _run(g, 9)
    fast = [r for r in reports if r.type == "sonar.ping.fast"]
    assert len(fast) == 1 and fast[0].data.get("designation") == ("S-9" if named and not late else None)
    if late:
        g.knowledge.on_detection("S-9", g.now)
        for gap in (9, 9, 9, 60, 60, 60, 60):
            sonar._on_sound(TransientHeard("ping", 180.0, 20.0, "S-9", rl=PING_NEAR_RL + 10))
            _run(g, gap)
        assert sonar._pings["S-9"]["hunt_t"] < g.knowledge.tracks["S-9"].first_t and "okänd1" not in sonar._pings
        assert [r.data.get("designation") for r in reports if r.type == "sonar.ping.slow"] == ["S-9"]
    _run(g, HUNTED_WINDOW_S + 30)
    assert not g.knowledge.hunted(g.now)
    _plain_ship(_lost_astern(g))
    _run(g, 120)
    return _asked_for(reports)


@pytest.mark.slow
def test_the_chain_from_pings_to_no_turn():
    assert not _hunted_then_lost(named=True)
    assert len(_hunted_then_lost(named=False)) == 1       # pingaren fick aldrig namn: sonar vet inte att det var den (luckan)


@pytest.mark.slow
def test_the_chain_when_the_pinger_had_us_before_we_heard_its_engines():
    assert not _hunted_then_lost(named=True, late=True)


def test_a_turn_out_and_back_is_not_straight_running():
    """Svansen-kort frö 31: undanmanöver 201 → 275, och innan vi var där 186. Sonar sa sedan att vi gått
    rakt i 12 minuter: räknaren såg inte kursen mitt i giren."""
    import random
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations import SonarRoom
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.world.spawners.clear()
    g.world.contacts, g.world.ais = [], []
    st = g.world.own.state
    st.course = st.ordered_course = 200.0
    st.speed = st.ordered_speed = 10.0
    st.depth = st.ordered_depth = 100.0
    sonar = g.station(SonarRoom)
    for _ in range(300):
        g.tick()
    before = sonar._straight_since
    g.command("kurs 275")
    for _ in range(25):
        g.tick()
    g.command("kurs 190")
    for _ in range(120):
        g.tick()
    assert abs(st.course - 190) < 2
    assert sonar._straight_since > before + 20


def test_empty_listening_doubles_the_wait():
    """Clyde frö 51: lyssningsgiren var 15:e min hela natten. Efter en tom lyssning väntar sonar dubbelt så länge."""
    import random
    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations import SonarRoom
    from sim.stations.baffles import CLEAR_AFTER_S
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.world.spawners.clear()
    g.world.contacts, g.world.ais = [], []
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append((g.now, e.report.type)))
    st = g.world.own.state
    st.course = st.ordered_course = 200.0
    st.speed = st.ordered_speed = 10.0
    st.depth = st.ordered_depth = 100.0
    sonar = g.station(SonarRoom)
    sonar._clear_empty, sonar._clear_tracks = 1, len(g.knowledge.tracks)
    start = g.now
    for _ in range(CLEAR_AFTER_S + 120):
        g.tick()
    assert not any(t == "sonar.suggest.clear_baffles" for _, t in said)
    for _ in range(CLEAR_AFTER_S):
        g.tick()
    assert any(t == "sonar.suggest.clear_baffles" for _, t in said)


def test_no_baffle_turn_while_heading_for_a_named_place():
    """Övningen frö 51: lyssningsgiren drog oss av 'kurs mot övningsområdet' var tionde minut."""
    import random
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations import NavigationStation, SonarRoom
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.world.spawners.clear()
    g.world.contacts, g.world.ais = [], []
    said = []
    from sim.events import ReportDelivered
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report.type))
    st = g.world.own.state
    st.course = st.ordered_course = 200.0
    st.speed = st.ordered_speed = 10.0
    st.depth = st.ordered_depth = 100.0
    g.station(NavigationStation).heading_for = ("Övningsområdet", 200.0)
    for _ in range(15 * 60):
        g.tick()
    assert "sonar.suggest.clear_baffles" not in said


def _called_home(monkeypatch, depth=100.0, speed=8.0):
    """Hemkallade med vägen ut söderut i `speed` knop, på öppet hav utan kontakter."""
    g, reports = _game()
    g.world.spawners.clear()
    g.world.contacts, g.world.ais = [], []
    st = g.world.own.state
    st.course = st.ordered_course = 180.0
    st.speed = st.ordered_speed = speed
    st.depth = st.ordered_depth = depth
    monkeypatch.setattr(g.scenario, "escape_task", "hem")
    monkeypatch.setattr(g.scenario, "escape_margin_nm", 0.0)
    g.knowledge.order_tasks = frozenset({"hem"})
    nav = g.station(NavigationStation)
    monkeypatch.setattr(nav, "exit_route", lambda: (180.0, 14.0, False))
    assert g.recalled() and g.escape_ready()
    return g, reports, nav


def test_the_navigator_lets_sonar_finish_listening_astern_on_the_way_home(monkeypatch):
    """Hemkallade: sonar fick ja till "kurs 210, fart 4", och 5–30 s senare avbröt navigatören med turbinen i 8 knop."""
    from sim.stations.baffles import BACK_HOLD_S
    g, reports, nav = _called_home(monkeypatch, speed=4.0)
    sonar = g.station(SonarRoom)
    exits = lambda: [r for r in reports if r.type == "nav.suggest.exit"]       # noqa: E731
    g.world.time += 3600
    sonar._clear_plan, sonar._clear_asked_t = (240, 180.0, 8), g.now
    g.world.own.state.ordered_course = g.world.own.state.course = 240.0
    _run(g, 100)
    assert sonar.listening_astern() and not exits()
    assert not any(p.type == "nav.suggest.exit" for p in nav.idle_proposals())
    _run(g, 60)                                            # tomt akterut: sonar säger vägen tillbaka själv, navigatören väntar på svaret
    assert [r.data["order"] for r in reports if r.type == "sonar.baffles.clear"] == ["kurs 180, fart 8"] and not exits()
    _run(g, BACK_HOLD_S + 30)                              # kaptenen svarade inte: då säger navigatören sitt
    assert exits()


def test_sonar_does_not_slow_us_down_on_the_way_home(monkeypatch):
    g, reports, _ = _called_home(monkeypatch)
    sonar = g.station(SonarRoom)
    assert sonar._suggest_slow() and not any(p.type == "sonar.suggest.slow" for p in sonar.idle_proposals())
    _lost_astern(g)
    _run(g, 90)
    assert not any(r.type in ("sonar.suggest.slow", "sonar.suggest.astern_lost") for r in reports)


def test_the_way_home_is_never_so_fast_that_we_cavitate(monkeypatch):
    """På 28 meter föreslog navigatören 8 knop och maskin en minut senare 7."""
    g, _, nav = _called_home(monkeypatch, depth=28.0, speed=4.0)
    assert nav.exit_order(180.0, 14.0) == ("kurs 180, turbin, fart 7", 7)
    g.world.own.state.depth = g.world.own.state.ordered_depth = 100.0
    assert nav.exit_order(180.0, 14.0) == ("kurs 180, turbin, fart 8", 8)


@pytest.mark.parametrize("depth, speed, want", [(18.0, 5.0, 6), (0.0, 5.0, 6), (18.0, 6.0, None), (100.0, 7.0, None)])
def test_the_way_home_in_shallow_water_still_gets_a_speed(depth, speed, want, monkeypatch):
    """I 5 knop på 18 meter sade navigatören inget alls på väg hem: gränsen räknades från farten som inte kaviterar där (6)."""
    g, _, nav = _called_home(monkeypatch, depth=depth, speed=speed)
    assert nav.exit_order(180.0, 14.0)[1] == want


@pytest.mark.parametrize("where", ["kön", "väntande", "obesvarat", None])
def test_sonar_does_not_ask_for_a_turn_while_an_advice_on_the_course_stands(where, monkeypatch):
    """Nord-3, hemkallade: navigatörens "kurs 270" och sonars gir kom samma sekund, och efter lyssningen ville sonar tillbaka till
    kursen före vägen ut."""
    g, _, _ = _called_home(monkeypatch)
    sonar = g.station(SonarRoom)
    g.world.time += 3600
    sonar._straight_course, sonar._straight_since = 180.0, g.now - 1300
    r = SimpleNamespace(kind="suggest", data={"order": "kurs 270"})
    if where == "kön":
        monkeypatch.setattr(g.queue, "queued", lambda: [r])
    elif where == "väntande":
        g.held = r
    elif where == "obesvarat":
        g.suggestion = ("kurs 270", "", g.now)
    g.world.time -= g.now % 5
    sonar._baffles_watch()
    assert (sonar._clear_plan is None) is (where is not None)
