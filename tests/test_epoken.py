"""Världens epok (7.8, `sim/epok.py`, `server/omrade.py`): fred, kris och krig efter kalendern eller tippat av spelarna, mot
sabotage (aldrig ett enda skott), slutet, och hur ett hav som är slut börjar om."""
import asyncio
import json
import random
import re
import time
from pathlib import Path

import pytest

from server import omrade
from server.omrade import (BOATS, RESTART_AFTER_S, SEA_ENDING, SEA_OVER, VERSION, WORLD_AREAS, Area, Areas, area_path,
                           build_area, migrate)
from server.spelare import new_key, owner
from sim.area import AREAS, Event
from sim.enemy import DestroyerAI
from sim.epok import (CRISIS, CRISIS_AT, CRISIS_FLOOR, DEFENCE_S, EPOCH_AREAS, INCIDENT_GAP_S, PEACE, WAR, WAR_AT, WAR_LASTS_S, Epoch,
                      next_start, phase_on)
from sim.game import Game
from sim.scenario.varld import PEACE_ORDERS, world_patrol_room
from sim.sea import Sea
from sim.weapons import (MK37, TORPEDO_TYPES, DepthCharge, Torpedo, _step_charges, launch_enemy_torpedo,
                         launch_torpedo)

ROOT = Path(__file__).resolve().parents[1]
SHARP = TORPEDO_TYPES["53-61"]
# kaptenens beslut 2026-12-22 (K1): (dagen, läget då epoken börjar, dygnen i havet)
STARTS = {"clyde": (20, PEACE, 15), "nord3": (24, CRISIS, 12), "karibien": (26, CRISIS, 10), "norska": (27, CRISIS, 9)}


def _sea(key="karibien", boats=3, seed=3):
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=boats, epoch=True)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    return sea, games, scs[0].theatre


def _shoot(world, boat, t=None, n=[0]):
    """Ett skarpt skott ur båten, som redan gått klart."""
    n[0] += 1
    t = world.time if t is None else t
    s = boat.state
    v = Torpedo(f"T9{n[0]}", SHARP, s.x, s.y, 0.0, t)
    v.owner_id = boat.id
    v.done = True
    world.contacts.append(v)
    return v


def _step(world, theatre, at=None):
    if at is not None:
        world.time = at
    world.epoch.step(world, theatre)


def _news(theatre, boat):
    return [getattr(i, "text", "") or "" for i in theatre.assignment(boat).queue]


# ---------------------------------------------------------------------- freden och kalendern
def test_only_the_servers_seas_have_an_epoch():
    assert world_patrol_room(random.Random(1), AREAS["karibien"], boats=2)[0].world.epoch is None
    assert set(EPOCH_AREAS) == set(WORLD_AREAS)
    with pytest.raises(ValueError):
        world_patrol_room(random.Random(1), AREAS["karibien"], boats=1, epoch=True)


@pytest.mark.parametrize("key", WORLD_AREAS)
def test_every_sea_starts_on_its_own_day_and_follows_the_calendar(key):
    day, phase, days = STARTS[key]
    sea, games, th = _sea(key)
    w, ep, order = sea.world, sea.world.epoch, games[0].secret_order
    assert (ep.start, ep.day(0), ep.phase) == (f"{day} OKTOBER 1962", day, phase)
    assert not th.at_war and not games[0].scenario.at_war and w.env.date == (1962, 10, day)
    assert f"DATUM: {day} OKTOBER 1962" in order and f"1. {phase.upper()}." in order
    assert "SJÄLVFÖRSVAR" in order and w.sea_end == ep.at(WAR_AT) + WAR_LASTS_S
    if phase == PEACE:
        _step(w, th, ep.at(CRISIS_AT) - 10)
        assert ep.phase == PEACE
        _step(w, th, ep.at(CRISIS_AT))
        assert all(any("KARANTÄN" in t for t in _news(th, g.boat)) for g in games)
    assert ep.phase == CRISIS and not th.at_war and th.readiness.floor == CRISIS_FLOOR
    _step(w, th, ep.at(WAR_AT) - 10)
    assert ep.phase == CRISIS
    _step(w, th, ep.at(WAR_AT))
    assert ep.phase == WAR and th.at_war and all(any("KRIG MED USA" in t for t in _news(th, g.boat)) for g in games)
    assert all(ai.roe == "lethal" for ai in w.ais if isinstance(ai, DestroyerAI))
    assert [s["boats"] for s in ep.steps] == [[], []]
    assert not any("SKARPA SKOTT" in t for t in _news(th, games[0].boat))       # kalendern, ingen har skjutit
    rows = ep.debrief(games[0].scenario, "epoch_over", w.outcome or {})
    assert [(r["phase"], r["day"], r["clock"]) for r in rows["epoch"]] == [("kris", 22, "19.00"), ("krig", 28, "06.30")]
    assert f"börjar om den {day} oktober, i {phase}" in rows["text"]
    # krigets händelser kommer på samma dagar och klockslag som i krisens kalender (3.13)
    for c in AREAS[key].crisis:
        t = next(t for t, name, _ in ep.due if name == c.name)
        assert (ep.day(t), (ep.adef.start_clock + t) % 86400) == (c.day, c.clock)
    assert w.sea_end == ep.horizon()


@pytest.mark.parametrize("key", [k for k, (_, phase, _) in STARTS.items() if phase == CRISIS])
def test_a_sea_that_starts_in_the_crisis_has_it_from_the_first_second_and_no_old_telegrams(key):
    sea, games, th = _sea(key)
    w, ep, order = sea.world, sea.world.epoch, " ".join(games[0].secret_order.split())
    assert th.readiness.at(0) == CRISIS_FLOOR and w.mission["crisis"][0] == "kris"
    assert "USA SATTE KUBA I KARANTÄN DEN 22 OKTOBER" in order and "LUGNT" not in order
    assert all(len(line) <= 60 for line in games[0].secret_order.splitlines())
    for g in games:
        for _ in range(60):
            g.tick()
    for t in (3600, 12 * 3600):
        _step(w, th, t)
        texts = [m.text for g in games for m in th.pending(w, g.boat)]
        assert not any("KARANTÄN" in x for x in texts), texts
    for i in range(3):
        sea.rest(i)
    sea.wake(1, fresh=True)                                 # den som går in ett halvt dygn senare
    assert "DEN 22 OKTOBER" in " ".join(games[1].secret_order.split())
    assert not any("KARANTÄN" in m.text for m in th.pending(w, games[1].boat))


def test_the_quarantine_line_is_already_there_in_the_caribbean():
    sea, games, th = _sea("karibien")
    line = (24.0, 46.0, 60.0, 46.0)
    assert th.line == line and sea.world.mission["crisis"] == ["kris", "karantänlinjen"] and not sea.world.epoch.due
    ships = [v.state for p in th.pickets for v in p.vessels]
    assert len(ships) == 2 and all(line[0] <= s.x <= line[2] and s.y == line[1] for s in ships)     # på plats
    assert all(ai.roe == "signal" and ai.practice_counts is False for p in th.pickets for ai in p.ais)
    assert "KARANTÄNLINJEN" in games[0].secret_order
    wp = games[0].knowledge.waypoints["blockadlinjen"]
    assert (wp.x, wp.y, wp.sigma0) == (42.0, 46.0, 18.0)
    for key in ("nord3", "norska", "clyde"):
        sea, games, th = _sea(key)
        assert th.line is None and "KARANTÄNLINJEN" not in games[0].secret_order
        assert "blockadlinjen" not in games[0].knowledge.waypoints


def test_a_new_boat_gets_the_line_where_it_is_now():
    from sim.scenario.varld import renewed_boat
    sea, games, th = _sea("karibien")
    w = sea.world
    w.time = 3 * 86400
    th.line = (20.0, 22.0, 60.0, 22.0)                      # flyttad den 29
    _, sc = renewed_boat(games[0].scenario, random.Random(1), 0, old=games[0].boat)
    assert [k for k in sc.known_positions if k[0] == "blockadlinjen"] == [("blockadlinjen", 40.0, 22.0, 20.0, w.time)]


def test_a_boat_nobody_has_had_gets_the_line_where_it_is_when_it_goes_in():
    for seed in (3, 4, 5):
        sea, games, th = _sea("karibien", seed=seed)
        w = sea.world
        for i in range(3):
            sea.rest(i)
        w.time = 29 * 3600                                  # linjen ligger kvar: samma märke, med orderns datum
        sea.wake(1, fresh=True)
        wp = games[1].knowledge.waypoints["blockadlinjen"]
        assert (wp.x, wp.y, wp.t, wp.source) == (42.0, 46.0, w.time, "order")
        for when in ((28, 24000), (28, 30000), (28, 45000), (29, 3600), (29, 46000)):
            _step(w, th, (w.epoch.at(when) // 30 + 1) * 30)
        assert th.line == (20.0, 22.0, 60.0, 22.0)          # flyttad av epokens kalender
        w.time += 3600
        sea.wake(2, fresh=True)
        wp = games[2].knowledge.waypoints["blockadlinjen"]
        assert (wp.x, wp.y, wp.sigma0, wp.t, wp.source) == (40.0, 22.0, 20.0, w.time, "order")


def test_the_start_day_is_the_areas_and_never_in_the_war():
    assert {k: (int(a.date.split()[0]), phase_on(a.date, a.start_clock)) for k, a in EPOCH_AREAS.items()} == \
        {k: v[:2] for k, v in STARTS.items()}
    assert next_start("karibien") == ("26 oktober", CRISIS)
    assert phase_on("22 OKTOBER 1962", 19 * 3600 - 1) == PEACE and phase_on("22 OKTOBER 1962", 19 * 3600) == CRISIS
    with pytest.raises(ValueError):
        phase_on("28 OKTOBER 1962", 7 * 3600)


@pytest.mark.parametrize("key", WORLD_AREAS)
def test_the_menu_says_how_the_sea_starts(key, tmp_path):
    from server.omrade import AREA_MENU, FROM_CRISIS, FROM_PEACE, sea_date, sea_day
    day, phase, days = STARTS[key]
    about = AREA_MENU[key][2]
    assert about.endswith((FROM_PEACE if phase == PEACE else FROM_CRISIS).format(day=day))
    r = next(r for r in _status(tmp_path).status()["omraden"] if r["nyckel"] == key)
    assert r["nasta"] == {"datum": f"{day} oktober", "lage": phase} and r["datum"] == f"{day} oktober"
    assert sea_date(key, 0) == f"{day} oktober" and sea_day(key, Epoch.begin(key).horizon() - 1) == days + (key == "clyde")


@pytest.mark.parametrize("key", STARTS)
def test_two_captains_tip_the_sea_to_its_next_phase_from_the_start(key):
    sea, games, th = _sea(key)
    w, ep = sea.world, sea.world.epoch
    _shoot(w, games[0].boat, 10)
    _step(w, th, 10)
    assert ep.phase == STARTS[key][1]                       # ett skott aldrig
    _shoot(w, games[1].boat, 20)
    _step(w, th, 20)
    assert ep.phase == (CRISIS if STARTS[key][1] == PEACE else WAR) and ep.steps[-1]["t"] == 20


def test_the_calendar_in_the_sea_follows_the_date():
    """Månen, ljuset och krigets händelser: tiden från starten till kriget är havets egen."""
    left = {k: Epoch.begin(k).at(WAR_AT) / 3600 for k in STARTS}
    assert left == {"clyde": 7 * 24 + 9, "nord3": 4 * 24 + 4.5, "karibien": 48, "norska": 24}
    for key in STARTS:
        sea, games, th = _sea(key, boats=2)
        assert max(e.t for e in th.calendar.events) > sea.world.epoch.at(WAR_AT)
        assert not any(e.kind == "kris" for e in th.calendar.events)        # krisen är epokens, inte kalenderns


def test_a_sea_saved_with_the_old_start_keeps_its_days():
    """Ett hav sparat i 7.8 började den 20 oktober: det går vidare därifrån, utan omstart och utan hopp i datumet."""
    sea, games, th = _sea("karibien")
    state = json.loads(json.dumps(sea.to_state()))
    (raw,) = [o["s"] for o in state["objects"] if o["c"] == "sim.epok:Epoch"]
    del raw["start"]
    raw |= {"phase": PEACE, "phase_t": 0}
    ep = Sea.from_state(state).world.epoch
    assert (ep.start, ep.day(0), ep.adef.date, ep.phase) == ("20 OKTOBER 1962", 20, "20 OKTOBER 1962", PEACE)
    assert ep.at(WAR_AT) == 8 * 86400


@pytest.mark.parametrize("key", WORLD_AREAS)
def test_a_war_tipped_early_keeps_the_calendars_order_and_distances(key):
    for hour in (1, 7, 9, 14, 19, 23):
        sea, _, th = _sea(key, boats=2)
        w, ep = sea.world, sea.world.epoch
        now = w.time = max(1, ep.at((max(21, ep.day(0)), hour * 3600)))
        ep._begin(w, th, WAR, [])
        cal = sorted((c.day * 86400 + c.clock, c.name) for c in ep.events(WAR))
        assert [n for _, n, _ in ep.due] == [n for _, n in cal], hour
        assert {t - c for (t, _, _), (c, _) in zip(ep.due, cal)} == {ep.due[0][0] - cal[0][0]}
        assert now <= ep.due[0][0] < now + 86400 + 24 * 3600
        assert (ep.adef.start_clock + ep.due[0][0]) % 86400 == cal[0][0] % 86400      # samma klockslag


def test_a_destroyer_holding_b36_down_when_the_war_comes_gets_the_wars_orders_afterwards():
    from sim.foxtrot import FoxtrotAI
    from sim.subpatrol import HoldDown
    sea, games, th = _sea()
    w, ep = sea.world, sea.world.epoch
    for _ in range(30):                                     # patrullerna går in
        for g in games:
            g.tick()
    dd = next(ai for g in th.patrols for ai in g.ais if isinstance(ai, DestroyerAI))
    b36 = next((ai for ai in w.ais if isinstance(ai, FoxtrotAI)), None)
    if b36 is None:
        sp = next(p for p in AREAS["karibien"].subs if p.kind == "foxtrot")
        b36 = th.subs.enter(w, Event(w.time, "ubåt", sp.name, 0.5, stay_s=20 * 3600), sp)
    w.time = 1000
    th.subs.holds.append(HoldDown(b36, dd, dd.roe, 2000, (30.0, 30.0)))
    ep._begin(w, th, WAR, [])
    assert dd.roe == "signal"                               # B-36 får fortfarande bara signalladdningar
    w.time = 2000
    th.subs._holds(w, [], None)
    assert not th.subs.holds and dd.roe == "lethal"


def test_the_quarantine_line_is_drawn_in_the_crisis_and_the_blockade_in_the_war():
    sea, games, th = _sea()
    w, ep = sea.world, Epoch("karibien")                    # som i 7.8: havet började den 20 oktober
    w.epoch, th.line, th.pickets, w.mission["crisis"] = ep, None, [], []
    _step(w, th, ep.at(CRISIS_AT))
    _step(w, th, ep.at((24, 10 * 3600)))
    assert th.line is not None and w.mission["crisis"] == ["kris", "karantänlinjen"]
    assert any("KARANTÄNLINJEN" in m.text and "{" not in m.text for m in th.pending(w, games[0].boat))


# ---------------------------------------------------------------------- mot sabotage
def test_one_shot_or_one_sinking_never_tips_it():
    sea, games, th = _sea("clyde")
    w, ep, a = sea.world, sea.world.epoch, games[0].boat
    w.time = 1000
    for _ in range(4):
        _shoot(w, a)                                        # en salva är en händelse
    w.mission.setdefault("sunk_by", {})["X1"] = a.id        # och det den sänker
    _step(w, th)
    assert ep.phase == PEACE and len(ep.incidents) == 1 and (ep.incidents[0].shots, ep.incidents[0].sunk) == (4, 1)
    _shoot(w, a, 1000 + INCIDENT_GAP_S + 10)
    _step(w, th, 1000 + INCIDENT_GAP_S + 10)
    assert ep.phase == PEACE and len(ep.incidents) == 2


def test_two_captains_tip_it_and_the_telegram_and_the_debrief_say_so():
    sea, games, th = _sea("clyde")
    w, ep, (a, b, c) = sea.world, sea.world.epoch, [g.boat for g in games]
    ep.captains |= {a.id: "K1", b.id: "K1", c.id: "K2"}
    w.time = 1000
    _shoot(w, a), _shoot(w, b)
    _step(w, th)
    assert ep.phase == PEACE                                # två båtar, samma kapten
    _shoot(w, c)
    _step(w, th)
    assert ep.phase == CRISIS and set(ep.steps[0]["boats"]) == {a.id, b.id, c.id}
    assert all(any("SKARPA SKOTT HAR FALLIT" in t for t in _news(th, g.boat)) for g in games)
    assert not any("B-59" in t or "B-130" in t for g in games for t in _news(th, g.boat))
    _step(w, th, 1500)
    assert ep.phase == CRISIS                               # det som tippade krisen räknas inte en gång till
    _shoot(w, a, 4000), _shoot(w, c, 4000)
    _step(w, th, 4000)
    assert ep.phase == WAR and th.at_war and w.sea_end == 4000 + WAR_LASTS_S
    (kris, krig) = ep.debrief(games[1].scenario, "patrol_end", {})["epoch"]
    assert (kris["phase"], kris["boats"], kris["shots"], kris["day"]) == ("kris", ["B-59", "B-130", "B-4"], 3, 20)
    assert (krig["phase"], krig["boats"]) == ("krig", ["B-59", "B-4"])
    from ui.widgets import epoch_rows
    rows = epoch_rows([kris, krig])
    assert rows[1][0] == "Kriget kom" and "utlöst av B-59 och B-4 (skarpa skott: 2, sänkta fartyg: 0)" in rows[1][1]


def test_a_chain_of_three_from_one_captain_tips_it_but_not_spread_over_days():
    for gap, phase in ((INCIDENT_GAP_S + 60, CRISIS), (13 * 3600, PEACE)):
        sea, games, th = _sea("clyde")
        w, ep, a = sea.world, sea.world.epoch, games[0].boat
        for i in range(3):
            _shoot(w, a, 1000 + i * gap)
            _step(w, th, 1000 + i * gap)
        assert ep.phase == phase, gap


def test_the_shooter_in_peace_is_called_home_and_the_others_go_on():
    sea, games, th = _sea()
    w, a, b = sea.world, games[0].boat, games[1].boat
    v = _shoot(w, a, 0)
    v.done = False
    _step(w, th, 100)
    w._check_outcome()
    assert a.id not in w.boat_outcomes                      # torpeden går än: sänker den något gäller det
    v.done = True
    w._check_outcome()
    assert w.boat_outcomes[a.id]["outcome"] == "peace_shot" and b.id not in w.boat_outcomes and w.outcome is None
    text = w.epoch.debrief(games[0].scenario, "peace_shot", {})["text"]
    assert "B-59" in text and "hem" in text


def test_self_defence_is_allowed_but_still_counts_towards_the_chain():
    sea, games, th = _sea("clyde")
    w, ep, a, b = sea.world, sea.world.epoch, games[0].boat, games[1].boat
    w.time = 1000
    ep.hit(a.id, 900)
    _shoot(w, a)
    ship = next(v for v in w.contacts if v.side == "enemy")
    ship.sunk, w.mission["sunk_by"] = True, {ship.id: a.id}
    _step(w, th)
    w.time = 2000
    w._check_outcome()
    assert not ep.peace_shots and not w.boat_outcomes       # varken peace_shot eller peace_broken
    _shoot(w, b, 2000)
    _step(w, th, 2000)
    assert ep.phase == CRISIS and set(ep.peace_shots) == {b.id}
    _shoot(w, a, 900 + DEFENCE_S + 10)
    _step(w, th, 900 + DEFENCE_S + 10)
    assert a.id in ep.peace_shots


def test_a_sharp_charge_or_torpedo_near_is_an_attack_and_a_practice_charge_is_not():
    sea, games, _ = _sea()
    w, ep, a, b = sea.world, sea.world.epoch, games[0].boat, games[1].boat
    a.state.x, a.state.y, b.state.x, b.state.y = 10.0, 10.0, 50.0, 50.0
    for practice in (True, False):
        w.charges = [DepthCharge(10.02, 10.0, 60.0, practice, "D1", depth=59.0)]
        _step_charges(w, 1)
        assert (a.id in ep.attacked) is not practice
    assert b.id not in ep.attacked
    foe = next(v for v in w.contacts if v.side == "enemy")
    foe.state.x, foe.state.y = 48.0, 50.0
    launch_enemy_torpedo(w, foe, MK37, 90.0, 60.0)
    assert b.id in ep.attacked


def test_a_real_shot_from_the_tube_is_seen_as_the_boats():
    sea, games, th = _sea()
    w, a = sea.world, games[1].boat
    w.time = 500
    launch_torpedo(w, SHARP, 0.0, boat=a)
    launch_torpedo(w, TORPEDO_TYPES["övning"], 0.0, boat=games[0].boat)      # övningstorpeden är inget skarpt skott
    _step(w, th, 510)
    assert list(w.epoch.peace_shots) == [a.id] and len(w.epoch.incidents) == 1


def test_in_war_shots_are_no_crime():
    sea, games, th = _sea()
    w, ep, a = sea.world, sea.world.epoch, games[0].boat
    _step(w, th, ep.at(WAR_AT))
    _shoot(w, a)
    ship = next(v for v in w.contacts if v.side == "enemy")
    ship.sunk, w.mission["sunk_by"] = True, {ship.id: a.id}
    _step(w, th, w.time + 200)
    w._check_outcome()
    assert not ep.peace_shots and w.boat_outcomes.get(a.id, {}).get("outcome") not in ("peace_shot", "peace_broken")


# ---------------------------------------------------------------------- slutet
def test_a_nuclear_shot_ends_the_epoch_for_everyone_and_says_who():
    sea, games, th = _sea()
    w, a = sea.world, games[0].boat
    w.mission |= {"nuclear_used": True, "nuclear_t": 100, "nuclear_by": a.id}
    w.time = 200
    w._check_outcome()
    assert w.outcome["outcome"] == "nuclear" and w.outcome["by"] == a.id
    assert [g.outcome_key() for g in games] == ["nuclear", "nuclear_other", "nuclear_other"]
    texts = [w.epoch.debrief(g.scenario, g.outcome_key(), w.outcome)["text"] for g in games]
    assert all("B-59 har avfyrat en kärnladdning" in t and "börjar om den 26 oktober, i kris" in t for t in texts)


def test_a_nuclear_shot_near_a_neutral_ship_is_still_the_nuclear_ending():
    from sim.weapons import _detonate
    sea, games, th = _sea()
    w, a = sea.world, games[0].boat
    ship = w.neutral_ships[0]
    w.time = 100
    t = Torpedo("T1", TORPEDO_TYPES["T-5"], ship.state.x + 0.5, ship.state.y, 0.0, 60)
    t.owner_id = a.id
    w.contacts.append(t)
    _detonate(w, t, None)
    assert ship.sunk and w.mission["sunk_by"][ship.id] == a.id
    for w.time in range(100, 160):
        w._check_outcome()
    assert w.outcome["outcome"] == "nuclear" and w.outcome["by"] == a.id
    assert [g.outcome_key() for g in games] == ["nuclear", "nuclear_other", "nuclear_other"]


def test_a_neutral_sunk_by_nobody_does_not_hide_the_nuclear_shot():
    sea, games, _ = _sea()
    w = sea.world
    w.neutral_ships[0].sunk = True                          # ingen av båtarna sänkte det
    w.mission |= {"nuclear_used": True, "nuclear_t": 100, "nuclear_by": games[1].boat.id}
    for w.time in range(100, 160):
        w._check_outcome()
    assert w.outcome["outcome"] == "nuclear" and w.outcome["by"] == games[1].boat.id


def test_the_epoch_ends_a_week_after_the_war():
    sea, games, th = _sea()
    w = sea.world
    w.time = w.sea_end
    w._check_outcome()
    assert w.outcome["outcome"] == "epoch_over" and not w.boat_outcomes
    assert "en vecka" in w.epoch.debrief(games[1].scenario, "epoch_over", w.outcome)["text"]


# ---------------------------------------------------------------------- den som går in senare
@pytest.mark.parametrize("key", WORLD_AREAS)
def test_the_order_follows_the_epoch_when_a_boat_comes_in(key):
    sea, games, th = _sea(key)
    w, ep = sea.world, sea.world.epoch
    for i in range(3):
        sea.rest(i)
    if ep.phase == PEACE:
        _step(w, th, ep.at(CRISIS_AT) + 3600)
    else:
        w.time = 3600
    sea.wake(1, fresh=True)
    order = games[1].secret_order
    assert ("1. KRIS. USA HAR UTLYST" if key == "clyde" else "1. KRIS. USA SATTE KUBA") in order
    assert f"DATUM: {max(22, STARTS[key][0])} OKTOBER" in order and "B-130" in order
    assert "LUGNT" not in order and "K-114" not in order and "SJÄLVFÖRSVAR" in order and not games[1].scenario.at_war
    _step(w, th, ep.at((31, 23 * 3600)))
    _step(w, th, ep.at((32, 12 * 3600)))
    sea.wake(2, fresh=True)
    g = games[2]
    assert "1. KRIG" in g.secret_order and "DATUM: 1 NOVEMBER 1962" in g.secret_order and "SJÄLVFÖRSVAR" not in g.secret_order
    assert g.scenario.at_war and g.scenario.start_day == STARTS[key][0]
    from sim.stations.radio import RadioStation
    assert g.station(RadioStation).hq.at_war
    assert all(len(line) <= 60 for line in g.secret_order.splitlines())


def test_the_peace_orders_can_become_the_crisis_and_the_war():
    from sim.scenario.varld import HOLD_FIRE, IN_PEACE
    for text in PEACE_ORDERS.values():
        assert text.count(IN_PEACE) == 1 and text.count(HOLD_FIRE) == 1


def test_the_epoch_is_saved_and_goes_on():
    sea, games, th = _sea()
    w, ep = sea.world, sea.world.epoch
    ep.captains[games[0].boat.id] = "K1"
    w.time = 1000
    _shoot(w, games[0].boat), _shoot(w, games[1].boat)
    _step(w, th)
    back = Sea.from_state(json.loads(json.dumps(sea.to_state()))).world
    assert back.epoch == ep and back.epoch.phase == WAR and back.spawners[0].adef is EPOCH_AREAS["karibien"]


# ---------------------------------------------------------------------- servern
def _area(tmp_path, seed=3, key="karibien"):
    return Area(key, area_path(tmp_path, key), seed=seed, now=0.0)


def _boat(a, c):
    return a.room.games[a.conns[c].n].boat


def _status(root):
    async def nothing(*_):
        pass
    return Areas(root, nothing)


def _rows(root, slag, key="karibien"):
    p = root / "logg" / f"{key}.jsonl"
    return [r for r in map(json.loads, p.read_text().splitlines()) if r["slag"] == slag]


def test_a_captain_who_stays_is_sent_to_the_menu_after_fifteen_minutes(tmp_path):
    a = _area(tmp_path)
    key = new_key()
    a.enter(1, key)
    a.frame(1.0)
    a.room.games[0].world.end("epoch_over")
    a.frame(2.0)
    assert a.ended_t is not None and a.epoch == 1 and list(a.conns) == [1]
    s = a.summary()
    assert s["over"] and s["omstart_t"] == a.ended_t + RESTART_AFTER_S and s["forra"]["skal"] == "krigsslut"
    a.ended_t = time.time() - RESTART_AFTER_S + 5
    assert (1, "e", SEA_OVER) not in a.frame(3.0) and a.epoch == 1
    a.ended_t = time.time() - RESTART_AFTER_S
    assert (1, "e", SEA_OVER) in a.frame(4.0)
    w = a.room.games[0].world
    assert a.epoch == 2 and not a.conns and w.outcome is None and w.epoch.phase == CRISIS and w.epoch.start == "26 OKTOBER 1962" and a.room.seed != 3
    assert a.last["skal"] == "krigsslut" and a.last["epok"] == 1 and a.ended_t is None and not a.captains
    hello = json.loads(a.enter(2, key)[0][2])["hello"]
    assert hello["epoch"] == 2 and hello["epoch_end"] == "krigsslut" and hello["new_boat"]


def test_with_nobody_left_the_world_starts_over_at_the_next_entry(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    a.room.games[0].world.end("nuclear", by="OWN")
    a.frame(1.0)
    (_, kind, why), = a.enter(2, new_key())                 # en annan får vänta medan kaptenen läser
    assert kind == "e" and why == SEA_ENDING.format(n=15)
    a.leave(1)
    hello = json.loads(next(t for c, k, t in a.enter(3, new_key()) if k == "o"))["hello"]
    assert hello["epoch"] == 2 and a.last["skal"] == "karnladdning"
    (row,) = _rows(tmp_path, "epok")
    assert row["skal"] == "karnladdning" and row["epok"] == 2 and row["datum"] == "26 oktober"


def test_the_menu_gets_the_time_and_how_the_last_epoch_ended(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    a.room.games[0].world.end("nuclear", by="OWN")
    a.frame(1.0)
    areas = _status(tmp_path)

    class Open:
        aboard = conns = {1}
        done = type("D", (), {"is_set": staticmethod(lambda: False)})
    areas.open["karibien"] = Open()
    r = next(r for r in areas.status()["omraden"] if r["nyckel"] == "karibien")
    assert r["borjar_om"] == "havet" and r["borjar_om_kl"] == int(a.ended_t + RESTART_AFTER_S)
    assert r["forra"] == {"epok": 1, "skal": "karnladdning", "datum": "26 oktober"}
    areas.open.clear()                                      # ingen kvar: genast vid nästa inträde, inget klockslag
    r = next(r for r in areas.status()["omraden"] if r["nyckel"] == "karibien")
    assert "borjar_om_kl" not in r


def test_the_same_address_is_one_captain_and_the_hash_is_never_saved(tmp_path):
    a = _area(tmp_path)
    keys, addr = [new_key() for _ in range(3)], "ab" * 16
    for c, (k, ad) in enumerate(zip(keys, (addr, addr, "cd" * 16)), start=1):
        a.enter(c, k, addr=ad)
    ep = a.room.games[0].world.epoch
    assert [a.captains[owner(k)] for k in keys] == ["K1", "K1", "K2"] and sorted(ep.captains.values()) == ["K1", "K1", "K2"]
    assert addr not in json.dumps(a.to_state())
    assert [r[4] for r in a.room.journal if r[3] == "kapten"] == ["K1", "K1", "K2"]


def test_the_log_says_who_tipped_it_and_the_shooters_wait(tmp_path):
    a = _area(tmp_path, key="clyde")
    keys = [new_key(), new_key()]
    for c, k in enumerate(keys, start=1):
        a.enter(c, k)
    w = a.room.games[0].world
    boats = [_boat(a, c) for c in (1, 2)]
    w.time = 50
    for i, b in enumerate(boats, start=1):
        v = _shoot(w, b)
        v.id = f"T{i}"
    w.mission["torpedoes_fired"] = 2
    a.watch.poll()
    w.time = 150
    w.epoch.step(w, a.room.games[0].scenario.theatre)
    w._check_outcome()
    a.watch.poll()
    (kris,) = _rows(tmp_path, "kris", "clyde")
    assert kris["steg"] == "kris" and [t["spelare"] for t in kris["tippad"]] == [owner(k)[:16] for k in keys]
    assert {r["skal"] for r in _rows(tmp_path, "hemkallad", "clyde")} == {"skott_i_fred"}
    assert sorted(a.recalled) == sorted(owner(k) for k in keys)
    a.watch.poll()
    assert len(a.recalled) == 2 and not any(k in (tmp_path / "logg" / "clyde.jsonl").read_text() for k in keys)


def test_leaving_the_boat_after_the_shot_does_not_save_the_shooter(tmp_path):
    a = _area(tmp_path)
    key = new_key()
    a.enter(1, key)
    w = a.room.games[0].world
    _shoot(w, _boat(a, 1)).id = "T1"
    w.mission["torpedoes_fired"] = 1
    a.watch.poll()
    w.time = 10
    w.epoch.step(w, a.room.games[0].scenario.theatre)
    a.leave(1, grace=False)
    a.give_up(owner(key))
    a.watch.poll()
    assert a.recalled == [owner(key)]


def _shot_and_gone(tmp_path, step):
    """En ensam kapten skjuter skarpt i fred och loggar ut; området sparas och stänger."""
    a = _area(tmp_path)
    key = new_key()
    a.enter(1, key)
    w = a.room.games[0].world
    w.time = 50
    v = _shoot(w, _boat(a, 1))
    v.id, v.done, w.mission["torpedoes_fired"] = "T1", False, 1
    if step:
        w.epoch.step(w, a.room.games[0].scenario.theatre)
    a.leave(1)
    a.save()
    return key


@pytest.mark.parametrize("step", (True, False))
def test_the_shooter_is_called_home_when_he_leaves_the_boat_after_the_area_closed(tmp_path, step):
    key = _shot_and_gone(tmp_path, step)                    # step False: skådeplatsen hann inte räkna skottet
    b = _area(tmp_path)
    b.give_up(owner(key))
    b.watch.poll()
    assert b.recalled == [owner(key)]                       # en gång: två är en spärr
    (row,) = _rows(tmp_path, "hemkallad")
    assert row["skal"] == "skott_i_fred" and row["spelare"] == owner(key)[:16]
    assert [json.loads(t) for _, k, t in b.recalls() if k == "h"] == [{"spelare": owner(key)}] and not b.recalled


def test_the_shooter_is_called_home_when_his_place_goes_to_another(tmp_path):
    key = _shot_and_gone(tmp_path, True)
    b = _area(tmp_path)
    b._evict(b.owners.index(owner(key)))
    b.watch.poll()
    assert b.recalled == [owner(key)]


def _own_boat_hit(tmp_path, war=True):
    """Två kaptener i krig: den ene torpederar den andres båt. Träffen är nyss: `OwnBoatSunk` väntar 45 s."""
    a = _area(tmp_path)
    keys = [new_key(), new_key()]
    for c, k in enumerate(keys, start=1):
        a.enter(c, k)
    w = a.room.games[0].world
    if war:
        w.epoch.phase = WAR
    else:
        w.epoch = None                                      # ett hav från före 7.8
    shooter, victim = _boat(a, 1), _boat(a, 2)
    w.time = 50
    _shoot(w, shooter).id = "T1"
    w.mission["torpedoes_fired"] = 1
    a.watch.poll()
    w.mission["boats_torpedoed"] = {victim.id: [shooter.id, 50]}
    return a, keys, w


@pytest.mark.parametrize("war", (True, False))
@pytest.mark.parametrize("reopened", (False, True))
def test_who_sank_an_own_boat_and_leaves_within_45_s_is_called_home(tmp_path, war, reopened):
    a, keys, w = _own_boat_hit(tmp_path, war)
    a.leave(1, grace=False)
    if reopened:                                            # området stängde emellan: `_owners` är tomt
        a.leave(2, grace=False)
        a.save()
        a = _area(tmp_path)
    a.give_up(owner(keys[0]))
    a.watch.poll()
    w = a.room.games[0].world
    w.time += 100
    w._check_outcome()
    a.watch.poll()
    assert a.recalled == [owner(keys[0])]                   # en gång, och aldrig offret
    (row,) = _rows(tmp_path, "hemkallad")
    assert row["skal"] == "egen_bat" and row["spelare"] == owner(keys[0])[:16]


@pytest.mark.parametrize("war", (True, False))
@pytest.mark.parametrize("reopened", (None, "before", "after"))
def test_who_leaves_while_the_torpedo_runs_is_called_home_when_it_hits(tmp_path, war, reopened):
    """`reopened`: området stängde medan torpeden gick, innan han lämnade båten eller efter."""
    def reopen(a):
        a.leave(2, grace=False)
        a.save()
        return _area(tmp_path)

    a, keys, w = _own_boat_hit(tmp_path, war)
    hit = w.mission.pop("boats_torpedoed")
    next(c for c in w.contacts if c.id == "T1").done = False    # den går ännu
    a.leave(1, grace=False)
    if reopened == "before":
        a = reopen(a)
    a.give_up(owner(keys[0]))
    a.watch.poll()
    if reopened == "after":
        a = reopen(reopen(a))                                   # två gånger: ägaren följer med också då
    a.watch.poll()
    assert not a.recalled
    w = a.room.games[0].world
    w.mission["boats_torpedoed"] = hit
    a.watch.poll()
    a.watch.poll()
    assert a.recalled == [owner(keys[0])]
    (row,) = _rows(tmp_path, "hemkallad")
    assert row["skal"] == "egen_bat" and row["spelare"] == owner(keys[0])[:16]
    next(c for c in w.contacts if c.id == "T1").done = True     # klar: filen glömmer honom
    assert a._head()["skyttar"] == {}


def test_a_file_without_the_shooters_opens_and_one_with_a_wrong_form_does_not(tmp_path):
    a = _area(tmp_path)
    state = json.loads(json.dumps(a.to_state()))
    with pytest.raises(ValueError, match="skyttar"):
        migrate({**state, "skyttar": {"OWN": {"bat": 0, "spelare": None}}})
    del state["skyttar"]
    assert migrate(state)["version"] == VERSION


def test_the_place_of_who_sank_an_own_boat_goes_to_another(tmp_path):
    a, keys, _ = _own_boat_hit(tmp_path)
    a.leave(1, grace=False)
    a._evict(a.owners.index(owner(keys[0])))
    a.watch.poll()
    assert a.recalled == [owner(keys[0])]


def test_leaving_the_boat_without_a_shot_calls_nobody_home(tmp_path):
    a = _area(tmp_path)
    key = new_key()
    a.enter(1, key)
    a.leave(1)
    a.give_up(owner(key))
    a.watch.poll()
    assert not a.recalled


@pytest.mark.slow
def test_the_lobby_hears_of_the_shooter_from_a_closed_area(tmp_path):
    """Processen öppnas, svarar och stänger: hemkallelsen hinner till lobbyn före svaret."""
    key, got = _shot_and_gone(tmp_path, True), []

    async def go():
        async def nothing(*_):
            pass
        areas = Areas(tmp_path, nothing, recalled=got.append)
        await areas.give_up("karibien", owner(key))
        assert got == [owner(key)] and not areas.open
    asyncio.run(go())


def test_a_new_key_from_the_same_net_is_the_same_captain_after_the_area_closed(tmp_path):
    from server.granser import Guard
    guard, keys = Guard(b"s" * 32), [new_key() for _ in range(3)]
    nets = ("n1", "n1", "n2")
    for c, (k, net) in enumerate(zip(keys, nets), start=1):     # området öppnas på nytt för var och en
        guard.player(net, owner(k), net)
        a = _area(tmp_path)
        a.enter(c, k, addr=net, same=guard.same(owner(k)))
        a.leave(c)
        a.save()
    assert [a.captains[owner(k)] for k in keys] == ["K1", "K1", "K2"]
    text = json.dumps(a._head())
    assert '"n1"' not in text and '"n2"' not in text


def test_the_lobby_sends_the_keys_from_the_same_net_to_the_area(tmp_path):
    from server.app import Server
    from server.omrade import AreaProcess
    s, keys, sent = Server(data=tmp_path), [new_key(), new_key()], []
    for k in keys:
        s.guard.player("n1", owner(k), "n1")
    p = AreaProcess("karibien", area_path(tmp_path, "karibien"), 1, None, same=s.areas.same)
    p._send = sent.append
    p.enter(1, keys[1], "n1")
    assert sent[0]["samma"] == [owner(keys[0])]


def test_a_sea_from_before_the_epoch_plays_to_its_end(tmp_path):
    a = _area(tmp_path)
    state = json.loads(json.dumps(a.to_state()))
    for k in ("forra", "kaptener", "start"):
        del state[k]
    state["version"] = 7
    new = migrate(state)
    assert new["version"] == VERSION and new["forra"] is None and new["kaptener"] == {}


def test_the_client_goes_to_the_menu_on_the_new_answers():
    src = (ROOT / "web/client/src/anslutning.ts").read_text()
    final = re.findall(r'"([^"]+)"', src[src.index("const SLUTGILTIGA"):src.index("];", src.index("const SLUTGILTIGA"))])
    for text in (SEA_OVER, SEA_ENDING.format(n=3)):
        assert any(text.startswith(p) for p in final), text


@pytest.mark.slow
def test_a_day_in_the_epoch_runs_through_the_crisis():
    scs = build_area("karibien", random.Random(5))
    assert len(scs) == BOATS and scs[0].world.epoch is not None
    sea = Sea(scs[0].world)
    g = [Game(sc, seed=5, sea=sea) for sc in scs][0]
    for n in range(BOATS):
        sea.rest(n)
    sea.wake(0, fresh=True)
    while g.now < 12 * 3600 and not g.over:
        g.tick()
        if g.now % 30 == 0 and g.active_suggestion():
            g.command("ja")
    assert g.world.epoch.phase == CRISIS and (g.over is False or g.outcome_key() != "lost"), g.outcome_key()


def test_omrade_constants():
    assert RESTART_AFTER_S == 15 * 60 and omrade.ENDS == {"epoch_over": "krigsslut", "nuclear": "karnladdning"}
