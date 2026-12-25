"""Hur länge havet står still när det sparas (S10): ett hav på servern med åtta ja-båtar i krig, sparat efter några timmar.

Mäter kodningen av havet (`Sea.state_text`) och hela skrivningen (`sparande.write_parts`: kodning, gzip, fsync), och vad filen
består av per klass (bytes JSON, antal). Allt i processortid på en kärna, bästa av tre: jämför bara siffror från samma maskin.

    PYTHONHASHSEED=0 uv run python kalibrering/sparmatning.py [hav=karibien] [timmar=4] [båtar=8] [frö=1] [läge=krig] [ut=fil.json.gz]
    PYTHONHASHSEED=0 uv run python kalibrering/sparmatning.py in=fil.json.gz          # samma mätning på ett sparat hav
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import collections
import gzip
import json
import random
import re
import sys
import tempfile
import time

from sim.sea import Sea

_CLASS = re.compile(r'"c":"([^"]+)"')


def play(area: str, hours: float, boats: int, seed: int, phase: str) -> Sea:
    """Alla båtarna i havet med var sin ja-bot (svarar efter 20 s, byter kurs var 30:e minut)."""
    from varld import AREAS, END_W, PHASE_W
    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.scenario.varld import world_patrol_room
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    for n in range(boats):
        sea.wake(n, fresh=True)
    due: list[list[int]] = [[] for _ in games]
    bots = [_Asked(due[k], g) for k, g in enumerate(games)]
    for g, b in zip(games, bots):
        g.bus.subscribe(ReportDelivered, b)
    for _ in range(int(hours * 3600)):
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
    for k, g in enumerate(games):                   # botarna följer inte med i filen
        g.bus.unsubscribe(ReportDelivered, bots[k])
    return sea


class _Asked:
    def __init__(self, due: list[int], g) -> None:
        self.due, self.g = due, g

    def __call__(self, e) -> None:
        if e.report.kind == "suggest":
            self.due.append(self.g.now + 20)


def measure(sea: Sea) -> None:
    from server.sparande import write_parts
    code, whole = [], []
    parts: list[str] = []
    for _ in range(3):
        t = time.process_time()
        parts = list(sea.state_text())
        code.append(time.process_time() - t)
        with tempfile.TemporaryDirectory() as d:
            t = time.process_time()
            packed = write_parts(_Path(d) / "hav.json.gz", sea.state_text())
            whole.append(time.process_time() - t)
    size, n = collections.Counter(), collections.Counter()
    for p in parts:
        c = _CLASS.search(p, 0, 200)
        size[c[1] if c else "-"] += len(p)
        n[c[1] if c else "-"] += 1
    print(f"kodning {min(code):.2f} s, med packning och fil {min(whole):.2f} s; {sum(size.values()) / 1e6:.1f} MB JSON, {packed / 1e6:.2f} MB packat, "
          f"{len(parts)} delar; {sum(not g.over for g in sea.games)} av {len(sea.games)} båtar lever")
    for c, b in size.most_common(14):
        print(f"  {b / 1e6:6.2f} MB  {n[c]:7d}  {c}")


def main(argv: list[str]) -> int:
    a = {"hav": "karibien", "timmar": "4", "båtar": "8", "frö": "1", "läge": "krig", "ut": "", "in": ""}
    a.update(x.split("=", 1) for x in argv)
    if a["in"]:
        state = json.loads(gzip.decompress(_Path(a["in"]).read_bytes()))
        sea = Sea.from_state(state.get("sea", state))        # ett rent hav, eller ett områdes fil från servern
    else:
        sea = play(a["hav"], float(a["timmar"]), int(a["båtar"]), int(a["frö"]), a["läge"])
    if a["ut"]:
        write_text(_Path(a["ut"]), sea)
    measure(sea)
    return 0


def write_text(path: _Path, sea: Sea) -> None:
    from server.sparande import write_parts
    write_parts(path, sea.state_text())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
