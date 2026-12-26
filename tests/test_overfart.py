"""Överfarten mellan världens områden (7.7): tabellerna, stabens order, stationen, packningen och inträdet."""
import json
import random
import re

import pytest

from sim import overfart as O
from sim.area import AREAS, CLYDE, KARIBIEN, NORSKA
from sim.events import GameEnded, ReportDelivered, TransferOrdered
from sim.game import Game
from sim.geo import distance
from sim.goals import TrialGoal
from sim.ownship import boat_name
from sim.scenario.hamnen import harbor_room
from sim.scenario.inpassering import pack
from sim.scenario.varld import renewed_boat, world_patrol_room, world_patrol_scenario
from sim.sea import Sea
from sim.stations.navigation import NavigationStation
from sim.stations.radio import RadioStation
from sim.stations.torpedo_room import TorpedoRoom
from sim.subpatrol import PatrolSSN


def _games(scs, seed: int = 1) -> list[Game]:
    sea = Sea(scs[0].world)
    return [Game(sc, seed=seed, sea=sea) for sc in scs]


def _world(adef, seed: int = 1, boats: int = 2) -> tuple[Game, list]:
    """Båt 0 i området, ensam i havet (de andra vilar), och rapporterna den får."""
    games = _games(world_patrol_room(random.Random(seed), adef, boats=boats), seed)
    for n in range(1, boats):
        games[0].sea.rest(n)
    out: list = []
    games[0].bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return games[0], out


def _place(g: Game, x: float, y: float, depth: float = 80.0) -> None:
    """Båten och besticket till (x, y)."""
    st, nav = g.boat.state, g.station(NavigationStation)
    st.x, st.y, st.depth, st.ordered_depth = x, y, depth, depth
    nav.est_x, nav.est_y = x, y


def _ticks(g: Game, n: int, answer: str | None = None) -> None:
    for _ in range(n):
        if g.over:
            return
        g.tick()
        if answer and g.active_suggestion() is not None:
            g.command(answer)


def _types(out) -> list[str]:
    return [r.type for r in out]


def _arrive(bag: dict, adef, seed: int = 5, n: int = 1, boats: int = 3) -> tuple[Game, list]:
    """Båten med packningen `bag` in på plats n i ett nytt hav, som servern gör det (`omrade.renew_boat`)."""
    games = _games(world_patrol_room(random.Random(seed), adef, boats=boats), seed)
    sea = games[0].sea
    for k in range(boats):
        sea.rest(k)
    old = games[n]
    boat, sc = renewed_boat(old.scenario, random.Random(seed), n, old.boat, bag)
    g = sea.renew(n, boat, lambda: Game(sc, seed=seed, sea=sea), idle=True)
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    sea.wake(n, fresh=True)
    return g, out


def _bag(frm: str, to: str, **over) -> dict:
    return {"from": frm, "to": to, "mode": None, "hours": 24.0, "detected": False, "seed": 7, "name": "B-59", "hull": 0.9,
            "health": {"radio": 0.7}, "cap": {"radio": 0.7}, "eroded_db": 0.0, "sea_h": 60.0, "fired": 0, "bound": None,
            "armament": None, **over}


# ---------------------------------------------------------------------- tabellerna
def test_the_chain_of_areas():
    assert O.next_step("nord3", "karibien") == "norska" and O.next_step("kola", "karibien") == "norska"
    assert not any("kola" in leg for leg in O.LEGS) and set(O.HARBOR_LEGS) == {("kola", "norska")}      # verkstaden (H2)
    assert O.leg("kola", "norska") is not None and O.leg("norska", "kola") is None
    assert O.next_step("norska", "karibien") == "clyde" and O.next_step("karibien", "nord3") == "clyde"
    assert O.next_step("norska", "norska") is None and O.next_step("norska", "kola") is None     # ingen väg till hamnen
    assert set(O.AREA_WORDS.values()) <= set(AREAS) and {k for leg in O.LEGS for k in leg} == \
        set(O.AREA_NAMES) - {"kola"} - set(O.PASS_AREAS)
    assert set(O.AREA_NAMES) == set(O.AREA_RU) <= set(AREAS)
    for (a, b), leg in {**O.LEGS, **O.PASS_LEGS}.items():
        assert O.at_edge(leg, *leg.point, AREAS[a].size_nm), (a, b)             # utgångspunkten ligger vid kanten
        sb = AREAS[a].make_seabed(random.Random(1))[0]
        assert sb.depth_at(*leg.point) > 90, (a, b)                             # och i djupt vatten
        assert all(1 <= e.x - e.half_nm and e.x + e.half_nm < AREAS[b].size_nm and 1 <= e.y - e.half_nm
                   and e.y + e.half_nm < AREAS[b].size_nm for e in leg.entries)


def test_the_length_of_the_voyage():
    assert O.hours(O.LEGS[("norska", "clyde")], O.FAST) == 48 and O.hours(O.LEGS[("norska", "clyde")], O.DEEP) == 72
    assert O.hours(O.LEGS[("clyde", "karibien")], None) == 9 * 24


def test_deep_and_slow_is_heard_less_often():
    def heard(mode, frm="norska", to="clyde", hunted=False):
        return sum(O.resolve(frm, to, mode, hunted, random.Random(i))["detected"] for i in range(400)) / 400
    assert 0.08 < heard(O.DEEP) < 0.22 and 0.5 < heard(O.FAST) < 0.7
    assert heard(None, "clyde", "karibien") == 0                    # inget pass på den vägen
    assert heard(O.DEEP, hunted=True) == 1                          # de följde med


# ---------------------------------------------------------------------- staben
def _deliver(g: Game) -> list:
    """Stabens telegram nu, som radion tar emot dem."""
    radio, th = g.station(RadioStation), g.scenario.theatre
    msgs = th.deliver(g.world, g.boat)
    for m in msgs:
        radio.relayed(m)
    return msgs


def test_the_staff_sends_the_boat_on_when_the_patrol_is_over():
    g, _ = _world(NORSKA)
    th, w = g.scenario.theatre, g.world
    a = th.assignment(g.boat)
    w.time = 48 * 3600
    th._staff(w)
    assert a.transfer == "clyde" and a.recall_queued and not a.recalled
    seen: list = []
    g.bus.subscribe(TransferOrdered, seen.append)
    text = _deliver(g)[-1].text
    assert "GÅ TILL FIRTH OF CLYDE" in text and "SÖDRA KANTEN" in text and "NORSKA HAVET" in text
    assert seen[0].area == "clyde" and g.knowledge.transfer == "clyde" and g.knowledge.order_tasks == {"överfart"}
    assert "recalled_boats" not in w.mission and not g.recalled() and g.station(RadioStation).hq.recalled


def test_from_the_last_area_or_with_empty_tubes_the_boat_is_called_home():
    g, _ = _world(KARIBIEN)
    g.world.time = 48 * 3600
    g.scenario.theatre._staff(g.world)
    assert "recall" in g.scenario.theatre.assignment(g.boat).queue
    g, _ = _world(NORSKA)
    g.boat.sys.hull = 0.2
    g.scenario.theatre._staff(g.world)
    assert "recall" in g.scenario.theatre.assignment(g.boat).queue


def test_a_boat_alone_in_the_world_is_called_home_as_before():
    g = Game(world_patrol_scenario(random.Random(1), NORSKA), seed=1)
    g.world.time = 48 * 3600
    g.scenario.theatre._staff(g.world)
    a = g.scenario.theatre.assignment(g.boat)
    assert a.transfer is None and "recall" in a.queue


def test_the_captain_asks_for_an_area_and_the_staff_answers():
    g, out = _world(NORSKA)
    th = g.scenario.theatre
    g.command("begär Atlantis")
    g.command("begär norska havet")
    _ticks(g, 30)
    said = " ".join(r.text for r in out if r.type == "radio.refused")
    assert "känner inte igen" in said and "redan i Norska havet" in said
    _place(g, 30, 30, 15.0)
    g.command("begär karibien")
    assert g.station(RadioStation)._tx.kind == "area"
    _ticks(g, 40)
    assert g.world.mission["area_requests"][0]["area"] == "karibien"
    sent = next(r for r in out if r.type == "radio.sent")
    assert "BEGÄR NYTT OMRÅDE: KARIBIEN" in sent.data["text"]
    th._staff(g.world)
    a = th.assignment(g.boat)
    assert (a.transfer, a.bound) == ("clyde", "karibien")               # grannen först
    text = _deliver(g)[-1].text
    assert "ER BEGÄRAN BEVILJAS" in text and "FIRTH OF CLYDE OCH VIDARE MOT KARIBIEN" in text
    g.command("begär barents hav")                                      # en gång till: ordern gäller
    _ticks(g, 20)
    assert "redan order till Firth of Clyde" in [r.text for r in out if r.type == "radio.refused"][-1]


def test_no_new_area_after_the_recall():
    g, _ = _world(KARIBIEN)
    th, w = g.scenario.theatre, g.world
    w.time = 48 * 3600
    th._staff(w)
    th.deliver(w, g.boat)
    w.mission["area_requests"] = [{"boat": g.boat.id, "t": w.time, "area": "clyde"}]
    th._staff(w)
    assert "AVSLÅS" in th.pending(w, g.boat)[-1].text and th.assignment(g.boat).transfer is None


# ---------------------------------------------------------------------- stationen
def _ordered(adef, to: str, seed: int = 1) -> tuple[Game, list]:
    g, out = _world(adef, seed)
    th = g.scenario.theatre
    th._transfer(th.assignment(g.boat), to, to)
    _deliver(g)
    return g, out


def test_no_transfer_without_an_order():
    g, out = _world(NORSKA)
    g.command("överfart")
    _ticks(g, 10)
    assert "ingen order till ett annat område" in next(r.text for r in out if r.type == "passage.refused")
    alone = Game(world_patrol_scenario(random.Random(1), NORSKA), seed=1)
    out2: list = []
    alone.bus.subscribe(ReportDelivered, lambda e: out2.append(e.report))
    alone.command("överfart")
    alone.command("begär clyde")
    _ticks(alone, 10)
    assert {"passage.refused", "radio.refused"} <= set(_types(out2))


def test_the_way_out_from_a_standstill_asks_for_a_speed_the_creep_motor_can_make(monkeypatch):
    """"Fart 8" på smygmotorn nekas: båten låg kvar utan fart fast kaptenen sagt ja (12 spel av 408, provkörarens fynd)."""
    g, out = _ordered(NORSKA, "clyde")
    _place(g, 20, 30)
    s = g.boat.state
    g.boat.sys.propulsion = "electric"
    monkeypatch.setattr(g.scenario, "escape_task", None)        # som i passen: ingen marschfart på turbinen
    s.course = s.ordered_course = 0
    s.speed = s.ordered_speed = 0
    _ticks(g, 130)
    course = next(r for r in out if r.type == "passage.suggest.course")
    assert course.data["order"].endswith("fart 5")
    g.command(course.data["order"])
    _ticks(g, 6)
    assert s.ordered_speed == 5 and "nav.limit" not in _types(out)


def test_the_navigator_leads_to_the_edge_and_starpom_asks_once():
    g, out = _ordered(NORSKA, "clyde")
    _place(g, 20, 30)
    g.boat.state.course = g.boat.state.ordered_course = 0
    g.command("överfart")
    _ticks(g, 130)
    assert "sjömil dit" in next(r.text for r in out if r.type == "passage.refused")
    course = next(r for r in out if r.type == "passage.suggest.course")
    assert 180 <= course.data["course"] <= 190 and course.data["dist"] == pytest.approx(30, abs=1)
    _place(g, 18, 0.8)
    _ticks(g, 30)
    go = next(r for r in out if r.type == "passage.suggest.go")
    assert go.data["order"] == "överfart"
    g.command("överfart")
    _ticks(g, 6)
    asks = [r for r in out if r.type == "passage.ask"]
    assert len(asks) == 1 and "Passet är bevakat. Djupt och långsamt, eller fort?" in asks[0].text
    g.command("ja")
    _ticks(g, 30)
    trip = g.world.boat_outcomes[g.boat.id]["trip"]
    assert g.over and trip["mode"] == "djupt" and trip["hours"] == 72 and _types(out).count("passage.ask") == 1


@pytest.mark.parametrize("answer", ["nej", "fort", "överfart fort"])
def test_no_means_fast(answer):
    g, out = _ordered(NORSKA, "clyde")
    _place(g, 18, 0.8)
    g.command("överfart")
    _ticks(g, 6)
    g.command(answer)
    _ticks(g, 30)
    trip = g.world.boat_outcomes[g.boat.id]["trip"]
    assert trip["mode"] == "fort" and trip["hours"] == 48


def test_the_open_ocean_has_no_question():
    g, out = _ordered(CLYDE, "karibien")
    _place(g, 17, 0.8, 60.0)
    g.command("överfart")
    _ticks(g, 30)
    assert "passage.ask" not in _types(out)
    assert g.world.boat_outcomes[g.boat.id]["trip"]["hours"] == 216


def test_only_submerged_and_not_while_hunted():
    g, out = _ordered(NORSKA, "clyde")
    _place(g, 18, 0.8, 10.0)
    g.command("överfart")
    _ticks(g, 90)
    assert "Dyk först" in next(r.text for r in out if r.type == "passage.refused")
    assert any(r.type == "passage.suggest.dive" for r in out) and not g.over
    _place(g, 18, 0.8)
    g.knowledge.hunt_t = g.now
    g.command("överfart")
    _ticks(g, 5)
    assert "skaka av dem" in [r.text for r in out if r.type == "passage.refused"][-1]


def test_leaving_ends_only_that_boat():
    games = _games(world_patrol_room(random.Random(1), NORSKA, boats=2))
    a, b = games
    th = a.scenario.theatre
    th._transfer(th.assignment(a.boat), "clyde", "clyde")
    _deliver(a)
    _place(a, 18, 0.8)
    ended: list = []
    a.bus.subscribe(GameEnded, ended.append)
    a.command("överfart fort")
    for _ in range(30):
        for g in games:
            if not g.over:
                g.tick()
    assert a.over and not b.over and a.world.outcome is None
    assert ended[0].outcome == "transferred" and "går mot nästa" in ended[0].summary["text"]
    assert a.boat in a.world.resting and "{" not in ended[0].summary["text"]


def test_after_the_trial_the_staff_sends_the_boat_to_the_norwegian_sea():
    games = _games(harbor_room(random.Random(3), boats=2), 3)
    g = games[0]
    games[0].sea.rest(1)
    out: list = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    g.world.goal(TrialGoal).finish(g.boat.id, g.now + 5)
    _ticks(g, 40)
    assert not g.over and g.knowledge.transfer == "norska"
    text = next(r for r in out if r.type == "radio.message").data["text"]
    assert "PROVTUREN GODKÄND" in text and "NORSKA HAVET" in text and "B-59" in text
    g.boat.sys.moored = False
    _place(g, 8, 15.3)
    g.command("överfart djupt")
    _ticks(g, 30)
    bag = pack(g)
    assert bag["to"] == "norska" and bag["armament"] is None and bag["fired"] == 0 and bag["name"] == "B-59"


# ---------------------------------------------------------------------- packningen och inträdet
def test_the_boat_is_itself_in_the_next_area():
    g, _ = _ordered(NORSKA, "clyde")
    _place(g, 18, 0.8)
    room, sys = g.station(TorpedoRoom), g.boat.sys
    room.tubes[0].load, room.inventory["53-61"], room.decoys = None, 3, 2
    sys.hull, sys.health["radio"], sys.health["sonar"] = 0.8, 0.2, 0.4
    sys.dmg.cap["radio"] = 0.6
    g.scenario.theatre._torpedoes[g.boat.id] = ["T1", "T2"]
    g.command("överfart djupt")
    _ticks(g, 30)
    bag = json.loads(json.dumps(pack(g)))                           # mellan processerna
    assert bag["fired"] == 2 and bag["sea_h"] == pytest.approx(g.now / 3600, abs=0.1)     # resan räknas inte (V2)
    new, out = _arrive(bag, CLYDE)
    r2, s2 = new.station(TorpedoRoom), new.boat.sys
    assert new.scenario.boat_name == boat_name(new.boat.id)
    assert s2.hull == pytest.approx(0.8) and s2.health["radio"] == pytest.approx(0.6) and s2.health["sonar"] == 1.0
    assert r2.tubes[0].load == "53-61" and r2.inventory["53-61"] == 2 and r2.decoys == 2        # laddad på vägen
    assert new.scenario.theatre.assignment(new.boat).used == 2
    _ticks(new, 40)
    arrived = next(r for r in out if r.type == "passage.arrived")
    assert "Norska havet" in arrived.text and "dygn" not in arrived.text and "Firth of Clyde" in arrived.text
    assert _types(out).index("passage.arrived") < _types(out).index("brief.patrol")
    rows = dict(new.logbook.report(new.now + 86400, new.knowledge)["rows"])
    assert rows["Dygn till sjöss"] == "1,0"


@pytest.mark.parametrize("frm,to", list(O.LEGS))
def test_the_boat_comes_in_at_the_edge_it_came_from(frm, to):
    g, _ = _arrive(_bag(frm, to), AREAS[to])
    st, leg = g.boat.state, O.LEGS[(frm, to)]
    entries = leg.entries or AREAS[to].entries
    assert entries and min(distance(st.x, st.y, e.x, e.y) for e in entries) < AREAS[to].apart_nm and st.depth == 80
    assert g.world.boarded_t(g.boat.id) == g.now


def test_a_boat_from_a_later_sea_gets_the_date_order_and_patrol_of_the_new_one():
    """Haven kan ha hunnit olika långt: från Norska havet till ett Clyde som nyss börjat är datumet tidigare, men båtens egen tid
    räknas bara framåt (dygnen till sjöss, patrullen från inträdet) och ordern är det nya havets."""
    scs = world_patrol_room(random.Random(5), CLYDE, boats=3, epoch=True)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=5, sea=sea) for sc in scs]
    for k in range(3):
        sea.rest(k)
    sea.world.time = 7200
    boat, sc = renewed_boat(games[1].scenario, random.Random(5), 1, games[1].boat, _bag("norska", "clyde"))
    g = sea.renew(1, boat, lambda: Game(sc, seed=5, sea=sea), idle=True)
    sea.wake(1, fresh=True)
    w = g.world
    assert "DATUM: 21 OKTOBER 1962" in g.secret_order and "1. FRED." in g.secret_order
    assert w.boarded_t(g.boat.id) == 7200 and w.boat_patrol_end(g.boat.id) == 7200 + w.patrol_end
    assert g.scenario.theatre.assignment(g.boat).transfer is None
    for _ in range(3600):
        g.tick()
    rows = dict(g.logbook.report(g.now, g.knowledge)["rows"])
    assert rows["Dygn till sjöss"] == "2,5"                 # 60 h före Clyde och timmen här: aldrig bakåt


def test_the_name_is_kept_unless_somebody_has_it():
    g, _ = _arrive(_bag("norska", "clyde", name="B-139"), CLYDE)            # ingen annan har den här
    assert g.scenario.boat_name == "B-139" == boat_name(g.boat.id)
    assert "B-139" in g.secret_order and "B-130" not in g.secret_order
    assert "B-139" in g.scenario.outcome_text["lost"]
    g, out = _arrive(_bag("norska", "clyde", name="B-59"), CLYDE)           # plats 0 heter så
    assert g.scenario.boat_name not in ("B-59", "B-4")
    _ticks(g, 30)
    assert "nytt nummer" in next(r.text for r in out if r.type == "passage.arrived")


def test_a_boat_that_was_heard_is_met():
    quiet, out = _arrive(_bag("clyde", "norska", mode="djupt"), NORSKA)
    heard, out2 = _arrive(_bag("clyde", "norska", mode="fort", detected=True), NORSKA)
    a, b = quiet.scenario.theatre, heard.scenario.theatre
    assert b.readiness.at(heard.now) >= a.readiness.at(quiet.now) + 0.9
    shadow = [ai for ai in b.subs.ais if isinstance(ai, PatrolSSN) and ai.state == "trail"]
    assert len(shadow) == 1 and not [ai for ai in a.subs.ais if isinstance(ai, PatrolSSN) and ai.state == "trail"]
    s, o = shadow[0].vessel.state, heard.boat.state
    assert 1.5 < distance(s.x, s.y, o.x, o.y) < 3.5
    _ticks(quiet, 30)
    _ticks(heard, 30)
    assert "inte märkt" in next(r.text for r in out if r.type == "passage.arrived")
    assert "akterut" in next(r.text for r in out2 if r.type == "passage.arrived")


def test_a_boat_on_its_way_further_gets_the_next_order():
    g, _ = _arrive(_bag("norska", "clyde", bound="karibien"), CLYDE)
    th = g.scenario.theatre
    th._staff(g.world)
    assert th.assignment(g.boat).transfer == "karibien" and th.assignment(g.boat).bound is None


@pytest.mark.parametrize("asked", [True, False])
def test_on_a_voyage_the_captain_asked_for_the_next_order_comes_at_once(asked):
    """Bjud in en kamrat (BK1): i mellanhavet låg ordern i kön i 1–2,75 h, och kom aldrig till den som inte gick upp till periskopdjup."""
    g, out = _arrive(_bag("nord3", "norska", bound="clyde", requested=asked), NORSKA)
    _ticks(g, 240)
    texts = [t.text for t in g.knowledge.telegrams]
    if not asked:
        assert g.knowledge.transfer is None and not any("ÄR SLUT" in t for t in texts)      # stabens egen resa: som förut
        return
    order = [t for t in texts if "GÅ TILL FIRTH OF CLYDE" in t]
    assert g.knowledge.transfer == "clyde" and len(order) == 1, texts
    assert "RESAN FORTSÄTTER" in order[0] and "ÄR SLUT" not in order[0]
    assert "passage.arrived" in _types(out)


def test_a_sea_with_boats_from_elsewhere_can_be_saved():
    g, _ = _arrive(_bag("clyde", "norska", detected=True), NORSKA)
    g.sea.games[0].log("spara")
    again = Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[1]
    assert again.scenario.arrival["from"] == "clyde" and again.logbook.sea == g.logbook.sea
    out: list = []
    again.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    _ticks(again, 20)
    assert "passage.arrived" in _types(out)


def test_every_phrase_is_spoken_in_russian_without_latin():
    from sim.stations.passage import PHRASES, RU_PHRASES
    assert set(PHRASES) == set(RU_PHRASES)
    base = {"from": "norska", "to": "clyde", "hours": 72, "mode": "djupt", "heard": True, "deep_h": 72, "fast_h": 48,
            "course": 180, "dist": 3.0, "edge": "södra kanten", "speed": 8, "depth": 50, "boat": "B-59", "renamed": "B-4",
            "armed": True, "bound": "karibien", "waited": True, "why": "far", "day": 33,
            "area": "bjorno", "gate": "bjorno", "contact": "S-3", "mins": 25, "quality": "osäker", "shoal": 150.0}
    for why in ("order", "far", "shallow", "torpedo", "hunted"):
        for key in PHRASES:
            sv, ru = PHRASES[key]({**base, "why": why}), RU_PHRASES[key]({**base, "why": why})
            assert sv and not re.search(r"[A-Za-z]", ru), (key, ru)


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("frm, to", tuple(O.LEGS), ids=[f"{a}-{b}" for a, b in O.LEGS])       # en väg var: 2–4 min i ett (tests/tider.py)
def test_only_yes_takes_the_boat_out_of_every_area(frm, to, seed):
    """Med bara `ja` går båten till kanten och vidare, från alla områden (navigatörens och starpoms förslag räcker)."""
    g, out = _ordered(AREAS[frm], to, seed + 1)
    g.scenario.theatre.calendar.events.clear()
    for _ in range(14 * 3600):
        g.tick()
        if g.over:
            break
        sug = g.active_suggestion()
        if sug is not None and g.now - sug[2] >= 10:
            g.command("ja")
    o = g.world.boat_outcome(g.boat.id)
    assert o is not None and o["outcome"] in ("transferred", "lost"), (frm, to, seed, _types(out)[-10:])
    assert o["outcome"] == "transferred" or seed != 0, (frm, to)
