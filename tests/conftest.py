"""Långsamma tester (`@pytest.mark.slow`: hela spel, statistik över frön, uppvärmning,
gränssnitt) körs bara med `--slow`. Ett långsamt test som rör gränssnittet (`run_test`, `SubApp`, något ur
`ui/` eller `web/`) får också markören `ui`, så att `tests/valj.py` kan välja det ena eller det andra
(`-m "slow and ui"`, `-m "slow and not ui"`)."""
import ast
import inspect
import json
import os
import re
import sys
import time
from pathlib import Path

import beroenden
import pytest
import tider

os.environ["K114_MATDATABAS"] = "av"            # testerna skriver aldrig i mätdatabasen (`kalibrering/databas.py`)
_UI_TEXT = re.compile(r"run_test|SubApp|\b(?:from|import) (?:ui|web)\b|\b(?:ui|web)\.\w")
_ui_names: dict[str, frozenset[str]] = {}


def _names_from_ui(module) -> frozenset[str]:
    """Namnen modulen tar in ur `ui` eller `web` (`from ui.app import SubApp` ⇒ SubApp)."""
    path = getattr(module, "__file__", None)
    if path not in _ui_names:
        names: set[str] = set()
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (OSError, SyntaxError, TypeError):
            tree = ast.Module(body=[], type_ignores=[])
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in ("ui", "web"):
                names |= {a.asname or a.name for a in node.names}
            elif isinstance(node, ast.Import):
                names |= {a.asname or a.name.split(".")[0] for a in node.names
                          if a.name.split(".")[0] in ("ui", "web")}
        _ui_names[path] = frozenset(names)
    return _ui_names[path]


def _touches_ui(item) -> bool:
    fn = getattr(item, "function", None)
    if fn is None:
        return False
    try:
        src = inspect.getsource(fn)
    except (OSError, TypeError):
        return False
    if _UI_TEXT.search(src):
        return True
    names = _names_from_ui(item.module)
    return bool(names) and bool(set(re.findall(r"\w+", src)) & names)


def pytest_addoption(parser):
    parser.addoption("--slow", action="store_true", help="kör även de långsamma testerna")
    parser.addoption("--shard", default=None, metavar="I/N",
                     help="kör bara del I av N (1 ≤ I ≤ N), delade efter uppmätt tid (tests/tider.json); CI delar --slow på flera jobb")
    parser.addoption("--plan", default=None, metavar="FIL",
                     help="körningens plan (tests/urval.py): tiderna att dela efter, och testerna som hoppas över")
    parser.addoption("--resultat", default=None, metavar="FIL",
                     help="skriv varje tests utfall, tid och vad det läste till FIL (CI: beviset, tests/urval.py)")


def _shard(config) -> tuple[int, int] | None:
    value = config.getoption("--shard")
    if not value:
        return None
    try:
        i, n = (int(x) for x in value.split("/"))
    except ValueError:
        raise pytest.UsageError(f"--shard {value}: skriv I/N, t.ex. 2/3") from None
    if not 1 <= i <= n:
        raise pytest.UsageError(f"--shard {value}: I ska vara 1–N")
    return i, n


def _deselect_other_shards(config, items) -> None:
    """`--shard I/N`: testerna delas efter uppmätt tid (`tider.split`, samma i varje jobb), och delens långa tester går
    först; delarna tillsammans är alla testerna, var och ett en gång (tests/test_tider.py). Med `--plan` räknas tiderna ur
    planen, och de som planen hoppar över är borta innan resten delas."""
    shard = _shard(config)
    config._k114_insamlade = [item.nodeid for item in items]
    fil = config.getoption("--plan")
    plan = json.loads(Path(fil).read_text(encoding="utf-8")) if fil else {"hoppa": {}, "tider": tider.load()}
    if shard is None and not plan["hoppa"]:
        return
    i, n = shard or (1, 1)
    times = plan["tider"]
    tests = [(item.nodeid, tider.seconds(item.nodeid, "slow" in item.keywords, times)) for item in items
             if item.nodeid not in plan["hoppa"]]
    mine = tider.split(tests, n)[i - 1]
    drop = [item for item in items if item.nodeid not in mine]
    if drop:
        config.hook.pytest_deselected(items=drop)
    keep = {item.nodeid: item for item in items if item.nodeid in mine}
    items[:] = [keep[name] for name in tider.order([t for t in tests if t[0] in mine])]


@pytest.hookimpl(tryfirst=True)          # före `-m`, som väljer efter markörerna
def pytest_collection_modifyitems(config, items):
    for item in items:
        if "slow" in item.keywords and _touches_ui(item):
            item.add_marker(pytest.mark.ui)
    _deselect_other_shards(config, items)
    if config.getoption("--slow"):
        return
    skip = pytest.mark.skip(reason="långsamt test, kör med --slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


class _SilentStream:
    """`sounddevice.OutputStream` utan högtalare: tar emot strömmen och spelar ingenting."""

    def __init__(self, *args, **kwargs):
        self.active = False

    def start(self):
        self.active = True

    def stop(self):
        self.active = False

    def close(self):
        self.active = False


def _silence() -> None:
    """Testerna spelar inget ljud (menymusiken, rösterna, ljuden): `afplay` och `say` (utom `say -o`, som
    skriver en fil) byts mot tysta skript först i PATH, och sounddevices ström mot en tyst. `K114_LJUD=1`
    låter ljudet vara."""
    import os
    import shutil
    import tempfile
    if os.environ.get("K114_LJUD") == "1":
        return
    try:
        import sounddevice
        sounddevice.OutputStream = _SilentStream
    except Exception:                                   # noqa: BLE001 – utan sounddevice är det redan tyst
        pass
    if os.environ.get("K114_TYST_PATH"):                # arbetarna (xdist) ärver PATH med skripten
        return
    d = tempfile.mkdtemp(prefix="k114-tyst-")
    real_say = shutil.which("say")
    with open(os.path.join(d, "afplay"), "w") as f:
        f.write("#!/bin/sh\nexit 0\n")
    with open(os.path.join(d, "say"), "w") as f:
        f.write("#!/bin/sh\nfor a in \"$@\"; do case \"$a\" in -o|-o*|--output-file*) "
                + (f'exec "{real_say}" "$@";; ' if real_say else "exit 1;; ") + "esac; done\nexit 0\n")
    for name in ("afplay", "say"):
        os.chmod(os.path.join(d, name), 0o755)
    os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
    os.environ["K114_TYST_PATH"] = d


class _Lyssna:
    """`--resultat` i den process som kör testerna: vad varje test läste (`beroenden.Lyssnare`), fäst vid dess sista rapport."""

    def __init__(self):
        self.lyssnare = beroenden.Lyssnare()
        self.lyssnare.starta()

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item, nextitem):
        self.lyssnare.borja(item.nodeid)
        return (yield)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        if call.when == "teardown":
            report.k114 = json.dumps(self.lyssnare.sluta())
        return report

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionfinish(self, session):
        self.lyssnare.stang()
        if hasattr(session.config, "workeroutput"):
            session.config.workeroutput["k114_insamlade"] = getattr(session.config, "_k114_insamlade", [])


class _Resultat:
    """`--resultat FIL` i huvudprocessen: utfallet per test. Grönt är bara det som gick igenom i alla tre stegen."""

    def __init__(self, config, path: str):
        self.config, self.path, self.t0 = config, Path(path), time.monotonic()
        self.tester: dict[str, dict] = {}
        self.lasare: dict[str, set[str]] = {}
        self.insamlade: list[str] = []

    def pytest_runtest_logreport(self, report):
        r = self.tester.setdefault(report.nodeid, {"utfall": "", "s": 0.0, "slow": False, "egna": [], "oklart": True, "steg": set()})
        r["s"] = round(r["s"] + report.duration, 2)
        r["slow"] = r["slow"] or "slow" in report.keywords
        r["steg"].add(report.when)
        if report.outcome != "passed" and r["utfall"] != "failed":
            r["utfall"] = report.outcome
        if extra := getattr(report, "k114", None):
            x = json.loads(extra)
            r["egna"], r["oklart"] = x["o"], x["p"]
            for fil, vad in x["m"]:
                self.lasare.setdefault(fil, set()).add(vad)

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error):
        self.insamlade = getattr(node, "workeroutput", {}).get("k114_insamlade") or self.insamlade

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, exitstatus):
        shard = _shard(self.config) or (1, 1)
        for r in self.tester.values():
            if r.pop("steg") != {"setup", "call", "teardown"} and not r["utfall"]:
                r["utfall"] = "failed"                  # arbetaren dog mitt i
            r["utfall"] = r["utfall"] or "passed"
        self.path.write_text(json.dumps({
            "del": shard[0], "av": shard[1], "kod": int(exitstatus), "s": round(time.monotonic() - self.t0, 1),
            "insamlade": sorted(self.insamlade or getattr(self.config, "_k114_insamlade", [])), "tester": self.tester,
            "lasare": {f: sorted(v) for f, v in sorted(self.lasare.items())}}, ensure_ascii=False), encoding="utf-8")


def pytest_configure(config):
    _silence()
    if config.getoption("--resultat"):
        controller = not hasattr(config, "workerinput")
        if controller:                                  # arbetarnas rapporter når huvudprocessen
            config.pluginmanager.register(_Resultat(config, config.getoption("--resultat")))
        if not controller or not config.getoption("numprocesses", None):
            config.pluginmanager.register(_Lyssna())


@pytest.fixture(autouse=True)
def weapons_free(request, monkeypatch):
    """Torpedrummets fråga om vapen i fredstid (`FiringMixin._weapons_hold`) är av i testerna, som
    mest skjuter i Kubascenariot för att pröva eldledningen. `@pytest.mark.weapons_hold` slår på den."""
    if "weapons_hold" in request.keywords:
        return
    from sim.stations.torpedo_room.firing import FiringMixin
    monkeypatch.setattr(FiringMixin, "_weapons_hold", lambda self, type_key: False)


@pytest.fixture(autouse=True)
def fate_of_the_number(monkeypatch):
    """Världarnas öde (UT7) dras ur numret utan det hemliga talet: annars kom kriget av sig självt i ett slumpat prov."""
    if (m := sys.modules.get("server.varldslaget")) is not None and hasattr(m, "new_secret"):
        monkeypatch.setattr(m, "new_secret", lambda: "")


@pytest.fixture
def perfect_torpedoes(monkeypatch):
    """Egna torpeder utan gyrofel, blindgångare och förtidsdetonationer: för tester av geometri och
    rapporter som annars skulle bero på slumpen."""
    from sim import weapons
    monkeypatch.setattr(weapons, "GYRO_SIGMA_DEG", 0.0)
    monkeypatch.setattr(weapons, "DUD_P", 0.0)
    monkeypatch.setattr(weapons, "PREMATURE_P", 0.0)
