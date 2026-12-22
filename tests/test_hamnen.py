"""Hamnen (7.6), verkstad sedan H2: båten vid kajen i Poljarnyj, starpoms rundtur och genomgång, och provturen."""
import json
import random
import re

import pytest

from server.omrade import AREA_MENU, HARBOR, HARBOR_ENV, WORLD_AREAS, Area, area_path, world_areas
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


@pytest.fixture(autouse=True)
def _workshop(monkeypatch):
    """Hamnen på servern är verkstad sedan H2: miljövariabeln öppnar den."""
    monkeypatch.setenv(HARBOR_ENV, "1")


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
    g.command("rundtur")                                    # till sjöss går den också (H2)
    _run(g, 20)
    assert g.status().tour == "översikt"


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


def test_the_tour_can_be_done_in_every_scenario():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.command("rundtur")
    _run(g, 15)
    assert "tour.stop" in _types(out) and g.status().tour == "översikt"
    assert "tour.offer" not in _types(out)                  # men den erbjuds bara i världen och vid kajen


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
def test_the_harbour_opens_only_with_the_variable(monkeypatch):
    monkeypatch.delenv(HARBOR_ENV, raising=False)
    assert HARBOR == "kola" and HARBOR not in WORLD_AREAS and world_areas() == WORLD_AREAS
    monkeypatch.setenv(HARBOR_ENV, "1")
    assert world_areas() == (*WORLD_AREAS, "kola") and set(world_areas()) == set(AREA_MENU)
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
    assert "klara för patrull" in text and "Norska havet" not in text and "Karibien" not in text   # H2: inget nästa hav
    done = next(r for r in out if r.type == "train.done")
    assert "provturen är genomförd" in done.text
    assert not any(re.search(r"[A-Za-z]", r.speech or "") for r in out if r.type.split(".")[0] in ("tour", "harbor", "brief"))
    assert g.boat.sys.hull == 1.0


def test_a_finished_trial_does_not_end_the_boat_in_the_world():
    """I världen (7.7) går båten vidare till Norska havet: staben ger ordern, och ingen båt slutar."""
    scs = harbor_room(random.Random(6), boats=2)
    a, b = _games(scs, 6)
    goal = a.world.goal(TrialGoal)
    goal.finish(b.boat.id, a.now + 5)
    for _ in range(20):
        for g in (a, b):
            if not g.over:
                g.tick()
    assert not a.world.boat_outcomes and not a.over and not b.over
    assert b.knowledge.transfer == "norska" and a.knowledge.transfer is None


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


def _full_harbour(tmp_path, seed: int = 3) -> tuple[Area, list[str]]:
    a = Area("kola", area_path(tmp_path, "kola"), seed=seed, now=0.0)
    keys = [new_key() for _ in a.room.games]
    for c, k in enumerate(keys):
        a.enter(c, k)
    return a, keys


def test_boats_left_at_the_quay_never_fill_the_harbour(tmp_path):
    """Granskningen av 7.6: åtta spelare som tittat in och gått stängde hamnen för gott för den nionde."""
    a, keys = _full_harbour(tmp_path)
    assert a.enter(50, new_key())[0][1] == "e"                      # alla ombord: fullt på riktigt
    for c in range(len(keys)):
        a.leave(c)
        a.seen[c] = 1000.0 + (c if c != 5 else -1)                  # nummer 5 gick först
    a.room.games[2].boat.sys.moored = False                         # till sjöss: tas aldrig
    old = [g.boat.id for g in a.room.games]
    berth = (a.room.games[5].boat.state.x, a.room.games[5].boat.state.y)
    hello = json.loads(a.enter(60, new_key())[0][2])["hello"]
    g = a.room.games[5]
    assert hello["boat"] == 5 and hello["new_boat"] and g.boat.id not in old and g.boat in g.world.boats
    assert (g.boat.state.x, g.boat.state.y) == berth and g.boat.sys.moored
    for c in range(61, 67):
        assert a.enter(c, new_key())[0][1] == "o"
    assert a.enter(67, new_key())[0][1] == "e"                      # bara båten till sjöss saknar kapten
    a.leave(62)
    back = json.loads(a.enter(70, keys[5])[0][2])["hello"]          # ägaren får en ny båt vid kajen
    assert back["new_boat"] and back["boat"] != 2
    assert json.loads(a.enter(71, keys[2])[0][2])["hello"]["boat"] == 2
    ids = [g.boat.id for g in a.room.games]
    assert len(set(ids)) == len(ids) and len(a.room.games[0].world.all_boats) == len(ids)
    now = 0.0
    t = a.room.games[0].now
    while a.room.games[0].now < t + 20:
        now += 0.05
        a.frame(now)


def test_a_boat_that_never_leaves_after_the_trial_gives_up_its_place_after_a_day(tmp_path):
    """7.7: provturen avslutar inte längre båten, så åtta klara båtar utan kapten får inte stänga hamnen."""
    import time
    a, keys = _full_harbour(tmp_path)
    for c, g in enumerate(a.room.games):
        g.boat.sys.moored = False
        a.leave(c)
    a.room.games[4].knowledge.transfer = "norska"
    a.room.games[4].sea.rest(4)
    assert a.enter(50, new_key())[0][1] == "e"                      # hon gick nyss
    a.seen[4] = time.time() - 90_000
    hello = next(x for _, kind, x in a.enter(51, new_key()) if kind == "o")     # först beskedet till lobbyn (7.10)
    assert json.loads(hello)["hello"]["boat"] == 4


def test_a_reclaimed_boat_is_not_given_to_starpom_after_a_restart(tmp_path):
    """Alla var ombord när området stängdes: den nya kaptenen vid kajen behåller befälet när havet går."""
    a, keys = _full_harbour(tmp_path)
    a.save()
    b = Area("kola", area_path(tmp_path, "kola"), seed=9, now=0.0)
    n = json.loads(b.enter(1, new_key())[0][2])["hello"]["boat"]
    b.leave(1)
    b.frame(0.05)
    seat = b.room.seats[n]
    assert seat.claimed and seat not in b._gone


def test_the_radio_operator_promises_no_window_in_the_harbour():
    """Granskningen av 7.6: radisten sa att `radio` säger när nästa sambandstillfälle är; provturen har inga."""
    g, out = _game()
    assert not g.scenario.radio_windows
    g.command("rundtur")
    for _ in range(len(STOPS) - 1):
        _run(g, 2)
        g.command("vidare")
    _run(g, 60, "ja")
    said = next(r.text for r in out if r.type == "tour.crew" and r.data["view"] == "logg")
    assert "under provturen är det tyst" in said and "sambandstillfällena" not in said
    assert any("Inga fler sambandstillfällen" in r.text for r in out)
