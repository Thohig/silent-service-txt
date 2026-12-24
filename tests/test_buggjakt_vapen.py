"""Buggjakt (vapen): kärnladdningen på kurs och i salva, skottet som väntat på rak båt och en
fientlig torped som hörs igen."""
import random

import pytest

from sim.events import ChargeHeard, ReportDelivered
from sim.game import Game
from sim.knowledge import ContactTrack
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.sonar import IncomingTorpedo
from sim.stations import SonarRoom
from sim.stations.council import GATHER_S, NuclearCouncil
from sim.stations.torpedo_room import FireSalvo, FireTube, TorpedoRoom
from sim.stations.torpedo_room.common import MAX_LAUNCH_PITCH
from sim.tma import Solution


def _game(classification="jagare, ångturbiner, två axlar", key="jagad"):
    g = Game(build_scenario(key, random.Random(2)), seed=2)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    room = g.station(TorpedoRoom)
    s = g.world.own.state
    s.depth = s.ordered_depth = 60.0
    s.speed = s.ordered_speed = 4.0
    x, y = g.own_position_estimate()
    tr = ContactTrack("S-9", first_t=0, classification=classification, class_quality=Quality.SAKER)
    tr.solution = Solution(t=g.now, t_ref=g.now, state=(x, y + 2.0, 0.0, 0.0), x=x, y=y + 2.0,
                           course=90.0, speed=10.0, range_nm=2.0, bearing=0.0, range_sigma=0.1,
                           course_sigma=5.0, speed_sigma=1.0, quality=Quality.SAKER, n_obs=30,
                           span_s=900, own_maneuvered=True, rms_residual=1.0)
    g.knowledge.tracks["S-9"] = tr
    room._solution_for = lambda d: (tr, tr.solution) if d == "S-9" else (None, None)
    return g, room, reports


def _keys(g):
    for i in range(3):
        g.knowledge.charges.append(ChargeHeard(g.now - i, True, Quality.SAKER, True, "maskin",
                                               damage=True))
    g.command("kärnvapenråd")
    for _ in range(GATHER_S + 5):
        g.tick()
    assert g.station(NuclearCouncil).armed()


def test_nuclear_on_a_course_asks_first_and_fires_on_the_repeated_order():
    """`eld tub 1 kurs 000` med kärnladdningen: förut gick den genast, utan fråga."""
    g, room, reports = _game()
    room.tubes[0].load, room.tubes[0].loading = "T-5", None
    _keys(g)
    assert not room._fire(FireTube(1, course=0.0))
    assert room.tubes[0].load == "T-5" and not room.in_water
    assert g.world.mission.get("nuclear_fired_t") is None
    for _ in range(10):
        g.tick()
    ask = [r for r in reports if r.type == "torp.nuclear_confirm"]
    assert ask and ask[-1].alarm and "kurs 000" in ask[-1].text
    assert room._fire(FireTube(1, course=0.0))
    assert room.tubes[0].load is None
    assert g.world.mission.get("nuclear_fired_t") is not None


def test_salvo_with_a_nuclear_tube_is_refused_before_anything_is_fired():
    """`eld tub 1-3 mot S-9` med T-5 i tub 3: förut gick tub 1 och 2 innan salvan vägrades."""
    g, room, reports = _game()
    room.tubes[2].load, room.tubes[2].loading = "T-5", None
    _keys(g)
    room._salvo(FireSalvo(designation="S-9", tubes=(1, 2, 3)))
    for _ in range(10):
        g.tick()
    assert not room.in_water
    assert [t.load for t in room.tubes[:3]] == ["53-61", "53-61", "T-5"]
    assert any(r.type == "torp.refused" and "salva" in r.text for r in reports)
    assert not any(r.type == "torp.fired" for r in reports)


def test_yes_after_a_shot_that_waited_for_level_repeats_the_shot():
    """Skottet väntade på rak båt och kaptenen gav en annan order under tiden: frågan när båten blev
    rak gäller skottet, och `ja` skjuter (förut upprepade `ja` djupordern)."""
    g, room, reports = _game(classification="handelsfartyg, diesel, en axel")
    g.world.own.sys.pitch_dyn = MAX_LAUNCH_PITCH + 5
    g.command("eld tub 2 mot S-9")
    assert room._await_level is not None
    g.command("djup 60")
    g.world.own.sys.pitch_dyn = 0.0
    room._level_watch()
    assert room._await_level is None
    assert g.active_question() == "eld tub 2 mot S-9"
    g.command("ja")
    for _ in range(10):
        g.tick()
    executing = [r for r in reports if r.type == "order.executing"]
    assert executing and "eld tub 2 mot S-9" in executing[-1].text


@pytest.mark.parametrize("order", ["eld tub 2 mot S-4", "eld mot S-4", "salva mot S-4"])
def test_a_shot_at_a_contact_we_do_not_have_is_refused_at_once_also_when_the_boat_leans(order):
    g, room, reports = _game()
    g.world.own.sys.pitch_dyn = MAX_LAUNCH_PITCH + 5
    g.command(order)
    assert room._await_level is None
    for _ in range(10):
        g.world.own.sys.pitch_dyn = MAX_LAUNCH_PITCH + 5
        g.tick()
    refused = [r for r in reports if r.type == "torp.refused"]
    assert len(refused) == 1 and "ingen kontakt S-4" in refused[0].text
    assert not any(r.type == "torp.wait_level" for r in reports)


def test_a_question_after_the_order_line_never_repeats_an_old_line():
    """En station som frågar utanför kaptenens order (i update) binder inte `ja` till en gammal rad."""
    g, room, _ = _game()
    g.command("djup 60")
    g.asked()
    assert g.active_question() is None


def test_a_torpedo_heard_again_is_not_a_new_torpedo():
    """Samma torped tappad och hörd igen: sonar säger bäringen (larm) men ropar inte 'Torpeda!' på
    nytt, föreslår inte skenmål igen och väljer inte ett nytt undandjup."""
    g, room, reports = _game(key="kuba")
    w = g.world
    w.spawners.clear()
    w.contacts, w.ais = [], []
    st = w.own.state
    st.depth = st.ordered_depth = 120.0
    sonar = g.station(SonarRoom)
    for k in range(10):
        g.tick()
        sonar._on_incoming(IncomingTorpedo(1, "new" if k == 0 else "bearing", 90.0, 12.0, 120.0))
    dodge = sonar._dodge_depth
    g.tick()
    sonar._on_incoming(IncomingTorpedo(1, "lost", 90.0))
    for _ in range(40):
        g.tick()
    sonar._dodge_depth = dodge
    calls = sum(r.type == "sonar.torpedo" for r in reports)
    evasions = sum(r.type.startswith("sonar.suggest.evade") for r in reports)
    sonar._torpedo_depth = lambda: (_ for _ in ()).throw(AssertionError("nytt undandjup"))
    g.tick()
    sonar._on_incoming(IncomingTorpedo(1, "regained", 95.0, 12.0, 120.0))
    for _ in range(30):
        g.tick()
    assert sum(r.type == "sonar.torpedo" for r in reports) == calls
    assert sum(r.type == "sonar.suggest.evade" or r.type == "sonar.suggest.evade_quiet"
               for r in reports) == evasions
    again = [r for r in reports if r.type == "sonar.torpedo.bearing" and r.data.get("again")]
    assert again and again[-1].alarm and "hörs igen" in again[-1].text
    assert sonar._dodge_depth == dodge


def test_sonar_says_regained_for_the_same_torpedo(monkeypatch):
    """Sonarmodellen: första gången `new`, tappad och hörd igen `regained` med samma nummer."""
    import sim.sonar as S
    g, _, _ = _game(key="kuba")
    model = g.station(SonarRoom).sensor
    w = g.world

    class _V:
        id = "X"
        done = False
        state = w.own.state
    se = {"v": 100.0}
    monkeypatch.setattr(w, "raw_signal_excess", lambda v, boat=None: se["v"])
    monkeypatch.setattr(S, "baffle_loss", lambda *a: 0.0)
    monkeypatch.setattr(model, "_noisy_bearing", lambda world, v, s: 45.0)
    monkeypatch.setattr(model, "_received", lambda world, v: 120.0)
    first = model._enemy_torpedo(w, _V())
    assert [(e.kind, e.no) for e in first] == [("new", 1)]
    se["v"] = -100.0
    for _ in range(S.INCOMING_LOSE_AFTER):
        out = model._enemy_torpedo(w, _V())
    assert [e.kind for e in out] == ["lost"]
    se["v"] = 100.0
    again = model._enemy_torpedo(w, _V())
    assert [(e.kind, e.no) for e in again] == [("regained", 1)]
