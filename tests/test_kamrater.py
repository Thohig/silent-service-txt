"""Nyheterna om kamraterna (KM1, `sim/kamrater.py`): bara det staben kan veta, samlat, högst ett telegram per tillfälle och tre per dygn, i alla hav."""
import copy
import json
from types import SimpleNamespace

import pytest

from server.omrade import WORLD_AREAS
from sim.campaign import FriendlyBoat
from sim.dispatch import SentReport
from sim.epok import CRISIS_W, END_W, WAR
from sim.kamrater import GAP_S, OLD_S, SILENT, SILENT_S, SUNK, TASK, Deed, news_text
from sim.ownship import boat_name
from sim.sea import Sea
from sim.world import World as SimWorld
from test_epoken import _sea
from test_varldslaget import World


def _enter(sea, th):
    th._friend_boats(sea.world)
    for b in sea.world.all_boats:
        a = th.assignment(b)
        a.queue.clear()
        a.boats_told = [x.id for x in sea.world.all_boats if x is not b]


def _sink(w, boat, ship):
    ship.sunk = True
    w.mission.setdefault("sunk_by", {})[ship.id] = boat.id


def _report(w, boat, events=("hit",)):
    w.mission.setdefault("reports", []).append(SentReport(w.time, "short", (0.0, 0.0, 1.0), events=events))
    w.mission.setdefault("report_truth", []).append({"t": w.time, "boat": boat.id, "contacts": []})


def _news(th, w, boat):
    m = th._deeds_message(w, boat, th.assignment(boat))
    return m.text if m is not None else None


def _told(th, w, boat):
    a = th.assignment(boat)
    m = th._deeds_message(w, boat, a)
    if m is not None:
        th._deeds_told(w, a, m)
    return m


def test_the_staff_knows_a_sinking_first_when_the_boat_has_reported_it():
    sea, games, th = _sea("norska", seed=4)
    w, (a, b, c) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    ship = next(v for v in w.enemy_ships if v.kind == "destroyer")
    _sink(w, a, ship)
    th._note_deeds(w)
    assert _news(th, w, b) is None
    w.time += 600
    _report(w, a, events=())
    th._note_deeds(w)
    assert _news(th, w, b) is None                  # en rapport som inte nämner det
    _report(w, b)
    th._note_deeds(w)
    assert _news(th, w, c) is None                  # inte heller en annan båts
    _report(w, a)
    th._note_deeds(w)
    assert _news(th, w, b) == f"FRÅN HUVUDSTABEN. {boat_name(a.id)} HAR SÄNKT ETT ÖRLOGSFARTYG I NORSKA HAVET."
    assert _news(th, w, a) is None                  # aldrig om en själv
    for _ in range(3):
        th._note_deeds(w)
    assert len(th.deeds) == 1


def test_a_solved_task_is_news_and_a_failed_one_is_not():
    sea, games, th = _sea("clyde")
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    for result in ("missad", "inställd", "utbytt", "förlorad"):
        th._solved(w, a.id, result)
    assert not th.deeds
    th._solved(w, a.id, "rapporterad")
    assert _news(th, w, b) == f"FRÅN HUVUDSTABEN. {boat_name(a.id)} HAR LÖST SITT UPPDRAG I FIRTH OF CLYDE."


@pytest.mark.parametrize("result", ("sänkt", "fotograferad", "undkom", "inspelad", "genomförd", "vunnen"))
def test_a_task_solved_at_sea_is_news_first_when_the_boat_has_reported(result):
    """Avgörandet är sanning (`campaign._judge_for`): staben vet det först när båten sänt efteråt."""
    sea, games, th = _sea("norska", seed=4)
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    w.time = 5000
    _report(w, a, events=())                        # före: säger inget
    w.time += 600
    if result == "sänkt":                           # hela vägen från uppgiften till telegrammet
        task = SimpleNamespace(n=99, kind="anfall", name="konvojen", origin=None, targets=[SimpleNamespace(sunk=True, kind="transport", id="T1")])
        asg = th.assignment(a)
        asg.task, asg.told_t = task, 4000
        w.mission["last_sink_t"] = w.time
        th._resolve_for(w, asg, "sänkt")
    else:
        th._solved(w, a.id, result)
    w.time += 60
    _report(w, b)
    th._note_deeds(w)
    assert not th.deeds and _news(th, w, b) is None and th.unsaid
    assert {r["boat"]: r["text"] for r in th.contributions(w)}[boat_name(a.id)] == "löste ett uppdrag"      # slutrapporten vet det
    w.time += 600
    _report(w, a, events=())
    th._note_deeds(w)
    assert "HAR LÖST SITT UPPDRAG" in _news(th, w, b) and not th.unsaid
    th._note_deeds(w)
    assert len(th.deeds) == 1


def test_a_report_between_the_sinking_and_the_verdict_is_enough():
    sea, games, th = _sea("norska", seed=4)
    w, a = sea.world, games[0].boat
    _enter(sea, th)
    w.time = 5000
    w.mission["last_sink_t"] = 4000
    _report(w, a)
    th._note_deeds(w)
    th._solved(w, a.id, "sänkt", 4000)
    assert len(th.deeds) == 1


def _renewed(key="norska", seed=9):
    """Båt a är förlorad, och en ny båt med samma namn går i samma hav."""
    from sim.scenario.varld import renewed_boat
    sea, games, th = _sea(key, seed=seed)
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    w.epoch.led = True
    w.end("lost", boat=a.id, cause="torpederad")
    a.sunk = True
    new = copy.copy(a)
    new.id, new.sunk = f"{a.id}-2", False
    assert boat_name(new.id) == boat_name(a.id) and renewed_boat
    w.boats.append(new)
    th._friend_boats(w)
    return sea, games, th, w, a, b, new


def test_a_new_boat_with_the_lost_ones_name_is_never_said_to_be_silent():
    sea, games, th, w, a, b, new = _renewed()
    name, k = boat_name(a.id), games[1].knowledge
    asg, said = th.assignment(b), []
    for _ in range((SILENT_S + 3600) // 60):
        w.time += 60
        th._missing_comrades(w)
        th._tell_boats(w, b, asg, th._friend_boats(w), th.unheard_boats(w), th.silent)
        th._note_deeds(w)
        said += th.deliver(w, b)
    mine = [m for m in said if name in m.text]
    assert mine and all(m.friend == (name, True) for m in mine) and not any(m.world and name in m.world.gone for m in said)
    from sim.stations.radio import RadioStation
    for m in mine:
        games[1].station(RadioStation)._radiogram(m, "mast")
    assert name in k.friendly_boats and a.id in th.silent


def test_a_boat_that_left_does_not_take_the_new_ones_name_along():
    sea, games, th, w, a, b, new = _renewed()
    m = th._friend_boat_message(w, b, th.assignment(b), FriendlyBoat(a.id, present=False))
    assert m is None
    w.end("quit", boat=new.id)
    assert th._friend_boat_message(w, b, th.assignment(b), FriendlyBoat(a.id, present=False)).friend == (boat_name(a.id), False)


def test_the_report_counts_the_lost_boat_and_the_new_one_apart():
    sea, games, th, w, a, b, new = _renewed()
    th._solved(w, new.id, "rapporterad")
    th.hear_deeds(w, [{"id": "x", "hav": "clyde", "bat": "K-3", "vad": SILENT, "fartyg": "", "nr": "OWN5"},
                      {"id": "y", "hav": "clyde", "bat": "K-3", "vad": TASK, "fartyg": "", "nr": "OWN5-2"}])
    th.comrades = [["K-3", "clyde", None]]
    rows = [(r["boat"], r["text"]) for r in th.contributions(w)]
    for name in (boat_name(a.id), "K-3"):
        assert sorted(t for n, t in rows if n == name) == ["kom inte hem", "löste ett uppdrag"]


def test_a_lost_boat_stays_in_the_other_seas_until_the_staff_misses_it(tmp_path):
    """Fyra timmar, som i havet självt: förut föll den ur listan genast och ströks ur kartan efter en halvtimme."""
    w = World(tmp_path, "norska", "clyde")
    w.enter("norska", 1), w.enter("norska", 2), w.enter("clyde", 3)
    w.sync(), w.sync()
    room, n = w.seas["norska"].room, w.seas["norska"].conns[1].n
    g, th = room.games[n], room.games[n].scenario.theatre
    name = boat_name(g.boat.id)
    assert [name, "norska", None] in w.ws.comrades("clyde")
    g.world.end("lost", boat=g.boat.id, cause="torpederad")
    g._end()
    w.sync(), w.sync()
    assert name not in w.ws._names("norska") and [name, "norska", None] in w.ws.comrades("clyde")
    assert any(r["namn"] == name and r.get("borta") for r in w.ws.map_boats()[0]["norska"])
    g.world.boat_outcomes[g.boat.id]["t"] -= SILENT_S
    th._note_deeds(g.world)
    w.sync(), w.sync()
    assert not any(b[0] == name for b in w.ws.comrades("clyde"))
    assert [d["vad"] for d in w.ws.deeds] == [SILENT]


def test_a_pass_has_no_news_about_the_comrades():
    from sim.passteatern import PassTheatre
    sea, games, th = _sea("norska")
    _enter(sea, th)
    th._solved(sea.world, games[0].boat.id, "rapporterad")
    b = games[1].boat
    assert th._deeds_message(sea.world, b, th.assignment(b)) and PassTheatre._deeds_message(th, sea.world, b, th.assignment(b)) is None


def test_one_telegram_at_a_time_and_three_a_day():
    sea, games, th = _sea()
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    got = []
    for i in range(200):                            # ett löst uppdrag i kvarten i två dygn
        w.time += 900
        th._solved(w, a.id, "rapporterad")
        if _told(th, w, b) is not None:
            got.append(w.time)
    assert all(y - x >= GAP_S for x, y in zip(got, got[1:])) and len(got) >= 6
    assert all(sum(t <= x < t + OLD_S for x in got) <= 3 for t in got)


def test_a_lost_boat_is_silent_before_the_staff_says_anything():
    """Förlusten är sanning: staben märker bara att båten inte hörs av, och säger inget om den förrän då."""
    sea, games, th = _sea("norska", seed=9)
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    w.epoch.led = True
    lost, t0 = boat_name(a.id), w.time
    w.end("lost", boat=a.id, cause="torpederad")
    a.sunk = True
    said = []
    while w.time < t0 + SILENT_S + 60:
        w.time += 60
        th._missing_comrades(w)
        th._tell_boats(w, b, th.assignment(b), th._friend_boats(w), th.unheard_boats(w), th.silent)
        th._note_deeds(w)
        texts = [m.text for m in th.deliver(w, b)]
        said += [(w.time - t0, t) for t in texts if lost in t]
    assert len(said) == 1 and said[0][0] >= SILENT_S and said[0][1] == f"FRÅN HUVUDSTABEN. STABEN HÖR INTE LÄNGRE AV {lost} I NORSKA HAVET."


def test_the_lost_boat_leaves_the_map_when_the_telegram_says_so():
    sea, games, th = _sea("clyde", seed=2)
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    w.end("lost", boat=a.id, cause="torpederad")
    w.time += SILENT_S
    th._note_deeds(w)
    m = th._deeds_message(w, b, th.assignment(b))
    assert m.friend == (boat_name(a.id), False) and m.world.gone == (boat_name(a.id),)
    k = games[1].knowledge
    k.fleet.boats[boat_name(a.id)] = (None, None, 0)
    from sim.stations.radio import RadioStation
    games[1].station(RadioStation)._radiogram(m, "mast")
    assert boat_name(a.id) not in k.fleet.boats


def test_the_text_gathers_and_puts_the_worst_first():
    ds = [Deed("B-4", "clyde", TASK), Deed("B-59", "norska", SUNK, "konvojfartyg"), Deed("B-59", "norska", SUNK, "örlogsfartyg"),
          Deed("B-59", "norska", SUNK, "konvojfartyg"), Deed("B-36", "karibien", SILENT), Deed("K-3", "clyde", TASK), Deed("B-4", "clyde", TASK)]
    assert news_text(ds) == ("FRÅN HUVUDSTABEN. STABEN HÖR INTE LÄNGRE AV B-36 I KARIBIEN. B-59 HAR SÄNKT ETT ÖRLOGSFARTYG OCH TVÅ KONVOJFARTYG "
                             "I NORSKA HAVET. B-4 OCH K-3 HAR LÖST SINA UPPDRAG I FIRTH OF CLYDE.")
    assert news_text([Deed(f"B-{i}", "clyde", SUNK, "ubåt") for i in range(9)]).count("SÄNKT") == 4


@pytest.mark.parametrize("key", WORLD_AREAS)
def test_the_news_reaches_the_other_seas_through_the_lobby(tmp_path, key):
    other = next(k for k in WORLD_AREAS if k != key)
    w = World(tmp_path, key, other)
    w.enter(key, 1), w.enter(other, 1)
    sea, away = w.seas[key].room.games, w.seas[other].room.games
    me = next(g for g in sea if g.world.epoch.captains.get(g.boat.id))
    you = next(g for g in away if g.world.epoch.captains.get(g.boat.id))
    th, th2 = me.scenario.theatre, you.scenario.theatre
    th._solved(me.world, me.boat.id, "rapporterad")
    w.sync(), w.sync()
    rows = [d for d in th2.deeds if d.id]
    assert len(rows) == 1 and rows[0].boat == boat_name(me.boat.id) and rows[0].area == key
    assert "HAR LÖST SITT UPPDRAG" in _news(th2, you.world, you.boat) and len(th.deeds) == 1
    secret = json.dumps(w.ws.message(other)["bragder"])
    assert not any(k in secret for k in ("kapten", "agare", "owner")) and set(json.loads(secret)[0]) == {"id", "hav", "bat", "vad", "fartyg", "nr"}
    phase = w.ws.phase
    w.sync()
    assert w.ws.phase == phase == "fred" and not w.ws.events and len(w.ws.deeds) == 1     # ingen händelse som tippar något
    again = type(w.ws)(w.ws.root, w.ws.areas)
    assert again.deeds == w.ws.deeds                # sparat


def test_a_boat_that_comes_in_gets_no_old_news():
    sea, games, th = _sea()
    w, (a, b, _) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    sea.rest(1)
    th._solved(w, a.id, "rapporterad")
    sea.wake(1, fresh=True)
    assert _news(th, w, b) is None
    th._solved(w, a.id, "rapporterad")
    assert _news(th, w, b) is not None


def test_the_report_of_the_epoch_says_what_each_boat_did():
    sea, games, th = _sea()
    w, (a, b, c) = sea.world, [g.boat for g in games]
    _enter(sea, th)
    w.epoch._begin(w, th, WAR, [])
    ships = [v for v in w.enemy_ships if v.kind == "destroyer"][:2]
    for s in ships:
        _sink(w, a, s)
    th._note_deeds(w)                               # aldrig rapporterade: slutrapporten vet det ändå
    th._solved(w, a.id, "sänkt")
    w.end("lost", boat=b.id, cause="torpederad")
    th.comrades = [["K-3", "norska", None]]
    th.hear_deeds(w, [{"id": "x", "hav": "clyde", "bat": "B-7", "vad": TASK, "fartyg": ""}])
    out = []
    from sim.events import GameEnded
    games[2].bus.subscribe(GameEnded, lambda e: out.append(e.summary))
    w.time = END_W
    w.epoch.sea_end = w.sea_end = END_W
    w._check_outcome()
    games[2]._end()
    fleet = {r["boat"]: r for r in out[0]["fleet"]}
    n = "två örlogsfartyg" if len(ships) == 2 else "ett örlogsfartyg"
    assert fleet[boat_name(a.id)]["text"] == f"sänkte {n} och löste ett uppdrag" and out[0]["fleet"][0]["boat"] == boat_name(a.id)
    assert fleet[boat_name(b.id)]["text"] == "kom inte hem" and fleet[boat_name(c.id)]["text"] == "patrullerade"
    assert fleet["B-7"] == {"boat": "B-7", "area": "Firth of Clyde", "text": "löste ett uppdrag"} and fleet["K-3"]["text"] == "patrullerade"
    assert "K1" not in json.dumps(out[0]["fleet"])


def test_the_deeds_are_saved_and_a_sea_from_before_them_can_be_read():
    sea, games, th = _sea("norska")
    w = sea.world
    _enter(sea, th)
    th._solved(w, games[0].boat.id, "rapporterad")
    state = json.loads(json.dumps(sea.to_state()))
    assert Sea.from_state(state).world.spawners[0].deeds == th.deeds
    for o in state["objects"]:
        if o["c"].endswith(":WorldTheatre"):
            for k in ("deeds", "deed_ships", "unreported", "unsaid", "_deeds_read", "silent"):
                del o["s"][k]
        if o["c"].endswith(":Assignment"):
            for k in ("deeds_n", "deeds_t"):
                o["s"].pop(k, None)
    old = Sea.from_state(state).world
    old.spawners[0]._note_deeds(old)
    assert old.spawners[0].deeds == []


def test_a_scenario_without_an_epoch_has_no_news():
    from sim.scenario import build_scenario
    import random
    sc = build_scenario("karibien", random.Random(1))
    assert isinstance(sc.world, SimWorld)
    sc.theatre._solved(sc.world, "OWN", "rapporterad")
    sc.theatre._note_deeds(sc.world)
    assert not sc.theatre.deeds and CRISIS_W


def test_a_sea_with_news_for_the_lobby_opens_again(tmp_path):
    """Sparfilen med ett kamratbesked: läsbar för den här versionen (förut lades havet undan) och för den förra."""
    from server.omrade import Area, area_path
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.reports.append({"id": "ab", "slag": "kamrat", "i": 0, "t": 10, "bat": "B-59", "vad": TASK, "fartyg": "", "rev": 1, "kvitt": 0})
    a.counted = [0, 0, 1]
    a.save()
    old = a.to_state()
    assert old["handelser"] == {"rader": [], "raknade": [0, 0]}         # formen den förra versionen kräver
    b = Area("karibien", path, seed=5, now=0.0)
    assert b.epoch == a.epoch and b.reports == a.reports and b.counted == [0, 0, 1]
