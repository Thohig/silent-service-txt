"""Suliko på Radio Moskva (SU1): spelets egen version, gjord av samma syntes som resten av ljudet. Ingen inspelning, ingen röst.

    uv run python web/suliko.py fil.wav     # klippet som det hörs, att lyssna på

Melodin är Varinka Tseretelis (1874–1948), till Akaki Tseretelis dikt från 1895. Källan och skälet till att den är fri står i
`web/README.md`. Bara melodin är hennes: ackorden, andrastämman (den räknas ur ackorden, `second`), basen, det brutna kompet,
formen och klangerna är spelets. Tonerna står i C-dur, som i trycket från 1937 de är jämförda med, och spelas i D-dur (`KEY`).

Formen: en takts förspel, en vers med dragspel (omkvädet två gånger), en vers med stråkar och dragspelet under, och en slutton."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NAME = "suliko"             # klippets namn hos klienten (`radio/suliko`)
RADIO_PAD_S = 0.3           # tystnad före och efter
# I startmenyn (`web/exportera.py`, klientens `musikVid`): efter de här av menyns sändningar (0 är den första), så många sekunder efter
# att remsan släppt nyheten. Efter den sista, om det viktiga meddelandet, blir det tyst.
MENU_AFTER = (0, 2, 4)
MENU_PAUSE_S = 2.0
MENU_START_S = 5.5          # så länge får klippet dröja på nätet innan det hoppas över
MENU_TEXT = "Musik: Suliko"
BPM = 70.0
KEY = 2                     # halvtoner upp från C-dur
SLOW = 1.35                 # sista takten före sluttonen drar ut så mycket
END_S = 3.4                 # sluttonen
DRIVE = 0.3                 # mildare överstyrning än rösten får: ackord blir annars gröt
BAND_HZ = (180, 4500)       # bredare än rösterna och utan brus: kaptenen ville höra musiken klart (2026-12-25)
FADING = 0.08

# Melodin, 4/4: (tonen, slag) per takt; None är paus.
VERSE = [
    [("G4", .5), ("G4", .5), ("E4", .5), ("F4", .5), ("G4", 1), ("A4", .75), ("F4", .25)],
    [("G4", 3), (None, 1)],
    [("B4", .5), ("B4", .5), ("B4", .5), ("B4", .5), ("B4", 1), ("D5", .75), ("B4", .25)],
    [("C5", 3), (None, 1)],
]
REFRAIN = [
    [("C5", .5), ("C5", .5), ("B4", .5), ("C5", .5), ("D5", .5), ("C5", .5), ("B4", .5), ("A4", .5)],
    [("B4", 1), ("A4", 1), ("G4", 2)],
    [("A4", .5), ("A4", .5), ("G4", .5), ("G4", .5), ("F4", 1), ("G4", .75), ("F4", .25)],
    [("E4", 3), (None, 1)],
]
# Ackordet på varje slag, spelets egna.
VERSE_CHORDS = ["C C C F", "C C Am Am", "G G G G7", "C C C7 C7"]
REFRAIN_CHORDS = ["F F Dm Dm", "G7 G7 C C", "Dm C G7 G7", "C C C C"]

STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
CHORD = {"C": (0, 4, 7), "C7": (0, 4, 7, 10), "Dm": (2, 5, 9), "F": (5, 9, 0), "G": (7, 11, 2), "G7": (7, 11, 2, 5), "Am": (9, 0, 4)}


def pitch(name: str) -> int:
    """"G4" ⇒ MIDI, i C-dur."""
    return STEP[name[0]] + 12 * (int(name[1]) + 1)


def second(m: int, chord: str) -> int:
    """Andrastämman: ackordets närmaste ton minst en liten ters under melodin."""
    return next(n for n in range(m - 3, m - 13, -1) if n % 12 in CHORD[chord])


def score() -> tuple[list[tuple[int, list, list[str]]], int]:
    """Takterna i ordning: (versen, tonerna, ackorden), och hur många de är. Vers 0 är förspelet."""
    bars: list[tuple[int, list, list[str]]] = [(0, [], ["C"] * 4)]
    for verse, times in ((1, 2), (2, 1)):
        for notes, chords in [(VERSE, VERSE_CHORDS)] + [(REFRAIN, REFRAIN_CHORDS)] * times:
            bars += [(verse, n, c.split()) for n, c in zip(notes, chords)]
    return bars, len(bars)


def beat_times() -> np.ndarray:
    """När varje slag börjar (s); näst sista takten drar ut. Sist slutet på sluttonens takt."""
    _, n = score()
    beats = np.full(4 * n, 60.0 / BPM)
    beats[-8:-4] *= np.linspace(1.05, SLOW, 4)
    return np.concatenate([[0.0], np.cumsum(beats)])


def melody() -> list[tuple[int, float, float, int]]:
    """Melodins toner som de klingar: (versen, börjar, längd i sekunder, MIDI)."""
    times = beat_times()
    at = lambda b: float(np.interp(b, np.arange(len(times)), times))
    out = []
    for i, (verse, notes, _) in enumerate(score()[0]):
        b = 4.0 * i
        for name, beats in notes:
            if name is not None:
                out.append((verse, at(b), at(b + beats) - at(b), pitch(name) + KEY))
            b += beats
    return out


# --------------------------------------------------------------------------- klangerna
def _reed(k: int, f: float) -> float:
    """Dragspelets stämma: många övertoner, lite näsa runt 1 500 Hz."""
    return k ** -0.9 * (1 + 0.8 * np.exp(-0.5 * ((f - 1500) / 500) ** 2)) / (1 + (f / 3200) ** 4)


def _bow(k: int, f: float) -> float:
    """Stråkar: sågtand som mattas över 2 000 Hz."""
    return 1 / k / (1 + (f / 2000) ** 2)


def _note(kind: str, m: int, seconds: float) -> np.ndarray:
    from ui.menu_audio import RATE, _env, _norm, _play_table, _wavetable, midi
    f = midi(m)
    if kind == "pluck":                                                    # en sträng som knäpps
        t = np.arange(int(RATE * 1.1)) / RATE
        x = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (3.0 + 2.2 * k)) / k ** 1.2 for k in range(1, 9) if k * f < 5000)
        return _norm(x * np.minimum(1.0, t / 0.004) * np.clip((1.1 - t) / 0.1, 0, 1))
    reed = kind == "reed"
    attack, release = (0.03, 0.06) if reed else (0.09, 0.16)
    n = int(RATE * (seconds + release * 0.6))
    table = _wavetable(f, _reed if reed else _bow)
    voices = ((-5.0, 0.1), (6.0, 0.55)) if reed else ((-9.0, 0.1), (-2.0, 0.4), (4.0, 0.7), (10.0, 0.9))
    x = sum(_play_table(table, f, n, 0.0 if reed else 0.004, 5.2 + i * 0.35, phase, cents) for i, (cents, phase) in enumerate(voices))
    return x / len(voices) * _env(n, min(attack, seconds / 4), release)


def synth() -> np.ndarray:
    """Musiken före radion, mono i `ambience.RATE`."""
    from ui.menu_audio import RATE, _norm, _place, _reverb
    bars, _ = score()
    times = beat_times()
    out = np.zeros(int(RATE * (times[-5] + END_S + 1.5)))

    def put(kind: str, m: int, at: float, seconds: float, gain: float) -> None:
        _place(out, gain * _note(kind, m, seconds), at)

    chord_at = lambda t: [c for _, _, cs in bars for c in cs][int(np.searchsorted(times, t + 1e-6)) - 1]
    tune = melody()
    for i, (verse, at, length, m) in enumerate(tune):
        last = i == len(tune) - 1
        length = END_S if last else length
        under = second(m - KEY, chord_at(at)) + KEY
        if verse == 1:
            put("reed", m, at, length * 0.94, 0.62)
            put("reed", under, at, length * 0.94, 0.26)
        else:
            put("bow", m, at, length, 0.85)
            put("reed", under, at, length * 0.94, 0.30)
    # kompet: basen på ett och tre, ackordet brutet på åttondelarna däremellan
    for i, (verse, _, chords) in enumerate(bars[:-1]):
        for beat, name in enumerate(chords):
            at, length = times[4 * i + beat], times[4 * i + beat + 1] - times[4 * i + beat]
            tones = [48 + KEY + c for c in CHORD[name]]
            if beat % 2 == 0:
                put("pluck", tones[0] - 12 if tones[0] > 52 else tones[0], at, length, 0.55)
            else:
                put("pluck", tones[2] + 12, at, length, 0.22)
            put("pluck", tones[1] + 12, at + length / 2, length, 0.20)
    # en matta av stråkar i första versens omkväde och hela den andra
    for i, (verse, _, chords) in enumerate(bars[:-1]):
        if verse == 2 or i > 4:
            for half in (0, 2):
                at, length = times[4 * i + half], times[4 * i + half + 2] - times[4 * i + half]
                for c in CHORD[chords[half]][:3]:
                    put("bow", 60 + (c + KEY) % 12, at, length, 0.09)
    end = times[-5]
    for k, m in enumerate((41, 48, 53, 57, 60)):                          # sluttonen: ackordet brutet uppåt
        put("pluck", m, end + 0.07 * k, 1.0, 0.4)
    t = np.arange(len(out)) / RATE
    out *= np.clip((len(out) / RATE - t) / 1.2, 0, 1)
    return _norm(_reverb(out, 1.2, 2800.0, 0.22, 1895), 0.9)


def clip() -> np.ndarray:
    """Musiken ur Radio Moskvas mottagare: som `radio_voice`, men utan brus, med bredare band och svagare fading."""
    from ui.menu_audio import RATE, _band, _norm, _spectral
    pad = np.zeros(int(RATE * RADIO_PAD_S))
    y = _spectral(_norm(np.concatenate([pad, synth().astype(np.float64), pad])), _band(*BAND_HZ))
    y = np.tanh(DRIVE * _norm(y))
    t = np.arange(len(y)) / RATE
    return _norm(y * (1 - FADING + FADING * np.sin(2 * np.pi * 0.35 * t + 95)), 0.8)


if __name__ == "__main__":
    import soundfile
    from ui.ambience import RATE as rate
    x = clip()
    soundfile.write(sys.argv[1], x, rate, subtype="PCM_16")
    print(f"{sys.argv[1]}: {len(x) / rate:.1f} s")
