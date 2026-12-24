"""En station är byggd av flera delar (mixins) och `Station`. Ett namn får inte vara en metod i en del och ett fält i en annan: RA1:s
`_confirm_asked` var en metod där `Station.confirm_once` har en dict, och radion kraschade på sin första fråga (2026-12-24)."""
import ast
import inspect
import textwrap

import pytest

from sim.stations import DEFAULT_STATIONS


def _fields(cls: type) -> set[str]:
    """Namnen klassen själv sätter på `self`, eller läser med getattr(self, "namn", …)."""
    out = set()
    for n in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(cls)))):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self" and isinstance(n.ctx, ast.Store):
            out.add(n.attr)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getattr" and len(n.args) == 3 \
                and isinstance(n.args[0], ast.Name) and n.args[0].id == "self" and isinstance(n.args[1], ast.Constant):
            out.add(n.args[1].value)
    return out


@pytest.mark.parametrize("station", DEFAULT_STATIONS, ids=lambda s: s.__name__)
def test_no_part_of_a_station_names_a_method_like_anothers_field(station):
    parts = [c for c in station.__mro__ if c.__module__.startswith("sim.")]
    fields = {f: c.__name__ for c in parts for f in _fields(c)}
    clash = {name: (c.__name__, fields[name]) for c in parts for name, v in vars(c).items()
             if inspect.isfunction(v) and name in fields}
    assert clash == {}
