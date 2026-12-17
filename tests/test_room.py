"""Två båtar i samma hav (`sim/sea.py`, rummet `duell-ovning`): låstakten, att båtarna hör och träffar
varandra, utfallet per båt, och att inget av sanningen (båtarnas id:n) syns i rapporterna."""
import random
import re

import pytest

from sim.events import GameEnded, ReportDelivered
from sim.geo import bearing_to
from sim.sea import open_room
from sim.weapons import TORPEDO_TYPES, launch_torpedo


def _room(seed=3):
    games = open_room("duell-ovning", seed)
    reports = [[], []]
    for n, g in enumerate(games):
        g.bus.subscribe(ReportDelivered, lambda e, n=n: reports[n].append(e.report))
    return games, reports


def _both(games, n=1):
    for _ in range(n):
        for g in games:
            g.tick()


def test_the_world_waits_for_every_boat():
    a, b = open_room("duell-ovning", 1)
    assert a.world is b.world and a.boat is not b.boat
    for _ in range(5):
        a.tick()
    assert a.now == b.now == 0                 # A har bett om fem sekunder, B om ingen
    b.tick()
    assert a.now == 1
    for _ in range(4):
        b.tick()
    assert a.now == b.now == 5                 # A:s begäran räckte för fem


def test_each_boat_has_its_own_order_and_streams():
    a, b = open_room("duell-ovning", 1)
    assert "UBÅT K-114" in a.secret_order and "UBÅT K-119" in b.secret_order
    assert a.rng_for("sonar").random() != b.rng_for("sonar").random()


def test_the_boats_hear_each_other_as_an_unknown_submarine():
    games, reports = _room()
    a, b = games
    A, B = a.boat, b.boat
    B.state.x, B.state.y = A.state.x + 0.6, A.state.y
    B.state.course = B.state.ordered_course = A.state.course = A.state.ordered_course = 0.0
    _both(games, 240)
    for g in games:
        held = [tr for tr in g.knowledge.tracks.values() if tr.held]
        assert held, "ingen kontakt på den andra båten"
    for rs in reports:
        text = " ".join(r.text for r in rs)
        assert not re.search(r"\bOWN\d*\b", text)       # sanningens id:n


def test_a_practice_torpedo_under_the_other_boat_wins_the_duel():
    games, _ = _room()
    a, b = games
    A, B = a.boat, b.boat
    B.state.x, B.state.y = A.state.x, A.state.y + 1.2
    B.state.speed = B.state.ordered_speed = 0.0
    ended = {}
    for n, g in enumerate(games):
        g.bus.subscribe(GameEnded, lambda e, n=n: ended.setdefault(n, e))
    t = launch_torpedo(a.world, TORPEDO_TYPES["övning"], bearing_to(A.state.x, A.state.y, B.state.x, B.state.y),
                       boat=A)
    assert t.owner_id == A.id
    for _ in range(300):
        _both(games)
        if a.over:
            break
    assert ended[0].outcome == "duel_won" and ended[1].outcome == "duel_lost"
    assert "K-114 har vunnit" in ended[0].summary["text"] and "K-114 har vunnit" in ended[1].summary["text"]


def test_the_other_boats_torpedo_is_a_torpedo_in_the_water():
    games, reports = _room()
    a, b = games
    A, B = a.boat, b.boat
    B.state.x, B.state.y = A.state.x, A.state.y + 1.5
    launch_torpedo(a.world, TORPEDO_TYPES["övning"], 0.0, boat=A)
    _both(games, 20)
    assert any("torped" in r.text.lower() for r in reports[1] if r.alarm)
    assert not any(r.alarm and "torped i vattnet" in r.text.lower() for r in reports[0])


def test_the_boats_can_collide():
    games, _ = _room()
    a, b = games
    A, B = a.boat, b.boat
    B.state.x, B.state.y, B.state.depth = A.state.x + 0.02, A.state.y, A.state.depth
    _both(games, 3)
    assert a.world.mission.get("collisions")


def test_one_captain_quits_and_the_other_hears_it():
    games, _ = _room()
    a, b = games
    ended = {}
    for n, g in enumerate(games):
        g.bus.subscribe(GameEnded, lambda e, n=n: ended.setdefault(n, e))
    a.command("avbryt uppdraget bekräftat")
    _both(games)
    assert ended[0].outcome == "quit" and ended[1].outcome == "quit_other"
    assert "K-114" in ended[1].summary["text"]


@pytest.mark.slow
def test_same_seed_same_duel():
    def run():
        games, reports = _room(5)
        for t in range(900):
            for g in games:
                if g.status().suggestion and t % 5 == 0:
                    g.command("ja")
                g.tick()
        return [[(r.t_due, r.text) for r in rs] for rs in reports]
    assert run() == run()


def _near(games, dx=0.6):
    a, b = games
    A, B = a.boat, b.boat
    B.state.x, B.state.y = A.state.x + dx, A.state.y + 0.3
    for g in games:                                      # samma kurs och fart: de håller avståndet
        st = g.boat.state
        st.course = st.ordered_course = 0.0
        st.speed = st.ordered_speed = 4.0


def test_the_other_boat_is_seen_surfaced_through_the_periscope_and_on_radar():
    games, reports = _room()
    a, b = games
    _near(games)
    b.command("ytläge")
    a.command("periskopdjup")
    _both(games, 250)
    a.command("periskop")
    _both(games, 30)
    a.command("radar")
    _both(games, 30)
    text = " ".join(r.text for r in reports[0])
    assert "sovjetisk atomubåt i ytläge" in text
    assert "Radar: S-1" in text or "Radar: S-" in text
    assert "OWN" not in text


def test_only_the_masts_show_at_periscope_depth_and_nothing_deeper():
    from sim.periscope import boats_in_view
    games, reports = _room()
    a, b = games
    _near(games)
    for g in games:
        g.command("periskopdjup")
    _both(games, 250)
    assert boats_in_view(a.world, a.boat) == []          # på periskopdjup utan master: inget att se
    b.command("periskop upp")
    _both(games, 5)
    seen = boats_in_view(a.world, a.boat)
    assert [v.kind for v in seen] == ["sub627_masts"]
    a.command("periskop")
    _both(games, 30)
    assert any("master från en ubåt" in r.text for r in reports[0])


def test_the_other_boats_radar_sets_off_our_radar_warner():
    games, reports = _room()
    a, b = games
    _near(games, 1.5)
    for g in games:
        g.command("periskopdjup")
    _both(games, 250)
    a.command("radar")
    _both(games, 20)
    assert any(r.text.startswith("Radarvarnare") for r in reports[1])


def test_the_end_texts_carry_the_boats_own_number():
    from sim.game import outcome_text
    a, b = open_room("duell-ovning", 1)
    b.scenario.outcome_text.pop("lost", None)              # den allmänna texten, med båtens namn
    assert outcome_text(b.scenario, "lost").startswith("K-119 är förlorad")
    assert outcome_text(a.scenario, "lost").startswith("K-114 är förlorad")
