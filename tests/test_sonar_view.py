"""Sonarvyn: vattenfallets element byggs ur kunskapen (aldrig sanningen)."""
import random

import pytest

from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.sonar_view import (BearingTrace, ContactLine, HeardMark, LostMark, OwnMark, OwnTurn,
                            SolutionTrace,
                            SonarView, TargetTurn, bearing_drift, drift_words, own_turns)


def _game(key="jagad-kort", seed=2):
    return Game(build_scenario(key, random.Random(seed)), seed=seed)


def test_bearing_drift_across_north():
    pts = [(t, (350 + t / 30) % 360) for t in range(0, 181, 5)]    # 2°/min medurs över 000
    assert bearing_drift(pts, 180) == pytest.approx(2.0, abs=0.01)
    back = [(t, (10 - t / 60) % 360) for t in range(0, 181, 5)]
    assert bearing_drift(back, 180) == pytest.approx(-1.0, abs=0.01)
    assert bearing_drift(pts[:3], 180) is None                        # för få
    assert bearing_drift(pts, 1000) is None                           # för gamla


def test_drift_words():
    assert drift_words(None) == "drift okänd"
    assert drift_words(0.1) == "bäringen står"
    assert drift_words(2.04) == "drar höger 2,0°/min"
    assert drift_words(-12.6) == "drar vänster 13°/min"


def test_own_turns_from_course_log():
    log = [(t, 90.0) for t in range(0, 100, 10)]
    log += [(100 + 10 * i, 90.0 + 10 * i) for i in range(1, 7)]       # gir till 150
    log += [(170 + 10 * i, 150.0) for i in range(1, 6)]
    log += [(230, 152.0), (240, 152.0)]                               # liten rättelse
    log += [(250, 140.0), (260, 128.0), (270, 128.0)]                 # gir babord 24°
    turns = own_turns(log)
    assert [(round(t.course_from), round(t.course_to)) for t in turns] == [(90, 150), (152, 128)]
    assert own_turns([(0, 355.0), (10, 5.0), (20, 15.0), (30, 15.0)])[0].course_to == 15.0


def test_heading_at():
    v = SonarView("12:00:00", 100, 0, 200.0)
    from sim.sonar_view import OwnHeading
    v.items.append(OwnHeading(((0, 10.0), (50, 20.0))))
    assert v.heading_at(-5) == 200.0 and v.heading_at(70) == 20.0
    assert v.heading_at(0) == 10.0 and v.heading_at(25) == pytest.approx(15.0)
    w = SonarView("12:00:00", 100, 0, 200.0)       # genom norr den korta vägen
    w.items.append(OwnHeading(((0, 350.0), (10, 10.0), (10, 10.0))))
    assert w.heading == [(0, 350.0), (10, 10.0)]
    assert w.heading_at(5) == pytest.approx(0.0) or w.heading_at(5) == pytest.approx(360.0)


def test_own_turns_ignore_a_repeated_point_mid_turn():
    """Kursen nu läggs efter loggen; samma tidpunkt två gånger får inte avsluta giren."""
    log = [(0, 90.0), (10, 90.0), (20, 100.0), (30, 112.0), (30, 112.0), (40, 124.0),
           (50, 135.0), (60, 135.0)]
    turns = own_turns(log)
    assert [(t.t, t.course_from, t.course_to) for t in turns] == [(60, 90.0, 135.0)]


@pytest.mark.slow
def test_waterfall_from_knowledge_only():
    g = _game()
    g.command("kurs 90")
    for _ in range(900):
        g.tick()
    v = g.sonar()
    k = g.knowledge
    traces = {t.designation: t for t in v.traces}
    assert traces and set(traces) <= set(k.tracks)
    for d, tr in traces.items():
        obs = [o for o in k.tracks[d].observations if o.source in ("sonar", "ping", "aktiv")]
        assert tr.points[-1] == (obs[-1].t, obs[-1].bearing, obs[-1].se)
        if "jagare" in k.tracks[d].classification:
            assert tr.kind == "threat"       # jagare, klassade
    assert any(tr.kind == "threat" for tr in traces.values())
    lines = v.lines
    assert {c.designation for c in lines} == set(traces)
    assert all(c.solution_quality in Quality for c in lines)
    assert any(c.drift is not None for c in lines)
    assert v.of(HeardMark) and all(0 <= m.bearing < 360 for m in v.of(HeardMark))
    assert v.of(SolutionTrace)
    turns = v.of(TargetTurn)
    for d in {t.designation for t in turns}:     # ett märke per kontakt och fem minuter
        ts = sorted(t.t for t in turns if t.designation == d)
        assert all(b - a >= 300 for a, b in zip(ts, ts[1:]))
    assert v.of(OwnTurn)                          # vi girade
    truth_ids = {e.id for e in g.world.contacts}
    text = repr(v.items)
    assert not any(f"'{i}'" in text for i in truth_ids)


def test_no_contacts_no_traces():
    g = _game("ovning", seed=1)
    for _ in range(30):
        g.tick()
    v = g.sonar()
    assert v.traces == [] and v.lines == []
    assert v.heading and v.heading[-1] == (g.now, round(g.world.own.state.course, 1))


# --- rastreringen -------------------------------------------------------------------
from sim.sonar_view import OwnHeading  # noqa: E402
from ui.sonar_render import LEFT, render_sonar  # noqa: E402


def _view(now=1800, course=90.0, items=()):
    v = SonarView("12:30:00", now, 12 * 3600, course)
    v.items.extend(items)
    return v


def _plain(lines):
    return [line.plain for line in lines]


def test_render_axes_and_bow():
    rows = _plain(render_sonar(_view(), 100, 30))
    assert len(rows) == 30 and all(len(r) == 100 for r in rows)
    assert "000" in rows[0] and "090" in rows[0] and "270" in rows[0]
    assert "F" in rows[1]                                     # fören på 090
    assert rows[2].rstrip().endswith("◂ nu")
    assert any("12:" in r for r in rows[3:])                  # klockslag i marginalen


def test_trace_drawn_at_its_bearing_newest_on_top():
    pts = tuple((t, 45.0, 10.0) for t in range(0, 1801, 5))
    v = _view(items=[BearingTrace("S-3", pts, "threat")])
    rows = _plain(render_sonar(v, 100, 30, window_s=1800, center=0.0))
    cols = 100 - LEFT - 6
    col = LEFT + int((45 + 180) / 360 * 2 * cols) // 2
    body = rows[2:]
    assert all("⠀" < r[col] <= "⣿" for r in body[1:])   # brailleprickar hela vägen
    assert "S-3" in body[0]
    # relativ bäring: fören (090) i mitten ⇒ 045 sann = 315 relativt
    rel = _plain(render_sonar(v, 100, 30, window_s=1800, center=0.0, relative=True))
    col_rel = LEFT + int((-45 + 180) / 360 * 2 * cols) // 2
    assert "⠀" < rel[10][col_rel] <= "⣿"
    assert "för" in rel[0] and "akter" in rel[0]


def test_old_points_outside_window_are_not_drawn():
    pts = tuple((t, 200.0, 10.0) for t in range(0, 300, 5))      # bara för 25–30 min sedan
    v = _view(items=[BearingTrace("S-1", pts, "contact")])
    rows = _plain(render_sonar(v, 100, 30, window_s=600))
    assert not any(any("⠀" < ch <= "⣿" for ch in r) for r in rows)


def test_heard_marks_lost_and_own_sounds():
    pts = tuple((t, 100.0, 3.0) for t in range(600, 1500, 5))
    items = [BearingTrace("S-2", pts, "threat", held=False),
             HeardMark(1700, "explosion", 300.0, "✱", "heard_explosion"),
             HeardMark(1500, "splash", 300.0, "↓", "heard_splash"),
             HeardMark(1200, "ping", 100.0, "◦", "heard_ping", "S-2"),   # på spåret: syns inte
             HeardMark(1000, "ping", 200.0, "◦", "heard_ping"),
             LostMark(1500, "S-2", 100.0),
             OwnMark(1790, "ping", "!")]
    rows = _plain(render_sonar(_view(items=items), 100, 30, window_s=1800, center=180.0))
    text = "\n".join(rows)
    assert "✱" in text and "↓" in text and "∅" in text
    assert text.count("◦") == 1
    assert rows[2][0] == "!"
    lost_row = next(r for r in rows if "∅" in r)
    assert "S-2" in lost_row


def test_solution_only_when_asked_and_turns_marked():
    items = [SolutionTrace("S-1", tuple((t, 300.0) for t in range(0, 1801, 20)), Quality.GOD),
             TargetTurn(900, "S-1", 300.0),
             OwnTurn(1200, 90.0, 150.0), OwnTurn(600, 150.0, 120.0)]
    off = _plain(render_sonar(_view(items=items), 100, 30, center=180.0))
    on = _plain(render_sonar(_view(items=items), 100, 30, center=180.0, show_solution=True))
    braille = lambda rows: sum(1 for r in rows for ch in r if "⠀" < ch <= "⣿")  # noqa: E731
    assert braille(off) == 0 and braille(on) > 20
    assert any("‹gir" in r for r in off)
    margin = [r[1] for r in off]
    assert "↻" in margin and "↺" in margin
    assert any(r.count("╌") > 20 for r in off)


def test_contact_lines_under_the_waterfall():
    lines = [ContactLine("S-1", "jagare", Quality.GOD, 47.0, 2.04, Quality.OSAKER, "threat"),
             ContactLine("S-2", "handelsfartyg", Quality.SAKER, 300.0, None, None, "civil",
                         held=False)]
    rows = _plain(render_sonar(_view(items=lines), 100, 30))
    assert len(rows) == 30
    assert rows[-2].startswith(" S-1") and "bäring 047" in rows[-2]
    assert "drar höger 2,0°/min" in rows[-2] and "lösning osäker" in rows[-2]
    assert "tappad" in rows[-1] and "lösning ingen" in rows[-1]
    many = [ContactLine(f"S-{i}", "okänd", Quality.DALIG, 10.0 * i, 0.0, None) for i in range(12)]
    rows = _plain(render_sonar(_view(items=many), 100, 24))
    assert len(rows) == 24 and rows[-1].strip() == "… och 7 till"


@pytest.mark.slow
def test_sonar_screen_keys_and_words(tmp_path):
    import asyncio

    from ui.app import SubApp
    from ui.chart import ChartScreen
    from ui.sonar import SonarScreen

    async def run():
        app = SubApp(seed=2, log_dir=tmp_path, scenario="jagad-kort")
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.press("enter", "enter")
            await pilot.pause(0.3)
            for _ in range(300):
                app.game.tick()
            await pilot.press(*"sonar", "enter")
            assert isinstance(app.screen, SonarScreen)
            await pilot.pause(0.7)
            body = str(app.screen.query_one("#sonar-body").render())
            assert "◂ nu" in body and "S-1" in body
            head = str(app.screen.query_one("#sonar-head").render())
            assert "SONARRUMMET" in head and "ГИДРОАКУСТИЧЕСКАЯ РУБКА" in head
            await pilot.press("down")
            assert app.screen.relative
            assert app.screen.show_solution              # plottets lösning syns från början
            await pilot.press("up", "minus", "right")
            assert not app.screen.show_solution and app.screen.window_s == 3600 and app.screen.turn == 30
            await pilot.press("space")
            assert app.screen.turn == 0
            app.save_screenshot(str(tmp_path / "sonar.svg"))
            await pilot.press(*"kurs 200", "enter")              # order i vyn
            assert isinstance(app.screen, SonarScreen)
            assert app.game.world.own.state.ordered_course == 200
            await pilot.press("escape")
            assert not isinstance(app.screen, SonarScreen)
            await pilot.press("tab", "tab")   # översikt → central → sjökort → sonar
            assert isinstance(app.screen, ChartScreen)
            await pilot.press("tab")
            assert isinstance(app.screen, SonarScreen)

    asyncio.run(run())


def test_status_bar_contacts_threats_first_in_colour():
    import dataclasses

    from ui.widgets import CONTACT_STYLE, contacts_text
    g = _game("kuba", seed=3)
    s = g.status()
    s = dataclasses.replace(s, contacts_held=("S-2", "S-4", "S-10"),
                            contact_kinds=("threat", "contact", "civil"))
    t = contacts_text(s, 80)
    assert t.plain == " S-2 S-4 S-10"
    assert [sp.style for sp in t.spans] == [CONTACT_STYLE["threat"], CONTACT_STYLE["contact"],
                                            CONTACT_STYLE["civil"]]
    hunted = contacts_text(dataclasses.replace(s, hunted=True), 80)
    assert "blink" in str(hunted.spans[0].style) and "blink" not in str(hunted.spans[1].style)
    assert contacts_text(s, 9).plain == " S-2 +2"


def test_game_orders_held_contacts_by_kind():
    from sim.sonar_view import designation_order
    assert sorted(["S-10", "S-2", "S-1"], key=designation_order) == ["S-1", "S-2", "S-10"]
    g = _game("jagad-kort", seed=2)
    for _ in range(60):
        g.tick()
    s = g.status()
    assert len(s.contact_kinds) == len(s.contacts_held)
    assert set(s.contact_kinds) <= {"threat", "contact", "civil", "benign", "friendly"}
    # bäringsrepeatern: plottets senaste bäring per kontakt, ur kunskapen
    assert len(s.contact_bearings) == len(s.contacts_held)
    for d, b in zip(s.contacts_held, s.contact_bearings):
        assert b == g.knowledge.track(d).last_bearing


def test_render_never_taller_than_asked_with_many_contacts():
    lines = [ContactLine(f"S-{i}", "okänd", Quality.DALIG, 10.0 * i, None, None)
             for i in range(1, 6)]
    v = _view(items=lines)
    for h in range(6, 16):
        assert len(render_sonar(v, 100, h)) == h, h
    assert any("och" in r for r in _plain(render_sonar(v, 100, 9)))


def test_neutral_contacts_are_toned_down_and_threats_win_where_traces_cross():
    from ui.sonar_render import STYLE
    pts = tuple((t, 300.0, 10.0) for t in range(0, 1801, 10))
    items = [BearingTrace("S-2", pts, "civil"), BearingTrace("S-1", pts, "threat"),
             ContactLine("S-1", "jagare", Quality.GOD, 300.0, None, None, "threat"),
             ContactLine("S-2", "handelsfartyg", Quality.SAKER, 300.0, None, None, "civil")]
    lines = render_sonar(_view(items=items), 100, 30, center=300.0)
    styles = {str(span.style) for line in lines[:-2] for span in line.spans
              if any("⠀" < ch <= "⣿" for ch in line.plain[span.start:span.end])}
    assert STYLE["threat"] in styles and not any("#a8b890" in s for s in styles)
    assert any("S-1" in line.plain for line in lines[:-2])        # hotets etikett vid spåret
    civil_row, threat_row = lines[-1], lines[-2]
    whole_dim = lambda row: any(s.start == 0 and s.end >= len(row.plain.rstrip())  # noqa: E731
                                and "dim" in str(s.style) for s in row.spans)
    assert "S-2" in civil_row.plain and whole_dim(civil_row)
    assert "S-1" in threat_row.plain and not whole_dim(threat_row)


# --- torpederna ---------------------------------------------------------------------
from sim.sonar import IncomingTorpedo  # noqa: E402
from sim.sonar_view import TorpedoTrace  # noqa: E402
from sim.stations import SonarRoom, TorpedoRoom  # noqa: E402


def test_own_torpedo_on_the_waterfall_by_tube(perfect_torpedoes):
    """Egen torped: sonars bäringar på vattenfallet med tubens nummer, aldrig sanningens id."""
    g = _game("ovning", seed=1)
    g.command("kurs 0")
    for _ in range(5):
        g.tick()
    room = g.station(TorpedoRoom)
    n = next(t.n for t in room.tubes if t.load)
    g.command(f"eld tub {n} kurs 90")
    for _ in range(120):
        g.tick()
    traces = g.sonar().of(TorpedoTrace)
    assert [t.label for t in traces] == [f"tub {n}"]
    tp = traces[0]
    assert not tp.hostile and len(tp.points) >= 5
    assert all(60 <= b <= 120 for _, b, _ in tp.points)        # den går österut
    truth_ids = {e.id for e in g.world.contacts}
    assert not any(f"'{i}'" in repr(traces) for i in truth_ids)
    rows = _plain(render_sonar(g.sonar(), 100, 30))
    assert any(f"tub {n}" in r for r in rows)


def test_hostile_torpedo_on_the_waterfall():
    """Fientlig torped: sonarrummets bäringar som `torped 1`, dämpad när den tystnat."""
    g = _game("ovning", seed=1)
    sonar = g.station(SonarRoom)
    for k in range(12):
        g.tick()
        sonar._on_incoming(IncomingTorpedo(1, "new" if k == 0 else "bearing", 200.0 + k, 12.0, 120.0))
    tp, = g.sonar().of(TorpedoTrace)
    assert tp.label == "torped 1" and tp.hostile and tp.held and len(tp.points) == 12
    v = _view(now=g.now, items=[tp])
    assert any("torped 1" in r for r in _plain(render_sonar(v, 100, 30, window_s=600)))
    sonar._on_incoming(IncomingTorpedo(1, "lost", 211.0))
    g.invalidate_views()
    tp, = g.sonar().of(TorpedoTrace)
    assert not tp.held
    v = _view(now=g.now, items=[tp])
    lines = render_sonar(v, 100, 30, window_s=600)
    row = next(line for line in lines if "torped 1" in line.plain)
    assert any("dim" in str(span.style) for span in row.spans)


def test_waterfall_labels_keep_a_gap():
    """Två spår tätt intill varandra: etiketterna klistras inte ihop ("S-3S-5")."""
    pts = lambda b: tuple((t, b, 10.0) for t in range(0, 601, 10))
    items = [BearingTrace("S-7", pts(49.0), "threat"), BearingTrace("S-3", pts(65.9), "threat")]
    text = "\n".join(_plain(render_sonar(_view(now=600, items=items), 52, 9, window_s=600)))
    assert "S-7S-3" not in text and "S-3S-7" not in text
    assert "S-7" in text                                    # den första får sin etikett


def test_several_classifications_come_on_one_line():
    """Kaos krig frö 91: konvojen klassades på sex rader samma minut."""
    import random
    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.reports import Quality
    from sim.scenario import build_scenario
    from sim.sonar import ClassificationUpdate
    from sim.stations.sonar_room import SonarRoom
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    sonar = g.station(SonarRoom)
    orig = sonar.sensor.update
    events = [ClassificationUpdate("S-5", "ytfartyg, stort", Quality.GOD),
              ClassificationUpdate("S-6", "ytfartyg, stort", Quality.GOD),
              ClassificationUpdate("S-7", "tankfartyg", Quality.OSAKER)]
    sent = []

    def update(world, xy):
        out = orig(world, xy)
        if not sent:
            sent.append(True)
            out = [*out, *events]
        return out
    sonar.sensor.update = update
    for _ in range(40):
        g.tick()
    many = [r for r in reports if r.type == "sonar.classified.many"]
    assert len(many) == 1 and not [r for r in reports if r.type == "sonar.classified" and "S-5" in r.text]
    assert "S-5 och S-6 är ytfartyg, stort; S-7 är tankfartyg" in many[0].text


# ------------------------------------------------------------------ ljuden i sparfilen (S10)
def _heard_a_lot():
    from sim.events import SoundHeard
    g = _game()
    room = g.station(SonarRoom)
    room.heard, room.marks = [], []
    for k in range(600):
        g.bus.publish(SoundHeard(g.now - 600 + k, "splash" if k % 50 == 0 else "ping", (k * 7.3) % 360, designation="S-1" if k % 3 else None,
                                 se=80.0 if k % 5 == 0 else 20.0))
    assert len(room.heard) == len(room.marks) == 600
    return g, room


def test_the_sounds_are_packed_in_the_save_file_and_nothing_is_lost():
    """I krig var ljuden två tredjedelar av filen, ett objekt var: havet stod still i två sekunder medan de kodades."""
    import json
    from sim.profile import HeardEvent
    from sim.state import load, save
    g, room = _heard_a_lot()
    state = json.loads(json.dumps(save(g), allow_nan=False))
    assert not [o for o in state["objects"] if o["c"] in ("sim.profile:HeardEvent", "sim.sonar_view:HeardMark")]
    g2 = load(state)
    room2 = g2.station(SonarRoom)
    assert room2.heard == room.heard and room2.marks == room.marks and not hasattr(room2, "packed_sounds")
    assert all(type(e.t) is int and type(e.near) is bool for e in room2.heard) and type(room2.heard[0]) is HeardEvent
    assert repr(g2.profile()) == repr(g.profile()) and repr(g2.sonar()) == repr(g.sonar())


def test_sounds_from_before_the_packing_and_from_an_older_version():
    """En fil från före packningen har ljuden i listorna; en äldre version som läst en packad fil låter fältet ligga och hör vidare."""
    g, room = _heard_a_lot()
    state = room.save_state()
    old = {**state, "heard": list(room.heard), "marks": list(room.marks)}
    del old["packed_sounds"]
    new = {**state, "heard": room.heard[-3:], "marks": room.marks[-3:]}
    want = list(room.heard), list(room.marks)
    room.load_state(old)
    assert (room.heard, room.marks) == want
    room.load_state(new)
    assert (room.heard, room.marks) == (want[0] + want[0][-3:], want[1] + want[1][-3:])
    room.heard, room.marks = [], []
    room.load_state(room.save_state())
    assert room.heard == [] and room.marks == []


def test_the_packing_keeps_every_value_as_it_was():
    """None, tider med decimaler och `True` mot `1` kom inte tillbaka som de var, fast modulen lovade det."""
    import json
    from sim.ljudminnet import pack, unpack
    from sim.profile import HeardEvent
    from sim.sonar_view import HeardMark
    from sim.state import load, save
    heard = [HeardEvent(10, "ping", "·", "x", True), HeardEvent(11, "ping", "·", "x", 1), HeardEvent(12.5, "ping", "·", "x", False),
             HeardEvent(13, "ping", "·", "x", 0), HeardEvent(2**70, None, "·", "x")]
    marks = [HeardMark(10, "ping", 12.25, "·", "x"), HeardMark(11, "ping", None, "·", "x", "S-1"), HeardMark(True, "ping", 90, "·", "x")]
    for items, floats in ((heard, ()), (marks, ("bearing",)), (marks[:1], ("bearing",)), ([], ("bearing",))):
        packed = load(json.loads(json.dumps(save(pack(items, floats)), allow_nan=False)))
        assert repr(unpack(type(items[0]) if items else HeardMark, packed, floats)) == repr(items)
