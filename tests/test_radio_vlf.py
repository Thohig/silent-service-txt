"""Långvågen: flytkabeln tar emot på djupet (L2)."""
import random

import pytest

from sim.advice import EVASIONS, EVERYTHING, Concern, Followed, Level
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario, default_scenario
from sim.stations.radio import (RECEIVE_S, VLF_RECEIVE_S, VLF_SLOW_KN, VLF_UP_DEPTH,
                                RadioStation)


def _game(seed=3, key=None):
    sc = build_scenario(key, random.Random(seed)) if key else default_scenario(random.Random(seed))
    g = Game(sc, seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _at(g, depth, speed):
    st = g.world.own.state
    st.depth = depth
    st.order_depth(depth)
    st.speed = speed
    st.order_speed(speed)


def _window_in(g, s=30):
    radio = g.station(RadioStation)
    radio.windows = [g.now + s]
    return radio


def _run(g, n):
    for _ in range(n):
        g.tick()


def test_cable_receives_at_depth_slowly():
    g, reports = _game()
    _at(g, 40, 3)
    radio = _window_in(g)
    _run(g, 30 + RECEIVE_S + 5)
    assert any(r.type == "radio.cable.out" for r in reports)
    assert radio.cable
    assert not any(r.type == "radio.message" for r in reports)     # långvågen är långsam
    _run(g, VLF_RECEIVE_S)
    msgs = [r for r in reports if r.type == "radio.message"]
    assert msgs and msgs[0].data["via"] == "vlf" and "på långvåg" in msgs[0].text
    assert not radio.cable                                          # kabeln in när det är mottaget


def test_cable_is_dragged_under_at_speed():
    g, reports = _game()
    _at(g, 40, 8)
    _window_in(g)
    _run(g, 30 + VLF_RECEIVE_S + 10)
    assert not any(r.type == "radio.message" for r in reports)
    fast = [r for r in reports if r.type == "radio.cable.fast"]
    assert fast and fast[0].data["order"] == f"fart {VLF_SLOW_KN}"


def test_too_deep_for_the_cable_gets_a_suggestion_to_come_up():
    g, reports = _game()
    _at(g, 100, 4)
    _window_in(g, 700)
    _run(g, 120)
    pre = [r for r in reports if r.type == "radio.prewarn_vlf"]
    assert pre and pre[0].data["order"] == f"djup {VLF_UP_DEPTH}"
    assert g.station(RadioStation).up_depth() == 50


def test_fast_boat_gets_the_mast_instead():
    """Vi följer eller anfaller i hög fart: antenndjup (masten i vilken fart som helst)."""
    g, reports = _game()
    _at(g, 100, 8)
    _window_in(g, 700)
    _run(g, 120)
    pre = [r for r in reports if r.type == "radio.prewarn_vlf"]
    assert pre and pre[0].data["order"] == "antenndjup" and "masten" in pre[0].text


def test_report_order_still_wants_the_mast():
    g, reports = _game(2, key="kuba-kort")
    radio = g.station(RadioStation)
    _at(g, 100, 3)
    radio.windows = [g.now + 30]
    radio._prewarned.clear()
    _run(g, 5)
    assert radio.up_depth() == 30
    assert radio._up_order()[0] == "periskopdjup"          # rapporten ska sändas: inte bara antenndjup


def test_no_cable_under_the_ice(monkeypatch):
    g, reports = _game()
    monkeypatch.setattr(RadioStation, "masts_free", property(lambda self: False))
    _at(g, 40, 3)
    radio = _window_in(g)
    _run(g, 30 + VLF_RECEIVE_S + 10)
    assert any(r.type == "radio.ice" for r in reports)
    assert not radio.cable and not any(r.type == "radio.message" for r in reports)


# --- L3: mottagningens kvalitet ---------------------------------------------------------

def test_garbled_by_day_too_fast_and_too_deep_then_whole_after_the_fix():
    g, reports = _game(seed=1)     # ett frö där sonar inte har en ny kontakt före telegrammet i kön (Karibiens fasta kort, 7.3)
    g.world.env.is_day = lambda t: True
    _at(g, 45, 4.5)
    radio = _window_in(g)
    _run(g, 30 + VLF_RECEIVE_S + 5)
    gb = [r for r in reports if r.type == "radio.garbled"]
    assert gb and "░" in gb[0].data["text"] and gb[0].data["telegram"] == "?"
    assert gb[0].data["order"] == f"djup {VLF_UP_DEPTH} och fart {VLF_SLOW_KN}"
    assert "dagsljus" in gb[0].text and not any(r.type == "radio.message" for r in reports)
    assert radio.cable                                          # lyssnar vidare
    _at(g, 40, 3)
    _run(g, VLF_RECEIVE_S + 5)
    msgs = [r for r in reports if r.type == "radio.message"]
    assert msgs and "░" not in msgs[0].data["text"]
    assert len([r for r in reports if r.type == "radio.garbled"]) == 1   # sagt en gång per fönster


@pytest.mark.parametrize("why", ["hunted", "echo"])
def test_garbled_is_said_without_advice_while_a_danger_is_on(why):
    """Karibien, kris, frö 1 (provköraren 2026-12-28): vakthavandes djup 130 mot pingarna följdes, och 12 s senare föreslog radion
    djup 40 och fart 3. Under jakt spärrar faran rådet (a); med bara ekot står det följda rådet fast (c). Beskedet sägs ändå."""
    g, reports = _game(seed=1)
    g.world.env.is_day = lambda t: True
    _at(g, 45, 4.5)
    radio = _window_in(g)
    _run(g, 30)
    danger = Concern(Level.ESCAPE, why, g.now, EVERYTHING if why == "hunted" else (), last=g.now, answers=EVASIONS)
    radio.concerns = lambda: [danger]
    g.followed = (Followed("depth", 130.0, g.now, Level.ESCAPE, "off.suggest.shake"),)
    _run(g, VLF_RECEIVE_S + 5)
    gb = [r for r in reports if r.type == "radio.garbled"]
    assert len(gb) == 1 and "░" in gb[0].data["text"]
    assert "order" not in gb[0].data and gb[0].kind != "suggest" and "Föreslår" not in gb[0].text
    assert "omsändningen" in gb[0].text and radio.cable                 # lyssnar vidare som förut


def _garbled_after(followed=(), lately=()):
    """Stympat på 45 m i 4,5 knop i dagsljus, utan någon fara, med råden som nyss följts (`followed`) eller getts (`lately`)."""
    g, reports = _game(seed=1)
    g.world.env.is_day = lambda t: True
    _at(g, 45, 4.5)
    radio = _window_in(g)
    _run(g, 30 + VLF_RECEIVE_S - 12)
    assert g.danger_now() is None
    g.followed = tuple(Followed(axis, new, g.now - ago, level, mark) for axis, new, ago, level, mark in followed)
    g.lately = tuple(Followed(axis, new, g.now - ago, level, mark) for axis, new, ago, level, mark in lately)
    _run(g, 30)
    gb = [r for r in reports if r.type == "radio.garbled"]
    assert len(gb) == 1 and "░" in gb[0].data["text"] and "omsändningen" in gb[0].text and radio.cable
    return gb[0]


@pytest.mark.parametrize("mark, level", [("off.suggest.shake", Level.ESCAPE), ("radio.suggest.leave", Level.ESCAPE),
                                         ("nav.suggest.shoal", Level.SAVE), ("radio.clear", Level.MISSION)])
def test_garbled_is_said_without_advice_after_a_followed_advice_with_no_danger_on(mark, level):
    """Granskningen 2026-12-28 (Karibien, kris, frö 108 och 112): tolv sekunder efter ett följt "djup 200" mot jagarna var ingen fara
    registrerad just då (`danger_now` None), och radion föreslog djup 40 och fart 3. Det följda rådet står fast ändå (c)."""
    r = _garbled_after(followed=[("depth", 200.0, 12, level, mark)])
    assert "order" not in r.data and r.kind != "suggest" and "Föreslår" not in r.text


def test_garbled_is_said_without_advice_right_after_another_way():
    """… och i världen inte heller minuten efter ett råd åt ett annat håll (g), vad det än gällde: "vi har lyssnat, djup 280"
    och elva sekunder senare "djup 40 och fart 3" (frö 105). Regel (c) gäller inte där: rådet är på en lägre nivå än radions."""
    low = [("depth", 280.0, 12, Level.LEARN, "radio.listened")]
    assert _garbled_after(followed=low).data.get("order") == f"djup {VLF_UP_DEPTH} och fart {VLF_SLOW_KN}"     # utan (g): som förut
    r = _garbled_after(followed=low, lately=low)
    assert "order" not in r.data and r.kind != "suggest"


def test_garbled_still_advises_when_the_followed_advice_is_old_or_the_same():
    """Utan fara och utan ett råd som står fast kommer rådet som förut: också efter radions eget "djup 50, fart 3"."""
    order = f"djup {VLF_UP_DEPTH} och fart {VLF_SLOW_KN}"
    for followed in ([], [("depth", 200.0, 700, Level.ESCAPE, "off.suggest.shake")],
                     [("depth", 50.0, 12, Level.MISSION, "radio.prewarn_vlf")]):
        r = _garbled_after(followed=followed)
        assert r.kind == "suggest" and r.data["order"] == order, followed


def test_night_makes_up_for_depth():
    for day, whole in ((True, False), (False, True)):
        g, reports = _game()
        g.world.env.is_day = lambda t, day=day: day
        _at(g, 48, 3)
        _window_in(g)
        _run(g, 30 + VLF_RECEIVE_S + 5)
        assert any(r.type == "radio.message" for r in reports) == whole, day
        assert any(r.type == "radio.garbled" for r in reports) != whole, day


def test_garble_keeps_the_length_and_loses_some_groups():
    from sim.stations.radio import garble
    text = "FRÅN HUVUDSTABEN. GÅ TILL KVADRAT 7 OCH INVÄNTA ORDER."
    for seed in range(20):
        out = garble(text, random.Random(seed))
        assert len(out) == len(text) and "░" in out
        assert out != "░" * len(text)


# --- L4: vyerna --------------------------------------------------------------------------

def test_profile_and_panel_show_the_cable():
    from ui.profile_render import render_profile
    g, reports = _game()
    _at(g, 40, 3)
    _window_in(g, 60)
    _run(g, 5)
    view = g.profile()
    assert any(lv.label == "flytkabel" and lv.depth == 50 for lv in view.levels) and not view.cable
    _run(g, 120)
    view = g.profile()
    assert view.cable
    text = "\n".join(t.plain for t in render_profile(view, 100, 30))
    assert "╎" in text and "flytkabel" in text
    gauges = [i for i in g.systems().items if getattr(i, "label", "") == "Samband"]
    assert gauges and "kabeln ute" in gauges[0].text
