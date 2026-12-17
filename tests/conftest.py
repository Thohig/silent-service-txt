"""Långsamma tester (`@pytest.mark.slow`: hela spel, statistik över frön, uppvärmning,
gränssnitt) körs bara med `--slow`. Ett långsamt test som rör gränssnittet (`run_test`, `SubApp`, något ur
`ui/` eller `web/`) får också markören `ui`, så att `tests/valj.py` kan välja det ena eller det andra
(`-m "slow and ui"`, `-m "slow and not ui"`)."""
import ast
import inspect
import re

import pytest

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


@pytest.hookimpl(tryfirst=True)          # före `-m`, som väljer efter markörerna
def pytest_collection_modifyitems(config, items):
    for item in items:
        if "slow" in item.keywords and _touches_ui(item):
            item.add_marker(pytest.mark.ui)
    if config.getoption("--slow"):
        return
    skip = pytest.mark.skip(reason="långsamt test, kör med --slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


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
