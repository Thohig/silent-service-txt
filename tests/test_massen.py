"""Mässen och durak (`sim/durak.py`, `sim/stations/mess.py`, planens 5.3): reglerna, att given alltid tar slut,
kaptenens order vid bordet, att tiden går fort och att telefonen, sonar och larmet avbryter, kortspelets egen
slumpström, och att det sparas med spelet."""
import random

import pytest

from sim.durak import CARDS, CAPTAIN, Durak, beats, name, rank, suit
from sim.events import ReportDelivered
from sim.game import Game
from sim.net import Room
from sim.scenario import build_scenario
from sim.stations import FirstOfficer
from sim.stations.mess import MESS_SCALE, PACE_REAL_S


def _cards(g: Durak) -> list[int]:
    return [*g.deck, *(c for h in g.hands for c in h), *(c for p in g.table for c in p)]


# ---------------------------------------------------------------------- reglerna
def test_a_card_beats_a_lower_of_its_suit_or_any_with_trump():
    six_s, ten_s, seven_h = 0, 4, 9 + 1
    assert name(six_s) == "6♠" and name(ten_s) == "10♠" and name(seven_h) == "7♥"
    assert beats(six_s, ten_s, trump=2) and not beats(ten_s, six_s, trump=2)
    assert not beats(six_s, seven_h, trump=2) and beats(six_s, seven_h, trump=1)
    assert not beats(seven_h, six_s, trump=1)            # trumf slås bara med högre trumf


def test_the_deal_gives_six_each_and_the_lowest_trump_attacks():
    for seed in range(40):
        g = Durak.deal(random.Random(seed))
        assert [len(h) for h in g.hands] == [6, 6, 6] and len(g.deck) == CARDS - 18
        assert g.trump_card == g.deck[-1] and sorted(_cards(g)) == list(range(CARDS))
        trumps = [(rank(c), p) for p, h in enumerate(g.hands) for c in h if suit(c) == g.trump]
        if trumps:
            assert g.attacker == min(trumps)[1]
        assert g.defender == (g.attacker + 1) % 3 and g.actor == g.attacker and g.phase == "attack"


@pytest.mark.parametrize("seed", range(0, 300, 7))
def test_every_deal_ends_and_no_card_is_lost(seed):
    g = Durak.deal(random.Random(seed))
    seen = set(range(CARDS))
    for _ in range(1000):
        if g.over:
            break
        before = len(g.table)
        g.move(g.actor)
        assert len(g.table) <= g.limit <= 6
        held = _cards(g)
        assert len(held) == len(set(held)) and set(held) <= seen
        assert before <= len(g.table) or not g.table          # bordet växer, eller omgången är slut
    assert g.over and g.durak in (-1, 0, 1, 2)
    assert sum(bool(h) for h in g.hands) == (0 if g.durak == -1 else 1)


def test_only_ranks_on_the_table_may_be_added_and_only_the_one_on_turn_plays():
    g = Durak.deal(random.Random(5))
    a, d = g.attacker, g.defender
    other = 3 - a - d
    assert not g.can_add(other, g.hands[other][0])            # inte på tur
    assert not g.can_pass(a)                                  # det första kortet läggs alltid
    c = g.hands[a][0]
    g.add(a, c)
    assert g.phase == "defend" and g.actor == d and not g.can_add(a, g.hands[a][0])
    g.take(d)
    assert c in g.hands[d] and g.attacker == (d + 1) % 3      # den som tog upp hoppas över


# ---------------------------------------------------------------------- vid bordet
def _game(seed=1):
    g = Game(build_scenario("ovning", random.Random(seed)), seed=seed)
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _xo(g) -> FirstOfficer:
    return g.station(FirstOfficer)


def _play_along(g, ticks, until_deals=None):
    """Kaptenen spelar: lägsta spelbara kortet, annars ta upp eller klar."""
    for _ in range(ticks):
        if until_deals is not None and _xo(g).cards_played >= until_deals:
            break
        g.tick()
        c = g.status().cards
        if c is None or c.turn in ("vänta", "slut"):
            continue
        ok = [i + 1 for i, p in enumerate(c.playable) if p]
        if c.turn == "försvar":
            g.command(f"slå {ok[0]}" if ok else "ta upp")
        else:
            g.command(f"lägg {ok[0]}" if ok else "klar")


def test_the_captain_goes_to_the_mess_and_starpom_has_the_command_while_time_runs_fast():
    g, reports = _game()
    g.command("mässen")
    g.tick()
    s = g.status()
    assert s.command == "starpom" and s.captain_at == "mess" and s.time_scale == MESS_SCALE
    assert s.cards is not None and len(s.cards.hand) == 6 and s.cards.others == (6, 6)
    for _ in range(10):
        g.tick()
    assert any(r.type == "xo.mess" for r in reports)
    g.command("lämna mässen")
    g.tick()
    s = g.status()
    assert s.captain_at == "cabin" and s.cards is None and s.time_scale == 1
    g.command("mässen")                                       # given ligger kvar där den låg
    g.tick()
    assert g.status().cards is not None and _xo(g).cards_played == 0


def _snap(xo):
    c = xo.cards
    return (tuple(map(tuple, c.table)), tuple(len(h) for h in c.hands), len(c.deck), c.actor, c.phase)


def _gaps(step, g, ticks):
    """Spelsekunderna mellan motspelarnas drag (kaptenen lägger inget)."""
    xo = _xo(g)
    last, t_last, out = _snap(xo), g.now, []
    for _ in range(ticks):
        step()
        s = _snap(xo)
        if s != last:
            out.append(g.now - t_last)
            t_last, last = g.now, s
    return out


def test_the_others_play_at_a_pace_in_real_time_and_wait_for_the_captain():
    g, _ = _game(1)
    for _ in range(10):         # bryggans första rapporter (fartyget som möter oss i fjorden syns från kajen, 7.2)
        g.tick()
    g.command("mässen")
    gaps = _gaps(g.tick, g, PACE_REAL_S * MESS_SCALE + 5)
    assert g.time_scale == MESS_SCALE and gaps == [PACE_REAL_S * MESS_SCALE]     # 2 s i verklig tid, i 60×
    xo = _xo(g)
    for _ in range(3000):
        g.tick()
        if xo.cards.actor == CAPTAIN or xo.cards.over:
            break
    assert xo.cards.actor == CAPTAIN
    table = [list(p) for p in xo.cards.table]
    for _ in range(600):
        g.tick()
    assert [list(p) for p in xo.cards.table] == table         # motspelarna väntar på kaptenen
    g2, _ = _game(3)
    g2.command("mässen")
    g2.command("tid 1")
    gaps = _gaps(g2.tick, g2, 200)
    assert len(gaps) >= 2 and all(x == PACE_REAL_S for x in gaps)               # i 1× lika många spelsekunder


def test_in_a_room_the_others_play_at_the_pace_the_sea_goes_not_the_captains_wish():
    """Rummet går i den lägsta takten bland kaptenerna (`Room.scale`): i mässen på en båt medan den andra kaptenen
    spelar i 1× lägger motspelarna ändå med `PACE_REAL_S` verkliga sekunders mellanrum."""
    room = Room("duell-ovning", 4)
    room.take(), room.take()
    ga, gb = room.games
    ga.command("mässen")
    assert ga.time_scale == MESS_SCALE and gb.time_scale == 1 and room.scale() == 1
    gaps = _gaps(lambda: room.step(1.0, now=0.0), ga, 60)
    assert len(gaps) >= 2 and all(x == PACE_REAL_S for x in gaps)


def test_a_whole_deal_at_the_table_ends_with_a_result_line():
    g, reports = _game(3)
    g.command("mässen")
    g.command("tid 1")                                        # motspelarna lägger varannan spelsekund
    _play_along(g, 2000, until_deals=1)
    for _ in range(10):
        g.tick()
    xo = _xo(g)
    assert xo.cards_played >= 1
    res = [r for r in reports if r.type == "mess.result"]
    assert res and "Given är slut" in res[0].text
    assert not any(r.type == "mess.refused" for r in reports)  # boten gör bara det som går


def test_a_wrong_card_is_refused_and_nothing_changes():
    g, reports = _game(4)
    g.command("mässen")
    g.tick()
    g.command("lägg 17")
    g.command("ta upp" if _xo(g).cards.defender != CAPTAIN else "klar")
    for _ in range(10):
        g.tick()
    refused = [r for r in reports if r.type == "mess.refused"]
    assert len(refused) == 2 and "kort nummer 17" in refused[0].text


def test_card_orders_outside_the_mess_are_refused():
    g, reports = _game()
    g.command("lägg 1")
    for _ in range(10):
        g.tick()
    assert any(r.type == "mess.refused" and r.data["why"] == "not_there" for r in reports)
    assert g.status().command == "captain"


def test_the_phone_stops_the_cards_and_the_time_and_play_goes_on_after_the_answer():
    g, reports = _game(5)
    g.command("mässen")
    g.tick()
    xo = _xo(g)
    xo._wake("question", {"kind": "time", "minutes": 10})
    assert g.time_scale == 1 and g.status().phone == "ring"
    g.command("spela vidare")
    g.command("lägg 1")
    for _ in range(10):
        g.tick()
    assert [r.data["why"] for r in reports if r.type == "mess.refused"] == ["ringing", "ringing"]
    g.command("svara")
    g.command("spela vidare")
    g.tick()
    assert g.time_scale == MESS_SCALE and g.status().phone is None


def test_sonar_in_the_mess_brings_time_down_but_only_lights_the_lamp_in_the_cabin():
    g, _ = _game(6)
    g.command("mässen")
    g.tick()
    _xo(g)._wake("info", {"kind": "civil", "designation": "S-9", "label": "handelsfartyg"})
    assert g.time_scale == 1 and g.status().phone == "lamp"
    g.command("sov")
    g.tick()
    assert g.status().captain_at == "cabin" and g.time_scale == 60
    _xo(g)._wake("info", {"kind": "civil", "designation": "S-8", "label": "handelsfartyg"})
    assert g.time_scale == 60


def test_the_alarm_takes_the_captain_to_the_central_and_the_cards_stay():
    g, _ = _game(7)
    g.command("mässen")
    g.tick()
    hand = list(_xo(g).cards.hands[CAPTAIN])
    _xo(g)._wake("danger", {"kind": "hunted"})
    s = g.status()
    assert s.command == "captain" and s.captain_at == "central" and s.cards is None and g.time_scale == 1
    assert _xo(g).cards.hands[CAPTAIN] == hand


def test_the_cards_have_their_own_stream():
    g1, _ = _game(8)
    g2, _ = _game(8)
    g1.command("mässen")
    g2.command("mässen")
    assert _xo(g1).cards.hands == _xo(g2).cards.hands         # samma frö, samma giv
    w1 = g1.world.rng.getstate()
    g1.command("ny giv")
    assert g1.world.rng.getstate() == w1                       # aldrig världens slump
    assert g1.rng_for("mässen") is not g1.rng_for("sonar")


@pytest.mark.slow
def test_the_mess_is_saved_with_the_game():
    g, _ = _game(9)
    g.command("mässen")
    _play_along(g, 400)
    h = Game.from_state(g.to_state())
    a, b = _xo(g), _xo(h)
    assert b.captain_at == "mess" and b.cards == a.cards and b.cards is not a.cards
    _play_along(g, 300)
    _play_along(h, 300)
    assert _xo(h).cards == _xo(g).cards


def test_a_starpom_saved_before_the_mess_has_no_cards():
    g, _ = _game(10)
    st = g.station(FirstOfficer).save_state()
    for k in ("cards", "cards_played", "cards_lost", "cards_wait_s"):
        st.pop(k, None)
    xo = FirstOfficer.__new__(FirstOfficer)
    xo.load_state(st)
    assert xo.cards is None and xo.cards_played == 0
