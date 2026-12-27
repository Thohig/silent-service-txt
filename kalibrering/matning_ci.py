"""Botarnas mätning i världspatrullen (`varld.py`) i GitHub Actions, ett frö per jobb (`.github/workflows/matning.yml`).

Mäter arbetsträdet SOM DET ÄR: ändrade spårade filer, det som står i indexet och nya ospårade filer i spelets
kataloger (`sim/`, `ui/`, `tests/`, `kalibrering/`, `server/`, `web/`: `UNTRACKED_DIRS`) av spelets slag (`.py`,
`.json`, `.md` …, `UNTRACKED_SUFFIXES`) kommer med, utan att aktuell gren, indexet eller
stashen rörs (en tillfällig indexfil, `commit-tree` på HEAD). Commiten blir offentlig (repot är det, och den går att nå
med sin SHA också när grenen är borta), så andra ospårade filer, allt som liknar en hemlighet (`.env`, nycklar …) och
inbäddade git-repon kommer aldrig med: skriptet säger vilka (`git add` en fil för att ta med den). Commiten får `.matning.json` med
argumenten och pushas till `refs/heads/matning/<namn>`; skriptet väntar på körningen för just den commiten, hämtar
rapporten (samma som `varld.py` lokalt), skriver den och sparar den i `.matning/<namn>/` (`rapport.txt`, rådatan
`alla.json`). Rapporten kommer med git, som en commit överst på grenen (`ci_rapport.py`: en molnsession når inte
artefakterna), och står också i loggen för jobbet `ihop`; artefakten `rapport` är reserven. Havens spel läggs
också in i mätdatabasen (`databas.py`). Grenen tas bort på GitHub
efteråt, också när något går fel; `behåll=1` låter den ligga, och då kan rapporten hämtas igen med `hämta`.

Användning (från repots rot), samma argument som `varld.py`:
  uv run python kalibrering/matning_ci.py [timmar=24] [botar=passiv,ja,verktyg] [frön=8] [namn=…]
  uv run python kalibrering/matning_ci.py riktmärke [timmar=24] [botar=…] [frön=1-16] [scenario=karibien] [namn=…]
  uv run python kalibrering/matning_ci.py takt [timmar=24] [botar=…] [frön=…] [scenario=…] [skede=fred,kris,krig] [namn=…]
      [medbatar=0,3]                                         # medbåtarna (M10.3), `kalibrering/medbatar.py`
  uv run python kalibrering/matning_ci.py passet [pass=bjorno|giuk|hela] [håll=ut,in] [skede=fred,kris,krig] [botar=…] [frön=1-16] \
      [skadad=1] [namn=…]                                    # passen mellan haven (V4), `kalibrering/passet.py`
  uv run python kalibrering/matning_ci.py krislaget [hav=…] [skede=…] [timmar=8] [kaptener=6] [medbatar=0] [frön=1-8] [namn=…]   # RA3 och RA4 med och utan
  uv run python kalibrering/matning_ci.py sändningar [hav=…] [skede=kris,krig] [kapten=sällan,ofta,platsen] [fiende=före,efter] \
      [frön=1-24] [timmar=8] [namn=…]                       # vad sändningarna kostar (RA5), `kalibrering/sandningar.py`
  uv run python kalibrering/matning_ci.py skiktet|pingtakt [argumenten som i skiktmarginal.py och pingtakt.py] [frön=1-16] [namn=…]   # AN3, AN2
  uv run python kalibrering/matning_ci.py kontroll [scenarier=kuba,…] [frön=N] [delar=6] [namn=…]    # `kontroll.py` mot baslinjen, sex jobb
  uv run python kalibrering/matning_ci.py anfall [frön=201-245] [mot=<commit>] [hav=karibien,norska] [timmar=3] [delar=10]    # `anfallsrad.py`, parat
  uv run python kalibrering/matning_ci.py hämta <namn>      # rapporten från en gren som ligger kvar
  Alla lägen: behåll=1 (grenen får ligga kvar)
  python3 kalibrering/matning_ci.py plan .matning.json      # i Actions: matrisen (GITHUB_OUTPUT), bara standardbiblioteket

Slutar med felkod när körningen misslyckades (ett frö som inte gick: sammanslagningen säger vilket). Ctrl-C, SIGTERM och
SIGHUP (terminalen stängd) stoppar körningen i Actions och tar bort grenen; `gh` prövas före pushen. `matning.yml` kör
bara botarnas mätning; fingeravtrycket körs lokalt (`tests/valj.py`), testerna och `kontroll.py` i sina egna flöden
(`tester.yml`, `kalibrering.yml`). Linux och Mac skiljer sig i sista decimalen, så samma frö kan ge en annan rapport i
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci_rapport  # noqa: E402
import databas  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ".matning.json"
WORKFLOW = ".github/workflows/matning.yml"
BOTS = ("passiv", "ja", "verktyg", "undvik", "botkapten")   # undvik: mätningen av jakten, botkapten: M10.1; inte standard
DEFAULT_BOTS = ("passiv", "ja", "verktyg")
MAX_SEEDS = 64
NAME = re.compile(r"^[A-Za-z0-9._-]{1,60}$")
# nya ospårade filer som kommer med i mätningens (offentliga) commit: bara i spelets kataloger och av spelets slag
UNTRACKED_DIRS = ("sim/", "ui/", "tests/", "kalibrering/", "server/", "web/")
UNTRACKED_SUFFIXES = (".py", ".json", ".md", ".yml", ".yaml", ".toml", ".txt", ".ts", ".wav")
SECRET = re.compile(r"(^|/)(\.env|\.netrc|\.npmrc|\.pypirc|id_[a-z0-9]+)([./]|$)|secret|credential|token|password|"
                    r"lösen|\.(pem|key|p12|pfx|crt|asc|gpg|kdbx)$|(^|/)\.ssh/", re.IGNORECASE)


# --- planen (i Actions, bara standardbiblioteket) ---

def job_timeout(hours: float) -> int:
    """Minuter för ett frö (botarna parallellt): ett dygn speltid tar ~5–8 min på Macen, runnern är långsammare."""
    return int(min(360, 20 + 3 * hours))


WORLD_KEYS = ("karibien", "clyde-varld", "barents-varld", "norska-varld")   # världspatrullerna (`sim.scenario.varld.WORLD_SCENARIOS`)

EPOCH_PHASES = ("fred", "kris", "krig")           # `sim.epok.PHASES`; planen har bara standardbiblioteket


PASS_ARGS = {"pass": ("bjorno", "giuk", "hela"), "håll": ("ut", "in"), "skede": EPOCH_PHASES,      # `kalibrering/passet.py`
             "botar": ("passiv", "ja", "smyg", "fort", "rusa", "ångra", "verktyg"), "skadad": ("0", "1")}


def seeds_of(config: dict) -> list[int]:
    seeds = config.get("frön", list(range(1, 9)))
    if not seeds or len(seeds) > MAX_SEEDS or any(not isinstance(s, int) or not 0 <= s < 10 ** 6 for s in seeds):
        raise SystemExit(f"frön {seeds!r}: 1–{MAX_SEEDS} heltal")
    return sorted(set(seeds))


def pass_plan(config: dict) -> dict[str, str]:
    """`plan` för passen (V4)."""
    args = []
    for k, allowed in PASS_ARGS.items():
        v = config.get(k, list(allowed[:1] if k in ("pass", "skadad") else allowed))
        if not v or any(x not in allowed for x in v):
            raise SystemExit(f"{k} {v!r}: bland {', '.join(allowed)}")
        args.append(f"{k}={','.join(v)}")
    seeds = seeds_of(config)
    return {"script": "passet", "mode": "", "args": " ".join(args), "seeds": json.dumps(seeds),
            "seeds_csv": ",".join(map(str, seeds)), "timeout": "60"}


SENDING_ARGS = {"hav": ("karibien", "clyde", "nord3", "norska"), "skede": EPOCH_PHASES,      # `kalibrering/sandningar.py` (RA5)
                "kapten": ("sällan", "ofta", "platsen"), "fiende": ("före", "efter")}


def sending_plan(config: dict) -> dict[str, str]:
    """`plan` för sändningarna och jagarna (RA5)."""
    args = []
    for k, allowed in SENDING_ARGS.items():
        v = config.get(k, ["kris", "krig"] if k == "skede" else list(allowed))
        if not v or any(x not in allowed for x in v):
            raise SystemExit(f"{k} {v!r}: bland {', '.join(allowed)}")
        args.append(f"{k}={','.join(v)}")
    hours = config.get("timmar", 8)
    if not isinstance(hours, (int, float)) or not 0 < hours <= 24:
        raise SystemExit(f"timmar {hours!r}: 0–24")
    seeds = seeds_of(config)
    return {"script": "sandningar", "mode": "", "args": " ".join([*args, f"timmar={hours:g}"]), "seeds": json.dumps(seeds),
            "seeds_csv": ",".join(map(str, seeds)), "timeout": "180"}


# `kalibrering/skytt.py haven` (VK1): spelen delas på lika många jobb som `delar`, och numret i matrisen är delen
SEA_ARGS = {"läge": ("snabbt", "fullt"), "hav": ("nord3", "norska", "clyde", "karibien", "bjorno", "giuk"), "skede": (*EPOCH_PHASES, "hem"),
            "bot": ("ja", "nej", "passiv", "slump", "stavfel", "borta", "sänder"),
            "uppdrag": ("svansen", "duell", "inspelning", "fyrar", "frakt", "linjen", "jagad", "råken",
                        # bara i övergångarna (`overgangar.UPPDRAG`)
                        "anfall", "spaning", "foto", "följ", "bevakning", "första", "övningsduell", "spanaren", "avledning"),
            "övergång": ("alla", "hytten", "ut", "vila", "spara"), "steg": ("order", "råd", "framme", "svar")}
SEA_NUMBERS = {"frön": r"\d{1,6}([-,]\d{1,6})*", "timmar": r"\d{1,2}(\.\d)?", "mot": r"[0-9a-f]{40}"}
SEA_PARTS = {"snabbt": 3, "fullt": 16}


def sea_plan(config: dict) -> dict[str, str]:
    """`plan` för provköraren för haven (VK1)."""
    args, given = [], config.get("argument", {})
    for k, v in given.items():
        if k in SEA_ARGS and v and all(x in SEA_ARGS[k] for x in v.split(",")) \
                or k in SEA_NUMBERS and re.fullmatch(SEA_NUMBERS[k], v):
            args.append(f"{k}={v}")
        else:
            raise SystemExit(f"haven: {k}={v}")
    if given.get("mot") and given.get("läge") == "fullt" and not any(given.get(k) for k in ("frön", "bot", "uppdrag", "övergång")):
        raise SystemExit("haven läge=fullt mot=… behöver frön=… (samma i båda körningarna)")       # `skytt.needs_seeds`
    parts = config.get("delar") or SEA_PARTS[given.get("läge", "snabbt")]
    if not isinstance(parts, int) or not 0 < parts <= 20:
        raise SystemExit(f"delar {parts!r}: 1–20")
    numbers = list(range(1, parts + 1))
    return {"script": "skytt", "mode": "haven", "args": " ".join([*args, f"delar={parts}"]), "seeds": json.dumps(numbers),
            "seeds_csv": ",".join(map(str, numbers)), "timeout": "120"}


CRISIS_ARGS = {"hav": SEA_ARGS["hav"][:4], "skede": EPOCH_PHASES}       # `kalibrering/krislaget.py haven` (RA3, RA4): ett frö per jobb


def crisis_plan(config: dict) -> dict[str, str]:
    """`plan` för lägesbilden och bevisen, med och utan."""
    hours, seeds = config.get("timmar", 8), seeds_of(config)
    if not isinstance(hours, (int, float)) or not 0 < hours <= 48:
        raise SystemExit(f"timmar {hours!r}: 0–48")
    captains = config.get("kaptener", 6)
    if captains not in range(1, 9):
        raise SystemExit(f"kaptener {captains!r}: 1–8")
    crew = config.get("medbatar", 0)
    if crew not in range(0, 7) or captains + crew > 8:
        raise SystemExit(f"medbatar {crew!r}: 0–6, och högst åtta båtar i havet")
    args = [f"timmar={hours:g}", f"kaptener={captains}", f"medbatar={crew}"]
    for k, allowed in CRISIS_ARGS.items():
        v = config.get(k, list(allowed))
        if not v or any(x not in allowed for x in v):
            raise SystemExit(f"{k} {v!r}: bland {', '.join(allowed)}")
        args.append(f"{k}={','.join(v)}")
    return {"script": "krislaget", "mode": "haven", "args": " ".join(args), "seeds": json.dumps(seeds),
            "seeds_csv": ",".join(map(str, seeds)), "timeout": "180"}


ATTACK_ARGS = {"anfall": r"\d{1,6}([-,]\d{1,6})*", "timmar": r"\d(\.\d)?", "mot": r"[0-9a-f]{40}", "hav": r"(karibien|norska)(,(karibien|norska))?"}


def attack_plan(config: dict) -> dict[str, str]:
    """`plan` för anfallen med råden (AN1, `kalibrering/anfallsrad.py`): anfallen delas på `delar` jobb, och numret i matrisen är delen."""
    given, parts = config.get("argument", {}), config.get("delar", 10)
    for k, v in given.items():
        if k not in ATTACK_ARGS or not re.fullmatch(ATTACK_ARGS[k], v):
            raise SystemExit(f"anfall: {k}={v}")
    if not isinstance(parts, int) or not 0 < parts <= 20:
        raise SystemExit(f"delar {parts!r}: 1–20")
    args = {"anfall": "201-245", "hav": "karibien,norska", **given}
    numbers = list(range(1, parts + 1))
    return {"script": "anfallsrad", "mode": "", "args": " ".join([*(f"{k}={v}" for k, v in args.items()), f"delar={parts}"]),
            "seeds": json.dumps(numbers), "seeds_csv": ",".join(map(str, numbers)), "timeout": "90"}


CHECK_PARTS = 6        # med testsvitens 14 jobb blir det 20, så många som går samtidigt på kontot


def check_plan(config: dict) -> dict[str, str]:
    """`plan` för `kontroll.py` (VK2): spelen delas på `delar` jobb, och numret i matrisen är delen (som för haven)."""
    keys, n = config.get("scenarier", []), config.get("antal")
    parts = config.get("delar") or CHECK_PARTS
    if not isinstance(parts, int) or not 0 < parts <= 20:
        raise SystemExit(f"delar {parts!r}: 1–20")
    if any(not isinstance(k, str) or not re.fullmatch(r"[a-z0-9-]+", k) for k in keys):
        raise SystemExit(f"scenarier {keys!r}")
    if n is not None and (not isinstance(n, int) or not 0 < n <= MAX_SEEDS):
        raise SystemExit(f"frön {n!r}: ett antal, 1–{MAX_SEEDS}")
    args = ([f"--bara {','.join(keys)}"] if keys else []) + ([f"--frön {n}"] if n else [])
    numbers = list(range(1, parts + 1))
    return {"script": "kontroll", "mode": "", "args": " ".join([*args, f"delar={parts}"]), "seeds": json.dumps(numbers),
            "seeds_csv": ",".join(map(str, numbers)), "timeout": "90"}


# Mätningarna i utläggning 15 (AN2, AN3): skriptets egna argument, ett frö per jobb. Läget: (skriptet, {argumentet: de tillåtna värdena})
SCRIPT_MODES = {
    "skiktet": ("skiktmarginal", {"hav": ("norska", "karibien", "clyde", "giuk", "bjorno"), "skede": EPOCH_PHASES, "kapten": ("håller", "ja"),
                                  "klocka": tuple(str(h) for h in range(24)), "arm": ("nu", "10", "15", "20")}),
    "pingtakt": ("pingtakt", {"hav": ("norska", "karibien", "clyde", "giuk", "bjorno", "jagad-kort", "krig-kort", "konvoj-kort", "kuba-kort", "sundet", "sundet-in", "sundet-ut"),
                              "skede": EPOCH_PHASES, "bot": ("ja", "passiv", "undvik", "verktyg", "sänder"), "regel": ("ny", "gammal")}),
}


def script_plan(config: dict) -> dict[str, str]:
    """`plan` för `SCRIPT_MODES`."""
    script, allowed = SCRIPT_MODES[config["läge"]]
    given, args = config.get("argument", {}), []
    for k, v in given.items():
        if not (k in allowed and v and all(x in allowed[k] for x in v.split(",")) or k == "timmar" and re.fullmatch(SEA_NUMBERS[k], v)):
            raise SystemExit(f"{config['läge']}: {k}={v}")
        args.append(f"{k}={v}")
    seeds = seeds_of(config)
    return {"script": script, "mode": "", "args": " ".join(args), "seeds": json.dumps(seeds), "seeds_csv": ",".join(map(str, seeds)), "timeout": "180"}


def plan(config: dict) -> dict[str, str]:
    """Jobbens argument ur `.matning.json`; allt prövas, eftersom det hamnar på en kommandorad."""
    mode = config.get("läge", "varld")
    if mode == "kontroll":
        return check_plan(config)
    if mode == "passet":
        return pass_plan(config)
    if mode == "sändningar":
        return sending_plan(config)
    if mode == "haven":
        return sea_plan(config)
    if mode == "krislaget":
        return crisis_plan(config)
    if mode == "anfall":
        return attack_plan(config)
    if mode in SCRIPT_MODES:
        return script_plan(config)
    if mode not in ("varld", "riktmärke", "takt"):
        raise SystemExit(f"okänt läge {mode!r}")
    hours = config.get("timmar", 24)
    if not isinstance(hours, (int, float)) or not 0 < hours <= 96:
        raise SystemExit(f"timmar {hours!r}: 0–96")
    bots = config.get("botar", list(DEFAULT_BOTS))
    if not bots or any(b not in BOTS for b in bots):
        raise SystemExit(f"botar {bots!r}: bland {', '.join(BOTS)}")
    seeds = seeds_of(config)
    key = config.get("scenario", "karibien")
    if not re.fullmatch(r"[a-z0-9-]+", key) or (mode != "riktmärke" and key not in WORLD_KEYS):
        raise SystemExit(f"scenario {key!r}")
    phases = config.get("skede", [])
    if any(p not in EPOCH_PHASES for p in phases) or phases and mode != "takt":
        raise SystemExit(f"skede {phases!r}: bland {', '.join(EPOCH_PHASES)}, bara med takt")
    crews = config.get("medbåtar", [])
    if crews and (mode != "takt" or any(not isinstance(n, int) or not 0 <= n <= 6 for n in crews)):
        raise SystemExit(f"medbåtar {crews!r}: 0–6, bara med takt")
    args = f"timmar={hours:g} botar={','.join(bots)}" + (
        f" scenario={key}" if mode != "varld" or key != "karibien" else "") + (f" skede={','.join(phases)}" if phases else "") + (f" medbatar={','.join(map(str, crews))}" if crews else "")
    return {"script": "varld", "mode": "" if mode == "varld" else mode, "args": args,
            "seeds": json.dumps(seeds), "seeds_csv": ",".join(map(str, seeds)),
            "timeout": str(job_timeout(hours * max(1, len(phases)) * (1 + sum(1 + n / 2 for n in crews))))}


# --- lokalt ---

def git(*args: str, env: dict | None = None, input: str | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, env=env, input=input, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def say(text: str) -> None:
    """Till stderr; en stängd terminal (SIGHUP) får inte stoppa städningen."""
    try:
        print(text, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"gh {' '.join(args)}: {r.stderr.strip()}")
    return r


def split_untracked(paths: list[str]) -> tuple[list[str], list[str]]:
    """De ospårade filerna som kommer med i commiten och de som inte gör det (utanför spelets kataloger, fel slag,
    liknar en hemlighet, eller ett inbäddat git-repo, som `ls-files` visar som en katalog med `/` sist)."""
    take, leave = [], []
    for p in paths:
        ok = (p.startswith(UNTRACKED_DIRS) and not p.endswith("/") and p.lower().endswith(UNTRACKED_SUFFIXES)
              and not SECRET.search(p))
        (take if ok else leave).append(p)
    return take, leave


def snapshot(config: dict | None, message: str, workflow: str = WORKFLOW) -> str:
    """En commit av arbetsträdet som det är, med `.matning.json` (om `config` ges), på HEAD. Grenen, indexet och stashen rörs inte.
    Ospårade filer bara efter `split_untracked`; de som lämnas utanför nämns."""
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = Path(git("rev-parse", "--path-format=absolute", "--git-path", "index"))
        if real.exists():
            shutil.copyfile(real, index)            # statcachen: add går fortare
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        if not real.exists():
            git("read-tree", "HEAD", env=env)
        git("add", "-u", env=env)                    # spårade filer och det som står i indexet
        untracked = [p for p in git("ls-files", "-z", "--others", "--exclude-standard").split("\0") if p]
        take, leave = split_untracked(untracked)
        if take:
            git("add", "--", *take, env=env)
            say(f"  nya filer med: {', '.join(take)}")
        if leave:
            say(f"  ospårat, inte med (git add för att ta med): {', '.join(leave)}")
        if config is not None:
            blob = git("hash-object", "-w", "--stdin", input=json.dumps(config, ensure_ascii=False, indent=1) + "\n")
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{CONFIG}", env=env)
        tree = git("write-tree", env=env)
    if subprocess.run(["git", "cat-file", "-e", f"{tree}:{workflow}"], cwd=ROOT).returncode:
        raise SystemExit(f"{workflow} finns inte i arbetsträdet")
    return git("commit-tree", tree, "-p", "HEAD", "-m", message)


def check_gh(workflow: str = "matning.yml") -> None:
    """Före pushen: `gh` finns, är inloggat och når flödet. Annars blev körningen kvar i Actions utan någon som hämtar
    eller stoppar den."""
    try:
        r = gh("run", "list", "--workflow", workflow, "--limit", "1", "--json", "databaseId", check=False)
    except FileNotFoundError:
        raise SystemExit("gh finns inte (brew install gh, gh auth login)") from None
    if r.returncode:
        raise SystemExit(f"gh når inte {workflow} (gh auth login?): {r.stderr.strip()}")


def find_run(branch: str, sha: str, wait_s: int = 300, poll_s: float = 5, max_errors: int = 3,
             workflow: str = "matning.yml") -> dict:
    """Körningen för just den commiten (den syns efter några sekunder). Svarar `gh` med fel flera gånger i rad
    slutar den med felet i stället för att vänta tyst."""
    end = time.monotonic() + wait_s
    errors = 0
    while time.monotonic() < end:
        r = gh("run", "list", "--workflow", workflow, "--branch", branch, "--limit", "20",
               "--json", "databaseId,headSha,url", check=False)
        if r.returncode == 0:
            errors = 0
            for run in json.loads(r.stdout or "[]"):
                if run["headSha"] == sha:
                    return run
        else:
            errors += 1
            if errors >= max_errors:
                raise SystemExit(f"gh run list: {r.stderr.strip()}")
        time.sleep(poll_s)
    raise SystemExit(f"ingen körning av {workflow} för {sha[:9]} på {branch} efter {wait_s} s")


def watch(run_id: int) -> int:
    return subprocess.run(["gh", "run", "watch", str(run_id), "--exit-status", "--compact", "--interval", "20"],
                          cwd=ROOT, stdout=sys.stderr, stderr=sys.stderr).returncode


def failed_jobs(run_id: int) -> list[str]:
    r = gh("run", "view", str(run_id), "--json", "jobs", check=False)
    if r.returncode:
        return []
    return [f"{j['name']}: {j['conclusion']}" for j in json.loads(r.stdout)["jobs"]
            if j.get("conclusion") not in ("success", "skipped", None)]


def conclusion(run_id: int, tries: int = 90, poll_s: float = 20) -> str:
    """Körningens utfall ur GitHub, med omförsök: väntar medan den går och tål tillfälliga fel (502)."""
    for _ in range(tries):
        r = gh("run", "view", str(run_id), "--json", "status,conclusion", check=False)
        if r.returncode == 0:
            d = json.loads(r.stdout)
            if d.get("status") == "completed":
                return d.get("conclusion") or ""
        time.sleep(poll_s)
    return ""


def succeeded(run_id: int) -> bool:
    """Väntar ut körningen. `gh run watch` svarar fel också när GitHub ger 502 medan jobben går (2026-12-20: körningen var
    grön, skriptet sa misslyckat): fråga då efter körningens eget utfall."""
    return watch(run_id) == 0 or conclusion(run_id) == "success"


def fetch_report(run_id: int | None, branch: str, sha: str | None, out: Path) -> bool:
    """Rapporten till `out`: ur commiten på grenen (`ci_rapport.fetch`), annars ur artefakten `rapport`."""
    if out.exists():
        shutil.rmtree(out)
    if ci_rapport.fetch(ROOT, branch, sha, out):
        return True
    if run_id is None:
        return False
    out.mkdir(parents=True, exist_ok=True)
    d = gh("run", "download", str(run_id), "--name", "rapport", "--dir", str(out), check=False)
    if d.returncode:
        say(f"  ingen rapport på grenen, och artefakten gick inte att hämta: {d.stderr.strip()[:200]}\n"
            f"  den står i loggen: gh run view {run_id} --log")
    return not d.returncode


STOP_SIGNALS = tuple(getattr(signal, n) for n in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, n))


class FirstInterrupt:
    """Ctrl-C bara en gång: terminalen skickar SIGINT både till `uv run` och till python, och uv skickar den vidare,
    så python får två. Den andra fick avbryta `gh run cancel` (körningen fortsatte i Actions). Samma hanterare för
    SIGTERM och SIGHUP (kill, terminalen stängd), som annars avslutar python utan `finally`: grenen blev kvar."""

    def __init__(self) -> None:
        self.hit = False

    def __call__(self, signum, frame) -> None:
        if not self.hit:
            self.hit = True
            raise KeyboardInterrupt


def to_config(argv: list[str]) -> tuple[dict, str | None]:
    """Argumenten som `varld.py` (läge, timmar, botar, frön, scenario) till `.matning.json`, och namnet."""
    sys.path.insert(0, str(ROOT / "kalibrering"))
    from varld import parse_args, parse_seeds
    name = None
    rest = []
    for x in argv:
        if x.startswith("namn="):
            name = x[len("namn="):]
        else:
            rest.append(x)
    if rest[:1] == ["passet"]:
        o = dict(x.split("=", 1) for x in rest[1:])
        if set(o) - {*PASS_ARGS, "frön"}:
            raise SystemExit(f"passet: {', '.join(PASS_ARGS)}, frön och namn=")
        return {"läge": "passet", **{k: o[k].split(",") for k in PASS_ARGS if k in o},
                "frön": parse_seeds(o.get("frön", "1-16"))}, name
    if rest[:1] == ["sändningar"]:
        o = dict(x.split("=", 1) for x in rest[1:])
        if set(o) - {*SENDING_ARGS, "frön", "timmar"}:
            raise SystemExit(f"sändningar: {', '.join(SENDING_ARGS)}, frön, timmar och namn=")
        return {"läge": "sändningar", **{k: o[k].split(",") for k in SENDING_ARGS if k in o},
                "timmar": float(o.get("timmar", 8)), "frön": parse_seeds(o.get("frön", "1-24"))}, name
    if rest[:1] == ["haven"]:
        o = dict(x.split("=", 1) for x in rest[1:] if "=" in x)
        parts = o.pop("delar", None)
        if "mot" in o:                      # runnern har bara den översta commiten, och hämtar den här med hela sitt namn
            o["mot"] = git("rev-parse", "--verify", f"{o['mot']}^{{commit}}")
        config = {"läge": "haven", "argument": o, **({"delar": int(parts)} if parts else {})}
        sea_plan(config)
        return config, name
    if rest[:1] == ["anfall"]:
        o = dict(x.split("=", 1) for x in rest[1:] if "=" in x)
        parts = int(o.pop("delar", 10))
        if "frön" in o:                     # `frön` är matrisens i jobbet
            o["anfall"] = o.pop("frön")
        if "mot" in o:
            o["mot"] = git("rev-parse", "--verify", f"{o['mot']}^{{commit}}")
        config = {"läge": "anfall", "argument": o, "delar": parts}
        attack_plan(config)
        return config, name
    if rest[:1] == ["krislaget"]:
        o = dict(x.split("=", 1) for x in rest[1:])
        if set(o) - {*CRISIS_ARGS, "timmar", "kaptener", "medbatar", "frön"}:
            raise SystemExit(f"krislaget: {', '.join(CRISIS_ARGS)}, timmar, kaptener, medbatar, frön och namn=")
        return {"läge": "krislaget", **{k: o[k].split(",") for k in CRISIS_ARGS if k in o}, "timmar": float(o.get("timmar", "8")), "kaptener": int(o.get("kaptener", "6")),
                "medbatar": int(o.get("medbatar", "0")), "frön": parse_seeds(o.get("frön", "1-8"))}, name
    if rest[:1] and rest[0] in SCRIPT_MODES:
        o = dict(x.split("=", 1) for x in rest[1:])
        seeds = parse_seeds(o.pop("frön", "1-16"))
        return {"läge": rest[0], "argument": o, "frön": seeds}, name
    if rest[:1] == ["kontroll"]:
        o = dict(x.split("=", 1) for x in rest[1:])
        if set(o) - {"scenarier", "frön", "delar"} or not all(o.get(k, "1").isdigit() for k in ("frön", "delar")):
            raise SystemExit("kontroll: scenarier=…, frön=<antal>, delar=<antal jobb> och namn=")
        return {"läge": "kontroll", "scenarier": o["scenarier"].split(",") if "scenarier" in o else [],
                "antal": int(o["frön"]) if "frön" in o else None, **({"delar": int(o["delar"])} if "delar" in o else {})}, name
    a = parse_args(rest)
    if a["mode"] == "ihop" or a["out"] or a["files"]:
        raise SystemExit("matning_ci: läge, timmar, botar, frön, scenario och namn= (inte ihop eller --ut)")
    if len(a["seeds"]) > MAX_SEEDS:
        raise SystemExit(f"högst {MAX_SEEDS} frön")
    config = {"läge": a["mode"], "timmar": a["hours"], "botar": a["bots"], "frön": a["seeds"], "scenario": a["key"]}
    if a["mode"] == "takt":
        config["skede"] = a["phases"]
        if a["crews"] != [None]:
            config["medbåtar"] = a["crews"]
    return config, name


def to_base(config: dict, name: str, out: Path) -> None:
    """Havens spel till mätdatabasen (`databas.py`); ett fel där säger till och fäller inget. De andra lägena har andra rader."""
    if config.get("läge") == "haven" and (out / "alla.json").exists():
        a, tools = config.get("argument", {}), config.get("version", "")
        databas.spara(out / "alla.json", commit=a.get("mot") or tools, regler=tools, plats="linux", läge=a.get("läge", "snabbt"),
                      timmar=a.get("timmar"), körning=name)


def measure(argv: list[str]) -> int:
    t0 = time.monotonic()
    keep = "behåll=1" in argv
    config, name = to_config([x for x in argv if x != "behåll=1"])
    plan(config)                                     # samma prövning som i Actions, före pushen
    if name is not None and not NAME.match(name):
        raise SystemExit(f"namn {name!r}: bokstäver, siffror, . _ -")
    check_gh()                                       # före commiten och pushen
    desc = " ".join(f"{k}={v if not isinstance(v, list) else ','.join(map(str, v))}" for k, v in config.items())
    if config["läge"] == "haven":
        config["version"] = databas.version()        # också för `hämta`
    sha = snapshot(config, f"mätning: {desc}")
    name = name or f"{time.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    branch = f"matning/{name}"
    out = ROOT / ".matning" / name
    say(f"mäter {desc}\n  commit {sha[:9]} (arbetsträdet på {git('rev-parse', '--short', 'HEAD')}), gren {branch}")
    run_id = None
    status = 1
    pushed = False
    old = {sig: signal.getsignal(sig) for sig in STOP_SIGNALS}
    handler = FirstInterrupt()
    for sig in STOP_SIGNALS:
        signal.signal(sig, handler)
    try:
        git("push", "--quiet", "origin", f"{sha}:refs/heads/{branch}")
        pushed = True
        run = find_run(branch, sha)
        run_id = run["databaseId"]
        say(f"  körningen {run['url']}")
        status = 0 if succeeded(run_id) else 1
        if status:
            for j in failed_jobs(run_id):
                say(f"  misslyckat: {j}")
        rapport = out / "rapport.txt"
        if not fetch_report(run_id, branch, sha, out) or not rapport.exists():
            status = 1
        else:
            sys.stdout.write(rapport.read_text())
            missing = out / "saknas.txt"
            if missing.exists() and missing.read_text().strip():
                say(missing.read_text().strip())
            say(f"\n  sparad i {out.relative_to(ROOT)}/ (rapport.txt, alla.json)")
            to_base(config, name, out)
    except (KeyboardInterrupt, SystemExit) as e:
        handler.hit = True                         # nästa signal får inte avbryta städningen
        interrupted = isinstance(e, KeyboardInterrupt)
        if not interrupted:
            say(f"  {e}")
        if run_id is None and pushed:              # körningen kan ha startat utan att synas än
            try:
                run_id = find_run(branch, sha, wait_s=30)["databaseId"]
            except (SystemExit, OSError):
                pass
        if run_id is not None:
            gh("run", "cancel", str(run_id), check=False)
            say("  avbruten: körningen stoppad")
        elif pushed:
            say(f"  körningen för {sha[:9]} hittades inte: se efter i Actions att den inte går")
        status = 130 if interrupted else 1
    finally:
        handler.hit = True
        if pushed and keep:
            say(f"  grenen {branch} ligger kvar (hämta {name})")
        elif pushed:
            r = subprocess.run(["git", "push", "--quiet", "origin", "--delete", branch], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode:
                say(f"  grenen {branch} kunde inte tas bort: {r.stderr.strip()}")
        for sig, h in old.items():
            signal.signal(sig, h)
        s = int(time.monotonic() - t0)
        say(f"  tog {s // 60} min {s % 60} s{'' if status == 0 else ' (misslyckades)'}")
    return status


def main(argv: list[str]) -> int:
    if argv and argv[0] == "plan":
        p = plan(json.loads(Path(argv[1] if len(argv) > 1 else CONFIG).read_text()))
        for k, v in p.items():
            print(f"{k}={v}")
        return 0
    if argv[:1] == ["hämta"] and len(argv) == 2 and NAME.match(argv[1]):
        out = ROOT / ".matning" / argv[1]
        if not fetch_report(None, f"matning/{argv[1]}", None, out):
            raise SystemExit(f"ingen rapport på matning/{argv[1]} (än)")
        print((out / "rapport.txt").read_text())
        to_base(json.loads(databas.git("show", f"FETCH_HEAD:{CONFIG}") or "{}"), argv[1], out)
        return 0
    return measure(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
