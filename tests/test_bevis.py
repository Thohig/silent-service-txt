"""Bilder och bevis (RA4, `sim/bevis.py`): de rör krisen lite, aldrig på en enda rapport, och kriget tippas bara av skotten."""
import json

from server.varldslaget import DEEDS_KEPT, PROOFS_KEPT, WorldState
from server.omrade import WORLD_AREAS
from sim import foljder
from sim.area import FAR_CAP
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


def test_in_peace_nothing_is_struck_so_the_war_never_comes_earlier():
    """Struket i freden: krisen hade kommit efter kalendern, utan dygnsspärren, och kriget samma dag."""
    def run(proofs):
        w, games, th, (a, b, c) = _room()
        day = 86400
        for at, who in ((0.55, a), (0.62, None), (0.70, b), (1.10, a), (1.15, b), (1.60, a), (1.75, None)):
            w.time = int(at * day)
            if who is None:
                for _ in range(proofs):
                    th.weigh(w, CALM)
            else:
                _shoot(w, who)
            _step(w, th)
            if at == 1.15:
                early = w.epoch.phase
        return early, w.epoch.phase, w.epoch.incidents[0].struck
    assert run(0) == run(2) == (CRISIS, WAR, None)


def test_a_struck_shot_counts_again_when_it_becomes_heavy():
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
    w.time += 60
    _shoot(w, a)
    _step(w, th)
    w.time += 3600
    for _ in range(2):
        th.weigh(w, CALM)
    i = w.epoch.incidents[-1]
    assert i.struck is not None and i not in w.epoch.counting()
    i.nuclear = True
    assert i in w.epoch.counting()


def test_a_ship_is_spent_first_when_its_photo_counted():
    w, games, th, (a, b, c) = _room()
    w.mission["staff_boats"] = [a.id]

    def photo(boat, n, ship="M1"):
        w.time += 600
        w.mission.setdefault("ship_photos", []).append({"t": w.time, "q": 2, "boat": boat.id, "id": ship})
        if n:
            _sent(w, th, boat, n)
    photo(a, 1)                                     # medbåtens bild räknas inte …
    photo(c, 0)                                     # … och inte den som aldrig rapporteras
    assert not w.epoch.evidence
    photo(b, 1)
    assert len(w.epoch.evidence) == 1 and any("FREDLIG SJÖFART" in getattr(i, "text", "") for i in th.assignment(b).queue)
    _sent(w, th, c, 1)                              # samma fartyg, redan räknat: rapporten har ingen följd
    assert len(w.epoch.evidence) == 1 and foljder.taken(w, c.id, 1) is None
    photo(c, 2, "M2")
    assert len(w.epoch.evidence) == 2


def test_radio_moscow_mentions_two_proofs_the_same_day_and_never_one():
    w, games, th, (a, b, c) = _room()
    _crisis(w, th)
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
def _to_crisis(world):
    """Alla haven en bit in i krisen, efter kalendern. Svaret: havens tid."""
    t = CRISIS_W + 600
    for k in world.seas:
        world.sea(k).time = t
    world.sync()
    assert world.ws.phase == CRISIS and all(world.sea(k).epoch.phase == CRISIS for k in world.seas)
    return t


def _shot(id, rev=1, weight=1):
    return {"id": id, "rev": rev, "slag": "skott", "bat": "B-1", "kapten": "1", "vikt": weight, "skott": rev, "sankt": 0}


def _deed(id, what=EVIDENCE, ship=CALM):
    return {"id": id, "rev": 1, "slag": "kamrat", "bat": "B-2", "vad": what, "fartyg": ship, "nr": ""}


def _heard(ws, w, *events, key="clyde"):
    ws.heard(key, {"nummer": ws.number, "w": w, "handelser": list(events)})


def test_the_lobby_strikes_no_shot_that_still_goes_on_and_a_heavy_one_counts_again(tmp_path):
    ws, t = WorldState(tmp_path, WORLD_AREAS), CRISIS_W
    _heard(ws, t)
    _heard(ws, t, _shot("X"))
    for i in range(1, 4):                           # en följd skott, det senaste nyss
        _heard(ws, t + i * 1600, _shot("X", i + 1))
    _heard(ws, t + 4800, _deed("b1"), _deed("b2"))
    assert ws.phase == CRISIS and len(ws._counting()) == 1
    _heard(ws, t + 4800 + 3600, _deed("b3"))
    assert not ws._counting()
    ws = WorldState(tmp_path, WORLD_AREAS)
    _heard(ws, t + 8500, _shot("X", 5, 2))          # en kärnladdning i samma följd
    assert [(e["vikt"], e["t"]) for e in ws._counting()] == [(2, t)]


def test_an_older_file_without_the_new_fields_is_read(tmp_path):
    ws = WorldState(tmp_path, WORLD_AREAS)
    _heard(ws, CRISIS_W)
    _heard(ws, CRISIS_W, _shot("X"))
    raw = json.loads(ws.path.read_text())
    for k in ("lugna", "struken"):
        del raw[k]
    for k in ("sist", "struken"):
        del raw["handelser"][0][k]
    ws.path.write_text(json.dumps(raw))
    again = WorldState(tmp_path, WORLD_AREAS)
    assert again.number == ws.number and again.events == ws.events and len(again._counting()) == 1


def test_the_proofs_never_push_out_a_sinking(tmp_path):
    ws = WorldState(tmp_path, WORLD_AREAS)
    _heard(ws, 10, _deed("s", "sänkt", "jagare"))
    for i in range(DEEDS_KEPT + 10):
        _heard(ws, 20 + i, _deed(f"b{i}"))
    assert ws.deeds[0]["id"] == "s" and len(ws.deeds) == 1 + PROOFS_KEPT and ws.deeds[-1]["id"] == f"b{DEEDS_KEPT + 9}"
    for i in range(DEEDS_KEPT):
        _heard(ws, 400 + i, _deed(f"u{i}", "uppdrag", ""))
    _heard(ws, 900, _deed("sist"))
    assert len(ws.deeds) == DEEDS_KEPT + PROOFS_KEPT and ws.deeds[-1]["id"] == "sist"


def test_the_war_never_comes_earlier_with_proofs_seed_by_seed():
    """Parvis: samma skott med och utan bevis, också fröna där kriget kom tidigare när bevisen strök skott i freden."""
    from kalibrering.krislaget import world_run
    for seed in (5211, *range(5001, 5009)):
        (war, crisis), (war2, crisis2) = world_run((seed, 0.2, 0.0, 0.7)), world_run((seed, 0.2, 2.0, 1.0))
        assert crisis2 == crisis and (war2 is None or war is not None and war2 >= war)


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
        w.sea(k).time = 100
    w.shoot("clyde", 0, 100)
    w.sync()
    assert len(w.ws.events) == 1
    for k in w.seas:
        w.sea(k).time = 3 * 3600
    w.sync()
    _lobby_proof(w, "norska", 1)
    assert w.ws.calm == 0                           # i freden stryks inget
    t = _to_crisis(w)
    w.shoot("clyde", 0, t)
    w.sync()
    for k in w.seas:
        w.sea(k).time = t + 3 * 3600
    w.sync()
    _lobby_proof(w, "norska", 2)
    assert w.ws.calm == 1 and [e["struken"] for e in w.ws.events] == [None]
    assert [c for _, c in w.sea("karibien").epoch.evidence] == [True, True]
    assert WorldState(tmp_path, WORLD_AREAS).calm == 1
    _lobby_proof(w, "karibien", 1)
    assert w.ws.phase == CRISIS and not w.ws._counting() and w.ws.events[0]["struken"] == w.ws.w
    assert not WorldState(tmp_path, WORLD_AREAS)._counting()
    assert [d["vad"] for d in w.ws.deeds] == [EVIDENCE] * 3
    th = w.sea("clyde").spawners[0]
    boat = w.seas["clyde"].room.games[0].boat
    assert th._deeds_message(w.sea("clyde"), boat, th.assignment(boat)) is None     # inget telegram om det
