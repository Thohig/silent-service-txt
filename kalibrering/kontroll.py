"""Kalibreringskontroll: kör passiva boten och ja-boten över alla scenarier och jämför med
baslinjen (`kalibrering/baslinje.json`).

Det är siffrorna under Kalibrering i CLAUDE.md som oftast glider: hur ofta passiv kapten och
ja-boten når varje utfall, och på hur lång tid. Kontrollen säger vad som flyttat sig sedan
baslinjen sparades. De särskilda botarna (salva, grind, sprint …) körs fortfarande för hand.

Användning (från repots rot; ~30 min på 4 kärnor för alla scenarier och 8 frön):
    uv run python kalibrering/kontroll.py                 # jämför med baslinjen
    uv run python kalibrering/kontroll.py --spara         # skriv en ny baslinje
    uv run python kalibrering/kontroll.py --bara kuba,konvoj-kort --frön 4
    uv run python kalibrering/kontroll.py --par 4        # högst fyra processer (annars en per kärna)
    uv run python kalibrering/kontroll.py delar=6 frö=2 --ut del-2.json          # del 2 av 6: bara spelen, inget omdöme
    uv run python kalibrering/kontroll.py ihop del-*.json delar=6                # delarna ihop: samma rapport som hela

Delarna är jobben i Actions (`matning_ci.py kontroll`). Spelen delas efter väntad längd (`parts`, ur baslinjen); saknas ett spel
eller finns ett två gånger säger `ihop` det och ger inget omdöme (felkod 2).

Frön 0 … n−1, n = 8 eller FLER_FRÖN för scenarier där slumpen avgör (`--frön n` för alla). Ett
utfall räknas som flyttat när andelen skiljer med minst FLYTT_N av 8, tiden när medianen
ändrats mer än FLYTT_TID (andel). Baslinjen sparar också utfallet per frö (frön 0 … n−1): när något
flyttat listas fröna som bytt utfall, med kommandot för `skillnad.py` (första skillnaden mot
baslinjens commit). Avslutar med 1 om något flyttat.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import random
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import SCENARIOS, build_scenario

BASLINJE = _Path(__file__).with_name("baslinje.json")
MAX_H = 15                 # längsta speltid (krig 14 h, clyde 10 h, sundet 7 h)
JA_EFTER_S = 20            # ja-boten svarar så här länge efter förslaget
FLYTT_N = 2               # av 8 frön (räknas som andel vid andra antal)
FLYTT_TID = 0.25
# scenarier där ja-botens utfall avgörs av vilken väg den råkar ta: fler frön, så att en verklig
# effekt skiljs från brus (Clyde: 3 eller 4 av 16 klara beroende på nästan vilken ändring som helst)
FLER_FRÖN = {"clyde": 16, "clyde-in": 16, "konvoj": 16, "konvoj-kort": 16, "krig-kort": 16}
# världspatrullen (M3): två dygn utan slut inom MAX_H, så utfallet är nästan alltid "pågår"; den mäts med
# `varld.py` (beredskapen, uppgifterna) och står inte i baslinjen; provturen (7.6) har inga fiender och provas i `tests/test_hamnen.py`
UTAN = {"karibien", "provtur"}


def games(keys: list[str], n: int | None) -> list[tuple[str, str, int]]:
    """Alla spel i kontrollen: (scenario, bot, frö)."""
    return [(k, bot, s) for k in keys for bot in ("passiv", "ja")
            for s in range(n if n is not None else FLER_FRÖN.get(k, 8))]


def expected_min(job: tuple[str, str, int], base: dict) -> float:
    """Spelets väntade längd i spelminuter ur baslinjen: medianen för det utfall fröet gav; ett okänt spel räknas som långt."""
    key, bot, seed = job
    r = base.get(key, {}).get(bot, {})
    minutes = r.get("minuter") or {}
    out = (r.get("frön") or {}).get(str(seed))
    return minutes.get(out) or max(minutes.values(), default=MAX_H * 60)


def parts(jobs: list[tuple[str, str, int]], n: int, base: dict) -> list[list[tuple[str, str, int]]]:
    """Spelen på `n` lika långa delar: det längsta först, alltid till den del som har minst. Samma delning på alla maskiner."""
    out: list[list] = [[] for _ in range(n)]
    load = [0.0] * n
    for job in sorted(jobs, key=lambda j: (-expected_min(j, base), j)):
        i = min(range(n), key=lambda i: (load[i], i))
        out[i].append(job)
        load[i] += expected_min(job, base)
    return out


def run(args) -> tuple[str, str, int, str, int]:
    key, bot, seed = args
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    due: list[int] = []
    if bot == "ja":
        g.bus.subscribe(ReportDelivered,
                        lambda e: due.append(g.now + JA_EFTER_S) if e.report.kind == "suggest"
                        else None)
    for _ in range(MAX_H * 3600):
        if g.over:
            break
        g.tick()
        if due and g.now >= due[0]:
            due.pop(0)
            if g.active_suggestion():
                g.command("ja")
    out = (g.world.outcome or {}).get("outcome") or "pågår"
    return key, bot, seed, out, g.now // 60


def _commit() -> str:
    """HEAD:s korta hash; med ändringar som inte är committade står det efter ("+ändrad")."""
    import subprocess
    root = _Path(__file__).resolve().parents[1]
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True,
                         text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "sim"], cwd=root, capture_output=True,
                           text=True).stdout.strip()
    return sha + ("+ändrad" if dirty else "")


def summarize(rows) -> dict:
    """{scenario: {bot: {"utfall": {utfall: antal}, "minuter": {utfall: median},
    "frön": {frö: utfall}}}}"""
    res: dict = {}
    for key, bot, seed, out, minutes in rows:
        r = res.setdefault(key, {}).setdefault(bot, {"utfall": {}, "_t": {}, "frön": {}})
        r["utfall"][out] = r["utfall"].get(out, 0) + 1
        r["_t"].setdefault(out, []).append(minutes)
        r["frön"][str(seed)] = out
    for bots in res.values():
        for r in bots.values():
            r["minuter"] = {o: round(statistics.median(ts)) for o, ts in sorted(r.pop("_t").items())}
            r["utfall"] = dict(sorted(r["utfall"].items()))
            r["frön"] = dict(sorted(r["frön"].items(), key=lambda kv: int(kv[0])))
    return res


def compare(old: dict, new: dict) -> list[str]:
    moved = []
    for key, bots in new.items():
        for bot, r in bots.items():
            o = old.get(key, {}).get(bot)
            if o is None:
                moved.append(f"{key} {bot}: ny (ingen baslinje)")
                continue
            na, nb = sum(o["utfall"].values()) or 1, sum(r["utfall"].values()) or 1
            for out in sorted(set(o["utfall"]) | set(r["utfall"])):
                a, b = o["utfall"].get(out, 0), r["utfall"].get(out, 0)
                if abs(a / na - b / nb) * 8 >= FLYTT_N:
                    moved.append(f"{key} {bot}: {out} {a} av {na} ⇒ {b} av {nb}" if na != nb
                                 else f"{key} {bot}: {out} {a} ⇒ {b}")
                ta, tb = o["minuter"].get(out), r["minuter"].get(out)
                if ta and tb and abs(tb - ta) > FLYTT_TID * ta:
                    moved.append(f"{key} {bot}: {out} median {ta} ⇒ {tb} min")
            # vilka frön som bytt utfall (baslinjer sparade före 2026-11-23 har inga frön)
            old_seeds = o.get("frön") or {}
            changed = [(s_, old_seeds[s_], out) for s_, out in r.get("frön", {}).items()
                       if s_ in old_seeds and old_seeds[s_] != out]
            if changed and any(m.startswith(f"{key} {bot}:") for m in moved):
                moved.append(f"  frön som bytt: " + ", ".join(f"{s_} {a} ⇒ {b}" for s_, a, b in changed))
                moved.append(f"  första skillnaden: uv run python kalibrering/skillnad.py {key} "
                             f"{changed[0][0]} --bot {bot} --mot <commit för baslinjen>")
    return moved


def merge(files: list[str], jobs: list[tuple[str, str, int]]) -> tuple[list, list[str]]:
    """Delarnas rader i spelens ordning, och vad som är fel: spel som saknas, är dubbla eller inte hör dit."""
    seen: dict[tuple, list] = {}
    wrong = []
    for f in files:
        for row in json.loads(_Path(f).read_text())["rader"]:
            job = tuple(row[:3])
            if job in seen:
                wrong.append(f"dubbelt: {job}")
            seen[job] = row
    wrong += [f"hör inte dit: {j}" for j in seen if j not in set(jobs)]
    missing = [j for j in jobs if j not in seen]
    if missing:
        wrong.append(f"{len(missing)} av {len(jobs)} spel saknas, det första {missing[0]}")
    return [seen[j] for j in jobs if j in seen], wrong


def main() -> int:
    argv = sys.argv[1:]
    given = dict(a.split("=", 1) for a in argv if re.fullmatch(r"(delar|frö|frön)=[\d,]+", a))   # Actions (`matning.yml`)
    out = _Path(argv[argv.index("--ut") + 1]) if "--ut" in argv else None
    keys = [k for k in SCENARIOS if k not in UTAN]
    if "--bara" in argv:
        keys = argv[argv.index("--bara") + 1].split(",")
    n = int(argv[argv.index("--frön") + 1]) if "--frön" in argv else None
    t0 = time.time()
    base = json.loads(BASLINJE.read_text()) if BASLINJE.exists() else {}
    jobs = games(keys, n)
    if argv[:1] == ["ihop"]:
        files = [a for i, a in enumerate(argv[1:], 1) if a.endswith(".json") and argv[i - 1] != "--ut"]
        rows, wrong = merge(files, jobs)
        times = [json.loads(_Path(f).read_text())["sekunder"] for f in files]
        if out:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"rader": rows, "sekunder": times}, ensure_ascii=False))
        if wrong:
            print("inget omdöme:", *wrong[:20], sep="\n  ", file=sys.stderr)
            return 2
        print(f"{len(files)} delar, {min(times):.0f}–{max(times):.0f} s var")
    else:
        part = "delar" in given
        if part:
            jobs = parts(jobs, int(given["delar"]), base)[int(given["frö"]) - 1]
        todo = sorted(jobs, key=lambda j: -expected_min(j, base))      # de långa först, så att kärnorna fylls
        with ProcessPoolExecutor(int(argv[argv.index("--par") + 1]) if "--par" in argv else None) as ex:
            done = {r[:3]: r for r in ex.map(run, todo, chunksize=1)}
        rows = [done[j] for j in jobs]
        if part:
            if out is None:
                raise SystemExit("en del behöver --ut <fil>")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"rader": rows, "sekunder": time.time() - t0}, ensure_ascii=False))
            print(f"del {given['frö']} av {given['delar']}: {len(rows)} spel, {time.time() - t0:.0f} s")
            return 0
    new = summarize(rows)
    for key, bots in new.items():
        for bot, r in bots.items():
            print(f"{key:12s} {bot:6s} {r['utfall']}  median min {r['minuter']}")
    print(f"{time.time() - t0:.0f} s")
    if "--spara" in argv:
        old = base
        if old:                              # vad som flyttat mot den gamla, innan den skrivs över
            moved = [m.replace("<commit för baslinjen>", old.get("_commit", "<commit för baslinjen>"))
                     for m in compare(old, new)]
            print("\n".join(["flyttat mot förra baslinjen:", *moved]) if moved else "som förra baslinjen")
        old.update(new)
        old["_commit"] = _commit()          # vilken kod baslinjen kommer från (skillnad.py --mot)
        BASLINJE.write_text(json.dumps(old, indent=1, ensure_ascii=False) + "\n")
        print("sparad:", BASLINJE)
        return 0
    if not BASLINJE.exists():
        print("ingen baslinje: kör med --spara först")
        return 1
    moved = [m.replace("<commit för baslinjen>", base.get("_commit", "<commit för baslinjen>"))
             for m in compare(base, new)]
    print("\n".join(["flyttat:", *moved]) if moved else "som baslinjen")
    return 1 if moved else 0


if __name__ == "__main__":
    raise SystemExit(main())
