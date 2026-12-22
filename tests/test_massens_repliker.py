"""Mässens repliker (R6, `sim/stations/mess_talk.py`): ur det besättningen vet, sällan, och bara när kaptenen sitter där."""
import json
import random
import re

import pytest

from sim import phrases
from sim.events import NuclearOrderRead, ReportDelivered, TelegramReceived
from sim.game import Game
from sim.knowledge import ContactTrack
from sim.scenario import build_scenario
from sim.stations import mess_talk
from sim.stations.mess_talk import DOWN_S, FRESH_S, TALK, TALK_REAL_S
from sim.stations.officer import OfficerStation
from sim.stations.starpom import FirstOfficer
from sim.stations.torpedo_room import TorpedoRoom
from sim.stations.torpedo_room.common import Running


def _mess(key="kuba", seated=True):
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    talk = []
    g.bus.subscribe(ReportDelivered, lambda e: talk.append(e.report) if e.report.type == "mess.talk" else None)
    xo = g.station(FirstOfficer)
    if seated:
        g.command("mässen")
        xo.talk_wait_s, xo.talk_seat_s = 0.0, 60.0
    return g, xo, talk


def _say(g, xo):
    """Låt mässen prata (utan att vänta i verklig tid) och leverera det som sägs."""
    xo.talk_wait_s = 0.0
    xo._talk_update()
    n = [r for r in _drain(g) if r.type == "mess.talk"]
    return n[0].data["about"] if n else None


def _drain(g):
    out = [e[-1] for e in g.queue._heap]
    g.queue._heap.clear()
    return out


def _hit(g, type="53-61", end="hit"):
    g.station(TorpedoRoom).finished.append(
        Running(1, 1, type, "S-1", 0.0, g.now - 60, g.now, g.now + 60, end_t=g.now, end=end))


def _sunk(g):
    g.knowledge.tracks["S-1"] = tr = ContactTrack("S-1", first_t=g.now)
    tr.sunk_t = g.now


def test_nothing_happened_nothing_is_said():
    g, xo, _ = _mess()
    assert _say(g, xo) is None


def test_the_attack_is_talked_about_once():
    g, xo, _ = _mess()
    _hit(g)
    assert _say(g, xo) == "hit" and _say(g, xo) is None
    _sunk(g)
    assert _say(g, xo) == "sunk" and _say(g, xo) is None


def test_a_sinking_is_not_told_again_as_a_hit():
    g, xo, _ = _mess()
    _hit(g)
    _sunk(g)
    assert _say(g, xo) == "sunk" and _say(g, xo) is None


@pytest.mark.parametrize("type,end", [("övning", "hit"), ("53-61", "dud"), ("53-61", "silent"), ("53-61", "early")])
def test_a_miss_or_an_exercise_is_no_success(type, end):
    g, xo, _ = _mess()
    _hit(g, type, end)
    assert _say(g, xo) is None


def test_someone_elses_sinking_is_not_ours():
    g, xo, _ = _mess()
    _sunk(g)
    assert _say(g, xo) is None


def test_the_hunt_only_when_it_is_over():
    g, xo, _ = _mess()
    g.world.time = 1000
    g.knowledge.hunt_t = g.now
    assert _say(g, xo) is None                      # de har oss
    g.world.time += 400
    assert _say(g, xo) == "hunt" and _say(g, xo) is None


def test_the_telegram_and_the_war():
    g, xo, _ = _mess()
    g.world.time = 1000
    g.bus.publish(TelegramReceived(g.now, "Här är Moskva.", "broadcast", 1))
    assert _say(g, xo) is None                      # Moskva är inget telegram
    g.bus.publish(TelegramReceived(g.now, "FRÅN HUVUDSTABEN.", "telegram", 2))
    assert _say(g, xo) == "telegram" and _say(g, xo) is None
    g.world.time += 60
    g.bus.publish(TelegramReceived(g.now, "KRIG.", "telegram", 3))
    g.bus.publish(NuclearOrderRead(g.now, None, True, "telegram 3"))
    assert _say(g, xo) == "war" and _say(g, xo) is None


def test_a_telegram_that_repeats_the_war_is_no_news():
    g, xo, _ = _mess()
    k = g.knowledge
    g.world.time = 1000
    k.nuclear_orders[:] = [(0, None, True, "ordern")]
    g.bus.publish(NuclearOrderRead(g.now, None, True, "telegram 3"))
    assert _say(g, xo) is None
    k.nuclear_orders[:] = [(0, None, False, "ordern"), (900, None, True, "telegram 1"), (990, None, True, "telegram 2")]
    assert _say(g, xo) == "war" and xo.talk_said["war"] == 900 and _say(g, xo) is None
    k.nuclear_orders.append((995, None, False, "telegram 3"))
    assert mess_talk._war_came(k.nuclear_orders) is None


def test_long_since_we_were_up():
    g, xo, _ = _mess()
    xo._talk_update()
    g.world.time += DOWN_S + 1
    assert _say(g, xo) == "down" and _say(g, xo) is None
    g.world.time += DOWN_S
    assert _say(g, xo) == "down"
    g.boat.state.depth = 15.0
    assert _say(g, xo) is None and xo.up_t == g.now


def test_old_news_is_not_talked_about():
    g, xo, _ = _mess()
    _hit(g)
    g.world.time += FRESH_S + 1
    assert _say(g, xo) is None


def test_silence_the_phone_and_other_rooms_keep_the_table_quiet():
    g, xo, _ = _mess()
    _hit(g)
    g.station(OfficerStation).hushed = True
    assert _say(g, xo) is None
    g.station(OfficerStation).hushed = False
    xo.ring_t = g.now
    assert _say(g, xo) is None
    xo.ring_t = None
    xo.captain_at = "cabin"
    assert _say(g, xo) is None


@pytest.mark.parametrize("scale", [1, 60])
def test_at_most_every_five_real_minutes(scale):
    """Tiden går fort i mässen: gränsen är i verklig tid, och därmed minst fem minuter också i spelet."""
    g, xo, _ = _mess()
    g.time_scale = scale
    said = []
    for i in range(3 * TALK_REAL_S * scale):
        g.world.time += 1
        if i % 7 == 0:
            g.knowledge.telegrams.append(TelegramReceived(g.now, "X", "telegram", i))      # ständigt något nytt
        xo._talk_update()
        said += [g.now] * sum(r.type == "mess.talk" for r in _drain(g))
    assert 2 <= len(said) <= 4
    assert all(b - a >= TALK_REAL_S * scale - 1 for a, b in zip(said, said[1:]))


def test_the_line_reaches_the_log_with_russian_and_as_routine():
    g, xo, talk = _mess()
    _hit(g)
    for _ in range(3):
        xo.talk_wait_s = min(xo.talk_wait_s, 0.0)
        g.tick()
        if talk:
            break
    r = talk[0]
    assert r.speaker == "Mässen" and r.text and re.search("[а-я]", r.speech) and not re.search("[a-z]", r.speech)
    assert r.rank == 0 and r.spoken and not r.alarm


def test_no_names_no_numbers_and_all_topics_are_covered():
    names = {m.name for m in Game(build_scenario("kuba", random.Random(1)), seed=1).crew.values()}
    for about, lines in TALK.items():
        for n, (sv, ru) in enumerate(lines):
            d = {"about": about, "n": n}
            assert phrases.PHRASES["mess.talk"](d) == sv and phrases.RU_PHRASES["mess.talk"](d) == ru
            assert not re.search(r"\d", sv + ru) and not re.search("[a-zA-Z]", ru)
            assert not any(name in sv for name in names)


def test_saved_and_read_back_also_without_the_fields():
    g, xo, _ = _mess()
    _hit(g)
    assert _say(g, xo) == "hit"
    state = json.loads(json.dumps(g.to_state()))
    g2 = Game.from_state(state)
    xo2 = g2.station(FirstOfficer)
    assert xo2.talk_said == xo.talk_said and _say(g2, xo2) is None
    g3, xo3, _ = _mess()
    for f in ("talk_wait_s", "talk_seat_s", "talk_said", "talk_count", "up_t"):
        xo3.__dict__.pop(f, None)                   # en sparfil från före replikerna
    xo4 = Game.from_state(json.loads(json.dumps(g3.to_state()))).station(FirstOfficer)
    assert xo4.talk_said is None and xo4.talk_wait_s == mess_talk.SEATED_REAL_S
