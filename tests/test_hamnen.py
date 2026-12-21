"""Hamnen (7.6): båten vid kajen i Poljarnyj, starpoms rundtur och genomgång, och provturen."""
import json
import random
import re

import pytest

from server.omrade import AREA_MENU, WORLD_AREAS, Area, area_path
from server.spelare import new_key
from sim import phrases
from sim.area import KOLA
from sim.crisis_story import FACTS, facts_for
from sim.events import Boarded, GameEnded, ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.goals import TrialGoal
from sim.scenario import build_scenario
from sim.scenario.hamnen import harbor_room
from sim.scenario.varld import renewed_boat, world_patrol_room, world_patrol_scenario
from sim.sea import Sea
from sim.stations.harbor_officer import DEPART_ORDER, STOPS, HarborOfficer

TOUR_VIEWS = [s.view for s in STOPS]


def _game(seed: int = 1) -> tuple[Game, list]:
    g = Game(build_scenario("provtur", random.Random(seed)), seed=seed)
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return g, out


def _run(g: Game, seconds: int, answer: str | None = None, wait: int = 5) -> list[str]:
    """Kör tiden; svara på varje förslag efter `wait` sekunder. Ger orderna i förslagen som besvarades."""
    said, seen = [], None
    for _ in range(seconds):
        g.tick()
        if g.over:
            break
        sug = g.active_suggestion()
        if sug is None or answer is None:
            seen = None
        elif seen is None or seen[0] != sug[0]:
            seen = (sug[0], g.now)
        elif g.now - seen[1] >= wait:
            said.append(sug[0])
            g.command(answer)
            seen = None
    return said


def _games(scs, seed: int) -> list[Game]:
    sea = Sea(scs[0].world)
    return [Game(sc, seed=seed, sea=sea) for sc in scs]


def _until(g: Game, pred, most: int) -> None:
    for _ in range(most):
        if pred():
            return
        g.tick()
    raise AssertionError("hände inte i tid")


def _types(out) -> list[str]:
    return [r.type for r in out]


# ------------------------------------------------------------------ rundturen
def test_the_whole_tour_goes_through_the_views_in_tab_order_with_only_yes():
    g, out = _game()
    views: list[str] = []
    answered: list[str] = []
    seen = None
    for _ in range(1500):
        g.tick()
        v = g.status().tour
        if v and (not views or views[-1] != v):
            views.append(v)
        if "tour.done" in _types(out):
            break
        sug = g.active_suggestion()
        seen = None if sug is None else seen if seen and seen[0] == sug[0] else (sug[0], g.now)
        if seen and g.now - seen[1] >= 4:
            answered.append(seen[0])
            g.command("ja")
            seen = None
    assert views == TOUR_VIEWS
    assert answered[0] == "rundtur"
    assert [a for a in answered if a not in ("rundtur", "vidare")] == [s.order for s in STOPS]     # en order per steg
    assert answered.count("vidare") == len(STOPS)
    assert g.status().tour is None and g.boat.sys.moored
    crew = [(r.data["role"], r.data["view"]) for r in out if r.type == "tour.crew"]
    assert crew == [(role.value, s.view) for s in STOPS for role in s.crew]
    assert g.boat.state.depth == 0 and g.boat.state.ordered_depth == 0           # djup 30 förbereddes bara
    assert "harbor.prepared" in _types(out)


def test_the_views_are_the_registrys_and_in_its_order():
    from ui.views import REGISTRY
    tab = [v.name for v in REGISTRY if v.name in TOUR_VIEWS and v.name not in ("hytt", "logg", "översikt")]
    assert set(TOUR_VIEWS) <= {v.name for v in REGISTRY}
    assert TOUR_VIEWS == ["översikt", *tab, "hytt", "logg"]


def test_the_tour_can_be_ended_and_started_again_and_the_trial_follows():
    g, out = _game()
    _until(g, lambda: g.active_suggestion() is not None, 60)
    g.command("ja")
    _until(g, lambda: g.status().tour == "översikt", 30)
    g.command("vidare")
    _until(g, lambda: g.status().tour == "sjökort", 30)
    g.command("rundtur slut")
    _until(g, lambda: "tour.ended" in _types(out), 30)
    assert g.status().tour is None
    _until(g, lambda: "brief.quay" in _types(out), 60)
    _until(g, lambda: (g.active_suggestion() or ("",))[0] == DEPART_ORDER, 120)
    g.command("rundtur")
    _until(g, lambda: g.status().tour == "översikt", 30)


def test_no_goes_straight_to_the_order_and_the_boat_casts_off():
    g, out = _game()
    _until(g, lambda: g.active_suggestion() is not None, 60)
    assert g.active_suggestion()[0] == "rundtur"
    g.command("nej")
    _until(g, lambda: "brief.quay" in _types(out), 60)
    assert "tour.stop" not in _types(out)
    _until(g, lambda: (g.active_suggestion() or ("",))[0] == DEPART_ORDER, 120)
    x, y = g.boat.state.x, g.boat.state.y
    assert g.boat.sys.moored
    g.command("ja")
    _until(g, lambda: not g.boat.sys.moored, 30)
    _run(g, 300)
    assert "harbor.cast_off" in _types(out) and distance(x, y, g.boat.state.x, g.boat.state.y) > 0.3
    g.command("rundtur")                                    # till sjöss: ingen rundtur
    _run(g, 20)
    assert "tour.not_here" in _types(out)


def test_an_unanswered_offer_does_not_stop_the_briefing():
    g, out = _game()
    _run(g, 260)
    assert "brief.quay" in _types(out)


def test_moored_the_boat_lies_still_and_nothing_that_needs_water_is_done():
    g, out = _game()
    x, y = g.boat.state.x, g.boat.state.y
    for order in ("djup 100", "kurs 90", "eld 1", "ping", "djup 0, kurs 200"):
        g.command(order)
        _run(g, 8)
    _run(g, 600)
    s = g.boat.state
    assert (s.x, s.y, s.depth, s.ordered_depth) == (x, y, 0, 0) and g.boat.sys.moored
    assert "harbor.at_quay" in _types(out) and "harbor.prepared" in _types(out)
    assert not any(t.owner_id == g.boat.id for t in g.world.contacts if hasattr(t, "owner_id"))


def test_only_the_fairway_ordered_asks_for_speed():
    g, _ = _game()
    _until(g, lambda: g.active_suggestion() is not None, 60)
    g.command("nej")
    g.command("farleden")
    _until(g, lambda: (g.active_suggestion() or ("",))[0] == "fart 8", 200)
    g.command("ja")
    _until(g, lambda: not g.boat.sys.moored, 30)


def test_the_tour_word_answers_in_other_scenarios():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.command("rundtur")
    _run(g, 15)
    assert "tour.not_here" in _types(out) and g.status().tour is None


def test_the_tour_survives_saving():
    g, _ = _game()
    _until(g, lambda: g.active_suggestion() is not None, 60)
    g.command("ja")
    _until(g, lambda: g.status().tour == "översikt", 30)
    state = json.loads(json.dumps(g.to_state()))
    h = Game.from_state(state)
    a, b = [], []
    g.bus.subscribe(ReportDelivered, lambda e: a.append((g.now, e.report.text)))
    h.bus.subscribe(ReportDelivered, lambda e: b.append((h.now, e.report.text)))
    for game in (g, h):
        _run(game, 200, "ja")
    assert a and a == b


# ------------------------------------------------------------------ berättelsen
def test_the_story_only_tells_what_has_happened_by_then():
    assert facts_for(8) == [0]
    assert facts_for(None) == [0]
    assert facts_for(23) == [0, 1]
    assert facts_for(28) == [2, 3]
    for f in FACTS:
        assert not re.search(r"[A-Za-z]", f.ru)


def test_the_briefing_at_the_quay_names_the_four_boats_and_no_truth_ids():
    scs = harbor_room(random.Random(4), boats=5)
    texts = [phrases.PHRASES["brief.quay"](g.station(HarborOfficer)._story()) for g in _games(scs, 4)[::4]]
    for t in texts:
        assert all(b in t for b in ("B-4", "B-36", "B-59", "B-130")) and "Anadyr" in t and "8 oktober" in t
        assert "karantän" not in t                                  # den kom den 22 oktober
        assert not re.search(r"\b(?:OWN|SKR1\b|DD\d|T\d)", t)
    assert "vi är en av dem" in texts[0] and "vi följer efter dem" in texts[1]


def test_a_new_patrol_in_the_world_gets_a_shorter_briefing_only_when_boarded():
    scs = world_patrol_room(random.Random(3), boats=2)
    games = _games(scs, 3)
    g = games[0]
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.bus.publish(Boarded(g.now))
    st = g.station(HarborOfficer)
    for _ in range(40):
        for game in games:
            game.tick()
    brief = [r for r in out if r.type == "brief.patrol"]
    assert len(brief) == 1 and "krig" in brief[0].text and "28 oktober" in brief[0].text
    assert st.stop is None


# ------------------------------------------------------------------ provturen
def test_the_harbour_is_the_worlds_first_area():
    assert WORLD_AREAS[0] == "kola" and set(WORLD_AREAS) <= set(AREA_MENU)
    sc = world_patrol_scenario(random.Random(1), KOLA)
    assert sc.trial and sc.theatre is None and sc.world.goal(TrialGoal) is not None
    assert not sc.at_war and not any(c.side == "enemy" for c in sc.world.contacts)


@pytest.mark.parametrize("seed", range(4))
def test_eight_berths_lie_apart_in_the_water(seed):
    scs = world_patrol_room(random.Random(seed), KOLA, boats=8)
    w = scs[0].world
    assert len({s.boat_name for s in scs}) == 8
    pos = [b.state for b in w.all_boats]
    for i, a in enumerate(pos):
        assert w.env.seabed.depth_at(a.x, a.y) > 25
        for b in pos[i + 1:]:
            assert distance(a.x, a.y, b.x, b.y) > 0.08
    assert all(b.sys.moored and b.state.speed == 0 for b in w.all_boats)
    assert all(s.boat_name in s.secret_order and "8 OKTOBER 1962" in s.secret_order for s in scs)


def test_the_boats_at_the_quay_are_no_contacts_but_one_that_leaves_is():
    a, b, c = _games(harbor_room(random.Random(3), boats=3), 3)
    heard = []
    b.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report.type))

    def run(seconds: int) -> None:
        for _ in range(seconds):
            for g in (a, b, c):
                g.tick()
    run(300)
    assert not [t for t in heard if t.split(".")[0] in ("sonar", "plot") or t == "bridge.contact"]
    a.command("fart 8, kurs 20")
    run(120)
    assert "bridge.contact" in heard


def test_a_new_boat_in_the_harbour_gets_the_same_berth():
    scs = harbor_room(random.Random(2), boats=3)
    old = scs[1].world.all_boats[1].state
    boat, sc = renewed_boat(scs[1], random.Random(9), 1)
    assert (boat.state.x, boat.state.y) == (old.x, old.y) and boat.sys.moored and boat.id == "OWN2-2"
    assert sc.boat_name == scs[1].boat_name


@pytest.mark.slow
def test_all_boats_leave_the_quay_without_touching_each_other_or_the_ground():
    scs = harbor_room(random.Random(5), boats=8)
    games = _games(scs, 5)
    for g in games:
        g.command("farleden, fart 8")
    for _ in range(2400):
        for g in games:
            g.tick()
    w = games[0].world
    assert not w.boat_outcomes
    assert all(b.sys.hull == 1.0 and not b.sys.moored for b in w.all_boats)
    assert all(b.state.y > 4 for b in w.all_boats)


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(4))
def test_the_trial_is_done_with_only_yes(seed):
    g, out = _game(seed)
    ended: list = []
    g.bus.subscribe(GameEnded, ended.append)
    _run(g, 5 * 3600, "ja", wait=10)
    assert ended and ended[0].outcome == "trial_done", (g.now, _types(out)[-8:])
    text = ended[0].summary["text"]
    assert "Norska havet" in text and "Karibien" in text
    done = next(r for r in out if r.type == "train.done")
    assert "provturen är genomförd" in done.text
    assert not any(re.search(r"[A-Za-z]", r.speech or "") for r in out if r.type.split(".")[0] in ("tour", "harbor", "brief"))
    assert g.boat.sys.hull == 1.0


def test_one_boats_finished_trial_ends_only_that_boat():
    scs = harbor_room(random.Random(6), boats=2)
    a, b = _games(scs, 6)
    goal = a.world.goal(TrialGoal)
    goal.finish(b.boat.id, a.now + 5)
    for _ in range(20):
        for g in (a, b):
            if not g.over:
                g.tick()
    assert a.world.boat_outcomes[b.boat.id]["outcome"] == "trial_done"
    assert a.boat.id not in a.world.boat_outcomes and not a.over and b.over


def test_the_harbour_on_the_server(tmp_path):
    """En ny kapten ligger vid kajen och får erbjudandet; platsen vid kajen står kvar när området öppnas igen."""
    a = Area("kola", area_path(tmp_path, "kola"), seed=3, now=0.0)
    me, other = new_key(), new_key()
    a.enter(1, me)
    a.enter(2, other)
    g = a.room.games[0]
    berths = [(x.boat.state.x, x.boat.state.y) for x in a.room.games]
    assert len(set(berths)) == len({x.scenario.boat_name for x in a.room.games}) == len(a.room.games)
    assert all(x.boat.sys.moored for x in a.room.games)
    now = 0.0
    while g.now < 30:
        now += 0.05
        a.frame(now)
    assert g.active_suggestion()[0] == "rundtur"
    assert (g.boat.state.x, g.boat.state.y) == berths[0]            # vaknade vid kajen, inte flyttad
    a.save()
    b = Area("kola", area_path(tmp_path, "kola"), seed=9, now=0.0)
    b.enter(1, me)
    assert (b.room.games[0].boat.state.x, b.room.games[0].boat.state.y) == berths[0]
    assert b.room.games[0].boat.sys.moored
