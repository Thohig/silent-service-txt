"""Långsamma tester (`@pytest.mark.slow`: hela spel, statistik över frön, uppvärmning,
gränssnitt) körs bara med `--slow`. Ett långsamt test som rör gränssnittet (`run_test`, `SubApp`, något ur
`ui/` eller `web/`) får också markören `ui`, så att `tests/valj.py` kan välja det ena eller det andra
(`-m "slow and ui"`, `-m "slow and not ui"`)."""
import ast
import inspect
import re
from pathlib import Path

import pytest
import tider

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
    parser.addoption("--tider", default=None, metavar="FIL",
                     help="skriv testernas tider till FIL (CI: underlaget till tests/tider.json, tests/tider.py)")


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
    först; delarna tillsammans är alla testerna, var och ett en gång (tests/test_tider.py)."""
    shard = _shard(config)
    if shard is None:
        return
    i, n = shard
    times = tider.load()
    tests = [(item.nodeid, tider.seconds(item.nodeid, "slow" in item.keywords, times)) for item in items]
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


class _Times:
    """`--tider FIL`: sekunderna per test (med fixturerna) till filen, de som `tests/tider.json` ska ha."""

    def __init__(self, path: str):
        self.path, self.times, self.slow = Path(path), {}, set()

    def pytest_runtest_logreport(self, report):
        self.times[report.nodeid] = self.times.get(report.nodeid, 0.0) + report.duration
        if "slow" in report.keywords:
            self.slow.add(report.nodeid)

    def pytest_sessionfinish(self):
        tider.write(self.path, {k: s for k, s in self.times.items() if k in self.slow or s >= tider.MIN_S})


def pytest_configure(config):
    _silence()
    if config.getoption("--tider") and not hasattr(config, "workerinput"):    # arbetarnas rapporter når huvudprocessen
        config.pluginmanager.register(_Times(config.getoption("--tider")))


@pytest.fixture(autouse=True)
def weapons_free(request, monkeypatch):
    """Torpedrummets fråga om vapen i fredstid (`FiringMixin._weapons_hold`) är av i testerna, som
    mest skjuter i Kubascenariot för att pröva eldledningen. `@pytest.mark.weapons_hold` slår på den."""
    if "weapons_hold" in request.keywords:
        return
    from sim.stations.torpedo_room.firing import FiringMixin
    monkeypatch.setattr(FiringMixin, "_weapons_hold", lambda self, type_key: False)


@pytest.fixture
def perfect_torpedoes(monkeypatch):
    """Egna torpeder utan gyrofel, blindgångare och förtidsdetonationer: för tester av geometri och
    rapporter som annars skulle bero på slumpen."""
    from sim import weapons
    monkeypatch.setattr(weapons, "GYRO_SIGMA_DEG", 0.0)
    monkeypatch.setattr(weapons, "DUD_P", 0.0)
    monkeypatch.setattr(weapons, "PREMATURE_P", 0.0)
