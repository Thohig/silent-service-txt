"""Webbklientens förrenderade ljud (`web/ljud.py`, 6.1): allt som klienten kan be om finns, och slingorna går runt."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "web")]

import ljud  # noqa: E402
from kalibrering import ljudmat  # noqa: E402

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


def test_no_loop_clicks_and_nothing_clips(built):
    """Varje slinga som klienten spelar den: skarven är ingen större knyck än slingans egna. Det kodade når högst strax över
    1,0 (kodningens fel; mixerns tanh kommer efter volymen)."""
    out, _m = built
    for r in ljudmat.files(out):
        assert r["topp"] < 1.12, r["namn"]
        if r["skarv"] is not None:
            assert r["skarv"] < 1.0, r["namn"]
    for _folder, (_loops, sounds) in ljud.groups().items():
        for name, x in sounds.items():
            assert np.isfinite(x).all() and np.max(np.abs(x)) <= 1.0 + 1e-9, name


def test_the_files_stay_small(built):
    """Radiohyttens sändningar räknas för sig: klienten hämtar en i taget, när kaptenen hör den (`ljud/moskva.ts`)."""
    from sim.krisdagar import SPOKEN
    from ui import menu_audio, menutext
    out, _m = built
    cabin = {menu_audio.recording_path(b.ru).stem for b in SPOKEN} - {menu_audio.recording_path(b.ru).stem for b in menutext.BULLETINS}
    cabin = {s for s in cabin if (menu_audio.RECORDINGS / f"{s}.wav").is_file()}      # en sändning utan inspelning är text (UT7)
    size = {f: f.stat().st_size for f in out.rglob("*.mp3")}
    on_demand = [n for f, n in size.items() if f.parent.name == "radio" and f.stem in cabin]
    (kennedy,) = [n for f, n in size.items() if f.stem == "kennedy"]                    # bandet (KT1) hämtas när det spelas
    (suliko,) = [n for f, n in size.items() if f.stem == "suliko"]                      # musiken (SU1) också
    assert sum(size.values()) - sum(on_demand) - kennedy - suliko < 2.5e6 and kennedy < 6e5 and suliko < 9e5
    assert len(on_demand) == len(cabin) and max(on_demand) < 1e5 and sum(on_demand) < 1e6


def test_the_heavy_sounds_reach_a_laptop_speaker():
    """Smällarna, reaktorn, turbinen och skotten har ett mellanregister: minst en fjärdedel av energin över 150 Hz, och
    högst 9 dB försvinner i en högtalare utan bas (L2; förut 11–18)."""
    g = ljud.groups()
    for folder, names in (("ombord", ["reactor", "turbine"]), ("avdelning1", ["dan"]),
                          ("avdelning", ["turbin_lag", "turbin_halv", "turbin_full"]),
                          ("hydrofon", ["explosion", "explosion_2", "explosion_3", "explosion_4", "nuclear", "launch"])):
        for name in names:
            r = ljudmat.measure(g[folder][1][name], ambience.RATE)
            assert r[">150"] > 25, name
            assert r["rms"] - r["högtalare"] < 9, name


def test_variants_are_different_but_equally_strong():
    h = ljud.groups()["hydrofon"][1]
    for name, count in ljud.VARIANTER.items():
        all_ = [h[name]] + [h[f"{name}_{i}"] for i in range(2, count + 1)]
        levels = [ljudmat.measure(x, ambience.RATE)["rms"] for x in all_]
        assert max(levels) - min(levels) < 1.5, name
        for a in range(count):
            for b in range(a):
                n = min(len(all_[a]), len(all_[b]))
                assert abs(np.corrcoef(all_[a][:n], all_[b][:n])[0, 1]) < 0.9, (name, a, b)


def test_every_event_exists_and_its_loop_is_quiet_beneath(built):
    _out, m = built
    for key, (names, (low, high), gain) in ljud.HANDELSER.items():
        assert m["ljud"][key]["slinga"] and m["ljud"][key]["handelser"] == {"ljud": names, "mellan": [low, high], "styrka": gain}
        assert len(names) >= 4 and 0 < low < high and 0 < gain <= 1
        assert all(not m["ljud"][n]["slinga"] for n in names)
    used = {n for names, _between, _gain in ljud.HANDELSER.values() for n in names}
    assert used == {k for k in m["ljud"] if k.startswith("handelser/")}


def test_the_dipping_sonar_is_not_the_destroyers_ping_nor_the_buoys():
    """Sänksonaren (L3) skiljer sig i tonhöjd från jagarens ping och bojens, och är två korta pulser."""
    h = ljud.groups()["hydrofon"][1]
    dip, ship, buoy = (ljudmat.measure(h[k], ambience.RATE)["median"] for k in ("dip_ping", "ping", "buoy_ping"))
    assert ship * 1.4 < dip < buoy / 1.3
    env = np.abs(h["dip_ping"])
    k = ambience.RATE // 100
    level = env[:len(env) // k * k].reshape(-1, k).max(axis=1)
    assert level[4] > 2 * level[13] and level[20] > 2 * level[13]      # puls, uppehåll, puls


def test_damage_control_is_heard_in_the_right_order():
    """Skadekontrollens ljud mot varandra och båten i 5 knop (L3, `ljudmat.py --ombord`): läckan starkast och alltid över
    båten, reparationens slag över pumparna, länspumpen över trimpumpen, den tysta filningen svagast men inte borta."""
    r = {x["ljud"]: x for x in ljudmat.aboard() if x["läge"] == "turbin 5 kn"}
    peak = {k: v["topp över"] for k, v in r.items()}
    assert peak["läcka 2 t/min"] > peak["läcka 0,5 t/min"] > peak["läcka 0,1 t/min"] > peak["reparationens slag"]
    assert peak["reparationens slag"] > peak["droppar, 10 t inne"] > peak["droppar, 1 t inne"]
    assert peak["reparationens slag"] > peak["länspumpen"] > peak["trimpumpen"] > peak["den tysta filningen"]
    assert r["läcka 0,1 t/min"]["över"] > 3 and r["läcka 2 t/min"]["över"] < 16
    assert 2 < peak["reparationens slag"] < 7
    assert min(peak.values()) > -9


def test_kennedys_clip_is_his_own_voice_as_long_as_the_radio_room_believes():
    """KT1: klippet går genom kortvågsmottagaren, och raden i radiohytten står lika länge som det hörs."""
    from sim import kennedy
    x = ljud.kennedy()
    assert np.max(np.abs(x)) <= 1 and np.sqrt(np.mean(x ** 2)) > 0.05
    assert abs(len(x) / ambience.RATE - kennedy.CLIP_S) < 2
