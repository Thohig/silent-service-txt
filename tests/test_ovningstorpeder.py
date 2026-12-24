"""Övningstorpederna i världens övningsduell (ÖT, `stations/torpedo_room/drill.py`, `sim/norska.py`)."""
import json

import pytest
from test_karibiens_uppdrag import _judge
from test_norska_uppdrag import OURS, _exercise, _result, _send

from sim import phrases
from sim.duellen import EXERCISE, may_be_rival
from sim.events import ReportDelivered, TasksOrdered
from sim.game import Game
from sim.reports import Quality
from sim.stations.torpedo_room import TorpedoRoom
from sim.stations.torpedo_room.drill import DRILL
from sim.stations.torpedo_room.common import RELOAD_S
from sim.tma import Solution
from sim.weapons import TORPEDO_TYPES, Torpedo


def _run(games, s):
    for _ in range(s):
        for g in games:
            g.tick()


def _heard(g):
    out = []
    g.bus.subscribe(ReportDelivered, lambda e: out.append(e.report))
    return out


def _types(heard):
    return [r.type for r in heard]


def _load(g):
    """Alla övningstorpeder i tuberna klara nu (omladdningen har sina egna tester)."""
    t = g.station(TorpedoRoom)
    for tube in t.tubes:
        if tube.loading:
            tube.load, tube.loading = tube.loading, None
    return t


def _drill(load=True):
    """Övningen med ordern läst ombord hos båda, båda på 60 m i 4 kn, och övningstorpederna i tuberna."""
    sea, games, th = _exercise()
    for g in games:
        s = g.boat.state
        s.depth, s.ordered_depth, s.speed, s.ordered_speed = 60.0, 60.0, 4.0, 4.0
    heard = [_heard(g) for g in games]
    _run(games, 11)
    if load:
        for g in games:
            _load(g)
    return sea, games, th, heard


def _count(g):
    t = g.station(TorpedoRoom)
    n = dict(t.inventory)
    for tube in t.tubes:
        if k := tube.load or tube.loading:
            n[k] = n.get(k, 0) + 1
    return n


def _plot(g, vessel, designation="S-9", classification=OURS, nm=1.5, quality=Quality.GOD):
    """Fartyget stilla rakt förut, tvärs, och en god lösning på det i plottet."""
    s, o, k = g.boat.state, vessel.state, g.knowledge
    s.course = s.ordered_course = 0.0
    if vessel is not None:
        o.x, o.y, o.course, o.speed = s.x, s.y + nm, 90.0, 0.0
        if hasattr(o, "ordered_course"):
            o.ordered_course, o.ordered_speed = 90.0, 0.0
    ex, ey = g.own_position_estimate()
    tr = k.on_detection(designation, g.now)
    tr.classification, tr.class_quality, tr.held = classification, quality, True
    tr.solution = Solution(t=g.now, t_ref=g.now, state=(ex, ey + nm, 0.0, 0.0), x=ex, y=ey + nm, course=90.0, speed=0.0,
                           range_nm=nm, bearing=0.0, range_sigma=0.05, course_sigma=3.0, speed_sigma=0.5, quality=Quality.GOD,
                           n_obs=40, span_s=1500, own_maneuvered=True, rms_residual=0.5)
    # plottet räknar annars om lösningen ur bäringar som inte finns
    known, sol = g.__dict__.setdefault("_test_plot", {}), tr.solution
    known[designation] = (tr, sol)

    def solution(d):
        t, x = known.get(d, (None, None))
        if t is not None:
            t.solution = x
        return t, x
    g.station(TorpedoRoom)._solution_for = solution
    return tr


def test_the_order_loads_practice_torpedoes_and_keeps_live_ones_ready():
    _, games, _, heard = _drill(load=False)
    g = games[0]
    t = g.station(TorpedoRoom)
    before = {k: v for k, v in _count(g).items()}
    assert sum(x.loading == DRILL for x in t.tubes) == 2 and t.inventory[DRILL] == 2 and before[DRILL] == 4
    assert any(x.load and not TORPEDO_TYPES[x.load].exercise for x in t.tubes)          # en fiende kan dyka upp
    _run(games, RELOAD_S + 30)
    assert "torp.drill" in _types(heard[0])
    assert sum(x.load == DRILL for x in t.tubes) == 2


def test_no_torpedo_is_made_or_lost_by_the_practice_heads():
    sea, games, th, _ = _drill()
    g = games[0]
    total = sum(_count(g).values())
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "test"))
    heard = _heard(g)
    _run(games, 25)
    n = _count(g)
    assert "torp.drill_end" in _types(heard) and DRILL not in n and sum(n.values()) == total


@pytest.mark.parametrize("n", [0, 1])
def test_a_practice_torpedo_under_the_hull_decides_the_exercise(n, perfect_torpedoes):
    sea, games, th, heard = _drill()
    g, o, w = games[n], games[1 - n], sea.world
    health = dict(o.boat.sys.health)
    _plot(g, o.boat)
    g.command("eld S-9")
    _run(games, 420)
    shot = [c for c in w.contacts if isinstance(c, Torpedo)]
    assert len(shot) == 1 and shot[0].spec.exercise and shot[0].under[o.boat.id] <= 1.0
    assert "torp.drill_live" not in _types(heard[n])
    assert (_result(th, g), _result(th, o)) == ("vunnen", "förlorad")
    # ingen skada, ingen sänkning, ingen dom över den som sköt
    assert o.boat.sys.health == health
    assert not any(b.sunk for b in w.boats) and not w.mission.get("own_boats_sunk") and not w.mission.get("deeds")
    # beskedet kom genast på långvåg: ingen av dem övar längre, och stridsspetsarna är på igen
    for x in games:
        assert EXERCISE not in x.knowledge.order_tasks
    texts = [" ".join(r.data.get("text", "") + r.text for r in h) for h in heard]
    assert "ÖVNINGEN ÄR VUNNEN" in texts[n] and "ÖVNINGEN ÄR FÖRLORAD" in texts[1 - n]
    assert o.boat.id not in texts[n] and g.boat.id not in texts[1 - n]


def test_a_practice_torpedo_that_misses_decides_nothing(perfect_torpedoes):
    sea, games, th, _ = _drill()
    g, o = games
    _plot(g, o.boat)
    o.boat.state.x += 1.0                    # han är inte där lösningen säger
    g.command("eld S-9")
    _run(games, 420)
    assert any(isinstance(c, Torpedo) for c in sea.world.contacts)
    assert [_result(th, x) for x in games] == [None, None]


def test_an_old_practice_torpedo_does_not_count():
    sea, games, th, _ = _drill()
    w, a = sea.world, th.assignment(games[0].boat)
    assert th._drill_hit(w, games[0].boat.id, games[1].boat.id, a.told_t) is None
    t = Torpedo.__new__(Torpedo)
    t.spec, t.owner_id, t.launch_t, t.under = TORPEDO_TYPES[DRILL], games[0].boat.id, a.told_t - 60, {games[1].boat.id: 0.2}
    w.contacts.append(t)
    assert th._drill_hit(w, games[0].boat.id, games[1].boat.id, a.told_t) is None
    t.launch_t = a.told_t + 60
    assert th._drill_hit(w, games[0].boat.id, games[1].boat.id, a.told_t) == games[0].boat.id
    w.contacts.remove(t)


def test_the_first_report_still_wins():
    sea, games, th, _ = _drill()
    g, o = games
    _send(th, sea.world, g, OURS, *th.assignment(g.boat).task.at, ship=o.boat.id)
    _judge(th, sea.world, g)
    assert (_result(th, g), _result(th, o)) == ("vunnen", "förlorad")


@pytest.mark.parametrize("classification", [OURS, "ubåt", "trolig ubåt", "okänd"])
def test_a_live_torpedo_is_asked_about_and_never_chosen(classification):
    """Med alla övningstorpeder borta väljer torpedrummet ingen skarp av sig självt; en skarp tub på order frågas om en gång."""
    sea, games, th, heard = _drill()
    g, o = games
    t = g.station(TorpedoRoom)
    t.inventory.pop(DRILL, None)
    for tube in t.tubes:
        if tube.load == DRILL:
            tube.load = None
    tr = _plot(g, o.boat, classification=classification)
    assert may_be_rival(classification) == t._rival(tr)
    live = next(x.n for x in t.tubes if x.load and TORPEDO_TYPES[x.load].homing is False and x.load != "T-5")
    if t._rival(tr):
        g.command("eld S-9")
        _run(games, 8)
        assert not sea.world.mission.get("torpedoes_fired", 0) and "torp.refused" in _types(heard[0])
    g.command(f"skjut tub {live} mot S-9")
    _run(games, 8)
    asked = [r for r in heard[0] if r.type == "torp.drill_live"]
    assert len(asked) == 1 and asked[0].kind != "suggest" and not sea.world.mission.get("torpedoes_fired", 0)
    assert not any(isinstance(c, Torpedo) for c in sea.world.contacts)


def test_the_question_is_the_only_one_and_the_repeated_order_fires():
    sea, games, th, heard = _drill()
    g, o = games
    _plot(g, o.boat)
    t = g.station(TorpedoRoom)
    live = next(x.n for x in t.tubes if x.load and not TORPEDO_TYPES[x.load].exercise and not TORPEDO_TYPES[x.load].homing and x.load != "T-5")
    g.command(f"skjut tub {live} mot S-9")
    _run(games, 6)
    g.command(f"skjut tub {live} mot S-9")          # kaptenens eget beslut
    _run(games, 6)
    kinds = _types(heard[0])
    assert kinds.count("torp.drill_live") == 1 and not {"torp.weapons_hold", "torp.own_boat", "torp.own_class", "torp.confirm"} & set(kinds)
    assert any(isinstance(c, Torpedo) and not c.spec.exercise for c in sea.world.contacts)


def test_a_salvo_against_the_comrade_takes_only_practice_torpedoes():
    sea, games, th, heard = _drill()
    g, o = games
    _plot(g, o.boat)
    g.command("salva S-9")
    _run(games, 40)
    shot = [c for c in sea.world.contacts if isinstance(c, Torpedo)]
    assert shot and all(c.spec.exercise for c in shot) and "torp.drill_live" not in _types(heard[0])


def test_an_enemy_during_the_exercise_gets_a_live_torpedo():
    """En amerikansk ubåt, säkert klassad, långt från mötet: skarp tub, och ingen fråga om övningen."""
    sea, games, th, heard = _drill()
    g, o = games
    foe = next(c for c in sea.world.contacts if c.kind == "submarine")
    tr = _plot(g, foe, "S-7", "ubåt, atomdriven, amerikansk (Skipjack)", nm=2.0)
    t = g.station(TorpedoRoom)
    assert not t._rival(tr) and t._surely_enemy(tr)
    n = t._pick_tube("S-7")
    assert n is not None and not TORPEDO_TYPES[t._tube(n).load].exercise
    assert not t._drill_live("S-7", t._tube(n).load)
    # samma ubåt bredvid en kontakt som kan vara vår: då frågas det
    _plot(g, o.boat, "S-9", "trolig ubåt", nm=2.5)
    assert not t._surely_enemy(tr) and t._drill_live("S-7", t._tube(n).load)


def test_the_enemys_torpedo_is_still_an_alarm_and_the_practice_heads_wait():
    from sim.events import TorpedoInWater
    sea, games, th, heard = _drill()
    g = games[0]
    g.bus.publish(TorpedoInWater(g.now, 1, "new", 40.0))
    assert g.knowledge.torpedo_alarm(g.now)
    g.bus.publish(TasksOrdered(g.now, ("patrull",), "test"))
    _run(games, 25)
    assert "torp.drill_end" not in _types(heard[0])          # inget slammer medan torpeden går


@pytest.mark.parametrize("how", ["kriget", "kaptenen gick"])
def test_cancelled_in_the_middle_the_live_heads_go_back_on(how):
    sea, games, th, heard = _drill()
    w = sea.world
    if how == "kriget":
        th.at_war = True
    else:
        sea.rest(1)
    left = games if how == "kriget" else games[:1]
    from sim.stations.passage import PassageStation
    for g in left:                      # den hemliga ordern är läst: staben väntar inte längre (`passage.ORDERS_S`)
        g.station(PassageStation).orders_t = None
    from sim.norska import RIVAL_AWAY_S
    from sim.theatre import STEP_S
    for _ in range(RIVAL_AWAY_S // STEP_S + 2):
        if th.assignment(games[0].boat).task is not None and th.assignment(games[0].boat).task.kind == EXERCISE:
            _judge(th, w, games[0])
    assert _result(th, games[0]) == "inställd"
    _run(left, 45)
    for g in left:
        assert EXERCISE not in g.knowledge.order_tasks and DRILL not in _count(g)


def test_saved_with_practice_torpedoes_in_the_tubes():
    sea, games, th, _ = _drill()
    again = Game.from_state(json.loads(json.dumps(games[0].to_state())))
    t = again.station(TorpedoRoom)
    assert t._drill_on and _count(again) == _count(games[0])


def test_a_boat_that_moves_on_takes_live_torpedoes_along():
    from sim.scenario.inpassering import condition
    sea, games, th, _ = _drill()
    total = sum(_count(games[0]).values())
    c = json.loads(json.dumps(condition(games[0], games[0].now)))["armament"]
    tubes, stock = c["tubes"], c["inventory"]
    assert DRILL not in stock and DRILL not in json.dumps(tubes, ensure_ascii=False)
    assert sum(stock.values()) + sum(1 for _, k in tubes if k) == total


@pytest.mark.parametrize("typ,d", [
    ("torp.drill", {"tubes": [7, 8], "spare": 2, "minutes": 5}), ("torp.drill", {"tubes": [], "spare": 0, "minutes": 5}),
    ("torp.drill_end", {"tubes": [7]}), ("torp.drill_end", {"tubes": []}),
    ("torp.drill_live", {"designation": "S-9", "type": "53-61", "rival": True}),
    ("torp.drill_live", {"designation": None, "type": "53-61", "rival": False})])
def test_the_phrases(typ, d):
    assert phrases.PHRASES[typ](d)
    ru = phrases.RU_PHRASES[typ](d)
    assert ru and not any(ch.isascii() and ch.isalpha() for ch in ru)
