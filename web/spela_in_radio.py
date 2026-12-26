"""Spela in Radio Moskvas sändningar med Milena till `ui/radio/` (görs på en Mac, sedan committas).

    uv run python web/spela_in_radio.py [--alla]

Webbklienten har ingen talsyntes som kan gå genom radion; den spelar inspelningarna (`web/ljud.py`,
`ui.menu_audio.recorded`), och terminalen gör det också utan Milena. Menyns sändningar är
`BULLETINS` (`ui/menutext.py`), radiohyttens `SPOKEN` (`sim/krisdagar.py`). Kör om när någon av dem ändras, och
sedan `web/exportera.py`, så att klienten vet vilka som finns. `tests/test_menu_audio.py` säger till när en av menyns
eller radiohyttens saknar inspelning. Bara det som saknas spelas in: rösten ger inte samma fil två gånger, och de gamla
är godkända (`--alla` gör om dem också). Gamla inspelningar som ingen sändning använder tas bort.
"""
from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim.krisdagar import SPOKEN  # noqa: E402
from ui.menu_audio import (RADIO_RATE_WPM, RECORDING_RATE, RECORDINGS,  # noqa: E402
                           recording_path)
from ui.menutext import BULLETINS  # noqa: E402
from ui.voices import MacSay  # noqa: E402


def write_wav(path: Path, x: np.ndarray, rate: int) -> None:
    pcm = (np.clip(x, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def main() -> int:
    say = MacSay()
    voice = say.voice("ru")
    if voice is None:
        print("Milena saknas (Systeminställningar › Hjälpmedel › Uppläst innehåll › Röster).")
        return 1
    RECORDINGS.mkdir(exist_ok=True)
    keep = set()
    for b in [*BULLETINS, *SPOKEN]:
        path = recording_path(b.ru)
        if path.name in keep or path.is_file() and "--alla" not in sys.argv[1:]:
            keep.add(path.name)
            continue
        keep.add(path.name)
        x = say.render(b.ru, voice, RADIO_RATE_WPM, RECORDING_RATE)
        if x is None or not len(x):
            print(f"kunde inte läsa: {b.ru}")
            return 1
        write_wav(path, x, RECORDING_RATE)
        print(f"{path.name}  {len(x) / RECORDING_RATE:4.1f} s  {b.sv}")
    for old in RECORDINGS.glob("*.wav"):
        if old.name not in keep:
            old.unlink()
            print(f"borttagen: {old.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
