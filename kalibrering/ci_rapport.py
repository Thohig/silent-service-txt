"""Rapporten ur en körning i GitHub Actions som en commit på mätgrenen (VK2), bara standardbiblioteket.

En molnsession når inte artefakterna (de ligger hos en värd som nätreglerna stänger ute), men den når git och jobbloggen.
Därför skrivs varje rapport på båda ställena: i loggen (`gh run view <körning> --log`) och som katalogen `.rapport/` i en commit
överst på grenen `matning/…` eller `test/…`, som startaren (`matning_ci.py`, `tests/ci.py`) hämtar med git. Aldrig på någon
annan gren: `may_commit` prövar namnet, och på main står rapporten bara i loggen.

I Actions:
    python3 kalibrering/ci_rapport.py commit <katalog>      # katalogens filer till .rapport/ på grenen som körs
    python3 kalibrering/ci_rapport.py fallna <fil>          # jobbens utfall och de fallna testerna kort (GH_TOKEN, actions: read)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DIR = ".rapport"
BRANCH = re.compile(r"^refs/heads/(matning|test)/[A-Za-z0-9._/-]+$")
MAX_MB = 40                         # GitHub tar emot filer under 100 MB; större rådata står bara i artefakten
AUTHOR = {"GIT_AUTHOR_NAME": "github-actions", "GIT_AUTHOR_EMAIL": "github-actions@users.noreply.github.com",
          "GIT_COMMITTER_NAME": "github-actions", "GIT_COMMITTER_EMAIL": "github-actions@users.noreply.github.com"}
OK = ("success", "skipped", None)

_STAMP = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?")
# styrkoderna i en logg: CSI (färger, markören), OSC (titlar, länkar; slutar med BEL eller ESC \), andra ESC-följder och lösa styrtecken
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b\n]*(?:\x07|\x1b\\)?|\x1b[ -/]*[0-~]?|\r(?=\n)|[\x00-\x08\x0b-\x1f\x7f-\x9f]")
RAW_FLAG = "--allow-escape-sequences"       # gh sedan 2.105 (november 2026) vägrar annars skriva ut en logg med styrkoder
# de fallna testerna: pytest (kort sammanfattning), vitest, Playwright
_FAILED = re.compile(r"^(FAILED|ERROR) \S+|^\s*(FAIL|×|✘)\s+\S+|^\s+\[[\w-]+\] › \S+")


def may_commit(ref: str) -> bool:
    return bool(BRANCH.match(ref)) and ".." not in ref


# --- att skriva (i Actions) ---

def commit(folder: Path, ref: str, cwd: Path | None = None) -> str | None:
    """Filerna i `folder` som `.rapport/` i en commit på HEAD, pushad till `ref`. Svarar commiten, None om grenen inte
    får någon rapport eller pushen inte gick (rapporten står i loggen, så det fäller inte körningen)."""
    if not may_commit(ref):
        print(f"ingen commit: {ref or 'ingen gren'} är inte matning/ eller test/")
        return None
    env = {**os.environ, **AUTHOR}

    def git(*a: str, input: bytes | None = None) -> str:
        return subprocess.run(["git", *a], cwd=cwd, env=env, input=input, check=True, capture_output=True).stdout.decode().strip()
    entries = {}
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        if f.stat().st_size > MAX_MB * 1_000_000:
            print(f"för stor för grenen, bara i artefakten: {f.name}")
            continue
        entries[f.relative_to(folder).as_posix().replace("/", "_")] = git("hash-object", "-w", "--stdin", input=f.read_bytes())
    if not entries:
        print("ingen rapport att lägga på grenen")
        return None
    # det mätta trädet och rapporten: utan flödesfilerna i trädet nekar GitHub pushen (token utan `workflows`)
    with tempfile.TemporaryDirectory() as tmp:
        env["GIT_INDEX_FILE"] = str(Path(tmp) / "index")
        git("read-tree", "HEAD")
        for name, blob in entries.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{DIR}/{name}")
        tree = git("write-tree")
        del env["GIT_INDEX_FILE"]
    sha = git("commit-tree", tree, "-p", "HEAD", "-m", "rapport ur Actions [skip ci]")
    r = subprocess.run(["git", "push", "origin", f"{sha}:{ref}"], cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode:
        print(f"::warning::rapporten kom inte till grenen (den står i loggen): {r.stderr.strip()[-300:]}")
        return None
    print(f"rapporten på grenen {ref.removeprefix('refs/heads/')}: {sha} ({len(entries)} filer i {DIR}/)")
    return sha


def plain(log: str) -> str:
    """Loggen utan styrkoder: den skrivs i en terminal och i en fil på grenen."""
    return _ANSI.sub("", log)


def gh_log(*args: str, run=subprocess.run, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """En jobblogg med `gh`, utan styrkoder. Flaggan först; en äldre `gh`, eller ett kommando som inte har den, säger
    "unknown flag" innan den frågar GitHub, och då går det utan."""
    for cmd in (["gh", *args, RAW_FLAG], ["gh", *args]):
        r = run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not (r.returncode and "unknown flag" in (r.stderr or "")):
            break
    r.stdout = plain(r.stdout or "")
    return r


def clean(log: str) -> list[str]:
    return [_STAMP.sub("", x).rstrip() for x in plain(log).splitlines()]


def failures(log: str, most: int = 60) -> tuple[list[str], list[str]]:
    """Ur ett fallet jobbs logg: raderna om fallna tester (var och en gång) och de sista raderna före felkoden."""
    lines = clean(log)
    seen = list(dict.fromkeys(x.strip()[:300] for x in lines if _FAILED.match(x)))
    end = next((i for i, x in enumerate(lines) if x.startswith("##[error]")), len(lines))
    return seen[:most], [x[:300] for x in lines[max(0, end - most):end + 1]]


def report(jobs: list[dict], log_of) -> str:
    """Jobbens utfall och de fallna testerna kort. `log_of(id)` ger ett jobbs logg."""
    done = [j for j in jobs if j.get("status") == "completed"]
    bad = [j for j in done if j.get("conclusion") not in OK]
    out = [f"{len(done)} jobb klara, {len(bad)} fallna" if bad else f"{len(done)} jobb klara, alla gröna"]
    out += [f"  {j['conclusion']:10} {j['name']}" for j in done]
    for j in bad:
        try:
            tests, tail = failures(log_of(j["id"]))
        except (OSError, subprocess.CalledProcessError) as e:
            tests, tail = [], [f"loggen kunde inte hämtas: {e}"]
        out += ["", f"== {j['name']}: {j['conclusion']}, {len(tests)} fallna tester", *(f"  {t}" for t in tests), "  -- slutet av loggen",
                *(f"  {x}" for x in tail)]
    return "\n".join(out) + "\n"


def _api(path: str) -> str:
    return subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout


def _job_log(path: str) -> str:
    r = gh_log("api", path)
    r.check_returncode()
    return r.stdout


def fallna(out: Path) -> None:
    base = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions"
    jobs = json.loads(_api(f"{base}/runs/{os.environ['GITHUB_RUN_ID']}/jobs?per_page=100"))["jobs"]
    text = report(jobs, lambda i: _job_log(f"{base}/jobs/{i}/logs"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(text)


# --- att hämta (startaren) ---

def fetch(root: Path, branch: str, parent: str | None, out: Path) -> list[str]:
    """Rapporten överst på `branch` till `out`: filnamnen, tom lista om ingen rapport lagts där. `parent`: commiten
    som mättes; en rapport om en annan commit (samma grennamn igen) räknas inte."""
    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *a], cwd=root, capture_output=True)
    if git("fetch", "--quiet", "--no-tags", "origin", f"refs/heads/{branch}").returncode:
        return []
    tip = git("rev-parse", "FETCH_HEAD").stdout.decode().strip()
    above = git("rev-parse", "--quiet", "--verify", f"{tip}^").stdout.decode().strip()
    listing = git("ls-tree", "-z", f"{tip}:{DIR}")
    if listing.returncode or parent is not None and above != parent:
        return []
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for e in filter(None, listing.stdout.decode().split("\0")):
        meta, name = e.split("\t", 1)
        if meta.split()[1] != "blob" or "/" in name or name.startswith("."):
            continue
        (out / name).write_bytes(git("cat-file", "blob", meta.split()[2]).stdout)
        names.append(name)
    return names


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("commit", "fallna"):
        raise SystemExit(__doc__)
    if argv[0] == "commit":
        commit(Path(argv[1]), os.environ.get("GITHUB_REF", ""))
    else:
        fallna(Path(argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
