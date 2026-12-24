"""Testerna i GitHub Actions i stället för på Macen (beslutat 2026-12-19: "så mycket som möjligt").

    uv run python tests/ci.py [namn=…] [alla=1] [bilder=1] [behåll=1]

Gör en commit av arbetsträdet som det är (som `kalibrering/matning_ci.py`: grenen, indexet och stashen rörs inte;
av ospårade filer bara spelets slag i spelets kataloger), pushar den till en gren `test/<namn>`, startar
`tester.yml` på den (`workflow_dispatch`: alla tester med `--slow` i sex delar, klienten och e2e), väntar, skriver
vilka jobb och tester som föll och slutet av deras logg, och tar bort grenen (`behåll=1`: den ligger kvar). Det fallna
kommer som en commit på grenen (jobbet `rapport`, `kalibrering/ci_rapport.py`), så att också en molnsession når det. Pages publicerar bara efter tester på main, så
en `test/*`-gren når aldrig webben. Ctrl-C, SIGTERM och SIGHUP stoppar körningen och tar bort grenen.

Proven per uppdrag i workern (@uppdrag, web/client/e2e/uppdrag.spec.ts) går här bara i Chromium; Firefox och WebKit
kör resten av e2e. `alla=1`: uppdragen i alla tre webbläsarna, som vid push till main och på natten (inför en
utläggning).

`bilder=1`: också bildjämförelsen av klienten (jobbet `bilder`, web/client/bilder/, steg V4), mot referenserna för
Linux; rapporten och de bilder som saknades i repot hämtas till `web/client/bilder-ci/`.

Fingeravtrycket körs inte här: Linux och Mac skiljer i sista decimalen, så det jämförs lokalt
(`tests/valj.py` eller `kalibrering/fingeravtryck.py`). Svarar 0 när allt gick igenom.
"""
from __future__ import annotations

import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kalibrering"))
import matning_ci as m  # noqa: E402

WORKFLOW_FILE = ".github/workflows/tester.yml"
WORKFLOW = "tester.yml"


def failed_log(run_id: int, lines: int = 60) -> str:
    r = m.ci_rapport.gh_log("run", "view", str(run_id), "--log-failed", cwd=ROOT)
    if r.returncode and not r.stdout:
        return f"loggen kunde inte hämtas: {(r.stderr or '').strip()[:300]}"
    return "\n".join(r.stdout.splitlines()[-lines:])


def fallen(run_id: int, branch: str, sha: str) -> str:
    """De fallna testerna ur commiten på grenen (`ci_rapport.py`), annars slutet av jobbens logg."""
    out = ROOT / ".matning" / branch.replace("/", "-")
    if "fallna.txt" in m.ci_rapport.fetch(ROOT, branch, sha, out):
        return (out / "fallna.txt").read_text()
    return failed_log(run_id)


BILDER_CI = ROOT / "web" / "client" / "bilder-ci"


def fetch_images(run_id: int) -> None:
    """Bildjämförelsens rapport och bilder ur körningen till `web/client/bilder-ci/` (gitignorerad)."""
    import shutil
    shutil.rmtree(BILDER_CI, ignore_errors=True)
    r = m.gh("run", "download", str(run_id), "-n", "bilder", "-D", str(BILDER_CI), check=False)
    if r.returncode:
        m.say(f"  bildjämförelsens rapport kunde inte hämtas: {r.stderr.strip()}")
        return
    m.say(f"  bildjämförelsen: rapporten {BILDER_CI / 'bilder-rapport' / 'index.html'}"
          f" (npx playwright show-report bilder-ci/bilder-rapport i web/client)")
    new = sorted((BILDER_CI / "bilder" / "referens" / "linux").glob("*.png"))
    if new:
        m.say(f"  {len(new)} bilder för Linux i {BILDER_CI / 'bilder' / 'referens' / 'linux'}: de som saknas i repot"
              " kopieras till web/client/bilder/referens/linux/")


def run(argv: list[str]) -> int:
    t0 = time.monotonic()
    name = None
    bilder = False
    alla = False
    keep = False
    for x in argv:
        if x.startswith("namn="):
            name = x[len("namn="):]
        elif x in ("bilder=1", "bilder=ja"):
            bilder = True
        elif x in ("alla=1", "alla=ja"):
            alla = True
        elif x == "behåll=1":
            keep = True
        else:
            raise SystemExit(f"okänt argument {x!r} (bara namn=…, alla=1, bilder=1 och behåll=1)")
    if name is not None and not m.NAME.match(name):
        raise SystemExit(f"namn {name!r}: bokstäver, siffror, . _ -")
    m.check_gh(WORKFLOW)
    sha = m.snapshot(None, "tester: arbetsträdet", workflow=WORKFLOW_FILE)
    name = name or f"{time.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    branch = f"test/{name}"
    m.say(f"testerna i Actions: commit {sha[:9]} (arbetsträdet på {m.git('rev-parse', '--short', 'HEAD')}), "
          f"gren {branch}")
    run_id, status, pushed = None, 1, False
    old = {sig: signal.getsignal(sig) for sig in m.STOP_SIGNALS}
    handler = m.FirstInterrupt()
    for sig in m.STOP_SIGNALS:
        signal.signal(sig, handler)
    try:
        m.git("push", "--quiet", "origin", f"{sha}:refs/heads/{branch}")
        pushed = True
        flags = [*(["-f", "bilder=true"] if bilder else []), *(["-f", "alla=true"] if alla else [])]
        r = m.gh("workflow", "run", WORKFLOW, "--ref", branch, *flags, check=False)
        if r.returncode:
            raise SystemExit(f"gh workflow run: {r.stderr.strip()}")
        found = m.find_run(branch, sha, workflow=WORKFLOW)
        run_id = found["databaseId"]
        m.say(f"  körningen {found['url']}")
        status = 0 if m.succeeded(run_id) else 1
        if bilder:
            fetch_images(run_id)
        if status:
            for j in m.failed_jobs(run_id):
                m.say(f"  misslyckat: {j}")
            m.say(fallen(run_id, branch, sha))
        else:
            m.say("Allt gick igenom i Actions.")
    except (KeyboardInterrupt, SystemExit) as e:
        handler.hit = True
        interrupted = isinstance(e, KeyboardInterrupt)
        if not interrupted:
            m.say(f"  {e}")
        if run_id is None and pushed:
            try:
                run_id = m.find_run(branch, sha, wait_s=30, workflow=WORKFLOW)["databaseId"]
            except (SystemExit, OSError):
                pass
        if run_id is not None:
            m.gh("run", "cancel", str(run_id), check=False)
            m.say("  avbruten: körningen stoppad")
        status = 130 if interrupted else 1
    finally:
        handler.hit = True
        if pushed and keep:
            m.say(f"  grenen {branch} ligger kvar")
        elif pushed:
            r = subprocess.run(["git", "push", "--quiet", "origin", "--delete", branch], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode:
                m.say(f"  grenen {branch} kunde inte tas bort: {r.stderr.strip()}")
        for sig, h in old.items():
            signal.signal(sig, h)
        s = int(time.monotonic() - t0)
        m.say(f"  tog {s // 60} min {s % 60} s{'' if status == 0 else ' (misslyckades)'}")
    return status


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
