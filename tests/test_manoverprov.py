"""Rundturen till sjöss och manöverprovet (H2): erbjuds en gång var, görs i alla fyra haven, avbryts av ett larm."""
import json
import random
import re
from types import SimpleNamespace

import pytest

from server.omrade import WORLD_AREAS, build_area
from sim.events import ReportDelivered
from sim.game import Game
from sim.net import Room
from sim.reports import Quality
from sim.scenario import SCENARIOS, build_scenario
from sim.sea import Sea
from sim.stations.harbor_officer import OFFERS
from sim.stations.maneuver_trial import ICE_STEPS, NAMES, PHRASES, RU_PHRASES, STEPS, WHY, ManeuverTrialOfficer
from sim.stations.officer import OfficerStation


def _aboard(area: str, seed: int = 1, offers=OFFERS):
    """En ny båt i havet, som klienten går in med den (`Room.offer`)."""
    scs = build_area(area, random.Random(seed))
    sea = Sea(scs[0].world)
    room = Room(area, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scs])
    for n in range(len(room.games)):
        sea.rest(n)
    g, out = room.games[0], []
    g.bus.subscribe(ReportDelivered, lambda e: out.append((g.now, e.report)))
    room.seats[0].connect()
    room.offer(0, list(offers))
    return room, g, out


def _run(room, g, seconds: int, answer=None, until=None) -> None:
    """answer(nyckel) → svaret på ett förslag som stått 5 s, eller None."""
    end = g.now + seconds
    while g.now < end and not g.over and not (until and until()):
        room.advance(1.0)
        s = g.active_suggestion()
        if answer and s and s[2] <= g.now - 5 and (a := answer(s[0])):
            g.command(a)


def _trial(g) -> ManeuverTrialOfficer:
    return g.station(ManeuverTrialOfficer)


def _bot(g, tour: str = "nej"):
    """Kaptenen som bara svarar på det starpom frågar om: det första uppdraget nej, rundturen `tour`, provet ja."""
    def answer(key):
        if key == "rundtur":
            return tour
        if key == "första uppdraget":       # frågan före rundturen
            return "nej"
        return "ja" if key in ("vidare", "manöverprov") or key == _trial(g).order else None
    return answer


def _types(out) -> list[str]:
    return [r.type for _, r in out]


@pytest.mark.slow
@pytest.mark.parametrize("area", WORLD_AREAS)
def test_a_bot_does_the_trial_in_every_sea(area):
    done = 0
    for seed in (1, 2, 3):
        room, g, out = _aboard(area, seed)
        before = dict(g.world.mission)
        _run(room, g, 2500, _bot(g), until=lambda: "trial.done" in _types(out) or "trial.another_time" in _types(out))
        types = _types(out)
        steps = [r.data["step"] for _, r in out if r.type == "trial.step"]
        assert steps, (area, seed, types[-10:])
        assert set(steps) <= set(ICE_STEPS if area == "nord3" else STEPS)
        if area == "nord3":
            assert "periskop" not in steps and "is" in steps
        assert not g.over and g.world.mission.keys() - before.keys() <= {
            "boarded_t", "tasks", "report_requested", "contact_t", "setups"}      # provet är inget uppdrag; stabens första order är det (9.2)
        assert g.scenario.theatre.assignment(g.boat) is not None
        if "trial.done" in types:
            done += 1
            start = next(t for t, r in out if r.type == "trial.start")
            took = next(t for t, r in out if r.type == "trial.done") - start
            assert 300 <= took <= 780, (area, seed, took)
            assert types.count("tour.offer") <= 2         # en gång till bara om lotsen gick före den första
    assert done >= 2, area


def test_the_offers_come_one_at_a_time_after_the_briefing():
    room, g, out = _aboard("karibien", 3)
    _run(room, g, 125, lambda k: "nej" if k in OFFERS else None)
    types = _types(out)
    order = [types.index(t) for t in ("brief.patrol", "first.offer", "tour.offer", "trial.offer", "sonar.ping.summary")]
    assert order == sorted(order), types
    assert types.count("first.offer") == types.count("tour.offer") == types.count("trial.offer") == 1
    assert not any(t.startswith("trial.step") for t in types)
    assert len([t for t, _ in out if t <= 100]) <= 10                      # ingen ström av rapporter


def test_nothing_is_offered_without_the_client_asking():
    room, g, out = _aboard("karibien", 3, offers=())
    _run(room, g, 100)
    assert "tour.offer" not in _types(out) and "trial.offer" not in _types(out)
    g.command("rundtur")                                                    # orden går alltid
    _run(room, g, 10)
    assert g.status().tour == "översikt"
    g.command("rundtur slut")
    g.command("manöverprov")
    _run(room, g, 20)
    assert _trial(g).active and any(i.label == "Manöverprov" for i in _trial(g).overview_items())


@pytest.mark.parametrize("what", ["larm", "order", "vapen", "befäl"])
def test_the_trial_gives_way(what):
    room, g, out = _aboard("karibien", 3, offers=())
    g.command("manöverprov")
    _run(room, g, 30)
    st = _trial(g)
    assert st.active and g.active_suggestion()[0] == st.order
    match what:
        case "larm":
            g.station(OfficerStation).say("off.battle_stations", kind="info", alarm=True)
        case "order":
            g.command("djup 120")
        case "vapen":
            g.command("eld S-1")
        case "befäl":
            g.command("starpom har befälet")
    _run(room, g, 30)
    assert not st.active and _types(out).count("trial.another_time") == 1, _types(out)
    sug = g.active_suggestion()
    assert sug is None or sug[0] != "fart 7"                               # momentets förslag står inte kvar


@pytest.mark.parametrize("quality,nm,threat,near", [(Quality.OSAKER, 3.0, True, True), (Quality.DALIG, 3.0, True, False),
                                                    (Quality.GOD, 6.0, True, False), (Quality.GOD, 3.0, False, False)])
def test_a_threat_within_four_miles_is_trouble(quality, nm, threat, near):
    track = SimpleNamespace(designation="S-1", warship=True, threat=threat, solution=SimpleNamespace(quality=quality, range_nm=nm))
    k = SimpleNamespace(hunted=lambda t: False, torpedo_alarm=lambda t: None, tracks={"S-1": track})
    st = SimpleNamespace(game=SimpleNamespace(knowledge=k), now=900, alarm_t=-10**9)
    assert ManeuverTrialOfficer.trouble(st, 0) is near


def test_a_tour_at_sea_is_ended_by_an_alarm():
    room, g, out = _aboard("karibien", 3)
    _run(room, g, 200, _bot(g, "ja"), until=lambda: g.status().tour == "sjökort")
    assert g.status().tour == "sjökort"
    _trial(g).alarm_t = g.now
    _run(room, g, 10)
    assert g.status().tour is None and "tour.interrupted" in _types(out)


def test_a_question_does_not_end_the_trial_and_no_skips_a_step():
    room, g, out = _aboard("nord3", 1, offers=())
    g.command("manöverprov")
    _run(room, g, 30)
    st = _trial(g)
    g.command("läget")
    _run(room, g, 5)
    assert st.active and st.step == 0
    g.command("nej")
    _run(room, g, 2)
    assert st.step == 1
    g.command("manöverprov slut")
    _run(room, g, 10)
    assert not st.active and "trial.ended" in _types(out)


def test_no_trial_in_a_mission_or_at_the_quay():
    for key, why in (("kuba-kort", "mission"), ("provtur", "quay")):
        g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
        assert _trial(g)._refusal() == why


@pytest.mark.parametrize("key", list(SCENARIOS))
def test_the_words_answer_in_every_scenario(key):
    """Granskningen av H2: krigspatrullens `Theatre` har inget område, och orden föll."""
    g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
    for word in ("rundtur", "rundtur slut", "manöverprov"):
        g.command(word)
        g.tick()
    assert _trial(g)._refusal() is not None or _trial(g).active


def test_the_new_depth_is_only_the_speed_where_it_is_too_shallow(monkeypatch):
    room, g, out = _aboard("karibien", 3, offers=())
    g.command("djup 55")
    _run(room, g, 120)
    st = _trial(g)
    monkeypatch.setattr(st, "dive_depth", lambda want: min(want, 62))
    g.command("manöverprov")
    _run(room, g, 900, _bot(g), until=lambda: any(r.type == "trial.step" and r.data["step"] == "tyst" for _, r in out))
    said = {r.data["step"]: r for _, r in out if r.type == "trial.step"}
    assert "trial.another_time" not in _types(out) and "tyst" in said
    assert said["djup"].data["try"] == "fart 5" and "för grunt" in said["djup"].text
    assert "глубин" not in RU_PHRASES["trial.step"](said["djup"].data)


def test_the_tour_and_the_trial_never_run_at_the_same_time():
    room, g, out = _aboard("karibien", 3, offers=())
    g.command("rundtur")
    _run(room, g, 20)
    assert g.status().tour is not None and g.active_suggestion() is not None
    g.command("manöverprov")                                                # provet i stället för rundturen
    assert g.status().tour is None and _trial(g).active and g.active_suggestion() is None
    _run(room, g, 20)
    assert "tour.ended" in _types(out) and g.active_suggestion()[0] == _trial(g).order
    g.command("rundtur")                                                    # och inte tvärtom
    _run(room, g, 10)
    assert g.status().tour is None and _trial(g).active
    assert "manöverprovet" in next(r.text for _, r in out if r.type == "tour.not_now")
    g.command("manöverprov slut")
    g.command("rundtur")
    assert g.status().tour is not None


def test_a_refused_trial_leaves_the_tour_going():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    g.command("rundtur")
    g.command("manöverprov")
    assert g.status().tour is not None and not _trial(g).active


def test_the_trial_survives_saving():
    room, g, _ = _aboard("clyde", 1, offers=())
    g.command("manöverprov")
    _run(room, g, 60, _bot(g))
    again = Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[0]
    a, b = _trial(g), _trial(again)
    assert a.active and (a.step, a.order, a.given_t, a.before) == (b.step, b.order, b.given_t, b.before)


def test_every_phrase_is_spoken_in_russian_without_latin():
    assert set(PHRASES) == set(RU_PHRASES)
    for step in NAMES:
        for why in WHY:
            for key in PHRASES:
                d = {"step": step, "why": why, "n": 1, "of": 9, "ice": True, "minutes": 8}
                assert PHRASES[key](d) and not re.search(r"[A-Za-z]", RU_PHRASES[key](d)), key


def test_no_periscope_depth_in_the_trial_while_a_warship_is_heard(monkeypatch):
    """"Bara när sonar är lugn: däruppe syns masterna." Clyde i fred, frö 7202: provet tog båten upp med en jagare i hydrofonerna."""
    _, g, _ = _aboard("clyde")
    trial = _trial(g)
    trial._start()
    assert trial._order_for("periskop") == "periskopdjup"
    monkeypatch.setattr(ManeuverTrialOfficer, "warship_heard", lambda self: True, raising=False)
    assert trial._order_for("periskop") is None and trial._order_for("fix") is None       # momenten hoppas över
