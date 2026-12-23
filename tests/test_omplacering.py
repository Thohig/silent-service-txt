"""Omplaceringen genom omröstning (planens A4): radions order och stabens fråga, reglerna och skydden med tre och fyra
kaptener, ordern ut, spärren och beskedet i lobbyn."""
import asyncio
import contextlib
import json
import random
import time

import pytest
from test_omraden import lobby  # noqa: F401  (fixturen)
from test_spela_upp import _tool
from websockets.sync.client import connect as ws_connect

from server.admin import _ban_line
from server.app import Server
from server.granser import Guard
from server.handelser import recent, short
from server.omplacering import HOUR_S, NEW_S, VOTE_S, passes
from server.omrade import Area, area_path
from server import sparande
from server.sparrar import Bans
from server.spelare import new_key, owner
from sim import phrases
from sim.dispatch import SentReport, report_text
from sim.events import ReportDelivered
from sim.stations.radio import RadioStation
from sim.stations.radio.moves import REFUSED

ORIGIN = "https://thohig.github.io"


class Clock:
    """Verklig tid för reglerna, som testet ställer."""

    def __init__(self):
        self.now = 1_800_000_000.0

    def __call__(self):
        return self.now


class Sea:
    """Ett område med `n` kaptener (plats 0 …), rapporterna till var och en, och ramarna till lobbyn."""

    def __init__(self, tmp_path, n: int, key: str = "norska", old: bool = True):
        self.root, self.key = tmp_path, key
        self.a = Area(key, area_path(tmp_path, key), seed=5, now=0.0)
        self.clock = self.a.moves.clock = Clock()
        self.t, self.lobby = 0.0, []
        self.heard: dict[int, list] = {}
        self.keys = [new_key() for _ in range(n)]
        for i, k in enumerate(self.keys):
            self.a.enter(i, k, f"{i}" * 24)
            assert self.a.conns[i].n == i
            self.heard[i] = []
            self.a.room.games[i].bus.subscribe(ReportDelivered, _Heard(self.heard[i]))
        self.run(12)                                # ordern vid inträdet (9.2) är framme
        for h in self.heard.values():
            h.clear()
        if old:
            self.clock.now += NEW_S

    def name(self, i: int) -> str:
        return self.a.room.games[i].scenario.boat_name

    def radio(self, i: int) -> RadioStation:
        return self.a.room.games[i].station(RadioStation)

    def say(self, i: int, text: str) -> None:
        self.a.message(i, json.dumps({"op": "command", "a": [text]}))

    def steps(self, n: int = 1) -> None:
        for _ in range(n):
            self.t += 0.1
            self.lobby += [f for f in self.a.frame(self.t) if f[1] in ("m", "f")]

    def run(self, game_s: int) -> None:
        """Spelsekunder i takt 1."""
        end = self.a.room.games[0].now + game_s
        while self.a.room.games[0].now < end:
            self.t += 0.9
            for c in list(self.a.conns):
                self.a.touch(c)
            self.lobby += [f for f in self.a.frame(self.t) if f[1] in ("m", "f")]

    def request(self, i: int, target: int) -> None:
        """Begäran är framme hos staben: sändningen prövas för sig (`test_the_request_is_sent…`)."""
        self.radio(i)._move_sent = self.name(target)
        self.steps()

    def asked(self, i: int) -> str | None:
        return self.radio(i)._staff_ask

    def refusal(self, i: int, target: int) -> str | None:
        return self.a.moves.reason(i, self.name(target))

    def log(self) -> list[dict]:
        return list(recent(self.root, slag="omplacering"))

    def types(self, i: int) -> list[str]:
        return [r.type for r in self.heard[i]]

    def decisions(self) -> list[dict]:
        return [json.loads(t) for _, k, t in self.lobby if k == "m"]


class _Heard:
    def __init__(self, out):
        self.out = out

    def __call__(self, e):
        self.out.append(e.report)


# ---------------------------------------------------------------------- beslutet
@pytest.mark.parametrize("votes, ok", [([True], False), ([True, True], True), ([True, True, False], True), ([True, False], False),
                                       ([True, True, False, False], False), ([True] * 4 + [False] * 2, True)])
def test_two_yes_and_two_thirds_of_the_answers(votes, ok):
    assert passes(votes) is ok


def test_three_captains_the_request_and_one_yes_is_enough(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    assert s.asked(2) == s.name(1) and s.asked(0) is None and s.asked(1) is None
    s.say(2, "staben ja")
    s.steps()
    assert s.decisions() == [{"spelare": owner(s.keys[1])}] and s.a.moves.vote is None
    rows = s.log()
    assert [r["vad"] for r in rows] == ["begaran", "rost", "utfall"]
    assert rows[0]["spelare"] == short(owner(s.keys[0])) and rows[0]["adress"] == "0" * 16
    assert rows[0]["mot"] == short(owner(s.keys[1])) and rows[0]["mot_adress"] == "1" * 16
    assert rows[1]["spelare"] == short(owner(s.keys[2])) and rows[1]["svar"] == "ja"
    assert (rows[2]["ja"], rows[2]["nej"], rows[2]["omplaceras"]) == (2, 0, True)
    assert not any(k in json.dumps(rows) for k in s.keys)               # aldrig nycklarna


def test_three_captains_one_no_and_nothing_happens(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    s.say(2, "staben nej")
    s.run(30)
    assert not s.decisions() and s.a.moves.vote is None and not s.a.room.games[1].over
    assert s.log()[-1]["omplaceras"] is False
    assert not any(t.startswith(("radio.telegram", "radio.message")) for t in s.types(0))      # ingen får veta utfallet


@pytest.mark.parametrize("answers, ok", [(("ja", "ja"), True), (("ja", "nej"), True), (("nej", "nej"), False)])
def test_four_captains(tmp_path, answers, ok):
    s = Sea(tmp_path, 4)
    s.request(0, 1)
    s.say(2, f"staben {answers[0]}")
    s.steps()
    assert s.a.moves.vote is not None                                   # alla har inte svarat än
    s.say(3, f"staben {answers[1]}")
    s.steps()
    assert bool(s.decisions()) is ok


def test_the_time_runs_out_and_the_silent_do_not_count(tmp_path):
    s = Sea(tmp_path, 4)
    s.request(0, 1)
    s.say(2, "staben ja")
    s.steps()
    s.clock.now += VOTE_S - 1
    s.steps()
    assert not s.decisions() and s.asked(3) == s.name(1)
    s.clock.now += 1
    s.steps()
    assert s.decisions() and s.asked(3) is None                         # två ja av två svar
    s.say(3, "staben nej")                                              # för sent
    s.steps(10)
    assert len([r for r in s.log() if r["vad"] == "rost"]) == 1


# ---------------------------------------------------------------------- två nätadresser (kaptenens beslut 2026-12-22)
def _homes(s: Sea, *ips: str) -> None:
    """Kaptenernas adresser, hashade som lobbyn gör det."""
    guard = Guard(b"salt" * 8)
    for i, ip in enumerate(ips):
        s.a.addrs[i] = guard.address(ip)


V6 = "2001:db8:1:2::"


@pytest.mark.parametrize("ips, ok", [
    (("203.0.113.5", "198.51.100.1", "203.0.113.5"), False),            # den som begär och den som svarar i samma hem
    ((V6 + "a", "198.51.100.1", V6 + "ffff:1"), False),                 # samma IPv6-nät (/64), två datorer
    (("203.0.113.5", "198.51.100.1", "::ffff:203.0.113.5"), False),     # samma IPv4, skriven som IPv6
    (("203.0.113.5", "198.51.100.1", "203.0.113.6"), True),
    ((V6 + "a", "198.51.100.1", "2001:db8:1:3::a"), True),
    (("203.0.113.5", "198.51.100.1", "198.51.100.1"), True)])           # den utpekades adress spelar ingen roll
def test_the_yes_must_come_from_two_addresses(tmp_path, ips, ok):
    s = Sea(tmp_path, 3)
    _homes(s, *ips)
    s.say(0, f"begär omplacering {s.name(1)}")
    s.request(0, 1)
    s.say(2, "staben ja")
    s.steps()
    assert bool(s.decisions()) is ok and s.a.moves.vote is None
    row = s.log()[-1]
    assert (row["ja"], row["nej"], row["omplaceras"], row.get("skal")) == (2, 0, ok, None if ok else "samma_adress")
    s.run(20)
    if not ok:                                                          # ingen får veta något, som när rösterna inte räcker
        assert not any(t.startswith(("radio.telegram", "radio.message")) for i in (0, 1) for t in s.types(i))
        assert s.refusal(2, 1) == "provad"
    assert not any(ip in line for f in tmp_path.rglob("*.jsonl") for line in f.read_text().splitlines() for ip in ips)


def test_two_in_the_same_home_need_a_yes_from_another(tmp_path):
    for third, ok in (("staben ja", True), ("staben nej", False)):
        s = Sea(tmp_path / third[-3:].strip(), 4)
        _homes(s, "203.0.113.5", "198.51.100.1", "203.0.113.5", "192.0.2.7")
        s.request(0, 1)
        s.say(2, "staben ja")
        s.say(3, third)
        s.steps()
        assert bool(s.decisions()) is ok                                # två ja av tre räcker annars
        assert s.log()[-1].get("skal") == (None if ok else "samma_adress")


def test_too_few_votes_is_the_reason_before_the_address(tmp_path):
    s = Sea(tmp_path, 3)
    _homes(s, *["203.0.113.5"] * 3)
    s.request(0, 1)
    s.say(2, "staben nej")
    s.steps()
    assert s.log()[-1]["skal"] == "roster"


def test_the_vote_counts_from_where_it_was_given(tmp_path):
    """Adressen tas när ordern ges: den som sedan tappar förbindelsen eller kommer tillbaka från en annan adress räknas
    därifrån, åt båda hållen."""
    guard = Guard(b"salt" * 8)
    s = Sea(tmp_path / "a", 4)
    _homes(s, "203.0.113.5", "198.51.100.1", "192.0.2.7", "192.0.2.8")
    s.say(0, f"begär omplacering {s.name(1)}")
    s.a.leave(0)                                                        # begäran sänds medan kaptenen är borta
    s.request(0, 1)
    s.say(2, "staben ja")
    s.a.leave(2)                                                        # borta innan staben läst svaret
    s.steps()
    s.say(3, "staben ja")
    s.a.leave(3)
    s.steps()
    assert s.decisions() == [{"spelare": owner(s.keys[1])}]
    assert [r["adress"] for r in s.log() if r["vad"] == "rost"] == [guard.address(ip)[:16] for ip in ("192.0.2.7", "192.0.2.8")]

    s = Sea(tmp_path / "b", 4)
    _homes(s, "203.0.113.5", "198.51.100.1", "203.0.113.5", "192.0.2.8")
    s.say(0, f"begär omplacering {s.name(1)}")
    s.a.leave(0)
    s.a.enter(0, s.keys[0], guard.address("192.0.2.99"))                # ett annat nät efter begäran
    s.say(0, "läget")
    s.request(0, 1)
    s.say(2, "staben ja")
    s.a.leave(2)
    s.a.enter(2, s.keys[2], guard.address("192.0.2.98"))
    s.steps()
    s.say(3, "staben nej")
    s.steps()
    assert not s.decisions() and s.log()[-1]["skal"] == "samma_adress"


def test_an_unknown_address_is_not_one_of_the_two(tmp_path):
    s = Sea(tmp_path, 3)
    s.a.addrs[0] = None
    s.request(0, 1)
    s.say(2, "staben ja")
    s.steps()
    assert not s.decisions() and s.log()[-1]["skal"] == "samma_adress"


def test_the_address_is_not_saved_with_the_area(tmp_path):
    s = Sea(tmp_path, 4)
    _homes(s, *(f"192.0.2.{i}" for i in range(4)))
    s.say(0, f"begär omplacering {s.name(1)}")
    s.request(0, 1)
    s.say(2, "staben ja")
    s.steps()
    assert s.a.moves.vote is not None
    s.a.save()
    text = json.dumps(sparande.read(area_path(tmp_path, s.key)), default=str)
    assert not any(h[:12] in text for h in s.a.addrs.values())


def test_nobody_answers_and_nothing_happens(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    s.clock.now += VOTE_S
    s.steps()
    assert not s.decisions() and s.log()[-1]["ja"] == 1


def test_too_few_captains(tmp_path):
    s = Sea(tmp_path, 2)
    assert s.refusal(0, 1) == "fa"
    s.request(0, 1)
    assert s.a.moves.vote is None and s.log()[-1]["nekad"] == "fa"
    s.say(0, f"begär omplacering {s.name(1)}")
    s.run(20)
    assert any("minst tre" in r.text for r in s.heard[0])
    three = Sea(tmp_path / "b", 3)
    three.a.leave(2)                                                    # en frånvarande kapten räknas inte
    assert three.refusal(0, 1) == "fa"


# ---------------------------------------------------------------------- skydden
def test_the_guards(tmp_path):
    s = Sea(tmp_path, 4, old=False)
    assert s.refusal(0, 1) == "ny"
    s.clock.now += NEW_S
    assert s.refusal(0, 1) is None and s.refusal(0, 0) == "sjalv"
    assert s.a.moves.reason(0, "B-999") == "okand"
    s.request(0, 1)
    s.say(2, "staben nej")
    s.say(3, "staben nej")
    s.steps()
    assert s.refusal(0, 2) == "timme" and s.refusal(2, 1) == "provad" and s.refusal(2, 3) is None
    s.clock.now += HOUR_S
    assert s.refusal(0, 1) is None


def test_the_limits_survive_a_restart(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    s.a.save()
    b = Area(s.key, area_path(tmp_path, s.key), seed=5, now=0.0)
    b.moves.clock = s.clock
    assert b.moves.vote is None and b.room.games[2].station(RadioStation)._staff_ask is None   # avbruten
    for i, k in enumerate(s.keys):
        b.enter(i, k)
    assert b.moves.reason(0, s.name(2)) == "timme" and b.moves.reason(2, s.name(1)) == "provad"


def test_a_moved_captain_neither_requests_nor_votes(tmp_path):
    s = Sea(tmp_path, 4)
    s.a.leave(3)
    s.a.enter(3, s.keys[3], barred=s.clock.now + HOUR_S)
    assert s.refusal(3, 1) == "omplacerad"
    s.request(0, 1)
    assert s.asked(3) is None and s.asked(2) is not None
    s.clock.now += HOUR_S
    assert s.refusal(3, 0) is None


def test_a_second_request_waits_silently(tmp_path):
    s = Sea(tmp_path, 4)
    s.request(0, 1)
    s.request(2, 3)
    assert s.a.moves.vote.boat == s.name(1) and s.asked(0) is None and s.refusal(3, 0) is None
    s.say(2, "staben nej")
    s.say(3, "staben nej")
    s.steps(2)
    assert s.a.moves.vote.boat == s.name(3) and s.asked(0) == s.asked(1) == s.name(3)


def test_a_waiting_request_falls_when_its_captain_is_moved(tmp_path):
    s = Sea(tmp_path, 4)
    s.request(0, 1)
    s.request(1, 0)
    s.say(2, "staben ja")
    s.say(3, "staben ja")
    s.steps(2)
    assert s.decisions() == [{"spelare": owner(s.keys[1])}]
    assert s.a.moves.vote is None and not s.a.moves.waiting and s.asked(2) is None
    row = s.log()[-1]
    assert row["nekad"] == "omplacerad" and row["spelare"] == short(owner(s.keys[1]))


def test_a_waiting_request_falls_when_its_captain_leaves(tmp_path):
    s = Sea(tmp_path, 5)
    s.request(0, 1)
    s.request(2, 3)
    s.a.give_up(owner(s.keys[2]))
    s.say(3, "staben nej")
    s.say(4, "staben nej")
    s.steps(2)
    assert s.a.moves.vote is None and not s.a.moves.waiting and s.asked(4) is None
    assert s.log()[-1]["nekad"] == "borta"


def test_an_asked_captain_who_leaves_is_not_waited_for(tmp_path):
    s = Sea(tmp_path, 5)
    s.request(0, 1)
    s.a.leave(3)                                                        # bara förbindelsen: han kan komma tillbaka
    s.a.give_up(owner(s.keys[2]))
    s.say(4, "staben ja")
    s.steps()
    assert s.a.moves.vote is not None and not s.decisions()
    s.a.give_up(owner(s.keys[3]))
    s.steps()
    assert s.a.moves.vote is None and s.decisions() == [{"spelare": owner(s.keys[1])}]


def test_the_target_leaves_and_the_vote_is_void(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    s.a.give_up(owner(s.keys[1]))
    s.steps()
    assert s.a.moves.vote is None and s.asked(2) is None and s.log()[-1]["avbruten"] and not s.decisions()


# ---------------------------------------------------------------------- radion
def test_the_target_hears_nothing_and_a_plain_yes_is_no_vote(tmp_path):
    s = Sea(tmp_path, 3)
    s.request(0, 1)
    s.run(30)
    assert not any("OMPLACER" in (r.text + str(r.data)).upper() for r in s.heard[1])
    assert any(s.name(1) in r.text and "Instämmer ni" in r.text for r in s.heard[2])
    s.say(2, "ja")
    s.say(2, "nej")
    s.steps(5)
    assert s.asked(2) == s.name(1) and s.a.moves.vote.votes == {owner(s.keys[0]): True}
    assert "Staben frågar" in str(s.a.room.games[2].overview()) and "Staben frågar" not in str(s.a.room.games[1].overview())
    s.say(1, "staben ja")                                               # den som inte är frågad
    s.run(20)
    assert any("väntar inte" in r.text for r in s.heard[1])


def test_the_order_is_refused_without_the_server_and_outside_the_world():
    from sim.game import Game
    from sim.scenario import SCENARIOS
    g = Game(SCENARIOS["ovning"].build(random.Random(1)), seed=1)
    out: list = []
    g.bus.subscribe(ReportDelivered, _Heard(out))
    g.command("begär omplacering B-130")
    for _ in range(20):
        g.tick()
    assert any(r.type == "radio.refused" and "världens hav" in r.text for r in out)


def test_the_request_is_sent_at_the_next_window_with_the_usual_risk(tmp_path):
    s = Sea(tmp_path, 3)
    r, g = s.radio(0), s.a.room.games[0]
    s.say(0, f"begär omplacering {s.name(1)}")
    s.say(0, f"begär omplacering {s.name(2)}")                          # en i taget
    s.run(40)
    assert r._move == s.name(1) and {"radio.move.queued", "radio.refused"} <= set(s.types(0))
    assert not s.log() and "Begäran" in str(g.overview())
    g.boat.state.depth = g.boat.state.ordered_depth = 15.0
    g.boat.state.speed = g.boat.state.ordered_speed = 4.0
    r.windows = [g.now + 5, *r.windows]
    for _ in range(60):
        s.run(10)
        if s.a.moves.vote is not None:
            break
    assert s.a.moves.vote is not None and r._move is None
    sending = next(x for x in s.heard[0] if x.type == "radio.sending")
    risk, _ = r.risk(sending.data["seconds"])
    assert sending.data["kind"] == "move" and sending.data["risk"] == risk
    assert sending.data["groups"] == r.draft("short").groups + 1


def test_the_text_of_the_request():
    text = report_text(SentReport(0, "move", (10.0, 12.0, 0.5), move="B-130"))
    assert text.startswith("TILL HUVUDSTABEN. EGET LÄGE") and text.endswith("BEGÄR OMPLACERING AV B-130.")


def test_every_phrase_is_spoken_in_russian_without_latin():
    data = {"radio.move.queued": {"boat": "B-130", "clock": "12.00"}, "radio.move.up": {"boat": "B-130"},
            "radio.vote": {"boat": "B-130", "yes": True}}
    for t, d in data.items():
        text = phrases.RU_PHRASES[t](d)
        assert text and not any("a" <= c <= "z" for c in text.lower()), t
    assert set(REFUSED) == {"sjalv", "fa", "okand", "ny", "timme", "provad", "omplacerad"}


# ---------------------------------------------------------------------- ordern ut
def _until_gone(s: Sea) -> dict:
    for _ in range(600):
        s.steps()
        posts = [json.loads(t) for _, k, t in s.lobby if k == "f"]
        if posts:
            return posts[0]
    raise AssertionError("båten kom inte iväg")


def test_the_boat_is_ordered_out_and_keeps_its_patrol(tmp_path):
    s = Sea(tmp_path, 3)
    g = s.a.room.games[1]
    g.boat.sys.health["radio"] = 0.7
    until = s.clock.now + HOUR_S
    s.a.moves.go(owner(s.keys[1]), "clyde", until)
    post = _until_gone(s)
    bag = post["bag"]
    assert post["owner"] == owner(s.keys[1]) and (bag["from"], bag["to"], bag["moved"]) == ("norska", "clyde", until)
    assert bag["name"] == s.name(1) and bag["health"]["radio"] >= 0.7
    order = next(r.data["text"] for r in s.heard[1] if "OMPLACERAS" in r.data.get("text", ""))
    assert "FIRTH OF CLYDE" in order and "BEGÄR" not in order and s.name(0) not in order
    assert not any("OMPLACERAS" in str(r.data) for i in (0, 2) for r in s.heard[i])
    assert s.log()[-1]["vad"] == "utford" and s.log()[-1]["till"] == "clyde"


def test_a_resting_boat_without_its_captain_goes_too(tmp_path):
    s = Sea(tmp_path, 4)
    s.a.leave(1, grace=False)
    s.a.room.rest(1)
    assert s.a.room.seats[1].resting
    s.a.moves.go(owner(s.keys[1]), "clyde", s.clock.now + HOUR_S)
    assert _until_gone(s)["bag"]["to"] == "clyde"


def test_the_replay_follows_the_vote_and_the_order(tmp_path):
    """Uppspelningen ur en sparfil ger samma rapporter som servern gav: beskedet, frågan, rösten och ordern ut."""
    s = Sea(tmp_path, 3)
    up = _tool()
    s.a.save()
    first = up.read_area(area_path(tmp_path, s.key))
    before = [len(s.heard[i]) for i in range(3)]
    s.say(0, f"begär omplacering {s.name(1)}")
    s.run(5)
    s.request(0, 1)
    s.run(5)
    s.say(2, "staben ja")
    s.run(5)
    s.a.moves.go(owner(s.keys[1]), "clyde", s.clock.now + HOUR_S)
    s.run(20)
    s.a.save()
    last = up.read_area(area_path(tmp_path, s.key))
    rows = [r for r in last.state["journal"] if r[0] > first.seq]
    assert {"omplacering", "fraga", "stabspost", "omplacerad"} <= {r[3] for r in rows}
    rp = up.Replay(up.open_room(first), rows, [], quiet=True)
    assert rp.run(last.sea_s) == "framme" and rp.compare(last) == []
    for i in range(3):
        assert [r.text for n, _, r, _ in rp.reports if n == i] == [r.text for r in s.heard[i][before[i]:]]


# ---------------------------------------------------------------------- lobbyn
def test_a_ban_from_one_sea_leaves_the_others_open(tmp_path):
    clock = Clock()
    b, h = Bans(tmp_path, clock), owner(new_key())
    ban = b.add("spelare", short(h), HOUR_S, "x", "norska")
    b.add("spelare", short(h), 2 * HOUR_S, "x", "clyde")
    assert b.match("spelare", h) is None and b.match("spelare", h, "norska") == ban and b.match("spelare", h, "karibien") is None
    again = Bans(tmp_path, clock)
    assert again.match("spelare", h, "norska") is not None and again.moved_until(h) == clock.now + 2 * HOUR_S
    assert "från norska" in _ban_line(ban.__dict__)
    clock.now += HOUR_S
    assert again.match("spelare", h, "norska") is None


def test_the_lobby_bans_and_chooses_a_neighbour_with_room(tmp_path, monkeypatch):
    srv, h = Server(data=tmp_path), owner(new_key())
    to, until = srv._moved("norska", h)
    assert to == "nord3" and abs(until - time.time() - HOUR_S) < 5
    assert srv.bans.match("spelare", h, "norska") is not None and srv.bans.match("spelare", h) is None
    monkeypatch.setattr(srv.areas, "has_room", lambda k: k == "clyde")
    assert srv._moved("norska", h)[0] == "clyde"
    monkeypatch.setattr(srv.areas, "has_room", lambda k: False)         # fullt överallt: den närmaste, vid kanten
    assert srv._moved("norska", h)[0] == "nord3"
    assert srv._moved("karibien", h)[0] == "clyde"


class _Ws:
    def __init__(self):
        self.sent, self.closed = [], None

    async def send(self, text):
        self.sent.append(json.loads(text))

    async def close(self, code=1000, reason=""):
        self.closed = (code, reason)


@pytest.mark.parametrize("room", [True, False])
def test_the_captain_rides_along_or_goes_to_the_menu(tmp_path, monkeypatch, room):
    async def main():
        srv, ws, h = Server(data=tmp_path), _Ws(), owner(new_key())
        monkeypatch.setattr(srv.areas, "has_room", lambda k: room)
        srv.area_conns[1] = ws
        bag = {"from": "norska", "to": "clyde", "mode": "djupt", "hours": 72.0, "detected": False, "seed": 3, "name": "B-130",
               "hull": 1.0, "health": {}, "cap": {}, "eroded_db": 0.0, "sea_h": 38.0, "fired": 0, "bound": None,
               "armament": None, "moved": time.time() + HOUR_S}
        assert srv._departed(1, {"id": "x", "owner": h, "bag": bag})
        await asyncio.sleep(0.05)
        return ws, srv.crossings.posts["x"]
    ws, post = asyncio.run(main())
    if room:
        assert ws.sent[0]["overfart"]["omplacerad"]["omrade"] == "norska" and "omplacerat B-130" in ws.sent[0]["overfart"]["rader"][0]
        assert ws.closed[0] == 1000
    else:
        assert ws.sent[0]["error"].startswith("Omplacerad från Norska havet, åter tidigast ") and post.get("full")
        assert ws.sent[0]["omplacerad"]["bat"] == "B-130" and ws.sent[0]["omplacerad"]["vart"] == "clyde"
        assert ws.closed[0] == 1008


@pytest.mark.slow
def test_a_moved_captain_is_refused_that_sea_and_let_in_to_another(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    srv.bans.add("spelare", short(owner(key)), HOUR_S, "omplacerad", "karibien")

    def first(area):
        with ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None) as ws:
            ws.send(json.dumps({"op": "enter", "area": area, "player": key}))
            return json.loads(ws.recv(timeout=60))
    msg = first("karibien")
    assert msg["error"].startswith("Omplacerad från Karibien, åter tidigast") and msg["omplacerad"]["omrade"] == "karibien"
    assert "hello" in first("clyde")


@pytest.mark.slow
def test_three_captains_vote_through_the_server(lobby, monkeypatch):  # noqa: F811
    """Hela vägen: rösten i områdets process, spärren i lobbyn, ordern tillbaka och överfarten."""
    from server import granser
    for limit in ("KEYS_PER_NET", "BOATS_PER_ADDRESS", "NEW_KEYS_PER_HOUR"):
        monkeypatch.setattr(granser, limit, 10)
    addr, srv, root = lobby
    a = Area("norska", area_path(root, "norska"), seed=5, now=0.0)
    keys = [new_key() for _ in range(3)]
    for i, k in enumerate(keys):
        a.enter(i, k)
    a.moves.since = {}
    r = a.room.games[0].station(RadioStation)                           # begäran är framme när alla är inne
    r._tx = SentReport(r.now, "move", (1.0, 1.0, 1.0), move=a.room.games[1].scenario.boat_name)
    r._tx_start, r.tx_done_t = r.now, r.now + 20
    st = a.room.games[0].boat.state                                     # på periskopdjup, med masten uppe
    st.depth = st.ordered_depth = 15.0
    for i in range(3):
        a.leave(i, grace=False)
    a.save()
    with contextlib.ExitStack() as stack:
        conns = [stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None,
                                                additional_headers={"X-Forwarded-For": f"203.0.113.{i}"}))   # var sitt hem
                 for i, _ in enumerate(keys)]
        for ws, k in zip(conns, keys):
            ws.send(json.dumps({"op": "enter", "area": "norska", "player": k, "igen": True}))
            assert "hello" in json.loads(ws.recv(timeout=60))
        end, asked, sailed = time.monotonic() + 90, False, None
        while time.monotonic() < end and sailed is None:
            for i in (2, 1, 0):
                try:
                    msg = json.loads(conns[i].recv(timeout=0.2))
                except TimeoutError:
                    continue
                if i == 2 and not asked and "INSTÄMMER NI" in json.dumps(msg, ensure_ascii=False).upper():
                    conns[2].send(json.dumps({"op": "command", "a": ["staben ja"]}))
                    asked = True
                if i == 1 and "overfart" in msg:
                    sailed = msg["overfart"]
        assert asked and sailed is not None and sailed["omplacerad"]["omrade"] == "norska"
        assert srv.bans.match("spelare", owner(keys[1]), "norska") is not None
