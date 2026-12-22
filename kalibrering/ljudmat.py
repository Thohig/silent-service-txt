"""Webbklientens ljud i siffror (L2): nivå, klang, skarvar och storlek för det `web/ljud.py` gör. Ingen lyssnar.

Användning (från repots rot):
  uv run python kalibrering/ljudmat.py [namn …]                 # alla ljud, eller de vars namn innehåller något av orden
  uv run python kalibrering/ljudmat.py --rot KATALOG [namn …]   # en annan version av repot (git archive), före och efter
  uv run python kalibrering/ljudmat.py --filer KATALOG          # de kodade filerna: storlek, skarvar, toppar
  uv run python kalibrering/ljudmat.py --ombord                 # skadekontrollens ljud mot båtens, som mixern spelar dem (L3)
  uv run python kalibrering/ljudmat.py --rum                    # rummens ljud mot båten i rummet, i centralen och larmen (R1–R6)

Kolumnerna: längd, topp och RMS (dBFS; hörlurar som återger allt), RMS genom en bärbar dators högtalare (högpass 180 Hz,
24 dB/oktav, en förenkling), A-vägd RMS (ungefär hur starkt örat hör det i hörlurar), andelen energi över 150 Hz, medianfrekvensen.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np

SPEAKER_HZ = 180.0
SEAM_S = 0.02          # klientens SKARV_S


def db(x: float) -> float:
    return 20 * float(np.log10(max(x, 1e-9)))


def speaker(f: np.ndarray) -> np.ndarray:
    """Högtalarens effektkurva: Butterworth-högpass av fjärde ordningen."""
    return 1 / (1 + (SPEAKER_HZ / np.maximum(f, 1e-6)) ** 8)


def a_weight(f: np.ndarray) -> np.ndarray:
    """A-vägningens effektkurva (IEC 61672)."""
    f2 = np.maximum(f, 1e-6) ** 2
    r = 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return (r * 1.2589) ** 2


def measure(x: np.ndarray, rate: int) -> dict[str, float]:
    x = np.asarray(x, dtype=np.float64)
    p = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    rms = float(np.sqrt(np.mean(x ** 2)))
    total = max(float(p.sum()), 1e-20)
    return {"s": len(x) / rate, "topp": db(float(np.max(np.abs(x)))), "rms": db(rms),
            "högtalare": db(rms * float(np.sqrt((p * speaker(f)).sum() / total))),
            "A": db(rms * float(np.sqrt((p * a_weight(f)).sum() / total))),
            ">150": 100 * float(p[f >= 150].sum()) / total,
            "median": float(np.interp(0.5, np.cumsum(p) / total, f))}


def seam(x: np.ndarray, start: int, length: int) -> float:
    """Skarven i en slinga som ett klick: språnget i kurvans lutning där slutet möter början, mot slingans egna största
    (99,9 %). Under 1 är skarven som vilken annan punkt som helst."""
    loop = x[start:start + length]
    bend = np.abs(np.diff(np.concatenate([loop, loop[:2]]), 2))
    return float(np.max(bend[-3:])) / max(1e-9, float(np.quantile(bend[:-3], 0.999)))


def joined(x: np.ndarray, start: int, length: int, n: int) -> np.ndarray:
    """Som klientens `skarva` (web/client/src/ljud/mixer.ts): slutet av slingan tonar över i det som står före början."""
    k = (np.arange(n) + 1) / n
    y = x.copy()
    end = start + length
    y[end - n:end] = x[end - n:end] * (1 - k) + x[start - n:start] * k
    return y


def files(folder: Path) -> list[dict]:
    """De kodade ljuden: byte, topp efter avkodning och skarven i slingorna."""
    import soundfile
    m = json.loads((folder / "ljud.json").read_text(encoding="utf-8"))
    out = []
    for name, s in m["ljud"].items():
        raw = (folder / s["fil"]).read_bytes()
        x, rate = soundfile.read(io.BytesIO(raw))
        out.append({"namn": name, "byte": len(raw), "topp": float(np.max(np.abs(x))),
                    "skarv": seam(joined(x, m["pad"], s["rutor"], int(rate * SEAM_S)), m["pad"], s["rutor"]) if s["slinga"] else None})
    return out


# --------------------------------------------------------------------------- ombord (L3)
AFLOAT = {"speed": 5.0, "depth": 100.0, "reactor": "online", "propulsion": "turbine", "cavitating": False, "changing": (),
          "hull": 1.0, "leak_rate": 0.0, "flooding": 0.0, "pumps": None, "repairing": None, "under_ice": False,
          "sea_noise": 60.0, "fire": False, "smoke": 0.0, "ventilating": False, "hunted": False, "hushed": False,
          "over": False, "course": 0.0, "command": "captain", "captain_at": "central"}
BACKGROUNDS = {"turbin 5 kn": {}, "turbin 12 kn": {"speed": 12.0},
               "smygmotor 3 kn, jagad": {"speed": 3.0, "propulsion": "electric", "hunted": True, "hushed": True}}
# det som skadekontrollen låter: (namn, lagret, läget)
DAMAGE = [("läcka 0,1 t/min", "flooding", {"leak_rate": 0.1}), ("läcka 0,5 t/min", "flooding", {"leak_rate": 0.5}),
          ("läcka 2 t/min", "flooding", {"leak_rate": 2.0}),
          ("droppar, 1 t inne", "drip", {"flooding": 1.0}), ("droppar, 10 t inne", "drip", {"flooding": 10.0}),
          ("länspumpen", "pumps", {"pumps": "bilge"}), ("trimpumpen", "pumps", {"pumps": "trim"}),
          ("reparationens slag", "repair", {"repairing": "loud"}), ("den tysta filningen", "repair", {"repairing": "quiet"})]


def played(loop: np.ndarray, events: tuple | None, sounds: dict[str, np.ndarray], rate: int, seconds: float = 120.0,
           seed: int = 1) -> np.ndarray:
    """Ett lager så länge, med händelserna utströdda som klientens `Mixer.nasta` och `handelse`."""
    n = int(seconds * rate)
    out = np.resize(np.asarray(loop, dtype=np.float64), n).copy()
    if events:
        rng = np.random.default_rng(seed)
        names, (low, high), gain = events
        t = 0.0
        while True:
            t += low + (high - low) * rng.random() ** 2
            a = int(t * rate)
            if a >= n:
                break
            x = sounds[names[rng.integers(len(names))]][:n - a]
            out[a:a + len(x)] += gain * (0.4 + 0.6 * rng.random()) * x
    return out


def aboard() -> list[dict]:
    """Skadekontrollens ljud mot båtens bakgrund: A-vägd RMS och de starkaste stunderna (99 % av 50 ms-rutorna), dB."""
    from types import SimpleNamespace

    import ljud
    from ui.ambience import RATE, ambient_targets
    groups = ljud.groups()
    loops = groups["ombord"][1]
    sounds = {f"handelser/{k}": v for k, v in groups["handelser"][1].items()}

    def layer(target) -> np.ndarray:
        x = played(loops[target.sample], ljud.HANDELSER.get(f"ombord/{target.sample}"), sounds, RATE)
        return target.gain * weighted(x, RATE)

    def level(x: np.ndarray) -> tuple[float, float]:
        k = int(RATE * 0.05)
        frames = np.sqrt(np.mean(x[:len(x) // k * k].reshape(-1, k) ** 2, axis=1))
        return db(float(np.sqrt(np.mean(x ** 2)))), db(float(np.quantile(frames, 0.99)))

    out = []
    for where, state in BACKGROUNDS.items():
        base = {**AFLOAT, **state}
        rms, peak = level(sum(layer(t) for t in ambient_targets(SimpleNamespace(**base)).values()))
        out.append({"läge": where, "ljud": "båten", "rms": rms, "topp": peak, "över": 0.0, "topp över": peak - rms})
        for name, key, extra in DAMAGE:
            r, p = level(layer(ambient_targets(SimpleNamespace(**{**base, **extra}))[key]))
            out.append({"läge": where, "ljud": name, "rms": r, "topp": p, "över": r - rms, "topp över": p - rms})
    return out


# rummens lägen: (rummet, vad som pågår, båten, rummets cues som sim/ ger dem)
ROOM_STATES = [
    ("torpedrum", "lugnt", {}, {"torpedrum": 0.5}), ("torpedrum", "tråden löper", {}, {"torpedrum": 0.5, "tradtrumma": 0.6}),
    ("kojer", "lugnt", {}, {"sorl": 1.0}), ("kojer", "tystnad", BACKGROUNDS["smygmotor 3 kn, jagad"], {}),
    ("radiohytt", "för djupt", {}, {"kortvagsbrus": 0.2}), ("radiohytt", "sambandet", {}, {"morse": 1.0}),
    ("radiohytt", "vi sänder", {}, {"sandare": 1.0}),
    ("maskinrum", "smygmotor 3 kn", BACKGROUNDS["smygmotor 3 kn, jagad"], {"smygmotor": 0.6, "reaktorpumpar": 0.5}),
    ("maskinrum", "turbin 5 kn", {}, {"turbin_lag": 1.0, "reaktorpumpar": 0.5}),
    ("maskinrum", "turbin 14 kn", {"speed": 14.0}, {"turbin_halv": 1.0, "reaktorpumpar": 0.5}),
    ("maskinrum", "turbin 25 kn", {"speed": 25.0}, {"turbin_full": 1.0, "reaktorpumpar": 0.5}),
    ("maskinrum", "25 kn, läcka 2 t/min", {"speed": 25.0, "leak_rate": 2.0}, {"turbin_full": 1.0, "reaktorpumpar": 0.5, "lacka": 1.0}),
    ("torn", "på djupet", {}, {"kondens": 0.6}), ("torn", "ytläge, sjö 6", {"depth": 0.0}, {"sjo": 1.0, "vind": 1.0}),
]
ROOM_SHOTS = ("katting", "baklucka", "skott_inne", "ratten", "avrinning", "kort_blandas", "kort_laggs")
ALARM_SOUNDS = ("general", "attention", "phone", "suggest")


def in_rooms() -> tuple[list[dict], list[dict]]:
    """Rummen som `web/client/src/ljud/rum.ts` blandar dem: båten i rummet mot centralen, och de enstaka ljuden och
    larmen. A-vägt, dB; RMS och de starkaste stunderna (99 % av 50 ms-rutorna)."""
    import re
    from types import SimpleNamespace

    import ljud
    from ui.ambience import RATE, ambient_targets
    src = Path(__file__).resolve().parents[1] / "web/client/src"
    mix = json.loads((src / "ljud/rumsmix.json").read_text(encoding="utf-8"))
    files_ = dict(re.findall(r'^  (\w+): [se]\("([^"]+)"', (src / "ljud/avdelning.ts").read_text(encoding="utf-8"), re.M))
    ts = (src / "ljud/mal.ts").read_text(encoding="utf-8")
    muffle = float(re.search(r"HYTT_STYRKA = ([\d.]+)", ts)[1])
    keep = set(re.findall(r'"(\w+)"', re.search(r"HYTT_BEHALL = new Set\(\[(.*?)\]", ts, re.S)[1]))
    shot = json.loads((src / "ord.json").read_text(encoding="utf-8"))["ljud"]
    volume = shot["ljudvolym"] / shot["mixervolym"]
    sounds = {f"{ljud.TARGET.get(k, k)}/{n}": x for k, (_loop, group) in ljud.groups().items() for n, x in group.items()}

    def level(x: np.ndarray) -> tuple[float, float]:
        k = int(RATE * 0.05)
        frames = np.sqrt(np.mean(x[:len(x) // k * k].reshape(-1, k) ** 2, axis=1))
        return db(float(np.sqrt(np.mean(x ** 2)))), db(float(np.quantile(frames, 0.99)))

    def heard(layers: dict[str, tuple[str, float]]) -> tuple[float, float]:
        return level(sum(gain * weighted(played(sounds[n], ljud.HANDELSER.get(n), sounds, RATE, 30.0), RATE)
                         for n, gain in layers.values()))

    rows = []
    for room, what, state, cues in ROOM_STATES:
        boat = {k: (f"ombord/{t.sample}", t.gain) for k, t in ambient_targets(SimpleNamespace(**{**AFLOAT, **state})).items()}
        here = dict(boat) if room == "torn" else {
            k: (n, g * (0.3 if k == "crew" else muffle)) for k, (n, g) in boat.items() if k in keep}
        for name, lev in cues.items():
            m = mix[name]
            gain, key = m.get("golv", 0) + m["styrka"] * lev, m.get("ersatter", f"rum:{name}")
            if key in here and here[key][0] == files_[name]:
                gain = max(gain, here[key][1])
            here[key] = (files_[name], gain)
        (central, _), (r, p) = heard(boat), heard(here)
        rows.append({"rum": room, "läge": what, "central": central, "rms": r, "topp": p})
    shots = [(n, files_[n], volume * mix[n]["styrka"]) for n in ROOM_SHOTS] + [("dan", files_["dan"], volume)]
    shots += [(f"larm {n}", f"larm/{n}", volume) for n in ALARM_SOUNDS]
    singles = [{"ljud": n, **dict(zip(("rms", "topp"), level(gain * weighted(sounds[f], RATE))))} for n, f, gain in shots]
    return rows, singles


def weighted(x: np.ndarray, rate: int) -> np.ndarray:
    return np.fft.irfft(np.fft.rfft(x) * np.sqrt(a_weight(np.fft.rfftfreq(len(x), 1 / rate))), len(x))


def main(argv: list[str]) -> None:
    if argv[:1] == ["--filer"]:
        rows = files(Path(argv[1]))
        for r in rows:
            print(f"{r['namn']:28} {r['byte'] / 1000:6.1f} kB  topp {db(r['topp']):5.1f} dB"
                  + (f"  skarv {r['skarv']:4.2f}" if r["skarv"] is not None else ""))
        folders: dict[str, int] = {}
        for r in rows:
            folders[r["namn"].split("/")[0]] = folders.get(r["namn"].split("/")[0], 0) + r["byte"]
        print(f"{len(rows)} ljud, {sum(folders.values()) / 1e6:.2f} MB: "
              + ", ".join(f"{k} {v / 1000:.0f} kB" for k, v in folders.items()))
        return
    root = Path(__file__).resolve().parents[1]
    if argv[:1] == ["--rot"]:
        root, argv = Path(argv[1]).resolve(), argv[2:]
    sys.path[:0] = [str(root), str(root / "web")]
    if argv[:1] == ["--ombord"]:
        print(f"{'A-vägt, dB':24} {'ljud':22} {'RMS':>6} {'starkast':>9} {'mot båten':>10} {'starkast mot båten':>19}")
        for r in aboard():
            print(f"{r['läge']:24} {r['ljud']:22} {r['rms']:6.1f} {r['topp']:9.1f} {r['över']:+10.1f} {r['topp över']:+19.1f}")
        return
    if argv[:1] == ["--rum"]:
        rows, singles = in_rooms()
        print(f"{'A-vägt, dB':12} {'läge':22} {'centralen':>9} {'rummet':>7} {'starkast':>9} {'mot centralen':>14}")
        for r in rows:
            print(f"{r['rum']:12} {r['läge']:22} {r['central']:9.1f} {r['rms']:7.1f} {r['topp']:9.1f} {r['rms'] - r['central']:+14.1f}")
        loudest = max(rows, key=lambda r: r["rms"])
        print(f"\n{'en gång':20} {'RMS':>6} {'starkast':>9} {'mot rummens starkaste (' + loudest['läge'] + ')':>50}")
        for r in singles:
            print(f"{r['ljud']:20} {r['rms']:6.1f} {r['topp']:9.1f} {r['topp'] - loudest['rms']:+50.1f}")
        return
    import ljud
    from ui.ambience import RATE
    print(f"{'':28} {'s':>5} {'topp':>6} {'RMS':>6} {'högtal.':>7} {'A':>6} {'>150 Hz':>8} {'median':>8}")
    for folder, (_loops, sounds) in ljud.groups().items():
        for name, x in sounds.items():
            key = f"{ljud.TARGET.get(folder, folder)}/{name}"
            if argv and not any(a in key for a in argv):
                continue
            r = measure(x, RATE)
            print(f"{key:28} {r['s']:5.1f} {r['topp']:6.1f} {r['rms']:6.1f} {r['högtalare']:7.1f} {r['A']:6.1f} "
                  f"{r['>150']:6.0f} % {r['median']:5.0f} Hz")


if __name__ == "__main__":
    main(sys.argv[1:])
