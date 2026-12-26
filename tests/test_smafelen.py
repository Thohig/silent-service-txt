"""Småfelen till utläggning 9 (SF2, `docs/historik/uppdrag/smafelen.md`): ett prov per rättelse ur granskningen av helheten."""
import math
import random
from types import SimpleNamespace

import pytest

from sim.entities import Vessel
from sim.events import BearingObserved, ContactDetected, ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.ship import ShipState


def _game(key="kuba", seed=1):
    """Ett spel där scenariots egna fartyg ligger långt borta och stilla (inga fiender kvar vore slutet)."""
    g = Game(build_scenario(key, random.Random(seed)), seed=seed, warm_up=False)
    for n, v in enumerate(g.world.contacts):
        v.state.x, v.state.y, v.state.speed, v.state.ordered_speed = 400.0 + n, 400.0, 0.0, 0.0
    g.world.ais[:] = []
    g.world.spawners[:] = []
    return g


def _ship(g, kind, bearing, nm, id_="FZ1", speed=0.0):
    o = g.boat.state
    x, y = o.x + nm * math.sin(math.radians(bearing)), o.y + nm * math.cos(math.radians(bearing))
    v = Vessel(id_, kind, ShipState(x=x, y=y, course=100, speed=speed, ordered_speed=speed, ordered_course=100))
    g.world.contacts.append(v)
    return v


def _listen(g, cls):
    out = []
    g.bus.subscribe(cls, out.append)
    return out


# ------------------------------------------------------------------ L11: inget sant tal når kaptenen
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_new_echo_gives_the_plot_the_measured_bearing(seed):
    g = _game(seed=seed)
    g.boat.state.depth = g.boat.state.ordered_depth = 40
    v = _ship(g, "destroyer", 37.0, 1.4)
    found, seen = _listen(g, ContactDetected), _listen(g, BearingObserved)
    true = g.world.true_bearing(v, boat=g.boat)
    g.command("aktiv")
    echo = next(e.obs for e in seen if e.obs.source == "aktiv")
    assert [e.bearing for e in found if e.designation == echo.designation] == [echo.bearing]
    assert echo.bearing != true


def test_the_suggested_photo_says_the_distance_the_periscope_measured():
    g = _game()
    o = g.boat.state
    o.depth = o.ordered_depth = 14
    o.speed = o.ordered_speed = 0
    g.world.env.clock_start = 12 * 3600
    v = _ship(g, "moored", o.course, 0.8)
    said = _listen(g, ReportDelivered)
    true = g.world.true_range(v, boat=g.boat)
    g.command("periskop")
    for _ in range(90):
        g.tick()
    looked = [e.report.data["range"] for e in said if e.report.type == "off.periscope.contact"]
    asked = [e.report.data["range"] for e in said if e.report.type == "off.suggest.photo"]
    assert looked and asked[:1] == looked[:1]
    assert abs(asked[0] - true) > 1e-3


def test_a_photo_without_a_look_first_never_plots_the_true_bearing(monkeypatch):
    from sim.stations.officer import OfficerStation
    g = _game()
    o = g.boat.state
    o.depth = o.ordered_depth = 14
    g.world.env.clock_start = 12 * 3600
    v = _ship(g, "merchant", 20.0, 0.6)
    monkeypatch.setattr("sim.stations.freighter.soviet_ai", lambda world, x: x)
    monkeypatch.setattr("sim.stations.freighter.soviet_name", lambda ai: "Provet")
    found = _listen(g, ContactDetected)
    g.station(OfficerStation)._freighter_photo()
    assert len(found) == 1 and found[0].bearing != g.world.true_bearing(v, boat=g.boat)
    assert abs(found[0].bearing - 20.0) < 6


# ------------------------------------------------------------------ L3: uppdraget och tonnaget är den båtens som sänkte
@pytest.mark.parametrize("who, result, sunk", [("mate", "borta", 0), ("own", "sänkt", 4), ("both", "sänkt", 1)])
def test_a_target_another_boat_sank_is_no_solved_task(who, result, sunk):
    from test_epoken import _sea
    sea, games, th = _sea("karibien", seed=1)
    w, me, him = sea.world, games[0].boat, games[1].boat
    ships = [SimpleNamespace(id=f"K{n}", kind="transport", sunk=True) for n in range(4)]
    task = SimpleNamespace(n=99, kind="anfall", name="konvoj 1", targets=ships, ais=[], result=None, at=None, origin=None)
    a = th.assignment(me)
    a.n, a.task, a.told_t = 1, task, w.time
    for n, v in enumerate(task.targets):
        w.mission.setdefault("sunk_by", {})[v.id] = me.id if who == "own" or who == "both" and n == 0 else him.id
    w.mission["last_sink_t"] = w.time
    th._judge_for(w, me, a)
    entry = a.done[-1]
    assert (entry["result"], entry["sunk"]) == (result, sunk) and (entry["tons"] > 0) == (sunk > 0)
    assert [b for b, _ in th.unsaid] == ([me.id] if result == "sänkt" else [])      # nyheten om ett löst uppdrag


# ------------------------------------------------------------------ L5: orsaken och rubriken i slutet
@pytest.mark.parametrize("kind, cause", [("fishing", "kollision"), ("merchant", "kollision"), ("destroyer", "rammad")])
def test_only_a_warship_rams(kind, cause):
    from sim import facit
    g = _game()
    v = _ship(g, kind, 0.0, 0.01)
    g.boat.sys.dmg.last_collision_t = g.world.time
    facit.note(g.world, g.boat, "träff", "kollision", v)
    g.boat.sys.hull = 0.0
    g.tick()
    assert g.ending["cause"] == cause
    text = " ".join(r["text"] for r in g.ending["facit"]["rader"])
    assert ("rammade" in text) == (cause == "rammad") and ("kolliderade" in text) == (cause == "kollision")
    assert g.ending["facit"]["orsak"] == cause


def test_the_patrol_time_that_ran_out_is_no_way_home():
    from sim.ownship import boat_name
    from test_epoken import _sea
    sea, games, _ = _sea("clyde", seed=1)
    sea.world.end("patrol_end", boat=games[0].boat.id)
    for g in games:
        g.tick()
    assert games[0].ending["facit"]["rubrik"] == f"Patrulltiden är ute för {boat_name(games[0].boat.id)}"


# ------------------------------------------------------------------ L6: kriget avbryter rundturen och manöverprovet
@pytest.mark.parametrize("what, over", [("rundtur", "tour.interrupted"), ("manöverprov", "trial.another_time")])
@pytest.mark.parametrize("news", ["crisis.war", "crisis.relief"])
def test_the_turning_point_ends_the_tour_and_the_trial(what, over, news):
    from sim.crew import Role
    from test_epoken import _sea
    sea, games, _ = _sea("nord3", boats=2)
    g = games[0]
    said = _listen(g, ReportDelivered)
    g.command(what)
    for _ in range(20):
        for x in games:
            x.tick()
    assert not any(e.report.type == over for e in said)
    g.say(Role.XO, news, {}, kind="info")
    for _ in range(20):
        for x in games:
            x.tick()
    assert any(e.report.type == over for e in said)
    n = len(said)
    for _ in range(150):
        for x in games:
            x.tick()
    assert not any(e.report.type.startswith(("tour.", "trial.")) and e.report.type != over for e in said[n:])


# ------------------------------------------------------------------ L10: platsraden säger inte att en båt är förlorad före staben
def test_a_lost_boat_is_only_away_until_the_staff_misses_it():
    from sim.kamrater import SILENT_S
    from sim.net import GRACE_S, REST_AFTER_S, Room
    from test_epoken import _sea
    sea, games, th = _sea("karibien", seed=1)
    w = sea.world
    room = Room("karibien", 1, games=games)
    a, b = room.take(), room.take()

    def seen():
        return dict(room.seats_for(a.n))[b.name]
    for g in games:
        g.tick()
    th.entered = [g.boat.id for g in games]
    w.end("lost", boat=games[b.n].boat.id, cause="test")
    for g in games:
        g.tick()
    assert games[b.n].over and seen() == "kapten"           # han läser sin slutrapport
    room.release(b, now=1000.0)
    assert room.manned and (b.who, seen()) == ("slut", "starpom") and dict(room.seats_for(b.n))[b.name] == "slut"
    room.tend(1000.0 + GRACE_S)
    assert seen() == "starpom"
    w.time += REST_AFTER_S
    assert seen() == "vila"
    w.time += SILENT_S
    th._note_deeds(w)                                       # staben saknar den nu, och säger det
    assert seen() == "slut"


# ------------------------------------------------------------------ SM1: platsraden säger "vi väntar" just när havet väntar
def test_the_seat_line_says_we_wait_exactly_while_the_sea_waits():
    from sim.en import tr
    from sim.net import GRACE_S, SEAT_WORDS, Room
    word = SEAT_WORDS["borta"]
    assert "väntar" in word and "starpom" not in word and "starpom" not in tr(word) != word
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    room.release(b, now=1000.0)
    room.tend(1000.0 + GRACE_S - 1)
    assert dict(room.seats_for(a.n))[b.name] == "borta" and room.advance(5.0) == 0          # havet står still
    room.tend(1000.0 + GRACE_S)
    assert dict(room.seats_for(a.n))[b.name] == "starpom" and room.advance(5.0) == 5
    room.take(token=b.token)
    room.games[b.n].over = True
    room.release(b, now=2000.0)
    assert room.manned and dict(room.seats_for(a.n))[b.name] != "borta"                     # ingen väntar på en båt som är slut


# ------------------------------------------------------------------ L12: en full disk stänger inte havet när världen börjar om
@pytest.mark.parametrize("what", ["save", "end_epoch"])
def test_a_full_disk_does_not_stop_the_world_from_starting_over(tmp_path, monkeypatch, what):
    import errno

    from server import omrade
    from server.sparande import Store
    from server.spelare import new_key
    path = omrade.area_path(tmp_path, "karibien")
    a = omrade.Area("karibien", path, seed=3, now=0.0)
    a.enter(1, new_key())
    a.room.games[0].world.end("epoch_over")
    a.frame(1.0)
    a.save()
    a.ended_t -= omrade.RESTART_AFTER_S

    def full(*_a, **_k):
        raise OSError(errno.ENOSPC, "No space left on device")
    with monkeypatch.context() as m:
        m.setattr(Store, what, full)
        assert (1, "e", omrade.SEA_OVER) in a.frame(2.0)        # kaptenen får slutraden, och klockan går
        assert a.epoch == 2 and a.why == "krigsslut" and a.room.games[0].world.outcome is None
        a.frame(3.0)
    a.enter(2, new_key())
    a.save()                                                    # disken går att skriva igen
    b = omrade.Area("karibien", path, seed=9, now=0.0)
    assert b.epoch == 2 and b.room.seed == a.room.seed


# ------------------------------------------------------------------ L13: slutrapporten bär inte sanningens id på den egna båten
def test_the_final_report_does_not_carry_the_boats_true_id():
    from types import SimpleNamespace

    from sim.theatre import task_summary
    task = {"n": 1, "kind": "anfall", "result": "utförd", "boat": "OWN13"}
    w = SimpleNamespace(mission={"war_tasks": [task, {**task, "n": 2, "boat": "OWN14"}], "war_sunk": []})
    assert task_summary(w, boat="OWN13")["tasks"] == [{"n": 1, "kind": "anfall", "result": "utförd"}]
    assert task["boat"] == "OWN13"                              # staben vet fortfarande vems uppgiften är


# ------------------------------------------------------------------ L14: en lång orimlig rad kostar inte mer än en vanlig order
@pytest.mark.parametrize("line", ["salva " * 33, "kusr djpu " * 20, "periskopdjupperiskopdjup" * 8, "lapp: " + "tid till " * 21,
                                  "kusr 90;" * 25])
def test_a_long_senseless_line_is_never_searched_for_a_guess(monkeypatch, line):
    import difflib
    g = _game()
    calls = []
    find = difflib.get_close_matches
    monkeypatch.setattr(difflib, "get_close_matches", lambda *a, **k: calls.append(a[0]) or find(*a, **k))
    g.command(line[:200])
    g.registry.readable(line[:200])
    assert not calls


def test_a_misspelled_order_is_still_guessed():
    g = _game()
    assert g.registry.guess("krus 090") == "kurs 090"
    assert g.registry.readable("krus 090; fart 5") == "krus 090; fart 5"


# ------------------------------------------------------------------ L15: dokumentationen nämner bara filer som finns
def test_the_documentation_only_names_files_that_exist():
    import re
    from pathlib import Path
    root = Path(__file__).parent.parent
    docs = [root / "CLAUDE.md", root / "kalibrering" / "README.md", *sorted((root / "docs" / "system").glob("*.md"))]
    missing = {f"{d.name}: {p}" for d in docs
               for p in re.findall(r"`((?:sim|ui|tests|server|kalibrering|web)/[\w/.-]+\.(?:py|ts|json))`", d.read_text(encoding="utf-8"))
               if not (root / p).exists()}
    assert not missing


# ------------------------------------------------------------------ provköraren, frö 2: råd som vänds och tjat
def test_the_turn_away_from_land_is_not_reversed_while_we_are_still_turning(monkeypatch):
    """Clyde i krig, slump: kurs 001 undan land, och två minuter senare, mitt i giren, kurs 093."""
    from sim.stations.navigation import NavigationStation
    g = _game()
    nav, st, said = g.station(NavigationStation), g.boat.state, []
    st.speed = st.ordered_speed = 8.0
    monkeypatch.setattr(nav, "say", lambda type_, data=None, **k: said.append((type_, data["order"])) if type_ == "nav.suggest.land" else None)
    monkeypatch.setattr(nav, "on_chart_land", lambda: False)
    clear = {"best": 316.0}

    def ahead(course=None):             # land rakt fram; åt två håll är det fritt, och det ena är djupast
        c = round(st.course if course is None else course) % 360
        return (90.0 if c == clear["best"] else 60.0 if c in (316, 136) else -5.0), 1.9
    monkeypatch.setattr(nav, "chart_ahead", ahead)
    st.course = st.ordered_course = 46.0
    nav._land_watch()
    assert said == [("nav.suggest.land", "kurs 316")]
    g.world.time += 20
    g.command("kurs 316")
    g.world.time += 120
    clear["best"] = 136.0                # härifrån är andra hållet lite djupare, men giren går fortfarande klar
    nav._land_watch()
    assert [o for _, o in said] == ["kurs 316"]


def test_sonar_never_asks_for_more_speed_than_the_motor_gives():
    """Clyde i fred, stavfel: fart 7 på smygmotorn nekades, båten låg kvar utan fart, och navigatören bad om fart 4."""
    from sim.stations.sonar_room import SonarRoom
    g = _game("clyde")
    son, st = g.station(SonarRoom), g.boat.state
    st.depth = st.ordered_depth = 50.0
    g.command("smygmotor")
    for _ in range(5):
        g.tick()
    assert g.boat.max_speed() == 5
    plans = [son._intercept(b, c, v) for b in range(0, 360, 30) for c in range(0, 360, 30) for v in (4.0, 8.0, 12.0)]
    assert any(plans) and all(0 < p[1] <= 5 for p in plans if p)
    g.command("turbin")
    for _ in range(5):
        g.tick()
    assert max(p[1] for b in range(0, 360, 30) if (p := son._intercept(b, 90.0, 8.0))) > 5


def test_the_radio_says_why_it_takes_back_the_speed_sonar_asked_for():
    """Clyde i kris, borta: fart 8 efter lyssnandet akterut, och sex minuter senare fart 3 för långvågen, utan skälet."""
    from sim.advice import Level
    from sim.stations.radio import RadioStation
    g = _game()
    g.boat.state.depth = g.boat.state.ordered_depth = 40.0
    said = []
    g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
    g.follow("fart 8", {"level": int(Level.LEARN), "mark": "sonar.baffles.clear"})
    g.command("fart 8", by="starpom")
    radio = g.station(RadioStation)
    g.boat.state.speed = 8.0
    i = 0
    radio.windows[0] = g.now
    radio._receive(i)
    for _ in range(20):
        g.tick()
    r = next(r for r in said if r.type == "radio.cable.fast")
    assert r.data["change"]["why"] == "window"
    assert r.text.startswith("Kapten, radio. Sambandstiden är öppen. Flytkabeln") and "lyssnandet" not in r.text


def test_down_for_the_radar_and_down_for_the_aircraft_are_not_nagged_in_turn():
    """Björnöpasset i kris, slump: "djup 60" fyra gånger på elva minuter, flyget och fartygsradarn i tur och ordning."""
    from sim.stations.officer import OfficerStation
    g = _game()
    st, off, said = g.boat.state, g.station(OfficerStation), []
    st.depth = st.ordered_depth = 0.0
    off.say = lambda type_, data=None, **k: said.append((g.now, data["why"])) if type_ == "off.suggest.down" else None
    t0 = g.now
    for t in range(0, 1200, 10):
        g.world.time = t0 + t
        if not off._down_said("down_air", "down_esm"):
            off.suggest("down_air", "off.suggest.down", {"why": "air"}, order="djup 60", cooldown=120, alarm=True, alarm_backoff=True)
        if t >= 560 and not off._down_said("down_esm", "down_air"):
            off.suggest("down_esm", "off.suggest.down", {"why": "esm"}, order="djup 60", cooldown=300, alarm=True, alarm_backoff=True)
    assert [w for _, w in said] == ["air", "air", "esm"]            # det nya skälet kommer fram, en gång


# ------------------------------------------------------------------ S10: sparfilen växer inte med de tappade spåren
def _with_an_old_lost_track():
    """Ett spel med ett spår som hördes i en timme (var 20:e s) och sedan tappades."""
    from sim.knowledge import ContactTrack
    from sim.tma import BearingObs
    g = _game()
    tr = ContactTrack("S-77", 0, held=False)
    for i in range(180):
        tr.observations.append(BearingObs(g.now + i * 20 - 3600, 10.0 + i / 20, 0.5, 0.0, i / 100, 0.0, se=10.0, designation="S-77", source="sonar"))
    g.knowledge.tracks["S-77"] = tr
    return g, tr


def test_a_lost_track_is_pruned_when_its_last_bearing_is_an_hour_old():
    from sim.knowledge import OBS_KEEP_LAST
    g, tr = _with_an_old_lost_track()
    newest, last = list(tr.observations[-OBS_KEEP_LAST:]), tr.observations[-1].t
    while g.now < last + 3600:
        assert len(tr.observations) == 180          # inom timmen kan ett fönster ännu nå dem
        g.tick()
    for _ in range(601):
        g.tick()
    assert tr.observations == newest and tr.n_bearings() == 180


def test_the_pruned_game_goes_on_the_same_after_save_and_load():
    import json
    g, tr = _with_an_old_lost_track()
    g.world.time += 3300
    back = Game.from_state(json.loads(json.dumps(g.to_state())))
    said = {}
    for name, x in (("spelat", g), ("läst", back)):
        said[name] = rows = []
        x.bus.subscribe(ReportDelivered, _Rows(rows))
        for _ in range(1300):
            x.tick()
    assert said["spelat"] == said["läst"]
    a, b = g.knowledge.tracks["S-77"], back.knowledge.tracks["S-77"]
    assert a == b and len(a.observations) < 180


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def __call__(self, e):
        self.rows.append((e.report.type, e.report.text, e.report.role))
