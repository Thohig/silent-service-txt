"""Övergångarna mitt i varje uppdrag (`kalibrering/overgangar.py`, ST7): listan över uppdragen är hel, och reglerna larmar när de ska."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import overgangar as ov  # noqa: E402
import skytt  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.campaign import NAME  # noqa: E402
from sim.reports import Report  # noqa: E402
from sim.stations.starpom import FirstOfficer  # noqa: E402


# ---------------------------------------------------------------------- listan
def test_every_kind_of_task_has_a_place_in_the_transitions():
    """Ett nytt slag av uppdrag provas med hytten, utloggning, vila och sparande, eller står bland dem som aldrig ges."""
    assert not set(ov.UPPDRAG) & set(ov.INGA_UPPDRAG)
    assert set(ov.UPPDRAG) | set(ov.INGA_UPPDRAG) == set(NAME), "lägg det nya slaget i overgangar.UPPDRAG"
    assert set(skytt.TASKS) <= set(ov.UPPDRAG)
    assert {area for area, _, _ in ov.UPPDRAG.values()} <= set(AREAS)
    assert {phase for _, phase, _ in ov.UPPDRAG.values()} <= set(skytt.PHASES)


def test_the_quick_mode_goes_round_and_the_full_one_tries_everything():
    for kind in ov.UPPDRAG:
        for step in ov.STEG:
            assert ov.ways_of(kind, step, 1, True, ov.SÄTT) == ov.SÄTT
            # fyra frön: varje övergång i varje skede av varje uppdrag
            assert {w for s in range(4) for w in ov.ways_of(kind, step, s, False, ov.SÄTT)} == set(ov.SÄTT)
        assert {w for step in ov.STEG for w in ov.ways_of(kind, step, 1, False, ov.SÄTT)} == set(ov.SÄTT)


def test_the_night_and_the_measurement_know_the_transitions():
    import matning_ci
    blank = dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag", "övergång", "steg"), "")
    assert {j[1] for j in skytt.sea_plan({**blank, "läge": "fullt"}) if j[0] == "över"} == set(ov.UPPDRAG)
    assert not [j for j in skytt.sea_plan({**blank, "läge": "snabbt"}) if j[0] == "över"]
    assert set(matning_ci.SEA_ARGS["uppdrag"]) == set(ov.UPPDRAG)
    assert set(matning_ci.SEA_ARGS["övergång"]) == {"alla", *ov.SÄTT} and matning_ci.SEA_ARGS["steg"] == ov.STEG


def test_the_window_words_are_those_the_radio_drops_after_a_rest():
    from sim.stations.radio import station
    assert set(ov.WINDOW_WORDS) <= {*station.WINDOW_WORDS, "radio.nothing"}


# ---------------------------------------------------------------------- reglerna
@pytest.fixture(scope="module")
def saved() -> dict:
    """Bevakningen i Clyde, just given."""
    play = ov.Play.build("clyde", "fred", 1, "bevakning")
    ov._hold(play)
    assert play.go(60)
    assert ov.give(play, "bevakning")
    trunk = ov.Trunk(play, "bevakning")
    return {**play.saved(), "t": play.world.time, "step": "order", "task": trunk.note()}


def _watch(saved: dict) -> ov.Watch:
    return ov.Watch(ov.Play.load(saved), saved["task"])


def _kinds(w: ov.Watch) -> list[str]:
    return [a["typ"] for a in w.larm]


def _say(w: ov.Watch, typ: str, text: str = "Ord", kind: str = "info", ago: int = 0, **data) -> None:
    from sim.events import ReportDelivered
    g = w.play.game()
    r = Report(g.now - ago, "Radio", typ, data, kind=kind)
    r.text = text
    g.bus.publish(ReportDelivered(g.now, r))


@pytest.mark.slow
def test_an_old_line_is_flagged_and_a_fresh_one_is_not(saved):
    w = _watch(saved)
    _say(w, "sonar.new", ago=30)
    assert not w.larm
    _say(w, "radio.message", ago=7200, telegram=1)
    assert not w.larm                       # telegrammet är sant också efteråt
    _say(w, "sonar.new", ago=ov.OLD_S + 1)
    assert _kinds(w) == ["gammal_rad"]


@pytest.mark.slow
def test_words_about_a_window_that_is_long_past_are_flagged_after_the_return(saved):
    w = _watch(saved)
    w.radio.windows = [w.play.world.time - 7200]
    _say(w, "radio.prewarn")
    assert not w.larm                       # innan kaptenen varit borta är det havets regler som gäller
    w.back()
    _say(w, "radio.prewarn")
    assert _kinds(w) == ["gammalt_samband"]
    w = _watch(saved)
    w.back()
    w.radio.windows = [w.play.world.time + 300]
    _say(w, "radio.prewarn")
    assert not w.larm


@pytest.mark.slow
def test_advice_about_a_task_the_crew_no_longer_has_is_flagged(saved):
    w = _watch(saved)
    name, k = saved["task"]["name"], w.play.game().knowledge
    assert "bevakning" in k.order_tasks
    _say(w, "nav.suggest.course", kind="suggest", order=f"kurs mot {name}", made_t=w.play.world.time)
    assert not w.larm
    k.order_tasks = frozenset({"patrull"})
    _say(w, "nav.suggest.course", kind="suggest", order=f"kurs mot {name}", made_t=w.play.world.time)
    assert _kinds(w) == ["råd_om_slut"]
    assert skytt.known(w.larm[0]) is None


@pytest.mark.slow
@pytest.mark.parametrize("war, flagged", [(True, False), (False, True)])
def test_an_attack_in_the_war_is_not_about_the_task_that_ended(saved, monkeypatch, war, flagged):
    """Anfallet drogs in medan båten vilade, och navigatören föreslog S-9 ur styrkan i den nya ordern (anfall råd vila 361). Rådet gäller varje
    stort fartyg vi ligger framför, också det indragna uppdragets: i krig är det fienden."""
    w = _watch(saved)
    w.task = {**w.task, "kind": "anfall", "name": "konvoj 1"}
    k = w.play.game().knowledge
    k.order_tasks = frozenset({"rapport"})
    monkeypatch.setattr(k, "at_war", lambda: (war, 0))
    _say(w, "nav.suggest.attack", kind="suggest", order="anfall S-9", made_t=w.play.world.time)
    assert (_kinds(w) == ["råd_om_slut"]) is flagged
    if war:                                 # kursen mot just den konvojen är ännu ett fel
        _say(w, "nav.suggest.course", kind="suggest", order="kurs mot konvoj 1", made_t=w.play.world.time)
        assert _kinds(w) == ["råd_om_slut"]


@pytest.mark.slow
def test_advice_the_same_second_as_the_task_ended_is_a_known_find(saved):
    w = _watch(saved)
    w.play.game().knowledge.order_tasks = frozenset({"patrull"})
    _say(w, "radio.post_done")
    _say(w, "nav.suggest.task", kind="suggest", order=f"kurs mot {saved['task']['name']}", made_t=w.play.world.time)
    assert _kinds(w) == ["råd_om_slut"] and "bevakningens post" in skytt.known(w.larm[0])


@pytest.mark.slow
def test_a_look_at_the_big_ships_is_not_advice_about_the_task(saved):
    w = _watch({**saved, "task": {**saved["task"], "kind": "anfall"}})
    w.play.game().knowledge.order_tasks = frozenset({"patrull"})
    _say(w, "off.suggest.convoy_up", kind="suggest", order="periskopdjup", made_t=w.play.world.time)
    assert not w.larm


@pytest.mark.slow
def test_the_staff_and_the_crew_disagree_after_a_broken_task(saved):
    w = _watch(saved)
    assert not w.agree()
    a = w.play.order
    a.done.append({"n": a.n, "kind": "bevakning", "result": "avbruten"})
    a.task = None                           # staben bröt den, och inget telegram kom
    assert "bröt" in w.agree()
    w = _watch(saved)
    w.play.game().knowledge.order_tasks = frozenset({"patrull"})
    assert "har kvar" in w.agree()
    w.play.game().knowledge.order_tasks = frozenset({"bevakning"})
    w.back()
    w.disagreed = True                      # oense första gången, ense en minut senare: inget larm
    w.back_t -= ov.AGREE_S + 58
    w.after(3)
    assert "uppdraget_oense" not in _kinds(w)
    w.play.game().knowledge.order_tasks = frozenset({"patrull"})
    w.disagreed = True
    w.back_t = w.play.world.time - ov.AGREE_S - 58
    w.after(3)
    assert "uppdraget_oense" in _kinds(w)


@pytest.mark.slow
def test_the_wrong_man_in_command_is_flagged(saved):
    w = _watch(saved)
    w.command(away=False)
    assert not w.larm
    w.command(away=True)
    assert _kinds(w) == ["fel_befäl"]
    w = _watch(saved)
    _say(w, "xo.handback")                  # kallad i högtalaren direkt: han är där igen
    w.command(away=True)
    assert not w.larm
    w = _watch(saved)                       # … och två sekunder tidigare, med lägesrapporten på väg (fyrar svar hytten 361)
    xo = w.play.game().station(FirstOfficer)
    xo._take_command()
    xo._arrive()
    w.command(away=True)
    assert not w.larm


@pytest.mark.slow
def test_a_loaded_sea_that_goes_its_own_way_is_flagged(saved):
    """Kopian ska säga detsamma som stammen. Drar någon ur slumpen vid inläsningen syns det."""
    trunk = ov.Trunk(ov.Play.load(saved), "bevakning")
    trunk.reached["order"] = saved
    trunk.play.go(ov.SAME_S - 1)
    trunk.play.step()
    trunk.keep()
    assert trunk.later and len(trunk.said) > 5
    w = _watch(saved)
    assert ov._saved_again(trunk, saved, w) == "" and not w.larm
    w = _watch(saved)
    w.play.world.rng.random()
    ov._saved_again(trunk, saved, w)
    assert _kinds(w) == ["annan_fortsättning"]
    trunk.said.insert(3, (trunk.said[2][0], "sonar.new", "Ett ord som bara stammen sa."))
    w = _watch(saved)
    ov._saved_again(trunk, saved, w)
    assert "Ett ord som bara stammen sa." in w.larm[0]["text"]


# ---------------------------------------------------------------------- det provet hittade
def test_bearings_and_advice_queued_before_the_rest_are_not_said_after_it():
    """"S-2, bäring 066" och "S-2 klassas som ytfartyg" sagda två timmar efter att sonar hörde det (Karibien, första uppdraget)."""
    from sim.events import ReportDelivered
    from sim.stations.radio import RadioStation
    from tests.test_vilouppdrag import _two
    sea, games, _ = _two()
    g, w = games[0], sea.world
    for _ in range(2):
        for x in games[:2]:
            x.tick()
    old = {"sonar.lost": ("contact", {"designation": "S-2", "bearing": 66.0}),
           "nav.suggest.fix": ("suggest", {"order": "periskopdjup", "sigma": 1.4, "error": 1.4, "unc": 1.4})}
    for typ, (kind, data) in old.items():
        g.queue.submit(Report(g.now + 5, "Besättningen", typ, data, kind=kind))
    g.station(RadioStation).say("radio.message", {"text": "KVAR", "telegram": 1, "telegram_kind": "telegram", "via": "mast"}, extra_delay=5)
    log = []
    g.bus.subscribe(ReportDelivered, lambda e: log.append((e.report.type, e.report.t_due)))
    sea.rest(0)
    w.time += 2 * 3600
    woke = w.time
    sea.wake(0)
    for _ in range(20):
        for x in games[:2]:
            x.tick()
    assert not [t for t, due in log if t in old and due < woke]
    assert "radio.message" in [t for t, _ in log]           # telegrammet som togs emot är fortfarande vårt


def test_a_short_rest_drops_nothing_and_what_is_said_once_waits():
    from sim.stations.navigation import NavigationStation
    from tests.test_vilouppdrag import _two
    sea, games, _ = _two()
    g, w = games[0], sea.world
    for x in games[:2]:
        x.tick()
    def put():
        for typ in ("sonar.uwt", "torp.loaded", "sonar.lost", "nav.depth.ack", "xo.accept", "sonar.torpedo", "plot.maybe_ours", "sonar.record.done",
                    "sonar.breakup", "sonar.explosion", "bridge.hit", "off.periscope.hit"):
            g.queue.submit(Report(g.now + 5, "Besättningen", typ, {}, kind="contact"))
        nav = g.station(NavigationStation)
        nav._suggested.pop("fix", None)
        assert nav.suggest("fix", "nav.suggest.fix", {"sigma": 1.4}, order="periskopdjup", cooldown=3600)
        return nav
    waiting = lambda: {r.type for *_, r in g.queue._heap}       # noqa: E731
    put()
    before = waiting()
    sea.rest(0)
    w.time += 20
    sea.wake(0)
    assert before <= waiting()
    g.queue.drop(lambda r: True)
    nav = put()
    assert "fix" in nav._suggested
    sea.rest(0)
    w.time += 3600
    sea.wake(0)
    assert {"plot.maybe_ours", "sonar.record.done", "torp.loaded", "sonar.breakup"} <= waiting()      # brytningsljudet: bara så får han veta att fartyget sjönk
    assert not {"sonar.torpedo", "sonar.uwt", "sonar.lost", "nav.suggest.fix", "nav.depth.ack", "xo.accept",
                "sonar.explosion", "bridge.hit", "off.periscope.hit"} & waiting()
    assert "fix" not in nav._suggested                       # rådet nådde ingen: spärren gäller inte


def test_a_task_that_was_never_tried_is_red(capsys, monkeypatch):
    import skytt
    row = {"key": "följ karibien kris", "seed": 1, "out": "gick inte att ge", "saknas": "gick inte att ge", "mins": 0, "shots": [], "larm": [], "över": True}
    assert skytt.sea_report([row]) == 1 and "INGET PRÖVAT" in capsys.readouterr().out
    assert skytt.sea_report([row, {**row, "key": "följ karibien kris order ut", "saknas": "nåddes inte"}]) == 1
    ok = {k: v for k, v in row.items() if k != "saknas"} | {"key": "följ karibien kris order ut", "out": "pågår"}
    assert skytt.sea_report([row, ok]) == 0
    monkeypatch.setitem(ov.OPRÖVADE, "följ", "skälet")
    assert skytt.sea_report([row]) == 0


def test_the_night_takes_a_new_seed_and_the_way_home_has_no_transitions(monkeypatch):
    import skytt
    blank = dict.fromkeys(("hav", "skede", "bot", "frön", "timmar", "uppdrag"), "") | {"läge": "fullt"}
    seeds = lambda **a: {j[5 - 1] for j in skytt.sea_plan({**blank, **a}) if j[0] == "över"}       # noqa: E731
    monkeypatch.setattr(skytt, "night_seed", lambda: 7)
    assert seeds() == {7} and seeds(frön="2-3") == {2, 3}
    assert not seeds(skede=skytt.HOME) and seeds(skede="fred")


def test_what_is_still_true_after_the_rest_is_not_old():
    assert "torp.loaded".startswith(ov.ONCE) and "sonar.breakup".startswith(ov.ONCE)


@pytest.mark.slow
def test_a_clock_that_stops_is_told_and_nothing_counts_as_tried(saved, monkeypatch):
    """Planterat fel: havets klocka stannar efter vilan. Förut räknades övergången som prövad, utan larm."""
    snap = saved
    real, state = ov.Room.advance, {"stop": False}
    monkeypatch.setattr(ov.Room, "advance", lambda self, dt: None if state["stop"] else real(self, dt))
    w = _watch(snap)
    assert w.after(3) == "" and not w.larm
    state["stop"] = True
    assert w.after(60) == "havets klocka stod"
    assert _kinds(w) == ["havet_står"]
    trunk = ov.Trunk(ov.Play.load(snap), "bevakning")
    trunk.run(("svar",))
    assert [a["typ"] for a in trunk.larm] == ["havet_står"]
    state["stop"] = False
    take = ov.Room.take
    monkeypatch.setattr(ov.Room, "take", lambda self, **k: (state.update(stop=True), take(self, **k))[1])
    r = ov.branch(trunk, snap, "vila")
    assert r["why"] == "havets klocka stod" and "havet_står" in [a["typ"] for a in r["larm"]]


@pytest.mark.slow
def test_a_boat_that_is_lost_is_not_a_clock_that_stops(saved):
    w = _watch(saved)
    w.play.game().over = True
    assert w.after(60) == "" and not w.larm
