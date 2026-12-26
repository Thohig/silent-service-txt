"""Suliko på Radio Moskva (SU1): spelets egen version, gjord av egen syntes. Ingen inspelning, inga samplingar, och kören är
räknad, inte sjungen: ingen verklig röst.

    uv run python web/suliko.py fil.wav     # klippet som det hörs, att lyssna på

Melodin är Varinka Tseretelis (1874–1948), till Akaki Tseretelis dikt från 1895. Källan och skälet till att den är fri står i
`web/README.md`. Bara melodin är hennes: ackorden, andrastämman (den räknas ur ackorden, `second`), basen, det brutna kompet,
körens stämmor (`VERSE_PARTS`, `REFRAIN_PARTS`), formen och klangerna är spelets. Tonerna står i C-dur, som i trycket från 1937 de är
jämförda med, och spelas i D-dur (`KEY`).

Klangen (kaptenen 2026-12-25: "bra men högre kvalitet") är instrument i ett rum, inte en syntes genom en radio: dragspelets tungor i
svävning och bälgens tryck (`_accordion`), stråkar som är flera spelare (`_strings`), en strängmodell för det som knäpps (`_pluck`),
en ordlös manskör av enskilda sångare (`_singer`) och ett rum i stereo (`_room`). Inget brus läggs på och inget
överstyrs. Melodin ska alltid höras bäst (`tests/test_suliko.py`).

Formen: en takts förspel, en vers där dragspelet har melodin och kören nynnar under, omkvädet två gånger där tenorerna tar över
melodin och instrumenten drar sig tillbaka, en vers med stråkar, omkvädet igen, och en slutton som alla har."""
from __future__ import annotations

import io
import math
import sys
from functools import cache
from pathlib import Path
from typing import NamedTuple

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NAME = "suliko"             # klippets namn hos klienten (`radio/suliko`)
# Svagt under en av nyheterna ombord (SU2, klientens `Moskva`), aldrig nyheter om strid eller krig: början av klippet, tonad in och ut, i mono.
BED = "suliko_matta"
BED_S, BED_IN_S, BED_OUT_S = 12.0, 1.5, 3.5     # längre än den längsta nyheten (8,5 s)
BED_LEVEL = 0.4             # mot rösten: omkring 12 dB under den, och under kortvågsbruset i hytten
BED_CHANCE = 0.2            # så ofta, av nyheterna
RADIO_PAD_S = 0.3           # tystnad före och efter
BPM = 70.0
KEY = 2                     # halvtoner upp från C-dur
SLOW = 1.35                 # sista takten före sluttonen drar ut så mycket
END_S = 3.4                 # sluttonen
RATE = 32000                # hela klippets takt: allt instrumenten har upp till `TOP_HZ`, och bitarna räcker till det
LOW_HZ, TOP_HZ = 45, 12000
COMPRESSION = 0.7           # libsndfile: 0 bäst kvalitet … 1 minst fil; med 0,8 försvinner allt över 10 kHz
TOP = 0.65                  # stereo hörs starkare än röstens mono i radiohytten (klientens panorering): därför inte 0,8
PEAK = 3.6                  # toppar över så många gånger medelnivån tas ned
REED, SECOND, BOW, PAD, PLUCK = 0.36, 0.10, 0.235, 0.05, 0.20     # styrkorna i rummet: melodin överst
SING, UNDER = 0.49, 0.104                 # kören: tenorernas melodi, och var och en av stämmorna under dem
HUM = (0.056, 0.064, 0.110, 0.110)        # nynnandet i versen, stämma för stämma: de ljusa mest, så att det hörs som röster också i en telefon
BACK = 0.75                  # så långt drar sig strängarna och stråkmattan tillbaka när kören har melodin
OCTAVE = 0.075              # dragspelet eller fiolerna en oktav över kören, som en skugga …
FIRST_SHADE = 0.6           # … svagare i det första omkvädet, där kören tar över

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

# Kören, spelets egen sats: andra bas, bas, baryton och tenor på varje slag, i C-dur. I omkvädet har tenorerna melodin, en oktav under
# den tryckta, och de andra tre står under dem. Reglerna för stämföringen vaktas av `tests/test_suliko.py`.
VERSE_PARTS = [
    ["C2 C3 E3 G3", "C2 C3 E3 G3", "C2 C3 E3 G3", "C2 A2 C3 F3"],
    ["C2 G2 C3 E3", "C2 G2 C3 E3", "C2 A2 E3 A3", "C2 A2 E3 A3"],
    ["G2 D3 G3 B3", "G2 D3 G3 B3", "G2 D3 G3 B3", "G2 D3 F3 B3"],
    ["C2 C3 E3 G3", "C2 C3 E3 G3", "C2 C3 E3 A#3", "C2 C3 E3 A#3"],
]
REFRAIN_PARTS = [
    ["F2 C3 A3", "F2 C3 A3", "D2 F3 A3", "D2 F3 A3"],
    ["G2 D3 F3", "G2 B2 F3", "C2 C3 E3", "C2 C3 E3"],
    ["F2 A2 D3", "C2 C3 E3", "G2 B2 D3", "G2 B2 D3"],
    ["C2 C3 C3", "C2 C3 C3", "C2 C3 C3", "C2 C3 C3"],
]
LAST_PARTS = ["C2 G2 C3"] * 4                       # slutackordet har kvinten också
VOICES = ("andra bas", "bas", "baryton", "tenor")
RANGE = ((38, 50), (43, 57), (48, 60), (54, 66))    # läget, som det klingar i D-dur

STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
CHORD = {"C": (0, 4, 7), "C7": (0, 4, 7, 10), "Dm": (2, 5, 9), "F": (5, 9, 0), "G": (7, 11, 2), "G7": (7, 11, 2, 5), "Am": (9, 0, 4)}


def pitch(name: str) -> int:
    """"G4" ⇒ MIDI, i C-dur."""
    return STEP[name[0]] + name.count("#") + 12 * (int(name[-1]) + 1)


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


def _clock():
    """Slaget (också mellan två) ⇒ sekunder."""
    times = beat_times()
    return lambda b: float(np.interp(b, np.arange(len(times)), times))


def _sung(bar: int) -> bool:
    """Har kören melodin i den takten (omkvädena)?"""
    return bar >= 1 and (bar - 1) % 12 >= 4


def melody() -> list[tuple[str, float, float, int]]:
    """Melodins toner som de klingar: (vem som har den, börjar, längd i sekunder, MIDI). Kören tar den en oktav ned."""
    at = _clock()
    out = []
    for i, (verse, notes, _) in enumerate(score()[0]):
        who = "kör" if _sung(i) else "dragspel" if verse == 1 else "stråkar"
        b = 4.0 * i
        for name, beats in notes:
            if name is not None:
                out.append((who, at(b), at(b + beats) - at(b), pitch(name) + KEY - 12 * _sung(i)))
            b += beats
    return out


Sung = tuple[float, float, int]                     # (slaget den börjar på, längd i slag, MIDI)


def parts() -> list[list[list[Sung]]]:
    """Körens fyra stämmor, den djupaste först, fras för fras (två takter, sedan andas de). En ton som ligger kvar är en ton."""
    bars, n = score()
    out: list[list[list[Sung]]] = [[] for _ in VOICES]
    for first in range(1, n, 2):
        phrase: list[list[Sung]] = [[] for _ in VOICES]
        for i in (first, first + 1):
            row = (i - 1) % 4
            written = LAST_PARTS if i == n - 1 else (REFRAIN_PARTS if _sung(i) else VERSE_PARTS)[row]
            for beat, names in enumerate(written):
                for line, name in zip(phrase, names.split()):
                    m = pitch(name) + KEY
                    if line and line[-1][2] == m:
                        line[-1] = (line[-1][0], line[-1][1] + 1, m)
                    else:
                        line.append((4 * i + beat, 1, m))
            b = 4.0 * i
            for name, beats in bars[i][1] if _sung(i) else []:
                if name is not None:
                    phrase[3].append((b, beats, pitch(name) + KEY - 12))
                b += beats
        for part, line in zip(out, phrase):
            part.append(line)
    return out


# --------------------------------------------------------------------------- rummet och musikerna
# Allt räknas i `RATE`, var musiker för sig i mono, och ställs sedan ut i ett rum (`_room`). Avvikelserna i tid, styrka och
# intonation är slump ur fasta frön, så klippet är detsamma varje gång.
def _rng(*seed: int) -> np.random.Generator:
    return np.random.default_rng((1895, *seed))


def _norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    return peak * x / max(1e-9, float(np.max(np.abs(x))))


def _hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _smooth(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _wander(rng: np.random.Generator, n: int, hz: float) -> np.ndarray:
    """Långsam slump kring noll (ungefär ±1), som en hand som inte är en maskin."""
    k = max(4, int(n / RATE * hz) + 3)
    knots = rng.standard_normal(k) * 0.5
    x = np.linspace(0, k - 1.001, n)
    i = x.astype(int)
    u = _smooth(x - i)
    return knots[i] * (1 - u) + knots[i + 1] * u


def _add(out: np.ndarray, x: np.ndarray, at: float) -> None:
    a = max(0, int(round(at * RATE)))
    out[a:a + len(x)] += x[:max(0, len(out) - a)]


TABLE = 4096


def _table(amps: np.ndarray, phases: np.ndarray) -> np.ndarray:
    """En period ur övertonernas styrkor (den första är grundtonen), med en ruta extra att räkna mellan."""
    spec = np.zeros(TABLE // 2 + 1, complex)
    spec[1:len(amps) + 1] = amps * np.exp(1j * phases) * TABLE / 2
    x = np.fft.irfft(spec, TABLE)
    return np.append(x, x[0])


def _read(tables: np.ndarray, which: np.ndarray, phase: np.ndarray) -> np.ndarray:
    """Läs perioderna vid fasen (i varv); `which` får ligga mellan två av dem."""
    x = (phase % 1.0) * TABLE
    i = x.astype(np.int64)
    u = x - i
    a = np.clip(which.astype(np.int64), 0, len(tables) - 1)
    b = np.minimum(a + 1, len(tables) - 1)
    w = which - a
    return (tables[a, i] * (1 - u) + tables[a, i + 1] * u) * (1 - w) + (tables[b, i] * (1 - u) + tables[b, i + 1] * u) * w


def _harmonics(f: float) -> np.ndarray:
    return np.arange(1, max(2, int(TOP_HZ / f)) + 1)


def _peaks(f: np.ndarray, modes: list[tuple[float, float, float]]) -> np.ndarray:
    """En kropps resonanser: (Hz, bredd som andel, styrka), summerade."""
    return sum(g / np.sqrt(1 + ((f / c - c / np.maximum(f, 1.0)) / w) ** 2) for c, w, g in modes)


# ------------------------------------------------------------- dragspelet
REEDS = ((0.0, 1.0), (1.5, 0.45), (-1.1, 0.35))     # tungorna: svävning mot den första i Hz vid A4, och styrka
SOFT, LOUD = 1.65, 1.0                              # övertonernas lutning vid svagt och starkt tryck i bälgen


FLOOR = 0.80                                        # bälgens tryck när frasen börjar; mitt i den 0,94–0,99


def _apart(rng: np.random.Generator, beats: list[float], seconds: float) -> np.ndarray:
    """Var i svängningen varje tunga börjar (i varv). De börjar aldrig i takt: då blir var ton en smäll som sjunker undan. Av några drag
    tas det där tonen är jämnast stark från början, så att svävningen hörs i de långa tonerna utan att en kort ton råkar bli stark eller svag."""
    t = np.linspace(0.03, min(0.6, max(0.2, seconds)), 12)
    h = np.arange(1, 5)[:, None]
    gains = np.array([g for _, g in REEDS])
    tries = rng.uniform(0, 1, (12, len(REEDS)))

    def uneven(start: np.ndarray) -> float:
        turns = sum(g * np.exp(2j * np.pi * h * (a + beat * t)) for g, a, beat in zip(gains, start, beats))
        level = 10 * np.log10(np.sum(np.abs(turns) ** 2 / h ** 1.5, axis=0) / np.sum(gains ** 2) / np.sum(1 / h ** 1.5))
        return float(abs(level.mean()) + level.std() + 0.5 * abs(level[:4].mean() - level[4:].mean()))
    return min(tries, key=uneven)


def _bellows(n: int) -> np.ndarray:
    """Trycket i bälgen (0–1) genom hela stycket: varje fras (två takter) sväller och släpper, med handens små ojämnheter."""
    rng = _rng(1)
    times = beat_times()
    t = np.arange(n) / RATE
    p = np.full(n, FLOOR)
    for b in range(4, len(times) - 1, 8):
        a, z = times[b], times[min(b + 8, len(times) - 1)]
        i, j = int(a * RATE), min(n, int(z * RATE))
        u = (t[i:j] - a) / (z - a)
        p[i:j] = FLOOR + (0.94 - FLOOR + 0.05 * rng.random()) * np.maximum(0, np.sin(np.pi * np.clip(u, 0, 1) ** 0.85)) ** 1.2
    return np.clip(p * (1 + 0.035 * _wander(rng, n, 1.2) + 0.012 * _wander(rng, n, 7.0)), 0.2, 1.0)


def _case(f: np.ndarray) -> np.ndarray:
    """Dragspelets låda och galler: hur starkt varje frekvens kommer ut."""
    return (0.55 + _peaks(f, [(520, 0.7, 0.5), (1350, 0.5, 0.75), (2700, 0.45, 0.6)])) / np.sqrt(1 + (f / 5200) ** 6)


def _accordion(notes: list[tuple[float, float, int]], pressure: np.ndarray, even: dict[int, float], seed: int) -> list[np.ndarray]:
    """Tonerna (börjar, längd, MIDI) på tre tungor var, som sitter en bit isär: tre spår."""
    out = [np.zeros(len(pressure)) for _ in REEDS]
    tongues: dict[tuple[int, int], np.ndarray] = {}
    for q, (at, seconds, m) in enumerate(notes):
        rng = _rng(2, seed, q)
        at += rng.normal(0, 0.007)
        n = int((seconds + 0.16) * RATE)
        t = np.arange(n) / RATE
        i = int(at * RATE)
        p = pressure[i:i + n]
        n = len(p)
        t = t[:n]
        attack = 0.045 - 0.015 * p[0] + 0.008 * rng.random()
        env = _smooth(t / attack) * np.exp(-np.maximum(0, t - seconds) / 0.028) * np.clip((n - np.arange(n)) / (0.02 * RATE), 0, 1)
        env = env * (1 + 0.10 * np.exp(-t / 0.12)) * p ** 1.3 * even[m] * 10 ** (rng.normal(0, 0.5) / 20)
        bright = np.clip((p * (0.75 + 0.25 * _smooth(t / 0.12)) - 0.3) / 0.7, 0, 1) * 2     # tungan öppnar sig efter ansatsen
        beats = [beat * (_hz(m) / 440) ** 0.5 for beat, _ in REEDS]
        start = _apart(rng, beats, seconds)
        for k, (_, gain) in enumerate(REEDS):
            if (m, k) not in tongues:                                                  # var tunga är sin egen, samma varje gång den ljuder
                own = _rng(3, m, k)
                h = _harmonics(_hz(m))
                rough = 10 ** (own.normal(0, 1.8, len(h)) / 20)
                rough[:3] = rough[:3] ** 0.4
                phases = _rng(3, m).uniform(0, 2 * np.pi, len(h))
                rows = [_table(h ** -s * _case(h * _hz(m)) * rough, phases) for s in np.linspace(SOFT, LOUD, 3)]
                tongues[m, k] = np.array(rows) / np.sqrt(np.mean(rows[1] ** 2))
            f0 = _hz(m) + beats[k]
            cents = -7 * np.exp(-t / 0.03) - 3.5 * (p - 0.75) + rng.normal(0, 0.5)     # tungan kommer upp i ton, och sjunker vid tryck
            phase = start[k] + np.cumsum(f0 * 2 ** (cents / 1200)) / RATE
            _add(out[k], gain * env * _read(tongues[m, k], bright, phase), i / RATE)
        click = rng.standard_normal(int(0.012 * RATE))                                 # knappen, knappt hörbar
        click = np.convolve(click, np.hanning(9) / 4, "same") * np.exp(-np.arange(len(click)) / (0.0025 * RATE))
        _add(out[0], 0.035 * click, at - 0.004)
    return out


# ------------------------------------------------------------- stråkarna
def _strings(line: list[tuple[float, float, int]], n: int, player: int, violin: bool, depth: float) -> np.ndarray:
    """En spelare genom hela stämman (börjar, längd, MIDI): fingret byter ton, stråken vänder, vibratot kommer efter ansatsen."""
    start = max(0, int((line[0][0] - 0.2) * RATE))                                    # tyst dittills
    whole, n = n, n - start
    line = [(at - start / RATE, seconds, m) for at, seconds, m in line]
    rng = _rng(4, player)
    pitch_, amp, vib = np.zeros(n), np.zeros(n), np.zeros(n)
    which = np.zeros(n)
    names = sorted({m for _, _, m in line})
    tune, rate = rng.normal(0, 3.5), rng.uniform(4.9, 6.1)
    lag = rng.normal(0, 0.011)
    slow = not violin
    before: tuple[float, int] | None = None                                           # när förra tonen slutade, och vilken
    for at, seconds, m in line:
        joined = before is not None and at - before[0] < 0.05
        a = max(0, int((at + lag + rng.normal(0, 0.007)) * RATE))
        z = min(n, int((at + lag + seconds) * RATE))
        t = np.arange(n - a)[:z - a + int(0.35 * RATE)] / RATE
        b = a + len(t)
        aim = m + (tune + rng.normal(0, 2.5)) / 100
        slide = 0.09 if slow else 0.05 if joined and abs(m - before[1]) > 2 and rng.random() < 0.3 else 0.018     # fingret byter fort, ibland glider det
        glide = _smooth(t / slide) if joined else np.ones(len(t))
        if joined:
            pitch_[a:b] = before[2] + (aim - before[2]) * glide
            which[a:b] = names.index(before[1]) + (names.index(m) - names.index(before[1])) * _smooth(t / 0.03)
        else:
            pitch_[a:b] = aim - 0.12 * np.exp(-t / 0.035)
            which[a:b] = names.index(m)
        rise = (0.22 if slow else 0.085) * rng.uniform(0.85, 1.2)
        floor = 0.0 if not joined else 0.62 if m != before[1] else 0.42               # stråkbytet hörs mer på samma ton
        swell = 1 + 0.16 * np.sin(np.pi * np.clip(t / max(seconds, 0.3), 0, 1)) * (seconds > 0.7)
        level = 10 ** (rng.normal(0, 0.7) / 20)
        amp[a:b] = np.where(t < seconds, 1.0, np.exp(-(t - seconds) / 0.075)) * swell * level * (floor + (1 - floor) * _smooth(t / rise))
        if joined:                                                                    # ned mot bytet, så att inget hoppar
            k = min(a, int(0.035 * RATE))
            now = max(amp[a - k - 1], 1e-3) if a > k else 1.0
            amp[a - k:a] = np.linspace(now, floor * level, k)
        reach = depth * min(1.0, 0.25 + seconds / 1.4) * rng.uniform(0.8, 1.2)
        vib[a:b] = reach * _smooth((t - rng.uniform(0.10, 0.22)) / 0.4)
        before = (at + seconds, m, aim)
    amp *= np.clip((n - np.arange(n)) / (0.05 * RATE), 0, 1)
    k = np.hanning(int(0.012 * RATE))
    k /= k.sum()
    amp, vib = np.maximum(0, _fold(amp, k)), _fold(vib, k)
    swing = np.sin(2 * np.pi * np.cumsum(rate * (1 + 0.07 * _wander(rng, n, 1.5))) / RATE + rng.uniform(0, 6.28))
    cents = vib * swing + 2.0 * _wander(rng, n, 1.0) + 0.8 * _wander(rng, n, 9.0)
    phase = np.cumsum(_hz(pitch_) * 2 ** (cents / 1200)) / RATE
    where = rng.uniform(0.09, 0.13)                                                   # var stråken ligger på strängen
    rows = []
    for m in names:
        h = _harmonics(_hz(m))
        a = np.abs(np.sin(np.pi * h * where)) ** 0.35 / h
        rows.append(_table(a / np.sqrt(1 + (h * _hz(m) / 6500) ** 4), np.full(len(h), -np.pi / 2)))
    x = amp * (1 + 0.05 * _wander(rng, n, 6.0)) * _read(np.array(rows), which, phase)
    # stråkens fräs följer tonens period och är starkast när den biter; långt under tonen
    grip = np.clip(np.gradient(amp) * RATE / 12, 0, 1)
    hair = np.convolve(rng.standard_normal(n), [0.25, 0.5, 0.25], "same") * amp * (0.35 + 0.65 * (phase % 1.0) ** 2)
    x += 0.010 * hair * (1 + 2.0 * _fold(grip, k))
    f = np.fft.rfftfreq(_size(n), 1 / RATE)
    size = 1.0 if violin else 0.72                                                    # altfiol och cello är större
    modes = [(278 * size, 0.10, 0.9), (455 * size, 0.09, 1.0), (548 * size, 0.08, 1.1), (1050 * size, 0.5, 0.45), (2500 * size, 0.55, 0.8)]
    modes += [(size * c, 0.05, g) for c, g in zip(np.geomspace(700, 5200, 14) * rng.uniform(0.94, 1.06, 14), rng.uniform(0.15, 0.6, 14))]
    body = (0.30 + _peaks(f, modes)) * (f / (f + 140)) ** 2 / np.sqrt(1 + (f / 5600) ** 4)
    out = np.zeros(whole)
    out[start:] = np.fft.irfft(np.fft.rfft(x, _size(n)) * body, _size(n))[:n]
    return out


def _fold(x: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Falta med en kort, symmetrisk kärna, utan att flytta ljudet."""
    m = _size(len(x) + len(k))
    y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(k, m), m)
    a = len(k) // 2
    return y[a:a + len(x)]


def _size(n: int) -> int:
    """Närmaste längd uppåt som går fort att transformera."""
    k = 1 << max(0, int(np.ceil(np.log2(n))) - 3)
    return -(-n // k) * k


# ------------------------------------------------------------- strängarna som knäpps
def _pluck(m: int, seconds: float, force: float, seed: int) -> np.ndarray:
    """En sträng som knäpps, som Karplus och Strongs slinga: knäppet går varv på varv i strängen och förlorar mest i diskanten.
    Slingan räknas i frekvensplanet, så att tonhöjden är exakt och strängens styvhet kan vara med. Två svängningsriktningar,
    lite olika långa, ger den snabba och den långsamma delen av avklingningen. force 0–1: hårdare är ljusare."""
    rng = _rng(5, seed)
    f0 = _hz(m + rng.normal(0, 1.2) / 100)
    n = int(4.0 * RATE)
    f = np.fft.rfftfreq(n, 1 / RATE)
    damp = 7.0 / 4.0                                                                  # e^-7 på 4 s: slingan hinner dö i fönstret
    ring = 3.2 * (110 / f0) ** 0.35
    stiff = 6e-5
    total = np.zeros(len(f), complex)
    for off, life, gain in ((1.0, 1.0, 0.45), (1.0005, 0.38, 0.75)):
        g0 = f0 * off
        k = np.sqrt((np.sqrt(1 + 4 * stiff * (f / g0) ** 2) - 1) / (2 * stiff))
        t60 = life * ring / (1 + (f / 1500) ** 1.25)
        loop = np.exp(-(6.91 / t60 + damp) / g0 - 2j * np.pi * k)
        where = 0.17 + 0.05 * rng.random()
        total += gain * (1 - np.exp(-2j * np.pi * k * where)) / (1 - loop)
    hard = 650 + 2600 * force
    total *= np.exp(-2j * np.pi * f * 0.004) / (1 + (f / hard) ** 2) / np.sqrt(1 + (f / 6500) ** 8)
    total *= 0.35 + _peaks(f, [(104, 0.16, 0.9), (208, 0.12, 1.0), (395, 0.14, 0.6), (620, 0.3, 0.4), (1900, 0.8, 0.35)])
    total *= (f / (f + 55)) ** 2
    x = np.fft.irfft(total, n)
    t = np.arange(n) / RATE
    x *= np.exp(damp * t)
    x = x[:int((seconds + 0.5) * RATE)]
    t = t[:len(x)]
    x *= np.exp(-np.maximum(0, t - seconds) / 0.09) * np.clip((t[-1] - t) / 0.05, 0, 1)  # handen lägger sig på strängen
    return x / np.sqrt(np.mean(x[:int(0.4 * RATE)] ** 2)) * (0.45 + 0.55 * force)


# ------------------------------------------------------------- kören
SINGERS = (5, 5, 5, 8)                              # i varje stämma; tenorerna, som har melodin, är flest
# Munnens resonanser (Hz, bredd i Hz): sluten mun, o, å och a. Ingen sångare har precis de här (`_voice`).
VOWELS = (((255, 60), (1020, 160), (2150, 220), (2900, 260), (3500, 320)),
          ((400, 65), (760, 85), (2450, 130), (2830, 150), (3350, 220)),
          ((540, 75), (960, 100), (2480, 130), (2850, 150), (3350, 220)),
          ((680, 90), (1180, 110), (2450, 140), (2880, 150), (3400, 220)))
# Var fras: munnen (0 sluten … 3 a) när den börjar, mitt i den och när den slutar, och styrkan mitt i.
SHAPE = ((0.5, 1.2, 0.7, 0.76), (0.7, 1.6, 0.9, 0.87),                                  # versen: nynnat under dragspelet
         (2.0, 2.8, 2.1, 0.97), (2.0, 2.7, 1.7, 0.92), (2.1, 3.0, 2.2, 1.05), (2.0, 2.8, 1.7, 0.94),
         (0.5, 1.3, 0.7, 0.68), (0.7, 1.7, 1.0, 0.90), (2.2, 3.0, 2.3, 1.10), (2.0, 2.8, 1.3, 0.97))
HAND_HZ = 1000                                      # så tätt räknas det som rör sig långsamt: tonhöjd, styrka, vokal
SLOPES = (1.50, 1.12, 0.88)                         # stämbandens övertoner: svagt, vanligt och starkt
FILL = 0.8                                          # så mycket ljuder 1,3–2 kHz utöver resonanserna
BREATH_S = 0.55                                     # så lång tid före frasen tystnar den förra, och de andas


class Throat(NamedTuple):
    """Det som skiljer två röster i samma stämma."""
    tract: np.ndarray                               # var resonans mot tabellens (`VOWELS`)
    slope: float                                    # stämbanden: mer (mörkare) eller mindre lutning än `SLOPES`
    ring: float                                     # glansen vid 2,8 kHz
    tune: float                                     # intonationen, i cent från stämmans mitt


def _voice(voice: int, singer: int) -> Throat:
    """En sångares egen hals. Stämmans sångare delar ut avvikelserna mellan sig, jämnt spridda kring mitten: ingen är lik en annan,
    och stämman som helhet är ren och har sin egen klang."""
    rng, count = _rng(9, voice), SINGERS[voice]
    apart = np.linspace(-1.5, 1.5, count)
    size, slope, ring, tune, *own = (rng.permutation(apart)[singer] for _ in range(4 + len(VOWELS[0])))
    size = (0.94, 0.96, 0.99, 1.03)[voice] * (1 + 0.025 * size)
    return Throat(size * (1 + np.array((0.06, 0.06, 0.05, 0.04, 0.04)) * own), 0.17 * slope, 2.1 + 0.8 * ring, 8.0 * tune)


def _mouth(f: np.ndarray, vowel: int, throat: Throat) -> np.ndarray:
    """Vägen genom munnen: resonanserna efter varandra, med fas, som i ett rör. Styrkan jämnas i `_carry`."""
    out = np.sqrt(1 + (f / 3000) ** 2) * (1 + throat.ring * np.exp(-((f - 2800) / 900) ** 2)) + 0j       # glansen, som en skolad röst har
    out *= 1 + FILL * np.exp(-((f - 1650) / 450) ** 2)                                # dalen mellan andra och tredje resonansen är grund
    f = f / (1 + (f / 3300) ** 8) ** 0.125                                            # ovanför dem faller det inte brantare
    s = 1j * f
    for (c, w), own in zip(VOWELS[vowel], throat.tract):
        c, w = c * own, w * 1.15
        out *= c * c / (c * c + s * s + s * w)
    if vowel == 0:                                                                    # näsan: ett hål där munnen är stängd
        out *= (1 - (f / 720) ** 2 + 1j * f * 260 / 720 ** 2) / (1 + (f / 720) ** 2)
    return out


def _carry(m: float, vowel: float, throat: Throat) -> float:
    """Hur stark tonen blir genom munnen, så att en ton nära en resonans inte sticker ut."""
    h = _harmonics(_hz(m))[:30]
    a = [np.sum((h ** -(SLOPES[1] + throat.slope) * np.abs(_mouth(h * _hz(m), v, throat))) ** 2) for v in range(4)]
    return float(np.sqrt(np.interp(vowel, range(4), a)))


def _singer(phrases: list[list[Sung]], n: int, voice: int, singer: int) -> tuple[np.ndarray, np.ndarray]:
    """En sångare genom hela stycket: egen röst, eget vibrato och egen uppfattning om när och hur högt. Ordlöst, bundet, och en andning
    före varje fras. Stämbanden är en ton som ljusnar när den blir starkare, och munnen (`_mouth`) går mjukt mellan vokalerna.
    Allt som rör sig långsamt räknas i `HAND_HZ`. Ger rösten och styrkan den skulle ha haft (i `HAND_HZ`), åt `_together`."""
    rng = _rng(8, voice, singer)
    at = _clock()
    f_mid = (41, 48, 54, 60)[voice]
    throat = _voice(voice, singer)
    late, rate = rng.normal(0.012, 0.016), rng.uniform(4.7, 5.7)
    depth = (15, 17, 20, 23)[voice] * rng.uniform(0.75, 1.25)
    whole, n = n, n * HAND_HZ // RATE + 1
    pitch_, amp, vib, air = np.full(n, float(f_mid)), np.zeros(n), np.zeros(n), np.zeros(n)
    mouth, want = np.zeros(n), np.zeros(n)
    for q, line in enumerate(phrases):
        start, middle, end, force = SHAPE[q]
        final = q == len(phrases) - 1
        a0 = at(line[0][0])
        z0 = at(4 * (2 * q + 3)) - BREATH_S if not final else at(line[-1][0]) + END_S
        if _sung(2 * q + 1) and not final:                                            # alla slutar med melodin, inte över dess paus
            tenor = parts()[3][q][-1]
            z0 = min(z0, at(tenor[0] + tenor[1]) - 0.06)
        go = late + rng.normal(0, 0.010)
        a, z = int((a0 + go - 0.045) * HAND_HZ), int((z0 + go + rng.normal(0, 0.03)) * HAND_HZ)
        u = np.linspace(0, 1, z - a)
        peak = 0.45 if final else 0.55
        way = np.where(u < peak, _smooth(u / peak), _smooth((1 - u) / (1 - peak)))
        mouth[a:z] = np.where(u < peak, start, end) + (middle - np.where(u < peak, start, end)) * way
        swell = force * (0.80 + 0.20 * way)
        tail = min(n, z + int(0.30 * HAND_HZ))
        mouth[z:tail] = end
        level = np.zeros(tail - a)
        level[:z - a] = swell
        level[z - a:] = swell[-1]
        t = np.arange(tail - a) / HAND_HZ
        level *= _smooth(t / rng.uniform(0.11, 0.17)) * np.where(np.arange(tail - a) < z - a, 1, _smooth(1 - (t - (z - a) / HAND_HZ) / 0.20))
        gains = np.ones(tail - a)
        before: tuple[float, float, int] | None = None                                # intonationen, jämningen och tonen före
        for k, (b, beats, m) in enumerate(line):
            i = a if k == 0 else int((at(b) + go + rng.normal(0, 0.009) - 0.03) * HAND_HZ)
            t = np.arange(tail - i) / HAND_HZ
            length = at(b + beats) - at(b)
            aim = m + (throat.tune + rng.normal(0, 3.5)) / 100
            even = 10 ** (rng.normal(0, 0.5) / 20) / _carry(m, float(mouth[min(n - 1, i + int(0.5 * length * HAND_HZ))]), throat)
            if before is None:
                pitch_[i:tail] = aim - rng.uniform(0.2, 0.7) * np.exp(-t / 0.05)      # han söker sig upp till tonen
                gains[i - a:] = even
            else:
                glide = _smooth(t / (rng.uniform(0.07, 0.11) + 0.004 * abs(m - before[2])))
                pitch_[i:tail] = before[0] + (aim - before[0]) * glide
                gains[i - a:] = before[1] + (even - before[1]) * glide
                # samma ton igen: läpparna sluts ett ögonblick. En ny ton binds, med en antydan till nytt tag
                dip = 0.42 if m == before[2] else 0.18
                j = max(a, i - int(0.05 * HAND_HZ))
                shut = np.exp(-0.5 * ((np.arange(j, tail) / HAND_HZ - i / HAND_HZ - 0.01) / 0.028) ** 2)
                level[j - a:] *= 1 - dip * shut
                mouth[j:tail] *= 1 - 0.8 * dip * shut
            vib[i:tail] = depth * min(1.0, 0.15 + length / 1.6) * _smooth((t - rng.uniform(0.18, 0.38)) / 0.5)
            before = (aim, even, m)
        amp[a:tail], want[a:tail] = level * gains, level
        if singer % 5 < 3:                                                            # andningen: kort, mjuk, och inte alla på en gång
            long = int(rng.uniform(0.22, 0.32) * HAND_HZ)
            j = a - long - int(rng.uniform(0.01, 0.07) * HAND_HZ)
            if j > 0:
                air[j:j + long] += np.sin(np.pi * np.linspace(0, 1, long) ** 1.5) ** 2 * np.median(gains)
                mouth[j:j + long] = 1.5
    k = np.hanning(int(0.03 * HAND_HZ))
    k /= k.sum()
    vib, mouth = np.convolve(vib, k, "same"), np.clip(np.convolve(mouth, k, "same"), 0, 3)
    wander = lambda hz: _wander(rng, n, hz * RATE / HAND_HZ)
    swing = np.sin(2 * np.pi * np.cumsum(rate * (1 + 0.09 * wander(1.2))) / HAND_HZ + rng.uniform(0, 6.28))
    cents = vib * swing + 4.0 * wander(0.6) + 2.0 * wander(11.0)
    amp *= 1 + 0.05 * wander(5.0) + 0.06 * vib / depth * np.roll(swing, 12)
    loud = np.clip(2 * amp / max(1e-9, float(np.quantile(amp[amp > 0], 0.95))) - 0.3, 0, 2)
    when, slow = np.arange(whole) / RATE, np.arange(n) / HAND_HZ
    hz, amp, air, mouth, loud = (np.interp(when, slow, y) for y in (_hz(pitch_ + cents / 100), amp, air, mouth, loud))
    phase = np.cumsum(hz) / RATE + rng.uniform()
    h = _harmonics(_hz(f_mid + 6))                                                    # inget över `TOP_HZ` ens på stämmans höga toner
    cords = np.array([_table(h ** -(s + throat.slope), np.full(len(h), -np.pi / 2)) for s in SLOPES])
    x = amp * _read(cords, loud, phase)
    x += np.convolve(rng.standard_normal(whole), [0.25, 0.5, 0.25], "same") * (0.006 * amp * (phase % 1.0) ** 2 + 0.20 * air)
    size = _size(whole)
    f, coarse = np.fft.rfftfreq(size, 1 / RATE), np.linspace(0, RATE / 2, 1 << 14)
    total = np.zeros(len(f), complex)
    for v in range(4):                                                                # två grannvokaler i taget, i samma fas
        share = np.maximum(0, 1 - np.abs(mouth - v))
        if share.any():
            total += np.fft.rfft(x * share, size) * np.interp(f, coarse, _mouth(coarse, v, throat))
    return np.fft.irfft(total * f ** 2 / (f ** 2 + 60 ** 2), size)[:whole], want


def _together(singers: list[tuple[np.ndarray, np.ndarray]], places: list[tuple[float, float, float]]) -> np.ndarray:
    """Stämman i två grupper (2, rutor). Få röster på nästan samma ton svävar mot varandra, och rummet svarar olika
    på tonerna: de lyssnar på varandra där de står och håller den styrka frasen ska ha."""
    groups = np.zeros((2, len(singers[0][0])))
    for q, (x, _) in enumerate(singers):
        groups[q % 2] += x
    k = np.hanning(int(0.24 * HAND_HZ))
    k /= k.sum()
    step = RATE // HAND_HZ
    want = np.convolve(np.mean([w for _, w in singers], axis=0) ** 2, k, "same")
    power = np.mean(_room([(x, *place) for x, place in zip(groups, places)], groups.shape[1]) ** 2, axis=1)
    heard = np.append(power, np.zeros(-len(power) % step)).reshape(-1, step).mean(axis=1)
    heard = np.convolve(heard, k, "same")
    m = min(len(want), len(heard))
    want, heard = np.maximum(want[:m], 1e-9), np.maximum(heard[:m], 1e-9)
    sings = want > 0.05 * want.max()
    ratio = want / heard / float(np.median((want / heard)[sings]))
    gain = np.where(sings, np.clip(ratio ** 0.45, 0.5, 2.6), 1.0)
    gain = np.convolve(np.pad(gain, len(k) // 2, "edge"), k, "same")[len(k) // 2:][:m]
    groups *= np.interp(np.arange(groups.shape[1]) / step, np.arange(m), gain)
    return groups / np.sqrt(np.mean(groups.sum(axis=0) ** 2) / np.mean(want))


# ------------------------------------------------------------- rummet
Stage = list[tuple[np.ndarray, float, float, float]]          # musikerna som `_room` vill ha dem
ROOM_M = (12.0, 9.0, 4.4)
EAR_M = (6.0, 2.4, 1.7)
REED_ROOM = 0.13            # dragspelets del av efterklangen
NEAR = 0.6                  # studsarna mot det raka ljudet: mer än så tar ut enskilda toner i melodin
TAIL_S = 1.5                # efterklangen, tid till -60 dB i mellanregistret


def _early(where: tuple[float, float, float], n: int) -> np.ndarray:
    """Vägen från en plats till de två mikrofonerna (17 cm och 110° isär): rakt och över väggarna, högst tre studsar. Spektra (2, f)."""
    straight = np.linalg.norm(np.subtract(where, EAR_M))
    taps = np.zeros((4, 2, int(0.13 * RATE)))
    span = range(-2, 3)
    for ix in span:
        for iy in span:
            for iz in span:
                bounces = abs(ix) + abs(iy) + abs(iz)
                if bounces > 3:
                    continue
                image = [size * i + (w if i % 2 == 0 else size - w) for i, size, w in zip((ix, iy, iz), ROOM_M, where)]
                for ear, side in enumerate((-1, 1)):
                    way = np.subtract(image, np.add(EAR_M, (0.085 * side, 0, 0)))
                    far = float(np.linalg.norm(way))
                    aim = np.array([side * np.sin(np.radians(55)), np.cos(np.radians(55)), 0])
                    heard = 0.5 + 0.5 * float(way @ aim) / far
                    at = int(round((far - straight) / 343 * RATE)) + 40
                    if at < taps.shape[2]:
                        taps[bounces, ear, at] += heard * 0.5 ** bounces * (NEAR if bounces else 1.0) * straight / far
    short = 1 << 13
    f = np.fft.rfftfreq(short, 1 / RATE)
    paths = sum(np.fft.rfft(taps[b], short) / (1 + (f / 5500) ** 2) ** (0.5 * b) for b in range(4))   # väggen tar mest av diskanten
    return np.fft.rfft(np.fft.irfft(paths, short), n)


def _even(right: float, away: float, much: float) -> dict[int, float]:
    """Hur mycket starkare eller svagare dragspelaren tar varje ton för att den ska bli lika stark i rummet på sin plats."""
    n = 1 << 17
    power = np.sum(np.abs(_early((EAR_M[0] + right, EAR_M[1] + away, 1.2), n) + much * _tail(n)) ** 2, axis=0)
    k = np.hanning(int(8 * n / RATE) | 1)                                             # så brett som tungorna svävar
    power = np.convolve(power, k / k.sum(), "same")
    f = np.fft.rfftfreq(n, 1 / RATE)
    heard = {}
    for m in range(48, 85):
        h = _harmonics(_hz(m))[:12]
        weight = (h ** (-(SOFT + LOUD) / 2) * _case(h * _hz(m))) ** 2
        heard[m] = float(np.sum(weight * np.interp(h * _hz(m), f, power)) / weight.sum())
    middle = float(np.median(list(heard.values())))
    return {m: float(np.clip((middle / v) ** 0.5, 0.6, 1.7)) for m, v in heard.items()}


def _tail(n: int) -> np.ndarray:
    """Den diffusa klangen efter studsarna: brus som dör ut fortare ju ljusare det är, olika i öronen. Spektra (2, f)."""
    rng = _rng(6)
    m = int(1.9 * TAIL_S * RATE)
    t = np.arange(m) / RATE
    f = np.fft.rfftfreq(m, 1 / RATE)
    out = np.zeros((2, m))
    edges = [0, 200, 400, 800, 1600, 3200, 6400]
    # två mikrofoner 17 cm isär hör samma sak i basen och olika saker i diskanten: annars byter en ton sida för att den är A och inte H
    alike = 0.66 * np.maximum(0, np.sinc(2 * f * 0.17 / 343))                          # 0,66: de pekar åt var sitt håll
    both, *own = (np.fft.rfft(rng.standard_normal(m)) for _ in range(3))
    for c in range(2):
        spec = np.sqrt(alike) * both + np.sqrt(1 - alike) * own[c]
        for lo, hi, life in zip(edges, edges[1:], (1.05, 1.1, 1.0, 0.9, 0.7, 0.42)):
            centre = np.sqrt(max(lo, 90) * hi)
            part = np.fft.irfft(spec * np.exp(-0.5 * (np.log2(np.maximum(f, 1) / centre) / 0.6) ** 2), m)
            out[c] += part * np.exp(-6.91 * t / (life * TAIL_S)) * (centre / 800) ** -0.25
    out *= _smooth((t - 0.012) / 0.05) * np.clip((t[-1] - t) / 0.1, 0, 1)
    return np.fft.rfft(out / np.sqrt(np.sum(out ** 2) / 2), n)


def _room(stage: Stage, n: int) -> np.ndarray:
    """Musikerna (ljudet, meter åt höger, meter bort, andel efterklang) i rummet: stereo (n, 2)."""
    size = _size(n + 2 * RATE)
    total, wet = np.zeros((2, size // 2 + 1), complex), np.zeros(size // 2 + 1, complex)
    for x, right, away, much in stage:
        spec = np.fft.rfft(x, size)
        total += spec * _early((EAR_M[0] + right, EAR_M[1] + away, 1.2), size)
        wet += much * spec
    total += wet * _tail(size)
    f = np.fft.rfftfreq(size, 1 / RATE)
    total *= (f / np.maximum(1e-9, np.sqrt(f ** 2 + LOW_HZ ** 2))) ** 2 / np.sqrt(1 + (f / TOP_HZ) ** 12)
    return np.fft.irfft(total, size)[:, :n].T


# --------------------------------------------------------------------------- stycket
def _ramp(n: int, verse: float, refrain: float) -> np.ndarray:
    """En styrka i versen och en annan där kören har melodin, med mjuk övergång på slaget före."""
    times = beat_times()
    at, level = [0.0], [verse]
    for i in range(1, len(times) // 4):
        if _sung(i) != _sung(i - 1):
            at += [times[4 * i] - 0.35, times[4 * i] - 0.08]
            level += [level[-1], refrain if _sung(i) else verse]
    return np.interp(np.arange(n) / RATE, at, level)


def players() -> tuple[Stage, Stage, int]:
    """Musikerna på sina platser: de som har melodin, de som har kompet, och hur många rutor stycket är."""
    bars, _ = score()
    times = beat_times()
    n = int(RATE * (times[-5] + END_S + 1.5))
    chords = [c for _, _, cs in bars for c in cs]
    tune = melody()
    lead: list[tuple[float, float, int]] = []
    under: list[tuple[float, float, int]] = []
    shade: list[tuple[float, float, int]] = []                                        # dragspelet över kören, svagt
    bowed: list[tuple[float, float, int]] = []
    for i, (who, at, length, m) in enumerate(tune):
        last = i == len(tune) - 1
        length = END_S if last else length
        bar = int(np.searchsorted(times, at + 1e-6) - 1) // 4
        if who == "kör":                                                              # i vers ett dragspelet, svagast först; sist fiolerna
            if bar > 16:
                bowed.append((at, length, m + 12))
            if bar <= 12 or last:
                shade.append((at, length * 0.93, m + 12))
            continue
        low = second(m - KEY, chords[int(np.searchsorted(times, at + 1e-6)) - 1]) + KEY
        if who == "dragspel":
            lead.append((at, length * 0.93, m))
        else:
            bowed.append((at, length, m))
        under.append((at, length * 0.93, low))
    pressure = _bellows(n)
    stage: Stage = []
    comp: Stage = []
    right, away = 0.0, 2.6                                                            # mitt i, där melodin hör hemma
    even = _even(right, away, REED_ROOM)
    boxes = (_accordion(notes, pressure, even, k) for k, notes in enumerate((lead, under, shade)))
    faint = np.interp(np.arange(n) / RATE, [times[36] - 0.35, times[36] - 0.08], [FIRST_SHADE, 1.0])      # andra omkvädet börjar i takt 9
    for x, y, z, side in zip(*boxes, (0.0, -0.35, 0.35)):
        stage.append((REED * x, right + side, away, REED_ROOM))
        comp.append((SECOND * y + OCTAVE * faint * z, right + side, away, REED_ROOM))
    back = _ramp(n, 1.0, BACK)
    soft = _ramp(n, 1.0, 0.0)                                                         # fiolerna: melodin i versen, skuggan i omkvädet
    for p in range(6):                                                                # sex fioler i en båge till vänster om mitten
        x = _strings(bowed, n, p, True, 13.0)
        place = (-1.35 + 0.45 * p, 3.2 + 0.35 * (p % 2), 0.20)
        stage.append((BOW * soft * x, *place))
        comp.append((0.75 * OCTAVE * (1 - soft) * x, *place))
    # kören bakom dem: tenorerna mitt i, de djupa på var sida, två grupper i varje stämma
    for v, (phrases, count) in enumerate(zip(parts(), SINGERS)):
        places = [(side, *((4.0, 0.24) if v == 3 else (4.6, 0.30))) for side in ((-2.6, -1.2), (1.3, 2.7), (-1.9, 2.0), (-0.35, 0.4))[v]]
        for x, place in zip(_together([_singer(phrases, n, v, q) for q in range(count)], places), places):
            if v < 3:
                comp.append((_ramp(n, HUM[v], UNDER) * x, *place))
            else:                                                                     # i versen är tenorerna en stämma bland de andra
                stage.append((SING * (1 - soft) * x, *place))
                comp.append((HUM[v] * soft * x, *place))
    # en matta av djupare stråkar i första versens omkväde och hela den andra, alltid under melodin
    lines: list[list[tuple[float, float, int]]] = [[], [], []]
    for i, (verse, _, cs) in enumerate(bars[:-1]):
        if verse == 2 or i > 4:
            for half in (0, 2):
                at, length = times[4 * i + half], times[4 * i + half + 2] - times[4 * i + half]
                for line, m in zip(lines, sorted(54 + (c + KEY - 54) % 12 for c in CHORD[cs[half]][:3])):
                    if line and line[-1][2] == m:
                        line[-1] = (line[-1][0], line[-1][1] + length, m)             # samma ton ligger kvar
                    else:
                        line.append((at, length, m))
    for v, line in enumerate(lines):
        for q in range(2):
            comp.append((PAD * back * _strings(line, n, 10 + 2 * v + q, False, 8.0), (-2.4, 0.9, 2.5)[v] + 0.5 * q, 4.2, 0.26))
    # kompet: basen på ett och tre, ackordet brutet på åttondelarna däremellan
    guitar = np.zeros(n)
    rng = _rng(7)
    count = 0

    def put(m: int, at: float, hold: float, gain: float, force: float) -> None:
        nonlocal count
        count += 1
        force = float(np.clip(force + rng.normal(0, 0.09), 0.05, 1))
        _add(guitar, gain * _pluck(m, hold, force, count), at + max(-0.02, rng.normal(0.002, 0.008)))

    for i, (_verse, _, cs) in enumerate(bars[:-1]):
        for beat, name in enumerate(cs):
            at, length = times[4 * i + beat], times[4 * i + beat + 1] - times[4 * i + beat]
            tones = [48 + KEY + c for c in CHORD[name]]
            if beat % 2 == 0:
                put(tones[0] - 12 if tones[0] > 52 else tones[0], at, 2 * length, 0.80, 0.62 if beat == 0 else 0.5)
            else:
                put(tones[2] + 12, at, 1.2 * length, 0.42, 0.38)
            put(tones[1] + 12, at + length / 2, 1.2 * length, 0.38, 0.32)
    for k, m in enumerate((38, 45, 50, 54, 57)):                                      # sluttonen: ackordet brutet uppåt
        put(m - 2 + KEY, times[-5] + 0.075 * k, END_S - 0.6, 0.6, 0.45)
    comp.append((PLUCK * back * guitar, 1.3, 2.3, 0.13))
    return stage, comp, n


def synth() -> np.ndarray:
    """Musiken i rummet, stereo (rutor, 2) i `RATE`."""
    stage, comp, n = players()
    y = _room(stage + comp, n)
    t = np.arange(n) / RATE
    return y * _smooth((n / RATE - t) / 1.6)[:, None]


def make() -> np.ndarray:
    """Klippet, gjort från början: musiken med tystnad före och efter, och topparna mjukt nedtagna i stället för överstyrda."""
    pad = np.zeros((int(RATE * RADIO_PAD_S), 2))
    y = np.concatenate([pad, synth(), pad])
    y /= np.sqrt(np.mean(y ** 2))
    k = int(0.005 * RATE)
    top = np.max(np.abs(y), axis=1)
    blocks = np.append(top, np.zeros(-len(top) % k)).reshape(-1, k).max(axis=1)
    near = np.max([np.roll(blocks, s) for s in range(-6, 7)], axis=0)                 # nivån hinner sänkas före toppen
    gain = np.minimum(1.0, (PEAK / np.maximum(near, 1e-9)) ** 0.75)
    w = np.hanning(13)[1:-1]
    gain = np.convolve(np.pad(gain, 5, "edge"), w / w.sum(), "valid")
    y *= np.interp(np.arange(len(y)) / k - 0.5, np.arange(len(gain)), gain)[:, None]
    return _norm(y, TOP)


@cache
def clip() -> np.ndarray:
    """Klippet, stereo (rutor, 2) i `RATE`, gjort en gång."""
    y = make()
    y.setflags(write=False)
    return y


def mono() -> np.ndarray:
    """Klippet i mono i `ambience.RATE`, att mäta bland de andra ljuden."""
    from ui.ambience import RATE as LOW
    x = clip().mean(axis=1)
    step = math.gcd(LOW, RATE)
    a, b = RATE // step, LOW // step
    x = np.append(x, np.zeros(-len(x) % a))
    m = len(x) // a * b
    return np.fft.irfft(np.fft.rfft(x)[:m // 2 + 1], m) * m / len(x)


def bed() -> np.ndarray:
    """Början av klippet i `ambience.RATE`, att ligga svagt under en nyhet: tonas in, och ut när rösten tystnat."""
    from ui.ambience import RATE as LOW
    x = mono()[:int(BED_S * LOW)].copy()
    for n, part in ((int(BED_IN_S * LOW), slice(None, None)), (int(BED_OUT_S * LOW), slice(None, None, -1))):
        x[part][:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def mp3() -> bytes:
    """Filen som klienten hämtar: stereo, finare packad än de andra ljuden (`COMPRESSION`)."""
    import soundfile
    buf = io.BytesIO()
    soundfile.write(buf, clip().astype(np.float32), RATE, format="MP3", subtype="MPEG_LAYER_III", compression_level=COMPRESSION)
    return buf.getvalue()


if __name__ == "__main__":
    import soundfile
    soundfile.write(sys.argv[1], clip(), RATE, subtype="PCM_16")
    print(f"{sys.argv[1]}: {len(clip()) / RATE:.1f} s")
