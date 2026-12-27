"""Det första uppdraget (FU1–FU2): starpom går igenom ett riktigt uppdrag, ett steg i taget, i alla hav och lägen."""
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from sim import en
from sim.area import AREAS
from sim.events import ReportDelivered
from sim.game import BY_ROOM, Game
from sim.geo import distance
from sim.medbatar import is_staff
from sim.reports import Quality
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations import first_mission as F
from sim.stations.first_mission import FirstMission, FirstMissionOfficer
from sim.stations.harbor_officer import OFFERS, OFFERS_ICE, TOUR, TOUR_WAITS_S, TRIAL, UNANSWERED_S, HarborOfficer
from sim.stations.passage import PassageStation
from sim.stations.radio import RadioStation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
import forsta_uppdraget  # noqa: E402

KEY, KEY2 = "den-enes-nyckel-0123456789", "den-andras-nyckel-9876543210"
SEAS = ("karibien", "clyde", "nord3", "norska")


def _sea(area="karibien", seed=2, boats=2):
    """Havet med epoken (i fred), den första båten nyss inne: (spelet, rapporterna)."""
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True)
    sea = Sea(scs[0].world)
    g = [Game(sc, seed=seed, sea=sea) for sc in scs][0]
    for n in range(boats):
        sea.rest(n)
    sea.wake(0, fresh=True)
    return g, _listen(g)


def _listen(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append((g.now, e.report)))
    return out


def _run(g, seconds, answer=None, until=None):
    end = g.now + seconds
    while g.now < end and not g.over and not (until and until()):
        g.tick()
        s = g.active_suggestion()
        if answer and s and g.now - s[2] >= 5 and (a := answer(s[0])):
            g.command(a)


def _xo(g) -> FirstMissionOfficer:
    return g.station(FirstMissionOfficer)


def _task(g):
    return g.scenario.theatre.assignment(g.boat).task


def _types(out):
    return [r.type for _, r in out]


def _yes(g):
    return lambda key: "ja"


def _started(area="karibien", seed=2, **kw):
    g, out = _sea(area, seed, **kw)
    _run(g, 30)
    g.command("första uppdraget")
    _run(g, 420, until=lambda: _xo(g).active)
    assert _xo(g).active, _types(out)
    return g, out


# ------------------------------------------------------------------ erbjudandet
@pytest.mark.parametrize("area", ["karibien", "nord3"])
def test_it_is_offered_once_before_the_tour_and_the_trial_and_under_the_ice_after_them(area):
    g, out = _sea(area, seed=3)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 600, lambda k: "nej", until=lambda: "first.offer" in _types(out) and not g.station(HarborOfficer).showing())
    names = {TOUR: "tour.offer", TRIAL: "trial.offer", F.ORDER: "first.offer"}
    at = {r.type: t for t, r in reversed(out)}
    asked = [at[names[o]] for o in (OFFERS_ICE if area == "nord3" else OFFERS)]
    assert asked == sorted(asked) and asked[1] - asked[0] <= 35            # nej: nästa fråga inom 30 s från svaret
    a = g.scenario.theatre.assignment(g.boat)
    assert _task(g) is None or _task(g).kind != "första"
    _run(g, 2400, until=lambda: a.told_t is not None)                    # nej: ett vanligt uppdrag, som de andra får
    assert a.told_t is not None and a.task.kind != "första" and _types(out).count("first.offer") == 1
    assert not _xo(g).active and not _xo(g).wanted


def test_yes_gives_the_mission_instead_of_the_ordinary_one():
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 900, lambda k: "ja" if k == "första uppdraget" else None, until=lambda: _xo(g).active)
    a = g.scenario.theatre.assignment(g.boat)
    assert a.first and a.task.kind == "första" and not a.entry
    assert "första" in g.knowledge.order_tasks
    assert sum("OKÄNT FARTYG" in str(r.data) for _, r in out if r.type == "radio.message") == 1


@pytest.mark.parametrize("seed", [1, 3, 4])
def test_yes_gives_the_order_at_once_and_the_tour_waits_until_the_end(seed):
    """FT1: ordern inom 15 s från ja fast rundturen är kvar att erbjuda, uppgiften som första telegram, och ingen annan fråga mitt i."""
    g, out = _sea(seed=seed)
    ho, a = g.station(HarborOfficer), g.scenario.theatre.assignment(g.boat)
    ho.welcome(list(OFFERS))
    _run(g, 60, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    assert "ett steg i taget" in g.active_suggestion()[1] and "visar jag er båten" in out[-1][1].text
    g.command("ja")
    yes = g.now
    _run(g, 40, until=lambda: a.told_t is not None)
    assert a.task.kind == "första" and a.told_t - yes <= 15 and ho.offers == (TOUR, TRIAL)
    _run(g, 40, until=lambda: _xo(g).active)
    mail = [r.data["text"] for _, r in out if r.type == "radio.message"]
    assert "OKÄNT FARTYG" in mail[0], mail
    _run(g, 3600, _yes(g), until=lambda: "tour.offer" in _types(out))
    types = _types(out)
    end = min(types.index(t) for t in ("first.done", "first.another_time", "first.lost") if t in types)
    # frö 4: sonar hör en jagare efteråt, och då frågas manöverprovet först (FT5)
    assert end < min(types.index(t) for t in ("tour.offer", "trial.offer") if t in types)
    assert "Välkommen ombord" not in next(r for _, r in out if r.type == "tour.offer").text      # det sade han redan


def test_the_first_mission_said_during_the_tour_gives_the_order_at_once():
    g, out = _sea(seed=3)
    a = g.scenario.theatre.assignment(g.boat)
    g.station(HarborOfficer).welcome([TOUR, TRIAL])
    _run(g, 60, lambda k: "ja" if k == TOUR else None, until=lambda: "tour.stop" in _types(out))
    g.command(F.ORDER)
    yes = g.now
    _run(g, 60, until=lambda: a.told_t is not None)
    assert a.task.kind == "första" and a.told_t - yes <= 15


def test_on_the_surface_the_other_questions_do_not_wait_for_the_mission():
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(list(OFFERS))
    g.boat.state.depth = g.boat.state.ordered_depth = 0.0
    _run(g, 60, until=lambda: "tour.offer" in _types(out))
    assert g.boat.surfaced and "tour.offer" in _types(out) and "first.offer" not in _types(out)


def test_the_war_is_read_before_the_task():
    from sim.campaign import CrisisNews
    g, _ = _sea(seed=3)
    _run(g, 30)
    th = g.scenario.theatre
    a = th.assignment(g.boat)
    a.queue[:] = [CrisisNews("krig", text="FRÅN HUVUDSTABEN. DET ÄR KRIG."), *a.queue]
    n = len(a.queue)
    th.deliver = lambda world, boat: list(a.queue)
    why, items = th.first_orders(g.world, g.boat, (g.boat.state.x, g.boat.state.y, 0.5))
    assert why is None and len(items) == n + 1 and items[0].kind == "krig" and items[1] is a.task


def test_a_boat_with_an_ordinary_task_is_not_asked():
    g, out = _sea(seed=3)
    a = g.scenario.theatre.assignment(g.boat)
    _run(g, 2400, until=lambda: a.told_t is not None)
    _run(g, 30)
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 600)
    if g.knowledge.order_tasks & F.TASKS:
        assert "first.offer" not in _types(out) and g.station(HarborOfficer).offers == ()


# ------------------------------------------------------------------ fartyget (sanningen)
@pytest.mark.parametrize("area", [a for a in SEAS if a != "nord3"])
def test_the_ship_is_alone_and_nobody_elses(area):
    given = 0
    for seed in range(1, 6):
        g, _ = _sea(area, seed, boats=4)
        g.station(FirstMissionOfficer).wanted = True
        _run(g, 420, until=lambda: _task(g) is not None)
        t = _task(g)
        if t is None or t.kind != "första":
            continue
        given += 1
        v = t.targets[0]
        assert v.kind == "merchant" and 3.0 <= distance(g.boat.state.x, g.boat.state.y, v.state.x, v.state.y) <= 7.0
        assert all(distance(v.state.x, v.state.y, e.state.x, e.state.y) >= 5.5 for e in g.world.enemy_ships
                   if e.kind in ("destroyer", "patrol", "submarine") and not e.sunk)
        others = [a.task for a in g.scenario.theatre.assignments.values() if a.boat_id != g.boat.id and a.task is not None]
        assert all(v not in o.targets for o in others)
    assert given >= 4, area


def test_under_the_ice_the_first_mission_is_the_lead():
    g, _ = _started("nord3", 1)
    assert _task(g).kind == "råken" and _xo(g).ice and _xo(g).steps == F.ICE_STEPS


# ------------------------------------------------------------------ genomgången
def test_each_step_says_why_and_recommends_the_order():
    g, out = _started()
    _run(g, 3600, _yes(g), until=lambda: "first.done" in _types(out))
    steps = [r for _, r in out if r.type == "first.step"]
    assert "first.done" in _types(out), _types(out)[-15:]
    nums = [r.data["n"] for r in steps]
    assert nums == sorted(nums) and nums[0] == 1 and nums[-1] == 6
    assert len(steps) <= 16                                                    # inget tjat
    assert not any(r.data.get("order", "").startswith("eld") for _, r in out if r.type.startswith("first."))
    assert _task(g) is None or _task(g).kind != "första"
    done = next(r for _, r in out if r.type == "first.done")
    assert done.data["good"] in F.GOOD_PHRASES and done.data["better"] in F.BETTER_PHRASES
    assert not _xo(g).active and _xo(g).concerns() == []


def test_no_skips_a_step_and_the_captain_may_give_the_order_himself():
    g, out = _started()
    xo = _xo(g)
    _run(g, 120, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == xo.order)
    assert xo.steps[xo.step] == "lyssna"
    g.command("nej")
    _run(g, 30)
    assert xo.steps[xo.step] == "kontakt"
    g2, out2 = _started(seed=3)
    g2.command("fart 3, djup 45")
    _run(g2, 240, until=lambda: _xo(g2).step == 1)
    assert _xo(g2).step == 1 and not any(r.kind == "suggest" for _, r in out2 if r.type == "first.step")


def test_a_captain_who_says_nothing_is_not_nagged_and_it_ends():
    r = forsta_uppdraget.run(("norska", "fred", "tyst", 2, 2, False))
    assert r["given"] and r["end"] != "pågår" and r["rows"] <= 25, r


def test_a_shot_or_an_alarm_ends_it_at_once_and_the_word_takes_it_up_again():
    g, out = _started()
    _run(g, 60)
    _xo(g).alarm_t = g.now                                                     # ett larm besättningen gett
    _run(g, 5)
    assert not _xo(g).active and "first.another_time" in _types(out)
    assert _task(g).kind == "första"                                           # uppdraget gäller
    s = g.active_suggestion()
    assert s is None or not s[0].startswith("fart 4")
    n = _task(g).n
    g.command("första uppdraget")
    _run(g, 5)
    assert _types(out).count("first.refused") == 1                              # inte medan det är oroligt
    _xo(g).alarm_t = -10**9
    g.command("första uppdraget")
    _run(g, 5)
    assert _xo(g).active and _task(g).n == n                                    # samma fartyg
    g.command("första uppdraget slut")
    _run(g, 5)
    assert not _xo(g).active and "first.ended" in _types(out)


def test_an_alarm_after_the_report_only_delays_the_end():
    g, out = _started()
    _run(g, 3600, _yes(g), until=lambda: _xo(g).sent_t is not None)
    assert _xo(g).sent_t is not None
    _xo(g).alarm_t = g.now
    _run(g, 200)
    assert not _xo(g).active and "first.another_time" not in _types(out) and "first.done" not in _types(out)
    _run(g, 900, until=lambda: "first.done" in _types(out))
    done = next(r for _, r in out if r.type == "first.done")
    assert done.data["better"] == "sändning" and done.data["good"] != "tyst"
    solved = [(t, r) for t, r in out if r.type == "first.solved"]               # men att det är löst får han veta medan det pågår
    assert len(solved) == 1 and solved[0][0] < next(t for t, r in out if r.type == "first.done") and done.data["solved"]


def test_the_wrong_ship_and_the_staff_says_so():
    g, _ = _started()
    th, w = g.scenario.theatre, g.world
    a = th.assignment(g.boat)
    ship = next(v for v in w.contacts if v is not a.task.targets[0])
    w.mission.setdefault("reports", []).append(type("R", (), {"contacts": ()})())
    w.mission.setdefault("report_truth", []).append(
        {"t": g.now, "boat": g.boat.id, "contacts": [{"id": ship.id, "designation": "S-9"}]})
    ship.state.x, ship.state.y = a.task.targets[0].state.x + 9, a.task.targets[0].state.y
    n = len(a.queue)
    th._judge_first(w, g.boat, a)
    assert a.task is not None and len(a.queue) == n + 1 and "INTE FARTYGET" in a.queue[-1].text


def test_a_new_word_while_it_runs_says_the_step_again():
    g, out = _started()
    _run(g, 80)                                # samma råd nyss sagt syns ännu (`Game._suggestion_stale`)
    n = _types(out).count("first.step")
    g.command("första uppdraget")
    _run(g, 15)
    assert _types(out).count("first.step") == n + 1


# ------------------------------------------------------------------ var det inte går
@pytest.mark.parametrize("key", ["kuba", "ovning-kort", "karibien"])
def test_scenarios_have_no_first_mission(key):
    if key not in SCENARIOS:
        pytest.skip(key)
    g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
    assert g.station(PassageStation).first_refusal() == "mission"
    out = _listen(g)
    g.command("första uppdraget")
    _run(g, 5)
    assert "first.refused" in _types(out) and not _xo(g).wanted


def test_every_reason_has_words_and_russian():
    for why in F.WHY_PHRASES:
        assert F.PHRASES["first.refused"]({"why": why})
    assert set(F.PHRASES) == set(F.RU_PHRASES)
    assert set(F.PART_PHRASES) == set(F.RU_PARTS)
    assert set(F.STEPS + F.ICE_STEPS) == set(F.NAMES)


def test_the_crew_boats_are_never_offered_it():
    g, _ = _sea(boats=3)
    for b in g.world.boats:
        if is_staff(g.world, b.id):
            assert not g.sea.game_of(b).station(HarborOfficer).offers


def test_the_words():
    g, _ = _sea()
    for text in ("första uppdraget", "forsta uppdraget", "det första uppdraget"):
        assert isinstance(g.registry.parse(text), FirstMission), text


# ------------------------------------------------------------------ sparat mitt i
def test_saved_in_the_middle_it_goes_on_the_same():
    g, _ = _started()
    _run(g, 200, _yes(g))
    assert _xo(g).active
    sea = Sea.from_state(json.loads(json.dumps(g.sea.to_state())))
    h = sea.games[0]
    a, b = _listen(g), _listen(h)
    _run(g, 900, _yes(g))
    _run(h, 900, _yes(h))
    assert [(t, r.type, r.text) for t, r in a] == [(t, r.type, r.text) for t, r in b]
    assert any(r.type == "first.step" for _, r in a)


# ------------------------------------------------------------------ hela uppdraget
@pytest.mark.slow
@pytest.mark.parametrize("area", SEAS)
@pytest.mark.parametrize("phase", ["fred", "kris", "krig"])
def test_a_yes_bot_and_a_captain_of_his_own_finish_it(area, phase):
    for bot in ("ja",) if area == "nord3" else ("ja", "själv"):          # under isen är det navigatören som föreslår: samma bot
        rows = [forsta_uppdraget.run((area, phase, bot, seed, 2, False)) for seed in ((1, 4) if area == "nord3" else (1, 2, 3))]
        assert sum(r["given"] for r in rows) == len(rows) and sum(r["solved"] for r in rows) >= 2, rows
        done = [r for r in rows if r["end"] == "first.done"]
        assert len(done) >= (2 if bot == "ja" else 1), rows
        assert all(5 <= r["minutes"] <= 110 for r in done), rows


def test_one_lesson_at_a_time():
    g, out = _started()
    _run(g, 30)
    g.command("rundtur")
    _run(g, 5)
    assert not _xo(g).active and "first.ended" in _types(out)


def test_it_is_offered_soon_after_the_trial_is_ended():
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(["manöverprov", "första uppdraget"])
    _run(g, 600, lambda k: "ja" if k == "manöverprov" else None, until=lambda: "trial.step" in _types(out))
    g.command("manöverprov slut")
    t = g.now
    _run(g, 120, until=lambda: "first.offer" in _types(out))
    assert "first.offer" in _types(out) and g.now - t <= 60


# ------------------------------------------------------------------ granskningens fynd
def _alarm(g, type, **data):
    """Som om en station gett larmet `type` nu."""
    _xo(g)._on_report(SimpleNamespace(t=g.now, report=SimpleNamespace(type=type, alarm=True, data=data)))


@pytest.mark.parametrize("seed", [24, *(pytest.param(s, marks=pytest.mark.slow) for s in (9, 13, 14, 15))])
def test_nobody_wants_us_on_the_bottom_while_starpom_goes_through_it(seed):
    g = forsta_uppdraget.epoch_game("clyde", seed, boats=3, phase="fred")
    out, bad = _listen(g), []
    g.bus.subscribe(ReportDelivered, lambda e: bad.append(g.clock_str()) if e.report.type == "nav.suggest.settle"
                    and _xo(g).active and not g.knowledge.hunted(g.now) else None)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 3600, lambda k: "nej" if k in (TOUR, TRIAL) else "ja", until=lambda: {"first.done", "first.solved", "first.lost"} & set(_types(out)))
    assert not bad and "first.lost" not in _types(out) and {"first.done", "first.solved"} & set(_types(out)), _types(out)[-10:]


@pytest.mark.parametrize("wait", [90, 200])
def test_a_slow_reader_who_does_something_else_still_says_yes_to_the_question(wait):
    """Har han gett en egen order står frågan kvar som förut, så länge förslaget gör det."""
    g, out = _asked()
    g.command("maskin")
    _run(g, wait)
    s = g.active_suggestion()
    assert s is not None and s[0] == "första uppdraget" and not g.knowledge.order_tasks & F.TASKS and not _xo(g).wanted
    g.command("ja")
    _run(g, 60, until=lambda: _xo(g).active)
    assert _xo(g).active


def test_an_unanswered_question_does_not_hold_the_staff_for_ever():
    """… men inte längre: då kommer den vanliga uppgiften."""
    g, out = _asked()
    g.command("maskin")
    _run(g, 900, until=lambda: g.scenario.theatre.assignment(g.boat).told_t is not None)
    assert _task(g) is not None and _task(g).kind != "första" and _types(out).count("first.offer") == 1


@pytest.mark.parametrize("asked", [False, True])            # på väg till kaptenen, eller redan ställd
def test_the_question_is_withdrawn_when_yes_would_mean_no_and_comes_again(asked):
    g, out = _sea(seed=3)
    ho = g.station(HarborOfficer)
    ho.welcome(["första uppdraget"])
    _run(g, 300, until=lambda: "first.offer" in _types(out) if asked else ho.offered is not None)
    _alarm(g, "sonar.splash")
    _run(g, 20)
    s = g.active_suggestion()
    assert (s is None or s[0] != "första uppdraget") and _types(out).count("first.offer") == asked and ho.showing()
    _run(g, 420, lambda k: "ja" if k == "första uppdraget" else None, until=lambda: _xo(g).active)
    assert _xo(g).active and "first.refused" not in _types(out)


def test_starpom_does_not_ask_when_the_staff_has_nothing(monkeypatch):
    g, out = _sea(seed=3)
    monkeypatch.setattr(type(g.scenario.theatre), "_first_way", lambda *a: None)
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 300, until=lambda: g.scenario.theatre.assignment(g.boat).told_t is not None)
    assert "first.offer" not in _types(out) and _task(g) is not None and _task(g).kind != "första"


def test_asking_the_staff_lays_nothing_out():
    for area in ("karibien", "nord3"):
        g, _ = _sea(area)
        _run(g, 10)
        ships, tasks, n = len(g.world.contacts), len(g.scenario.theatre.tasks), g.scenario.theatre.assignment(g.boat).n
        assert g.station(PassageStation).first_ready()
        assert (len(g.world.contacts), len(g.scenario.theatre.tasks), g.scenario.theatre.assignment(g.boat).n) == (ships, tasks, n)


def test_an_answered_shoal_is_no_danger():
    g, _ = _started()
    _alarm(g, "nav.suggest.shoal")
    _run(g, 5)
    assert _xo(g).active
    g, _ = _sea()
    _run(g, 30)
    _alarm(g, "nav.suggest.shoal")
    assert _xo(g)._refusal() is None
    g.suggestion, g.suggestion_alarm = ("djup 40", "", g.now), True             # … men obesvarat är det det
    assert _xo(g)._refusal() == "trouble"


def test_no_to_the_lead_ends_it():
    g, out = _started("nord3", 1)
    _run(g, 1200, lambda k: "nej", until=lambda: not _xo(g).active)
    _run(g, 10)
    assert not _xo(g).active and "first.another_time" in _types(out)
    assert g.now - _xo(g).begun_t <= 900 and _xo(g).overview_items() == [] and _xo(g).concerns() == []


def test_the_ship_right_over_us_is_a_dive_not_the_end():
    g, out = _started()
    xo = _xo(g)
    _run(g, 3600, _yes(g), until=lambda: xo.photo is not None)
    assert xo.photo is not None
    _alarm(g, F.COLLISION, designation=xo.target)
    g.command("djup 40")
    t = g.now
    _run(g, F.PASSES_S - 20, _yes(g))
    assert xo.active and g.boat.state.ordered_depth == 40
    assert [r.data["part"] for at, r in out if r.type == "first.step" and at > t] == ["undan"]
    _run(g, 900, _yes(g), until=lambda: "first.done" in _types(out) or "first.solved" in _types(out))
    assert {"first.done", "first.solved"} & set(_types(out))
    h, _ = _started()
    _alarm(h, F.COLLISION, designation="S-99")                                  # ett annat fartyg är en fara som förut
    _run(h, 5)
    assert not _xo(h).active


@pytest.mark.parametrize("away", [5, 1200])
def test_a_captain_who_comes_back_is_told_once_that_it_still_stands(away):
    g, out = _started()
    _run(g, 60)
    n = len(out)
    g.command("starpom har befälet")
    _run(g, away)
    assert not _xo(g).active and not [r.type for _, r in out[n:] if r.type.startswith("first.")]
    g.command("jag har befälet")
    _run(g, 400, until=lambda: "first.still" in _types(out))             # efter ett annat förslag som redan står (radions, 5 min)
    assert "första" in g.knowledge.order_tasks and _types(out).count("first.still") == 1
    g.command("ja")
    _run(g, 60, until=lambda: _xo(g).active)
    assert _xo(g).active and not _xo(g).away
    _run(g, 300)
    assert _types(out).count("first.still") == 1


def test_the_question_says_how_long_it_takes_under_the_ice():
    g, out = _sea("nord3", 1)
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 300, until=lambda: "first.offer" in _types(out))
    offer = next(r for _, r in out if r.type == "first.offer")
    assert "en timme eller mer" in offer.text and "femton" not in offer.text
    assert "tio till femton minuter" in F.PHRASES["first.offer"]({"boat": "B-130"})


def test_the_plot_can_answer_when_starpom_says_ask_it():
    for area, seed in (("karibien", 2), ("karibien", 3), ("norska", 2)):
        g, out = _started(area, seed)
        _run(g, 1500, until=lambda: _xo(g).part == "fråga")
        assert _xo(g).part == "fråga"
        _run(g, 20, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == _xo(g).target)
        g.command(_xo(g).target)
        _run(g, 15)
        assert "plot.few_bearings" not in _types(out)


def test_the_last_words_do_not_say_the_staff_answered_when_it_has_not():
    xo = _xo(_sea()[0])
    assert xo._good(False) == "tyst"
    xo.fast = True
    assert xo._good(False) == "sänt" and xo._good(True) == "rapport"
    d = {"good": "sänt", "better": "själv", "minutes": 20, "reply": False, "ice": False}
    assert "fick svaret" not in F.PHRASES["first.done"](d)


def _stopped_with_a_solution():
    """Genomgången stannade (kaptenen gick till hytten) när plottet hade en lösning på fartyget: (spelet, spåret)."""
    g, _ = _started()
    xo = _xo(g)
    _run(g, 3600, _yes(g), until=lambda: xo.target is not None and bool(F.contacts_of(g.knowledge, xo.target)))
    tr = g.knowledge.tracks[xo.target]
    xo._stop(None)
    return g, tr


@pytest.mark.slow
def test_a_ship_lost_long_ago_is_nothing_to_report():
    """Radion sade i timmar att plottet hade en lösning på S-1, tappad för tre timmar sedan, och starpom höll båten uppe för den."""
    g, tr = _stopped_with_a_solution()
    xo = _xo(g)
    assert xo.to_report()[0] == tr.designation
    tr.held = False
    g.world.time = tr.solution.t + F.KEPT_S
    assert xo.to_report()[0] == tr.designation               # nyss tappat: det går ännu att rapportera
    g.world.time += 1
    assert xo.to_report() is None and g.station(RadioStation)._task_target() is None
    tr.held = True
    assert xo.to_report()[0] == tr.designation


def _picture(t, *seen, day=False):
    return SimpleNamespace(t=t, day=day, ships=lambda: [SimpleNamespace(designation=d, range_nm=2.9) for d in seen])


def test_a_ship_we_saw_is_not_called_unseen(monkeypatch):
    """Clyde, frö 52: periskopet såg S-4, och tolv sekunder senare sade starpom "Vi såg den inte" (steget hade bytts emellan)."""
    g, _ = _sea()
    xo = _xo(g)
    xo.step, xo.step_t, xo.begun_t, xo.target, xo.looks = 5, g.now, g.now - 600, "S-4", 1
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    monkeypatch.setattr(F, "contacts_of", lambda *a: ())
    for ships, words, english in ((("S-4",), "Vi såg den. En titt till", "We saw it."), ((), "Vi såg den inte.", "We didn't see it."),
                                  (("S-9",), "Vi såg den inte.", "We didn't see it.")):
        g.knowledge.periscope = _picture(g.now - 14, *ships)
        part, order, d = xo._masts("rapport", {"designation": "S-4"})
        assert (part, order) == ("titt", "periskop S-4")
        d = {**d, "part": part, "n": 6, "of": 6}
        assert words in F.PHRASES["first.step"](d) and english in en.fraser()["first.step"](d)


def test_no_picture_no_advice_about_a_better_picture():
    xo = _xo(_sea()[0])
    xo.leg_t = 1
    k = xo.game.knowledge
    k.periscope = _picture(0, day=True)
    assert xo._better(20) == "själv"                         # ingen bild togs: förut "två sjömil eller närmare ger en bättre bild"
    k.periscope = _picture(0)
    assert xo._better(20) == "natt"                          # i mörkret är det skälet till att ingen togs
    k.periscope, xo.photo = _picture(0, day=True), Quality.DALIG
    assert xo._better(20) == "bild"


def test_the_overview_row_fits_its_column():
    """Etikettens spalt är 104 punkter (`stil.css`, `.lage`), omkring 13 tecken: "First mission" gick ihop med steget, "Första uppdraget" bröts."""
    xo = _xo(_sea()[0])
    xo.step = 4
    (line,) = xo.overview_items()
    assert line.text == "bilden, 5 av 6" and all(len(w) <= 12 for w in (line.label, en.tr(line.label))) and en.tr(line.label) != line.label


# ------------------------------------------------------------------ de första tio minuterna (FT2)
@pytest.mark.parametrize("area,seed", [("karibien", 2), ("karibien", 5), ("norska", 2)])
def test_a_yes_man_has_sent_his_report_within_a_quarter_of_an_hour(area, seed):
    g, out = _sea(area, seed)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 900, _yes(g), until=lambda: g.station(RadioStation).sent)
    assert g.station(RadioStation).sent and g.now <= 800, _types(out)[-10:]


def _looking(g, monkeypatch, pic_after=20, solved=True):
    """Som om genomgången är vid bilden: en titt har föreslagits och gjorts, och periskopet såg inget."""
    xo, k = _xo(g), g.knowledge
    _run(g, 900, _yes(g), until=lambda: xo.steps[xo.step or 0] == "närma")
    assert xo.target in k.tracks
    xo._go(F.STEPS.index("bild"))
    xo.part, xo.looks, xo.asked_t = "titt", 1, g.now
    if pic_after is not None:
        k.periscope = SimpleNamespace(t=g.now + pic_after, day=False, ships=lambda: [])
    monkeypatch.setattr(F, "contacts_of", lambda k, target=None: [target] if solved else [])
    return xo


def test_nothing_seen_but_a_solution_to_report_goes_on_after_one_look(monkeypatch):
    g, _ = _started()
    xo = _looking(g, monkeypatch)
    t = g.now
    monkeypatch.setattr(type(xo), "now", property(lambda s: t + F.UNSEEN_S - 1))
    assert not xo._done("bild", 0)
    monkeypatch.setattr(type(xo), "now", property(lambda s: t + F.UNSEEN_S))
    assert xo._done("bild", 0)


@pytest.mark.parametrize("pic,solved", [(None, True), (20, False)])
def test_without_a_look_or_a_solution_the_three_looks_remain(monkeypatch, pic, solved):
    g, _ = _started()
    xo = _looking(g, monkeypatch, pic, solved)
    t = g.now
    monkeypatch.setattr(type(xo), "now", property(lambda s: t + F.LOOK_S))
    assert not xo._done("bild", 0)
    xo.looks = F.LOOKS_N
    assert xo._done("bild", 0)


def test_the_lead_has_none_of_the_ship_s_times(monkeypatch):
    """Råken går som förut: tiderna för benen och titten gäller bara fartyget."""
    seen = []
    for times in ((60, 90, 150, 45), (180, 240, 600, 75)):
        for name, v in zip(("FIRST_LEG_S", "LEG_S", "LEG_MOST_S", "UNSEEN_S"), times):
            monkeypatch.setattr(F, name, v)
        g, out = _started("nord3", 1)
        _run(g, 1200, _yes(g))
        seen.append([(t, r.type, r.text) for t, r in out])
    assert seen[0] == seen[1]


# ------------------------------------------------------------------ den som inte svarar (FT3)
def _asked(area="karibien", seed=3, offers=("första uppdraget",), **kw):
    """Frågan om det första uppdraget är nyss ställd: (spelet, rapporterna)."""
    g, out = _sea(area, seed, **kw)
    g.station(HarborOfficer).welcome(list(offers))
    _run(g, 300, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    assert g.active_suggestion()[0] == F.ORDER
    return g, out


def _ordered(g):
    s = g.boat.state
    return s.ordered_course, s.ordered_speed, s.ordered_depth


@pytest.mark.parametrize("area,seed", [("karibien", 3), ("karibien", 5), ("clyde", 1), ("norska", 2)])
def test_silence_for_a_minute_gives_the_quiet_mission_and_the_boat_does_not_move(area, seed):
    g, out = _asked(area, seed, OFFERS)
    a, was, t = g.scenario.theatre.assignment(g.boat), _ordered(g), g.now
    _run(g, UNANSWERED_S - 1)
    assert not _xo(g).wanted and g.active_suggestion()[0] == F.ORDER            # en hel minut
    _run(g, 30, until=lambda: a.told_t is not None)
    assert a.first and a.task.kind == "första" and a.told_t - t <= UNANSWERED_S + 15
    _run(g, 60, until=lambda: _xo(g).active)
    _run(g, 5)
    start = next(r for _, r in out if r.type == "first.start")
    assert "staben har gett oss ett lugnt uppdrag" in start.text and "Då börjar vi" not in start.text and not _xo(g).unasked
    assert "given us a quiet mission" in en.fraser()["first.start"](start.data)
    _run(g, 600)
    assert _ordered(g) == was                                                  # aldrig utan ett ja
    types = _types(out)
    assert not {"order.suggestion_dropped", "first.ack", "first.refused", "tour.offer", "trial.offer"} & set(types)
    assert types.count("first.offer") == 1
    mail = [r.data["text"] for _, r in out if r.type == "radio.message"]
    assert "OKÄNT FARTYG" in mail[0] and sum("OKÄNT FARTYG" in x for x in mail) == 1


@pytest.mark.parametrize("order", ["kurs 090", "maskin", "nonsens", "tid 2, maskin", "maskin, tid 2", "tid 3"])     # `tid 2` ensamt är inget ord sedan TK1
def test_a_captain_who_says_anything_else_is_left_to_answer_himself(order):
    g, out = _asked()
    _run(g, 40)
    g.command(order)
    _run(g, 120)
    assert not _xo(g).wanted and "first.start" not in _types(out) and not g.knowledge.order_tasks & F.TASKS


def test_no_within_the_minute_is_a_no():
    g, out = _asked(offers=OFFERS)
    _run(g, UNANSWERED_S - 5)
    g.command("nej")
    _run(g, 40, until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out) and not _xo(g).wanted and _task(g) is None


def _taken(offers=("första uppdraget",)):
    """Staben ger just uppdraget oombedd, och ordern har inte kommit än."""
    g, out = _asked(offers=offers)
    _run(g, UNANSWERED_S + 5, until=lambda: _xo(g).wanted)
    assert _xo(g).wanted and _xo(g).unasked and g.active_suggestion() is None and _task(g) is None
    return g, out


@pytest.mark.parametrize("word", ["nej", "första uppdraget slut"])
def test_a_no_just_as_the_question_goes_away_still_counts(word):
    g, out = _taken(OFFERS)
    g.command(word)
    _run(g, 40 if word == "nej" else 90, until=lambda: "tour.offer" in _types(out))
    assert "first.declined" in _types(out) and "order.declined" not in _types(out) and "tour.offer" in _types(out)
    a = g.scenario.theatre.assignment(g.boat)
    _run(g, 2400, lambda k: "nej", until=lambda: a.told_t is not None)
    assert a.told_t is not None and a.task.kind != "första" and "first.start" not in _types(out)


def test_a_yes_just_as_the_question_goes_away_still_counts():
    g, out = _taken()
    g.command("ja")
    _run(g, 60, until=lambda: _xo(g).active)
    _run(g, 5)
    assert _xo(g).active and "first.ack" in _types(out) and "order.no_suggestion" not in _types(out)
    assert "Då börjar vi" in next(r for _, r in out if r.type == "first.start").text


@pytest.mark.parametrize("word", ["ja", "nej"])
def test_an_answer_between_the_order_and_the_first_words(word):
    g, out = _taken()
    _run(g, 30, until=lambda: _xo(g)._ours() is not None)
    assert _xo(g).wanted and not _xo(g).active
    g.command(word)
    _run(g, 40)
    assert _task(g).kind == "första" and _xo(g).active == (word == "ja") and not _xo(g).unasked
    assert ("first.ended" in _types(out)) == (word == "nej") and "order.no_suggestion" not in _types(out)


def test_an_alarm_during_the_minute_puts_it_off_and_the_minute_starts_again():
    g, out = _asked()
    _run(g, 40)
    _alarm(g, "sonar.splash")
    t = g.now
    _run(g, 200)
    assert not _xo(g).wanted and g.active_suggestion() is None and _task(g) is None
    _run(g, 420, until=lambda: _types(out).count("first.offer") == 2)
    again = g.now
    assert _types(out).count("first.offer") == 2 and again - t >= 290
    _run(g, UNANSWERED_S - 1)
    assert not _xo(g).wanted
    _run(g, 60, until=lambda: _xo(g).active)
    assert _xo(g).active and _task(g).kind == "första"


def test_silence_under_the_ice_gives_the_ordinary_task():
    g, out = _asked("nord3", 1)
    _run(g, 900, until=lambda: g.scenario.theatre.assignment(g.boat).told_t is not None)
    a = g.scenario.theatre.assignment(g.boat)
    assert a.told_t is not None and not a.first and "first.start" not in _types(out)


def test_silence_while_starpom_has_the_conn_gives_nothing():
    g, out = _asked()
    g.command("starpom har befälet", by=BY_ROOM)            # utloggad: rummets överlämning är ingen order från kaptenen
    _run(g, 200)
    assert not _xo(g).wanted and not _xo(g).active and "first.start" not in _types(out)


@pytest.mark.parametrize("when", [30, UNANSWERED_S + 3])     # medan frågan står, eller när ordern är på väg
def test_silence_gives_no_first_mission_to_one_who_sails_with_another(when, monkeypatch):
    g, out = _asked()
    _run(g, when)
    assert _xo(g).wanted == (when > UNANSWERED_S)
    monkeypatch.setattr(type(g.scenario.theatre), "no_first", lambda self, w, b: "company")
    assert _xo(g).offer() is None
    _run(g, 200)
    a = g.scenario.theatre.assignment(g.boat)
    assert not a.first and not _xo(g).wanted and not _xo(g).unasked
    assert not {"first.start", "first.refused"} & set(_types(out))             # han har inte bett om något: inget nej


@pytest.mark.parametrize("when", [30, UNANSWERED_S + 3, UNANSWERED_S + 14])
def test_saved_during_the_minute_it_goes_on_the_same(when):
    g, _ = _asked(offers=OFFERS)
    _run(g, when)
    h = Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[0]
    a, b = _listen(g), _listen(h)
    _run(g, 300)
    _run(h, 300)
    assert [(t, r.type, r.text) for t, r in a] == [(t, r.type, r.text) for t, r in b]
    start = next(r for _, r in b if r.type == "first.start")
    assert "staben har gett oss" in start.text


def test_a_sea_saved_before_the_field_goes_on():
    g, out = _asked()
    assert "unasked" not in vars(_xo(g))                    # på klassen tills det gäller: äldre sparfiler saknar det


# ------------------------------------------------------------------ granskningen av FT1–FT3
@pytest.mark.parametrize("quality,range_nm,words,english", [
    (None, None, "Plottet vet inte avståndet säkert än", "Plot isn't sure of the range"),
    (Quality.DALIG, 2.0, "Plottet vet inte avståndet säkert än", "Plot isn't sure of the range"),
    (Quality.DALIG, 6.7, "Plottet vet inte avståndet säkert än", "Plot isn't sure of the range"),
    (Quality.GOD, 5.0, "Den är en bit bort än", "It's still some way off"),
    (Quality.OSAKER, 2.8, "Nära nog", "Close enough")])
def test_near_enough_is_only_said_when_the_plot_knows(monkeypatch, quality, range_nm, words, english):
    """Clyde i fred, frö 5008: "Nära nog" när plottets lösning var dålig och avståndet 6,7 sjömil."""
    g, _ = _sea()
    xo = _xo(g)
    xo.step, xo.target = F.STEPS.index("bild"), "S-1"
    g.boat.state.depth = g.boat.state.ordered_depth = 60.0
    monkeypatch.setattr(xo, "_quality", lambda: quality)
    monkeypatch.setattr(xo, "_range", lambda: range_nm)
    part, order, d = xo._masts("bild", {"designation": "S-1"})
    d = {**d, "part": part, "n": 5, "of": 6}
    said, eng = F.PHRASES["first.step"](d), en.fraser()["first.step"](d)
    assert part == "upp" and words in said and english in eng and ("Nära nog" in said) == (words == "Nära nog")


def test_a_guess_is_called_a_guess_on_the_way_there():
    d = {"part": "kurs", "n": 4, "of": 6, "designation": "S-1", "range": 6.0, "unsure": True}
    assert "gissar" in F.PHRASES["first.step"](d) and "vet vi nog" not in F.PHRASES["first.step"](d) and "guesses" in en.fraser()["first.step"](d)


@pytest.mark.parametrize("area,seed", [("karibien", 3), ("norska", 3)])
def test_a_captain_who_comes_back_gets_the_mission_and_not_the_tour(area, seed):
    """Rundturen frågades före påminnelsen i hälften av spelen, och uppdraget blev aldrig gjort."""
    g, out = _sea(area, seed)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 200, _yes(g), until=lambda: _xo(g).active)
    _run(g, 40, _yes(g))
    g.command("starpom har befälet")
    _run(g, 300)
    g.command("jag har befälet")
    n = len(out)
    _run(g, 1800, _yes(g), until=lambda: g.station(RadioStation).sent)
    types = _types(out[n:])
    assert g.station(RadioStation).sent and "first.still" in types and "tour.offer" not in types


def test_taking_the_mission_up_again_ends_the_tour():
    g, out = _started()
    _xo(g)._stop(None)
    g.command("rundtur")
    _run(g, 10)
    assert g.station(HarborOfficer).stop is not None
    g.command("första uppdraget")
    _run(g, 5)
    assert _xo(g).active and g.station(HarborOfficer).stop is None


def test_no_tour_while_the_report_is_unanswered_though_the_captain_said_no_to_a_step():
    """Norska havet i krig, frö 5007: nej till starpoms `sänd rapport`, ja till radions, och rundturen frågades mitt i sändningen."""
    g, out = _sea(seed=1)
    ho, xo = g.station(HarborOfficer), _xo(g)
    ho.welcome(list(OFFERS))
    _run(g, 1500, _yes(g), until=lambda: xo.active and xo.part == "sänd" and g.active_suggestion() is not None and g.active_suggestion()[0] == "sänd rapport")
    g.command("nej")
    _run(g, 90)
    assert not xo.active and xo._ours() is not None and "tour.offer" not in _types(out)
    g.command("sänd rapport")
    _run(g, 400, until=lambda: xo._ours() is None)
    assert xo._ours() is None and "tour.offer" not in _types(out)
    _run(g, 1500, lambda k: "nej", until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out)


def test_one_who_wants_no_help_is_shown_the_boat_though_the_mission_stands():
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 200, _yes(g), until=lambda: _xo(g).active)
    g.command("första uppdraget slut")
    _run(g, 700, _yes(g), until=lambda: "tour.offer" in _types(out))          # en ny kontakt hörs just då: lugnt i fem minuter först
    assert "tour.offer" in _types(out) and _xo(g)._ours() is not None


@pytest.mark.parametrize("word", ["ja", "nej"])
def test_an_answer_between_the_first_words_and_the_first_step_counts(word):
    """`ja` gav "inget förslag att verkställa", och efter `nej` kom första steget ändå."""
    g, out = _taken()
    _run(g, 40, until=lambda: "first.start" in _types(out))
    assert "first.step" not in _types(out) and g.active_suggestion() is None
    g.command(word)
    _run(g, 40)
    types = _types(out)
    assert not {"order.no_suggestion", "order.declined"} & set(types)
    assert (("first.go" in types, "first.step" in types, "first.ended" in types) == ((True, True, False) if word == "ja" else (False, False, True)))


def test_the_minute_is_the_captain_s_own_at_a_faster_pace():
    """`tid 5` före frågan: staben tog över efter 14 verkliga sekunder."""
    g, _ = _sea(seed=3)
    g.command("tid 5")
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 300, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    assert g.time_scale == 5
    _run(g, 5 * UNANSWERED_S - 5)
    assert not _xo(g).wanted and g.active_suggestion()[0] == F.ORDER
    _run(g, 15)
    assert _xo(g).wanted


def test_the_tour_waits_while_sonar_hears_a_warship(monkeypatch):
    """I Clyde avbröts rundturen i 15 av 24 spel: den frågades medan plottet höll klassade jagare, och erbjuds bara en gång."""
    g, out = _started()
    _run(g, 900, until=lambda: any(t.held for t in g.knowledge.tracks.values()))
    g.command("första uppdraget slut")
    tr = next(t for t in g.knowledge.tracks.values() if t.held)
    warship = [tr.designation]
    monkeypatch.setattr(type(tr), "warship", property(lambda t: t.designation in warship))
    ho = g.station(HarborOfficer)
    monkeypatch.setattr(type(ho._trials()), "trouble", lambda *a, **kw: False)      # långt bort: ingen fara, men där
    g.station(PassageStation).orders_t = None
    ho.welcome([TOUR])
    _run(g, 200, lambda k: "nej")
    assert tr.held and "tour.offer" not in _types(out)
    warship.clear()
    _run(g, 200, lambda k: "nej", until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out)


def test_the_camera_takes_the_ship_starpom_talks_about(monkeypatch):
    """Karibien i krig, frö 5006: kameran tog ett närmare fartyg två gånger, och starpom bad om en bild till med avståndet från första titten."""
    from sim.stations.officer import OfficerStation
    g, out = _started()
    off, xo = g.station(OfficerStation), _xo(g)
    a, b = [v for v in g.world.contacts if v.kind == "merchant"][:2]
    away = {a.id: 1.4, b.id: 2.4}
    monkeypatch.setattr(off, "_surface_ships", lambda: [a, b])
    monkeypatch.setattr(off, "_photo_quality", lambda r: Quality.GOD)
    monkeypatch.setattr(type(g.world), "true_range", lambda self, v, boat=None: away.get(v.id, 9.0))
    names = {v.id: off._sonar().sensor.designate(v.id) for v in (a, b)}
    took = []
    g.bus.subscribe(F.PhotoTaken, lambda e: took.append(e.target))
    xo.target = names[b.id]
    off._first_photo()
    xo.target = "S-77"                                      # når kameran det inte tar den det närmaste, som förut
    off._first_photo()
    xo._stop(None)
    xo.target = names[b.id]                                 # utan genomgången: det närmaste
    off._first_photo()
    assert took == [names[b.id], names[a.id], names[a.id]]
    d = {"part": "foto", "n": 5, "of": 6, "designation": "S-3", "range": 2.4, "again": True}
    assert "2,4" not in F.PHRASES["first.step"](d) and "2.4" not in en.fraser()["first.step"](d)


# ------------------------------------------------------------------ omgranskningens småfel (FT5)
def test_no_to_the_reminder_is_no_to_the_mission_and_the_tour_comes_soon():
    """Karibien, frö 5122: efter ett nej på "Det första uppdraget gäller ännu" kom rundturen först när ordern var tjugo minuter gammal."""
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 200, _yes(g), until=lambda: _xo(g).active)
    g.command("starpom har befälet")
    _run(g, 100)
    g.command("jag har befälet")
    _run(g, 60, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    assert "first.still" in _types(out) and _xo(g).under_way()
    g.command("nej")
    assert _xo(g).declined and not _xo(g).under_way() and _xo(g)._ours() is not None
    _xo(g).alarm_t = g.station(HarborOfficer)._trials().alarm_t = -10**9         # en ny kontakt just innan: annars fem lugna minuter först
    _run(g, 60, until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out)


def test_when_the_walk_through_gives_up_the_tour_comes_within_minutes(monkeypatch):
    """Norska havet i kris, frö 5105: starpom teg från 632 till 1335 s efter "Den här gången kom vi inte ända fram"."""
    g, out = _sea(seed=3)
    ho = g.station(HarborOfficer)
    ho.welcome(list(OFFERS))
    _run(g, 200, _yes(g), until=lambda: _xo(g).active)
    monkeypatch.setattr(type(ho._trials()), "trouble", lambda *a, **kw: False)
    monkeypatch.setattr(HarborOfficer, "_warship_heard", lambda self: False)
    _run(g, 10)
    g.suggestion, ho.offer_t = None, g.now + 60             # annars gäller den första frågans fem minuter, så här tidigt
    _xo(g)._stop("first.lost")
    _run(g, 90, lambda k: "nej", until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out)
    g.command("första uppdraget")                           # och ordet tar upp uppdraget igen, med frågorna i väntan
    _run(g, 30, until=lambda: _xo(g).active)
    assert _xo(g).active and not _xo(g).declined


def _warship_near(monkeypatch, heard):
    """Till sjöss med rundturen och manöverprovet kvar; `heard`: listan är tom när sonar inte hör någon jagare."""
    g, out = _sea(seed=3)
    ho = g.station(HarborOfficer)
    monkeypatch.setattr(HarborOfficer, "_warship_heard", lambda self: bool(heard))
    monkeypatch.setattr(type(ho._trials()), "trouble", lambda *a, **kw: False)
    ho.welcome([TOUR, TRIAL])
    return g, out, ho


def test_the_trial_does_not_wait_with_the_tour_for_the_warship(monkeypatch):
    """Clyde: medan sonar hörde en jagare kom varken rundturen eller manöverprovet på 75 minuter i 8 av 24 spel."""
    heard = [1]
    g, out, ho = _warship_near(monkeypatch, heard)
    _run(g, TOUR_WAITS_S)
    assert not {"tour.offer", "trial.offer"} & set(_types(out)) and ho.offers == (TOUR, TRIAL)      # rundturen får sin chans först
    _run(g, 90, until=lambda: "trial.offer" in _types(out))
    assert "trial.offer" in _types(out) and "tour.offer" not in _types(out) and ho.offers == (TOUR,)
    g.command("nej")
    _run(g, 200)
    assert "tour.offer" not in _types(out)                  # rundturen väntar fortfarande
    heard.clear()
    _run(g, 60, until=lambda: "tour.offer" in _types(out))
    assert "tour.offer" in _types(out) and _types(out).count("trial.offer") == 1


def test_a_trial_asked_again_never_holds_the_tour(monkeypatch):
    heard = [1]
    g, out, ho = _warship_near(monkeypatch, heard)
    _run(g, TOUR_WAITS_S + 90, until=lambda: ho.offered is not None)
    ho.put_back({"key": "offer0", "before": (None, None)})
    assert ho.offers == (TOUR, TRIAL)


def _displaced(g, out, stood):
    """Frågan har stått `stood` sekunder när maskins råd tar dess plats."""
    _run(g, stood)
    assert not _xo(g).wanted and g.active_suggestion()[0] == F.ORDER
    g.suggestion = ("smygmotor", "Maskin: smygmotor?", g.now)


def test_another_advice_does_not_take_the_question_from_a_silent_captain_at_a_faster_pace():
    """Karibien i krig, frö 5125, `tid 5`: maskins råd kom efter 244 s, frågan ställdes aldrig igen och ordern kom efter 22 minuter."""
    g, out = _sea(seed=3)
    g.command("tid 5")
    g.station(HarborOfficer).welcome(["första uppdraget"])
    _run(g, 300, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    _displaced(g, out, 240)
    _run(g, 420, until=lambda: _types(out).count("first.offer") == 2)
    assert _types(out).count("first.offer") == 2
    _run(g, 5 * UNANSWERED_S + 30, until=lambda: _xo(g).wanted)
    assert _xo(g).wanted


def test_a_captain_who_spoke_is_not_asked_again():
    g, out = _asked()
    g.command("maskin")
    _run(g, 40)
    g.suggestion = ("smygmotor", "Maskin: smygmotor?", g.now)
    _run(g, 420)
    assert _types(out).count("first.offer") == 1


def test_a_picture_the_staff_accepted_is_not_blamed():
    """Uppdraget är kort, och avståndet valde starpom: "två sjömil eller närmare" sades i 12 av 16 spel, också när staben var nöjd."""
    xo = _xo(_sea()[0])
    xo.leg_t, xo.photo = 1, Quality.DALIG
    xo.game.knowledge.periscope = _picture(0, day=True)
    assert xo._better(20, accepted=True) == "själv" and xo._better(20) == "bild"
    xo.game.knowledge.periscope = _picture(0)
    assert xo._better(20, accepted=True) == "natt"


def test_the_tour_goes_first_when_the_warship_is_soon_gone(monkeypatch):
    """Karibien i krig, frö 7201: provet frågades 223 s före rundturen, blev aldrig klart, och rundturen kom inte alls."""
    heard = [1]
    g, out, ho = _warship_near(monkeypatch, heard)
    _run(g, 400)
    heard.clear()
    _run(g, 60, until=lambda: ho.offered is not None)
    assert ho.offered[0] == TOUR and ho.offers == (TRIAL,)


@pytest.mark.parametrize("seed", (3, 4, 5))
def test_no_tour_while_the_report_is_being_sent(seed, monkeypatch):
    """Clyde i krig, frö 7204: rapporten sändes 615-650 s, rundturen frågades 617 och avbröts 668. Den sända rapporten syns i `sent` först efteråt."""
    g, out = _sea(seed=seed)
    ho, xo, radio = g.station(HarborOfficer), _xo(g), g.station(RadioStation)
    ho.welcome(list(OFFERS))
    _run(g, 200, _yes(g), until=lambda: xo.active)
    monkeypatch.setattr(type(ho._trials()), "trouble", lambda *a, **kw: False)
    monkeypatch.setattr(HarborOfficer, "_warship_heard", lambda self: False)
    xo._stop("first.ended")
    xo.declined = True
    assert not xo.under_way()
    g.suggestion, ho.offer_t = None, g.now
    g.boat.state.depth = g.boat.state.ordered_depth = 17
    g.command("sänd rapport")
    assert radio.sending() and not radio.sent and xo.under_way()
    _run(g, 200, until=lambda: not radio.sending())
    assert "tour.offer" not in _types(out) and radio.sent and xo.under_way()


# ------------------------------------------------------------------ en ändrad takt är inget svar (TK1)
def _real(g, seconds, until):
    """`seconds` verkliga sekunder i den takt som gäller, tills `until`: så många gick det."""
    real = 0.0
    while real < seconds and not until():
        real += 1 / g.time_scale
        _run(g, 1)
    return real


def _given(g):
    return lambda: _xo(g).wanted


@pytest.mark.parametrize("area,seed", [("karibien", 3), ("clyde", 1), ("norska", 2)])
@pytest.mark.parametrize("stood", [0, 30, 55])
def test_a_new_pace_is_no_answer_and_the_minute_is_a_real_one(area, seed, stood):
    """Karibien, 24 frön: den som satte `tid 5` efter frågan fick aldrig uppdraget, och en vanlig uppgift efter 16 minuter."""
    g, out = _asked(area, seed, OFFERS)
    was = _ordered(g)
    _run(g, stood)
    g.command("tid 5")
    real = stood + _real(g, 90, _given(g))
    assert _xo(g).unasked and UNANSWERED_S - 1 <= real <= UNANSWERED_S + 1
    _run(g, 60, until=lambda: _xo(g).active)
    assert _task(g).kind == "första" and _ordered(g) == was and _types(out).count("first.offer") == 1


@pytest.mark.parametrize("paces", [(5, 1), (1, 5, 2, 1, 5), (10, 1, 10, 2, 5), (5, 5, 5)])
def test_the_minute_is_real_when_the_pace_goes_up_and_down(paces):
    g, _ = _asked()
    real = 0.0
    for n in paces:
        g.command(f"tid {n}")
        real += _real(g, 8, _given(g))
        assert not _xo(g).wanted
    real += _real(g, 90, _given(g))
    assert _xo(g).wanted and UNANSWERED_S - 1 <= real <= UNANSWERED_S + 5


def test_a_slower_pace_does_not_cut_the_minute_short():
    """`tid 5` före frågan och `tid 1` efter 20 verkliga sekunder: frågan hade stått i 100 spelsekunder, inte i en minut."""
    g, _ = _sea(seed=3)
    g.command("tid 5")
    g.station(HarborOfficer).welcome([F.ORDER])
    _run(g, 300, until=lambda: g.active_suggestion() is not None and g.active_suggestion()[0] == F.ORDER)
    _run(g, 100)
    g.command("tid 1")
    _run(g, 35)
    assert not _xo(g).wanted
    _run(g, 12)
    assert _xo(g).wanted


def test_an_alarm_that_slows_the_clock_is_counted_too():
    g, _ = _asked()
    g.command("tid 5")
    _run(g, 200)                                            # 40 verkliga sekunder
    g.set_time_scale(1, "larm")
    _run(g, 15)
    assert not _xo(g).wanted
    _run(g, 10)
    assert _xo(g).wanted


def test_at_ten_times_the_pace_the_question_stands_the_whole_minute():
    """I `tid 10` går ett förslag ut efter en halv verklig minut."""
    g, out = _asked(offers=OFFERS)
    g.command("tid 10")
    real = _real(g, 90, _given(g))
    assert _xo(g).unasked and UNANSWERED_S - 1 <= real <= UNANSWERED_S + 3 and _types(out).count("first.offer") == 1
    assert "tour.offer" not in _types(out)


@pytest.mark.parametrize("when", [200, 299, 303, 400])         # före, just när och efter att ett förslag annars går ut
def test_at_ten_times_the_pace_a_word_still_stops_it(when):
    g, out = _asked()
    g.command("tid 10")
    _run(g, when)
    g.command("maskin")
    _run(g, 900)
    assert not _xo(g).wanted and "first.start" not in _types(out) and _types(out).count("first.offer") == 1
    assert g.active_suggestion() is None or g.active_suggestion()[0] != F.ORDER         # efter ett ord står den inte längre än andra förslag


@pytest.mark.parametrize("word", ["ja", "nej"])
def test_at_ten_times_the_pace_an_answer_always_finds_the_question(word):
    """Norska havet, frö 331: ett `ja` 34,8 s efter frågan fick "inget förslag", samma fråga kom igen, och sedan ingen uppgift alls på 17 minuter."""
    for when in range(296, 316, 2):
        g, out = _asked("norska", 2, offers=OFFERS)
        g.command("tid 10")
        _run(g, when)
        g.command(word)
        _run(g, 60, until=lambda: _xo(g).active or "tour.offer" in _types(out))
        assert _xo(g).active == (word == "ja") and ("tour.offer" in _types(out)) == (word == "nej"), when
        assert "order.no_suggestion" not in _types(out) and _types(out).count("first.offer") == 1, when


@pytest.mark.parametrize("word", ["ja", "nej"])
def test_an_answer_after_a_new_pace_is_an_answer(word):
    g, out = _asked(offers=OFFERS)
    g.command("tid 5")
    _run(g, 100)
    g.command(word)
    _run(g, 60, until=lambda: _xo(g).active or "tour.offer" in _types(out))
    assert _xo(g).active == (word == "ja") and not _xo(g).unasked and ("tour.offer" in _types(out)) == (word == "nej")


def test_a_new_pace_before_another_advice_does_not_lose_the_question():
    g, out = _asked()
    _run(g, 20)
    g.command("tid 5")
    _displaced(g, out, 100)
    _run(g, 420, until=lambda: _types(out).count("first.offer") == 2)
    assert _types(out).count("first.offer") == 2
    real = _real(g, 90, _given(g))
    assert _xo(g).wanted and real >= UNANSWERED_S - 1          # en ny fråga, en ny minut


def test_under_the_ice_and_with_a_comrade_a_new_pace_changes_nothing(monkeypatch):
    g, out = _asked("nord3", 1)
    g.command("tid 10")
    _run(g, 900, until=lambda: g.scenario.theatre.assignment(g.boat).told_t is not None)
    a = g.scenario.theatre.assignment(g.boat)
    assert a.told_t is not None and not a.first and _types(out).count("first.offer") == 1
    g, out = _asked()
    g.command("tid 10")
    monkeypatch.setattr(type(g.scenario.theatre), "no_first", lambda self, w, b: "company")
    _run(g, 900)
    assert not g.scenario.theatre.assignment(g.boat).first and not _xo(g).wanted and _types(out).count("first.offer") == 1


def test_while_starpom_has_the_conn_a_new_pace_gives_nothing():
    g, out = _asked()
    g.command("tid 10")
    g.command("starpom har befälet", by=BY_ROOM)
    _run(g, 700)
    assert not _xo(g).wanted and "first.start" not in _types(out) and _types(out).count("first.offer") == 1


def test_a_page_loaded_again_does_not_start_the_minute_anew():
    g, _ = _asked(offers=OFFERS)
    _run(g, 40)
    g.station(HarborOfficer).welcome([TOUR, TRIAL])
    _run(g, 25)
    assert _xo(g).wanted


def _entered(tmp_path):
    """Genom serverns väg in, och frågan nyss ställd: (området, spelet, rapporterna, klockan att gå vidare med)."""
    from server.omrade import Area, area_path
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, KEY, offers=list(OFFERS))
    g, real = a.room.games[a.conns[1].n], [0.0]
    out = _listen(g)

    def on(seconds, until=lambda: False):
        end = real[0] + seconds
        while real[0] < end and not until():
            real[0] += 0.2
            for c in a.conns:
                a.touch(c)
            a.frame(real[0])
    on(200, lambda: "first.offer" in _types(out))
    assert "first.offer" in _types(out)
    return a, g, out, on


@pytest.mark.slow
@pytest.mark.parametrize("word,given", [(None, True), ("tid 5", True), ("maskin", False), ("nej", False)])
def test_a_page_loaded_again_by_a_captain_alone_in_the_sea_is_no_answer(tmp_path, word, given):
    """Starpom tar befälet när den ende kaptenen går, och rummet ger honom det tillbaka: `jag har befälet` räknades som hans ord."""
    a, g, out, on = _entered(tmp_path)
    on(20)
    if word:
        a.message(1, json.dumps({"op": "command", "a": [word]}))
    a.leave(1)
    assert g.station(HarborOfficer)._starpom_leads()
    a.enter(1, KEY, offers=[TOUR, TRIAL])
    on(80, _given(g))
    assert _xo(g).wanted == given and _types(out).count("first.offer") == 1


@pytest.mark.slow
@pytest.mark.parametrize("word", [None, "nej"])
def test_a_question_taken_back_while_the_captain_was_away_comes_again(tmp_path, word):
    """En annan kapten är inne, så havet går medan starpom har båten: frågan dras tillbaka, och klienten säger att den redan visats."""
    a, g, out, on = _entered(tmp_path)
    a.enter(2, KEY2, offers=[])
    if word:
        a.message(1, json.dumps({"op": "command", "a": [word]}))
    a.leave(1, grace=False)
    on(20)
    assert g.active_suggestion() is None
    a.enter(1, KEY, offers=[TOUR, TRIAL])
    on(200, _given(g))
    assert _xo(g).wanted == (word is None) and _types(out).count("first.offer") == (2 if word is None else 1)


@pytest.mark.parametrize("word", ["tid 5", "maskin"])
def test_saved_after_a_word_or_a_new_pace_it_goes_on_the_same(word):
    g, _ = _asked(offers=OFFERS)
    _run(g, 20)
    g.command(word)
    _run(g, 30)
    h = Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[0]
    a, b = _listen(g), _listen(h)
    _run(g, 300)
    _run(h, 300)
    assert [(t, r.type, r.text) for t, r in a] == [(t, r.type, r.text) for t, r in b]
    assert _xo(h).active == (word == "tid 5")


def test_a_sea_saved_before_the_word_was_remembered_counts_the_last_input_as_one():
    g, _ = _asked()
    g.command("maskin")
    state = json.loads(json.dumps(g.sea.to_state()).replace('"last_word_t"', '"_borta"').replace('"stood"', '"_borta2"'))
    h = Sea.from_state(state).games[0]
    assert h.last_word_t == g.last_command_t
    _run(h, 200)
    assert not _xo(h).wanted


@pytest.mark.parametrize("text", ["tid 5", "tid 30", "time 5"])      # `tid 30` får nej i centralen, men är ändå bara takten
def test_every_way_of_asking_for_another_pace_is_no_word(text):
    g, _ = _asked()
    g.registry.engelska = text.startswith("time")
    t = g.last_word_t
    _run(g, 10)
    g.command(text)
    assert g.last_word_t == t and g.last_command_t == g.now and g.time_scale == (1 if "30" in text else 5)
    g.command("maskin")
    assert g.last_word_t == g.now


@pytest.mark.parametrize("before, after, praise", [
    (Quality.DALIG, Quality.OSAKER, "ben_mer"), (Quality.OSAKER, Quality.GOD, "ben"),
    (Quality.OSAKER, Quality.OSAKER, "tyst"), (Quality.OSAKER, Quality.DALIG, "tyst"),
    (None, Quality.OSAKER, "tyst")])            # en sparfil från före fältet
def test_a_leg_that_made_the_solution_better_is_praised_without_claiming_a_good_one(before, after, praise):
    """God kräver tio minuters bäringar, och benet är högst två och en halv."""
    xo = _xo(_sea()[0])
    xo.leg_t, xo.leg_before, xo.leg_quality = 0, before, after
    assert xo._good(True) == praise
