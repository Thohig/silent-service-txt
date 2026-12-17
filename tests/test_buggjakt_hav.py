"""Regressionstester från buggjakten (hav): den amerikanska ubåtens hörande och färjan i Clyde."""
import random

from sim.arctic import LISTEN_S, US_DETECT_S, DriftStation, EnemySub, SubmarineAI
from sim.clyde import ClydeTraffic
from sim.environment import ArcticProfile, Environment
from sim.geo import distance
from sim.ice import IceField
from sim.ownship import OwnShip
from sim.scenario import build_scenario
from sim.ship import ShipState
from sim.traffic import MerchantAI
from sim.world import World


def _sub_world(range_nm, own_speed, seed):
    ice = IceField(random.Random(seed), drift_kn=0.0)
    ice.thickness[:] = 3.0
    ice.draft[:] = 3.0
    ice.next_source_t = 10**9
    env = Environment(profile=ArcticProfile(), ice=ice, current_kn=0.0)
    own = OwnShip(ShipState(x=10, y=10, course=0, speed=own_speed, depth=150, max_depth=400))
    station = DriftStation("ST", 10, 18)
    us = EnemySub("SSN1", ShipState(x=10 + range_nm, y=10, course=0, speed=4, depth=150,
                                    max_speed=25, accel=0.05, turn_rate=1.5))
    w = World(boats=[own], contacts=[station, us], env=env, rng=random.Random(seed))
    ai = SubmarineAI(us, random.Random(seed), station)
    ai.state = "patrol"
    w.ais.append(ai)
    return w, ai


def test_us_sub_detect_time_is_counted_in_seconds():
    """US_DETECT_S är sekunder hörda i följd: en bullrig båt nära ger pejling efter ~150 s, inte 30."""
    assert US_DETECT_S == 150 and LISTEN_S == 5
    for seed in range(1, 4):
        w, ai = _sub_world(0.3, 20, seed)
        w.own.state.order_speed(20)
        trail_t = None
        for _ in range(300):
            w.tick()
            if ai.state == "trail":
                trail_t = w.time
                break
        assert trail_t is not None
        assert US_DETECT_S - 2 * LISTEN_S <= trail_t <= US_DETECT_S + 2 * LISTEN_S
        assert ai._heard_for >= US_DETECT_S


def test_clyde_in_has_no_ferry_at_night():
    """clyde-in börjar 01:20: färjan Wemyss Bay–Rothesay går bara till 21:45 och ligger inte ute."""
    for seed in range(1, 13):
        sc = build_scenario("clyde-in", random.Random(seed))
        traffic = next(s for s in sc.world.spawners if isinstance(s, ClydeTraffic))
        ferry = traffic.tdef.lanes[2]
        assert ferry.name == "färjan"
        assert ferry not in traffic._start_lanes(sc.world)
        for ai in sc.world.ais:
            if isinstance(ai, MerchantAI):
                assert distance(*ai.target, *ferry.end) > 1.0, seed
