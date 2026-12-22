"""Världsoraklet (`kalibrering/varldsorakel.py`): larmen mot sanningen i världen med flera båtar."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from varldsorakel import WorldOrakel, build_room, run  # noqa: E402

from sim.weapons import TORPEDO_TYPES, launch_torpedo  # noqa: E402


def _room(boats: int = 2):
    room = build_room(1, boats)
    for s in room.seats:
        room.take(token=s.token)
    return room, WorldOrakel(room)


def _go(room, orakel, seconds: int) -> None:
    for _ in range(seconds):
        room.advance(1.0)
        orakel.after_step()


@pytest.mark.slow
def test_a_boat_sunk_by_another_boats_torpedo_ends_without_alarms():
    """Det kända felet (rättat i 7.0): en egen torped går mot de andra båtarna (`weapons._targets`) och sänkte dem med
    `_sink`, som bara satte `sunk`; ingen `World.end(…, boat=)`, så båtens spel gick vidare utan utfall (regel 1) och dess
    besättning rapporterade vidare (regel 2). Nu är träffen den båtens förlust och skyttens hemkallelse
    (`weapons._hit_boat`, `goals.OwnBoatSunk`), och oraklet larmar inte. Träffen byggs som i ett huvudlöst prov: B en
    sjömil rakt förut från A, båda på 10 m (den raka torpeden går på 5 m), en 53-61 ur A:s tub rakt mot den, utan
    blindgångare och förtidsdetonation."""
    room, orakel = _room()
    ga, gb = room.games
    a, b = ga.boat, gb.boat
    b.state.x, b.state.y = a.state.x, a.state.y + 1.0
    for boat in (a, b):
        boat.state.depth = 10.0
        boat.state.order_depth(10)
        boat.state.speed = 0.0
        boat.state.order_speed(0)
    t = launch_torpedo(ga.world, TORPEDO_TYPES["53-61"], 0.0, boat=a)
    t.dud, t.premature_nm = False, None
    t.state.course = 0.0
    t.state.order_course(0.0)
    _go(room, orakel, 200)
    assert b.sunk and gb.over and gb.outcome_key() == "lost"
    assert ga.over and ga.outcome_key() == "own_boat_sunk"
    assert not orakel.larm, orakel.larm


@pytest.mark.slow
def test_a_resting_boat_that_moves_or_is_heard_is_flagged():
    room, orakel = _room()
    ga, gb = room.games
    sea = ga.sea
    _go(room, orakel, 5)
    sea.rest(1)
    _go(room, orakel, 5)
    assert not orakel.larm
    gb.boat.state.x += 0.5                            # någon flyttar den vilande båten
    _go(room, orakel, 2)
    assert [x["typ"] for x in orakel.larm] == ["vilande_rör_sig"]


@pytest.mark.slow
def test_a_short_run_with_sessions_has_no_alarms_and_writes_nothing_when_asked_not_to():
    r = run((2, 0.25, 1, "ja", True, False))
    assert r["mins"] == 15 and r["larm"] == []


@pytest.mark.slow
def test_the_yes_bot_hears_the_reports_and_answers():
    """Till S1 fick boten aldrig rapporterna (`Captain.feed`), och ja-boten svarade aldrig ja på ett förslag."""
    r = run((2, 1.0, 1, "ja", False, False))
    assert r["answers"] > 0 and r["larm"] == []
    assert run((2, 1.0, 1, "passiv", False, False))["answers"] == 0


@pytest.mark.slow
def test_the_time_at_rest_is_not_time_at_low_speed():
    room, orakel = _room()
    sea, b = room.games[1].sea, room.games[1].boat
    _go(room, orakel, 5)
    since = orakel.orakel[b.id].slow_since = room.games[1].now
    sea.rest(1)
    _go(room, orakel, 100)
    sea.wake(1)
    _go(room, orakel, 1)
    now = orakel.orakel[b.id].slow_since
    assert now is None or now >= since + 99
