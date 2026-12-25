"""Kriget som ingen spelare styr (UT7, `sim/utbrottet.py`): hur ofta, att ödet är bestämt av världens nummer, varningarna som inte
avslöjar det, lobbyn och haven, och att besättningen inget vet förrän båten hört det."""
import json
from collections import Counter

import pytest

from server.omrade import WORLD_AREAS
from server.varldslaget import FILE, WorldState
from sim import state as sim_state
from sim.epok import AGREEMENT, AGREEMENT_W, CRISIS, CRISIS_W, WAR, WAR_LASTS_S, Epoch
from sim.krisdagar import DAYS, moscow, utc
from sim.sea import Sea
from sim.utbrottet import BLAME, BROADCASTS, CAUSES, SILENT_S, WAR_ODDS, WARNED_S, WARNINGS, plan
from test_epoken import _news, _sea, _step
from test_krisdagar import _hear
from test_varldslaget import World, _phases, _texts


def _number(want):
    """Det första världsnumret med ett sådant öde."""
    return next(n for n in range(2, 5000) if want(plan(n)))


CALM = _number(lambda p: p.war_w is None and not p.warnings)
ALARM = _number(lambda p: p.war_w is None and [d for d, _ in p.warnings] == [25])
LINE = _number(lambda p: p.cause == "linjen")
LATE = _number(lambda p: p.cause == "luftvarnet" and len(p.warnings) == 1)


# ---------------------------------------------------------------------- lotten
def test_six_worlds_in_ten_go_to_war_on_the_ordered_days():
    plans = [plan(n) for n in range(1, 10_001)]
    days = Counter(next(d for d in WAR_ODDS if utc(d, 0) <= p.war_w < utc(d + 1, 0)) for p in plans if p.war_w is not None)
    for day, odds in WAR_ODDS.items():
        assert days[day] / len(plans) == pytest.approx(odds, abs=0.015)
    assert sum(days.values()) / len(plans) == pytest.approx(0.6, abs=0.02)
    assert all(CRISIS_W < p.war_w < AGREEMENT_W - 12 * 3600 for p in plans if p.war_w is not None)


def test_a_warning_says_nothing_about_which_way_it_goes():
    """Varje dag: hälften av varningarna stämmer, och de kommer på samma tider på dygnet."""
    plans = [plan(n) for n in range(1, 10_001)]
    for day in WAR_ODDS:
        right = [w for p in plans for d, w in p.warnings if d == day and p.war_w is not None and p.war_w - w <= WARNED_S[1]]
        wrong = [w for p in plans for d, w in p.warnings if d == day and not (p.war_w is not None and p.war_w - w <= WARNED_S[1])]
        assert len(right) / (len(right) + len(wrong)) == pytest.approx(0.5, abs=0.05)
        assert sum(right) / len(right) == pytest.approx(sum(wrong) / len(wrong), abs=900)
    for p in plans:                             # kriget kommer aldrig utan varning, och aldrig en varning efter det
        if p.war_w is not None:
            assert WARNED_S[0] <= p.war_w - p.warnings[-1][1] <= WARNED_S[1]


def test_the_words_name_nobody_and_no_boat_of_ours():
    for c in CAUSES.values():
        text = f"{c.staff} {c.moscow.sv} {c.report}".upper()
        assert not any(w in text for w in ("UBÅT", "K-", "B-", "KENNEDY", "CHRUSJTJOV")) and c.staff.endswith(".")
    assert len({b.sv for b in BROADCASTS}) == len(BROADCASTS) == len(CAUSES) + 1 + len(WARNINGS)
    for b in BROADCASTS:
        assert b.ru.startswith("Говорит Москва.") and not any("a" <= c.lower() <= "z" for c in b.ru)
    for key in WORLD_AREAS:                     # samma ord i alla hav: inget om jagare och flyg där de inte finns
        assert all("JAGARE" not in w.staff and w.staff.endswith("SJÄLVFÖRSVAR.") for w in WARNINGS.values())


# ---------------------------------------------------------------------- lobbyn och haven
def _world(tmp_path, number, *keys):
    w = World(tmp_path)
    w.ws.number = number
    for i, k in enumerate(keys):
        w.open(k, 3 + i)
    return w


def _reach(w, key, at):
    ep = w.sea(key).epoch
    w.step(key, at - ep.base_s)
    w.sync()


def test_the_lobby_starts_the_war_in_every_sea_and_says_why(tmp_path):
    w, fate = _world(tmp_path, LINE, "karibien", "clyde"), plan(LINE)
    w.enter("karibien", 1), w.enter("clyde", 1)
    _reach(w, "karibien", CRISIS_W)
    _reach(w, "karibien", fate.warnings[0][1])
    assert set(_phases(w).values()) == {CRISIS}
    assert all(WARNINGS[24].staff in _texts(w, k) for k in w.seas)          # också i havet som ligger efter
    assert [d for d, _ in w.sea("clyde").epoch.warnings] == [24]
    _reach(w, "karibien", fate.war_w - 60)
    assert set(_phases(w).values()) == {CRISIS}
    _reach(w, "karibien", fate.war_w + 5)
    assert set(_phases(w).values()) == {WAR} and w.ws.end_w == fate.war_w + WAR_LASTS_S
    (step,) = [s for s in w.ws.steps if s["lage"] == WAR]
    assert step == {"lage": WAR, "w": fate.war_w, "batar": [], "skott": 0, "sankt": 0, "orsak": "linjen"}
    for k in w.seas:
        first, *rest = _texts(w, k)             # kriget läses först, och varningen före det är borta
        assert CAUSES["linjen"].staff in first and "FÅR ANGRIPAS" in first and WARNINGS[24].staff not in rest
        g = w.seas[k].room.games[0]
        row = g.world.epoch.debrief(g.scenario, "patrol_end", {})["epoch"][-1]
        assert row["why"] == CAUSES["linjen"].report and row["boats"] == []
        from ui.widgets import epoch_rows
        assert "karantänlinjen (spelets historia; i verkligheten löstes" in epoch_rows([row])[0][1]


def test_a_false_alarm_ends_in_the_agreement(tmp_path):
    w, fate = _world(tmp_path, ALARM, "norska"), plan(ALARM)
    w.enter("norska", 1)
    _reach(w, "norska", CRISIS_W), _reach(w, "norska", fate.warnings[0][1])
    assert WARNINGS[25].staff in _texts(w, "norska")
    _reach(w, "norska", AGREEMENT_W)
    assert w.ws.phase == AGREEMENT


def test_the_fate_is_the_same_after_a_restart_and_a_lost_file(tmp_path):
    w, fate = _world(tmp_path, LINE, "karibien"), plan(LINE)
    w.enter("karibien", 1)
    _reach(w, "karibien", CRISIS_W), _reach(w, "karibien", fate.war_w - 600)
    w.ws.save(), w.close("karibien")
    raw = (tmp_path / FILE).read_bytes()
    for lost in (False, True):
        (tmp_path / FILE).write_bytes(raw)
        if lost:
            (tmp_path / FILE).unlink()          # läget tas ur haven
        ws = WorldState(tmp_path, WORLD_AREAS)
        assert (ws.number, ws.phase) == (LINE, CRISIS)
        ws._reached("karibien", fate.war_w)
        assert ws._advance() and ws.phase == WAR and ws.steps[-1]["w"] == fate.war_w and ws.steps[-1]["orsak"] == "linjen"
        ws.save()
        again = WorldState(tmp_path, WORLD_AREAS)
        assert again.steps == ws.steps and again.warned == ws.warned


def test_a_sea_that_passed_the_outbreak_unheard_keeps_the_fate_when_the_file_is_lost(tmp_path):
    """Havet gick förbi utbrottet utan att lobbyn fick veta det, och filen försvann: kriget kommer ändå."""
    w, fate = _world(tmp_path, LINE, "karibien"), plan(LINE)
    w.enter("karibien", 1)
    _reach(w, "karibien", CRISIS_W), _reach(w, "karibien", fate.war_w - 600)
    w.step("karibien", fate.war_w + 5 - w.sea("karibien").epoch.base_s)
    w.close("karibien")
    (tmp_path / FILE).unlink()
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert (ws.number, ws.phase, ws.fate_w) == (LINE, WAR, 0) and ws.steps[-1]["w"] == fate.war_w and ws.steps[-1]["orsak"] == "linjen"


def test_the_fate_cannot_be_read_from_the_number_and_the_secret_never_leaves_the_server(tmp_path, monkeypatch):
    from server import varldslaget
    from server.omrade import Areas
    assert len({plan(LINE, s) for s in "abcdefgh"}) > 3 and plan(LINE, "a") == plan(LINE, "a")
    monkeypatch.undo()                          # det riktiga talet, slumpat per värld (`conftest.fate_of_the_number`)
    assert varldslaget.new_secret() != varldslaget.new_secret()
    w = World(tmp_path, "karibien")
    secret, number = w.ws.secret, w.ws.number
    assert len(secret) == 32
    w.enter("karibien", 1)
    _reach(w, "karibien", 3600)
    a = w.seas["karibien"]
    assert secret not in json.dumps([w.ws.status(), a.room.journal, a.to_state()], default=str)
    w.close("karibien")
    menu = Areas(tmp_path, lambda *_: None)
    menu.world = w.ws
    assert secret not in json.dumps(menu.status(), default=str)
    w.ws.save()
    assert WorldState(tmp_path, WORLD_AREAS).secret == secret
    (tmp_path / FILE).unlink()                  # ur havets läge
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert (ws.number, ws.secret, ws.fate_w) == (number, secret, 0)
    ws._new_world("avtal")
    assert ws.secret != secret
    raw = json.loads((tmp_path / FILE).read_text())
    del raw["odets_tal"]                        # filen från före UT7: ett nytt tal, som står i filen genast
    (tmp_path / FILE).write_text(json.dumps(raw))
    assert WorldState(tmp_path, WORLD_AREAS).secret == WorldState(tmp_path, WORLD_AREAS).secret != secret


def test_the_world_that_is_running_goes_on_and_gets_only_what_lies_ahead(tmp_path):
    """Filen från före UT7: det i ödet som redan passerat kommer inte, det som ligger framför kommer."""
    for number, war in ((LINE, False), (LATE, True)):
        root = tmp_path / str(number)
        ws = WorldState(root, WORLD_AREAS)
        ws.number = number
        ws.w = utc(25, 0)
        ws._step(CRISIS, CRISIS_W, [])
        ws.save()
        raw = json.loads((root / FILE).read_text())
        del raw["odet_fran"], raw["varningar"]
        (root / FILE).write_text(json.dumps(raw))
        ws = WorldState(root, WORLD_AREAS)
        assert (ws.number, ws.phase, ws.w) == (number, CRISIS, utc(25, 0))
        ws.save()
        ws = WorldState(root, WORLD_AREAS)
        ws._reached("clyde", AGREEMENT_W - 60)
        ws._advance()
        assert ws.phase == (WAR if war else CRISIS), number


def test_the_event_comes_before_the_players_and_before_the_agreement(tmp_path):
    fate = plan(LINE)
    w = _world(tmp_path, LINE, "norska")
    w.enter("norska", 1), w.enter("norska", 2)
    _reach(w, "norska", CRISIS_W)
    w.shoot("norska", 0, fate.war_w - 5), w.shoot("norska", 1, fate.war_w)      # samma stund som två kaptener tippar läget
    w.sync()
    assert w.ws.phase == WAR and w.ws.steps[-1]["batar"] == [] and w.ws.steps[-1]["orsak"] == "linjen"
    ws = WorldState(tmp_path / "b", WORLD_AREAS)
    ws.number = LATE
    ws._reached("clyde", AGREEMENT_W + 60)      # ett språng förbi alltihop: krisen, kriget, aldrig avtalet
    ws._advance()
    assert [s["lage"] for s in ws.steps] == [CRISIS, WAR] and ws.steps[-1]["w"] == plan(LATE).war_w


def test_the_players_can_still_tip_it_before(tmp_path):
    w = _world(tmp_path, LATE, "norska")
    w.enter("norska", 1), w.enter("norska", 2)
    _reach(w, "norska", CRISIS_W)
    t = utc(24, 6)
    w.shoot("norska", 0, t), w.shoot("norska", 1, t)
    w.sync()
    assert w.ws.phase == WAR and len(w.ws.steps[-1]["batar"]) == 2 and "orsak" not in w.ws.steps[-1]
    assert any("SKARPA SKOTT HAR FALLIT" in x for x in _texts(w, "norska"))
    _reach(w, "norska", plan(LATE).war_w + 60)  # det egna ödet kommer inte en gång till
    assert len(w.ws.steps) == 2


def test_a_sea_opened_during_the_war_knows_why(tmp_path):
    w, fate = _world(tmp_path, LINE, "norska"), plan(LINE)
    w.enter("norska", 1)
    _reach(w, "norska", CRISIS_W), _reach(w, "norska", fate.war_w)
    ep = w.open("bjorno").room.games[0].world.epoch, w.open("clyde").room.games[0].world.epoch
    assert all(e.phase == WAR and e.cause() == "linjen" for e in ep)
    msg = {k: v for k, v in w.ws.message("clyde").items() if k != "varningar"}      # en journal från före UT7
    w.seas["clyde"].room.world_state(w.seas["clyde"]._orders({**msg, "rev": msg["rev"] + 1}))


# ---------------------------------------------------------------------- ett hav för sig
def test_a_sea_of_its_own_has_the_same_fate():
    sea, games, th = _sea("norska")
    w, ep, fate = sea.world, sea.world.epoch, plan(LINE)
    ep.number = LINE
    _step(w, th, CRISIS_W), _step(w, th, DAYS[0].w), _step(w, th, max(DAYS[1].w, fate.warnings[0][1]))
    assert [d for d, _ in ep.warnings] == [24]
    _step(w, th, fate.war_w - 10)
    assert ep.phase == CRISIS
    state = json.loads(json.dumps(sea.to_state()))
    (raw,) = [o["s"] for o in state["objects"] if o["c"] == "sim.epok:Epoch"]
    _step(w, th, fate.war_w)
    assert ep.phase == WAR and ep.cause() == "linjen" and w.sea_end == fate.war_w + WAR_LASTS_S
    back = Sea.from_state(state).world
    _step(back, back.spawners[0], fate.war_w)
    assert back.epoch.steps == ep.steps
    del raw["number"], raw["warnings"]          # sparat före UT7: kalendern som förut
    old = Sea.from_state(state).world
    _step(old, old.spawners[0], fate.war_w), _step(old, old.spawners[0], AGREEMENT_W)
    assert old.epoch.phase == AGREEMENT
    assert sim_state.EPOCH == EPOCH_BEFORE


EPOCH_BEFORE = 2        # höjs den börjar alla hav om: bara på kaptenens ord


# ---------------------------------------------------------------------- radion
def test_the_warning_and_the_day_do_not_take_each_other_away():
    """Den 27: dagens telegram kommer mellan varningen och utbrottet, eller före varningen. Båten som inte hört något får båda."""
    from sim.krisdagar import warn
    black = DAYS[-1]
    for at in (black.w - 3600, black.w + 3600):
        sea, games, th = _sea("norska")
        w, ep = sea.world, sea.world.epoch
        _step(w, th, CRISIS_W), _step(w, th, black.w - 7200)
        w.time = at
        if at > black.w:
            _step(w, th, black.w)
            w.time = at
        warn(ep, w, th, 27)
        _step(w, th, max(at, black.w))
        texts = [i.text for i in th.assignment(games[0].boat).queue if getattr(i, "kind", "") in ("dag", "varning")]
        assert sorted(texts) == sorted([WARNINGS[27].staff, black.words("norska", th.area_name)])
        assert WARNINGS[27].moscow in moscow(ep, max(at, black.w) + 60)
        ep._begin(w, th, WAR, [], "luftvarnet")
        assert [i.kind for i in th.assignment(games[0].boat).queue if hasattr(i, "kind") and i.kind in ("dag", "varning", WAR)] == [WAR]


def test_an_old_warning_goes_with_the_next_day():
    from sim.krisdagar import warn
    sea, games, th = _sea("norska")
    w, ep = sea.world, sea.world.epoch
    _step(w, th, CRISIS_W), _step(w, th, DAYS[1].w)
    warn(ep, w, th, 24)
    _step(w, th, DAYS[2].w)                     # nästa morgon: läget hårdnade i går, och inget hände
    kinds = [getattr(i, "kind", "") for i in th.assignment(games[0].boat).queue]
    assert "dag" in kinds and "varning" not in kinds and WARNINGS[24].moscow not in moscow(ep, DAYS[2].w)


@pytest.mark.parametrize("key", ["norska", "karibien", "clyde"])
def test_the_overview_does_not_show_the_war_before_the_boat_has_heard_it(key):
    """Kriget flyttar havets slut: en båt som gått in den 27 fick mer tid i "Tiden ut" i samma stund, på djupet."""
    from sim.stations.officer import OfficerStation
    sea, games, th = _sea(key)
    w, ep, g = sea.world, sea.world.epoch, games[0]
    _step(w, th, CRISIS_W)
    w.time = utc(27, 18) - ep.base_s
    w.mission["boarded_t"] = {x.boat.id: w.time for x in games}
    st = g.station(OfficerStation)
    row = lambda: [i for i in st.overview_items() if i.label == "Tiden ut"]      # noqa: E731
    before, end = row(), st.patrol_end
    assert before and end == w.sea_end
    ep._begin(w, th, WAR, [], "luftvarnet")
    assert row() == before and st.patrol_end == end < w.sea_end
    g.knowledge.nuclear_orders.append((w.time, None, True, "telegram"))         # kriget är hört
    assert st.patrol_end == w.boat_patrol_end(g.boat.id) > end and row() != before


def test_moscow_hardens_then_is_silent_then_says_why():
    ep, fate = Epoch.begin("karibien", number=LINE), plan(LINE)
    ep.phase, ep.phase_t = CRISIS, CRISIS_W
    t = fate.warnings[0][1]
    before = moscow(ep, t)
    ep.warnings = [(24, t)]
    assert moscow(ep, t) == [WARNINGS[24].moscow, *before]
    assert moscow(ep, DAYS[2].w) != moscow(ep, t) and WARNINGS[24].moscow not in moscow(ep, DAYS[2].w)      # en ny dag, nya nyheter
    ep.phase, ep.phase_t = WAR, fate.war_w
    ep.steps = [{"phase": WAR, "t": fate.war_w, "boats": [], "shots": 0, "sunk": 0, "why": "linjen"}]
    assert not moscow(ep, fate.war_w)[0].ru
    assert moscow(ep, fate.war_w + SILENT_S) == [CAUSES["linjen"].moscow, BLAME] == moscow(ep, fate.war_w + 8 * 3600)
    assert "motstånd" in moscow(ep, fate.war_w + 86400)[0].sv


def test_the_crew_knows_nothing_until_the_boat_has_heard_it():
    """En båt på djupet, en med flytkabeln och en på antenndjup: den djupa får kriget vid nästa sambandstid, först av alla telegram."""
    sea, games, th = _sea("norska", seed=8)
    w, out = sea.world, _hear(games)
    deep, cable, mast = games
    held = {deep: (200.0, 4.0), cable: (40.0, 3.0), mast: (15.0, 3.0)}

    def run(s):
        for _ in range(s):
            for g, (d, kn) in held.items():
                st = g.boat.state
                st.depth = st.ordered_depth = d
                st.speed = st.ordered_speed = kn
                g.tick()
    run(60)
    w.epoch.phase, w.epoch.days_w = CRISIS, w.time
    w.epoch._begin(w, th, WAR, [], "linjen")
    t0 = w.time
    run(120)
    told = lambda g: [t for t, _, x in out[g.boat.id] if CAUSES["linjen"].staff in x]      # noqa: E731
    assert told(cable) and told(mast) and not told(deep)
    assert not deep.knowledge.at_war()[0] and deep.knowledge.fleet.phase != WAR and not any("crisis.war" == k for _, k, _ in out[deep.boat.id])
    assert all(g.knowledge.at_war()[0] and "crisis.war" in [k for _, k, _ in out[g.boat.id]] for g in (cable, mast))
    assert told(cable)[0] - t0 < 60
    held[deep] = (40.0, 3.0)                    # flytkabeln: staben sänder om
    run(120)
    assert len(told(deep)) == 1 and deep.knowledge.at_war()[0] and "crisis.war" in [k for _, k, _ in out[deep.boat.id]]


# ---------------------------------------------------------------------- mitt i något annat
def _outbreak(world, theatre):
    if world.epoch.phase != CRISIS:
        world.epoch.phase, world.epoch.days_w = CRISIS, world.epoch.base_s + world.time
    world.epoch._begin(world, theatre, WAR, [], "atlanten")


def test_the_war_ends_a_practice_duel():
    from test_ovningstorpeder import _drill, _run
    from sim.stations.passage import PassageStation
    sea, games, th, heard = _drill()
    for g in games:                             # den hemliga ordern är läst
        g.station(PassageStation).orders_t = None
    _outbreak(sea.world, th)
    _run(games, 60)
    for g, out in zip(games, heard):            # på 60 m: övningen är inställd hos staben, men inget avslöjar varför
        assert not g.knowledge.at_war()[0] and not any("KRIG" in r.data.get("text", "") for r in out)
        g.boat.state.depth = g.boat.state.ordered_depth = 40.0
    _run(games, 60)
    for g, out in zip(games, heard):
        texts = [r.data.get("text", "") for r in out if r.type == "radio.message"]
        new = [x for x in texts if "KRIG" in x or "INSTÄLLD" in x]
        assert CAUSES["atlanten"].staff in new[0] and "ÖVNINGEN ÄR INSTÄLLD" in new[1], texts
        assert "övningsduell" not in g.knowledge.order_tasks


def test_the_war_reaches_a_pair_with_a_shared_mission():
    from test_samarbete import _on, _run
    from sim.samarbete import GUARD
    sea, live, th, p = _on(GUARD)
    _outbreak(sea.world, th)
    for g in live:
        g.boat.state.depth = g.boat.state.ordered_depth = 40.0
        g.boat.state.speed = g.boat.state.ordered_speed = 3.0
    _run(live, 60)
    assert all(g.knowledge.at_war()[0] for g in live)


def test_a_boat_that_rests_or_comes_later_reads_it_in_the_order():
    """Vilan, och en båt på väg mellan två hav: ordern vid inträdet har läget, så den behöver inget telegram för att veta det."""
    sea, games, th = _sea("clyde", seed=5)
    sea.rest(2)
    _outbreak(sea.world, th)
    for _ in range(40):
        for g in games[:2]:
            g.tick()
    sea.wake(2, fresh=True)
    from sim.events import Boarded
    games[2].bus.publish(Boarded(games[2].now))
    assert "KRIG" in games[2].secret_order
    for _ in range(120):
        for g in games:
            g.tick()
    assert games[2].knowledge.at_war()[0]


def test_the_pass_hears_it_at_once_whatever_the_depth():
    from passet import pass_game
    g = pass_game("giuk", 1, "ut", phase=CRISIS)
    th = g.scenario.theatre
    _outbreak(g.world, th)
    (m,) = th.urgent(g.world, g.boat, False)
    assert CAUSES["atlanten"].staff in m.text and m.flags["war"]


def test_every_word_has_english():
    from sim import en
    from sim.epok import PHASE_TEXT
    import re
    rows = [PHASE_TEXT[WAR].format(why=f"{c.staff} ", area="NORSKA HAVET") for c in CAUSES.values()] + [w.staff for w in WARNINGS.values()]
    for text in (*rows, *(b.sv for b in BROADCASTS), *(c.report for c in CAUSES.values())):
        got = en.tr(text)
        assert got != text and not re.search("[ÅÄÖåäö]", got), (text, got)
