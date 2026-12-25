"""Suliko på Radio Moskva (SU1): spelets egen version, gjord av egen syntes. Ingen inspelning, inga samplingar, ingen röst.

    uv run python web/suliko.py fil.wav     # klippet som det hörs, att lyssna på

Melodin är Varinka Tseretelis (1874–1948), till Akaki Tseretelis dikt från 1895. Källan och skälet till att den är fri står i
`web/README.md`. Bara melodin är hennes: ackorden, andrastämman (den räknas ur ackorden, `second`), basen, det brutna kompet,
formen och klangerna är spelets. Tonerna står i C-dur, som i trycket från 1937 de är jämförda med, och spelas i D-dur (`KEY`).

Klangen (kaptenen 2026-12-25: "bra men högre kvalitet") är instrument i ett rum, inte en syntes genom en radio: dragspelets tungor i
svävning och bälgens tryck (`_accordion`), stråkar som är flera spelare (`_strings`), en strängmodell för det som knäpps (`_pluck`) och
ett rum i stereo (`_room`). Inget brus läggs på och inget överstyrs. Melodin ska alltid höras bäst (`tests/test_suliko.py`).

Formen: en takts förspel, en vers med dragspel (omkvädet två gånger), en vers med stråkar och dragspelet under, och en slutton."""
from __future__ import annotations

import io
import math
import sys
from functools import cache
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
RATE = 32000                # hela klippets takt: allt instrumenten har upp till `TOP_HZ`, och bitarna räcker till det
LOW_HZ, TOP_HZ = 45, 12000
COMPRESSION = 0.7           # libsndfile: 0 bäst kvalitet … 1 minst fil; med 0,8 försvinner allt över 10 kHz
TOP = 0.65                  # stereo hörs starkare än röstens mono i radiohytten (klientens panorering): därför inte 0,8
PEAK = 3.6                  # toppar över så många gånger medelnivån tas ned
REED, SECOND, BOW, PAD, PLUCK = 0.36, 0.10, 0.22, 0.05, 0.23     # styrkorna i rummet: melodin överst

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


def _bellows(notes: list[tuple[float, float, int]], n: int) -> np.ndarray:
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
        floor = 0.0 if not joined else 0.62 if m != before[1] else 0.34               # stråkbytet hörs mer på samma ton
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
def players() -> tuple[Stage, Stage, int]:
    """Musikerna på sina platser: de som har melodin, de som har kompet, och hur många rutor stycket är."""
    bars, _ = score()
    times = beat_times()
    n = int(RATE * (times[-5] + END_S + 1.5))
    chords = [c for _, _, cs in bars for c in cs]
    tune = melody()
    lead: list[tuple[float, float, int]] = []
    under: list[tuple[float, float, int]] = []
    bowed: list[tuple[float, float, int]] = []
    for i, (verse, at, length, m) in enumerate(tune):
        last = i == len(tune) - 1
        length = END_S if last else length
        low = second(m - KEY, chords[int(np.searchsorted(times, at + 1e-6)) - 1]) + KEY
        (lead if verse == 1 else bowed).append((at, length * (0.93 if verse == 1 else 1.0), m))
        under.append((at, length * 0.93, low))
    pressure = _bellows(under, n)
    stage: Stage = []
    comp: Stage = []
    right, away = 0.0, 2.6                                                            # mitt i, där melodin hör hemma
    even = _even(right, away, REED_ROOM)
    for x, y, side in zip(_accordion(lead, pressure, even, 0), _accordion(under, pressure, even, 1), (0.0, -0.35, 0.35)):
        stage.append((REED * x, right + side, away, REED_ROOM))
        comp.append((SECOND * y, right + side, away, REED_ROOM))
    for p in range(6):                                                                # sex fioler i en båge till vänster om mitten
        stage.append((BOW * _strings(bowed, n, p, True, 13.0), -1.35 + 0.45 * p, 3.2 + 0.35 * (p % 2), 0.20))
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
            comp.append((PAD * _strings(line, n, 10 + 2 * v + q, False, 8.0), (-2.4, 0.9, 2.5)[v] + 0.5 * q, 4.2, 0.26))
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
    comp.append((PLUCK * guitar, 1.3, 2.3, 0.13))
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
