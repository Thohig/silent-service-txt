"""Testerna en ändring behöver, valda ur vilka filer den rör (`git diff`).

    uv run python tests/valj.py            # ändringarna i arbetskopian mot HEAD; är den ren: senaste commiten
    uv run python tests/valj.py --mot REF  # allt sedan REF (t.ex. origin/main före en push)
    uv run python tests/valj.py --visa     # bara planen, kör inget

| Ändringen rör | Körs |
|---|---|
| bara dokumentation (`*.md`, `docs/`) och arbetsflöden (`.github/`) | inget (CI testar före publiceringen) |
| ändringsloggen (`docs/andringar/`, `docs/ANDRINGAR.md`) | dess test (`test_andringar.py`) |
| Python (`*.py`) och `pyproject.toml` | först odefinierade namn (ruff, `tests/forkontroll.py`; utan nät en varning) |
| allt annat | de snabba testerna |
| `pyproject.toml`, `uv.lock`, `tests/conftest.py` | alla, `--slow` |
| `ui/`, `main.py` | de långsamma gränssnittstesterna (`-m "slow and ui"`) |
| `web/*.py` (workern, bygget, ljudet, radion; inte kontraktet) | deras tester, `--slow` (`WEB_TESTS`) |
| `web/client/fonts/`, `bygg.mjs`, `index.html`, `flerspel.html`, `siluetter.json` (det klientens bygge kopierar) | byggets tester (`test_bygg.py`), `--slow` |
| `web/client/` (webbklienten, TypeScript) | klientens typkontroll och vitest (`npm run check`; `npm ci` först om det behövs) |
| `sim/`, `ui/`, `web/typer.py`, `web/fixturer.py`, `web/exportera.py` | klientens kontrakt görs om (typerna och fixturerna) och klientens tester körs; ändrade filer ska med i commiten |
| `sim/` | fingeravtrycket mot utgångsläget; skiljer det sig: de långsamma spelen (`-m "slow and not ui"`) |
| `web/client/`, `server/` eller nätet | e2e: servern och två kaptener i Chromium (`npm run e2e`, ~12 s; Playwright installeras första gången) |
| nätet (`sim/net.py`, `remote.py`, `protocol.py`, `wire.py`, `sea.py`, `server/`) | rummets, nätets och serverns tester, `--slow` |
| klientens utseende (`web/client/src/`, `bilder/`, det bygget kopierar, `web/worker.py`, `sim_paket.py`) och spelet (`sim/`, med nätet) | bildjämförelsen mot referenserna för plattformen (`npm run bilder`, ~20 s; steg V4) |
| `deploy/` (utläggningen av servern) | utläggningens tester (`test_deploy.py`), `--slow` |
| `tests/test_*.py` | de ändrade testfilerna, `--slow` |
| `kalibrering/*.py` | testerna som läser kalibreringen (`test_orakel.py`, `test_varld_last.py`, `test_varld_riktmarke.py`, `test_varld_matning.py`, `test_ci_rapport.py`) |

Fingeravtrycket för utgångsläget räknas i en tillfällig arbetskopia (`git worktree`) och sparas per commit i
`.fingeravtryck/`, så det görs en gång. Ett ändrat fingeravtryck kan vara meningen (ny kalibrering): då
körs spelen, och `kalibrering/kontroll.py` är nästa steg. GitHub Actions kör ändå alla tester före varje
publicering (`tester.yml`, `pages.yml`); det här är för att få veta det före commiten.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import forkontroll  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".fingeravtryck"
NET = {"sim/net.py", "sim/remote.py", "sim/protocol.py", "sim/wire.py", "sim/sea.py"}
NET_TESTS = ["tests/test_net.py", "tests/test_protocol.py", "tests/test_room.py", "tests/test_boats.py",
             "tests/test_server.py", "tests/test_forbindelse.py"]
EVERYTHING = {"pyproject.toml", "uv.lock", "tests/conftest.py"}
UI = ("ui/", "main.py")
CLIENT = "web/client/"
CONTRACT = {"web/typer.py", "web/fixturer.py", "web/exportera.py"}
# Pythonfilerna i web/ utanför kontraktet och deras tester (den gamla webben, Textual i Pyodide, är borta sedan M8.3)
WEB_TESTS = {
    "web/worker.py": ["tests/test_webbworker.py"],
    "web/sim_paket.py": ["tests/test_webbworker.py", "tests/test_bygg.py"],
    "web/bygg.py": ["tests/test_bygg.py"],
    "web/kortfiler.py": ["tests/test_chartfile.py", "tests/test_bygg.py"],
    "web/ljud.py": ["tests/test_webbljud.py", "tests/test_bygg.py"],
    "web/spela_in_radio.py": ["tests/test_menu_audio.py"],
    "web/typsnitt.py": ["tests/test_bygg.py"],
}
# Det klientens bygge (web/client/bygg.mjs) kopierar till sidan: tests/test_bygg.py ser att det kommer med
CLIENT_BUILD = ("web/client/fonts/", "web/client/bygg.mjs", "web/client/index.html", "web/client/flerspel.html",
                "web/client/siluetter.json")
# Det som syns i klientens bilder (bildjämförelsen, web/client/bilder/, steg V4): klienten och dess bygge, workern och
# spelet i den (rapporterna, plottet och sjökortet i bilderna; sim/ med nätet, Seat.push formar vyerna)
LOOKS = ("web/client/src/", "web/client/bilder/", "web/client/playwright.bilder.config.ts", "web/worker.py",
         "web/sim_paket.py", "sim/", *CLIENT_BUILD)
PYTEST = ["uv", "run", "pytest", "-q"]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def changed(ref: str | None) -> tuple[list[str], str]:
    """De ändrade filerna och utgångsläget (en commit) de jämförs med."""
    if ref is None:
        files = git("diff", "--name-only", "HEAD").split() + git("ls-files", "--others", "--exclude-standard").split()
        if files:
            return sorted(set(files)), git("rev-parse", "HEAD").strip()
        ref = "HEAD~1"                                   # ren arbetskopia: senaste commiten
    base = git("rev-parse", ref).strip()
    files = git("diff", "--name-only", base).split() + git("ls-files", "--others", "--exclude-standard").split()
    return sorted(set(files)), base


def doc_only(path: str) -> bool:
    return path.endswith(".md") or path.startswith(("docs/", ".github/"))


def plan(files: list[str]) -> list[tuple[str, list[str] | str]]:
    """Stegen: (vad, kommando), (vad, "fingeravtryck"), (vad, "klient"), (vad, "kontrakt"), (vad, "e2e"),
    (vad, "bilder") eller (vad, "namnen")."""
    code = [f for f in files if not doc_only(f)]
    log = [("ändringsloggen ur småfilerna", [*PYTEST, "-n0", "tests/test_andringar.py"])] if any(
        f.startswith("docs/andringar/") or f == "docs/ANDRINGAR.md" for f in files) else []
    if not code:
        return log
    names: list[tuple[str, list[str] | str]] = [("odefinierade namn (ruff)", "namnen")] if any(
        f.endswith(".py") or f == "pyproject.toml" for f in code) else []
    if any(f in EVERYTHING for f in code):
        return [*names, ("alla tester (beroenden eller testernas inställning ändrade)", [*PYTEST, "--slow"])]
    steps = [*names, ("de snabba testerna", PYTEST)]
    if any(f.startswith(UI) for f in code):
        steps.append(("gränssnittets långsamma tester", [*PYTEST, "--slow", "-m", "slow and ui"]))
    web = sorted({t for f in code for t in WEB_TESTS.get(f, ())}
                 | ({"tests/test_bygg.py"} if any(f.startswith(CLIENT_BUILD) for f in code) else set()))
    if web:
        steps.append(("webbens Python (workern, bygget, ljudet)", [*PYTEST, "--slow", *web]))
    if any(f.startswith(("sim/", "ui/")) and not f.startswith(CLIENT) or f in CONTRACT for f in code):
        steps.append(("webbklientens kontrakt (typerna och fixturerna görs om)", "kontrakt"))
    elif any(f.startswith(CLIENT) for f in code):
        steps.append(("webbklientens tester", "klient"))
    if any(f.startswith((CLIENT, "server/")) or f in NET for f in code):
        steps.append(("e2e: två kaptener genom servern", "e2e"))   # och startsidan, ensamspelet
    if any(f.startswith(LOOKS) for f in code):
        steps.append(("bildjämförelsen av klienten", "bilder"))
    if any(f.startswith("sim/") for f in code):
        steps.append(("fingeravtrycket (samma frö, samma spel?)", "fingeravtryck"))
    if any(f in NET or f.startswith("server/") for f in code):
        steps.append(("rummet och nätet", [*PYTEST, "--slow", *NET_TESTS]))
    if any(f.startswith("deploy/") for f in code):
        steps.append(("utläggningen av servern", [*PYTEST, "--slow", "tests/test_deploy.py"]))
    tests = [f for f in code if f.startswith("tests/test_") and f.endswith(".py") and (ROOT / f).exists()]
    if tests:
        steps.append(("de ändrade testfilerna", [*PYTEST, "--slow", *tests]))
    if any(f.startswith("kalibrering/") and f.endswith(".py") for f in code):
        steps.append(("kalibreringens tester", [*PYTEST, "--slow", "tests/test_orakel.py",
                                                    "tests/test_varld_last.py", "tests/test_varld_riktmarke.py",
                                                    "tests/test_varld_matning.py", "tests/test_ci_rapport.py"]))
    return steps


def base_fingerprint(base: str) -> Path:
    """Fingeravtrycket för commiten `base`, räknat en gång i en tillfällig arbetskopia."""
    out = CACHE / f"{base}.json"
    if out.exists():
        return out
    CACHE.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="k114-fp-"))
    wt = tmp / "kopia"
    print(f"  räknar utgångslägets fingeravtryck ({base[:7]}) i en tillfällig arbetskopia …", flush=True)
    git("worktree", "add", "--detach", str(wt), base)
    try:
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}   # kopian får sin egen miljö
        subprocess.run(["uv", "run", "-q", "python", "kalibrering/fingeravtryck.py", "--spara", str(out)],
                       cwd=wt, env=env, check=True, stdout=subprocess.DEVNULL)
    finally:
        git("worktree", "remove", "--force", str(wt))
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def fingerprint_same(base: str) -> bool:
    ref = base_fingerprint(base)
    r = subprocess.run(["uv", "run", "python", "kalibrering/fingeravtryck.py", "--jämför", str(ref)],
                       cwd=ROOT, capture_output=True, text=True)
    print("  " + (r.stdout.strip().splitlines() or ["?"])[-1])
    return r.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Kör testerna en ändring behöver.")
    ap.add_argument("--mot", metavar="REF", help="jämför med REF i stället för HEAD (ren kopia: HEAD~1)")
    ap.add_argument("--visa", action="store_true", help="visa planen, kör inget")
    args = ap.parse_args()
    files, base = changed(args.mot)
    steps = plan(files)
    print(f"{len(files)} ändrade filer mot {base[:7]}.")
    if not steps:
        print("Bara dokumentation: inga tester behövs (CI testar före publiceringen).")
        return 0
    for what, _ in steps:
        print(f"  · {what}")
    if args.visa:
        return 0
    for what, cmd in steps:
        print(f"\n== {what}", flush=True)
        if cmd == "namnen":
            if not forkontroll.namnen():
                print(f"\nStoppade: {what} gick inte igenom.")
                return 1
            continue
        if cmd == "fingeravtryck":
            if fingerprint_same(base):
                print("  spelet är oförändrat: de långsamma spelen behövs inte")
                continue
            print("  spelet har ändrats: de långsamma spelen körs (sedan kalibrering/kontroll.py om det var meningen)")
            cmd = [*PYTEST, "--slow", "-m", "slow and not ui"]
        elif cmd == "e2e":
            client = ROOT / CLIENT
            if not (client / "node_modules").exists():
                subprocess.run(["npm", "ci"], cwd=client, check=True)
            subprocess.run(["npx", "playwright", "install", "chromium"], cwd=client, check=True)
            # lokalt bara Chromium och utan proven per uppdrag (@uppdrag, ~20 min): de och Firefox och WebKit går i
            # Actions (tester.yml, kontrollpunkt C i docs/BYTET.md)
            if subprocess.run(["npm", "run", "e2e", "--", "--project=chromium", "--grep-invert", "@uppdrag"],
                              cwd=client).returncode != 0:
                print(f"\nStoppade: {what} gick inte igenom (spåren i web/client/test-results/).")
                return 1
            continue
        elif cmd == "bilder":
            client = ROOT / CLIENT
            platform = {"darwin": "darwin", "linux": "linux", "win32": "win32"}.get(sys.platform, sys.platform)
            if not any((client / "bilder" / "referens" / platform).glob("*.png")):
                print(f"  inga referensbilder för {platform}: hoppar över (npm run bilder:uppdatera i web/client gör dem)")
                continue
            if not (client / "node_modules").exists():
                subprocess.run(["npm", "ci"], cwd=client, check=True)
            subprocess.run(["npx", "playwright", "install", "chromium"], cwd=client, check=True)
            if subprocess.run(["npm", "run", "bilder"], cwd=client).returncode != 0:
                print(f"\nStoppade: bilderna har flyttat. Före, efter och skillnad: npx playwright show-report "
                      f"bilder-rapport (i web/client). Var det meningen: npm run bilder:uppdatera, och ta med "
                      f"web/client/bilder/referens/ i commiten.")
                return 1
            continue
        elif cmd in ("klient", "kontrakt"):
            client = ROOT / CLIENT
            if cmd == "kontrakt":
                before = git("status", "--porcelain", "--", "web/client/src/kontrakt.ts", "web/client/src/ord.json",
                             "web/client/src/ord.en.json", "web/client/test/ord.en.prov.json",
                             "web/client/test/fixturer")
                for script in ("typer.py", "fixturer.py", "exportera.py"):
                    subprocess.run([sys.executable, str(ROOT / "web" / script)], cwd=ROOT, check=True,
                                   capture_output=True)
                after = git("status", "--porcelain", "--", "web/client/src/kontrakt.ts", "web/client/src/ord.json",
                             "web/client/src/ord.en.json", "web/client/test/ord.en.prov.json",
                             "web/client/test/fixturer")
                if after != before:
                    print("  kontraktet ändrades: ta med web/client/src (kontrakt.ts, ord.json, ord.en.json) och web/client/test/fixturer i commiten")
            if not (client / "node_modules").exists():
                subprocess.run(["npm", "ci"], cwd=client, check=True)
            cmd = ["npm", "run", "check"]
            if subprocess.run(cmd, cwd=client).returncode != 0:
                print(f"\nStoppade: {what} gick inte igenom.")
                return 1
            continue
        if subprocess.run(cmd, cwd=ROOT).returncode != 0:
            print(f"\nStoppade: {what} gick inte igenom.")
            return 1
    print("\nAllt gick igenom.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
