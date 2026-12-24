"""Vilka tester en körning i Actions kör, och beviset för att allt annat verkligen är grönt (TK1 och TK3, `tester.yml`).

    python3 tests/urval.py plan <katalog>             # jobbet plan: vad som körs, delat efter uppmätt tid
    python3 tests/urval.py bevis <katalog>            # jobbet bevis: har varje test körts, eller hoppats över med rätta?

**Planen** görs en gång per körning (`plan.json`), så att alla delar räknar med samma tider och samma lista. Tiderna kommer ur de
senaste körningarnas bevis, nattens på main alltid med; `tests/tider.json` i repot är reserven.

**Beviset** (`bevis.json`, artefakten `bevis`) säger för varje test om det var grönt och ett avtryck av allt det berodde på
(`tests/beroenden.py`). Ett test hoppas över när ett bevis från de senaste dygnen har det grönt och avtrycket är detsamma i
commiten som provas. Är beroendet oklart, testet nytt, överhoppat av pytest eller rött körs det.

**Allt körs alltid** vid push till main, på pull requests, på natten och i utläggningens slutprov (`alla`): `far_valja` säger nej,
och beviset prövar det en gång till och blir rött om något ändå hoppats över. Det blir också rött om en del inte lämnat sina
resultat, om ett insamlat test varken körts eller hoppats över, eller om ett jobb som skulle gå inte är grönt.

`FALLNA=<körning>`: bara det som inte var grönt i den körningen, på en ny commit. Det är ingen hel svit, och det står i utfallet.
"""
from __future__ import annotations

import io
import json
import math
import os
import re
import subprocess
import sys
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beroenden  # noqa: E402
import tider  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DELAR = 6                           # pytest-jobben i en hel svit
DEL_S = 4 * 300.0                   # så många testsekunder (fyra arbetare) räcker en del till när bara några körs
GILTIGT_S = 3 * 86400               # ett grönt test räknas så här länge; sedan körs det igen
SENASTE = 12                        # så många bevis läses, och nattens på main
E2E = [{"webblasare": "chromium", "del": 1}, {"webblasare": "chromium", "del": 2},
       {"webblasare": "firefox", "del": 1}, {"webblasare": "webkit", "del": 1}]
JOBB = ("klient", "sparprov")       # körs alltid: 40 s, och mot den utlagda versionen som inte står i commiten
# det e2e inte kan bero på; allt annat räknas (tests/test_bygg.py körs i ett av jobben)
UTAN_E2E = re.compile(r"^(docs/|kalibrering/|deploy/|ikon/|[^/]+\.md$|LICENSE$|tests/(?!test_bygg\.py$|conftest\.py$)|"
                      r"\.github/workflows/(?!tester\.yml$))")
HANDELSE = "workflow_dispatch"


def e2e_namn(m: dict) -> str:
    return f"e2e-{m['webblasare']}-{m['del']}"


def far_valja(handelse: str, ref: str, alla: bool) -> bool:
    """Får något hoppas över? Bara en körning som `tests/ci.py` eller `tests/ko.py` startat på en `test/`-gren, och aldrig ett slutprov."""
    return handelse == HANDELSE and ref.startswith("refs/heads/test/") and not alla


def e2e_avtryck(filer: dict[str, str]) -> str:
    return beroenden.Avtryck({f: s for f, s in filer.items() if not UTAN_E2E.match(f)}).av([beroenden.KATALOG])


# --- planen ---

def gor_plan(filer: dict[str, str], bevis: list[dict], nu: float, *, handelse: str, ref: str, alla: bool, bilder: bool,
             hela: bool, fallna: dict | None, reserv: dict[str, float]) -> dict:
    """`bevis`: nyast först. `fallna`: beviset för körningen vars fallna tester ska köras om."""
    fritt = far_valja(handelse, ref, alla)
    if fallna is not None and not fritt:
        raise SystemExit("fallna: bara på en test/-gren, aldrig vid push, på natten eller i slutprovet")
    av = beroenden.Avtryck(filer)
    e2e = e2e_avtryck(filer)
    hoppa: dict[str, dict] = {}
    klara: dict[str, dict] = {}                         # jobben som redan är gröna
    if fallna is not None:
        hoppa = {t: _bar(fallna, p) for t, p in fallna["tester"].items() if p.get("ok")}
        klara = {j: p for j, p in fallna["jobb"].items() if p.get("ok")}
    elif fritt and not hela:
        for b in bevis:
            minne: dict[int, str] = {}
            for t, p in b["tester"].items():
                if t in hoppa or not p.get("ok") or p.get("dep") is None or not 0 <= nu - p["fran"][2] < GILTIGT_S:
                    continue
                if p["dep"] not in minne:
                    minne[p["dep"]] = av.av(b["vag"][k] for k in b["dep"][p["dep"]])
                if minne[p["dep"]] == p["fa"]:
                    hoppa[t] = _bar(b, p)
            for j, p in b["jobb"].items():
                if j.startswith("e2e-") and j not in klara and p.get("ok") and p.get("fa") == e2e \
                        and 0 <= nu - p["fran"][2] < GILTIGT_S:
                    klara[j] = p
    matt = [b["tider"] for b in reversed(bevis) if b.get("tider")]
    try:
        tid = {**reserv, **(tider.merge(matt, alla=True) if matt else {})}
    except Exception as e:                              # tiderna styr bara fördelningen: de får aldrig stoppa en körning
        print(f"::warning::tiderna i bevisen går inte att räkna på, reserven tests/tider.json används: {e!r}")
        matt, tid = [], dict(reserv)
    kvar = sum(s for t, s in tid.items() if t not in hoppa)
    n = DELAR if not hoppa else min(DELAR, max(1, math.ceil(kvar / DEL_S)))
    return {"handelse": handelse, "ref": ref, "alla": alla, "hela": not hoppa and not klara, "fallna": fallna and fallna["korning"],
            "delar": n, "jobb": [*(j for j in JOBB if j not in klara), *(["bilder"] if bilder and "bilder" not in klara else [])],
            "e2e": [m for m in E2E if e2e_namn(m) not in klara], "bilder": bilder, "hoppa": hoppa, "klara": klara, "tider": tid,
            "matt": len(matt)}


def _bar(b: dict, p: dict) -> dict:
    """Ett grönt test burit vidare, med sina beroenden i klartext."""
    return {"fa": p.get("fa"), "beror": None if p.get("dep") is None else [b["vag"][k] for k in b["dep"][p["dep"]]], "fran": p["fran"]}


def hoppade_text(plan: dict) -> list[str]:
    """Vad som hoppades över, per commit det var grönt på, och per testfil."""
    if plan["hela"]:
        return ["Hela sviten: inget hoppades över."]
    ut = [f"KÖRDE BARA DET SOM INTE VAR GRÖNT I KÖRNINGEN {plan['fallna']}: det här är ingen hel svit."] if plan["fallna"] else []
    ut.append(f"Hoppade över {len(plan['hoppa'])} tester och {len(plan['klara'])} jobb"
              + (" som var gröna där." if plan["fallna"] else ": kod, data och beroenden är oförändrade sedan de var gröna."))
    per: dict[tuple, Counter] = {}
    for t, p in plan["hoppa"].items():
        per.setdefault((p["fran"][1], p["fran"][0]), Counter())[t.split("::")[0]] += 1
    for j, p in plan["klara"].items():
        per.setdefault((p["fran"][1], p["fran"][0]), Counter())[f"jobbet {j}"] += 1
    for (sha, korning), filer in sorted(per.items(), key=lambda x: -sum(x[1].values())):
        ut.append(f"  mot commit {sha} (körningen {korning}): {sum(filer.values())}")
        ut += [f"    {k:4} {f}" for f, k in sorted(filer.items())]
    return ut


# --- att hämta bevisen (i Actions: en molnsession når inte artefakterna) ---

def _gh(vag: str) -> bytes:
    return subprocess.run(["gh", "api", vag], check=True, capture_output=True).stdout


def _packa_upp(repo: str, art: dict) -> dict | None:
    try:
        with zipfile.ZipFile(io.BytesIO(_gh(f"repos/{repo}/actions/artifacts/{art['id']}/zip"))) as z:
            b = json.loads(z.read("bevis.json"))
        return b if b.get("v") == VERSION else None
    except (subprocess.CalledProcessError, KeyError, ValueError, zipfile.BadZipFile) as e:
        print(f"::warning::beviset {art['id']} gick inte att läsa: {e}")
        return None


def egna(artefakter: list[dict]) -> list[dict]:
    """Bara körningar av repots egna commits: en gaffels pull request kan skriva vad som helst i sitt bevis."""
    return [a for a in artefakter if not a["expired"] and (a.get("workflow_run") or {}).get("head_repository_id")
            and a["workflow_run"]["head_repository_id"] == a["workflow_run"]["repository_id"]]


def hamta(repo: str) -> list[dict]:
    """De senaste bevisen, nyast först, och det senaste från main (natten)."""
    try:
        alla = egna(json.loads(_gh(f"repos/{repo}/actions/artifacts?name=bevis&per_page=100"))["artifacts"])
    except (subprocess.CalledProcessError, ValueError, KeyError) as e:
        print(f"::warning::bevisen gick inte att hämta, allt körs: {e}")
        return []
    main = [a for a in alla if a["workflow_run"].get("head_branch") == "main"][:1]
    valda = alla[:SENASTE] + [a for a in main if a not in alla[:SENASTE]]
    with ThreadPoolExecutor(6) as ex:
        return [b for b in ex.map(lambda a: _packa_upp(repo, a), valda) if b]


def hamta_en(repo: str, korning: str) -> dict:
    if not korning.isdigit():
        raise SystemExit(f"fallna={korning!r}: körningens nummer")
    arter = egna(json.loads(_gh(f"repos/{repo}/actions/runs/{korning}/artifacts?name=bevis&per_page=100"))["artifacts"])
    b = _packa_upp(repo, arter[0]) if arter else None
    if b is None:
        raise SystemExit(f"körningen {korning} har inget bevis att utgå från: kör hela sviten")
    return b


# --- beviset ---

VERSION = 1


def prova(plan: dict, delar: list[dict], jobb: dict[str, str], e2e_klara: set[str], *, handelse: str, ref: str, alla: bool) -> list[str]:
    """Allt som är fel, tom lista när allt är grönt. Räknar om från början: litar inte på att planen hade rätt."""
    fel: list[str] = []
    hoppa = set(plan["hoppa"])
    if not far_valja(handelse, ref, alla):
        if hoppa or plan["klara"] or plan["fallna"]:
            fel.append(f"{len(hoppa)} tester och {len(plan['klara'])} jobb hoppades över i en körning som ska köra allt ({handelse}, {ref})")
        borta = [*(e2e_namn(x) for x in E2E if x not in plan["e2e"]), *(j for j in JOBB if j not in plan["jobb"]),
                 *([f"{DELAR} delar (planen har {plan['delar']})"] if plan["delar"] != DELAR else [])]
        if borta:                                       # planen tappade något utan att säga det
            fel.append(f"planen saknar {', '.join(borta)} i en körning som ska köra allt ({handelse}, {ref})")
    if sorted(d["del"] for d in delar) != list(range(1, plan["delar"] + 1)):
        fel.append(f"resultat från delarna {sorted(d['del'] for d in delar)}, väntade 1–{plan['delar']}")
    samlat = {tuple(d["insamlade"]) for d in delar}
    if len(samlat) > 1:
        fel.append("delarna samlade in olika tester")
    insamlade = set().union(*map(set, samlat)) if samlat else set()
    if delar and not insamlade:
        fel.append("inga tester samlades in")
    korda = Counter(t for d in delar for t in d["tester"])
    saknas = sorted(insamlade - set(korda) - hoppa)
    fel += [f"varken kört eller överhoppat: {t}" for t in saknas[:20]]
    if len(saknas) > 20:
        fel.append(f"… och {len(saknas) - 20} till")
    fel += [f"föll: {t}" for d in delar for t, p in sorted(d["tester"].items()) if p["utfall"] == "failed"]
    fel += [f"kördes {n} gånger: {t}" for t, n in sorted(korda.items()) if n > 1]
    fel += [f"del {d['del']}: pytest slutade med {d['kod']}" for d in delar if d["kod"] not in (0, 5)]
    skall = {"plan", "pytest", *plan["jobb"], *(["e2e"] if plan["e2e"] else [])}
    for j, utfall in sorted(jobb.items()):
        if utfall != ("success" if j in skall else "skipped"):
            fel.append(f"jobbet {j}: {utfall}")
    fel += [f"jobbet {j} saknas i körningen" for j in sorted(skall - set(jobb))]
    fel += [f"jobbet {e2e_namn(m)} är inte klart" for m in plan["e2e"] if e2e_namn(m) not in e2e_klara]
    return fel


def gor_bevis(plan: dict, delar: list[dict], jobb: dict[str, str], e2e_klara: set[str], filer: dict[str, str], las, *,
              korning: str, commit: str, nu: float) -> dict:
    """Beviset som senare körningar läser: varje test, om det var grönt, och avtrycket av det det berodde på."""
    kod, av = beroenden.Kod(filer, las), beroenden.Avtryck(filer)
    fran = [korning, commit, nu]
    vag: dict[str, int] = {}
    dep: dict[frozenset, int] = {}
    fa: dict[int, str] = {}

    def nummer(b) -> int:
        k = frozenset(b)
        if k not in dep:
            dep[k] = len(dep)
            for v in sorted(k):
                vag.setdefault(v, len(vag))
        return dep[k]
    lasare: dict[str, set[str]] = {}
    for d in delar:
        for f, v in d["lasare"].items():
            lasare.setdefault(f, set()).update(v)
    minne: dict[tuple, frozenset | None] = {}
    insamlade = {t for d in delar for t in d["insamlade"]}
    tester: dict[str, dict] = {}
    for t, p in plan["hoppa"].items():
        if t in insamlade:                              # borttagna tester bärs inte vidare
            tester[t] = {"ok": 1, "fran": p["fran"], "fa": p["fa"], "dep": None if p["beror"] is None else nummer(p["beror"])}
    for d in delar:
        for t, p in d["tester"].items():
            tester[t] = r = {"ok": int(p["utfall"] == "passed"), "fran": fran, "fa": None, "dep": None}
            if not r["ok"] or p["oklart"]:
                continue
            k = (t.split("::")[0], tuple(p["egna"]))
            if k not in minne:
                minne[k] = beroenden.beror(kod, k[0], k[1], lasare)
            if (b := minne[k]) is not None:
                r["dep"] = nummer(b)
                if r["dep"] not in fa:
                    fa[r["dep"]] = av.av(b)
                r["fa"] = fa[r["dep"]]
    e2e = e2e_avtryck(filer)
    gjorda = {**{j: jobb.get(j) == "success" for j in plan["jobb"]}, **{e2e_namn(m): e2e_namn(m) in e2e_klara for m in plan["e2e"]}}
    return {"v": VERSION, "korning": korning, "commit": commit, "handelse": plan["handelse"], "ref": plan["ref"], "hela": plan["hela"],
            "tester": tester, "dep": [[vag[v] for v in sorted(k)] for k in dep], "vag": list(vag),
            "jobb": {**plan["klara"], **{j: {"ok": int(ok), "fa": e2e if j.startswith("e2e-") else None, "fran": fran}
                                         for j, ok in gjorda.items()}},
            # bara gröna tester: ett som föll slutade för tidigt eller gick till sin tidsgräns
            "tider": [{t: p["s"] for t, p in d["tester"].items() if p["utfall"] == "passed" and (p["slow"] or p["s"] >= tider.MIN_S)}
                      for d in delar]}


def sammanfattning(plan: dict, delar: list[dict], fel: list[str], bevis: dict) -> tuple[str, dict]:
    """Texten för den som läser och resultatet för `tests/ci.py` och `tests/ko.py`."""
    utfall = Counter(p["utfall"] for d in delar for p in d["tester"].values())
    s = [sum(p["s"] for p in d["tester"].values()) for d in delar]
    vagg = [d["s"] for d in delar]
    oklara = Counter(k.split("::")[0] for k, t in bevis["tester"].items() if t["ok"] and t["dep"] is None)
    startade = sorted({f for d in delar for f, v in d["lasare"].items() if "process" in v})
    rader = [f"pytest: {utfall['passed']} gröna, {utfall['failed']} fallna, {utfall['skipped']} överhoppade av pytest själv"]
    if len(delar) > 1:
        snitt = sum(vagg) / len(vagg)
        rader.append(f"delarna: {', '.join(f'{x:.0f}' for x in vagg)} s, snitt {snitt:.0f}, längsta {100 * (max(vagg) / snitt - 1):+.0f} %"
                     f" (testsekunder {', '.join(f'{x:.0f}' for x in s)})")
    rader += hoppade_text(plan)
    rader.append(f"{sum(oklara.values())} gröna tester har oklara beroenden och körs alltid (de eller något de delar startar en process).")
    if oklara:
        rader.append("  " + ", ".join(f"{Path(f).stem.removeprefix('test_')} {n}" for f, n in sorted(oklara.items())))
    if hjalp := [f for f in startade if not f.startswith("tests/test_")]:
        rader.append(f"  startade också av: {', '.join(hjalp)}")
    rader += [f"FEL: {f}" for f in fel]
    fallna = sorted({t for d in delar for t, p in d["tester"].items() if p["utfall"] == "failed"})
    jobb = sorted(j for j, p in bevis["jobb"].items() if not p["ok"])
    ovrigt = [f for f in fel if not f.startswith("föll: ") and f != "jobbet pytest: failure" and not re.match(r"del \d+: pytest slutade med 1$", f)
              and not any(f.startswith(f"jobbet {j}") for j in ("e2e", *jobb))]
    return "\n".join(rader) + "\n", {
        "gron": not fel, "hela": plan["hela"], "fallna_ur": plan["fallna"], "korda": sum(utfall.values()), "hoppade": len(plan["hoppa"]),
        "hoppade_jobb": sorted(plan["klara"]), "mot": sorted({p["fran"][1] for p in (*plan["hoppa"].values(), *plan["klara"].values())}),
        "fallna": [*fallna, *(f"jobbet {j}" for j in jobb), *ovrigt]}


# --- i Actions ---

def _miljo() -> dict:
    e = os.environ
    return {"handelse": e["GITHUB_EVENT_NAME"], "ref": e["GITHUB_REF"], "alla": e.get("ALLA") == "true"}


def _ut(rader: str) -> None:
    print(rader)
    if f := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(f, "a", encoding="utf-8") as h:
            h.write(f"```\n{rader}\n```\n")


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("plan", "bevis"):
        raise SystemExit(__doc__)
    ut, m = Path(argv[1]), _miljo()
    filer = beroenden.trad()
    if argv[0] == "plan":
        repo, f = os.environ["GITHUB_REPOSITORY"], os.environ.get("FALLNA", "").strip()
        p = gor_plan(filer, hamta(repo), time.time(), **m, bilder=os.environ.get("BILDER") == "true", hela=os.environ.get("HELA") == "true",
                     fallna=hamta_en(repo, f) if f else None, reserv=tider.load())
        ut.mkdir(parents=True, exist_ok=True)
        (ut / "plan.json").write_text(json.dumps(p, ensure_ascii=False))
        with open(os.environ["GITHUB_OUTPUT"], "a") as h:
            h.write(f"delar={json.dumps(list(range(1, p['delar'] + 1)))}\njobb={json.dumps(p['jobb'])}\ne2e={json.dumps(p['e2e'])}\n")
        _ut("\n".join([*hoppade_text(p), f"{p['delar']} pytest-jobb, {len(p['e2e'])} e2e-jobb; tiderna ur {p['matt']} körningar"
                       + ("" if p["matt"] else " (reserven tests/tider.json)")]))
        return 0
    plan = json.loads((ut / "plan.json").read_text())
    delar = [json.loads(f.read_text()) for f in sorted(ut.glob("resultat-*.json"))]
    jobb = {j: r["result"] for j, r in json.loads(os.environ["NEEDS"]).items()}
    e2e_klara = {f.name.removesuffix(".klar") for f in ut.glob("e2e-*.klar")}
    fel = prova(plan, delar, jobb, e2e_klara, **m)
    bevis = gor_bevis(plan, delar, jobb, e2e_klara, filer, lambda f: (ROOT / f).read_text(encoding="utf-8", errors="replace"),
                      korning=os.environ["GITHUB_RUN_ID"], commit=os.environ["GITHUB_SHA"], nu=time.time())
    text, resultat = sammanfattning(plan, delar, fel, bevis)
    till = ut / "ut"
    till.mkdir(exist_ok=True)
    (till / "bevis.json").write_text(json.dumps(bevis, ensure_ascii=False))
    (till / "urval.txt").write_text(text)
    (till / "resultat.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=1))
    if plan["hela"]:
        tider.write(till / "tider.json", tider.merge([bevis["tider"]]))
    _ut(text)
    return 1 if fel else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
