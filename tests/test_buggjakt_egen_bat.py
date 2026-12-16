"""Buggjakt (egen båt): läckvattnets rest, trimmaren mot en tom tank, sjön under uppstigning till
ytläge och det fastnade djuprodret i back."""
import random

from sim import damage as D
from sim import trim as T
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario


def _game(depth=100.0, speed=4.0, seed=1):
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    w = g.world
    w.spawners.clear()
    w.contacts, w.ais = [], []
    st = w.own.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = speed
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _run(g, n):
    for _ in range(n):
        g.tick()


def test_resten_under_lanspumparnas_grans_skramlar_inte():
    g, _ = _game()
    own = g.world.own
    _run(g, 5)
    before = own.radiated_level(g.world.env)
    own.add_leak(5, "packbox")
    _run(g, 3600)
    assert not own.sys.dmg.leaks and own.sys.hull >= 0.7
    assert 0 < own.sys.flooding <= D.DRY_T and not D.pumping(own)
    assert abs(own.radiated_level(g.world.env) - before) < 0.5


def test_trimmaren_pumpar_inte_om_och_om_mot_en_tom_tank():
    g, reports = _game(speed=12)
    own = g.world.own
    _run(g, 5)
    own.sys.trim.ballast_t = T.BALLAST_MIN_T
    own.sys.flooding = 40
    # länge: fore_est är brusig och passerar flyttgränsen med några minuters mellanrum
    # (länspumparna tömmer avdelningen: efter ~1000 s är båten lätt och han tar in vatten igen)
    for i in range(1500):
        g.tick()
        if g.active_suggestion() is not None:
            g.command("nej")
        if i == 900:
            assert own.sys.trim.ballast_t == T.BALLAST_MIN_T
    types = [r.type for r in reports]
    assert "trim.auto" not in types
    # i fara får han flytta vatten för–akter, men ingen utpumpning ur den tomma tanken
    assert not [r for r in reports if r.type == "trim.danger" and r.data["ballast"]]
    assert "trim.done" not in types
    assert types.count("trim.limit") == 1


def test_trimmaren_sager_inte_trimmad_nar_tanken_tar_slut():
    g, reports = _game(speed=12)
    own = g.world.own
    _run(g, 5)
    own.sys.trim.ballast_t = T.BALLAST_MIN_T + 3
    own.sys.flooding = 40
    for _ in range(300):
        g.tick()
        if g.active_suggestion() is not None:
            g.command("nej")
    types = [r.type for r in reports]
    assert "trim.danger" in types or "trim.auto" in types     # han pumpar det som går
    assert "trim.done" not in types
    assert types.count("trim.limit") == 1
    assert own.sys.trim.ballast_t == T.BALLAST_MIN_T


def test_ytlage_i_grov_sjo_ger_varken_djupforslag_eller_larm():
    g, reports = _game(depth=40, speed=4)
    g.world.env.sea_state = 6
    _run(g, 2)
    g.command("ytläge")
    for _ in range(400):
        g.tick()
        if g.world.own.surfaced:
            break
    assert g.world.own.surfaced
    types = [r.type for r in reports]
    assert "trim.heave" not in types and "broach" not in types


def test_dyklage_i_back_sags_som_dyklage():
    g, reports = _game(speed=3)
    own, st = g.world.own, g.world.own.state
    own.sys.health["planes"] = 0.2
    own.sys.dmg.planes_jam, own.sys.dmg.jam_left = 1, D.JAM_MANUAL_S
    st.order_speed(5, astern=True)
    _run(g, 90)
    assert st.astern and st.speed >= 2
    sug = [r for r in reports if r.type == "dc.suggest.jam" and r.data.get("astern")]
    assert sug and sug[-1].data["order"] == "stopp"
    assert "dykläge" in sug[-1].text and "stigläge" not in sug[-1].text
    assert not any("stigläge" in r.text for r in reports if r.type == "dc.suggest.jam")
