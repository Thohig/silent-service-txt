"""Avdelningarna (R1–R6, båten som karta): kaptenens plats i båten, tiden, kallelsen och rummens vy (`sim/rooms.py`,
`sim/stations/rooms.py`)."""
import random
import json
import re
from pathlib import Path

import pytest

from sim import acoustics, phrases, rooms, wire
from sim.crew import Role
from sim.damage import Leak
from sim.entities import Transient
from sim.events import ReportDelivered
from sim.game import Game
from sim.orders import REST_SCALE
from sim.remote import RemoteGame
from sim.scenario import build_scenario
from sim.stations import NavigationStation
from sim.stations.mess import MESS_SCALE
from sim.stations.officer import OfficerStation
from sim.stations.sonar_room import SonarRoom
from sim.stations.starpom import FirstOfficer
from sim.stations.torpedo_room import TorpedoRoom

ROOT = Path(__file__).resolve().parents[1]


def _game(key="kuba", seed=1):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _at(g):
    return g.status().captain_at


def _senses(g):
    g.invalidate_views()
    return {s.key for s in g.rooms().senses}


def _alarm(g):
    g.say(Role.SONAR, "sonar.splash", {"bearing": 90.0, "near": True}, kind="contact", alarm=True, extra_delay=-9)


# ------------------------------------------------------------------ gå
@pytest.mark.parametrize("order,room", [
    ("gå 1", "torpedrum"), ("gå torpedrummet", "torpedrum"), ("ga till torpedrummet", "torpedrum"),
    ("gå 2", "kojer"), ("gå till kojerna", "kojer"), ("gå 4", "radiohytt"), ("gå radiohytten", "radiohytt"),
    ("gå avdelning 5", "maskinrum"), ("gå till maskinrummet", "maskinrum"), ("gå tornet", "torn"), ("gå upp i tornet", "torn"),
])
def test_the_captain_goes_to_a_room_and_keeps_the_command(order, room):
    g, reports = _game()
    n = g.logbook.orders
    g.command(order)
    s = g.status()
    assert s.captain_at == room and s.command == "captain"
    assert g.rooms().at == room and g.rooms().lines
    assert g.logbook.orders == n                                # hans egna steg är ingen order i loggboken
    g.command("gå centralen")
    assert _at(g) == "central" and g.rooms().lines == ()
    assert not any(r.type == "xo.captain_has" for r in reports)


@pytest.mark.parametrize("back", ["gå 3", "gå till centralen", "till centralen", "jag har befälet"])
def test_the_ways_back_to_the_central(back):
    g, _ = _game()
    g.command("gå 5")
    g.command(back)
    assert _at(g) == "central" and g.status().command == "captain"


def test_a_room_that_is_not_there_is_refused():
    g, reports = _game()
    g.command("gå 6")
    for _ in range(8):
        g.tick()
    assert _at(g) == "central" and any("avdelningarna är 1–5" in r.text for r in reports)


def test_go_to_the_mess_is_the_mess_order_and_the_old_words_still_mean_the_reports():
    g, reports = _game()
    g.command("gå mässen")
    assert _at(g) == "mess" and g.status().command == "starpom" and g.rooms().at == "kojer"
    g.command("gå 2")                                           # från bordet till kojen: starpom behåller befälet
    assert _at(g) == "cabin" and g.status().command == "starpom" and g.time_scale == 1
    g.command("gå 3")
    assert _at(g) == "central" and g.status().command == "captain"
    g.command("torpedrum")                                      # utan gå: torpedrummets rapport, som förut
    assert _at(g) == "central"


def test_orders_and_the_phone_work_in_every_room():
    g, reports = _game()
    for room in ("gå 1", "gå 2", "gå 4", "gå 5", "gå tornet"):
        g.command(room)
        g.command("kurs 090")
        assert g.boat.state.ordered_course == 90
        g.command("kurs 100")
    g.command("lägesrapport")
    for _ in range(12):
        g.tick()
    assert any(r.type == "off.situation" for r in reports)


def test_starpom_keeps_the_command_when_the_captain_walks_and_the_card_time_ends():
    g, _ = _game()
    g.command("mässen")
    assert g.time_scale == MESS_SCALE
    g.command("gå 1")
    assert _at(g) == "torpedrum" and g.status().command == "starpom" and g.time_scale <= REST_SCALE
    _alarm(g)                                                   # fara: högtalaren, och kaptenen är i centralen
    for _ in range(4):
        g.tick()
    assert _at(g) == "central" and g.status().command == "captain" and g.time_scale == 1


# ------------------------------------------------------------------ tiden
def test_time_runs_faster_away_from_the_central_and_comes_back():
    g, _ = _game()
    g.command("gå 1")
    assert g.time_scale == REST_SCALE
    g.command("gå 5")
    assert g.time_scale == REST_SCALE
    g.command("gå centralen")
    assert g.time_scale == 1


def test_the_captains_own_choice_of_time_stands():
    g, _ = _game()
    g.command("gå 1")
    g.command("tid 2")
    g.command("gå centralen")
    assert g.time_scale == 2
    g.command("tid 10")
    g.command("gå 1")
    g.command("gå centralen")
    assert g.time_scale == 10


@pytest.mark.parametrize("trouble", ["hunted", "leak", "transmit", "suggestion"])
def test_time_does_not_run_faster_when_it_is_not_calm(trouble):
    g, _ = _game()
    if trouble == "hunted":
        g.knowledge.hunt_t = g.now
    elif trouble == "leak":
        g.boat.sys.leak_rate = 0.4
    elif trouble == "transmit":
        g.boat.sys.transmit_until = g.now + 20
    else:
        g.suggestion = ("djup 60", "…", g.now)
    g.command("gå 1")
    assert _at(g) == "torpedrum" and g.time_scale == 1


def test_the_tower_does_not_change_the_time_where_one_can_look_out():
    g, _ = _game()
    g.boat.state.depth = 12.0
    g.command("gå tornet")
    assert g.time_scale == 1
    g.command("gå 1")
    assert g.time_scale == REST_SCALE
    g.command("gå tornet")
    assert g.time_scale == 1


# ------------------------------------------------------------------ kallelsen
def test_an_alarm_calls_the_captain_and_he_walks_himself():
    g, reports = _game()
    g.command("gå 1")
    _alarm(g)
    for _ in range(5):
        g.tick()
    calls = [r for r in reports if r.type == "off.call_room"]
    assert len(calls) == 1 and "centralen" in calls[0].text and "larmar" in calls[0].text and calls[0].speech
    assert g.time_scale == 1 and _at(g) == "torpedrum" and "centralen" in g.rooms().call
    _alarm(g)
    for _ in range(5):
        g.tick()
    assert sum(r.type == "off.call_room" for r in reports) == 1     # inte igen på två minuter
    g.command("gå centralen")
    assert g.rooms().call is None


@pytest.mark.parametrize("words", ["radioo moskva", "avsluta"])
def test_answers_to_his_own_words_do_not_call_him(words):
    g, reports = _game()
    g.command("gå 1")
    scale = g.time_scale
    g.command(words)
    for _ in range(12):
        g.tick()
    assert {"order.did_you_mean", "off.confirm_quit"} & {r.type for r in reports}
    assert not any(r.type == "off.call_room" for r in reports) and g.time_scale == scale
    _alarm(g)                                           # spärren är inte förbrukad: larmet kallar
    for _ in range(5):
        g.tick()
    assert any(r.type == "off.call_room" for r in reports)


def test_a_question_about_his_own_order_does_not_call_him():
    g, reports = _game()
    g.command("gå 1")
    g._order_text = "kurs 090"
    g.station(NavigationStation).confirm_once("prov", "sonar.splash", {"bearing": 90.0, "near": True})
    for _ in range(12):
        g.tick()
    assert any(r.type == "sonar.splash" for r in reports)
    assert not any(r.type == "off.call_room" for r in reports)


def test_the_call_goes_when_the_suggestion_is_answered():
    g, _ = _game()
    g.command("gå 4")
    assert g.station(NavigationStation).suggest("prov", "nav.suggest.fix", {"sigma": 1.0}, order="stjärnfix")
    for _ in range(12):
        g.tick()
    g.invalidate_views()
    assert g.active_suggestion() and "förslag" in g.rooms().call
    g.command("nej")
    g.invalidate_views()
    assert g.rooms().call is None and _at(g) == "radiohytt"
    _alarm(g)                                           # ett larm inom spärren: lappen är tillbaka, utan ny ringning
    for _ in range(5):
        g.tick()
    assert "larmar" in g.rooms().call


@pytest.mark.parametrize("why", ["suggestion", "telegram"])
def test_suggestions_and_telegrams_call_him_too(why):
    g, reports = _game()
    g.command("gå 4")
    if why == "suggestion":
        assert g.station(NavigationStation).suggest("prov", "nav.suggest.fix", {"sigma": 1.0}, order="stjärnfix")
    else:
        g.say(Role.RADIO, "radio.message", {"text": "PROV", "telegram": 1, "via": "mast", "telegram_kind": "telegram"},
              alarm=True)
    for _ in range(12):
        g.tick()
    call = next(r for r in reports if r.type == "off.call_room")
    assert ("förslag" if why == "suggestion" else "telegram från staben") in call.text and g.time_scale == 1


def test_nobody_calls_him_in_the_central_or_when_he_is_looking_out():
    for room, depth in (("gå centralen", 60.0), ("gå tornet", 12.0)):
        g, reports = _game()
        g.command(room)
        g.boat.state.depth = depth
        _alarm(g)
        for _ in range(4):
            g.tick()
        assert not any(r.type == "off.call_room" for r in reports), room


def test_silence_in_the_boat_stops_the_cards():
    g, reports = _game("ovning")
    g.command("mässen")
    xo = g.station(FirstOfficer)
    g.station(OfficerStation).hushed = True
    g.command("spela vidare")
    table = [list(p) for p in xo.cards.table]
    hands = [len(h) for h in xo.cards.hands]
    g.command("lägg 1")
    for _ in range(3):
        xo._mess_update()
    assert [list(p) for p in xo.cards.table] == table and [len(h) for h in xo.cards.hands] == hands
    for _ in range(4):
        g.tick()
    assert any(r.type == "mess.refused" and "Tystnad" in r.text for r in reports)


# ------------------------------------------------------------------ det som märks
def test_what_is_felt_comes_from_the_boats_own_state():
    g, _ = _game()
    g.command("gå 1")
    own = g.boat
    own.sys.pitch_dyn = 12.0
    assert "tilt.bow" in _senses(g)
    own.sys.pitch_dyn = -12.0
    assert "tilt.stern" in _senses(g)
    own.sys.pitch_dyn = 5.0 - own.sys.trim.pitch
    assert not {"tilt.bow", "tilt.stern"} & _senses(g)
    own.state.speed, own.sys.propulsion, own.sys.reactor = 6.0, "turbine", "online"
    assert "turbine" in _senses(g)
    own.sys.propulsion = "electric"
    assert "electric" in _senses(g) and "turbine" not in _senses(g) and "dim" not in _senses(g)
    own.sys.reactor = "scram"
    assert "dim" in _senses(g)
    own.alert("hull.groan")
    g.tick()
    assert "groan" in _senses(g) and "skrovknak" in {c.name for c in g.rooms().cues}
    g.station(OfficerStation).hushed = True
    assert "hush" in _senses(g)
    g.world.env.sea_state = 5
    own.state.depth, own.heave_amp_m = 10.0, 1.2
    assert "sea" in _senses(g)


def test_sounds_through_the_hull_have_no_bearings_and_only_strong_pings():
    g, _ = _game()
    g.command("gå 1")
    sonar = g.station(SonarRoom)
    sonar._pings["okänd1"] = {"last": g.now, "rl": 130.0}
    assert "ping" not in _senses(g)
    sonar._pings["okänd1"]["rl"] = 143.0
    assert "ping" in _senses(g)
    _charge(g, 0.1)
    assert "charge" in _senses(g)
    assert any(c.name == "dan" for c in g.rooms().cues)
    for s in g.rooms().senses:
        assert not re.search(r"\d", s.text), s


def _charge(g, nm, level=acoustics.EXPLOSION_REAL):
    s = g.boat.state
    g.world.emit(Transient("explosion", s.x + nm, s.y, 80.0, level, "DD1", g.now))
    g.tick()
    g.tick()


@pytest.mark.parametrize("kn", [4.0, 12.0, 20.0])
@pytest.mark.parametrize("nm,shakes", [(0.027, True), (0.081, True), (0.7, False), (1.5, False), (3.0, False)])
def test_a_charge_shakes_the_boat_only_when_it_is_near(nm, shakes, kn):
    """50 m, 150 m och långt bort. En skarp laddning långt bort hörs som en liten: samma tröskel för alla slag, aldrig
    starkare längre bort, och vårt eget buller i fart gör inte tryckvågen svagare."""
    g, _ = _game()
    g.boat.sys.propulsion = "turbine"
    s = g.boat.state
    s.depth, s.speed = 60.0, kn
    s.ordered_depth, s.ordered_speed = 60.0, kn
    g.tick()
    _charge(g, nm)
    g.invalidate_views()
    text = next(s.text for s in g.rooms().senses if s.key == "charge")
    assert ("skakar" in text) is shakes, text
    assert next(c.level for c in g.rooms().cues if c.name == "dan") == (1.0 if shakes else 0.4)


def test_the_glows_on_the_strip():
    g, _ = _game()
    assert g.rooms().glows == ()
    g.station(TorpedoRoom).tubes[0].loading = "53-61"
    g.boat.sys.dmg.leaks.append(Leak(compartment=6, kind="rör"))
    g.invalidate_views()
    assert {(x.room, x.level) for x in g.rooms().glows} == {("torpedrum", "warn"), ("maskinrum", "alarm")}
    from sim.events import TelegramReceived
    g.bus.publish(TelegramReceived(g.now, "PROV", "telegram", 1))
    assert ("radiohytt", "dot") in {(x.room, x.level) for x in g.rooms().glows}


def test_every_compartment_of_the_hull_is_in_a_room():
    from sim.damage import COMPARTMENTS
    assert [rooms.compartment_room(n) for n, *_ in COMPARTMENTS] == [
        "torpedrum", "kojer", "central", "radiohytt"] + ["maskinrum"] * 5


def test_the_cues_are_the_clients_sounds():
    """Varje namn i `Cue` finns i klientens `AVDELNINGSLJUD`, med eget i blandningen eller ett skäl till varför inte;
    och allt i blandningen kommer från ett `Cue`. Inget namn får stå så att provet inte ser det."""
    ts = (ROOT / "web/client/src/ljud/avdelning.ts").read_text()
    names = set(re.findall(r"^  (\w+): [se]\(", ts, re.M))
    mix = set(json.loads((ROOT / "web/client/src/ljud/rumsmix.json").read_text()))
    room = (ROOT / "web/client/src/ljud/rum.ts").read_text()
    elsewhere = set(re.findall(r'^  (\w+): "', room[room.index("ANNANSTANS"):], re.M))
    src = "".join(p.read_text() for p in (ROOT / "sim/stations").rglob("*.py"))
    used = set()
    for arg in re.findall(r"\bCue\(([^,()]+)", src):
        table = re.fullmatch(r"(\w+)\[\w+\]", arg.strip())
        found = re.findall(r'"(\w+)"', arg) if table is None else \
            re.findall(r': "(\w+)"', re.search(rf"^{table[1]} = \{{(.*?)\}}", src, re.M | re.S)[1])
        assert found, f"Cue({arg}: namnet syns inte"
        used |= set(found)
    assert used <= names and mix <= names and not mix & elsewhere
    assert used <= mix | elsewhere, used - mix - elsewhere
    assert mix <= used, mix - used
    assert names == mix | elsewhere, names - mix - elsewhere


def test_the_mess_is_heard_until_the_boat_is_silent():
    g, _ = _game()
    g.command("gå kojerna")
    cues = lambda: {c.name for c in g.rooms().cues}  # noqa: E731
    assert "sorl" in cues()
    g.command("mässen")
    assert {"sorl", "kort_blandas", "kort_laggs"} <= cues()
    from sim.stations.officer import OfficerStation
    g.station(OfficerStation).hushed = True
    g.invalidate_views()
    assert "sorl" not in cues()
    for _ in range(130):
        g.tick()
    assert "kort_blandas" not in cues()


# ------------------------------------------------------------------ över nätet och i sparfilen
def test_the_rooms_go_over_the_wire_and_never_name_the_truth():
    g, _ = _game("konvoj", 2)
    far = RemoteGame.local(g)
    ids = [v.id for v in g.world.contacts]
    for room in ("gå 1", "gå 2", "gå 4", "gå 5", "gå tornet"):
        far.command(room)
        for _ in range(20):
            far.tick()
        v = far.rooms()
        assert v == g.rooms() and v.at != "central"
        text = wire.dumps(v)
        assert not any(f'"{i}"' in text for i in ids)


def test_the_place_is_saved_with_the_boat():
    g, _ = _game()
    g.command("gå 5")
    b = Game.from_state(g.to_state())
    assert _at(b) == "maskinrum" and b.rooms().at == "maskinrum" and b.time_scale == REST_SCALE
    b.command("gå centralen")
    assert b.time_scale == 1


def test_a_boat_saved_before_the_rooms_goes_on():
    """En sparfil utan rummens fält läses utan migrering: kaptenen är där han var, och båten går vidare."""
    g, _ = _game()
    for _ in range(30):
        g.tick()
    state = g.to_state()
    from sim import state as st
    text = __import__("json").dumps(state)
    for name in ("scale_before", "called_t", "call_data", "groan_t"):
        assert f'"{name}"' not in text, name            # orörda fält skrivs inte: filen ser ut som en äldre
    assert state["version"] == st.FORMAT_VERSION == 5
    b = Game.from_state(state)
    assert _at(b) == "central"
    b.command("gå 1")
    for _ in range(30):
        b.tick()
    assert _at(b) == "torpedrum"


def test_reading_the_rooms_does_not_change_the_game():
    a, ra = _game("jagad", 3)
    b, rb = _game("jagad", 3)
    for _ in range(300):
        a.tick()
        a.rooms()
        b.tick()
    assert [(r.type, r.text) for r in ra] == [(r.type, r.text) for r in rb]


def test_every_text_has_no_numbers_and_the_new_report_has_russian():
    for key, f in rooms.TEXT.items():
        if "." in key and key.split(".")[0] in ("torp", "eng", "dmg", "radio", "tower"):
            continue                    # rummets egna rader (tuberna har nummer), prövade för sig
        for d in ({"fast": True, "room": "maskinrum", "scram": True, "surfaced": True, "near": True},
                  {"fast": False, "room": "torpedrum", "scram": False, "surfaced": False, "near": False}):
            assert not re.search(r"\d", f(d)), key
    assert "off.call_room" in phrases.RU_PHRASES
