"""Torpedrummet säger till om en osäker lösning på nära håll, i krig, och lovar inte mer än den håller (2026-12-27)."""
import random
from types import SimpleNamespace

import pytest

from sim import phrases
from sim.advice import Concern, Level
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.torpedo_room import TorpedoRoom
from sim.stations.torpedo_room.common import UNSURE_LANE_S, UNSURE_NEAR_NM


def _track(g, designation, klass, quality=Quality.GOD, bearing=90.0, t=None):
    k = g.knowledge
    k.on_detection(designation, g.now)
    tr = k.tracks[designation]
    tr.classification, tr.class_quality = klass, quality
    tr.observations = [SimpleNamespace(t=g.now if t is None else t, bearing=bearing, source="sonar", range_nm=None)]
    return tr


def _room(war=True, rng=2.0, quality=Quality.OSAKER, klass=Quality.GOD):
    """Stationen med sitt riktiga `suggest`, tubval och banprövning; bara lösningen och kursen (090) är givna."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.tick()
    room = g.station(TorpedoRoom)
    tr = _track(g, "S-1", "jagare, ångturbiner, två axlar", klass)
    tr.solution = SimpleNamespace(quality=quality, range_nm=rng, state=(0.0, 0.0, 0.0, 0.0), x=0.0, y=0.0, t=g.now)
    g.knowledge.at_war = lambda: (war, None, None)
    g.concerns = lambda: []
    room._aim = lambda s, load: (90.0, 160.0, rng)
    room._solution_for = lambda d: (tr, tr.solution)
    said = []
    room.say = lambda typ, data=None, **kw: said.append((typ, data, kw))
    return room, tr, said


def test_unsure_and_near_is_said_once_and_never_as_an_order():
    room, _, said = _room()
    room._readiness()
    room.game.world.time += 7200
    room._readiness()
    assert [s[0] for s in said] == ["torp.ready_unsure"]
    assert "order" not in said[0][1] and said[0][2]["quality"] == Quality.OSAKER


def test_the_real_solution_is_still_said_after_the_unsure_one_without_an_order_between():
    room, tr, said = _room()
    room._readiness()
    room.game.world.time += 120
    tr.solution.quality = Quality.GOD
    room._readiness()
    tr.solution.quality = Quality.OSAKER
    room._readiness()
    assert [s[0] for s in said] == ["torp.ready_unsure", "torp.ready"]


@pytest.mark.parametrize("case", [dict(war=False), dict(rng=UNSURE_NEAR_NM + 0.1), dict(quality=Quality.DALIG),
                                  dict(klass=Quality.OSAKER)])
def test_silent_in_peace_far_away_on_a_poor_solution_or_an_unknown_target(case):
    room, _, said = _room(**case)
    room._readiness()
    assert not said


def test_it_names_the_tube_the_order_would_fire():
    room, _, said = _room()
    room.tubes[6].load = "53-62T"
    room._readiness()
    assert (said[0][1]["tube"], said[0][1]["type"]) == (7, "53-62T") and room._pick_tube("S-1") == 7


def test_it_waits_while_a_danger_is_on_and_is_said_afterwards():
    room, _, said = _room()
    room.game.concerns = lambda: [Concern(Level.ESCAPE, "hunted", room.now)]
    room._readiness()
    assert not said
    room.game.concerns = lambda: []
    room._readiness()
    assert [s[0] for s in said] == ["torp.ready_unsure"]


@pytest.mark.parametrize("klass, bearing, ago, silent", [
    ("handelsfartyg, diesel", 97.0, 0, True),           # hörs nu, sju grader från banan
    ("fiskebåt", 103.0, 1700, True),                    # tappad för nästan en halvtimme sedan
    ("fiskebåt", 103.0, UNSURE_LANE_S + 60, False),
    ("handelsfartyg, diesel", 180.0, 0, False),
    ("jagare, ångturbiner", 97.0, 0, False),            # ett annat örlogsfartyg är inget skäl att tiga
])
def test_silent_only_with_a_known_neutral_the_same_way(klass, bearing, ago, silent):
    room, _, said = _room()
    room.game.world.time += 7200
    tr = _track(room.game, "S-2", klass, bearing=bearing, t=room.now - ago)
    tr.held = ago == 0
    room._readiness()
    assert (not said) == silent


@pytest.mark.parametrize("rng, words", [(0.12, "mindre än en sjömil"), (1.2, "ungefär 1 sjömil"), (2.4, "ungefär 2 sjömil")])
def test_the_words_say_unsure_and_promise_no_firing_solution(rng, words):
    text = phrases.PHRASES["torp.ready_unsure"]({"designation": "S-1", "tube": 7, "type": "53-62T", "range": rng})
    assert words in text and "osäker" in text and "skjutlösning" not in text and "nära" not in text


def test_too_deep_to_fire_is_said_instead_of_promising_a_shot_now():
    room, _, said = _room()
    room.own.state.depth = 160.0
    room._readiness()
    text = phrases.PHRASES["torp.ready_unsure"](said[0][1])
    assert "för djupt" in text and "nu blir" not in text
