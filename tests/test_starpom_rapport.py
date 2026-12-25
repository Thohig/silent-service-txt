"""Kaptenens beslut 2026-12-25: rapporten är hans att sända. Starpom ringer före uppgången (`sim/stations/report_ascent.py`)."""
import pytest

from test_karibiens_uppdrag import _run
from test_uppdragssteg import _freight, _placed

from sim.advice import Level
from sim.en.fras_befal import reason_text as reason_en
from sim.events import BY_ROOM
from sim.sea import Sea
from sim.stations import FirstOfficer
from sim.stations.officer import OfficerStation
from sim.stations.navigation.tasks import NavTask
from sim.stations.periscope import PeriscopeWatch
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
            radio.window_pending, radio._report_pending = (lambda: 0), (lambda: True)      # staben väntar lägesrapporten: masterna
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
    g.station(PeriscopeWatch).last_look_t = 10**6       # inget svep mitt i de tio minuterna: under det väntar han med att gå ned
    _run(games, sea, 5)
    _ask(radio)
    _run(games, sea, 10)
    return sea, games, g, seen, radio, xo


def _ask(radio, key="task_report"):
    return radio.suggest(key, "radio.suggest.task_report", {"now": True, "designation": "S-9", "seconds": 20, "risk": "liten"},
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


# --- granskningen av steget ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("out", (False, True))
@pytest.mark.parametrize("type, data", (("radio.suggest.task_report", {}), ("radio.suggest.lights", {"n": 2, "seconds": 20, "risk": "liten"})))
def test_a_schedule_the_cable_can_take_is_no_reason_to_go_up(out, type, data):
    """Sambandstiden tas emot på 40 meter med flytkabeln: starpom gick ändå upp för rapporten utan att ringa."""
    sea, games, g, seen, radio, xo = _deep(out)
    radio.window_pending, radio._report_pending = (lambda: 0), (lambda: False)
    g.command("djup 40", by="starpom")          # som han svarar på `radio.prewarn_vlf`
    _run(games, sea, 30)
    assert _up(radio, type=type, **data)
    _run(games, sea, 15)
    assert g.boat.state.ordered_depth == 40 and (xo.ring_t is None) == out
    g.command("jag har befälet")
    _run(games, sea, 5)
    assert ("medan ni var borta" in next(r for r in seen if r.type == "xo.handback").text) == out


def _central(asks=True):
    """Kaptenen har befälet i centralen, uppe, och radion har frågat om sändningen."""
    sea, games, g, seen = _placed("rapport", 20.0, xo=False)
    radio = g.station(RadioStation)
    radio.window_pending = lambda: None
    g.command("djup 17")
    g.boat.state.depth = 17.0
    _run(games, sea, 5)
    if asks:
        assert _ask(radio)
        _run(games, sea, 10)
    return sea, games, g, seen, radio, g.station(FirstOfficer)


def test_a_question_from_before_he_took_command_counts_from_then():
    sea, games, g, seen, radio, xo = _central()
    _run(games, sea, 200)
    g.command("starpom har befälet", by=BY_ROOM)
    _run(games, sea, UNANSWERED_S - 20)
    assert g.boat.state.ordered_depth == 17
    _run(games, sea, 40)                        # radion har inte frågat igen: dess spärr är längre
    assert g.boat.state.ordered_depth == 60


@pytest.mark.parametrize("how", ("nej", "ned och upp"))
def test_a_question_answered_in_the_central_is_not_unanswered(how):
    sea, games, g, seen, radio, xo = _central()
    if how == "nej":
        g.command("nej")
    else:
        g.command("djup 60")
        g.command("djup 17")
    g.command("starpom har befälet", by=BY_ROOM)
    _run(games, sea, UNANSWERED_S + 60)
    assert g.boat.state.ordered_depth == 17


def test_a_late_no_is_a_no():
    """Förslaget gick ut efter fem minuter, och efter tio sade han att ingen hade svarat."""
    sea, games, g, seen, radio, xo = _asked()
    _run(games, sea, 360)
    assert g.active_suggestion() is None and xo._decision() is not None
    g.command("nej")
    _run(games, sea, UNANSWERED_S)
    assert g.boat.state.ordered_depth == 17 and not any(r.type == "xo.unanswered" for r in seen)
    assert xo._decision() is None


def test_the_question_to_send_ends_when_the_boat_goes_down():
    sea, games, g, seen, radio, xo = _asked()
    _run(games, sea, 100)
    assert xo._decision() is not None
    g.command("djup 60", by="starpom")
    _run(games, sea, 5)
    assert xo._decision() is None


def test_a_late_yes_is_a_yes():
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio)
    _run(games, sea, 100)
    g.command("djup 80", by="starpom")          # hans egna beslut om djupet tar inte frågan från kaptenen
    _run(games, sea, 260)
    assert g.active_suggestion() is None
    g.command("ja")
    _run(games, sea, 3)
    assert g.boat.state.ordered_depth <= 18
    assert not any(r.type == "order.no_suggestion" for r in seen)


def test_the_captains_own_depth_ends_the_question_and_it_is_saved():
    sea, games, g, seen, radio, xo = _deep()
    assert _up(radio)
    _run(games, sea, 360)
    del radio.window_pending
    h = Sea.from_state(sea.to_state()).games[0]
    h.command("ja")
    assert h.boat.state.ordered_depth <= 18
    g.command("djup 100")
    g.command("ja")
    _run(games, sea, 15)
    assert g.boat.state.ordered_depth == 100 and any(r.type == "order.no_suggestion" for r in seen)


def test_a_sent_report_is_not_said_to_be_unsent():
    sea, games, g, seen, radio, xo = _asked()
    _run(games, sea, UNANSWERED_S + 10)
    assert any(r["kind"] == "unanswered" for r in xo.pending)
    g.command("periskopdjup")
    _run(games, sea, 200)
    g.command("sänd kort rapport")
    _run(games, sea, 120)
    assert radio.sent
    n = len(seen)                               # det han sade före sändningen var sant då
    g.command("lägesrapport")
    _run(games, sea, 10)
    assert not any("Rapporten är inte sänd" in r.text for r in seen[n:] if r.type.startswith("xo."))


def test_with_ring_only_in_danger_the_question_is_said_once():
    sea, games, g, seen, radio, xo = _deep()
    g.command("direktiv ring fara")
    for _ in range(3):
        _up(radio, cooldown=30)
        _run(games, sea, REPEAT_S + 300)
    assert sum(r.get("report") == "ask" for r in xo.pending) == 1 and g.boat.state.ordered_depth == 60


@pytest.mark.parametrize("kind", ("frakt", "foto"))
def test_a_ship_of_unknown_range_does_not_take_us_from_the_picture(kind, monkeypatch):
    """Fraktfartyget 1,6 sjömil bort och en trolig jagare utan avstånd i plottet: han gick ned för rapportens skull, och bilden togs aldrig."""
    if kind == "frakt":
        off = _freight(r=3.0)[2].station(OfficerStation)
        monkeypatch.setattr(OfficerStation, "threat_close", lambda self, deep=False: True)      # jagaren utan avstånd räknas som nära där
        assert off.masts_for_task()
        monkeypatch.setattr(OfficerStation, "_freight_ship_near", lambda self: True)            # rådet om att gå upp väntar: då också detta
        assert not off.masts_for_task()
    else:
        off = _placed("foto", 4.6)[2].station(OfficerStation)
        off.game.boat.state.ordered_course = 180.0
        assert not off.masts_for_task()
        off.game.boat.state.ordered_course = 0.0        # på väg dit: bilderna är nära
        assert off.masts_for_task()


def test_he_stays_a_while_after_the_task_needed_the_masts(monkeypatch):
    sea, games, g, seen, radio, xo = _asked()
    monkeypatch.setattr(OfficerStation, "masts_for_task", lambda self: self.now < UNANSWERED_S)
    _run(games, sea, UNANSWERED_S + 120)
    assert g.boat.state.ordered_depth == 17
    _run(games, sea, 240)
    assert g.boat.state.ordered_depth == 60


# --- omgranskningen: samma ordertext, en annan fråga ----------------------------------------------------------------------------
def _rings(seen):
    return sum(r.type == "xo.ring" for r in seen)


def test_after_a_yes_to_go_up_the_phone_rings_about_the_sending():
    """Frågan uppe ringde, ingen svarade, och båten gick ned. Kaptenens ja tog den upp igen, men samma ordertext ringde inte om inom tio
    minuter: han gick ned och sade att ingen hade svarat, fast kaptenen aldrig fått frågan."""
    sea, games, g, seen, radio, xo = _asked()
    _run(games, sea, UNANSWERED_S + 10)
    xo._asked["suggestion:sänd rapport"] = g.now    # det ringde om samma ordertext också strax innan han gick ned
    assert g.boat.state.ordered_depth == 60
    for _ in range(20):                         # när läget tillåter det frågar radion om vägen upp
        if _up(radio, cooldown=0):
            break
        _run(games, sea, 10)
    _run(games, sea, 30)
    g.command("svara")
    g.command("ja")
    _run(games, sea, 150)
    assert g.boat.state.depth < 19 and g.now - xo._asked["suggestion:sänd rapport"] < REPEAT_S
    n, t = _rings(seen), g.now
    assert _ask(radio, "again")
    _run(games, sea, 30)
    assert _rings(seen) == n + 1 and xo._send_asked_t >= t and xo._decision() is not None


def test_a_reminder_of_the_same_report_does_not_ring():
    sea, games, g, seen, radio, xo = _asked()
    t, n = xo._send_asked_t, _rings(seen)
    _run(games, sea, 320)
    assert _ask(radio, "again")
    _run(games, sea, 30)
    assert _rings(seen) == n and xo._send_asked_t == t


def _opens(radio, t):
    """En sambandstid öppnar vid t, och staben väntar lägesrapporten."""
    radio.windows, radio.report_windows, radio._report_due = [t], {t}, lambda i: True


@pytest.mark.parametrize("out", (False, True))
def test_a_schedule_that_opens_gets_its_own_ten_minutes(out):
    """Frågan om en annan rapport var nio minuter gammal när sambandstiden öppnade: båten gick ned en minut senare, med lägesrapporten nyss frågad."""
    sea, games, g, seen, radio, xo = _asked(out)
    t = g.now + UNANSWERED_S - 60
    _opens(radio, t)
    _run(games, sea, UNANSWERED_S + 20)
    asked = xo._send_asked_t
    assert g.boat.state.ordered_depth == 17 and t <= asked < t + 60      # radion har frågat om lägesrapporten
    _run(games, sea, asked + UNANSWERED_S - 10 - g.now)
    assert g.boat.state.ordered_depth == 17
    _run(games, sea, 30)
    assert g.boat.state.ordered_depth == 60     # obesvarad också den: ned, fast tiden ännu är öppen


def test_a_no_in_an_open_schedule_is_not_asked_again_and_not_called_unanswered():
    """Radion påminner var tredje minut i en öppen sambandstid. Efter kaptenens nej räknades varje påminnelse som en ny fråga: telefonen ringde
    fem till sju gånger, och den som inte svarade igen fick höra att ingen svarat."""
    sea, games, g, seen, radio, xo = _asked()
    _opens(radio, g.now + 60)
    _run(games, sea, 100)
    assert xo._send_asked_t is not None and xo._send_asked[-1].startswith("window:")
    g.command("svara")
    g.command("nej")
    _run(games, sea, 5)
    rings, wake = [], xo._wake
    xo._wake = lambda level, reason, fresh=False: (rings.append((reason["kind"], fresh)), wake(level, reason, fresh=fresh))
    for _ in range(12):                         # radions påminnelser, arton minuter
        _ask(radio, f"again{g.now}")
        _run(games, sea, 90)
        assert xo._send_asked_t is None
    assert ("suggestion", True) not in rings    # telefonen får ringa om annat (telegram), och om samma fråga högst var tionde minut
    assert not any(r.type == "xo.unanswered" for r in seen) and g.boat.state.ordered_depth == 17
    g.command("djup 60")                        # nere är nejet förbrukat: nästa gång är det en ny fråga
    _run(games, sea, 5)
    assert xo._send_no == ()


def test_he_waits_for_the_radio_to_ask_about_the_schedule():
    sea, games, g, seen, radio, xo = _asked()
    t = g.now + UNANSWERED_S - 60
    _opens(radio, t)
    radio._report_advice = lambda i, w0: None
    _run(games, sea, UNANSWERED_S + 300)
    assert g.boat.state.ordered_depth == 17
    _run(games, sea, 300)                       # men inte hela tiden ut
    assert g.boat.state.ordered_depth == 60


def test_two_reports_by_turns_do_not_keep_the_boat_up():
    sea, games, g, seen, radio, xo = _asked()
    for n in range(16):
        radio.suggest(f"turn{n}", ("radio.suggest.lights", "radio.suggest.task_report")[n % 2],
                      {"now": True, "designation": "S-9", "n": 2, "seconds": 20, "risk": "liten"}, order="sänd rapport", cooldown=0, level=Level.MISSION)
        _run(games, sea, 90)
    assert any(r.type == "xo.unanswered" for r in seen)


# --- utläggning 12: rapporten om varje fartyg är sin egen fråga ----------------------------------------------------------------
def _ask_about(radio, designation, n=0):
    return radio.suggest(f"about{designation}{n}", "radio.suggest.task_report",
                         {"now": True, "designation": designation, "seconds": 20, "risk": "liten"}, order="sänd rapport", cooldown=0, level=Level.MISSION)


def test_a_no_about_one_ship_does_not_silence_the_report_about_the_next():
    """Nejet räknades på rådets typ: rapporten om nästa fartyg ringde aldrig, och ingen tid gick för den."""
    sea, games, g, seen, radio, xo = _asked()
    g.command("svara")
    g.command("nej")
    _run(games, sea, 5)
    assert xo._send_asked_t is None
    n, t = _rings(seen), g.now
    assert _ask_about(radio, "S-12")
    _run(games, sea, 30)
    assert _rings(seen) == n + 1 and xo._send_asked_t is not None and xo._send_asked_t >= t


def test_a_new_ship_every_other_minute_does_not_keep_the_boat_up():
    sea, games, g, seen, radio, xo = _asked()
    t = xo._send_asked_t
    for n in range(20):
        _ask_about(radio, f"S-{20 + n}")
        _run(games, sea, 120)
        if g.boat.state.ordered_depth > 30:
            break
    down = g.now
    _run(games, sea, 10)                        # beskedet ska hinna fram
    assert any(r.type == "xo.unanswered" for r in seen)
    assert UNANSWERED_S + 60 < down - t <= 2 * UNANSWERED_S + 150      # längre än för en enda rapport, men inte utan gräns


def test_the_next_ship_after_the_handover_gets_its_ten_minutes():
    """Frågan om det första fartyget stod en kvart i centralen, och för nästa gick båten ned efter tre minuter."""
    sea, games, g, seen, radio, xo = _central(asks=False)
    assert _ask_about(radio, "S-9")
    _run(games, sea, 900)
    g.command("starpom har befälet", by=BY_ROOM)
    _run(games, sea, 120)
    assert _ask_about(radio, "S-12")
    _run(games, sea, UNANSWERED_S - 120 - 20)
    assert g.boat.state.ordered_depth == 17
    _run(games, sea, 120 + 60)
    assert g.boat.state.ordered_depth == 60


def test_the_no_is_noted_on_the_report_the_captain_answered():
    """Två frågor stod: om S-12, och påminnelsen om S-9 som kaptenen svarade nej på. Nejet hamnade på S-12, den senast tillagda."""
    sea, games, g, seen, radio, xo = _asked()
    assert _ask_about(radio, "S-12")
    _run(games, sea, 30)
    assert _ask_about(radio, "S-9", 2)
    _run(games, sea, 30)
    assert g.suggestion_advice["mark"].endswith(":S-9")
    g.command("svara")
    g.command("nej")
    _run(games, sea, 5)
    assert [w.rpartition(":")[2] for w in xo._send_no] == ["S-9"]
    n = _rings(seen)
    assert _ask_about(radio, "S-12", 3)         # den har han inte svarat om
    _run(games, sea, 30)
    assert _rings(seen) == n + 1 and xo._send_asked_t is not None
