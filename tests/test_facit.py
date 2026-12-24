"""Slutet ur facit (SF1, `sim/facit.py`): varje slags slut spelas fram i världens hav, som på servern, och slutrapporten säger
vad som ledde dit, i klarspråk, utan id:n och utan var någon annan är nu."""
import json
import random
import re
from types import SimpleNamespace

import pytest

from sim import facit
from sim.area import AREAS
from sim.enemy import DestroyerAI
from sim.events import GameEnded
from sim.game import Game
from sim.knowledge import ContactTrack
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations import PlotTeam
from sim.weapons import MK37, TORPEDO_TYPES, DepthCharge, fire_guns, launch_enemy_torpedo, launch_torpedo

SHARP, T5 = TORPEDO_TYPES["53-61"], next(s for s in TORPEDO_TYPES.values() if s.nuclear)


def _sea(seed=3, key="karibien", boats=3):
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=boats, epoch=True)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    ends = [[] for _ in games]
    for g, e in zip(games, ends):
        g.bus.subscribe(GameEnded, e.append)
    return sea.world, games, ends


def _place(b, x, y, depth=60.0, speed=4.0, course=0.0):
    s = b.state
    s.x, s.y, s.depth, s.ordered_depth, s.speed, s.ordered_speed = x, y, depth, depth, speed, speed
    s.course = s.ordered_course = course


def _run(games, n, till=0):
    """Rummet går tills båten `till` har sitt slut."""
    for _ in range(n):
        for g in games:
            if not g.over:
                g.tick()
        if games[till].over:
            break


def _facit(ends, n=0):
    assert len(ends[n]) == 1, "inget slut"
    s = ends[n][0].summary
    f = s["facit"]
    json.dumps(f)
    text = " ".join([f["rubrik"], f["plats"], f["orsak"], *f["ledde"], *(r["text"] + " " + r["trodde"] for r in f["rader"])])
    # aldrig sanningens id:n, aldrig en bäring eller ett läge
    assert not re.search(r"\b(DD|BB|PB|SS|E|T|A|M|N|F|H)\d+\b", text), text
    assert "bäring" not in text and "None" not in text and "{" not in text, text
    assert f["plats"] and re.fullmatch(r"\d\d[.:]\d\d", f["tid"]) and len(f["rader"]) <= facit.MOST
    return s, f, text


def _ship(w, kind):
    return next(v for v in w.contacts if v.is_ship and not v.sunk and (v.side == "neutral" if kind == "neutral" else v.kind == kind))


def _quiet(w):
    """Fienderna styr inte: bara det som testet ställt upp händer."""
    for a in w.ais:
        a.step = lambda world: None


def _destroyer(w):
    """En jagare i havet, eller en som läggs dit av sitt eget upplägg."""
    return next((a.vessel for a in w.ais if isinstance(a, DestroyerAI) and not a.vessel.sunk), None)


# ---------------------------------------------------------------------- förlusterna
def _torpedo(w, games):
    b = games[0].boat
    _place(b, 30.0, 30.0)
    sub = _destroyer(w)
    sub.state.x, sub.state.y = 30.0, 30.4
    for _ in range(3):
        launch_enemy_torpedo(w, sub, MK37, 180.0, 60.0)


def _charges(w, games):
    b = games[0].boat
    _place(b, 30.0, 30.0, speed=0.0)
    d = _destroyer(w)
    d.state.x, d.state.y = 30.0, 30.05
    for _ in range(6):
        w.charges.append(DepthCharge(30.0, 30.0, 60.0, False, d.id))


def _crushed(w, games):
    _place(games[0].boat, 30.0, 30.0, depth=440.0, speed=12.0)
    games[0].boat.state.ordered_depth = 520.0


def _guns(w, games):
    b = games[0].boat
    _place(b, 30.0, 30.0, depth=0.0, speed=0.0)
    b.state.ordered_depth = 0.0
    d = _destroyer(w)
    d.state.x, d.state.y = 30.0, 31.0
    b.sys.hull = 0.15                                       # redan svårt skadad
    rng = random.Random(1)
    for miss in (300.0, 120.0, None, None, None):
        fire_guns(w, d, b, miss, rng, 1.0)


def _rammed(w, games):
    b = games[0].boat
    b.sys.hull = 0.2
    _place(b, 30.0, 30.0, depth=4.0, speed=0.0, course=90.0)
    d = _destroyer(w)
    d.state.x, d.state.y, d.state.course, d.state.ordered_course = 30.0, 29.8, 0.0, 0.0
    d.state.speed = d.state.ordered_speed = 30.0


LOSSES = {"torped": (_torpedo, "torpederad", "torped"), "sjunkbomber": (_charges, "sänkt av sjunkbomber", "sjunkbomb"),
          "kross": (_crushed, "krossad på djupet", "provdjupet"), "kanoner": (_guns, "sänkt av jagarens kanoner", "granat"),
          "rammad": (_rammed, "rammad", "rammade")}


@pytest.mark.slow
@pytest.mark.parametrize("seed", (3, 11))
@pytest.mark.parametrize("what", LOSSES)
def test_every_loss_says_what_sank_the_boat(what, seed):
    w, games, ends = _sea(seed)
    if what != "kross" and _destroyer(w) is None:
        pytest.skip("ingen jagare i havet")
    _quiet(w)
    stage, cause, word = LOSSES[what]
    stage(w, games)
    _run(games, 900)
    s, f, text = _facit(ends)
    assert (s["outcome"], f["forlust"], f["orsak"]) == ("lost", True, cause), text
    assert word in text and "förlorad" in f["rubrik"]
    # de sista sekunderna: djupet ökar, till sist är det tyst, och det är över på tjugo sekunder
    d = [r["djup"] for r in f["sista"]]
    assert d and d == sorted(d) and f["sista"][-1]["text"] == "" and 10 <= f["sista"][-1]["s"] <= 20
    assert not games[1].over and not ends[1]                # havet väntar inte på slutet


def test_a_boat_choked_by_smoke_and_a_shallow_sea_have_no_last_seconds():
    w, games, _ = _sea()
    b = games[0].boat
    _place(b, 30.0, 30.0)
    assert facit.last_seconds(w, b, "torpederad") and facit.last_seconds(w, b, "besättningen kvävd av röken") == []
    w.env.bottom_at = lambda x, y: 90.0
    assert facit.last_seconds(w, b, "torpederad") == []


# ---------------------------------------------------------------------- det vi själva gjorde
def _hit(w, boat, target, spec=SHARP):
    _place(boat, 30.0, 30.0, depth=20.0, speed=3.0)
    t = target.state
    t.x, t.y, t.speed, t.ordered_speed = 30.0, 30.8 if not spec.nuclear else 32.0, 0.0, 0.0
    t.course = t.ordered_course = 90.0
    for _ in range(3):
        launch_torpedo(w, spec, 0.0, boat=boat)


@pytest.mark.slow
@pytest.mark.parametrize("key,kind,word", [("neutral_sunk", "neutral", "träffade"), ("peace_broken", "destroyer", "träffade"),
                                           ("nuclear", "destroyer", "kärnladdningen")])
def test_what_the_captain_did_ends_the_patrol(key, kind, word, perfect_torpedoes):
    w, games, ends = _sea()
    _quiet(w)
    ship = _ship(w, "neutral") if kind == "neutral" else _destroyer(w)
    if key == "nuclear":
        w.mission["nuclear_by"] = {games[0].boat.id: w.time}
        w.mission |= {"nuclear_used": True, "nuclear_t": w.time}
    _hit(w, games[0].boat, ship, T5 if key == "nuclear" else SHARP)
    _run(games, 900)
    s, f, text = _facit(ends)
    assert s["outcome"] == key and not f["forlust"] and f["sista"] == []
    assert word in text and "hemkallad" in f["rubrik"], text
    if kind == "neutral":
        assert "Hördes aldrig ombord" in text or "Ombord var det" in text       # vad plottet kallade det


@pytest.mark.slow
def test_a_shot_in_peace_that_missed_and_another_captains_boat(perfect_torpedoes):
    w, games, ends = _sea()
    _quiet(w)
    _place(games[0].boat, 30.0, 30.0)
    launch_torpedo(w, SHARP, 0.0, boat=games[0].boat)
    _run(games, 1500)
    s, f, text = _facit(ends)
    assert s["outcome"] == "peace_shot" and "sköt en torped" in text

    w, games, ends = _sea(5)
    _quiet(w)
    _hit(w, games[0].boat, games[1].boat)
    games[1].boat.state.depth = games[1].boat.state.ordered_depth = 5.0
    _run(games, 900, till=1)
    _run(games, 900)
    s, f, text = _facit(ends, 1)
    assert s["outcome"] == "lost" and f["orsak"] == "torpederad" and games[0].scenario.boat_name in text, text
    s, f, text = _facit(ends, 0)
    assert s["outcome"] == "own_boat_sunk" and games[1].scenario.boat_name in text, text


# ---------------------------------------------------------------------- de andra sluten
@pytest.mark.slow
def test_the_epochs_end_and_a_patrol_the_staff_called_home():
    w, games, ends = _sea()
    w.sea_end = 40
    _run(games, 60)
    s, f, text = _facit(ends)
    assert s["outcome"] == "epoch_over" and not f["forlust"] and f["ledde"], text

    w, games, ends = _sea(4)
    _quiet(w)
    b = games[0].boat
    w.mission["recalled_boats"] = [b.id]
    _place(b, -4.0, 30.0)
    _run(games, 60)
    s, f, text = _facit(ends)
    assert s["outcome"] == "patrol_done" and not f["forlust"] and f["ledde"], text


@pytest.mark.parametrize("key", ["clyde", "nord3", "norska", "karibien"])
def test_the_text_never_says_unseen_only_the_facit_does(key):
    """L4 (granskningen av utläggning 7): "oupptäckta" stod över "En jagare fick eko på B-98"."""
    from sim.epok import CRISIS, PEACE, WAR
    from sim.scenario.varld import _outcomes
    for sc in world_patrol_room(random.Random(1), AREAS[key], boats=2, epoch=True):
        for phase in (PEACE, CRISIS, WAR):
            sc.world.epoch.phase = phase
            text = sc.world.epoch.debrief(sc, "patrol_done", {})["text"]
            assert "oupptäckt" not in text and "undervattensläge" in text
    assert not any("oupptäckt" in t for t in _outcomes("havet", "B-1", AREAS[key]).values())


def test_grounding_is_told_with_the_speed_it_came_in_at():
    w, games, _ = _sea()
    g = games[0]
    facit.note(w, g.boat, "grund", kn=9.4)
    f = facit.build(w, g.boat, "K-7", "lost", "skrovet brast", "Karibien", lambda t: "04.10", [])
    assert "K-7 gick på grund i 9,4 knop" in f["rader"][-1]["text"]


# ---------------------------------------------------------------------- det besättningen visste
def _track(sol, held=True, label="jagare"):
    return ContactTrack("S-1", 0, label, class_quality=Quality.GOD, held=held, solution=sol,
                        observations=[SimpleNamespace(t=0, bearing=0.0, source="sonar", own_x=0.0, own_y=0.0)])


@pytest.mark.parametrize("held,label,shown", ((True, "jagare", True), (False, "jagare", False), (False, "handelsfartyg", True)))
def test_the_facit_says_a_range_only_when_the_overview_showed_one(held, label, shown):
    """En tappad jagare står utan avstånd i översikten, och facit sade "Plottet sa 1,6 sjömil"."""
    w, games, _ = _sea()
    g = games[0]
    x, y = g.own_position_estimate()
    sol = SimpleNamespace(quality=Quality.GOD, t=g.now, x=x, y=y + 2.0, state=(0, 0, 0.0, 0.0), course=0.0, speed=0.0)
    tr = g.knowledge.tracks["S-1"] = _track(sol, held, label)
    (row,) = [r for r in g.station(PlotTeam).overview_items() if r.designation == "S-1"]
    said = g._plotted(tr)
    assert (row.range_nm is not None) == (said["nm"] is not None) == shown
    text = facit._belief({"sid": "DD1", "nm": 1.1, "ombord": {"som": "S-1", "klass": label, **said}}, set(), set())
    assert ("Kontakten var tappad och avståndet okänt." in text) == (not shown)


@pytest.mark.parametrize("quality,range_told", ((None, False), (Quality.DALIG, False), (Quality.OSAKER, True), (Quality.GOD, True)))
def test_the_plots_range_is_what_the_plot_showed_and_with_its_quality(quality, range_told, monkeypatch):
    """Bara en minst osäker lösning gav ett avstånd ombord, och plottet räknade fram den till nu."""
    w, games, _ = _sea()
    g = games[0]
    x, y = g.own_position_estimate()
    sol = SimpleNamespace(quality=quality, t=g.now - 1800, x=x, y=y + 5.0, state=(0, 0, 0.0, -6.0)) if quality is not None else None
    monkeypatch.setattr(g.knowledge, "track", lambda name: _track(sol))
    monkeypatch.setattr(g.stations[0], "heard_as", lambda sid: "S-1")
    facit.found(w, g.boat, "eko", SimpleNamespace(id="DD1", kind="destroyer", state=SimpleNamespace(x=g.boat.state.x, y=g.boat.state.y + 1.1)))
    g._note_beliefs()
    said = facit.build(w, g.boat, "K-7", "lost", "torpederad", "Karibien", lambda t: "04.10", [])
    r = facit.rows_of(w, g.boat.id)[-1]
    text = facit._belief(r, set(), set())
    assert said is not None and "S-1, jagare" in text
    if range_told:                                  # 5 nm för en halvtimme sedan, 6 knop mot oss: 2 nm nu
        assert f"Plottet sa 2,0 sjömil ({quality.label} lösning), sant 1,1." in text
    else:
        assert "Avståndet var okänt." in text and "Plottet" not in text and r["ombord"]["nm"] is None


def test_a_note_from_before_the_quality_was_kept_says_no_range():
    r = {"sid": "DD1", "nm": 1.1, "ombord": {"som": "S-1", "klass": "jagare", "nm": 5.4}}
    assert facit._belief(r, set(), set()).endswith("Avståndet var okänt.") and facit._belief(r, set(), {"DD1"}) == ""


# ---------------------------------------------------------------------- sluten i scenarierna
def _ended(key, outcome, *notes):
    g = Game(build_scenario(key, random.Random(1)), seed=1, warm_up=False)
    end = []
    g.bus.subscribe(GameEnded, end.append)
    for what, how, more in notes:
        facit.note(g.world, g.boat, what, how, next(v for v in g.world.contacts if v.is_ship) if more.pop("by", False) else None, **more)
    g.world.end(outcome)
    g._end()
    f = end[0].summary["facit"]
    return f, " ".join([*f["ledde"], *(r["text"] for r in f["rader"])])


@pytest.mark.parametrize("key,outcome,notes,word", [
    ("clyde", "grounded", [("grund", "", {"kn": 7.0})], "gick på grund i 7 knop"),
    ("ovning", "dived_in_fjord", [], "dök i fjorden"),
    ("kuba-kort", "report_missed", [], "innan rapporten var sänd"),
    ("clyde", "record_missed", [], "innan bandet var klart"),
    ("konvoj-kort", "convoy_missed", [("eget", "torped", {})], "sköt en torped"),
    ("konvoj-kort", "patrol_end", [("eget", "torped", {}), ("sänkte", "torped", {"by": True})], "torped träffade"),
    ("jagad", "patrol_end", [("funnen", "eko", {"by": True})], "fick eko"),
    ("jagad", "sank", [("eget", "torped", {}), ("sänkte", "torped", {"by": True})], "torped träffade")])
def test_a_failed_mission_says_what_decided_it(key, outcome, notes, word):
    f, text = _ended(key, outcome, *notes)
    assert word in text and "fann er aldrig" not in text, text


@pytest.mark.parametrize("key,outcome", [("jagad", "escaped"), ("kuba-kort", "reported"), ("clyde", "clyde_done")])
def test_only_a_good_end_says_that_they_never_found_the_boat(key, outcome):
    assert "Fienden fann er aldrig." in _ended(key, outcome)[1]
    f, text = _ended(key, outcome, ("funnen", "eko", {"by": True}))
    assert "fann er aldrig" not in text and "fick eko" in text


def test_every_outcome_in_the_scenarios_has_its_place():
    from sim.game import OUTCOME_TEXT
    from sim.scenario import SCENARIOS
    keys = set(OUTCOME_TEXT)
    for name in SCENARIOS:
        keys |= set(build_scenario(name, random.Random(1)).outcome_text)
    left = {k for k in keys if not k.endswith("_other")} - {"transferred", "quit", "lost", "grounded"}
    assert left <= {*facit.OWN_ENDS, *facit.GOOD_ENDS, *facit.WHY}, left


@pytest.mark.parametrize("key", ("transferred", "quit"))
def test_a_boat_that_only_left_has_no_ending(key):
    w, games, _ = _sea()
    assert facit.build(w, games[0].boat, "K-7", key, None, "Karibien", lambda t: "04.10", []) is None


def test_the_notes_are_saved_with_the_sea_and_never_more_than_kept():
    w, games, _ = _sea()
    b = games[0].boat
    for i in range(3 * facit.KEPT):
        w.time += facit.MERGE_S + 1
        facit.note(w, b, "eget", "torped")
    rows = facit.rows_of(w, b.id)
    assert len(rows) == facit.KEPT and json.loads(json.dumps(rows)) == rows
    assert facit.rows_of(w, games[1].boat.id) == []


def test_a_lost_boat_has_no_negative_hull_and_not_no_damage():
    g = Game(build_scenario("kuba", random.Random(3)), seed=3)
    g.boat.sys.hull = -1.8
    assert g.status().hull == 0.0
    g.world.end("lost", cause="krossad på djupet")
    g._end()
    assert g.ending["hull"] == 0.0 and dict(g.ending["session"]["rows"])["Skador"] == "båten förlorad"
