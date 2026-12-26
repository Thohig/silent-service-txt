"""Sonarens brus i vattenfallet (SB1): loggen, att den aldrig säger något om ett fartyg, tråden och sparfilen."""
import json
import random

import pytest

from sim import remote, sonar, sonar_view, state, wire
from sim.game import Game
from sim.net import Room
from sim.remote import ProfileItems, SonarItems, SonarTable
from sim.scenario import build_scenario
from sim.sonar_view import SonarView
from sim.stations.sonar_room import SonarRoom

SCENARIOS = ("konvoj-kort", "kuba-kort", "arktis")


def _game(key: str, seed: int = 1) -> Game:
    return Game(build_scenario(key, random.Random(seed)), seed=seed, warm_up=False)


def _sensor(g: Game):
    return g.station(SonarRoom).sensor


def _log(key: str, seed: int, others: str) -> list:
    """Tio minuter med stigande fart i ett givet läge, med hela svepet (`update`), och fartygen som de är, borta eller tätt inpå."""
    g = _game(key, seed)
    w, s = g.world, _sensor(g)
    me = s.me(w)
    if others == "borta":
        w.contacts.clear()
    elif others == "nära":
        for i, v in enumerate(w.contacts):
            v.state.x, v.state.y = me.state.x + 0.2 + 0.01 * i, me.state.y + 0.1
    for t in range(0, 600):
        w.time, me.state.speed = t, 4 + t / 60
        s.update(w, (me.state.x, me.state.y))
    return s.noise_log


@pytest.mark.parametrize("key", SCENARIOS)
@pytest.mark.parametrize("seed", (1, 2, 3))
def test_the_noise_is_the_same_whatever_ships_are_there(key, seed):
    as_is = _log(key, seed, "som de är")
    assert len(as_is) > 3
    assert as_is == _log(key, seed, "borta") == _log(key, seed, "nära")


def test_the_noise_is_three_integers_and_follows_our_speed():
    log = _log("konvoj-kort", 1, "som de är")
    assert all(len(p) == 3 and all(type(x) is int for x in p) for p in log)
    assert log[-1][2] > log[0][2] + 5                       # vi själva låter mer i 14 kn än i 4
    assert len({p[1] for p in log}) <= 3                    # havet är nästan detsamma
    assert all(a[1:] != b[1:] for a, b in zip(log, log[1:]))    # bara ändringarna


def test_under_the_ice_the_background_is_the_ice():
    g = _game("arktis")
    g.tick()
    o = g.boat.state
    assert _sensor(g).noise_log[-1][1] == round(g.world.env.noise_at(o.x, o.y))


def test_an_hour_is_kept_and_the_level_at_its_start():
    assert sonar.NOISE_KEEP_S == sonar_view.KEEP_S
    g = _game("konvoj-kort")
    w, s = g.world, _sensor(g)
    me = s.me(w)
    for t in range(0, 9000, 5):
        w.time, me.state.speed = t, 4 + 10 * (t // 5 % 2)   # ny nivå varje avläsning: det värsta fallet
        s.background = 64.0
        s._log_noise(w)
    log = s.noise_log
    now = 8995
    assert log[0][0] <= now - 3600 < log[1][0] and len(log) <= 722
    n = len(log)
    for t in range(9000, 20000, 5):                         # jämn fart: loggen krymper till en punkt
        w.time, me.state.speed = t, 14
        s._log_noise(w)
    assert len(s.noise_log) == 1 < n


def test_the_view_carries_the_log_and_the_fingerprint_does_not_see_it():
    g = _game("konvoj-kort")
    for _ in range(20):
        g.tick()
    v = g.sonar()
    assert v.noise == tuple(_sensor(g).noise_log) and v.noise
    assert "noise" not in repr(v)                           # kalibrering/fingeravtryck.py hashar repr


def _saved(g: Game) -> Game:
    return state.load(json.loads(json.dumps(state.save(g))))


def _view(t: int, noise: tuple) -> SonarView:
    return SonarView("12:00:00", t, 43200, 0.0, noise=noise)


def test_the_noise_goes_as_additions():
    items, table = SonarItems(), SonarTable()
    pts = tuple((i * 5, 64, 60 + i % 3) for i in range(700))
    sizes = []
    for now, n0, n1 in ((3000, 0, 600), (3005, 0, 601), (3005, 0, 601), (3010, 40, 602), (3015, 602, 603), (3020, 603, 700)):
        v = _view(now, pts[n0:n1])
        p = json.loads(wire.dumps(items.pack(v)))
        sizes.append(len(json.dumps(p["noise"], separators=(",", ":"))))
        assert p["view"]["f"]["noise"] == {"__t": []}        # går i sitt eget fält, inte två gånger
        assert table.unpack(wire.decode(p)) == v
    assert sizes[0] > 5000 and max(sizes[1:4]) < 40
    assert items.pack(_view(3025, pts[603:]))["noise"] == [0, 0, []]


def test_a_reset_sends_the_noise_again(monkeypatch):
    items, table = SonarItems(), SonarTable()
    v = _view(100, ((0, 64, 60), (50, 64, 70)))
    table.unpack(items.pack(v))
    monkeypatch.setattr(SonarItems, "LIMIT", -1)
    p = items.pack(v)
    assert p["reset"] and p["noise"] == [0, 0, [[0, 64, 60], [50, 64, 70]]]
    assert table.unpack(p) == v


def test_no_new_class_reaches_a_page_that_is_already_open():
    """En sida från före bruset kastar "okänd klass på tråden" (`wire.ts`); ett okänt fält låter den vara."""
    g = _game("konvoj-kort")
    for _ in range(30):
        g.tick()
    p = json.loads(wire.dumps(SonarItems().pack(g.sonar())))
    assert all(type(x) is int for q in p["noise"][2] for x in q)
    assert {i[1]["__c"] for i in p["new"]} <= {f"sim.sonar_view:{c}" for c in (
        "HeardMark", "LostMark", "OwnMark", "ContactLine", "TargetTurn", "OwnTurn", "BearingTrace", "TorpedoTrace")}
    p.pop("noise")                                          # och en sida mot en äldre server får ingen logg
    assert SonarTable().unpack(wire.decode(p)).noise == ()
    assert "noise" not in ProfileItems().pack(g.profile())


def test_a_new_connection_gets_the_whole_log():
    room = Room.scenario("konvoj-kort", 1)
    seat = room.take()
    g = room.games[seat.n]
    g.command("fart 14")
    seat.push()
    room.advance(60.0)
    seat.push()
    seat.connect()
    p = json.loads(seat.push())["push"]["views"]["sonar"]
    assert p["noise"] == [0, 0, [list(x) for x in g.sonar().noise]] and len(p["noise"][2]) > 1


def test_the_log_is_saved_and_an_older_file_starts_an_empty_one():
    g = _game("konvoj-kort")
    g.command("fart 14")
    for _ in range(60):
        g.tick()
    h = _saved(g)
    assert _sensor(h).noise_log == _sensor(g).noise_log and len(_sensor(g).noise_log) > 1
    assert h.sonar().noise == g.sonar().noise
    del _sensor(g).__dict__["noise_log"]                    # som en fil från före SB1
    old = _saved(g)
    assert old.sonar().noise == ()
    old.tick()
    for _ in range(5):
        old.tick()
    assert old.sonar().noise


def test_the_steady_state_costs_a_few_bytes():
    assert remote._tail(((0, 64, 60),), ((0, 64, 60),)) == (0, 0, ())
