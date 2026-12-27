"""Provkörarens larm på utläggning 17 som fanns kvar i 18 (utläggning 19): det första uppdragets djup och kontakt, och råken medan radion lyssnar."""
import pytest
from test_forsta_uppdraget import _sea, _xo
from test_utl12_raden import _sea_game

from sim.knowledge import ContactTrack
from sim.stations import first_mission as F
from sim.stations.navigation import NavigationStation
from sim.stations.radio import RadioStation
from sim.stations.sonar_room import SonarRoom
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
