"""Buggjakt (stationer1): pingarens jakt efter ett långt uppehåll, kameran i dimman och
ordonnansens väg i starpoms samtal."""
import random

from sim.crew import Role
from sim.events import HuntSigns, ReportDelivered
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.sonar import TransientHeard
from sim.stations.sonar_room import PING_NEAR_RL, SonarRoom
from sim.stations.starpom import ORDERLY_S
from sim.weather import Showers


# --- sonar: en pingare som hörs igen efter ett långt uppehåll är en ny jakt ----------------------

def _sonar_game(seed):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    for ai in g.world.ais:                        # scenariots egna jagare tiger under provet
        if hasattr(ai, "next_ping"):
            ai.next_ping = 10**9
    reports, hunts = [], []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    g.bus.subscribe(HuntSigns, lambda e: hunts.append(e))
    g.world.own.state.depth = g.world.own.state.ordered_depth = 30.0
    return g, g.station(SonarRoom), reports, hunts


def _pings(g, sonar, rls, start, gap=9, bearing=45.0):
    t = start
    for rl in rls:
        g.world.time = t
        sonar._on_sound(TransientHeard("ping", bearing, 20.0, None, rl=rl))
        t += gap
    for _ in range(5):
        g.tick()


def _of(reports, kind, after=0):
    return [r for r in reports if r.type == kind and r.t_due >= after]


def test_weak_pings_after_a_long_pause_are_not_a_hunt():
    for seed in (1, 2, 3):
        g, sonar, reports, hunts = _sonar_game(seed)
        _pings(g, sonar, [PING_NEAR_RL + 10] * 6, start=100)     # jagar oss
        assert hunts, seed
        later = 100 + 6 * 9 + 2400                                # 40 min tyst
        hunts.clear()
        _pings(g, sonar, [PING_NEAR_RL - 20] * 8, start=later)   # svagt, långt bort, snabb takt
        assert not hunts, seed
        assert len(_of(reports, "sonar.ping.fast_far", later)) == 1, seed


def test_strong_pings_after_a_long_pause_raise_the_alarm_again():
    g, sonar, reports, hunts = _sonar_game(1)
    _pings(g, sonar, [PING_NEAR_RL + 10] * 6, start=100)
    later = 100 + 6 * 9 + 2400
    _pings(g, sonar, [PING_NEAR_RL + 10] * 6, start=later)
    fast = _of(reports, "sonar.ping.fast", later)
    assert len(fast) == 1 and fast[0].alarm


# --- kameran ser inte genom dimman --------------------------------------------------------------

def _strait(seed=0, fog=None):
    g = Game(build_scenario("sundet", random.Random(seed)), seed=seed)
    w = g.world
    coast = w.env.seabed.features[0]
    o = w.own.state
    o.x, o.y = coast.channel_x, float(coast.shore(coast.channel_x)) + 0.2
    o.depth = o.ordered_depth = 15
    o.speed = o.ordered_speed = 0
    w.env.clock_start = 12 * 3600
    for i, v in enumerate(v for v in w.contacts if v.kind == "moored"):
        v.state.x, v.state.y = o.x, o.y + 2.0 + 0.5 * i
    w.env.showers = Showers(rng=None) if w.env.showers is None else w.env.showers
    sh = w.env.showers
    sh.rng = None
    if fog is None:
        sh.kind = None
    else:
        sh.kind, sh.level, sh.until = "fog", fog, 10**9
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    return g, said


def test_photo_in_fog_shows_nothing():
    g, said = _strait(fog=0.3)
    g.command("foto")
    for _ in range(45):
        g.tick()
    assert not any(x.type == "off.photo.done" for x in said)
    nothing = [x for x in said if x.type == "off.photo.nothing"]
    assert nothing and "Dimman" in nothing[0].text
    assert g.knowledge.best_photo is None
    assert g.world.mission.get("best_photo", -1) < 0


def test_photo_without_fog_still_good_and_no_suggestion_in_fog():
    from sim.stations.officer import OfficerStation
    g, said = _strait(fog=None)
    g.command("foto")
    for _ in range(45):
        g.tick()
    done = [x for x in said if x.type == "off.photo.done"]
    assert done and done[0].quality == Quality.GOD
    g, said = _strait(fog=0.3)
    g.station(OfficerStation)._suggest_photo(0.8)
    for _ in range(5):
        g.tick()
    assert not any(x.type == "off.suggest.photo" for x in said)


# --- ordonnansen: förslaget väntar kvar på kaptenens beslut -------------------------------------

def _starpom_game(seed=3):
    from sim.scenario import default_scenario
    sc = default_scenario(random.Random(seed))
    w = sc.world
    life = [v for v in w.contacts if v.kind in ("fishing", "spytrawler", "foxtrot")]
    w.contacts = [v for v in w.contacts if v not in life]
    w.ais = [a for a in w.ais if getattr(a, "vessel", None) not in life]
    for a in w.ais:
        if getattr(a, "shadow", None) in life:
            a.shadow = None
    g = Game(sc, seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _run(g, s):
    for _ in range(s):
        g.tick()


def test_orderly_keeps_the_decision_card_and_the_report_names_it():
    g, reports = _starpom_game()
    g.command("starpom har befälet")
    _run(g, 3)
    g.say(Role.RADIO, "order.declined", {"order": "avlyssna", "made_t": g.now}, kind="suggest")
    _run(g, 12 + ORDERLY_S)
    assert any(r.type == "xo.orderly" for r in reports)
    sug = g.active_suggestion()
    assert sug is not None and sug[0] == "avlyssna"
    assert g.status().decision == "Radio föreslår avlyssna"
    g.command("lägesrapport")
    _run(g, 15)
    rep = [r for r in reports if r.type == "xo.report"]
    assert rep and "föreslår avlyssna" in rep[-1].text
    assert g.status().decision == "Radio föreslår avlyssna"
