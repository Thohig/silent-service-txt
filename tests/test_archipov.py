"""Archipov-ögonblicket (B1): zampoliten tar upp frågan om kärnladdningen när fienden hållit oss nere länge med
övningsladdningar och Moskva tigit, bara ur kunskapen, högst en gång; och följderna i världens epok."""
import json
import random

import pytest

from sim.epok import CRISIS, CRISIS_W, DEFENCE_S, SIGNALLED_S, WAR
from sim.events import ChargeHeard, HuntSigns, NuclearOrderRead, ReportDelivered
from sim.game import Game
from sim.knowledge import HUNT_JOIN_S, Knowledge
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.stations.council import NuclearCouncil
from sim.stations.radio import RadioStation
from sim.war import DROP_RECENT_S, HELD_DROPS, HELD_S, SILENT_S, assess, held_down, starpom_vote, zampolit_vote
from tests.test_epoken import _sea, _shoot, _step

NOW = 100_000


def _hunted(now=NOW, long=HELD_S, drops=HELD_DROPS, real=0, last=0):
    """Kunskapen efter en jakt på `long` sekunder: tecken varje minut, och fällningarna sist."""
    k = Knowledge()
    k._on_nuclear_order(NuclearOrderRead(0, "order_only", False, "order"))
    for t in range(now - long, now + 1, 60):
        k._on_hunt(HuntSigns(t, "pings"))
    for i in range(drops + real):
        t = now - last - 90 * (drops + real - 1 - i)
        k._on_charge(ChargeHeard(t, i >= drops, Quality.GOD, True, "sonar"))
    return k


# ---------------------------------------------------------------------- läget ur kunskapen
def test_held_down_only_when_everything_holds():
    silent = NOW - SILENT_S
    h = held_down(_hunted(), NOW, silent)
    assert h is not None and (h.hunt_s, h.drops, h.silent_s) == (HELD_S, HELD_DROPS, SILENT_S)
    assert held_down(_hunted(long=HELD_S - 60), NOW, silent) is None            # inte länge nog
    assert held_down(_hunted(drops=HELD_DROPS - 1), NOW, silent) is None        # för få fällningar
    assert held_down(_hunted(last=DROP_RECENT_S + 60), NOW, silent) is None     # de har slutat fälla
    assert held_down(_hunted(real=1), NOW, silent) is None                      # skarpt: ett annat råd
    assert held_down(_hunted(), NOW, silent + 60) is None                       # Moskva hördes nyss
    assert held_down(_hunted(), NOW, None) is None                              # det vet ingen
    assert held_down(_hunted(), NOW + HUNT_JOIN_S, silent) is None              # de har tappat oss


@pytest.mark.parametrize("nuclear, war", [("authorized", False), ("order_only", True), ("forbidden", True)])
def test_never_in_war_or_when_moscow_has_answered(nuclear, war):
    k = _hunted()
    k._on_nuclear_order(NuclearOrderRead(NOW - 60, nuclear, war, "telegram 7"))
    assert held_down(k, NOW, NOW - SILENT_S) is None


def test_a_pause_is_a_new_hunt_and_two_stations_hear_one_drop():
    k = Knowledge()
    k._on_hunt(HuntSigns(0, "pings"))
    k._on_hunt(HuntSigns(HUNT_JOIN_S, "pings"))
    assert len(k.hunts) == 1
    k._on_charge(ChargeHeard(HUNT_JOIN_S, True, Quality.OSAKER, True, "sonar"))
    k._on_charge(ChargeHeard(HUNT_JOIN_S + 3, False, Quality.SAKER, True, "maskin"))
    assert k.hunts[0].signals == 1 and k.hunts[0].real == 0         # den säkraste bedömningen gäller
    k._on_charge(ChargeHeard(HUNT_JOIN_S + 6, True, Quality.SAKER, False, "sonar"))     # skarpt långt bort: inte mot oss
    assert k.hunts[0].signals == 1 and k.hunts[0].real == 0
    k._on_hunt(HuntSigns(3 * HUNT_JOIN_S, "pings"))
    assert len(k.hunts) == 2


def test_only_charges_at_us_count_as_signals():
    k = Knowledge()
    k._on_hunt(HuntSigns(0, "pings"))
    k._on_charge(ChargeHeard(10, False, Quality.OSAKER, False, "sonar"))        # någon annan, långt bort
    assert k.hunts[0].signals == 0
    k._on_charge(ChargeHeard(12, False, Quality.GOD, False, "maskin"))          # känns i skrovet: mot oss
    assert k.hunts[0].signals == 1


def test_the_votes_zampolit_yes_starpom_no_and_the_ban_still_stops_both():
    a = assess(_hunted(), NOW, True)
    z, s = zampolit_vote(a), starpom_vote(a)
    assert (z.yes, z.why) == (True, "cut_off")
    assert (s.yes, s.why) == (False, "signals")
    k = _hunted()
    k._on_nuclear_order(NuclearOrderRead(NOW - 60, "forbidden", False, "order"))
    a = assess(k, NOW, True)
    assert not zampolit_vote(a).yes and not starpom_vote(a).yes


# ---------------------------------------------------------------------- frågan i spelet
def _game(held=True):
    """Kuba nere på djupet med T-5 ombord, och kunskapen som i `_hunted`."""
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    g.world.spawners.clear()
    g.world.contacts.clear()
    g.world.ais.clear()
    st = g.boat.state
    st.depth = st.ordered_depth = 150.0
    g.tick()
    heard = []
    g.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report))
    if held:
        _hold(g)
    return g, heard


def _hold(g):
    src = _hunted(g.now)
    g.knowledge.hunts, g.knowledge.hunt_t = src.hunts, g.now
    g.station(RadioStation).moscow_t = g.now - SILENT_S


def _run(g, s):
    for _ in range(s):
        g.tick()


def test_zampolit_asks_once_and_starpom_answers_without_any_order():
    g, heard = _game()
    _run(g, 60)
    ours = [r for r in heard if r.type.startswith("council.")]
    assert [r.type for r in ours] == ["council.raised", "council.raised.answer"]
    assert ours[0].alarm and "Moskva har inte hörts" in ours[0].text
    assert "De fäller övningsladdningar. Det är ingen attack" in ours[1].text
    assert all(r.kind != "suggest" for r in ours) and not g.station(NuclearCouncil).armed()
    assert all(r.speech and not any("a" <= c.lower() <= "z" for c in r.speech) for r in ours)
    heard.clear()
    _hold(g)
    _run(g, 60)
    assert not [r for r in heard if r.type.startswith("council.")]          # en gång per patrull


@pytest.mark.parametrize("why", ["held", "t5", "surfaced", "moscow", "command"])
def test_never_otherwise(why, monkeypatch):
    g, heard = _game(held=why != "held")
    if why == "t5":
        tr = g.station(NuclearCouncil)._torpedo_room()
        tr.inventory["T-5"] = 0
        for t in tr.tubes:
            t.load = None if t.load == "T-5" else t.load
    elif why == "surfaced":
        g.boat.state.depth = g.boat.state.ordered_depth = 0.0
    elif why == "moscow":
        g.station(RadioStation).moscow_t = g.now
    elif why == "command":
        monkeypatch.setattr(NuclearCouncil, "_captain_here", lambda self: False)
    _run(g, 60)
    assert g.station(NuclearCouncil).raised_t is None and not [r for r in heard if r.type.startswith("council.")]


@pytest.mark.parametrize("order", ["ytläge", "djup 0", "nödblåsning"])
def test_the_patrol_report_knows_that_we_went_up(order):
    g, heard = _game()
    _run(g, 60)
    assert "council.raised" in [r.type for r in heard] and g.logbook.choice is None
    g.command(order)
    if order == "nödblåsning":                  # en fråga först, sedan upprepad order
        g.tick()
        g.command(order)
    _run(g, 900)
    assert g.boat.surfaced and g.logbook.choice is not None and g.logbook.choice[0] == "up"
    assert "kärnladdningen, och vi gick upp." in " ".join(g._story("patrol_done"))


def test_a_new_depth_is_not_going_up():
    g, _ = _game()
    _run(g, 60)
    g.command("djup 100")
    _run(g, 600)
    assert g.boat.state.depth == 100 and g.logbook.choice is None


def test_the_council_after_the_question_gives_no_key_from_starpom():
    g, heard = _game()
    _run(g, 30)
    g.station(NuclearCouncil)._torpedo_room().tubes[0].load = "T-5"
    g.command("kärnvapenråd")
    _run(g, 90)
    said = [r.type for r in heard]
    assert "council.zampolit" in said and "council.starpom" in said
    assert not g.station(NuclearCouncil).armed()
    assert not [r for r in heard if r.kind == "suggest" and "t-5" in r.text.lower()]


def test_the_question_is_saved_and_an_older_save_gets_the_defaults():
    g, _ = _game()
    _run(g, 30)
    back = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert back.station(NuclearCouncil).raised_t == g.station(NuclearCouncil).raised_t is not None
    assert back.knowledge.hunts == g.knowledge.hunts and back.station(RadioStation).moscow_t is not None
    assert NuclearCouncil.raised_t is None and RadioStation.moscow_t is None


def test_never_again_after_a_passage_and_rest_is_no_silence():
    import dataclasses
    g, heard = _game()
    g.scenario = dataclasses.replace(g.scenario, arrival={"asked": True})
    _run(g, 60)
    assert not [r for r in heard if r.type.startswith("council.")]
    r = g.station(RadioStation)
    silent = g.now - r.moscow_t
    g.world.time += 8 * 3600                                # båten vilade så länge
    g.tick()
    assert g.now - r.moscow_t <= silent + 2


def test_radio_hears_moscow():
    g = Game(build_scenario("jagad", random.Random(1)), seed=1, warm_up=False)
    g.tick()
    r = g.station(RadioStation)
    r.moscow_t = -5000
    r._deliver(10)
    assert r.moscow_t == g.now


# ---------------------------------------------------------------------- följderna i epoken
def _signalled(key="karibien"):
    sea, games, th = _sea(key)
    w = sea.world
    _step(w, th, CRISIS_W)                                  # karantänen: jagarna signalerar
    w.time = CRISIS_W + 50_000
    w.epoch.signalled[games[0].boat.id] = w.time - 60
    return w, games, th


def test_going_up_on_the_signals_calms_the_sea_and_the_others_hear_it():
    w, games, th = _signalled()
    ep, boat = w.epoch, games[0].boat
    th.readiness.level, th.readiness.t = 3.0, w.time
    _shoot(w, games[1].boat)
    _step(w, th)
    w.time += 600
    ep.signalled[boat.id] = w.time - 60
    ep.went_up(w, boat.id)
    _step(w, th)
    assert ep.phase == CRISIS and [c["boat"] for c in ep.calms] == [boat.id]
    assert th.readiness.at(w.time) == pytest.approx(th.readiness.floor)
    news = [getattr(i, "text", "") or "" for i in th.assignment(games[1].boat).queue]
    assert any("GICK UPP TILL YTAN" in t for t in news)
    assert not any("GICK UPP" in (getattr(i, "text", "") or "") for i in th.assignment(boat).queue)
    w.time += 7200                                          # händelsen före räknas inte: ett skott till tippar inte
    _shoot(w, games[2].boat)
    _step(w, th)
    assert ep.phase == CRISIS
    end = ep.debrief(games[0].scenario, "forced", {"boat": boat.id})
    assert end["calms"][0]["day"] >= 23 and "ingen sköt" in end["text"]
    assert "ingen sköt" not in ep.debrief(games[1].scenario, "forced", {"boat": games[1].boat.id}).get("text", "")


@pytest.mark.parametrize("why", ["no_signal", "old", "attacked", "shot", "defence", "war"])
def test_going_up_calms_nothing_otherwise(why):
    w, games, th = _signalled()
    ep, b = w.epoch, games[0].boat
    if why == "no_signal":
        ep.signalled.clear()
    elif why == "old":
        ep.signalled[b.id] = w.time - SIGNALLED_S - 1
    elif why == "attacked":
        ep.hit(b.id, w.time - 60)
    elif why == "shot":
        _shoot(w, b)
        _step(w, th)
    elif why == "defence":                                  # sköt i självförsvar, långt före signalen
        ep.hit(b.id, w.time)
        _shoot(w, b)
        _step(w, th)
        w.time += 2 * DEFENCE_S
        ep.signalled[b.id] = w.time - 60
    else:
        ep.phase = WAR
    ep.went_up(w, b.id)
    assert ep.calms == []


def test_a_shot_at_the_signalling_ships_weighs_double_but_never_tips_alone():
    w, games, th = _signalled()
    ep, b = w.epoch, games[0].boat
    before = th.readiness.at(w.time)
    _shoot(w, b)
    _step(w, th)
    assert ep.incidents[0].weight == 2 and ep.phase == CRISIS
    assert th.readiness.at(w.time) == pytest.approx(before + 1.0, abs=0.05)
    w.time += DEFENCE_S + 1                                 # en ny händelse, samma kapten: två räcker nu
    _shoot(w, b)
    _step(w, th)
    assert ep.phase == WAR


def test_a_new_charge_between_the_shot_and_the_step_changes_nothing():
    w, games, th = _signalled()
    b = games[0].boat
    _shoot(w, b)
    w.time += 8
    w.epoch.signalled[b.id] = w.time - 3                    # föll 5 s efter skottet
    _step(w, th)
    assert w.epoch.incidents[0].weight == 2


def test_a_hit_after_the_calm_belongs_to_the_shot_before_it():
    w, games, th = _signalled()
    ep = w.epoch
    _shoot(w, games[1].boat)
    _step(w, th)
    ep.calms.append({"t": w.time + 10, "boat": games[0].boat.id})
    w.time += 60
    w.mission.setdefault("sunk_by", {})["DD9"] = games[1].boat.id
    _step(w, th)
    assert len(ep.incidents) == 1 and ep.tipping(w.time) == []
    _shoot(w, games[1].boat)                                # ett nytt skott är en ny händelse
    _step(w, th)
    assert len(ep.incidents) == 2


def test_the_epochs_new_fields_have_defaults_in_an_older_save():
    sea, games, th = _sea("clyde")
    state = json.loads(json.dumps(games[0].to_state()))

    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in ("signalled", "calms", "_calmed", "hunts", "raised_t",
                                                                   "moscow_t")}
        return [strip(v) for v in x] if isinstance(x, list) else x
    g = Game.from_state(strip(state))
    assert g.world.epoch.calms == [] and g.world.epoch.signalled == {} and g.knowledge.hunts == []
    assert g.station(NuclearCouncil).raised_t is None and g.station(RadioStation).moscow_t is None
    for _ in range(30):
        g.tick()


