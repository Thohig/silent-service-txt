"""Kaptenens hytt (H1–H4): platsen, tiden till en vald händelse, direktiven till starpom och skrivbordet."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from sim.en import tr
from sim.events import ReportDelivered
from sim.game import Game
from sim.scenario import build_scenario
from sim.stations.cabin import SLOW_S, STOP_S, SpoolTo
from sim.stations.cabin_goal import ARRIVED_NM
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
    assert name == "Posten" and 0 < d <= ARRIVED_NM and g.time_scale == 1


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
from sim.stations.directives import AREA_NM, EVADE_KN, STEP_S, Directive  # noqa: E402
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


@pytest.mark.parametrize("words", ["normal", "snabb", "håll undan"])
def test_svansen_gar_fore_direktivets_fart(g, words):
    """Medan vi skakar av oss skuggaren styr vakthavandes råd farten: annars gick starpom upp på turbin igen efter varje råd att smyga."""
    g.command("djup 60, smygmotor, fart 3")
    run(g, 60)
    g.knowledge.order_tasks, g.knowledge.order_tasks_t = frozenset({"svansen"}), g.now
    g.command("gå hytten")
    n = len(xo(g).decisions)
    g.command(f"direktiv {words}")
    run(g, 120)
    given = " ".join(o for _, o in xo(g).decisions[n:])
    assert "turbin" not in given and "fart" not in given and g.boat.state.ordered_speed == 3
    assert sum("skuggaren" in t for _, t in xo(g).notes) == (words != "håll undan")      # ingen nära: ingen fart att vänta med
    g.knowledge.order_tasks = frozenset()               # nästa order: direktivet gäller igen
    if words != "håll undan":
        run(g, 60)
        assert g.boat.state.ordered_speed > 3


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


def fiende(g, monkeypatch, near=True):
    monkeypatch.setattr(xo(g), "_close", lambda: [(1.0, 10.0)] if near else [])


def undan(g, monkeypatch, before="kurs 190, fart 1, djup 100", near=True):
    """I hytten med `direktiv håll undan`, en fiende i 010 och inget annat som säger något; kursen är redan bort från den."""
    quiet(g, monkeypatch)
    g.command(before)
    g.boat.state.depth = g.boat.state.ordered_depth
    monkeypatch.setattr(xo(g), "_in_danger", lambda: False)
    monkeypatch.setattr(xo(g), "_radio", lambda: None)
    monkeypatch.setattr(g.station(NavigationStation), "fix_first", lambda: False)
    fiende(g, monkeypatch, near)
    g.command("gå hytten")
    g.command("direktiv håll undan")
    return g.boat.state


def test_hall_undan_ger_ocksa_fart(g, monkeypatch):
    from sim.acoustics import cavitation_speed
    st = undan(g, monkeypatch)
    assert st.ordered_speed == EVADE_KN < cavitation_speed(st.depth) and abs(angle_diff(st.ordered_course, 190)) < 1


def test_hall_undan_gar_under_kavitationsfarten_dar_vi_ar(g, monkeypatch):
    from sim.acoustics import cavitation_speed
    st = undan(g, monkeypatch, "kurs 190, fart 1, djup 60")
    st.ordered_depth, st.depth = 100, 20            # på väg ned: det grundaste gäller
    st.order_speed(1)
    assert xo(g)._away_speed() + 1 <= cavitation_speed(20)
    st.order_speed(12)
    assert xo(g)._away_speed() + 1 <= cavitation_speed(20)       # för fort sänks också utan ett direktiv om farten


@pytest.mark.parametrize("care,kn", [("tyst", 4), ("normal", 8), ("snabb", 9)])
def test_hall_undan_i_farten_direktivet_sager(g, monkeypatch, care, kn):
    quiet(g, monkeypatch)
    g.command("gå hytten")
    g.command(f"direktiv {care}")
    g.command("gå centralen")
    undan(g, monkeypatch)
    g.boat.state.order_speed(1)
    assert xo(g)._away_speed() == kn                # snabb: en knop under kavitationsfarten på 100 m


def test_hall_undan_begar_inte_mer_an_maskin_klarar(g, monkeypatch):
    undan(g, monkeypatch, "kurs 190, fart 1, djup 100, smygmotor")
    assert xo(g)._away_speed() in (None, 5) and g.boat.state.ordered_speed == 5
    monkeypatch.setattr(type(g.boat), "max_speed", lambda self: 0.0)
    assert xo(g)._away_speed() is None


def test_hall_undan_sager_nej_till_vantlaget_och_varfor(g, monkeypatch):
    """Kaptenen 2026-12-24: under `direktiv håll undan` följde starpom rådet om väntläget, och båten låg stilla vid fartygens väg."""
    from sim.advice import Level
    from sim.reports import Report
    from sim.stations.navigation.tasks import Wait
    undan(g, monkeypatch)
    nav = g.station(NavigationStation)

    def rad(order, type="nav.suggest.record_wait", **d):
        g._deliver(Report(g.now, nav.role.value, type, {"order": order, "range": 3.0, "side": 1.0, "minutes": 40, "quiet": True, "depth": 50,
                          "kind": "sand", "advice": {"mark": type, "key": "x", "level": Level.MISSION, "needed": False, "before": {}, "follows": (), "deadline": None}, **d}, kind="suggest"))
        run(g, 3)
    rad("smygmotor, djup 50, väntläget")
    assert not isinstance(nav.steer, Wait) and xo(g).decisions[-1][1].startswith("nej till smygmotor")
    assert "Vi håller undan, enligt ert direktiv" in said(g, "xo.decline")[-1].text
    rad("botten", "nav.suggest.settle")                 # rådet om botten följer han som förut
    assert xo(g).decisions[-1][1] == "botten"
    g.command("direktiv inget")
    rad("smygmotor, djup 50, väntläget")
    assert xo(g).decisions[-1][1].startswith("smygmotor")


def test_hall_undan_ror_inte_farten_utan_nagon_att_halla_undan_fran(g, monkeypatch):
    assert undan(g, monkeypatch, near=False).ordered_speed == 1


@pytest.mark.parametrize("stop", ["fart 0", "stopp", "ligg still"])
def test_kaptenens_egen_stopporder_star_mot_hall_undan(g, monkeypatch, stop):
    st = undan(g, monkeypatch, f"kurs 190, djup 100, fart 0, {stop}")
    st.speed = 0.0
    run(g, 2 * STEP_S)
    assert st.ordered_speed == 0 and any("som ni beordrade" in t for _, t in xo(g).notes)
    g.command("direktiv tyst")                      # han säger något om farten: då går vi
    assert st.ordered_speed == 4


def test_kaptenens_fart_per_telefon_star_mot_hall_undan(g, monkeypatch):
    st = undan(g, monkeypatch)
    run(g, 5)
    g.command("fart 0")
    run(g, 2 * STEP_S)
    assert st.ordered_speed == 0
    g.command("fart 2")
    run(g, 2 * STEP_S)
    assert st.ordered_speed == 2


def test_ett_stopp_som_besattningen_foreslagit_ar_inte_kaptenens(g, monkeypatch):
    g.accepting = True
    g.command("fart 0")
    g.accepting = False
    assert xo(g).stopped_t is None
    g.command("fart 0")
    assert xo(g).stopped_t is not None
    g.command("fart 3")
    assert xo(g).stopped_t is None


@pytest.mark.parametrize("level", [Level.SAVE, Level.ESCAPE])
def test_radda_baten_och_undkomma_gar_fore_hall_undan(g, monkeypatch, level):
    quiet(g, monkeypatch)
    g.command("kurs 010, fart 1, djup 100")
    fiende(g, monkeypatch)
    monkeypatch.setattr(g, "concerns", lambda: [Concern(level, "hunted", g.now, ("speed",))])
    g.command("gå hytten")
    g.command("direktiv håll undan")
    run(g, 2 * STEP_S)
    assert (g.boat.state.ordered_course, g.boat.state.ordered_speed) == (10, 1)


@pytest.mark.parametrize("where", ["wait", "bottom", "settle"])
@pytest.mark.parametrize("hunted", [False, True])
def test_i_vantlaget_och_pa_botten_ligger_vi_kvar(g, monkeypatch, where, hunted):
    st = undan(g, monkeypatch, "kurs 010, fart 1, djup 100", near=False)
    fiende(g, monkeypatch)
    monkeypatch.setattr(xo(g), "_in_danger", FirstOfficer._in_danger.__get__(xo(g)))
    if hunted:
        g.knowledge.hunt_t = g.now
    if where == "wait":
        monkeypatch.setattr(type(g.station(NavigationStation)), "goal", "wait")
    else:
        setattr(g.boat.sys, {"bottom": "on_bottom", "settle": "settle"}[where], True)
    xo(g)._direct()
    assert (st.ordered_course, st.ordered_speed) == (10, 1)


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


def telegram(g, phase=None, tasks=None, **fleet):
    """Ett telegram från staben, som radion lägger det i kunskapen."""
    from sim.radiogram import RadioMessage
    from sim.world_map import FleetWord
    g.station(RadioStation).relayed(RadioMessage("FRÅN HUVUDSTABEN.", {} if tasks is None else {"tasks": tasks},
                                                 world=None if phase is None else FleetWord(phase, **fleet)), via="vlf")


@pytest.mark.parametrize("ring", ["fara", "örlog"])
@pytest.mark.parametrize("phase,recalled,rings", [("krig", False, True), ("avtal", False, True), (None, True, True), (None, False, False),
                                                  ("kris", False, False)])
def test_vandpunkten_och_hemkallelsen_ringer_alltid(g, ring, phase, recalled, rings):
    """S6 (granskningen av utläggning 7): med `direktiv ring fara` blev kriget en lampa, och tiden gick vidare i 60×."""
    for order in ("gå hytten", f"direktiv ring {ring}", "tid till kontakt"):
        g.command(order)
    run(g, 5)
    assert g.time_scale == 60
    g.scenario.escape_task = "ut"
    telegram(g, phase, ("ut",) if recalled else None)
    run(g, 12)
    assert (g.status().phone == "ring") == (rings or ring == "örlog")
    assert g.time_scale == (1 if rings or ring == "örlog" else 60)
    assert [t for _, t in xo(g).notes].count("Telegram från staben, mottagning nummer 1.") == 1


@pytest.mark.parametrize("phase", ["krig", "avtal"])
def test_ett_telegram_om_en_kamrat_ringer_inte_som_vandpunkten(g, phase):
    """Stabens telegram om båtarna i andra hav har alltid läget med sig: efter krigsutbrottet ringde vart och ett."""
    from sim.world_map import FleetBoat
    for order in ("gå hytten", "direktiv ring fara", "tid till kontakt"):
        g.command(order)
    run(g, 5)
    telegram(g, phase, boats=(FleetBoat("B-77", "clyde"),))
    telegram(g, phase, gone=("B-77",))
    run(g, 12)
    assert g.status().phone != "ring" and g.time_scale == 60
    assert sum("Telegram från staben" in t for _, t in xo(g).notes) == 2
    telegram(g, phase)                      # vändpunkten själv ringer också om ett sådant telegram hann före
    run(g, 12)
    assert g.status().phone == "ring" and g.time_scale == 1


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


@pytest.mark.parametrize("text,says", [
    ("sov", "tid till 04:30"), ("vila", "tid till 04:30"), ("väck mig 05:15", "tid till 05:15"), ("väck mig vid 4", "tid till 04:00"),
    ("gå mässen", "Avdelning 2 är er hytt"), ("mässen", "gå hytten"), ("spela kort", "gå hytten"), ("lägg 3", "gå hytten")])
@pytest.mark.parametrize("cabin", [False, True])
def test_de_borttagna_orderna_visar_till_hytten(g, text, says, cabin):
    if cabin:
        g.command("gå hytten")
    g.command(text)
    run(g, 5)
    assert says in said(g, "order.unknown")[-1].text
    assert (xo(g).in_command, g.active_suggestion()) == (cabin, None)


@pytest.mark.parametrize("text", ["gå kojen", "gå kojerna", "gå till kojs"])
def test_kojen_ar_hytten(g, text):
    g.command(text)
    assert g.status().captain_at == "cabin"
    assert not any("koj" in line.text for line in g.rooms().lines)


@pytest.mark.parametrize("text", ["gå kojern", "gå kojn", "gå mässn"])
def test_ett_gammalt_ord_foreslas_aldrig_bara_det_nya(g, text):
    assert g.registry.guess(text) == "gå hytten"


# --- granskningens fynd (2026-12-24) ------------------------------------------------------------
CABIN_ORDERS = [*(s.help for s in FirstOfficer.COMMANDS if s.help and "(" not in s.help), "gå torpedrummet", "gå tornet", "tid till samband", "tid till målet",
                "tid till kontakt", "direktiv posten", "direktiv patrullera", "direktiv håll undan", "direktiv inget", "direktiv tyst",
                "direktiv normal", "direktiv snabb", "direktiv ring alltid", "direktiv ring örlog", "direktiv ring fara", "svara", "fortsätt",
                "lägesrapport", "gå kojen", "gå mässen", "väck mig 04:30"]


def misspelt(order):
    """En bokstav bort, en dubbel och två omkastade, i varje ord på minst fyra bokstäver."""
    words = order.split()
    for i, w in enumerate(words):
        if len(w) >= 4 and w.isalpha():
            m = len(w) // 2
            for bad in (w[:-1], w[:m] + w[m + 1:], w[:m] + w[m] + w[m:], w[:m] + w[m + 1:m + 2] + w[m] + w[m + 2:]):
                yield " ".join([*words[:i], bad, *words[i + 1:]])


def test_ingen_felstavning_i_hytten_stoppar_spelet_eller_ringer():
    """Varje felstavning av hyttens order: klockan går, och frågan "Menade ni …?" blir varken ett samtal eller en lapp."""
    game = Game(build_scenario("kuba", random.Random(950)), seed=950)
    seen, calls = [], []
    game.bus.subscribe(ReportDelivered, lambda e: seen.append(e.report))
    x = xo(game)
    texts = sorted({t for o in CABIN_ORDERS for t in misspelt(o)})
    assert len(texts) > 100
    wake = FirstOfficer._wake
    x._wake = lambda level, reason: (calls.append(reason), wake(x, level, reason))
    for text in texts:
        if not x.in_command:
            game.command("gå hytten")
        game.command(text)
        run(game, 8)
        game.suggestion = None
    assert sum(r.type == "order.did_you_mean" for r in seen) > 60
    assert not [c for c in calls if (c.get("why") or {}).get("type") == "order.did_you_mean"]
    assert not any("Menade ni" in t for _, t in x.notes)


def test_ja_pa_menade_ni_verkstaller_i_hytten(g):
    g.command("gå hytten")
    g.command("direktiv tyts")
    run(g, 6)
    g.command("ja")
    assert xo(g).directives.care == "quiet"


def test_den_som_bara_gar_igenom_hytten_behaller_befalet(g):
    """Båtremsans pilar från centralen till torpedrummet går genom hytten, och tillbaka."""
    g.set_time_scale(2, "test")
    for order, at in (("gå hytten", "cabin"), ("gå torpedrummet", "torpedrum"), ("gå hytten", "cabin"), ("gå centralen", "central")):
        g.command(order)
        run(g, 5)
        assert (g.status().captain_at, g.status().command) == (at, "starpom" if at == "cabin" else "captain")
    assert not said(g, "xo.handback") and g.time_scale == 2


@pytest.mark.parametrize("does", ["direktiv tyst", "starpom har befälet", "lägesrapport", "tid till samband", "tid 5", None])
def test_den_som_gjort_nagot_i_hytten_eller_stannat_har_lamnat_over(g, monkeypatch, does):
    quiet(g, monkeypatch)
    g.command("gå hytten")
    if does:
        g.command(does)
        run(g, 2)
    else:
        run(g, 121)
    g.command("gå torpedrummet")
    assert (g.status().captain_at, g.status().command) == ("torpedrum", "starpom")


def test_har_starpom_beslutat_pa_vagen_igenom_sager_han_det(g):
    g.command("gå hytten")
    run(g, 2)
    xo(g).decisions.append(("04:00", "djup 80"))
    g.command("gå torpedrummet")
    run(g, 5)
    assert g.status().command == "captain" and "djup 80" in said(g, "xo.handback")[0].text


def test_ett_direktiv_fran_forra_gangen_vantar_medan_kaptenen_gar_igenom(g, monkeypatch):
    quiet(g, monkeypatch)
    g.command("fart 5, djup 60")
    g.command("gå hytten")
    g.command("direktiv tyst")
    g.command("gå centralen")
    g.command("fart 5")
    g.command("gå hytten")
    run(g, 40)
    assert g.boat.state.ordered_speed == 5
    run(g, 120)
    assert g.boat.state.ordered_speed == 4


# tiden till målet
def suggest(g, role, order, level, type_="order.declined", **more):
    """Ett råd från en station, som det når starpom."""
    from types import SimpleNamespace
    r = SimpleNamespace(type=type_, role=role, alarm=False, speaker=f"{role} (X)", kind="suggest", text="",
                        data={"order": order, "advice": {"level": level, **more}})
    return xo(g)._objection(r, order)


def to_post(g, monkeypatch, nm=4.0, directive=False, task=True):
    quiet(g, monkeypatch)
    at = place(g, 0.0, nm, task=task)
    g.command("djup 60, fart 6, kurs mot Posten")
    run(g, 60)
    g.command("gå hytten")
    if directive:
        g.command("direktiv posten")
    g.command("tid till målet")
    assert xo(g).spool.name == "Posten"
    return at


@pytest.mark.parametrize("role", ["navigator", "plot", "sonar"])
@pytest.mark.parametrize("directive", [False, True])
def test_sokbenet_och_girarna_far_nej_pa_vag_till_malet(g, monkeypatch, role, directive):
    to_post(g, monkeypatch, directive=directive)
    for level in (Level.LEARN, Level.ROUTINE):
        assert suggest(g, role, "kurs 090", level)["why"] == "goal"
    assert suggest(g, role, "djup 80", Level.LEARN) is None
    assert suggest(g, role, "kurs 090", Level.SAVE) is None and suggest(g, role, "kurs 090", Level.ESCAPE) is None
    xo(g).spool = None
    why = suggest(g, role, "kurs 090", Level.LEARN)
    assert (why["why"] == "directive") if directive else why is None


def test_botten_far_nej_pa_vag_till_malet_om_ingen_jagar_oss(g, monkeypatch):
    to_post(g, monkeypatch)
    assert suggest(g, "navigator", "botten", Level.ESCAPE)["why"] == "goal"
    monkeypatch.setattr(type(g.knowledge), "hunted", lambda self, now: True)
    assert suggest(g, "navigator", "botten", Level.ESCAPE) is None
    monkeypatch.undo()
    xo(g).spool = None
    assert suggest(g, "navigator", "botten", Level.ESCAPE) is None


def test_uppdragets_egen_vag_far_ja_men_inte_nar_kaptenen_valt_en_annan_plats(g, monkeypatch):
    to_post(g, monkeypatch)
    assert suggest(g, "officer", "kurs 090", Level.MISSION) is None
    g.knowledge.task_place = "Annan"
    assert suggest(g, "officer", "kurs 090", Level.MISSION)["why"] == "goal"
    assert suggest(g, "radio", "kurs 090", Level.MISSION, needed=True) is None


@pytest.mark.parametrize("directive", [False, True])
def test_en_tillfallig_gir_avslutar_inte_valet(g, monkeypatch, directive):
    """Besättningen girar för något viktigare; starpom lägger tillbaka kursen och tiden går hela vägen fram."""
    x, y = to_post(g, monkeypatch, nm=3.0, directive=directive)
    nav = g.station(NavigationStation)
    run(g, 300)
    g.command("kurs 120", by="starpom")
    run(g, 5)
    assert xo(g).spool is not None and g.time_scale == 60
    for _ in range(3 * 3600):
        g.tick()
        if xo(g).spool is None:
            break
    assert [r.data["what"] for r in said(g, "cabin.reached")] in ([], ["goal"])
    run(g, 5)
    assert said(g, "cabin.reached")[0].data["what"] == "goal" and g.time_scale == 1
    assert distance(nav.est_x, nav.est_y, x, y) < 0.5


@pytest.mark.parametrize("directive", [False, True])
@pytest.mark.parametrize("paused", [False, True])
def test_hemkallelsen_avslutar_valet_och_kursen_hem_far_ja(g, monkeypatch, directive, paused):
    """S6: starpom avslog kursen hem gång på gång, för att målet i `tid till målet` låg åt ett annat håll."""
    to_post(g, monkeypatch, directive=directive, task=directive)
    if paused:
        xo(g)._pause_spool()
    if not directive:
        assert suggest(g, "navigator", "kurs 180", Level.MISSION)["why"] == "goal"
    g.scenario.escape_task = "ut"
    telegram(g, tasks=("ut",))
    run(g, 1)
    assert xo(g).spool is None and g.time_scale == 1
    assert suggest(g, "navigator", "kurs 180", Level.MISSION) is None
    run(g, 5)
    assert "kallat hem" in said(g, "cabin.reached")[0].text
    g.command("kurs 180", by="starpom")
    run(g, 120)
    assert g.boat.state.ordered_course == 180           # och direktivet för oss inte tillbaka till posten
    g.command("kurs mot Posten")                        # väljer kaptenen ett mål efteråt gäller det
    g.command("tid till målet")
    run(g, 5)
    assert xo(g).spool is not None


def test_hemkallelsen_sager_varfor_direktivet_slutar(g):
    for order in ("gå hytten", "direktiv patrullera"):
        g.command(order)
    run(g, 5)
    g.scenario.escape_task = "ut"
    telegram(g, tasks=("ut",))
    run(g, 2)
    notes = [t for _, t in xo(g).notes]
    assert xo(g).directives.task is None and "Staben har kallat hem oss. Direktivet är avslutat, vi håller kursen." in notes
    assert not any("ingen post" in t for t in notes)


def test_en_aldre_sparfil_efter_hemkallelsen_behaller_direktivet(g):
    """Fältet `_recall_seen` fanns inte: ett direktiv som gavs efter hemkallelsen ströks första sekunden."""
    from sim.game import Game
    from sim.state import load, save
    g.scenario.escape_task = "ut"
    telegram(g, tasks=("ut",))
    for order in ("gå hytten", "direktiv patrullera"):
        g.command(order)
    run(g, 5)
    assert g.recalled() and xo(g).directives.task == "area"
    del xo(g)._recall_seen
    old = load(save(g))
    assert isinstance(old, Game) and "_recall_seen" not in vars(xo(old))
    run(old, 5)
    assert xo(old).directives.task == "area" and not any("kallat hem" in t for _, t in xo(old).notes)


def test_kaptenens_egen_kurs_avslutar_valet(g, monkeypatch):
    to_post(g, monkeypatch)
    run(g, 5)
    g.command("kurs 200")
    run(g, 5)
    assert xo(g).spool is None and said(g, "cabin.reached")[0].data["what"] == "goal_off"


def moving(g, dx, dy, course, kn):
    nav = g.station(NavigationStation)
    g.bus.publish(PositionReported(g.now, "Styrkan", nav.est_x + dx, nav.est_y + dy, 0.1, g.now, "test", motion=(course, kn), task=True))


def test_ett_mal_som_gar_raknas_till_motet(g, monkeypatch):
    quiet(g, monkeypatch)
    moving(g, 0.0, 10.0, 180.0, 10.0)               # rakt mot oss: tio sjömil, vi 6 och det 10 knop
    g.command("djup 60, fart 6")
    run(g, 60)
    g.command("gå hytten")
    g.command("direktiv posten")
    g.command("tid till målet")
    t0 = g.now
    way = xo(g)._way_to("Styrkan")
    assert way.on and way.moving and abs(angle_diff(g.boat.state.ordered_course, 0)) < 5
    while xo(g).spool is not None and g.now - t0 < 7200:
        g.tick()
    assert 1200 < g.now - t0 < 2400 and distance(*g.own_position_estimate(), *g.knowledge.waypoints["Styrkan"].at(g.now)) < 1.5
    run(g, 5)
    assert said(g, "cabin.reached")[0].data["what"] == "goal"


def test_gar_malet_ifran_oss_sager_starpom_nej_genast(g, monkeypatch):
    quiet(g, monkeypatch)
    moving(g, 0.0, 10.0, 0.0, 18.0)
    g.command("djup 60, fart 6")
    run(g, 60)
    g.command("gå hytten")
    g.command("direktiv posten")
    g.command("tid till målet")
    run(g, 5)
    assert "hinner inte dit" in said(g, "cabin.refused")[0].text and g.time_scale == 1 and xo(g).spool is None


def test_direktivet_haller_moteskursen_mot_ett_mal_som_gar(g, monkeypatch):
    """Förut gav det kursen mot där målet är nu, och rev upp vakthavandes möteskurs var tionde minut."""
    quiet(g, monkeypatch)
    moving(g, 8.0, 8.0, 270.0, 5.0)
    g.command("djup 60, fart 6")
    run(g, 60)
    g.command("gå hytten")
    g.command("direktiv posten")
    seen = {round(g.boat.state.ordered_course)}
    for _ in range(3000):
        g.tick()
        seen.add(round(g.boat.state.ordered_course))
    assert len(seen) == 1 and seen != {45}


def test_direktivet_ger_navigatorens_kurs_en_gang_mot_det_vi_inte_hinner(g, monkeypatch):
    """Kursen som tar oss närmast är inte bäringen: jämförs den med bäringen beordrar starpom den om och om igen."""
    from sim.events import OrderIssued
    quiet(g, monkeypatch)
    moving(g, 6.0, 0.0, 340.0, 12.0)
    g.command("djup 60, fart 6")
    run(g, 60)
    orders = []
    g.bus.subscribe(OrderIssued, lambda e: orders.append(e.text))
    g.command("gå hytten")
    g.command("direktiv posten")
    run(g, 1200)
    nav = g.station(NavigationStation)
    assert [o for o in orders if o.startswith("kurs")] == ["kurs mot Styrkan"]
    assert g.boat.state.ordered_course == nav.course_to("Styrkan") != round(bearing_to(nav.est_x, nav.est_y, *g.knowledge.waypoints["Styrkan"].at(g.now)))


@pytest.mark.parametrize("dx, kn", [(14.0, 12.0), (6.0, 7.0)])
def test_direktivet_foljer_inte_malet_ut_over_kanten(g, monkeypatch, dx, kn):
    """Målet går ut ur området: starpom gick ut efter det, navigatören bad honom vända, och tio minuter senare gick han ut igen."""
    from sim.events import OrderIssued
    quiet(g, monkeypatch)
    moving(g, dx, 0.0, 200.0, kn)
    g.command("djup 60, fart 6")
    run(g, 60)
    orders, nearest, nav = [], 99.0, g.station(NavigationStation)
    g.bus.subscribe(OrderIssued, lambda e: orders.append((g.now, e.text)))
    g.command("gå hytten")
    g.command("direktiv posten")
    for _ in range(7000):
        g.tick()
        nearest = min(nearest, distance(nav.est_x, nav.est_y, *g.knowledge.waypoints["Styrkan"].at(g.now)))
    turned = [t for t, o in orders if o.startswith("kurs 3")]
    assert len(turned) <= 2 and not [o for t, o in orders if o.startswith("kurs mot") and turned and t > turned[0]]
    assert nearest < (10.0 if dx > 10 else 3.0) and sum("inte närmare posten" in t for _, t in xo(g).notes) == 1


def test_starpom_sager_nar_han_inte_hinner_till_malet(g, monkeypatch):
    """Styrkan går fortare än vi och förbi oss: det sägs på väg dit, inte först när den går ifrån oss, och bara en gång."""
    quiet(g, monkeypatch)
    moving(g, 10.0, 0.0, 0.0, 14.0)                 # tvärs förbi: som närmast nio sjömil i 6 knop
    g.command("djup 60, fart 6")
    run(g, 60)
    g.command("gå hytten")
    g.command("direktiv posten")
    met = g.station(NavigationStation).way_to("Styrkan")
    assert met.kind == "near" and met.nearest > 5
    said = lambda: [(t, x) for t, x in xo(g).notes if "hinner inte fram till Styrkan" in x]        # noqa: E731
    run(g, 200)
    assert not said()                               # farten kan vara tillfällig
    run(g, 200)
    (t, text), = said()
    assert "närmare posten" not in "".join(x for _, x in xo(g).notes)
    assert f"som närmast {round(met.nearest)} sjömil" in text
    run(g, 600)
    assert len(said()) == 1
    assert "won't reach" in tr(text)


@pytest.mark.parametrize("gain, first", [(0.5, "inte närmare posten"), (3.0, "hinner inte fram till Styrkan")])
def test_starpoms_tva_lappar_om_vagen_sager_inte_emot_varandra(g, monkeypatch, gain, first):
    """Kanten hindrar mötet: "vi kommer inte närmare posten" och fem minuter senare "som närmast 4 sjömil om 30 minuter", i samma fart."""
    from sim.moteskurs import AREA, AWAY, NEAR, Meet
    quiet(g, monkeypatch)
    moving(g, 8.0, 0.0, 0.0, 14.0)
    g.command("djup 60, fart 6")
    run(g, 60)
    nav = g.station(NavigationStation)
    left = [gain]

    def way(self, name):
        d = distance(nav.est_x, nav.est_y, *g.knowledge.waypoints["Styrkan"].at(g.now))
        return Meet(NEAR, round(g.boat.state.ordered_course) % 360, d - left[0], 0.5, AREA) if left[0] else Meet(AWAY, 0, d, 0.0, AREA)
    monkeypatch.setattr(NavigationStation, "way_to", way)
    g.command("gå hytten")
    g.command("direktiv posten")
    said = lambda: [x for _, x in xo(g).notes if "närmare posten" in x or "hinner inte" in x]        # noqa: E731
    run(g, 350)
    assert len(said()) == 1 and first in said()[0]
    left[0] = 3.5 - gain                                    # vinsten går över gränsen, åt andra hållet: samma fart, samma väg
    run(g, 350)
    assert len(said()) == 1
    left[0] = 0                                             # nu går målet verkligen ifrån oss
    run(g, 60)
    assert "inte närmare posten" in said()[-1] and len(said()) == (1 if gain < 1 else 2)


def test_starpom_tiger_nar_motet_gar_ihop(g, monkeypatch):
    quiet(g, monkeypatch)
    moving(g, 0.0, 10.0, 180.0, 10.0)
    g.command("djup 60, fart 6")
    run(g, 60)
    g.command("gå hytten")
    g.command("direktiv posten")
    run(g, 700)
    assert not [x for _, x in xo(g).notes if "hinner inte" in x or "når inte" in x]


def test_i_vantlaget_ar_vi_framme(monkeypatch):
    """Ankomsten räknas till gränsen där navigatören är framme (0,1 sjömil): tiden stannar före, och starpom säger framme."""
    from sim.stations.navigation.common import WAIT_ARRIVED_NM, WAIT_NAME
    from sim.stations.navigation.tasks import Wait
    game = Game(build_scenario("kuba", random.Random(3)), seed=3)
    game.reports = []
    game.bus.subscribe(ReportDelivered, lambda e: game.reports.append(e.report))
    quiet(game, monkeypatch)
    nav = game.station(NavigationStation)
    game.command("djup 60, fart 5, kurs 0")
    run(game, 200)
    game.bus.publish(PositionReported(game.now, WAIT_NAME, nav.est_x, nav.est_y + 1.0, 0.1, game.now, "test"))
    nav.steer = Wait()
    monkeypatch.setattr(NavigationStation, "_wait_step", lambda self, task: None)
    game.command("gå hytten")
    game.command("tid till målet")
    while xo(game).spool is not None:
        assert nav.goal_left()[1] > 0
        game.tick()
    assert game.time_scale == 1 and nav.goal_left()[2] <= STOP_S
    assert distance(nav.est_x, nav.est_y, *game.knowledge.waypoints[WAIT_NAME].at(game.now)) > WAIT_ARRIVED_NM
    xo(game)._start_spool(xo(game)._new_spool(SpoolTo("goal")).__class__("goal", name=WAIT_NAME, back="väntläget", nearest=0.05))
    nav.steer.arrived = True
    run(game, 5)
    assert [r.data["what"] for r in said(game, "cabin.reached")] == ["goal", "goal"]


@pytest.mark.parametrize("what", ["clock", "window"])
def test_handelsen_kommer_medan_en_fraga_haller_tiden(g, monkeypatch, what):
    from dataclasses import replace
    quiet(g, monkeypatch)
    g.command("gå hytten")
    g.command("tid till samband" if what == "window" else f"tid till {g.clock_str(g.now + 900)[:5]}")
    x = xo(g)
    x.spool = replace(x.spool, t=g.now + STOP_S + 3)
    x._pause_spool()
    run(g, 12)
    assert x.spool is None and said(g, "cabin.reached")[0].data["what"] == what
    g.command("fortsätt")
    run(g, 5)
    assert said(g, "cabin.refused")[0].data["why"] == "nothing"


def test_ar_tiden_redan_passerad_sager_starpom_det(g, monkeypatch):
    from dataclasses import replace
    quiet(g, monkeypatch)
    g.command("gå hytten")
    g.command("tid till samband")
    x = xo(g)
    x.spool = replace(x.spool, t=g.now - 30, paused=True)
    run(g, 5)
    assert x.spool is None and "är passerad" in said(g, "cabin.reached")[0].text


def test_valet_mot_malet_sparas(g, monkeypatch):
    import json
    to_post(g, monkeypatch)
    g2 = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert xo(g2).spool == xo(g).spool and xo(g2).spool.name == "Posten"


def test_direktiv_normal_andrar_farten_en_gang_under_en_dykning():
    """Kavitationsfarten växer för varje meter på väg ned: starpom höjde farten ett steg i taget. Nu en gång, när båten är nere."""
    game = Game(build_scenario("kuba", random.Random(951)), seed=951)
    x, st = xo(game), game.boat.state
    st.depth, st.ordered_depth = 30.0, 150.0
    st.speed = st.ordered_speed = 4.0
    x.directives = replace(x.directives, care="normal")
    for depth in (30.0, 60.0, 100.0, 140.0):
        st.depth = depth
        assert "fart" not in (x._care_order() or "")
    st.depth = 148.0
    assert "fart" in x._care_order()
    st.depth, st.ordered_speed = 60.0, 14.0             # för fort där vi är: ned med farten genast
    assert "fart" in x._care_order()
