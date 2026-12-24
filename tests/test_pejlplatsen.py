"""Pejlplatsen (RA5, `sim/pejlplatsen.py`): långa eller täta sändningar från samma plats, hos fienden och hos radiomannen."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from varld import epoch_game  # noqa: E402

from sim import campaign, enemy, medbatar, pejlplatsen, phrases  # noqa: E402
from sim.en.fras_radio import PHRASES as ENGLISH  # noqa: E402
from sim.enemy import RingSearch  # noqa: E402
from sim.entities import Emission  # noqa: E402
from sim.events import HuntSigns, ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.knowledge import ContactTrack  # noqa: E402
from sim.pejlplatsen import Fix, center, same_place, weight  # noqa: E402
from sim.reports import Quality  # noqa: E402
from sim.stations.radio.station import RadioStation  # noqa: E402


@pytest.fixture
def g():
    return epoch_game("karibien", 1, boats=2, phase="kris")


def _heard(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _run(g, s):
    for _ in range(s):
        g.tick()


def _send(g, x, y, seconds=60.0, boat=None):
    g.world.emissions.append(Emission("hf", x, y, boat or g.boat.id, g.now, duration=seconds))
    g.scenario.theatre._hunt_consequences(g.world)


def _up(g):
    g.boat.state.depth = g.boat.state.ordered_depth = 15.0
    g.boat.state.speed = g.boat.state.ordered_speed = 0.0


# ---------------------------------------------------------------------- regeln
def test_one_short_transmission_is_nothing_and_more_or_longer_ones_are():
    f = lambda t, s=22.0, x=0.0: Fix(t, x, 0.0, 1.75, s)  # noqa: E731
    assert weight([f(0)]) == weight([f(0, 34.0)]) == 0
    assert weight([f(0), f(1)]) == 1 and weight([f(0, 60.0)]) == 1
    assert weight([f(0), f(1), f(2)]) == 2 and weight([f(0, 60.0), f(1, 60.0)]) == 2
    old = [f(0), f(3600), f(3600, x=pejlplatsen.MOVE_NM)]
    assert same_place(old, 0.0, 0.0, pejlplatsen.SPOT_S + 1) == [old[1]]        # för länge sedan, och för långt bort
    x, y, sigma = center([f(0), f(1, x=2.0)])
    assert (x, y) == (1.0, 0.0) and sigma == pytest.approx(1.75 / 2 ** 0.5)
    assert pejlplatsen.HEARD_S == enemy.DF_MIN_S


# ---------------------------------------------------------------------- fienden
def test_two_from_the_same_place_give_a_tighter_and_longer_search_round_both_fixes(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 30.0)
    grp = th.hunters[0]
    assert grp.ais[0].search.r_max == RingSearch(0, 0, 0, 0).r_max and "war_spots" not in g.world.mission
    first = th.fixes[g.boat.id][0]
    g.world.time += 900
    th.fixes[g.boat.id][0] = Fix(first.t, o.x, o.y, first.sigma, 30.0)       # säkert inom SPOT_NM från nästa, vad slumpen än säger
    _send(g, o.x, o.y, 30.0)
    assert g.world.mission["war_spots"] == 1 and len(th.hunters) == 1
    for ai in grp.ais:
        assert (ai.search.grow_kn, ai.search.r_max) == (campaign.SPOT_GROW_KN, campaign.SPOT_RING_NM)
        assert ai.search.r0 == pytest.approx(center(th.fixes[g.boat.id])[2] + 1.0) and ai.search.r0 < 2.5
    normal = min(campaign.SEARCH_MAX_S, campaign.SEARCH_BASE_S + campaign.SEARCH_PER_LEVEL_S * th.readiness.at(g.now))
    assert grp.until == g.now + int(normal) + campaign.SPOT_LONGER_S


def test_the_clearest_place_brings_a_second_group_but_never_a_third(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 120.0)                       # tydligast genast, men gruppen är nyss sänd
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 1
    g.world.time += campaign.SPOT_SECOND_S
    for f in th.fixes[g.boat.id]:                   # säkert samma plats, vad slumpen än säger
        th.fixes[g.boat.id] = [Fix(f.t, o.x, o.y, f.sigma, f.seconds)]
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 2 and all(ai.search.r_max == campaign.SPOT_RING_NM for grp in th.hunters for ai in grp.ais)
    g.world.time += campaign.SPOT_SECOND_S
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 2


def test_the_next_group_comes_sooner_to_a_place(g):
    th = g.scenario.theatre
    assert th._hunt_gap(0.0, 0) == campaign.HUNT_GAP_S and th._hunt_gap(1.0, 2) == th._hunt_gap(1.0, 0) / 3


def test_short_and_moved_is_as_before(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 30.0)
    g.world.time += 3600
    _send(g, o.x + 25.0, o.y, 30.0)
    assert "war_spots" not in g.world.mission
    assert all(ai.search.r_max == 20.0 and ai.search.grow_kn == campaign.SEARCH_GROW_KN for ai in th.hunters[0].ais)


def test_a_moved_boat_leaves_the_tight_ring_when_they_lose_her_or_hear_her_elsewhere():
    rs = RingSearch(0.0, 0.0, 0, 2.0, grow_kn=campaign.SPOT_GROW_KN, r_max=campaign.SPOT_RING_NM)
    assert rs.radius(10 ** 5) == campaign.SPOT_RING_NM
    rs.restart(5.0, 5.0, 100)
    assert (rs.grow_kn, rs.r_max) == (campaign.SEARCH_GROW_KN, 20.0)


def test_a_staff_boat_and_a_sea_without_the_epoch_have_no_places(g, monkeypatch):
    monkeypatch.setattr(medbatar, "is_staff", lambda w, b: True)
    monkeypatch.setattr(campaign, "is_staff", lambda w, b: True)
    _send(g, 10.0, 10.0)
    assert not g.scenario.theatre.fixes
    monkeypatch.undo()
    g.world.epoch = None
    _send(g, 20.0, 10.0)
    assert not g.scenario.theatre.fixes


def test_under_the_ice_the_submarine_searches_there_longer():
    g = epoch_game("nord3", 1, boats=2, phase="kris")
    th = g.scenario.theatre
    _send(g, 20.0, 20.0, 120.0)
    s = th.sub_searches[0]
    normal = min(campaign.SEARCH_MAX_S, campaign.SEARCH_BASE_S + campaign.SEARCH_PER_LEVEL_S * th.readiness.at(g.now))
    assert s.until == g.now + int(normal) + 2 * campaign.SPOT_LONGER_S


# ---------------------------------------------------------------------- radiomannen
def test_the_radioman_asks_once_before_the_second_from_the_same_place(g):
    heard, radio = _heard(g), g.station(RadioStation)
    _up(g)
    g.command("sänd kort rapport")
    _run(g, 60)
    assert len(radio._sent_from) == 1 and "radio.spot_confirm" not in [r.type for r in heard]
    _up(g)
    g.command("sänd kort rapport")
    _run(g, 5)
    ask = next(r for r in heard if r.type == "radio.spot_confirm")
    assert "sände härifrån för en minut sedan" in ask.text and "8 sjömil" in ask.text and radio.tx_done_t is None
    g.command("ja")
    assert radio.tx_done_t is not None
    _run(g, 60)
    _up(g)
    g.command("sänd kort rapport")                      # han har sagt det: ingen fråga till härifrån
    assert radio.tx_done_t is not None


def test_no_question_after_moving_when_hunted_or_when_it_cannot_be_sent(g):
    radio = g.station(RadioStation)
    x, y = g.own_position_estimate()
    radio._sent_from = (Fix(g.now, x + pejlplatsen.MOVE_NM, y, 0.5, 22.0),)
    assert radio.spot_word(22) == {}
    radio._sent_from = (Fix(g.now, x, y, 0.5, 22.0),)
    assert radio.spot_word(22)["spot"]["n"] == 1
    heard = _heard(g)
    g.boat.state.depth = 60.0
    g.command("sänd kort rapport")
    _run(g, 30)
    assert [r.type for r in heard if r.type.startswith("radio.")] == ["radio.refused"]
    _up(g)
    g.bus.publish(HuntSigns(g.now, "ping"))
    g.command("sänd kort rapport")
    assert radio.tx_done_t is not None
    g.world.epoch = None
    assert radio.spot_word(200) == {}


def test_afterwards_he_says_why_they_came_only_from_what_is_known(g):
    heard, radio = _heard(g), g.station(RadioStation)
    x, y = g.own_position_estimate()
    t0 = g.now
    radio._sent_from = (Fix(t0, x, y, 0.5, 22.0), Fix(t0 + 1, x, y, 0.5, 22.0))
    tr = ContactTrack("S-77", t0 + 300, "trolig jagare", Quality.OSAKER)
    g.knowledge.tracks["S-77"] = tr
    g.world.time += 30 * 60
    assert radio._came(radio._sent_from[-1]) is None    # hörd efter fem minuter: han var redan nära
    tr.first_t = t0 + 25 * 60
    assert radio._came(radio._sent_from[-1])[0] == "heard"
    g.bus.publish(HuntSigns(g.now, "ping"))
    for _ in range(60):
        radio._spot_watch()
        g.world.time += 1
    _run(g, 40)
    came = [r for r in heard if r.type == "radio.spot_came"]
    assert len(came) == 1 and came[0].data["why"] == "hunted" and came[0].quality == Quality.GOD
    assert "30 minuter efter att vi sänt 2 gånger från samma plats. Troligen" in came[0].text
    assert "They found us 30 minutes after we had transmitted 2 times" in ENGLISH["radio.spot_came"](came[0].data)


def test_one_short_transmission_is_never_the_explanation(g):
    radio, heard = g.station(RadioStation), _heard(g)
    radio._sent_from = (Fix(g.now, *g.own_position_estimate(), 0.5, 22.0),)
    g.world.time += 30 * 60
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 60)
    assert "radio.spot_came" not in [r.type for r in heard]


def test_the_warning_stands_in_the_advice_in_both_languages():
    d = {"now": True, "position": True, "short": True, "short_s": 22, "seconds": 60, "risk": "måttlig"}
    for n, sv, en in ((0, "Så lång sändning", "that long"), (1, "sände härifrån för 5 minuter", "from here 5 minutes ago"),
                      (3, "sänt härifrån 3 gånger", "from here 3 times")):
        w = {**d, "spot": {"n": n, "min": 5, "long": not n, "move": 8}}
        assert sv in phrases.PHRASES["radio.suggest.report"](w) and en in ENGLISH["radio.suggest.report"](w)
        assert sv not in phrases.PHRASES["radio.suggest.report"](d)


def test_places_and_transmissions_are_saved(g):
    radio = g.station(RadioStation)
    _send(g, 10.0, 10.0)
    radio._sent_from = (Fix(g.now, 1.0, 2.0, 0.5, 22.0),)
    h = Game.from_state(g.to_state())
    h = h[0] if isinstance(h, (list, tuple)) else h
    assert h.scenario.theatre.fixes == g.scenario.theatre.fixes
    assert h.station(RadioStation)._sent_from == radio._sent_from
