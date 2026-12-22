"""Webbklientens ljud i siffror (L2): nivå, klang, skarvar och storlek för det `web/ljud.py` gör. Ingen lyssnar.

Användning (från repots rot):
  uv run python kalibrering/ljudmat.py [namn …]                 # alla ljud, eller de vars namn innehåller något av orden
  uv run python kalibrering/ljudmat.py --rot KATALOG [namn …]   # en annan version av repot (git archive), före och efter
  uv run python kalibrering/ljudmat.py --filer KATALOG          # de kodade filerna: storlek, skarvar, toppar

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
