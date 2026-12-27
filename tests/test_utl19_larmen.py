"""Provkörarens larm på utläggning 17 som fanns kvar i 18 (utläggning 19): det första uppdragets djup och kontakt, och råken medan radion lyssnar."""
import pytest
from test_forsta_uppdraget import _sea, _xo
from test_karibiens_uppdrag import _tell
from test_norska_uppdrag import _tail
from test_utl12_raden import _sea_game

from sim.geo import angle_diff
from sim.knowledge import ContactTrack
from sim.stations import first_mission as F
from sim.stations.engineering import EngineeringStation
from sim.stations.navigation import NavigationStation
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.stations.tail import AWAY_DEG, TURN_DEG
from sim.tma import BearingObs


# --- det första uppdraget -----------------------------------------------------------------------
@pytest.mark.parametrize("layer, now, deep", [
    (51.0, 36.0, None),             # starpom gick själv upp över skiktet: "djup 60", och två minuter senare "djup 36" (första råd ut 361)
    (70.0, 17.0, 55), (120.0, 17.0, 60), (None, 17.0, 60),
    (30.0, 17.0, None)])            # skiktet högt: hellre kvar än under det
def test_to_listen_we_never_go_down_through_the_layer(monkeypatch, layer, now, deep):
    g, _ = _sea()
    xo, st = _xo(g), g.boat.state
    st.depth = st.ordered_depth = now
    st.speed = st.ordered_speed = F.QUIET_KN
    monkeypatch.setattr(g.station(SonarRoom), "layer_depth", lambda: layer)
    monkeypatch.setattr(g.station(SonarRoom), "listening_depth", lambda: None)
    monkeypatch.setattr(xo, "dive_depth", lambda want, *a, **kw: want)
    part, order, _ = xo._next("lyssna", 0)
    assert part == "fart" and order == (f"djup {deep}" if deep else None)


@pytest.mark.parametrize("source, found", [("sonar", "S-2"), ("ping", None)])
def test_the_ship_in_the_order_never_pings(monkeypatch, source, found):
    """Fyra titter på fyra minuter mot S-2, som var jagaren som pingade (första råd ut 361)."""
    g, _ = _sea()
    xo = _xo(g)
    g.knowledge.tracks.clear()
    tr = g.knowledge.tracks["S-2"] = ContactTrack("S-2", g.now)
    tr.observations.append(BearingObs(g.now, 10.0, 1.0, 0.0, 0.0, 0.0, designation="S-2", source=source))
    tr.held = True
    monkeypatch.setattr(xo, "_place_bearing", lambda: 10.0)
    assert xo._find() == found


@pytest.mark.parametrize("step", ["kontakt", "ben", "närma", "bild"])
def test_a_target_that_pings_later_is_dropped(monkeypatch, step):
    """Valet prövades mot pingen, men inte efteråt: starpom höll fast vid den tills sonar klassat den som örlogsfartyg."""
    g, _ = _sea()
    xo = _xo(g)
    monkeypatch.setattr(xo, "_ours", lambda: F.FIRST)
    monkeypatch.setattr(xo, "_place_bearing", lambda: 10.0)
    xo._begin()
    xo.step, xo.target = F.STEPS.index(step), "S-2"
    g.knowledge.tracks.clear()
    tr = g.knowledge.tracks["S-2"] = ContactTrack("S-2", g.now)
    tr.held = True
    for source, left in (("sonar", ("S-2", step)), ("ping", (None, "kontakt"))):
        tr.observations.append(BearingObs(g.now, 10.0, 1.0, 0.0, 0.0, 0.0, designation="S-2", source=source))
        xo._drop_pinger()
        assert (xo.target, F.STEPS[xo.step]) == left
    assert xo._find() is None and "S-2" in xo.wrong
    xo.target, xo.step, xo.wrong = "S-2", None, ()
    assert xo._find() is None               # också utan genomgången


# --- kavitationen strax över gränsen, och svansens gir -------------------------------------------
@pytest.mark.parametrize("ordered, depth, kn, said", [
    (70.0, 70.0, 9.0, "fart 8"), (70.0, 70.0, 8.0, None), (75.0, 75.0, 9.0, None),
    (100.0, 70.0, 9.0, None)])              # på väg ned: det går över
def test_the_engineer_says_so_when_we_cavitate_steadily_however_little(ordered, depth, kn, said):
    """Nio knop på 70 m, där gränsen är 8,8: tolv minuter under bomberna utan ett ord (clyde krig sänder frö 1)."""
    g, _ = _sea()
    st = g.boat.state
    st.depth, st.ordered_depth, st.speed, st.ordered_speed = depth, ordered, kn, kn
    cav = g.station(EngineeringStation)._cavitation_advice()
    assert (cav and cav[0]) == said


def test_the_turn_never_goes_towards_a_contact_that_sonar_cannot_name():
    """"Ingen ubåt hörd", kurs 124, med S-7 okänd i bäring 122 (norska krig frö 501)."""
    sea, games, th, t = _tail()
    g = games[0]
    _tell(th, sea.world, g, t)
    off = g.station(OfficerStation)
    g.knowledge.tracks.clear()
    assert off._tail_heard([]) is None
    tr = g.knowledge.tracks["S-7"] = ContactTrack("S-7", g.now)
    tr.observations.append(BearingObs(g.now, 122.0, 1.0, 0.0, 0.0, 0.0, designation="S-7"))
    tr.held = True
    assert off._tail_heard([]) == 122.0
    assert abs(angle_diff(off._tail_course(24.0, TURN_DEG, 122.0), 122.0)) >= AWAY_DEG
    tr.classification = "handelsfartyg"
    assert off._tail_heard([]) is None


# --- råken medan radion lyssnar -----------------------------------------------------------------
@pytest.mark.parametrize("back, up, depth, waits", [
    ((0, 60.0, None), True, 28.0, True), ((0, 60.0, None), False, 28.0, False), (None, False, 28.0, False), ((0, 60.0, None), True, 60.0, False)])
def test_the_way_to_the_lead_waits_while_the_radio_listens_on_its_own_advice(monkeypatch, back, up, depth, waits):
    """"Djup 60, sök råk" medan radion ännu lyssnade på antenndjup, på kaptenens ja till hans råd."""
    g = _sea_game(depth=depth, speed=0.0)
    nav, radio, asked = g.station(NavigationStation), g.station(RadioStation), []
    radio._listen_back, radio._listen_up = back, up
    for name, value in (("_lead_range", 1.0), ("lead_late", False), ("_lead_too_far", False), ("_under_lead", False)):
        monkeypatch.setattr(nav, name, lambda *a, value=value: value)
    monkeypatch.setattr(nav, "_lead_waits_for_fix", lambda new: False)
    monkeypatch.setattr(nav, "lead_place", lambda: type("P", (), {"x": 1.0, "y": 1.0, "t": 10**9})())
    monkeypatch.setattr(nav, "suggest", lambda key, *a, order=None, **kw: asked.append(order))
    nav._lead_advice(new=True)
    assert (asked == []) is waits
