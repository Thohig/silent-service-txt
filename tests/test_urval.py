"""Vad som körs i Actions och beviset att resten är grönt (TK1, TK3): `tests/urval.py`, `tests/beroenden.py`, `tests/ci.py`. Med
planterade fel: ett fallande test får aldrig bli grönt, överhoppat eller tyst."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import beroenden  # noqa: E402
import ci  # noqa: E402
import urval  # noqa: E402

TESTGREN = {"handelse": "workflow_dispatch", "ref": "refs/heads/test/prov", "alla": False}
ALLT = [{"handelse": "push", "ref": "refs/heads/main", "alla": False}, {"handelse": "schedule", "ref": "refs/heads/main", "alla": False},
        {"handelse": "pull_request", "ref": "refs/pull/3/merge", "alla": False},
        {"handelse": "workflow_dispatch", "ref": "refs/heads/test/utl", "alla": True},
        {"handelse": "workflow_dispatch", "ref": "refs/heads/main", "alla": False},
        {"handelse": "workflow_dispatch", "ref": "refs/heads/bygg/varlden", "alla": False}]
KALLOR = {"sim/__init__.py": "", "sim/a.py": "from .b import x\n", "sim/b.py": "x = 1\n", "sim/c.py": "",
          "tests/test_a.py": "from sim import a\n", "tests/test_c.py": "import sim.c\n", "tests/test_tung.py": "", "web/client/x.ts": "1"}
NU = 1_000_000.0


def filer(**andrade) -> dict[str, str]:
    return {**{f: f"sha-{t}" for f, t in KALLOR.items()}, **{f: "1" for f in beroenden.ALLTID}, **andrade}


def del_(tester: dict[str, dict], n: int = 1, insamlade=None, kod: int = 0, lasare=None) -> dict:
    ut = {t: {"utfall": "passed", "s": 1.0, "slow": True, "egna": [], "oklart": False, **p} for t, p in tester.items()}
    return {"del": n, "av": 1, "kod": kod, "s": 9.0, "insamlade": sorted(insamlade if insamlade is not None else tester), "tester": ut,
            "lasare": lasare or {}}


A, C, TUNG = "tests/test_a.py::test_a", "tests/test_c.py::test_c", "tests/test_tung.py::test_process"


def plan(bevis=(), f=None, miljo=TESTGREN, hela=False, fallna=None, bilder=False, nu=NU + 60):
    return urval.gor_plan(f or filer(), list(bevis), nu, **miljo, bilder=bilder, hela=hela, fallna=fallna, reserv={})


def jobben(p: dict, **andra) -> dict[str, str]:
    skall = {"plan", "pytest", *p["jobb"], *(["e2e"] if p["e2e"] else [])}
    return {j: andra.get(j, "success" if j in skall else "skipped") for j in ("plan", "pytest", "klient", "sparprov", "e2e", "bilder")}


def klara(p: dict) -> set[str]:
    return {urval.e2e_namn(x) for x in p["e2e"]}


def bevis_av(p: dict, delar: list[dict], f=None, korning="1", commit="c1", nu=NU, e2e=None) -> dict:
    return urval.gor_bevis(p, delar, jobben(p), klara(p) if e2e is None else e2e, f or filer(), KALLOR.__getitem__, korning=korning,
                           commit=commit, nu=nu)


@pytest.fixture
def forsta() -> dict:
    """Beviset ur en hel grön svit: två vanliga tester och ett som startade en process."""
    p = plan()
    p["delar"] = 1
    b = bevis_av(p, [del_({A: {}, C: {}, TUNG: {"oklart": True}})])
    return json.loads(json.dumps(b))


# --- push till main, natten, pull requests och slutprovet kör alltid allt ---

@pytest.mark.parametrize("miljo", ALLT)
def test_everything_runs_where_it_must(miljo, forsta):
    p = plan([forsta], miljo=miljo)
    assert p["hoppa"] == {} == p["klara"] and p["hela"] and p["delar"] == urval.DELAR and p["e2e"] == urval.E2E and set(urval.JOBB) <= set(p["jobb"])
    with pytest.raises(SystemExit):
        plan([forsta], miljo=miljo, fallna=forsta)
    # och om planen ändå hoppade över något blir körningen röd: beviset räknar om från början
    lurad = plan([forsta])
    lurad["delar"] = 1
    assert A in lurad["hoppa"]
    fel = urval.prova(lurad, [del_({TUNG: {}}, insamlade=[A, C, TUNG])], jobben(lurad), klara(lurad), **miljo)
    assert any("ska köra allt" in f for f in fel)


def test_the_flow_asks_for_everything_there():
    """`tester.yml`: händelserna och `alla` når planen och beviset oförändrade, beviset går alltid, och pages väntar på en push till main."""
    yml = (ROOT / ".github/workflows/tester.yml").read_text(encoding="utf-8")
    jobb = {n: t for n, t in re.findall(r"^  (\w+):\n((?:    .*\n|\s*\n|  #.*\n)+)", yml[yml.index("\njobs:"):], re.M)}
    assert set(jobb) == {"plan", "pytest", "sparprov", "klient", "e2e", "bilder", "bevis", "rapport"}
    assert "ALLA: ${{ inputs.alla }}" in jobb["plan"] and "ALLA: ${{ inputs.alla }}" in jobb["bevis"]
    assert "if: always()\n" in jobb["bevis"] and "needs: [plan, pytest, sparprov, klient, e2e, bilder]" in jobb["bevis"]
    assert "NEEDS: ${{ toJSON(needs) }}" in jobb["bevis"]
    assert not re.search(r"GITHUB_(EVENT_NAME|REF)\s*:", yml)          # GitHubs egna värden, aldrig satta här
    for j in ("pytest", "sparprov", "klient", "e2e", "bilder", "bevis"):
        assert "continue-on-error" not in jobb[j] and "|| true" not in jobb[j], j
    assert "branches: [main]" in yml
    assert "\n  # schedule:\n" in yml                                  # natten är pausad sedan 2026-12-31 (docs/TODO.md); påslagen: "\n  schedule:\n"
    assert "--plan=plan/plan.json --resultat=" in jobb["pytest"]       # aldrig med mellanslag: då läses inte tests/conftest.py
    pages = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert "workflow_run.conclusion == 'success' && github.event.workflow_run.event == 'push'" in pages and "workflows: [tester]" in pages


def test_the_final_check_of_a_release_runs_everything(monkeypatch):
    """`alla=1` skickas som `alla`, går först, och går inte att blanda med `fallna=`."""
    with pytest.raises(SystemExit):
        ci.run(["alla=1", "fallna=12"])


# --- det oförändrade hoppas över, det andra aldrig ---

def test_only_what_changed_is_run(forsta):
    p = plan([forsta])
    assert set(p["hoppa"]) == {A, C} and p["e2e"] == [] and p["delar"] == 1 and set(p["jobb"]) == set(urval.JOBB)
    assert set(plan([forsta], filer(**{"sim/b.py": "ny"}))["hoppa"]) == {C}              # två led bort
    assert plan([forsta], filer(**{"sim/__init__.py": "ny"}))["hoppa"] == {}
    assert plan([forsta], filer(**{"tests/conftest.py": "ny"}))["hoppa"] == {}
    assert plan([forsta], filer(**{"uv.lock": "ny"}))["hoppa"] == {}
    assert set(plan([forsta], filer(**{"docs/x.md": "ny"}))["hoppa"]) == {A, C}
    assert plan([forsta], filer(**{"web/client/x.ts": "ny"}))["e2e"] == urval.E2E
    assert plan([forsta], filer(**{"docs/x.md": "ny", "tests/test_a.py": "ny"}))["e2e"] == []
    assert plan([forsta], hela=True)["hoppa"] == {}
    assert plan([forsta], nu=NU + urval.GILTIGT_S + 1)["hoppa"] == {}                    # för gammalt


@pytest.mark.parametrize("fel", [{"utfall": "failed"}, {"utfall": "skipped"}, {"oklart": True}])
def test_never_skipped_unless_green_and_clear(fel):
    """Rött, överhoppat av pytest eller med en process: körs nästa gång, fast inget ändrats."""
    p = plan()
    p["delar"] = 1
    b = bevis_av(p, [del_({A: fel, C: {}})])
    assert set(plan([b])["hoppa"]) == {C}


def test_what_was_skipped_is_said_and_against_which_commit(forsta):
    """Ett överhoppat test bärs vidare i nästa bevis med commiten det var grönt på, också i tredje led, och blir för gammalt till slut."""
    p = plan([forsta])
    b2 = bevis_av(p, [del_({TUNG: {}}, insamlade=[A, C, TUNG])], korning="2", commit="c2", nu=NU + 60, e2e=set())
    assert b2["tester"][A]["fran"] == ["1", "c1", NU]
    p3 = plan([b2])
    assert set(p3["hoppa"]) == {A, C, TUNG} and urval.gor_plan(filer(), [b2], NU + urval.GILTIGT_S + 1, **TESTGREN, bilder=False, hela=False,
                                                               fallna=None, reserv={})["hoppa"].keys() == {TUNG}
    text = "\n".join(urval.hoppade_text(p))
    assert "mot commit c1 (körningen 1)" in text and "tests/test_a.py" in text and "jobbet e2e-webkit-1" in text


def test_data_and_tables_count():
    """En fil testet läste, en katalog det listade, och en tabell som en modul läst åt ett annat test."""
    las = {**KALLOR, "sim/tabell.json": "", "docs/x.md": ""}
    f = filer(**{"sim/tabell.json": "1", "docs/x.md": "1"})
    p = plan()
    p["delar"] = 1
    d = del_({A: {"egna": ["docs/x.md"]}, C: {"egna": ["kat:web/"]}}, lasare={"sim/b.py": ["sim/tabell.json"]})
    b = urval.gor_bevis(p, [d], jobben(p), set(), f, las.__getitem__, korning="1", commit="c", nu=NU)
    assert set(plan([b], f)["hoppa"]) == {A, C}
    assert set(plan([b], {**f, "sim/tabell.json": "2"})["hoppa"]) == {C}       # a når b, som läste tabellen
    assert set(plan([b], {**f, "docs/x.md": "2"})["hoppa"]) == {C}
    assert set(plan([b], {**f, "web/ny.ts": "2"})["hoppa"]) == {A}
    del f["docs/x.md"]
    assert set(plan([b], f)["hoppa"]) == {C}


# --- beviset fångar det som saknas ---

def test_the_proof_finds_planted_holes():
    p = plan()
    p["delar"] = 2
    bra = [del_({A: {}}, 1, [A, C]), del_({C: {}}, 2, [A, C])]
    j, k = jobben(p), klara(p)
    assert urval.prova(p, bra, j, k, **TESTGREN) == []
    faller = [del_({A: {}}, 1, [A, C]), del_({C: {"utfall": "failed"}}, 2, [A, C], kod=1)]
    prov = {
        "ett fallande test": (faller, j, k), "en del utan resultat": (bra[:1], j, k), "ett test som aldrig körts": ([bra[0], del_({}, 2, [A, C])], j, k),
        "pytest dog": ([bra[0], del_({C: {}}, 2, [A, C], kod=3)], j, k), "delarna oense": ([bra[0], del_({C: {}}, 2, [C])], j, k),
        "inget insamlat": ([del_({}, 1), del_({}, 2)], j, k), "ett test två gånger": ([bra[0], del_({A: {}, C: {}}, 2, [A, C])], j, k),
        "klienten röd": (bra, {**j, "klient": "failure"}, k), "klienten överhoppad": (bra, {**j, "klient": "skipped"}, k),
        "e2e avbrutet": (bra, {**j, "e2e": "cancelled"}, k), "pytest rött": (bra, {**j, "pytest": "failure"}, k),
        "ett jobb borta": (bra, {a: b for a, b in j.items() if a != "sparprov"}, k), "webkit inte klar": (bra, j, k - {"e2e-webkit-1"})}
    for vad, (d, jj, kk) in prov.items():
        assert urval.prova(p, d, jj, kk, **TESTGREN), vad
    fel = urval.prova(p, faller, j, k, **TESTGREN)
    b = bevis_av(p, faller)
    text, res = urval.sammanfattning(p, faller, fel, b)
    assert not res["gron"] and res["fallna"] == [C] and f"FEL: föll: {C}" in text and not b["tester"][C]["ok"]


def test_rerunning_what_fell(forsta):
    """`fallna=`: det som inte var grönt, och nya tester; resten bärs, och utfallet säger att det inte är hela sviten."""
    f = json.loads(json.dumps(forsta))
    f["tester"][C]["ok"] = 0
    f["jobb"]["klient"]["ok"] = f["jobb"]["e2e-webkit-1"]["ok"] = 0
    p = plan(fallna=f, f=filer(**{"sim/b.py": "rättat"}))
    assert set(p["hoppa"]) == {A, TUNG} and p["jobb"] == ["klient"] and p["e2e"] == [{"webblasare": "webkit", "del": 1}] and not p["hela"]
    assert "ingen hel svit" in urval.hoppade_text(p)[0]
    ny = "tests/test_c.py::test_ny"
    d = [del_({C: {}, ny: {}}, insamlade=[A, C, TUNG, ny])]
    fel = urval.prova(p, d, jobben(p), klara(p), **TESTGREN)
    assert fel == []
    b = bevis_av(p, d, f=filer(**{"sim/b.py": "rättat"}), korning="2", commit="c2")
    _, res = urval.sammanfattning(p, d, fel, b)
    assert res["fallna_ur"] == "1" and "INTE hela sviten" in ci.slutord(res) and "Allt" not in ci.slutord(res)
    # det som bars är grönt med det gamla innehållet, inte med rättelsen: nästa hela körning kör det igen
    assert A not in plan([b], filer(**{"sim/b.py": "rättat"}))["hoppa"]


def test_the_words_say_when_it_is_not_everything():
    bas = {"gron": True, "fallna_ur": None, "korda": 3, "hoppade": 9, "hoppade_jobb": ["klient"], "mot": ["a" * 40]}
    assert ci.slutord({**bas, "hela": True}).startswith("Allt gick igenom")
    assert "9 tester och 1 jobb hoppades över" in ci.slutord({**bas, "hela": False}) and "aaaaaaaaa" in ci.slutord({**bas, "hela": False})
    assert "Allt" not in ci.slutord(None)


def test_a_proof_from_a_fork_is_not_read():
    a = {"id": 1, "expired": False, "workflow_run": {"repository_id": 5, "head_repository_id": 5}}
    assert urval.egna([a, {**a, "expired": True}, {**a, "workflow_run": {"repository_id": 5, "head_repository_id": 6}}, {**a, "workflow_run": None}]) == [a]


def test_the_times_come_from_the_runs(forsta):
    """Tiderna ur bevisen går före reserven, och ett bevis utan ett test gör inte att det tappas."""
    f = json.loads(json.dumps(forsta))
    f["tider"] = [{A: 100.0, C: 50.0}]
    p = urval.gor_plan(filer(), [f], NU, **ALLT[0], bilder=False, hela=False, fallna=None, reserv={A: 1.0, "x::y": 7.0})
    assert p["tider"] == {A: 100.0, C: 50.0, "x::y": 7.0}


def test_only_green_tests_give_times():
    p = plan()
    p["delar"] = 1
    d = del_({A: {"s": 40.0}, C: {"utfall": "failed", "s": 0.0}, TUNG: {"utfall": "skipped", "s": 0.0}}, kod=1)
    assert bevis_av(p, [d])["tider"] == [{A: 40.0}]


@pytest.mark.parametrize("miljo", [TESTGREN, *ALLT])
def test_the_plan_falls_back_on_the_reserve(forsta, monkeypatch, capsys, miljo):
    """Ett bevis vars tider inte går att räkna på får aldrig stoppa planen: varken på en gren, vid push till main eller på natten."""
    f = json.loads(json.dumps(forsta))
    f["tider"] = [{A: None}]
    p = urval.gor_plan(filer(), [f], NU, **miljo, bilder=False, hela=False, fallna=None, reserv={A: 3.0})
    assert p["tider"] == {A: 3.0} and p["matt"] == 0 and "reserven" in capsys.readouterr().out


@pytest.mark.parametrize("miljo", ALLT)
@pytest.mark.parametrize("hal", [{"e2e": []}, {"e2e": urval.E2E[:3]}, {"jobb": ["klient"]}, {"delar": 1}])
def test_a_plan_with_a_hole_is_never_a_green_proof_where_everything_must_run(miljo, hal):
    """Tappar planen ett jobb utan att säga det blir körningen röd: beviset vet själv vad allt är."""
    p = plan(miljo=miljo)
    assert urval.prova(p, _alla_delar(p), jobben(p), klara(p), **miljo) == []
    p = {**p, **hal}
    assert any("ska köra allt" in f for f in urval.prova(p, _alla_delar(p), jobben(p), klara(p), **miljo))


def _alla_delar(p: dict) -> list[dict]:
    return [del_({A: {}, C: {}} if n == 1 else {}, n, [A, C]) for n in range(1, p["delar"] + 1)]


# --- vad ett test rör ---

def test_the_code_is_followed_in_every_step():
    las = {**KALLOR, "sim/lat.py": "def f():\n    from sim.c import y\n", "tests/test_p.py": "import lat\nQ = 'sim.b.x'\nP = ROOT / 'kalibrering' / 'k.py'\n",
           "kalibrering/k.py": "import importlib\nimportlib.import_module(NAMN)\n", "kalibrering/granne.py": "", "web/w.py": "import os\nos.path.exists('x')\n"}
    kod = beroenden.Kod(las, las.__getitem__)
    s = kod.slutet("tests/test_p.py")
    assert {"sim/lat.py", "sim/c.py", "sim/b.py", "sim/__init__.py", "kalibrering/k.py", "kalibrering/granne.py", "sim/a.py"} <= s and "web/w.py" not in s
    assert beroenden.NAMN in kod.slutet("web/w.py") and beroenden.NAMN not in s
    av = beroenden.Avtryck
    assert av({"a": "1"}).av([beroenden.NAMN]) != av({"a": "1", "b": "1"}).av([beroenden.NAMN])
    assert av({"a": "1"}).av([beroenden.NAMN]) == av({"a": "1", "docs/b": "1"}).av([beroenden.NAMN])
    assert av({"a": "1"}).av([beroenden.NAMN_ALLA]) != av({"a": "1", "docs/b": "1"}).av([beroenden.NAMN_ALLA])


def test_a_process_in_a_test_file_stays_there_unless_it_can_be_shared():
    kallor = {"tests/test_a.py": "def hjalp(): pass", "tests/test_b.py": "from tests.test_a import hjalp",
              "tests/test_c.py": "from tests.test_b import hjalp"}
    def oklar(fil, lasare, **byt):
        k = {**kallor, **{f"tests/{n}.py": v for n, v in byt.items()}}
        return beroenden.beror(beroenden.Kod(k, k.__getitem__), fil, [], lasare) is None
    a = {"tests/test_a.py": ["process"]}
    assert not oklar("tests/test_a.py", a) and not oklar("tests/test_b.py", a) and not oklar("tests/test_c.py", a)
    for minns in ("@pytest.fixture(scope='module')\ndef hjalp(): pass", "def setup_module(): pass"):
        assert oklar("tests/test_a.py", a, test_a=minns) and not oklar("tests/test_b.py", a, test_a=minns), minns
    for minns in ("import functools\n@functools.cache\ndef hjalp(): pass", "@pytest.fixture(scope='session')\ndef hjalp(): pass",
                  "p = None\ndef hjalp():\n    global p", "p = subprocess.Popen(['x'])"):
        assert all(oklar(f"tests/test_{x}.py", a, test_a=minns) for x in "abc"), minns


def test_an_unclear_table_makes_the_test_unclear():
    kod = beroenden.Kod(KALLOR, KALLOR.__getitem__)
    assert beroenden.beror(kod, "tests/test_a.py", [], {"sim/b.py": ["process"]}) is None
    assert "sim/c.py" in beroenden.beror(kod, "tests/test_a.py", [], {"sim/b.py": ["tests/test_c.py"]})      # det lästa är kod: dess kod med


@pytest.fixture(scope="module")
def litet_repo(tmp_path_factory):
    """Ett eget repo med testernas inställning och planterade tester, kört med `--resultat`."""
    d = tmp_path_factory.mktemp("repo")
    (d / "tests").mkdir()
    (d / "sim").mkdir()
    for f in ("conftest.py", "tider.py", "beroenden.py"):
        (d / "tests" / f).write_text((ROOT / "tests" / f).read_text(encoding="utf-8").replace(
            "@pytest.fixture(autouse=True)\ndef weapons_free", "def weapons_free"), encoding="utf-8")
    (d / "pyproject.toml").write_text('[tool.pytest.ini_options]\npythonpath = ["."]\nmarkers = ["slow: x", "ui: x"]\n')
    (d / "sim" / "__init__.py").write_text("")
    (d / "sim" / "tabell.json").write_text("[1]")
    (d / "sim" / "tabell.py").write_text(
        "import functools, json, pathlib\n@functools.cache\ndef las():\n    return json.loads(pathlib.Path(__file__).with_name('tabell.json').read_text())\n")
    (d / "tests" / "test_x.py").write_text(
        "import os, subprocess, sys, pathlib, pytest\nfrom sim import tabell\nROT = pathlib.Path(__file__).parents[1]\n"
        "def test_laser():\n    assert tabell.las() == [1]\n"
        "def test_ur_minnet():\n    assert tabell.las() == [1]\n"
        "def test_listar():\n    assert list((ROT / 'sim').glob('*.json'))\n"
        "def test_inget():\n    pass\n"
        "def test_faller():\n    assert False\n"
        "def test_hoppar():\n    pytest.skip('nej')\n"
        "@pytest.fixture\ndef trasig():\n    yield\n    raise RuntimeError\n"
        "def test_faller_efterat(trasig):\n    pass\n")
    (d / "tests" / "test_y.py").write_text(
        "import multiprocessing, os, subprocess, sys\n"
        "def test_process():\n    subprocess.run([sys.executable, '-c', ''], check=True)\n"
        "def test_granne():\n    pass\n")
    (d / "tests" / "test_z.py").write_text(
        "import multiprocessing\ndef f():\n    pass\n"
        "def test_spawn():\n    p = multiprocessing.get_context('spawn').Process(target=f)\n    p.start()\n    p.join()\n")
    (d / "sim" / "startar.py").write_text("import subprocess, sys, threading\ndef kor():\n    subprocess.run([sys.executable, '-c', ''], check=True)\n"
                                         "def trad():\n    t = threading.Thread(target=kor)\n    t.start()\n    t.join()\n")
    (d / "tests" / "test_v.py").write_text("from sim import startar\ndef test_trad():\n    startar.trad()\n")
    (d / "tests" / "test_w.py").write_text("from sim import startar\ndef test_utan():\n    assert startar.kor\n")
    (d / "tests" / "test_dor.py").write_text("import os\ndef test_dor():\n    os._exit(3)\n")
    return d


def _kor(d: Path, *a: str) -> tuple[int, dict]:
    ut = d / "ut.json"
    ut.unlink(missing_ok=True)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--resultat", str(ut), *a], cwd=d, capture_output=True, text=True)
    assert ut.exists(), r.stdout + r.stderr
    return r.returncode, json.loads(ut.read_text())


@pytest.mark.parametrize("n", ["-n0", "-n2"])
def test_every_outcome_and_everything_read_is_written_down(litet_repo, n):
    kod, r = _kor(litet_repo, n, "tests/test_x.py", "tests/test_y.py", "tests/test_z.py")
    t = {k.split("::")[1]: v for k, v in r["tester"].items()}
    assert kod == r["kod"] == 1 and sorted(r["tester"]) == r["insamlade"] and len(t) == 10
    assert {k for k, v in t.items() if v["utfall"] == "failed"} == {"test_faller", "test_faller_efterat"}
    assert t["test_hoppar"]["utfall"] == "skipped"
    assert {k for k, v in t.items() if v["oklart"]} == {"test_process", "test_spawn"}
    assert "sim/tabell.json" in r["lasare"]["sim/tabell.py"]              # också för den som fick den ur minnet
    assert "kat:sim/" in t["test_listar"]["egna"] and t["test_inget"]["egna"] == []
    las = {f: (litet_repo / f).read_text() for f in ("sim/__init__.py", "sim/tabell.py", "sim/tabell.json", "tests/test_x.py", "tests/test_y.py")}
    k = beroenden.Kod(las, las.__getitem__)
    assert "sim/tabell.json" in beroenden.beror(k, "tests/test_x.py", [], r["lasare"])
    assert beroenden.beror(k, "tests/test_y.py", [], r["lasare"]) is not None   # grannen delar inget med testet som startade en
    las["tests/test_y.py"] += "\n@pytest.fixture(scope='module')\ndef p(): pass\n"
    assert beroenden.beror(beroenden.Kod(las, las.__getitem__), "tests/test_y.py", [], r["lasare"]) is None


def test_a_process_marks_the_tests_that_start_it_and_not_all_that_import_the_module(litet_repo):
    """Också ur en tråd, där testfilen inte syns i anropen. Startar conftest den kan den vara allas."""
    kod, r = _kor(litet_repo, "-n0", "tests/test_v.py", "tests/test_w.py")
    las = {f: (litet_repo / f).read_text() for f in ("sim/__init__.py", "sim/startar.py", "tests/test_v.py", "tests/test_w.py")}
    k = beroenden.Kod(las, las.__getitem__)
    assert kod == 0 and r["tester"]["tests/test_v.py::test_trad"]["oklart"] and not r["tester"]["tests/test_w.py::test_utan"]["oklart"]
    assert "sim/startar.py" in beroenden.beror(k, "tests/test_w.py", [], r["lasare"])
    assert beroenden.beror(k, "tests/test_w.py", [], {**r["lasare"], "tests/conftest.py": ["process"]}) is None


def test_a_worker_that_dies_is_never_green(litet_repo):
    kod, r = _kor(litet_repo, "-n1", "tests/test_dor.py")
    assert kod != 0 and r["kod"] != 0 and r["tester"]["tests/test_dor.py::test_dor"]["utfall"] == "failed"


def test_the_command_in_the_flow_starts(litet_repo):
    """Kommandoraden ur `tester.yml`, utan testfiler: pytest hittar inställningen fast planen ligger i en egen katalog."""
    yml = (ROOT / ".github/workflows/tester.yml").read_text(encoding="utf-8")
    rad = re.search(r"uv run pytest (-q --slow --shard .*?--resultat=\S+ .*?\.json)", yml, re.S).group(1).replace("\\\n", " ")
    rad = rad.replace("${{ matrix.del }}", "1").replace("${{ strategy.job-total }}", "999")
    (litet_repo / "plan").mkdir()
    (litet_repo / "plan" / "plan.json").write_text(json.dumps({"hoppa": {}, "tider": {}}))
    r = subprocess.run([sys.executable, "-m", "pytest", "-n1", *rad.split()], cwd=litet_repo, capture_output=True, text=True)
    assert (litet_repo / "resultat-1.json").exists(), r.stdout + r.stderr


def test_the_plan_reaches_pytest(litet_repo):
    """Det planen hoppar över körs inte, delarna är resten en gång var, och allt insamlat står i resultatet."""
    (litet_repo / "plan.json").write_text(json.dumps({"hoppa": {"tests/test_x.py::test_inget": {}, "tests/borta.py::test": {}}, "tider": {}}))
    delar = [_kor(litet_repo, "-n0", "--plan", "plan.json", "--shard", f"{i}/2", "tests/test_x.py")[1] for i in (1, 2)]
    korda = [t for d in delar for t in d["tester"]]
    assert delar[0]["insamlade"] == delar[1]["insamlade"] and len(korda) == len(set(korda)) == len(delar[0]["insamlade"]) - 1
    assert "tests/test_x.py::test_inget" not in korda and "tests/test_x.py::test_inget" in delar[0]["insamlade"]


# --- tests/ci.py: utläggningen först, och samma gren igen ---

def _korning(**k) -> dict:
    return {"id": 1, "name": "tester", "path": ".github/workflows/tester.yml", "event": "workflow_dispatch", "head_branch": "test/x",
            "display_title": "prov test/x", "status": "in_progress", "html_url": "u", **k}


def test_which_runs_go_first():
    assert ci.ar_utlaggning(_korning(event="push", head_branch="main", display_title="Utläggning 8"))
    assert ci.ar_utlaggning(_korning(display_title="slutprov test/utl8", name="slutprov test/utl8"))
    assert ci.ar_utlaggning(_korning(name="pages", path=".github/workflows/pages.yml", event="workflow_run", head_branch="main"))
    for annan in ({}, {"event": "schedule", "head_branch": "main"}, {"event": "pull_request", "display_title": "slutprov av allt"},
                  {"name": "matning", "path": ".github/workflows/matning.yml", "event": "push", "head_branch": "matning/x"}):
        assert not ci.ar_utlaggning(_korning(**annan))
    assert "'slutprov' || 'prov'" in (ROOT / ".github/workflows/tester.yml").read_text(encoding="utf-8")


def test_a_run_gives_way_and_starts_again(monkeypatch):
    """Utläggningens jobb står i kö: sviten avbryts, väntar tills den är klar och börjar om. Slutprovet viker aldrig."""
    handelser, laget = [], {"u": [], "varv": 0}
    monkeypatch.setattr(ci.time, "sleep", lambda s: None)
    monkeypatch.setattr(ci, "starta", lambda *a: handelser.append("start") or len(handelser))
    monkeypatch.setattr(ci, "stoppa", lambda k: handelser.append("stopp"))
    monkeypatch.setattr(ci, "koade_jobb", lambda k: {7})

    def utl():
        if handelser[-1:] == ["stopp"]:
            laget["varv"] += 1
            if laget["varv"] > 2:
                laget["u"] = []
        return laget["u"]
    monkeypatch.setattr(ci, "utlaggningar", utl)

    def api(vag, *a):
        if handelser == ["start"]:
            laget["u"] = [_korning()]
            return {"status": "in_progress"}
        return {"status": "completed", "conclusion": "success"}
    monkeypatch.setattr(ci, "api", api)
    assert ci.kor("s", "test/x", {}) == (3, "success") and handelser == ["start", "stopp", "start"] and laget["varv"] == 3
    handelser.clear()
    laget["u"] = [_korning()]
    monkeypatch.setattr(ci, "api", lambda *a: {"status": "completed", "conclusion": "failure"})
    assert ci.kor("s", "test/x", {"alla": "true"}, forst=True) == (1, "failure") and handelser == ["start"]


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def test_an_old_run_does_not_remove_the_new_ones_branch(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q", "--bare", "hub.git")
    git(tmp_path, "clone", "-q", "hub.git", "k")
    k = tmp_path / "k"
    shas = []
    for i in range(3):
        git(k, "commit", "-q", "--allow-empty", "-m", str(i))
        shas.append(git(k, "rev-parse", "HEAD"))
    monkeypatch.setattr(ci, "ROOT", k)
    monkeypatch.setattr(ci.m, "ROOT", k)
    def pa_grenen():
        return git(k, "ls-remote", "origin", "refs/heads/test/x").split("\t")[0]
    git(k, "push", "-q", "origin", f"{shas[2]}:refs/heads/test/x")
    ci.ta_bort("test/x", shas[0])
    assert pa_grenen() == shas[2]                       # en nyare körnings
    ci.ta_bort("test/x", shas[1])
    assert pa_grenen() == ""                            # vår, med rapporten ovanpå
    ci.ta_bort("test/x", shas[1])                       # redan borta: inget fel


def test_only_test_branches_are_pushed():
    for gren in ("main", "bygg/varlden", "claude/x"):
        with pytest.raises(SystemExit):
            ci.starta("a" * 40, gren, {})


@pytest.mark.parametrize("namn", ["ko", "ko-in-x", "ko-0123456789ab"])
def test_the_names_of_the_queue_are_refused(namn, monkeypatch):
    """`test/ko` är köns egen gren: en svit under det namnet skrev över den med --force."""
    monkeypatch.setattr(ci.m, "check_gh", lambda *a: pytest.fail("kom för långt"))
    with pytest.raises(SystemExit, match="kön"):
        ci.run([f"namn={namn}"])
    monkeypatch.setattr(ci.m, "git", lambda *a: pytest.fail("pushade"))
    monkeypatch.setattr(ci, "api", lambda *a: {})
    with pytest.raises(SystemExit):
        ci.starta("a" * 40, "test/ko", {})


def test_it_does_not_yield_for_a_job_that_was_queued_for_a_moment(monkeypatch):
    """Varje push till main har jobb i kö några sekunder: först samma jobb i kö i två varv betyder att platserna är slut."""
    koade: list[list[int]] = [[1, 2], [3], [], [3], [4, 5], [5]]
    laget = {"varv": -1}

    def api(vag, *a):
        assert "/jobs" in vag
        return {"jobs": [{"id": i, "status": "queued"} for i in koade[laget["varv"]]] + [{"id": 9, "status": "in_progress"}]}
    monkeypatch.setattr(ci, "api", api)
    monkeypatch.setattr(ci, "utlaggningar", lambda: [{**_korning(), "status": "in_progress"}])
    forra: set = set()
    for laget["varv"] in range(5):
        ci.vik_vid_ko(forra)
    laget["varv"] = 5
    with pytest.raises(ci.Vik):
        ci.vik_vid_ko(forra)


def test_two_worktrees_on_the_same_branch_have_their_own_test_branch(tmp_path, monkeypatch):
    """Två sessioner på samma gren avbröt varandra. Samma arbetsträd får samma namn varje gång: där avbryter det nya det gamla."""
    git(tmp_path, "init", "-q", "--bare", "hub.git")
    namn = []
    for d in ("ett", "tva", "ett"):
        if not (tmp_path / d).exists():
            git(tmp_path, "clone", "-q", "hub.git", d)
            git(tmp_path / d, "checkout", "-q", "-B", "ko")
        monkeypatch.setattr(ci, "ROOT", tmp_path / d)
        namn.append(ci.grennamn())
    assert namn[0] == namn[2] != namn[1] and all(ci.m.NAME.match(n) and not ci.KONS.match(n) for n in namn)
    assert git(tmp_path / "ett", "status", "--porcelain") == ""
