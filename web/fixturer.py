"""Riktiga sändningar till webbklientens tester: ett rum i samma process, inspelat som servern skickar det.

    uv run python web/fixturer.py            # skriver web/client/test/fixturer/*.json
    uv run python web/fixturer.py --kolla    # säger till (kod 1) om filerna inte stämmer med spelet

Varje fil är `{"hello": rå text, "pushes": [rå text, …], "expected": {vy: wire-kodad vy}}`: hälsningen och sändningarna
till båt 0 som servern skickar dem (`Seat.push`), och vyerna som `Game` själv ger efter den sista. Klientens
tester (`web/client/test/`) packar upp sändningarna med sina egna tabeller och kräver samma vyer, så att
klienten och `PushGame` aldrig går isär. Nyckeln i hälsningen är fast och skriptet kör med `PYTHONHASHSEED=0`
(mängdernas ordning), så filerna blir desamma varje gång. `tests/test_klientkontrakt.py` vaktar att de är aktuella; `tests/valj.py` gör om dem
när `sim/` ändrats.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "client" / "test" / "fixturer"
TOKEN = "fixturens-nyckel"

# (filnamn, rum, frö, sekunder, var n:e sekund en sändning, order per sekund; "slut" avbryter uppdraget sist)
CASES = (
    ("duell", "duell-ovning", 3, 240, 12, {1: "kurs 090", 20: "fart 10", 60: "djup 80", 90: "ja", 150: "tid 2"}),
    ("duell-slut", "duell-ovning", 5, 60, 20, {5: "kurs 200", 40: "avbryt uppdraget bekräftat"}),
)

# Sjökort med mer på (M4.3): ett vanligt scenario, kaptenen säger ja till besättningen och markerar S-1 (solfjädern);
# (filnamn, scenario, frö, sekunder). Filen är `{"chart": wire-kodad ChartView}`: ritningen prövas mot riktiga
# kurvor, kontakter, blyerts och solfjäder, packningen redan av sändningarna ovan.
CHARTS = (
    ("sjokort-konvoj", "konvoj-kort", 1, 180),
)

# Sonarens vattenfall (M4.4–4.5), samma spel som sjökortet: bäringsspår, plottets lösningar, girar, pingar.
# Filen är `{"sonar": wire-kodad SonarView, "packets": de sista sekundernas paket ur en ny `SonarItems` (det första
# helt, sedan bort, kapa och nya), "kurs_vid": [t, SonarView.heading_at(t)], "rader": kontaktraderna i ord}`.
SONARS = (
    ("sonar-konvoj", "konvoj-kort", 1, 180),
)
SONAR_PACKETS = 4


def _played(key: str, seed: int, seconds: int, each=None):
    """Ett spel där kaptenen säger ja till besättningen och markerar S-1; `each(g, t)` efter varje sekund."""
    import random

    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.scenario import build_scenario
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    heard: list = []
    g.bus.subscribe(ReportDelivered, heard.append)
    for t in range(1, seconds + 1):
        if heard and heard[-1].report.kind == "suggest":
            g.command("ja")
            heard.clear()
        if t == 30:
            g.command("plott S-1")
        g.tick()
        if each is not None:
            each(g, t)
    return g


def record_chart(key: str, seed: int, seconds: int) -> dict:
    from sim import wire
    return {"chart": wire.encode(_played(key, seed, seconds).chart())}


def record_sonar(key: str, seed: int, seconds: int) -> dict:
    from sim import wire
    from sim.fmt import fmt_course
    from sim.remote import SonarItems
    from sim.sonar_view import drift_words
    items, packets = SonarItems(), []

    def pack(g, t):
        if t > seconds - SONAR_PACKETS:
            packets.append(wire.encode(items.pack(g.sonar())))
    v = _played(key, seed, seconds, pack).sonar()
    times = [v.now - 4000, v.now - 3600, v.now - 1234.5, v.now - 600, v.now - 7, v.now, v.now + 10]
    times += [t for t, _ in v.heading[::40]]
    times += [(a[0] + b[0]) / 2 for a, b in zip(v.heading, v.heading[1:]) if a[1] != b[1]][:12]    # i girarna
    rows = [[c.designation, fmt_course(c.bearing), drift_words(c.drift) if c.held else "tappad",
             c.solution_quality.label if c.solution_quality is not None else "ingen", c.classification,
             c.class_quality.label] for c in v.lines]
    return {"sonar": wire.encode(v), "packets": packets, "kurs_vid": [[t, v.heading_at(t)] for t in times],
            "rader": rows}


def record(room_key: str, seed: int, seconds: int, every: int, orders: dict[int, str]) -> dict:
    from sim import wire
    from sim.net import Room
    room = Room(room_key, seed, code="TEST")
    for s in room.seats:
        s.token = TOKEN
    seat, _ = room.take(), room.take()
    hello = seat.hello()
    pushes = [seat.push()]
    for t in range(1, seconds + 1):
        if t in orders:
            seat.handle(json.dumps({"op": "command", "a": [orders[t]]}))
        room.advance(1.0)
        if t % every == 0 or t == seconds:
            p = seat.push()
            if p is not None:
                pushes.append(p)
    views = seat.host.views()
    expected = {k: wire.encode(views[k]) for k in ("status", "chart", "sonar", "overview", "profile", "heard")}
    return {"hello": hello, "pushes": [p for p in pushes if p is not None], "expected": expected}


def render(case: tuple) -> str:
    if case in SONARS:
        name, key, seed, seconds = case
        data = record_sonar(key, seed, seconds)
    elif len(case) == 4:
        name, key, seed, seconds = case
        data = record_chart(key, seed, seconds)
    else:
        name, key, seed, seconds, every, orders = case
        data = record(key, seed, seconds, every, orders)
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"


def _same(a, b) -> bool:
    """Lika som data, med flyttal på 1e-9 när: fixturerna görs på macOS och prövas också i CI på Linux, där libm
    och numpy kan skilja i sista biten."""
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _shape(x):
    """Formen på data utan värdena: nycklarna, typerna och vilka slags poster en lista har."""
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return type(x).__name__
    if isinstance(x, (int, float)):
        return "tal"
    if isinstance(x, dict):
        return tuple((k, _shape(v)) for k, v in sorted(x.items()))
    return ("lista", tuple(sorted({repr(_shape(v)) for v in x})))


def same_fixture(old: str, new: str) -> bool:
    """Två fixturfiler med samma innehåll (hälsningen och sändningarna är text med JSON i).

    Sjökorten (`CHARTS`) görs ur ett scenario med uppvärmning: många minuter plott i flyttal, där en skillnad i
    sista biten mellan macOS och Linux växer och kan vända ett beslut (M4.3 föll så i CI). De prövas exakt på macOS,
    där de görs, och annars bara till formen: att det klienten ritar har samma nycklar och slags poster som i dag."""
    if old == new:
        return True
    a, b = json.loads(old), json.loads(new)
    if "chart" in a or "chart" in b or "sonar" in a or "sonar" in b:
        return _same(a, b) if sys.platform == "darwin" else _shape(a) == _shape(b)
    for d in (a, b):
        d["hello"] = json.loads(d["hello"])
        d["pushes"] = [json.loads(x) for x in d["pushes"]]
    return _same(a, b)


def main() -> int:
    if os.environ.get("PYTHONHASHSEED") != "0":    # mängdernas ordning på tråden (`changing`) följer strängarnas hash
        env = {**os.environ, "PYTHONHASHSEED": "0"}
        return subprocess.run([sys.executable, __file__, *sys.argv[1:]], env=env).returncode
    check = "--kolla" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for case in (*CASES, *CHARTS, *SONARS):
        path = OUT / f"{case[0]}.json"
        text = render(case)
        if check:
            if not path.exists() or not same_fixture(path.read_text(encoding="utf-8"), text):
                stale.append(path.relative_to(ROOT))
        else:
            path.write_text(text, encoding="utf-8")
            print(f"{path.relative_to(ROOT)}  {len(text) // 1024} kB")
    if stale:
        print("inte aktuella: " + ", ".join(map(str, stale)) + " (kör `uv run python web/fixturer.py`)")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
