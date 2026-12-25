"""Tiden i ett delat hav (KM4, `sim/taktfragan.py`): vem som håller takten, och frågan som ingen tvingas till."""
import json

import pytest

from sim import wire
from sim.net import HOLD_FLOOR, HOLD_MAX_S, IDLE_SCALE_S, Room
from sim.taktfragan import ANSWER_S, ASK, ASK_GAP_S, NO, SHOWN_S, YES, tempo_text


def _room(n=2, key="duell-ovning"):
    room = Room(key, 1)
    seats = [room.take() for _ in range(n)]
    return room, seats


def _say(seat, text):
    seat.handle(json.dumps({"op": "command", "a": [text]}))


def _hunt(room, n):
    k = room.games[n].knowledge
    k.hunt_t = room.games[n].now


def test_only_the_three_words_are_taken():
    assert [tempo_text(t) for t in ("Be om  tid", "tid ja", "TID NEJ", "tid 10", "ja", "be om tid 10")] == [ASK, YES, NO, None, None, None]


def test_the_line_says_why_and_for_whom():
    room, (a, b) = _room()
    assert room.tempo.view(0) == {} == room.tempo.view(1)
    _say(a, "tid 10")
    assert room.tempo.view(0) == {"skal": "vald", "batar": [b.name], "fragbar": True} and room.tempo.view(1) == {}
    _hunt(room, 1)
    assert room.tempo.view(0) == {"skal": "jagad", "batar": [b.name], "fragbar": False}
    push = wire.loads(a.push())["push"]
    assert push["s"]["takt"]["skal"] == "jagad" and "takt" not in wire.loads(b.push())["push"]["s"]


def test_the_caps_are_said_without_a_name():
    room, (a, b) = _room()
    room.shared_cap = 10
    for g in room.games:
        g.time_scale = 30
    assert room.tempo.view(0) == {"skal": "delat", "batar": [], "fragbar": False}
    room.world_cap = 5
    assert room.tempo.view(1) == {"skal": "framst", "batar": [], "fragbar": False}


def test_nobody_is_asked_for_more_than_the_sea_can_go():
    """Kaptenen vill 60×, taket är 10×: de andra blir ombedda om 10×, och med alla i 10× är det taket som håller."""
    room, (a, b) = _room()
    room.shared_cap = 10
    room.games[0].time_scale, room.games[1].time_scale = 60, 5
    assert room.tempo.view(0) == {"skal": "vald", "batar": [b.name], "fragbar": True}
    _say(a, ASK)
    assert room.tempo.view(1)["fraga"] == {"bat": a.name, "tid": 10}
    _say(b, YES)
    assert room.scale() == 10 and {k: room.tempo.view(0)[k] for k in ("skal", "batar", "fragbar")} == {"skal": "delat", "batar": [], "fragbar": False}
    room, (a, b) = _room()                          # taket är nått: b går i det, och ett ja hade inget ändrat
    room.world_cap = 5
    room.games[0].time_scale, room.games[1].time_scale = 30, 5
    assert room.tempo.view(0) == {"skal": "framst", "batar": [], "fragbar": False}
    _say(a, ASK)
    assert room.tempo.asked is None
    room, (a, b) = _room()                          # utan tak: högst 10×
    room.games[0].time_scale, room.games[1].time_scale = 60, 1
    _say(a, ASK)
    assert room.tempo.asked.scale == 10


def test_a_question_that_could_not_raise_the_tempo_is_never_asked():
    room, (a, b) = _room()
    room.tempo.hunted = lambda n: n == 1
    room.tempo._holding = lambda n: [1, 2]          # en jagad och en lugn båt håller takten: ett ja hade inget höjt
    room.games[0].time_scale = 10
    assert not room.tempo.can_ask(0)


def test_yes_is_the_captains_own_order():
    room, (a, b) = _room()
    _say(a, "tid 10"), _say(a, ASK)
    assert room.tempo.view(1) == {"fraga": {"bat": a.name, "tid": 10}} and room.tempo.view(0)["svar"] == {"lage": "vantar", "batar": [b.name]}
    before = len(room.journal) if getattr(room, "journal", None) is not None else None
    _say(b, YES)
    assert room.games[1].time_scale == 10 and room.scale() == 10 and room.tempo.view(1) == {}
    assert room.tempo.view(0) == {"svar": {"lage": "ja", "batar": []}}
    if before is not None:
        assert len(room.journal) > before
    room.advance(0.1)
    room.real_s += SHOWN_S
    room.advance(0.1)
    assert room.tempo.view(0) == {}


def test_no_and_silence_change_nothing():
    for answer in (NO, None):
        room, (a, b) = _room()
        _say(a, "tid 10"), _say(a, ASK)
        if answer:
            _say(b, answer)
        else:
            room.real_s += ANSWER_S
            room.advance(0.1)
        assert room.scale() == 1 and room.games[1].time_scale == 1
        assert room.tempo.view(0)["svar"] == {"lage": "nej" if answer else "tyst", "batar": [b.name]} and "fraga" not in room.tempo.view(1)


def test_one_question_in_five_minutes():
    room, (a, b) = _room()
    _say(a, "tid 10"), _say(a, ASK), _say(b, NO)
    for _ in range(5):
        _say(a, ASK)
    assert "fraga" not in room.tempo.view(1) and not room.tempo.can_ask(0)
    room.real_s = room.tempo.last_t + ASK_GAP_S - 1
    room.tempo.tend()
    assert not room.tempo.can_ask(0)
    room.real_s += 1
    b.order_real = a.order_real = room.real_s
    _say(a, ASK)
    assert "fraga" in room.tempo.view(1)


def test_the_hunted_is_never_asked_and_a_question_falls_when_he_is():
    room, (a, b) = _room()
    _say(a, "tid 10"), _hunt(room, 1), _say(a, ASK)
    assert room.tempo.asked is None
    room, (a, b) = _room()
    _say(a, "tid 10"), _say(a, ASK), _hunt(room, 1)
    assert "fraga" not in room.tempo.view(1)
    _say(b, YES)                                    # ett ja som kom fram för sent
    assert room.games[1].time_scale == 1
    room.advance(0.1)
    assert room.tempo.view(0)["svar"]["lage"] == "tyst"


def test_a_captain_with_his_phone_ringing_or_his_own_time_running_is_never_asked():
    """`tid ja` hade strukit hans `tid till …` utan ett ord."""
    from sim.stations.starpom import FirstOfficer
    room, (a, b) = _room()
    xo = room.games[1].station(FirstOfficer)
    _say(a, "tid 10"), _say(b, "gå hytten")
    xo.ring_t = room.games[1].now
    _say(a, ASK)
    assert room.tempo.asked is None
    xo.ring_t = None
    _say(a, ASK)
    assert "fraga" in room.tempo.view(1)
    xo.ring_t = room.games[1].now                   # telefonen ringer medan frågan står
    _say(b, YES)
    assert room.games[1].time_scale == 1 and "fraga" not in room.tempo.view(1)


def test_the_question_falls_when_the_asker_leaves_or_slows_down():
    for how in ("ut", "tid 1"):
        room, (a, b) = _room()
        _say(a, "tid 10"), _say(a, ASK)
        room.release(a) if how == "ut" else _say(a, how)
        room.advance(0.1)
        assert room.tempo.asked is None and "fraga" not in room.tempo.view(1)


def test_an_answer_without_a_question_does_nothing():
    room, (a, b) = _room()
    for s in (a, b):
        for t in (YES, NO, ASK):
            _say(s, t)
    assert room.scale() == 1 and room.tempo.asked is None
    assert not any("tid" in e.text for g in room.games for e in getattr(g.logbook, "entries", []) if hasattr(e, "text"))


@pytest.mark.parametrize("phase", ["hunted", "calm"])
def test_the_line_never_says_where_or_who(phase):
    room, (a, b) = _room()
    room.captain(1, "K7") if hasattr(room.games[0].world.epoch, "captains") else None
    _say(a, "tid 10")
    if phase == "hunted":
        _hunt(room, 1)
    assert set(room.tempo.view(0)) <= {"skal", "batar", "fragbar", "svar", "fraga"} and "K7" not in json.dumps(room.tempo.view(0))


# ---------------------------------------------------------------------- varför havet går fortare (UT1)
def test_the_one_lifted_after_ten_minutes_hears_why_the_sea_runs_faster_and_nobody_is_named():
    room, (a, b) = _room()
    room.games[0].time_scale, room.games[1].time_scale = 1, 10
    a.lifted = True
    assert room.scale() == HOLD_FLOOR
    assert room.tempo.view(0) == {"fortare": "lyft"}
    assert "fortare" not in room.tempo.view(1)
    room.games[0].time_scale = 5                    # han vill själv 5: inget att förklara
    assert room.tempo.view(0) == {}


def test_the_one_without_orders_hears_that_his_tempo_does_not_count_until_he_gives_one():
    room, (a, b) = _room()
    room.games[0].time_scale, room.games[1].time_scale = 1, 10
    a.order_real = room.real_s - IDLE_SCALE_S
    assert room.scale() == 10 and room.tempo.view(0) == {"fortare": "tyst"} and room.tempo.view(1) == {}
    _say(a, "läget")
    assert room.scale() == 1 and "fortare" not in room.tempo.view(0)


def test_alone_or_with_the_same_tempo_there_is_nothing_to_explain():
    room, (a,) = _room(1)
    a.order_real = room.real_s - 2 * IDLE_SCALE_S
    assert room.tempo.view(0) == {}
    room, (a, b) = _room()
    a.order_real = b.order_real = room.real_s - IDLE_SCALE_S         # ingen har gett någon order: alla räknas
    room.games[1].time_scale = 10
    assert room.scale() == 1 and "fortare" not in room.tempo.view(0)


def test_the_client_says_the_limits_of_the_server():
    """Raderna i `web/client/src/vyer/takt.ts` har gränserna i ord: tid 5, tio minuter och fem minuter."""
    assert (HOLD_FLOOR, HOLD_MAX_S, IDLE_SCALE_S) == (5, 600.0, 300.0)
