"""Testernas tider i Actions och fördelningen på delarna (`--shard I/N`, `tests/conftest.py`).

    uv run python tests/tider.py [körning …]   # förnya reserven tests/tider.json ur Actions (utan nummer: senaste hela gröna)

Tiderna förnyas av sig själva (TK1): varje körning lämnar sina i artefakten `bevis`, och nästa körnings plan (`tests/urval.py`)
räknar medelvärdet över de senaste, nattens på main alltid med, och räknar bort löparnas olika fart (0,7–1,7 gånger). `tests/tider.json` är
reserven när inga bevis går att läsa: sekunderna per test, alla långsamma tester och de snabba som tar minst en halv sekund. Den
behöver inte vara färsk för att allt ska köras: ett test som saknas räknas med ett standardvärde, och ett som tagits bort gör inget.
En molnsession når inte artefakterna: där står en hel svits tider som `.rapport/tider.json` på grenen `test/…` (`tests/ci.py behåll=1`).
"""
from __future__ import annotations

import json
import statistics
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

FILE = Path(__file__).with_name("tider.json")
MIN_S = 0.5                 # snabba tester under det står inte i filen
DEFAULT_SLOW_S = 10.0       # ett långsamt test som inte är mätt än
DEFAULT_FAST_S = 0.1
MIN_SPEED = 0.2             # farten en löpare får ha som lägst: tester som slutade genast gör den inte 0 (`merge`)
FIRST_S = 2.0               # tester från den längden går först i delen, längst först (`order`)


def load(path: Path = FILE) -> dict[str, float]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def seconds(nodeid: str, slow: bool, times: dict[str, float]) -> float:
    return times.get(nodeid, DEFAULT_SLOW_S if slow else DEFAULT_FAST_S)


def split(tests: Iterable[tuple[str, float]], n: int) -> list[set[str]]:
    """Testerna (namn, sekunder) på `n` delar: längst först, var och en till den del som har minst. Beror bara på namnen
    och tiderna, inte på ordningen, så varje jobb räknar fram samma delar."""
    parts: list[set[str]] = [set() for _ in range(n)]
    load_s = [0.0] * n
    for nodeid, s in sorted(tests, key=lambda t: (-t[1], t[0])):
        i = min(range(n), key=lambda k: (load_s[k], k))
        parts[i].add(nodeid)
        load_s[i] += s
    return parts


def order(tests: list[tuple[str, float]], workers: int = 4) -> list[str]:
    """Ordningen i en del: de långa först, längst först, sedan resten som de stod, så att inget långt test går ensamt på
    slutet. xdist ger varje arbetare två tester åt gången från början (`--maxschedchunk 1`): de första läggs parvis,
    det längsta med det kortaste av dem."""
    long = sorted((t for t in tests if t[1] >= FIRST_S), key=lambda t: (-t[1], t[0]))
    head, tail = long[:2 * workers], long[2 * workers:]
    if len(head) == 2 * workers:
        head = [t for k in range(workers) for t in (head[k], head[-1 - k])]
    first = [t[0] for t in head + tail]
    seen = set(first)
    return first + [t[0] for t in tests if t[0] not in seen]


def write(path: Path, times: dict[str, float]) -> None:
    path.write_text(json.dumps({k: round(times[k], 1) for k in sorted(times)}, ensure_ascii=False, indent=0) + "\n",
                    encoding="utf-8")


def merge(runs: list[list[dict[str, float]]], alla: bool = False) -> dict[str, float]:
    """Medelvärdet per test över körningarna (var och en en lista med delarnas tider) där det fanns med; testerna är den
    sista körningens (borttagna faller bort), eller med `alla` alla som mätts. Varje del delas först med sin löpares fart: medianen av dess tider mot
    medelvärdena, några varv tills det satt sig. Utan det ser testerna på en långsam löpare långa ut."""
    parts = [p for run in runs for p in run]
    speed = [1.0] * len(parts)
    names = {k for p in parts for k in p}
    for _ in range(10):
        seen: dict[str, list[float]] = {k: [] for k in names}
        for p, v in zip(parts, speed):
            for k, s in p.items():
                seen[k].append(s / v)
        mean = {k: statistics.fmean(x) for k, x in seen.items()}
        speed = [max(MIN_SPEED, statistics.median([s / mean[k] for k, s in p.items() if mean[k] >= FIRST_S] or [1.0]))
                 for p in parts]
        scale = statistics.fmean(speed)
        speed = [max(MIN_SPEED, v / scale) for v in speed]
    return mean if alla else {k: mean[k] for p in runs[-1] for k in p}


def fetch(run_id: str) -> list[dict[str, float]]:
    """En hel körnings tider, del för del (artefakten `bevis`)."""
    import matning_ci as m
    with tempfile.TemporaryDirectory(prefix="k114-tider-") as d:
        r = m.gh("run", "download", run_id, "-n", "bevis", "-D", d, check=False)
        f = Path(d) / "bevis.json"
        if r.returncode or not f.exists():
            raise SystemExit(f"körningen {run_id}: inget bevis {r.stderr.strip()}")
        bevis = json.loads(f.read_text(encoding="utf-8"))
        if not bevis["hela"]:
            raise SystemExit(f"körningen {run_id} var ingen hel svit")
        return bevis["tider"]


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(FILE.parents[1] / "kalibrering"))
    import matning_ci as m
    if not argv:
        runs = json.loads(m.gh("run", "list", "--workflow", "tester.yml", "--status", "success", "-L", "1",
                               "--json", "databaseId").stdout)
        argv = [str(r["databaseId"]) for r in runs]
    if not argv or not all(a.isdigit() for a in argv):
        raise SystemExit("uv run python tests/tider.py [körningens nummer …]")
    times = merge([fetch(a) for a in sorted(argv, key=int)])      # nyast sist
    write(FILE, times)
    print(f"{FILE.name}: {len(times)} tester, {sum(times.values()) / 60:.1f} min, ur körningen {', '.join(argv)}. Längst:")
    for k in sorted(times, key=lambda k: -times[k])[:15]:
        print(f"  {times[k]:6.1f} s  {k}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
