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


# --- direktiven (H2) -----------------------------------------------------------------
from sim.advice import Concern, Level  # noqa: E402
from sim.events import PositionReported  # noqa: E402
from sim.geo import angle_diff, bearing_to, distance  # noqa: E402
from sim.stations.directives import AREA_NM, STEP_S, Directive  # noqa: E402
from sim.stations.navigation import NavigationStation  # noqa: E402


def place(g, dx, dy, task=True):
    nav = g.station(NavigationStation)
    g.bus.publish(PositionReported(g.now, "Posten", nav.est_x + dx, nav.est_y + dy, 0.1, g.now, "test", task=task))
    return nav.est_x + dx, nav.est_y + dy


@pytest.mark.parametrize("text,want", [
    ("direktiv posten", Directive("task", "post")), ("starpom gå till posten", Directive("task", "post")),
    ("direktiv patrullera här", Directive("task", "area")), ("direktiv följ s-3", Directive("task", "follow", "S-3")),
    ("direktiv håll undan", Directive("task", "evade")), ("direktiv inget", Directive("task", None)),
    ("direktiv tyst", Directive("care", "quiet")), ("direktiv snabbt", Directive("care", "fast")),
    ("direktiv ring bara vid fara", Directive("ring", "danger")), ("direktiv ring alltid", Directive("ring", "contacts"))])
def test_direktivens_ord(g, text, want):
    assert g.registry.parse(text) == want


def test_direktiven_galler_bara_med_starpom_i_befal(g):
    g.command("direktiv tyst")
    run(g, 5)
    assert said(g, "xo.directive.refused") and xo(g).directives.care is None


def test_till_posten_och_sedan_patrull_dar(g, monkeypatch):
    quiet(g, monkeypatch)
    x, y = place(g, 0.0, 4.0)
    g.command("djup 60, kurs 180, fart 6")
    g.command("gå hytten")
    g.command("direktiv posten")
    assert abs(angle_diff(g.boat.state.ordered_course, 0)) < 2
    nav = g.station(NavigationStation)
    far = 0.0
    for _ in range(4 * 3600):
        g.tick()
        if xo(g).directives.task == "area":
            far = max(far, distance(nav.est_x, nav.est_y, x, y))
    assert xo(g).directives.task == "area" and 0 < far < AREA_NM + 2
    assert any("framme vid posten" in t for _, t in xo(g).notes)


def test_utan_post_sager_starpom_nej(g):
    g.knowledge.task_place = None
    g.command("gå hytten")
    g.command("direktiv posten")
    run(g, 3)
    assert "ingen post" in said(g, "xo.directive.refused")[0].text


@pytest.mark.parametrize("care,top", [("tyst", 4), ("normal", 8), ("snabb", 14)])
def test_forsiktigheten_ar_farten(g, care, top):
    g.command("djup 60, fart 6, turbin")
    run(g, 300)
    g.command("gå hytten")
    g.command(f"direktiv {care}")
    assert g.boat.state.ordered_speed <= top and (care != "tyst" or g.boat.state.ordered_speed == 4)
    from sim.acoustics import cavitation_speed
    assert g.boat.state.ordered_speed < cavitation_speed(g.boat.state.depth)


def test_radda_baten_gar_fore_direktivet(g, monkeypatch):
    place(g, 0.0, 6.0)
    g.command("kurs 180, fart 6")
    g.command("gå hytten")
    monkeypatch.setattr(g, "concerns", lambda: [Concern(Level.SAVE, "torpedo", g.now, ("course",))])
    g.command("direktiv posten")
    run(g, 2 * STEP_S)
    assert g.boat.state.ordered_course == 180


def test_kaptenens_kurs_per_telefon_avslutar_uppgiften(g, monkeypatch):
    quiet(g, monkeypatch)
    place(g, 0.0, 8.0)
    g.command("gå hytten")
    g.command("direktiv posten")
    run(g, 5)
    g.command("kurs 200")
    run(g, 2 * STEP_S)
    assert g.boat.state.ordered_course == 200 and xo(g).directives.task is None


def test_hall_undan_vander_bort_fran_fartyget(g, monkeypatch):
    class Kontakt:
        threat, last_bearing, solution, designation, held = True, 10.0, None, "S-1", True
    g.command("kurs 010, fart 5, djup 60")
    g.command("gå hytten")
    monkeypatch.setattr(xo(g), "_in_danger", lambda: False)
    monkeypatch.setattr(g.knowledge, "tracks", {99: Kontakt()})
    order = xo(g)._away() if xo(g).directives.task else None
    xo(g).directives = xo(g).directives.__class__(task="evade")
    order = xo(g)._away()
    c = float(order.split(",")[0].split()[1])
    assert abs(angle_diff(c, 190)) <= 60


@pytest.mark.parametrize("ring,kind,level,rings", [
    ("alltid", "civil", "info", True), ("örlog", "civil", "info", False), ("örlog", "contact", "question", True),
    ("fara", "contact", "question", False), ("fara", "telegram", "question", False), ("fara", "window", "question", True)])
def test_nar_starpom_ringer(g, ring, kind, level, rings):
    g.command("gå hytten")
    g.command(f"direktiv ring {ring}")
    data = {"civil": {"designation": "S-1", "label": "x"}, "telegram": {"number": 1}, "window": {"clock": "10:00"},
            "contact": {"designation": "S-1", "label": "x", "bearing": 3.0}}[kind]
    xo(g)._wake(level, {"kind": kind, **data})
    assert (g.status().phone == "ring") == rings
    assert g.status().notes                 # lappen ligger där i alla fall


def test_uppgiften_slutar_i_centralen_och_resten_star_kvar(g):
    g.command("gå hytten")
    g.command("direktiv patrullera")
    g.command("direktiv tyst")
    g.command("direktiv ring fara")
    assert g.status().directives == ("patrullera här", "tyst", "bara fara")
    g.command("gå centralen")
    d = xo(g).directives
    assert (d.task, d.care, d.ring) == (None, "quiet", "danger")


def test_direktiven_sparas(g):
    import json
    g.command("gå hytten")
    g.command("direktiv patrullera")
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert xo(g2).directives == xo(g).directives


# --- äldre sparfiler (H4) ------------------------------------------------------------------
def _old(g, at, in_command, **fields):
    """Sparfilen som version 6 skrev den: med kortleken, sömnen och en rapport från mässen i kön."""
    import json
    from sim.reports import Report
    from sim.stations.starpom import FirstOfficer as XO
    g.queue.submit(Report(g.now + 50, "Mässen", "xo.phone.silent", {"about": "hunt", "n": 0}, kind="info"))
    state = json.loads(json.dumps(g.to_state()))
    state["version"] = 6
    objects = state["objects"]
    report = next(o for o in objects if o["c"] == "sim.reports:Report" and o["s"]["speaker"] == "Mässen")
    report["s"]["type"] = "mess.talk"
    leken = len(objects)
    objects.append({"c": "sim.durak:Durak", "s": {"deck": [1, 2], "phase": "attack"}})
    for i, tag in enumerate(("sim.stations.mess:GoToMess", "sim.stations.starpom:WakeAt")):     # orderna, med klassen som nyckel
        objects.append({"c": tag, "s": {}})
        game = next(o for o in objects if o["c"] == "sim.game:Game")["s"]
        v = game["_ordered"]
        box = objects[v["$r"]]["box"] if "$r" in v else v
        box.setdefault("$d", []).append([{"$c": tag}, {"$t": [{"$r": len(objects) - 1}, i]}])
    me = next(o for o in objects if o["c"] == f"{XO.__module__}:FirstOfficer")
    me["s"].update(cards={"$r": leken}, cards_played=2, sleeping=False, wake_at=None, talk_wait_s=3.0,
                   captain_at=at, in_command=in_command, **fields)
    return state


@pytest.mark.parametrize("at,in_command", [("mess", True), ("kojer", False), ("kojer", True), ("cabin", True)])
def test_en_kapten_i_massen_eller_kojen_hamnar_i_hytten(g, at, in_command):
    run(g, 5)
    g2 = Game.from_state(_old(g, at, in_command))
    s = g2.status()
    assert (s.captain_at, s.command) == ("cabin", "starpom")
    x = xo(g2)
    assert not any(hasattr(x, f) for f in ("cards", "sleeping", "wake_at", "talk_wait_s"))
    seen = []
    g2.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    run(g2, 120)                                 # kön med mässens replik går att läsa upp utan den
    assert not [r for r in seen if r.type.startswith("mess")]
    g2.command("gå centralen")
    assert g2.status().command == "captain"


def test_den_som_bett_bli_vackt_far_tiden_till_klockslaget(g):
    state = _old(g, "cabin", True)
    next(o for o in state["objects"] if o["c"].endswith(":FirstOfficer"))["s"].update(wake_at=g.now + 1200, sleeping=True)
    g2 = Game.from_state(state)
    assert xo(g2).spool.what == "clock" and xo(g2).spool.t == g.now + 1200
    run(g2, 3)
    assert g2.time_scale == 60


@pytest.mark.parametrize("text", ["sov", "mässen", "lägg 3", "ny giv", "väck mig 04:30", "spela vidare"])
def test_orden_for_massen_och_somnen_ar_borta(g, text):
    from sim.orders import Unknown
    assert isinstance(g.registry.parse(text), Unknown)
