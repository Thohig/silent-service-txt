"""Pejlplatsen (RA5, `sim/pejlplatsen.py`): långa eller täta sändningar från samma plats, hos fienden och hos radiomannen."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

from varld import epoch_game  # noqa: E402

from sim import campaign, enemy, medbatar, pejlplatsen, phrases  # noqa: E402
from sim.en.fras_radio import PHRASES as ENGLISH  # noqa: E402
from sim.enemy import RingSearch  # noqa: E402
from sim.entities import Emission  # noqa: E402
from sim.events import HuntSigns, OwnSoundMade, ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.knowledge import ContactTrack  # noqa: E402
from sim.pejlplatsen import Fix, center, same_place, weight  # noqa: E402
from sim.reports import Quality  # noqa: E402
from sim.stations.radio.station import RadioStation  # noqa: E402
from sim.stations.sonar_room import PING_KNOWN_S, SonarRoom  # noqa: E402
from server.omrade import all_areas  # noqa: E402
from skytt import sea_game  # noqa: E402


@pytest.fixture
def g():
    return epoch_game("karibien", 1, boats=2, phase="kris")


def _heard(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _run(g, s):
    for _ in range(s):
        g.tick()


def _send(g, x, y, seconds=60.0, boat=None):
    g.world.emissions.append(Emission("hf", x, y, boat or g.boat.id, g.now, duration=seconds))
    g.scenario.theatre._hunt_consequences(g.world)


def _up(g):
    g.boat.state.depth = g.boat.state.ordered_depth = 15.0
    g.boat.state.speed = g.boat.state.ordered_speed = 0.0


# ---------------------------------------------------------------------- regeln
def test_one_short_transmission_is_nothing_and_more_or_longer_ones_are():
    f = lambda t, s=22.0, x=0.0: Fix(t, x, 0.0, 1.75, s)  # noqa: E731
    assert weight([f(0)]) == weight([f(0, 34.0)]) == 0
    assert weight([f(0), f(1)]) == 1 and weight([f(0, 60.0)]) == 1
    assert weight([f(0), f(1), f(2)]) == 2 and weight([f(0, 60.0), f(1, 60.0)]) == 2
    old = [f(0), f(3600), f(3600, x=pejlplatsen.MOVE_NM)]
    assert same_place(old, 0.0, 0.0, pejlplatsen.SPOT_S + 1) == [old[1]]        # för länge sedan, och för långt bort
    x, y, sigma = center([f(0), f(1, x=2.0)])
    assert (x, y) == (1.0, 0.0) and sigma == pytest.approx(1.75 / 2 ** 0.5)
    assert pejlplatsen.HEARD_S == enemy.DF_MIN_S


# ---------------------------------------------------------------------- fienden
def test_two_from_the_same_place_give_a_tighter_and_longer_search_round_both_fixes(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 30.0)
    grp = th.hunters[0]
    assert grp.ais[0].search.r_max == RingSearch(0, 0, 0, 0).r_max and "war_spots" not in g.world.mission
    first = th.fixes[g.boat.id][0]
    g.world.time += 900
    th.fixes[g.boat.id][0] = Fix(first.t, o.x, o.y, first.sigma, 30.0)       # säkert inom SPOT_NM från nästa, vad slumpen än säger
    _send(g, o.x, o.y, 30.0)
    assert g.world.mission["war_spots"] == 1 and len(th.hunters) == 1
    for ai in grp.ais:
        assert (ai.search.grow_kn, ai.search.r_max) == (campaign.SPOT_GROW_KN, campaign.SPOT_RING_NM)
        assert ai.search.r0 == pytest.approx(center(th.fixes[g.boat.id])[2] + 1.0) and ai.search.r0 < 2.5
    normal = min(campaign.SEARCH_MAX_S, campaign.SEARCH_BASE_S + campaign.SEARCH_PER_LEVEL_S * th.readiness.at(g.now))
    assert grp.until == g.now + int(normal) + campaign.SPOT_LONGER_S


def test_the_clearest_place_brings_a_second_group_but_never_a_third(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 120.0)                       # tydligast genast, men gruppen är nyss sänd
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 1
    g.world.time += campaign.SPOT_SECOND_S
    for f in th.fixes[g.boat.id]:                   # säkert samma plats, vad slumpen än säger
        th.fixes[g.boat.id] = [Fix(f.t, o.x, o.y, f.sigma, f.seconds)]
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 2 and all(ai.search.r_max == campaign.SPOT_RING_NM for grp in th.hunters for ai in grp.ais)
    g.world.time += campaign.SPOT_SECOND_S
    _send(g, o.x, o.y, 120.0)
    assert len(th.hunters) == 2


def test_the_next_group_comes_sooner_to_a_place(g):
    th = g.scenario.theatre
    assert th._hunt_gap(0.0, 0) == campaign.HUNT_GAP_S and th._hunt_gap(1.0, 2) == th._hunt_gap(1.0, 0) / 3


def test_short_and_moved_is_as_before(g):
    th, o = g.scenario.theatre, g.boat.state
    _send(g, o.x, o.y, 30.0)
    g.world.time += 3600
    _send(g, o.x + 25.0, o.y, 30.0)
    assert "war_spots" not in g.world.mission
    assert all(ai.search.r_max == 20.0 and ai.search.grow_kn == campaign.SEARCH_GROW_KN for ai in th.hunters[0].ais)


def test_a_moved_boat_leaves_the_tight_ring_when_they_lose_her_or_hear_her_elsewhere():
    rs = RingSearch(0.0, 0.0, 0, 2.0, grow_kn=campaign.SPOT_GROW_KN, r_max=campaign.SPOT_RING_NM)
    assert rs.radius(10 ** 5) == campaign.SPOT_RING_NM
    rs.restart(5.0, 5.0, 100)
    assert (rs.grow_kn, rs.r_max) == (campaign.SEARCH_GROW_KN, 20.0)


def test_a_staff_boat_and_a_sea_without_the_epoch_have_no_places(g, monkeypatch):
    monkeypatch.setattr(medbatar, "is_staff", lambda w, b: True)
    monkeypatch.setattr(campaign, "is_staff", lambda w, b: True)
    _send(g, 10.0, 10.0)
    assert not g.scenario.theatre.fixes
    monkeypatch.undo()
    g.world.epoch = None
    _send(g, 20.0, 10.0)
    assert not g.scenario.theatre.fixes


def test_under_the_ice_the_submarine_searches_there_longer():
    g = epoch_game("nord3", 1, boats=2, phase="kris")
    th = g.scenario.theatre
    _send(g, 20.0, 20.0, 120.0)
    s = th.sub_searches[0]
    normal = min(campaign.SEARCH_MAX_S, campaign.SEARCH_BASE_S + campaign.SEARCH_PER_LEVEL_S * th.readiness.at(g.now))
    assert s.until == g.now + int(normal) + 2 * campaign.SPOT_LONGER_S


# ---------------------------------------------------------------------- radiomannen
def test_the_radioman_asks_once_before_the_second_from_the_same_place(g):
    heard, radio = _heard(g), g.station(RadioStation)
    _up(g)
    g.command("sänd kort rapport")
    _run(g, 60)
    assert len(radio._sent_from) == 1 and "radio.spot_confirm" not in [r.type for r in heard]
    _up(g)
    g.command("sänd kort rapport")
    _run(g, 5)
    ask = next(r for r in heard if r.type == "radio.spot_confirm")
    assert "sände härifrån för en minut sedan" in ask.text and "8 sjömil" in ask.text and radio.tx_done_t is None
    g.command("ja")
    assert radio.tx_done_t is not None
    _run(g, 60)
    _up(g)
    g.command("sänd kort rapport")                      # han har sagt det: ingen fråga till härifrån
    assert radio.tx_done_t is not None


def test_no_question_after_moving_when_hunted_or_when_it_cannot_be_sent(g):
    radio = g.station(RadioStation)
    x, y = g.own_position_estimate()
    radio._sent_from = (Fix(g.now, x + pejlplatsen.MOVE_NM, y, 0.5, 22.0),)
    assert radio.spot_word(22) == {}
    radio._sent_from = (Fix(g.now, x, y, 0.5, 22.0),)
    assert radio.spot_word(22)["spot"]["n"] == 1
    heard = _heard(g)
    g.boat.state.depth = 60.0
    g.command("sänd kort rapport")
    _run(g, 30)
    assert [r.type for r in heard if r.type.startswith("radio.")] == ["radio.refused"]
    _up(g)
    g.bus.publish(HuntSigns(g.now, "ping"))
    g.command("sänd kort rapport")
    assert radio.tx_done_t is not None
    g.world.epoch = None
    assert radio.spot_word(200) == {}


def test_afterwards_he_says_why_they_came_only_from_what_is_known(g):
    heard, radio = _heard(g), g.station(RadioStation)
    x, y = g.own_position_estimate()
    t0 = g.now
    radio._sent_from = (Fix(t0, x, y, 0.5, 22.0), Fix(t0 + 1, x, y, 0.5, 22.0))
    tr = ContactTrack("S-77", t0 + 300, "trolig jagare", Quality.OSAKER)
    g.knowledge.tracks["S-77"] = tr
    g.world.time += 30 * 60
    assert radio._came(radio._sent_from[-1]) is None    # hörd efter fem minuter: han var redan nära
    tr.first_t = t0 + 25 * 60
    assert radio._came(radio._sent_from[-1])[0] == "heard"
    g.bus.publish(HuntSigns(g.now, "ping"))
    for _ in range(60):
        radio._spot_watch()
        g.world.time += 1
    _run(g, 40)
    came = [r for r in heard if r.type == "radio.spot_came"]
    assert len(came) == 1 and came[0].data["why"] == "hunted" and came[0].quality == Quality.GOD
    assert "30 minuter efter att vi sänt 2 gånger från samma plats. Troligen" in came[0].text
    assert "They found us 30 minutes after we had transmitted 2 times" in ENGLISH["radio.spot_came"](came[0].data)


def test_one_short_transmission_is_never_the_explanation(g):
    radio, heard = g.station(RadioStation), _heard(g)
    radio._sent_from = (Fix(g.now, *g.own_position_estimate(), 0.5, 22.0),)
    g.world.time += 30 * 60
    g.bus.publish(HuntSigns(g.now, "ping"))
    _run(g, 60)
    assert "radio.spot_came" not in [r.type for r in heard]


def test_the_warning_stands_in_the_advice_in_both_languages():
    d = {"now": True, "position": True, "short": True, "short_s": 22, "seconds": 60, "risk": "måttlig"}
    for n, sv, en in ((0, "Så lång sändning", "that long"), (1, "sände härifrån för 5 minuter", "from here 5 minutes ago"),
                      (3, "sänt härifrån 3 gånger", "from here 3 times")):
        w = {**d, "spot": {"n": n, "min": 5, "long": not n, "move": 8}}
        assert sv in phrases.PHRASES["radio.suggest.report"](w) and en in ENGLISH["radio.suggest.report"](w)
        assert sv not in phrases.PHRASES["radio.suggest.report"](d)


def test_places_and_transmissions_are_saved(g):
    radio = g.station(RadioStation)
    _send(g, 10.0, 10.0)
    radio._sent_from = (Fix(g.now, 1.0, 2.0, 0.5, 22.0),)
    h = Game.from_state(g.to_state())
    h = h[0] if isinstance(h, (list, tuple)) else h
    assert h.scenario.theatre.fixes == g.scenario.theatre.fixes
    assert h.station(RadioStation)._sent_from == radio._sent_from


# ---------------------------------------------------------------------- granskningen
@pytest.mark.parametrize("area", all_areas())
def test_a_transmission_is_heard_in_every_area_the_server_can_open(area):
    """I passen fällde en enda pejlad sändning hela havet (`PassTheatre._search` tog inte emot platsen)."""
    g = sea_game(area, 1, "krig")
    o = g.boat.state
    for _ in range(3):
        g.world.emit_em(Emission("hf", o.x, o.y, g.boat.id, g.now, duration=60.0))
        _run(g, 3)
    assert g.world.mission["war_df"] == 3
    passes = area in ("bjorno", "giuk")
    assert bool(g.scenario.theatre.fixes) != passes         # där finns ingen jaktgrupp, så platsen räknas inte …
    x, y = g.own_position_estimate()
    g.station(RadioStation)._sent_from = (Fix(g.now, x, y, 0.5, 60.0),)
    assert bool(g.station(RadioStation).spot_word(60)) != passes        # … och radiomannen säger inte att de söker länge


def test_in_peace_no_second_group_comes_but_in_the_crisis():
    for phase, groups in (("fred", 1), ("kris", 2)):
        g = epoch_game("karibien", 1, boats=2, phase=phase)
        th, o = g.scenario.theatre, g.boat.state
        for _ in range(3):
            _send(g, o.x, o.y, 120.0)
            g.world.time += campaign.SPOT_SECOND_S
            th.fixes[g.boat.id] = [Fix(f.t, o.x, o.y, f.sigma, f.seconds) for f in th.fixes[g.boat.id]]
        assert len(th.hunters) == groups, phase


def test_under_the_ice_the_second_submarine_waits_too():
    g = epoch_game("nord3", 101, boats=2, phase="krig")
    th, o = g.scenario.theatre, g.boat.state
    for wait, n in ((60, 1), (campaign.SPOT_SECOND_S, 1), (60, 2), (0, 2)):
        _send(g, o.x, o.y, 120.0)
        th.fixes[g.boat.id] = [Fix(f.t, o.x, o.y, f.sigma, f.seconds) for f in th.fixes[g.boat.id]]
        assert len(th.sub_searches) == n
        g.world.time += wait


@pytest.mark.parametrize("area", ["karibien", "nord3"])
def test_another_boat_does_not_pay_for_the_clear_place(area):
    def search(first):
        g = epoch_game(area, 111, boats=2, phase="krig")
        g.sea.wake(1, fresh=True)
        th, (a, b) = g.scenario.theatre, g.world.boats[:2]
        _send(g, a.state.x, a.state.y, first, a.id)
        g.world.time += 600
        _send(g, b.state.x, b.state.y, 30.0, b.id)
        s = (th.sub_searches if th.under_ice else th.hunters)[-1]
        assert (s.boat, s.longer) == (b.id, 0)
        return s.until - g.now
    assert search(120.0) == search(30.0)                    # A sänder länge eller kort: B:s jakt är lika lång


def test_the_group_that_searches_the_boat_moves_and_the_other_stays():
    a, b = campaign.HunterGroup([], [], 100, boat="A"), campaign.HunterGroup([], [], 100, boat="B")
    assert campaign._searching([a, b], "A", 0) == [a] and campaign._searching([a, b], "C", 2) == [b]
    assert campaign._searching([a, b, a], "A", 2) == [a, a] and campaign._searching([a, b, a], "A", 0) == [a]


def _hunted_after_two(g, before=lambda: None):
    radio = g.station(RadioStation)
    x, y = g.own_position_estimate()
    radio._sent_from = (Fix(g.now, x, y, 0.5, 22.0), Fix(g.now + 1, x, y, 0.5, 22.0))
    g.world.time += 1800
    before()
    g.bus.publish(HuntSigns(g.now, "ping"))
    return radio._came(radio._sent_from[-1])


def _old_destroyer(g):
    g.knowledge.tracks["S-77"] = ContactTrack("S-77", g.now - 5400, "trolig jagare", Quality.OSAKER)


def test_he_does_not_blame_the_transmission_when_something_else_explains_it(g):
    pinger = {"last": g.now, "fast": True, "hunting": True}
    pings = g.station(SonarRoom)._pings
    assert _hunted_after_two(g)[0] == "hunted"
    g.knowledge.hunts.clear()
    found = _hunted_after_two(g, lambda: _old_destroyer(g))
    assert found[0] == "hunted_maybe" and found[3] == Quality.OSAKER        # han kan ha hittat oss: kanske
    g.knowledge.hunts.clear()
    pings["S-77"] = pinger
    assert _hunted_after_two(g) is None                                     # det är han som pingar
    g.knowledge.hunts.clear()
    pings["S-78"] = dict(pinger)
    assert _hunted_after_two(g, lambda: g.knowledge.tracks.update(
        {"S-78": ContactTrack("S-78", g.now - 60, "trolig jagare", Quality.OSAKER)}))[0] == "hunted"       # en ny är med
    for kind in ("ping", "launch"):
        g.knowledge.hunts.clear()
        assert _hunted_after_two(g, lambda: g.bus.publish(OwnSoundMade(g.now - 60, kind))) is None


def test_a_known_hunter_is_not_new_because_sonar_dropped_its_name(g):
    """Pingaren tappade beteckningen (`SonarRoom._forget_names`): radion sade "troligen pejlade de oss då" om en jagare som var känd långt före
    sändningen (Norska havet i krig, ja-boten, frö 4)."""
    sonar, t0 = g.station(SonarRoom), g.now

    def drop(d, first_t):
        g.knowledge.hunts.clear()
        g.knowledge.tracks[d] = ContactTrack(d, first_t, "trolig jagare", Quality.OSAKER)
        sonar._pings = {d: {"last": g.now, "known": g.now - PING_KNOWN_S - 1, "fast": True, "hunting": True, "bearing": 10.0, "rl": 150.0}}
        sonar._forget_names()
        assert [k.startswith("okänd") for k in sonar._pings] == [True]
    assert _hunted_after_two(g, lambda: drop("S-77", t0 - 5400)) is None
    assert _hunted_after_two(g, lambda: drop("S-78", g.now - 60))[0] == "hunted"        # den kom efter sändningen


def test_a_known_hunter_is_not_new_when_his_pings_slow_down_or_another_joins(g):
    """Radion teg medan jakten pågick men sade samma sak några minuter senare, när takten gått ned (Norska havet i krig, ja-boten, frö 4),
    eller när ett nytt fartyg började pinga långt in i jakten."""
    sonar = g.station(SonarRoom)

    def slowed():
        g.knowledge.tracks["S-77"] = ContactTrack("S-77", g.now - 9000, "trolig jagare", Quality.OSAKER)
        sonar._pings = {"okänd1": {"last": g.now, "was": "S-77", "fast": False, "hunting": False, "hunt_t": g.now, "bearing": 10.0, "rl": 150.0}}
    assert _hunted_after_two(g, slowed) is None
    g.knowledge.tracks["S-78"] = ContactTrack("S-78", g.knowledge.hunts[-1].t0 + 1800, "trolig jagare", Quality.OSAKER)
    sonar._pings["S-78"] = {"last": g.now, "fast": True, "hunting": True}
    hunt = g.knowledge.hunts[-1]
    ships = [g.knowledge.tracks[d] for d in ("S-77", "S-78")]
    assert g.station(RadioStation)._hunter_is_new(hunt, ships, hunt.t0 - 600) is None


def test_the_report_the_staff_wants_is_kept_short(g, monkeypatch):
    """Fyra kontakter är 70 sekunder och drar hit dem ensamma: då räcker den uppgiften gäller."""
    from sim.dispatch import ReportedContact
    radio, heard, k = g.station(RadioStation), _heard(g), g.knowledge
    _up(g)
    x, y = g.own_position_estimate()
    cs = [ReportedContact(f"S-{i}", "jagare", x, y + 12, 90.0, 12.0, Quality.GOD, g.now) for i in range(1, 6)]
    n = 5
    monkeypatch.setattr("sim.dispatch.contacts_of", lambda k, target=None, limit=5: [c for c in cs[:n] if target in (None, c.designation)])
    monkeypatch.setattr(radio, "_task_target", lambda: ("S-2", Quality.GOD))
    monkeypatch.setattr(radio, "_report_due", lambda i: False)
    k.order_tasks = frozenset({"följ", "rapport"})
    given = []
    monkeypatch.setattr(radio, "suggest", lambda key, type, data, **kw: given.append((type, data, kw["order"])))
    radio._task_report_advice()
    n = 3
    radio._task_report_advice()
    (_, long, o1), (_, short, o2) = given
    assert o1 == "sänd rapport om S-2" and long["seconds"] < pejlplatsen.LONG_S <= long["whole"] and "spot" not in long
    assert o2 == "sänd rapport" and "whole" not in short and short["seconds"] < pejlplatsen.LONG_S
    assert "om S-2 nu, utan de andra" in phrases.PHRASES["radio.suggest.task_report"](long)
    assert "only the report on S-2" in ENGLISH["radio.suggest.task_report"](long)
    assert "om S-2 nu" not in phrases.PHRASES["radio.suggest.task_report"](short)
    n = 5
    g.command(o1)
    assert [c.designation for c in radio._tx.contacts] == ["S-2"] and not radio._tx_advised
    assert not [r for r in heard if r.type == "radio.refused"]


def test_he_promises_only_what_could_have_been_done_otherwise(g):
    radio, heard = g.station(RadioStation), _heard(g)
    x, y = g.own_position_estimate()

    def told(seconds, advised, tasks):
        g.knowledge.hunts.clear()
        g.knowledge.order_tasks = frozenset(tasks)
        radio._spot_told_t = -10**9
        radio._sent_from, radio._sent_advised = (Fix(g.now, x, y, 0.5, seconds),), (g.now,) if advised else ()
        g.world.time += 1800 - g.now % 30
        g.bus.publish(HuntSigns(g.now, "ping"))
        radio._spot_watch()
        _run(g, 40)
        r = [r for r in heard if r.type == "radio.spot_came"][-1]
        return r.text, ENGLISH[r.type](r.data)
    sv, en = told(90.0, False, {"patrull"})
    assert "Nästa gång sänder vi kort, och går minst 8" in sv and "we transmit briefly, and move at least 8" in en
    sv, en = told(90.0, True, {"patrull"})
    assert "Nästa gång går vi minst 8" in sv and "Next time we move" in en
    sv, en = told(90.0, True, {"råken"})
    assert "Nästa gång" not in sv and "Next time" not in en
    sv, en = told(90.0, False, {"råken"})
    assert sv.endswith("Nästa gång sänder vi kort.") and en.endswith("Next time we transmit briefly.")


def test_the_advice_to_move_is_not_given_when_the_order_names_the_place(g):
    radio = g.station(RadioStation)
    x, y = g.own_position_estimate()
    radio._sent_from = (Fix(g.now, x, y, 0.5, 22.0),)
    g.knowledge.order_tasks = frozenset({"råken"})
    d = {**radio.spot_word(22), "seconds": 22}
    assert d["spot"]["move"] == 0
    assert "sjömil" not in phrases.PHRASES["radio.spot_confirm"](d) and "miles" not in ENGLISH["radio.spot_confirm"](d)
    g.knowledge.order_tasks = frozenset({"patrull"})
    d = {**radio.spot_word(22), "seconds": 22}
    assert "8 sjömil" in phrases.PHRASES["radio.spot_confirm"](d) and "8 miles" in ENGLISH["radio.spot_confirm"](d)


def test_a_yes_to_the_crews_advice_is_remembered_as_theirs(g):
    radio = g.station(RadioStation)
    _up(g)
    g.accepting = True
    g.command("sänd kort rapport")
    g.accepting = False
    _run(g, 60)
    assert radio._sent_advised == (radio._sent_from[-1].t,)


def test_the_scouting_report_keeps_the_ships_most_likely_to_be_the_force(g, monkeypatch):
    """Med bara en kontakt blev det en gång fel jagare, och uppgiften missad: tre ryms, transporterna vi hör nu först."""
    from sim.dispatch import SentReport, ReportedContact
    radio, k = g.station(RadioStation), g.knowledge
    monkeypatch.setattr(radio, "_of_the_force", lambda c, sigma=0.0: c.designation != "S-6")
    cs = []
    for i, (word, age) in enumerate((("jagare", 0), ("stort fartyg", 3600), ("jagare", 60), ("stort fartyg", 60), ("stort fartyg", 0)), 1):
        k.tracks[f"S-{i}"] = ContactTrack(f"S-{i}", g.now, word, Quality.GOD)
        cs.append(ReportedContact(f"S-{i}", word, 0.0, 0.0, 90.0, 12.0, Quality.GOD, g.now - age))
    r = SentReport(g.now, "full", (0.0, 0.0, 0.5), tuple(cs))
    out = radio._under_long(r)
    assert [c.designation for c in out.contacts] == ["S-4", "S-5", "S-1"] and out.duration_s < pejlplatsen.LONG_S <= r.duration_s
