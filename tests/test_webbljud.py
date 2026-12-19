"""Webbklientens förrenderade ljud (`web/ljud.py`, 6.1): allt som klienten kan be om finns, och slingorna går runt."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))

import ljud  # noqa: E402

from ui import ambience, audio, menu_audio, menutext  # noqa: E402

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("ljud")
    return out, ljud.build(out)


def test_every_sound_the_client_asks_for_exists(built):
    out, m = built
    names = set(m["ljud"])
    wanted = {f"larm/{c}" for c in audio.CUE_BY_TYPE.values()} | {"larm/attention", "larm/suggest"}
    wanted |= {f"larm/bells{n}" for n in range(1, 9)}
    wanted |= {f"hydrofon/{c}" for c, _ in audio.TRANSIENT_SOUND.values()} | {"hydrofon/nuclear"}
    wanted |= {f"hydrofon/{c}" for c in audio.OWN_SOUND.values()}
    wanted |= {f"meny/{k}" for k in menu_audio.GAIN} | {"meny/telegraph", "meny/tuning"}
    wanted |= {f"ombord/{k}" for k in ambience.synth_ambience()}
    for b in menutext.BULLETINS:
        if menu_audio.recording_path(b.ru).is_file():
            wanted.add(f"radio/{menu_audio.recording_path(b.ru).stem}")
    assert wanted <= names, wanted - names
    for key, s in m["ljud"].items():
        assert (out / s["fil"]).stat().st_size > 500, key
    assert json.loads((out / ljud.MANIFEST).read_text()) == m


def test_loops_are_padded_and_seamless(built):
    """Fönstret på `rutor` rutor efter avkodarens fördröjning är slingan själv: början följer på slutet."""
    import soundfile
    out, m = built
    s = m["ljud"]["ombord/reactor"]
    assert s["slinga"] and s["rutor"] == int(ambience.RATE * ambience.LOOP_S)
    x, rate = soundfile.read(io.BytesIO((out / s["fil"]).read_bytes()))
    assert rate == m["rate"]
    assert len(x) >= s["rutor"] + 2 * m["pad"] - 2000
    orig = ambience.synth_reactor()
    a, b = m["pad"], m["pad"] + s["rutor"]
    # samma ljud en period senare (fördröjningen är densamma i båda ändar)
    seg = slice(a - 800, a + 800)
    assert np.corrcoef(x[seg], x[b - 800:b + 800])[0, 1] > 0.95
    assert np.std(x[a:b]) == pytest.approx(np.std(orig), rel=0.2)
