"""Djurljuden (sim/wildlife.py, sim/stations/animals.py): sanning med ett läge, hörda bara av sonar, klassade bort, aldrig tjat."""
import random

import pytest

from sim import en
from sim.events import BearingObserved, ContactDetected, ReportDelivered, SoundHeard
from sim.game import Game
from sim.reports import Quality
from sim.scenario import build_scenario
from sim.state import load, save
from sim.stations.animals import APART_S, PER_PATROL, SILENT_S
from sim.stations.sonar_room import ANIMAL_SYMBOL, SonarRoom
from sim.tma import BearingObs
from sim.wildlife import BANK_M, SHRIMP, SUN_HI, SUN_LO, WHALE, Pod, Wildlife


def _game(key="kuba", seed=2):
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    g.world.ais.clear()
    g.world.contacts.clear()
    g.world.spawners = [sp for sp in g.world.spawners if isinstance(sp, Wildlife)]
    reports, sounds = [], []
    g.bus.subscribe(ReportDelivered, lambda e: reports.append(e.report))
    g.bus.subscribe(SoundHeard, sounds.append)
    return g, reports, sounds


def _pod(g, kind=WHALE, off=2.0, last=1800, n=1):
    w = next(sp for sp in g.world.spawners if isinstance(sp, Wildlife))
    o = g.boat.state
    w.pods.append(Pod(f"DJUR9{n}", kind, o.x + off, o.y, o.depth, 0.0, 0.0, g.now + 1, g.now + last))
    return w


def _run(g, seconds):
    for _ in range(seconds):
        g.tick()


def _told(reports):
    return [r for r in reports if r.type.startswith("sonar.animal")]


@pytest.mark.parametrize("kind, word", [(WHALE, "valar"), (SHRIMP, "räkor")])
def test_sonar_listens_and_classifies_the_animals_away(kind, word):
    g, reports, sounds = _game()
    _pod(g, kind)
    _run(g, 900)
    first, second = _told(reports)
    assert first.type == "sonar.animal" and "Troligen djur" in first.text and word not in first.text
    assert word in second.text and "Inget fartyg" in second.text
    assert Quality.OSAKER <= first.quality < second.quality          # ur lyssningen
    assert not first.alarm and not second.alarm and first.rank == second.rank == 0
    n = sum(s.kind == kind for s in sounds)
    assert n >= 2
    _run(g, 600)
    assert len(_told(reports)) == 2 and sum(s.kind == kind for s in sounds) == n     # han har släppt det
    assert any(m.kind == kind for m in g.station(SonarRoom).marks)


def test_the_animals_are_never_a_contact_an_alarm_or_a_word_to_the_staff():
    g, reports, _ = _game()
    _pod(g)
    _run(g, 900)
    assert len(_told(reports)) == 2
    assert not g.knowledge.tracks and not g.station(SonarRoom).held_designations()
    assert g.danger_now() is None and not g.knowledge.hunted(g.now)
    assert not any("DJUR" in repr((r.data, r.text)) for r in reports)


def test_he_says_so_when_the_sound_stops_before_he_knows_what_it_is():
    g, reports, sounds = _game()
    _pod(g, off=4.0, last=1800)
    life = next(sp for sp in g.world.spawners if isinstance(sp, Wildlife))
    while not _told(reports):
        g.tick()
        assert g.now < 1800
    life.pods.clear()                                   # flocken tystnar medan han lyssnar
    _run(g, SILENT_S + 60)
    first, gone = _told(reports)
    assert (first.type, gone.type) == ("sonar.animal", "sonar.animal.gone")
    assert "tystnat" in gone.text and "djur" in gone.text and gone.quality < Quality.GOD
    assert not gone.alarm and gone.rank == 0 and sounds
    assert g.station(SonarRoom)._animal is None
    _run(g, 600)
    assert len(_told(reports)) == 2                     # en gång


def test_the_answer_waits_until_the_danger_is_over(monkeypatch):
    g, reports, _ = _game()
    _pod(g, off=4.0)
    life = next(sp for sp in g.world.spawners if isinstance(sp, Wildlife))
    while not _told(reports):
        g.tick()
        assert g.now < 1800
    monkeypatch.setattr(g, "danger_now", lambda deep=False: "ship")
    life.pods.clear()
    _run(g, SILENT_S + 60)
    assert len(_told(reports)) == 1
    monkeypatch.undo()
    _run(g, 30)
    assert [r.type for r in _told(reports)] == ["sonar.animal", "sonar.animal.gone"]


@pytest.mark.parametrize("off, named", [(4.0, True), (40.0, False)])
def test_a_contact_in_the_same_direction_is_kept_apart_from_the_animals(monkeypatch, off, named):
    g, reports, _ = _game()
    _pod(g)                                             # rakt österut
    room = g.station(SonarRoom)
    g.bus.publish(ContactDetected(g.now, "S-1", 90.0 + off, "okänd kontakt", Quality.DALIG))
    g.bus.publish(BearingObserved(g.now, BearingObs(g.now, 90.0 + off, 1.0, 0.0, 0.0, 0.0, 10.0, "S-1")))
    monkeypatch.setattr(room, "held_designations", lambda: ["S-1"])
    _run(g, 900)
    told = _told(reports)
    assert [r.type for r in told] == ["sonar.animal", "sonar.animal.classified"]
    for r in told:
        assert ("S-1 åt samma håll är något annat" in r.text) is named
        assert ("S-1 in the same direction" in en.fraser()[r.type](r.data)) is named


def test_the_sign_in_the_waterfall_is_explained():
    from ui.sonar import LEGEND
    assert (*ANIMAL_SYMBOL, "djur") in LEGEND


def test_faint_animals_give_poor_quality_and_nothing_is_said():
    g, reports, sounds = _game()
    _pod(g, off=60.0)
    _run(g, 900)
    assert not _told(reports) and not sounds


def test_at_most_a_few_times_on_a_patrol_and_never_close_together():
    g, reports, _ = _game()
    room = g.station(SonarRoom)
    for n in range(1, 5):
        _pod(g, n=n, last=600)
        _run(g, 700)
    assert room.animals_told == 1                       # för tätt
    for n in range(5, 9):
        room._animal_t -= APART_S
        _pod(g, n=n, last=600)
        _run(g, 700)
    assert room.animals_told == PER_PATROL


def test_the_count_follows_the_boat_to_the_next_sea():
    from sim.scenario.inpassering import condition
    g, reports, _ = _game()
    g.station(SonarRoom).animals_told = 1
    g.scenario.arrival, g.scenario.trial = {"animals": 1}, True       # provturen: ingen stab att packa ur
    assert condition(g, g.now)["animals"] == PER_PATROL
    _pod(g)
    _run(g, 600)
    assert not _told(reports)


def test_silent_while_we_are_in_danger(monkeypatch):
    g, reports, sounds = _game()
    monkeypatch.setattr(g, "danger_now", lambda deep=False: "ship")
    _pod(g)
    _run(g, 600)
    assert not _told(reports) and not sounds
    monkeypatch.undo()                                  # faran är över, och han vet redan vad det är: en rad
    _run(g, 120)
    assert [r.type for r in _told(reports)] == ["sonar.animal.classified"]


def test_they_come_at_dawn_and_dusk_near_the_banks_only():
    kinds, n = set(), 0
    for seed in range(12):
        g = Game(build_scenario("karibien", random.Random(seed)), seed=seed)
        w = g.world
        life = next(sp for sp in w.spawners if isinstance(sp, Wildlife))
        w.boats[0].state.x, w.boats[0].state.y = 8.0, 30.0       # vid västra banken
        for t in range(0, 24 * 3600, 60):
            w.time = t
            before = life.count
            life.step(w)
            if life.count > before:
                n += 1
                p = life.pods[-1]
                kinds.add(p.kind)
                assert SUN_LO <= w.env.light(t).sun_elev <= SUN_HI
                assert BANK_M[0] <= w.env.bottom_at(p.x, p.y) <= BANK_M[1]
    assert kinds == {WHALE, SHRIMP} and 12 <= n <= 36              # två eller tre skymningar per dygn, hälften
    w.env.bottom_at = lambda x, y: 2500.0                          # djuphav: inga djur
    before = life.count
    for _ in range(20):
        life._gather(w, w.boats[0])
    assert life.count == before


def test_no_animals_under_the_ice():
    g = Game(build_scenario("arktis", random.Random(1)), seed=1)
    assert not any(isinstance(sp, Wildlife) for sp in g.world.spawners)


def test_the_rest_of_the_game_is_the_same_with_and_without_them():
    """Samma frö: djuren drar ur egna strömmar och flyttar ingen annan rapport."""
    def play(animals):
        g = Game(build_scenario("konvoj", random.Random(3)), seed=3)
        out = []
        g.bus.subscribe(ReportDelivered, lambda e: out.append((e.t, e.report.type, e.report.text)))
        w = next(sp for sp in g.world.spawners if isinstance(sp, Wildlife))
        w.rng, w.twilight = random.Random(0), True
        if animals:
            _pod(g)
            g.station(SonarRoom).game.danger_now = lambda deep=False: None
        else:
            g.world.spawners.remove(w)
        _run(g, 900)
        return out
    with_them, without = play(True), play(False)
    assert any(t.startswith("sonar.animal") for _, t, _ in with_them)
    assert [r for r in with_them if not r[1].startswith("sonar.animal")] == without


def test_saved_while_he_listens_and_an_older_file_without_them():
    g, _, _ = _game()
    _pod(g)
    _run(g, 40)
    h = Game.from_state(g.to_state())
    texts = []
    for x in (g, h):
        got = []
        x.bus.subscribe(ReportDelivered, lambda e, got=got: got.append((e.t, e.report.text)))
        _run(x, 600)
        texts.append(got)
    assert texts[0] == texts[1] and any("valar" in t for _, t in texts[0])
    # en sparfil från före djuren: inga fält, ingen spawner
    state = g.to_state()
    assert any(o["c"] == "sim.wildlife:Wildlife" for o in state["objects"])
    g.world.spawners.clear()
    room = g.station(SonarRoom)
    for f in ("animals_told", "_animal", "_animal_t", "_animal_last"):
        room.__dict__.pop(f, None)
    state = save(g.sea)
    for o in state["objects"]:
        if o["c"] == "sim.sonar:SonarStation":
            for f in ("animal_rng", "_animals"):
                o["s"].pop(f)
    old = load(state).games[0]
    _run(old, 60)
    assert old.station(SonarRoom).sensor.animal_rng is None and old.station(SonarRoom).animals_on_patrol() == 0
