"""Botarnas mätning i världspatrullen (`varld.py`) i GitHub Actions, ett frö per jobb (`.github/workflows/matning.yml`).

Mäter arbetsträdet SOM DET ÄR: ändrade och nya (ospårade, inte ignorerade) filer kommer med, utan att aktuell gren,
indexet eller stashen rörs (en tillfällig indexfil, `commit-tree` på HEAD). Commiten får `.matning.json` med
argumenten och pushas till `refs/heads/matning/<namn>`; skriptet väntar på körningen för just den commiten, hämtar
artefakten `rapport`, skriver rapporten (samma som `varld.py` lokalt) och sparar den i `.matning/<namn>/`
(`rapport.txt`, rådatan `alla.json`). Grenen tas bort på GitHub efteråt, också när något går fel.

Användning (från repots rot), samma argument som `varld.py`:
  uv run python kalibrering/matning_ci.py [timmar=24] [botar=passiv,ja,verktyg] [frön=8] [namn=…]
  uv run python kalibrering/matning_ci.py riktmärke [timmar=24] [botar=…] [frön=1-16] [scenario=karibien] [namn=…]
  python3 kalibrering/matning_ci.py plan .matning.json      # i Actions: matrisen (GITHUB_OUTPUT), bara standardbiblioteket

Slutar med felkod när körningen misslyckades (ett frö som inte gick: sammanslagningen säger vilket). Fingeravtrycket
och testerna stannar lokalt: Linux och Mac skiljer sig i sista decimalen, så samma frö kan ge en annan rapport i
Actions än på Macen. Jämför därför mätningar gjorda på samma ställe.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ".matning.json"
WORKFLOW = ".github/workflows/matning.yml"
BOTS = ("passiv", "ja", "verktyg")
MAX_SEEDS = 64
NAME = re.compile(r"^[A-Za-z0-9._-]{1,60}$")


# --- planen (i Actions, bara standardbiblioteket) ---

def job_timeout(hours: float) -> int:
    """Minuter för ett frö (botarna parallellt): ett dygn speltid tar ~5–8 min på Macen, runnern är långsammare."""
    return int(min(360, 20 + 3 * hours))


def plan(config: dict) -> dict[str, str]:
    """Jobbens argument ur `.matning.json`; allt prövas, eftersom det hamnar på en kommandorad."""
    mode = config.get("läge", "varld")
    if mode not in ("varld", "riktmärke"):
        raise SystemExit(f"okänt läge {mode!r}")
    hours = config.get("timmar", 24)
    if not isinstance(hours, (int, float)) or not 0 < hours <= 96:
        raise SystemExit(f"timmar {hours!r}: 0–96")
    bots = config.get("botar", list(BOTS))
    if not bots or any(b not in BOTS for b in bots):
        raise SystemExit(f"botar {bots!r}: bland {', '.join(BOTS)}")
    seeds = config.get("frön", list(range(1, 9)))
    if not seeds or len(seeds) > MAX_SEEDS or any(not isinstance(s, int) or not 0 <= s < 10 ** 6 for s in seeds):
        raise SystemExit(f"frön {seeds!r}: 1–{MAX_SEEDS} heltal")
    key = config.get("scenario", "karibien")
    if not re.fullmatch(r"[a-z0-9-]+", key) or (mode == "varld" and key != "karibien"):
        raise SystemExit(f"scenario {key!r}")
    args = f"timmar={hours:g} botar={','.join(bots)}" + (f" scenario={key}" if mode == "riktmärke" else "")
    return {"mode": "riktmärke" if mode == "riktmärke" else "", "args": args,
            "seeds": json.dumps(sorted(set(seeds))), "seeds_csv": ",".join(map(str, sorted(set(seeds)))),
            "timeout": str(job_timeout(hours))}


# --- lokalt ---

def git(*args: str, env: dict | None = None, input: str | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, env=env, input=input, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"gh {' '.join(args)}: {r.stderr.strip()}")
    return r


def snapshot(config: dict, message: str) -> str:
    """En commit av arbetsträdet som det är, med `.matning.json`, på HEAD. Grenen, indexet och stashen rörs inte."""
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = Path(git("rev-parse", "--path-format=absolute", "--git-path", "index"))
        if real.exists():
            shutil.copyfile(real, index)            # statcachen: add går fortare
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        if not real.exists():
            git("read-tree", "HEAD", env=env)
        git("add", "-A", env=env)
        blob = git("hash-object", "-w", "--stdin", input=json.dumps(config, ensure_ascii=False, indent=1) + "\n")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{CONFIG}", env=env)
        tree = git("write-tree", env=env)
    if subprocess.run(["git", "cat-file", "-e", f"{tree}:{WORKFLOW}"], cwd=ROOT).returncode:
        raise SystemExit(f"{WORKFLOW} finns inte i arbetsträdet")
    return git("commit-tree", tree, "-p", "HEAD", "-m", message)


def find_run(branch: str, sha: str, wait_s: int = 300) -> dict:
    """Körningen för just den commiten (den syns efter några sekunder)."""
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        r = gh("run", "list", "--workflow", "matning.yml", "--branch", branch, "--limit", "20",
               "--json", "databaseId,headSha,url", check=False)
        if r.returncode == 0:
            for run in json.loads(r.stdout or "[]"):
                if run["headSha"] == sha:
                    return run
        time.sleep(5)
    raise SystemExit(f"ingen körning av matning.yml för {sha[:9]} på {branch} efter {wait_s} s")


def failed_jobs(run_id: int) -> list[str]:
    r = gh("run", "view", str(run_id), "--json", "jobs", check=False)
    if r.returncode:
        return []
    return [f"{j['name']}: {j['conclusion']}" for j in json.loads(r.stdout)["jobs"]
            if j.get("conclusion") not in ("success", "skipped", None)]


class FirstInterrupt:
    """Ctrl-C bara en gång: terminalen skickar SIGINT både till `uv run` och till python, och uv skickar den vidare,
    så python får två. Den andra fick avbryta `gh run cancel` (körningen fortsatte i Actions)."""

    def __init__(self) -> None:
        self.hit = False

    def __call__(self, signum, frame) -> None:
        if not self.hit:
            self.hit = True
            raise KeyboardInterrupt


def to_config(argv: list[str]) -> tuple[dict, str | None]:
    """Argumenten som `varld.py` (läge, timmar, botar, frön, scenario) till `.matning.json`, och namnet."""
    sys.path.insert(0, str(ROOT / "kalibrering"))
    from varld import parse_args
    name = None
    rest = []
    for x in argv:
        if x.startswith("namn="):
            name = x[len("namn="):]
        else:
            rest.append(x)
    a = parse_args(rest)
    if a["mode"] == "ihop" or a["out"] or a["files"]:
        raise SystemExit("matning_ci: läge, timmar, botar, frön, scenario och namn= (inte ihop eller --ut)")
    if len(a["seeds"]) > MAX_SEEDS:
        raise SystemExit(f"högst {MAX_SEEDS} frön")
    return {"läge": a["mode"], "timmar": a["hours"], "botar": a["bots"], "frön": a["seeds"],
            "scenario": a["key"]}, name


def measure(argv: list[str]) -> int:
    t0 = time.monotonic()
    config, name = to_config(argv)
    plan(config)                                     # samma prövning som i Actions, före pushen
    if name is not None and not NAME.match(name):
        raise SystemExit(f"namn {name!r}: bokstäver, siffror, . _ -")
    desc = " ".join(f"{k}={v if not isinstance(v, list) else ','.join(map(str, v))}" for k, v in config.items())
    sha = snapshot(config, f"mätning: {desc}")
    name = name or f"{time.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    branch = f"matning/{name}"
    out = ROOT / ".matning" / name
    print(f"mäter {desc}\n  commit {sha[:9]} (arbetsträdet på {git('rev-parse', '--short', 'HEAD')}), "
          f"gren {branch}", file=sys.stderr)
    run_id = None
    status = 1
    pushed = False
    signal.signal(signal.SIGINT, FirstInterrupt())
    try:
        git("push", "--quiet", "origin", f"{sha}:refs/heads/{branch}")
        pushed = True
        run = find_run(branch, sha)
        run_id = run["databaseId"]
        print(f"  körningen {run['url']}", file=sys.stderr)
        w = subprocess.run(["gh", "run", "watch", str(run_id), "--exit-status", "--compact", "--interval", "20"],
                           cwd=ROOT, stdout=sys.stderr, stderr=sys.stderr)
        status = 0 if w.returncode == 0 else 1
        if status:
            for j in failed_jobs(run_id):
                print(f"  misslyckat: {j}", file=sys.stderr)
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        d = gh("run", "download", str(run_id), "--name", "rapport", "--dir", str(out), check=False)
        rapport = out / "rapport.txt"
        if d.returncode or not rapport.exists():
            print(f"  ingen rapport att hämta: {d.stderr.strip()}", file=sys.stderr)
            status = 1
        else:
            sys.stdout.write(rapport.read_text())
            missing = out / "saknas.txt"
            if missing.exists() and missing.read_text().strip():
                print(missing.read_text().strip(), file=sys.stderr)
            print(f"\n  sparad i {out.relative_to(ROOT)}/ (rapport.txt, alla.json)", file=sys.stderr)
    except KeyboardInterrupt:
        if run_id is None and pushed:              # avbruten innan körningen syntes: den kan ha startat ändå
            try:
                run_id = find_run(branch, sha, wait_s=30)["databaseId"]
            except SystemExit:
                pass
        if run_id is not None:
            gh("run", "cancel", str(run_id), check=False)
            print("  avbruten: körningen stoppad", file=sys.stderr)
        status = 130
    finally:
        if pushed:
            r = subprocess.run(["git", "push", "--quiet", "origin", "--delete", branch], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode:
                print(f"  grenen {branch} kunde inte tas bort: {r.stderr.strip()}", file=sys.stderr)
        s = int(time.monotonic() - t0)
        print(f"  tog {s // 60} min {s % 60} s{'' if status == 0 else ' (misslyckades)'}", file=sys.stderr)
    return status


def main(argv: list[str]) -> int:
    if argv and argv[0] == "plan":
        p = plan(json.loads(Path(argv[1] if len(argv) > 1 else CONFIG).read_text()))
        for k, v in p.items():
            print(f"{k}={v}")
        return 0
    return measure(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
