"""Ett obesvarat förslag dras tillbaka när en station nu säger nej till det (jagad frö 61, 2026-11-24:
maskin föreslog turbin, reaktorn snabbstoppade, och ja gav 'turbinen kan inte köras')."""
import random

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario


def _game():
    g = Game(build_scenario("jagad", random.Random(61)), seed=61, warm_up=False)
    seen = []
    g.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    return g, seen


def test_turbine_suggestion_is_withdrawn_after_a_scram():
    g, seen = _game()
    g.suggestion = ("djup 110, turbin, fart 9", "Föreslår att vi lättar.", g.now)
    g.tick()
    assert g.active_suggestion() is not None          # reaktorn i drift: förslaget står
    g.world.own.sys.reactor = "scram"
    g.tick()
    assert g.active_suggestion() is None
    assert any(r.type == "order.suggestion_dropped" and "turbin" in r.text for r in seen)
    g.command("ja")
    assert not any(r.type == "eng.refused" for r in seen)


def test_suggestion_without_turbine_stands_after_a_scram():
    g, seen = _game()
    g.world.own.sys.reactor = "scram"
    g.suggestion = ("fart 3", "Föreslår fart 3.", g.now)
    g.tick()
    assert g.active_suggestion() is not None
    assert not any(r.type == "order.suggestion_dropped" for r in seen)


def test_restart_is_suggested_again_after_a_second_scram():
    """Förlusterna i världspatrullen (2026-12-20): ett nytt snabbstopp under uppstarten, och ordern `starta reaktorn`
    stod kvar som bestående, så maskin föreslog aldrig omstart igen (båten smög på batteriet i 6 h)."""
    g, seen = _game()
    g.world.own.scram("tryckvåg")
    g.command("starta reaktorn")
    assert g.world.own.sys.reactor == "starting"
    for _ in range(5):
        g.tick()
    assert g.suggestion_redundant("starta reaktorn", g.now)       # uppstarten pågår: ordern gäller
    g.world.own.scram("tryckvåg")
    assert not g.suggestion_redundant("starta reaktorn", g.now)
    for _ in range(30):
        g.tick()
    assert any(r.type == "eng.suggest.restart" and r.t_due >= g.now - 30 for r in seen)
