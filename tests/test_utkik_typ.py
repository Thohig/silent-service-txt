"""Det utkiken ser och får säga (G3): en Foxtrot som snorklar syns som bara master, på kort håll och aldrig utan ljus,
och ett fartyg vars lanternor är det enda som syns har ingen typ förrän någon sett den eller sonar klassat den."""
import json
import random

import pytest

from sim.environment import Light
from sim.events import ClassificationChanged, ContactDetected, PositionReported, ReportDelivered
from sim.foxtrot import SNORT_DEPTH_M, Foxtrot
from sim.game import Game
from sim.knowledge import ContactTrack
from sim.periscope import (EYE_BRIDGE_M, EYE_PERISCOPE_M, HIGH, LOW, MAST_KINDS, MAST_SEEN_NM, UNKNOWN_SHIP,
                           above_water, detectable, wave_height_m)
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.sonar import ClassificationUpdate
from sim.stations.bridge import BINOC_POWER
from sim.stations.officer import SIGHTED
from sim.stations.sonar_room import SonarRoom
from sim.stations.torpedo_room import TorpedoRoom

TYPE_WORDS = ("jagare", "handelsfartyg", "trålare", "fiskebåt", "antenner", "sovjetisk", "ubåt", "destroyer", "spytrawler",
              "fishing", "merchant", "sub627")


def _game(seed=3, day=True, depth=15.0, sea=2):
    """Kuba på periskopdjup (eller i ytläge) utan andra fartyg, flyg eller väderväxlingar."""
    g = Game(build_scenario("kuba", random.Random(seed)), seed=seed)
    w = g.world
    w.spawners.clear()
    w.contacts.clear()
    w.ais.clear()
    env = w.env
    env.sunrise, env.sunset, env.lat = 0, 24 * 3600 if day else 0, None
    env.showers = env.weather = None
    env.sea_state = sea
    st = w.own.state
    st.depth = st.ordered_depth = depth
    st.speed = st.ordered_speed = 3.0
    reports = []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    return g, reports


def _add(g, kind, nm, id="X1", depth=0.0):
    from sim.entities import Vessel
    from sim.ship import ShipState
    o = g.world.own.state
    if kind == "foxtrot":
        v = Foxtrot(id, o.x, o.y + nm, 270.0)
        v.snorting = True
        v.state.depth = v.state.ordered_depth = depth
    else:
        v = Vessel(id, kind, ShipState(x=o.x, y=o.y + nm, course=270.0, speed=6.0, ordered_course=270.0,
                                       ordered_speed=6.0, max_speed=20.0), side="neutral")
    g.world.contacts.append(v)
    return v


def _run(g, s):
    for _ in range(s):
        g.tick()


def _known_data(g, reports) -> str:
    """Allt som når kaptenen: rapporterna (text, tal, data), bilderna och översikten."""
    k = g.knowledge
    return json.dumps([[r.text, r.speech, r.data] for r in reports], default=str, ensure_ascii=False) \
        + repr((k.periscope and k.periscope.objects, k.bridge and k.bridge.objects, g.overview()))


# --- snorkeln ---------------------------------------------------------------------------
def test_one_rule_for_what_shows_above_the_water():
    b = Foxtrot("B36", 0, 0, 0)
    shows = {}
    for snorting in (False, True):
        for depth in (0.0, SNORT_DEPTH_M, 12.0, 20.0, 100.0):
            b.snorting, b.state.depth = snorting, depth
            shows[snorting, depth] = b.shows_as()
    assert {k for k, v in shows.items() if v == "foxtrot_snorkel"} == {(True, SNORT_DEPTH_M), (True, 12.0)}
    assert {k for k, v in shows.items() if v == "foxtrot"} == {(False, 0.0), (True, 0.0)}


def test_the_masts_show_at_short_range_much_shorter_than_a_ship():
    def reach(kind, eye, power, sea):
        return max((r / 10 for r in range(1, 200) if detectable(kind, r / 10, eye, power, wave_height_m(sea))), default=0)
    for kind in MAST_KINDS:
        assert 1.0 <= reach(kind, EYE_PERISCOPE_M, LOW.power, 3) <= 1.5
        assert 3.0 <= reach(kind, EYE_PERISCOPE_M, HIGH.power, 3) <= MAST_SEEN_NM
        assert reach(kind, EYE_BRIDGE_M, BINOC_POWER, 1) == MAST_SEEN_NM
        assert reach(kind, EYE_PERISCOPE_M, HIGH.power, 5) < reach(kind, EYE_PERISCOPE_M, HIGH.power, 3)
        assert reach(kind, EYE_BRIDGE_M, BINOC_POWER, 6) == 0             # vågorna är högre än snorkeln
        for ship in ("patrol", "fishing", "foxtrot"):
            for eye, power in ((EYE_PERISCOPE_M, LOW.power), (EYE_PERISCOPE_M, HIGH.power), (EYE_BRIDGE_M, BINOC_POWER)):
                assert reach(kind, eye, power, 3) < 0.7 * reach(ship, eye, power, 3)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_periscope_sees_the_snorkel_as_a_mast_and_not_whose_it_is(seed):
    g, reports = _game(seed)
    _add(g, "foxtrot", 0.9, depth=SNORT_DEPTH_M)
    g.command("periskop")
    _run(g, 30)
    o, = g.knowledge.periscope.ships()
    assert (o.kind, o.label, o.visible, o.lights) == ("foxtrot_snorkel", "snorkeln från en ubåt", "mastoppar", ())
    call = next(r for r in reports if r.type == "off.periscope.contact")
    assert "snorkeln från en ubåt" in call.text
    tr = g.knowledge.track(o.designation)
    assert tr.classification == "ubåt på snorkeldjup" and not tr.friendly
    said = _known_data(g, reports)
    assert "ytläge" not in call.text and "X1" not in said and "641" not in call.text and "sovjetisk" not in call.text


def test_the_bridge_sees_the_snorkel_too():
    g, reports = _game(depth=0.0)
    _add(g, "foxtrot", 2.0, depth=SNORT_DEPTH_M)
    _run(g, 90)
    assert [o.kind for o in g.knowledge.bridge.ships()] == ["foxtrot_snorkel"]
    call = next(r for r in reports if r.type == "bridge.contact")
    assert "snorkeln från en ubåt" in call.text and "шноркель" in call.speech


@pytest.mark.parametrize("why", ["djupt", "långt", "natt"])
def test_the_snorkel_does_not_show(why):
    g, _ = _game(day=why != "natt")
    _add(g, "foxtrot", 3.0 if why == "långt" else 0.9, depth=30.0 if why == "djupt" else SNORT_DEPTH_M)
    g.command("periskop")
    _run(g, 30)
    assert g.knowledge.periscope.ships() == []


def test_at_night_the_snorkel_shows_in_the_moonlight_without_lanterns(monkeypatch):
    monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, reports = _game(day=False)
    _add(g, "foxtrot", 0.9, depth=SNORT_DEPTH_M)
    g.command("periskop")
    _run(g, 30)
    o, = g.knowledge.periscope.ships()
    assert o.visible == "mastoppar" and o.lights == ()
    assert "lanternor" not in next(r for r in reports if r.type == "off.periscope.contact").text


def test_the_radar_gets_a_weak_echo_from_the_snorkel_only_when_close():
    for nm, n in ((1.5, 1), (5.0, 0)):
        g, _ = _game()
        _add(g, "foxtrot", nm, depth=SNORT_DEPTH_M)
        g.world.raw_signal_excess = lambda *a, **k: -99.0           # sonar hör inget: bara radarn
        g.command("radar")
        _run(g, 30)
        assert [t.classification for t in g.knowledge.tracks.values() if any(o.source == "radar" for o in t.observations)] \
            == ["svagt eko (radar)"] * n


@pytest.mark.parametrize("eye", ["periskop", "brygga"])
def test_the_eye_corrects_the_radars_weak_echo(eye):
    """Ekot är ingen klassning: ser utkiken sedan snorkeln står det i plottet, och torpedrummet frågar om egen båt."""
    g, reports = _game()
    v = _add(g, "foxtrot", 0.9, depth=SNORT_DEPTH_M)
    g.world.raw_signal_excess = lambda *a, **k: -99.0               # sonar hör inget: bara radarn och ögat
    g.command("radar")
    _run(g, 30)
    tr, = g.knowledge.tracks.values()
    assert (tr.classification, tr.class_quality) == ("svagt eko (radar)", Quality.DALIG)
    if eye == "periskop":
        g.command("periskop")
        _run(g, 30)
    else:
        st = g.world.own.state
        st.depth = st.ordered_depth = 0.0
        _run(g, 90)
    assert any(o.source == eye for o in tr.observations)
    assert (tr.classification, tr.class_quality) == ("ubåt på snorkeldjup", Quality.GOD) and tr.warship
    k = g.knowledge
    k.friendly_boats.append("B-130")                                # staben har meddelat en av våra just där
    g.bus.publish(PositionReported(g.now, "B-130", v.state.x, v.state.y, 0.5, g.now, "staben"))
    assert g.station(TorpedoRoom)._own_boat_near(tr.designation, "53-61")
    _run(g, 20)
    assert "torp.own_boat" in [r.type for r in reports]


# --- radarns ord för ett vanligt fartyg (G4) ------------------------------------------------------
RADAR = ("ytfartyg (radar)", Quality.OSAKER)


def _radar_first(kind="destroyer", day=True, nm=1.5, seed=3):
    """Ett fartyg som radarn ser först: spåret, spelet, rapporterna och klassningsbytena."""
    g, reports = _game(seed, day=day)
    changes = []
    g.bus.subscribe(ClassificationChanged, changes.append)
    v = _add(g, kind, nm)
    g.world.raw_signal_excess = lambda *a, **k: -99.0               # sonar hör inget: bara radarn och ögat
    g.command("radar")
    _run(g, 30)
    tr, = g.knowledge.tracks.values()
    assert (tr.classification, tr.class_quality) == RADAR
    return g, reports, v, tr, changes


def _look(g, eye):
    if eye == "periskop":
        g.command("periskop")
        _run(g, 30)
        return g.knowledge.periscope.ships()
    st = g.world.own.state
    st.depth = st.ordered_depth = 0.0
    _run(g, 90)
    return g.knowledge.bridge.ships()


def _sonar_says(g, tr, classification, quality):
    """Ett klassningssteg från sonaroperatören, genom sonarstationen."""
    sensor = g.station(SonarRoom).sensor
    real = sensor.update
    sensor.update = lambda *a: [ClassificationUpdate(tr.designation, classification, quality)]
    g.tick()
    sensor.update = real
    _run(g, 40)


@pytest.mark.parametrize("eye, call", [("periskop", "off.periscope.contact"), ("brygga", "bridge.contact")])
@pytest.mark.parametrize("light", ["dag", "månljus", "natt"])
@pytest.mark.parametrize("kind", ["destroyer", "merchant", "tanker", "fishing"])
def test_the_eye_corrects_the_radars_ship(monkeypatch, kind, light, eye, call):
    if light == "månljus":
        monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, reports, _, tr, changes = _radar_first(kind, day=light == "dag")
    o, = _look(g, eye)
    assert any(x.source == eye for x in tr.observations)
    said = next(r for r in reports if r.type == call)
    label, word = SIGHTED[kind]
    if light == "natt":                                             # bara lanternorna: ingen vet mer än radarn
        assert (tr.classification, tr.class_quality) == RADAR and changes == []
        assert o.label == "okänt fartyg" == said.data["label"]
        return
    # rapporten, bilden och plottet säger samma sak
    assert o.label == word == said.data["label"] and word in tr.classification
    assert (tr.classification, tr.class_quality) == (label, Quality.GOD if light == "dag" else Quality.OSAKER)
    assert len(changes) == 1
    row, = [r for r in g.overview().contacts if r.designation == tr.designation]
    assert (row.classification, row.class_quality) == (tr.classification, tr.class_quality)


def test_the_anchor_lights_correct_the_radar_at_night():
    """Ankarljusen säger att fartyget ligger till ankars: rapporten sade det, och nu plottet också."""
    g, reports, _, tr, _ = _radar_first("moored", day=False)
    o, = _look(g, "periskop")
    assert o.visible == "ljus" and o.label == "fartyg till ankars"
    assert (tr.classification, tr.class_quality) == ("fartyg till ankars", Quality.OSAKER)


def test_the_moonlit_type_becomes_good_by_day(monkeypatch):
    monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, _, _, tr, changes = _radar_first(day=False)
    _look(g, "periskop")
    assert (tr.classification, tr.class_quality) == ("jagare, amerikansk", Quality.OSAKER) and not tr.warship
    g.world.env.sunset = 24 * 3600
    _look(g, "periskop")
    assert (tr.classification, tr.class_quality) == ("jagare, amerikansk", Quality.GOD) and tr.warship
    assert len(changes) == 2


@pytest.mark.parametrize("eye", ["periskop", "brygga"])
def test_the_radar_again_keeps_the_known_type(eye):
    g, reports, _, tr, changes = _radar_first()
    _look(g, eye)
    n = len(tr.observations)
    g.command("radar")
    _run(g, 30)
    assert (tr.classification, tr.class_quality) == ("jagare, amerikansk", Quality.GOD) and len(changes) == 1
    last = [x for x in tr.observations if x.source == "radar"][-1]
    assert len(tr.observations) > n and last.range_sigma < 0.05     # avståndet är lika gott som förut


def test_sonar_corrects_the_radar_only_when_it_knows_more():
    g, reports, _, tr, changes = _radar_first()

    def classified():
        return sum(r.type.startswith("sonar.classified") for r in reports)
    _sonar_says(g, tr, "ytfartyg", Quality.OSAKER)                  # det visste radarn redan: ingen rad
    assert (tr.classification, tr.class_quality) == RADAR and classified() == 0
    _sonar_says(g, tr, "ytfartyg, tvåskruv, trolig jagare", Quality.GOD)
    assert (tr.classification, tr.class_quality) == ("ytfartyg, tvåskruv, trolig jagare", Quality.GOD)
    assert classified() == 1
    g.command("radar")
    _run(g, 30)
    assert "trolig jagare" in tr.classification and len(changes) == 1


@pytest.mark.parametrize("light", ["dag", "månljus"])
def test_a_worse_word_from_sonar_does_not_replace_what_the_eye_saw(monkeypatch, light):
    if light == "månljus":
        monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, reports, _, tr, _ = _radar_first(day=light == "dag")
    _look(g, "periskop")
    _sonar_says(g, tr, "ytfartyg", Quality.OSAKER)
    assert tr.classification == "jagare, amerikansk"
    if light == "dag":                                              # "trolig jagare" är inte bättre än en jagare
        _sonar_says(g, tr, "ytfartyg, tvåskruv, trolig jagare", Quality.GOD)
        assert tr.classification == "jagare, amerikansk"
        assert not [r for r in reports if r.type.startswith("sonar.classified")]
    _sonar_says(g, tr, "jagare, ångturbiner, två axlar", Quality.SAKER)
    assert (tr.classification, tr.class_quality) == ("jagare, ångturbiner, två axlar", Quality.SAKER)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_sonar_that_hears_the_ship_gives_no_more_reports_after_the_radar(seed):
    """Hela sonarn, inte ett påhittat steg: högst en rad per steg som säger något nytt, och aldrig "ytfartyg"."""
    g, reports, v, tr, _ = _radar_first(seed=seed)
    del g.world.raw_signal_excess                                   # nu hör sonar igen
    for _ in range(600):
        v.state.x, v.state.y = g.world.own.state.x, g.world.own.state.y + 1.5
        g.tick()
    rows = [r for r in reports if r.type.startswith("sonar.classified")]
    assert "jagare" in tr.classification and tr.class_quality >= Quality.GOD
    assert 1 <= len(rows) <= 2 and "ytfartyg" not in [r.data["classification"] for r in rows]


def test_what_makes_a_classification_better():
    q = Quality
    def better(old, new):
        return ContactTrack("S-1", 0, classification=old[0], class_quality=old[1]).improves(*new)
    assert better(RADAR, ("jagare, amerikansk", q.OSAKER)) and better(RADAR, ("ytfartyg", q.GOD))
    assert not better(RADAR, ("ytfartyg", q.OSAKER)) and not better(RADAR, ("okänd kontakt", q.DALIG))
    assert not better(("jagare, amerikansk", q.GOD), RADAR)
    assert not better(("jagare, amerikansk", q.GOD), ("ytfartyg, tvåskruv, trolig jagare", q.GOD))
    assert better(("ytfartyg, stort, enskruv, tungt lastat", q.GOD), ("tankfartyg, amerikanskt", q.GOD))


def test_an_underwater_contact_is_more_than_a_ship():
    """Rättat efter granskningen: sonars osäkra undervattenskontakt ersätter lanternornas och radarns "ytfartyg"."""
    for old in (("ytfartyg", Quality.OSAKER), RADAR):
        tr = ContactTrack("S-1", 0, classification=old[0], class_quality=old[1])
        assert tr.improves("möjlig undervattenskontakt", Quality.OSAKER)
        assert not tr.improves("möjlig undervattenskontakt", Quality.DALIG)
    tr = ContactTrack("S-1", 0, classification="möjlig undervattenskontakt", class_quality=Quality.OSAKER)
    assert not tr.improves("ytfartyg", Quality.OSAKER) and tr.improves("ubåt på snorkeldjup", Quality.OSAKER)
    seen = ContactTrack("S-1", 0, classification="ubåt i ytläge, sovjetisk (Projekt 627)", class_quality=Quality.OSAKER)
    assert not seen.improves("möjlig undervattenskontakt", Quality.OSAKER)      # då vet vi redan vems den är


@pytest.mark.parametrize("first", ["radar", "lanternor"])
@pytest.mark.parametrize("how", ["steg", "återfunnen"])
def test_the_torpedo_room_asks_about_a_surfaced_boat_that_dived(first, how):
    """En av våra i ytläge på natten är ett "ytfartyg"; dyker den och sonar hör den frågar torpedrummet före skottet."""
    g, reports = _game(day=False)
    v = _add(g, "foxtrot", 1.5)
    g.world.raw_signal_excess = lambda *a, **k: -99.0               # sonar hör inget än: bara radarn eller ögat
    g.command("radar" if first == "radar" else "periskop")
    _run(g, 30)
    tr, = g.knowledge.tracks.values()
    assert (tr.classification, tr.class_quality) == (RADAR if first == "radar" else ("ytfartyg", Quality.OSAKER))
    k = g.knowledge
    k.friendly_boats.append("B-130")
    g.bus.publish(PositionReported(g.now, "B-130", v.state.x, v.state.y, 0.5, g.now, "staben"))
    room = g.station(TorpedoRoom)
    assert not room._own_boat_near(tr.designation, "53-61")         # ett ytfartyg är ingen av våra
    v.state.depth = v.state.ordered_depth = 60.0
    if how == "steg":
        _sonar_says(g, tr, "möjlig undervattenskontakt", Quality.OSAKER)
        assert [r.data["classification"] for r in reports if r.type == "sonar.classified"] == ["möjlig undervattenskontakt"]
    else:
        g.bus.publish(ContactDetected(g.now, tr.designation, 0.0, "möjlig undervattenskontakt", Quality.OSAKER))
    assert (tr.classification, tr.class_quality) == ("möjlig undervattenskontakt", Quality.OSAKER)
    assert room._own_boat_near(tr.designation, "53-61")
    _run(g, 20)
    assert "torp.own_boat" in [r.type for r in reports]


BIG = {"transport": "ytfartyg, stort, två axlar, långsamt varvtal", "tanker": "ytfartyg, stort, enskruv, tungt lastat"}


@pytest.mark.parametrize("order", ["ögat först", "sonar först", "återfunnen"])
@pytest.mark.parametrize("kind", ["transport", "tanker"])
def test_the_moonlit_type_and_sonars_big_ship_agree_in_either_order(monkeypatch, kind, order):
    """Sonars goda ord saknar typ: det tar aldrig bort typen ögat sett, och typen ersätter det. De stöder varandra, så
    klassningen är god i vilken ordning de än kommer."""
    monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, reports, _, tr, _ = _radar_first(kind, day=False)
    label, word = SIGHTED[kind]
    if order == "sonar först":
        _sonar_says(g, tr, BIG[kind], Quality.GOD)
        assert (tr.classification, tr.class_quality) == (BIG[kind], Quality.GOD)
    o, = _look(g, "periskop")
    assert o.label == word
    if order != "sonar först":
        assert (tr.classification, tr.class_quality) == (label, Quality.OSAKER)
        if order == "ögat först":
            _sonar_says(g, tr, BIG[kind], Quality.GOD)
        else:
            g.bus.publish(ContactDetected(g.now, tr.designation, 0.0, BIG[kind], Quality.GOD))
        assert not [r for r in reports if r.type.startswith("sonar.classified")]     # typen vet vi redan
    assert (tr.classification, tr.class_quality) == (label, Quality.GOD)


def test_only_a_word_about_a_big_ship_supports_the_type():
    """Kvaliteten höjs bara av det som stöder typen: "ytfartyg" gör ingen jagare säkrare."""
    def after(old, new):
        return ContactTrack("S-1", 0, classification=old[0], class_quality=old[1]).classified_with(*new)
    moon = ("jagare, amerikansk", Quality.OSAKER)
    assert after(moon, ("ytfartyg", Quality.GOD)) == moon == after(("ytfartyg", Quality.GOD), moon)
    assert after(("tankfartyg, amerikanskt", Quality.OSAKER), ("ytfartyg", Quality.GOD))[1] == Quality.OSAKER


OURS = "ubåt i ytläge, sovjetisk (Projekt 627)"


@pytest.mark.parametrize("order", ["ögat först", "sonar först", "återfunnen"])
def test_a_boat_of_ours_seen_in_the_moonlight_stays_ours_when_sonar_hears_a_submarine(monkeypatch, order):
    """Rest från granskningen av G4: sonars goda "trolig ubåt" tog bort "sovjetisk" ur plottet, och torpedrummet frågade
    inte före skottet (staben har inte meddelat någon båt här)."""
    monkeypatch.setattr(Light, "silhouette", lambda self, bearing: True)
    g, reports, v, tr, _ = _radar_first("sub627", day=False)
    if order == "sonar först":
        _sonar_says(g, tr, "trolig ubåt", Quality.GOD)
        assert (tr.classification, tr.class_quality) == ("trolig ubåt", Quality.GOD)
        assert not tr.friendly and not g.station(TorpedoRoom)._own_boat_near(tr.designation, "53-61")
    _look(g, "periskop")
    if order != "sonar först":
        assert (tr.classification, tr.class_quality) == (OURS, Quality.OSAKER)
        v.state.depth = v.state.ordered_depth = 60.0                # han dyker, och sonar hör honom
        if order == "ögat först":
            _sonar_says(g, tr, "möjlig undervattenskontakt", Quality.OSAKER)
            _sonar_says(g, tr, "trolig ubåt", Quality.GOD)
        else:
            g.bus.publish(ContactDetected(g.now, tr.designation, 0.0, "trolig ubåt", Quality.GOD))
        assert not [r for r in reports if r.type.startswith("sonar.classified")]    # det visste vi redan
    assert (tr.classification, tr.class_quality) == (OURS, Quality.GOD) and tr.friendly
    assert not g.knowledge.friendly_boats
    assert g.station(TorpedoRoom)._own_boat_near(tr.designation, "53-61")
    _run(g, 20)
    assert "torp.own_class" in [r.type for r in reports]


def test_the_nationality_stays_only_within_the_same_type():
    def after(old, new):
        return ContactTrack("S-1", 0, classification=old[0], class_quality=old[1]).classified_with(*new)
    q = Quality
    trawler = "trålare med antenner, sovjetisk"
    assert after((trawler, q.OSAKER), ("ytfartyg, diesel, trolig trålare", q.GOD)) == (trawler, q.GOD)
    full = ("ubåt, atomdriven, sovjetisk (Projekt 627)", q.SAKER)
    assert after((OURS, q.OSAKER), full) == full                    # sonars eget sista steg gäller
    destroyer = ("ytfartyg, tvåskruv, trolig jagare", q.GOD)
    assert after((OURS, q.OSAKER), destroyer) == destroyer          # ett annat slag: den säkrare gäller som förut
    assert after(("jagare, amerikansk", q.OSAKER), destroyer) == destroyer
    guard = ("bevakningsfartyg, ångturbiner, två axlar", q.SAKER)   # vårt med båda orden: sonars sista steg som förut
    assert after(("bevakningsfartyg, sovjetiskt", q.GOD), guard) == guard


def test_other_vessels_are_seen_as_before():
    g, _ = _game()
    a, b, c = (_add(g, "merchant", 2.0, "A"), _add(g, "submarine", 2.0, "B"), _add(g, "ssbn", 2.0, "C"))
    b.state.depth, c.state.depth = 60.0, 9.0
    assert above_water(g.world, g.world.own) == [a, c]


# --- typen vid bara lanternor --------------------------------------------------------------
@pytest.mark.parametrize("kind", ["destroyer", "merchant", "fishing", "spytrawler", "patrol"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_lanterns_do_not_give_the_type_away(kind, seed):
    for depth, order in ((15.0, "periskop"), (0.0, None)):
        g, reports = _game(seed, day=False, depth=depth)
        _add(g, kind, 1.5)
        g.world.raw_signal_excess = lambda *a, **k: -99.0           # sonar hör inget: bara ögat
        if order:
            g.command(order)
        _run(g, 30 if order else 90)
        pic = g.knowledge.periscope if order else g.knowledge.bridge
        o, = pic.ships()
        assert (o.kind, o.label) == UNKNOWN_SHIP and o.visible == "ljus" and o.lights
        said = _known_data(g, reports)
        assert not [w for w in TYPE_WORDS if w in said.replace("undervattensubåt", "")], said


def test_many_lanterns_in_one_sweep_table():
    g, reports = _game(day=False)
    st = g.world.own.state
    st.course = st.ordered_course = 180.0                            # svepet börjar från fören, bort från fartygen
    for i, kind in enumerate(("destroyer", "merchant", "spytrawler", "patrol", "fishing")):
        v = _add(g, kind, 1.5, f"X{i}")
        v.state.x += (i - 2) * 0.6
    g.world.raw_signal_excess = lambda *a, **k: -99.0
    g.command("periskop")
    _run(g, 40)
    sweep = next(r for r in reports if r.type == "off.periscope.sweep")
    assert {row[1] for row in sweep.data["table"]} == {"okänt fartyg"} and not sweep.data["warships"]


def test_a_type_seen_by_day_is_remembered_at_night():
    g, _ = _game()
    _add(g, "spytrawler", 1.5)
    g.command("periskop")
    _run(g, 30)
    o, = g.knowledge.periscope.ships()
    assert o.label == "sovjetisk trålare med antenner"
    g.world.env.sunset = 0
    g.command("periskop")
    _run(g, 30)
    o, = g.knowledge.periscope.ships()
    assert o.visible == "ljus" and (o.kind, o.label) == ("spytrawler", "sovjetisk trålare med antenner")


def test_sonars_word_is_used_at_night():
    g, _ = _game(day=False)
    v = _add(g, "destroyer", 1.5)
    d = g.station(SonarRoom).sensor.designate(v.id)
    g.bus.publish(ContactDetected(g.now, d, 0.0, "ytfartyg, tvåskruv, trolig jagare", Quality.GOD))
    g.command("periskop")
    _run(g, 30)
    o, = g.knowledge.periscope.ships()
    assert (o.kind, o.label) == ("destroyer", "trolig jagare")


@pytest.mark.parametrize("known", [False, True])
@pytest.mark.parametrize("eye, suggestion", [("periskop", "off.suggest.down"), ("brygga", "bridge.suggest.dive")])
def test_diving_for_a_destroyer_at_night_only_when_we_know_it_is_one(eye, suggestion, known):
    """Förslaget att dyka för en nära jagare avslöjar typen: på natten bara när sonar klassat den."""
    g, reports = _game(day=False, depth=15.0 if eye == "periskop" else 0.0)
    v = _add(g, "destroyer", 1.5)
    g.world.raw_signal_excess = lambda *a, **k: -99.0               # sonar hör inget nytt
    if known:
        d = g.station(SonarRoom).sensor.designate(v.id)
        g.bus.publish(ContactDetected(g.now, d, 0.0, "ytfartyg, tvåskruv, trolig jagare", Quality.GOD))
    if eye == "periskop":
        g.command("periskop")
    _run(g, 40 if eye == "periskop" else 90)
    o, = (g.knowledge.periscope if eye == "periskop" else g.knowledge.bridge).ships()
    assert o.visible == "ljus" and o.range_nm < 3.0                 # nära nog för förslaget
    assert (suggestion in [r.type for r in reports]) == known


def test_known_type_out_of_the_classification():
    def known(c, **kw):
        return ContactTrack("S-1", 0, classification=c, **kw).known_type()
    for c in ("okänd kontakt", "ytfartyg", "ytfartyg, litet", "möjlig undervattenskontakt", "ytfartyg (radar)",
              "ytfartyg, stort, enskruv, tungt lastat"):
        assert known(c) is None, c
    assert known("ytfartyg, enskruv, troligt handelsfartyg") == ("merchant", "troligt handelsfartyg")
    assert known("jagare, amerikansk") == ("destroyer", "jagare")
    assert known("ubåt i ytläge, en axel, trolig Polarisbåt") == ("ssbn", "trolig Polarisbåt")
    assert known("trålare, diesel, en axel, dieselgeneratorer") == ("fishing", "trålare")
    assert known("trolig ubåt, diesel") == ("ship", "trolig ubåt")
    # masterna sågs på dagen, hela båten med lanternor nu
    assert known("ubåt på snorkeldjup", seen_kind="foxtrot_snorkel", seen_label="snorkeln från en ubåt") == ("ship", "ubåt")
