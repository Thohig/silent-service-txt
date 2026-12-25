"""Suliko på Radio Moskva (SU1, `web/suliko.py`): melodins takter, att den hörs genom bruset, och att klippet är detsamma varje gång."""
import numpy as np
import pytest

from ui.ambience import RATE
from ui.menu_audio import midi
from ui.menutext import BULLETINS, RADIO_EVERY_S, radio_show_s
from web import ljud, suliko

RADIO_PAD_S = 0.3           # `radio_voice` lägger till så mycket tystnad först


@pytest.fixture(scope="module")
def clip():
    return suliko.clip()


def test_every_bar_is_four_beats():
    bars, n = suliko.score()
    assert n == 1 + 12 + 8
    for _verse, notes, chords in bars:
        assert len(chords) == 4 and (not notes or sum(b for _, b in notes) == 4)


def test_the_tune_note_by_note():
    """Mot trycket från 1937 (web/README.md): första versen, i C-dur."""
    first = [name for bar in suliko.VERSE + suliko.REFRAIN for name, _ in bar if name]
    assert " ".join(first) == ("G4 G4 E4 F4 G4 A4 F4 G4 B4 B4 B4 B4 B4 D5 B4 C5 "
                               "C5 C5 B4 C5 D5 C5 B4 A4 B4 A4 G4 A4 A4 G4 G4 F4 G4 F4 E4")


def test_the_second_voice_is_under_the_tune_and_in_the_chord():
    for name, tones in suliko.CHORD.items():
        for m in range(64, 75):
            s = suliko.second(m, name)
            assert 3 <= m - s <= 12 and s % 12 in tones


def test_the_tune_is_heard_through_the_radio(clip):
    """Vid varje ton är melodins egen tonhöjd starkast (grundtonen och två övertoner) bland grannarna en kvint åt var håll."""
    size = 1 << 16
    for _verse, at, length, m in suliko.melody():
        a = at + RADIO_PAD_S
        x = clip[int((a + 0.02) * RATE):int((a + 0.95 * length) * RATE)]
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))

        def strength(q):
            f = midi(q) * size / RATE
            return sum(spec[int(f * k * 0.99):int(f * k * 1.01) + 1].max() / k ** 0.5 for k in (1, 2, 3))
        assert max(range(m - 7, m + 8), key=strength) == m, (at, m)


def test_the_clip_is_the_same_every_time_and_small(clip):
    assert np.array_equal(clip, suliko.clip())
    assert np.isfinite(clip).all() and np.max(np.abs(clip)) <= 0.8 + 1e-9
    assert len(ljud.encode(clip, RATE)) < 5e5
    voice = ljud.radio()["kennedy"]
    level = lambda x: np.sqrt(np.mean(x ** 2))
    assert 0.6 < level(clip) / level(voice) < 1.2       # inte starkare än rösterna


def test_it_ends_before_the_next_bulletin(clip):
    longest = max(radio_show_s(BULLETINS[i]) for i in suliko.MENU_AFTER)
    assert longest + suliko.MENU_PAUSE_S + suliko.MENU_START_S + len(clip) / RATE < RADIO_EVERY_S
    assert max(suliko.MENU_AFTER) < len(BULLETINS) - 1
