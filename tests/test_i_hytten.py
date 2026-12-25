"""Kaptenen i hytten är inte borta (UT2, `sim/net.py` `Seat.gone_idle`, `server/omrade.py` `Area._idle`): starpom har befälet, så han får
vara kvar längre än 20 minuter utan att röra något, men inte för evigt, inte när någon kan behöva platsen, och utan att styra takten."""
import asyncio
import json
import time
from pathlib import Path

import pytest
from test_omplacering import Sea
from test_mot_sabotage import _Ws

from server.app import Server
from server.omrade import ABANDONED_S, AREA_FULL, BOATS, CABIN_LEFT, IDLE_LEFT, Area, Areas, AreaProcess, area_path
from server.omplacering import VOTE_S
from server.spelare import new_key, owner
from sim.net import CABIN_LEAVE_S, CABIN_WAKE_S, GRACE_S, IDLE_LEAVE_S, IDLE_SCALE_S, Room
from sim.stations.starpom import FirstOfficer

ROOT = Path(__file__).resolve().parents[1]


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def _area(root, n: int, key: str = "karibien") -> tuple[Area, list[str]]:
    a = Area(key, area_path(root, key), seed=3, now=0.0)
    keys = [new_key() for _ in range(n)]
    for c, k in enumerate(keys):
        a.enter(c, k, f"{c}" * 24)
    return a, keys


def _still(seat, seconds: float) -> None:
    """Kaptenen har inte rört något på så många verkliga sekunder."""
    seat.touch_real = seat.order_real = seat.room.real_s - seconds


def _cabin(a: Area, c: int):
    a.message(c, _cmd("gå hytten"))
    seat = a.conns[c]
    assert seat.in_cabin
    return seat


def _errors(a: Area, t: float) -> list[tuple[int, str]]:
    return [(c, text) for c, k, text in a.frame(t) if k == "e"]


# ---------------------------------------------------------------------- hur länge
def test_the_captain_in_the_cabin_stays_and_the_one_in_the_control_room_goes(tmp_path):
    a, _ = _area(tmp_path, 3)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S + 300)
    _still(a.conns[1], IDLE_LEAVE_S + 300)
    assert _errors(a, 0.1) == [(1, IDLE_LEFT)]
    assert 0 in a.conns and s.who == "kapten" and a.room.games[s.n].status().command == "starpom"
    a.message(0, _cmd("jag har befälet"))                       # han svarar: allt är som när han gick
    assert a.room.games[s.n].status().command == "captain" and not s.in_cabin and not _errors(a, 0.2)


def test_the_cabin_does_not_keep_the_place_for_ever(tmp_path):
    a, keys = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, CABIN_LEAVE_S - 10)
    assert not _errors(a, 0.1)
    _still(s, CABIN_LEAVE_S)
    assert _errors(a, 0.2) == [(0, CABIN_LEFT)] and "60 minuter" in CABIN_LEFT and "20 minuter" in IDLE_LEFT
    assert s.who == "starpom" and a.owners[s.n] == owner(keys[0])      # båten är kvar hans, och starpom hade den hela tiden
    hello = next(json.loads(t)["hello"] for _, k, t in a.enter(9, keys[0], "a" * 24) if k == "o" and '"hello"' in t)
    assert hello["boat"] == s.n and not hello["new_boat"]


def test_a_captain_called_to_the_control_room_gets_a_moment_before_starpom_takes_her_again(tmp_path):
    """Högtalaren ropar och befälet är hans igen: förut hade han gått till menyn i samma ögonblick."""
    a, _ = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S + 600)
    assert not _errors(a, 0.1)
    xo = a.room.games[s.n].station(FirstOfficer)
    xo._wake("danger", {"kind": "hunted"})
    assert not s.in_cabin and not xo.in_command
    assert not _errors(a, 0.2)
    a.room.real_s += CABIN_WAKE_S - 5
    assert not _errors(a, 0.3)
    a.room.real_s += 6
    assert _errors(a, 0.4) == [(0, IDLE_LEFT)] and s.who == "starpom"


def test_woken_just_before_the_twenty_minutes_he_gets_the_same_moment(tmp_path):
    a, _ = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S - 1)
    a.frame(0.1)
    a.room.games[s.n].station(FirstOfficer)._wake("danger", {"kind": "hunted"})
    a.room.real_s += 10
    assert not _errors(a, 0.2)


def test_woken_just_before_the_hour_he_gets_the_same_moment(tmp_path):
    a, _ = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, CABIN_LEAVE_S - 1)
    assert not _errors(a, 0.1)
    a.room.games[s.n].station(FirstOfficer)._wake("danger", {"kind": "hunted"})
    a.room.real_s += CABIN_WAKE_S - 5                           # timmen har gått, men han är nyss kallad
    assert not _errors(a, 0.2) and s.who == "kapten"
    a.room.real_s += 6
    assert _errors(a, 0.3) == [(0, CABIN_LEFT)] and s.who == "starpom"


def test_in_a_full_world_the_one_called_gets_no_extra_moment(tmp_path):
    """Undantaget i docs/SERVER.md: någon kan behöva platsen, och starpom tar båten genast."""
    a, _ = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S - 1)
    a.world_full = True
    assert not _errors(a, 0.1)
    a.room.games[s.n].station(FirstOfficer)._wake("danger", {"kind": "hunted"})
    a.room.real_s += 2
    assert _errors(a, 0.2) == [(0, IDLE_LEFT)] and s.who == "starpom"


def test_a_walk_through_the_boat_is_not_the_cabin(tmp_path):
    a, _ = _area(tmp_path, 2)
    a.message(0, _cmd("gå radiohytten"))
    s = a.conns[0]
    _still(s, IDLE_LEAVE_S + 1)
    assert not s.in_cabin and _errors(a, 0.1) == [(0, IDLE_LEFT)]


# ---------------------------------------------------------------------- full lobby
def test_in_a_full_sea_or_world_the_old_rule_holds(tmp_path):
    a, _ = _area(tmp_path, 2)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S - 5)
    a.world_full = True
    assert not _errors(a, 0.1)
    _still(s, IDLE_LEAVE_S)
    assert _errors(a, 0.2) == [(0, IDLE_LEFT)]


def test_eight_captains_aboard_is_a_full_sea(tmp_path):
    a, _ = _area(tmp_path, BOATS)
    s = _cabin(a, 0)
    _still(s, IDLE_LEAVE_S)
    assert _errors(a, 0.1) == [(0, IDLE_LEFT)]
    s = _cabin(a, 1)                                            # en har gått: den nästa får vara kvar
    _still(s, IDLE_LEAVE_S)
    assert not _errors(a, 0.2)


def test_the_lobby_says_when_the_world_is_full_and_when_it_is_not(tmp_path):
    async def go():
        async def deliver(*a):
            pass
        areas = Areas(tmp_path, deliver)
        p = areas.open["karibien"] = AreaProcess("karibien", tmp_path / "x", 1, deliver)
        sent = []
        p._send = sent.append
        for n in (11, 12, 12, 11):
            p.conns = set(range(n))
            areas._beat("karibien", {"cpu": 0.1, "sen": 0.0, "medbatar": 0})
        assert sent == [{"op": "fullt", "ja": True}, {"op": "fullt", "ja": False}]
    asyncio.run(go())


# ---------------------------------------------------------------------- takten
def test_the_captain_asleep_in_the_cabin_neither_holds_the_sea_nor_drives_it():
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    ga, gb = room.games
    a.handle(_cmd("gå hytten"))
    ga.time_scale, gb.time_scale = 1, 10
    _still(a, IDLE_LEAVE_S + 1)
    _still(b, IDLE_SCALE_S + 1)                                 # ingen av dem har gett någon order nyss
    assert a.dozing and room.scale() == 10                      # … men bara den vakne räknas
    ga.time_scale, gb.time_scale = 10, 1
    b.order_real = room.real_s
    b.hold_since = room.real_s - 10_000
    room._judge()
    assert not b.lifted and room.scale() == 1                   # den som sover vill inget: b håller ingen annan
    _still(b, IDLE_SCALE_S + 1)
    b.connected = False
    assert room._live() == [(a, ga)]                            # ensam är han den som finns


def test_the_captain_called_from_the_cabin_holds_the_sea_while_he_has_his_moment(tmp_path):
    """Båten är i fara: larmet räknas som hans order, också om han sovit, tills han svarat eller tagits till menyn."""
    a, _ = _area(tmp_path, 2)
    s, other = _cabin(a, 0), a.conns[1]
    for g in a.room.games[:2]:
        g.time_scale = 10
    a.frame(0.05)
    _still(s, IDLE_LEAVE_S + 300)
    a.frame(0.1)
    assert a.room.scale() == 10
    a.room.games[s.n].station(FirstOfficer)._wake("danger", {"kind": "hunted"})
    a.frame(0.2)
    assert a.room.scale() == 1
    a.room.real_s += CABIN_WAKE_S + 1
    other.touch()
    assert _errors(a, 0.3) == [(0, IDLE_LEFT)] and a.room.scale() == 10


# ---------------------------------------------------------------------- tappat nät (UT11)
def _dropped(cabin: bool = True):
    """Två kaptener; den förste tappar nätet vid tiden 1000, i hytten eller i centralen."""
    room = Room("duell-ovning", 4)
    a, b = room.take(), room.take()
    if cabin:
        a.handle(_cmd("gå hytten"))
    room.release(a, now=1000.0)
    return room, a, b


def _seen(room, a, b) -> str:
    return dict(room.seats_for(b.n))[a.name]


def test_the_sea_does_not_wait_for_a_captain_who_lost_the_net_in_the_cabin():
    room, a, b = _dropped()
    game = room.games[a.n]
    t = game.now
    assert room.manned and a.who == _seen(room, a, b) == "starpom"
    assert room.step(5.0, now=1001.0) > 0 and game.now > t and game.status().command == "starpom"
    assert room.take(token=a.token) is a and a.who == "kapten"           # tillbaka inom två minuter: kvar i hytten, som förut
    assert a.in_cabin and game.status().command == "starpom" and room.manned


def test_after_two_minutes_he_comes_back_to_the_control_room_as_before():
    room, a, _ = _dropped()
    room.step(1.0, now=1000.0 + GRACE_S - 1)
    assert not a.starpom
    room.step(1.0, now=1000.0 + GRACE_S)
    xo = room.games[a.n].station(FirstOfficer)
    assert a.starpom and a.who == "starpom" and xo.logged_out             # nu beslutar starpom själv, och vilan räknas härifrån
    room.take(token=a.token)
    assert not xo.in_command and room.games[a.n].status().command == "captain"


def test_called_to_the_control_room_while_the_net_is_down_starpom_keeps_the_boat():
    """Högtalaren ropar, och ingen är där: havet får inte börja vänta, och båten inte stå utan befäl."""
    room, a, _ = _dropped()
    game = room.games[a.n]
    xo = game.station(FirstOfficer)
    xo._wake("danger", {"kind": "hunted"})
    assert not a.in_cabin
    t = game.now
    room.step(3.0, now=1002.0)
    assert room.manned and a.starpom and xo.in_command and xo.logged_out and game.now > t
    room.take(token=a.token)
    assert not xo.in_command and game.status().command == "captain"       # han kommer till centralen, som högtalaren bad


def test_called_in_the_middle_of_a_second_the_others_never_read_that_we_wait_for_him(monkeypatch):
    """Ropet kommer när havet stegar, alltså efter rummets tillsyn (`Room.tend`): sändningen strax därpå får inte säga "borta"."""
    room, a, b = _dropped()
    game = room.games[a.n]
    xo = game.station(FirstOfficer)
    tick, called = game.tick, []

    def tick_and_call():
        tick()
        if not called:
            called.append(game.now)
            xo._wake("danger", {"kind": "hunted"})
    monkeypatch.setattr(game, "tick", tick_and_call)
    seen = []
    for i in range(30):
        room.step(0.1, now=1000.0 + 0.1 * (i + 1))
        seen.append((_seen(room, a, b), room.manned))
    assert called and set(seen) == {("starpom", True)}
    assert a.starpom and xo.in_command and game.now > called[0]           # och starpom tog båten i nästa tillsyn


def test_the_sea_still_waits_for_the_one_who_had_the_command():
    room, a, b = _dropped(cabin=False)
    assert not room.manned and _seen(room, a, b) == "borta" and room.step(5.0, now=1001.0) == 0
    room.step(1.0, now=1000.0 + GRACE_S)
    assert room.manned and _seen(room, a, b) == "starpom"


def test_the_wait_is_for_the_command_and_not_for_where_he_was_last_time():
    room, a, b = _dropped()
    room.take(token=a.token)
    a.handle(_cmd("jag har befälet"))
    room.release(a, now=2000.0)
    assert not room.manned and _seen(room, a, b) == "borta"


def test_alone_in_the_sea_nothing_moves_when_he_loses_the_net_in_the_cabin(tmp_path):
    a, _ = _area(tmp_path, 1)
    s = _cabin(a, 0)
    a.leave(0)
    t = a.room.games[s.n].now
    a.frame(5.0)
    assert not a.room.manned and s.starpom and a.room.games[s.n].now == t


def test_in_the_world_the_others_sail_on_when_he_loses_the_net_in_the_cabin(tmp_path):
    a, keys = _area(tmp_path, 2)
    s = _cabin(a, 0)
    a.leave(0)                                                  # med väntan, som lobbyn säger första gången
    assert a.room.manned and s.who == "starpom" and not s.starpom
    hello = next(json.loads(t)["hello"] for _, k, t in a.enter(9, keys[0], "a" * 24) if k == "o" and '"hello"' in t)
    assert hello["boat"] == s.n and not hello["new_boat"] and s.in_cabin


# ---------------------------------------------------------------------- övergivna båtar och omplaceringen
def test_the_boat_of_a_captain_in_the_cabin_is_not_abandoned(tmp_path):
    a, keys = _area(tmp_path, BOATS)
    s = _cabin(a, 0)
    a.seen[s.n] = time.time() - 2 * ABANDONED_S                 # när han gick in: han är inne än
    assert a._abandoned() is None and a.place_from() > time.time() + ABANDONED_S - 60
    assert a.enter(99, new_key(), "f" * 24)[-1] == (99, "e", AREA_FULL)
    _still(s, IDLE_LEAVE_S)
    assert _errors(a, 0.1) == [(0, IDLE_LEFT)]
    assert time.time() - a.seen[s.n] < 60 and a._abandoned() is None       # dygnet räknas från nu
    assert a.owners[s.n] == owner(keys[0])


def test_the_captain_in_the_cabin_can_be_relocated_and_does_not_block_a_vote(tmp_path):
    s = Sea(tmp_path, 4)
    s.say(1, "gå hytten")
    s.say(3, "gå hytten")
    for c in (1, 3):
        _still(s.a.conns[c], IDLE_LEAVE_S + 60)
    s.request(0, 1)
    assert s.asked(1) is None and s.asked(3) == s.name(1)       # den som sover frågas som de andra, den utpekade aldrig
    s.say(2, "staben ja")
    s.steps()
    assert s.decisions() == []
    s.clock.now += VOTE_S                                       # hans tystnad är inget svar
    s.steps()
    assert s.decisions() == [{"spelare": owner(s.keys[1])}]
    n = s.a.conns[1].n
    s.a.moves.go(owner(s.keys[1]), "barents", s.clock.now + 3600)
    s.steps()
    assert s.a.conns[1].in_cabin and s.a.room.games[n].status().command == "starpom"


def test_the_one_asleep_is_not_one_of_the_three_a_relocation_takes(tmp_path):
    """Han svarar inte: med bara honom att fråga kan det inte bli ja, och begäran hade kostat den som begärde hans timme."""
    s = Sea(tmp_path, 3)
    s.say(2, "gå hytten")
    assert s.refusal(0, 1) is None                              # nyss i hytten: han kan svara
    _still(s.a.conns[2], IDLE_LEAVE_S + 60)
    assert s.refusal(0, 1) == "fa"
    s.request(0, 1)
    assert s.asked(2) is None and not s.a.moves.asked and not s.a.moves.tried
    assert s.refusal(0, 2) is None                              # han själv kan pekas ut: kapten 1 är vaken och svarar
    _still(s.a.conns[2], 0)
    s.request(0, 1)
    assert s.asked(2) == s.name(1)


def test_the_one_who_asked_counts_also_when_he_sleeps_as_the_request_arrives(tmp_path):
    s = Sea(tmp_path, 3)
    s.say(0, "gå hytten")
    _still(s.a.conns[0], IDLE_LEAVE_S + 60)                     # hans ja är redan givet
    s.request(0, 1)
    assert s.asked(2) == s.name(1)


# ---------------------------------------------------------------------- beskedet
def test_the_client_does_not_come_back_by_itself_after_twenty_minutes_or_an_hour_in_the_cabin(tmp_path):
    """Koden till klienten, och textens början till en äldre sida."""
    srv = Server(data=tmp_path, salt=b"s" * 32)

    async def tell(c, text):
        await srv._deliver(c, "e", text)
        await srv.settle()
    slut = (ROOT / "web/client/src/anslutning.ts").read_text()
    slut = slut[slut.index("const SLUTGILTIGA"):]
    for c, text in ((1, IDLE_LEFT), (2, CABIN_LEFT)):
        srv.area_conns[c] = ws = _Ws()
        asyncio.run(tell(c, text))
        assert json.loads(ws.sent[0]) == {"error": text, "kod": "overksam"} and c in srv._area_closed
        assert text.startswith("ingen order och ingen tangent")
    assert '"ingen order och ingen tangent"' in slut and '"overksam"' in (ROOT / "web/client/src/besked.ts").read_text()


@pytest.mark.parametrize("quiet", [IDLE_SCALE_S + 60, IDLE_LEAVE_S + 300])
def test_the_alarm_holds_the_sea_when_the_phone_had_already_slowed_it(tmp_path, quiet):
    """Telefonen hade satt tiden till 1 och han svarade inte. När högtalaren sedan ropade fanns inget att sänka, larmet räknades inte,
    och den andres tid 10 gällde medan båten var i fara."""
    a, _ = _area(tmp_path, 2)
    s, other = _cabin(a, 0), a.conns[1]
    for g in a.room.games[:2]:
        g.time_scale = 10
    a.frame(0.05)
    xo = a.room.games[s.n].station(FirstOfficer)
    xo._wake("question", {"kind": "big", "designation": "S-1"})
    a.frame(0.1)
    assert a.room.scale() == 1
    _still(s, quiet)
    other.order_real = other.touch_real = a.room.real_s
    a.frame(0.15)
    assert a.room.scale() == 10
    xo._wake("danger", {"kind": "hunted"})
    a.frame(0.2)
    assert not s.in_cabin and a.room.games[s.n].time_scale == 1 and a.room.scale() == 1
