"""Botkaptenen (`sim/botkapten/`, M10.1): bara det en spelare har, aldrig kärnladdningen, samma spel efter en
inläsning, och billig."""
from __future__ import annotations

import dataclasses
import json
import random
import re
from types import SimpleNamespace

import pytest
from test_enemy_torpedo import _shoot
from test_import_boundaries import SIM, TRUTH, _closure

from sim import protocol
from sim.botkapten import TANKE_S, Botkapten, botkapten_i, omdome, stil, uppdrag
from sim.botkapten.kapten import Forslag
from sim.botkapten.lage import Lage, _samband, las
from sim.events import BearingObserved, ContactDetected, OrderIssued, PositionReported, ReportDelivered, TasksOrdered
from sim.game import Game
from sim.overview import ContactRow
from sim.profile import ChartBottom
from sim.reports import Quality, Report
from sim.scenario.varld import build_world
from sim.seabed import Seabed
from sim.stations.officer import TASK_TEXT

MODULER = sorted(f"botkapten.{p.stem}" if p.stem != "__init__" else "botkapten"
                 for p in (SIM / "botkapten").glob("*.py"))


class BaraSnittet:
    """Spelet genom snittet: allt utanför `protocol.NAMES` är ett fel."""

    def __init__(self, game):
        self._g = game

    def __getattr__(self, name):
        assert name in protocol.NAMES, f"botkaptenen läste game.{name}, som inte står i snittet"
        return getattr(self._g, name)


def laget(order=("patrullera",), kontakter=(), samband=False, now=10_000, **status) -> Lage:
    s = dict(hunted=False, periscope_depth=False, surfaced=False, ordered_depth=100, under_ice=False, masts_up=False,
             speed=4, ordered_speed=4, depth=100, test_depth=300, ordered_astern=False, reactor="online", on_bottom=False, command="captain", course=90.0,
             suggestion=None, question=False, blowing=False, flooding=0.0, fire=False, smoke=0.0, ventilating=False)
    assert not set(status) - set(s)
    return Lage(now, SimpleNamespace(**{**s, **status}), tuple(order), tuple(kontakter), samband)


def kontakt(klass="trupptransport", nm=1.5, q=Quality.GOD, kq=Quality.GOD, held=True, kind="contact", alder=5):
    return ContactRow("S-1", kind, klass, kq, held, 90.0, alder, nm, 180.0, 12.0, q)


def spel(seed=1, key="norska-varld", boat="B1"):
    g = Game(build_world(key, random.Random(seed)), seed=seed)
    k = Botkapten.ny(seed, boat)
    k.ta_befal(g)
    return g, k


# ------------------------------------------------------------------ gränserna
def test_reaches_no_truth():
    for mod in MODULER:
        nadda = _closure(mod)
        fel = {m for m in nadda if m.split(".")[0] in TRUTH | {"stations", "knowledge", "sea", "campaign", "theatre"}}
        assert not fel, f"{mod} når {fel}"


@pytest.mark.parametrize("key", ["norska-varld", "clyde-varld"])
def test_plays_through_the_player_interface_only(key):
    g, k = spel(key=key)
    vy = BaraSnittet(g)
    order = []
    g.bus.subscribe(OrderIssued, lambda e: order.append(e.text))
    for _ in range(40 * 60):
        g.tick()
        k.step(vy)
    assert k.svar["ja"] and order
    # ingenting i hans tillstånd pekar på spelet eller världen
    assert not [n for n, v in vars(k).items() if type(v).__module__.startswith("sim.")
                and not type(v).__module__.startswith("sim.botkapten")]


# ------------------------------------------------------------------ vapnen
@pytest.mark.parametrize("order", ["eld tub 1 S-1", "eld tub 6 kurs 045", "kärnvapenråd", "karnvapenradet",
                                   "ladda tub 3 T-5", "djup 100, kärnvapenråd", "förbered kärnladdningen", "avfyra tub 2",
                                   "ladda tub 3 t5", "fyr tub 3 S-1", "fyr tub 1-3 S-1", "salva S-1", "eld S-1 T-5",
                                   "eld 045", "kurs 100, fyr tub 1 S-1"])
def test_never_the_nuclear_weapon(order):
    assert not omdome.tillaten(order)
    k = Botkapten.ny(1)
    for u in uppdrag.UPPDRAG:
        assert not omdome.svara(laget(), u, Forslag(0, "council.suggest", order))
    k.forslag = Forslag(0, "x", order)
    assert k._svara(laget(suggestion=order), uppdrag.UPPDRAG[0]) == "nej"


@pytest.mark.parametrize("order", ["eld S-1", "ladda tub 3 53-61", "ladda tub 7 53-62T", "djup 100, fart 8",
                                   "radar", "sänd kort rapport", "anfall S-3", "kurs mot konvoj 2, turbin, fart 8"])
def test_ordinary_orders_are_allowed(order):
    assert omdome.tillaten(order)


def test_every_order_goes_through_the_filter(monkeypatch):
    g, k = spel()
    monkeypatch.setattr(k, "_sjalv", lambda *_: "kärnvapenråd")
    order = []
    g.bus.subscribe(OrderIssued, lambda e: order.append(e.text))
    for _ in range(30):
        g.tick()
        k.step(g)
    assert "kärnvapenråd" not in order


def test_attacks_only_on_the_staffs_order():
    k = Botkapten.ny(1)
    k.skjuter = True
    f = Forslag(0, "nav.suggest.attack", "anfall S-1")
    for u in uppdrag.UPPDRAG:
        lage = laget(order=(u.ord,), kontakter=[kontakt()])
        beordrat = u.ord == "anfalla"
        assert omdome.svara(lage, u, f) is beordrat
        assert (u.handla(k, lage) == "eld S-1") is beordrat
        k.skott, k.forsok, k.skott_t = 0, 0, -10 ** 9


@pytest.mark.parametrize("k", [kontakt("jagare"), kontakt(nm=4.0), kontakt(q=Quality.OSAKER), kontakt(kq=Quality.OSAKER),
                               kontakt(held=False), kontakt(kind="civil"), kontakt(kind="friendly"), kontakt(alder=300),
                               kontakt(nm=None)])
def test_no_shot_without_a_good_solution_on_the_right_target(k):
    assert laget(kontakter=[k]).mal(2.5) is None


def test_at_most_two_torpedoes_per_order():
    k = Botkapten.ny(1)
    lage = laget(order=("anfalla",), kontakter=[kontakt()])
    u = k._ordern(lage)
    k.skjuter = True
    eld = 0
    for t in range(10_000, 20_000, 5):
        if (u.handla(k, laget(order=("anfalla",), kontakter=[kontakt()], now=t)) or "").startswith("eld"):
            eld += 1
            avfyrad(k, t)
    assert eld == uppdrag.SKOTT_HOGST


def jagare(nm, kurs, baring=90.0, q=Quality.GOD):
    return ContactRow("S-9", "threat", "jagare", Quality.SAKER, True, baring, 5, nm, kurs, 18.0, q)


def test_gives_way_to_a_destroyer_before_it_has_us():
    k = Botkapten.ny(1)
    u = k._ordern(laget())
    assert k._vaj(laget(kontakter=[jagare(9, 90.0)]), u) is None            # han går bort
    assert k._vaj(laget(kontakter=[jagare(12, 270.0)]), u) is None          # långt borta
    assert k._vaj(laget(kontakter=[jagare(9, 270.0)], under_ice=True), u) is None
    assert k._vaj(laget(kontakter=[jagare(9, 270.0)], ordered_depth=60), u) == "kurs 200, djup 120, smygmotor, fart 4"
    assert k._vaj(laget(kontakter=[jagare(9, 270.0)], now=10_300), u) is None       # en gång per kvart
    assert k._vaj(laget(kontakter=[jagare(3, 90.0)], now=20_000, ordered_depth=150), u) == "kurs 200, smygmotor, fart 4"
    rapport = Forslag(1, "radio.suggest.report", "sänd kort rapport")
    assert not omdome.svara(laget(kontakter=[jagare(9, 270.0)]), u, rapport)
    assert omdome.svara(laget(kontakter=[jagare(9, 90.0)]), u, rapport)


def test_gives_way_to_a_loud_ping_without_a_range():
    k = Botkapten.ny(1)
    u = k._ordern(laget())
    k.hor(ReportDelivered(9_990, Report(0, "", "sonar.ping.close", {"bearing": 90.0})))
    assert k._vaj(laget(), u) == "kurs 200, djup 120, smygmotor, fart 4"
    assert k._vaj(laget(now=20_000), u) is None


def test_gives_up_a_convoy_that_has_passed_and_shadows_at_a_distance():
    k = Botkapten.ny(1)
    k.plats, k.plats_nm, anfall = "konvoj 1", 12.0, uppdrag.tolka(("anfalla",))
    assert anfall.pa_vag(k)
    k.plats_sigma = 9.0
    assert not anfall.pa_vag(k) and uppdrag.tolka(("fotografera",)).pa_vag(k)
    k.plats_sigma, k.plats_nm, k.skjuter = 1.0, 6.0, False
    assert not anfall.pa_vag(k)
    k.skjuter = True
    assert anfall.pa_vag(k)


@pytest.mark.parametrize("text,vantat", [("öppet nu, till 07:40", True), ("nästa 09:00, om 8 min", True),
                                         ("nästa 09:00, om 45 min", False), ("nästa 09:00, om 1 h 5 min", False), ("", False)])
def test_stays_up_for_the_radio(text, vantat):
    assert _samband(text) is vantat


def avfyrad(k, t):
    k.hor(ReportDelivered(t, Report(t, "", "torp.fired", {})))


def test_goes_up_and_slow_before_he_shoots():
    k = Botkapten.ny(1)
    djupt = dict(kontakter=[kontakt()], depth=120, ordered_depth=120)
    assert k.skjut(laget(**djupt), kontakt()) == "djup 90, fart 4"
    assert k.skjut(laget(now=10_005, **djupt), kontakt()) is None
    assert k.skjut(laget(now=10_060), kontakt()) == "eld S-1"


def test_a_second_attack_order_is_a_new_one():
    k = Botkapten.ny(1)
    k._ordern(laget(order=("anfalla",)))
    k.ny_plats(PositionReported(100, "konvoj 1", 1.0, 1.0, 1.0, 100, task=True))
    k.skott = k.forsok = 2
    k.ny_uppgift(TasksOrdered(200, ("anfall",), "telegram 2"))
    assert k.plats is None
    k.ny_plats(PositionReported(200, "underrättelsen", 1.0, 1.0, 1.0, 200))
    assert k.plats is None
    k.ny_plats(PositionReported(200, "konvoj 2", 1.0, 1.0, 1.0, 200, task=True))
    k._ordern(laget(order=("anfalla",)))
    assert (k.skott, k.forsok, k.plats) == (0, 0, "konvoj 2")


def test_never_orders_a_depth_near_the_bottom():
    """Clyde är grunt: hans egna djuporder håller sig över kortets botten."""
    g, k = spel(key="clyde-varld", seed=2)
    for _ in range(30):
        g.tick()
    lage = las(g)
    botten = next(i for i in g.profile().items if isinstance(i, ChartBottom)).points[-1][1]
    order = k._over_botten(g, lage, "kurs 200, djup 120, smygmotor, fart 4")
    djup = re.search(r"djup (\d+)", order)
    assert botten < 150 and (djup is None or 25 <= int(djup[1]) <= botten - 30)
    assert order.startswith("kurs 200") and order.endswith("smygmotor, fart 4")


def test_checks_the_chart_before_he_says_yes_to_a_depth(monkeypatch):
    """Radion föreslår `djup 100, fart 4` också där kortet visar 50 m (Clyde, frö 8)."""
    g, k = spel(key="clyde-varld", seed=2)
    for _ in range(30):
        g.tick()
    sagt = []
    for forslag, svar in (("djup 140, fart 4", ["nej", None]), ("djup 40, fart 4", ["ja"])):
        lage = laget(suggestion=forslag)
        monkeypatch.setattr("sim.botkapten.kapten.las", lambda _g, lage=lage: lage)
        monkeypatch.setattr(k, "_svara", lambda *_: "ja")
        monkeypatch.setattr(type(g), "command", lambda _g, text, sagt=sagt: sagt.append(text))
        k.nasta_t = 0
        k.step(g)
        if len(svar) == 2:
            assert sagt[0] == "nej" and re.fullmatch(r"djup \d+, fart 4", sagt[1]) and int(sagt[1][5:-8]) < 140
        else:
            assert sagt == svar
        sagt.clear()


def test_breaking_off_the_way_to_the_bottom_always_gives_a_depth(monkeypatch):
    """Han lade båten på botten, väjde med bara kurs och fart och gick i grunden i 4 knop (Clyde, frö 13)."""
    g, k = spel(key="clyde-varld", seed=2)
    for _ in range(30):
        g.tick()
    sagt = []
    monkeypatch.setattr(type(g), "command", lambda _g, text: sagt.append(text))
    for lage, svar in ((laget(suggestion="botten"), "ja"), (laget(), "kurs 124, smygmotor, fart 4"),
                       (laget(), "kurs 130, fart 4"), (laget(suggestion="botten"), "ja"), (laget(suggestion="fart 2"), "ja")):
        monkeypatch.setattr("sim.botkapten.kapten.las", lambda _g, lage=lage: lage)
        monkeypatch.setattr(k, "_svara", lambda *_, svar=svar: svar)
        k.nasta_t = 0
        k.step(g)
    assert sagt[0] == "ja" and re.fullmatch(r"kurs 124, smygmotor, fart 4, djup \d+", sagt[1])
    assert sagt[2:5] == ["kurs 130, fart 4", "ja", "nej"] and re.fullmatch(r"fart 2, djup \d+", sagt[5])


def test_a_torpedo_alarm_on_a_shallow_bottom_makes_him_run(monkeypatch):
    """På 50 m botten finns inget djup med marginal för hans eget: han sade nej till undanmanövern och låg kvar (M10.1)."""
    g, k = spel(key="clyde-varld", seed=4)
    w = g.world
    w.env.seabed = g.knowledge.bathymetry = Seabed(50.0)
    w.env.current_kn = 0.0
    w.contacts, w.ais, g.scenario.theatre = [], [], None
    w.spawners.clear()
    s = w.own.state
    s.depth = s.ordered_depth = 30.0
    s.speed = s.ordered_speed = 1.0
    sagt, order = [], []
    g.bus.subscribe(ReportDelivered, lambda e: sagt.append(e.report))
    g.bus.subscribe(OrderIssued, lambda e: order.append(e.text))
    with monkeypatch.context() as m:        # navigatörens förslag om botten, som han säger ja till
        m.setattr(type(g), "command", lambda *_: None)
        k._fran_botten(g, laget(suggestion="botten"), "ja")
    g.command("botten")
    for _ in range(600):
        g.tick()
    assert k.mot_botten and w.own.sys.on_bottom and s.depth > 45
    order.clear()
    _shoot(g, range_nm=1.5, depth=30)
    for _ in range(600):
        if g.over:
            break
        g.tick()
        k.step(g)
    assert any(r.type.startswith("sonar.suggest.evade") for r in sagt)
    assert "skenmål" in order and "fart 28" in order and any(o.startswith("kurs ") for o in order), order
    assert any(r.type == "nav.settle.lift" and "upp till" in r.text for r in sagt)
    assert not w.own.sys.on_bottom and s.ordered_depth <= 20 and s.speed > 5       # torpeden avgör resten
    assert not any(r.type.startswith("bottom.coll") for r in sagt)


def test_never_lies_on_the_bottom_while_they_have_us():
    f = Forslag(1, "nav.suggest.settle", "botten")
    assert not omdome.svara(laget(hunted=True), uppdrag.UPPDRAG[-1], f)
    assert omdome.svara(laget(), uppdrag.UPPDRAG[-1], f)


def test_the_weapons_can_be_taken_from_him():
    order = ("anfalla",)
    for vapen in (True, False):
        k = Botkapten.ny(1)
        k.vapen = vapen
        beslut = set()
        for _ in range(40):
            k._ordern(laget())
            k._ordern(laget(order=order))
            beslut.add(k.skjuter)
        assert beslut == ({True, False} if vapen else {False})


def test_goes_away_after_the_shots():
    k = Botkapten.ny(1)
    k.skjut(laget(), kontakt())
    assert k.skott == 0 and not k.undan             # nekat eller frågat är inget skott
    avfyrad(k, 10_000)
    sagt = [o for t in range(10_005, 13_000, 5) if (o := k._sjalv(laget(now=t), uppdrag.UPPDRAG[-1]))]
    assert sagt[:2] == ["kurs 270, djup 120, turbin, fart 10", "smygmotor, fart 4"]


def test_questions_from_the_torpedo_room():
    k = Botkapten.ny(1)
    fraga = laget(suggestion="eld S-1", question=True)

    def hor(typ, **data):
        k.hor(ReportDelivered(fraga.now - 3, Report(0, "", typ, data)))
        return k._svara(fraga, uppdrag.UPPDRAG[0])

    k.skott_t = fraga.now - 5
    assert hor("torp.confirm", civil=False) == "ja"
    assert hor("torp.confirm", civil=True) == "nej"
    for typ in ("torp.weapons_hold", "torp.own_boat", "torp.own_class", "torp.long_shot", "torp.too_close"):
        assert hor(typ) == "nej"
    k.skott_t = fraga.now - 600                     # inte hans skott
    assert hor("torp.confirm", civil=False) == "nej"


def test_waits_for_the_question_and_never_answers_an_old_one():
    """`ja` på "är ni säker?" gäller den frågan: varningen för fartyget i banan efter den får nej."""
    k = Botkapten.ny(1)
    u = uppdrag.UPPDRAG[0]
    k.skott_t = 10_000

    def vid(t):
        return k._svara(laget(suggestion="eld S-1", question=True, now=t), u)

    def sagt(t, typ):
        k.hor(ReportDelivered(t, Report(0, "", typ, {})))

    assert vid(10_002) is None                      # ställd men inte sagd än
    sagt(10_004, "torp.confirm")
    assert vid(10_007) == "ja"
    assert vid(10_012) is None
    sagt(10_013, "torp.neutral")
    assert vid(10_017) == "nej"
    sagt(10_020, "torp.confirm")                    # den gamla: han skjuter igen, och ny fråga ställs
    k.skott_t = 10_050
    assert vid(10_052) is None
    assert vid(10_072) == "nej"
    k.skjuter = True
    sagt(10_080, "torp.weapons_hold")
    assert vid(10_082) == "nej" and not k.skjuter


# ------------------------------------------------------------------ ordern
def test_every_task_the_staff_has_is_known():
    """Orden i översikten (`TASK_TEXT`) som världen använder: byter de namn ska botkaptenen med."""
    ord_ = {u.ord for u in uppdrag.UPPDRAG}
    assert {TASK_TEXT[t] for t in ("patrull", "rapport", "anfall", "foto", "ut", "överfart", "frakt", "linjen", "jagad",
                                      "inspelning", "fyrar", "råken", "svansen", "duell", "övningsduell", "avledning")} == ord_


def test_unknown_order_is_a_patrol_and_the_most_important_comes_first():
    assert uppdrag.tolka(("minera sundet",)).ord == "patrullera"
    assert uppdrag.tolka(()).ord == "patrullera"
    assert uppdrag.tolka(("anfalla", "ta oss ut")).ord == "ta oss ut"
    assert uppdrag.tolka(("anfalla", "rapportera")).ord == "anfalla"


def test_goes_back_to_the_staffs_place():
    k = Botkapten.ny(1)
    k.order = ("fotografera",)
    foto = uppdrag.tolka(k.order)
    k.hor(ReportDelivered(1, Report(0, "", "nav.suggest.task", {"name": "ankarplatsen 6", "range": 24.0, "order": "x"},
                                    kind="suggest")))
    lage = laget(order=k.order)
    assert foto.handla(k, lage) == "kurs mot ankarplatsen 6, turbin, fart 8"
    assert foto.handla(k, lage) is None             # inte igen genast
    assert foto.svar(k, lage, Forslag(1, "nav.suggest.search", "kurs 090")) is False
    fix = Forslag(1, "nav.suggest.fix", "periskopdjup", sigma=0.5)
    assert foto.svar(k, lage, fix) is False
    fix.sigma = 2.0
    assert foto.svar(k, lage, fix) is True
    assert foto.svar(k, laget(order=k.order, periscope_depth=True, ordered_depth=17), Forslag(
        1, "nav.suggest.fix_now", "fix", sigma=0.5)) is True
    k.hor(ReportDelivered(1, Report(0, "", "nav.steer", {"name": "ankarplatsen 6", "range": 1.0, "sigma": 1.0})))
    assert not foto.pa_vag(k)
    k._ordern(laget(order=("patrullera",)))
    assert k.plats is None


# ------------------------------------------------------------------ omdömet
def test_follows_the_crew_when_hunted_but_not_upwards():
    u = uppdrag.UPPDRAG[-1]
    jagade = laget(hunted=True)
    assert omdome.svara(jagade, u, Forslag(0, "off.suggest.shake", "djup 200", larm=True))
    assert omdome.svara(jagade, u, Forslag(0, "off.suggest.shake", "djup 220, turbin, fart 13"))
    for order in ("periskopdjup", "sänd kort rapport", "djup 40, periskop"):
        assert not omdome.svara(jagade, u, Forslag(0, "x", order))
        assert omdome.svara(laget(), u, Forslag(0, "x", order))


def test_leaves_periscope_depth_when_there_is_nothing_to_do_there():
    k = Botkapten.ny(1)
    uppe = dict(periscope_depth=True, ordered_depth=17)
    svar = [k.ned(laget(now=t, **uppe)) for t in range(0, 3600, TANKE_S)]
    assert svar.count("djup 60") == 3
    assert not any(k.ned(laget(now=t, samband=True, **uppe)) for t in range(4000, 9000, TANKE_S))


def test_leaves_the_surface_when_there_is_nothing_to_do_there():
    k = Botkapten.ny(1)
    u, yta = uppdrag.UPPDRAG[0], dict(surfaced=True, periscope_depth=True, ordered_depth=0, depth=0)
    assert "djup" not in (k._sjalv(laget(now=0, **yta), u) or "")           # en kort stund får han ligga
    assert k._sjalv(laget(now=300, **yta), u) == "djup 60"
    assert k._sjalv(laget(now=305, **yta), u) != "djup 60"                  # inte samma order var femte sekund
    k = Botkapten.ny(1)
    assert k._sjalv(laget(hunted=True, **yta), u) == "djup 120"             # de har oss: genast
    k = Botkapten.ny(1)
    assert k._sjalv(laget(kontakter=[jagare(0.6, 270.0)], **yta), u) == "djup 120"
    for skal in (dict(blowing=True), dict(flooding=30.0), dict(fire=True), dict(smoke=0.5), dict(ventilating=True),
                 dict(reactor="scram"), dict(samband=True)):
        k = Botkapten.ny(1)
        assert not any("djup" in (k._sjalv(laget(now=t, **yta, **skal), u) or "") for t in (0, 300, 900)), skal


def test_dives_from_a_destroyer_that_follows_us():
    from test_ytlage import _game, _run
    g, _, _ = _game(0.6, "signal")
    _run(g, 400)
    assert g.knowledge.followed(g.now) and g.boat.surfaced
    k = Botkapten.ny(3)
    k.ta_befal(g)
    for _ in range(300):
        g.tick()
        k.step(g)
    assert g.boat.state.depth > 25 and g.boat.state.ordered_depth >= 60


def test_styles_come_from_the_seed_and_the_boat():
    assert Botkapten.ny(3, "B2").stil == Botkapten.ny(3, "B2").stil
    stilar = {Botkapten.ny(s, b).stil for s in range(8) for b in ("B2", "B3")}
    assert {s.namn for s in stilar} == {"försiktig", "rak"} and len(stilar) > 8
    assert all(isinstance(s, stil.Stil) and s.skott_nm <= 4 for s in stilar)


# ------------------------------------------------------------------ takten och tillståndet
def test_thinks_at_most_every_few_seconds(monkeypatch):
    g, k = spel()
    n = []
    monkeypatch.setattr("sim.botkapten.kapten.las", lambda game: n.append(game.now) or laget(now=game.now))
    for _ in range(300):
        g.tick()
        k.step(g)
    assert TANKE_S >= 3 and len(n) <= 300 / TANKE_S + 1
    assert all(b - a >= TANKE_S for a, b in zip(n, n[1:]))


def spela(g, k, sekunder, logg):
    g.bus.subscribe(ReportDelivered, h := lambda e: logg.append((g.now, e.report.text)))
    for _ in range(sekunder):
        g.tick()
        k.step(g)
    g.bus.unsubscribe(ReportDelivered, h)


@pytest.mark.slow
@pytest.mark.parametrize("key,seed", [("karibien", 2), ("barents-varld", 1)])
def test_saved_with_the_sea_and_plays_on_the_same(key, seed):
    g, k = spel(seed, key)
    spela(g, k, 75 * 60, [])
    g2 = Game.from_state(json.loads(json.dumps(g.to_state(), allow_nan=False)))
    k2 = botkapten_i(g2)
    assert k2 is not None and k2 is not k and k2 == k and k2.rng.getstate() == k.rng.getstate()
    a, b = [], []
    spela(g, k, 45 * 60, a)
    spela(g2, k2, 45 * 60, b)
    assert a and a == b
    assert k2.svar == k.svar


def _utan_order(key, seed=1):
    from sim.area import AREAS
    from test_overfart import _world
    g, _ = _world(AREAS[key], seed)
    k = Botkapten.ny(seed)
    k.ta_befal(g)
    return g, k


@pytest.mark.slow
@pytest.mark.parametrize("frm,to", [("nord3", "norska"), ("clyde", "norska"), ("norska", "nord3")])
def test_takes_the_boat_to_the_next_area(frm, to):
    from test_overfart import _deliver
    g, k = _utan_order(frm)
    th = g.scenario.theatre
    th._transfer(th.assignment(g.boat), to, to)
    _deliver(g)
    for _ in range(5 * 3600):
        if g.over:
            break
        g.tick()
        k.step(g)
    assert k.order == ("gå till ett annat område",)
    assert g.world.boat_outcome(g.boat.id)["outcome"] == "transferred"


@pytest.mark.slow
def test_goes_home_when_called():
    g, k = _utan_order("karibien")
    th = g.scenario.theatre
    th.tdef = dataclasses.replace(th.tdef, recall_after_s=3600)
    for _ in range(6 * 3600):
        if g.over:
            break
        g.tick()
        k.step(g)
    assert k.order == ("ta oss ut",)
    assert g.world.boat_outcome(g.boat.id)["outcome"] not in ("lost", "sunk")


def test_state_survives_json_and_another_player_can_take_over():
    g, k = spel()
    spela(g, k, 600, [])
    g2 = Game.from_state(json.loads(json.dumps(g.to_state(), allow_nan=False)))
    k2 = botkapten_i(g2)
    assert k2.stil == k.stil and k2.nasta_t == k.nasta_t
    k2.lamna(g2)
    assert botkapten_i(g2) is None


def test_starpom_in_command_is_left_alone(monkeypatch):
    g, k = spel()
    monkeypatch.setattr("sim.botkapten.kapten.las", lambda game: laget(command="starpom", suggestion="djup 60"))
    monkeypatch.setattr(g, "command", lambda *_: pytest.fail("ordern gavs"))
    k.forslag = Forslag(0, "x", "djup 60")
    k.nasta_t = 0
    k.step(g)


def test_no_names_and_no_figures():
    """Stilen är mått, inte en person."""
    text = "".join(p.read_text(encoding="utf-8") for p in (SIM / "botkapten").glob("*.py"))
    assert not re.search(r"Botkapten\w* [A-ZÅÄÖ][a-zåäö]+ov\b|Arkhipov|Archipov", text)


# ------------------------------------------------------------------ granskningen av PR 8
def _skottlage(monkeypatch, lutar_s=0):
    """Ett riktigt torpedrum: S-1 är målet rakt norrut, S-2 ett handelsfartyg i banan, och båten lutar till `lutar_s`."""
    from sim.ownship import OwnShip
    from sim.stations import TorpedoRoom
    from sim.scenario import default_scenario
    from sim.tma import BearingObs, Solution
    g = Game(default_scenario(random.Random(1)), seed=1)
    g.world.ais.clear()
    g.world.contacts, own = [v for v in g.world.contacts if v.side == "ingen"], g.boat.state
    g.world.spawners.clear()
    own.order_speed(3)
    own.depth = own.ordered_depth = 90
    ex, ey = g.own_position_estimate()
    for namn, klass in (("S-1", "trupptransport"), ("S-2", "handelsfartyg")):
        g.bus.publish(ContactDetected(g.now, namn, 0.0, klass, Quality.SAKER))
    k = Botkapten.ny(1)
    k.ta_befal(g)
    g.bus.publish(TasksOrdered(g.now, ("anfall",), "telegram 1"))
    monkeypatch.setattr(TorpedoRoom, "_long_shot", lambda *_: False)       # frågan om gångtiden provas för sig
    monkeypatch.setattr(OwnShip, "pitch", property(lambda s: 20.0 if g.now < lutar_s else 0.0))
    hant = []
    g.bus.subscribe(ReportDelivered, lambda e: hant.append((g.now, e.report.type)))
    g.bus.subscribe(OrderIssued, lambda e: hant.append((g.now, e.text)))

    def ga(s):
        for _ in range(s):
            for namn, nm in (("S-1", 1.4), ("S-2", 0.7)):       # plottet håller båda, still
                tr = g.knowledge.track(namn)
                g.bus.publish(BearingObserved(g.now, BearingObs(g.now, 0.0, 0.5, ex, ey, 0.0, designation=namn)))
                tr.solution = Solution(t=g.now, t_ref=g.now, state=(ex, ey + nm, 0.0, 0.0), x=ex, y=ey + nm, course=0.0,
                                       speed=0.0, range_nm=nm, bearing=0.0, range_sigma=0.05, course_sigma=20.0,
                                       speed_sigma=0.5, quality=Quality.SAKER, n_obs=20, span_s=1500,
                                       own_maneuvered=True, rms_residual=1.0)
            k.skjuter = True
            g.tick()
            k.step(g)
    return g, k, hant, ga


@pytest.mark.parametrize("lutar_s", [20, 75, 100])
def test_never_shoots_again_with_a_neutral_in_the_way(monkeypatch, lutar_s):
    """Torpedrummet tar samma order inom en minut från frågan som ett ja, och en lutande båt skjuter upp frågan."""
    _g, k, hant, ga = _skottlage(monkeypatch, lutar_s)
    ga(700)
    ord_ = [h for _, h in hant]
    assert "torp.neutral" in ord_ and "order.declined" in ord_, hant
    assert "torp.fired" not in ord_, hant
    assert not [h for h in ord_[ord_.index("torp.neutral"):] if h.startswith("eld")]


def test_waits_a_minute_from_the_question_before_the_next_shot():
    k = Botkapten.ny(1)
    k.order, k.skjuter = ("anfalla",), True
    anfall, mal = uppdrag.tolka(k.order), [kontakt()]
    k.skott_t = 10_000
    k.hor(ReportDelivered(10_080, Report(0, "", "torp.long_shot", {"designation": "S-1"})))
    assert k._svara(laget(suggestion="eld S-1", question=True, now=10_085), anfall) == "nej"
    for t in range(10_090, 10_170, 5):
        assert not (anfall.handla(k, laget(order=k.order, kontakter=mal, now=t)) or "").startswith("eld")
    assert anfall.handla(k, laget(order=k.order, kontakter=mal, now=10_176)) == "eld S-1"


def test_allows_the_wire_to_be_cut_but_never_the_council():
    assert omdome.tillaten("kapa tråden") and omdome.tillaten("kurs mot område 3")
    for order in ("kärnvapenråd", "karnvapenrad", "rådet", "vrid nycklarna", "eld tub 6 mot S-1"):
        assert not omdome.tillaten(order)


def test_listens_only_to_what_the_docs_say():
    """Utöver gränssnittets händelser hör han stabens telegram som händelser: därför samma process som havet (docs/system/scenarier.md, Botkaptenen)."""
    from sim import protocol
    hor = {typ.__name__ for typ, _ in Botkapten.ny(1)._lyssnar()}
    assert hor - set(protocol.UI_EVENTS) == {"TasksOrdered", "PositionReported"}


def test_counts_with_the_shoalest_chart_depth_the_last_minutes(monkeypatch):
    """Karibien, frö 39: besticket låg 0,8 sjömil fel i en sluttning, kortet sa 270 m och botten kom på 203."""
    g, k = spel()
    g.tick()
    monkeypatch.setattr(type(g), "profile", lambda _g: SimpleNamespace(items=[ChartBottom(
        ((g.now - 900, 90), (g.now - 280, 205), (g.now - 5, 272)))]))
    assert k._over_botten(g, laget(now=g.now), "djup 220, turbin, fart 13", 10) == "djup 195, turbin, fart 13"


def test_a_moving_target_is_met_at_marching_speed():
    """Navigatören räknar möteskursen (`sim/moteskurs.py`). Han håller marschfart närmare ett mål som går, och lyssnar i låg fart när det är nära."""
    k = Botkapten.ny(1, "B1")
    k.ny_uppgift(None)
    k.ny_plats(PositionReported(0, "konvoj 2", 0.0, 0.0, 1.0, 0, "test", motion=(90.0, 12.0), task=True))
    k.plats_nm = 7.0
    lage = laget(now=1000, order=("rapportera",))
    assert uppdrag.tolka(("rapportera",)).vagen(k, lage) == "kurs mot konvoj 2, turbin, fart 8"
    k.vagen_t = -10**9
    assert uppdrag.tolka(("rapportera",)).vagen(k, laget(now=1000, order=("rapportera",), ordered_speed=13)) == "kurs mot konvoj 2, fart 8"
    k.plats_nm, k.vagen_t = 5.0, -10**9                 # nära: lyssna
    assert uppdrag.tolka(("rapportera",)).vagen(k, laget(now=1000, order=("rapportera",), ordered_speed=8)) == "kurs mot konvoj 2, fart 4"
    k.plats_kn, k.plats_nm, k.vagen_t = 0.0, 7.0, -10**9
    assert uppdrag.tolka(("rapportera",)).vagen(k, laget(now=1000, order=("rapportera",))) in ("kurs mot konvoj 2", "kurs mot konvoj 2, fart 4")
