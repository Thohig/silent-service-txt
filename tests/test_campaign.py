"""Krigsskådeplatsen i världen (`sim/campaign.py`) och världspatrullen (`scenario/varld.py`), M3."""
import random

import pytest

from sim.campaign import WorldTheatre
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario


def _game(seed: int = 1) -> Game:
    return Game(build_scenario("karibien", random.Random(seed)), seed=seed)


def _run(g: Game, seconds: int, yes: bool = False) -> None:
    """Spela `seconds` s; `yes`: ja 20 s efter varje förslag (ja-boten)."""
    due: list[int] = []
    if yes:
        g.bus.subscribe(ReportDelivered, lambda e: e.report.kind == "suggest" and due.append(g.now + 20))
    for _ in range(seconds):
        if g.over:
            break
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")


def _telegrams(g: Game) -> list[str]:
    from sim.stations.radio.station import RadioStation
    return g.station(RadioStation).delivered


def _moves(g: Game) -> list:
    th = g.scenario.theatre
    return [(t.n, t.kind, t.t_spawn, round(t.targets[0].state.x, 6) if t.t_spawn == 0 else None)
            for t in th.tasks]


def test_the_world_patrol_is_open_ended_and_starts_with_traffic_on_its_routes():
    g = _game(1)
    th = g.scenario.theatre
    assert isinstance(th, WorldTheatre) and g.world.open_ended and g.world.size_nm == 60.0
    assert "patrull" in g.knowledge.order_tasks and g.scenario.known_positions == []
    # det som avgick före start är redan på väg: något rör sig i området från början (alla frön)
    for seed in range(6):
        assert build_scenario("karibien", random.Random(seed)).theatre.tasks, f"frö {seed}"


def test_the_boat_does_not_start_next_to_the_enemy():
    from sim.geo import distance
    from sim.scenario.varld import START_CLEAR_NM
    for seed in range(12):
        sc = build_scenario("karibien", random.Random(seed))
        o = sc.world.boats[0].state
        assert all(distance(o.x, o.y, v.state.x, v.state.y) >= START_CLEAR_NM
                   for v in sc.world.enemy_ships if v.kind != "submarine"), f"frö {seed}"   # jaktubåten (3.12)


def test_every_departure_in_the_calendar_sails_however_wide_its_start():
    """En ny avgång går alltid, också när sidledsspridningen lägger starten utanför `OUT_NM` (förut föll den bort);
    bara det som var på väg när området började och redan gått ut är borta."""
    from sim.area import KARIBIEN, Event
    g = _game(1)
    th, w = g.scenario.theatre, g.world
    for seed in range(200):
        r = KARIBIEN.routes[seed % len(KARIBIEN.routes)]
        n = len(th.tasks)
        th._depart(w, Event(w.time, r.kind, r.name, random.Random(seed).random()), r)
        assert len(th.tasks) == n + 1, f"avgång {seed} på {r.name}"
    r = KARIBIEN.routes[0]
    n = len(th.tasks)
    th._depart(w, Event(w.time - 12 * 3600, r.kind, r.name, 0.5), r)      # för länge sedan: förbi och ute
    assert len(th.tasks) == n


def test_what_moves_follows_the_calendar_not_the_boat():
    """Samma frö med båten i ett annat hörn: samma konvojer, samma tider och samma startlägen."""
    a, b = _game(2), _game(2)
    b.boat.state.x, b.boat.state.y = 3.0, 57.0
    _run(a, 6 * 3600)
    _run(b, 6 * 3600)
    assert _moves(a) == _moves(b) and len(_moves(a)) >= 3


def test_the_staff_gives_what_the_boat_can_reach_and_numbers_it_for_the_boat():
    """Inom fyra timmar ger staben båten något ur havet (de flesta frön), numrerat 1 för båten."""
    given_in = 0
    for seed in (1, 2, 3):
        g = _game(seed)
        th = g.scenario.theatre
        _run(g, 4 * 3600, yes=True)
        a = th.assignment(g.boat)
        given = [t for t in th.tasks if t.n in a.given]
        if not given:
            continue
        given_in += 1
        assert all(t in th.tasks for t in given)                # ur det som rör sig, inget nytt för båten
        tasks = [m for m in _telegrams(g) if "UPPGIFT" in m]
        assert not tasks or "UPPGIFT 1." in tasks[0]
    assert given_in >= 2, "staben gav sällan någon uppgift fast konvojer går genom området"


def test_what_has_left_the_area_is_taken_out_of_the_world():
    g = _game(3)
    th = g.scenario.theatre
    _run(g, 12 * 3600)
    gone = [t for t in th.tasks if t.result == "borta"]
    assert gone and any(t.removed for t in gone)
    for t in gone:
        if t.removed:
            assert not any(v in g.world.contacts for v in t.vessels)


@pytest.mark.slow
def test_the_boat_is_recalled_when_its_torpedoes_are_nearly_out():
    """Torpederna nästan slut för båten: staben kallar hem den vid nästa tillfälle, och ordern blir ut."""
    g = _game(4)
    th = g.scenario.theatre
    th._torpedoes[g.boat.id] = [f"T{i}" for i in range(13)]
    _run(g, 6 * 3600, yes=True)
    a = th.assignment(g.boat)
    assert a.recall_queued and a.recalled and a.task is None
    assert "ut" in g.knowledge.order_tasks and g.recalled()
    assert any("PATRULLEN ÄR SLUT" in m for m in _telegrams(g))


# ------------------------------------------------------------------ beredskapen (3.3)
def test_readiness_rises_with_signs_of_us_and_halves_with_time():
    from sim.area import (READINESS_HALF_LIFE_S, READINESS_MAX, READINESS_QUIET_HALF_LIFE_S, READINESS_QUIET_S, RISE,
                          Readiness)
    r = Readiness()
    assert r.at(0) == 0.0
    r.rise(100, "pejlad")
    assert r.at(100) == RISE["pejlad"]
    assert abs(r.at(100 + READINESS_QUIET_S) - RISE["pejlad"] * 0.5 ** (READINESS_QUIET_S / READINESS_HALF_LIFE_S)) < 1e-9
    # efter de lugna timmarna fortare (2026-12-20): halveras på READINESS_QUIET_HALF_LIFE_S
    q = r.at(100 + READINESS_QUIET_S)
    assert abs(r.at(100 + READINESS_QUIET_S + READINESS_QUIET_HALF_LIFE_S) - q / 2) < 1e-9
    assert r.at(100 + 12 * 3600) < 0.05
    r.rise(200, "sänkt", 10)
    assert r.at(200) == READINESS_MAX and [w for _, w, _ in r.log] == ["pejlad", "sänkt"]


def test_more_destroyers_patrol_when_readiness_is_high_and_they_go_home_when_it_falls():
    from sim.campaign import PATROL_BASE, PATROL_MAX
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 600)
    assert len([p for p in th.patrols if not p.leaving]) == PATROL_BASE
    th.readiness.rise(g.now, "sänkt", 5)
    _run(g, 3600)
    active = [p for p in th.patrols if not p.leaving]
    assert len(active) == PATROL_MAX and all(p.vessels[0] in g.world.contacts for p in active)
    th.readiness.level = 0.0
    _run(g, 3600)
    assert len([p for p in th.patrols if not p.leaving]) < PATROL_MAX


def test_the_staff_tells_the_boat_when_readiness_changes_never_the_number():
    from sim.campaign import Notice
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 60)
    th.readiness.rise(g.now, "sänkt", 2)
    _run(g, 20)
    a = th.assignment(g.boat)
    notes = [i for i in a.queue if isinstance(i, Notice)]
    assert len(notes) == 1 and "ÖKAD UBÅTSJAKTVERKSAMHET" in notes[0].text
    assert not any(ch.isdigit() for ch in notes[0].text)
    assert any("ÖKAD" in m.text for m in th.pending(g.world, g.boat))
    th.readiness.level = 0.0
    _run(g, 20)
    notes = [i for i in a.queue if isinstance(i, Notice)]
    assert len(notes) == 1 and "MINSKAT" in notes[0].text      # det äldre som inte sänts är ersatt


def test_the_aircraft_comes_back_sooner_when_readiness_is_high():
    from sim.campaign import AIR_GAP_S
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 20)
    th.air.current, th.air.next_t = None, g.now + 10 * 3600
    th.readiness.rise(g.now, "sänkt", 3)
    _run(g, 20)
    assert th.air.next_t <= g.now + AIR_GAP_S / (1 + 2.5)


def test_a_hunting_group_comes_from_closer_when_readiness_is_high():
    from sim.entities import Emission
    from sim.geo import distance
    from sim.theatre import HUNT_FAR_NM
    g = _game(1)
    th = g.scenario.theatre
    th.readiness.rise(0, "sänkt", 4)
    o = g.boat.state
    g.world.emissions.append(Emission("hf", o.x, o.y, g.boat.id, g.now, duration=60.0))
    th._hunt_consequences(g.world)
    assert th.hunters and g.world.mission["war_df"] == 1
    assert th.readiness.log[-1][1] == "pejlad"
    v = th.hunters[0].vessels[0]
    assert distance(o.x, o.y, v.state.x, v.state.y) < HUNT_FAR_NM[0] - 3.0


# ------------------------------------------------------------------ order och mål per båt (3.4)
def _room(seed: int = 1, boats: int = 2) -> list[Game]:
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    scs = world_patrol_room(random.Random(seed), boats=boats)
    sea = Sea(scs[0].world)
    return [Game(sc, seed=seed, sea=sea) for sc in scs]


def _run_all(games: list[Game], seconds: int) -> None:
    for _ in range(seconds):
        for g in games:
            if not g.over:
                g.tick()


@pytest.mark.slow
def test_eight_boats_start_in_one_area_with_names_of_their_own():
    """Lastmätningen (M3.6) kör upp till 8 båtar: alla får namn, ingen börjar nära fienden."""
    from sim.geo import distance
    games = _room(1, boats=8)
    assert len({g.scenario.boat_name for g in games}) == 8
    w = games[0].world
    for g in games:
        b = g.boat.state
        enemy = min((distance(b.x, b.y, v.state.x, v.state.y) for v in w.enemy_ships if v.kind != "submarine"),
                    default=99)                         # jaktubåten (3.12) räknas inte i starten
        assert enemy >= 10
    _run_all(games, 600)
    assert all(not g.over for g in games)


def test_two_boats_in_one_area_get_their_own_orders():
    games = _room(1)
    a, b = games
    th = a.scenario.theatre
    assert th is b.scenario.theatre and a.world is b.world and a.boat is not b.boat
    assert a.scenario.boat_name != b.scenario.boat_name
    _run_all(games, 3 * 3600)
    aa, ab = th.assignment(a.boat), th.assignment(b.boat)
    assert aa is not ab and aa.boat_id == a.boat.id and ab.boat_id == b.boat.id
    assert set(th.assignments) == {a.boat.id, b.boat.id}
    for g in games:        # telegrammen numreras per båt
        tasks = [m for m in _telegrams(g) if "UPPGIFT" in m]
        assert not tasks or "UPPGIFT 1." in tasks[0]
    assert aa.n or ab.n, "ingen av båtarna fick en uppgift på tre timmar"
    # samma konvoj till båda: telegrammet säger att en egen båt opererar i området
    t = next(x for x in th.tasks if x.kind != "foto")
    aa.task, ab.task, aa.n, ab.n = t, t, 1, 1
    text = th._text(a.world, a.boat, aa, t).text
    assert "EN EGEN UBÅT OPERERAR I OMRÅDET" in text and "K-1" not in text


def test_the_patrol_ends_for_each_boat_and_the_world_when_all_are_done():
    from sim.goals import PatrolGoal
    games = _room(2)
    a, b = games
    w = a.world
    goal = w.goal(PatrolGoal)
    _run_all(games, 30)
    a.boat.state.x = w.size_nm + 5.0
    assert not goal.check(w) and goal.done == []            # ute men inte hemkallad
    w.mission["recalled_boats"] = [a.boat.id]
    assert not goal.check(w) and goal.done == [a.boat.id] and w.outcome is None
    w.mission["recalled_boats"].append(b.boat.id)
    b.boat.state.y = -5.0
    assert goal.check(w) and w.outcome["outcome"] == "patrol_done"


def test_one_boat_ends_its_patrol_when_recalled_and_out():
    from sim.goals import PatrolGoal
    g = _game(1)
    w = g.world
    _run(g, 30)
    w.mission["recalled_boats"] = [g.boat.id]
    g.boat.state.x = -4.0
    assert w.goal(PatrolGoal).check(w) and w.outcome["outcome"] == "patrol_done"


def test_after_a_decided_task_with_nothing_new_the_order_is_patrol_again():
    from sim.campaign import PATROL, FriendlySub
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 30)
    a = th.assignment(g.boat)
    a.queue = [i for i in a.queue if not isinstance(i, FriendlySub)]     # B-36 i området (3.12): ett eget telegram
    t = th.tasks[0]
    a.task, a.n, a.told_t = t, 1, g.now
    th._resolve_for(g.world, a, "missad")
    assert a.free and a.task is None
    th.tasks.clear()                            # inget att ge vid nästa tillfälle
    a.next_at = g.now
    th._staff(g.world)
    assert a.queue == [PATROL]
    m = th.deliver(g.world, g.boat)[0]
    assert "FORTSÄTT PATRULLERA" in m.text and m.flags["tasks"] == ("patrull",) and not a.free


def test_patrols_listen_in_calm_and_ping_when_readiness_is_up():
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 600)
    assert th.patrols and all(ai.quiet_patrol for p in th.patrols for ai in p.ais)
    th.readiness.rise(g.now, "sänkt", 2)
    _run(g, 600)
    assert all(not ai.quiet_patrol for p in th.patrols if not p.leaving for ai in p.ais)


# ------------------------------------------------------------------ 3.8: staben ger bara det du hinner
def _intel_now(th, g):
    """Underrättelserna staben skulle ge nu, utan att anteckna dem."""
    a = th.assignment(g.boat)
    told = list(a.told_of)
    out = th._intel(g.world, g.boat, a)
    a.told_of = told
    return out


def test_the_staff_chooses_from_its_picture_of_the_boat_not_the_truth():
    """Var båten verkligen är flyttar inte stabens val; det den rapporterat gör det."""
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 30)
    a = th.assignment(g.boat)
    x0, y0 = a.known[:2]                                       # där staben satte båten
    before = (th._choose(g.world, g.boat, a), _intel_now(th, g))
    g.boat.state.x, g.boat.state.y = 2.0, 58.0                  # sanningen: i ett annat hörn
    assert (th._choose(g.world, g.boat, a), _intel_now(th, g)) == before
    assert th._staff_picture(g.world, g.boat, a)[:2] == (x0, y0)
    # en rapport med läget (bestick, σ): staben räknar därifrån, och osäkerheten växer med tiden
    g.world.mission.setdefault("report_truth", []).append(
        {"t": g.now, "boat": g.boat.id, "pos": [10.0, 50.0, 0.5], "own_err_nm": 0.0, "contacts": []})
    x, y, sig = th._staff_picture(g.world, g.boat, a)
    assert (x, y, sig) == (10.0, 50.0, 0.5)
    g.world.time += 3600
    assert th._staff_picture(g.world, g.boat, a)[2] == pytest.approx(0.5 + 4.0)
    # en annan båts rapport rör inte vår
    g.world.mission["report_truth"].append({"t": g.now, "boat": "OWN2", "pos": [1.0, 1.0, 0.1]})
    assert th._staff_picture(g.world, g.boat, a)[:2] == (10.0, 50.0)


def _convoy_task(g):
    """Den konvoj som har längst kvar i området (rutterna går söderut)."""
    th = g.scenario.theatre
    return max((t for t in th.tasks if t.kind != "foto" and t.result is None), key=lambda t: th._plan(t)[1])


def test_reach_is_ahead_on_the_track_not_behind_it():
    """En konvoj går att nå från en punkt framför den på dess bana, inte från en lika nära punkt bakom den
    när den går fortare än båten, och inte efter att den lämnat området."""
    import math
    from sim.campaign import REACH_KN
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 30)
    t = _convoy_task(g)
    mx, my, course, speed = th._plan(t)
    assert speed > REACH_KN
    ux, uy = math.sin(math.radians(course)), math.cos(math.radians(course))
    ahead = (mx + 10 * ux, my + 10 * uy)
    behind = (mx - 10 * ux, my - 10 * uy)
    assert th._reach(g.world, t, ahead, g.now) is not None
    assert th._reach(g.world, t, behind, g.now) is None
    # framför men så långt fram att konvojen hinner ut ur området först
    assert th._reach(g.world, t, (mx + 200 * ux, my + 200 * uy), g.now) is None


# i två delar (tests/tider.py): tillsammans minst tre av fyra spel
@pytest.mark.slow
@pytest.mark.parametrize("seeds, least", (((1, 2), 2), ((3, 4), 1)), ids=("1-2", "3-4"))
def test_what_passes_out_of_reach_comes_as_intelligence_once(seeds, least):
    """Över flera frön: staben säger det som går förbi utom räckhåll (läge, kurs och fart, ingen uppgift), en
    gång per rörelse, och läget hamnar i plottet."""
    with_intel = 0
    for seed in seeds:
        g = _game(seed)
        th = g.scenario.theatre
        _run(g, 6 * 3600, yes=True)                         # ja-boten går upp till sambandstillfällena
        a = th.assignment(g.boat)
        intel = [m for m in _telegrams(g) if "UNDERRÄTTELSE" in m]
        if not intel:
            continue
        with_intel += 1
        assert all("UTOM RÄCKHÅLL FÖR ER" in m and "UPPGIFT" not in m for m in intel)
        assert len(a.told_of) == len(set(a.told_of)) and not set(a.told_of) & set(a.given)
        names = {t.name for t in th.tasks if t.n in a.told_of}
        assert names & set(g.knowledge.waypoints)
        assert "anfall" not in g.knowledge.order_tasks or a.given      # en underrättelse är ingen uppgift
    assert with_intel >= least, "staben sa sällan något om det som går förbi"


def test_a_missed_window_withdraws_a_task_the_boat_can_no_longer_reach():
    from sim.campaign import Intel
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 30)
    a = th.assignment(g.boat)
    t = _convoy_task(g)
    a.queue = []
    a.task, a.n, a.told_t, a.given = t, 1, None, [t.n]          # given, inte mottagen
    a.known = (-200.0, -200.0, 0.0, g.now)                      # staben tror att båten är långt borta
    a.next_at = g.now
    th._staff(g.world)
    assert a.task is None and a.n == 0 and t.n not in a.given
    assert Intel(t.n) in a.queue and t.n in a.told_of


def test_a_task_not_yet_received_is_not_withdrawn_from_the_truth_before_the_window():
    """Staben räknar från sin bild: har konvojen gått förbi båtens sanna läge men inte det staben tror, står
    uppgiften kvar till tillfället (inte vald om och dragen tillbaka var 10:e s, så att inget sändes)."""
    import math
    g = _game(1)
    th = g.scenario.theatre
    _run(g, 30)
    a = th.assignment(g.boat)
    t = _convoy_task(g)
    mx, my, course, _ = th._plan(t)
    ux, uy = math.sin(math.radians(course)), math.cos(math.radians(course))
    a.queue, a.task, a.n, a.told_t, a.given = [], None, 0, None, []
    a.known = (mx + 10 * ux, my + 10 * uy, 0.0, g.now)          # staben: båten ligger framför konvojen
    assert th._reach(g.world, t, a.known[:2], th._window_after(g.now)) is not None
    g.boat.state.x, g.boat.state.y = mx - 40 * ux, my - 40 * uy  # sanningen: långt bakom den
    th.tasks = [t]
    for _ in range(5):                                           # inom förberedelsen: staben prövar var 10:e s
        a.next_at = g.now
        th._staff(g.world)
        assert a.task is t and a.told_t is None and a.n == 1 and a.given == [t.n]
        assert a.queue.count(t) == 1
    a.next_at = g.now + 3600                                     # sista minuten före tillfället: inget nytt val
    th._staff(g.world)
    assert a.task is t and t in a.queue                          # står kvar och sänds när fönstret öppnar
    a.told_t = g.now                                             # mottagen: nu avgörs den mot sanningen
    th._judge_for(g.world, g.boat, a)
    assert a.task is None and a.done[-1]["result"] == "missad"
