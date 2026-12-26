"""Bjud in en kamrat (BK1, `server/inbjudan.py`): koden, platsen som hålls, var kamraten går in, och hela vägen till ett par."""
import contextlib
import json
import threading
import time

import pytest
from test_byt_hav import _answer, _put_boat, _ws
from test_intradet import _in, _many  # noqa: F401  (fixturen)
from test_omraden import ORIGIN, _until, lobby  # noqa: F401  (fixturen)
from test_overfarter import _bag
from test_staben_valjer import real  # noqa: F401  (fixturen)
from test_spela_upp import _Clock as _SeaClock, _cmd, _Reports, _tool
from test_uppdrag import _sea
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect as ws_connect

from server import granser, inbjudan, intradet, omrade
from server.granser import TOO_MANY_CODES, Guard
from server.inbjudan import CODE_LEN, CODE_S, HOLD_S, MEET_S, NO_CODE, WORD_S, Invitations, Meeting, tidy
from server.lobby import CODE_CHARS, LobbyError
from server.omrade import BOATS, Area, AreaProcess, area_path
from server.spelare import new_key, owner
from sim.entry import AVOID_NM, BESIDE_NM, RETURN_CLEAR_NM, in_water
from sim.geo import distance
from sim.paret import ALREADY, COMRADE_WORDS, ENDED, LATE, MAY, MAY_NOT, REFUSALS, WAITING, _comrade_text

HAVEN = ("karibien", "clyde", "nord3", "norska")


class _Clock:
    t = 1_000_000.0

    def __call__(self):
        return self.t


# ---------------------------------------------------------------------- koden
def test_the_code_is_random_and_easy_to_read():
    inv = Invitations(_Clock())
    codes = [inv.create(f"h{i}", "B-59")[0] for i in range(200)]
    assert len(set(codes)) == 200 and all(len(c) == CODE_LEN and set(c) <= set(CODE_CHARS) for c in codes)
    assert tidy(" acd-efh\n") == "ACDEFH" and tidy(None) == "NONE" and tidy({"a": 1}) and len(tidy("A" * 999)) == 40


def test_one_code_each_for_half_an_hour():
    clock = _Clock()
    inv = Invitations(clock)
    old, _ = inv.create("h", "B-59")
    code, _ = inv.create("h", "B-59")
    assert inv.find(old) is None and inv.of("h")[0] == code
    clock.t += CODE_S - 1
    assert inv.find(code) is not None
    clock.t += 1
    assert inv.find(code) is None and not inv.codes                     # glömd, inte bara ogiltig
    code, _ = inv.create("h", "B-59")
    assert inv.withdraw("h") and inv.find(code) is None and not inv.withdraw("h")


def test_the_seat_is_held_for_ten_minutes_and_then_they_wait_for_each_other():
    clock = _Clock()
    inv = Invitations(clock)
    m = inv.meetings["g"] = Meeting("h", "g", "clyde", "B-59", True, clock.t + MEET_S, clock.t + HOLD_S)
    assert set(inv.seats()) == set(inv.seats("clyde")) == {"g"} and not inv.seats("norska") and inv.awaited("h") is m
    clock.t += HOLD_S
    assert not inv.seats() and inv.meeting("g") is None                 # han kom aldrig
    m = inv.meetings["g"] = Meeting("h", "g", "clyde", "B-59", True, clock.t + MEET_S, clock.t + HOLD_S)
    inv.seated(m)
    clock.t += MEET_S - WORD_S - 1
    assert inv.meeting("g") is m and not inv.seats()
    clock.t += 1
    assert inv.meeting("g") is None and m.over and inv.awaited("h") is None                 # den sista stunden: han ska få veta det
    clock.t += WORD_S
    inv.tend()
    assert not inv.meetings                                                                 # glömt, allt som allt sex timmar


def test_a_withdrawn_invitation_lets_the_seat_go():
    clock, gone = _Clock(), []
    inv = Invitations(clock)
    inv.release = lambda *a: gone.append(a)
    m = inv.meetings["g"] = Meeting("h", "g", "clyde", "B-59", True, clock.t + MEET_S, clock.t + HOLD_S)
    assert inv.withdraw("h") and gone == [("clyde", "g")] and not inv.seats() and inv.unsaid("g") is m and not inv.withdraw("h")
    code, i = inv.create("h", "B-59")
    i.taker, i.sea = "k", "norska"                                                          # någon löser in den medan den dras tillbaka
    assert set(inv.seats("norska")) == {"k"} and inv.of("h")[0] == code
    assert inv.withdraw("h") and not inv.codes and not inv.seats()
    assert inv.mark("ACDEFH") == inv.mark("ACDEFH") != Invitations().mark("ACDEFH")         # saltat, ett nytt salt per start


def test_wrong_codes_are_counted_per_address_and_forgotten():
    clock = _Clock()
    g = Guard(b"x" * 32, clock)
    for _ in range(granser.WRONG_CODES_PER_HOUR):
        g.guesses("a")
        g.guessed("a")
    with pytest.raises(LobbyError, match=TOO_MANY_CODES):
        g.guesses("a")
    g.guesses("b")
    assert g.size() > 0
    clock.t += 3600.0
    g.guesses("a")
    clock.t += granser.LOG_EVERY_S
    g.tend()
    assert g.size() == 0


# ---------------------------------------------------------------------- var kamraten går in
def _beside(key: str, seed: int, avoid=None):
    """Kamraten går in en kvart efter den som bjöd in; (världen, avståndet, hans läge)."""
    sea, games, th = _sea(key, seed=seed)
    for _ in range(900):
        sea.step()
    w = sea.world
    w.mission["beside"] = {games[1].boat.id: games[0].boat.id}
    if avoid is not None:
        w.mission["avoid"] = {games[1].boat.id: avoid}
    sea.wake(1, fresh=True)
    a, b = games[0].boat.state, games[1].boat.state
    assert not w.mission["beside"] and not w.mission.get("avoid")
    return w, distance(a.x, a.y, b.x, b.y), b, th.adef


@pytest.mark.slow
@pytest.mark.parametrize("key", HAVEN)
def test_the_comrade_enters_beside_the_one_who_invited_him(key):
    """Aldrig närmare än 8 sjömil, helst högst 15, och kraven mot fienden och djupet håller alltid."""
    far = []
    for seed in range(1, 9):
        w, off, b, adef = _beside(key, seed)
        far.append(off)
        assert off >= BESIDE_NM[0] - 0.01 and in_water(w, b.x, b.y), (seed, off)
        assert all(distance(b.x, b.y, v.state.x, v.state.y) >= (RETURN_CLEAR_NM if v.kind == "submarine" else adef.start_clear_nm)
                   for v in w.enemy_ships if not v.sunk), seed
    assert sorted(far)[len(far) // 2] <= BESIDE_NM[1] and max(far) <= BESIDE_NM[1] + 8.0, far


@pytest.mark.slow
def test_the_place_of_his_lost_boat_goes_before_nearness():
    for seed in range(1, 5):
        sea, games, _ = _sea("karibien", seed=seed)
        s = games[0].boat.state
        w, off, b, _ = _beside("karibien", seed, avoid=[s.x, s.y])
        assert distance(b.x, b.y, s.x, s.y) >= AVOID_NM and off <= AVOID_NM + 12.0


def test_without_the_host_in_the_sea_the_staff_places_him_as_usual():
    sea, games, _ = _sea("karibien")
    sea.world.mission["beside"] = {games[1].boat.id: "finns inte"}
    sea.wake(1, fresh=True)
    assert games[1].boat in sea.world.boats


# ---------------------------------------------------------------------- havet (utan process)
def _area(root, key="karibien", seed=5) -> Area:
    return Area(key, area_path(root, key), seed=seed, now=0.0)


def test_a_held_seat_is_nobody_elses(tmp_path, monkeypatch):
    a, guest = _area(tmp_path), new_key()
    for c in range(BOATS - 1):
        a.enter(c, new_key())
    assert a.company("ingen")["plats"] and a.hold(owner(guest), 600.0)
    assert not a.company("ingen")["plats"] and not a.hold(owner(new_key()), 600.0)          # den sista
    assert a.company("ingen", owner(guest))["plats"]                                        # hans egen räknas åt honom
    assert a.place_from() == 0.0 and "held" not in json.dumps(a.summary())                  # lägesfilen: inget om att den hålls (lobbyn räknar)
    a.release(owner(guest))
    assert a.company("ingen")["plats"] and a.hold(owner(guest), 600.0)
    assert a.enter(50, new_key())[-1] == (50, "e", omrade.AREA_FULL) and a._arrive({"name": "B-1"}) is None
    assert owner(guest) not in json.dumps(a.to_state())          # bara i minnet
    assert _hello(a.enter(51, guest))["new_boat"] and not a.held
    b = _area(tmp_path / "b")
    b.hold(owner(guest), 600.0)
    for c in range(BOATS - 1):
        assert _hello(b.enter(c, new_key()))["new_boat"]
    now = time.time()
    monkeypatch.setattr(omrade.time, "time", lambda: now + 601.0)
    assert _hello(b.enter(52, new_key()))["new_boat"]                                       # han kom aldrig


def test_the_comrade_reads_only_the_log_of_his_own_boat(tmp_path):
    """Båda i samma hav, bredvid varandra (LB3): loggen efter en omladdad sida och patrullen dag för dag är båtens egna."""
    a, host, guest = _area(tmp_path), new_key(), new_key()
    a.enter(1, host)
    a.enter(2, guest, host=owner(host))
    a.pair(owner(host), owner(guest), True)
    seats = [a.conns[1], a.conns[2]]
    seats[1].speak("en")
    games = [a.room.games[s.n] for s in seats]
    for g, course in zip(games, ("123", "234")):
        g.command(f"kurs {course}")
    for _ in range(30):
        a.room.step(1.0)
    said = []
    for seat, g in zip(seats, games):
        seat.push()
        seat.connect()                                  # sidan laddas om
        views = json.loads(seat.push())["push"]["views"]
        g.world.boat_outcomes[g.boat.id] = {"outcome": "quit", "t": g.now}
        a.room.step(1.0)
        ended = next(e["f"] for e in json.loads(seat.push())["push"]["ev"] if e["__c"].endswith(":GameEnded"))
        said.append((json.dumps(views["log"]), json.dumps(ended["summary"]["days"])))
    for mine, other, texts in (("123", "234", said[0]), ("234", "123", said[1])):
        assert all(f" {mine}" in t and f" {other}" not in t for t in texts), texts
    assert "Jest, course 234" in said[1][1] and "Jest, kurs 123" in said[0][1]


def _hello(out) -> dict:
    return json.loads(next(t for _, k, t in out if k == "o" and "hello" in t))["hello"]


def test_they_enter_beside_each_other_and_become_a_pair(tmp_path):
    a, host, guest = _area(tmp_path), new_key(), new_key()
    a.enter(1, host)
    assert a.pair(owner(host), owner(guest), True) == "inte inne"
    a.enter(2, guest, host=owner(host))
    n, m = a.conns[1].n, a.conns[2].n
    s, t = a.room.games[n].boat.state, a.room.games[m].boat.state
    assert BESIDE_NM[0] - 0.01 <= distance(s.x, s.y, t.x, t.y) <= BESIDE_NM[1] + 8.0
    assert a.pair(owner(host), owner(guest), True) is None
    c = a.room.games[0].scenario.theatre.companies[0]
    assert c.state == WAITING and c.boats == [a.room.games[n].boat.id, a.room.games[m].boat.id] and c.new == c.boats[1:]
    assert a.company(owner(host))["par"] == a.room.games[m].scenario.boat_name
    assert a.pair(owner(host), owner(guest), True) is None                                   # samma två: lobbyn fick aldrig svaret
    a.enter(3, third := new_key())
    assert a.pair(owner(host), owner(third), True) == "redan i ett par"
    kinds = [r[3:] for r in a.room.journal if r[3] in ("bredvid", "par")]
    assert kinds == [["bredvid", n], ["par", [n, True]]]                                    # ett nej står inte i journalen
    assert owner(host) not in json.dumps(a.room.journal)


@pytest.mark.slow
def test_the_replay_puts_them_together_too(tmp_path):
    """Kalibreringens uppspelning: samma plats, samma par, samma rapporter."""
    a, host, guest, clock = _area(tmp_path), new_key(), new_key(), _SeaClock()
    a.enter(1, host)
    clock.run(a, 60)
    a.message(1, _cmd("fel här börjar det"))
    live = _Reports(a.room)
    a.enter(2, guest, host=owner(host))
    a.pair(owner(host), owner(guest), True)
    clock.run(a, 60)
    a.comrade_word(owner(guest), LATE, "B-98", "karibien")
    a.ask_area(owner(guest), "clyde", "B-98")
    clock.run(a, 400)
    a.save()
    assert {"bredvid", "par", "begaran", "kamrat"} <= {r[3] for r in a.room.journal}
    lines: list[str] = []
    rp = _tool().main([str(a.path), "--fel", "1", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), lines
    got: dict[str, list] = {}
    for _, t, rep, bid in rp.reports:
        got.setdefault(bid, []).append((t, rep.type, rep.data))
    assert live.got and all(got[bid] == live.got[bid] for bid in live.got)


@pytest.mark.parametrize("key, to", [("norska", "clyde"), ("nord3", "norska")])
def test_the_order_to_the_hosts_sea_comes_at_once(tmp_path, key, to):
    """Som om han begärt det själv, men på långvåg: vid sambandstiden kom den efter en kvart vid skärmen, under isen (BK3)."""
    a, guest = _area(tmp_path, key), new_key()
    a.enter(1, guest)
    g = a.room.games[a.conns[1].n]
    th = g.scenario.theatre
    assert a.ask_area(owner(guest), to, "B-98") == MAY and a.ask_area(owner(new_key()), to) is None
    for _ in range(120):
        g.sea.step()
    order = th.assignment(g.boat)
    assert order.transfer == to and order.requested
    texts = [t.text for t in g.knowledge.telegrams]
    assert g.knowledge.transfer == to and any("B-98 VÄNTAR PÅ ER" in t for t in texts) and any("ER BEGÄRAN BEVILJAS" in t for t in texts), texts


@pytest.mark.parametrize("how, answer", [("hemkallad", MAY_NOT), ("annat håll", MAY_NOT), ("redan dit", ALREADY), ("redan dit, längre bort", ALREADY)])
def test_the_staff_never_says_two_things_about_the_voyage(tmp_path, how, answer):
    """Förut: "B-98 VÄNTAR PÅ ER" och "NYTT OMRÅDE AVSLÅS" i samma andetag."""
    a, guest = _area(tmp_path, "norska"), new_key()
    a.enter(1, guest)
    g = a.room.games[a.conns[1].n]
    th = g.scenario.theatre
    order = th.assignment(g.boat)
    if how == "hemkallad":
        order.recall_queued = True
        order.queue.append("recall")
    else:
        th._transfer(order, *{"annat håll": ("nord3", "nord3"), "redan dit": ("clyde", "clyde"), "redan dit, längre bort": ("clyde", "karibien")}[how])
    to = "karibien" if how == "redan dit, längre bort" else "clyde"
    assert a.ask_area(owner(guest), to, "B-98") == answer
    for _ in range(120):
        g.sea.step()
    texts = [t.text for t in g.knowledge.telegrams]
    assert any("VÄNTAR PÅ ER" in t for t in texts) is (answer == ALREADY) and not any("AVSLÅS" in t for t in texts), texts
    assert answer != ALREADY or g.knowledge.transfer == "clyde", texts                      # ordern låg osänd i kön: den skyndas på


@pytest.mark.parametrize("seed", [5, 6])
def test_a_voyage_the_staff_chose_goes_on_at_once_for_a_comrade(tmp_path, seed):
    """På genomresa som staben gav, och ordern vidare är inte ens skriven när han säger ja: den kommer genast, och passen räknas som förut."""
    a, guest = _area(tmp_path, "norska", seed), new_key()
    a.enter(1, guest, crossing={"id": "x", "bag": _bag("nord3", "norska", "B-34", bound="clyde", requested=False)})
    g = a.room.games[a.conns[1].n]
    order = g.scenario.theatre.assignment(g.boat)
    assert order.transfer is None and a.ask_area(owner(guest), "clyde", "B-98") == ALREADY
    for _ in range(240):
        g.sea.step()
    texts = [t.text for t in g.knowledge.telegrams]
    assert g.knowledge.transfer == "clyde" and any("VÄNTAR PÅ ER" in t for t in texts) and not order.requested, texts


def test_an_order_already_heard_is_not_sent_again(tmp_path):
    a, guest = _area(tmp_path, "norska"), new_key()
    a.enter(1, guest)
    g = a.room.games[a.conns[1].n]
    order = g.scenario.theatre.assignment(g.boat)
    g.scenario.theatre._transfer(order, "clyde", "clyde")
    order.queue.clear()                                                                     # sänd
    assert a.ask_area(owner(guest), "clyde", "B-98") == ALREADY and not order.hurry and not order.asked_now


def test_the_staff_tells_the_comrade_about_the_one_who_invited_him(tmp_path):
    a, host, guest = _area(tmp_path), new_key(), new_key()
    a.enter(1, guest)
    g = a.room.games[a.conns[1].n]
    th = g.scenario.theatre
    texts = lambda: [getattr(i, "text", "") for i in th.assignment(g.boat).queue]       # noqa: E731
    assert a.comrade_word(owner(guest), LATE, "B-98", "karibien") and not a.comrade_word(owner(host), LATE, "B-98", "karibien")
    late = _comrade_text(LATE, "B-98")
    assert late in texts()
    a.comrade_word(owner(guest), ENDED, "B-98", "karibien")
    assert late not in texts() and _comrade_text(ENDED, "B-98") in texts()               # det gamla ordet sänds inte
    assert _comrade_text(ENDED, "B-98") in [m.text for m in th.urgent(g.world, g.boat)]  # genast på långvåg
    b = _area(tmp_path / "b")
    b.enter(1, host)
    b.enter(2, guest)
    x = b.room.games[b.conns[2].n]
    b.comrade_word(owner(guest), LATE, b.room.games[b.conns[1].n].scenario.boat_name, "karibien")
    assert any("INTE KLAR" in getattr(i, "text", "") for i in th.assignment(g.boat).queue + x.scenario.theatre.assignment(x.boat).queue)
    b.pair(owner(host), owner(guest), True)
    assert not any("INTE KLAR" in getattr(i, "text", "") for i in x.scenario.theatre.assignment(x.boat).queue)


# ---------------------------------------------------------------------- genom lobbyn
def _ask(addr, what: str, key: str | None = None, **more) -> dict:
    with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5) as ws:
        ws.send(json.dumps({"op": "inbjudan", "gor": what, **({"player": key} if key else {}), **more}))
        got = json.loads(ws.recv(timeout=60))
        with contextlib.suppress(ConnectionClosed):
            ws.recv(timeout=5)
            raise AssertionError("ett svar, sedan stängt")
        return got


def _pump(*socks) -> None:
    for ws in socks:
        with contextlib.suppress(TimeoutError):
            while True:
                ws.recv(timeout=0.01)


@pytest.mark.slow
def test_from_the_code_to_the_pair(real, capfd):  # noqa: F811
    addr, srv, root = real
    host, guest, other = new_key(), new_key(), new_key()
    assert _ask(addr, "skapa", host)["skal"] == "ingen_bat"
    with contextlib.ExitStack() as st:
        a = _ws(st, addr, "staben", host)
        h = _answer(a)["hello"]
        inv = _ask(addr, "skapa", host)["inbjudan"]
        assert (inv["bat"], inv["omrade"]) == (h["name"], h["area"]) and 0 < inv["till"] - time.time() <= CODE_S
        assert _ask(addr, "skapa", host)["inbjudan"]["kod"] == inv["kod"]                   # samma kod igen
        code = inv["kod"]
        assert _ask(addr, "visa", kod=code.lower())["kamrat"] == {"bat": h["name"], "omrade": h["area"], "ombord": True, "lage": "ny"}      # också utan nyckel
        assert _ask(addr, "visa", host, kod=code)["skal"] == "egen"
        assert _ask(addr, "losa", kod=code)["error"].startswith("ingen spelarnyckel")
        assert _ask(addr, "visa", guest, kod=code)["kamrat"]["lage"] == "ny"
        got = _ask(addr, "losa", guest, kod=code)["kamrat"]
        assert got["omrade"] == h["area"] and 0 < got["till"] - time.time() <= HOLD_S
        assert _ask(addr, "visa", other, kod=code)["error"] == NO_CODE                       # en person
        assert _ask(addr, "losa", guest, kod=code)["kamrat"] == got == _ask(addr, "visa", guest, kod=code)["kamrat"]       # omladdad sida
        assert _ask(addr, "skapa", host)["vantar"]["omrade"] == h["area"] and srv.areas.boats() == 2      # platsen räknas
        b = _ws(st, addr, "staben", guest)
        g = _answer(b)["hello"]
        assert g["area"] == h["area"] and g["new_boat"] and "bytt" not in g
        assert " ".join(g["secret_order"].split()).count(f"KAPTENEN PÅ {h['name'].upper()} HAR BJUDIT IN ER")
        assert _until(lambda: _pump(a, b) or not srv.invites.meetings, timeout=30)
        assert srv.areas.boats() == 2 and not srv.invites.codes
        assert _ask(addr, "lage", host) == {"par": g["name"]}
        par = _ask(addr, "skapa", host)
        assert par["skal"] == "par" and g["name"] in par["error"]
    assert _until(lambda: not srv.areas.open, timeout=60)
    for f in root.rglob("*"):                               # inget på disk och inget i loggen
        if f.is_file():
            data = f.read_bytes()
            assert code.encode() not in data and b"inbjudan" not in data, f
    said = capfd.readouterr()
    assert code not in said.out + said.err


@pytest.mark.slow
def test_the_edges_of_a_code(real, monkeypatch):  # noqa: F811
    addr, srv, _ = real
    host, guest = new_key(), new_key()
    sea = "karibien"
    _put_boat(srv.root, sea, host)
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]                 # från menyn, med havet stängt
    assert _ask(addr, "dra", host) == {"dragen": True} and _ask(addr, "dra", host) == {"dragen": False}
    assert _ask(addr, "visa", guest, kod=code)["error"] == NO_CODE
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    srv.invites.codes[code].until = time.time() - 1
    assert _ask(addr, "losa", guest, kod=code)["error"] == NO_CODE
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    srv.bans.add("spelare", owner(guest), 3600, "", sea)                # omplacerad därifrån
    no = _ask(addr, "visa", guest, kod=code)
    assert no["skal"] == "stangt" and "Karibien" in no["error"]
    late, away = new_key(), new_key()
    with monkeypatch.context() as full:
        full.setattr(type(srv.areas), "max_boats", property(lambda s: 0))
        assert _ask(addr, "visa", late, kod=code)["skal"] == "fullt" and _ask(addr, "losa", late, kod=code)["skal"] == "fullt"
        assert srv.invites.find(code) is not None                           # koden är inte använd
        _ask(addr, "dra", host)
        assert _ask(addr, "skapa", host)["skal"] == "fullt" and not srv.invites.codes           # innan koden ges
        code = _ask(addr, "skapa", host, anda=True)["inbjudan"]["kod"]      # åt en som redan har en båt
    srv.crossings.add({"id": "x", "owner": owner(late), "bag": _bag("norska", "clyde", "B-1")})
    assert _ask(addr, "visa", late, kod=code)["skal"] == "pavag"
    srv.crossings.add({"id": "y", "owner": owner(away), "bag": _bag(sea, "clyde", "B-2")})
    assert _ask(addr, "skapa", away)["skal"] == "pavag"
    srv.bans.add("spelare", owner(host), 3600, "")                      # den som bjöd in är spärrad
    assert _ask(addr, "visa", guest, kod=code)["skal"] == "borta" and not srv.invites.codes
    assert _ask(addr, "skapa", host)["kod"] == "sparrad"


@pytest.mark.slow
def test_a_code_dies_with_the_boat_and_with_the_lobby(real):  # noqa: F811
    addr, srv, root = real
    host = new_key()
    _put_boat(root, "karibien", host)
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    srv.invites.codes[code].boat = "en annan båt"                       # hon slutade, och han har fått en ny
    assert _ask(addr, "visa", kod=code)["skal"] == "borta"
    assert _ask(addr, "visa", kod=code)["error"] == NO_CODE
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    srv.invites = Invitations()                                         # omstart: minnet är tomt
    assert _ask(addr, "visa", kod=code)["error"] == NO_CODE


@pytest.mark.slow
def test_guesses_are_limited_and_nonsense_is_refused(real, monkeypatch):  # noqa: F811
    addr, srv, _ = real
    monkeypatch.setattr(granser, "WRONG_CODES_PER_HOUR", 3)
    for bad in ("AAAAAA", None, {"a": 1}):
        assert _ask(addr, "visa", new_key(), kod=bad)["error"] == NO_CODE
    assert _ask(addr, "visa", new_key(), kod="AAAAAA")["error"] == TOO_MANY_CODES
    for bad in ({"gor": "allt"}, {"gor": ["skapa"]}, {}):
        with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5) as ws:
            ws.send(json.dumps({"op": "inbjudan", "player": new_key(), **bad}))
            assert json.loads(ws.recv(timeout=30))["error"] == "okänt meddelande"


@pytest.mark.slow
def test_two_who_already_have_boats(real):  # noqa: F811
    """I samma hav blir de ett par genast; i ett annat får kamraten säga ja till en order dit, och hans båt byts aldrig ut."""
    addr, srv, root = real
    host, near, far = new_key(), new_key(), new_key()
    names = {k: _put_boat(root, sea, k) for k, sea in ((near, "karibien"), (far, "norska"))}
    with contextlib.ExitStack() as st:
        a = _ws(st, addr, "karibien", host)
        _answer(a)
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        got = _ask(addr, "visa", far, kod=code)["kamrat"]
        assert got["lage"] == "annat" and got["egen"] == {"bat": names[far], "omrade": "norska"}
        assert _ask(addr, "losa", far, kod=code)["error"] == "felaktigt meddelande" and srv.invites.find(code)       # inte utan hans ja
        _ask(addr, "losa", far, kod=code, flytta=True)
        c = _ws(st, addr, "staben", far)
        h = _answer(c)["hello"]
        assert (h["area"], h["name"], h["new_boat"]) == ("norska", names[far], False)
        m = srv.invites.meetings[owner(far)]
        assert _until(lambda: _pump(a, c) or m.asked, timeout=30)
        assert _ask(addr, "dra", host)["dragen"]                                            # hon ångrade sig: kamraten får veta det
        assert _until(lambda: _pump(a, c) or not srv.invites.meetings, timeout=30)
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", near, kod=code)["kamrat"]["lage"] == "samma"
        b = _ws(st, addr, "staben", near)
        h = _answer(b)["hello"]
        assert (h["name"], h["new_boat"]) == (names[near], False)
        assert _until(lambda: _pump(a, b, c) or not srv.invites.meetings, timeout=30)
        assert names[near] in _ask(addr, "skapa", host)["error"]


@pytest.mark.slow
def test_a_recalled_comrade_ends_the_meeting_and_both_are_told(real):  # noqa: F811
    addr, srv, root = real
    host, far = new_key(), new_key()
    a = _area(root, "norska")
    a.enter(1, far)
    g = a.room.games[a.conns[1].n]
    order = g.scenario.theatre.assignment(g.boat)
    order.recall_queued, order.recalled, order.entry = True, True, False
    a.leave(1)
    a.save()
    with contextlib.ExitStack() as st:
        h = _ws(st, addr, "karibien", host)
        _answer(h)
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", far, kod=code, flytta=True)["kamrat"]["lage"] == "annat"
        b = _ws(st, addr, "staben", far)
        _answer(b)
        assert _until(lambda: _pump(h, b) or not srv.invites.meetings, timeout=30)          # han har fått ordet (`ENDED`)
        assert _ask(addr, "lage", host) == {"slut": True} and "inbjudan" in _ask(addr, "skapa", host)


@pytest.mark.slow
def test_after_a_restart_a_new_code_works_all_the_way_there(real):  # noqa: F811
    """Servern startade om medan kamraten var på väg genom ett annat hav: förut gick ingen kod att lösa in förrän han var i det."""
    addr, srv, root = real
    host, guest, other = new_key(), new_key(), new_key()
    _put_boat(root, "clyde", host)
    srv.crossings.add({"id": "x", "owner": owner(guest), "bag": _bag("nord3", "norska", "B-9", bound="clyde", requested=True)})
    srv.crossings.add({"id": "y", "owner": owner(other), "bag": _bag("nord3", "norska", "B-8")})
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    assert _ask(addr, "visa", other, kod=code)["skal"] == "pavag"                           # han ska bara till Norska havet
    assert _ask(addr, "losa", guest, kod=code)["kamrat"]["lage"] == "samma" and srv.invites.meetings[owner(guest)].sea == "clyde"


@pytest.mark.slow
def test_a_comrade_only_passing_through_is_told_so(real):  # noqa: F811
    """På väg till ett hav längre bort: förut "samma hav, ni seglar ihop", och mötet stod kvar i sex timmar."""
    addr, srv, root = real
    host, guest = new_key(), new_key()
    _put_boat(root, "norska", host)
    srv.crossings.add({"id": "x", "owner": owner(guest), "bag": _bag("nord3", "norska", "B-9", bound="clyde", requested=True)})
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    assert _ask(addr, "visa", guest, kod=code)["skal"] == _ask(addr, "losa", guest, kod=code)["skal"] == "pavag"
    assert not srv.invites.meetings and _ask(addr, "skapa", host)["inbjudan"]["kod"] == code      # koden är inte använd


@pytest.mark.slow
def test_a_comrade_ordered_away_ends_the_meeting_in_the_same_sea(real):  # noqa: F811
    """Han är i kaptenens hav men har order därifrån, som aldrig tas tillbaka: båda får veta att det inte blir av."""
    addr, srv, root = real
    host, guest = new_key(), new_key()
    a = _area(root, "norska")
    a.enter(1, host)
    a.enter(2, guest)
    g = a.room.games[a.conns[2].n]
    g.scenario.theatre._transfer(g.scenario.theatre.assignment(g.boat), "clyde", "clyde")
    a.leave(1)
    a.leave(2)
    a.save()
    with contextlib.ExitStack() as st:
        h = _ws(st, addr, "norska", host)
        _answer(h)
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", guest, kod=code)["kamrat"]["lage"] == "samma"
        b = _ws(st, addr, "norska", guest)
        _answer(b)
        assert _until(lambda: _pump(h, b) or not srv.invites.meetings, timeout=30)          # han har fått ordet (`ENDED`)
        assert _ask(addr, "lage", host) == {"slut": True}


@pytest.mark.slow
def test_a_comrade_on_his_way_here_is_paired_when_he_arrives(real):  # noqa: F811
    """Samma hav gäller också den vars båt är på väg dit; de möts när överfarten är slut."""
    addr, srv, root = real
    host, guest = new_key(), new_key()
    _put_boat(root, "norska", host)
    with contextlib.ExitStack() as st:
        a = _ws(st, addr, "norska", host)
        h = _answer(a)["hello"]
        srv.crossings.add({"id": "z", "owner": owner(guest), "bag": _bag("nord3", h["area"], "B-9")})
        srv.crossings.posts["z"]["due"] = srv.crossings.clock() + 1.0
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", guest, kod=code)["kamrat"]["lage"] == "samma"
        b = _ws(st, addr, "staben", guest)
        assert _answer(b)["overfart"]["till"] == h["area"] and _answer(b)["hello"]["name"] == "B-9"
        assert _until(lambda: _pump(a, b) or not srv.invites.meetings, timeout=60)
        assert "B-9" in _ask(addr, "skapa", host)["error"]


@pytest.mark.slow
def test_an_older_client_with_a_held_seat_comes_to_the_right_sea(real):  # noqa: F811
    """En äldre klient vet inget om platsen och ber om ett hav: han kommer ändå dit han är inbjuden. Och menyns läge säger att servern kan."""
    import urllib.request
    addr, srv, root = real
    host, guest = new_key(), new_key()
    _put_boat(root, "norska", host)
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    _ask(addr, "losa", guest, kod=code)
    with contextlib.ExitStack() as st:
        assert _in(st, addr, guest, "clyde")["hello"]["area"] == "norska"
    with urllib.request.urlopen(f"http://{addr}/k114/omraden", timeout=5) as r:
        assert json.loads(r.read())["inbjudan"] is True


# ---------------------------------------------------------------------- granskarnas fynd
@pytest.mark.slow
def test_a_meeting_is_no_free_way_to_guess(real, monkeypatch):  # noqa: F811
    """Den som löst in en egen kod gissar inte fritt: varje fel räknas, och ingen annan kod får hans mötes svar."""
    addr, srv, root = real
    monkeypatch.setattr(granser, "WRONG_CODES_PER_HOUR", 3)
    h1, h2, guest = new_key(), new_key(), new_key()
    _put_boat(root, "karibien", h1)
    _put_boat(root, "norska", h2)
    c1, c2 = (_ask(addr, "skapa", h)["inbjudan"]["kod"] for h in (h1, h2))
    mine = _ask(addr, "losa", guest, kod=c1)["kamrat"]
    for what in ("visa", "losa", "visa"):
        assert _ask(addr, what, guest, kod="ZZZZZZ")["error"] == NO_CODE
        assert _ask(addr, "visa", guest, kod=c1) == {"kamrat": mine} or what == "visa"          # den egna räknas inte
    assert sum(map(len, srv.guard._codes.values())) == 3
    assert _ask(addr, "visa", guest, kod="ZZZZZZ")["error"] == TOO_MANY_CODES
    assert _ask(addr, "visa", guest, kod=c2)["error"] == TOO_MANY_CODES                         # också en som stämmer


@pytest.mark.slow
def test_the_last_seat_is_free_again_when_the_invitation_is_withdrawn(real):  # noqa: F811
    addr, srv, root = real
    host, guest, other = new_key(), new_key(), new_key()
    a = _area(root, "karibien")
    for c, k in enumerate([host] + [new_key() for _ in range(BOATS - 2)]):
        a.enter(c, k)
    for c in range(BOATS - 1):
        a.leave(c)
    a.save()
    with contextlib.ExitStack() as st:
        _answer(_ws(st, addr, "karibien", host))
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", guest, kod=code)["kamrat"]["lage"] == "ny"
        lage = (root / "omraden/karibien.lage.json").read_text()
        assert json.loads(lage)["plats_fran"] == 0.0 and owner(guest) not in lage               # inget på disk om att den hålls
        row = next(r for r in srv.areas.status()["omraden"] if r["nyckel"] == "karibien")
        assert row["ledig"] is False and row["plats_kl"] > time.time() + 3600                   # menyn: full, inte hur länge platsen hålls
        assert _ask(addr, "dra", host)["dragen"] and not srv.invites.seats()
        code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
        assert _ask(addr, "losa", other, kod=code)["kamrat"]["lage"] == "ny"
        # den första kamraten går in ändå: ett annat hav, och han får veta att inbjudan inte gäller
        h = _in(st, addr, guest, "staben")["hello"]
        assert h["area"] != "karibien" and "seglar inte ihop med er" in h["bytt"] and "BJUDIT IN" not in h["secret_order"]


@pytest.mark.slow
def test_a_seat_moves_with_the_comrade_to_another_sea(real):  # noqa: F811
    addr, srv, root = real
    h1, h2, guest = new_key(), new_key(), new_key()
    with contextlib.ExitStack() as st:
        srv.choose_sea = True
        for h, sea in ((h1, "karibien"), (h2, "norska")):
            _answer(_ws(st, addr, sea, h))
        gone, orig = [], srv.areas.release
        srv.areas.release = lambda *x: gone.append(x) or orig(*x)
        c1, c2 = (_ask(addr, "skapa", h)["inbjudan"]["kod"] for h in (h1, h2))
        _ask(addr, "losa", guest, kod=c1)
        _ask(addr, "losa", guest, kod=c2)
        assert gone == [("karibien", owner(guest))] and set(srv.invites.seats()) == set(srv.invites.seats("norska")) == {owner(guest)}
        assert _ask(addr, "lage", h1) == {"slut": True}


@pytest.mark.slow
def test_the_last_seat_in_a_closed_sea_is_promised_once(real):  # noqa: F811
    addr, srv, root = real
    hosts = [new_key() for _ in range(BOATS - 1)]
    a = _area(root, "karibien")
    for c, k in enumerate(hosts):
        a.enter(c, k)
    for c in range(BOATS - 1):
        a.leave(c)
    a.save()
    c1, c2 = (_ask(addr, "skapa", h)["inbjudan"]["kod"] for h in hosts[:2])
    first, second = new_key(), new_key()
    assert "kamrat" in _ask(addr, "losa", first, kod=c1)
    assert _ask(addr, "visa", second, kod=c2)["skal"] == _ask(addr, "losa", second, kod=c2)["skal"] == "fullt" and srv.invites.find(c2)
    with contextlib.ExitStack() as st:
        assert _in(st, addr, first, "staben")["hello"]["area"] == "karibien"


@pytest.mark.slow
def test_a_code_withdrawn_while_it_is_redeemed_is_not_used(real, monkeypatch):  # noqa: F811
    import asyncio
    addr, srv, root = real
    host, guest = new_key(), new_key()
    _put_boat(root, "karibien", host)
    old = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    orig, inside, got = srv.areas.hold, threading.Event(), []

    async def slow(*a):
        inside.set()
        await asyncio.sleep(2)
        return await orig(*a)
    monkeypatch.setattr(srv.areas, "hold", slow)
    t = threading.Thread(target=lambda: got.append(_ask(addr, "losa", guest, kod=old)))
    t.start()
    assert inside.wait(20) and _ask(addr, "visa", new_key(), kod=old)["error"] == NO_CODE       # en person i taget
    assert _ask(addr, "dra", host) == {"dragen": True}
    new = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    t.join()
    assert got[0]["error"] == NO_CODE and list(srv.invites.codes) == [new] and not srv.invites.meetings and not srv.invites.seats()


@pytest.mark.slow
@pytest.mark.parametrize("how", ["spärrad", "förlorad", "annat hav"])
def test_the_host_is_gone_when_the_comrade_comes(real, how):  # noqa: F811
    """Ordern säger aldrig att de ska segla ihop med en båt som inte är där: staben väljer havet, och han får veta det."""
    addr, srv, root = real
    host, guest = new_key(), new_key()
    name = _put_boat(root, "norska", host)
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    _ask(addr, "losa", guest, kod=code)
    if how == "spärrad":
        srv.bans.add("spelare", owner(host), 3600, "")
    else:
        a = _area(root, "norska")
        a.give_up(owner(host))
        a.save()
        if how == "annat hav":
            srv.crossings.add({"id": "x", "owner": owner(host), "bag": _bag("norska", "clyde", name)})
    with contextlib.ExitStack() as st:
        h = _in(st, addr, guest, "staben")["hello"]
        assert h["new_boat"] and "BJUDIT IN" not in h["secret_order"] and h["bytt"] == intradet.uninvited(name)
        assert _until(lambda: not srv.invites.meetings) and not srv.invites.seats()


@pytest.mark.slow
def test_the_comrade_hears_that_the_host_is_not_in_and_that_he_never_comes(real, monkeypatch):  # noqa: F811
    addr, srv, root = real
    monkeypatch.setattr(inbjudan, "LATE_S", 1.0)
    monkeypatch.setattr(inbjudan, "LOOK_S", 1.0)
    said, orig = [], AreaProcess.ask

    async def ask(self, op, *a, **more):
        got = await orig(self, op, *a, **more)
        if op == "kamrat":
            said.append((more["ord"], got))
        return got
    monkeypatch.setattr(AreaProcess, "ask", ask)
    host, guest = new_key(), new_key()
    name = _put_boat(root, "norska", host)
    code = _ask(addr, "skapa", host)["inbjudan"]["kod"]
    assert _ask(addr, "losa", guest, kod=code)["kamrat"]["ombord"] is False
    assert _ask(addr, "lage", host)["vantar"].items() >= {"inne": False, "framme": False, "ombord": False, "omrade": "norska"}.items()
    with contextlib.ExitStack() as st:
        b = _ws(st, addr, "staben", guest)
        assert name.upper() in _answer(b)["hello"]["secret_order"]
        assert _until(lambda: _pump(b) or said, timeout=30) and said == [(LATE, {"ok": True})]
        assert _ask(addr, "lage", host)["vantar"]["inne"] is True and srv.invites.meetings
        b.close()                                                       # han loggar ut: båten är kvar, och kaptenens sida säger inte "på väg" (BK3)
        assert _until(lambda: _ask(addr, "lage", host)["vantar"]["inne"] is False, timeout=30)
        assert _ask(addr, "lage", host)["vantar"]["framme"] is True
        b = _ws(st, addr, "staben", guest)
        _answer(b)
        srv.bans.add("spelare", owner(host), 3600, "")                  # han kommer aldrig
        assert _until(lambda: _pump(b) or not srv.invites.meetings, timeout=30) and said == [(LATE, {"ok": True}), (ENDED, {"ok": True})]


@pytest.mark.slow
def test_one_bad_meeting_does_not_stop_the_others(real, monkeypatch):  # noqa: F811
    import asyncio
    addr, srv, _ = real
    seen = []

    async def meet(m):
        seen.append(m.guest)
        if m.guest == "a":
            raise RuntimeError("fel")
        if m.guest == "b":
            await asyncio.sleep(60)                                     # ett hav som inte svarar
    monkeypatch.setattr(srv, "_meet", meet)
    for g in "abc":
        srv.invites.meetings[g] = Meeting("h" + g, g, "karibien", "B-1", True, time.time() + MEET_S, None, world=srv.world.number)
    assert _until(lambda: seen.count("c") >= 3, timeout=20)
    assert seen.count("b") == 1


def test_a_meeting_is_forgotten_six_hours_after_the_code_was_used():
    """BK3: tiden räknades om när kamraten gick in, och blev upp till tio minuter längre än § 3 säger."""
    clock = _Clock()
    inv = Invitations(clock)
    used = clock.t
    m = inv.meetings["g"] = Meeting("h", "g", "clyde", "B-59", True, used + MEET_S, used + HOLD_S)
    clock.t += HOLD_S - 1
    inv.seated(m)
    clock.t = used + MEET_S - 1
    inv.tend()
    assert inv.meetings
    clock.t = used + MEET_S
    inv.tend()
    assert not inv.meetings


@pytest.mark.slow
@pytest.mark.parametrize("how", ["dragen", "för gammal"])
def test_the_last_seat_is_kept_when_the_first_invitation_ends_while_the_second_is_redeemed(real, monkeypatch, how):  # noqa: F811
    """BK3: kamraten har en plats genom den ena kaptenen och löser in den andras kod i samma hav. Tar den första slut medan havet svarar är platsen ännu hans."""
    import asyncio
    addr, srv, root = real
    first, second, *others = [new_key() for _ in range(BOATS - 1)]
    guest = new_key()
    a = _area(root, "karibien")
    for c, k in enumerate((first, second, *others)):
        a.enter(c, k)
    for c in range(BOATS - 1):
        a.leave(c)
    a.save()
    with contextlib.ExitStack() as st:
        _answer(_ws(st, addr, "karibien", first))                                               # havet är öppet
        c1, c2 = (_ask(addr, "skapa", h)["inbjudan"]["kod"] for h in (first, second))
        assert "kamrat" in _ask(addr, "losa", guest, kod=c1)
        orig, inside, got = srv.areas.hold, threading.Event(), []

        async def slow(*x):
            ok = await orig(*x)
            inside.set()
            await asyncio.sleep(2)
            return ok
        monkeypatch.setattr(srv.areas, "hold", slow)
        t = threading.Thread(target=lambda: got.append(_ask(addr, "losa", guest, kod=c2)))
        t.start()
        assert inside.wait(20)
        if how == "dragen":
            assert _ask(addr, "dra", first)["dragen"]
        else:
            srv.invites.meetings[owner(guest)].seat_until = 0.0
            srv.invites.tend()
        t.join()
        monkeypatch.setattr(srv.areas, "hold", orig)
        assert "kamrat" in got[0] and set(srv.invites.seats("karibien")) == {owner(guest)}
        assert _ask(addr, "skapa", first)["skal"] == "fullt"                                    # platsen lovas inte en gång till
        assert _in(st, addr, guest, "staben")["hello"]["area"] == "karibien"


def test_the_way_to_the_host():
    assert inbjudan._between("nord3", "karibien") == ["norska", "clyde"] and inbjudan._between("norska", "clyde") == []


def test_every_word_to_the_player_has_english():
    from sim import en
    from sim.overfart import AREA_NAMES
    texts = [getattr(inbjudan, n) for n in dir(inbjudan) if n.isupper() and isinstance(getattr(inbjudan, n), str) and n not in ("CODE_CHARS", "LATE", "ENDED")
             and getattr(inbjudan, n) not in REFUSALS]
    texts = [t.format(hav=h) if "{hav}" in t else t for t in texts for h in ("Karibien", "Firth of Clyde")]
    texts += [_comrade_text(w, "B-59", h) for w in COMRADE_WORDS for h in HAVEN] + [intradet.uninvited("B-59")]
    texts += [TOO_MANY_CODES, "ni seglar redan ihop med B-59", "Norska havet tar inte emot er just nu",
              "Firth of Clyde är stängt för er en stund, för er förra båt slutade där"]
    texts += [t[0].upper() + t[1:] + "." for t in texts]
    for h in HAVEN:
        t = intradet.invited("B-59", h)
        texts += [t, t.upper(), f"Staben behöver er i {AREA_NAMES[h]}. Två kaptener är där.".upper()]
        assert AREA_NAMES[h] in t
    assert {t: en.saknas(t) for t in texts if en.saknas(t)} == {}
