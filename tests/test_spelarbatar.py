"""Spelarbåtarna i samma område (7.0): staben meddelar var de andra patrullerar, sonar känner igen dem först i sista
klassningssteget, torpedrummet frågar före ett skott nära en av dem, starpom nämner dem i lägesrapporten, och en egen
torped i en annan spelares båt är den båtens förlust och skyttens hemkallelse."""
import random

from sim import phrases
from sim.events import ClassificationChanged, GameEnded, ReportDelivered
from sim.game import Game
from sim.knowledge import Waypoint
from sim.ownship import boat_name
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.scenario.varld import world_patrol_room
from sim.sea import Sea
from sim.sonar import _CLASS_STAGES, TransientHeard
from sim.stations.radio.station import RadioStation
from sim.stations.sonar_room import SonarRoom
from sim.stations.starpom import FirstOfficer
from sim.theatre import STEP_S
from sim.tma import BearingObs
from sim.weapons import TORPEDO_TYPES, Torpedo, launch_torpedo
from sim.world import SINK_ENDING_DELAY


def _room(boats: int = 2, seed: int = 1) -> list[Game]:
    scs = world_patrol_room(random.Random(seed), boats=boats)
    sea = Sea(scs[0].world)
    return [Game(sc, seed=seed, sea=sea) for sc in scs]


def _tick(games: list[Game], seconds: int) -> None:
    for _ in range(seconds):
        for g in games:
            if not g.over:
                g.tick()


def _heard(g: Game) -> list:
    out: list = []
    g.bus.subscribe(ReportDelivered, out.append)
    return out


def test_boat_names_follow_the_boats_place():
    assert [boat_name(i) for i in ("OWN", "OWN2", "OWN3-2", "OWN8")] == ["B-59", "B-130", "B-4", "B-116"]


# ---------------------------------------------------------------------- staben
def _receive(g: Game) -> None:
    """Radion tar emot det staben har åt båten (som vid ett sambandstillfälle)."""
    radio = g.station(RadioStation)
    for m in g.scenario.theatre.deliver(g.world, g.boat):
        radio._radiogram(m, "mast")


def test_the_staff_tells_each_boat_where_the_other_players_boats_patrol():
    games = _room(3)
    th, w = games[0].scenario.theatre, games[0].world
    games[0].sea.rest(2)                    # en båt som ingen tagit: inte i området för staben
    _tick(games[:2], STEP_S + 1)
    texts = [m.text for m in th.pending(w, games[0].boat)]
    friends = [t for t in texts if "HAR GÅTT IN" in t]
    assert len(friends) == 1 and "B-130 HAR GÅTT IN" in friends[0] and "SJÖMIL" in friends[0]
    assert any("B-59 HAR GÅTT IN" in m.text for m in th.pending(w, games[1].boat))
    _receive(games[0])
    k = games[0].knowledge
    assert k.friendly_boats == ["B-130"] and "B-130" in k.waypoints
    # läget är stabens bild (där den satte båten), aldrig sanningen: σ växer med tiden
    wp = k.waypoints["B-130"]
    assert wp.sigma(w.time + 3600) > wp.sigma(w.time)
    # B-130 slutar: staben säger att den lämnat området, och kunskapen glömmer den
    games[1].command("avbryt patrullen bekräftat")
    _tick(games[:2], STEP_S + 1)
    gone = [m.text for m in th.pending(w, games[0].boat)]
    assert gone == ["FRÅN HUVUDSTABEN. B-130 HAR LÄMNAT KVADRATERNA NORR OM KUBA."]
    _receive(games[0])
    assert k.friendly_boats == [] and "B-130" not in k.waypoints


def test_a_boat_that_leaves_before_the_telegram_is_never_announced():
    games = _room(2)
    th, w = games[0].scenario.theatre, games[0].world
    _tick(games, STEP_S + 1)
    assert any("B-130" in m.text for m in th.pending(w, games[0].boat))
    games[1].command("avbryt patrullen bekräftat")
    _tick(games[:1], STEP_S + 1)
    assert not any("B-130" in m.text for m in th.pending(w, games[0].boat))


def test_one_boat_alone_hears_nothing_of_other_boats():
    g = Game(build_scenario("karibien", random.Random(2)), seed=2)
    for _ in range(STEP_S + 1):
        g.tick()
    assert not any("HAR GÅTT IN" in m.text for m in g.scenario.theatre.pending(g.world, g.boat))


# ---------------------------------------------------------------------- starpom
def test_starpoms_report_names_how_many_boats_the_staff_has_reported():
    g = Game(build_scenario("karibien", random.Random(2)), seed=2, warm_up=False)
    xo = g.station(FirstOfficer)
    d = {**xo._situation(), "decisions": []}
    assert "friendly_boats" not in d and "Staben har" not in phrases.PHRASES["xo.report"](d)
    g.knowledge.friendly_boats[:] = ["B-130", "B-4"]
    d = {**xo._situation(), "decisions": []}
    assert "Staben har två andra av våra båtar i området." in phrases.PHRASES["xo.report"](d)
    assert "2 лодки из наших" in phrases.RU_PHRASES["xo.report"](d)
    g.knowledge.friendly_boats[:] = ["B-130"]
    d = {**xo._situation(), "decisions": [], "reasons": []}
    assert "Staben har en annan av våra båtar i området." in phrases.PHRASES["xo.handback"](d)


# ---------------------------------------------------------------------- torpedrummet
def _target(g: Game, desig: str, classification: str, bearing: float) -> None:
    k = g.knowledge
    tr = k.on_detection(desig, g.now)
    tr.classification, tr.class_quality = classification, Quality.GOD
    ex, ey = g.own_position_estimate()
    tr.observations.append(BearingObs(g.now, bearing, 2.0, ex, ey, g.boat.state.course, 10.0, desig))


def test_the_torpedo_room_asks_once_before_a_shot_near_a_boat_the_staff_reported():
    from sim.stations.torpedo_room import TorpedoRoom
    g = Game(build_scenario("karibien", random.Random(2)), seed=2, warm_up=False)
    heard = _heard(g)
    ex, ey = g.own_position_estimate()
    _target(g, "S-9", "trolig ubåt", 90.0)
    k = g.knowledge
    k.friendly_boats.append("B-130")
    k.waypoints["B-130"] = Waypoint("B-130", ex + 15.0, ey + 2.0, 1.0, g.now)   # 2 nm från bäringslinjen
    torp = g.station(TorpedoRoom)
    assert torp._own_boat_near("S-9", "53-61")
    assert not torp._own_boat_near("S-9", "övning")              # övningstorpeden frågas inte
    _target(g, "S-8", "trolig ubåt", 270.0)                       # bäringen åt andra hållet
    assert not torp._own_boat_near("S-8", "53-61")
    _target(g, "S-6", "ytfartyg, tvåskruv, trolig jagare", 90.0)
    assert not torp._own_boat_near("S-6", "53-61")
    k.friendly_boats.clear()
    assert not torp._own_boat_near("S-9", "53-61")
    # hela vägen genom ordern: frågan, inte skottet, och aldrig som ett förslag
    k.friendly_boats.append("B-130")
    fired = g.world.mission.get("torpedoes_fired", 0)
    g.command("eld S-9")
    for _ in range(10):
        g.tick()
    said = [e.report for e in heard if e.report.type == "torp.own_boat"]
    assert len(said) == 1 and "Staben har B-130 i området" in said[0].text and said[0].kind != "suggest"
    assert g.world.mission.get("torpedoes_fired", 0) == fired
    assert said[0].speech and not any(ch.isascii() and ch.isalpha() for ch in said[0].speech)


def test_the_torpedo_room_asks_once_before_a_shot_at_a_boat_sonar_classified_as_ours():
    """Granskningen av 7.0: en ubåt klassad som sovjetisk gick att skjuta utan någon fråga alls (`tr.friendly`
    hoppade över både `_own_boat_near` och `torp.confirm`). Nu frågar torpedrummet en gång, också utan stabens
    telegram, och aldrig som ett förslag; övningstorpeden frågas inte."""
    from sim.stations.torpedo_room import TorpedoRoom
    g = Game(build_scenario("karibien", random.Random(2)), seed=2, warm_up=False)
    heard = _heard(g)
    assert not g.knowledge.friendly_boats
    torp = g.station(TorpedoRoom)
    _target(g, "S-7", "ubåt, atomdriven, sovjetisk (Projekt 627)", 90.0)
    _target(g, "S-5", "ubåt, diesel-elektrisk, tre axlar, sovjetisk (Projekt 641)", 90.0)
    tr = g.knowledge.track("S-7")
    ex, ey = g.own_position_estimate()
    for i, b in enumerate((85.0, 87.0, 89.0)):                  # bäringar nog för en lösning: skottet går annars inte
        tr.observations.insert(0, BearingObs(g.now - 300 * (3 - i), b, 2.0, ex, ey - 0.5 * (3 - i),
                                             g.boat.state.course, 10.0, "S-7"))
    assert g.knowledge.resolve("S-7", g.now, (ex, ey)) is not None
    assert not torp._own_boat_near("S-7", "övning")
    fired = g.world.mission.get("torpedoes_fired", 0)
    g.command("eld S-7")
    for _ in range(10):
        g.tick()
    said = [e.report for e in heard if e.report.type == "torp.own_class"]
    assert len(said) == 1 and "S-7 är klassad som en av våra" in said[0].text and said[0].kind != "suggest"
    assert said[0].speech and not any(ch.isascii() and ch.isalpha() for ch in said[0].speech)
    assert g.world.mission.get("torpedoes_fired", 0) == fired
    assert not any(isinstance(v, Torpedo) for v in g.world.contacts)
    assert torp._own_boat_near("S-5", "53-61")                     # B-36 likaså


# ---------------------------------------------------------------------- sonar
def test_the_hunter_submarine_is_classified_as_before():
    assert _CLASS_STAGES["submarine"][-1] == "ubåt, atomdriven"
    assert _CLASS_STAGES["sub627"][:3] == _CLASS_STAGES["submarine"][:3]


def test_sonar_knows_another_players_boat_only_in_the_last_step():
    ga, gb = games = _room(2)
    a, b = ga.boat, gb.boat
    b.state.x, b.state.y = a.state.x + 1.0, a.state.y
    for boat in (a, b):
        boat.state.depth = 100.0
        boat.state.order_depth(100)
        boat.state.order_speed(5)
    b.state.order_speed(12)                 # kaviterar: hörs väl
    steps: list[str] = []
    ga.bus.subscribe(ClassificationChanged, lambda e: steps.append(e.classification))
    for _ in range(600):
        _tick(games, 1)
        if steps and "sovjetisk" in steps[-1]:
            break
    tr = next(t for t in ga.knowledge.tracks.values() if "sovjetisk (Projekt 627)" in t.classification)
    assert steps[-1] == "ubåt, atomdriven, sovjetisk (Projekt 627)"
    assert all("sovjetisk" not in s for s in steps[:-1])
    assert tr.friendly and not tr.threat


def test_a_plain_explosion_on_top_of_us_is_no_nuclear_detonation():
    g = Game(build_scenario("karibien", random.Random(2)), seed=2, warm_up=False)
    heard = _heard(g)
    sr = g.station(SonarRoom)
    sr._on_sound(TransientHeard("explosion", 10.0, 200.0, None, 235.0))
    for _ in range(15):
        g.tick()
    assert not any(e.report.type == "sonar.nuclear" for e in heard)
    sr._on_sound(TransientHeard("explosion", 10.0, 200.0, None, 270.0, nuclear=True))
    for _ in range(15):
        g.tick()
    assert any(e.report.type == "sonar.nuclear" for e in heard)


# ---------------------------------------------------------------------- förlusten
def test_a_torpedo_hit_on_another_players_boat_is_that_boats_loss_and_the_shooters_recall():
    """Felrättningen (7.0): B en sjömil rakt förut från A, båda på 10 m, en 53-61 ur A:s tub rakt mot den, utan
    blindgångare och förtidsdetonation. Förut satte träffen bara `sunk`: B:s spel slutade aldrig."""
    ga, gb = games = _room(2)
    w = ga.world
    a, b = ga.boat, gb.boat
    b.state.x, b.state.y = a.state.x, a.state.y + 1.0
    for boat in (a, b):
        boat.state.depth = 10.0
        boat.state.order_depth(10)
        boat.state.speed = 0.0
        boat.state.order_speed(0)
    t = launch_torpedo(w, TORPEDO_TYPES["53-61"], 0.0, boat=a)
    t.dud, t.premature_nm = False, None
    t.state.course = 0.0
    t.state.order_course(0.0)
    ends: dict = {}
    for g in games:
        g.bus.subscribe(GameEnded, lambda e, g=g: ends.setdefault(g.boat.id, e))
    after: list = []
    gb.bus.subscribe(ReportDelivered, lambda e: gb.over and after.append(e))
    hit_t = None
    for _ in range(400):
        _tick(games, 1)
        if hit_t is None and b.id in w.mission.get("boats_torpedoed", {}):
            hit_t = w.time
            assert not ga.over
        if ga.over:
            break
    assert hit_t is not None and b.sunk and gb.over and not after
    lost = ends[b.id]
    assert lost.outcome == "lost" and lost.summary["cause"] == "torpederad" and "B-130" in lost.summary["text"]
    assert w.boat_outcomes[b.id]["outcome"] == "lost" and w.outcome is None
    assert "own_sunk" not in lost.summary
    # skytten: kallad hem, en egen båt sänkt (inte en fiende), efter brytningsljuden
    shot = ends[a.id]
    assert shot.outcome == "own_boat_sunk" and shot.summary["own_sunk"] == 1
    assert shot.summary["cause"] == "B-130 sänkt av egen torped" and "Poljarnyj" in shot.summary["text"]
    assert w.boat_outcomes[a.id]["t"] - w.mission["boats_torpedoed"][b.id][1] >= SINK_ENDING_DELAY
    assert b.id not in w.mission.get("sunk", [])
    from ui.widgets import ending_rows
    assert ("Egna ubåtar sänkta", "1") in ending_rows(shot.summary)


def test_a_nuclear_torpedo_that_sinks_another_players_boat_is_also_the_shooters_recall():
    """Granskningen av 7.0: kärnladdningens grupp i `_detonate` satte skrovet till noll utan `boats_torpedoed`: offret
    fick "skrovet brast" och skyttens slutrapport räknade ingen egen båt. Nu som en vanlig träff (`_boat_torpedoed`)."""
    from sim import weapons
    ga, gb = games = _room(2)
    w = ga.world
    a, b = ga.boat, gb.boat
    b.state.x, b.state.y = a.state.x, a.state.y + 4.0       # skytten långt utanför 2 nm
    for boat in (a, b):
        boat.state.depth = 60.0
        boat.state.order_depth(60)
    t = launch_torpedo(w, TORPEDO_TYPES["T-5"], 0.0, boat=a)
    t.state.x, t.state.y = b.state.x, b.state.y + 0.3
    ends: dict = {}
    for g in games:
        g.bus.subscribe(GameEnded, lambda e, g=g: ends.setdefault(g.boat.id, e))
    weapons._detonate(w, t, None)
    assert w.mission["boats_torpedoed"][b.id][0] == a.id
    assert a.id not in w.mission["boats_torpedoed"]
    for _ in range(200):
        _tick(games, 1)
        if ga.over:
            break
    assert ends[b.id].outcome == "lost" and ends[b.id].summary["cause"] == "torpederad"
    shot = ends[a.id]           # kärnladdningen avgör skyttens utfall (`NuclearFired`, RANK 0), men båten räknas
    assert shot.outcome == "nuclear" and shot.summary["own_sunk"] == 1


# ---------------------------------------------------------------------- en annan båts rapport (7.6 (g))
def _sent(g: Game, classification: str, x: float, y: float, age: int = 0, course: float = 118.0,
          speed: float = 15.0) -> None:
    """Båten har sänt en rapport med en kontakt (det radion skriver i `World.mission`); lösningen är `age` s gammal."""
    from sim.dispatch import ReportedContact, SentReport
    r = SentReport(g.now, "contact", (x, y, 1.0),
                   (ReportedContact("S-1", classification, x + 3.0, y, course, speed, Quality.GOD, g.now - age),))
    m = g.world.mission
    m.setdefault("reports", []).append(r)
    m.setdefault("report_truth", []).append({"boat": g.boat.id, "t": g.now, "contacts": []})


def test_the_staff_passes_on_what_another_boat_reported_by_name():
    games = _room(2)
    th, w = games[0].scenario.theatre, games[0].world
    _tick(games, STEP_S + 1)
    _receive(games[0])
    _sent(games[1], "ytfartyg, tvåskruv, trolig jagare", 20.0, 30.0)
    _tick(games, STEP_S)
    texts = [m.text for m in th.pending(w, games[0].boat) if "RAPPORTERAR" in m.text]
    assert len(texts) == 1 and "B-130 RAPPORTERAR KL" in texts[0] and "JAGARE CIRKA" in texts[0]
    assert "KURS CIRKA 120, FART 15 KNOP" in texts[0] and "S-1" not in texts[0] and "OWN" not in texts[0]
    assert not any("RAPPORTERAR" in m.text for m in th.pending(w, games[1].boat))       # inte tillbaka till avsändaren
    _sent(games[1], "ubåt, diesel-elektrisk", 20.0, 30.0)               # en nyare rapport ersätter den som väntar
    _tick(games, STEP_S)
    texts = [m.text for m in th.pending(w, games[0].boat) if "RAPPORTERAR" in m.text]
    assert len(texts) == 1 and "UBÅT CIRKA" in texts[0]
    _receive(games[0])
    assert "ubåt (B-130)" in games[0].knowledge.waypoints


def test_a_report_of_our_own_submarines_or_civilians_is_not_passed_on():
    games = _room(2)
    th, w = games[0].scenario.theatre, games[0].world
    _tick(games, STEP_S + 1)
    _sent(games[1], "ubåt, atomdriven, sovjetisk (Projekt 627)", 20.0, 30.0)
    _sent(games[1], "handelsfartyg", 20.0, 30.0)
    _tick(games, STEP_S)
    assert not any("RAPPORTERAR" in m.text for m in th.pending(w, games[0].boat))


def _relayed(games: list[Game], k: int = 0) -> list:
    th, w = games[0].scenario.theatre, games[0].world
    return [m for m in th.pending(w, games[k].boat) if "RAPPORTERAR" in m.text]


def test_an_old_solution_is_carried_forward_to_the_time_of_the_report():
    """Granskningen av 7.6: läget från lösningens tid (här 60 min gammalt) skickades som om det gällde rapportens."""
    import pytest
    games = _room(2)
    _tick(games, STEP_S + 1)
    _sent(games[1], "jagare, ångturbiner", 20.0, 30.0, age=3600, course=90.0, speed=20.0)
    t = games[1].now
    _tick(games, STEP_S)
    (m,) = _relayed(games)
    name, x, y, sigma, t_pos = m.waypoint
    assert (x, y) == pytest.approx((43.0, 30.0)) and t_pos == t         # (23, 30) och 20 nm österut
    assert sigma > 4.0 and m.motion == (90.0, 20.0)
    _receive(games[0])
    # en ännu äldre kontakt nämns inte alls, men nästa i rapporten gör det
    _sent(games[1], "jagare, ångturbiner", 20.0, 30.0, age=96 * 60)
    _tick(games, STEP_S)
    assert not _relayed(games)


def test_a_submarine_that_may_be_one_of_ours_is_not_passed_on():
    """Granskningen av 7.6: B-130 hörde B-59 som "trolig ubåt", och B-59 fick veta att en ubåt låg 3 nm bort."""
    games = _room(3)
    w = games[0].world
    _tick(games, STEP_S + 1)
    at = games[0].boat.state
    for word in ("trolig ubåt", "trolig ubåt, diesel", "ubåt på periskopdjup"):
        _sent(games[1], word, at.x, at.y)                # 3 nm öster om B-59
        _tick(games, STEP_S)
        assert not any(_relayed(games, k) for k in range(3)), word
    # långt från alla våra: staben för den vidare; säkert klassad som främmande också nära
    spot = next((float(x), float(y)) for x in range(0, 60, 3) for y in range(0, 60, 3)
                if not games[0].scenario.theatre._may_be_ours(w, ["OWN", "OWN3"], x + 3.0, y, 1.5))
    _sent(games[1], "trolig ubåt", *spot)
    _tick(games, STEP_S)
    assert len(_relayed(games)) == len(_relayed(games, 2)) == 1
    _receive(games[0])
    _sent(games[1], "ubåt, atomdriven", at.x, at.y)
    _tick(games, STEP_S)
    assert len(_relayed(games)) == 1


def test_a_submarine_in_the_announced_foxtrots_box_is_not_passed_on():
    from types import SimpleNamespace
    games = _room(2)
    th, w = games[0].scenario.theatre, games[0].world
    th.subs.friendly = lambda: [SimpleNamespace(box=(40.0, 40.0, 50.0, 50.0), exit=(70.0, 45.0))]
    assert th._may_be_ours(w, [], 45.0, 45.0, 1.5) and th._may_be_ours(w, [], 60.0, 46.0, 1.5)
    assert not th._may_be_ours(w, [], 20.0, 20.0, 1.5)


def test_no_player_boat_has_the_name_of_a_boat_the_area_plays_itself():
    from sim.area import AREAS
    from sim.ownship import BOAT_NAMES
    assert len(set(BOAT_NAMES)) == len(BOAT_NAMES) and {"B-59", "B-130", "B-4"} <= set(BOAT_NAMES)
    assert not {s.name for a in AREAS.values() for s in a.subs} & set(BOAT_NAMES)
