"""Jakten går att undkomma (förlusterna i världspatrullen, 2026-12-20): områdets jagare bryter en jakt de inte kommer
någon vart med (`DestroyerAI.give_up_s`, `patterns`) och går hem med sin grupp (`WorldTheatre._broken_off`).
Scenariernas jagare har inga sådana gränser."""
import random

from sim.enemy import DestroyerAI, Datum
from sim.entities import Vessel
from sim.game import Game
from sim.scenario import build_scenario
from sim.ship import ShipState
from sim.theatre import HunterGroup


class _World:
    """Det `_decide` och fällningen behöver: tid, uppdraget, laddningarna och transienterna."""

    def __init__(self):
        self.time, self.mission, self.charges, self.transients = 0, {}, [], []
        self.rng = random.Random(1)
        self.epoch = None                       # som i scenarierna: ingen epok som räknar angreppen

    def emit(self, tr):
        self.transients.append(tr)


def _destroyer() -> DestroyerAI:
    v = Vessel("X1", "destroyer", ShipState(x=0.0, y=0.0, course=0.0, speed=15.0, turn_rate=2.0, accel=0.3,
                                             max_speed=32), side="enemy")
    ai = DestroyerAI(v, random.Random(1))
    ai.roe = "lethal"
    return ai


def _hold(ai: DestroyerAI, w: _World, seconds: int, x: float = 2.0) -> None:
    """Jagaren har ubåten (färsk kontakt, skarpt datum) `x` nm bort, utan att komma in, i `seconds` s."""
    for _ in range(seconds):
        w.time += 1
        ai.last_contact_t = w.time
        if ai.gave_up_t is None:
            ai.datum = Datum(x, 0.0, 200.0, 0.1, w.time)
        ai._decide(w)


def test_a_scenario_destroyer_never_gives_up():
    ai, w = _destroyer(), _World()
    _hold(ai, w, 6 * 3600)
    assert ai.gave_up_t is None and ai.state == "attack" and ai.datum is not None


def test_a_world_destroyer_that_cannot_close_gives_up_and_takes_no_new_datum():
    ai, w = _destroyer(), _World()
    ai.give_up_s = 1800
    _hold(ai, w, 1799)
    assert ai.gave_up_t is None and ai.state == "attack"
    _hold(ai, w, 3)
    assert ai.gave_up_t is not None and ai.datum is None and ai.state == "patrol"
    assert w.mission["enemy_gave_up"] == 1
    ai._set_datum(w, 1.0, 1.0, 100.0, 0.1, fix=True)
    ai.start_hunt(1.0, 1.0, 100.0, 0.5, t=w.time)
    assert ai.datum is None and not ai.aware()


def test_coming_in_and_dropping_starts_the_time_over_and_the_charges_run_out():
    ai, w = _destroyer(), _World()
    ai.give_up_s, ai.patterns = 1800, 2
    _hold(ai, w, 1700)
    _hold(ai, w, 1, x=0.05)                    # nära: fäller
    assert ai.attacks == 1 and len(w.charges) == DestroyerAI.CHARGES[1] and ai.patterns == 1
    _hold(ai, w, 1700)
    assert ai.gave_up_t is None                # fällningen började om tiden
    w.time = ai.attack_ready_t
    _hold(ai, w, 1, x=0.05)
    assert ai.attacks == 2 and ai.patterns == 0
    _hold(ai, w, 200)                          # fällt sitt förråd: bryter när den gått ifrån fällningen
    assert ai.gave_up_t is not None and w.mission["enemy_spent"] == 1


def test_a_patrol_or_a_hunting_group_that_broke_off_goes_home():
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    th = g.scenario.theatre
    for _ in range(60):
        g.tick()
    assert th.patrols and all(ai.give_up_s and ai.patterns for p in th.patrols for ai in p.ais)
    p = th.patrols[0]
    p.ais[0].gave_up_t = g.now
    a, b = _destroyer(), _destroyer()
    a.gave_up_t = g.now
    th.hunters.append(HunterGroup([a.vessel, b.vessel], [a, b], g.now + 3600))
    th._broken_off(g.world)
    assert p.leaving and th.hunters[-1].leaving
    assert b.gave_up_t is not None and b.box[0] > th.area and b.search is None


def test_a_picket_on_the_blockade_line_goes_back_to_its_place_and_hunts_again_after_an_hour():
    from sim.campaign import PATTERNS, PICKET_REST_S
    g = Game(build_scenario("karibien", random.Random(1)), seed=1)
    th = g.scenario.theatre
    ai = _destroyer()
    ai.give_up_s, ai.patterns, ai.gave_up_t = 1800, 0, g.now
    th.pickets.append(HunterGroup([ai.vessel], [ai], 10**9))
    th._broken_off(g.world)
    assert not th.pickets[-1].leaving and ai.gave_up_t is not None
    g.world.time = g.now + PICKET_REST_S
    th._broken_off(g.world)
    assert ai.gave_up_t is None and ai.patterns == PATTERNS
