"""Karibiens uppdrag (9.3, `sim/uppdrag.py`, `sim/stations/freighter.py`): fraktfartygen mot Kuba, karantänlinjen, Jagade,
ankarplatsen och konvojen, vart och ett med två båtar i havet."""
import json
import math

import pytest
from test_uppdrag import _run, _sea, _telegrams

from sim import en, phrases
from sim.dispatch import compose, report_text
from sim.epok import CRISIS, PEACE, WAR
from sim.events import PhotoTaken, ReportDelivered, ReportTransmitted, TasksOrdered
from sim.game import Game
from sim.geo import angle_diff, bearing_to, distance
from sim.reports import Quality
from sim.moteskurs import CLOSING_KN, meeting, passing
from sim.stations.officer import OfficerStation
from sim.stations.radio import RadioStation
from sim.theatre import STEP_S
from sim.traffic import SOVIET_NAMES, MerchantAI, soviet_ai, soviet_name
from sim.uppdrag import (SHIP_WAY, FREIGHT, FREIGHT_GONE_S, FREIGHT_MAX_S, FREIGHT_NM, HUNT_MAX_S, HUNT_MISSED_S, HUNT_QUIET_S, HUNTED, LINE,
                         LINE_NEAR_NM)

LINJEN = (24.0, 46.0, 60.0, 46.0)


def _two(phase=PEACE, seed=1):
    """Två båtar inne, utan uppdrag."""
    sea, games, th = _sea("karibien", seed=seed, boats=2, phase=phase, awake=2)
    for g in games:
        a = th.assignment(g.boat)
        a.task, a.told_t, a.entry, a.stands, a.queue, a.given = None, None, False, False, [], []
    th.tasks.clear()
    th.setup_t.clear()
    return sea, games, th


def _tell(th, w, g, t):
    """Ordern ges och tas emot nu."""
    a = th.assignment(g.boat)
    th._give(a, t)
    m = th._text(w, g.boat, a, t)
    a.queue, a.told_t = [], w.time
    g.station(RadioStation).relayed(m)
    return a, m


def _reported(w, boat, *ids):
    w.mission.setdefault("report_truth", []).append(
        {"t": w.time, "boat": boat.id, "pos": [boat.state.x, boat.state.y, 0.1], "contacts": [{"id": i} for i in ids]})


def _judge(th, w, g):
    w.time += STEP_S
    th._judge_for(w, g.boat, th.assignment(g.boat))


def _reports(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


# ------------------------------------------------------------------ fraktfartygen
def test_two_boats_get_a_freighter_each_that_comes_past():
    sea, games, th = _two()
    w = sea.world
    tasks = [th._freight_task(w, g.boat, th.assignment(g.boat)) for g in games]
    for g, t in zip(games, tasks):
        th._give(th.assignment(g.boat), t)
    assert all(t.kind == FREIGHT for t in tasks) and tasks[0].targets[0] is not tasks[1].targets[0]
    for g, t in zip(games, tasks):
        v = t.targets[0]
        assert soviet_ai(w, v).state == "transit" and v.side == "neutral"
        assert distance(g.boat.state.x, g.boat.state.y, v.state.x, v.state.y) <= FREIGHT_NM[1] + 6.0
        assert 90 < v.state.course < 270                # mot Kuba
    # nästa uppdrag åt samma båt är ett annat fartyg
    again = th._freight_task(w, games[0].boat, th.assignment(games[0].boat))
    assert again.targets[0].id not in {t.targets[0].id for t in tasks}


def test_no_freighter_at_night_or_after_moscow_turned_them():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a = th.assignment(g.boat)
    day = w.env.daylight
    w.env.daylight = lambda t: t <= w.time              # solen går ned innan vi är framme
    assert th._freight_task(w, g.boat, a) is None
    w.env.daylight = day
    for ai in w.ais:
        if isinstance(ai, MerchantAI):
            ai.soviet = False
    th.soviet_turned = True
    assert th._freight_task(w, g.boat, a) is None


def test_the_freighter_needs_a_photo_and_then_a_report_by_the_same_boat():
    sea, games, th = _two()
    w, (g, h) = sea.world, games
    a, m = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    assert "SOVJETISKA FRAKTFARTYGEN MOT KUBA" in m.text and "ANFALL FÅR INTE SKE" in m.text and "FÅR ANGRIPAS" not in m.text
    v = a.task.targets[0]
    _reported(w, g.boat, v.id)
    _judge(th, w, g)
    assert a.task is not None                           # rapporten utan foto räcker inte
    w.mission["ship_photos"] = [{"t": w.time, "q": 2, "boat": h.boat.id, "id": v.id}]
    w.time += 10
    _reported(w, g.boat, v.id)
    _judge(th, w, g)
    assert a.task is not None                           # en annan båts bild
    w.mission["ship_photos"].append({"t": w.time, "q": 2, "boat": g.boat.id, "id": v.id})
    _judge(th, w, g)
    assert a.task is not None                           # rapporten kom före bilden
    _reported(w, g.boat, v.id)
    _judge(th, w, g)
    assert a.task is None and a.done[-1]["result"] == "rapporterad"
    assert soviet_name(soviet_ai(w, v)) in a.done[-1]["name"] and "på väg mot Kuba" in a.done[-1]["name"]
    for way in (*SHIP_WAY.values(), "framme"):              # facitraden på engelska: namnet och numret, inget på svenska
        line = a.done[-1]["name"].replace("på väg mot Kuba", way) + ": rapporterad"
        assert not en.saknas(line) and en.tr(line).startswith("the freighter ") and en.tr(line).endswith(": reported"), line


def test_the_freighter_is_missed_in_time_and_never_solved_by_sinking_it():
    sea, games, th = _two()
    w = sea.world
    for g in games:
        _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    a, b = (th.assignment(g.boat) for g in games)
    a.task.targets[0].sunk = True
    _judge(th, w, games[0])
    assert a.done[-1]["result"] == "missad" and b.task is not None
    v = b.task.targets[0]
    w.time = b.told_t + FREIGHT_GONE_S - 2 * STEP_S
    w.mission["ship_photos"] = [{"t": w.time, "q": 2, "boat": games[1].boat.id, "id": v.id}]
    w.time += 2 * STEP_S
    _judge(th, w, games[1])
    assert b.task is not None                           # fotot är taget: en timme till för rapporten
    w.time = b.told_t + FREIGHT_MAX_S
    _judge(th, w, games[1])
    assert b.done[-1]["result"] == "missad"


def test_a_freighter_never_photographed_is_given_up_when_it_has_passed():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    w.time = a.told_t + FREIGHT_GONE_S
    _judge(th, w, g)
    assert a.done[-1]["result"] == "missad"


def _beside(g, v, r):
    """Fartyget `r` sjömil norr om båten, båten på periskopdjup."""
    s = g.boat.state
    v.state.x, v.state.y = s.x, s.y + r
    s.depth = s.ordered_depth = 17.0


def test_the_crew_sees_the_flag_takes_the_picture_reads_the_name_and_reports():
    """Hela vägen med besättningen: flaggan, bilden, namnet i rapporten, och ordern är sedan patrull. Den andra båten vet inget."""
    sea, games, th = _two()
    w, (g, h) = sea.world, games
    w.contacts[:] = [c for c in w.contacts if not c.is_ship]
    w.ais[:] = []
    th.pickets.clear()
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    v, seen = a.task.targets[0], _reports(g)
    _beside(g, v, 1.0)
    v.state.speed = v.state.ordered_speed = 0.0
    g.command("periskop")
    _run(games, sea, 60)
    flag = next(r for r in seen if r.type == "off.flag")
    assert flag.data["soviet"] and any(r.type == "off.suggest.freight_photo" for r in seen)
    d = flag.data["designation"]
    assert g.knowledge.tracks[d].freighter and g.knowledge.tracks[d].friendly
    g.command("foto")
    _run(games, sea, 60)
    photo = next(r for r in seen if r.type == "off.photo.ship")
    name = soviet_name(soviet_ai(w, v))
    assert photo.data["ship"] == name and name in photo.text
    assert g.knowledge.best_photo is None               # inget foto av ankarplatsen
    for _ in range(3):                                  # några mätningar till åt plottet
        g.command(f"periskop {d}")
        _run(games, sea, 90)
    _run(games, sea, 90)
    text = report_text(compose(g.knowledge, g.now, (0.0, 0.0, 0.1)))
    assert f"HANDELSFARTYG, SOVJETISKT, {name.upper()}," in text
    assert any(r.type == "radio.suggest.task_report" and r.data["task"] == "frakt" for r in seen)
    g.command("sänd rapport")
    _run(games, sea, 180)
    assert a.done[-1]["result"] == "rapporterad"
    assert any(r.type == "radio.task_done" for r in seen) and g.knowledge.order_tasks == {"patrull"}
    assert any("FRAKTFARTYGET " + name.upper() in t for t in g.station(RadioStation).hq.queue)
    assert not any(t.freighter for t in h.knowledge.tracks.values())
    assert not any(v.id in r.text for r in seen)        # aldrig sanningens id


def test_another_flag_is_said_once_and_is_no_solution():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    w.contacts[:] = [c for c in w.contacts if not c.is_ship]
    w.ais[:] = []
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    v, seen = a.task.targets[0], _reports(g)
    soviet_ai(w, v).soviet = False
    _beside(g, v, 1.0)
    v.state.speed = v.state.ordered_speed = 0.0
    for order in ("periskop", "foto", "periskop"):
        g.command(order)
        _run(games, sea, 60)
    assert [r.data["soviet"] for r in seen if r.type == "off.flag"] == [False]
    assert not any(r.type == "off.suggest.freight_photo" for r in seen) and not w.mission.get("ship_photos")


def test_far_away_the_flag_is_not_seen():
    sea, games, th = _two()
    w, g = sea.world, games[0]
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    seen = _reports(g)
    g.station(OfficerStation).see_flag(a.task.targets[0], "S-9", 0.0, 3.0)
    _run(games, sea, 5)
    assert not any(r.type == "off.flag" for r in seen)


def test_meeting_and_passing():
    course, speed = meeting(90.0, 270.0, 10.0, (5, 9))           # rakt emot
    assert course == 90 and speed == 5
    assert meeting(0.0, 0.0, 10.0, (5, 9)) is None               # går ifrån oss
    course, speed = meeting(0.0, 90.0, 8.0, (5, 9))              # tvärs: förhåll åt det håll det går
    assert 0 < course < 90 and speed == 9
    assert speed * math.cos(math.radians(course)) >= CLOSING_KN
    near, hours = passing(0.0, 10.0, 0.0, -5.0)
    assert near == pytest.approx(0.0) and hours == pytest.approx(2.0)
    assert passing(0.0, 10.0, 0.0, 5.0) == (10.0, 0.0)           # redan förbi


def test_names_have_russian_and_no_latin():
    assert all(not any("a" <= c.lower() <= "z" for c in ru) for ru in SOVIET_NAMES.values())


# ------------------------------------------------------------------ linjen
def test_the_line_is_not_there_in_peace():
    sea, games, th = _two()
    for g in games:
        a = th.assignment(g.boat)
        for _ in range(6):
            t = th._pick(sea.world, g.boat, a)
            assert t is None or t.kind not in (LINE, HUNTED, "anfall")


def test_two_boats_report_a_destroyer_each_on_the_line():
    sea, games, th = _two(CRISIS)
    w = sea.world
    th._draw_line(w, LINJEN, 1.0, in_place=True)
    for g, p in zip(games, th.pickets):                 # båtarna strax söder om var sin bit
        s = p.vessels[0].state
        g.boat.state.x, g.boat.state.y = s.x, s.y - 9.0
        th.assignment(g.boat).known = (s.x, s.y - 9.0, 0.0, w.time)
    said = []
    for g in games:
        a, m = _tell(th, w, g, th._line_task(w, g.boat, th.assignment(g.boat)))
        said.append(m.text)
    a, b = (th.assignment(g.boat) for g in games)
    assert a.task.targets[0] is not b.task.targets[0]
    assert all("KARANTÄNLINJEN" in t and "ANFALL FÅR INTE SKE" in t for t in said)
    assert games[0].knowledge.order_tasks == {"rapport", LINE}
    _reported(w, games[0].boat, a.task.targets[0].id)
    _judge(th, w, games[0])
    _judge(th, w, games[1])
    assert a.done[-1]["result"] == "rapporterad" and b.task is not None
    far = next(v for v in w.enemy_ships if v.kind == "destroyer")
    far.state.x, far.state.y = b.task.at[0], b.task.at[1] + LINE_NEAR_NM + 5.0
    if far not in b.task.targets:
        _reported(w, games[1].boat, far.id)             # en jagare någon annanstans
        _judge(th, w, games[1])
        assert b.task is not None


def test_far_from_the_line_its_destroyer_comes_to_the_square():
    sea, games, th = _two(WAR)
    w, g = sea.world, games[0]
    th.pickets.clear()
    t = th._line_task(w, g.boat, th.assignment(g.boat))
    setup = next(x for x in th.tasks if x.setup == "karantän")
    assert t.targets == setup.targets[:1] and setup.boat == g.boat.id
    a, m = _tell(th, w, g, t)
    assert "BLOCKADLINJEN" in m.text and "DE FÅR ANGRIPAS" in m.text
    assert th._line_task(w, g.boat, a) is None          # högst ett upplägg per tre timmar


# ------------------------------------------------------------------ jagade
def _hunted(monkeypatch, phase=CRISIS):
    sea, games, th = _two(phase)
    w, had = sea.world, {}
    monkeypatch.setattr(type(w), "_hunting_us", lambda self, ai, boat=None: had.get(boat.id, False))
    for g in games:
        _tell(th, w, g, th._hunted_task(w, g.boat))
    return sea, games, th, had


def test_hunted_ends_when_nobody_has_had_the_boat(monkeypatch):
    """Regeln i `goals.ShakeGoal`, per båt: den ena blir fri, den andra är fortfarande jagad."""
    sea, games, th, had = _hunted(monkeypatch)
    w = sea.world
    a, b = (th.assignment(g.boat) for g in games)
    assert {v.id for v in a.task.targets}.isdisjoint(v.id for v in b.task.targets)
    had.update({g.boat.id: True for g in games})
    for g in games:
        _judge(th, w, g)
    had[games[0].boat.id] = False
    games[0].boat.state.depth = 0.0                     # ytläget avgör ingenting (V1)
    for _ in range(HUNT_QUIET_S // STEP_S - 1):
        _judge(th, w, games[0])
    assert a.task is not None
    _judge(th, w, games[0])
    assert a.done[-1]["result"] == "undkom" and b.task is not None
    w.time = b.told_t + HUNT_MAX_S
    _judge(th, w, games[1])
    assert b.done[-1]["result"] == "missad"


def test_never_found_takes_an_hour(monkeypatch):
    sea, games, th, _ = _hunted(monkeypatch)
    a = th.assignment(games[0].boat)
    for _ in range(HUNT_MISSED_S // STEP_S - 1):
        _judge(th, sea.world, games[0])
    assert a.task is not None
    _judge(th, sea.world, games[0])
    assert a.done[-1]["result"] == "undkom"


def test_the_crew_goes_across_and_says_when_we_are_free():
    sea, games, th = _two(CRISIS)
    w, g = sea.world, games[0]
    seen = _reports(g)
    a, m = _tell(th, w, g, th._hunted_task(w, g.boat))
    assert "JAGARE ÄR PÅ VÄG MOT ERT LÄGE" in m.text and "ANFALL FÅR INTE SKE" in m.text
    _run(games, sea, 60)
    evade = next(r for r in seen if r.type == "off.suggest.evade")
    assert "kurs" in evade.data["order"] and 90 <= abs((evade.data["course"] - evade.data["bearing"] + 180) % 360 - 180)
    assert not any(r.type == "nav.suggest.task" for r in seen)      # ingen föreslår kurs mot jagarna
    k = g.knowledge
    k.order_tasks_t, k.hunt_t = g.now - 3000, g.now - 1201
    _run(games, sea, 40)
    assert any(r.type == "off.shaken" and r.data["had"] for r in seen) and k.order_tasks == {"patrull"}


def test_the_way_out_leads_away_from_both_destroyers():
    """Granskningen: telegrammet gav punkten mitt emellan jagarna, och kursen kunde gå rakt mot en av dem."""
    given = 0
    for seed in (1, 3, 8, 10, 13, 16):                  # frö 10 och 16: kursen gick förut rakt mot en av dem
        sea, games, th = _two(CRISIS, seed)
        w, g = sea.world, games[0]
        t = th._hunted_task(w, g.boat)
        if t is None:
            continue
        given += 1
        seen = _reports(g)
        _tell(th, w, g, t)
        o = g.boat.state
        true = sorted((distance(o.x, o.y, v.state.x, v.state.y), bearing_to(o.x, o.y, v.state.x, v.state.y)) for v in t.targets)
        _run(games, sea, 120)
        d = next(r for r in seen if r.type == "off.suggest.evade").data
        for r, b in ((d["range"], d["bearing"]), (d["range2"], d["bearing2"])):     # en av dem finns där
            assert any(abs(r - r0) < 6.0 and abs(angle_diff(b, b0)) < 40 for r0, b0 in true), (seed, d, true)
        assert min(abs(angle_diff(d["course"], b)) for _, b in true) >= 60, (seed, d, true)
    assert given >= 5


def test_one_sunk_the_other_still_hunts(monkeypatch):
    """Uppdraget är inte löst för att den ena jagaren är sänkt: den andra ska skakas av."""
    from sim.campaign import CLEAR_S
    sea, games, th, had = _hunted(monkeypatch, WAR)
    w, g = sea.world, games[0]
    a, had[g.boat.id] = th.assignment(g.boat), True
    a.task.targets[0].sunk, w.mission["last_sink_t"] = True, w.time
    w.time += CLEAR_S
    _judge(th, w, g)
    assert a.task is not None
    had[g.boat.id] = False
    for _ in range(HUNT_QUIET_S // STEP_S):
        assert a.task is not None
        _judge(th, w, g)
    assert a.done[-1]["result"] == "undkom" and a.done[-1]["sunk"] == 1


def test_the_survivor_leaves_the_sea(monkeypatch):
    sea, games, th, had = _hunted(monkeypatch, WAR)
    w = sea.world
    for g in games:
        t = th.assignment(g.boat).task
        t.targets[0].sunk = True
        w.contacts.remove(t.targets[0])
        th._moves_on(w)
        assert t.result is None                         # den andra är kvar
        w.contacts.remove(t.targets[1])
        th._moves_on(w)
    had[games[1].boat.id] = True                        # någon annan har den
    for g in games:
        _judge(th, w, g)
    a, b = (th.assignment(g.boat) for g in games)
    assert a.done[-1]["result"] == "undkom" and b.task is not None


def test_a_late_telegram_gives_the_whole_time(monkeypatch):
    """Tiden räknas från telegrammet: kom det ett tillfälle för sent var båten "undkommen" medan de hade den."""
    sea, games, th = _two(CRISIS)
    w, g = sea.world, games[0]
    monkeypatch.setattr(type(w), "_hunting_us", lambda self, ai, boat=None: True)
    a, t = th.assignment(g.boat), th._hunted_task(w, g.boat)
    th._give(a, t)
    w.time += 5400
    th.deliver(w, g.boat)
    told = a.told_t
    assert told == w.time
    w.time = told + HUNT_MAX_S - 2 * STEP_S
    th._moves_on(w)
    _judge(th, w, g)
    assert a.task is t and t.result is None
    _judge(th, w, g)
    assert a.done[-1]["result"] == "missad"


def test_no_position_report_while_we_are_to_be_silent():
    """"Sänd inte förrän ni är fria": radion väntar ingen lägesrapport, föreslår ingen sändning och påminner inte."""
    for tasks, want in ((("patrull",), True), ((HUNTED,), False)):
        sea, games, th = _two(CRISIS)
        g = games[0]
        radio, asked = g.station(RadioStation), []
        i = next(i for i, w0 in enumerate(radio.windows) if w0 in radio.report_windows)
        g.world.time = radio.windows[i] + radio.window_len - 60
        g.bus.publish(TasksOrdered(g.now, tasks, "test"))
        g.boat.state.depth = g.boat.state.ordered_depth = 15.0
        radio._look_first = lambda *a: False
        radio._threat_near = lambda *a, **kw: None
        radio.suggest = lambda key, *a, **kw: asked.append(key)
        radio.say = lambda typ, *a, **kw: asked.append(typ)
        assert radio._report_pending() is want
        radio._report_advice(i, radio.windows[i])
        radio._closing_warning(i, radio.windows[i])
        assert ({"report_send", "radio.closing"} <= set(asked)) is want and (want or not asked), asked


def test_hunted_is_never_the_first_order_nor_on_request():
    for seed in (1, 2, 3):
        sea, games, th = _two(CRISIS, seed)
        g = games[0]
        a = th.assignment(g.boat)
        for want in (None, "spaning", "foto"):
            t = th._pick(sea.world, g.boat, a, want, attack=want is not None)
            assert t is None or t.kind != HUNTED


# ------------------------------------------------------------------ ankarplatsen och konvojen
def test_the_anchorage_belongs_to_guantanamo_and_each_boat_needs_its_own_picture():
    from sim.scenario.varldsupplagg import lay_out
    sea, games, th = _two()
    w, (g, h) = sea.world, games
    tasks = [lay_out(th, w, x.boat, "ankarplatsen") for x in games]
    given = [(x, *_tell(th, w, x, t)) for x, t in zip(games, tasks) if t is not None]
    assert given
    g, a, m = given[0]
    assert "GUANTÁNAMO" in m.text and "ANFALL FÅR INTE SKE" in m.text
    other = next(x for x in games if x is not g)
    w.mission["photos"] = [(w.time, int(Quality.GOD), other.boat.id)]
    w.mission["ship_photos"] = [{"t": w.time, "q": 3, "boat": g.boat.id, "id": "H1"}]
    _judge(th, w, g)
    assert a.task is not None                           # en annans bild, och en bild på ett fraktfartyg
    w.mission["photos"].append((w.time, int(Quality.OSAKER), g.boat.id))
    _judge(th, w, g)
    assert a.done[-1]["result"] == "fotograferad"


def test_a_new_photo_task_wants_new_pictures():
    """Bilden från förra uppgiften hindrar inte att vakthavande föreslår en ny (förut kom inget förslag)."""
    sea, games, th = _two()
    g = games[0]
    off, asked = g.station(OfficerStation), []
    off._photo_targets = lambda: [next(v for v in sea.world.contacts if v.is_ship)]
    off._photo_quality = lambda r: Quality.GOD
    off.suggest = lambda key, *a, **kw: asked.append(key)
    g.bus.publish(PhotoTaken(g.now, Quality.SAKER, "ankarplatsen"))
    off._suggest_photo(0.8)
    assert not asked
    g.world.time += 10
    g.bus.publish(TasksOrdered(g.now, ("foto",), "test"))
    off._suggest_photo(0.8)
    assert asked == ["photo"]


def test_the_convoy_is_one_boats_target_in_war_only():
    from sim.scenario.varldsupplagg import lay_out
    sea, games, th = _two()
    assert lay_out(th, sea.world, games[0].boat, "konvoj") is None
    sea, games, th = _two(WAR)
    w, (g, h) = sea.world, games
    t = lay_out(th, w, g.boat, "konvoj") or lay_out(th, w, h.boat, "konvoj")
    assert t is not None
    mine = g if t.boat == g.boat.id else h
    other = h if mine is g else g
    a, m = _tell(th, w, mine, t)
    assert "ANFALL KONVOJEN" in m.text
    assert th._choose(w, other.boat, th.assignment(other.boat), ("anfall",)) is not t
    t.targets[0].sunk = True
    w.mission["last_sink_t"] = w.time - 3600
    for ai in t.ais:
        ai.datum = None
    _judge(th, w, mine)
    assert a.done[-1]["result"] == "sänkt" and not th.assignment(other.boat).done


def test_no_attack_is_suggested_in_peace_or_during_another_task():
    from sim.stations.navigation import NavigationStation
    for phase, tasks, want in ((PEACE, ("patrull",), False), (WAR, ("patrull",), True), (WAR, ("rapport", LINE), False)):
        sea, games, th = _two(phase)
        g = games[0]
        nav, k, asked = g.station(NavigationStation), g.knowledge, []
        g.bus.publish(TasksOrdered(g.now, tasks, "test"))
        k.nuclear_orders.append((g.now, None, phase == WAR, "test"))
        k.convoy = type("C", (), {"members": ("S-1",)})()
        k.track = lambda d: type("T", (), {"designation": d, "classification": "trupptransport, amerikansk"})()
        ex, ey = g.own_position_estimate()
        nav._attack_target = lambda d: (ex, ey + 8.0, 0.0, -10.0, "konvojen", "", Quality.GOD)
        nav.suggest = lambda key, *a, **kw: asked.append(key)
        nav._convoy_watch()
        assert bool(asked) == want, (phase, tasks)


# ------------------------------------------------------------------ turordningen, fraserna och sparandet
def test_the_kinds_take_turns():
    sea, games, th = _two(CRISIS)
    w, g = sea.world, games[0]
    a, kinds = th.assignment(g.boat), []
    th._choose = lambda *x, **k: None                   # ingen av kalenderns rörelser i närheten
    for _ in range(5):
        t = th._pick(w, g.boat, a)
        th._give(a, t)
        a.task, a.queue = None, []
        kinds.append("upplägg" if t.setup else t.kind)
    assert len(set(kinds)) >= 3 and all(x != y for x, y in zip(kinds, kinds[1:]))


def test_staff_answers_a_reported_freighter_from_the_report_only():
    from sim.dispatch import ReportedContact, SentReport
    sea, games, th = _two()
    hq = games[0].station(RadioStation).hq
    for d, course, speed, want in (("S-1", 210.0, 10.0, "GÅR VIDARE MOT KUBA"), ("S-2", 30.0, 10.0, "HAR VÄNT"),
                                   ("S-3", 30.0, 0.5, "LIGGER STILLA")):
        c = ReportedContact(d, "handelsfartyg, sovjetiskt", 1.0, 1.0, course, speed, Quality.GOD, 0, "Omsk")
        games[0].bus.publish(ReportTransmitted(0, SentReport(0, "full", (0.0, 0.0, 0.1), (c,), number=1)))
        assert any("OMSK" in t and want in t for t in hq.queue)
        hq.queue.clear()


@pytest.mark.parametrize("type_,data", [
    ("off.flag", {"designation": "S-1", "soviet": True}), ("off.flag", {"designation": "S-1", "soviet": False}),
    ("off.photo.ship", {"designation": "S-1", "range": 1.0, "soviet": True, "ship": "Omsk", "quality": "säker"}),
    ("off.photo.ship", {"designation": "S-1", "range": 1.0, "soviet": False, "ship": "", "quality": "god"}),
    ("off.photo.ship_nothing", {"day": False}),
    ("off.suggest.freight_course", {"range": 8.0, "bearing": 30.0, "course": 40, "speed": 5, "designation": "S-1"}),
    ("off.suggest.freight_up", {"range": 3.0, "bearing": 30.0}), ("off.suggest.freight_look", {"designation": "S-1"}),
    ("off.suggest.freight_photo", {"designation": "S-1", "range": 1.4, "quality": "god"}),
    ("off.suggest.evade", {"bearing": 200.0, "range": 9.0, "course": 310, "depth": 100, "speed": 8}),
    ("off.suggest.evade", {"bearing": 200.0, "range": 9.0, "course": 310, "depth": None, "speed": 8}),
    ("off.shaken", {"had": True, "minutes": 20}), ("off.shaken", {"had": False, "minutes": 60}),
    ("radio.task_done", {"task": "frakt", "clock": "12:30"}), ("radio.task_done", {"task": "linjen", "clock": None}),
])
def test_phrases_in_both_languages(type_, data):
    sv, ru = phrases.PHRASES[type_](data), phrases.RU_PHRASES[type_](data)
    assert sv and ru and not any("a" <= c.lower() <= "z" for c in ru)


def test_saved_in_the_middle_of_a_hunt_and_a_freighter():
    sea, games, th = _two(CRISIS)
    w = sea.world
    _tell(th, w, games[0], th._freight_task(w, games[0].boat, th.assignment(games[0].boat)))
    _tell(th, w, games[1], th._hunted_task(w, games[1].boat))
    _run(games, sea, 60)
    copy = Game.from_state(json.loads(json.dumps(games[0].to_state())))
    th2 = copy.scenario.theatre
    assert [th2.assignments[g.boat.id].task.kind for g in games] == [FREIGHT, HUNTED]
    assert [v.id for v in th2.assignments[games[0].boat.id].task.targets] == \
        [v.id for v in th.assignments[games[0].boat.id].task.targets]
