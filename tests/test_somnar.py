"""Sömmarna mellan delarna i utläggning 7: det som varje gren provat för sig, men inte ihop.

IN1 (staben väljer havet), krisen (E3, KM1, KM4, SF1), SL1 (stridslarmet) och
medbåtarna (M10.2)."""
import contextlib
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_intradet import _in, _many, _rows  # noqa: F401  (fixturen)
from test_omraden import lobby  # noqa: F401  (fixturen)

from server.app import LostPlace
from server.intradet import STAFF, offer
from server.nybat import CLOSED_S
from server.spelare import new_key, owner

ROOT = Path(__file__).resolve().parents[1]
FACIT = {"rubrik": "B-4 är förlorad", "rader": [], "ledde": [], "sista": []}


# ---------------------------------------------------------------------- krisens stängda hav och stabens val (SF1 + IN1)
@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_never_sends_him_to_the_sea_closed_after_his_end(lobby):  # noqa: F811
    """Clyde är för litet för 30 nm: stängt i två timmar, också när menyn föreslog det, och han får veta varför."""
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        _in(st, addr, new_key(), "clyde")                   # sällskap: annars det bästa valet
        h = _in(st, addr, key, forslag="clyde", senast="clyde")["hello"]
        assert h["area"] != "clyde" and "är stängt för er en stund, för er förra båt slutade där" in h["bytt"]
        assert _in(st, addr, new_key(), forslag="clyde")["hello"]["area"] == "clyde"       # bara för honom


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_locks_nobody_out_and_keeps_thirty_miles_in_the_big_sea(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    key, other = new_key(), new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    srv.ends.add(owner(other), "karibien", 30.0, 30.0, "y", srv.world.number)
    with contextlib.ExitStack() as st:
        _in(st, addr, new_key(), "karibien")                # sällskap: annars ett annat hav än det han nyss förlorade en båt i
        sent = []
        real = srv.areas.enter

        async def enter(area, *a, **more):
            p = await real(area, *a, **more)
            sent.append((area, p.avoid(owner(a[1]), area)))
            return p
        monkeypatch.setattr(srv.areas, "enter", enter)
        assert _in(st, addr, other, forslag="karibien")["hello"]["area"] == "karibien"
        assert sent == [("karibien", [30.0, 30.0])]
        monkeypatch.setattr(srv.areas, "has_room", lambda k, *a: k == "clyde")             # inget annat hav har plats
        assert srv._shut(owner(key), "clyde") is None
        status = srv.areas.status

        def full():
            s = status()
            rows = [r | ({} if r["nyckel"] == "clyde" else {"kaptener": r["platser"]}) for r in s["omraden"]]
            return s | {"staben": offer(s | {"omraden": rows})}
        monkeypatch.setattr(srv.areas, "status", full)
        assert _in(st, addr, key, forslag="clyde")["hello"]["area"] == "clyde"


def test_the_staff_reads_the_agreement_as_peace():
    status = {"omraden": _rows(), "kaptener": 0, "max": 12}
    by = {p: offer(status | {"varlden": {"lage": "krig", "skede": p}})["van"][0]["hav"] for p in ("fred", "krig", "avtal")}
    assert by == {"fred": "norska", "krig": "karibien", "avtal": "norska"}


# ---------------------------------------------------------------------- beskedet och det stängda havet, var han än går in (SF1 + IN1)
@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_notice_and_the_closed_sea_wait_for_him_at_every_way_in(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    me = owner(key)
    srv.ends.add(me, "clyde", 20.0, 20.0, "x", srv.world.number)
    srv.abandoned.add("id1", me, "clyde", "B-4", "forlorad", FACIT)
    with contextlib.ExitStack() as st:
        for area in (STAFF, "clyde", "karibien"):
            lost = _in(st, addr, key, area, kvitterar=True)["borta"]
            assert lost["facit"] == FACIT and lost["stangt"]["omrade"] == "clyde"
            assert 0 < lost["stangt"]["till"] - srv.ends.clock() <= CLOSED_S
        assert "borta" not in _in(st, addr, new_key(), STAFF, kvitterar=True, sett=True)    # en annan spelares kvittens
        assert srv.abandoned.of(me) is not None
        no = _in(st, addr, key, "clyde", kvitterar=True, sett=True)
        assert no["stangt"]["omrade"] == "clyde" and srv.abandoned.of(me) is None
        assert _in(st, addr, key, STAFF, kvitterar=True, forslag="clyde")["hello"]["area"] != "clyde"


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_menu_learns_of_the_closed_sea_when_the_last_sheet_is_read(lobby):  # noqa: F811
    from websockets.sync.client import connect
    from test_omraden import ORIGIN
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        srv.ends.posts, held = {}, srv.ends.posts
        ws = st.enter_context(connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
        ws.send(json.dumps({"op": "enter", "area": "clyde", "player": key, "kvitterar": True}))
        assert "hello" in json.loads(ws.recv(timeout=60))
        srv.ends.posts = held                                       # båten slutar här
        ws.send(json.dumps({"op": "sedd", "sedd": 0, "slut": True}))
        for _ in range(200):
            if "stangt" in (msg := json.loads(ws.recv(timeout=20))):
                break
        assert msg["stangt"]["omrade"] == "clyde" and "error" not in msg


def test_the_words_of_the_lost_boat_carry_the_closed_sea():
    post = {"omrade": "clyde", "bat": "B-4", "slut": "forlorad", "facit": FACIT}
    assert "stangt" not in LostPlace(post).lost
    assert LostPlace(post, {"omrade": "clyde", "till": 5.0}).lost["stangt"]["till"] == 5.0


# ---------------------------------------------------------------------- samma namn i två delar
_DUBBLA = """
import sys
from sim import phrases
seen, bad = {}, []
def wrap(name):
    real = getattr(phrases, name)
    def register(d):
        who = sys._getframe(1).f_globals["__name__"]
        for k in d:
            if seen.setdefault((name, k), who) != who:
                bad.append((k, seen[name, k], who))
        real(d)
    setattr(phrases, name, register)
wrap("register"); wrap("register_ru")
import sim.game, sim.campaign, sim.scenario, sim.net  # noqa
assert len(seen) > 500
print(bad)
"""


def test_no_two_modules_have_the_same_phrase():
    out = subprocess.run([sys.executable, "-c", _DUBBLA], capture_output=True, text=True, cwd=ROOT, check=True)
    assert out.stdout.strip() == "[]"


def test_no_order_word_belongs_to_two_stations():
    from sim.game import DEFAULT_STATIONS, build_registry
    from sim.orders import normalize
    specs = build_registry(DEFAULT_STATIONS)._specs
    words = {normalize(w) for s in specs for w in re.findall(r"[a-zåäö]+(?: [a-zåäö]+)*", f"{s.pattern} | {s.help}")}
    twice = {w: [s.help for s in specs if s.regex.fullmatch(w)] for w in words}
    # "begär <hav>" tar det som blir över och prövas sist
    assert not {w: h for w, h in twice.items() if len(h) > 1 and not w.startswith("begär ")}
    # rummets egna ord (KM4, markeringen) når aldrig båten: ingen station får heta så
    for word in ("be om tid", "tid ja", "tid nej"):
        assert not any(s.regex.fullmatch(word) for s in specs), word


# ---------------------------------------------------------------------- stridslarmet och rådens ordning (SL1)
def test_the_alert_is_a_report_and_never_holds_an_advice_back():
    """Beredskapen är en lugn rapport (rang 1), stridslarmet ett larm (2), inget av dem ett råd med nivå (`sim/advice.py`)."""
    from sim import phrases
    from sim.reports import Report
    from sim.stations.starpom import alarm_level
    text = {k: phrases.PHRASES[k]({"why": "sub", "designation": "S-1"}) for k in ("off.ready", "off.battle_stations")}
    ready = Report(0, "Vakthavande", "off.ready", role="officer", text=text["off.ready"])
    battle = Report(0, "Vakthavande", "off.battle_stations", role="officer", text=text["off.battle_stations"], alarm=True)
    assert (phrases.speech_rank(ready), phrases.speech_rank(battle)) == (1, 2)
    assert alarm_level("off.ready") == "question" and alarm_level("off.battle_stations") == "danger"


# ---------------------------------------------------------------------- medbåtarna och kamraterna (M10.2 + KM1)
def _staff_sea(key="norska", staff=(1,)):
    """Båt 0 och 2 är spelarnas, 1 är en medbåt; alla har hört om varandra."""
    from test_medbatar import _sea
    sea, games, th, bots = _sea(key, seed=4, staff=staff)
    th._friend_boats(sea.world)
    for b in sea.world.all_boats:
        a = th.assignment(b)
        a.queue.clear()
        a.boats_told = [x.id for x in sea.world.all_boats if x is not b]
    return sea, games, th, bots


def _hear(th, w, game):
    from sim.stations.radio import RadioStation
    out = th.deliver(w, game.boat)
    for m in out:
        game.station(RadioStation).relayed(m)
    return " ".join(m.text for m in out)


def test_a_staff_boat_is_never_news_and_never_in_the_final_report():
    from sim.kamrater import SILENT_S, SUNK, TASK
    from sim.ownship import boat_name
    from test_kamrater import _report, _sink
    sea, games, th, _ = _staff_sea()
    w, (me, bot, other) = sea.world, [g.boat for g in games]
    ships = [v for v in w.enemy_ships if v.kind == "destroyer"][:2]
    for b, ship in zip((bot, other), ships):
        _sink(w, b, ship)
    th._note_deeds(w)
    for b in (bot, other):
        th._solved(w, b.id, "sänkt", since=w.time)
    w.time += 60
    for b in (bot, other):
        _report(w, b)
    th._note_deeds(w)
    assert {(d.boat_id, d.what) for d in th.deeds} == {(other.id, SUNK), (other.id, TASK)}
    w.end("lost", cause="krossad på djupet", boat=bot.id)
    assert th.unheard_boats(w) == []
    w.time += SILENT_S + 60
    th._note_deeds(w)
    assert len(th.deeds) == 2 and th.silent == [] and not th.unreported and not th.unsaid
    assert [r["boat"] for r in th.contributions(w)] == [boat_name(other.id), boat_name(me.id)]


def test_a_lost_staff_boat_whose_name_a_captain_took_over_is_not_called_silent():
    """Platsen får en spelares båt med samma namn innan staben märkt tystnaden: hon är här, och står kvar bland våra."""
    from sim.campaign import StaffBoats
    from sim.ownship import boat_name
    sea, games, th, _ = _staff_sea()
    w, bot, a = sea.world, games[1].boat, th.assignment(games[0].boat)
    w.end("lost", cause="krossad på djupet", boat=bot.id)
    a.queue = [StaffBoats(silent=(bot.id,))]
    real = th._friend_boats
    th._friend_boats = lambda world: [*real(world), f"{bot.id}-2"]
    games[0].knowledge.friendly_boats = [boat_name(bot.id)]
    assert "SVARAT" not in _hear(th, w, games[0]) and games[0].knowledge.friendly_boats == [boat_name(bot.id)]
    del th._friend_boats
    a.queue = [StaffBoats(silent=(bot.id,))]
    assert "HAR INTE SVARAT" in _hear(th, w, games[0]) and games[0].knowledge.friendly_boats == []


def test_a_staff_boat_with_a_lost_captains_name_takes_it_off_the_map_and_he_is_not_called_silent_later():
    from sim.campaign import StaffBoats
    from sim.kamrater import SILENT_S
    from sim.medbatar import mark
    from sim.ownship import boat_name
    sea, games, th, _ = _staff_sea()
    w, lost, me = sea.world, games[2].boat, games[0]
    name, a = boat_name(lost.id), th.assignment(me.boat)
    a.comrades = {name: [th.adef.key, None]}
    me.knowledge.fleet.here(0, name, True)
    w.end("lost", cause="krossad på djupet", boat=lost.id)
    heir = f"{lost.id}-2"
    mark(w, heir)
    th.entered.append(heir)
    a.queue = [StaffBoats(here=(games[1].boat.id,))]
    assert _hear(th, w, me) and name in me.knowledge.fleet.boats            # en annan medbåt rör det inte
    from sim.events import FriendlyBoatReported
    me.bus.publish(FriendlyBoatReported(me.now, name, True, staff=True))
    assert name not in me.knowledge.fleet.boats and name in me.knowledge.friendly_boats
    a.queue = [StaffBoats(here=(heir,))]
    assert name not in th._comrades_told(a)
    w.time += SILENT_S + 60
    th._note_deeds(w)
    assert [d.boat for d in th.deeds] == [name]
    assert th._deeds_message(w, me.boat, a) is None                         # det lät som om medbåten tystnat
    assert {r["boat"]: r["text"] for r in th.contributions(w)}[name] == "kom inte hem"      # slutrapporten vet


def test_facit_says_that_a_staff_boat_is_under_staff_command():
    from sim import facit
    sea, games, _, _ = _staff_sea()
    assert facit._who(sea.world, games[1].boat)["namn"].endswith("(under stabens befäl)")
    assert "stabens" not in facit._who(sea.world, games[2].boat)["namn"]


# ---------------------------------------------------------------------- medbåtarna och tiden (KM4), 30 nm (SF1), larmet (SL1)
def test_staff_boats_never_slow_the_sea_or_answer_for_it():
    from sim.taktfragan import Tempo
    room = SimpleNamespace(world_cap=None, shared_cap=10, in_sea=4, staff_n=3)
    tempo = Tempo.__new__(Tempo)
    tempo.room = room
    assert tempo._cap() is None                             # ensam kapten med tre medbåtar: inget delat tak
    room.in_sea = 5
    assert tempo._cap() == (10, "delat")


def test_a_staff_boat_goes_in_beside_the_players_and_a_new_boat_far_from_her_end():
    import math

    from test_medbatar import _sea
    from sim import medbatar
    sea, games, th, _ = _sea("karibien", seed=3, boats=3, staff=())
    w = sea.world
    sea.rest(1)
    sea.rest(2)
    s = games[1].boat.state
    here = (s.x, s.y)
    w.mission["avoid"] = {games[1].boat.id: [*here]}
    sea.wake(1, fresh=True)                                 # spelarens nya båt: långt därifrån
    assert math.hypot(games[1].boat.state.x - here[0], games[1].boat.state.y - here[1]) >= 30.0
    medbatar.board(games[2], 2, 7)                          # medbåten bredvid en spelare, inget att undvika
    me, bot = games[0].boat.state, games[2].boat.state
    assert w.mission["avoid"] == {} and math.hypot(me.x - bot.x, me.y - bot.y) > 5.0


def test_no_alert_for_a_boat_under_staff_command():
    from test_stridslarm import SUB, Sea
    from sim.events import FriendlyBoatReported, PositionReported
    for told in (False, True):
        sea = Sea()
        sea.place("S-1", SUB, 3.0, 0.0)
        if told:
            ex, ey = sea.g.own_position_estimate()
            sea.g.bus.publish(FriendlyBoatReported(sea.g.now, "B-59", True, staff=True))
            sea.g.bus.publish(PositionReported(sea.g.now, "B-59", ex, ey + 3.0, 1.0, sea.g.now))
        assert sea.run().steps == ([] if told else [("beredskap", "sub")])


# ---------------------------------------------------------------------- medbåtarna och servern (M10.2 + SF1 + IN1)
def test_a_lost_staff_boat_gives_nobody_a_notice_and_takes_no_place(tmp_path):
    """Ingen ägare: varken facit i menyn, ett stängt hav eller 30 nm åt någon, och havet har plats åt stabens val."""
    from test_medbatar import _area, _fill
    a = _area(tmp_path)
    me, gone = new_key(), new_key()
    a.enter(1, me)
    a.enter(2, gone)
    lost, his = a.conns[2].n, a.room.games[a.conns[2].n].scenario.boat_name
    a.leave(2, grace=False)
    w = a.room.games[0].world
    w.end("lost", cause="krossad på djupet", boat=a.room.games[lost].boat.id)
    frames = [f for i in range(30) for f in a.frame(0.1 * (i + 1))]
    assert [json.loads(t)["spelare"] for _, k, t in frames if k in "nt"] == [owner(gone)] * 2       # hans slut, och beskedet
    told = dict(a.taken)
    _fill(a)
    n = a.crew.live()[-1]
    w.end("lost", cause="krossad på djupet", boat=a.room.games[n].boat.id)
    frames = [f for i in range(30, 60) for f in a.frame(0.1 * (i + 1))]
    assert not [f for f in frames if f[1] in "nt"] and a.taken == told
    s = a.summary()
    assert s["plats_fran"] == 0 and s["tysta"] == [his] and owner(gone) not in s["owners"]
    assert a.crew.live() and all(a.owners[n] is None for n in a.crew.live())


def test_the_agreement_calls_the_staff_boats_home_and_no_new_ones_go_out(tmp_path):
    """E3 + M10.2: krisen är löst, och staben skickar inte ut någon mer."""
    from test_medbatar import _area, _fill
    a = _area(tmp_path)
    a.enter(1, new_key())
    _fill(a)
    assert a.crew.wanted() == 3
    a.room.games[0].scenario.theatre.stand_down(a.room.games[0].world)
    assert a.crew.wanted() == 0
    a.crew.next_poll = 0
    for _ in range(3):
        a.crew.next_poll = 0
        a.crew.poll()
    assert all(a.crew._going_home(n) for n in a.crew.live())


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_counts_captains_and_not_its_own_boats(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    with contextlib.ExitStack() as st:
        _in(st, addr, new_key(), "norska")
        p = srv.areas.open["norska"]
        monkeypatch.setattr(p, "staff", 3)
        s = srv.areas.status()
        row = next(r for r in s["omraden"] if r["nyckel"] == "norska")
        assert (row["kaptener"], row["medbatar"], s["kaptener"]) == (1, 3, 1)
        offered = next(o for o in s["staben"]["van"] if o["hav"] == "norska")
        assert offered["grupp"] == s["staben"]["van"][0]["grupp"] and "En kapten är där" in offered["skal"]
        assert "medb" not in json.dumps(s["staben"])


# ---------------------------------------------------------------------- samma nyckel två gånger i samma fil
def test_no_key_field_or_method_is_written_twice():
    """En hopslagning kan ge samma nyckel i sparfilen, samma fält eller samma metod två gånger: den sista vinner tyst."""
    import ast
    bad = []
    for path in [*(ROOT / "sim").rglob("*.py"), *(ROOT / "server").glob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Dict):
                names = [k.value for k in node.keys if isinstance(k, ast.Constant)]
            elif isinstance(node, (ast.ClassDef, ast.Module)):
                names = [x.name for x in node.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))
                         and not x.decorator_list] + [x.target.id for x in node.body if isinstance(x, ast.AnnAssign)
                                                      and isinstance(x.target, ast.Name) and x.value is not None]
            else:
                continue
            bad += [f"{path.relative_to(ROOT)}:{node.lineno if hasattr(node, 'lineno') else 0} {n}"
                    for n in {n for n in names if names.count(n) > 1}]
    assert bad == []


# ---------------------------------------------------------------------- medbåtarnas platser, inträdet och slutet (M10.2 + IN1 + SF1)
def test_a_promised_free_place_is_never_a_staff_boats(tmp_path):
    """Åtta frånvarande kaptener och en medbåt på en egen plats: staben lovade en ledig plats, och hennes är ingen."""
    import time

    from server.omrade import AREA_FULL, BOATS
    from test_medbatar import _area
    a = _area(tmp_path)
    for c in range(BOATS):
        a.enter(c, new_key())
    for c in range(BOATS):
        a.leave(c)
        a.seen[c] = time.time() - 30 * 3600
        a.room.rest(c)
    n = a.crew.put_in()
    for over in (False, True):
        if over:
            a.crew.take_out(n, "prov")
        assert a.enter(50, new_key(), staff={"skal": "x", "ledig": True})[-1] == (50, "e", AREA_FULL) and not a.taken
    a.enter(51, new_key(), staff={"skal": "x", "ledig": False})
    assert a.conns[51].n < BOATS and len(a.taken) == 1


@pytest.mark.slow
def test_an_unread_end_survives_the_rebuilt_sea_with_staff_boats(tmp_path):
    """Medbåtarnas platser har ingen ägare: när havet byggs om får bara kaptenen ett besked, och havet har hans åtta platser igen."""
    from server.omrade import BOATS
    from test_nybat import _frames, _lose
    from test_varldsdatum import World2, _away
    w = World2(tmp_path)
    a, me = w.open("karibien"), new_key()
    a.acks.add(1)
    a.enter(1, me)
    n = a.crew.put_in()
    _lose(a, a.conns[1].n)
    a.crew.take_out(n, "prov")                                      # … och medbåtens slut är inget någon ska läsa
    _frames(a)
    a.conns.clear()
    a.room.release(a.room.seats[a.owners.index(owner(me))])
    _away(a, 9)
    assert a.summary()["slut_olast"] == [owner(me)]
    w.reach(60 * 3600)
    b = w.open("karibien", seed=9)
    (post,) = b.taken.values()
    assert b.rebuilt and post["spelare"] == owner(me) and len(b.owners) == len(b.room.games) == BOATS


# ---------------------------------------------------------------------- spaningens råd och starpom i befälet (spaningen + H1)
def test_the_first_officer_gives_the_speed_after_the_bottom():
    """Kaptenen är i hytten och båten har lättat utan fart: starpom säger ja till navigatörens råd, och ingen ringer."""
    from test_spaning import _lifted
    g, _ = _lifted("djup 60")
    g.command("gå hytten")
    for _ in range(90):
        g.tick()
    assert g.boat.state.ordered_speed == 4 and g.status().command == "starpom" and g.status().phone != "ring"


@pytest.mark.parametrize("escort", [{}, {"escort": "S-2", "escort_range": 4.0}, {"escort": "S-2", "escort_range": 5.1, "escort_q": 0},
                                    {"escort": "S-2", "escort_lost": 8}])
def test_the_first_officer_quotes_the_scouting_advice_with_its_risk(escort):
    """Rådet citeras i telefonen utan sin order: risken ska stå kvar i citatet (jämför felet med den felstavade ordern)."""
    from sim.stations.starpom import suggestion_why
    report = {"now": False, "designation": "S-1", "age": 12}
    for kind, data in (("off.suggest.convoy_up", {"scout": True}), ("radio.suggest.task_report", report), ("nav.suggest.way", {"speed": 4})):
        said = suggestion_why({"type": kind, "data": {**data, **escort}})
        assert said and (kind == "nav.suggest.way" or ("S-2" in said) == bool(escort))
