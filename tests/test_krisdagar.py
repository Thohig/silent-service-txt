"""Krisen dag för dag (E3, `sim/krisdagar.py`): dagarnas telegram och beredskap, vändpunkten som når alla på en gång, och Radio Moskva."""
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from server.omrade import WORLD_AREAS
from sim import krisdagar
from sim.area import AREAS
from sim.epok import AGREEMENT, AGREEMENT_W, CRISIS, CRISIS_W, ENDING_S, WAR, WAR_W, Epoch, local_time
from sim.events import Boarded, ReportDelivered
from sim.krisdagar import AGREEMENT_BROADCASTS, CRISIS_BROADCASTS, DAYS, moscow
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from test_epoken import _news, _sea, _shoot, _step, _war
from test_varldslaget import World


def test_the_days_are_the_real_ones():
    assert [d.day for d in DAYS] == [23, 24, 25, 26, 27] and [d.w for d in DAYS] == sorted(d.w for d in DAYS)
    assert CRISIS_W < DAYS[0].w and DAYS[-1].w < AGREEMENT_W
    for d in DAYS:                              # samma dag i Karibiens klocka som i texten, utom sent den 26
        assert local_time("karibien", d.w)[0] == d.day
    assert local_time("karibien", AGREEMENT_W) == (28, 9 * 3600 + 16 * 60)
    floors = [d.floor for d in DAYS]
    assert floors == sorted(floors) and floors[-1] == 3.0


@pytest.mark.parametrize("key", WORLD_AREAS)
@pytest.mark.parametrize("seed", [3, 11])
def test_every_day_has_one_telegram_and_its_readiness(key, seed):
    sea, games, th = _sea(key, seed=seed)
    w, ep, a = sea.world, sea.world.epoch, th.assignment(games[0].boat)
    _step(w, th, CRISIS_W)
    for d in DAYS:
        a.queue.clear()
        _step(w, th, d.w - 10)
        before = th.readiness.floor
        assert not any(i.kind == "dag" for i in a.queue)
        _step(w, th, d.w)
        news = [t for t in _news(th, games[0].boat) if t == d.words(key, th.area_name)]
        assert len(news) == (0 if key in d.not_in else 1) and th.readiness.floor == max(before, d.floor)
        assert ep.phase == CRISIS and th.readiness.at(w.time) >= d.floor
    assert th.notice == 2                       # dagen säger det: ingen `Notice` till


def test_only_the_newest_day_waits_in_the_queue_and_the_old_ones_are_not_told_after_a_break():
    sea, games, th = _sea("norska")
    w = sea.world
    _step(w, th, CRISIS_W)
    for d in DAYS[:3]:
        _step(w, th, d.w)
    days = [i for i in th.assignment(games[0].boat).queue if getattr(i, "kind", "") == "dag"]
    assert [i.text for i in days] == [DAYS[2].words("norska", th.area_name)]
    sea, games, th = _sea("norska")             # två dagar på en gång
    _step(sea.world, th, CRISIS_W), _step(sea.world, th, DAYS[3].w + 60)
    assert sum(getattr(i, "kind", "") == "dag" for i in th.assignment(games[0].boat).queue) == 1


def test_a_sea_built_in_the_crisis_has_the_days_readiness_and_no_telegram():
    state = {"w": DAYS[-1].w + 3600, "lage": CRISIS, "steg": [], "slut_w": AGREEMENT_W + ENDING_S, "nyheter": [], "namn": [],
             "slut_nara": False}
    sc = world_patrol_room(random.Random(4), AREAS["norska"], boats=2, epoch=True, led=True, state=state)[0]
    w, th = sc.world, sc.theatre
    assert th.readiness.floor == 3.0
    _step(w, th, 60)
    assert not th.assignment(w.boats[0]).queue


def test_a_sea_saved_before_the_days_goes_on_quietly():
    sea, games, th = _sea("clyde")
    w = sea.world
    _step(w, th, CRISIS_W), _step(w, th, DAYS[1].w + 60)
    for g in games:
        th.assignment(g.boat).queue.clear()
    state = json.loads(json.dumps(sea.to_state()))
    (raw,) = [o["s"] for o in state["objects"] if o["c"] == "sim.epok:Epoch"]
    del raw["days_w"]
    back = Sea.from_state(state)
    w2, th2 = back.world, back.world.spawners[0]
    _step(w2, th2)
    assert not th2.assignment(w2.boats[0]).queue and w2.epoch.days_w is not None
    _step(w2, th2, DAYS[2].w)
    assert len(th2.assignment(w2.boats[0]).queue) == 1


def test_the_calendar_ends_in_an_agreement_and_nothing_tips_after_it():
    sea, games, th = _sea()
    w, ep = sea.world, sea.world.epoch
    _step(w, th, CRISIS_W), _step(w, th, WAR_W)
    assert ep.phase == CRISIS                   # kriget kommer bara av spelarna
    _step(w, th, AGREEMENT_W)
    assert ep.phase == AGREEMENT and not th.at_war and w.sea_end == AGREEMENT_W + ENDING_S
    assert th.readiness.floor == 0 and th.readiness.at(w.time) == 0 and th.world_ending
    for i, t in enumerate((60, 4000, 8000)):
        _shoot(w, games[i % 2].boat, AGREEMENT_W + t)
        _step(w, th, AGREEMENT_W + t)
    assert ep.phase == AGREEMENT and set(ep.peace_shots) == {games[0].boat.id, games[1].boat.id}
    w.time = w.sea_end
    w._check_outcome()
    out = ep.debrief(games[0].scenario, "epoch_over", w.outcome)
    assert "freden bevarad" in out["text"] and "Kriget" not in out["text"]
    from ui.widgets import epoch_rows
    assert [r[0] for r in epoch_rows(out["epoch"])] == ["Krisen kom", "Krisen löstes"]


def _hear(games):
    out = {g.boat.id: [] for g in games}
    for g in games:
        g.bus.subscribe(ReportDelivered, lambda e, b=g.boat.id: out[b].append((e.t, e.report.type, e.report.text + " " + str(e.report.data.get("text", "")))))
        g.bus.publish(Boarded(0))
    return out


@pytest.mark.parametrize("phase, said, words", [(WAR, "crisis.war", "KRIG MED USA"), (AGREEMENT, "crisis.relief", "KRISEN ÄR ÖVER")])
def test_the_turning_point_reaches_every_boat_at_once_deep_down(phase, said, words):
    """Kriget och överenskommelsen kommer på långvåg till alla båtar i samma stund, överenskommelsen också på 200 m (kriget väntar där på
    sambandstiden sedan UT7, `test_utbrottet.py`); starpom säger ett ord."""
    sea, games, th = _sea("norska", seed=8)
    w = sea.world
    out = _hear(games)
    for g in games:
        g.boat.state.depth = g.boat.state.ordered_depth = 40.0 if phase == WAR else 200.0
        g.boat.state.speed = g.boat.state.ordered_speed = 3.0
    for i in range(60):
        for g in games:
            g.tick()
    w.epoch.phase = CRISIS
    w.epoch._begin(w, th, phase, [])
    for i in range(90):
        for g in games:
            g.tick()
    told = {b: [t for t, _, text in rows if words in text] for b, rows in out.items()}
    assert all(len(t) == 1 for t in told.values()) and max(t[0] for t in told.values()) - min(t[0] for t in told.values()) <= 15
    assert all(said in [k for _, k, _ in rows] for rows in out.values())
    for rows in out.values():                   # starpom talar aldrig före telegrammet
        assert next(i for i, r in enumerate(rows) if words in r[2]) < next(i for i, r in enumerate(rows) if r[1] == said)
    home = [g.recalled() for g in games]
    assert home == [phase == AGREEMENT] * 3 and all(g.knowledge.fleet.phase == phase for g in games)
    if phase == WAR:
        assert all(g.knowledge.at_war()[0] for g in games)


def test_a_boat_at_rest_hears_the_turning_point_when_it_wakes():
    sea, games, th = _sea("clyde", seed=5)
    out = _hear(games)
    sea.rest(2)
    sea.world.epoch.phase = CRISIS
    sea.world.epoch._begin(sea.world, th, AGREEMENT, [])
    for i in range(40):
        for g in games[:2]:
            g.tick()
    assert not any("KRISEN ÄR ÖVER" in x for _, _, x in out[games[2].boat.id])
    sea.wake(2)
    for i in range(120):                    # ordern vid inträdet läses först (`passage.ORDERS_S`)
        for g in games:
            g.tick()
    assert any("KRISEN ÄR ÖVER" in x for _, _, x in out[games[2].boat.id])


def test_the_shared_world_turns_in_all_seas_and_starts_over_in_peace(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.enter("clyde", 1), w.enter("norska", 1)
    w.step("clyde", CRISIS_W), w.sync()
    w.step("clyde", AGREEMENT_W), w.sync()
    assert w.ws.phase == AGREEMENT and w.ws.ending and w.ws.end_w == AGREEMENT_W + ENDING_S
    assert {a.room.games[0].world.epoch.phase for a in w.seas.values()} == {AGREEMENT}
    w.step("clyde", w.ws.end_w), w.sync()
    assert w.ws.last["skal"] == "avtal" and w.ws.phase == "fred" and w.ws.number == 2


def test_the_pass_hears_the_turning_point_but_not_the_days():
    from passet import pass_game
    g = pass_game("bjorno", 1, "ut", phase=CRISIS)
    w, th, games = g.world, g.scenario.theatre, [g]
    th.crisis_day(w, 3.0, "FRÅN HUVUDSTABEN. EN DAG.")
    assert th.urgent(w, games[0].boat) == []
    w.epoch._begin(w, th, AGREEMENT, [])
    assert [m.world.phase for m in th.urgent(w, games[0].boat)] == [AGREEMENT]


@pytest.mark.parametrize("phase", [WAR, AGREEMENT])
def test_the_turning_point_rings_in_the_cabin_also_in_a_pass_and_with_only_danger(phase):
    """S6: `direktiv ring fara` och tiden på 60×: telefonen ringer, och tiden går i 1×."""
    from passet import pass_game
    g = pass_game("giuk", 1, "ut", phase=CRISIS)
    for order in ("starpom har befälet", "gå hytten", "direktiv ring fara", "tid till kontakt"):
        g.command(order)
        for i in range(10):
            g.tick()
    assert g.time_scale == 60
    g.world.epoch._begin(g.world, g.scenario.theatre, phase, [])
    for i in range(100):                    # efter ordern vid inträdet (`passage.ORDERS_S`)
        g.tick()
        if g.status().phone:
            break
    assert g.status().phone == "ring" and g.time_scale == 1


def test_nobody_sings_while_they_are_after_us(monkeypatch):
    sea, games, th = _sea("norska", seed=8)
    w, out = sea.world, _hear(games)
    monkeypatch.setattr(games[0].knowledge, "hunted", lambda now: True)
    w.epoch.phase = CRISIS
    w.epoch._begin(w, th, AGREEMENT, [])
    for i in range(180):                    # efter ordern vid inträdet (`passage.ORDERS_S`)
        for g in games:
            g.tick()
    kinds = {g.boat.id: [k for _, k, _ in out[g.boat.id] if k.startswith("crisis.")] for g in games}
    assert kinds[games[0].boat.id] == ["crisis.relief_quiet"] and kinds[games[1].boat.id] == ["crisis.relief"]


def test_moscow_follows_the_world_and_not_only_the_almanac():
    ep = Epoch.begin("karibien")
    day = lambda n: ep.at((n, 18 * 3600))
    assert "skörden" in moscow(ep, day(25))[0].sv                       # fred, vilken dag det än är
    ep.phase, ep.phase_t = CRISIS, ep.at_phase(CRISIS)
    assert "skörden" in moscow(ep, ep.at_phase(CRISIS))[0].sv           # medan Kennedy talar: Moskva svarar dagen därpå (KT1)
    assert "blockad" in moscow(ep, ep.at_phase(CRISIS) + 3600)[0].sv and "spaningsplan" in moscow(ep, day(27))[0].sv
    for n, rows in CRISIS_BROADCASTS.items():
        assert moscow(ep, day(n)) == list(rows)
    ep.phase, ep.phase_t = WAR, day(25)
    assert not moscow(ep, day(25))[0].ru and "motstånd" in moscow(ep, day(26))[0].sv
    ep.phase = AGREEMENT
    assert moscow(ep, day(28)) == list(AGREEMENT_BROADCASTS)
    for b in (*AGREEMENT_BROADCASTS, *(b for rows in CRISIS_BROADCASTS.values() for b in rows)):
        assert b.ru.startswith("Говорит Москва.") and not any("a" <= c.lower() <= "z" for c in b.ru)


def test_moscow_changes_at_the_same_moment_in_every_sea_and_not_at_midnight():
    for w in (*(d.w for d in DAYS), WAR_W, 30 * 86400):
        for phase, t in ((CRISIS, CRISIS_W), (WAR, WAR_W)):
            for x in (w - 1, w):
                said = []
                for key in WORLD_AREAS:
                    ep = Epoch.begin(key)
                    ep.phase, ep.phase_t = phase, t - ep.base_s
                    said.append(moscow(ep, x - ep.base_s))
                assert all(s == said[0] for s in said)
    ep = Epoch.begin("karibien")
    ep.phase, ep.phase_t = CRISIS, CRISIS_W - ep.base_s
    for a, b in zip(DAYS, DAYS[1:]):
        assert moscow(ep, b.w - 1 - ep.base_s) != moscow(ep, b.w - ep.base_s)


@pytest.mark.parametrize("key", WORLD_AREAS)
def test_the_days_promise_nothing_the_sea_does_not_have(key):
    """Bara haven med jagare och patrullflyg hör om dem (`epok.WAR_EVENTS` har egna texter av samma skäl)."""
    has = key in ("karibien", "norska")
    for d in DAYS:
        text = d.words(key, "HAVET") or ""
        assert "{" not in text and (has or "JAGARE" not in text and "FLYG" not in text), text
        assert not text or text.endswith((krisdagar.HOLD, "SKARPA VAPEN."))


def test_the_radio_hears_the_news_by_itself_once_when_the_antenna_is_up():
    sea, games, th = _sea("norska", seed=6)
    g, w = games[0], sea.world
    w.epoch.phase, w.epoch.phase_t, w.epoch.days_w = CRISIS, -2 * 86400, DAYS[2].w
    w.epoch.start = "25 OKTOBER 1962"
    out = _hear(games)
    for i in range(200):
        for x in games:
            x.boat.state.depth = x.boat.state.ordered_depth = 15.0 if x is g else 100.0
            x.tick()
    heard = [x for _, k, x in out[g.boat.id] if k == "radio.moscow"]
    assert len(heard) == 1 and not any(k == "radio.moscow" for _, k, _ in out[games[1].boat.id])


def test_no_day_uses_a_word_that_gives_the_enemy_away():
    for d in DAYS:
        assert "SJÖMIL" not in d.text and d.text.startswith("FRÅN HUVUDSTABEN.") and krisdagar.floor_at(d.w) == d.floor


def test_every_broadcast_is_recorded_and_known_to_the_client():
    """Radiohyttens hallåman hörs inspelad också i krisen: en ny sändning spelas in på en Mac (web/spela_in_radio.py)."""
    import json
    from pathlib import Path
    from sim.krisdagar import SPOKEN
    from ui.menu_audio import recording_path
    ord_ = json.loads((Path(__file__).resolve().parents[1] / "web/client/src/ord.json").read_text())
    known = dict(ord_["ljud"]["moskva"]["inslag"])
    from sim.utbrottet import BROADCASTS as WAITING
    for b in SPOKEN:
        if b in WAITING and not recording_path(b.ru).is_file():
            assert b.sv not in known            # inte inspelad än (UT7): text, som klienten visar utan röst
            continue
        assert recording_path(b.ru).is_file(), b.sv
        assert known[b.sv] == recording_path(b.ru).stem
