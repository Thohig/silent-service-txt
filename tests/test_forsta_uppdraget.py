"""Det första uppdraget (FU1–FU2): starpom går igenom ett riktigt uppdrag, ett steg i taget, i alla hav och lägen."""
import json
import random
import sys
from pathlib import Path

import pytest

from sim.area import AREAS
from sim.events import ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.medbatar import is_staff
from sim.scenario import SCENARIOS, build_scenario
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations import first_mission as F
from sim.stations.first_mission import FirstMission, FirstMissionOfficer
from sim.stations.harbor_officer import OFFERS, HarborOfficer
from sim.stations.passage import PassageStation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
import forsta_uppdraget  # noqa: E402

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
def test_it_is_offered_once_after_the_tour_and_the_trial():
    g, out = _sea(seed=3)
    g.station(HarborOfficer).welcome(list(OFFERS))
    _run(g, 600, lambda k: "nej", until=lambda: "first.offer" in _types(out) and not g.station(HarborOfficer).showing())
    types = _types(out)
    assert types.index("tour.offer") < types.index("trial.offer") < types.index("first.offer")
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
        assert v.kind == "merchant" and 4.0 <= distance(g.boat.state.x, g.boat.state.y, v.state.x, v.state.y) <= 9.5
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
    _run(g, 40)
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
        assert all(8 <= r["minutes"] <= 110 for r in done), rows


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
