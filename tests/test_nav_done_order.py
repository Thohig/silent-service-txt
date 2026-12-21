"""Kurs, fart och djup som blir klara i samma sekund rapporteras i fast ordning (granskningen av 7.3, 2026-12-21):
`NavigationStation._pending` är en mängd, och dess ordning följde PYTHONHASHSEED, så fingeravtrycket skilde mellan
processer (ovning-kort frö 0, t = 1227: nav.depth.done och nav.course.done i omvänd ordning)."""
import random

from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.station import PENDING_ORDER


class _Backwards(set):
    """En mängd som går baklänges: som en hashordning där djupet kommer före kursen."""

    def __iter__(self):
        return iter(sorted(super().__iter__(), key=PENDING_ORDER.index, reverse=True))


def test_orders_done_in_the_same_second_are_reported_in_a_fixed_order():
    g = Game(build_scenario("ovning", random.Random(0)), seed=0, warm_up=False)
    nav = g.station(NavigationStation)
    s = g.boat.state
    s.ordered_course, s.ordered_speed, s.ordered_depth = s.course, s.speed, s.depth
    said = []
    nav.say = lambda type_, data=None, **kw: said.append(type_)
    nav._pending = _Backwards({"depth", "course", "speed"})
    s.ordered_astern = s.astern
    assert not s.changing()
    nav.update()
    done = [k for k in said if k.endswith(".done")]
    assert done == ["nav.course.done", "nav.speed.done", "nav.depth.done"]
