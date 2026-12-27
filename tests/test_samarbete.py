"""De gemensamma uppdragen (KM2, `sim/samarbete.py`, `sim/stations/radio/coop.py`)."""
import json

import pytest
from test_uppdrag import _sea, _telegrams

from sim import medbatar, phrases, samarbete
from sim.epok import CRISIS, PEACE, WAR
from sim.events import ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.ownship import boat_name
from sim.paret import WAIT_S, sail_together
from sim.scenario.varldsupplagg import lay_out
from sim.samarbete import ANSWER_S, APART_NM, AWAY_S, CONVOY, DECOY, DIVERT, EVERY_S, GUARD, REPORT_WAIT_S, SPOT, CoopAsk
from sim.stations.passage import PassageStation
from sim.stations.radio import RadioStation
from sim.theatre import STEP_S
from sim.uppdrag import POST

PHASES = [PEACE, CRISIS, WAR]


def _pair_sea(key="karibien", phase=PEACE, staff=False, seed=1, nm=14.0):
    """Två båtar inne `nm` isär på djupt vatten, utan uppdrag och redo för en fråga."""
    sea, games, th = _sea(key, seed=seed, boats=3, phase=phase, awake=2)
    g, o = games[:2]
    if staff:
        medbatar.mark(sea.world, o.boat.id)
    a = g.boat.state
    spot = next((x, y) for r in range(0, 30) for x, y in [(a.x + nm - r * 0.2, a.y + r), (a.x - nm + r * 0.2, a.y - r), (a.x + r, a.y + nm),
                                                           (a.x - r, a.y - nm)]
                if th._inside(x, y, -3.0) and th._deep(sea.world, x, y, 120.0))
    o.boat.state.x, o.boat.state.y = spot
    for x in (g, o):
        b = th.assignment(x.boat)
        b.task, b.told_t, b.entry, b.stands, b.queue, b.n, b.next_at = None, None, False, False, [], 1, 10**9
        b.known = (x.boat.state.x, x.boat.state.y, 0.3, sea.world.time)
    th.tasks.clear()
    th.setup_t.clear()
    for x in games:                     # den hemliga ordern är läst: staben väntar inte längre (`passage.ORDERS_S`)
        x.station(PassageStation).orders_t = None
    return sea, games, th


def _ask(kind=GUARD, first=1, **kw):
    for s in range(first, first + 12):
        sea, games, th = _pair_sea(seed=s, **kw)
        w, (g, o) = sea.world, games[:2]
        if not th._coop_possible(w, kind, g.boat, th.assignment(g.boat), o.boat, th.assignment(o.boat)):
            continue
        p = samarbete.Pair(1, kind, [g.boat.id, o.boat.id], w.time)
        th.pairs.append(p)
        for x in (g, o):
            if medbatar.is_staff(w, x.boat.id):
                p.said[x.boat.id] = True
            else:
                th.assignment(x.boat).queue.append(CoopAsk(1))
                for m in th.deliver(w, x.boat):
                    x.station(RadioStation).relayed(m)
        return sea, games, th, p
    raise AssertionError(f"ingen {kind} på tolv frön")


def _run(games, s):
    for _ in range(s):
        for g in games:
            if g.sea.games.index(g) not in g.sea.resting and not g.over:
                g.tick()


def _on(kind=GUARD, **kw):
    """Uppdraget i gång: båda har svarat ja, och ordern har kommit på långvåg."""
    for s in range(3):
        sea, games, th, p = _ask(kind, **kw)
        live = [g for g in games[:2]]
        for g in live:
            if not medbatar.is_staff(sea.world, g.boat.id):
                g.command("staben ja")
        _run(live, 25)
        if p.state == "pågår":
            return sea, live, th, p
        kw["nm"] = 12.0 - s
    raise AssertionError(p)


# ------------------------------------------------------------------ frågan
@pytest.mark.parametrize("phase", PHASES)
def test_the_staff_asks_both_and_nobody_gets_a_task_meanwhile(phase):
    sea, games, th = _pair_sea(phase=phase)
    w, (g, o) = sea.world, games[:2]
    a, b = th.assignment(g.boat), th.assignment(o.boat)
    assert th._coop_offer(w, g.boat, a)
    p = th.pairs[0]
    assert a.queue == b.queue == [CoopAsk(p.n)] and a.task is None and b.task is None
    assert p.kind != CONVOY or phase == WAR
    for x in (g, o):
        text = th._text(w, x.boat, th.assignment(x.boat), CoopAsk(p.n)).text
        assert "TILLSAMMANS MED" in text and "STABEN JA ELLER STABEN NEJ" in text and x.boat.id not in text
    # samma båtar frågas inte om igen på en stund, vad de än svarar
    p.state = "slut"
    a.queue, b.queue = [], []
    assert not th._coop_offer(w, g.boat, a)
    w.time += EVERY_S
    th.pairs[0].asked_at -= 1
    assert th._coop_offer(w, g.boat, a) or not th._coop_possible(w, GUARD, g.boat, a, o.boat, b)


def test_never_the_first_order_and_never_without_anyone_else():
    sea, games, th = _pair_sea()
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    a.n = 0
    assert not th._coop_offer(w, g.boat, a)
    a.n = 1
    sea.rest(1)
    assert not th._coop_offer(w, g.boat, a) and not th.pairs


def test_not_with_a_boat_too_far_away():
    sea, games, th = _pair_sea()
    a, b = th.assignment(games[0].boat), th.assignment(games[1].boat)
    b.known = (a.known[0] + APART_NM + 5, a.known[1], 0.3, 0)
    assert not th._coop_offer(sea.world, games[0].boat, a)


def test_both_say_yes_and_the_orders_come_at_once():
    sea, games, th, p = _ask(GUARD)
    heard = [_telegrams(g) for g in games[:2]]
    for g in games[:2]:
        g.command("staben ja")
    _run(games[:2], 25)
    assert p.state == "pågår"
    at = []
    for g, h, o in zip(games, heard, (games[1], games[0])):
        a = th.assignment(g.boat)
        assert a.task.kind == POST and a.told_t is not None and g.knowledge.order_tasks == {"rapport", POST}
        assert any("BEVAKAR DEN ANDRA DELEN AV SPÄRREN" in t and boat_name(o.boat.id) in t for t in h)
        at.append(a.task.at)
    assert 5.0 <= distance(*at[0], *at[1]) <= 10.0


@pytest.mark.parametrize("answer", ["staben nej", None])
def test_a_no_or_silence_gives_both_an_ordinary_task(answer):
    sea, games, th, p = _ask(GUARD)
    live = games[:2]
    live[0].command("staben ja")
    if answer:
        live[1].command(answer)
    _run(live, 25 if answer else ANSWER_S + 40)
    assert p.state == "slut" and sea.world.mission["coop"][-1]["result"] == ("nej" if answer else "inget svar")
    for g in live:
        a = th.assignment(g.boat)
        assert a.task is None or a.told_t is not None and not th._coop_words(sea.world, g.boat, a.task)
        assert g.station(RadioStation)._coop is None
    texts = [e.text for e in live[0].knowledge.telegrams]
    assert any("INGET GEMENSAMT UPPDRAG" in t for t in texts)


def test_yes_to_the_radio_operator_is_the_answer_and_so_is_no():
    for word, yes in (("ja", True), ("nej", False)):
        sea, games, th, p = _ask(GUARD)
        live = games[:2]
        for _ in range(60):
            _run(live, 1)
            if (s := live[0].active_suggestion()) and s[0] == "staben ja om uppdraget":
                live[0].command(word)
                break
        else:
            raise AssertionError("inget förslag")
        _run(live, 12)
        assert p.said.get(live[0].boat.id) is yes


# ------------------------------------------------------------------ konvojen
def test_the_convoy_gives_one_the_attack_and_the_other_the_scouting():
    sea, live, th, p = _on(CONVOY, phase=WAR)
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    a, s = th.assignment(lead.boat), th.assignment(spot.boat)
    assert a.task.kind == "anfall" and lead.knowledge.order_tasks == {"anfall"}
    assert s.task.kind == SPOT and spot.knowledge.order_tasks == {"rapport"}
    assert s.task.targets == a.task.targets and th.mates(lead.boat.id, spot.boat.id)
    # ingen tredje får samma konvoj
    third = th.assignment(sea.games[2].boat)
    assert th._taken(sea.world, a.task, sea.games[2].boat) and third.task is None


@pytest.mark.parametrize("seed", [6, 7])
@pytest.mark.parametrize("hours", [0, 3])
def test_the_boat_the_staff_has_lost_never_gets_the_convoy_of_the_calendar(seed, hours):
    """UT6: den som låg längst fram i konvojens väg fick anfallet, också när läget staben hade på den var tre timmar gammalt."""
    got = []
    for flip in (False, True):
        sea, games, th = _pair_sea(phase=WAR, seed=seed, nm=10.0)
        w, (g, o) = sea.world, games[:2][::-1] if flip else games[:2]
        if (t := lay_out(th, w, g.boat, "konvoj")) is None:
            continue
        t.setup, t.boat = "", None
        s = o.boat.state
        th.assignment(o.boat).known = (s.x, s.y, 0.3, w.time - hours * 3600)
        p = samarbete.Pair(1, CONVOY, [g.boat.id, o.boat.id], w.time)
        th.pairs.append(p)
        if not th._coop_begin(w, p, g.boat, o.boat):
            continue
        got.append(th.assignment(o.boat).task.kind == "anfall")
    assert got and (any(got) if not hours else not any(got))


def _report(w, th, g, ids, what="KONVOJ", kind="full", pos=None):
    from sim.dispatch import SentReport
    s = g.boat.state
    r = SentReport(w.time, kind, pos or (s.x, s.y, 0.3))
    w.mission.setdefault("reports", []).append(r)
    w.mission.setdefault("report_truth", []).append({"t": w.time, "boat": g.boat.id, "pos": list(r.position), "contacts": [{"id": i} for i in ids]})
    g.station(RadioStation).sent.append(r)
    return r


def test_the_scouts_report_reaches_the_attacker_at_once_on_his_own_convoy():
    from sim.campaign import FriendReport
    sea, live, th, p = _on(CONVOY, phase=WAR)
    w = sea.world
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    a = th.assignment(lead.boat)
    got = _telegrams(lead)
    v = a.task.targets[0].state
    a.queue.append(FriendReport(spot.boat.id, w.time, "KONVOJ", v.x, v.y, 210.0, 12.0))
    _run(live, 12)
    assert any(boat_name(spot.boat.id) in t and "RAPPORTERAR" in t for t in got) and not a.queue
    wp = lead.knowledge.waypoints[a.task.name]
    assert distance(wp.x, wp.y, v.x, v.y) < 0.5 and wp.motion == (210.0, 12.0)
    # och spanarens del är gjord när rapporten bär ett av fartygen
    _report(w, th, spot, [a.task.targets[0].id])
    _run(live, 12)
    assert th._coop_result(p, spot.boat.id) == "rapporterad" and p.state == "pågår"


def test_the_target_is_gone_before_the_scout_found_it():
    sea, live, th, p = _on(CONVOY, phase=WAR)
    spot = next(g for g in live if g.boat.id == p.boats[1])
    for v in th.assignment(spot.boat).task.targets:
        v.sunk = True
    _run(live, 700)
    assert th._coop_result(p, spot.boat.id) is None             # ingen har rapporterat det: staben vet det inte än (GU2)
    _report(sea.world, th, next(g for g in live if g.boat.id == p.boats[0]), [])
    _run(live, 25)
    assert th._coop_result(p, spot.boat.id) == "genomförd" and p.state == "slut"
    assert sea.world.mission["coop"][-1]["result"] == "löst"


def test_a_staff_boat_scouts_and_never_attacks():
    sea, live, th, p = _on(CONVOY, phase=WAR, staff=True)
    w, (g, o) = sea.world, live
    assert p.boats == [g.boat.id, o.boat.id]
    assert th.assignment(g.boat).task.kind == "anfall" and th.assignment(o.boat).task.kind == SPOT
    assert not medbatar.weapons_free(th, w, o.boat.id)
    assert any("UNDER STABENS BEFÄL SPANAR" in t.text for t in g.knowledge.telegrams)
    # spelarens uppgift tar inte tillbaka hennes: undantaget från "aldrig samma mål åt två"
    medbatar.give_way(th, w, th.assignment(g.boat))
    assert th.assignment(o.boat).task is not None


# ------------------------------------------------------------------ avledningen
def test_the_diversion_reports_from_its_place_and_is_done():
    sea, live, th, p = _on(DIVERT, phase=WAR)
    w = sea.world
    lead, decoy = (next(g for g in live if g.boat.id == b) for b in p.boats)
    a, d = th.assignment(lead.boat), th.assignment(decoy.boat)
    assert a.task.kind in ("spaning", "foto") and d.task.kind == DECOY and decoy.knowledge.order_tasks == {"rapport", DECOY}
    assert distance(*d.task.at, *th._plan(a.task)[:2]) >= 8.0
    _report(w, th, decoy, [], kind="short", pos=(*d.task.at, 0.3))
    _run(live, 12)
    assert th._coop_result(p, decoy.boat.id) is None            # den korta räcker inte
    _report(w, th, decoy, [], pos=(*d.task.at, 0.3))
    _run(live, 12)
    assert th._coop_result(p, decoy.boat.id) == "genomförd"


def test_no_diversion_for_nobody():
    """Den som skulle dra nytta av den lämnar: avledaren får veta det och har inget kvar att göra."""
    sea, live, th, p = _on(DIVERT, phase=WAR)
    lead, decoy = (next(g for g in live if g.boat.id == b) for b in p.boats)
    th._resolve_for(sea.world, th.assignment(lead.boat), "inställd")
    _run(live, 25)
    assert th._coop_result(p, decoy.boat.id) == "inställd" and p.state == "slut"
    assert decoy.knowledge.order_tasks == {"patrull"}
    assert any("AVLEDNINGEN BEHÖVS INTE" in t.text for t in decoy.knowledge.telegrams)


# ------------------------------------------------------------------ den ena går bort
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
@pytest.mark.parametrize("how", ["loggar ut", "hemkallad", "sänkt"])
def test_the_one_who_stays_is_told_and_can_finish_alone(kind, how):
    sea, live, th, p = _on(kind, phase=WAR)
    w = sea.world
    stay, gone = live
    n = sea.games.index(gone)
    a = th.assignment(stay.boat)
    task = a.task
    if how == "loggar ut":
        sea.rest(n)
    elif how == "hemkallad":
        th._recalled(w, gone.boat, th.assignment(gone.boat))
    else:
        gone.boat.sunk = True
    _run(live, 25 if how == "hemkallad" else AWAY_S + 40)          # en sänkt båt har för staben bara tystnat (GU2)
    told = [t.text for t in stay.knowledge.telegrams if "INTE LÄNGRE MED" in t.text]
    assert len(told) == 1 and "NI HAR DEN ENSAM" in told[0] and boat_name(gone.boat.id) in told[0]
    assert a.task is task and a.told_t is not None and p.told_alone == [stay.boat.id]
    # han kan klara det själv
    if a.task.kind == "anfall":
        a.task.targets[0].sunk = True
        w.mission["last_sink_t"] = w.time - 3600
    else:
        _report(w, th, stay, [task.targets[0].id if task.targets else "X"], pos=(*(task.at or stay.boat.state and (stay.boat.state.x, stay.boat.state.y)), 0.3))
        if task.kind == POST:                   # det säger radion själv när rapporten från posten är sänd
            w.mission.setdefault("posts_done", []).append({"boat": stay.boat.id, "t": w.time, "task": POST, "sent": True})
    th._judge_for(w, stay.boat, a)
    assert th._coop_result(p, stay.boat.id) in ("sänkt", "rapporterad")
    _run(live, 12)
    assert w.mission["coop"][-1]["result"] == "löst" or p.boats[0] != stay.boat.id


def test_back_within_a_quarter_nothing_is_said():
    sea, live, th, p = _on(GUARD)
    stay, gone = live
    n = sea.games.index(gone)
    sea.rest(n)
    _run([stay], AWAY_S - 120)
    sea.wake(n)
    _run(live, 600)
    assert not p.told_alone and p.state == "pågår"


def _done_first(seed, kind=GUARD):
    """Den enas del är löst, och kamraten har sin kvar."""
    sea, live, th, p = _on(kind, phase=WAR if kind == CONVOY else PEACE, first=seed)
    w = sea.world
    if kind == GUARD:
        done, other = live
        w.mission.setdefault("posts_done", []).append({"boat": done.boat.id, "t": w.time, "task": POST, "sent": True})
    else:
        other, done = (next(g for g in live if g.boat.id == b) for b in p.boats)
        _report(w, th, done, [th.assignment(done.boat).task.targets[0].id])
    _run(live, 25)
    assert th.assignment(done.boat).task is None and th.assignment(other.boat).task is not None and p.state == "pågår"
    return sea, th, p, done, other


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
def test_the_one_who_is_done_gets_a_new_order_when_the_mate_logs_out_with_his_part_left(kind, seed):
    """GU1: uppdraget stod kvar som pågående, och staben gav honom inget så länge kamraten vilade."""
    sea, th, p, done, other = _done_first(seed, kind)
    a, n = th.assignment(done.boat), len(done.knowledge.telegrams)
    sea.rest(sea.games.index(other))
    a.next_at = sea.world.time + AWAY_S - 60            # ett sambandstillfälle innan kvarten gått: han kan komma tillbaka
    _run([done], AWAY_S - 40)
    assert p.state == "pågår" and a.task is None
    a.next_at = sea.world.time + 60
    _run([done], 90)
    assert p.state == "slut" and a.task is not None and th._pair_of(done.boat.id) is None
    th.deliver(sea.world, done.boat)
    assert a.told_t is not None
    # inget om den andra kaptenen: han har inget kvar som rör honom
    assert not any(boat_name(other.boat.id) in t.text for t in done.knowledge.telegrams[n:])


def test_the_mate_who_comes_back_within_a_quarter_still_has_the_mission_together():
    sea, th, p, done, other = _done_first(1)
    n = sea.games.index(other)
    sea.rest(n)
    _run([done], AWAY_S - 120)
    sea.wake(n)
    _run([done, other], 300)
    assert p.state == "pågår" and p.away[other.boat.id] == 0


@pytest.mark.parametrize("old", [False, True])
def test_saved_while_the_mate_is_away_the_quarter_goes_on(old):
    """`old`: en sparfil från före GU1, där tiden borta inte räknades för den vars kamrat var klar."""
    sea, th, p, done, other = _done_first(4)
    sea.rest(sea.games.index(other))
    _run([done], AWAY_S - 300)
    assert p.away[other.boat.id] >= AWAY_S - 320
    if old:
        p.away.clear()
    again = Game.from_state(json.loads(json.dumps(done.to_state())))
    th2 = again.station(RadioStation).theatre
    g = next(x for x in again.sea.games if x.boat.id == done.boat.id)
    _run([g], 240)
    assert th2.pairs[0].state == "pågår"
    _run([g], AWAY_S - 200 if old else 100)
    assert th2.pairs[0].state == "slut"


def _slow_mate(seed, kind, staff=False):
    """Den enas del är löst, och kamraten är kvar i spelet med sin."""
    if not staff:
        return _done_first(seed, kind)
    sea, live, th, p = _on(kind, first=seed, staff=True)        # vakten: spelaren är klar, och medbåten dröjer
    done, other = live
    sea.world.mission.setdefault("posts_done", []).append({"boat": done.boat.id, "t": sea.world.time, "task": POST, "sent": True})
    _run(live, 25)
    return sea, th, p, done, other


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("kind,staff", [(GUARD, False), (GUARD, True), (CONVOY, False)])
def test_the_one_who_is_done_waits_forty_minutes_at_most_for_a_slow_mate(kind, staff, seed):
    """GU3: kamraten är kvar i spelet och dröjer med sin del; staben gav den som var klar inget så länge den pågick."""
    sea, th, p, done, other = _slow_mate(seed, kind, staff)
    w, a, o = sea.world, th.assignment(done.boat), th.assignment(other.boat)
    _run([done, other], 25)
    words = [t.text for t in done.knowledge.telegrams if "ER DEL AV DET GEMENSAMMA" in t.text]
    assert len(words) == 1 and "HAR SIN DEL KVAR. FORTSÄTT PATRULLERA" in words[0] and done.knowledge.order_tasks == {"patrull"}
    theirs, n = o.task, len(other.knowledge.telegrams)
    p.part_t[done.boat.id] = w.time - WAIT_S + 120
    a.next_at = w.time + 30                                     # ett sambandstillfälle innan tiden är ute
    _run([done, other], 90)
    assert a.task is None and p.let_go == []
    a.next_at = 10**9                                           # ordern väntar inte på nästa tillfälle
    _run([done, other], 70)
    assert a.told_t is not None and a.task.kind != "anfall" and p.let_go == [done.boat.id]
    assert sum("ER DEL AV DET GEMENSAMMA" in t.text for t in done.knowledge.telegrams) == 1
    # kamraten behåller sin del, och får inget veta
    assert p.state == "pågår" and o.task is theirs and o.told_t is not None and not p.told_alone
    assert not any(boat_name(done.boat.id) in t.text or "UPPGIFT" in t.text for t in other.knowledge.telegrams[n:])
    # … och får den räknad när han löser den, utan att den nya uppgiften rörs
    mine = a.task
    th._resolve_for(w, o, "sänkt" if kind == CONVOY else "genomförd")
    if kind == CONVOY:
        o.done[-1]["result"] = "sänkt"
    _run([done, other], 25)
    assert p.state == "slut" and w.mission["coop"][-1]["result"] == "löst" and th._coop_result(p, other.boat.id) in ("sänkt", "genomförd")
    assert a.task is mine


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
def test_the_new_order_comes_forty_minutes_after_the_own_part(kind, seed):
    """Hela väntan på riktigt, med sambandstillfällen under tiden: inget före de 40 minuterna, en order strax efter."""
    sea, th, p, done, other = _done_first(seed, kind)
    w, a, t0 = sea.world, th.assignment(done.boat), sea.world.time
    for at in range(300, WAIT_S - 60, 300):
        a.next_at = t0 + at
        _run([done, other], t0 + at + 30 - w.time)
        assert a.task is None and p.state == "pågår"
    a.next_at = 10**9
    _run([done, other], t0 + WAIT_S + 60 - w.time)
    assert a.told_t is not None and WAIT_S - 60 <= a.told_t - t0 <= WAIT_S + 60
    assert p.state == "pågår" and th._coop_task(p, other.boat.id) is not None


def test_a_staff_boat_keeps_her_part_when_the_player_gets_his_next_order():
    sea, live, th, p = _on(CONVOY, phase=WAR, staff=True)
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    task = th.assignment(spot.boat).task
    p.let_go.append(lead.boat.id)
    medbatar.give_way(th, sea.world, th.assignment(lead.boat))      # samma konvoj: annars lämnar medbåten sin
    assert th.assignment(spot.boat).task is task


@pytest.mark.parametrize("seed", [1, 4])
def test_the_decoy_waits_the_forty_minutes_and_the_other_keeps_the_target(seed):
    sea, live, th, p = _on(DIVERT, phase=WAR, first=seed)
    lead, decoy = (next(g for g in live if g.boat.id == b) for b in p.boats)
    a, o = th.assignment(decoy.boat), th.assignment(lead.boat)
    th._resolve_for(sea.world, a, "genomförd")
    target = o.task
    _run(live, 300)
    assert a.task is None and p.state == "pågår" and o.task is target           # inte i förtid
    p.part_t[decoy.boat.id] -= WAIT_S
    _run(live, 25)
    assert a.task is not None and a.task.kind not in (DECOY, "anfall") and o.task is target and p.state == "pågår"


@pytest.mark.parametrize("seed", [1, 4])
def test_saved_while_one_of_them_waits_for_the_other(seed):
    sea, th, p, done, other = _done_first(seed)
    _run([done, other], 25)
    p.part_t[done.boat.id] = sea.world.time - WAIT_S + 60
    again = Game.from_state(json.loads(json.dumps(done.to_state())))
    th2 = again.station(RadioStation).theatre
    assert th2.pairs[0] == p
    got = []
    for t, games in ((th, sea.games), (th2, again.sea.games)):
        run = [g for g in games if g.boat.id in p.boats]
        me = next(g for g in run if g.boat.id == done.boat.id)
        _run(run, 90)
        got.append((t.assignment(me.boat).task.kind, [x.text for x in me.knowledge.telegrams], t.pairs[0].let_go))
    assert got[0] == got[1] and got[0][2] == [done.boat.id]


def test_a_save_from_before_the_limit_counts_from_when_it_is_loaded():
    sea, th, p, done, other = _done_first(1)
    data = json.dumps(done.to_state())
    assert '"part_t"' in data
    again = Game.from_state(json.loads(data.replace('"part_t"', '"okant_t"')))
    p2 = again.station(RadioStation).theatre.pairs[0]
    assert p2.part_t == {}
    run = [g for g in again.sea.games if g.boat.id in p.boats]
    _run(run, 25)
    assert again.world.time - p2.part_t[done.boat.id] <= 25 and p2.let_go == [] and p2.state == "pågår"


def test_the_word_about_the_mate_is_taken_back_when_he_is_done_before_it_is_heard(monkeypatch):
    """En djup båt hör det först senare: då har den andra inte sin del kvar."""
    sea, live, th, p = _on(GUARD)
    done, other = live
    a = th.assignment(done.boat)
    monkeypatch.setattr(PassageStation, "_urgent", lambda self: None)
    th._resolve_for(sea.world, a, "genomförd")
    _run(live, 25)
    assert any("HAR SIN DEL KVAR" in getattr(i, "text", "") for i in a.queue)
    th._resolve_for(sea.world, th.assignment(other.boat), "genomförd")
    _run(live, 25)
    assert p.state == "slut" and a.free and not any("HAR SIN DEL KVAR" in getattr(i, "text", "") for i in a.queue)


def test_what_the_scout_sees_on_his_next_mission_is_not_the_convoy():
    """Spanaren har fått en ny uppgift: jagaren han rapporterar då flyttade läget i anfallarens order."""
    from sim.campaign import FriendReport
    sea, th, p, spot, lead = _done_first(1, CONVOY)
    w, a = sea.world, th.assignment(lead.boat)
    item = FriendReport(spot.boat.id, w.time, "JAGARE", 5.0, 5.0, 90.0, 12.0)
    assert a.task.name in repr(th._friend_report_message(w, lead.boat, a, item))
    p.part_t[spot.boat.id] = w.time - WAIT_S
    _run([spot, lead], 25)
    assert th.assignment(spot.boat).task is not None
    assert a.task.name not in repr(th._friend_report_message(w, lead.boat, a, item))


def test_two_who_sail_together_after_one_of_them_was_let_go():
    """Den som fått en ny order har den: det gamla uppdraget blir inte deras."""
    sea, th, p, done, other = _done_first(1)
    p.part_t = {done.boat.id: sea.world.time - WAIT_S}
    _run([done, other], 25)
    task = th.assignment(done.boat).task
    assert task is not None and sail_together(th, sea.world, done.boat.id, other.boat.id) is None
    n = len(done.knowledge.telegrams)
    _run([done, other], 60)
    assert th.companies[-1].missions == [] and th.assignment(done.boat).task is task
    assert not any("ER DEL AV DET GEMENSAMMA" in t.text for t in done.knowledge.telegrams[n:])


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
@pytest.mark.parametrize("how", ["klar", "borta"])
def test_the_forty_minutes_also_hold_when_the_mission_ends_during_the_wait(how, kind, seed):
    """Blev kamraten klar, eller var borta en kvart, strax före gränsen kom ordern först vid nästa sambandstillfälle."""
    sea, th, p, done, other = _done_first(seed, kind)
    w, a, run = sea.world, th.assignment(done.boat), [done, other]
    _run(run, 25)
    a.next_at = 10**9
    p.part_t[done.boat.id] = w.time - WAIT_S + 120
    if how == "klar":
        th._resolve_for(w, th.assignment(other.boat), "genomförd" if kind == GUARD else "missad")
    else:
        sea.rest(sea.games.index(other))
        p.away[other.boat.id] = AWAY_S
        run = [done]
    _run(run, 60)
    assert p.state == "slut" and a.task is None                 # inte i förtid
    again = Game.from_state(json.loads(json.dumps(done.to_state())))        # sparat under resten av väntan
    _run(run, 90)
    assert a.told_t is not None and a.task.kind != "anfall" and p.let_go[-1] == done.boat.id
    th2 = again.station(RadioStation).theatre
    _run([g for g in again.sea.games if g.boat.id in {x.boat.id for x in run}], 90)
    assert th2.assignment(next(g.boat for g in again.sea.games if g.boat.id == done.boat.id)).task.kind == a.task.kind
    # bara en gång: när den är löst väljer staben vid sambandstillfället som annars
    th._resolve_for(w, a, "genomförd")
    _run(run, 60)
    assert a.task is None


@pytest.mark.parametrize("seed", [1, 4])
def test_an_order_at_the_slot_after_the_mission_ended_is_the_only_one(seed):
    sea, th, p, done, other = _done_first(seed)
    w, a = sea.world, th.assignment(done.boat)
    _run([done, other], 25)
    th._resolve_for(w, th.assignment(other.boat), "genomförd")
    a.next_at = w.time + 30
    _run([done, other], 60)
    task, n = a.task, a.n
    assert p.state == "slut" and task is not None and p.let_go == [done.boat.id]
    p.part_t[done.boat.id] = w.time - WAIT_S
    _run([done, other], 60)
    assert a.task is task and a.n == n


def test_the_target_the_captain_confirmed_goes_before_a_quiet_task(monkeypatch):
    """RA2: staben har sagt att svaret avgör hans nästa uppgift, och det gäller också efter de 40 minuterna."""
    sea, th, p, done, other = _done_first(1, CONVOY)
    w, a = sea.world, th.assignment(done.boat)
    want = th._own(w, done.boat, "anfall", [], w.time + 3600, (done.boat.state.x + 5, done.boat.state.y))
    monkeypatch.setattr(th, "_confirmed_task", lambda world, boat, x, report=None: want if boat is done.boat else None)
    monkeypatch.setattr(th, "_order_first", lambda x: None)     # bara valet prövas: telegrammet hör till `test_svaret.py`
    p.part_t[done.boat.id] = w.time - WAIT_S
    th._coop_waited(w, p)
    assert a.task is want


def _lose(sea, g):
    g.boat.sunk = True
    sea.world.end("lost", boat=g.boat.id)


def _heard_since(kind, seed, how, part_done=False):
    """(sekunden, telegrammet) som den som är kvar får efter att den andra gått bort."""
    if part_done:
        sea, th, p, stay, gone = _done_first(seed, kind)
    else:
        sea, live, th, p = _on(kind, phase=WAR if kind == CONVOY else PEACE, first=seed)
        stay, gone = live
    if how == "sänkt":
        _lose(sea, gone)
    else:
        sea.rest(sea.games.index(gone))
    t0, n, out = sea.world.time, len(stay.knowledge.telegrams), []
    for _ in range((AWAY_S + 60) // 10):
        _run([stay, gone], 10)          # havet går bara när alla som är inne har gått sitt steg, också den sänkta tills den lämnat platsen
        out += [(sea.world.time - t0, t.text) for t in stay.knowledge.telegrams[n:]]
        n = len(stay.knowledge.telegrams)
    return out, p, gone


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("kind", [GUARD, CONVOY])
def test_a_loss_is_told_as_when_a_captain_logs_out(kind, seed):
    """GU2: staben sade i samma sekund att den sänkta inte var med längre. Orden och tiden är desamma som när kaptenen loggat ut."""
    (lost, p, gone), (out, *_) = (_heard_since(kind, seed, how) for how in ("sänkt", "loggar ut"))
    assert lost == out and len(p.told_alone) == 1
    told = [(t, x) for t, x in lost if "INTE LÄNGRE MED" in x]
    assert len(told) == 1 and told[0][0] >= AWAY_S and gone.boat.id not in told[0][1]


@pytest.mark.parametrize("seed", [1, 4])
def test_a_loss_after_our_part_is_done_ends_the_mission_after_a_quarter(seed):
    lost, p, gone = _heard_since(GUARD, seed, "sänkt", part_done=True)
    assert p.state == "slut" and p.away[gone.boat.id] >= AWAY_S and not any(boat_name(gone.boat.id) in x for _, x in lost)


@pytest.mark.parametrize("said", [True, False])
def test_lost_while_the_staff_waits_for_the_answers(said):
    """GU2: beskedet att det inte blir något kom i samma sekund som den andra sänktes."""
    sea, games, th, p = _ask(GUARD)
    stay, gone = games[:2]
    if said:
        gone.command("staben ja")
        _run([stay, gone], 15)
        assert p.said == {gone.boat.id: True}
    _lose(sea, gone)
    _run([stay, gone], 300)
    assert p.state == "frågar" and not any("INGET GEMENSAMT" in t.text for t in stay.knowledge.telegrams)
    stay.command("staben ja")
    _run([stay, gone], 60)
    assert p.said[stay.boat.id] and p.state == "frågar"         # den förlorades ja avgör inget: beskedet kommer som när någon tiger
    _run([stay, gone], ANSWER_S - 300)
    assert p.state == "slut" and th.assignment(gone.boat).task is None and sea.world.mission["coop"][-1]["result"] == "inget svar"
    assert any("INGET GEMENSAMT" in t.text for t in stay.knowledge.telegrams)


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("said", [True, False])
def test_damaged_while_the_staff_waits_for_the_answers(said, seed):
    """GU2: hemkallelsen läggs i kön i samma sekund som skrovet skadas, och den andra fick beskedet innan den skadade själv hört den."""
    sea, games, th, p = _ask(GUARD, first=seed)
    stay, hurt = games[:2]
    a = th.assignment(hurt.boat)
    if said:
        hurt.command("staben ja")
    else:
        stay.command("staben ja")
    _run([stay, hurt], 5)
    hurt.boat.sys.hull = 0.3
    _run([stay, hurt], 60)
    if said:
        stay.command("staben ja")
    _run([stay, hurt], 240)
    assert a.recall_queued and not a.recalled and p.state == "frågar"
    assert not any("INGET GEMENSAMT" in t.text for t in stay.knowledge.telegrams)
    th.deliver(sea.world, hurt.boat)                            # nu har han hört den, och då får den andra veta det
    assert a.recalled
    _run([stay, hurt], 25)
    assert p.state == "slut" and a.task is None and any("INGET GEMENSAMT" in t.text for t in stay.knowledge.telegrams)


@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize("seed", [1, 4, 7])
def test_the_attacker_gets_his_next_order_though_the_staff_waits_for_his_report(seed, staff):
    """GU2: uppdraget står kvar för spanarens skull, och anfallarens sambandstillfälle gick förlorat utan ett ord."""
    sea, live, th, p = _on(CONVOY, phase=WAR, first=seed, staff=staff)
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    a, w = th.assignment(lead.boat), sea.world
    for v in a.task.targets:
        v.sunk = True
        w.mission.setdefault("sunk_by", {})[v.id] = lead.boat.id
    th._resolve_for(w, a, "sänkt")
    a.next_at = w.time + 300
    n = len(spot.knowledge.telegrams)
    _run(live, 330)
    assert a.task is not None and a.task.n != p.tasks[lead.boat.id] and th._pair_of(lead.boat.id) is None
    assert p.state == "pågår" and th._coop_task(p, spot.boat.id) is not None        # spanaren har fått veta lika lite som förut
    assert not any("UPPGIFT" in t.text for t in spot.knowledge.telegrams[n:])
    _run(live, REPORT_WAIT_S - 300)
    assert p.state == "slut" and th._coop_result(p, spot.boat.id) == "genomförd" and w.mission["coop"][-1]["result"] == "löst"


@pytest.mark.parametrize("seed", [1, 4, 7])
@pytest.mark.parametrize("report", [True, False])
def test_the_scout_is_let_go_when_the_attack_missed_and_the_staff_knows_it(report, seed):
    """GU2: han letade vidare i upp till fyra timmar, och staben sade genast, ur sanningen, att den andra inte var med längre."""
    sea, live, th, p = _on(CONVOY, phase=WAR, first=seed)
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    n = len(spot.knowledge.telegrams)
    th._resolve_for(sea.world, th.assignment(lead.boat), "missad")
    _run(live, REPORT_WAIT_S - 60)
    assert th.assignment(spot.boat).task is not None and not any("UPPGIFT" in t.text for t in spot.knowledge.telegrams[n:])
    if report:
        _report(sea.world, th, lead, [])
    _run(live, 25 if report else 90)
    new = " ".join(t.text for t in spot.knowledge.telegrams[n:])
    assert th._coop_result(p, spot.boat.id) == "inställd" and p.state == "slut" and spot.knowledge.order_tasks == {"patrull"}
    assert "ER RAPPORT BEHÖVS INTE LÄNGRE" in new and ("LYCKADES INTE" in new) == report and "INTE LÄNGRE MED" not in new


@pytest.mark.parametrize("how", ["sänkt", "missat"])
def test_saved_while_the_staff_does_not_know(how):
    sea, live, th, p = _on(CONVOY, phase=WAR)
    lead, spot = (next(g for g in live if g.boat.id == b) for b in p.boats)
    if how == "sänkt":
        _lose(sea, lead)
    else:
        th._resolve_for(sea.world, th.assignment(lead.boat), "missad")
    _run(live, 600)
    again = Game.from_state(json.loads(json.dumps(spot.to_state())))
    th2 = again.station(RadioStation).theatre
    assert th2.pairs[0] == p and p.state == "pågår"
    ends = []
    for games, x, t in ((sea.games, spot, th), (again.sea.games, next(g for g in again.sea.games if g.boat.id == spot.boat.id), th2)):
        run = [g for g in games if g.boat.id in p.boats]
        n = len(x.knowledge.telegrams)
        _run(run, REPORT_WAIT_S - 560)
        ends.append(([m.text for m in x.knowledge.telegrams[n:]], t.pairs[0].told_alone, t.pairs[0].state))
    assert ends[0] == ends[1] and (ends[0][1] == [spot.boat.id] if how == "sänkt" else ends[0][2] == "slut")


def test_a_new_player_on_the_seat_is_not_in_the_mission():
    """Platsen får en ny båt (`Sea.renew`): den hör inte till uppdraget, och den som är kvar får veta att han är ensam."""
    sea, live, th, p = _on(GUARD)
    stay, gone = live
    a = th.assignment(gone.boat)
    th._resolve_for(sea.world, a, "inställd")
    a.recalled = True
    _run(live, 25)
    assert p.told_alone == [stay.boat.id]


def test_saved_in_the_middle_it_goes_on_the_same():
    sea, live, th, p = _on(CONVOY, phase=WAR)
    state = json.loads(json.dumps(live[0].to_state()))
    again = Game.from_state(state)
    th2 = again.station(RadioStation).theatre
    assert th2.pairs[0] == p
    a, b = th.assignment(sea.games[0].boat).task, th2.assignment(again.sea.games[0].boat).task
    assert (a.kind, a.n) == (b.kind, b.n)
    spot = th2.assignment(next(g.boat for g in again.sea.games if g.boat.id == p.boats[1]))
    lead = th2.assignment(next(g.boat for g in again.sea.games if g.boat.id == p.boats[0]))
    assert spot.task.targets[0] is lead.task.targets[0]             # samma fartyg, inga kopior


# ------------------------------------------------------------------ orden
@pytest.mark.parametrize("typ,d", [
    ("radio.suggest.coop", {"mate": "B-59", "task": "vakten", "clock": "14:11"}),
    ("radio.coop.answer", {"mate": "B-59", "yes": True}), ("radio.coop.answer", {"mate": "B-59", "yes": False}),
    ("radio.coop.late", {"mate": "B-59"}), ("radio.suggest.decoy", {"now": True, "seconds": 34}),
    ("radio.suggest.decoy", {"now": False, "seconds": 34}), ("radio.task_done", {"task": "avledning", "clock": "14:11"})])
def test_the_phrases(typ, d):
    assert phrases.PHRASES[typ](d)
    ru = phrases.RU_PHRASES[typ](d)
    assert ru and not any(ch.isascii() and ch.isalpha() for ch in ru)


@pytest.mark.parametrize("word,yes", [("ja", True), ("nej", False)])
def test_two_questions_at_once_never_mix(word, yes):
    """Granskningens fynd 2: ett svar på förslaget om uppdraget blev en röst om en annan kaptens båt."""
    from sim.stations.radio import RadioStation
    sea, games, th, p = _ask(GUARD)
    g = games[0]
    radio, heard = g.station(RadioStation), []
    g.bus.subscribe(ReportDelivered, lambda e: heard.append(e.report))
    for _ in range(60):
        _run(games[:2], 1)
        if g.active_suggestion() is not None:
            break
    radio.staff_asks("B-75")
    _run(games[:2], 20)
    g.command("staben ja")                                      # vilken? Ingen av dem är besvarad
    _run(games[:2], 5)
    assert radio._staff_ask == "B-75" and radio._vote is None and radio._coop is not None
    assert any(r.type == "radio.refused" and "två svar" in r.text and "B-75" in r.text for r in heard)
    g.command("staben nej om omplaceringen")
    assert radio._vote is False and radio._staff_ask is None and radio._coop is not None
    radio.staff_asks("B-75")
    assert g.active_suggestion()[0] == "staben ja om uppdraget"             # rösten avgjorde inte förslaget
    g.command(word)
    _run(games[:2], 10)
    assert p.said[g.boat.id] is yes and radio._coop is None
    assert radio._staff_ask == "B-75" and radio._vote is None               # ingen röst


def test_the_one_who_is_voted_on_hears_nothing():
    """Den omröstningen gäller frågas inte, och får samma svar som när staben inte frågar om något."""
    from sim.stations.radio import RadioStation
    sea, games, th, p = _ask(GUARD)
    g, o = games[:2]
    g.station(RadioStation)._coop = o.station(RadioStation)._coop = None
    g.station(RadioStation).staff_asks("B-59")
    heard = {x: [] for x in (g, o)}
    for x in (g, o):
        x.bus.subscribe(ReportDelivered, lambda e, x=x: heard[x].append(e.report))
    for text in ("staben ja om omplaceringen", "staben ja om uppdraget", "staben nej"):
        o.command(text)
    _run((g, o), 25)
    said = [r.text for r in heard[o] if r.type == "radio.refused"]
    assert len(said) == 3 and len(set(said)) == 1 and "omplacer" not in said[0]


@pytest.mark.parametrize("seed", [31, 34, 35])
def test_a_yes_to_the_decoy_in_the_norwegian_sea_gives_a_task_together(seed):
    """Granskningens fynd 3: styrkan låg bortom avledarens räckvidd eller gick inte att lägga ut, och två ja gav ett avslag."""
    sea, games, th = _pair_sea("norska", seed=seed)
    w, live = sea.world, games[:2]
    p = samarbete.Pair(1, DIVERT, [x.boat.id for x in live], w.time)
    th.pairs.append(p)
    for x in live:
        th.assignment(x.boat).queue.append(CoopAsk(1))
        p.said[x.boat.id] = True
    assert th._coop_begin(w, p, *(x.boat for x in live)) and p.state == "pågår"
    kinds = {th.assignment(x.boat).task.kind for x in live}
    assert DECOY in kinds or kinds == {POST} and p.kind == GUARD and p.instead_of == DIVERT
    if p.kind == GUARD:
        text = th._text(w, live[0].boat, th.assignment(live[0].boat), th.assignment(live[0].boat).task).text
        assert "AVLEDNINGEN GÅR INTE NU." in text and "BEVAKAR DEN ANDRA DELEN" in text


def test_the_force_is_gone_when_the_decoy_becomes_the_watch():
    """Granskningens fynd 4: styrkan som lades ut åt avledningen låg kvar i havet utan att någon hade den."""
    seen = 0
    for seed in range(61, 69):
        sea, games, th = _pair_sea("norska", phase=WAR, seed=seed, nm=14.0)
        w, (g, o) = sea.world, games[:2]
        a, b = th.assignment(g.boat), th.assignment(o.boat)
        if not th._coop_possible(w, DIVERT, g.boat, a, o.boat, b):
            continue
        p = samarbete.Pair(1, DIVERT, [g.boat.id, o.boat.id], w.time)
        th.pairs.append(p)
        before = list(w.contacts), list(w.ais), list(w.spawners), list(w.mission.get("setups", [])), dict(th.setup_t)
        assert th._coop_begin(w, p, g.boat, o.boat)
        if p.kind != GUARD:
            continue
        seen += 1
        assert (w.contacts, w.ais, w.spawners, w.mission.get("setups", []), th.setup_t) == before
        assert {t.n for t in th.tasks if t.kind == "spaning" and t.boat} == set()
    assert seen


@pytest.mark.parametrize("wait, state", [(120, "pågår"), (ANSWER_S + 60, "slut")])
def test_each_has_the_time_the_telegram_says(wait, state):
    """Fynd 5: den som hörde frågan nio minuter efter den andra har sina egna tio minuter."""
    sea, games, th, p = _ask()
    g, o = games[:2]
    p.heard = {g.boat.id: sea.world.time - 540, o.boat.id: sea.world.time}
    p.asked_at = sea.world.time - 540
    p.said[g.boat.id] = True
    _run((g, o), wait)
    if state == "pågår":
        assert p.state == "frågar"
        o.command("staben ja om uppdraget")
        _run((g, o), 2 * STEP_S)
    assert p.state == state


def test_the_question_is_gone_aboard_when_the_staff_has_ended_it():
    """Fynd 6: den andra sade nej. Vårt förslag dras tillbaka, och ett ja efteråt lovar ingen order."""
    sea, games, th, p = _ask()
    g, o = games[:2]
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    _run((g, o), 30)
    assert g.active_suggestion()[0] == "staben ja om uppdraget"
    o.command("staben nej")
    _run((g, o), 60)
    assert p.state == "slut" and g.station(RadioStation)._coop is None
    assert g.active_suggestion() is None or not g.active_suggestion()[0].startswith("staben")
    g.command("staben ja om uppdraget")
    _run((g, o), ANSWER_S)
    types = [r.type for r in said]
    assert "radio.refused" in types and "radio.coop.answer" not in types and "radio.coop.late" not in types
