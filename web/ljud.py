"""Ljudet till webbklienten (docs/PLAN_VARLDEN_D3.md 6.1): slingorna och engångsljuden förrenderade som filer.

    uv run python web/ljud.py [mål]     # standard web/client/dist/ljud; web/bygg.py lägger dem i flerspel/ljud

Samma syntes som Textual-versionen spelar (`ui/ambience.py`, `ui/audio.py`, `ui/menu_audio.py`), så att ljudet bara
finns på ett ställe. Radio Moskvas inspelningar (`ui/radio/`) går genom `menu_audio.radio_voice` här, inte i klienten.

Filerna är MP3 (libsndfile genom `soundfile`, ~1,5 MB i allt; som wav 15 MB), i mappar efter slag:

    ombord/    båtens slingor (`ambience.synth_ambience`, 6 s)
    larm/      larmen, klockorna och kortvågen (`audio.synth_cues`)
    hydrofon/  det sonaren hör och de egna ljuden (`audio.synth_transients`)
    meny/      menyns slingor och engångsljud (`menu_audio.synth_menu`, `synth_oneshots`)
    radio/     sändningarna, filnamnet som inspelningens (textens kontrollsumma)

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
COMPRESSION = 0.2            # libsndfile: 0 bäst kvalitet … 1 minst fil
MANIFEST = "ljud.json"


def groups() -> dict[str, tuple[bool, dict[str, np.ndarray]]]:
    """Mapp ⇒ (slingor?, namn ⇒ mono i `ambience.RATE`)."""
    from ui import ambience, audio, menu_audio
    menu = menu_audio.synth_menu()
    return {
        "ombord": (True, ambience.synth_ambience()),
        "larm": (False, audio.synth_cues()),
        "hydrofon": (False, audio.synth_transients()),
        "meny": (True, menu),
        "meny1": (False, menu_audio.synth_oneshots()),
        "radio": (False, radio()),
    }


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
        target = "meny" if folder == "meny1" else folder
        (out / target).mkdir(parents=True, exist_ok=True)
        for name, x in sorted(sounds_in.items()):
            x = np.asarray(x, dtype=np.float64)
            body = np.concatenate([x[-pad:], x, x[:pad]]) if loops else x
            data = encode(body, RATE)
            key = f"{target}/{name}"
            (out / f"{key}.mp3").write_bytes(data)
            sounds[key] = {"fil": f"{key}.mp3", "slinga": loops, "rutor": int(len(x)),
                           "v": hashlib.sha1(data).hexdigest()[:10]}
    manifest = {"rate": RATE, "pad": pad, "ljud": sounds}
    (out / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                encoding="utf-8")
    return manifest


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web" / "client" / "dist" / "ljud"
    m = build(target)
    size = sum(f.stat().st_size for f in target.rglob("*.mp3"))
    print(f"{target}: {len(m['ljud'])} ljud, {size / 1e6:.1f} MB")
