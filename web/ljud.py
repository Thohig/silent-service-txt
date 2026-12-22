"""Ljudet till webbklienten (docs/PLAN_VARLDEN_D3.md 6.1): slingorna och engångsljuden förrenderade som filer.

    uv run python web/ljud.py [mål]     # standard web/client/dist/ljud; web/bygg.py lägger dem i flerspel/ljud
    uv run python web/ljud.py --namn    # bara namnen, till klientens prov (test/fixturer/ljudnamn.json)

Samma syntes som Textual-versionen spelar (`ui/ambience.py`, `ui/audio.py`, `ui/menu_audio.py`), så att ljudet bara
finns på ett ställe. Radio Moskvas inspelningar (`ui/radio/`) går genom `menu_audio.radio_voice` här, inte i klienten.

Filerna är MP3 (libsndfile genom `soundfile`, högst 2,5 MB i allt, `test_webbljud.py`), i mappar efter slag:

    ombord/    båtens slingor (`ambience.synth_ambience`, 6 s; de med händelser utan dem, `beds`)
    larm/      larmen, klockorna och kortvågen (`audio.synth_cues`)
    hydrofon/  det sonaren hör och de egna ljuden (`audio.synth_transients`)
    meny/      menyns slingor och engångsljud (`menu_audio.synth_menu`, `synth_oneshots`)
    radio/     sändningarna, filnamnet som inspelningens (textens kontrollsumma)
    avdelning/ avdelningarnas egna ljud (`synth_avdelning`, slingorna 6 s, och `synth_avdelning1`), till rummen
               i båten som karta; klienten känner dem med namn (`src/ljud/avdelning.ts`, `AVDELNINGSLJUD`)
    handelser/ det som händer i slingorna (L2): knak, droppar, slag, repliker, var för sig (`synth_handelser`)

En slinga på 6 s där samma knak kommer på samma ställe hörs som en slinga. Därför ligger händelserna för sig:
`HANDELSER` säger vilka som hör till en slinga och hur långt emellan, och klientens mixer strör ut dem så länge
lagret hörs. Hydrofonens ljud som upprepas har varianter (`VARIANTER`, `hydrofon/ping_2` …): mixern väljer en annan än
den förra. Båda står i manifestet; den som spelar ett ljud behöver bara dess namn.

En MP3 börjar med avkodarens fördröjning och slutar med utfyllnad, så en slinga får `PAD_S` av sig själv vikt runt i
båda ändar. Ljudet är periodiskt, så varje fönster på exakt `rutor` rutor därinne är sömlöst: klienten loopar från
`pad` till `pad + rutor` och fördröjningen spelar ingen roll. `ljud.json` säger för varje ljud filen, om det är en
slinga, längden i rutor och en kontrollsumma (klienten hämtar `fil?v=…`, så att ett ändrat ljud inte tas ur cachen).
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PAD_S = 0.25                 # så mycket av slingan som viks runt i varje ände
COMPRESSION = 0.4            # libsndfile: 0 bäst kvalitet … 1 minst fil
MANIFEST = "ljud.json"


# Hydrofonens ljud i flera varianter: så många av var (den första är verkstadens och har namnet utan nummer).
VARIANTER = {"ping": 4, "explosion": 4, "splash": 3, "ice": 4, "breakup": 3, "launch": 3}

# Slingan ⇒ (händelserna i den, sekunder emellan (minst, mest; oftare kort än långt), styrka mot lagret).
HANDELSER = {
    "ombord/creak": ([f"handelser/knak{i}" for i in range(1, 7)], (0.3, 3.3), 1.0),
    "ombord/groan": ([f"handelser/knak{i}" for i in range(1, 7)], (1.0, 7.0), 0.25),
    "ombord/drip": ([f"handelser/dropp{i}" for i in range(1, 6)], (0.15, 2.0), 1.0),
    "ombord/repair": ([f"handelser/slag{i}" for i in range(1, 6)], (0.35, 3.5), 1.0),
    "ombord/repair_quiet": ([f"handelser/grepp{i}" for i in range(1, 5)], (0.8, 4.0), 1.0),
    "ombord/crew": ([f"handelser/replik{i}" for i in range(1, 7)] + ["handelser/klirr"], (0.2, 2.5), 0.9),
    "avdelning/sorl": ([f"handelser/replik{i}" for i in range(1, 7)] + ["handelser/sked"], (0.1, 1.8), 0.8),
    "avdelning/torpedrum": ([f"handelser/dropp{i}" for i in range(1, 6)], (0.5, 4.0), 0.45),
    "avdelning/kondens": ([f"handelser/dropp{i}" for i in range(1, 6)], (0.5, 4.5), 1.0),
    "avdelning/anga": ([f"handelser/tick{i}" for i in range(1, 5)], (0.1, 1.8), 0.5),
}


def groups() -> dict[str, tuple[bool, dict[str, np.ndarray]]]:
    """Mapp ⇒ (slingor?, namn ⇒ mono i `ambience.RATE`)."""
    from ui import ambience, audio, menu_audio
    menu = menu_audio.synth_menu()
    return {
        "ombord": (True, {**ambience.synth_ambience(), **beds()}),
        "larm": (False, audio.synth_cues()),
        "hydrofon": (False, {**audio.synth_transients(), **synth_varianter()}),
        "meny": (True, menu),
        "meny1": (False, menu_audio.synth_oneshots()),
        "radio": (False, radio()),
        "avdelning": (True, synth_avdelning()),
        "avdelning1": (False, synth_avdelning1()),
        "handelser": (False, synth_handelser()),
    }


TARGET = {"meny1": "meny", "avdelning1": "avdelning"}     # engångsljuden i samma mapp som slingorna


def radio() -> dict[str, np.ndarray]:
    """Sändningarna med inspelning, genom kortvågsmottagaren (`radio_voice`). Utan inspelning: bara brus i klienten,
    som i Textual-versionen utan Milena."""
    from ui import menu_audio, menutext
    out = {}
    for i, b in enumerate(menutext.BULLETINS):
        x = menu_audio.recorded(b.ru)
        if x is not None and len(x):
            out[menu_audio.recording_path(b.ru).stem] = menu_audio.radio_voice(x, seed=i + 1)
    return out


# --------------------------------------------------------------------------- avdelningarna
# Rummen i båten som karta (beslutat 2026-12-20): ljud som bara hörs i en avdelning. Slingorna är periodiska över
# `ambience.LOOP_S` med `ambience`s byggstenar (brus format i frekvensplanet, toner med helt antal perioder), som
# båtens andra slingor; engångsljuden är korta och filtreras i frekvensplanet (snabbt, ingen slinga i Python).
# Ingen slump utanför fasta frön. Det som redan finns återanvänds av klienten under sitt gamla namn (avdelning.ts).

def _fband(x: np.ndarray, lo: float, hi: float, tilt: float = 0.0) -> np.ndarray:
    """Bandpass i frekvensplanet (mjuka kanter), tilt dB/oktav."""
    from ui.audio import _band
    return _band(x, lo, hi, tilt)


def _rnd(seconds: float, seed: int) -> np.ndarray:
    from ui.ambience import RATE
    return np.random.default_rng(seed).standard_normal(int(RATE * seconds))


def _tt(seconds: float) -> np.ndarray:
    from ui.ambience import RATE
    return np.arange(int(RATE * seconds)) / RATE


def _pk(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    return peak * x / max(1e-9, float(np.max(np.abs(x))))


def _ends(x: np.ndarray, fade_in: float = 0.005, fade_out: float = 0.05) -> np.ndarray:
    from ui.ambience import RATE
    t = np.arange(len(x)) / RATE
    return x * np.minimum(1.0, t / fade_in) * np.clip((len(x) / RATE - t) / fade_out, 0.0, 1.0)


def _at(out: np.ndarray, snd: np.ndarray, seconds: float, gain: float = 1.0) -> None:
    from ui.ambience import RATE
    a = int(seconds * RATE)
    k = min(len(snd), len(out) - a)
    if k > 0:
        out[a:a + k] += gain * snd[:k]


def _clank(seconds: float, seed: int, f: float) -> np.ndarray:
    """Stål mot stål inne i båten: en kort smäll och en ring som klingar av."""
    t = _tt(seconds)
    ring = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (14 + 9 * k))
               for k, a in ((1.0, 1.0), (2.37, 0.6), (4.1, 0.3), (6.3, 0.15)))
    hit = _fband(_rnd(seconds, seed), 200, 5000, -2) * np.exp(-t * 90)
    thud = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 25)
    return _pk(ring + 0.6 * _pk(hit) + 0.5 * thud)


def _morse_keying(code: str, seed: int) -> np.ndarray:
    """Nyckelns hölje över hela slingan: tecknen i `code` (punkt, streck, mellanslag mellan tecken, / efter en
    grupp), med punktens längd så att de fyller slingan, mjuka flanker (5 ms) och lite handstil (`seed`)."""
    from ui.ambience import LOOP_S, RATE, _N
    units = {".": 2, "-": 4, " ": 2, "/": 6}
    dot = LOOP_S / (sum(units[c] for c in code) * 1.06)            # handstilen drar ut högst 6 %
    rng = np.random.default_rng(seed)
    env = np.zeros(_N)
    at = 0.0
    for c in code:
        if c in ".-":
            n = dot * (1 if c == "." else 3) * rng.uniform(0.95, 1.06)
            env[int(at * RATE):int((at + n) * RATE)] = 1.0
            at += n + dot * rng.uniform(0.95, 1.06)
        else:
            at += dot * units[c]
    k = int(RATE * 0.005)
    return np.convolve(np.concatenate([env[-k:], env]), np.ones(k) / k, mode="full")[k:k + _N]


DIGITS = {"0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....", "6": "-....",
          "7": "--...", "8": "---..", "9": "----."}


def _groups(seed: int, count: int) -> str:
    """Femsiffergrupper ur fröet (inget meddelande, som chiffret i radions telegram)."""
    rng = np.random.default_rng(seed)
    return "".join(" ".join(DIGITS[str(int(d))] for d in rng.integers(0, 10, 5)) + "/" for _ in range(count))


def synth_varianter() -> dict[str, np.ndarray]:
    """Varianterna utom den första, lika starka som den (RMS)."""
    from ui import audio
    out = {}
    for name, count in VARIANTER.items():
        make = getattr(audio, f"synth_{name}")
        rms = np.sqrt(np.mean(make() ** 2))
        for i in range(1, count):
            x = make(i)
            x = x * rms / np.sqrt(np.mean(x ** 2))
            out[f"{name}_{i + 1}"] = x * min(1.0, 0.95 / np.max(np.abs(x)))
    return out


def beds() -> dict[str, np.ndarray]:
    """Ombords slingor som har händelser (`HANDELSER`), utan dem: det som ligger under, i samma styrka som förut."""
    from ui.ambience import _lfo, _norm, _shaped
    voices = _shaped(261, 250, 700, -2) * _lfo(1 / 3, 0.5) * _lfo(1.5, 0.4) + 0.4 * _shaped(262, 900, 1500, 0) * _lfo(5 / 6, 0.6)
    return {
        "creak": 0.12 * _norm(_shaped(231, 60, 400, -4) * _lfo(1 / 3, 0.6)),             # stålet som spänner sig
        "groan": _norm(_shaped(32, 25, 140, -6) * _lfo(0.33, 0.8) * _lfo(1 / 6, 0.5, 2.0)),
        "drip": 0.35 * _norm(_shaped(43, 80, 900, -4) * _lfo(1 / 3, 0.9)),
        "repair": 0.12 * _norm(_shaped(46, 200, 3000, -2) * _lfo(0.8, 0.9)),
        "repair_quiet": 0.25 * _norm(_shaped(48, 1500, 6000, -1) * _lfo(1.5, 1.0)),
        "crew": 0.12 * _norm(voices),
    }


def synth_handelser() -> dict[str, np.ndarray]:
    """Det som händer i slingorna, var för sig (`HANDELSER`)."""
    from ui import ambience
    from ui.ambience import RATE

    def stal(x: np.ndarray) -> np.ndarray:                            # stål, inte plåtburk (`ambience.synth_creak`)
        return _ends(_fband(np.pad(x, (0, 400)), 40, 1400, 0), 0.003, 0.01)

    def replik(seed: int) -> np.ndarray:
        """Några stavelser genom ett skott: tonfallet hörs, inga ord (`ambience.synth_crew`)."""
        rng = np.random.default_rng(seed)
        parts = []
        for _ in range(rng.integers(3, 8)):
            parts += [ambience._syllable(rng), np.zeros(int(RATE * rng.uniform(0.02, 0.09)))]
        x = np.concatenate(parts)
        f = np.fft.rfftfreq(len(x), 1 / RATE)
        spec = np.fft.rfft(x) * (np.exp(-0.5 * ((f - 480) / 250) ** 2) + 0.5 * np.exp(-0.5 * ((f - 1150) / 290) ** 2))
        return _ends(np.fft.irfft(spec, len(x)), 0.01, 0.05)

    def ton(f: float, seconds: float, decay: float) -> np.ndarray:
        t = _tt(seconds)
        return _ends(np.sin(2 * np.pi * f * t) * np.exp(-t * decay), 0.002, 0.03)

    def tick(seed: int) -> np.ndarray:
        t = _tt(0.12)
        return _ends(_fband(_rnd(0.12, seed), 900, 7000, -1) * np.exp(-t * 180) + 0.3 * ton(2100 + 130 * (seed % 7), 0.12, 60),
                     0.0005, 0.02)

    out = {}
    for i in range(1, 7):
        out[f"knak{i}"] = _pk(stal(ambience._creak_sound(np.random.default_rng(310 + i))), 0.9)
        out[f"replik{i}"] = _pk(replik(340 + i), 0.9)
    for i in range(1, 6):
        out[f"dropp{i}"] = _pk(_ends(np.pad(ambience._drop(np.random.default_rng(320 + i)), (0, 300)), 0.001, 0.01), 0.9)
        out[f"slag{i}"] = _pk(_ends(ambience._bang(np.random.default_rng(330 + i)), 0.0005, 0.03), 0.9)
    for i in range(1, 5):
        out[f"grepp{i}"] = _pk(_ends(ambience._ratchet(np.random.default_rng(350 + i)), 0.002, 0.02), 0.9)
        out[f"tick{i}"] = _pk(tick(360 + i), 0.9)
    out["klirr"] = 0.35 * ton(740, 0.4, 12)
    out["sked"] = 0.25 * ton(2500, 0.25, 22)
    return out


def synth_avdelning() -> dict[str, np.ndarray]:
    """Avdelningarnas slingor (6 s, sömlösa som `ambience.synth_ambience`)."""
    from ui.ambience import RATE, _lfo, _norm, _overtones, _shaped, _tone, _with_mid

    # torpedrummet: hydrauliken som håller trycket (pumpens vin, ett ackumulatorandetag); dropparna i rännan strös ut
    hydraulic = (_tone(150) * 0.35 + _tone(300) * 0.15 + _tone(450) * 0.06) * _lfo(1 / 3, 0.35)
    breath = _shaped(101, 60, 700, -4) * _lfo(1 / 6, 0.8) * 0.5
    torpedrum = _norm(hydraulic + breath + 0.12 * _shaped(103, 300, 3000, -3))

    # trådtrumman: trumman snurrar (spärrens klick i jämn takt) och tråden viner ut genom genomföringen
    click = np.zeros(len(hydraulic))
    step = int(RATE / 12)
    click[::step] = 1.0
    k = np.exp(-np.arange(80) / 10) * np.random.default_rng(104).standard_normal(80)
    clicks = np.fft.irfft(np.fft.rfft(click) * np.fft.rfft(np.pad(k, (0, len(click) - 80))), len(click))
    trad = _norm(0.6 * _norm(clicks) + _shaped(105, 1200, 4000, -2) * 0.3 * _lfo(1.5, 0.4)
                 + _tone(240) * 0.25 * _lfo(0.5, 0.3))

    # turbinen i maskinrummet nära: axeln, kugghjulen (växellådans vin) och ångan; tre farter att blanda
    def turbin(seed: int, blade: float, hi: float, gear: float, steam: float) -> np.ndarray:
        rumble = _shaped(seed, 25, hi, -4)
        shaft = (_tone(blade) + 0.5 * _tone(2 * blade) + 0.3 * _tone(3 * blade)) * 0.4
        whine = (_tone(gear) + 0.4 * _tone(gear * 2)) * 0.12 * _lfo(0.5, 0.3)
        hiss = _shaped(seed + 1, 1500, 6000, -1) * steam
        mid = (0.5 * _norm(_overtones(blade)) + _shaped(seed + 30, 150, 800, -3)) * _lfo(blade / 7, 0.3)
        return _with_mid(_norm((rumble + shaft + whine + hiss) * _lfo(blade / 7, 0.2)), mid, 0.3)

    turbin_lag = turbin(111, 12, 500, 230, 0.08)
    turbin_halv = turbin(113, 21, 900, 410, 0.14)
    turbin_full = turbin(115, 33, 1600, 650, 0.22)

    # ånga och värme: läckande ånga vid en fläns (rören som tickar när de värms strös ut)
    anga = _norm(_shaped(121, 2000, 8000, 0) * _lfo(0.5, 0.25) * 0.6 + _shaped(122, 300, 1500, -3) * 0.3)

    # morse som tas emot: chiffergrupper på en bärare som fadar, i kortvågsbrus (takten: playbackRate)
    keying = _morse_keying(_groups(141, 1), 142)
    tone = _tone(760) * (0.75 + 0.25 * _lfo(0.33, 1.0))
    noise = _shaped(143, 300, 3500, -2) * (0.85 + 0.15 * np.sin(2 * np.pi * (1 / 3) * np.arange(len(keying)) / RATE))
    morse = _norm(tone * keying * 0.7 + noise * 0.35)

    # sändaren: sidotonen i hörluren, reläet som klickar vid varje nedslag, transformatorns brum
    key2 = _morse_keying(_groups(151, 1), 152)
    edges = np.abs(np.diff(np.concatenate([key2[-1:], key2]))) > 0.05
    relay = _fband(edges.astype(float), 800, 4000, -2)
    sandare = _norm(_tone(900) * key2 * 0.5 + 0.4 * _norm(relay) + (_tone(50) * 0.2 + _tone(100) * 0.12))

    # tornet: vinden i luckan (byig sus med vissling) och sjön som slår mot tornet
    gust = _lfo(1 / 6, 0.7) * _lfo(1 / 2, 0.3, 0.7)
    vind = _norm(_shaped(161, 200, 4000, -2) * gust + _tone(620) * 0.05 * gust
                 + _shaped(162, 60, 900, -4) * _lfo(1 / 3, 0.9, 1.9) * 0.6)

    # kondens på djupet: ett tyst torn (dropparna mot plåten strös ut)
    kondens = 0.05 * _norm(_shaped(172, 100, 1200, -6))

    # mässen: sorl utan ord, en matta av röster (replikerna och skeden mot muggen strös ut)
    sorl = 0.45 * _norm(_shaped(181, 220, 650, -2) * _lfo(1 / 3, 0.4) * _lfo(11 / 6, 0.3) * _lfo(17 / 6, 0.3, 1.0)
                        + 0.5 * _shaped(182, 850, 1400, 0) * _lfo(7 / 6, 0.5) + 0.2 * _shaped(187, 100, 2000, -3))

    return {"torpedrum": torpedrum, "trad": trad, "turbin_lag": turbin_lag, "turbin_halv": turbin_halv,
            "turbin_full": turbin_full, "anga": anga, "morse": morse, "sandare": sandare,
            "vind": vind, "kondens": kondens, "sorl": sorl}


def synth_avdelning1() -> dict[str, np.ndarray]:
    """Avdelningarnas engångsljud."""
    from ui.ambience import RATE, _with_mid

    # kättingen och vinschen: torpeden hissas in på lastbordet, länk för länk, motorn som drar
    secs = 4.0
    t = _tt(secs)
    katting = np.zeros(len(t))
    for i, at in enumerate(np.arange(0.2, 3.6, 0.17)):
        _at(katting, _clank(0.12, 200 + i, 1400 + 90 * (i % 5)), at, 0.5 + 0.2 * (i % 3) / 2)
    motor = (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 220 * t)) * np.minimum(1, t / 0.3) \
        * np.clip((3.7 - t) / 0.3, 0, 1)
    katting = _ends(_pk(katting + 0.35 * motor, 0.8), fade_out=0.3)
    _at(katting, _pk(_clank(0.8, 211, 260), 0.7), 3.6)          # torpeden landar i rännan

    # bakluckan stängs: gångjärnet, smällen och ringen, spärren som går i lås
    secs = 1.6
    t = _tt(secs)
    lucka = np.zeros(len(t))
    _at(lucka, _fband(_rnd(0.25, 220), 300, 2000, -2) * np.exp(-_tt(0.25) * 6) * 0.3, 0.0)
    _at(lucka, _clank(1.2, 221, 180), 0.25)
    _at(lucka, np.sin(2 * np.pi * 55 * _tt(0.6)) * np.exp(-_tt(0.6) * 9) * 0.9, 0.25)
    _at(lucka, _clank(0.3, 222, 900) * 0.4, 0.85)
    lucka = _ends(_pk(lucka, 0.85), fade_out=0.2)

    # skottet inifrån: tryckluften som slår, torpeden som går, vattnet som forsar in i röret och ventilen som andas ut
    secs = 3.2
    t = _tt(secs)
    bang = np.sin(2 * np.pi * (60 - 25 * np.minimum(t, 0.4)) * t) * np.exp(-t * 7)
    blast = _fband(_rnd(secs, 230), 80, 2500, -3) * np.exp(-t * 4) * np.minimum(1, t / 0.01)
    rush = _fband(_rnd(secs, 231), 150, 3000, -2) * np.clip((t - 0.4) / 0.2, 0, 1) * np.exp(-np.maximum(t - 0.6, 0) * 1.2)
    vent = _fband(_rnd(secs, 232), 2000, 7000, 0) * np.clip((t - 1.2) / 0.1, 0, 1) * np.exp(-np.maximum(t - 1.2, 0) * 2.5)
    skott = _ends(_pk(1.2 * bang + 0.8 * _pk(blast) + 0.6 * _pk(rush) + 0.25 * _pk(vent), 0.9), fade_out=0.5)

    # vattnet rinner av tornet och däcket när vi bryter ytan: forsar, glesnar och droppar
    secs = 6.0
    t = _tt(secs)
    pour = _fband(_rnd(secs, 240), 200, 5000, -2) * np.exp(-t / 2.0) * np.minimum(1, t / 0.4)
    gurgle = _fband(_rnd(secs, 241), 80, 600, -3) * (0.6 + 0.4 * np.sin(2 * np.pi * 2.3 * t)) * np.exp(-t / 2.5)
    drips = np.zeros(len(t))
    rng = np.random.default_rng(242)
    for _ in range(30):
        at = 2.0 + rng.uniform(0, 3.8)
        n = int(RATE * 0.05)
        tt = np.arange(n) / RATE
        f = rng.uniform(800, 1500) * (1 + 2 * tt / tt[-1])
        _at(drips, np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-tt / 0.02) * rng.uniform(0.2, 0.6), at)
    avrinning = _ends(_pk(_pk(pour) + 0.5 * _pk(gurgle) + 0.4 * drips, 0.8), 0.2, 1.0)

    # korten: leken blandas (riffle, två gånger) och läggs ut, kort för kort mot bordet
    def riffle(seconds: float, seed: int) -> np.ndarray:
        rr = np.random.default_rng(seed)
        out = np.zeros(int(RATE * seconds))
        n = int(RATE * 0.006)
        for at in np.sort(rr.uniform(0, seconds - 0.01, 45)):
            _at(out, rr.standard_normal(n) * np.exp(-np.arange(n) / 30) * rr.uniform(0.4, 1.0), at)
        return _fband(out, 1500, 9000, -1)

    def slap(seed: int) -> np.ndarray:
        n = int(RATE * 0.06)
        return _fband(_rnd(0.06, seed), 400, 6000, -2) * np.exp(-np.arange(n) / (RATE * 0.008))

    kort_blandas = np.zeros(int(RATE * 1.9))
    _at(kort_blandas, riffle(0.55, 250), 0.05)
    _at(kort_blandas, riffle(0.5, 251), 0.9)
    _at(kort_blandas, slap(252) * 0.6, 1.55)                     # leken knackas ihop
    kort_blandas = _ends(_pk(kort_blandas, 0.6), fade_out=0.1)
    kort_laggs = np.zeros(int(RATE * 1.6))
    for i, at in enumerate((0.0, 0.32, 0.6, 0.95, 1.25)):
        _at(kort_laggs, slap(260 + i) * (0.6 + 0.1 * (i % 2)), at)
    kort_laggs = _ends(_pk(kort_laggs, 0.55), fade_out=0.1)

    # muggen glider på bordet när båten lutar: skrap av emalj mot linoleum, ett litet stopp mot kanten
    secs = 1.2
    t = _tt(secs)
    scrape = _fband(_rnd(secs, 270), 600, 4000, -1) * (0.7 + 0.3 * (np.sin(2 * np.pi * 37 * t) > 0)) \
        * np.minimum(1, t / 0.15) * np.clip((0.9 - t) / 0.15, 0, 1)
    mugg = scrape * 0.5
    _at(mugg, _clank(0.3, 271, 1900) * 0.35, 0.9)
    mugg = _ends(_pk(mugg, 0.5), fade_out=0.1)

    # sjunkbomben genom skrovet: ett tryck mer än ett ljud, skrovet som ringer, saker som skallrar och damm som faller
    secs = 3.8
    t = _tt(secs)
    thud = np.sin(2 * np.pi * (48 - 18 * np.minimum(t, 1.0)) * t) * np.exp(-t * 2.2)
    rumble = _fband(_rnd(secs, 280), 20, 220, -6) * np.exp(-t * 1.4)
    hull = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((95, 0.5, 2.5), (233, 0.3, 4.0),
                                                                               (517, 0.15, 6.0)))
    rattle = np.zeros(len(t))
    rr = np.random.default_rng(281)
    for i in range(18):
        _at(rattle, _clank(0.15, 290 + i, rr.uniform(700, 2400)) * rr.uniform(0.1, 0.35), rr.uniform(0.05, 1.6))
    low = _pk(1.1 * thud + 0.9 * _pk(rumble) + 0.4 * hull + 0.5 * rattle, 0.95)
    mid = _pk(_fband(_rnd(secs, 282), 150, 800, -3)) * (np.exp(-t * 2.5) + np.exp(-t * 15)) \
        + 0.35 * (np.sin(2 * np.pi * 233 * t) + 0.6 * np.sin(2 * np.pi * 517 * t)) * np.exp(-t * 4)
    dan = _ends(_with_mid(low, mid, 0.35, punch=True), 0.003, 0.6)

    return {"katting": katting, "lucka": lucka, "skott": skott, "avrinning": avrinning,
            "kort_blandas": kort_blandas, "kort_laggs": kort_laggs, "mugg": mugg, "dan": dan}


def encode(x: np.ndarray, rate: int) -> bytes:
    import soundfile
    buf = io.BytesIO()
    soundfile.write(buf, np.clip(x, -1.0, 1.0).astype(np.float32), rate, format="MP3",
                    subtype="MPEG_LAYER_III", compression_level=COMPRESSION)
    return buf.getvalue()


def build(out: Path) -> dict:
    """Skriv filerna och `ljud.json` till `out`. Returnerar manifestet."""
    from ui.ambience import RATE
    pad = int(RATE * PAD_S)
    sounds = {}
    for folder, (loops, sounds_in) in groups().items():
        target = TARGET.get(folder, folder)
        (out / target).mkdir(parents=True, exist_ok=True)
        for name, x in sorted(sounds_in.items()):
            x = np.asarray(x, dtype=np.float64)
            body = np.concatenate([x[-pad:], x, x[:pad]]) if loops else x
            data = encode(body, RATE)
            key = f"{target}/{name}"
            (out / f"{key}.mp3").write_bytes(data)
            sounds[key] = {"fil": f"{key}.mp3", "slinga": loops, "rutor": int(len(x)),
                           "v": hashlib.sha1(data).hexdigest()[:10]}
    for name, count in VARIANTER.items():
        sounds[f"hydrofon/{name}"]["varianter"] = [f"hydrofon/{name}_{i}" for i in range(2, count + 1)]
    for key, (names, between, gain) in HANDELSER.items():
        sounds[key]["handelser"] = {"ljud": names, "mellan": list(between), "styrka": gain}
    manifest = {"rate": RATE, "pad": pad, "ljud": sounds}
    (out / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                encoding="utf-8")
    return manifest


NAMES_FIXTURE = ROOT / "web" / "client" / "test" / "fixturer" / "ljudnamn.json"


def write_names(path: Path = NAMES_FIXTURE) -> dict[str, bool]:
    """Ljuden som finns (nyckel ⇒ slinga?; utom Radio Moskvas inspelningar) utan att koda dem, för klientens prov av `AVDELNINGSLJUD`
    (`test/avdelningsljud.test.ts`). Ändras ljuden: `uv run python web/ljud.py --namn` och committa."""
    names = {f"{TARGET.get(folder, folder)}/{name}": loops
             for folder, (loops, sounds_in) in groups().items() if folder != "radio" for name in sounds_in}
    path.write_text(json.dumps(dict(sorted(names.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return names


if __name__ == "__main__":
    if sys.argv[1:] == ["--namn"]:
        print(f"{NAMES_FIXTURE}: {len(write_names())} ljud")
        sys.exit(0)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web" / "client" / "dist" / "ljud"
    m = build(target)
    size = sum(f.stat().st_size for f in target.rglob("*.mp3"))
    print(f"{target}: {len(m['ljud'])} ljud, {size / 1e6:.1f} MB")
