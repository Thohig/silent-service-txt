"""Pingen med fel beteckning (utläggning 20): en kontakt som tappats lånade ut sin beteckning till varje pingare i samma bäring, hur länge som
helst, för varje sådan ping förnyade tiden (Karibien i fred frö 3: S-4 hade lämnat havet, och 25 minuter senare hette en annan S-4)."""
import random

import pytest

from sim.events import HuntSigns, ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.sonar import TransientHeard, _Tracking
from sim.stations.sonar_room import PING_KNOWN_S, SonarRoom


@pytest.fixture
def room():
    g = Game(build_scenario("kuba", random.Random(2)), seed=2, warm_up=False)
    g.world.ais.clear()
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    return g, g.station(SonarRoom), said


def _ping(g, sonar, t, bearing, designation=None, rl=130.0):
    g.world.time = t
    sonar._on_sound(TransientHeard("ping", bearing, 30.0, designation, rl))


def _names(sonar):
    return {k for k in sonar._pings if not k.startswith("okänd")}


def test_another_pinger_does_not_keep_a_lost_contacts_name_alive(room):
    g, sonar, _ = room
    _ping(g, sonar, 100, 10.0, "S-4")
    for t in range(120, 100 + PING_KNOWN_S + 1, 20):    # maskinerna på S-4 hörs inte längre, men det pingar i samma bäring
        _ping(g, sonar, t, 10.0)
    assert _names(sonar) == {"S-4"} and len(sonar._pings) == 1       # kort nog: samma pingare, som förut
    _ping(g, sonar, 100 + PING_KNOWN_S + 20, 10.0)
    assert not _names(sonar) and len(sonar._pings) == 1


def test_the_name_goes_but_the_hunt_and_the_reports_go_on(room):
    """Pingaren är densamma när beteckningen släpps: ingen ny 'Någon söker', jakten och jakttecknen fortsätter utan uppehåll."""
    g, sonar, said = room
    signs = []
    g.bus.subscribe(HuntSigns, lambda e: signs.append(e.t))
    _ping(g, sonar, 100, 10.0, "S-4", 150.0)
    last = 100 + PING_KNOWN_S + 200
    for t in range(110, last + 1, 10):
        _ping(g, sonar, t, 10.0, None, 150.0)
    (key, p), = sonar._pings.items()
    assert key.startswith("okänd") and p["hunting"] and p["fast"]
    late = [t for t in range(110, last + 1, 10) if t > 200]
    assert set(late) <= set(signs)
    for _ in range(5):
        g.tick()
    assert [r.type for r in said].count("sonar.ping.first") == 1
    assert [r.type for r in said].count("sonar.ping.fast") == 1


def test_heard_again_the_contact_gets_its_name_back(room):
    g, sonar, _ = room
    _ping(g, sonar, 100, 10.0, "S-4")
    last = 100 + PING_KNOWN_S + 60
    for t in range(120, last + 1, 20):
        _ping(g, sonar, t, 10.0)
    assert not _names(sonar)
    _ping(g, sonar, last + 20, 10.0, "S-4")
    assert set(sonar._pings) == {"S-4"}


def test_a_ping_without_a_name_is_not_from_a_contact_we_hear(room):
    """Hörs maskinerna på S-4 får dess pingar beteckningen av sonar själv: en utan, i samma bäring, är någon annans."""
    g, sonar, _ = room
    sonar.sensor._tracks["x"] = _Tracking(designation="S-4", held=True)
    _ping(g, sonar, 100, 10.0, "S-4")
    _ping(g, sonar, 120, 11.0)
    assert len(sonar._pings) == 2 and _names(sonar) == {"S-4"}
    sonar.sensor._tracks["x"].held = False              # nyss tappad: pingen kan vara dess, som förut
    _ping(g, sonar, 122, 10.0, "S-4")
    sonar._pings = {"S-4": sonar._pings["S-4"]}
    _ping(g, sonar, 142, 10.0)
    assert set(sonar._pings) == {"S-4"}


def test_an_old_save_without_the_time_counts_from_the_last_ping(room):
    g, sonar, _ = room
    _ping(g, sonar, 100, 10.0, "S-4")
    del sonar._pings["S-4"]["known"]
    _ping(g, sonar, 120, 10.0)
    assert _names(sonar) == {"S-4"}
    for t in range(140, 100 + PING_KNOWN_S + 41, 20):
        _ping(g, sonar, t, 10.0)
    assert not _names(sonar)


def _dropped(g, sonar):
    """S-4 jagar oss, och dess maskiner har inte hörts på så länge att sonar släppt beteckningen. Ger tiden för den senaste pingen."""
    _ping(g, sonar, 100, 10.0, "S-4", 150.0)
    last = 100 + PING_KNOWN_S + 20
    for t in range(110, last + 1, 10):
        _ping(g, sonar, t, 10.0, None, 150.0)
    assert not _names(sonar)
    return last


def test_the_hunter_is_still_the_one_it_was_for_the_radio_but_never_in_a_report(room):
    g, sonar, said = room
    last = _dropped(g, sonar)
    assert sonar.hunting_pingers() == ["S-4"] and sonar.pingers_within(5, 60) == []
    for _ in range(5):
        g.tick()
    before = len(said)
    for t in range(last + 60, last + 400, 60):          # takten går ned: "pingarna har minskat takten", utan namn
        _ping(g, sonar, t, 10.0, None, 150.0)
    for _ in range(5):
        g.tick()
    pings = [r for r in said[before:] if r.type.startswith("sonar.ping")]
    assert pings and all(r.data["designation"] is None and "S-4" not in r.text for r in pings)


def test_the_old_name_is_forgotten_when_it_can_no_longer_be_the_pinger(room):
    g, sonar, _ = room
    last = _dropped(g, sonar)
    sonar.sensor._tracks["x"] = _Tracking(designation="S-4", held=True)     # S-4 hörs igen, och pingen är inte dess
    _ping(g, sonar, last + 10, 10.0, None, 150.0)
    (p,) = sonar._pings.values()
    assert p["hunting"] and sonar.hunting_pingers() == []


def test_the_old_name_is_forgotten_after_a_long_silence_and_when_heard_again(room):
    g, sonar, _ = room
    last = _dropped(g, sonar)
    _ping(g, sonar, last + 1000, 10.0, None, 150.0)
    assert not any("was" in p for p in sonar._pings.values())
    sonar._pings.clear()
    last = _dropped(g, sonar)
    _ping(g, sonar, last + 10, 10.0, "S-4", 150.0)
    assert sonar.hunting_pingers() == ["S-4"] and not any("was" in p for p in sonar._pings.values())
