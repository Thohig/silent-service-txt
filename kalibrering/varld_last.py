"""Lasten per område (M3.6): 1, 2, 4 och 8 båtar i världspatrullen (`karibien`) i samma `World`.

Som `server_matning.py` (rummen över servern, på main) men i processen: världspatrullen är inget rum än (M5), så
här går havet (`sim/sea.py`) med ett `Game` per båt och en bot per båt, utan nät. Botarna svarar ja 20 s efter varje
förslag och byter kurs var 30:e spelminut, som en spelare. Varje antal båtar körs i en egen process.

Varje båt får också sina vyer byggda och packade som servern gör för en spelare (`net.Seat.push`: `GameHost.views()`,
sjökortets, sonarns och djupprofilens delar en gång som nummer, `wire.dumps`): högst fyra gånger i väggsekunden (`net.VIEW_GAP_S`), alltså varje spelsekund i tid 1 och var
2,5:e i tid 10. Därför mäts tid 1 och tid 10 var för sig.

Mäter: processortid per båt och spelsekund (efter `varm` spelminuter, som inte räknas), simuleringen och vyerna var
för sig, vad det blir i andel av en kärna i den tiden (ms per båt och spelsekund · båtar · tid / 1000), processens
minne (RSS) som högst och per båt, sparfilens storlek och sjökortets tabell hos servern för första båten (delar och
block mot delarna i vyn, och minnet; M3.7). Trafiken till spelarna mäts inte här (det gör
`server_matning.py` för rummen).

    uv run python kalibrering/varld_last.py [båtar=1,2,4,8] [spelminuter=60] [varm=10] [frö=1] [tider=1,10]
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import random
import resource
import subprocess
import sys
import time

ROOT = _Path(__file__).resolve().parents[1]


def measure(boats: int, minutes: int, warm: int, seed: int, scale: int) -> dict:
    from sim import wire
    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.remote import ChartItems, GameHost, ProfileItems, SonarItems
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    scs = world_patrol_room(random.Random(seed), boats=boats)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    hosts = [GameHost(g) for g in games]
    packs = [(ChartItems(), SonarItems(), ProfileItems()) for _ in games]    # som `net.Seat`: delarna en gång, som nummer
    view_every = max(1.0, scale * 0.25)          # spelsekunder mellan vyerna (fyra i väggsekunden)
    view_t = [0.0]
    due: list[list[int]] = [[] for _ in games]
    reports = [0]
    for k, g in enumerate(games):
        def on(e, k=k, g=g):
            reports[0] += 1
            if e.report.kind == "suggest":
                due[k].append(g.now + 20)
        g.bus.subscribe(ReportDelivered, on)

    next_view = [0.0]

    def step(measure_views: bool = True) -> None:
        for k, g in enumerate(games):
            if g.over:
                continue
            g.tick()
            if due[k] and g.now >= due[k][0]:
                due[k].pop(0)
                if g.active_suggestion():
                    g.command("ja")
            if g.now % 1800 == 900:
                g.command(f"kurs {(90 * (g.now // 1800) + 45 * k) % 360:03d}")
        now = games[0].now
        if now >= next_view[0]:
            next_view[0] += view_every
            v0 = time.process_time()
            for h, (items, sonar, profile) in zip(hosts, packs):
                views = h.views()
                views["chart"] = items.pack(views["chart"])
                views["sonar"] = sonar.pack(views["sonar"])
                views["profile"] = profile.pack(views["profile"])
                wire.dumps({"push": {"ev": h.drain(), "s": h.state(), "views": views}})
            if measure_views:
                view_t[0] += time.process_time() - v0

    for _ in range(warm * 60):
        step(False)
    reports[0] = 0
    c0, w0, t0 = time.process_time(), time.perf_counter(), games[0].now
    for _ in range(minutes * 60):
        step()
    cpu, wall = time.process_time() - c0, time.perf_counter() - w0
    game_s = games[0].now - t0
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    to_mb = (1024 ** 2) if sys.platform == "darwin" else 1024             # byte på macOS, kB på Linux
    state = len(json.dumps(games[0].to_state(), allow_nan=False))
    items = packs[0][0]                         # sjökortets tabell hos servern för första båten (M3.7)
    chart_parts = len(items.ids) + len(getattr(items, "blocks", ()))
    chart_mb = table_bytes(items)
    w = sea.world
    ms = 1000 * cpu / max(1, boats * game_s)
    ms_views = 1000 * view_t[0] / max(1, boats * game_s)
    return {"båtar": boats, "tid": scale, "spel_s": game_s, "lever": sum(not g.over for g in games),
            "ms_per_båt_och_spelsekund": round(ms, 2), "varav_vyer_ms": round(ms_views, 2),
            "kärna_procent": round(ms * boats * scale / 10, 1),
            "spelsekunder_per_s": round(game_s / wall, 1),
            "rss_mb_topp": round(peak / to_mb), "rss_mb_start": round(rss0 / to_mb),
            "sparfil_kB": round(state / 1024), "sparfil_kB_per_båt": round(state / 1024 / boats),
            "sjokort_tabell_delar": chart_parts, "sjokort_vyn_delar": len(games[0].chart().items),
            "sjokort_tabell_mb": round(chart_mb / 2 ** 20, 1),
            "fartyg": len(w.contacts), "ai": len(w.ais),
            "rapporter_per_båt_och_h": round(reports[0] / boats / max(1, game_s) * 3600)}


def table_bytes(items) -> int:
    """Minnet i sjökortets tabell hos servern: spåren och blocken delar punkterna (blocken är snitt av spårens
    punktlistor), så de räknas med samma `seen` och en punkt bara en gång."""
    seen: set = set()
    return _deep(items.ids, seen) + _deep(getattr(items, "blocks", {}), seen)


def _deep(o, seen: set) -> int:
    """Minnet ett objekt håller, med det det pekar på (en gång per objekt)."""
    if id(o) in seen:
        return 0
    seen.add(id(o))
    n = sys.getsizeof(o)
    if isinstance(o, dict):
        n += sum(_deep(k, seen) + _deep(v, seen) for k, v in o.items())
    elif isinstance(o, (list, tuple, set, frozenset)):
        n += sum(_deep(x, seen) for x in o)
    elif hasattr(o, "__dataclass_fields__"):
        n += sum(_deep(getattr(o, f), seen) for f in o.__dataclass_fields__)
    return n


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--en":
        print(json.dumps(measure(*(int(a) for a in sys.argv[2:7])), ensure_ascii=False))
        return 0
    counts = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "1,2,4,8").split(",")]
    rest = [sys.argv[i] if len(sys.argv) > i else d for i, d in ((2, "60"), (3, "10"), (4, "1"))]
    scales = [int(x) for x in (sys.argv[5] if len(sys.argv) > 5 else "1,10").split(",")]
    for scale in scales:
        rows = []
        for n in counts:                # en process per antal: minnet är det antalets eget
            out = subprocess.run([sys.executable, __file__, "--en", str(n), *rest, str(scale)], cwd=ROOT,
                                 capture_output=True, text=True, check=True).stdout
            rows.append(json.loads(out.strip().splitlines()[-1]))
            print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
        if len(rows) > 1:
            base = rows[0]["rss_mb_topp"]
            print(f"tid {scale}: minne per båt utöver den första (MB):",
                  {r["båtar"]: round((r["rss_mb_topp"] - base) / max(1, r["båtar"] - rows[0]["båtar"]), 1)
                   for r in rows[1:]})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
