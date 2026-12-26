"""Suliko på Radio Moskva (SU1, `web/suliko.py`): melodins takter, körens sats, att melodin hörs över allt annat, och att klippet är
detsamma varje gång."""
import itertools

import numpy as np
import pytest

from ui.ambience import RATE
from ui.menu_audio import midi
from web import ljud, suliko

RADIO_PAD_S = 0.3           # `radio_voice` lägger till så mycket tystnad först


@pytest.fixture(scope="module")
def clip():
    return suliko.mono()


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


def _voicings():
    """Körens fyra toner varje gång någon av dem byter: (slaget, tonerna från den djupaste)."""
    lines = [[note for phrase in part for note in phrase] for part in suliko.parts()]
    for b in sorted({at for line in lines for at, _, _ in line}):
        now = [next((m for at, beats, m in line if at <= b < at + beats), None) for line in lines]
        if None not in now:
            yield b, now


def test_the_choir_stays_in_its_range_and_in_the_chord():
    chords = [c for _, _, cs in suliko.score()[0] for c in cs]
    for b, tones in _voicings():
        assert tones == sorted(tones), (b, "stämmorna korsar varandra")
        under = tones[:3] if suliko._sung(int(b // 4)) else tones                    # tenorernas melodi har egna genomgångstoner
        assert all((m - suliko.KEY) % 12 in suliko.CHORD[chords[int(b)]] for m in under), b
        assert tones[1] - tones[0] >= 3 and tones[2] - tones[1] <= 12 and tones[3] - tones[2] <= 12, b
        for m, (low, high) in zip(tones, suliko.RANGE):
            assert low <= m <= high, (b, m)


def test_the_choir_has_no_parallel_fifths_or_octaves():
    """Mellan alla fyra stämmorna, och mellan den djupaste och den som har melodin i versen."""
    def moves(a, b):
        return a[0] != b[0] and a[1] != b[1] and (a[1] - a[0]) % 12 in (0, 7) and (a[1] - a[0]) % 12 == (b[1] - b[0]) % 12
    voicings = list(_voicings())
    for (_, before), (b, after) in itertools.pairwise(voicings):
        for i, j in itertools.combinations(range(4), 2):
            assert not moves((before[i], before[j]), (after[i], after[j])), (b, suliko.VOICES[i], suliko.VOICES[j])
    times = suliko.beat_times()
    tune = [(int(np.searchsorted(times, at + 1e-6)) - 1, m) for who, at, _, m in suliko.melody() if who != "kör"]
    bass = lambda b: [tones[0] for at, tones in voicings if at <= b][-1]
    for (b0, m0), (b1, m1) in itertools.pairwise(tune):
        assert not moves((bass(b0), m0), (bass(b1), m1)), b1


def test_the_tune_is_heard_through_the_radio(clip):
    """Vid varje ton är melodins egen tonhöjd starkast (grundtonen och två övertoner) bland grannarna en kvint åt var håll."""
    size = 1 << 16
    for _who, at, length, m in suliko.melody():
        a = at + RADIO_PAD_S
        x = clip[int((a + 0.02) * RATE):int((a + 0.95 * length) * RATE)]
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))

        def strength(q):
            f = midi(q) * size / RATE
            return sum(spec[int(f * k * 0.99):int(f * k * 1.01) + 1].max() / k ** 0.5 for k in (1, 2, 3))
        assert max(range(m - 7, m + 8), key=strength) == m, (at, m)


def test_the_choir_sings_the_tune_in_the_refrains_and_everyone_ends_together():
    whose = [who for who, *_ in suliko.melody()]
    assert [who for who, _ in itertools.groupby(whose)] == ["dragspel", "kör", "stråkar", "kör"]
    last = [part[-1][-1] for part in suliko.parts()]
    assert {at for at, _, _ in last} == {4 * (suliko.score()[1] - 1)}
    phrases = suliko.parts()[3]
    x, _ = suliko._singer(phrases, int(suliko.RATE * (suliko.beat_times()[-1] + 5)), 3, 0)
    part = lambda a, b: _db(x[int(a * suliko.RATE):int(b * suliko.RATE)])
    begins = [suliko.beat_times()[int(p[0][0])] for p in phrases]
    assert np.max(np.abs(x[:int(2 * suliko.RATE)])) < 1e-4 * np.max(np.abs(x))                                         # tyst i förspelet
    assert part(begins[3] - 0.12, begins[3] - 0.08) < part(begins[3] + 0.5, begins[3] + 2) - 20      # en andning, inte en ton till


def test_the_choir_does_not_close_the_sound(clip):
    """Omkvädena är lika öppna i klangen som versen före: andelen ljus sjunker inte på ett slag när kören tar över."""
    beats = suliko.beat_times() + RADIO_PAD_S

    def share(first, last, low, high):
        x = clip[int(beats[4 * first] * RATE):int(beats[4 * last] * RATE)]
        power, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / RATE)
        return 10 * np.log10(power[(f >= low) & (f < high)].sum() / power.sum())
    for verse, *refrains in (((1, 5), (5, 9), (9, 13)), ((13, 17), (17, 20))):
        for refrain in refrains:
            assert share(*verse, 1000, 2000) - share(*refrain, 1000, 2000) < 7, refrain
            assert share(*verse, 2000, 8000) - share(*refrain, 2000, 8000) < 5, refrain


def test_no_two_singers_have_the_same_voice():
    """Var hals är sin egen, och stämman som helhet är ren."""
    for v, count in enumerate(suliko.SINGERS):
        voices = [suliko._voice(v, q) for q in range(count)]
        assert abs(np.mean([x.tune for x in voices])) < 0.01 and 6 < np.std([x.tune for x in voices]) < 10
        for a, b in itertools.combinations(voices, 2):
            assert np.max(np.abs(a.tract / b.tract - 1)) > 0.03 and a.slope != b.slope and a.ring != b.ring


def test_the_clip_is_the_same_every_time_and_small(clip):
    whole = suliko.clip()
    assert np.array_equal(whole, suliko.make())
    assert np.isfinite(whole).all() and np.max(np.abs(whole)) <= 0.8 + 1e-9
    assert len(suliko.mp3()) < 9e5
    voice = ljud.radio()["kennedy"]
    level = lambda x: np.sqrt(np.mean(x ** 2))
    assert 0.6 < level(suliko.clip()) / level(voice) < 1.2       # inte starkare än rösterna


def test_it_is_stereo_and_survives_the_packing(clip):
    """Rummet hörs åt båda håll, men melodin tar inte ut sig själv i en telefons enda högtalare; och packningen tar inte diskanten."""
    import io

    import soundfile
    x = suliko.clip()
    left, right = x.T
    assert 0.2 < np.corrcoef(left, right)[0, 1] < 0.95
    assert np.std(clip) > 0.7 * np.sqrt(np.mean(x ** 2))
    y, rate = soundfile.read(io.BytesIO(suliko.mp3()))
    assert rate == suliko.RATE and y.shape[1] == 2 and abs(len(y) - len(x)) < 4000

    def treble(z):
        spec = np.abs(np.fft.rfft(z[:, 0])) ** 2
        f = np.fft.rfftfreq(len(z), 1 / rate)
        return spec[(f > 5000) & (f < 9000)].sum()
    assert treble(y) == pytest.approx(treble(x), rel=0.15)


def test_the_last_chord_is_the_key_of_the_tune(clip):
    """Slutackordet är tonikan: durtersen starkare än kvarten över den (de var kvar i F-dur när tonarten byttes)."""
    end = suliko.beat_times()[-5] + RADIO_PAD_S
    x = clip[int((end + 0.5) * RATE):int((end + 3) * RATE)]
    size = 1 << 17
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))
    at = lambda m: spec[int(midi(m) * size / RATE * 0.99):int(midi(m) * size / RATE * 1.01) + 1].max()
    root = 48 + suliko.KEY
    assert at(root + 4) > 5 * at(root + 3) and at(root + 4) > 5 * at(root + 5)


def _db(x) -> float:
    return 20 * np.log10(np.sqrt(np.mean(np.asarray(x) ** 2)))


def _to_the_ear(x):
    """A-vägt: basen räknas så lite som örat hör den."""
    f = np.fft.rfftfreq(len(x), 1 / suliko.RATE)
    a = 1.259 * 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2)) * (f ** 2 + 12194 ** 2))
    return np.fft.irfft(np.fft.rfft(x, axis=0) * a[:, None], len(x), axis=0)


def test_the_accordion_holds_its_tone():
    """Med jämnt tryck i bälgen är tonen lika stark från början: ingen smäll som sjunker undan, som när tungorna började i takt."""
    r = suliko.RATE
    for m in (67, 69, 74):
        fall = []
        for seed in range(10):
            x = sum(suliko._accordion([(0.1, 0.8, m)], np.full(int(1.3 * r), 0.9), {m: 1.0}, 50 + seed))
            fall.append(_db(x[int(0.15 * r):int(0.20 * r)]) - _db(x[int(0.30 * r):int(0.60 * r)]))
        assert abs(np.mean(fall)) < 1.5, (m, fall)


@pytest.mark.slow
def test_every_note_of_the_tune_is_over_the_players_behind_it():
    """Melodin mot allt annat, ton för ton: minst 3,5 dB över, och 4,5 för örat, också körens tenorer mot stämmorna under dem.
    Dragspelet stannar mitt i och växer högst 3,5 dB på samma ton i en fras, och tenorerna sticker inte ut på någon ton."""
    lead, comp, n = suliko.players()
    tune, rest = suliko._room(lead, n), suliko._room(comp, n)
    ear, behind = _to_the_ear(tune), _to_the_ear(rest)
    r = suliko.RATE
    phrases: dict[tuple[int, int], list[float]] = {}
    choir = []
    bar = 4 * 60 / suliko.BPM
    for who, at, length, m in suliko.melody():
        own = slice(int((at + 0.03) * r), int((at + 0.93 * length) * r))
        assert _db(tune[own]) - _db(rest[own]) > 3.5, (at, m)
        assert _db(ear[own]) - _db(behind[own]) > 4.5, (at, m)
        assert abs(_db(tune[own, 0]) - _db(tune[own, 1])) < {"dragspel": 2, "stråkar": 4, "kör": 4.5}[who], (at, m)
        if who == "kör":
            choir.append(_db(tune[own]))
        if who == "dragspel":
            phrases.setdefault((int((at / bar - 1 + 0.01) // 2), m), []).append(_db(tune[own]))
    assert max(max(x) - min(x) for x in phrases.values()) < 3.5
    assert max(choir) - min(choir) < 6.5


def test_the_bed_is_faint_rare_and_never_in_the_menu():
    """Svagt under en nyhet ombord (SU2): längre än den längsta, tonad i båda ändar; startmenyn känner inte till musiken."""
    from sim.krisdagar import SPOKEN
    from ui import menu_audio
    from ui.ambience import RATE as LOW
    x = suliko.bed()
    quiet = np.max(np.abs(x[:LOW // 10])), np.max(np.abs(x[-LOW // 10:]))
    assert max(quiet) < 0.02 * np.max(np.abs(x)) and suliko.BED_LEVEL <= 0.5 and suliko.BED_CHANCE <= 0.25
    longest = max(len(v) for v in (menu_audio.recorded(b.ru) for b in SPOKEN) if v is not None) / menu_audio.RATE
    assert longest < suliko.BED_S - suliko.BED_OUT_S + 1.0
    menu = (suliko.ROOT / "web/client/src/ljud/menyljud.ts").read_text() + (suliko.ROOT / "web/client/src/meny.ts").read_text()
    assert "suliko" not in menu.lower() and "musik.fil" not in menu
