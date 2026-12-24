import json
import random
import unicodedata

from sim.events import ReportDelivered
from sim.game import build_registry
from sim.orders import COMMON_ORDERS, HELP_GROUPS, Help, SetTimeScale, Unknown
from sim.stations import (DEFAULT_STATIONS, QuerySolution, SetCourse, SetDepth,
                          SetSpeed, ShowPlot)

reg = build_registry(DEFAULT_STATIONS)
parse = reg.parse


def test_basic_orders():
    assert parse("kurs 090") == SetCourse(90)
    assert parse("Kurs 45") == SetCourse(45)
    assert parse("fart 5") == SetSpeed(5)
    assert parse("fart 7,5 knop") == SetSpeed(7.5)
    assert parse("djup 100") == SetDepth(100)
    assert parse("djup 150 m") == SetDepth(150)
    assert parse("tid 5") == SetTimeScale(5)
    assert parse("stopp") == SetSpeed(0)
    assert parse("hjälp") == Help()


def test_contact_designations():
    assert parse("läge S-1") == QuerySolution("S-1")
    assert parse("läge s1") == QuerySolution("S-1")
    assert parse("lage") == QuerySolution(None)
    assert parse("plot") == ShowPlot(None)
    assert parse("plot S-2") == ShowPlot("S-2")


def test_invalid_orders():
    assert isinstance(parse("kurs 400"), Unknown)
    assert parse("kurs 400").reason == "kursen måste vara 000–359"
    assert isinstance(parse("tid 3"), Unknown)
    assert isinstance(parse("dyk dyk dyk"), Unknown)


def test_help_is_short_and_every_order_is_in_a_group():
    short = reg.help_text()
    assert len(short) < 500 and "Flera order på en rad" in short
    for word in ("kurs 090", "fart 5", "djup 100", "tid 1|2|5|10", "S-1", "eld S-1", "hjälp vapen", "avbryt uppdraget"):
        assert word in short
    for c in COMMON_ORDERS:
        assert not isinstance(parse(c), Unknown), c
    helps = [s.help for cls in DEFAULT_STATIONS for s in cls.COMMANDS if s.help]
    assert {cls.HELP_GROUP for cls in DEFAULT_STATIONS} == set(HELP_GROUPS) - {"ryska"}
    groups = [reg.help_text(g) for g in HELP_GROUPS[:-1]]
    for h in helps:
        assert sum(f" {h}" in g for g in groups) >= 1, h
    assert parse("hjälp vapen") == parse("hjalp om vapen") == Help("vapen") and parse("hjälp baten") == Help("båten")
    assert "vapen" in parse("hjälp banan").reason


def test_help_leaves_the_silent_synonyms_out():
    h = " ".join(reg.help_text(g) for g in HELP_GROUPS[:-1])
    for gone in ("läge S-1", "plot S-1", "skjutlösning S-1", "stjärnfix", "bottenfix", "periskop upp",
                 "förstoring", "sakta back", "full back", "· tuber ·", "eld tub 1 mot", "eld tub 1-3",
                 "sänd rapport S-3", "förslag sonar", "lyssna radio"):
        assert gone not in h, gone              # finns kvar som tysta synonymer


# --- flera order på en rad -----------------------------------------------------------
from sim.orders import split_orders


def test_split_orders_separators_and_decimal_comma():
    assert split_orders("kurs 090, fart 5; djup 100") == ["kurs 090", "fart 5", "djup 100"]
    assert split_orders("kurs 090 och fart 5") == ["kurs 090", "fart 5"]
    assert split_orders("fart 5,5") == ["fart 5,5"]
    assert split_orders("fart 5,5, kurs 180") == ["fart 5,5", "kurs 180"]
    assert split_orders("kurs 090,fart 5") == ["kurs 090", "fart 5"]
    assert split_orders("  ;; kurs 090 ; ") == ["kurs 090"]


def _multi_game():
    import random
    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.scenario import default_scenario
    g = Game(default_scenario(random.Random(3)), seed=3)
    g.world.ais.clear()
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def test_several_orders_on_one_line_are_all_executed():
    g, _ = _multi_game()
    g.command("kurs 090, fart 5; djup 100")
    s = g.world.own.state
    assert (s.ordered_course, s.ordered_speed, s.ordered_depth) == (90, 5, 100)


def test_unknown_part_is_named_and_the_rest_still_runs():
    g, reports = _multi_game()
    g.command("kurs 045 och flyg till månen, fart 4")
    for _ in range(20):
        g.tick()
    s = g.world.own.state
    assert (s.ordered_course, s.ordered_speed) == (45, 4)
    unknown = [r.text for r in reports if r.type == "order.unknown"]
    assert unknown and 'förstod inte "flyg till månen"' in unknown[0]


def test_ja_inside_a_line():
    g, _ = _multi_game()
    from sim.stations import EngineeringStation
    g.station(EngineeringStation).suggest("x", "eng.suggest.cavitation", {"speed": 6},
                                          order="fart 6")
    for _ in range(20):
        g.tick()
    g.command("ja, kurs 270")
    s = g.world.own.state
    assert (s.ordered_course, s.ordered_speed) == (270, 6)


# en order för varje mönster som tar ett tal
WITH_NUMBERS = (
    "tid 5", "kurs 090", "kurs 4,5", "styrbord 30", "fart 5", "fart 5,5 knop", "back 2", "kurs -5", "djup 60 m", "anfall s-1", "anfallsläge s-1", "följ s1",
    "periskop s-1", "periskop 90", "vrid periskop s 1", "vrid periskop 90", "sänd rapport om s-1", "rapportera s-1", "begär omplacering b-130", "s-1", "läge s-1",
    "plott s-1", "eld s-1", "eld tub 1 mot s-1", "eld tub 1 kurs 90", "ladda tub 7 set-53", "skjutlösning s-1", "eld tub 1-2 mot s-1", "salva s-1",
    "kapa tråden tub 1", "tid till 19.30", "direktiv följ s-1", "väck mig 7", "lägg 12", "slå 3", "signalera s-1", "signalera b-130", "vak 2")


def test_digits_of_other_alphabets_are_an_order_the_crew_does_not_understand():
    """`eld s-٣` kastade ett undantag (`int("")`), och servern kopplade bort kaptenen."""
    from sim.game import Game
    from sim.orders import UNREADABLE, Unknown
    from sim.scenario import build_scenario
    g = Game(build_scenario("ovning-kort", random.Random(3)), seed=3, warm_up=False)
    reg = g.registry
    missed = [s.pattern for s in reg._specs if r"\d" in s.pattern and not any(s.regex.fullmatch(t) for t in WITH_NUMBERS)]
    assert not missed, missed                                                   # ett nytt mönster med tal: en order till i listan
    zeros = [c for c in map(chr, range(0x110000)) if c.isdecimal() and unicodedata.digit(c) == 0 and c != "0"]
    assert len(zeros) > 50
    for zero in [*zeros, None]:
        for text in WITH_NUMBERS:
            other = text.translate({ord("0") + n: chr(ord(zero) + n) if zero else "⁰¹²³⁴⁵⁶⁷⁸⁹"[n] for n in range(10)})
            order = reg.parse(other)
            fine = isinstance(order, Unknown) or text.startswith("begär")       # "begär <område>": svaret säger vilka som finns
            assert fine, (other, order)
            reg.readable(other)
    for text in ("eld s-٣", "kurs ٠٩٠", "djup ６０", "s-٣", "fart 5,٣", "eld tub ١ mot s-1"):
        said = []
        g.bus.subscribe(ReportDelivered, lambda e: said.append(e.report))
        before = (g.boat.state.ordered_course, g.boat.state.ordered_speed, g.boat.state.ordered_depth)
        g.command(text)
        for _ in range(8):
            g.tick()
        assert any(r.type == "order.unknown" for r in said), text
        assert (g.boat.state.ordered_course, g.boat.state.ordered_speed, g.boat.state.ordered_depth) == before, text
        assert reg.readable(text) == UNREADABLE


def test_the_captain_keeps_his_seat_after_a_digit_of_another_alphabet():
    from sim.net import Room
    room = Room.scenario("ovning-kort", 3)
    seat = room.take()
    for text in ("eld s-٣", "följ s-٣", "salva s٣"):
        seat.handle(json.dumps({"op": "command", "a": [text]}))
