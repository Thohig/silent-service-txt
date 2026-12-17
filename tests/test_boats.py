"""Båtarna (`World.boats`): sanningslagret tar båten som argument och når aldrig "den" egna ubåten
genom världen. `World.own` (första båten) finns bara för tester och verktyg."""
import ast
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "sim"
# världens hjälpare som räknar från en båt: i `sim/` alltid med båten (boat=… eller som argument)
BOAT_HELPERS = {"true_range": 2, "true_bearing": 2, "in_sight": 3, "tl_to_own": 4, "raw_signal_excess": 2,
                "background_at_own": 1, "_hunting_us": 3, "_outside_area": 2, "_in_fjord": 1,
                "masts_clear": 2, "ice_view": 2, "baffle_loss": 4,
                "launch_torpedo": 5, "launch_decoy": 2,
                "glitter_factor": 2, "check": 2,
                "partner_report": 4, "torpedo_report": 3, "periscope_view": 3}

WORLD_METHODS = {"true_range", "true_bearing", "in_sight", "tl_to_own", "raw_signal_excess", "background_at_own",
                 "_hunting_us", "_outside_area", "_in_fjord"}


def _world_like(node: ast.AST) -> bool:
    """`world`, `w`, `self.world`, `game.world`, `self.game.world` …"""
    if isinstance(node, ast.Name):
        return node.id in ("world", "w")
    return isinstance(node, ast.Attribute) and node.attr == "world"


def _violations():
    out = []
    for path in sorted(SIM.rglob("*.py")):
        tree = ast.parse(path.read_text())
        rel = path.relative_to(SIM.parent)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "own" and _world_like(node.value):
                out.append(f"{rel}:{node.lineno} world.own")
            if path.name == "world.py" and isinstance(node, ast.Attribute) and node.attr == "own" \
                    and isinstance(node.value, ast.Name) and node.value.id == "self":
                out.append(f"{rel}:{node.lineno} self.own")
            if isinstance(node, ast.Call):
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
                if name in WORLD_METHODS and not (isinstance(f, ast.Attribute) and _world_like(f.value)):
                    continue                    # en stations egen metod med samma namn
                if name in BOAT_HELPERS and not any(k.arg == "boat" for k in node.keywords):
                    if len(node.args) < BOAT_HELPERS[name]:     # båten som sista argument
                        out.append(f"{rel}:{node.lineno} {name} utan båt")
    return out


def test_sim_never_reaches_the_boat_through_the_world():
    bad = _violations()
    assert not bad, "\n".join(bad)
