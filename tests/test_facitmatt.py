"""Facitmätaren (`kalibrering/facitmatt.py`, MD2): den räknar rätt, ändrar aldrig spelet, och säger till bara med underlag."""
import json
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import facitmatt  # noqa: E402
import skytt  # noqa: E402
from facitmatt import Facitmatt, names_in, right_kind, said_kind  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.knowledge import ContactTrack  # noqa: E402
from sim.reports import Quality, Report  # noqa: E402
from sim.stations.sonar_room import SonarRoom  # noqa: E402
from sim.tma import Solution  # noqa: E402


@pytest.fixture
def game() -> Game:
    """Norska havet i krig, med ett fientligt fartyg som inget annat är nära."""
    g = skytt.sea_game("norska", 1, "krig")
    enemy = next(v for v in g.world.contacts if facitmatt.hostile(v) and v.kind == "destroyer")
    g.world.contacts[:] = [enemy]
    o = g.boat.state
    enemy.state.x, enemy.state.y, enemy.state.course, enemy.state.speed = o.x, o.y + 4.0, 90.0, 12.0
    g.knowledge.tracks.clear()
    g.world.time -= g.now % 60
    return g


def _solution(g, **kw) -> Solution:
    s = Solution(t=g.now, t_ref=g.now, state=(0, 0, 0, 0), x=0, y=0, course=90, speed=12, range_nm=4.0, bearing=0, range_sigma=0.3,
                 course_sigma=5, speed_sigma=1, quality=Quality.SAKER, n_obs=50, span_s=1500, own_maneuvered=True, rms_residual=0.5)
    return replace(s, **kw)


def _held(g, **kw) -> ContactTrack:
    d = g.station(SonarRoom).sensor.designate(g.world.contacts[0].id)
    tr = g.knowledge.tracks[d] = ContactTrack(d, first_t=g.now, **kw)
    return tr


def _deliver(g, type_, data):
    g._deliver(Report(g.now, "Test", type_, data, role="sonar", kind="contact"))


def test_a_solution_is_counted_when_its_quality_changes_and_every_minute(game):
    tr, m = _held(game), Facitmatt(game)
    tr.solution = _solution(game)
    m.tick()
    game.world.time += 30
    tr.solution = _solution(game)                               # samma kvalitet igen, mitt i minuten: räknas inte
    m.tick()
    game.world.time += 30
    tr.solution = _solution(game, quality=Quality.GOD, range_nm=7.0, course=200)
    m.tick()
    f = m.facit()
    assert (f["lös_säker_n"], f["lös_säker_r10"], f["lös_god_n"], f["lös_god_grov"], f["lös_god_s3"], f["lös_god_k90"]) == (1,) * 6
    assert f["min_säker_n"] == f["min_god_n"] == 1 and "lös_säker_grov" not in f and f["lös_god_rsum"] == 75
    assert [k for k, *_ in m.exempel if k.startswith("grov")] == ["grov_god"]
    assert all(isinstance(v, int) for v in f.values()) and json.loads(json.dumps(f)) == f


def test_the_kind_said_is_compared_with_the_true_one(game):
    tr, m = _held(game, classification="ytfartyg, enskruv, troligt handelsfartyg", class_quality=Quality.GOD), Facitmatt(game)
    m.tick()
    tr.classification, tr.class_quality = "jagare, ångturbiner, två axlar", Quality.SAKER
    m.tick()
    m.tick()
    f = m.facit()
    assert f["kl_god_fel"] == f["klfel_merchant_destroyer"] == f["kl_säker_rätt"] == f["kl_säker_n"] == 1


def test_every_kind_sonar_can_say_is_right_about_its_own_source():
    from sim.sonar import _CLASS_STAGES
    for kind, stages in _CLASS_STAGES.items():
        v = NS(kind={"sub627": "submarine", "foreign_station": "station"}.get(kind, kind))
        for words in stages:
            said = said_kind(words)
            assert said is None or right_kind(said, v), (kind, words)
        assert said_kind(stages[-1]) is not None, kind


@pytest.mark.parametrize("se, end", [(20.0, "hot_missat"), (-20.0, "hot_ohörbart")])
def test_a_near_enemy_without_a_contact_is_missed_only_if_it_could_be_heard(game, monkeypatch, se, end):
    monkeypatch.setattr(game.world, "raw_signal_excess", lambda v, boat=None, heard=None: se)
    monkeypatch.setattr(facitmatt, "baffle_loss", lambda *a: 0.0)
    m = Facitmatt(game)
    for _ in range(20):
        m.tick()
        game.world.time += 10
    f = m.facit()
    assert f["hot_möten"] == f[end] == 1 and f["hot_nära_s"] == 200
    assert f.get("dröj_aldrig", 0) == (1 if se > 0 else 0)


def test_the_delay_runs_from_when_it_could_be_heard_to_the_first_report(game, monkeypatch):
    monkeypatch.setattr(game.world, "raw_signal_excess", lambda v, boat=None, heard=None: 20.0)
    monkeypatch.setattr(facitmatt, "baffle_loss", lambda *a: 0.0)
    m = Facitmatt(game)
    m.tick()
    game.world.time += 90
    tr = _held(game)
    _deliver(game, "sonar.new_contact", {"designation": tr.designation, "bearing": 0, "strength": "stark", "classification": "ytfartyg"})
    _deliver(game, "sonar.bearing", {"designation": tr.designation, "bearing": 0, "strength": "stark", "classification": "ytfartyg"})
    f = m.facit()
    assert (f["dröj_n"], f["dröj_sum"], f["dröj_180"], f["rap_n"]) == (1, 90, 1, 2) and "dröj_60" not in f


def test_a_ship_never_loud_enough_before_its_report_has_no_delay(game, monkeypatch):
    se = {"nu": -20.0}
    monkeypatch.setattr(game.world, "raw_signal_excess", lambda v, boat=None, heard=None: se["nu"])
    monkeypatch.setattr(facitmatt, "baffle_loss", lambda *a: 0.0)

    def named(levels):
        m = Facitmatt(game)
        for se["nu"] in levels:
            m.tick()
            game.world.time += 10
        d = game.station(SonarRoom).sensor.designate(game.world.contacts[0].id)
        _deliver(game, "sonar.new_contact", {"designation": d, "bearing": 0, "strength": "stark", "classification": "ytfartyg"})
        return m.facit()
    f = named([-20.0])
    assert f["dröj_utan_start"] == 1 and "dröj_n" not in f
    assert named([20.0, -20.0, 20.0])["dröj_sum"] == 30             # en svacka nollställer inte klockan
    assert named([20.0] + [-20.0] * 14 + [20.0])["dröj_sum"] == 10  # men en lång tystnad


def test_reports_about_the_sunk_the_gone_and_the_never_there(game):
    tr, m = _held(game), Facitmatt(game)
    say = lambda d: _deliver(game, "sonar.bearing", {"designation": d, "bearing": 0, "strength": "stark", "classification": "ytfartyg"})     # noqa: E731
    m.tick()
    say(tr.designation)
    v = game.world.contacts[0]
    v.sunk = True
    say(tr.designation)
    tr.sunk_t = game.now                                        # nu vet besättningen det
    say(tr.designation)
    tr.sunk_t, v.sunk = None, False
    game.world.contacts.clear()
    say(tr.designation)
    for _ in range(facitmatt.LOSE_AFTER // 10 + 3):             # sonaren väntar innan den säger att kontakten är tappad: inget spöke
        m.tick()
        game.world.time += 10
    say("S-99")
    f = m.facit()
    assert (f["rap_n"], f["rap_sänkt"], f["rap_borta"], f["rap_aldrig"], f["spöke_s"]) == (5, 1, 1, 1, 10)


def test_names_are_found_wherever_they_stand_in_the_report():
    assert names_in({"a": "S-1", "contacts": [{"designation": "S-2"}], "groups": [{"designations": ["S-3"]}], "t": "S-4 hörs", "n": 5}) == {"S-1", "S-2", "S-3"}


@pytest.mark.parametrize("part", ["_threats", "_report", "_end"])
def test_an_error_in_the_meter_never_reaches_the_game(game, monkeypatch, part):
    m = Facitmatt(game)
    monkeypatch.setattr(m, part, lambda *a: 1 / 0)
    m.tick()
    m.tick()
    _deliver(game, "sonar.bearing", {"designation": "S-1", "bearing": 0, "strength": "stark", "classification": "ytfartyg"})
    assert m.facit()["mätaren_föll"] == 1 and m.exempel[-1][0] == "mätaren_föll"


def _row(key, seed, **f):
    return {"key": key, "seed": seed, "out": "pågår", "mins": 60, "larm": [], "shots": [], "facit": f}


def test_it_says_so_only_when_a_higher_quality_is_no_better_and_there_is_enough_to_go_on(capsys):
    worse = dict(lös_osäker_n=10, lös_osäker_grov=2, lös_god_n=10, lös_god_grov=5)
    rows = [_row("norska krig ja", s, **worse) for s in range(6)]
    assert facitmatt.not_better(rows) == ["god är inte bättre än osäker: grovt fel 50,0 % mot 20,0 %"]
    assert facitmatt.not_better(rows[:4]) == []                 # för få farvatten
    assert facitmatt.not_better([_row("norska krig ja", s, **{**worse, "lös_god_grov": 1}) for s in range(6)]) == []
    old = {k: v for k, v in _row("clyde fred ja", 1).items() if k != "facit"}
    assert skytt.sea_report([*rows, old]) == 0                  # syns, men blir aldrig rött, och rader utan facit går bra
    out = capsys.readouterr().out
    assert "6 spel i 6 farvatten" in out and "norska: god är inte bättre" in out and "krig: god är inte bättre" in out
    facitmatt.report(rows[:4])
    assert "för lite underlag" in capsys.readouterr().out
    facitmatt.report([_row("norska krig ja", s, **{**worse, "lös_god_grov": 3 * (s % 2)}) for s in range(6)])
    assert "god mot osäker: alla*, norska*, krig*" in capsys.readouterr().out      # bättre, men inte belagt
    facitmatt.report(rows, full=True)
    assert "\nnorska (6 spel)" in capsys.readouterr().out


def test_the_same_water_in_every_phase_is_one_place_and_not_three():
    f = dict(lös_osäker_n=6, lös_osäker_grov=1, lös_god_n=6)
    rows = [_row(f"norska {ph} {b}", s, **f, lös_god_grov=3 if s == 1 else 1) for ph in ("fred", "kris", "krig") for b in ("ja", "nej") for s in (1, 2)]
    assert facitmatt.compared(rows) == []                       # tolv spel, två farvatten
    one = [r for r in rows if r["key"] == "norska fred ja"]
    assert facitmatt.share(rows, "lös_god_grov", "lös_god_n") == pytest.approx(facitmatt.share(one, "lös_god_grov", "lös_god_n"))
    assert facitmatt.place(_row("duell krig ja", 1)) == facitmatt.place(rows[0])


def test_the_same_game_twice_counts_once_and_missions_stand_apart(capsys):
    rows = [_row("norska krig ja", s, lös_god_n=10, lös_god_grov=s) for s in (1, 2)]
    facitmatt.report([*rows, rows[0], _row("norska krig ja", 2, lös_god_n=9)])
    out = capsys.readouterr().out
    assert "2 spel i 2 farvatten" in out and "OBS: 2 rader" in out and "1 av dem har andra tal" in out
    facitmatt.report([*rows, {**_row("duell krig ja", 1, lös_god_n=7), "med": False, "mins_med": 240}])
    sea, task = capsys.readouterr().out.split("uppdragsspelen")
    assert "2 spel i 2 farvatten" in sea and "OBS" not in sea and "1 spel i 1 farvatten" in task and "240 minuter" in task


@pytest.mark.slow
@pytest.mark.parametrize("area, phase", [("norska", "krig"), ("giuk", "kris")])
def test_the_game_is_the_same_with_the_meter(area, phase):
    def play(on):
        g, rows = skytt.sea_game(area, 1, phase), []
        cap, meter = skytt.sea_bot("ja", 1), Facitmatt(g) if on else None
        cap.begin(g)
        skytt._play(g, cap, None, 3600, rows.append, meter=meter)
        del g.command                                           # `_play` skriver av order genom den, och den går inte att spara
        return json.dumps(rows, default=str), json.dumps(g.to_state(), default=str), meter
    (a, sa, _), (b, sb, m) = play(False), play(True)
    assert a == b and sa == sb
    assert m.facit()["rap_n"] > 0 and "mätaren_föll" not in m.n
