"""Medbåtarna i haven (M10.2, `sim/medbatar.py`, `server/medbatar.py`): de fyra reglerna, antalet, platserna och lasten.

(a) spelarna går före, (b) medbåtarna tar inte äran, (c) de behandlas som spelarnas båtar när någon skjuter på dem, och
(d) ingen tror att de är människor."""
import json
import random
import time
from types import SimpleNamespace

import pytest

from server import handelser, statistik
from server.medbatar import GAP_S, REPLACE_S, SURPLUS_S, UP_S, Governor, from_env
from server.omrade import ABANDONED_S, BOATS, Area, Areas, area_path
from server.spelare import new_key, owner
from sim import medbatar
from sim.area import AREAS
from sim.campaign import FriendReport, StaffBoats
from sim.entities import Emission
from sim.epok import END_W, PEACE, WAR, WAR_W
from sim.events import GameEnded
from sim.game import Game
from sim.geo import distance
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.torpedo_room import TorpedoRoom
from sim.weapons import TORPEDO_TYPES, launch_torpedo

HAVEN = ("karibien", "clyde", "nord3", "norska")


# ---------------------------------------------------------------------- havet utan server
def _sea(key="karibien", seed=1, boats=3, phase=WAR, staff=(1,)):
    """Havet som på servern: båt 0 är spelarens, `staff` är medbåtarna, alla i havet."""
    state = {"w": WAR_W + 3600, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} \
        if phase != PEACE else None
    scs = world_patrol_room(random.Random(seed), AREAS[key], boats=boats, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(boats):
        sea.rest(n)
    bots = {}
    for n in range(boats):
        if n in staff:
            bots[n] = medbatar.board(games[n], n, seed)
        else:
            sea.wake(n, fresh=True)
    return sea, games, scs[0].theatre, bots


def _run(games, bots, s):
    for _ in range(s):
        for g in games:
            if not g.over:
                g.tick()
        for n, b in bots.items():
            if not games[n].over:
                medbatar.step(b, games[n])


@pytest.mark.parametrize("key", HAVEN)
def test_a_staff_boat_enters_like_a_boat_and_never_beside_a_player(key):
    for seed in (101, 102):
        sea, games, th, bots = _sea(key, seed=seed, staff=(1, 2))
        me = games[0].boat.state
        for n in bots:
            s = games[n].boat.state
            assert distance(me.x, me.y, s.x, s.y) > 5.0
            assert medbatar.is_staff(sea.world, games[n].boat.id)
        assert [b.id for b in medbatar.players(sea.world)] == [games[0].boat.id]
        _run(games, bots, 30)
        assert all(g.status().command == "captain" for g in games)


def test_b_the_player_gets_the_task_and_the_staff_boat_gives_it_back():
    sea, games, th, bots = _sea()
    w, me, bot = sea.world, th.assignment(games[0].boat), th.assignment(games[1].boat)
    _run(games, bots, 5)
    t = next(t for t in th.tasks if t.kind in ("anfall", "spaning"))
    for a in (me, bot):
        a.task = None
    th._give(bot, t)
    bot.told_t = w.time
    assert th._taken(w, t, games[2].boat) is False              # en spelare: en medbåt räknas inte
    th._give(me, t)
    assert th._taken(w, t, games[1].boat)                       # en medbåt: en spelares uppgift är alltid tagen
    medbatar.give_way(th, w, me)
    assert bot.task is None and me.task is t
    assert any("INSTÄLLD. EN ANNAN BÅT HAR DEN" in getattr(i, "text", "") for i in bot.queue)


def test_b_shoots_only_in_war_on_an_order_no_player_has():
    sea, games, th, bots = _sea()
    w, me, bot = sea.world, th.assignment(games[0].boat), th.assignment(games[1].boat)
    t = next(t for t in th.tasks if t.kind == "anfall")
    me.task, bot.task = None, t
    free = lambda: medbatar.weapons_free(th, w, games[1].boat.id)        # noqa: E731
    bot.told_t = None
    assert not free()                                           # inte hörd än
    bot.told_t = w.time
    assert free()
    me.task = t
    assert not free()                                           # en spelare har order om målet
    me.task = None
    th.at_war = False                                           # fred och kris
    assert not free()


def _attack(seed):
    """Medbåten har hört en anfallsorder och har målet två sjömil bort med en god lösning i plottet: han ska skjuta."""
    from sim.stations.radio import RadioStation
    from sim.stations.sonar_room import SonarRoom
    from tests.test_spelarbatar import _target
    sea, games, th, bots = _sea(seed=seed, boats=2)
    w, g, bot = sea.world, games[1], bots[1]
    me, a = th.assignment(games[0].boat), th.assignment(g.boat)
    _run(games, bots, 30)
    t = next(t for t in th.tasks if t.kind == "anfall" and t.result is None and t.targets)
    for x in (me, a):
        x.task, x.queue, x.entry, x.next_at = None, [], False, None
    th._give(a, t)
    with pytest.MonkeyPatch.context() as m:                 # konvojen flyttas till henne först nedan: ordern är inte gammal (UT6)
        m.setattr(type(th), "_stale", lambda self, *_: False)
        out = th.deliver(w, g.boat)
    for m in out:
        g.station(RadioStation).relayed(m)
    _run(games, bots, 20)
    g.station(SonarRoom)._suggested["layer"] = w.time      # rådet om skiktet är givet: annars dyker hon till 120 m och skjuter senare
    bot.skjuter = True                                      # stilen skuggar ibland: här gäller det den som skjuter
    st = g.boat.state
    st.depth = 40
    st.order_depth(40)
    st.speed = 4
    st.order_speed(4)
    t.targets[0].state.x, t.targets[0].state.y = st.x + 2.0, st.y
    _target(g, "S-9", "transportfartyg", 90)
    return sea, games, th, bots, t


def _torpedoes(sea, boat):
    from sim.weapons import Torpedo
    return [v for v in sea.world.contacts if isinstance(v, Torpedo) and v.owner_id == boat.id]


@pytest.mark.slow
@pytest.mark.parametrize("seed", [902, 906])
@pytest.mark.parametrize("taken", [False, True])
def test_b_no_torpedo_after_the_target_has_gone_to_a_player(seed, taken):
    """Spelaren får målet mitt i anfallet, när medbåten redan bestämt sig: vapnen prövas i skottögonblicket. Utan det skjuter hon."""
    sea, games, th, bots, t = _attack(seed)
    if taken:
        me = th.assignment(games[0].boat)
        th._give(me, t)
        medbatar.give_way(th, sea.world, me)
    _run(games, bots, 240)
    assert bots[1].skjuter and bots[1].vapen is not taken
    assert bool(_torpedoes(sea, games[1].boat)) is not taken


def test_b_every_way_to_a_shot_asks_for_the_weapons():
    from tests.test_botkapten import Forslag, kontakt, laget
    from sim.botkapten import Botkapten, uppdrag
    k = Botkapten.ny(1)
    k.skjuter, order = True, ("anfalla",)
    k.order = order
    u, lage = uppdrag.tolka(order), laget(order=order, kontakter=[kontakt()])
    for fri in (False, True):
        k.vapen = fri
        k.skott_t = k.fraga_sedd_t = -10 ** 9
        assert (u.handla(k, lage) == "eld S-1") is fri      # skottet
        k.skott_t, k.fraga = lage.now - 5, (lage.now, "torp.confirm", False)
        assert (k._fragan(lage) == "ja") is fri             # ja på torpedrummets fråga om det
        k.forslag = Forslag(0, "nav.suggest.attack", "anfall S-1")
        assert (k._svara(laget(order=order, suggestion="anfall S-1"), u) == "ja") is fri


def test_b_a_shot_waiting_for_a_level_boat_is_dropped():
    sea, games, th, bots = _sea(boats=2)
    torp = games[1].station(TorpedoRoom)
    torp._await_level = (object(), sea.world.time + 100, "eld S-9")
    medbatar.step(bots[1], games[1])
    assert torp._await_level is None


def test_b_never_beside_a_players_target():
    """En annan rörelse än hennes, men spelarens: botkaptenen väljer ur plottet och kan ta fel transportfartyg."""
    from sim.entities import ShipState
    sea, games, th, bots = _sea()
    w, me, a = sea.world, th.assignment(games[0].boat), th.assignment(games[1].boat)
    a.task, a.told_t = next(t for t in th.tasks if t.kind == "anfall"), w.time
    s = games[1].boat.state
    ship = SimpleNamespace(id="X1", sunk=False, state=ShipState(x=s.x + 3.0, y=s.y, course=0.0, speed=0.0))
    me.task = SimpleNamespace(kind="anfall", targets=[ship], vessels=[ship], result=None)
    assert not medbatar.weapons_free(th, w, games[1].boat.id)
    ship.state.x = s.x + 9.0
    assert medbatar.weapons_free(th, w, games[1].boat.id)



@pytest.mark.slow
def test_b_the_staff_lays_nothing_out_for_them():
    for seed in range(111, 115):
        sea, games, th, bots = _sea(seed=seed, staff=(1, 2))
        _run(games, bots, 1200)
        for n in bots:
            a = th.assignment(games[n].boat)
            assert a.task is None or not a.task.setup and a.last not in ("frakt", "linjen", "jagad", "duell", "svansen")
        assert sea.world.time - th.quiet_t[games[1].boat.id] <= 60       # den väntar aldrig på trafik åt en medbåt


def test_c_the_torpedo_room_warns_as_for_a_players_boat():
    sea, games, th, bots = _sea()
    g, bid = games[0], games[1].boat.id
    _run(games, bots, 5)
    a = th.assignment(g.boat)
    th._tell_boats(sea.world, g.boat, a, th._friend_boats(sea.world))
    assert any(isinstance(i, StaffBoats) and bid in i.here for i in a.queue) or bid in a.boats_told
    from sim.stations.radio import RadioStation
    for m in th.deliver(sea.world, g.boat):
        g.station(RadioStation).relayed(m)
    _run(games, bots, 2)
    from sim.ownship import boat_name
    assert boat_name(bid) in g.knowledge.friendly_boats and boat_name(bid) in g.knowledge.waypoints
    from tests.test_spelarbatar import _target
    wp = g.knowledge.waypoints[boat_name(bid)]
    from sim.geo import bearing_to
    ex, ey = g.own_position_estimate()
    _target(g, "S-9", "trolig ubåt", bearing_to(ex, ey, wp.x, wp.y))
    assert g.station(TorpedoRoom)._own_boat_near("S-9", "53-61") or distance(ex, ey, wp.x, wp.y) > 20


@pytest.mark.parametrize("shooter", [0, 1])
def test_c_a_hit_between_a_player_and_a_staff_boat_is_an_own_boat_sunk(shooter):
    """Åt båda hållen: skytten kallas hem, och offret är en egen båt, aldrig en sänkt fiende."""
    sea, games, th, bots = _sea()
    a, b = games[shooter].boat, games[1 - shooter].boat
    b.state.x, b.state.y = a.state.x, a.state.y + 1.0
    for boat in (a, b):
        boat.state.depth = 10.0
        boat.state.order_depth(10)
        boat.state.speed = 0.0
        boat.state.order_speed(0)
    t = launch_torpedo(sea.world, TORPEDO_TYPES["53-61"], 0.0, boat=a)
    t.dud, t.premature_nm = False, None
    t.state.course = 0.0
    t.state.order_course(0.0)
    ends = {}
    for g in games:
        g.bus.subscribe(GameEnded, lambda e, g=g: ends.setdefault(g.boat.id, e))
    for _ in range(400):
        _run(games, {}, 1)
        if a.id in ends:
            break
    assert ends[b.id].outcome == "lost" and ends[a.id].outcome == "own_boat_sunk"
    assert b.id not in sea.world.mission.get("sunk", [])


def test_c_a_sunk_staff_boat_is_missed_after_two_windows():
    sea, games, th, bots = _sea()
    w, g, bid = sea.world, games[0], games[1].boat.id
    a = th.assignment(g.boat)
    th._tell_boats(w, g.boat, a, th._friend_boats(w))
    a.queue = [i for i in a.queue if not isinstance(i, StaffBoats)]     # sagt
    w.end("lost", boat=bid, cause="prov")
    t0 = w.time
    th.windows = [t0 + 100, t0 + 200, t0 + 300]
    for dt, said in ((50, False), (150, False), (250, True)):
        w.time = t0 + dt
        th._tell_boats(w, g.boat, a, [])
        new = [i for i in a.queue if isinstance(i, StaffBoats)]
        assert bool(new) == said
    assert new == [StaffBoats(silent=(bid,))]
    text = th._staff_boats_message(w, g.boat, a, new[0]).text
    assert "UNDER STABENS BEFÄL HAR INTE SVARAT VID TVÅ SAMBANDSTILLFÄLLEN" in text


def test_d_every_telegram_says_who_commands_them_and_they_are_not_on_the_captains_map():
    sea, games, th, bots = _sea(staff=(1, 2))
    w, g = sea.world, games[0]
    ids = tuple(games[n].boat.id for n in bots)
    for item in (StaffBoats(here=ids), StaffBoats(gone=ids), StaffBoats(silent=ids)):
        assert "UNDER STABENS BEFÄL" in th._staff_boats_message(w, g.boat, th.assignment(g.boat), item).text
    for bid, said in ((ids[0], True), (g.boat.id, False)):          # rapporten hon sänt, vidare till de andra
        text = th._friend_report_message(w, g.boat, th.assignment(g.boat), FriendReport(bid, w.time, "JAGARE", 30.0, 30.0, 90.0, 12.0)).text
        assert ("UNDER STABENS BEFÄL RAPPORTERAR" in text) is said
    assert th._here(w, g.boat) == []


def test_a_an_aircraft_that_finds_a_staff_boat_does_not_make_the_sea_worse():
    sea, games, th, bots = _sea()
    w = sea.world
    at = lambda: th.readiness.at(w.time)                            # noqa: E731
    plane = SimpleNamespace(vessel=SimpleNamespace(id="PLAN9", airborne=True, sunk=False), found=True, found_boats=[games[1].boat.id])
    w.ais.append(plane)
    before = at()
    th._seen(w)
    assert at() == before
    plane.found_boats = [games[1].boat.id, games[0].boat.id]        # sedan en spelares: då räknas det
    th._seen(w)
    risen = at()
    assert risen > before
    th._seen(w)
    assert at() == risen                                            # en gång per plan


def test_a_the_aircraft_remembers_whom_it_found():
    from sim.air import AircraftAI
    sea, games, th, bots = _sea()
    air = AircraftAI.__new__(AircraftAI)                            # som ur en sparfil från version 6: utan listan
    air.datum, air.found = None, False
    for boat in (games[1].boat, games[1].boat, games[0].boat):
        air._detect(sea.world, 1.0, 1.0, 100.0, 0.8, "passiv boj", boat.id)
    assert air.found and air.found_boats == [games[1].boat.id, games[0].boat.id] and AircraftAI.found_boats == []


@pytest.mark.parametrize("key, off, comes", [("karibien", 4.0, False), ("karibien", 25.0, True), ("clyde", 13.0, False)])
def test_a_a_staff_boats_radio_never_brings_the_hunters_to_a_player(key, off, comes, monkeypatch):
    """Mätt i Clyde 2026-12-23: en medbåts pejlade rapport drog dit jaktgruppen, och spelaren jagades 47 % av tiden i stället för 20."""
    sea, games, th, bots = _sea(key)
    w, me, bot = sea.world, games[0].boat, games[1].boat
    monkeypatch.setattr("sim.campaign.df_probability", lambda s: 1.0)
    monkeypatch.setattr("sim.campaign.df_sigma", lambda s: 0.1)
    for boat, sent in ((bot, comes), (me, True)):           # spelarens egen rapport som förut
        calls = []
        monkeypatch.setattr(th, "_search", lambda *a, calls=calls: calls.append(a))
        x = me.state.x + (off if boat is bot else 0.0) * (1 if me.state.x < w.size_nm / 2 else -1)
        w.emissions = [Emission("hf", x, me.state.y, boat.id, w.time, 30.0)]
        w.time += 1
        th._hunt_consequences(w)
        assert bool(calls) == sent


@pytest.mark.parametrize("n, comes", [(0, True), (1, False)])
def test_a_the_aircraft_never_waits_for_a_staff_boat_beside_a_player(n, comes):
    """Flyget sätts in strax före sambandstiden mot en båt fienden lärt känna: spelarens, inte medbåtens intill."""
    from sim.campaign import RHYTHM_LEAD_S, RHYTHM_N, Rhythm
    sea, games, th, bots = _sea()
    w, me = sea.world, games[0].boat
    assert th.air is not None
    th.air_cue, th._rhythm_i, th.report_windows = None, 0, (w.time + RHYTHM_LEAD_S,)
    th.rhythm = {games[n].boat.id: Rhythm(n=RHYTHM_N, datum=(me.state.x + 3.0, me.state.y), warned=True)}
    th._rhythm_acts(w)
    assert (th.air_cue is not None) == comes


def test_the_staff_tells_a_new_post_once():
    sea, games, th, bots = _sea(boats=2)
    w, g, bid = sea.world, games[0], games[1].boat.id
    a, o = th.assignment(g.boat), th.assignment(games[1].boat)
    a.queue, a.boats_told = [], [bid]
    x, y = g.boat.state.x, g.boat.state.y + 9.0
    o.task, o.told_t = SimpleNamespace(kind="bevakning", at=(x, y), result=None, targets=[], vessels=[]), w.time
    for _ in range(2):
        th._tell_boats(w, g.boat, a, th._friend_boats(w))
        assert [i for i in a.queue if isinstance(i, StaffBoats)] == [StaffBoats(posts=(bid,))]
    msg = th._staff_boats_message(w, g.boat, a, a.queue[-1])
    assert "NY POST UNDER STABENS BEFÄL" in msg.text and "9 SJÖMIL" in msg.text and msg.staff[0][2][:2] == (x, y)
    a.queue = []                                            # sagt
    th._tell_boats(w, g.boat, a, th._friend_boats(w))
    assert not a.queue
    o.told_t += 3600                                        # nästa post
    th._tell_boats(w, g.boat, a, th._friend_boats(w))
    assert a.queue == [StaffBoats(posts=(bid,))]


def test_recalled_it_goes_out_by_itself():
    sea, games, th, bots = _sea(phase=PEACE)
    _run(games, bots, 10)
    medbatar.recall(games[1])
    a = th.assignment(games[1].boat)
    assert a.recalled and not th.assignment(games[0].boat).recalled


# ---------------------------------------------------------------------- området på servern
def _area(tmp_path, key="karibien", seed=5, staff=3):
    return Area(key, area_path(tmp_path, key), seed=seed, now=0.0, staff=staff)


def _crew(a, *, now=None):
    """Medbåtarnas steg utan att havet går: som om tiden sedan förra gick."""
    a.crew.next_poll = a.crew.next_in = 0
    a.crew.poll()


def _fill(a):
    for _ in range(BOATS):
        _crew(a)


def test_d_one_captain_gets_three_and_they_are_never_counted_as_captains(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    assert len(a.crew.live()) == 3
    assert [s.who for s in a.room.seats].count("staben") == 3 and [s.who for s in a.room.seats].count("kapten") == 1
    s = a.summary()
    assert len(s["owners"]) == 1 and s["plats_fran"] == 0 and len(s["sedda"]) <= 1
    assert sum(o is not None for o in a.owners) == 1
    rows = a.boats()
    assert sum(bool(r.get("medbat")) for r in rows) == 3 and not any(r.get("spelare") for r in rows if r.get("medbat"))


def test_the_number_goes_down_as_captains_come(tmp_path):
    a = _area(tmp_path)
    for c, want in ((1, 3), (2, 2), (3, 1), (4, 0), (5, 0)):
        a.enter(c, new_key())
        assert a.crew.wanted() == want


def test_a_surplus_is_called_home_after_a_while_and_not_at_once(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    a.enter(2, new_key())
    _crew(a)
    assert len(a.crew.live()) == 3 and not any(a.crew._going_home(n) for n in a.crew.live())
    a.crew.surplus_t -= SURPLUS_S
    _crew(a)
    assert sum(a.crew._going_home(n) for n in a.crew.live()) == 1 and len(a.crew.live()) == 3   # går ut själv
    _crew(a)
    assert sum(a.crew._going_home(n) for n in a.crew.live()) == 1


def test_a_eight_captains_all_get_in_whatever_the_staff_boats_do(tmp_path):
    a = _area(tmp_path)
    for c in range(BOATS):
        out = a.enter(c, new_key())
        assert out[0][1] == "o", c
        a.crew.noticed = lambda n: False
        _fill(a)
        assert len(a.crew.live()) <= (3 if c < 3 else 0)
    assert len(a.owners_live()) == BOATS and max(a.conns[c].n for c in range(BOATS)) == BOATS - 1
    assert a.enter(99, new_key())[0][1] != "o"                  # fullt för att åtta kaptener är här


@pytest.mark.slow
@pytest.mark.parametrize("key", ["karibien", "norska"])
def test_a_sea_full_of_absent_captains_has_as_many_staff_boats(tmp_path, key):
    """Medbåtarna har egna platser: hur många som än är borta får den ensamma kaptenen tre, och platserna är kaptenernas."""
    a = _area(tmp_path, key)
    keys = [new_key() for _ in range(BOATS)]
    for c, k in enumerate(keys):
        a.enter(c, k)
    before = list(a.owners)
    for c in range(1, BOATS):
        n = a.conns[c].n
        a.leave(c, grace=False)
        a.room.seats[n].hand_over()
        a.room.rest(n)
    _fill(a)
    live = a.crew.live()
    assert len(live) == 3 and all(n >= BOATS for n in live) and len(a.room.games) == BOATS + 3
    assert a.owners == before + [None] * 3 and a.place_from() > time.time()             # fullt för en ny kapten
    assert a.enter(50, new_key())[0][1] == "e"
    a.enter(1, keys[1])                                             # och den som varit borta har sin båt kvar
    assert a.owners[:BOATS] == before and a.conns[1].n == before.index(owner(keys[1]))
    names = [g.scenario.boat_name for g in a.room.games]
    assert len(set(names)) == len(names)
    for i in range(30):
        a.frame(float(i))                                           # havet går med platserna till
    a.save()                                                        # och så öppnas filen, i samma epok
    b = _area(tmp_path, key)
    assert b.epoch == a.epoch and b.owners == a.owners and b.crew.live() == live


def test_a_no_captain_is_put_on_a_staff_boats_place(tmp_path):
    """Kaptenernas platser är fulla och medbåtarnas lediga, slut eller i havet: där sätts ingen."""
    from tests.test_overfarter import _bag
    a = _area(tmp_path, "norska")
    for c in range(BOATS):
        a.enter(c, new_key())
    n = a.crew.put_in()
    assert n == BOATS
    for over in (False, True):
        if over:
            a.crew.take_out(n, "prov")
            assert a.room.games[n].over
        assert a.enter(50, new_key())[0][1] == "e"
        assert a._arrive(_bag(name="B-59")) is None and a._abandoned() is None and a.place_from() > time.time()
    assert a.crew.put_in() == n and len(a.room.games) == BOATS + 1       # samma plats igen, med en ny båt
    assert not a.room.games[n].over and a.room.seats[n].staffed


def test_never_more_than_three_places(tmp_path):
    a = _area(tmp_path, staff=3)
    a.enter(1, new_key())
    for _ in range(3):
        _fill(a)
        for n in a.crew.live():
            a.crew.take_out(n, "prov")
    _fill(a)
    assert len(a.crew.live()) == 3 and len(a.room.games) == BOATS + 3


@pytest.mark.parametrize("how", ["sänkt", "uttagen"])
def test_c_the_living_boat_with_the_name_is_never_forgotten(tmp_path, how):
    """En medbåt försvinner och ersättaren får hennes namn: stabens telegram om den gamla stryker inte den nya ur kunskapen,
    och säger inte att hon tystnat eller lämnat havet."""
    from sim.stations.radio import RadioStation
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    g = next(g for g, s in zip(a.room.games, a.room.seats) if s.connected)
    w, th, k = g.world, g.scenario.theatre, g.knowledge
    me, said = th.assignment(g.boat), []

    def tell():
        th._tell_boats(w, g.boat, me, th._friend_boats(w))
        for m in th.deliver(w, g.boat):
            said.append(m.text)
            g.station(RadioStation).relayed(m)
    tell()
    n = a.crew.live()[0]
    old, name = a.room.games[n].boat, a.room.games[n].scenario.boat_name
    assert name in k.friendly_boats
    if how == "sänkt":
        w.end("lost", boat=old.id, cause="prov")
        old.sunk = True
        for x in a.room.games:
            if not x.over and not a.room.seats[a.room.games.index(x)].resting:
                x.tick()
    else:
        a.crew.take_out(n, "last")
    _fill(a)
    new = a.room.games[n]
    assert new.boat is not old and new.scenario.boat_name == name and n in a.crew.live()
    if how == "sänkt":                                              # två tillfällen utan svar från den gamla
        w.boat_outcomes[old.id]["t"] = w.time - 30
        th.windows = [w.time - 20, w.time - 10]
    said.clear()
    tell()                                                          # om båda i samma telegram
    tell()
    assert said and name in k.friendly_boats and name in k.waypoints
    assert not any("INTE SVARAT" in t or "HAR LÄMNAT" in t for t in said)


def test_an_empty_sea_stands_still_and_none_enter(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    a.leave(1, grace=False)
    t = a.room.games[0].world.time
    _crew(a)
    a.frame(1000.0)
    a.frame(2000.0)
    assert a.room.games[0].world.time == t and len(a.crew.live()) == 3


def test_a_lost_one_is_replaced_only_after_a_while(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    w, n = a.room.games[0].world, a.crew.live()[0]
    w.end("lost", boat=a.room.games[n].boat.id, cause="prov")
    a.room.games[n].tick()
    for g in a.room.games:
        if g is not a.room.games[n] and not g.over:
            g.tick()
    a.crew.next_poll = 0
    a.crew.poll()
    assert len(a.crew.live()) == 2 and a.crew.next_in >= w.time + REPLACE_S - 60


@pytest.mark.parametrize("staff", [0, 2])
def test_the_number_is_the_servers(tmp_path, staff):
    a = _area(tmp_path, staff=staff)
    a.enter(1, new_key())
    _fill(a)
    assert len(a.crew.live()) == staff


def test_turned_off_they_are_sent_home(tmp_path):
    a = _area(tmp_path)
    a.enter(1, key := new_key())
    _fill(a)
    a.leave(1, grace=False)
    a.save()
    b = _area(tmp_path, staff=0)
    b.enter(1, key)
    _fill(b)
    assert all(b.crew._going_home(n) for n in b.crew.live())


def test_from_env(monkeypatch):
    for v, n in (("0", 0), ("2", 2), ("", 3), ("nej", 3), ("99", 3)):
        monkeypatch.setenv("K114_MEDBATAR", v)
        assert from_env() == n


@pytest.mark.slow
def test_saved_and_read_they_go_on_the_same(tmp_path):
    a = _area(tmp_path)
    a.enter(1, key := new_key())
    _fill(a)
    a.leave(1, grace=False)
    a.save()
    out = []
    for _ in range(2):
        b = _area(tmp_path)
        b.enter(1, key)
        assert len(b.crew.live()) == 3
        for i in range(240):
            b.frame(float(i))
        out.append([(round(g.boat.state.x, 9), round(g.boat.state.y, 9), g.boat.state.ordered_depth) for g in b.room.games])
    assert out[0] == out[1]


def test_d_the_event_log_and_the_statistics_keep_them_apart(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    n = a.crew.live()[0]
    a.room.games[0].world.end("lost", boat=a.room.games[n].boat.id, cause="prov")
    a.room.games[n].boat.sunk = True
    a.watch.poll()
    rows = list(handelser.read(handelser.files(tmp_path, "karibien")))
    assert [r["vad"] for r in rows if r["slag"] == "medbat"] == ["in"] * 3
    assert [r.get("medbat") for r in rows if r["slag"] == "bat_sankt"] == [True]
    r = statistik.collect(tmp_path)["alla"]
    assert r["spelare"] == 1 and r["forluster"]["antal"] == 0
    assert r["medbatar"]["ute"] == 3 and r["medbatar"]["forlorade"] == 1
    assert "datorstyrda" in statistik.text(statistik.collect(tmp_path))


def test_d_the_menu_and_the_health_have_them_for_themselves(tmp_path):
    async def nothing(*a):
        pass
    areas = Areas(tmp_path, nothing)

    class P:
        def __init__(self):
            import asyncio
            self.done, self.conns, self.aboard, self.staff, self.key = asyncio.Event(), {1}, {1}, 3, "karibien"
            self.closing, self.old_world, self.said = False, False, []

        def tell_staff(self, cap):
            self.said.append(cap)

        def tell_full(self, full):
            assert not full
    areas.open["karibien"] = p = P()
    row = next(o for o in areas.status()["omraden"] if o["nyckel"] == "karibien")
    assert row["kaptener"] == 1 and row["medbatar"] == 3 and areas.status()["kaptener"] == 1
    assert areas.health() == {"omraden": 1, "i_omraden": 1, "medbatar": 3} and areas.boats() == 1
    assert "medbatar" not in next(o for o in areas.status()["omraden"] if o["nyckel"] == "clyde")
    for t in range(1000, 1025):
        areas.governor.clock = lambda t=t: float(t)
        areas._beat("karibien", {"cpu": 1.6, "sen": 0.5, "medbatar": 3})
    assert p.said == [2]                                        # ett steg, sedan väntar den


def test_the_governor_goes_down_in_steps_and_up_after_a_calm():
    t, rows = [0.0], []
    g = Governor(3, log=lambda *a, **k: rows.append((a, k)), clock=lambda: t[0])

    def beats(n, cpu, out):
        for _ in range(n):
            t[0] += 5.0
            for key in ("karibien", "norska"):
                g.heard(key, {"cpu": cpu / 2, "sen": 0.0, "medbatar": out})
            g.step()
    beats(100, 1.0, 3)
    assert g.cap is None                                        # under gränsen: inget
    beats(8, 1.5, 3)
    assert g.cap == 2
    beats(200, 1.5, 2)
    assert g.cap == 0
    beats(100, 1.0, 0)
    assert g.cap == 0                                           # mellan gränserna: kvar
    beats(int(4 * UP_S / 5) + 200, 0.3, 0)
    assert g.cap in (1, 2, None) and rows and rows[0][1]["tak"] == 2
    g.closed("karibien")
    g.closed("norska")
    assert g.cpu == 0


def test_a_small_sea_has_fewer(tmp_path):
    """Clyde: en medbåt hur många servern än vill ha, och ingen med fyra kaptener."""
    a = _area(tmp_path, "clyde", staff=5)
    a.enter(0, new_key())
    assert a.crew.wanted() == 1
    _fill(a)
    assert len(a.crew.live()) == 1
    b = _area(tmp_path / "b", "clyde", staff=3)
    for n in range(4):
        b.enter(n, new_key())
    assert b.crew.wanted() == 0


def test_one_late_pulse_is_nothing():
    """Mätt 2026-12-23: en sen puls skickade hem en båt ur varje hav fast processorn låg på 0,75 kärna."""
    t = [0.0]
    g = Governor(3, clock=lambda: t[0])
    for i in range(200):
        t[0] += 5.0
        g.heard("clyde", {"cpu": 0.75, "sen": 1.0 if i % 40 == 0 else 0.0, "medbatar": 3})
        assert not g.step()
    assert g.cap is None


def test_the_load_is_the_mean_and_not_the_sum_of_the_peaks():
    """Mätt 2026-12-23: fyra hav som tog 0,8 kärna tillsammans lästes som 1,14, eftersom medelvärdet steg fortare än det sjönk."""
    t = [0.0]
    g = Governor(3, clock=lambda: t[0])
    for i in range(400):
        t[0] += 5.0
        for n, key in enumerate(("karibien", "clyde", "nord3", "norska")):
            g.heard(key, {"cpu": 0.55 if i % 4 == n else 0.12, "sen": 0.0, "medbatar": 3})      # i snitt 0,91 tillsammans
        assert not g.step()
    assert g.cap is None and 0.8 < g.cpu < 1.0


def test_the_cap_is_written_in_the_lobbys_log(tmp_path):
    from server.app import Server
    srv = Server(None, data=tmp_path)
    srv.areas._is_open = lambda key: True
    t = [0.0]
    srv.areas.governor.clock = lambda: t[0]
    for _ in range(20):
        t[0] += 5.0
        srv.areas._beat("karibien", {"cpu": 1.5, "sen": 0.0, "medbatar": 3})
    rows = [r for r in handelser.read(handelser.files(tmp_path)) if r["slag"] == "medbat_tak"]
    assert rows and rows[0]["tak"] == 2


def test_the_load_takes_out_only_one_nobody_hears(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    a.crew.cap = 1
    seen = a.crew.live()[0]
    a.crew.noticed = lambda n: n == seen
    _crew(a)
    assert len(a.crew.live()) == 2 and seen in a.crew.live()
    _crew(a)
    assert a.crew.live() == [seen]


def test_they_enter_one_at_a_time(tmp_path):
    a = _area(tmp_path)
    a.enter(1, new_key())
    w = a.room.games[0].world
    a.crew.next_in = 0
    a.crew.poll()
    assert len(a.crew.live()) == 1 and a.crew.next_in == w.time + GAP_S
    a.crew.next_poll = 0
    a.crew.poll()
    assert len(a.crew.live()) == 1


@pytest.mark.slow
def test_the_replay_has_the_same_staff_boats(tmp_path):
    """Journalen (V3): in, hemkallad och uttagen. Uppspelningen ur kopian vid markeringen följer servern."""
    from tests.test_spela_upp import _Clock, _cmd, _tool
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=11, now=0.0, staff=3)
    clock = _Clock()
    a.enter(1, "spelarens-nyckel-0123456789")
    a.message(1, _cmd("tid 10"))
    clock.run(a, 90)                                            # den första är inne när markeringen skrivs
    a.message(1, _cmd("fel prov"))
    clock.run(a, 700)
    n = a.crew.live()
    assert len(n) == 3
    a.room.staff_recall(n[0])
    clock.run(a, 60)
    a.crew.take_out(n[1], "plats")
    clock.run(a, 120)
    a.save()
    assert {"medbat", "medbat_hem", "medbat_ut"} <= {r[3] for r in a.room.journal}
    lines = []
    up.main([str(path), "--fel", "1", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), "\n".join(lines)
