"""Buggjakt (stationer2): lyssningsgiren efter ett sent ja, kikaren som stod kvar efter dykningen."""
import random

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations import SonarRoom
from sim.stations.baffles import CLEAR_KN
from sim.stations.periscope import PeriscopeWatch


def _quiet_game(seed=1):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    g.world.spawners.clear()
    g.world.contacts, g.world.ais = [], []
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append((g.now, e.report)))
    return g, said


def test_a_late_yes_to_the_baffle_turn_keeps_the_plan():
    """Ett ja mer än 60 s efter lyssningsgiren glömde planen: båten blev kvar i 4 kn på lyssningskursen
    utan 'akterut är tomt' och utan förslag om farten."""
    g, said = _quiet_game()
    st = g.world.own.state
    st.course = st.ordered_course = 0.0
    st.speed = st.ordered_speed = 10.0
    st.depth = st.ordered_depth = 100.0
    sonar = g.station(SonarRoom)
    asked = None
    for _ in range(20 * 60):
        g.tick()
        asked = next((t for t, r in said if r.type == "sonar.suggest.clear_baffles"), None)
        if asked is not None:
            break
    assert asked is not None
    for _ in range(75):                      # kaptenen svarar sent
        g.tick()
    assert sonar._clear_plan is not None     # förslaget står: inget avslag
    g.command("ja")
    assert round(st.ordered_speed) == CLEAR_KN
    for _ in range(8 * 60):
        g.tick()
    back = [r for t, r in said if r.type in ("sonar.baffles.clear", "sonar.baffles.speed")]
    assert back, "ingen väg tillbaka efter lyssningen"
    assert back[0].data["speed"] == 10


def test_a_declined_baffle_turn_is_still_forgotten():
    g, said = _quiet_game()
    st = g.world.own.state
    st.course = st.ordered_course = 0.0
    st.speed = st.ordered_speed = 10.0
    st.depth = st.ordered_depth = 100.0
    sonar = g.station(SonarRoom)
    for _ in range(20 * 60):
        g.tick()
        if any(r.type == "sonar.suggest.clear_baffles" for _, r in said):
            break
    g.command("nej")
    for _ in range(70):
        g.tick()
    assert sonar._clear_plan is None


def test_magnification_with_the_periscope_down_after_the_binoculars():
    """`optic` stod kvar som kikare efter dykningen: 'förstoring hög' på periskopdjup gav kikarens svar."""
    g, said = _quiet_game()
    st = g.world.own.state
    st.depth = st.ordered_depth = 17.0
    st.speed = st.ordered_speed = 3.0
    ps = g.station(PeriscopeWatch)
    ps.optic = "kikare"                      # senaste hissningen var kikaren från bryggan
    assert ps.mode is None
    assert g.status().periscope_optic == "periskop"
    g.command("förstoring hög")
    for _ in range(30):
        g.tick()
    types = [r.type for _, r in said]
    assert "off.binoculars.power" not in types
    assert "off.periscope.power" in types
    assert ps.power == "hög"
