"""Kaptenens fall: starpom dök ifrån fraktfartyget för skiktet. Ett steg i uppdraget som pågår skyddar det som det behöver
(`sim/stations/steps.py`), hur länge det än pågår; en verklig fara går före, och då säger starpom varför och tar upp det igen."""
import pytest

from test_karibiens_uppdrag import _beside, _run, _tell, _two

from sim.advice import HOLD_S, Followed, Level
from sim.events import HuntSigns, ReportDelivered
from sim.game import Game
from sim.sea import Sea
from sim.stations import FirstOfficer, SonarRoom
from sim.stations.navigation import NavigationStation
from sim.stations.officer import OfficerStation


def _freight(depth=17.0, xo=True, r=3.0):
    """En båt på periskopdjup r sjömil från fraktfartyget i ordern, utan andra fartyg, och starpom med befälet."""
    sea, games, th = _two()
    w, g = sea.world, games[0]
    w.contacts[:] = [c for c in w.contacts if not c.is_ship]
    w.ais[:] = []
    th.pickets.clear()
    a, _ = _tell(th, w, g, th._freight_task(w, g.boat, th.assignment(g.boat)))
    v = a.task.targets[0]
    _beside(g, v, r)
    v.state.speed = v.state.ordered_speed = 0.0
    st = g.boat.state
    st.depth = st.ordered_depth = depth
    seen: list = []
    g.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    _run(games, sea, 5)
    wp = next((p for n, p in g.knowledge.waypoints.items() if n == g.knowledge.task_place), None)
    assert wp is not None
    wp.x, wp.y, wp.motion = v.state.x, v.state.y, (90.0, 0.0)
    if xo:
        g.command("starpom har befälet")
    # en jagare långt borta som inte har oss: plottet har den, och det är skälet till rådet om skiktet
    g.followed = (Followed("depth", 17.0, g.now - 2 * HOLD_S, Level.MISSION, "off.suggest.freight_up"),)
    g.invalidate_views()
    return sea, games, g, seen


@pytest.mark.parametrize("xo", (True, False))
def test_the_layer_does_not_take_us_from_the_freighter(xo):
    """Titten är beslutad för mer än tio minuter sedan (`HOLD_S`): förut fick djup 120 fram. Också för en kapten med befälet."""
    sea, games, g, seen = _freight(xo=xo)
    step = g.step()
    assert step is not None and step.name == "fraktfartyget" and step.up
    assert g.danger_now() is None
    so = g.station(SonarRoom)
    assert so.precaution() == Level.LEARN
    assert not so.suggest("layer", "sonar.suggest.layer", {"layer": 60, "depth": 120}, order="djup 120", level=so.precaution())
    assert so.waits is not None and so.waits.rule == "step"
    _run(games, sea, 20)
    assert g.boat.state.ordered_depth <= 30


def test_a_real_danger_goes_first_and_the_mission_is_taken_up_again():
    sea, games, g, seen = _freight()
    k, so, xo = g.knowledge, g.station(SonarRoom), g.station(FirstOfficer)
    g.station(OfficerStation)._radar_since = g.now
    so._echo_t = so._echo_last = g.now                  # de har fått eko på oss
    g.invalidate_views()
    assert g.danger_now() == "echo" and so.precaution() == Level.ESCAPE
    assert so.suggest("layer", "sonar.suggest.layer", {"layer": 60, "depth": 120}, order="djup 120", level=Level.ESCAPE)
    _run(games, sea, 15)
    said = next(r for r in seen if r.type == "xo.accept")
    assert said.data["leaves"] == {"name": "fraktfartyget", "why": "echo"}
    assert "Vi lämnar fraktfartyget så länge, de har fått eko på oss." in said.text
    assert g.boat.state.ordered_depth == 120 and xo.left is not None
    so._echo_t = so._echo_last = -10**9
    g.followed = ()                                     # tio minuter senare
    asked = dict(g.station(OfficerStation)._suggested)
    _run(games, sea, 90)
    back = next(r for r in seen if r.type == "xo.resume")
    assert back.text == "Faran är över. Vi tar upp fraktfartyget igen."
    assert xo.left is None and g.resumed_t > max(asked.values(), default=0) - 1
    assert not k.hunted(g.now)


def test_after_a_danger_the_mission_advice_does_not_wait_for_its_cooldown():
    sea, games, g, _ = _freight()
    off = g.station(OfficerStation)
    ask = dict(order="kurs 200", cooldown=3600, level=Level.MISSION)
    off._suggested["prov"] = g.now - 10
    assert not off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **ask)
    g.resumed_t = g.now
    assert not off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **{**ask, "level": Level.LEARN})
    assert off.suggest("prov", "off.suggest.freight_up", {"range": 2.0}, **ask)


def test_starpom_says_no_for_the_mission_and_rings_for_the_bottom(monkeypatch):
    """Ett råd som gavs innan steget började: kort nej. Botten utan en fara är att ge upp uppdraget: han ringer."""
    sea, games, g, seen = _freight()
    xo = g.station(FirstOfficer)
    said: list = []
    monkeypatch.setattr(xo, "say", lambda type, data=None, **kw: said.append((type, data)))

    class R:
        alarm, role, speaker, type, text = False, "sonar", "Sonar (Ivanov)", "sonar.suggest.layer", ""
        data = {"order": "djup 120", "depth": 120, "layer": 60}
    g.suggestion_advice = {"level": int(Level.LEARN), "mark": "sonar.suggest.layer"}
    assert xo.on_suggestion(R)
    assert said == [("xo.decline", {"who": "Sonar", "proposed": "djup 120", "why": "step", "name": "fraktfartyget"})]
    R.type, R.data = "nav.suggest.settle", {"order": "botten"}
    g.suggestion_advice = {"level": int(Level.ESCAPE), "mark": "nav.suggest.settle"}
    assert not xo.on_suggestion(R)
    assert xo.pending[-1]["step"] == "fraktfartyget" and not g.boat.sys.settle


def test_hunted_there_is_no_step():
    _, _, g, _ = _freight()
    g.bus.publish(HuntSigns(g.now, "prov"))
    g.invalidate_views()
    assert g.step() is None and g.danger_now() == "hunted"


def test_the_captain_who_goes_elsewhere_has_no_step():
    """Vägen är ett steg bara när vi går den: kaptenens egen kurs bort ger inget som håller råden."""
    sea, games, g, _ = _freight(r=12.0, xo=False)
    b = g.step()
    nav = g.station(NavigationStation)
    way = nav.own.state.ordered_course if b is None else b.way
    g.command(f"kurs {round(way + 180) % 360:03d}")
    _run(games, sea, 2)
    assert g.step() is None


def test_what_starpom_left_is_saved():
    sea, _, g, _ = _freight()
    g.station(FirstOfficer).left = ("fraktfartyget", g.now)
    g.resumed_t = 77
    h: Game = Sea.from_state(sea.to_state()).games[0]
    assert h.station(FirstOfficer).left == ("fraktfartyget", g.now) and h.resumed_t == 77
