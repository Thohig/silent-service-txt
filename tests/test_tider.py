"""Fördelningen av testerna på delarna i Actions (`--shard I/N`, `tests/tider.py`): varje test körs exakt en gång."""
from __future__ import annotations

import random
import subprocess
import sys
from pathlib import Path

import pytest
import tider

ROOT = Path(__file__).resolve().parents[1]
TESTS = [(f"tests/test_{k % 7}.py::test_{k}", [0.1, 0.1, 3.0, 12.5, 90.0][k % 5]) for k in range(300)]


@pytest.mark.parametrize("n", [1, 3, 5])
def test_the_parts_are_every_test_once_and_even(n):
    parts = tider.split(TESTS, n)
    assert sorted(x for p in parts for x in p) == sorted(t[0] for t in TESTS)
    s = dict(TESTS)
    load = [sum(s[x] for x in p) for p in parts]
    assert max(load) - min(load) <= 90.0
    shuffled = TESTS[:]
    random.Random(1).shuffle(shuffled)
    assert tider.split(shuffled, n) == parts            # jobben räknar var för sig: ordningen spelar ingen roll


@pytest.mark.parametrize("count", [0, 3, 9, 300])
def test_the_order_keeps_every_test_with_the_longest_first(count):
    tests = TESTS[:count]
    out = tider.order(tests)
    assert sorted(out) == sorted(t[0] for t in tests)
    s = dict(tests)
    long = [x for x in out if s[x] >= tider.FIRST_S]
    assert out[:len(long)] == long
    assert [x for x in out if s[x] < tider.FIRST_S] == [t[0] for t in tests if t[1] < tider.FIRST_S]
    if count == 300:                                    # en av de längsta till varje arbetare
        assert [s[x] for x in long[0:8:2]] == [90.0] * 4


def test_unknown_tests_get_a_default_and_runs_are_averaged():
    assert tider.seconds("a", True, {"a": 3.0}) == 3.0
    assert tider.seconds("b", True, {"a": 3.0}) == tider.DEFAULT_SLOW_S
    assert tider.seconds("b", False, {}) == tider.DEFAULT_FAST_S
    assert tider.merge([[{"a": 1.0, "borta": 1.0}], [{"a": 1.0, "ny": 1.5}]]) == {"a": 1.0, "ny": 1.5}


def test_a_slow_runner_does_not_make_its_tests_look_long():
    """Tre körningar med testerna olika delade, löparna olika snabba: proportionerna mellan testerna blir de rätta."""
    true = {f"t{k}": 5.0 + 3.0 * k for k in range(40)}
    rng, runs = random.Random(2), []
    for _ in range(3):
        names = sorted(true)
        rng.shuffle(names)
        runs.append([{k: true[k] * v for k in names[i::4]} for i, v in enumerate((0.7, 1.0, 1.2, 1.7))])
    got = tider.merge(runs)
    ratio = [got[k] / true[k] for k in true]
    assert max(ratio) / min(ratio) < 1.05


def test_a_part_that_fell_at_once_does_not_stop_the_plan():
    """Minst hälften av en dels långsamma tester på 0,0 s (en trasig import): farten blev 0, och varje plan föll, också på main."""
    bra = {f"t{k}": 10.0 for k in range(6)}
    trasig = {f"t{k}": 0.0 if k < 4 else 10.0 for k in range(6)}
    got = tider.merge([[bra], [bra], [trasig]])
    assert set(got) == set(bra) and all(0 < s < 100 for s in got.values())


def _collected(*args: str) -> list[str]:
    r = subprocess.run([sys.executable, "-m", "pytest", "-n0", "--slow", "--collect-only", "-q", *args],
                       cwd=ROOT, capture_output=True, text=True, check=True)
    return [x for x in r.stdout.splitlines() if "::" in x]


@pytest.mark.slow
def test_the_real_suite_is_split_with_every_test_once():
    """Hela sviten genom conftest, med lika många delar som en hel svit (`urval.DELAR`)."""
    import urval
    parts = list(range(1, urval.DELAR + 1))
    every = _collected()
    assert len(every) == len(set(every)) > 2000
    split = [x for i in parts for x in _collected("--shard", f"{i}/{len(parts)}")]
    assert sorted(split) == sorted(every)
