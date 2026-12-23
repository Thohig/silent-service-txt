"""Kaptenens hytt (H1–H4): platsen, tiden till en vald händelse, direktiven till starpom och skrivbordet."""
from __future__ import annotations

import random

import pytest

from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.cabin import SLOW_S, STOP_S, SpoolTo
from sim.stations.radio import RadioStation
from sim.stations.starpom import FirstOfficer


@pytest.fixture
def g():
    game = Game(build_scenario("kuba", random.Random(3)), seed=3)
    game.reports = []
    game.bus.subscribe(ReportDelivered, lambda e: game.reports.append(e.report))
    return game


def xo(g) -> FirstOfficer:
    return g.station(FirstOfficer)


def run(g, n):
    for _ in range(n):
        g.tick()


def said(g, type_):
    return [r for r in g.reports if r.type == type_]


@pytest.mark.parametrize("order", ["gå hytten", "gå 2", "starpom har befälet"])
def test_i_hytten_har_starpom_alltid_befalet(g, order):
    g.command(order)
    s = g.status()
    assert (s.command, s.captain_at) == ("starpom", "cabin")
    g.command("gå centralen")
    s = g.status()
    assert (s.command, s.captain_at) == ("captain", "central")


def test_tiden_valjs_bara_i_hytten(g):
    g.command("tid till samband")
    run(g, 5)
    assert g.time_scale == 1 and said(g, "cabin.refused")


@pytest.mark.parametrize("text,what", [("tid till samband", "window"), ("tid till nästa sambandstid", "window"), ("tid till målet", "goal"),
                                       ("tid till kontakt", "contact"), ("låt tiden gå till nästa kontakt", "contact")])
def test_orden(g, text, what):
    assert g.registry.parse(text) == SpoolTo(what)


def test_klockslaget(g):
    assert g.registry.parse("tid till 04:30") == SpoolTo("clock", 4 * 3600 + 1800)
    assert type(g.registry.parse("tid till 25:00")).__name__ == "Unknown"
    assert type(g.registry.parse("tid 10")).__name__ == "SetTimeScale"


def quiet(g, monkeypatch):
    """Ingen väcker: bara tiden prövas."""
    monkeypatch.setattr(FirstOfficer, "_wake", lambda *a, **k: None)
    monkeypatch.setattr(FirstOfficer, "keeps_time_scale", lambda *a: True)


def test_tiden_saktar_fore_klockslaget_och_gar_aldrig_forbi(g, monkeypatch):
    quiet(g, monkeypatch)
    g.command("gå hytten")
    t = g.now + 1200
    g.command(f"tid till {g.clock_str(t)[:5]}")
    want = xo(g).spool.t
    assert g.time_scale == 60 and abs(want - t) < 60
    scales = {}
    while xo(g).spool is not None:
        g.tick()
        scales[want - g.now] = g.time_scale
        assert g.now < want
    assert g.now == want - STOP_S and g.time_scale == 1
    assert scales[SLOW_S + 1] == 60 and scales[SLOW_S] == 10
    run(g, 5)
    assert said(g, "cabin.reached")


def test_till_sambandstiden(g, monkeypatch):
    quiet(g, monkeypatch)
    radio = g.station(RadioStation)
    w = next(w for w in radio.windows if w > g.now + STOP_S)
    g.command("gå hytten")
    g.command("tid till samband")
    assert xo(g).spool.t == w and g.status().spool == f"till sambandet {g.clock_str(w)[:5]}"
    while g.time_scale > 1:
        g.tick()
    assert g.now == w - STOP_S


def test_till_malet(g, monkeypatch):
    from sim.stations.navigation import NavigationStation
    from sim.events import PositionReported
    quiet(g, monkeypatch)
    nav = g.station(NavigationStation)
    g.bus.publish(PositionReported(g.now, "Posten", nav.est_x + 0.0, nav.est_y + 2.0, 0.1, g.now, "test"))
    g.command("djup 60, fart 6, kurs mot Posten")
    run(g, 120)
    g.command("gå hytten")
    g.command("tid till målet")
    assert g.time_scale == 60
    while xo(g).spool is not None:
        g.tick()
    name, d, left = nav.goal_left()
    assert name == "Posten" and 0 < left <= STOP_S and g.time_scale == 1


def test_utan_mal_sager_starpom_nej(g):
    g.command("gå hytten")
    g.command("tid till målet")
    run(g, 5)
    assert g.time_scale == 1 and "inget mål" in said(g, "cabin.refused")[0].text


def test_en_fraga_avbryter_och_fortsatt_tar_upp_valet(g):
    g.command("gå hytten")
    g.command("tid till samband")
    assert g.time_scale == 60
    xo(g)._wake("question", {"kind": "convoy"})
    assert g.time_scale == 1 and g.status().phone == "ring" and g.status().spool_paused
    run(g, 3)
    assert g.time_scale == 1
    g.command("fortsätt")
    assert g.time_scale == 1            # telefonen ringer än
    g.command("svara")
    g.command("fortsätt")
    assert g.time_scale == 60 and not g.status().spool_paused


def test_faran_tar_kaptenen_till_centralen(g):
    g.command("gå hytten")
    g.command("tid till samband")
    xo(g)._wake("danger", {"kind": "hunted"})
    s = g.status()
    assert (s.captain_at, s.command, s.time_scale, s.spool) == ("central", "captain", 1, None)


def test_annat_nytt_ar_en_lapp_och_tiden_gar(g):
    g.command("gå hytten")
    g.command("tid till samband")
    xo(g)._wake("info", {"kind": "civil", "designation": "S-9", "label": "fiskebåt"})
    assert g.time_scale == 60
    assert g.status().notes[-1][1] == "S-9, fiskebåt, i plottet."


def test_nasta_kontakt(g, monkeypatch):
    quiet(g, monkeypatch)
    g.command("gå hytten")
    known = {t.designation for t in g.knowledge.tracks.values()}
    g.command("tid till kontakt")
    for _ in range(4 * 3600):
        g.tick()
        if xo(g).spool is None:
            break
    new = [t.designation for t in g.knowledge.tracks.values() if t.designation not in known]
    assert new and g.time_scale == 1


def test_annan_tid_och_annat_rum_avslutar_valet(g):
    g.command("gå hytten")
    g.command("tid till samband")
    g.command("tid 5")
    assert g.time_scale == 5 and xo(g).spool is None
    g.command("tid till samband")
    g.command("gå maskinrummet")
    assert xo(g).spool is None and g.time_scale <= 10


@pytest.mark.parametrize("at,command", [("mess", True), ("kojer", False)])
def test_en_gammal_sparfil_med_kaptenen_i_massen_eller_kojen(g, at, command):
    import json
    x = xo(g)
    x.captain_at, x.in_command = at, command
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    s = g2.status()
    assert (s.captain_at, s.command) == ("cabin", "starpom")
    g2.tick()
    g2.command("gå centralen")
    assert g2.status().command == "captain"


def test_valet_sparas(g):
    import json
    g.command("gå hytten")
    g.command("tid till samband")
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert xo(g2).spool == xo(g).spool
