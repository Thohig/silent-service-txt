"""Kennedys tal till nationen (KT1, `sim/kennedy.py`, `stations/radio/president.py`): vem som hör det, när, och bandet i radiohytten."""
import random

import pytest

from sim import kennedy, rooms
from sim.en import formulera, saknas, tr
from sim.en.ord_radio import KENNEDY
from sim.epok import CRISIS, CRISIS_W, PEACE, WAR
from sim.events import Boarded, ReportDelivered
from sim.game import Game
from sim.krisdagar import moscow
from sim.scenario import build_scenario
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer
from test_epoken import _sea, _step

UP, DEEP = 15.0, 100.0


def _world(depths, seed=6, before=30, key="norska"):
    """Haven strax före krisen: båtarna på sina djup, och det var och en hör."""
    sea, games, th = _sea(key, boats=len(depths) if len(depths) > 1 else 2, seed=seed)
    sea.world.time = CRISIS_W - before
    sea.world.contacts.clear(), sea.world.ais.clear()           # tomt hav: hoten prövas för sig
    sea.world.spawners.clear()                                  # bara epoken går (`_run`)
    out = {}
    for i, g in enumerate(games):
        out[g.boat.id] = []
        g.bus.subscribe(ReportDelivered, lambda e, b=g.boat.id: out[b].append((e.t, e.report)))
        g.bus.publish(Boarded(sea.world.time))
        g.station(RadioStation).windows = []
        g.knowledge.fleet.phase = PEACE                         # som ordern vid inträdet säger
        _depth(g, depths[i] if i < len(depths) else DEEP)
    return sea, games, th, [out[g.boat.id] for g in games]


def _depth(g, d):
    g.boat.state.depth = g.boat.state.ordered_depth = d


def _run(games, s):
    held = [g.boat.state.ordered_depth for g in games]
    for _ in range(s):
        for g, d in zip(games, held):
            _depth(g, d)
            g.tick()
        w = games[0].world
        if w.time % 10 == 0:
            _step(w, games[0].scenario.theatre)


def _said(out, prefix="radio.kennedy"):
    return [r for _, r in out if r.type.startswith(prefix)]


def test_the_aerial_up_hears_it_once_and_the_deep_boat_hears_nothing():
    sea, games, th, (up, deep) = _world([UP, DEEP])
    _run(games, 25)
    games[0].set_time_scale(4)
    _run(games, 215)
    assert sea.world.epoch.phase == CRISIS
    (r,) = _said(up)
    assert r.type == "radio.kennedy" and r.data["clip"] == kennedy.CLIP and r.data["text"] == kennedy.TEXT
    assert not _said(deep)
    # inget larm: havets takt är kaptenernas, och texten är hel på en gång
    assert not r.alarm and r.kind == "info" and games[0].time_scale == 4
    assert [t.kind for t in games[0].knowledge.telegrams] == ["washington"]


def test_the_deep_boat_gets_it_in_brief_when_the_aerial_comes_up_and_can_play_the_tape():
    sea, games, th, (_, deep) = _world([UP, DEEP])
    _run(games, 60)
    g = games[1]
    g.command("kennedys tal")
    _run(games, 5)
    assert [r.data["reason"] for r in _said(deep, "radio.refused")] == ["vi har inget sådant band"]
    sea.world.time += kennedy.SPEECH_S
    _depth(g, UP)
    _run(games, 60)
    (r,) = _said(deep)
    assert r.type == "radio.kennedy.short" and "karantän" in r.text and "clip" not in r.data
    _depth(g, DEEP)                                 # bandet går också på djupet; texten står i loggen första gången
    for _ in range(2):
        g.command("kennedys tal")
        _run(games, 5)
    again = _said(deep, "radio.kennedy.again")
    assert [r.data.get("text") for r in again] == [kennedy.TEXT, None] and all(r.data["clip"] for r in again)


@pytest.mark.parametrize("early, boats, clock", [(4 * 3600, [], False), (4 * 3600, [["norska", "K-1"]], True), (0, [], True)])
def test_the_time_of_the_speech_is_never_a_time_before_it(early, boats, clock):
    """Ett hav från version 9, där krisen kom klockan 19.00 UTC: han talade klockan 23.00. Tippade spelarna krisen är det när den kom."""
    sea, games, th, (_, deep) = _world([UP, DEEP])
    _run(games, 60)
    ep = sea.world.epoch
    ep.phase_t -= early
    ep.steps = [{"phase": CRISIS, "t": ep.phase_t, "boats": boats, "shots": 0, "sunk": 0}]
    sea.world.time += kennedy.SPEECH_S
    _depth(games[1], UP)
    _run(games, 60)
    (r,) = _said(deep)
    assert r.type == "radio.kennedy.short" and (", kl " in r.text) == clock and ("clock" in r.data) == clock
    formulera(r)
    assert ("addressed the nation at " in r.text) == clock and "None" not in r.text


def test_the_one_who_comes_up_while_he_speaks_hears_him():
    sea, games, th, (_, deep) = _world([UP, DEEP])
    _run(games, 300)
    _depth(games[1], UP)
    _run(games, 40)
    assert [r.type for r in _said(deep)] == ["radio.kennedy"]


def test_it_waits_while_the_enemy_is_near_and_is_told_afterwards(monkeypatch):
    sea, games, th, (up, _) = _world([UP, DEEP])
    near = [("S-1", 2.0)]
    monkeypatch.setattr(games[0].station(RadioStation), "_threat_near", lambda *a, **k: near[0])
    _run(games, 120)
    assert not _said(up)
    near[0] = None
    _run(games, 10)
    assert [r.type for r in _said(up)] == ["radio.kennedy"]


@pytest.mark.parametrize("after, told", [(60, "radio.kennedy"), (kennedy.SPEECH_S, "radio.kennedy.short")])
def test_nobody_is_spoken_to_while_the_captain_is_away(after, told):
    """Starpom har befälet och kaptenen är i hytten eller utloggad (`Seat.hand_over`): talet hölls för ett tomt rum, och den som
    kom tillbaka fick aldrig veta det."""
    sea, games, th, (up, _) = _world([UP, DEEP])
    games[0].command("starpom har befälet")
    _run(games, 60)
    assert games[0].station(FirstOfficer).in_command and not _said(up)
    sea.world.time += after
    games[0].command("jag tar befälet")
    _run(games, 40)
    assert [r.type for r in _said(up)] == [told]


def test_a_boat_that_rested_over_the_speech_is_told_when_the_captain_returns():
    sea, games, th, (up, _) = _world([UP, DEEP])
    sea.rest(0)
    _run(games[1:], 60)
    sea.world.time += kennedy.SPEECH_S
    sea.wake(0)
    _depth(games[0], UP)
    _run(games, 40)
    assert [r.type for r in _said(up)] == ["radio.kennedy.short"]


def test_after_a_day_it_is_no_news_and_moscow_does_not_wait_for_it(monkeypatch):
    """Fienden nära hela dygnet, eller aldrig på antenndjup: Moskvas nyheter väntade på talet så länge hotet stod kvar."""
    sea, games, th, (up, deep) = _world([UP, DEEP])
    monkeypatch.setattr(games[0].station(RadioStation), "_threat_near", lambda *a, **k: ("S-1", 2.0))
    _run(games, 60)
    sea.world.time += kennedy.NEWS_S
    _run(games, 90)
    assert not _said(up) and not _said(deep) and _said(up, "radio.moscow")
    games[1].command("kennedys tal")                # men bandet finns
    _run(games, 5)
    assert [r.type for r in _said(deep)] == ["radio.kennedy.again"]


def test_the_tape_is_silent_while_we_are_hunted(monkeypatch):
    sea, games, th, (up, _) = _world([UP, DEEP])
    monkeypatch.setattr(type(games[0].knowledge), "hunted", lambda self, now: True)
    _run(games, 120)
    assert not _said(up)
    games[0].station(RadioStation).speech = "known"
    games[0].command("kennedys tal")
    _run(games, 5)
    assert _said(up, "radio.refused")[-1].data["reason"].startswith("fienden har oss")


def test_he_speaks_before_the_staffs_telegram_also_in_an_open_window():
    sea, games, th, (up, _) = _world([UP, DEEP])
    st = games[0].station(RadioStation)
    st.windows = [CRISIS_W - 5]
    for known in (st._handled, st._closed, st._prewarned, st._opened):
        known.clear()
    _run(games, 200)
    assert [r.type for _, r in up if r.type == "radio.kennedy" or "KARANTÄN" in r.data.get("text", "")] == ["radio.kennedy", "radio.message"]


def test_moscow_answers_the_day_after():
    sea, games, th, (up, _) = _world([UP, DEEP])
    ep = sea.world.epoch
    _run(games, 200)
    assert not _said(up, "radio.moscow") and "blockad" not in moscow(ep, sea.world.time)[0].sv
    sea.world.time = CRISIS_W + kennedy.MOSCOW_ANSWERS_S        # 23 oktober 00.00 UTC
    _run(games, 80)
    (r,) = _said(up, "radio.moscow")
    assert "blockad" in r.data["text"] and len(_said(up)) == 1


def test_a_boat_that_enters_afterwards_has_the_tape_but_no_news_and_a_war_ends_it():
    sea, games, th, (_, deep) = _world([UP, DEEP])
    _run(games, 60)
    g = games[1]
    g.bus.publish(Boarded(sea.world.time))
    _depth(g, UP)
    _run(games, 60)
    assert not _said(deep) and g.station(RadioStation).speech == "known"
    sea, games, th, (_, deep) = _world([UP, DEEP])
    _run(games, 60)
    sea.world.epoch.phase = WAR
    _depth(games[1], UP)
    _run(games, 60)
    assert not _said(deep)


def test_the_state_survives_a_save_and_an_old_file_reads():
    sea, games, th, _ = _world([UP, DEEP])
    _run(games, 60)
    state = games[0].to_state()
    radio = Game.from_state(state).station(RadioStation)
    assert radio.speech == "live" and radio.speech_logged and radio._speech_waits() is False
    assert RadioStation.speech is None and RadioStation.speech_up_t is None       # klassvärdena för filer från före talet


def test_a_boat_already_in_the_crisis_when_the_server_is_updated_gets_the_brief_once():
    """En sparfil från före talet: krisen började redan 19.00 och båten vet inget om bandet."""
    sea, games, th, (up, _) = _world([UP, DEEP])
    _run(games, 60)
    st = games[0].station(RadioStation)
    vars(st).pop("speech", None), vars(st).pop("speech_logged", None)
    sea.world.epoch.phase_t = sea.world.time - 7200
    n = len(up)
    _run(games, 120)
    assert [r.type for r in _said(up[n:])] == ["radio.kennedy.short"]


def test_the_radio_room_has_his_voice_and_then_the_tape():
    sea, games, th, _ = _world([UP, DEEP])
    g = games[0]
    g.station(FirstOfficer).captain_at = "radiohytt"
    keys = lambda: [x.key for x in g.rooms().lines if hasattr(x, "key")]
    board = lambda: " ".join(getattr(x, "text", "") for x in g.rooms().lines if getattr(x, "key", "") == "radio.board")
    _run(games, 10)
    assert "radio.kennedy.tape" not in keys() and "karantän" not in board()      # den 22, men inte utlyst än
    _run(games, 50)
    assert {"radio.kennedy", "radio.kennedy.tape"} <= set(keys()) and "radio.moscow" not in keys()
    _run(games, 90)
    assert "radio.kennedy" not in keys() and "radio.kennedy.tape" in keys() and "karantän" in board()


def test_the_scenarios_have_no_speech():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    assert g.world.epoch is None
    g.command("kennedys tal")
    st = g.station(RadioStation)
    st._speech_watch()
    assert st.speech is None


def test_in_english_it_is_the_words_he_said():
    assert tr(kennedy.TEXT) == "\n".join(KENNEDY) and len(KENNEDY) == len(kennedy.PARTS)
    assert "strict quarantine" in tr(kennedy.TEXT)
    for key in ("radio.kennedy", "radio.kennedy.tape"):
        assert not saknas(rooms.text(key, {}))


@pytest.mark.parametrize("text", ["kennedys tal", "kennedy", "spela bandet", "spela kennedys tal"])
def test_the_order(text):
    _plays(text)


@pytest.mark.parametrize("text", ["kennedy's speech", "kennedy\u2019s speech", "Kennedy\u2019s speech", "play the tape"])
def test_the_order_in_english_also_with_the_phones_curly_apostrophe(text):
    _plays(text)


def _plays(text):
    from sim.stations.radio.common import PlaySpeech
    sea, games, *_ = _sea("clyde", boats=2)
    assert isinstance(games[0].registry.parse(text), PlaySpeech)
