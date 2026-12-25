"""Kaptenens beslut 2026-12-25: rapporten är hans att sända. Starpom ringer före uppgången (`sim/stations/report_ascent.py`)."""
import pytest

from test_karibiens_uppdrag import _run
from test_uppdragssteg import _placed

from sim.advice import Level
from sim.en.fras_befal import reason_text as reason_en
from sim.events import BY_ROOM
from sim.sea import Sea
from sim.stations import FirstOfficer
from sim.stations.officer import OfficerStation
from sim.stations.navigation.tasks import NavTask
from sim.stations.radio import RadioStation
from sim.stations.report_ascent import UNANSWERED_S
from sim.stations.starpom import REPEAT_S, reason_text


def _deep(out=False):
    """Starpom har befälet på 60 meter i ett tomt hav, och ingen sambandstid pågår. out: kaptenen är utloggad."""
    sea, games, g, seen = _placed("rapport", 20.0, xo=False)
    radio = g.station(RadioStation)
    radio.window_pending = lambda: None
    g.command("starpom har befälet", **({"by": BY_ROOM} if out else {}))
    _run(games, sea, 5)
    return sea, games, g, seen, radio, g.station(FirstOfficer)


def _up(radio, key="task_report_up", type="radio.suggest.task_report", cooldown=180, **data):
    return radio.suggest(key, type, {"now": False, "designation": "S-9", **data}, order="periskopdjup", cooldown=cooldown,
                         level=Level.MISSION, needed=True)


def test_he_rings_before_going_up_for_a_report():
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio)
    _run(games, sea, 15)
    assert g.boat.state.ordered_depth == 60 and xo.ring_t is not None
    g.command("svara")
    _run(games, sea, 8)
    call = next(r for r in seen if r.type == "xo.call")
    assert "Jag stannar på djupet tills ni svarat ja" in call.text
    assert "I'm staying deep until you say yes" in reason_en(call.data["reasons"][-1])
    g.command("ja")
    _run(games, sea, 3)
    assert g.boat.state.ordered_depth <= 18


@pytest.mark.parametrize("answer", ("nej", None))
def test_without_a_yes_the_boat_stays_down_and_he_does_not_nag(answer):
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio)
    _run(games, sea, 15)
    if answer:
        g.command("svara")
        g.command(answer)
    for _ in range(REPEAT_S // 30 - 2):         # radion föreslår det igen: samma fråga ringer inte
        _up(radio, cooldown=30)
        _run(games, sea, 30)
    assert g.boat.state.ordered_depth == 60
    assert sum(r.type == "xo.ring" for r in seen) == 1


def test_logged_out_he_stays_down_and_says_so_when_the_captain_is_back():
    sea, games, g, seen, radio, xo = _deep(out=True)
    assert _up(radio)
    _run(games, sea, 15)
    assert g.boat.state.ordered_depth == 60 and xo.ring_t is None
    for n in range(6):                          # annat som hänt sedan trängde ut lappen ur lägesrapporten
        xo._wake("question", {"kind": "big", "type": str(n), "designation": f"S-{n}"})
    g.command("jag har befälet")
    _run(games, sea, 5)
    back = next(r for r in seen if r.type == "xo.handback")
    assert "Jag gick inte upp för den medan ni var borta" in back.text
    assert any("I didn't go up for it" in reason_en(r) for r in back.data["reasons"])


def test_other_reasons_to_go_up_are_as_before():
    """Bilden, titten, fixen, och en sambandstid som pågår (mottagningen)."""
    for case in ("photo", "fix", "window", "weather"):
        sea, games, g, seen, radio, xo = _deep()
        off = g.station(OfficerStation)
        if case == "photo":
            assert off.suggest("p", "off.suggest.photo_up", {"range": 2.0, "day": True}, order="periskopdjup", level=Level.MISSION, needed=True)
        elif case == "fix":
            assert off.suggest("p", "nav.suggest.fix", {"sigma": 2.0, "up": True}, order="periskopdjup", level=Level.MISSION, needed=True)
        elif case == "window":
            radio.window_pending = lambda: 0
            assert _up(radio)
        else:
            assert off.suggest("p", "off.suggest.before_weather", {"up": True, "report": True, "fix": True, "night": False},
                               order="periskopdjup", level=Level.MISSION)
        _run(games, sea, 15)
        assert g.boat.state.ordered_depth <= 18, case
        assert xo.ring_t is None, case


@pytest.mark.parametrize("type, data", (("radio.suggest.lights", {"n": 2, "seconds": 20, "risk": "liten"}), ("radio.suggest.report", {}),
                                        ("radio.suggest.decoy", {"seconds": 60}),
                                        ("off.suggest.before_weather", {"up": True, "report": True, "fix": False, "night": False})))
def test_every_ascent_for_a_report_is_asked_first(type, data):
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio, type=type, **data)
    _run(games, sea, 15)
    assert g.boat.state.ordered_depth == 60 and xo.ring_t is not None
    assert reason_text(xo.pending[-1]).endswith("sändningen är ert beslut.")


# --- ned igen när ingen svarat ------------------------------------------------------------------------------------------------
def _asked(out=False):
    """Båten är uppe, och radion har frågat om sändningen."""
    sea, games, g, seen, radio, xo = _deep(out)
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    _run(games, sea, 5)
    _ask(radio)
    _run(games, sea, 10)
    return sea, games, g, seen, radio, xo


def _ask(radio):
    return radio.suggest("task_report", "radio.suggest.task_report", {"now": True, "designation": "S-9", "seconds": 20, "risk": "liten"},
                         order="sänd rapport", cooldown=180, level=Level.MISSION)


@pytest.mark.parametrize("out", (False, True))
def test_unanswered_for_ten_minutes_he_goes_down_again_and_says_so(out):
    sea, games, g, seen, radio, xo = _asked(out)
    _run(games, sea, UNANSWERED_S - 30)
    assert g.boat.state.ordered_depth == 17 and xo._send_asked_t is not None
    _ask(radio)                                 # påminnelsen börjar inte om tiden
    _run(games, sea, 40)
    assert g.boat.state.ordered_depth == 60     # djupet han kom ifrån
    assert any(r.type == "xo.unanswered" for r in seen) != out
    g.command("jag har befälet")
    _run(games, sea, 5)
    back = next(r for r in seen if r.type == "xo.handback")
    assert "obesvarad i 10 minuter, och jag gick ned till 60 meter" in back.text
    assert any("went unanswered for 10 minutes" in reason_en(r) for r in back.data["reasons"])


def test_down_he_does_not_come_up_again_for_the_same_report():
    sea, games, g, seen, radio, xo = _asked()
    _run(games, sea, UNANSWERED_S + 10)
    for _ in range(25):                         # sedan kommer en sambandstid, och den är ett annat skäl
        _up(radio)
        _run(games, sea, 60)
        assert g.boat.state.ordered_depth == 60


@pytest.mark.parametrize("why", ("phone", "fix", "window", "task", "no", "sending"))
def test_another_reason_keeps_the_boat_up(why, monkeypatch):
    sea, games, g, seen, radio, xo = _asked()
    if why == "phone":
        g.command("djup 16")                    # kaptenens egen order
    elif why == "fix":
        xo._nav().tasks["fix"] = NavTask()
    elif why == "window":
        radio.window_pending = lambda: 0
    elif why == "task":
        monkeypatch.setattr(OfficerStation, "masts_for_task", lambda self: True)
    elif why == "no":
        g.command("svara")
        g.command("nej")
    else:
        radio.tx_done_t = g.now + 5000
    _run(games, sea, UNANSWERED_S + 60)
    assert g.boat.state.ordered_depth <= 18
    assert not any(r.type == "xo.unanswered" for r in seen)


def test_the_captains_yes_to_go_up_is_not_an_order_to_stay_up():
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio)
    _run(games, sea, 15)
    g.command("svara")
    g.command("ja")
    _run(games, sea, 200)
    assert g.boat.state.depth < 19
    _ask(radio)
    _run(games, sea, UNANSWERED_S + 20)
    assert g.boat.state.ordered_depth == 60


def test_the_clock_is_saved():
    sea, _, g, _, radio, xo = _asked()
    del radio.window_pending                    # provets, inte båtens
    h = Sea.from_state(sea.to_state()).games[0]
    assert xo._send_asked_t is not None and h.station(FirstOfficer)._send_asked_t == xo._send_asked_t
