"""Bilder och bevis (RA4, `sim/bevis.py`): de rör krisen lite, aldrig på en enda rapport, och kriget tippas bara av skotten."""
import json

from server.varldslaget import DEEDS_KEPT, PROOFS_KEPT, WorldState
from server.omrade import WORLD_AREAS
from sim import foljder
from sim.kennedy import MOSCOW_ANSWERS_S
from sim.area import EVIDENCE_EASE, FAR_CAP, Readiness
from sim.bevis import CALM, EVERY_S, EVIDENCE, FOLLOW_UP, SHARP, broadcast
from sim.epok import CRISIS, CRISIS_W, INCIDENT_GAP_S, PEACE, WAR
from sim.entities import Vessel
from sim.krisdagar import day_began, moscow
from sim.reports import Quality
from sim.sea import Sea
from sim.ship import ShipState
from test_epoken import _sea, _shoot, _step
from test_kamrater import _enter
from test_lagesbilden import _report
from test_varldslaget import World


def _room(key="karibien", boats=3):
    sea, games, th = _sea(key, boats=boats)
    _enter(sea, th)
    th._evidence_step(sea.world)
    return sea.world, games, th, [g.boat for g in games]


def _photo(w, boat, q=Quality.GOD):
    w.mission.setdefault("photos", []).append((w.time, int(q), boat.id))


def _sent(w, th, boat, n):
    _report(w, boat, 0.0, 0.0, n)
    th._evidence_step(w)


def _proof(w, th, boat, n):
    _photo(w, boat)
    _sent(w, th, boat, n)


def _crisis(w, th):
    _step(w, th, CRISIS_W - w.epoch.base_s)
    assert w.epoch.phase == CRISIS


def test_a_photo_counts_first_when_the_boat_has_reported_and_calms():
    w, games, th, (a, b, c) = _room()
    th.readiness.rise(w.time, "sänkt")
    before = th.readiness.at(w.time)
    _photo(w, a)
    th._evidence_step(w)
    assert not w.epoch.evidence
    _sent(w, th, b, 1)
    assert not w.epoch.evidence                     # en annan båts rapport för inte med sig bilden
    _sent(w, th, a, 1)
    assert w.epoch.evidence == [(w.time, True)] and foljder.taken(w, a.id, 1) == FOLLOW_UP
    assert th.readiness.floor <= th.readiness.at(w.time) < before
    assert any("SÄNDA VIDARE TILL MOSKVA" in getattr(i, "text", "") for i in th.assignment(a).queue)
    assert not any("MOSKVA" in getattr(i, "text", "") for i in th.assignment(b).queue)
    assert w.epoch.phase == PEACE


def test_one_proof_per_report_and_boat_and_a_poor_photo_is_none():
    w, games, th, (a, b, c) = _room()
    _photo(w, b, Quality.DALIG)
    _sent(w, th, b, 1)
    assert not w.epoch.evidence
    _photo(w, a)
    foljder.note(w, a.id, 1, "annat")
    _sent(w, th, a, 1)
    assert not w.epoch.evidence                     # rapporten hade sin följd: bilden väntar på nästa
    _sent(w, th, a, 2)
    assert len(w.epoch.evidence) == 1
    w.time += 600
    _proof(w, th, a, 3)
    assert len(w.epoch.evidence) == 1
    w.time += EVERY_S
    _proof(w, th, a, 4)
    assert len(w.epoch.evidence) == 2


def test_a_tape_of_a_polaris_boat_sharpens_and_never_as_far_as_the_pinging_patrols():
    w, games, th, (a, b, c) = _room("clyde")
    v = Vessel("INP1", "ssbn", ShipState(x=0.0, y=0.0, course=0.0, speed=10.0, turn_rate=1.5, accel=0.05, max_speed=16), "nato")
    w.contacts.append(v)
    w.mission.setdefault("recordings", []).append({"id": v.id, "boat": a.id, "t": w.time})
    before = th.readiness.at(w.time)
    _sent(w, th, a, 1)
    assert w.epoch.evidence == [(w.time, False)] and th.readiness.at(w.time) >= before
    for _ in range(20):
        th.weigh(w, SHARP)
    assert th.readiness.far <= FAR_CAP and w.epoch.phase == PEACE
    _sent(w, th, a, 2)                              # samma band räknas en gång
    assert len(w.epoch.evidence) == 21


def test_proofs_alone_never_change_the_phase():
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    for i in range(30):
        w.time += 600
        th.weigh(w, SHARP if i % 2 else CALM)
        th.weigh(w, SHARP)
        _step(w, th)
    assert w.epoch.phase == CRISIS


def test_two_calming_proofs_strike_the_oldest_shot_and_one_does_not():
    def run(proofs):
        w, games, th, (a, b, c) = _room()
        _crisis(w, th)
        for i in range(3):
            w.time += INCIDENT_GAP_S + 3600
            if i == 2:
                for boat in (b, c)[:proofs]:
                    _proof(w, th, boat, 1)
            _shoot(w, a)
            _step(w, th)
        return w.epoch.phase
    assert run(0) == WAR and run(1) == WAR and run(2) == CRISIS


def test_at_most_one_shot_is_struck_a_day():
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    for i in range(2):
        w.time += INCIDENT_GAP_S + 60
        _shoot(w, a)
        _step(w, th)
    w.time += 3600
    for _ in range(10):
        th.weigh(w, CALM)
    assert [i.struck is None for i in w.epoch.incidents] == [False, True] and w.epoch.phase == CRISIS


def _sea_steps(proofs):
    w, games, th, (a, b, c) = _room()
    for h in range(1, 60):
        w.time = h * 3600
        if h == 3:
            for _ in range(proofs):
                th.weigh(w, CALM)
        if h in (1, 20, 26, 27):
            _shoot(w, a if h in (1, 26) else b)
        _step(w, th)
    return [(s["phase"], s["t"] // 3600, bool(s["boats"])) for s in w.epoch.steps]


def test_calming_proofs_in_peace_never_bring_the_war_nearer(tmp_path):
    """Granskningen: ett skott struket i fred gav krisen av kalendern i stället för av skotten, utan dygnets spärr före kriget."""
    want = [(CRISIS, 20, True), (WAR, 44, True)]
    assert _sea_steps(0) == _sea_steps(2) == want
    for proofs in (0, 2):
        ws = WorldState(tmp_path / str(proofs), WORLD_AREAS)
        for h in range(1, 60):
            rows = [{"id": f"s{h}", "rev": 1, "slag": "skott", "bat": "K-1", "kapten": "K1" if h in (1, 26) else "K2", "vikt": 1, "skott": 1,
                     "sankt": 0}] if h in (1, 20, 26, 27) else []
            rows += [{"id": f"b{i}", "rev": 1, "slag": "kamrat", "bat": "K-2", "vad": EVIDENCE, "fartyg": CALM, "nr": ""}
                     for i in range(proofs)] if h == 3 else []
            ws.heard("clyde", {"nummer": ws.number, "w": h * 3600, "handelser": rows})
        assert [(s["lage"], s["w"] // 3600, bool(s["batar"])) for s in ws.steps] == want


def test_radio_moscow_mentions_two_proofs_the_same_day_and_never_one():
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    w.time += MOSCOW_ANSWERS_S
    ordinary = moscow(w.epoch, w.time)
    _proof(w, th, a, 1)
    assert moscow(w.epoch, w.time) == ordinary
    _proof(w, th, b, 1)
    assert moscow(w.epoch, w.time)[0].sv.startswith("Här är Moskva. Sovjetunionen vill lösa krisen")
    assert any("LYSSNA PÅ RADIO MOSKVA" in getattr(i, "text", "") for i in th.assignment(b).queue)
    for _ in range(4):
        th.weigh(w, SHARP)
    assert "TASS" in moscow(w.epoch, w.time)[0].sv
    w.time += 2 * 86400
    assert broadcast(w.epoch, day_began(w.epoch, w.time)) is None


def test_the_staff_does_not_point_to_moscow_before_moscow_has_answered_kennedy():
    """Hopslagningen av RA4 och KT1: första timmen efter talet säger Moskva inget om krisen."""
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    ordinary = moscow(w.epoch, w.time)
    _proof(w, th, a, 1)
    _proof(w, th, b, 1)
    assert moscow(w.epoch, w.time) == ordinary
    assert not any("LYSSNA PÅ RADIO MOSKVA" in getattr(i, "text", "") for x in (a, b) for i in th.assignment(x).queue)


def _ship_photo(w, boat, ship="M1"):
    w.mission.setdefault("ship_photos", []).append({"t": w.time, "q": int(Quality.GOD), "boat": boat.id, "id": ship})


def test_a_medbats_photo_does_not_take_the_ship_from_the_captains():
    """Granskningen: fartyget räknades som använt när bilden togs, också av en medbåt eller i en rapport som inte räknades."""
    w, games, th, (a, b, c) = _room()
    w.mission["staff_boats"] = [a.id]
    _ship_photo(w, a)
    _sent(w, th, a, 1)
    assert not w.epoch.evidence
    _ship_photo(w, b)
    _ship_photo(w, c)
    _sent(w, th, b, 1)
    assert len(w.epoch.evidence) == 1
    _sent(w, th, c, 1)
    assert len(w.epoch.evidence) == 1               # samma fartyg en gång
    w.time += EVERY_S
    _ship_photo(w, b)
    _sent(w, th, b, 2)
    assert len(w.epoch.evidence) == 1


def test_radio_moscow_does_not_swing_with_every_proof_and_the_staff_does_not_promise_the_opposite():
    """Granskningen: inslaget föll bort och kom tillbaka när bevisen vägde jämnt, och radiomannen läste det varje gång."""
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    w.time += MOSCOW_ANSWERS_S
    first = []
    for what in (CALM, CALM, *(SHARP, CALM) * 6):
        w.time += 60
        th.weigh(w, what)
        first.append(moscow(w.epoch, w.time)[0].sv)
    assert len(set(first[1:])) == 1 and first[0] != first[1]
    for _ in range(4):
        th.weigh(w, SHARP)
    assert "TASS" in moscow(w.epoch, w.time)[0].sv
    _proof(w, th, a, 1)
    text = next(i.text for i in th.assignment(a).queue if "MOSKVA" in getattr(i, "text", ""))
    assert "DET DÄMPAR ORON" in text and "RADIO MOSKVA" not in text


def test_a_calming_proof_eases_only_what_is_over_the_floor():
    r = Readiness()
    r.raise_floor(0, 1.0)
    r.rise(0, "sänkt")
    for t in (0, 3600, 4 * 3600):
        over = r.at(t) - 1.0
        r.ease(t)
        assert abs(r.at(t) - 1.0 - over * EVIDENCE_EASE) < 1e-9
    r = Readiness()
    r.raise_floor(0, 1.0)
    r.ease(0)
    assert r.at(0) == 1.0


def test_the_medbats_and_the_war_have_no_proofs():
    w, games, th, (a, b, c) = _room()
    w.mission["staff_boats"] = [a.id]
    _proof(w, th, a, 1)
    assert not w.epoch.evidence
    w.epoch.phase = WAR
    _proof(w, th, b, 1)
    assert not w.epoch.evidence


def test_the_proofs_are_saved_and_an_older_save_starts_from_now():
    w, games, th, (a, b, c) = _room()
    _proof(w, th, a, 1)
    state = json.loads(json.dumps(games[0].to_state()))
    w2 = Sea.from_state(state).games[0].world
    assert w2.epoch.evidence == w.epoch.evidence and w2.spawners[0].evidence == th.evidence
    th.evidence.read.clear()                        # som i ett hav sparat innan bevisen fanns
    th.evidence.last.clear()
    th._evidence_step(w)
    assert len(w.epoch.evidence) == 1


# ---------------------------------------------------------------------- lobbyn
def _lobby_proof(world, key, n):
    th = world.sea(key).spawners[0]
    boat = world.seas[key].room.games[0].boat
    _photo(world.sea(key), boat)
    _sent(world.sea(key), th, boat, n)
    world.sync()


def test_the_proofs_go_to_the_other_seas_and_strike_a_shot_in_the_world(tmp_path):
    w = World(tmp_path, "norska", "karibien", "clyde")
    for k in w.seas:
        w.enter(k, 1)
        w.step(k)
        th = w.sea(k).spawners[0]
        th._evidence_step(w.sea(k))
        w.sea(k).time = CRISIS_W + 100
    w.sync()
    assert w.ws.phase == CRISIS
    w.shoot("clyde", 0, CRISIS_W + 200)
    w.sync()
    assert len(w.ws.events) == 1
    for k in w.seas:
        w.sea(k).time = CRISIS_W + 3 * 3600
    w.sync()
    _lobby_proof(w, "norska", 1)
    assert len(w.ws.events) == 1 and w.ws.calm == 1
    assert [c for _, c in w.sea("karibien").epoch.evidence] == [True]
    assert WorldState(tmp_path, WORLD_AREAS).calm == 1
    _lobby_proof(w, "karibien", 1)
    assert not w.ws.events and w.ws.phase == CRISIS
    assert [d["vad"] for d in w.ws.deeds] == [EVIDENCE] * 2
    th = w.sea("clyde").spawners[0]
    boat = w.seas["clyde"].room.games[0].boat
    assert th._deeds_message(w.sea("clyde"), boat, th.assignment(boat)) is None     # inget telegram om det


def test_shots_that_go_on_are_not_struck_until_they_stop(tmp_path):
    """Granskningen: lobbyn räknade timmen från det första skottet, så en båt som sköt vidare ströks mitt i, och resten räknades aldrig."""
    ws = WorldState(tmp_path, WORLD_AREAS)

    def say(h, *rows):
        ws.heard("clyde", {"nummer": ws.number, "w": CRISIS_W + int(h * 3600), "handelser": list(rows)})

    def shots(rev):
        return {"id": "s", "rev": rev, "slag": "skott", "bat": "K-1", "kapten": "K1", "vikt": 1, "skott": rev, "sankt": 0}

    def proof(n):
        return {"id": f"b{n}", "rev": 1, "slag": "kamrat", "bat": "K-2", "vad": EVIDENCE, "fartyg": CALM, "nr": ""}
    say(0)
    for i in range(5):
        say(1 + i * 0.4, shots(i + 1))
    say(2.7, proof(1), proof(2))
    assert len(ws.events) == 1 and ws.calm == 2
    ws = WorldState(tmp_path, WORLD_AREAS)          # omstart: när den senast växte är sparat
    say(3.0, proof(3))
    assert len(ws.events) == 1
    say(3.7, proof(4))
    assert not ws.events and ws.phase == CRISIS


def test_a_struck_shot_that_grows_counts_again(tmp_path):
    """Granskningen: världens tid är det främsta havets, så ett skott i ett hav som ligger efter kunde strykas medan båten sköt vidare.
    Resten kastades, också en kärnladdning. Nu räknas händelsen igen, med sin nya vikt, från när den började."""
    def say(ws, sea, h, *rows):
        ws.heard(sea, {"nummer": ws.number, "w": CRISIS_W + int(h * 3600), "handelser": list(rows)})

    def shot(id, rev, heavy=1):
        return {"id": id, "rev": rev, "slag": "skott", "bat": "K-1", "kapten": "K1", "vikt": heavy, "skott": rev, "sankt": 0}

    def proof(n):
        return {"id": f"b{n}", "rev": 1, "slag": "kamrat", "bat": "K-2", "vad": EVIDENCE, "fartyg": CALM, "nr": ""}

    def struck(name):
        ws = WorldState(tmp_path / name, WORLD_AREAS)
        say(ws, "clyde", 0)
        say(ws, "clyde", 1, shot("s", 1))
        say(ws, "norska", 3, proof(1), proof(2))            # ett annat hav är två timmar före
        assert not ws.events and ws.struck_w is not None
        return WorldState(tmp_path / name, WORLD_AREAS)     # det strukna är sparat
    ws = struck("vaxer")
    say(ws, "clyde", 1.1, shot("s", 1))                     # samma en gång till: inget nytt
    assert not ws.events
    say(ws, "clyde", 1.2, shot("s", 2, heavy=2))            # en kärnladdning
    assert [(e["id"], e["vikt"], e["t"], e["sist"]) for e in ws.events] == [("s", 2, CRISIS_W + 3600, CRISIS_W + 3 * 3600)]
    say(ws, "clyde", 1.3, shot("s", 3, heavy=2))
    assert len(ws.events) == 1 and ws.phase == CRISIS
    say(ws, "clyde", 2, shot("s2", 1))                      # 2 + 1 = kedjan
    assert ws.phase == WAR and not ws.struck
    ws = struck("lugnat")                                   # en båt gick upp på signalerna: då räknas det inte igen
    say(ws, "clyde", 1.1, {"id": "l", "rev": 1, "slag": "lugn", "bat": "K-1"})
    say(ws, "clyde", 1.2, shot("s", 2))
    assert not ws.events


def test_the_proofs_never_push_out_the_other_deeds(tmp_path):
    """Granskningen: bevisen delade plats med sänkningarna och uppdragen, och trängde ut dem ur slutrapporten i ett hav som byggs om."""
    def deed(i, what, ship):
        return {"id": f"{what}{i}", "rev": 1, "slag": "kamrat", "bat": "K-2", "vad": what, "fartyg": ship, "nr": ""}
    ws = WorldState(tmp_path, WORLD_AREAS)
    rows = [deed(i, "sänkt", "jagare") for i in range(3)] + [deed(i, EVIDENCE, CALM) for i in range(DEEDS_KEPT + 20)]
    rows += [deed(9, "sänkt", "tankfartyg")]
    ws.heard("clyde", {"nummer": ws.number, "w": 3600, "handelser": rows})
    kept = [d["id"] for d in ws.deeds]
    proofs = [f"{EVIDENCE}{i}" for i in range(DEEDS_KEPT + 20 - PROOFS_KEPT, DEEDS_KEPT + 20)]
    assert kept == ["sänkt0", "sänkt1", "sänkt2", *proofs, "sänkt9"]
    ws.heard("clyde", {"nummer": ws.number, "w": 3700, "handelser": [deed(i, "sänkt", "jagare") for i in range(10, 10 + DEEDS_KEPT)]})
    assert sum(d["vad"] == EVIDENCE for d in ws.deeds) == PROOFS_KEPT and len(ws.deeds) == DEEDS_KEPT + PROOFS_KEPT


def test_a_world_saved_before_the_proofs_opens(tmp_path):
    ws = WorldState(tmp_path, WORLD_AREAS)
    ws.heard("clyde", {"nummer": ws.number, "w": 3600, "handelser": [
        {"id": "s", "rev": 1, "slag": "skott", "bat": "K-1", "kapten": "K1", "vikt": 1, "skott": 1, "sankt": 0}]})
    raw = json.loads(ws.path.read_text())
    del raw["lugna"], raw["struken"], raw["strukna"], raw["handelser"][0]["sist"]
    ws.path.write_text(json.dumps(raw))
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == 1 and ws.calm == 0 and ws.events[0]["sist"] == 3600
