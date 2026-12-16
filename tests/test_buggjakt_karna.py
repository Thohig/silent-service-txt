"""Buggjakt (kärnan): ryska lösningsfrasen, "Menade ni …?" på ja/nej, sammansatta förslag."""
import random
import re

from sim.events import ReportDelivered
from sim.game import Game
from sim.phrases import ru_solution
from sim.reports import Quality
from sim.scenario import build_scenario


def _game(key="kuba", seed=1):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    for _ in range(5):
        g.tick()
    return g, reports


def test_russian_solution_with_unknown_range_has_no_latin():
    for q in (Quality.DALIG, Quality.OSAKER):
        sol = {"quality": int(q), "bearing": 45, "range_nm": 4.0, "range_sigma": 6.0,
               "course": 120, "course_sigma": 60, "speed": 5, "speed_sigma": 10}
        text = ru_solution(sol)
        assert not re.search(r"[A-Za-zÅÄÖåäö]", text), text


def test_yes_and_no_are_never_guessed():
    g, _ = _game()
    for typo in ("utfr", "verkstal", "nejj", "nekj"):
        assert g.registry.guess(typo) is None, typo


def test_misspelled_yes_keeps_the_crews_suggestion():
    g, reports = _game()
    g.suggestion = ("djup 150", "Föreslår djup 150.", g.now)
    g.command("utfr")
    for _ in range(5):          # "Menade ni …?" går genom rapportkön och levereras vid nästa tick
        g.tick()
    assert not [r for r in reports if r.type == "order.did_you_mean"]
    assert g.active_suggestion() is not None and g.active_suggestion()[0] == "djup 150"
    g.command("ja")
    for _ in range(3):
        g.tick()
    assert g.world.own.state.ordered_depth == 150


def test_compound_suggestion_cleared_when_captain_decided_every_part():
    g, _ = _game()
    s = g.world.own.state
    g.suggestion = ("kurs 189, fart 12", "Föreslår kurs 189, fart 12.", g.now)
    g.command("kurs 200")
    assert g.active_suggestion() is not None      # farten är inte avgjord än
    g.command("fart 5")
    assert g.active_suggestion() is None
    g.command("ja")
    assert s.ordered_course == 200 and s.ordered_speed == 5
