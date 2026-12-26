"""Vad en rapport leder till (RA1, RA2: `sim/svaret.py`, `sim/foljder.py`, `sim/stations/radio/confirm.py`)."""
import json
import math
import re
from pathlib import Path

import pytest
from test_norska_uppdrag import _duel, _exercise, _tell
from test_samarbete import _pair_sea
from test_uppdrag import _telegrams

from sim import en, foljder, medbatar, phrases, svaret
from sim.dispatch import ReportedContact, ReportedConvoy, SentReport
from sim.epok import CRISIS, PEACE, WAR
from sim.game import Game
from sim.geo import bearing_to
from sim.goals import report_summary
from sim.overfart import LEGS
from sim.ownship import boat_name
from sim.reports import Quality
from sim.stations.radio import RadioStation
from sim.svaret import ANSWER_S, KEPT_S, SENT_MAX_S, SILENT_S, ConfirmAsk
from sim.theatre import STEP_S
from sim.stations.officer import SIGHTED
from sim.sonar import _CLASS_STAGES
from sim.uppdrag import FOLLOW, LINE, POST

GOD, OSAKER = Quality.GOD, Quality.OSAKER


def _spot(th, w, g, o, nm=5.0):
    """Ett läge nära båda båtarna som ligger i området, med djup nog för en post."""
    a, b = g.boat.state, o.boat.state
    x, y = (a.x + b.x) / 2, (a.y + b.y) / 2
    return next((x + r * math.cos(v), y + r * math.sin(v)) for r in range(0, 9) for v in range(6)
                if th._inside(x + r * math.cos(v), y + r * math.sin(v), -2.0)
                and th._deep(w, x + r * math.cos(v), y + r * math.sin(v), 120.0))


def _contact(w, at, what="transportfartyg, amerikansk", q=GOD, course=90.0, speed=8.0, name="S-3"):
    return ReportedContact(name, what, *at, course, speed, q, w.time)


def _report(th, w, g, contacts=(), convoy=None, events=(), kind="full", read=True, ids=None):
    """Som radion gör när rapporten är sänd; staben läser den vid nästa steg (`read`: genast)."""
    sent = [t for t in w.mission.setdefault("report_truth", []) if t["boat"] == g.boat.id]
    s = g.boat.state
    r = SentReport(w.time, kind, (s.x, s.y, 0.3), tuple(contacts), convoy, events, number=len(sent) + 1)
    w.mission.setdefault("reports", []).append(r)
    w.mission["report_truth"].append({"boat": g.boat.id, "t": w.time, "pos": (s.x, s.y, 0.3), "own_err_nm": 0.0,
                                     "contacts": [{"id": v, "designation": n} for n, v in (ids or {}).items()]})
    g.station(RadioStation).sent.append(r)
    if read:
        th._reads_reports(w)
    return r


def _urgent(th, w, g):
    return [m for m in th.urgent(w, g.boat)]


def _english(ms):
    for m in ms:
        assert not en.saknas(m.text), (m.text, en.saknas(m.text))


def _on(what="transportfartyg, amerikansk", q=GOD, convoy=False, toward=None, **kw):
    """toward: målet går mot den andra båten (True) eller bort från den (False); annars rakt österut."""
    sea, games, th = _pair_sea(**kw)
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    to_him = bearing_to(*at, o.boat.state.x, o.boat.state.y)
    course = 90.0 if toward is None else to_him if toward else (to_him + 180.0) % 360
    if convoy:
        r = _report(th, w, g, convoy=ReportedConvoy(*at, 90.0, 8.0, q, 4, 2))
    else:
        r = _report(th, w, g, [_contact(w, at, what, q, course=course)])
    return sea, games, th, at, r


# ------------------------------------------------------------------ slutrapporten läser samma rader
def test_the_final_report_reads_a_report_written_by_hand():
    """Raden utan `own_err_nm` fällde slutet (KeyError i `goals.report_summary`): bara prov som skrev raden själva, aldrig radion."""
    sea, games, th, at, r = _on()
    w, g = sea.world, games[0]
    s = report_summary(w, [], 600, boat=g.boat.id)
    assert s["reports"] == 1 and s["own_err_nm"] == 0.0


@pytest.mark.parametrize("kind", ["full", "short", "contact", "area", "move", "task"])
def test_the_radio_writes_the_whole_row_for_every_kind_of_report(kind):
    """Radion är den enda i spelet som skriver `report_truth`, och varje slags rapport har det slutrapporten läser."""
    sea, games, th = _pair_sea()
    w, g = sea.world, games[0]
    s = g.boat.state
    r = SentReport(w.time, kind, (s.x + 0.4, s.y, 0.3), (_contact(w, (s.x, s.y)),) if kind in ("full", "contact") else (), number=1)
    row = g.station(RadioStation)._truth_of(r)
    assert row["own_err_nm"] == pytest.approx(0.4) and row["boat"] == g.boat.id and isinstance(row["contacts"], list)
    w.mission["report_truth"] = [row]
    assert report_summary(w, [], 600, boat=g.boat.id)["own_err_nm"] == pytest.approx(0.4)
    root = Path(svaret.__file__).parent
    writers = [f.name for f in root.rglob("*.py") if re.search(r"""setdefault\("report_truth"|\["report_truth"\]\.append""", f.read_text())]
    assert writers == ["station.py"]


# ------------------------------------------------------------------ regeln
def test_one_follow_up_per_report():
    sea, games, th, at, r = _on()
    w, g = sea.world, games[0]
    assert foljder.taken(w, g.boat.id, r.number) == "skickad"
    assert foljder.taken(w, g.boat.id, r.number + 1) is None
    assert len(th.followups) == 1
    th._reads_reports(w)
    assert len(th.followups) == 1


def test_a_report_already_taken_is_left_alone():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    foljder.note(w, g.boat.id, 1, "något annat")
    _report(th, w, g, [_contact(w, _spot(th, w, g, o))])
    assert not th.followups and th.assignment(o.boat).task is None


# ------------------------------------------------------------------ RA1: en annan båt skickas
@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
@pytest.mark.parametrize("what", ["transportfartyg, amerikansk", "jagare, amerikansk", "atomdriven ubåt, amerikansk", "konvoj"])
def test_another_boat_is_sent_and_the_reporter_is_told(what, phase, staff):
    sea, games, th, at, r = _on(what, phase=phase, staff=staff, convoy=what == "konvoj")
    w, (g, o) = sea.world, games[:2]
    t = th.assignment(o.boat).task
    want = POST if "ubåt" in what else FOLLOW if "jagare" in what else "anfall" if phase == WAR else "spaning"
    assert t is not None and t.kind == want and t.origin[0] == g.boat.id
    mine, his = _urgent(th, w, g), _urgent(th, w, o)
    assert any(boat_name(o.boat.id) in m.text and "HAR FÅTT ORDER ATT" in m.text for m in mine)
    order = next(m for m in his if "UPPGIFT" in m.text)
    assert boat_name(g.boat.id) in order.text and order.waypoint is not None
    if phase != WAR:
        assert "ANFALL FÅR INTE SKE" in order.text and "anfall" not in order.flags["tasks"]
    _english(mine + his)
    assert th.assignment(g.boat).task is None                # den som rapporterade får inget nytt av det


@pytest.mark.parametrize("key,nm", [("karibien", 14.0), ("clyde", 8.0), ("norska", 14.0), ("nord3", 10.0)])
def test_a_medbat_is_sent_in_every_sea(key, nm):
    """En ensam kapten i vart och ett av världens hav: medbåten skickas mot ett mål som kommer hennes väg, och kaptenen får veta det."""
    ice = key == "nord3"
    sea, games, th, at, r = _on("atomdriven ubåt, amerikansk" if ice else "transportfartyg, amerikansk", key=key, staff=True, nm=nm, toward=None if ice else True)
    w, (g, o) = sea.world, games[:2]
    assert foljder.taken(w, g.boat.id, r.number) == "skickad"
    assert th.assignment(o.boat).task.kind == (POST if ice else "spaning")
    mine = _urgent(th, w, g)
    assert any(boat_name(o.boat.id) in m.text and "HAR FÅTT ORDER ATT" in m.text for m in mine)
    _english(mine)


@pytest.mark.parametrize("key,nm", [("karibien", 14.0), ("clyde", 8.0), ("norska", 14.0)])
def test_a_medbat_is_not_sent_after_a_ship_that_draws_away(key, nm):
    """Hon går i 8 knop: ett mål lika fort på väg bort från henne når hon aldrig (`STAFF_NEAR_NM`), hur väl navigatören än räknar mötet."""
    sea, games, th, at, r = _on(key=key, staff=True, nm=nm, toward=False)
    w, (g, o) = sea.world, games[:2]
    assert foljder.taken(w, g.boat.id, r.number) != "skickad" and th.assignment(o.boat).task is None


def test_the_order_says_only_what_was_reported():
    """Är rapporten fel blir följden också fel: ordern bär rapportens läge, kurs och fart, inte ett verkligt fartygs."""
    sea, games, th, at, r = _on()
    w, o = sea.world, games[1]
    m = next(m for m in _urgent(th, w, o) if "UPPGIFT" in m.text)
    assert m.motion == (90.0, 8.0) and math.dist(m.waypoint[1:3], at) < 0.5
    w.time += 1800
    th._sent_moves(w)
    t = th.assignment(o.boat).task
    assert t.at == pytest.approx((at[0] + 4.0, at[1]), abs=0.05) and not t.targets


def test_no_captain_is_taken_from_his_mission():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    b = th.assignment(o.boat)
    mine = th._own(w, o.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0))
    th._give(b, mine)
    _report(th, w, g, [_contact(w, _spot(th, w, g, o))])
    assert b.task is mine


def test_a_resting_boat_is_not_sent():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    sea.rest(1)
    _report(th, w, g, [_contact(w, _spot(th, w, g, o))])
    assert th.assignment(o.boat).task is None


def test_alone_the_free_captain_gets_it_himself():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    sea.rest(1)
    r = _report(th, w, g, [_contact(w, at)])
    a = th.assignment(g.boat)
    assert foljder.taken(w, g.boat.id, r.number) == "egen" and a.task.origin[0] == g.boat.id
    m, = _urgent(th, w, g)
    assert "ÄR VIKTIG" in m.text and "HAR FÅTT ORDER" not in m.text
    _english([m])


@pytest.mark.parametrize("ahead, speed, attack", [(8.0, 12.0, True), (-3.5, 17.0, False), (-1.0, 0.0, True)])
def test_no_attack_on_what_has_already_gone_away_from_us(ahead, speed, attack):
    """I krig: vi hörde målet på 3,5 sjömil, men det gick ifrån oss i 17 knop, och ordern att anfalla det gick inte att utföra (UT6)."""
    sea, games, th = _pair_sea(phase=WAR)
    w, g = sea.world, games[0]
    sea.rest(1)
    s, size = g.boat.state, w.size_nm
    s.x, s.y = size / 2, size / 2
    w.time += STEP_S                        # rapportens läge är nyare än det staben hade
    r = _report(th, w, g, [_contact(w, (s.x - ahead, s.y), speed=speed)])
    a = th.assignment(g.boat)
    assert (a.task is not None and a.task.kind == "anfall") == attack
    assert (foljder.taken(w, g.boat.id, r.number) == "egen") == attack


def _in_war(seed=1):
    """Den som rapporterar 13 sjömil väster om en ledig kapten, båda kända för staben, mitt i havet."""
    sea, games, th = _pair_sea(phase=WAR, seed=seed)
    w, (g, o), m = sea.world, games[:2], sea.world.size_nm / 2
    w.time += STEP_S
    for x, dx in ((g, -9.0), (o, 4.0)):
        x.boat.state.x, x.boat.state.y = m + dx, m
        th.assignment(x.boat).known = (m + dx, m, 0.3, w.time)
    return th, w, g, o, m


@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize("hours, sent", [(0, True), (1, True), (3, False), (6, False)])
def test_no_attack_on_a_report_for_the_boat_the_staff_has_lost(hours, sent, staff):
    """UT6: läget på den andra båten är timmar gammalt, och konvojen kan vara långt ifrån henne."""
    th, w, g, o, m = _in_war()
    if staff:
        medbatar.mark(w, o.boat.id)
    th.assignment(o.boat).known = (m + 4.0, m, 0.3, w.time - hours * 3600)
    _report(th, w, g, [_contact(w, (m + 8.0, m + 2.0), course=270.0)])      # på väg mot henne: en medbåt hinner också
    t = th.assignment(o.boat).task
    assert (t is not None and t.kind == "anfall") == sent


def test_an_attack_on_a_report_heard_hours_late_is_tried_again():
    """Målet är nästan stilla, så båten når det från läget staben har, men läget är för gammalt. Den som rapporterade får veta det."""
    th, w, g, o, m = _in_war()
    _report(th, w, g, [_contact(w, (m + 6.0, m + 6.0), speed=0.5)])
    b = th.assignment(o.boat)
    t = b.task
    assert t.kind == "anfall"
    w.time += 2 * 3600
    assert th._sent_reach(w, t, *b.known[:2])
    th.deliver(w, o.boat)
    assert b.task is not t and t.result == "inställd"
    th._reads_reports(w)
    assert any("SÖKER INTE LÄNGRE" in getattr(i, "text", "") for i in th.assignment(g.boat).queue)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_find_the_staff_does_not_give_the_boat_does_not_hold_it_back(seed):
    """Hennes eget mål gick ifrån henne, och staben ger henne det inte: då är hon ledig för den andras (UT6)."""
    th, w, g, o, m = _in_war(seed)
    _report(th, w, o, [_contact(w, (m + 7.5, m), speed=17.0, name="S-9")])
    assert th.assignment(o.boat).task is None
    w.time += STEP_S
    _report(th, w, g, [_contact(w, (m, m + 7.0), speed=2.0)])
    t = th.assignment(o.boat).task
    assert t is not None and t.kind == "anfall" and t.origin[0] == g.boat.id


def test_alone_and_busy_nothing_is_promised():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    sea.rest(1)
    a = th.assignment(g.boat)
    th._give(a, th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0)))
    a.told_t, a.queue = w.time, []
    _report(th, w, g, [_contact(w, at)])
    assert not _urgent(th, w, g)
    w.time += STEP_S
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert "INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT" in m.text and "UPPGIFT" not in m.text


def test_a_boat_out_of_reach_is_not_sent():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    o.boat.state.x += 400.0
    b = th.assignment(o.boat)
    b.known = (o.boat.state.x, o.boat.state.y, 0.3, w.time)
    _report(th, w, g, [_contact(w, at)])
    assert b.task is None


# ------------------------------------------------------------------ medbåten hinner bara det långsamma, och beskedet att ingen går
def _staffed(what="jagare, amerikansk", speed=15.0, busy=True, **kw):
    """En kapten med ett uppdrag, en medbåt intill, och en rapport om ett fartyg i `speed` knop."""
    sea, games, th = _pair_sea(staff=True, **kw)
    w, (g, o) = sea.world, games[:2]
    a = th.assignment(g.boat)
    if busy:
        th._give(a, th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0)))
        a.told_t, a.queue = w.time, []
    at = _spot(th, w, g, o)
    return sea, games, th, at, _report(th, w, g, [_contact(w, at, what, speed=speed)])


def _step(th, w, dt=STEP_S):
    w.time += dt
    th._reads_reports(w)


@pytest.mark.parametrize("what,speed,goes", [
    ("jagare, amerikansk", 15.0, False), ("patrullbåt, amerikansk", 12.0, False), ("jagare, amerikansk", 7.0, True),
    ("transportfartyg, amerikansk", 12.0, True), ("tankfartyg, amerikanskt", 12.0, True), ("atomdriven ubåt, amerikansk", 10.0, True)])
def test_a_medbat_is_sent_only_after_what_she_can_reach(what, speed, goes):
    sea, games, th, at, r = _staffed(what, speed)
    w, (g, o) = sea.world, games[:2]
    t = th.assignment(o.boat).task
    assert (t is not None and t.origin is not None) is goes
    _step(th, w)
    assert foljder.taken(w, g.boat.id, r.number) == ("skickad" if goes else svaret.NOBODY)


def test_a_captain_is_sent_after_the_fast_one_as_before():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    _report(th, w, g, [_contact(w, _spot(th, w, g, o), "jagare, amerikansk", speed=15.0)])
    assert th.assignment(o.boat).task.origin[0] == g.boat.id


def test_nobody_goes_and_the_reporter_is_told_once():
    sea, games, th, at, r = _staffed()
    w, g = sea.world, games[0]
    assert not _urgent(th, w, g)                        # först nästa steg: något viktigare kan bli rapportens följd
    _step(th, w)
    m, = _urgent(th, w, g)
    assert m.text == f"FRÅN HUVUDSTABEN. ER RAPPORT NR {r.number} OM JAGAREN ÄR LÄST. INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT."
    _english([m])
    for _ in range(4):                                  # samma jagare, och en annan inom timmen: tyst
        w.time += 600
        _report(th, w, g, [_contact(w, at, "jagare, amerikansk", speed=15.0, name="S-9")])
        _step(th, w)
    assert not _urgent(th, w, g)
    assert sum(v == svaret.NOBODY for v in w.mission["foljder"][g.boat.id].values()) == 1


def test_a_boat_called_home_hears_nothing_about_who_could_go():
    """Hemkallelsen ligger i kön: beskedet om rapporten kom annars efter den."""
    sea, games, th, at, r = _staffed()
    w, g = sea.world, games[0]
    th.assignment(g.boat).recall_queued = True
    _step(th, w)
    assert not any("INGEN ANNAN BÅT" in getattr(i, "text", "") for i in th.assignment(g.boat).queue)


def test_the_word_that_nobody_goes_comes_last():
    """Har rapporten fått en annan följd i samma steg (bevisen, `bevis.py`) sägs inget om båtarna."""
    sea, games, th, at, r = _staffed()
    w, g = sea.world, games[0]
    foljder.note(w, g.boat.id, r.number, "bevis")
    _step(th, w)
    assert not _urgent(th, w, g) and foljder.taken(w, g.boat.id, r.number) == "bevis"


def test_nobody_could_go_but_a_captain_can_later():
    """Beskedet låser inte målet: en ledig kapten som kommer inom räckhåll skickas på nästa rapport."""
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at, b = _spot(th, w, g, o), th.assignment(o.boat)
    for bt in (g.boat, o.boat):
        x = th.assignment(bt)
        th._give(x, th._own(w, bt, FOLLOW, [], w.time + 9999, (0.0, 0.0)))
        x.told_t, x.queue = w.time, []
    _report(th, w, g, [_contact(w, at, "jagare, amerikansk", speed=0.0)])
    _step(th, w)
    assert len(_urgent(th, w, g)) == 1
    th.take_back(w, b)
    r = _report(th, w, g, [_contact(w, at, "jagare, amerikansk", speed=0.0)])
    assert foljder.taken(w, g.boat.id, r.number) == "skickad" and b.task.origin[0] == g.boat.id


def _no_word(th, w, g):
    """Två hela steg hos staben: vad kön hos båten bär om rapporterna."""
    for _ in range(2):
        w.time += STEP_S
        th._staff(w)
    assert not any(f.boat == g.boat.id and f.result == svaret.NOBODY for f in th.followups)
    texts = [m.text for m in th.pending(w, g.boat)]
    assert not any("INGEN ANNAN BÅT" in t for t in texts), texts
    return texts


@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
@pytest.mark.parametrize("dx,answer", [(0.0, "ÄR LÖST"), (25.0, "GODTAS INTE")])
def test_the_duels_own_answer_is_the_only_one(phase, dx, answer):
    sea, games, th, t = _duel(phase)
    w, g = sea.world, games[0]
    _tell(th, w, g, t)
    w.time += STEP_S
    _report(th, w, g, [_contact(w, (t.at[0] + dx, t.at[1]), "ubåt, atomdriven, amerikansk", speed=5.0)], read=False)
    assert sum(answer in x for x in _no_word(th, w, g)) == 1


@pytest.mark.parametrize("phase", [PEACE, CRISIS])
def test_the_exercises_own_answer_is_the_only_one(phase):
    sea, games, th = _exercise(phase)
    w, (g, o) = sea.world, games[:2]
    w.time += STEP_S
    s = o.boat.state
    _report(th, w, g, [_contact(w, (s.x, s.y), "ubåt, atomdriven, amerikansk", speed=5.0)], read=False)
    assert sum("GODTAS INTE" in x for x in _no_word(th, w, g)) == 1


def test_the_first_missions_own_answer_is_the_only_one():
    sea, games, th = _pair_sea(seed=1)
    w, g = sea.world, games[0]
    sea.rest(1)
    s, a = g.boat.state, th.assignment(g.boat)
    assert th.first_orders(w, g.boat, (s.x, s.y, 0.3))[0] is None
    v, a.next_at = a.task.targets[0], 10**9
    w.time += 600
    _report(th, w, g, [_contact(w, (v.state.x, v.state.y), "handelsfartyg", name="S-1"),
                       _contact(w, (s.x + 1.0, s.y + 40.0), "jagare, amerikansk", speed=25.0, name="S-2")], read=False, ids={"S-1": v.id})
    assert sum("LÖST. BRA ARBETE" in x for x in _no_word(th, w, g)) == 1


@pytest.mark.parametrize("phase", [PEACE, CRISIS, WAR])
def test_nothing_is_said_when_another_captain_hunts_it(phase):
    """Den andra kaptenen har duellen mot just den ubåten: beskedet att ingen kan gå dit vore osant."""
    sea, games, th, t = _duel(phase)
    w, (g, o) = sea.world, games[:2]
    _tell(th, w, g, t)
    for x in (g, o):
        th.assignment(x.boat).next_at = 10**9
    w.time += STEP_S
    _report(th, w, o, [_contact(w, t.at, "ubåt, atomdriven, amerikansk", speed=5.0)], read=False)
    _no_word(th, w, o)
    assert th.assignment(g.boat).task is t


def test_a_place_with_a_target_is_an_order_about_it():
    """Linjens jagare: ordern bär en plats, men gäller fartyget. Ett annat fartyg, eller en ubåt just där, gör den inte."""
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    v = next(v for v in w.contacts if v.kind == "destroyer")
    v.state.x, v.state.y = _spot(th, w, g, o)
    b = th.assignment(o.boat)
    th._give(b, th._own(w, o.boat, LINE, [v], w.time + 9999, (v.state.x, v.state.y)))

    def seen(what, dx=0.0):
        return svaret.Sighting(what, v.state.x + dx, v.state.y, 90.0, 5.0, GOD, w.time)
    assert th._known(w, seen(svaret.DESTROYER))
    assert not th._known(w, seen(svaret.DESTROYER, 12.0)) and not th._known(w, seen(svaret.SUB))


@pytest.mark.parametrize("convoy", [False, True])
def test_the_word_that_nobody_goes_stops_no_question(convoy):
    """Beskedet säger inget om målet: en osäker rapport om samma kontakt senare ger följdfrågan."""
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    for bt in (g.boat, o.boat):
        x = th.assignment(bt)
        th._give(x, th._own(w, bt, FOLLOW, [], w.time + 99999, (0.0, 0.0)))
        x.told_t, x.queue = w.time, []

    def send(p, q):
        if convoy:
            return _report(th, w, g, convoy=ReportedConvoy(*p, 90.0, 8.0, q, 4, 2))
        return _report(th, w, g, [_contact(w, p, "jagare, amerikansk", q)])
    r = send(at, GOD)
    _step(th, w)
    assert foljder.taken(w, g.boat.id, r.number) == svaret.NOBODY and len(_urgent(th, w, g)) == 1
    w.time += 5400
    r = send((at[0] - 20.0, at[1] + 5.0), OSAKER)
    m, = _urgent(th, w, g)
    assert m.confirm and foljder.taken(w, g.boat.id, r.number) == "frågad"


@pytest.mark.parametrize("kind,word", [("tanker", svaret.TANKER), ("transport", svaret.TRANSPORT), ("destroyer", svaret.DESTROYER),
                                       ("patrol", svaret.PATROL), ("submarine", svaret.SUB), ("ssbn", svaret.SUB)])
def test_the_real_classifications_lead_somewhere(kind, word):
    """Orden som sonar och periskopet verkligen säger när målet är klassat till slut."""
    for what in [_CLASS_STAGES[kind][-1]] + ([SIGHTED[kind][0]] if kind in SIGHTED else []):
        sea, games, th, at, r = _on(what)
        assert [(f.state, f.seen.what) for f in th.followups] == [("skickad", word)], what


def _two_finds(same_time):
    """Två lediga kaptener 14 nm isär, var och en med ett transportfartyg intill sig."""
    sea, games, th = _pair_sea()
    w, pair = sea.world, games[:2]
    ats = [(g.boat.state.x + 1.0, g.boat.state.y + 1.0) for g in pair]
    if same_time:
        read, th._reads_reports = th._reads_reports, lambda w: None
        for g, at in zip(pair, ats):
            _report(th, w, g, [_contact(w, at)])
        th._reads_reports = read
        th._reads_reports(w)
    else:
        for g, at in zip(pair, ats):
            _report(th, w, g, [_contact(w, at)])
            w.time += 300
    return th, pair


@pytest.mark.parametrize("same_time", [True, False])
def test_two_captains_keep_their_own_targets(same_time):
    th, pair = _two_finds(same_time)
    for g in pair:
        assert th.assignment(g.boat).task.origin[0] == g.boat.id
        ms = _urgent(th, g.world, g)
        assert ms and not any("HAR FÅTT ORDER" in m.text for m in ms)


def test_a_captain_with_a_find_of_his_own_is_not_sent():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at, s = _spot(th, w, g, o), o.boat.state
    seen = svaret.Sighting(svaret.TRANSPORT, *at, 90.0, 8.0, GOD, w.time)
    assert th._free_boat(w, g.boat, seen, "spaning")[0] is o.boat
    read, th._reads_reports = th._reads_reports, lambda w: None
    far = next((s.x + dx, s.y) for dx in (9.0, -9.0) if th._inside(s.x + dx, s.y, 0.0) and not svaret.near(seen, s.x + dx, s.y, w.time))
    _report(th, w, o, [_contact(w, far, "jagare, amerikansk", speed=0.0)])
    th._reads_reports = read
    assert th._free_boat(w, g.boat, seen, "spaning") is None


@pytest.mark.parametrize("what", ["ubåt, sovjetisk", "handelsfartyg", "okänt fartyg"])
def test_what_is_of_no_interest_leads_nowhere(what):
    sea, games, th, at, r = _on(what)
    assert not th.followups and foljder.taken(sea.world, games[0].boat.id, r.number) is None


def test_a_submarine_that_may_be_ours_leads_nowhere():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    _report(th, w, g, [_contact(w, (o.boat.state.x, o.boat.state.y), "ubåt")])
    assert not th.followups


def test_the_staff_boats_reports_send_nobody():
    sea, games, th = _pair_sea(staff=True)
    w, (g, o) = sea.world, games[:2]
    _report(th, w, o, [_contact(w, _spot(th, w, g, o))])
    assert not th.followups


def _told(th, w, o):
    _urgent(th, w, o)
    a = th.assignment(o.boat)
    assert a.told_t is not None
    return a


def test_found_the_reporter_gets_the_other_boats_report():
    sea, games, th, at, r = _on()
    w, (g, o) = sea.world, games[:2]
    _told(th, w, o)
    _urgent(th, w, g)
    w.time += 1800
    _report(th, w, o, [_contact(w, (at[0] + 4.0, at[1] + 0.5), name="S-9")])
    f, = th.followups
    assert (f.state, f.result) == ("slut", "funnen")
    m, = _urgent(th, w, g)
    assert "NI RAPPORTERADE. BRA ARBETE." in m.text and boat_name(o.boat.id) in m.text and m.waypoint is not None
    _english([m])
    a = th.assignment(o.boat)
    if a.task is not None:
        th._judge_for(w, o.boat, a)
    assert a.task is None and a.done[-1]["result"] == "rapporterad"


def test_another_ship_is_not_the_one():
    sea, games, th, at, r = _on()
    w, o = sea.world, games[1]
    _told(th, w, o)
    w.time += 600
    _report(th, w, o, [_contact(w, (at[0] + 40.0, at[1]))])
    assert th.followups[0].state == "skickad"


@pytest.mark.parametrize("heard", [True, False])
def test_not_found_the_reporter_is_told(heard):
    """Har båten rapporterat något annat fann den inte målet. Har den varit tyst säger staben bara det."""
    sea, games, th, at, r = _on()
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    w.time += SENT_MAX_S
    if heard:
        _report(th, w, o, kind="short")
    th._judge_for(w, o.boat, a)
    assert a.done[-1]["result"] == "missad"
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert ("FANN INTE TRANSPORTFARTYGET NI RAPPORTERADE" if heard else "HAR INTE SVARAT OM TRANSPORTFARTYGET") in m.text
    _english([m])


def test_a_boat_that_leaves_the_sea_says_nothing_of_a_loss():
    """Staben vet inte att båten är borta: den säger att den inte svarat, när tiden är ute."""
    sea, games, th, at, r = _on()
    w, (g, o) = sea.world, games[:2]
    _told(th, w, o)
    _urgent(th, w, g)
    sea.rest(1)
    w.time += 600
    th._reads_reports(w)
    assert not _urgent(th, w, g)
    w.time += SENT_MAX_S + SILENT_S
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert "HAR INTE SVARAT OM" in m.text
    _english([m])


def _sinks(th, w, o, v, at):
    """Båten `o` sänker `v` på platsen; staben räknar den vid nästa steg."""
    v.state.x, v.state.y, v.sunk = *at, True
    w.mission.setdefault("sunk_by", {})[v.id] = o.boat.id
    w.mission["last_sink_t"] = w.time
    th._sent_moves(w)


@pytest.mark.parametrize("found", [False, True])
def test_another_sinking_is_not_the_reported_ship(found):
    """Båten sänkte ett fartyg 21 nm från målet: uppgiften är inte löst, och staben säger att det var ett annat."""
    sea, games, th, at, r = _on(phase=WAR)
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    _sinks(th, w, o, next(v for v in w.contacts if v.kind in svaret.SHIP_KINDS), (at[0] - 21.0, at[1]))
    w.time += 3600
    _report(th, w, o, [_contact(w, (at[0] + 8.0, at[1]), name="S-9")] if found else (), events=("hit",))
    th._judge_for(w, o.boat, a)
    assert a.task is not None and th.followups[0].state == "skickad" and not _urgent(th, w, g)
    w.time += SENT_MAX_S
    th._judge_for(w, o.boat, a)
    assert a.done[-1]["result"] == "missad" and a.done[-1]["sunk"] == 0
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert ("FANN TRANSPORT" if found else "FANN INTE TRANSPORT") in m.text and "SÄNKTE ETT ANNAT FARTYG" in m.text and "BRA ARBETE" not in m.text
    _english([m])


@pytest.mark.parametrize("seen", [True, False])
def test_the_post_is_over_without_the_submarine(seen):
    """Posten är löst när båten legat där, eller rapporterat något annat: då fann den inte ubåten, och har svarat."""
    sea, games, th, at, r = _on("ubåt, atomdriven")
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    t = a.task
    assert t.kind == POST
    o.boat.state.x, o.boat.state.y = t.at
    w.time += 1800
    if seen:
        _report(th, w, o, [_contact(w, (t.at[0] + 3.0, t.at[1]), "handelsfartyg")])
        w.mission["report_truth"][-1]["contacts"] = [{"id": "x"}]
    else:
        _report(th, w, o, kind="short")
    w.mission.setdefault("posts_done", []).append({"boat": o.boat.id, "t": w.time, "task": POST, "sent": seen})
    th._judge_for(w, o.boat, a)
    assert a.done[-1]["result"] == ("rapporterad" if seen else "genomförd")
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert "FANN INTE DEN FRÄMMANDE UBÅTEN NI RAPPORTERADE" in m.text
    _english([m])


def test_a_silent_post_has_not_answered():
    sea, games, th, at, r = _on("ubåt, atomdriven")
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    th._resolve_for(w, a, "genomförd")
    th._reads_reports(w)
    assert not _urgent(th, w, g)
    w.time += SENT_MAX_S + SILENT_S + STEP_S
    th._reads_reports(w)
    m, = _urgent(th, w, g)
    assert "HAR INTE SVARAT OM" in m.text


def test_a_sinking_is_told_when_the_boat_has_reported_it():
    sea, games, th, at, r = _on(phase=WAR)
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    v = next(v for v in w.contacts if v.kind in svaret.SHIP_KINDS)
    _sinks(th, w, o, v, at)
    w.time += 3600
    th._judge_for(w, o.boat, a)
    assert a.done[-1]["result"] == "sänkt"
    th._reads_reports(w)
    assert not _urgent(th, w, g)                 # staben vet det inte än
    _report(th, w, o, events=("hit",))
    m, = _urgent(th, w, g)
    assert "ETT FARTYG SÄNKT. BRA ARBETE." in m.text
    _english([m])


def test_one_boat_is_sent_per_hour_for_a_captains_reports():
    sea, games, th, at, r = _on(staff=True)
    w, (g, o) = sea.world, games[:2]
    w.time += 900
    _report(th, w, g, [_contact(w, (at[0] - 25.0, at[1]), "jagare, amerikansk")])
    assert sum(f.receiver == o.boat.id for f in th.followups) == 1


def test_a_good_solution_on_one_of_the_ships_is_enough_for_the_convoy():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    _report(th, w, g, [_contact(w, (at[0] + 1.0, at[1]), "trupptransport, amerikansk")], ReportedConvoy(*at, 90.0, 8.0, OSAKER, 4, 2))
    f, = th.followups
    assert (f.state, f.seen.what) == ("skickad", svaret.CONVOY)


# ------------------------------------------------------------------ RA2: följdfrågan
def _asked(what="transportfartyg, amerikansk", **kw):
    sea, games, th, at, r = _on(what, q=OSAKER, **kw)
    w, g = sea.world, games[0]
    assert foljder.taken(w, g.boat.id, r.number) == "frågad"
    m, = _urgent(th, w, g)
    assert "ÄR OSÄKER. BEKRÄFTA" in m.text and m.confirm[0] == "S-3"
    _english([m])
    return sea, games, th, at, m


def test_the_question_leaves_the_order_as_it_is():
    sea, games, th, at, m = _asked()
    assert not m.flags and m.waypoint is None and th.followups[0].heard == sea.world.time


def test_confirmed_the_free_boat_gets_the_task_itself():
    sea, games, th, at, m = _asked()
    w, (g, o) = sea.world, games[:2]
    w.time += 900
    r = _report(th, w, g, [_contact(w, (at[0] + 2.0, at[1]))])
    a = th.assignment(g.boat)
    assert a.task is not None and a.task.kind == "spaning" and foljder.taken(w, g.boat.id, r.number) == "egen"
    m, = _urgent(th, w, g)
    assert "BEKRÄFTAR TRANSPORTFARTYGET" in m.text and th.assignment(o.boat).task is None
    _english([m])


def test_confirmed_by_a_busy_boat_another_is_sent():
    sea, games, th, at, m = _asked()
    w, (g, o) = sea.world, games[:2]
    a = th.assignment(g.boat)
    mine = th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0))
    th._give(a, mine)
    a.told_t, a.queue = w.time, []
    w.time += 900
    _report(th, w, g, [_contact(w, (at[0] + 2.0, at[1]))])
    assert a.task is mine and th.assignment(o.boat).task.origin[0] == g.boat.id
    ms = _urgent(th, w, g)
    assert any("BEKRÄFTAR" in m.text and "HAR FÅTT ORDER" in m.text for m in ms)
    _english(ms)


def test_confirmed_and_nobody_free_it_waits_for_the_boat():
    sea, games, th, at, m = _asked()
    w, (g, o) = sea.world, games[:2]
    sea.rest(1)
    a = th.assignment(g.boat)
    mine = th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0))
    th._give(a, mine)
    a.told_t, a.queue = w.time, []
    w.time += 900
    _report(th, w, g, [_contact(w, (at[0] + 2.0, at[1]))])
    ms = _urgent(th, w, g)
    assert a.task is mine and any("GÄLLER FÖRST" in m.text for m in ms)
    _english(ms)
    th._resolve_for(w, a, "rapporterad")
    t = th._pick(w, g.boat, a)
    assert t is not None and t.origin is not None and t.origin[0] == g.boat.id


def test_what_waited_too_long_is_forgotten():
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    f = th.followups[0]
    f.state, f.t = "bekräftad", w.time
    w.time += KEPT_S + STEP_S
    th._reads_reports(w)
    assert f.state == "slut" and th._confirmed_task(w, g.boat, th.assignment(g.boat)) is None
    w.time += svaret.FORGET_S
    th._reads_reports(w)
    assert not th.followups


@pytest.mark.parametrize("what,dx", [("handelsfartyg", 0.0), ("transportfartyg, amerikansk", 45.0)])
def test_not_confirmed_nobody_is_sent(what, dx):
    sea, games, th, at, m = _asked()
    w, (g, o) = sea.world, games[:2]
    w.time += 900
    _report(th, w, g, [_contact(w, (at[0] + dx, at[1]), what, OSAKER)])
    ms = _urgent(th, w, g)
    assert th.followups[0].result == "avskriven" and any("SKICKAR INGEN BÅT" in m.text for m in ms)
    assert th.assignment(o.boat).task is None and th.assignment(g.boat).task is None
    _english(ms)


@pytest.mark.parametrize("again,age,ok", [(0, 600, True), (0, 2400, False), (None, 600, False)])
def test_the_target_of_a_sent_order_can_be_reported_after_the_hunt(again, age, ok):
    """Båten fann målet, jagades bort och tappade det: radion föreslår ändå rapporten, men bara i en order ur en rapport."""
    from types import SimpleNamespace
    sea, games, th = _pair_sea()
    g = games[0]
    radio, g.knowledge.order_tasks_t = g.station(RadioStation), 0
    sea.world.time = 5000
    radio._again = again
    track = SimpleNamespace(sunk=False, solution=SimpleNamespace(t=g.now - age))
    assert radio._sought_kept(track) is ok
    g.knowledge.order_tasks_t = g.now - age + 1             # hörd före ordern: den gäller inte
    assert not radio._sought_kept(track)


def test_the_same_old_solution_confirms_nothing():
    """Radion räknar fram en tappad kontakt i rapporten: samma gissning en gång till är inget svar."""
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    old = _contact(w, at, q=OSAKER)
    w.time += 900
    _report(th, w, g, [ReportedContact(**{**old.__dict__, "t": w.time - 901})])
    assert th.followups[0].state == "frågad" and th.assignment(g.boat).task is None


def test_the_radio_waits_for_something_new():
    from types import SimpleNamespace
    sea, games, th, at, m = _asked()
    g, radio = games[0], games[0].station(RadioStation)
    radio.relayed(m)
    c = _contact(sea.world, at)
    assert not radio._fresh(SimpleNamespace(contacts=(c,), convoy=None), "S-3", g.now + 1)
    assert radio._fresh(SimpleNamespace(contacts=(c,), convoy=None), "S-3", g.now)


def test_no_answer_and_the_question_is_over():
    sea, games, th, at, m = _asked()
    w = sea.world
    w.time += ANSWER_S + STEP_S
    th._reads_reports(w)
    assert (th.followups[0].state, th.followups[0].result) == ("slut", "inget svar")


@pytest.mark.parametrize("why", ["hunted", "record", "entry", "recalled"])
def test_the_question_is_not_put_to_the_one_who_must_be_silent(why):
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    a = th.assignment(g.boat)
    if why == "record":
        th._give(a, th._own(w, g.boat, "inspelning", [], w.time + 9999, (0.0, 0.0)))
    elif why != "hunted":
        setattr(a, why, True)
    _report(th, w, g, [_contact(w, _spot(th, w, g, o), q=OSAKER)], events=("hunted",) if why == "hunted" else ())
    assert not any(isinstance(i, ConfirmAsk) for i in a.queue)


def _new_order(th, w, g, kind):
    """En ny order till båten, i kön."""
    a = th.assignment(g.boat)
    if kind == "recall":
        a.recall_queued = True
        a.queue.append("recall")
    elif kind == "transfer":
        to = next(b for a_, b in LEGS if a_ == th.adef.key)
        th._transfer(a, to, to)
    else:
        s = g.boat.state
        t = th._own(w, g.boat, kind, [v for v in w.contacts if v.kind == "destroyer"][:1], w.time + 9999, (s.x, s.y))
        t.name = "målet"
        th._give(a, t)
    return a


NEW = [*svaret.QUIET, "recall", "transfer"]


@pytest.mark.parametrize("kind", ["inspelning", "jagad", "svansen", "recall", "transfer"])
def test_an_order_to_be_silent_ends_the_question(kind):
    """Frågan är hörd, och sedan kommer en order att tiga: radion föreslår inte svaret, och staben väntar inte på det."""
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    radio = g.station(RadioStation)
    radio.relayed(m)
    radio.sent.clear()                  # rapporten gick i samma sekund: den är inget svar
    w.time += 900
    _new_order(th, w, g, kind)
    th._reads_reports(w)
    assert th.followups[0].state == "frågad"            # ordern är inte hörd än: svaret räknas
    for x in th.deliver(w, g.boat):
        radio.relayed(x)
    assert not radio._confirm_items()
    said = []
    radio.suggest = lambda *x, **k: said.append(x[1]) or True
    radio._too_near_to_report = lambda *x: False
    radio.draft = lambda *x, **k: SentReport(g.now, "contact", (0, 0, 0.3), (_contact(w, at),), None, (), number=9)
    w.time += 30 - w.time % 30
    radio._confirm_watch()
    assert radio._confirm is None and not said
    th._reads_reports(w)
    assert (th.followups[0].state, th.followups[0].result) == ("slut", "ska tiga")


@pytest.mark.parametrize("kind", NEW)
def test_the_question_is_not_sent_with_an_order_to_be_silent(kind):
    sea, games, th, at, r = _on(q=OSAKER)
    w, g = sea.world, games[0]
    _new_order(th, w, g, kind)
    assert not any(m.confirm for m in _urgent(th, w, g))
    th._reads_reports(w)
    assert th.followups[0].state == "slut"


@pytest.mark.parametrize("kind", ["recall", "jagad", "svansen", "inspelning", "transfer"])
def test_the_radio_knows_the_words_of_the_silent_orders(kind):
    """Ordens ord i telegrammen (`tasks`) är de som radion letar efter."""
    from sim.stations.radio.confirm import SILENT_ORDERS
    sea, games, th = _pair_sea()
    w, g = sea.world, games[0]
    _new_order(th, w, g, kind)
    assert any(not SILENT_ORDERS.isdisjoint(m.flags.get("tasks", ())) for m in th.deliver(w, g.boat))


def test_an_ordinary_order_leaves_the_question():
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    radio = g.station(RadioStation)
    radio.relayed(m)
    radio.sent.clear()                  # rapporten gick i samma sekund: den är inget svar
    w.time += 900
    _new_order(th, w, g, FOLLOW)
    for x in th.deliver(w, g.boat):
        radio.relayed(x)
    radio._confirm_watch()
    th._reads_reports(w)
    assert radio._confirm is not None and th.followups[0].state == "frågad"


@pytest.mark.parametrize("heard", [True, False])
def test_a_good_report_from_another_boat_settles_the_question(heard):
    sea, games, th, at, r = _on(q=OSAKER)
    w, (g, o) = sea.world, games[:2]
    radio = g.station(RadioStation)
    for m in _urgent(th, w, g) if heard else ():
        radio.relayed(m)
    w.time += 300
    r2 = _report(th, w, o, [_contact(w, at)])
    assert (th.followups[0].state, th.followups[0].result) == ("slut", "ersatt")
    assert foljder.taken(w, o.boat.id, r2.number) in ("skickad", "egen")
    ms = _urgent(th, w, g)
    assert any("HAR BEKRÄFTAT TRANSPORTFARTYGET NI RAPPORTERADE" in m.text for m in ms) == heard and not any(m.confirm for m in ms)
    _english(ms)
    for m in ms:
        radio.relayed(m)
    assert radio._confirm is None


def test_a_good_report_before_the_question_is_heard_settles_it():
    sea, games, th, at, r = _on(q=OSAKER)
    w, g = sea.world, games[0]
    w.time += 1200
    r2 = _report(th, w, g, [_contact(w, (at[0] + 2.7, at[1]))])
    assert foljder.taken(w, g.boat.id, r2.number) in ("skickad", "egen")
    ms = _urgent(th, w, g)
    assert ms and not any("OSÄKER" in m.text for m in ms)


def test_a_good_report_that_crossed_the_question_settles_it():
    """Rapporten sändes strax innan frågan kom fram, och staben läser den efteråt."""
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    read, th._reads_reports = th._reads_reports, lambda w: None
    r2 = _report(th, w, g, [_contact(w, at)])
    th._reads_reports = read
    w.time += 5
    th.followups[0].heard = w.time
    th._reads_reports(w)
    assert th.followups[0].result == "ersatt" and foljder.taken(w, g.boat.id, r2.number) in ("skickad", "egen")
    ms = _urgent(th, w, g)
    assert any(x.confirm_over and "BEKRÄFTAR TRANSPORTFARTYGET" in x.text for x in ms)
    _english(ms)


@pytest.mark.parametrize("case", ["egen", "annan båt", "bekräftad", "avskriven", "läget stämmer inte"])
def test_the_radio_lets_the_question_go_when_the_staff_has_its_answer(case):
    """Svaret kom under en annan beteckning: staben tog det, men radion väntade ännu och sade efter en timme "Staben räknar inte med den längre"."""
    sea, games, th, at, m = _asked()
    w, (g, o) = sea.world, games[:2]
    radio, a = g.station(RadioStation), th.assignment(g.boat)
    radio.relayed(m)
    if case in ("annan båt", "bekräftad"):              # kaptenen har ett uppdrag redan
        th._give(a, th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0)))
        a.told_t, a.queue = w.time, []
        if case == "bekräftad":
            sea.rest(1)
    w.time += 900
    c = _contact(w, (at[0] + 2.0, at[1]), name="S-9")
    if case == "avskriven":
        c = _contact(w, at, "handelsfartyg, diesel, en axel")
    elif case == "läget stämmer inte":
        c = _contact(w, (at[0] - 25.0, at[1]), q=OSAKER)
    r = _report(th, w, g, [c])
    want = {"annan båt": "skickad", "läget stämmer inte": "avskriven"}.get(case, case)
    assert foljder.taken(w, g.boat.id, r.number) == want
    radio.sent.clear()                                  # bara stabens ord, inte det radion själv räknat ut
    ms = _urgent(th, w, g)
    assert radio._confirm is not None and ms
    for x in ms:
        radio.relayed(x)
    assert radio._confirm is None and not radio._confirm_items()


@pytest.mark.parametrize("q", [OSAKER, GOD])
def test_the_same_contact_is_not_asked_about_twice(q):
    """Målet har girat, eller den första lösningen var fel: samma beteckning ger ingen ny fråga, men en god lösning en följd."""
    sea, games, th, at, m = _asked()
    w, g = sea.world, games[0]
    w.time += ANSWER_S + STEP_S
    th._reads_reports(w)
    w.time += 1800
    r = _report(th, w, g, [_contact(w, (at[0] - 9.0, at[1]), q=q, course=270.0)])
    assert not any(x.confirm for x in _urgent(th, w, g))
    assert (foljder.taken(w, g.boat.id, r.number) is None) == (q == OSAKER)


def test_the_radio_shows_the_question_and_lets_it_go():
    sea, games, th, at, m = _asked()
    g, radio = games[0], games[0].station(RadioStation)
    radio.relayed(m)
    assert any(i.label == "Bekräfta" for i in radio._confirm_items())
    name, what, until, t = radio._confirm
    radio._confirm = (name, what, g.now, t)
    while radio._confirm is not None:
        g.sea.world.time += 1
        radio._confirm_watch()
    assert not radio._confirm_items()


@pytest.mark.parametrize("typ,d", [
    ("radio.suggest.confirm", {"now": n, "name": s, "what": "konvojen", "seconds": 26, "risk": "liten", "clock": "14:20"})
    for n in (True, False) for s in ("S-3", "")] + [("radio.confirm.late", {"name": s, "what": "konvojen"}) for s in ("S-3", "")])
def test_the_words(typ, d):
    from engelska_falt import svenska

    from sim.events import Report
    r = Report(type=typ, data=d, speaker="Radio", t_due=0.0)
    phrases.render(r, None)
    e = en.fraser()[typ](d)
    assert r.text and r.speech and not svenska(e), (r.text, e)


# ------------------------------------------------------------------ att spara
def test_saved_in_the_middle_it_goes_on_the_same():
    sea, games, th, at, r = _on()
    again = Game.from_state(json.loads(json.dumps(games[0].to_state())))
    th2 = again.station(RadioStation).theatre
    assert th2.followups == th.followups and th2._answers_read == th._answers_read
    o2 = next(g for g in again.sea.games if g.boat.id == games[1].boat.id)
    assert th2.assignment(o2.boat).task.origin == th.assignment(games[1].boat).task.origin


def test_an_older_world_starts_without_follow_ups():
    """En värld sparad före de här fälten: rapporterna som redan kommit ger ingen följd."""
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    r = _report(th, w, g, [_contact(w, _spot(th, w, g, o), "handelsfartyg")])
    s = json.dumps(games[0].to_state())
    state = json.loads(s)

    def strip(v):
        if isinstance(v, dict):
            for k in ("followups", "_answers_read", "origin", "_confirm"):
                v.pop(k, None)
            for x in v.values():
                strip(x)
        elif isinstance(v, list):
            for x in v:
                strip(x)
    strip(state)
    again = Game.from_state(state)
    th2 = again.station(RadioStation).theatre
    assert th2.followups == [] and th2._answers_read == 0
    again.world.time += svaret.READ_MAX_S + STEP_S
    th2._reads_reports(again.world)
    assert th2._answers_read == 1 and not th2.followups and r.number == 1


# ------------------------------------------------------------------ målet båten själv rapporterade
def test_the_one_who_follows_its_own_target_reports_again_later():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    sea.rest(1)
    _report(th, w, g, [_contact(w, at)])
    a, radio = th.assignment(g.boat), g.station(RadioStation)
    m, = _urgent(th, w, g)
    radio.relayed(m)
    assert "IGEN OM EN HALVTIMME" in m.text and radio._too_soon_again()
    for wait, solved in ((60, False), (1800, True)):
        w.time += wait
        x, y = th._origin_seen(a.task).at(w.time)
        _report(th, w, g, [_contact(w, (x, y))])
        th._judge_for(w, g.boat, a)
        assert (a.task is None) == solved
    assert not radio._too_soon_again()


# ------------------------------------------------------------------ konvojens baskurs i rapporten
def test_the_convoys_course_and_speed_in_the_report():
    """Rapporten bar hastighetens öst- och norddel som kurs och fart ("BASKURS 353, -13 KNOP")."""
    from types import SimpleNamespace

    from sim.dispatch import _convoy
    from sim.zigzag import ConvoyEstimate
    c = ConvoyEstimate(0, ("S-1", "S-2"), (), 0.0, 0.0, 215.0, 14.0, None, None, None)
    r = _convoy(SimpleNamespace(convoy=c), 3600)
    assert (r.course, r.speed) == pytest.approx((215.0, 14.0)) and r.y < 0 and r.x < 0


def test_two_captains_are_not_given_the_same_target():
    sea, games, th, at, r = _on(phase=WAR)
    t = th.assignment(games[1].boat).task
    near = th._own(sea.world, games[0].boat, "spaning", [], sea.world.time + 9999, t.at)
    assert th._sent_same(t, near) and th._taken(sea.world, near, games[0].boat)
    near.at = (t.at[0] + 30.0, t.at[1])
    assert not th._sent_same(t, near)
