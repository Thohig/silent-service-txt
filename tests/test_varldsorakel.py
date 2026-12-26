"""Världsoraklet (`kalibrering/varldsorakel.py`): larmen mot sanningen i världen med flera båtar."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from orakel import SLOW_S  # noqa: E402
from varldsorakel import WorldOrakel, build_room, run  # noqa: E402

from sim.events import Boarded  # noqa: E402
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
    from skytt import known
    r = run((2, 1.0, 1, "ja", False, False))
    assert r["answers"] > 0 and [a for a in r["larm"] if known(a) is None] == []        # de kända fynden: `skytt.KNOWN`
    assert run((2, 1.0, 1, "passiv", False, False))["answers"] == 0


def _slow_then_rest(before: int):
    """Båt 1 i 3 kn sedan `before` s, som besättningen föreslog; den vilar 100 s och väcks med samma beordrade fart."""
    room, orakel = _room()
    g, o = room.games[1], orakel.orakel[room.games[1].boat.id]
    _go(room, orakel, 5)
    g.boat.state.order_speed(3)
    o.slow_since = since = g.now - before
    _go(room, orakel, 60)                               # larmet prövas en gång i minuten
    first = [x[0] for x in o.larm]
    g.sea.rest(1)
    _go(room, orakel, 100)
    g.sea.wake(1)
    g.boat.state.order_speed(3)
    _go(room, orakel, 60)
    assert o.slow_since == since                        # perioden bröts aldrig
    return first, [x[0] for x in o.larm], o


@pytest.mark.slow
def test_the_time_at_rest_is_not_time_at_low_speed():
    first, larm, o = _slow_then_rest(SLOW_S - 90)       # över gränsen bara om vilan räknas
    assert first == larm == [] and 99 <= o.slow_rest <= 101


@pytest.mark.slow
def test_the_same_low_speed_is_flagged_once_also_after_a_rest():
    first, larm, _ = _slow_then_rest(SLOW_S)
    assert first == larm == ["låg_fart_kvar"]


def test_the_rules_follow_whoever_has_the_command():
    """Starpom följer råden också när kaptenen inte gör det: då prövas `stilla` och jagaren (`says_yes`)."""
    room, orakel = _room()
    for who, yes, want in (("kapten", set(), False), ("starpom", set(), True), ("kapten", {0}, True)):
        orakel.yes = yes
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(type(room.seats[0]), "who", property(lambda s, w=who: w))
            orakel.after_step()
        assert orakel.orakel[room.games[0].boat.id].says_yes is want


def test_a_boat_that_was_already_at_sea_has_not_entered_now():
    """Sparprovet öppnar ett hav som gått i en halvtimme: jagaren vid en båt som spelat hela tiden är inget fel i inträdet (`entry.place`)."""
    room, _ = _room()
    w, b = room.games[0].world, room.games[0].boat
    w.time = 1800
    orakel = WorldOrakel(room)
    v = next(v for v in w.contacts if v.side == "enemy" and v.kind == "destroyer")
    v.state.x, v.state.y = b.state.x + 2.0, b.state.y

    def near() -> bool:
        orakel.orakel[b.id]._entry()
        orakel.boat_larm()
        return any(x["typ"] == "fiende_vid_inträdet" for x in orakel.larm)
    assert not near()
    room.games[0].bus.publish(Boarded(1800))        # … men den som går in nu prövas
    assert near()


@pytest.mark.slow
def test_the_time_at_rest_is_not_time_lying_still():
    """Kaptenen utloggad i 85 minuter under en öppning i isen, och larmet kom när båten väcktes (nord3 borta frö 2)."""
    room, orakel = _room()
    g, o = room.games[1], orakel.orakel[room.games[1].boat.id]
    _go(room, orakel, 5)
    g.sea.rest(1)
    _go(room, orakel, 5)
    o.still_t = g.now - 5000
    g.sea.wake(1)
    _go(room, orakel, 1)
    assert o.still_t is None or o.still_t >= g.now - 1


def test_a_boat_waiting_for_the_captains_word_is_not_stuck_but_one_that_is_not_waiting_is(monkeypatch):
    """Starpom har befälet under råken: ytläget är kaptenens beslut. Väntar båten inte på honom är den stilla av ett fel (`stilla`)."""
    room, orakel = _room()
    g = room.games[0]
    o = orakel.orakel[g.boat.id]
    monkeypatch.setattr(o, "tick", lambda: None)
    for who, waits, kept in (("starpom", True, False), ("starpom", False, True), ("kapten", True, True)):
        monkeypatch.setattr(type(room.seats[0]), "who", property(lambda s, w=who: w))
        monkeypatch.setattr(o, "waits_for_captain", lambda w=waits: w)
        o.still_t = 1
        orakel.after_step()
        assert (o.still_t == 1) is kept
