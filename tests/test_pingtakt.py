"""Larmet "pingtakten har ökat kraftigt" gäller en och samma sändare (AN2, utläggning 15): två eskorter i nästan samma
bäring är inte en jagare i anfall, och den som verkligen ökar takten larmas som förut."""
import random

import pytest

from sim.events import HuntSigns, ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.sonar import TransientHeard
from sim.stations.sonar_room import FAST_PING_S, PING_LAYER_DB, PING_NEAR_RL, SonarRoom

SEEDS = range(20)
NEAR = PING_NEAR_RL + 5

# Pingarna sonaren hörde när larmet kom falskt i Norska havet (frö 5, 11 och 14; ingen jagare hade kontakt): (sekund, bäring,
# mottagen nivå, sändaren i sanningen, beteckningen). Båten låg under skiktet. Med den gamla regeln ger de alla tre larm.
FALSE_ALARMS = {
    5: (
        (42, 294.5, 149.0, "U12E2", "S-16"), (43, 271.0, 147.2, "U11E2", None), (56, 292.7, 143.6, "U11E1", None),
        (59, 271.5, 147.3, "U11E2", None), (60, 292.5, 149.3, "U12E2", "S-16"), (75, 272.4, 147.3, "U11E2", "S-22"),
        (79, 293.6, 143.6, "U11E1", None), (79, 292.1, 149.6, "U12E2", "S-16"), (92, 271.4, 147.3, "U11E2", "S-22"),
        (96, 293.2, 149.8, "U12E2", "S-16"), (99, 293.1, 143.6, "U11E1", None), (111, 273.4, 147.2, "U11E2", "S-22"),
        (112, 292.9, 150.0, "U12E2", "S-16"), (120, 294.0, 143.5, "U11E1", None),),
    11: (
        (0, 248.2, 109.5, "U9E2", None), (4, 223.7, 137.5, "U10E2", None), (6, 247.7, 136.7, "U10E1", None),
        (7, 253.0, 110.9, "PD1", None), (7, 262.8, 115.1, "U5E1", None), (7, 266.4, 113.5, "PD3", None), (8, 257.2, 116.9, "U5E2", None),
        (13, 254.5, 109.2, "U9E1", None), (14, 232.4, 113.4, "U8E2", None), (17, 266.3, 113.5, "PD3", None),
        (20, 234.5, 115.4, "U8E1", None), (23, 248.7, 109.6, "U9E2", None), (23, 246.0, 136.9, "U10E1", None),
        (27, 267.1, 113.6, "PD3", None), (27, 223.2, 137.6, "U10E2", None), (29, 262.4, 115.2, "U5E1", None),
        (31, 257.1, 117.0, "U5E2", None), (33, 233.2, 113.5, "U8E2", None), (35, 252.5, 109.3, "U9E1", None),
        (37, 265.2, 113.6, "PD3", None), (38, 252.9, 111.1, "PD1", None), (40, 235.6, 115.5, "U8E1", None),
        (40, 246.0, 137.0, "U10E1", None), (46, 248.1, 109.6, "U9E2", None), (48, 264.4, 113.7, "PD3", None),
        (49, 264.3, 115.2, "U5E1", None), (49, 221.4, 137.7, "U10E2", None), (51, 258.1, 117.0, "U5E2", None),
        (52, 233.2, 113.6, "U8E2", None), (56, 254.3, 109.4, "U9E1", None), (57, 246.0, 137.2, "U10E1", None),
        (58, 265.0, 113.7, "PD3", None), (60, 234.4, 115.6, "U8E1", None), (66, 266.2, 113.8, "PD3", None),
        (67, 247.0, 109.7, "U9E2", None), (70, 262.4, 115.3, "U5E1", None), (71, 251.3, 111.2, "PD1", None),
        (71, 231.0, 113.7, "U8E2", None), (72, 219.2, 137.8, "U10E2", None), (73, 257.3, 117.1, "U5E2", None),
        (74, 267.8, 113.8, "PD3", None), (75, 247.8, 137.3, "U10E1", None), (76, 251.9, 109.4, "U9E1", None),
        (81, 235.8, 115.7, "U8E1", None), (85, 266.7, 113.8, "PD3", None), (87, 248.5, 109.8, "U9E2", None),
        (89, 231.5, 113.8, "U8E2", None), (90, 261.9, 115.3, "U5E1", None), (93, 258.7, 117.2, "U5E2", None),
        (93, 266.4, 113.8, "PD3", None), (93, 244.9, 137.5, "U10E1", None), (93, 220.3, 137.9, "U10E2", None),
        (97, 252.7, 109.5, "U9E1", None), (101, 253.0, 111.3, "PD1", None), (101, 235.4, 115.8, "U8E1", None),
        (102, 266.4, 113.8, "PD3", None), (105, 230.3, 113.8, "U8E2", None), (108, 246.5, 109.8, "U9E2", None),
        (110, 261.3, 115.4, "U5E1", None), (111, 266.6, 113.9, "PD3", None), (112, 245.0, 137.6, "U10E1", None),
        (116, 258.5, 117.2, "U5E2", None), (120, 252.6, 109.6, "U9E1", None), (121, 267.6, 113.9, "PD3", None),
        (121, 233.3, 113.9, "U8E2", None), (122, 235.4, 115.9, "U8E1", None), (128, 248.9, 109.9, "U9E2", None),
        (130, 243.9, 137.8, "U10E1", None), (132, 264.9, 113.9, "PD3", None), (133, 249.9, 111.4, "PD1", None),
        (133, 262.5, 115.4, "U5E1", None), (136, 259.3, 117.3, "U5E2", None), (138, 229.0, 113.9, "U8E2", None),
        (143, 267.2, 113.9, "PD3", None), (143, 234.5, 116.0, "U8E1", None), (143, 253.5, 109.7, "U9E1", None),
        (148, 246.7, 110.0, "U9E2", None), (149, 243.3, 137.9, "U10E1", None), (153, 265.3, 113.9, "PD3", None),
        (154, 229.8, 114.0, "U8E2", None), (155, 262.5, 115.5, "U5E1", None), (158, 257.4, 117.3, "U5E2", None),
        (163, 266.2, 113.9, "PD3", None), (164, 251.9, 109.7, "U9E1", None), (165, 233.9, 116.1, "U8E1", None),
        (165, 241.1, 138.0, "U10E1", None), (166, 250.1, 111.6, "PD1", None), (168, 247.5, 110.0, "U9E2", None),
        (172, 231.1, 114.1, "U8E2", None), (174, 267.9, 114.0, "PD3", None), (176, 262.7, 115.6, "U5E1", None),
        (178, 256.1, 117.4, "U5E2", None), (182, 241.9, 138.2, "U10E1", None), (185, 268.2, 114.0, "PD3", None),
        (185, 233.5, 116.1, "U8E1", None), (185, 253.3, 109.8, "U9E1", None), (189, 247.1, 110.1, "U9E2", None),
        (190, 230.3, 114.1, "U8E2", None),),
    14: (
        (3, 275.7, 137.6, "U10E2", None), (5, 285.8, 108.6, "U9E2", None), (7, 288.2, 107.2, "U9E1", None),
        (8, 297.0, 135.3, "U10E1", None), (11, 295.2, 115.7, "U8E2", None), (14, 293.9, 113.3, "U8E1", None),
        (20, 320.1, 121.4, "U7E2", None), (25, 297.0, 135.4, "U10E1", None), (25, 276.7, 137.7, "U10E2", None),
        (27, 284.3, 108.7, "U9E2", None), (28, 289.9, 107.2, "U9E1", None), (31, 295.0, 115.8, "U8E2", None),
        (35, 294.9, 113.3, "U8E1", None), (42, 297.4, 135.5, "U10E1", None), (43, 322.1, 121.5, "U7E2", None),
        (46, 276.1, 137.9, "U10E2", None), (48, 288.3, 107.3, "U9E1", None), (50, 283.7, 108.8, "U9E2", None),
        (54, 293.2, 115.8, "U8E2", None), (56, 294.7, 113.4, "U8E1", None), (59, 300.1, 135.6, "U10E1", None),
        (64, 322.7, 121.6, "U7E2", None), (66, 276.5, 138.0, "U10E2", None), (69, 287.5, 107.3, "U9E1", None),
        (73, 284.5, 108.8, "U9E2", None), (76, 294.8, 115.8, "U8E2", None), (77, 298.9, 135.6, "U10E1", None),
        (78, 294.8, 113.4, "U8E1", None), (84, 321.7, 121.7, "U7E2", None), (86, 277.5, 138.1, "U10E2", None),
        (91, 289.3, 107.4, "U9E1", None), (93, 284.9, 108.9, "U9E2", None), (95, 298.1, 135.7, "U10E1", None),
        (98, 293.8, 115.8, "U8E2", None), (99, 295.4, 113.4, "U8E1", None), (105, 323.0, 121.8, "U7E2", None),
        (107, 276.1, 138.3, "U10E2", None), (112, 289.4, 107.5, "U9E1", None), (112, 296.7, 135.8, "U10E1", None),
        (114, 284.1, 108.9, "U9E2", None), (119, 297.2, 113.4, "U8E1", None), (119, 294.9, 115.9, "U8E2", None),
        (127, 320.7, 121.8, "U7E2", None), (129, 276.9, 138.4, "U10E2", None), (130, 299.4, 135.9, "U10E1", None),
        (134, 287.9, 107.5, "U9E1", None), (134, 285.2, 109.0, "U9E2", None), (141, 296.5, 113.5, "U8E1", None),
        (141, 296.7, 115.9, "U8E2", None), (146, 299.4, 136.0, "U10E1", None), (150, 323.1, 121.9, "U7E2", None),
        (150, 276.4, 138.6, "U10E2", None), (155, 288.1, 107.6, "U9E1", None), (155, 285.5, 109.1, "U9E2", None),
        (161, 296.1, 113.5, "U8E1", None), (162, 296.1, 115.9, "U8E2", None), (165, 299.6, 136.1, "U10E1", None),
        (171, 276.3, 138.7, "U10E2", None), (173, 321.3, 122.0, "U7E2", None), (175, 287.3, 107.6, "U9E1", None),
        (175, 283.9, 109.1, "U9E2", None), (182, 297.6, 116.0, "U8E2", None), (184, 296.4, 113.5, "U8E1", None),
        (184, 299.7, 136.2, "U10E1", None),),
}


def _game(seed=1, layer=False):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    for ai in g.world.ais:                        # scenariots egna jagare tiger under provet
        if hasattr(ai, "next_ping"):
            ai.next_ping = 10**9
    hunts, reports = [], []
    g.bus.subscribe(HuntSigns, lambda e: hunts.append(e.t))
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    sonar = g.station(SonarRoom)
    g.world.own.state.depth = g.world.own.state.ordered_depth = sonar.layer_depth() + 40 if layer else 30.0
    return g, sonar, hunts, reports


def _hear(g, sonar, pings, start=100):
    """pings: (sekund, bäring, nivå, beteckning)."""
    for t, bearing, rl, name in sorted(pings, key=lambda p: p[0]):
        g.world.time = start + t
        sonar._on_sound(TransientHeard("ping", bearing, 20.0, name, rl=rl))
    for _ in range(5):
        g.tick()


def _calm(rng, start, end, period, rl, bearing=45.0):
    """En eskort i lugn takt: en ping var period–period + 3 s, bäringen brusar en grad."""
    out, t = [], start
    while t < end:
        out.append((t, bearing + rng.gauss(0, 1), rl, None))
        t += period + rng.randint(0, 3)
    return out


@pytest.mark.parametrize("seed", FALSE_ALARMS)
def test_the_two_escorts_that_gave_the_false_alarm_give_none(seed):
    pings = FALSE_ALARMS[seed]
    assert len({src for _, _, _, src, _ in pings}) >= 2
    g, sonar, hunts, reports = _game(layer=True)
    _hear(g, sonar, [(t, b, rl, name) for t, b, rl, _, name in pings])
    assert not hunts
    assert not [r for r in reports if r.type == "sonar.ping.fast"]


def test_two_escorts_of_different_strength_on_one_bearing_are_no_attack():
    for seed in SEEDS:
        rng = random.Random(seed)
        g, sonar, hunts, _ = _game()
        _hear(g, sonar, _calm(rng, 0, 900, 15, NEAR) + _calm(rng, rng.randint(2, 14), 900, 20, NEAR + 3, 49.0))
        assert not hunts, seed


@pytest.mark.parametrize("db", [4, 6])
def test_two_calm_escorts_on_one_bearing_are_no_attack_when_we_are_hunted(monkeypatch, db):
    """Under pågående jakt räcker två täta pingar av ungefär samma styrka (`PACE_KNOWN_DB`): 4 dB isär är ändå två sändare."""
    for seed in SEEDS:
        rng = random.Random(seed)
        g, sonar, hunts, reports = _game()
        monkeypatch.setattr(g.knowledge, "hunted", lambda *a, **k: True)
        _hear(g, sonar, _calm(rng, 0, 900, 15, NEAR) + _calm(rng, rng.randint(2, 14), 900, 20, NEAR + db))
        assert not hunts and not [r for r in reports if r.type == "sonar.ping.fast"], seed


def test_an_equally_strong_escort_on_the_bearing_does_not_break_into_a_slow_patrol():
    """Lika starka skiljer bara takten dem: den gamla pingaren kommer i den lugna takt som redan hördes."""
    for seed in SEEDS:
        rng = random.Random(seed)
        g, sonar, hunts, _ = _game()
        old = _calm(rng, 0, 100, 30, NEAR)
        _hear(g, sonar, [*old[:3], (old[2][0] - 9, 46.0, NEAR + 0.5, None)])
        assert not hunts, seed


def test_a_hunter_that_speeds_up_is_called_on_the_first_quick_ping():
    """I något enstaka fall råkar den första täta pingen passa i den lugna takten: då kommer larmet på nästa."""
    late = 0
    for seed in SEEDS:
        rng = random.Random(seed)
        g, sonar, hunts, reports = _game()
        calm = _calm(rng, 0, 120, 15, NEAR)
        t = calm[-1][0]
        attack = []
        for k in range(8):
            t += 8 + rng.randint(0, 3)
            attack.append((t, 45.0 + rng.gauss(0, 1), NEAR + 0.4 * k, None))
        _hear(g, sonar, calm + attack)
        assert hunts and hunts[0] in (100 + attack[0][0], 100 + attack[1][0]), seed
        late += hunts[0] != 100 + attack[0][0]
        assert len([r for r in reports if r.type == "sonar.ping.fast"]) == 1, seed
    assert late <= 2


def test_a_hunter_that_speeds_up_beside_another_escort_is_called_at_most_one_ping_later():
    for seed in SEEDS:
        rng = random.Random(seed)
        g, sonar, hunts, _ = _game()
        calm = _calm(rng, 0, 120, 15, NEAR)
        t = calm[-1][0]
        attack = []
        for k in range(8):
            t += 8 + rng.randint(0, 3)
            attack.append((t, 45.0 + rng.gauss(0, 1), NEAR + 0.3 * k, None))
        _hear(g, sonar, calm + attack + _calm(rng, 7, 200, 20, NEAR - 6, 50.0))
        assert hunts and 100 + attack[0][0] <= hunts[0] <= 100 + attack[0][0] + FAST_PING_S, seed


def test_a_dive_through_the_layer_delays_the_alarm_one_ping_at_most():
    """Pingarna blir ett skikt svagare när vi går under det: nästa ping på den nya nivån räcker."""
    g, sonar, hunts, _ = _game()
    rl = PING_NEAR_RL + 10
    _hear(g, sonar, [(t, 45.0, rl, None) for t in (0, 16, 33)] + [(t, 45.0, rl - PING_LAYER_DB, None) for t in (42, 51, 60)])
    assert hunts and hunts[0] <= 100 + 51


def test_a_very_close_hunter_whose_strength_swings_is_still_called():
    g, sonar, hunts, _ = _game()
    _hear(g, sonar, [(0, 45.0, 160.0, None), (16, 50.0, 161.0, None), (25, 60.0, 166.0, None), (34, 75.0, 162.0, None)])
    assert hunts and hunts[0] == 125


def test_a_game_saved_before_the_change_goes_on_and_calls_the_hunter():
    g, sonar, hunts, _ = _game()
    _hear(g, sonar, [(t, 45.0, NEAR, None) for t in (0, 16)])
    for p in sonar._pings.values():
        p.pop("heard")                            # sparad före ändringen
    _hear(g, sonar, [(t, 45.0, NEAR, None) for t in (25, 34)])
    assert hunts and hunts[0] <= 134


def test_the_patrol_boat_in_its_attack_is_called():
    """Sundet frö 5011: patrullbåten (196 dB) på 0,2–0,06 nm, båten på 100 m under skiktet. Styrkan stiger 2–4 dB per ping."""
    g, sonar, hunts, _ = _game(layer=True)
    _hear(g, sonar, [(0, 45.0, 137.5, None), (9, 46.0, 139.2, None), (18, 47.0, 141.2, None), (28, 48.0, 144.2, None), (36, 50.0, 148.4, None)])
    assert hunts and hunts[0] <= 118


def test_an_eager_hunter_that_goes_from_patrol_to_pursuit_is_called():
    """12–15 s mellan pingarna: inte alla är täta, men hans egna lugna mellanrum får inte göra honom till två."""
    late = 0
    for seed in range(100):
        rng = random.Random(seed)
        g, sonar, hunts, _ = _game()
        calm = _calm(rng, 0, 100, 24, NEAR)
        t, quick, first = calm[-1][0], [], None
        for k in range(20):
            gap = 12 + rng.randint(0, 3)
            t += gap
            first = first or (t if gap <= FAST_PING_S else None)
            quick.append((t, 45.0 + rng.gauss(0, 1), NEAR + 0.1 * k, None))
        _hear(g, sonar, calm + quick)
        assert hunts, seed
        late += hunts[0] - 100 - first > 30
    assert late <= 10                   # före rättelsen omkring en av fem


def test_a_dive_through_the_layer_at_any_moment_of_the_attack():
    for seed in range(60):
        rng = random.Random(seed)
        g, sonar, hunts, _ = _game()
        o, layer = g.world.own.state, sonar.layer_depth()
        calm = _calm(rng, 0, 100, 15, PING_NEAR_RL + 14)
        t, dive = calm[-1][0], calm[-1][0] + rng.randint(0, 30)
        pings, first = calm, t + 8
        for _k in range(8):
            t += 8 + rng.randint(0, 3)
            pings.append((t, 45.0 + rng.gauss(0, 1), PING_NEAR_RL + 14, None))
        for t, b, rl, name in pings:
            under = t >= dive
            o.depth = o.ordered_depth = layer + 40 if under else 30.0
            g.world.time = 100 + t
            sonar._on_sound(TransientHeard("ping", b, 20.0, name, rl=rl - (PING_LAYER_DB if under else 0)))
        for _ in range(3):
            g.tick()
        assert hunts and hunts[0] <= 100 + first + FAST_PING_S + 3, seed


@pytest.mark.parametrize("pings", [
    [(0, 45.0, 138.3, None), (10, 46.0, 136.3, None), (18, 47.0, 134.8, None)],         # sundet-in frö 35: 0,18–0,28 nm, på väg förbi
    [(0, 45.0, 139.0, None), (11, 46.0, 141.6, None)]])                                  # två pingar på 0,14 och 0,10 nm, sedan laddningarna (som i Clyde frö 45)
def test_the_patrol_boat_that_starts_on_top_of_us_is_called_on_its_second_ping(monkeypatch, pings):
    """Vet besättningen redan att vi är jagade väntar sonar inte på en tredje ping (slutgranskningen av utläggning 15)."""
    for known in (True, False):
        g, sonar, _, _ = _game(layer=True)
        monkeypatch.setattr(g.knowledge, "hunted", lambda *a, known=known, **k: known)
        _hear(g, sonar, pings[:2])
        assert any(p["fast"] for p in sonar._pings.values()) is known
