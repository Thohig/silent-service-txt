"""Farten efter lyssningen akterut med flytkabeln ute (provköraren 2026-12-28: svansen frö 6 och jagad frö 17, larmet `låg_fart_kvar`)."""
import pytest
from test_utl12_raden import _listened, _sea_game

from sim.advice import Level
from sim.stations.baffles import CLEAR_COOLDOWN_S
from sim.stations.sonar_room import SonarRoom


def _cable_listened(monkeypatch, g):
    """Sonar har lyssnat klart med kabeln ute, och kaptenen har sagt ja till "kurs 000, fart 4"."""
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(sonar, "_navigator", lambda: None)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: True)
    monkeypatch.setattr(g.knowledge, "threat_held", lambda: False)
    g.boat.sys.propulsion = "turbine"
    sonar._clear_listen(st)
    assert asked == ["kurs 000, fart 4"] and sonar._back_asked == (g.now, 9)
    g.world.time += 20
    g.follow(asked[0], {"level": Level.LEARN, "mark": "sonar.baffles.clear"})
    return sonar, st, asked


def test_sonars_own_way_back_is_no_other_advice_about_the_speed(monkeypatch):
    """Ja till sonars "kurs 306 och fart 4 igen" räknades som ett annat följt fartråd: påminnelsen ströks när radion var klar (svansen frö 6)."""
    g = _sea_game(depth=40.0)
    sonar, st, asked = _cable_listened(monkeypatch, g)
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st) and sonar._back_asked is not None      # kabeln är ute
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: False)              # radion är klar
    assert sonar._back_again(st) and asked[-1] == "fart 7" and sonar._back_asked is None


@pytest.mark.parametrize("forgotten", [False, True])
def test_the_radios_speed_for_the_cable_is_taken_back_too(monkeypatch, forgotten):
    """Stympat på långvågen: "fart 3", och sonar glömde påminnelsen för att farten inte var 4. Tre knop resten av spelet (jagad frö 17)."""
    g = _sea_game(depth=40.0)
    sonar, st, asked = _cable_listened(monkeypatch, g)
    g.world.time += 300
    st.ordered_speed = st.speed = 3.0
    g.follow("fart 3", {"level": Level.MISSION, "mark": "radio.garbled"})
    assert not sonar._back_again(st) and sonar._back_asked is not None
    if forgotten:
        g.followed = ()                                                     # det följda rådet glöms efter tio minuter, farten står kvar
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st) and sonar._back_asked is not None      # kabeln är ute
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: False)
    assert sonar._back_again(st) and asked[-1] == "fart 7" and sonar._back_asked is None


@pytest.mark.parametrize("order, by", [("fart 3", None), ("fart 2", "eng.suggest.cavitation"), ("fart 6", "radio.garbled")])
def test_another_speed_is_not_the_listening_speed(monkeypatch, order, by):
    """Kaptenens egen lägre fart, ett annat råd om farten, och en högre fart: ingen påminnelse."""
    g = _sea_game(depth=40.0)
    sonar, st, asked = _cable_listened(monkeypatch, g)
    g.world.time += 300
    st.ordered_speed = st.speed = float(order.split()[1])
    if by is None:
        g.followed = tuple(f for f in g.followed if f.axis != "speed")      # som `Game` gör vid kaptenens egen order
    else:
        g.follow(order, {"level": Level.MISSION, "mark": by})
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: False)
    g.world.time += CLEAR_COOLDOWN_S
    assert not sonar._back_again(st) and sonar._back_asked is None and len(asked) == 1


@pytest.mark.parametrize("mark", ["radio.cable.fast", "radio.garbled"])
def test_in_a_scenario_the_radios_speed_stands_when_astern_is_clear(monkeypatch, mark):
    """I scenarierna väntar sonar inte på radion med farten (`_cable_out` gäller världen): har kaptenen just följt radions "fart 3" för
    kabeln ber sonar om kursen och farten som den är, inte "fart 7 igen" som drar kabeln under mitt i sambandet (granskningen, karibien frö 2)."""
    import random

    from sim.game import Game
    from sim.scenario import build_scenario
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    assert not g.station(SonarRoom).in_world
    g.boat.state.depth = g.boat.state.ordered_depth = 40.0
    sonar, st, asked = _listened(monkeypatch, g)
    monkeypatch.setattr(sonar, "_navigator", lambda: None)
    monkeypatch.setattr(sonar, "_up_for_radio", lambda: True)
    st.speed = st.ordered_speed = 3.0
    g.follow("fart 3", {"level": Level.MISSION, "mark": mark})
    sonar._clear_listen(st)
    assert asked == ["kurs 000, fart 3"] and sonar._back_asked is None
