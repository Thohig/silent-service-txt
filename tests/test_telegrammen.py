"""Telegrammen efter en omladdad sida (SM1, `sim/telegrammen.py`): de kommer tillbaka en gång per anslutning, utan våra egna rapporter,
utan dubbletter av det radiomannen ännu inte sagt, på spelarens språk, och en äldre sida märker inget. De som står i båtens logg (LB1,
`tests/test_patrullogg.py`) skickas inte en gång till: här är loggen tom, som i en äldre sparfil."""
import json

from sim import remote, wire
from sim.events import TelegramReceived
from sim.net import Room
from sim.remote import PushGame, RemoteGame
from sim.stations.radio import RadioStation
from sim.telegrammen import LAST, Telegram

ORDER = "FRÅN HUVUDSTABEN. ER RAPPORT NR 3 MOTTAGEN."


def _views(seat):
    return json.loads(seat.push())["push"]["views"]


def _room():
    """En kapten i ett rum med ett telegram som radiomannen sagt till om."""
    room = Room("duell-ovning", 4)
    a, _ = room.take(), room.take()
    room.games[0].station(RadioStation)._telegram(ORDER)
    for _ in range(60):
        room.step(1.0)
    a.push()
    room.games[0].logbook.log.rows.clear()
    return room, a


def _back(room, seat):
    room.release(seat)
    assert room.take(token=seat.token) is seat


def test_the_telegrams_come_back_once_after_a_reload():
    room, a = _room()
    g = room.games[0]
    assert "telegrams" not in _views_of_a_new_captain()
    _back(room, a)
    first = _views(a)
    assert [(m["text"], m["kind"]) for m in first["telegrams"]] == [(ORDER, "telegram")] and '"__c"' not in json.dumps(first["telegrams"])
    assert first["telegrams"][0]["t"] == g.knowledge.telegrams[0].t
    room.step(1.0)
    assert "telegrams" not in json.loads(a.push() or '{"push": {"views": {}}}')["push"]["views"]
    assert remote.PROTOCOL == 6                        # en äldre sida lägger dem åt sidan: inget nytt att förstå


def _views_of_a_new_captain():
    room = Room("duell-ovning", 4)
    room.games[0].station(RadioStation)._telegram(ORDER)
    for _ in range(60):
        for g in room.games:
            g.tick()
    seat = room.take()
    return _views(seat)


def test_a_telegram_the_radio_man_has_not_mentioned_yet_comes_only_as_his_report():
    room, a = _room()
    g = room.games[0]
    g.station(RadioStation)._telegram("FRÅN HUVUDSTABEN. NYTT.")
    _back(room, a)
    got, events = [], []
    for _ in range(60):
        if (p := a.push()) is not None:
            got += json.loads(p)["push"]["views"].get("telegrams", [])
            events += [e.report.data.get("text") for e in wire.loads(p)["push"]["ev"] if type(e).__name__ == "ReportDelivered"]
        room.step(1.0)
    assert [m["text"] for m in got] == [ORDER] and events.count("FRÅN HUVUDSTABEN. NYTT.") == 1


def test_our_own_reports_and_the_boarding_order_are_never_among_them():
    room, _ = _room()
    g = room.games[0]
    for kind in ("outgoing", "order", "något nytt"):
        g.knowledge.telegrams.append(TelegramReceived(g.now, "hemligt", kind, 9))
    assert [m.text for m in g.telegrams()] == [ORDER]
    n = g.telegrams()[0].number
    g.station(RadioStation).say("radio.sent", {"contacts": 1, "telegram": n, "telegram_kind": "outgoing", "text": "x"})
    assert [m.text for m in g.telegrams()] == [ORDER]           # vår rapport med samma nummer i kön döljer inte stabens


def test_only_the_latest_of_a_long_patrol():
    room, _ = _room()
    g = room.games[0]
    g.knowledge.telegrams += [TelegramReceived(g.now, f"T {i}", "telegram", 100 + i) for i in range(500)]
    assert len(g.telegrams()) == LAST and g.telegrams()[-1].text == "T 499"


def test_in_english_like_the_report():
    room, a = _room()
    a.speak("en")
    _back(room, a)
    assert _views(a)["telegrams"][0]["text"] == "FROM NAVAL MAIN STAFF. YOUR REPORT NO. 3 RECEIVED."


def test_the_remote_views_have_them():
    room, a = _room()
    want = room.games[0].telegrams()
    assert want == RemoteGame.local(room.games[0]).telegrams() and isinstance(want[0], Telegram)
    _back(room, a)
    sent = [a.push()]

    class Channel:
        def receive(self):
            out, sent[:] = sent[:], []
            return out
    far = PushGame(json.loads(a.hello())["hello"], Channel())
    assert far.telegrams() == ()                       # en äldre server skickar dem inte
    far.poll()
    assert far.telegrams() == want


def test_they_are_there_after_the_sea_was_saved_and_opened():
    from sim.sea import Sea
    room, _ = _room()
    want = room.games[0].telegrams()
    back = Sea.from_state(json.loads(json.dumps(room.games[0].to_state())))
    assert want and back.games[0].telegrams() == want
