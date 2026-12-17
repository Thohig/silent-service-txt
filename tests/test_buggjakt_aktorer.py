"""Buggjakt (aktörer): den aktiva bojens riktning, grinden i nätet och den slitna trålen."""
import math
import random

from sim import fishing as F
from sim.air import Aircraft, AircraftAI, Sonobuoy
from sim.enemy import Datum, DestroyerAI
from sim.entities import Vessel
from sim.environment import Environment
from sim.game import Game
from sim.geo import bearing_to, distance
from sim.harbor import HarborDefense, Net
from sim.ownship import OwnShip
from sim.scenario import build_scenario
from sim.ship import ShipState
from sim.world import World


# ---------------------------------------------------------------- aktiv boj
def _air_world(seed):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    w = g.world
    w.spawners.clear()
    w.contacts = [v for v in w.contacts if v.side != "neutral"]
    w.ais = [a for a in w.ais if isinstance(a, DestroyerAI)]
    o = w.own.state
    o.depth = o.ordered_depth = 40.0
    p = Aircraft("P9", o.x + 3.0, o.y, 90.0)
    ai = AircraftAI(p, random.Random(seed), w.size_nm, w.time + 3600, (-10.0, 18.0))
    w.contacts.append(p)
    w.ais.append(ai)
    return w, ai


def _ping(w, ai, bx, by, ref):
    b = Sonobuoy("P9B1", bx, by, True, 10**6)
    b.next_ping = 0
    ai.buoys.append(b)
    w.contacts.append(b)
    ai.datum = ref
    for _ in range(20):
        ai._listen(w)
        b.next_ping = 0
        if ai.datum is not ref:
            return ai.datum
    return None


def test_active_buoy_blends_directions_across_north_south():
    """Förra läget i 170° och ubåten i 190° från bojen: skattningen ska ligga söderut, inte i ~34°."""
    hits = 0
    for seed in range(1, 6):
        w, ai = _air_world(seed)
        o = w.own.state
        r = 0.6
        bx, by = o.x - r * math.sin(math.radians(190)), o.y - r * math.cos(math.radians(190))
        ref = Datum(bx + r * math.sin(math.radians(170)), by + r * math.cos(math.radians(170)),
                    100.0, 5.0, w.time)
        d = _ping(w, ai, bx, by, ref)
        if d is None:
            continue
        hits += 1
        brg = bearing_to(bx, by, d.x, d.y)
        assert abs((brg - 180 + 180) % 360 - 180) < 15, brg
    assert hits >= 3


def test_active_buoy_on_the_datum_gives_no_false_direction():
    """Datum på bojen (passiv boj hörde oss): ekot ger ingen riktning, så osäkerheten täcker cirkeln."""
    hits = 0
    for seed in range(1, 9):
        w, ai = _air_world(seed)
        o = w.own.state
        r = 0.6
        bx, by = o.x, o.y + r                    # ubåten rakt söder om bojen
        d = _ping(w, ai, bx, by, Datum(bx, by, 100.0, 0.8, w.time))
        if d is None:
            continue
        hits += 1
        err = distance(d.x, d.y, o.x, o.y)
        assert d.sigma >= r * 0.99
        assert err <= 2 * d.sigma + 0.05
    assert hits >= 4


# ---------------------------------------------------------------- grinden
def _net_world(kind, side):
    env = Environment(current_kn=0.0, background_noise=64.0)
    own = OwnShip(ShipState(x=7.0, y=8.9, course=0, speed=3, depth=30.0, max_depth=400))
    own.sys.propulsion = "electric"
    w = World(boats=[own], env=env, rng=random.Random(1), size_nm=14.0)
    net = Net(y=9.0, x0=6.6, x1=7.4, gate_x=7.0)
    w.spawners.append(HarborDefense(net=net))
    w.contacts.append(Vessel("X1", kind, ShipState(x=7.0, y=9.3, course=180, speed=0), side=side))
    return w, net


def test_trawler_or_patrol_boat_at_the_gate_does_not_open_it():
    for kind, side in (("fishing", "neutral"), ("patrol", "enemy")):
        w, net = _net_world(kind, side)
        for _ in range(200):
            w.tick()
        assert net.caught and w.own.state.y < 9.0, kind


def test_merchant_at_the_gate_still_opens_it():
    w, net = _net_world("merchant", "neutral")
    for _ in range(200):
        w.tick()
    assert not net.caught and w.own.state.y > 9.0


# ---------------------------------------------------------------- trålen
def _into_trawl(g, t):
    own = g.world.own
    tx, ty, td = t.trawl(g.world)
    own.state.x, own.state.y = tx, ty
    own.state.depth = own.state.ordered_depth = td + 5


def test_a_torn_trawl_does_not_snag_us_again_until_a_new_one_is_out():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    t = next(a for a in g.world.ais if isinstance(a, F.Trawler) and a.vessel.kind == "fishing")
    own = g.world.own
    _into_trawl(g, t)
    g.tick()
    assert t.snagged_t is not None
    own.state.speed = own.state.ordered_speed = 5
    for _ in range(F.TRAWL_BREAK_S + 5):
        g.tick()
    assert t.snagged_t is None
    # tillbaka i samma korridor: ingen trål att fastna i
    for _ in range(30):
        _into_trawl(g, t)
        g.tick()
        assert t.snagged_t is None
    # fiskaren har en ny trål ute
    t.trawl_out_t = g.world.time
    _into_trawl(g, t)
    g.tick()
    assert t.snagged_t is not None
