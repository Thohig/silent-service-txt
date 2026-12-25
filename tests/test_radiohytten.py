"""Radiohytten som rum (R4, `sim/stations/radio/cabin.py`): morsen, dechiffreringen, sändningen, Moskva, tavlan."""
import random
import re
import sys
from pathlib import Path

import pytest

from sim import rooms
from sim.broadcasts import BROADCASTS
from sim.dispatch import BASE_S, GROUP_S, SentReport
from sim.events import NuclearOrderRead, TelegramReceived
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.radio import RadioStation
from sim.stations.radio import cabin
from sim.stations.radio.common import RECEIVE_S, VLF_RECEIVE_S


def _game(depth=15.0, key="kuba"):
    g = Game(build_scenario(key, random.Random(1)), seed=1)
    g.command("gå 4")
    g.boat.state.depth = depth
    return g, g.station(RadioStation)


def _view(g):
    g.invalidate_views()
    v = g.rooms()
    return {x.key: x.text for x in v.lines}, {c.name: c for c in v.cues}


def _open(g, st):
    """Sambandstillfället är öppet nu."""
    st.windows = [g.now]
    st._handled = set()
    assert st.window_pending() == 0


def test_the_groups_come_one_by_one_and_then_the_code_book():
    g, st = _game()
    _open(g, st)
    seen = []
    for st._listen in range(1, RECEIVE_S):
        lines, cues = _view(g)
        if "radio.decode" in lines:
            assert "morse" not in cues
            seen.append("decode")
        else:
            assert "morse" in cues
            groups = re.findall(r"\b\d{5}\b", lines["radio.morse"])
            assert len(groups) == min(cabin.GROUPS_SHOWN, st._listen // cabin.GROUP_EVERY_S)
            seen.append("morse")
    assert seen == sorted(seen, reverse=True) and set(seen) == {"morse", "decode"}      # morsen först


def test_the_groups_never_say_whether_there_is_a_telegram():
    """Vad staben har till oss vet ingen i hytten förrän det är läst."""
    texts = []
    for pending in ([], ["FRÅN HUVUDSTABEN. HEMLIGT."]):
        g, st = _game()
        _open(g, st)
        st.hq.queue[:] = pending
        st._listen = 40
        texts.append(_view(g)[0])
    assert texts[0] == texts[1]


def test_the_groups_touch_no_random_stream():
    g, st = _game()
    _open(g, st)
    st._listen = 30
    before = random.getstate(), g.rng_for("radio").getstate()
    a = _view(g)[0]["radio.morse"]
    assert a == _view(g)[0]["radio.morse"] and (random.getstate(), g.rng_for("radio").getstate()) == before


def test_longwave_is_slow():
    g, st = _game(depth=45.0)
    _open(g, st)
    assert "radio.window" in _view(g)[0]                # ingen kabel ute än
    st.cable, st._vlf = True, 60
    lines, cues = _view(g)
    assert "radio.vlf" in lines and "morse" in cues and len(re.findall(r"\d{5}", lines["radio.morse"])) == 3
    st._vlf = VLF_RECEIVE_S - 5
    assert "radio.decode" in _view(g)[0]


def test_the_worry_grows_with_the_transmission():
    g, st = _game()
    r = SentReport(g.now, "full", (0.0, 0.0, 1.0), events=("hit", "photo"))
    st._tx, st._tx_start, st.tx_done_t = r, g.now, g.now + r.duration_s
    lines, cues = _view(g)
    assert "radio.tx.head" in lines and "sandare" in cues and "radio.tx.worry" not in lines
    st._tx_start = g.now - BASE_S - GROUP_S
    lines, _ = _view(g)
    assert f"grupp 2 av {r.groups}" in lines["radio.tx"] and "radio.tx.worry" in lines
    st._tx_start = g.now - 26
    lines, _ = _view(g)
    assert "radio.tx.caught" in lines and "radio.tx.worry" not in lines
    st._tx_start = g.now - 500                          # aldrig fler grupper än rapporten har
    assert f"grupp {r.groups} av {r.groups}" in _view(g)[0]["radio.tx"]


def test_moscow_is_heard_only_when_the_aerial_is_up():
    g, _ = _game()
    said = _view(g)[0]["radio.moscow"]
    assert any(b.sv in said for b in BROADCASTS)
    g.boat.state.depth = 80.0
    lines, _ = _view(g)
    assert "radio.moscow" not in lines and "radio.deaf" in lines


def _at(g, st, second):
    """Så många sekunder in i inslaget (`MOSCOW_EVERY_S`)."""
    g.world.time += -g.now % cabin.MOSCOW_EVERY_S + second


def test_music_between_the_news():
    """Suliko (SU1): i andra halvan av varje inslag. Nyheten räknas som förut, så inget i spelet rörs."""
    from sim.en import saknas
    g, st = _game()
    _at(g, st, 0)
    news = cabin._on_air(st)
    assert "radio.moscow" in _view(g)[0] and "radio.music" not in _view(g)[0] and "kortvagsbrus" in _view(g)[1]
    _at(g, st, cabin.MUSIC_FROM_S)
    lines, cues = _view(g)
    assert "musik: Suliko" in lines["radio.music"] and "radio.moscow" not in lines and "kortvagsbrus" not in cues     # inget brus om musiken
    assert cabin.hears_moscow(st) and news.ru
    assert not saknas(lines["radio.music"])
    _at(g, st, 0)                                       # bruset kommer tillbaka med rösten
    lines, cues = _view(g)
    assert "radio.moscow" in lines and "kortvagsbrus" in cues
    _at(g, st, cabin.MUSIC_FROM_S)
    _open(g, st)                                        # sambandet går före
    assert "radio.music" not in _view(g)[0]


@pytest.mark.parametrize("why", ["hunted", "torpedo_alarm", "at_war", "deep", "speech", "last_days"])
def test_no_music_when_it_is_serious(monkeypatch, why):
    from sim.broadcasts import broadcasts_for
    g, st = _game()
    _at(g, st, cabin.MUSIC_FROM_S)
    assert "radio.music" in _view(g)[0]
    k = g.knowledge
    if why in ("hunted", "torpedo_alarm"):
        monkeypatch.setattr(type(k), why, lambda self, now: True)
    elif why == "at_war":
        monkeypatch.setattr(type(k), "at_war", lambda self: (True, None))
    elif why == "speech":
        monkeypatch.setattr(type(st), "_speech_waits", lambda self: True)
    elif why == "deep":
        g.boat.state.depth = 80.0
    else:
        monkeypatch.setattr(cabin, "_on_air", lambda st: broadcasts_for(27)[0])
    assert "radio.music" not in _view(g)[0]


def test_moscow_silent_is_nobody_speaking():
    g, _ = _game(key="konvoj")                          # den 28 oktober: bara bärvåg
    lines, _ = _view(g)
    assert "»" not in lines["radio.moscow.silent"] and "radio.moscow" not in lines


def test_moscow_in_the_loudspeaker_is_not_silence():
    """Zampoliten räknar Moskvas tystnad (`war.held_down`): det kaptenen hör i radiohytten räknas."""
    g, st = _game()
    st.moscow_t = -5000
    st.update()
    assert st.moscow_t == g.now
    st.moscow_t = -5000
    g.boat.state.depth = 80.0                           # antennen under vattnet
    st.update()
    assert st.moscow_t == -5000
    g.boat.state.depth = 15.0
    g.command("gå centralen")
    st.update()
    assert st.moscow_t == -5000                         # ingen satt i hytten
    g, st = _game(key="konvoj")                         # den 28 oktober: bara bärvåg
    st.moscow_t = -5000
    st.update()
    assert st.moscow_t == -5000


def test_the_board_knows_what_we_have_heard():
    g, st = _game(depth=80.0)
    first = _view(g)[0].get("radio.board", "")
    assert "radio.war" not in _view(g)[0] or g.knowledge.at_war()[0]
    g.world.time += 5 * 86400                           # nere hela tiden: tavlan är den gamla
    assert _view(g)[0].get("radio.board", "") == first
    g.boat.state.depth = 15.0
    st.update()
    assert _view(g)[0]["radio.board"] != first          # uppe: nyheterna har kommit
    g.bus.publish(NuclearOrderRead(g.now, None, True, "telegram 3"))
    assert "krig" in _view(g)[0]["radio.war"]


def test_the_board_keeps_the_news_when_the_boat_dives():
    g, st = _game(depth=80.0)
    g.world.time += 5 * 86400
    g.boat.state.depth = 15.0
    st.update()
    up = _view(g)[0]["radio.board"]
    g.boat.state.depth = 80.0
    st.update()
    assert _view(g)[0]["radio.board"] == up
    g.world.time += 5 * 86400                           # det som hänt sedan dess vet ingen
    assert _view(g)[0]["radio.board"] == up


def test_the_board_starts_on_the_day_of_the_order():
    """En båt som går in senare i ett världshav: havet började den 20, ordern är skriven den 27."""
    g, _ = _game(depth=80.0)
    sc = g.scenario
    sc.start_day, sc.secret_order = 20, "DATUM: 20 OKTOBER 1962"
    early = _view(g)[0].get("radio.board", "")
    sc.secret_order = "DATUM: 27 OKTOBER 1962"
    assert _view(g)[0]["radio.board"] != early


def test_the_dot_goes_out_when_the_boat_goes_down_in_the_window():
    g, st = _game()
    _open(g, st)
    st._listen = 10
    dot = lambda: any(x.level == "dot" for x in st.room_items("central"))      # noqa: E731
    assert dot()
    g.boat.state.depth = 80.0
    assert not dot()
    g.boat.state.depth, st.cable, g.boat.state.speed = 40.0, True, 3.0
    assert dot()


def test_a_fresh_telegram_lies_on_the_table():
    g, st = _game()
    assert "radio.fresh" not in _view(g)[0]
    g.bus.publish(TelegramReceived(g.now, "FRÅN HUVUDSTABEN.", "telegram", 1))
    assert "radio.fresh" in _view(g)[0]


def test_a_broken_radio_is_silent():
    g, st = _game()
    _open(g, st)
    st._listen = 20
    g.boat.sys.health["radio"] = 0.1
    lines, cues = _view(g)
    assert "radio.broken" in lines and "morse" not in cues and "radio.moscow" not in lines


def test_a_real_window_from_start_to_telegram():
    """Hela vägen i spelet: tillfället öppnar medan kaptenen står i hytten, morsen, kodboken, telegrammet."""
    g, st = _game()
    st.windows = [g.now + 5]
    seen = []
    for _ in range(RECEIVE_S + 30):
        g.boat.state.depth = g.boat.state.ordered_depth = 15.0
        g.tick()
        for k in _view(g)[0]:
            if k not in seen:
                seen.append(k)
    assert seen.index("radio.morse") < seen.index("radio.decode")


def test_the_lines_are_only_for_the_cabin():
    g, _ = _game()
    g.command("gå 1")
    assert not any(k.startswith("radio.") for k in _view(g)[0])
    assert all(k in rooms.TEXT for k in ("radio.morse", "radio.decode", "radio.tx.worry", "radio.moscow", "radio.board"))


def test_the_client_knows_which_broadcasts_are_recorded(monkeypatch, tmp_path):
    """Radiohyttens sändningar spelas ur en inspelning när den finns (web/ljud.py, ljud/moskva.ts); annars text som förut."""
    import numpy as np
    from ui import menu_audio
    from web import exportera, ljud
    from web.spela_in_radio import write_wav
    monkeypatch.setattr(menu_audio, "RECORDINGS", tmp_path)
    assert exportera.sound()["moskva"]["inslag"] == [] and set(ljud.radio()) == {"kennedy", "suliko"}      # hans egen röst, ingen talsyntes
    b = next(b for b in BROADCASTS if b.ru)
    path = menu_audio.recording_path(b.ru)
    write_wav(path, np.sin(np.arange(11025) / 5) * 0.5, menu_audio.RECORDING_RATE)
    m = exportera.sound()["moskva"]
    assert m["inslag"] == [[b.sv, path.stem]] and list(ljud.radio()) == [path.stem, "kennedy", "suliko"]
    before, after = m["rad"]
    assert rooms.text("radio.moscow", {"text": b.sv}) == before + b.sv + after      # klienten finner texten i raden


@pytest.mark.parametrize("area", ["karibien", "clyde", "nord3", "norska"])
@pytest.mark.parametrize("phase", ["fred", "krig"])
def test_the_cabin_opens_at_antenna_depth_in_every_sea(area, phase):
    """Med krisen dag för dag (`World.epoch`) väljer högtalaren ur `krisdagar`: ett namn som saknades fällde klockan, och havet för alla."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))
    from skytt import sea_game
    g = sea_game(area, 7, phase)
    assert g.world.epoch is not None
    g.command("gå 4")
    g.boat.state.depth = 15.0
    st = g.station(RadioStation)
    _view(g)
    assert cabin._on_air(st) is not None and cabin.hears_moscow(st) in (True, False)
    g.tick()
    _view(g)
