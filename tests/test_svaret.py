"""Vad en rapport leder till (RA1, RA2: `sim/svaret.py`, `sim/foljder.py`, `sim/stations/radio/confirm.py`)."""
import json
import math

import pytest
from test_samarbete import _pair_sea
from test_uppdrag import _telegrams

from sim import en, foljder, medbatar, phrases, svaret
from sim.dispatch import ReportedContact, ReportedConvoy, SentReport
from sim.epok import CRISIS, PEACE, WAR
from sim.game import Game
from sim.ownship import boat_name
from sim.reports import Quality
from sim.stations.radio import RadioStation
from sim.svaret import ANSWER_S, KEPT_S, SENT_MAX_S, SILENT_S, ConfirmAsk
from sim.theatre import STEP_S
from sim.uppdrag import FOLLOW, POST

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


def _report(th, w, g, contacts=(), convoy=None, events=(), kind="full"):
    """Som radion gör när rapporten är sänd; staben läser den vid nästa steg."""
    sent = [t for t in w.mission.setdefault("report_truth", []) if t["boat"] == g.boat.id]
    s = g.boat.state
    r = SentReport(w.time, kind, (s.x, s.y, 0.3), tuple(contacts), convoy, events, number=len(sent) + 1)
    w.mission.setdefault("reports", []).append(r)
    w.mission["report_truth"].append({"boat": g.boat.id, "t": w.time, "pos": (s.x, s.y, 0.3), "contacts": []})
    g.station(RadioStation).sent.append(r)
    th._reads_reports(w)
    return r


def _urgent(th, w, g):
    return [m for m in th.urgent(w, g.boat)]


def _english(ms):
    for m in ms:
        assert not en.saknas(m.text), (m.text, en.saknas(m.text))


def _on(what="transportfartyg, amerikansk", q=GOD, convoy=False, **kw):
    sea, games, th = _pair_sea(**kw)
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    if convoy:
        r = _report(th, w, g, convoy=ReportedConvoy(*at, 90.0, 8.0, q, 4, 2))
    else:
        r = _report(th, w, g, [_contact(w, at, what, q)])
    return sea, games, th, at, r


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
    """En ensam kapten i vart och ett av världens hav: medbåten skickas, och kaptenen får veta det."""
    ice = key == "nord3"
    sea, games, th, at, r = _on("atomdriven ubåt, amerikansk" if ice else "transportfartyg, amerikansk", key=key, staff=True, nm=nm)
    w, (g, o) = sea.world, games[:2]
    assert foljder.taken(w, g.boat.id, r.number) == "skickad"
    assert th.assignment(o.boat).task.kind == (POST if ice else "spaning")
    mine = _urgent(th, w, g)
    assert any(boat_name(o.boat.id) in m.text and "HAR FÅTT ORDER ATT" in m.text for m in mine)
    _english(mine)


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


def test_alone_and_busy_nothing_is_promised():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    sea.rest(1)
    a = th.assignment(g.boat)
    th._give(a, th._own(w, g.boat, FOLLOW, [], w.time + 9999, (0.0, 0.0)))
    a.told_t, a.queue = w.time, []
    _report(th, w, g, [_contact(w, at)])
    assert not _urgent(th, w, g) and not th.followups


def test_a_boat_out_of_reach_is_not_sent():
    sea, games, th = _pair_sea()
    w, (g, o) = sea.world, games[:2]
    at = _spot(th, w, g, o)
    o.boat.state.x += 400.0
    b = th.assignment(o.boat)
    b.known = (o.boat.state.x, o.boat.state.y, 0.3, w.time)
    _report(th, w, g, [_contact(w, at)])
    assert b.task is None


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


def test_a_sinking_is_told_when_the_boat_has_reported_it():
    sea, games, th, at, r = _on(phase=WAR)
    w, (g, o) = sea.world, games[:2]
    a = _told(th, w, o)
    _urgent(th, w, g)
    v = next(v for v in w.contacts if v.kind in svaret.SHIP_KINDS)
    v.sunk = True
    w.mission.setdefault("sunk_by", {})[v.id] = o.boat.id
    w.mission["last_sink_t"] = w.time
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
