"""De färdiga signalerna med radio (KM3) och signallampan (KM3b)."""
import json

import pytest
from test_samarbete import _pair_sea, _run
from test_uppdrag import _telegrams

from sim import medbatar, phrases, signaler
from sim.enemy import DestroyerAI
from sim.environment import light_at
from sim.epok import PEACE, WAR
from sim.events import FriendlyBoatReported, ReportDelivered
from sim.game import Game
from sim.ownship import boat_name
from sim.signaler import SIGNALS, SendSignal, SignalItem, lamp_nm
from sim.stations.bridge import BridgeWatch
from sim.stations.lamp import LAMP_S, WAIT_S
from sim.stations.radio import RadioStation


def _heard(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _types(rs):
    return [r.type for r in rs]


# ------------------------------------------------------------------ orden
@pytest.mark.parametrize("text,order", [
    ("signal B-59 jagad", SendSignal("B-59", None, "jagad")), ("signalera b59 behöver hjälp", SendSignal("B-59", None, "behöver hjälp")),
    ("signal till B-130 kommer till er", SendSignal("B-130", None, "kommer till er")), ("signalera S-3", SendSignal(None, "S-3", None)),
    ("signalera s3 tack", SendSignal(None, "S-3", "tack")), ("signal B-59 av", SendSignal("B-59", None, "av")),
    ("signal B-59 vi ses hos dig", SendSignal("B-59", None, "?"))])
def test_the_words(text, order):
    g = _pair_sea()[1][0]
    assert g.registry.parse(text) == order


def test_every_signal_has_an_order_and_no_free_text():
    g = _pair_sea()[1][0]
    for w in SIGNALS:
        assert g.registry.parse(f"signal B-59 {w}").what == w


# ------------------------------------------------------------------ med radion
def _radio_sea(**kw):
    sea, games, th = _pair_sea(**kw)
    g, o = games[:2]
    for x, y in ((g, o), (o, g)):
        x.bus.publish(FriendlyBoatReported(x.now, boat_name(y.boat.id)))
        x.boat.state.depth = x.boat.state.ordered_depth = 15.0
        x.boat.state.speed = x.boat.state.ordered_speed = 2.0
    return sea, games[:2], th


def test_a_signal_goes_by_way_of_the_staff_to_the_next_window():
    sea, (g, o), th = _radio_sea()
    name = boat_name(o.boat.id)
    hf = []
    emit = sea.world.emit_em
    sea.world.emit_em = lambda e: (hf.append(e), emit(e))
    g.command(f"signal {name} behöver hjälp")
    _run((g, o), 60)
    assert g.station(RadioStation).sent[-1].signal == (name, "behöver hjälp")
    assert [e for e in hf if e.kind == "hf" and e.source_id == g.boat.id]         # en vanlig sändning, som går att pejla
    a = th.assignment(o.boat)
    item = next(i for i in a.queue if isinstance(i, SignalItem))
    got = _telegrams(o)
    assert not th.urgent(sea.world, o.boat) and not got                           # inte före sambandstiden
    for m in th.deliver(sea.world, o.boat):
        o.station(RadioStation).relayed(m)
    text = next(t for t in got if "SIGNAL FRÅN" in t)
    assert "BEHÖVER HJÄLP" in text and boat_name(g.boat.id) in text and "SJÖMIL" in text and "OWN" not in text
    wp = o.knowledge.waypoints[boat_name(g.boat.id)]
    assert (wp.x, wp.y) == item.at[:2]
    assert not a.queue or item not in a.queue


def test_at_most_one_in_ten_minutes_to_the_same_boat():
    sea, (g, o), th = _radio_sea()
    name = boat_name(o.boat.id)
    heard = _heard(g)
    g.command(f"signal {name} jagad")
    _run((g, o), 60)
    g.command(f"signal {name} tack")
    _run((g, o), 5)
    assert "radio.refused" in _types(heard) and len(sea.world.mission["signals"]) == 1
    o.command(f"signal {boat_name(g.boat.id)} kommer till er")                    # svaret åt andra hållet går
    _run((g, o), 60)
    assert len(sea.world.mission["signals"]) == 2
    _run((g, o), signaler.EVERY_S)
    g.boat.state.depth = 15.0
    g.command(f"signal {name} tack")
    _run((g, o), 5)
    assert _types(heard).count("radio.spot_confirm") == 1       # andra sändningen från samma plats: radion varnar först (RA5)
    g.command("ja")
    _run((g, o), 60)
    assert len(sea.world.mission["signals"]) == 3


@pytest.mark.parametrize("why", ["djupt", "okänd", "ordet"])
def test_refused(why):
    sea, (g, o), th = _radio_sea()
    heard = _heard(g)
    if why == "djupt":
        g.boat.state.depth = g.boat.state.ordered_depth = 60.0
    g.command({"djupt": f"signal {boat_name(o.boat.id)} jagad", "okänd": "signal B-999 jagad", "ordet": f"signal {boat_name(o.boat.id)} hej hopp"}[why])
    _run((g, o), 5)
    assert "radio.refused" in _types(heard) and not sea.world.mission.get("signals")


def test_the_receiver_can_turn_them_off():
    sea, (g, o), th = _radio_sea()
    me, name = boat_name(g.boat.id), boat_name(o.boat.id)
    o.command(f"signal {me} av")
    g.command(f"signal {name} jagad")
    _run((g, o), 60)
    got = _telegrams(o)
    for m in th.deliver(sea.world, o.boat):
        o.station(RadioStation).relayed(m)
    assert not any("SIGNAL FRÅN" in t for t in got)
    assert any("Avstängda" == i.label for i in o.station(RadioStation).overview_items())
    o.command(f"signal {me} på")
    _run((g, o), 1)
    assert not o.station(RadioStation).muted(me)


def test_a_staff_boat_does_not_answer():
    sea, (g, o), th = _radio_sea()
    medbatar.mark(sea.world, o.boat.id)
    g.command(f"signal {boat_name(o.boat.id)} jagad")
    _run((g, o), 60)
    texts = [th._text(sea.world, g.boat, th.assignment(g.boat), i) for i in th.assignment(g.boat).queue]
    assert any(m and "UNDER STABENS BEFÄL" in m.text for m in texts)
    assert not any(isinstance(i, SignalItem) for i in th.assignment(o.boat).queue)


# ------------------------------------------------------------------ räckvidden
def test_longer_at_night_than_by_day_and_short_in_the_fog():
    day, night = light_at(23.5, -80, 2437959.25), light_at(23.5, -80, 2437958.75)
    assert day.daylight and not night.daylight
    assert lamp_nm(day, None) == pytest.approx(3.0, abs=0.3) and lamp_nm(night, None) > lamp_nm(day, None) + 1
    for lt in (day, night):
        assert lamp_nm(lt, 0.5) < 1.0 and lamp_nm(lt, 2.0) <= lamp_nm(lt, None)


# ------------------------------------------------------------------ lampan
def _surfaced(nm=1.5, clock=None, seed=1, phase=PEACE):
    sea, games, th = _pair_sea(seed=seed, phase=phase)
    g, o = games[:2]
    if clock is not None:
        sea.world.env.clock_start = clock - sea.world.time
    o.boat.state.x, o.boat.state.y = g.boat.state.x + nm, g.boat.state.y
    for x in (g, o):
        s = x.boat.state
        s.depth = s.ordered_depth = 0.0
        s.speed = s.ordered_speed = 2.0
        s.course = s.ordered_course = 0.0
        x.boat.sys.bridge = "manned"
    heard = [_heard(g), _heard(o)]
    _run((g, o), 8)
    return sea, (g, o), th, heard


def _desig(g, o):
    from sim.stations.sonar_room import SonarRoom
    return g.station(SonarRoom).sensor.designation_of(o.boat.id)


NOON, MIDNIGHT = 12 * 3600, 0


def test_the_call_gives_both_the_names_and_the_signals_go_in_seconds():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    d = _desig(g, o)
    hf = []
    emit = sea.world.emit_em
    sea.world.emit_em = lambda e: (hf.append(e.kind), emit(e))
    g.command(f"signalera {d}")
    _run((g, o), 2 * LAMP_S + 6)
    a, b = boat_name(g.boat.id), boat_name(o.boat.id)
    assert "bridge.lamp.answer" in _types(mine) and "bridge.lamp.called" in _types(theirs)
    ta, tb = g.knowledge.track(d), o.knowledge.track(_desig(o, g))
    assert ta.tag == f"{d}, {b}" and b in ta.classification and tb.comrade == a and ta.friendly
    g.command(f"signal {b} håll undan")
    _run((g, o), LAMP_S + 6)
    assert any(r.type == "bridge.lamp.signal" and r.data["what"] == "håll undan" and a in r.text for r in theirs)
    o.command(f"signalera {_desig(o, g)} tack")
    _run((g, o), LAMP_S + 6)
    assert any(r.type == "bridge.lamp.signal" and r.data["what"] == "tack" for r in mine)
    assert "hf" not in hf and not sea.world.mission.get("signals")
    assert not any("OWN" in r.text for r in mine + theirs)


def test_the_call_can_carry_the_signal():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    g.command(f"signalera {_desig(g, o)} jagad")
    _run((g, o), 3 * LAMP_S + 8)
    assert any(r.type == "bridge.lamp.signal" and r.data["what"] == "jagad" for r in theirs)


def test_the_name_stays_when_she_dives_and_the_lamp_goes_out():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    d = _desig(g, o)
    g.command(f"signalera {d}")
    _run((g, o), 2 * LAMP_S + 6)
    o.command("djup 60")
    _run((g, o), 180)
    over = [r for r in mine if r.type == "bridge.lamp.over"]
    assert len(over) == 1 and over[0].data["why"] == "dived"
    assert g.knowledge.track(d).comrade == boat_name(o.boat.id) and "sovjetisk" in g.knowledge.track(d).classification
    g.command(f"signalera {d} tack")
    _run((g, o), 5)
    assert "bridge.lamp.refused" in _types(mine)


def test_no_answer_when_she_is_too_far_or_not_there():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    d = _desig(g, o)
    g.command(f"signalera {d}")
    o.boat.state.x += 6.0
    _run((g, o), WAIT_S + 6)
    assert "bridge.lamp.silent" in _types(mine) and "bridge.lamp.called" not in _types(theirs)


def test_not_submerged():
    sea, games, th = _pair_sea()
    heard = _heard(games[0])
    games[0].command("signalera S-1")
    _run(games[:2], 3)
    assert "bridge.lamp.refused" in _types(heard)


def test_the_officer_suggests_the_call_once_per_meeting():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    _run((g, o), 600)
    sugg = [r for r in mine if r.type == "bridge.suggest.lamp"]
    assert len(sugg) == 1 and sugg[0].data["order"] == f"signalera {_desig(g, o)}"


@pytest.mark.parametrize("clock,seen", [(MIDNIGHT, True), (NOON, False)])
def test_an_enemy_in_sight_sees_the_blinking_only_at_night(clock, seen):
    sea, (g, o), th, _ = _surfaced(clock=clock, phase=WAR)
    w = sea.world
    ai = next(a for a in w.ais if isinstance(a, DestroyerAI))
    s = ai.vessel.state
    for a in w.ais:
        if a is not ai and hasattr(a, "vessel"):
            a.vessel.state.x += 40
    s.x, s.y = g.boat.state.x, g.boat.state.y + 7.5
    noted = []
    ai._noted = lambda world, bid, how, **more: noted.append(how)
    from sim.entities import Emission
    w.emissions[:] = [Emission("lamp", g.boat.state.x, g.boat.state.y, g.boat.id, w.time, target=o.boat.id)]
    if w.land_between(s.x, s.y, g.boat.state.x, g.boat.state.y):
        pytest.skip("land emellan")
    ai._emissions(w)
    assert (noted == ["signallampa"]) is seen


def test_saved_in_the_middle_of_a_talk():
    sea, (g, o), th, _ = _surfaced(clock=NOON)
    g.command(f"signalera {_desig(g, o)}")
    _run((g, o), 2 * LAMP_S + 6)
    again = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert again.station(BridgeWatch)._talks == g.station(BridgeWatch)._talks
    assert again.knowledge.track(_desig(g, o)).comrade


# ------------------------------------------------------------------ kan vara en av våra
def test_the_plot_says_it_may_be_ours_and_the_torpedo_room_asks_once():
    from test_ovningstorpeder import TorpedoRoom
    sea, (g, o), th = _radio_sea()
    from sim.events import ContactDetected, PositionReported
    from sim.reports import Quality
    from sim.stations.plot import PlotTeam
    s, heard = o.boat.state, _heard(g)
    g.bus.publish(PositionReported(g.now, boat_name(o.boat.id), s.x, s.y, 1.0, g.now, "telegram"))
    from sim.geo import bearing_to
    b = bearing_to(g.boat.state.x, g.boat.state.y, s.x, s.y)
    g.bus.publish(ContactDetected(g.now, "S-9", b, "trolig ubåt", Quality.OSAKER))
    tr = g.knowledge.track("S-9")
    from sim.events import BearingObserved
    from sim.tma import BearingObs
    x, y = g.own_position_estimate()
    g.bus.publish(BearingObserved(g.now, BearingObs(g.now, b, 1.0, x, y, 0.0, designation="S-9")))
    plot = g.station(PlotTeam)
    plot._maybe_ours(tr)
    plot._maybe_ours(tr)
    _run((g, o), 8)
    said = [r for r in heard if r.type == "plot.maybe_ours"]
    assert len(said) == 1 and boat_name(o.boat.id) in said[0].text
    assert g.station(TorpedoRoom)._own_boat_near("S-9", "53-61")


# ------------------------------------------------------------------ fraserna
@pytest.mark.parametrize("typ", [t for t in phrases.PHRASES if t.startswith("bridge.lamp.") or t in ("bridge.suggest.lamp", "radio.signal.mute", "plot.maybe_ours")])
def test_the_phrases(typ):
    d = {"designation": "S-3", "name": "B-59", "what": "tack", "why": "dived", "reason": "x", "boat": "B-59", "off": True}
    assert phrases.PHRASES[typ](d)
    ru = phrases.RU_PHRASES[typ](d)
    assert ru and not any(ch.isascii() and ch.isalpha() for ch in ru)


def test_at_night_the_advice_says_only_what_the_lookout_sees():
    """Granskningens fynd 1: utkiken ser bara lanternor. Inget råd ur sanningen, men anropet går, och svaret ger namnet."""
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=MIDNIGHT)
    d = _desig(g, o)
    _run((g, o), 60)
    assert g.knowledge.track(d).classification == "ytfartyg"
    assert not any(r.type == "bridge.suggest.lamp" for r in mine) and not any("atomubåt" in r.text for r in mine)
    g.command(f"signalera {d}")
    _run((g, o), 25)
    assert any(r.type == "bridge.lamp.answer" for r in mine) and g.knowledge.track(d).comrade == boat_name(o.boat.id)


def test_at_night_the_staffs_position_gives_the_advice_and_yes_works():
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=MIDNIGHT)
    from sim.events import PositionReported
    d, name, s = _desig(g, o), boat_name(o.boat.id), o.boat.state
    g.knowledge.friendly_boats.append(name)
    g.bus.publish(PositionReported(g.now, name, s.x + 1.0, s.y, 1.0, g.now, "order"))
    for _ in range(60):
        _run((g, o), 1)
        if (a := g.active_suggestion()) is not None and a[0] == f"signalera {d}":
            break
    else:
        raise AssertionError([r.text for r in mine])
    said = next(r.text for r in mine if r.type == "bridge.suggest.lamp")
    assert f"kan vara {name}" in said and "atomubåt" not in said
    g.command("ja")
    _run((g, o), 25)
    assert any(r.type == "bridge.lamp.answer" for r in mine)


def test_an_american_submarine_is_refused_with_the_reason():
    """Granskningens fynd 8: "utkiken ser inte S-5" om en Polarisubåt som utkiken just rapporterat."""
    from sim.events import ClassificationChanged
    from sim.reports import Quality
    sea, (g, o), th, (mine, theirs) = _surfaced(clock=NOON)
    d = _desig(g, o)
    g.bus.publish(ClassificationChanged(g.now, d, "Polarisubåt i ytläge, amerikansk", Quality.SAKER))
    g.command(f"signalera {d}")
    _run((g, o), 10)
    said = next(r.text for r in mine if r.type == "bridge.lamp.refused")
    assert "amerikansk" in said and "ser inte" not in said
