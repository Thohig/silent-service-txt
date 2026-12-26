"""Båtens logg (LB1 och LB3, `sim/patrullogg.py`): den finns kvar efter en omladdad sida, en omstart av servern och en överfart, på spelarens
språk, med tak, utan kaptenens egna ord och utan dubbletter av telegrammen."""
import json
import random
import re

import pytest

from server.omrade import renew_boat
from sim import berattelse, patrullogg
from sim.area import AREAS
from sim.broadcasts import first_day
from sim.game import Game
from sim.net import Room
from sim.patrullogg import EARLIER, MARKS, MAX_ROWS, RECENT, SLACK, PatrolLog
from sim.reports import Quality, Report
from sim.scenario.inpassering import LOG, _base, pack, rebuilt, without_log
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.stations.radio import RadioStation

ORDER = "FRÅN HUVUDSTABEN. ER RAPPORT NR 3 MOTTAGEN."
SWEDISH = re.compile(r"[åäöÅÄÖ]|\b(och|inte|Kapten|kurs|djup|knop)\b")


def _room(lang="sv"):
    """En kapten som gett order, och ett telegram."""
    room = Room("duell-ovning", 4)
    a, _ = room.take(), room.take()
    a.speak(lang)
    for text in ("kurs 090", "djup 60", "rapport"):
        a.handle(json.dumps({"op": "command", "a": [text]}))
    room.games[0].station(RadioStation)._telegram(ORDER)
    live = []
    for _ in range(90):
        room.step(1.0)
        if (p := a.push()) is not None:
            live += [e["f"] for e in json.loads(p)["push"]["ev"] if e["__c"].endswith(":ReportDelivered")]
    return room, a, live


def _back(room, seat):
    room.release(seat)
    assert room.take(token=seat.token) is seat
    return json.loads(seat.push())["push"]["views"]


def _saved(g):
    return Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[g.number]


@pytest.mark.parametrize("lang", ["sv", "en"])
def test_the_log_comes_back_once_as_it_was_said(lang):
    room, a, live = _room(lang)
    views = _back(room, a)
    said = [(e["t"], e["report"]["f"]["text"], e["report"]["f"]["speaker"]) for e in live]
    got = [(r["t"], r["text"], r["speaker"]) for r in views["log"]]
    assert len(said) >= 5 and got[:len(said)] == said
    strip = next(r for r in views["log"] if r["type"] == "radio.message")
    assert strip["alarm"] and strip["data"]["text"] == (ORDER if lang == "sv" else "FROM NAVAL MAIN STAFF. YOUR REPORT NO. 3 RECEIVED.")
    assert "telegrams" not in views                                 # det står i loggen
    if lang == "en":
        assert not [r for r in views["log"] if SWEDISH.search(json.dumps([r["text"], r["speaker"], r.get("table")], ensure_ascii=False))]
    room.step(1.0)
    assert "log" not in json.loads(a.push() or '{"push": {"views": {}}}')["push"]["views"]


def test_only_what_the_page_shows_goes_to_the_client():
    room, a, _ = _room()
    for r in _back(room, a)["log"]:
        assert set(r) <= {"t", "type", "kind", "role", "speaker", "text", "alarm", "quality", "data", "table", "table_header"}
        assert set(r["data"]) <= {"hushed", "telegram", "telegram_kind", "text"}


def test_a_captain_who_just_got_the_boat_gets_no_log():
    room = Room("duell-ovning", 4)
    for _ in range(60):
        for g in room.games:
            g.tick()
    assert room.games[0].patrol_log() and "log" not in json.loads(room.take().push())["push"]["views"]


def test_each_captain_sees_only_the_log_of_his_own_boat():
    room, a, _ = _room()
    b = room.seats[1]
    b.push()
    assert ORDER in json.dumps(_back(room, a), ensure_ascii=False)
    assert ORDER not in json.dumps(_back(room, b).get("log"), ensure_ascii=False)


def test_it_is_there_after_the_sea_was_saved_and_opened():
    room, _, _ = _room()
    g = room.games[0]
    back = _saved(g)
    assert back.patrol_log() == g.patrol_log() != []
    assert json.dumps(g.sea.to_state(), ensure_ascii=False).count(ORDER) == json.dumps(_without(g), ensure_ascii=False).count(ORDER)


def _without(g):
    """Havet utan loggen: telegrammets text står inte en gång till i den."""
    rows, g.logbook.log.rows = g.logbook.log.rows, []
    state = g.sea.to_state()
    g.logbook.log.rows = rows
    return state


def test_a_file_from_before_the_log_is_read_without_one_and_the_log_begins():
    room, _, _ = _room()
    state = json.loads(json.dumps(room.games[0].to_state()))
    for o in state["objects"]:
        if o["c"] == "sim.logbook:Logbook":
            del o["s"]["log"]
    g = Sea.from_state(state).games[0]
    assert g.patrol_log() == [] and [m.text for m in g.telegrams()] == [ORDER]
    again = Room("duell-ovning", 4, games=g.sea.games)
    again.seats[0].claimed = True
    again.seats[0].connect()
    views = json.loads(again.seats[0].push())["push"]["views"]
    assert "log" not in views and [m["text"] for m in views["telegrams"]] == [ORDER]
    g.command("kurs 100")
    for _ in range(30):
        for x in g.sea.games:
            x.tick()
    assert "nav.course.ack" in [r.type for _, r in g.patrol_log()]


def test_the_captains_own_words_are_not_in_it():
    room, a, _ = _room()
    g = room.games[0]
    for text in ("zqxvord", "kurs mot zqxvord", "kurs 090, zqxvord", "kurs mott zqxvord", "begär zqxvord", "ladda tub 7 zqxvord"):
        g.command(text)
        for _ in range(20):
            for x in room.games:
                x.tick()
    assert "zqxvord" not in str(g.logbook.log.rows).lower() and "order.unknown" in [r.type for _, r in g.patrol_log()]


def _r(typ="nav.course.done", text="Kurs 090.", **data):
    return Report(0, "Navigatör", typ, data, role="navigator", text=text)


def test_the_cap_lets_routine_go_first_and_keeps_the_latest():
    log = PatrolLog()
    for t in range(3000):
        log.report(t, _r("torp.fired") if t % 100 == 0 else _r(text=f"rad {t}"), False)
        assert len(log.rows) < MAX_ROWS + SLACK
    log._trim()
    times = [t for t, _, _ in log.rows]
    assert len(times) == MAX_ROWS and times == sorted(times) and times[-RECENT:] == list(range(3000 - RECENT, 3000))
    assert set(range(0, 3000, 100)) <= set(times)                   # det viktiga är kvar från början
    for t in range(3000, 6000):                                     # en lång jakt: larmen tränger inte ut det tyngsta
        log.report(t, _r("sonar.ping.fast"), t % 900 != 0)
    log._trim()
    times = [t for t, _, _ in log.rows]
    assert set(range(0, 3000, 100)) <= set(times) and times[-RECENT:] == list(range(6000 - RECENT, 6000))
    for t in range(6000, 9000):
        log.report(t, _r("torp.fired"), False)
    log._trim()
    assert [t for t, _, _ in log.rows] == list(range(9000 - MAX_ROWS, 9000))        # annars de senaste
    assert sum(n for _, _, n, _ in log.marks) == 3030                  # räknade också när raderna är borta, tätt på varandra ihop
    for t in range(0, 60 * (MARKS + 50), 60):
        log.report(9000 + t, _r("torp.fired"), False)
    assert len(log.marks) == MARKS


def test_a_row_shares_nothing_with_the_game_and_a_broken_one_is_skipped():
    log = PatrolLog()
    data = {"known": ["a"], "q": Quality.GOD, "pair": (1, 2)}
    log.report(5, Report(5, "Navigatör", "nav.x", data, quality=Quality.OSAKER, text="Ett."), False)
    data["known"].append("b")
    log.rows += [(6, False, "{"), (7, False, '{"y":"x"}'), (8, False, '{"y":"x","x":"","s":"","r":"","k":"info","d":{"a":{"__c":"sim.borta:Borta","f":{}}}}')]
    ((t, r),) = log.read(())
    assert t == 5 and r.data == {"known": ["a"], "q": Quality.GOD, "pair": (1, 2)} and r.quality is Quality.OSAKER


def test_a_row_the_english_cannot_say_is_left_out():
    def render(t, r):
        if t == 1:
            raise KeyError("ett fält som frasen fått sedan")
        return r
    assert [r["t"] for r in patrullogg.for_client([(1, _r()), (2, _r())], render)] == [2]


# ---------------------------------------------------------------------- vägen runt (LB3)
def _areas(frm: str, to: str):
    """Ett rum i vart hav, med en båt som sagt något i det första."""
    rooms = []
    for key, seed in ((frm, 3), (to, 5)):
        scs = world_patrol_room(random.Random(seed), AREAS[key], boats=2, epoch=True)
        sea = Sea(scs[0].world)
        rooms.append(Room(key, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scs]))
        rooms[-1].journal = []
        for n in (0, 1):
            sea.rest(n)
    return rooms


def _sail(frm="norska", to="clyde", at=0):
    old, new = _areas(frm, to)
    old.games[0].world.time = at
    seat = old.take()
    g = old.games[0]
    g.station(RadioStation)._telegram(ORDER)
    g.command("kurs 090")
    for _ in range(90):
        old.step(1.0)
    said = [(r.type, r.text) for _, r in g.patrol_log()]
    g.world.boat_outcomes[g.boat.id] = {"outcome": "transferred", "t": g.now, "trip": {
        "from": frm, "to": to, "mode": "djupt", "hours": 30.0, "detected": False, "seed": 1}}
    bag = json.loads(json.dumps(pack(g)))
    assert seat.connected and isinstance(bag[LOG], str)
    return old, new, said, bag


def test_the_log_sails_with_the_boat_and_not_into_the_journal():
    old, new, said, bag = _sail()
    new.games[0].world.time = 100
    g = renew_boat(new, 0, bag)
    rows = g.patrol_log()
    assert [(r.type, r.text) for _, r in rows] == said and all(r.data[EARLIER] == 0 for _, r in rows)
    assert next(r for _, r in rows if r.type == "radio.message").data["text"] == ORDER        # kunskapen om det blev kvar i det gamla havet
    assert bag[LOG] not in json.dumps(new.journal) and new.journal[-1][3:] == ["ny", without_log(bag)] and LOG not in g.scenario.arrival
    for lang in ("sv", "en"):
        seat = new.take()
        seat.speak(lang)
        views = json.loads(seat.push())["push"]["views"]
        assert len(views["log"]) >= len(said) and views["log"][0]["text"] and "telegrams" not in views
        new.release(seat)
        seat.claimed = False
    assert LOG not in (g.scenario.theatre.arrivals.get(g.boat.id) or {})
    back = _saved(g)
    assert [(r.type, r.text) for _, r in back.patrol_log()][:len(said)] == said


@pytest.mark.parametrize("frm, to, ahead", [("norska", "clyde", 5 * 86400), ("clyde", "karibien", 0), ("norska", "clyde", -5400)])
def test_the_times_follow_the_calendar_between_two_seas(frm, to, ahead):
    """Också när det andra havets klocka går efter: Karibiens är timmar efter Clydes vid samma världstid."""
    old, new, _, bag = _sail(frm, to, 7200)
    a = old.games[0]
    new.games[0].world.time = a.now + ahead
    b = renew_boat(new, 0, bag)
    if ahead <= 0:
        assert b.patrol_log()[-1][0] > b.now                    # sagt före överfarten, och ändå framför klockan här
    assert [t + _base(b) for t, _ in b.patrol_log()] == [t + _base(a) for t, _ in a.patrol_log()]
    assert [t + _base(b) for t, *_ in b.logbook.log.marks] == [t + _base(a) for t, *_ in a.logbook.log.marks] != []


def test_a_sea_whose_clock_is_behind_counts_and_shows_its_own_events_apart():
    old, new, _, bag = _sail("clyde", "karibien")
    g = renew_boat(new, 0, bag)
    log = g.logbook.log
    log.marks.append((g.now - 10, "torp.fired", 1, 0))          # före överfarten, i det här havets tid: tio sekunder på klockan, timmar i verkligheten
    log.report(g.now + 5, _r("torp.fired", "Torped avfyrad."), False)
    assert log.marks[-2:] == [(g.now - 10, "torp.fired", 1, 0), (g.now + 5, "torp.fired", 1, 1)]
    sent = patrullogg.for_client(g.patrol_log())
    assert [r.get("fore") for r in sent] == [1] * (len(sent) - 1) + [None]      # klienten: de äldre är inte från avbrottet
    rows = [(9000, _r("torp.fired")), (5, _r("torp.fired"))]
    assert berattelse.chosen(rows) == {0, 1}


def test_a_crossing_back_over_midnight_keeps_the_order_and_names_the_seas():
    """Clyde strax efter midnatt den 22 och Karibien samma världstid: där är det kväll den 21 (sett 2026-12-27)."""
    old, new, said, bag = _sail("clyde", "karibien", 14370)
    now = old.games[0].now
    new.games[0].world.time = now
    g = renew_boat(new, 0, bag)
    new.take()
    g.command("kurs 100")
    for _ in range(40):
        new.step(1.0)
    log, rows = g.logbook.log, g.patrol_log()
    assert log.seas == ["Firth of Clyde", "Karibien"] and [(r.type, r.text) for _, r in rows][:len(said)] == said and len(rows) > len(said)
    out = berattelse.days(rows, log.marks, first=first_day(g.scenario), start_clock=g.start_clock, seas=log.seas, end=g.now)
    heads = [(d["dag"], d["hav"]) for d in out]
    assert heads == [(21, "Firth of Clyde"), (22, "Firth of Clyde"), (21, "Karibien")]
    assert [r["text"] for d in out for r in d["rader"]] == [r.text for _, r in rows]
    sent = patrullogg.for_client(rows, None, log.seas)
    assert [(i, r["hav"]) for i, r in enumerate(sent) if "hav" in r] == [(0, "Firth of Clyde"), (len(said), "Karibien")]
    again = json.loads(json.dumps(pack_again(g)))               # och vidare till ett tredje hav: varje rad har kvar sitt
    _, third = _areas("norska", "clyde")
    b = renew_boat(third, 0, again)
    assert b.logbook.log.seas == ["Firth of Clyde", "Karibien", "Firth of Clyde"]
    assert [r.data[EARLIER] for _, r in b.patrol_log()] == [0] * len(said) + [1] * (len(rows) - len(said))
    assert _saved(b).logbook.log == b.logbook.log


def pack_again(g):
    g.world.boat_outcomes[g.boat.id] = {"outcome": "transferred", "t": g.now, "trip": {
        "from": "karibien", "to": "clyde", "mode": "djupt", "hours": 30.0, "detected": False, "seed": 1}}
    return pack(g)


def test_a_garbled_signal_is_still_english_in_the_log_and_after_a_crossing():
    """Radion mindes bara de två senaste: de äldre blev bara block på engelska (sett 2026-12-26)."""
    old, new = _areas("norska", "clyde")
    seat, g = old.take(), old.games[0]
    seat.speak("en")
    for n in range(3, 8):
        g.station(RadioStation)._say_garbled(f"FRÅN HUVUDSTABEN. ER RAPPORT NR {n} MOTTAGEN. RAPPORTERA LÄGE VID NÄSTA SAMBANDSTID.", ["day"])
        for _ in range(400):
            old.step(1.0)

    def garbled(views):
        return [r["data"]["text"] for r in views["log"] if r["type"] == "radio.garbled"]
    said = garbled(_back(old, seat))
    assert len(said) == 5 and all(re.search("[A-Z]{4}", t) and "░" in t and not SWEDISH.search(t) for t in said)
    g.world.boat_outcomes[g.boat.id] = {"outcome": "transferred", "t": g.now, "trip": {
        "from": "norska", "to": "clyde", "mode": "djupt", "hours": 30.0, "detected": False, "seed": 1}}
    renew_boat(new, 0, json.loads(json.dumps(pack(g))))
    there = new.take()
    there.speak("en")
    assert garbled(json.loads(there.push())["push"]["views"]) == said


def test_a_rebuilt_sea_keeps_the_log_also_for_a_boat_that_never_went_in():
    _, new, said, bag = _sail()
    g = renew_boat(new, 0, bag)
    for _ in range(2):                                      # byggs om två gånger medan kaptenen är borta
        assert g.boat.id in g.scenario.theatre.arrivals
        bag = json.loads(json.dumps(rebuilt(g)))
        _, new = _areas("norska", "clyde")
        g = renew_boat(new, 0, bag)
    assert [(r.type, r.text) for _, r in g.patrol_log()] == said


def test_a_new_boat_begins_a_new_log_and_an_older_bag_has_none():
    _, new, _, bag = _sail()
    g = renew_boat(new, 0, without_log(bag))
    assert g.patrol_log() == []
    g.sea.wake(0, fresh=True)
    g.command("kurs 100")
    for _ in range(40):
        g.tick()
    assert g.patrol_log()
    new.give_up(0)
    if 0 not in g.sea.resting:
        g.sea.rest(0)
    assert renew_boat(new, 0).patrol_log() == []


def test_what_was_said_in_a_free_boat_is_no_captains_log():
    (room, _) = _areas("norska", "clyde")
    g = room.games[0]
    g.logbook.log.report(0, _r("sonar.new_contact"), False)
    seat = room.take()
    assert _r().text not in str(g.logbook.log.rows) and not [m for m in g.logbook.log.marks if m[0] == 0] and "log" not in json.loads(seat.push())["push"]["views"]
