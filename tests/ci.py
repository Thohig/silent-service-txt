"""Testerna i GitHub Actions i stället för på Macen (beslutat 2026-12-19: "så mycket som möjligt").

    uv run python tests/ci.py [namn=…] [hela=1] [bilder=1] [behåll=1]    # bara det som ändrats sedan det var grönt
    uv run python tests/ci.py fallna=<körning> [namn=…]                  # bara det som inte var grönt i den körningen
    uv run python tests/ci.py alla=1 [bilder=1] [namn=…]                 # utläggningens slutprov: allt, går före de andra

Gör en commit av arbetsträdet som det är (som `kalibrering/matning_ci.py`: grenen, indexet och stashen rörs inte;
av ospårade filer bara spelets slag i spelets kataloger), pushar den till en gren `test/<namn>`, startar
`tester.yml` på den (`workflow_dispatch`: testerna med `--slow`, klienten och e2e), väntar, skriver
vilka jobb och tester som föll och slutet av deras logg, och tar bort grenen (`behåll=1`: den ligger kvar). Det fallna
kommer som en commit på grenen (jobbet `rapport`, `kalibrering/ci_rapport.py`), så att också en molnsession når det. Pages publicerar bara efter tester på main, så
en `test/*`-gren når aldrig webben. Ctrl-C, SIGTERM och SIGHUP stoppar körningen och tar bort grenen.

**Först det som går på några sekunder** (ST3, `tests/forkontroll.py`): odefinierade namn och ändringsloggens test, och med `alla=1` att ingen
post väntar på att byggas in. Faller något stannar den innan något pushats.

**Bara det som behövs** (TK3, `tests/urval.py`): ett test vars kod, data och beroenden är oförändrade sedan det var grönt i en
tidigare körning hoppas över, och listan över vad och mot vilken commit skrivs alltid ut. `hela=1` kör allt. Med `alla=1`, vid
push till main och på natten hoppas aldrig något över. `fallna=` är ingen hel svit, och det står i utfallet.

**Samma gren igen avbryter den gamla körningen:** utan `namn=` heter `test/`-grenen som din gren och fyra tecken som är arbetsträdets egna
(`arbetstradet`), så att två sessioner på samma gren inte avbryter varandra.

**Utläggningen går först:** pågår en push till main eller ett slutprov (`alla=1`) väntar den här med att starta, och har den redan
startat medan utläggningens jobb står kvar i kö (samma jobb i två varv) avbryts den och börjar om efteråt.

Proven per uppdrag i workern (@uppdrag, web/client/e2e/uppdrag.spec.ts) går här bara i Chromium; Firefox och WebKit
kör resten av e2e. `alla=1`: uppdragen i alla tre webbläsarna, som vid push till main och på natten.

Flera grenar i en svit: `tests/ko.py`.

`bilder=1`: också bildjämförelsen av klienten (jobbet `bilder`, web/client/bilder/, steg V4), som bara går där;
rapporten och bilderna hämtas till `web/client/bilder-ci/`, och de som flyttat eller saknades i repot läggs i `nya/` där.

Fingeravtrycket körs inte här: Linux och Mac skiljer i sista decimalen, så det jämförs lokalt
(`tests/valj.py` eller `kalibrering/fingeravtryck.py`). Svarar 0 när allt gick igenom.
"""
from __future__ import annotations

import json
import re
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kalibrering"))
import matning_ci as m  # noqa: E402

sys.path.insert(0, str(ROOT / "tests"))
import forkontroll  # noqa: E402

WORKFLOW_FILE = ".github/workflows/tester.yml"
WORKFLOW = "tester.yml"


def failed_log(run_id: int, lines: int = 60) -> str:
    r = m.ci_rapport.gh_log("run", "view", str(run_id), "--log-failed", cwd=ROOT)
    if r.returncode and not r.stdout:
        return f"loggen kunde inte hämtas: {(r.stderr or '').strip()[:300]}"
    return "\n".join(r.stdout.splitlines()[-lines:])


BILDER_CI = ROOT / "web" / "client" / "bilder-ci"
REFERENS = ROOT / "web" / "client" / "bilder" / "referens" / "linux"


def fetch_images(run_id: int) -> None:
    """Bildjämförelsens rapport och bilder ur körningen till `web/client/bilder-ci/` (gitignorerad). De som flyttat (Playwrights
    `*-actual.png`) och de som saknas i repot läggs i `nya/` med referensens namn."""
    import shutil
    shutil.rmtree(BILDER_CI, ignore_errors=True)
    r = m.gh("run", "download", str(run_id), "-n", "bilder", "-D", str(BILDER_CI), check=False)
    if r.returncode:
        m.say(f"  bildjämförelsens rapport kunde inte hämtas: {r.stderr.strip()}")
        return
    m.say(f"  bildjämförelsen: rapporten {BILDER_CI / 'bilder-rapport' / 'index.html'}"
          f" (npx playwright show-report bilder-ci/bilder-rapport i web/client)")
    new = {p.name: p for p in (BILDER_CI / "bilder" / "referens" / "linux").glob("*.png") if not (REFERENS / p.name).exists()}
    new.update({p.name.replace("-actual.png", ".png"): p for p in (BILDER_CI / "bilder-resultat").rglob("*-actual.png")})
    if new:
        (BILDER_CI / "nya").mkdir()
        for name, p in new.items():
            shutil.copyfile(p, BILDER_CI / "nya" / name)
        m.say(f"  {len(new)} bilder har flyttat eller saknas i repot ({', '.join(sorted(new))}): se igenom dem i {BILDER_CI / 'nya'},"
              " och kopiera de godkända till web/client/bilder/referens/linux/")


# --- körningarna i Actions (också för tests/ko.py) ---

REPO_API = "repos/{owner}/{repo}"               # gh fyller i dem ur kopians origin
IGANG = ("queued", "in_progress", "waiting", "pending", "requested")
POLL_S = 30


def api(vag: str, *flaggor: str) -> dict | None:
    """Svaret från GitHub, None vid ett fel (det prövas igen vid nästa varv)."""
    r = m.gh("api", f"{REPO_API}/{vag}", *flaggor, check=False)
    try:
        return json.loads(r.stdout or "{}") if r.returncode == 0 else None
    except ValueError:
        return None


def ar_utlaggning(k: dict) -> bool:
    """En push till main (och publiceringen efter den) eller ett slutprov (`run-name` i tester.yml)."""
    return (k["name"] in ("tester", "pages") or k.get("path", "").endswith(("/tester.yml", "/pages.yml"))) and (
        k["head_branch"] == "main" and k["event"] in ("push", "workflow_run")
        or k["event"] == "workflow_dispatch" and k["display_title"].startswith("slutprov "))


def utlaggningar() -> list[dict]:
    """Utläggningens körningar som pågår eller väntar. Svarar GitHub inte räknas det som ingen: då väntar ingen för alltid."""
    ut = {}
    for status in ("queued", "in_progress"):
        for k in (api(f"actions/runs?status={status}&per_page=100") or {}).get("workflow_runs", []):
            if ar_utlaggning(k):
                ut[k["id"]] = k
    return list(ut.values())


def koade_jobb(k: dict) -> set:
    """Körningens jobb som står i kö, eller körningen själv om den inte har några än."""
    jobb = (api(f"actions/runs/{k['id']}/jobs?per_page=100") or {}).get("jobs", [])
    return {j["id"] for j in jobb if j["status"] == "queued"} or ({f"körningen {k['id']}"} if k["status"] == "queued" else set())


def vanta_pa_utlaggningen(slag=lambda: None) -> None:
    sagt = False
    while u := utlaggningar():
        if not sagt:
            m.say(f"  utläggningen går först, väntar på {u[0]['html_url']}")
            sagt = True
        slag()
        time.sleep(POLL_S)


def starta(sha: str, branch: str, flaggor: dict[str, str]) -> int:
    """Pusha `sha` till `branch` (också över en äldre körning av samma gren, som Actions då avbryter) och starta sviten."""
    if not branch.startswith("test/") or branch == "test/ko":
        raise SystemExit(f"{branch}: bara test/-grenar, och aldrig köns egen")
    forra = {k["id"] for k in (api(f"actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=100") or {}).get("workflow_runs", [])}
    m.git("push", "--quiet", "--force", "origin", f"{sha}:refs/heads/{branch}")
    r = m.gh("workflow", "run", WORKFLOW, "--ref", branch, *(x for k, v in flaggor.items() for x in ("-f", f"{k}={v}")), check=False)
    if r.returncode:
        raise SystemExit(f"gh workflow run: {r.stderr.strip()}")
    for _ in range(60):
        for k in (api(f"actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=100") or {}).get("workflow_runs", []):
            if k["id"] not in forra and k["head_branch"] == branch:
                m.say(f"  körningen {k['html_url']}")
                return k["id"]
        time.sleep(5)
    raise SystemExit(f"ingen körning av {WORKFLOW} för {sha[:9]} på {branch} efter 5 min")


def utfall(korning: int, slag=lambda: None) -> str:
    """Väntar ut körningen: dess utfall. `slag()` anropas varje varv och kan avbryta med ett undantag."""
    while True:
        k = api(f"actions/runs/{korning}")
        if k and k["status"] == "completed":
            return k["conclusion"] or ""
        slag()
        time.sleep(POLL_S)


def stoppa(korning: int) -> None:
    m.gh("run", "cancel", str(korning), check=False)
    for _ in range(20):                         # tills den verkligen slutat: annars delar den grenen med nästa
        if (api(f"actions/runs/{korning}") or {}).get("status") == "completed":
            return
        time.sleep(6)


class Vik(Exception):
    """Utläggningen står i kö: den här körningen lämnar platsen."""


def vik_vid_ko(forra: set) -> None:
    """Viker när samma jobb står i kö också i nästa varv (`POLL_S`): några sekunder i kö har varje jobb. `forra`: de som stod där förra varvet."""
    nu = set().union(*(koade_jobb(k) for k in utlaggningar()))
    if nu & forra:
        raise Vik
    forra.clear()
    forra.update(nu)


def kor(sha: str, branch: str, flaggor: dict[str, str], *, startad=lambda korning: None, slag=lambda: None, korning: int | None = None,
        forst: bool = False) -> tuple[int, str]:
    """En svit från början till slut: (körningen, utfallet). Viker för utläggningen (utom `forst`) och börjar om efteråt."""
    while True:
        if korning is None:
            if not forst:
                vanta_pa_utlaggningen(slag)
            korning = starta(sha, branch, flaggor)
        startad(korning)
        i_ko: set = set()

        def varv() -> None:
            slag()
            if not forst:
                vik_vid_ko(i_ko)
        try:
            return korning, utfall(korning, varv)
        except Vik:
            m.say("  utläggningen står i kö: avbryter och börjar om efter den")
            stoppa(korning)
            korning = None


def rapport(branch: str, sha: str) -> tuple[dict | None, str, str]:
    """(resultatet, vad som kördes och hoppades över, de fallna testerna) ur commiten på grenen (jobbet `rapport`)."""
    out = ROOT / ".matning" / branch.replace("/", "-")
    for f in out.glob("*"):
        f.unlink()                              # en äldre körnings rapport får aldrig läsas som den här
    namn = m.ci_rapport.fetch(ROOT, branch, sha, out)
    las = {f: (out / f).read_text(encoding="utf-8") if f in namn else "" for f in ("resultat.json", "urval.txt", "fallna.txt")}
    return json.loads(las["resultat.json"]) if las["resultat.json"] else None, las["urval.txt"], las["fallna.txt"]


def ta_bort(branch: str, sha: str) -> None:
    """Grenen bort, om den fortfarande är vår: en nyare körning av samma gren kan ha tagit över namnet."""
    topp = m.git("ls-remote", "origin", f"refs/heads/{branch}").split("\t")[0]
    if not topp:
        return
    if topp != sha:                             # rapporten ligger som en commit ovanpå
        subprocess.run(["git", "fetch", "--quiet", "--no-tags", "origin", topp], cwd=ROOT, capture_output=True)
        over = subprocess.run(["git", "rev-parse", "--quiet", "--verify", f"{topp}^"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        if over != sha:
            m.say(f"  grenen {branch} är en annan körnings nu: den ligger kvar")
            return
    r = subprocess.run(["git", "push", "--quiet", f"--force-with-lease=refs/heads/{branch}:{topp}", "origin", f":refs/heads/{branch}"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        fel = [x for x in r.stderr.strip().splitlines() if "403" in x or "rejected" in x] or r.stderr.strip().splitlines()[-1:]
        m.say(f"  grenen {branch} kunde inte tas bort och ligger kvar: {' '.join(fel)[:160]}")


KONS = re.compile(r"ko(-.*)?$", re.I)           # `test/ko` är kön (tests/ko.py) och `test/ko-…` dess sviter


def arbetstradet() -> str:
    """Fyra tecken som är arbetsträdets egna, sparade i dess git-katalog: två sessioner på samma gren avbryter inte varandra."""
    r = subprocess.run(["git", "rev-parse", "--git-path", "k114-testgren"], cwd=ROOT, capture_output=True, text=True, check=True)
    fil = ROOT / r.stdout.strip()
    if not fil.exists():
        fil.write_text(secrets.token_hex(2), encoding="utf-8")
    return fil.read_text(encoding="utf-8").strip()


def grennamn() -> str | None:
    """Din gren och arbetsträdets tecken som namn på `test/`-grenen, None utan gren."""
    r = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    namn = re.sub(r"[^A-Za-z0-9._-]+", "-", r.stdout.strip()).strip("-.")[-50:]
    if not namn:
        return None
    return f"{'gren-' if KONS.match(namn) else ''}{namn}-{arbetstradet()}"


def slutord(res: dict | None) -> str:
    """Raden när körningen är grön: aldrig "allt" när något hoppats över."""
    if res is None:
        return "Grönt i Actions. Rapporten kunde inte hämtas: vad som hoppades över står i körningens sammanfattning (jobbet bevis)."
    if res["fallna_ur"]:
        return (f"Det som inte var grönt i körningen {res['fallna_ur']} är grönt nu ({res['korda']} tester). Det är INTE hela sviten:"
                " kör tests/ci.py utan fallna= före commiten.")
    if not res["hela"]:
        return (f"Grönt: {res['korda']} tester körda, {res['hoppade']} tester och {len(res['hoppade_jobb'])} jobb hoppades över som oförändrade sedan de var gröna"
                f" (mot {', '.join(x[:9] for x in res['mot'])}).")
    return "Allt gick igenom i Actions."


def run(argv: list[str]) -> int:
    t0 = time.monotonic()
    name, keep, flaggor = None, False, {}
    for x in argv:
        if x.startswith("namn="):
            name = x[len("namn="):]
        elif x in ("bilder=1", "bilder=ja", "alla=1", "alla=ja", "hela=1", "hela=ja"):
            flaggor[x.split("=")[0]] = "true"
        elif re.fullmatch(r"fallna=\d+", x):
            flaggor["fallna"] = x.split("=")[1]
        elif x == "behåll=1":
            keep = True
        else:
            raise SystemExit(f"okänt argument {x!r} (bara namn=…, hela=1, alla=1, fallna=<körningens nummer>, bilder=1 och behåll=1)")
    if "fallna" in flaggor and {"alla", "hela"} & set(flaggor):
        raise SystemExit("fallna= kör bara en del: det går inte ihop med alla=1 eller hela=1")
    if name is not None and not m.NAME.match(name):
        raise SystemExit(f"namn {name!r}: bokstäver, siffror, . _ -")
    if name is not None and KONS.match(name):
        raise SystemExit(f"namn {name!r}: ko och ko-… är den gemensamma köns grenar (tests/ko.py), välj ett annat")
    forkontroll.fore_pushen(alla="alla" in flaggor)
    m.check_gh(WORKFLOW)
    sha = m.snapshot(None, "tester: arbetsträdet", workflow=WORKFLOW_FILE)
    name = name or grennamn() or f"{time.strftime('%Y%m%d-%H%M%S')}-{sha[:7]}"
    branch = f"test/{name}"
    m.say(f"testerna i Actions: commit {sha[:9]} (arbetsträdet på {m.git('rev-parse', '--short', 'HEAD')}), "
          f"gren {branch}")
    igang: dict = {}
    status = 1
    old = {sig: signal.getsignal(sig) for sig in m.STOP_SIGNALS}
    handler = m.FirstInterrupt()
    for sig in m.STOP_SIGNALS:
        signal.signal(sig, handler)
    try:
        run_id, slut = kor(sha, branch, flaggor, startad=lambda k: igang.update(k=k), forst="alla" in flaggor)
        igang.clear()
        res, urval, fallna = rapport(branch, sha)
        if "bilder" in flaggor:
            fetch_images(run_id)
        if urval:
            m.say(urval.rstrip())
        if slut == "success":
            status = 0
            m.say(slutord(res))
        elif slut == "cancelled":
            m.say("Avbruten i Actions, av en nyare körning av samma gren eller för hand: inget är prövat klart.")
        else:
            for j in m.failed_jobs(run_id):
                m.say(f"  misslyckat: {j}")
            m.say(fallna or failed_log(run_id))
            m.say(f"Bara det som föll, efter rättelsen: uv run python tests/ci.py fallna={run_id}")
    except (KeyboardInterrupt, SystemExit) as e:
        handler.hit = True
        interrupted = isinstance(e, KeyboardInterrupt)
        if not interrupted:
            m.say(f"  {e}")
        if not igang:                           # körningen kan ha startat utan att synas än
            for k in (api(f"actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=100") or {}).get("workflow_runs", []):
                if k["head_branch"] == branch and k["status"] in IGANG:
                    igang["k"] = k["id"]
        if igang:
            m.gh("run", "cancel", str(igang["k"]), check=False)
            m.say("  avbruten: körningen stoppad")
        status = 130 if interrupted else 1
    finally:
        handler.hit = True
        if keep:
            m.say(f"  grenen {branch} ligger kvar")
        else:
            try:
                ta_bort(branch, sha)
            except SystemExit as e:
                m.say(f"  {e}")
        for sig, h in old.items():
            signal.signal(sig, h)
        s = int(time.monotonic() - t0)
        m.say(f"  tog {s // 60} min {s % 60} s{'' if status == 0 else ' (misslyckades)'}")
    return status


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
