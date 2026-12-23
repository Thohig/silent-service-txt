"""Ensamspelets worker (web/worker.py, M6.4) i CPython: samma rum, plats och klocka som servern, utan gränssnittet."""
from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))

import sim_paket  # noqa: E402
from worker import FRAME_S, Ensam  # noqa: E402


@pytest.mark.slow
def test_the_watch_in_steps_gives_the_same_game():
    """`Game.warm_up_steps`, som workern går vakten med (en bit per anrop), ger samma spel som `warm_up` i ett svep."""
    import random

    from sim.game import Game
    from sim.scenario import build_scenario

    def game():
        return Game(build_scenario("ovning-kort", random.Random(5)), seed=5, warm_up=False)

    a, b = game(), game()
    a.warm_up()
    steps = list(b.warm_up_steps(every=30))
    assert len(steps) > 1 and not b.warmup_pending
    assert a.now == b.now
    assert a.status() == b.status()


def _push(text: str) -> dict:
    return json.loads(text)["push"]


def test_the_order_comes_first_and_the_watch_runs_before_the_captain():
    e = Ensam("ovning-kort", 3)
    hello = json.loads(e.hello())["hello"]
    assert hello["boats"] == 1 and hello["code"] == "" and hello["secret_order"]
    assert e.frame() == []                       # ingen klocka före befälet
    chunks = 0
    while not e.warm():
        chunks += 1
    assert chunks >= 2 and e.warmed
    first = e.befal()
    assert len(first) == 1
    p = _push(first[0])
    assert {"status", "chart", "overview"} <= set(p["views"])
    assert p["s"]["seats"] == [[hello["name"], "kapten"]]
    # vaktens rapporter är glömda, lägesrapporten kommer när kaptenen har befälet
    types = []
    for i in range(30):
        for out in e.frame(e.clock.last + 1.0):
            types += [ev["f"]["report"]["f"]["type"] for ev in _push(out)["ev"]
                      if ev["__c"].endswith("ReportDelivered")]
    assert "off.briefing" in types
    assert e.game.now > 240


def test_an_order_goes_at_once_and_takes_command_if_needed():
    e = Ensam("kuba-kort", 5)
    out = e.command(json.dumps({"op": "command", "a": ["kurs 090"]}))   # utan befal(): vakten görs klar
    assert e.warmed and e.clock is not None
    assert len(out) == 2 and "chart" in _push(out[0])["views"]     # första sändningen, sedan ordern
    replies = [o for _ in range(3) for o in e.frame(e.clock.last + 1.0)]
    assert any(_push(o)["ev"] for o in replies)


def test_without_a_seed_one_is_drawn_and_the_same_seed_gives_the_same_order():
    a, b = Ensam("ovning-kort", 11), Ensam("ovning-kort", 11)
    assert a.hello() == b.hello().replace(json.loads(b.hello())["hello"]["token"], json.loads(a.hello())["hello"]["token"])
    assert isinstance(Ensam("ovning-kort").seed, int)


def test_the_worker_package_is_sim_only(tmp_path):
    path = sim_paket.build(tmp_path)
    names = zipfile.ZipFile(path).namelist()
    assert "worker.py" in names and "sim/net.py" in names
    assert all(n == "worker.py" or n.startswith("sim/") for n in names)


def test_the_worker_imports_neither_textual_rich_nor_the_interface():
    code = ("import sys; sys.path[:0] = ['.', 'web']\n"
            "from worker import Ensam\n"
            "e = Ensam('ovning-kort', 2); e.befal(); e.frame(e.clock.last + 5)\n"
            "bad = [m for m in sys.modules if m.split('.')[0] in ('textual', 'rich', 'ui')]\n"
            "print(bad)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "[]"


@pytest.mark.slow
def test_a_mission_runs_to_its_end_in_the_worker():
    e = Ensam("ovning-kort", 4)
    e.befal()
    ended = False
    t = e.clock.last
    for _ in range(4000):
        if ended:
            break
        t += 1.0
        if e.game.time_scale < 30 and not e.game.over:
            e.game.command("tid 30")
        for out in e.frame(t):
            ended = ended or any(ev["__c"].endswith("GameEnded") for ev in _push(out)["ev"])
    assert ended and e.over


def _command(e: Ensam, line: str) -> list[str]:
    return e.command(json.dumps({"op": "command", "a": [line]}))


def _reports(outs: list[str]) -> list[dict]:
    return [ev["f"]["report"]["f"] for o in outs for ev in _push(o)["ev"] if ev["__c"].endswith("ReportDelivered")]


def test_the_cabin_in_a_scenario_sleeps_in_60x_until_the_phone_rings():
    """M6.7–6.8: hytten i ensamspelet. Starpom tar befälet, kaptenen sover och tiden går i 60× i workerns klocka (en
    titt var FRAME_S), tills starpom ringer; då 1× igen, och kaptenen svarar i telefonen."""
    e = Ensam("kuba", 3)
    e.befal()
    now = e.clock.last = 1000.0                   # en fast klocka: datorns ger ibland ett steg strax under 1 s
    outs = _command(e, "starpom har befälet")
    outs += _command(e, "sov")
    assert e.game.time_scale == 60
    start, real, rang, seen = e.game.now, 0.0, [], set()
    while e.game.time_scale == 60 and real < 120:
        now += FRAME_S
        real += FRAME_S
        for o in e.frame(now):
            p = _push(o)
            st = p.get("views", {}).get("status")
            if st:
                seen.add((st["f"]["command"], st["f"]["captain_at"]))
            rang += [r["type"] for r in _reports([o]) if r["type"].startswith("xo.")]
    game_s = e.game.now - start
    for _ in range(3):                            # telefonen ringer i nästa steg, i 1×
        now += 1.0
        rang += [r["type"] for r in _reports(e.frame(now)) if r["type"].startswith("xo.")]
    assert {"xo.took", "xo.sleep", "xo.ring"} <= set(rang), rang
    assert e.game.time_scale == 1, "starpom ringer och tiden går ned till 1×"
    assert game_s / real > 55, f"{game_s} spelsekunder på {real:.1f} s"
    assert seen == {("starpom", "cabin")}         # hytten i klienten: starpom har befälet, kaptenen i hytten
    assert e.game.status().phone == "ring"
    outs = _command(e, "svara")
    for _ in range(3):
        now += 1.0
        outs += e.frame(now)
    assert "xo.call" in {r["type"] for r in _reports(outs)} and e.game.status().phone != "ring"   # starpom i luren
    outs = _command(e, "jag har befälet")
    for _ in range(3):
        now += 1.0
        outs += e.frame(now)
    assert e.game.status().command == "captain" and e.game.status().captain_at == "central"


def _scenario_keys() -> list[str]:
    from sim.scenario import SCENARIOS
    return list(SCENARIOS)


@pytest.mark.slow
@pytest.mark.parametrize("key", _scenario_keys())
def test_the_cabin_in_every_scenario_ends_in_a_call_a_handback_or_sleep(key):
    """Granskningen av M6.7–6.8: hytten i varje uppdrag i workern (frö 3). Sömnen i 60× slutar i ett av tre
    lägen: telefonen ringer, starpom lämnar tillbaka befälet (fara: kaptenen i centralen), eller
    sömnen står kvar i 60× (lampan får lysa). Aldrig 1× i hytten utan att telefonen ringer (konvoj-kort och
    konvoj-mot gick ned till 1× när starpom själv verkställde vakthavandes larmförslag)."""
    e = Ensam(key, 3)
    e.befal()
    now = e.clock.last = 1000.0                   # en fast klocka: datorns ger ibland ett steg strax under 1 s
    _command(e, "starpom har befälet")
    _command(e, "sov")
    assert e.game.time_scale == 60, key
    real = 0.0
    while e.game.time_scale == 60 and real < 120 and not e.over:
        now += FRAME_S
        real += FRAME_S
        e.frame(now)
    for _ in range(3):                            # telefonen ringer i nästa steg
        now += 1.0
        e.frame(now)
    st = e.game.status()
    ring = st.command == "starpom" and st.captain_at == "cabin" and st.phone == "ring"
    handback = st.command == "captain" and st.captain_at == "central"
    asleep = st.command == "starpom" and st.captain_at == "cabin" and e.game.time_scale == 60
    assert ring or handback or asleep or e.over, (key, st.command, st.captain_at, st.phone, e.game.time_scale)
    assert not (st.captain_at == "cabin" and e.game.time_scale == 1 and st.phone != "ring"), key


def test_still_the_clock_waits_for_step():
    """Stilla (bildjämförelsen, `?stilla`): klockan går bara när provet stegar, och samma frö ger samma sändning."""
    def run():
        e = Ensam("kuba-kort", 5, True)
        assert e.still
        first = e.befal()
        now = e.game.now
        assert e.frame(e.clock.last + 5.0) == [] and e.game.now == now   # klockan går inte av sig själv
        out = e.step(20)
        assert e.game.now == now + 20
        return first, out

    a, b = run(), run()
    strip = lambda o: [json.loads(x)["push"]["views"] for x in o]  # noqa: E731
    assert strip(a[0]) == strip(b[0]) and strip(a[1]) == strip(b[1])


def test_a_frozen_page_comes_back_to_where_the_captain_left_it():
    """Telefonen släckt eller fliken i bakgrunden: uppehållet räknas som en bildruta, också i en snabbare takt."""
    e = Ensam("kuba-kort", 5)
    e.befal()
    for _ in range(3):
        e.frame(e.clock.last + 1.0)
    now = e.game.now
    e.frame(e.clock.last + 600.0)
    assert e.game.now - now <= 1
    e.frame(e.clock.last + 1.0)                    # och sedan går den som vanligt
    assert e.game.now > now
