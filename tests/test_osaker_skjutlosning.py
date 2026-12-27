"""Torpedrummet säger till om en osäker lösning på nära håll, i krig, och lovar inte mer än den håller (2026-12-27)."""
import random
from types import SimpleNamespace

import pytest

from sim import phrases
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.torpedo_room import TorpedoRoom
from sim.stations.torpedo_room.common import UNSURE_NEAR_NM


def _room(war=True, rng=2.0, quality=Quality.OSAKER, klass=Quality.GOD):
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.tick()
    room = g.station(TorpedoRoom)
    k = g.knowledge
    k.on_detection("S-1", g.now)
    tr = k.tracks["S-1"]
    tr.classification, tr.class_quality = "jagare, ångturbiner, två axlar", klass
    tr.solution = SimpleNamespace(quality=quality, range_nm=rng, state=(0.0, 0.0, 0.0, 0.0), x=0.0, y=0.0)
    k.at_war = lambda: (war, None, None)
    room._aim = lambda s, load: (90.0, 160.0, rng)
    room._neutrals_in_lane = lambda *a: []
    said = []
    room.suggest = lambda key, typ, data, **kw: said.append((typ, data, kw))
    return room, tr, said


def test_unsure_and_near_is_said_once_and_never_as_an_order():
    room, _, said = _room()
    room._readiness()
    room._readiness()
    assert [s[0] for s in said] == ["torp.ready_unsure"]
    assert said[0][2].get("order") is None and said[0][2]["quality"] == Quality.OSAKER


def test_the_real_solution_is_still_said_after_the_unsure_one_but_not_the_other_way():
    room, tr, said = _room()
    room._readiness()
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


def test_the_words_say_unsure_and_promise_no_firing_solution():
    text = phrases.PHRASES["torp.ready_unsure"]({"designation": "S-1", "tube": 1, "type": "53-61", "run_s": 160})
    assert "osäker" in text and "skjutlösning" not in text


def test_silent_when_a_merchant_is_in_the_lane():
    room, _, said = _room()
    room._neutrals_in_lane = lambda *a: [{"designation": "S-2"}]
    room._readiness()
    assert not said
