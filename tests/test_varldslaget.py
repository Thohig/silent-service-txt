"""Den gemensamma världen (V1, `server/varldslaget.py`): ett läge i alla fyra haven, spelarnas tippning mellan haven, slutet,
och att inget räknas två gånger eller försvinner när en process eller lobbyn dör."""
import asyncio
import gzip
import json
import random
import shutil
import time

import pytest

from server.overfarter import Crossings
from server.omrade import OLD_WORLD, OLD_WORLD_S, RESTART_AFTER_S, WORLD_AREAS, Area, Areas, area_path, migrate
from server.spelare import new_key, owner
from server.varldslaget import BEFORE, ENDING_S, FILE, WorldState, date_words
from sim import state as sim_state
from sim.area import AREAS, FAR_CAP, Readiness
from sim.campaign import ELSEWHERE_GAP_S, NOTICE_AT, ElsewhereNews
from sim.epok import AGREEMENT, AGREEMENT_W, CHAIN_S, CRISIS, CRISIS_W, END_W, INCIDENT_GAP_S, PEACE, WAR, WAR_LASTS_S, WAR_W, Epoch
from sim.weapons import TORPEDO_TYPES, Torpedo
from test_omraden import _AreaProc

OVER_W = AGREEMENT_W + ENDING_S         # världen slutar ett dygn efter överenskommelsen (E3)
SHARP = TORPEDO_TYPES["53-61"]


class World:
    """Lobbyn och haven i samma process: ramen `v` upp, kvittensen och `varlden` ned."""

    def __init__(self, root, *keys, seed=3):
        self.root = root
        self.ws = WorldState(root, WORLD_AREAS)
        self.seas = {}
        for i, k in enumerate(keys):
            self.open(k, seed + i)

    def open(self, key, seed=3):
        self.seas[key] = Area(key, area_path(self.root, key), seed, now=0.0, world=self.ws.message())
        return self.seas[key]

    def close(self, key):
        a = self.seas.pop(key)
        a.save()

    def enter(self, key, c, player=None, **kw):
        player = player or new_key()
        return self.seas[key].enter(c, player, captain=self.ws.captain(owner(player)), **kw), player

    def sync(self, *keys):
        """Haven i `keys` (annars alla) säger sin tid och sina händelser, och alla får läget om det ändrats."""
        for k in keys or list(self.seas):
            for _, kind, text in self.seas[k].world_up(now=True):
                assert kind == "v"
                acks, changed = self.ws.heard(k, json.loads(text))
                self.seas[k].acked(acks)
                if changed:
                    self.tell()

    def tell(self):
        for a in self.seas.values():
            a.world_state(self.ws.message())

    def war(self, w):
        """Kriget bröt ut vid världstiden w (tippat: kalendern för aldrig dit)."""
        self.ws.w = max(self.ws.w, w)
        self.ws._step(WAR, w, [])
        self.tell()

    def sea(self, key):
        return self.seas[key].room.games[0].world

    def shoot(self, key, n, t=None, sink=False, _id=[0]):
        """Ett skarpt skott ur båten på plats n, och havets skådeplats räknar det."""
        w, a = self.sea(key), self.seas[key]
        w.time = w.time if t is None else t
        _id[0] += 1
        boat = a.room.games[n].boat
        v = Torpedo(f"T8{_id[0]}", SHARP, boat.state.x, boat.state.y, 0.0, w.time)
        v.owner_id, v.done = boat.id, True
        w.contacts.append(v)
        self.step(key)

    def step(self, key, t=None):
        w = self.sea(key)
        w.time = w.time if t is None else t
        w.epoch.step(w, w.spawners[0])


def _phases(world):
    return {k: a.room.games[0].world.epoch.phase for k, a in world.seas.items()}


def _texts(world, key, n=0):
    th = world.sea(key).spawners[0]
    return [getattr(i, "text", "") or "" for i in th.assignment(world.seas[key].room.games[n].boat).queue]


# ---------------------------------------------------------------------- läget och tippningen
def test_two_captains_in_two_seas_tip_the_world_and_the_report_names_both(tmp_path):
    w = World(tmp_path, "norska", "karibien")
    w.enter("norska", 1), w.enter("karibien", 1)
    w.shoot("norska", 0, 100)
    w.sync()
    assert w.ws.phase == PEACE and set(_phases(w).values()) == {PEACE}      # ett skott aldrig
    w.shoot("karibien", 0, 50)
    w.sync()
    assert w.ws.phase == CRISIS and _phases(w) == {"norska": CRISIS, "karibien": CRISIS}
    a, b = (w.seas[k].room.games[0] for k in ("norska", "karibien"))
    assert w.ws.steps[0]["batar"] == [["norska", a.scenario.boat_name], ["karibien", b.scenario.boat_name]]
    rows = b.world.epoch.debrief(b.scenario, "patrol_end", {})["epoch"]
    assert rows[0]["boats"] == [f"{a.scenario.boat_name} i Norska havet", f"{b.scenario.boat_name} i Karibien"]
    assert rows[0]["shots"] == 2 and any("SKARPA SKOTT HAR FALLIT" in t for t in _texts(w, "karibien"))
    assert not any(a.scenario.boat_name in t for t in _texts(w, "karibien"))        # telegrammen namnger ingen


def test_three_events_from_one_captain_tip_it_and_two_do_not(tmp_path):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    for i in range(3):
        w.shoot("clyde", 0, 100 + i * (INCIDENT_GAP_S + 60))
        w.sync()
        assert w.ws.phase == (CRISIS if i == 2 else PEACE)


def test_the_same_player_in_two_seas_is_one_captain_and_two_keys_from_one_net_too(tmp_path):
    w = World(tmp_path, "clyde", "nord3")
    key, other = new_key(), new_key()
    w.enter("clyde", 1, key), w.enter("nord3", 1, key)
    w.shoot("clyde", 0, 100), w.shoot("nord3", 0, 100)
    w.sync()
    assert w.ws.phase == PEACE and len(w.ws.events) == 2
    assert w.ws.captain(owner(other), [owner(key)]) == w.ws.captain(owner(key))
    text = (tmp_path / FILE).read_text()
    assert key not in text and other not in text


def test_two_keys_that_shoot_all_day_reach_the_crisis_but_not_the_war_the_same_day(tmp_path):
    w = World(tmp_path, "norska")
    w.enter("norska", 1), w.enter("norska", 2)
    for i in range(12):
        t = 100 + i * (INCIDENT_GAP_S + 60)
        w.shoot("norska", 0, t), w.shoot("norska", 1, t)
        w.sync()
    assert w.ws.phase == CRISIS and len(w.ws.steps) == 1
    t = w.ws.steps[0]["w"] + CHAIN_S + 10
    w.shoot("norska", 0, t), w.shoot("norska", 1, t)
    w.sync()
    assert w.ws.phase == WAR and w.ws.end_w == w.ws.steps[1]["w"] + WAR_LASTS_S


def test_the_calendar_comes_with_the_sea_that_is_first_and_the_others_follow(tmp_path):
    w = World(tmp_path, "clyde", "karibien")
    w.step("karibien", 3600)
    w.sync()
    w.step("clyde", CRISIS_W + 5)
    assert _phases(w)["clyde"] == PEACE                     # ett lett hav byter aldrig själv
    w.sync()
    assert set(_phases(w).values()) == {CRISIS} and w.ws.steps[0]["w"] == CRISIS_W and w.ws.w == CRISIS_W + 5
    assert w.sea("karibien").epoch.phase_t == 3600 and not w.sea("karibien").epoch.steps[0]["boats"]
    assert any("KARANTÄN" in t for t in _texts(w, "karibien"))


def test_a_sea_that_went_up_only_calms_its_own_events(tmp_path):
    w = World(tmp_path, "clyde", "nord3")
    w.enter("clyde", 1), w.enter("nord3", 1)
    w.shoot("clyde", 0, 100), w.sync()
    ep = w.sea("clyde").epoch
    ep.calms.append({"t": 200, "boat": w.seas["clyde"].room.games[0].boat.id})
    w.sync("clyde")
    assert not w.ws.events
    w.shoot("nord3", 0, 300), w.sync()
    assert w.ws.phase == PEACE and [e["hav"] for e in w.ws.events] == ["nord3"]


def test_a_boat_without_a_captain_does_not_count(tmp_path):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.shoot("clyde", 0, 100), w.shoot("clyde", 5, 100)
    w.sync()
    assert w.ws.phase == PEACE and len(w.ws.events) == 1


# ---------------------------------------------------------------------- inget två gånger, inget försvinner
def test_an_event_saved_but_not_acknowledged_is_sent_again_and_counts_once(tmp_path):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.shoot("clyde", 0, 100)
    (_, _, text), = w.seas["clyde"].world_up(now=True)      # sparat och skickat; processen dör före kvittensen
    w.ws.heard("clyde", json.loads(text))
    again = w.open("clyde")
    (_, _, second), = again.world_up(now=True)
    assert [e["id"] for e in json.loads(second)["handelser"]] == [e["id"] for e in json.loads(text)["handelser"]]
    acks, _ = w.ws.heard("clyde", json.loads(second))
    again.acked(acks)
    assert len(w.ws.events) == 1 and acks and not json.loads(
        (again._write_summary() or again.world_up(now=True) or [(0, "v", '{"handelser": []}')])[0][2])["handelser"]
    ws2 = WorldState(tmp_path, WORLD_AREAS)                 # lobbyn startar om: samma läge ur filen
    ws2.heard("clyde", json.loads(second))
    assert len(ws2.events) == 1 and ws2.message() == w.ws.message()


def test_nothing_is_sent_when_it_cannot_be_saved_and_nothing_acknowledged_when_the_lobby_cannot(tmp_path, monkeypatch):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.shoot("clyde", 0, 100)
    a = w.seas["clyde"]
    with monkeypatch.context() as m:
        m.setattr(a, "save", lambda: (_ for _ in ()).throw(OSError("fullt")))
        assert a.world_up(now=True) == [] == a.world_up(now=True)
    (_, _, text), = a.world_up(now=True)
    with monkeypatch.context() as m:
        m.setattr(w.ws, "save", lambda: (_ for _ in ()).throw(OSError("fullt")))
        acks, _ = w.ws.heard("clyde", json.loads(text))
    assert acks == [] and len(json.loads(text)["handelser"]) == 1


def test_an_event_that_grows_is_the_same_event(tmp_path):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.shoot("clyde", 0, 100), w.sync()
    w.shoot("clyde", 0, 200), w.sync()
    assert len(w.ws.events) == 1 and w.ws.events[0]["skott"] == 2


def test_the_same_order_twice_changes_nothing_and_leaves_no_line_in_the_journal(tmp_path):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.step("clyde", CRISIS_W), w.sync()
    a = w.seas["clyde"]
    rows = [r for r in a.room.journal if r[3] == "varlden"]
    assert rows and rows[-1][4]["lage"] == CRISIS

    def sea():
        s = a.to_state()
        return json.dumps([s["sea"], s["room"]], sort_keys=True, default=str) if "room" in s else json.dumps(s["sea"], sort_keys=True)
    before, n = sea(), len(a.room.journal)
    a.world_state(w.ws.message())
    a.world_state({**w.ws.message(), "rev": w.ws.rev - 1, "lage": WAR})
    assert sea() == before and len(a.room.journal) == n


def test_the_file_gone_or_broken_the_world_goes_on_from_the_seas(tmp_path):
    w = World(tmp_path, "clyde", "karibien")
    w.enter("clyde", 1), w.enter("karibien", 1)
    w.shoot("clyde", 0, 7000), w.shoot("karibien", 0, 100), w.sync()
    number, steps, end = w.ws.number, w.ws.steps, w.ws.end_w
    captains = set(w.ws.captains.values())
    for k in ("clyde", "karibien"):
        w.close(k)
    for broken in (False, True):
        (tmp_path / FILE).unlink()
        if broken:
            (tmp_path / FILE).write_text('{"version": 1, "nummer"')
        ws = WorldState(tmp_path, WORLD_AREAS)
        assert (ws.number, ws.phase, ws.steps, ws.end_w, ws.w) == (number, CRISIS, steps, end, 7000)
        assert ws.captain("ny") not in captains
    assert list(tmp_path.glob(FILE + ".olasbar-*"))
    w.ws = ws
    a = w.open("clyde")
    assert a.epoch == number and a.room.games[0].world.epoch.phase == CRISIS


# ---------------------------------------------------------------------- första gången
def test_the_seas_from_before_are_copied_and_their_captains_are_told_why(tmp_path):
    a, key = Area("clyde", area_path(tmp_path, "clyde"), 3, now=0.0), new_key()      # utan lobby: som före V1
    a.enter(1, key)
    a.leave(1)
    a.epoch = 4
    a.save()
    old = area_path(tmp_path, "clyde").read_bytes()
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == 5 and ws.phase == PEACE and ws.why(owner(key)) == "driftsattning"
    assert (tmp_path / BEFORE / "omraden" / area_path(tmp_path, "clyde").name).read_bytes() == old
    assert (tmp_path / FILE).stat().st_mode & 0o777 == 0o600
    b = Area("clyde", area_path(tmp_path, "clyde"), 3, now=0.0, world=ws.message())
    assert b.epoch == 5 and b.room.games[0].world.epoch.led and b.store.epochs() == [4]
    b.save()
    assert (tmp_path / BEFORE / "omraden" / area_path(tmp_path, "clyde").name).read_bytes() == old
    ws.told(owner(key))
    assert WorldState(tmp_path, WORLD_AREAS).why(owner(key)) is None


def test_an_empty_server_starts_the_first_world_without_a_copy(tmp_path):
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == 1 and ws.last is None and not (tmp_path / BEFORE).exists()
    assert ws.status() == {"nummer": 1, "datum": "21 oktober", "lage": PEACE, "skede": PEACE, "slut_nara": False, "forra": None}
    ws.phase = AGREEMENT                        # en sida öppnad före E3 kraschar på "avtal"
    assert (ws.status()["lage"], ws.status()["skede"]) == (CRISIS, AGREEMENT)
    ws.phase = PEACE


def test_the_worlds_dates():
    assert [date_words(w) for w in (0, 5 * 3600 - 1, 5 * 3600, WAR_W, END_W)] == [
        "21 oktober", "21 oktober", "22 oktober", "28 oktober", "4 november"]


def test_a_raised_code_epoch_starts_a_new_world_for_everyone(tmp_path, monkeypatch):
    w = World(tmp_path, "clyde")
    _, key = w.enter("clyde", 1)
    w.seas["clyde"].leave(1)
    w.close("clyde")
    monkeypatch.setattr("server.varldslaget.EPOCH", sim_state.EPOCH + 1)
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == w.ws.number + 1 and ws.why(owner(key)) == "driftsattning" and ws.last["skal"] == "driftsattning"


# ---------------------------------------------------------------------- nyheterna från andra hav
def test_the_news_from_another_sea_is_a_telegram_now_and_then_and_never_a_name(tmp_path):
    w = World(tmp_path, "norska", "clyde")
    w.enter("norska", 1), w.enter("clyde", 1)
    boat = w.seas["norska"].room.games[0].scenario.boat_name
    w.shoot("norska", 0, 100), w.sync()
    th = w.sea("clyde").spawners[0]
    news = [t for t in _texts(w, "clyde") if "NORSKA HAVET" in t]
    assert len(news) == 1 and "SKARPA SKOTT HAR FALLIT I NORSKA HAVET" in news[0] and boat not in news[0]
    assert not any("NORSKA HAVET" in t for t in _texts(w, "norska"))        # där vet de det
    w.shoot("norska", 0, 100 + 2 * INCIDENT_GAP_S), w.sync()
    assert th.news_held == "norska"                                          # för tätt: väntar
    w.sea("clyde").time = ELSEWHERE_GAP_S[False] + 200
    th._tell_elsewhere(w.sea("clyde"))
    assert th.news_held is None and len([t for t in _texts(w, "clyde") if "NORSKA HAVET" in t]) == 1    # det nyaste
    assert sum(isinstance(i, ElsewhereNews) for i in th.assignment(w.seas["clyde"].room.games[0].boat).queue) == 1


def test_events_in_other_seas_never_make_the_patrols_ping_or_more():
    for floor in (0.0, 1.0):
        r, base = Readiness(floor=floor), Readiness(floor=floor)
        for t in range(0, 24 * 3600, 3 * 3600):
            r.hear(t)
            assert max(r.at(x) for x in range(t, t + 3 * 3600, 600)) <= FAR_CAP < NOTICE_AT[0]
            assert all(int(r.at(x) / 1.5) == int(base.at(x) / 1.5) == 0 for x in range(t, t + 3 * 3600, 600))
        assert (r.level, r.t) == (base.level, base.t)       # lugnet i det egna havet räknas som förut
    r = Readiness()
    r.hear(0)
    for x in (r, base := Readiness()):
        x.rise(100, "skott")
    assert r.level == base.level                            # och lyfter inte det egna


# ---------------------------------------------------------------------- slutet
def test_a_day_before_the_end_all_boats_are_called_home_whatever_their_own_clock(tmp_path):
    w = World(tmp_path, "clyde", "karibien")
    w.enter("clyde", 1), w.enter("karibien", 1)
    w.step("karibien", 40 * 3600), w.sync()
    w.step("clyde", AGREEMENT_W + 60), w.sync()
    assert w.ws.ending and w.ws.status()["slut_nara"]
    c, th = w.sea("karibien"), w.sea("karibien").spawners[0]
    a = th.assignment(w.seas["karibien"].room.games[0].boat)
    for _ in range(3):
        th._staff(c)
    assert a.queue.count("recall") == 1 and a.recall_queued and a.transfer is None


def test_the_world_ends_and_the_closed_seas_start_over(tmp_path):
    """Båten ligger i stängda Clyde när världen slutar i Norska havet: kaptenen går in i Karibien och får veta varför."""
    w = World(tmp_path, "clyde", "norska")
    _, key = w.enter("clyde", 1)
    w.seas["clyde"].leave(1)
    w.close("clyde")
    _, other = w.enter("norska", 1)
    number = w.ws.number
    w.step("norska", OVER_W), w.sync()
    assert w.ws.number == number + 1 and w.ws.phase == PEACE and w.ws.w == 0
    assert w.ws.last == {"epok": number, "skal": "avtal", "datum": "29 oktober"}
    assert w.ws.why(owner(key)) == "avtal"

    async def nothing(*_):
        pass
    areas = Areas(tmp_path, nothing, world=w.ws)
    assert asyncio.run(areas.boat_of("clyde", owner(key))) is None and areas.place_free("clyde") and areas.has_room("clyde")
    r = next(r for r in areas.status()["omraden"] if r["nyckel"] == "clyde")
    assert r["ny"] and r["epok"] == number + 1 and "datum" not in r         # världens datum gäller (V2)
    assert areas.status()["varlden"]["datum"] == "21 oktober"
    assert areas.status()["varlden"]["forra"]["skal"] == "avtal"
    # han som är inne i Norska havet ser slutet; en ny kapten får vänta, och sedan börjar havet om
    sea = w.seas["norska"]
    assert sea.next_world is not None and sea.epoch == number
    (_, kind, why), = sea.enter(2, new_key())
    assert kind == "e" and why == OLD_WORLD.format(n=int((OLD_WORLD_S + RESTART_AFTER_S) / 60))
    sea.room.games[0].world._check_outcome()
    sea._ending()
    sea.ended_t = time.time() - RESTART_AFTER_S
    sea._ending()
    assert sea.epoch == number + 1 and not sea.conns and sea.last["skal"] == "avtal" and sea.next_world is None
    assert sea.room.games[0].world.epoch.led and sea.room.games[0].world.epoch.phase == PEACE


def test_captains_in_the_old_world_play_on_for_at_most_an_hour(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.enter("clyde", 1), w.enter("norska", 1)
    w.step("clyde", 3 * 86400)
    w.step("norska", OVER_W), w.sync("norska")
    a, number = w.seas["clyde"], w.ws.number
    a._ending()
    assert a.room.games[0].world.outcome is None and a.epoch == number - 1     # han spelar klart
    w.shoot("clyde", 0, 3 * 86400 + 10)
    assert a.world_up(now=True) == [] and w.ws.w == 0                           # och rör inte den nya världen
    a.over_t = time.time() - OLD_WORLD_S
    a._ending()
    assert a.room.games[0].world.outcome["outcome"] == "epoch_over"
    a.ended_t = time.time() - RESTART_AFTER_S
    a._ending()
    assert a.epoch == number


def test_a_sea_nobody_is_in_starts_over_at_once(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.step("norska", OVER_W), w.sync("norska")
    assert w.seas["clyde"].epoch == w.seas["norska"].epoch == w.ws.number == 2


def test_all_boats_over_does_not_end_the_shared_world(tmp_path):
    w = World(tmp_path, "clyde")
    a = w.seas["clyde"]
    for g in a.room.games:
        w.sea("clyde").end("patrol_end", boat=g.boat.id)
    assert not a._sea_over()
    a.save()
    assert w.open("clyde").epoch == w.ws.number


def test_a_restored_copy_gets_the_world_as_it_is(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.close("clyde")
    copy = tmp_path / "kopia"
    shutil.copy(area_path(tmp_path, "clyde"), copy)
    w.step("norska", CRISIS_W), w.sync()
    shutil.copy(copy, area_path(tmp_path, "clyde"))
    assert w.open("clyde").room.games[0].world.epoch.phase == CRISIS


@pytest.mark.parametrize("file", ["hel", "borta", "gammal"])
def test_a_crisis_that_began_at_nineteen_goes_on_and_is_told_once(tmp_path, monkeypatch, file):
    """Krisen kom 19.00 UTC före 2026-12-24 och kommer 23.00 nu (KT1): en värld som redan är i kris när servern uppdateras går
    aldrig tillbaka till fred, och telegrammet kommer inte en gång till 23.00. Också när lobbyns fil är borta eller efter."""
    old = 86400
    with monkeypatch.context() as m:
        m.setattr("sim.epok.CRISIS_W", old), m.setattr("server.varldslaget.CRISIS_W", old)
        w = World(tmp_path, "clyde", "norska")
        keys = {k: w.enter(k, 1)[1] for k in ("clyde", "norska")}
        w.step("clyde", old + 7200), w.sync()
        assert w.ws.phase == CRISIS and w.ws.w < CRISIS_W
        for k in keys:
            w.close(k)
        w.ws.save()
    path = tmp_path / FILE
    if file == "borta":
        path.unlink()
    elif file == "gammal":                          # sparningen då krisen kom gick förlorad
        raw = json.loads(path.read_text())
        path.write_text(json.dumps({**raw, "lage": PEACE, "steg": [], "w": old - 60}))
    w = World(tmp_path, "clyde", "norska")
    assert w.ws.phase == CRISIS and set(_phases(w).values()) == {CRISIS} and [s["w"] for s in w.ws.steps] == [old]
    for k, key in keys.items():
        w.enter(k, 1, key)
    for at in (CRISIS_W - 60, CRISIS_W + 60):
        for k in keys:
            w.step(k, at), w.sync()
            assert sum("HAR UTLYST KARANTÄN" in t for t in _texts(w, k)) == 1
    assert w.ws.phase == CRISIS and len(w.ws.steps) == 1


# ---------------------------------------------------------------------- filen, uppspelningen och processen
def test_an_area_file_from_before_and_one_with_a_wrong_form(tmp_path):
    state = json.loads(json.dumps(World(tmp_path, "clyde").seas["clyde"].to_state()))
    with pytest.raises(ValueError, match="handelser"):
        migrate({**state, "handelser": {"rader": [{"id": 3}], "raknade": [0, 0]}})
    del state["handelser"]
    state["version"] = 8
    assert migrate(state)["handelser"] == {"rader": [], "raknade": [0, 0]}


def test_a_led_epoch_is_saved(tmp_path):
    ep = World(tmp_path, "karibien").sea("karibien").epoch
    assert ep.led and ep == Epoch.begin("karibien", led=True) and ep.adef.start_clock != AREAS["karibien"].start_clock


@pytest.mark.slow
def test_the_first_line_and_the_captain_in_the_same_write(tmp_path):
    """`varlden` och `enter` i samma skrivning till en riktig process: ingen av dem försvinner."""
    ws = WorldState(tmp_path, WORLD_AREAS)
    ws.w = CRISIS_W
    ws._advance()
    p = _AreaProc(area_path(tmp_path, "karibien"))
    try:
        rows = [ws.message(), {"op": "enter", "c": 1, "player": new_key(), "kapten": "K7"}]
        p.proc.stdin.write("".join(json.dumps(r) + "\n" for r in rows).encode())
        p.proc.stdin.flush()
        f = p.until(lambda f: f[0] == 1)
        assert f[1] == "o" and json.loads(f[2])["hello"]["epoch"] == ws.number
        v = json.loads(p.until(lambda f: f[1] == "v")[2])
        assert v["nummer"] == ws.number and v["handelser"] == []
        p.send({"op": "close"})
        p.until(lambda f: f[1] == "x")
        p.proc.wait(15)
    finally:
        if p.proc.poll() is None:
            p.proc.kill()
    s = json.loads(next(tmp_path.glob("omraden/karibien*lage.json")).read_text())
    assert s["varld"]["lage"] == CRISIS and s["epoch"] == ws.number


def test_the_replay_changes_the_phase_at_the_same_time(tmp_path):
    w = World(tmp_path, "clyde")
    a = w.seas["clyde"]
    w.sea("clyde").time = 0
    w.ws.w = CRISIS_W
    w.ws._advance()
    w.tell()
    rows = [r for r in a.room.journal if r[3] == "varlden"]
    twin = Area("clyde", tmp_path / "tvilling.json.gz", 3, now=0.0, world={**w.ws.message(), "w": 0, "lage": PEACE, "steg": [], "nyheter": []})
    assert twin.room.world_state(rows[-1][4]) and twin.room.games[0].world.epoch == a.room.games[0].world.epoch
    assert not twin.room.world_state(rows[-1][4])


def test_a_sea_that_could_not_be_read_tells_its_captains(tmp_path):
    """Går världen vidare men en ny kod inte kan läsa ett hav vet bara området att det börjat om: kaptenen får veta det där."""
    ws = WorldState(tmp_path, WORLD_AREAS)
    path = area_path(tmp_path, "clyde")
    a = Area("clyde", path, seed=3, now=0.0, world=ws.message())
    key = new_key()
    a.enter(1, key)
    a.leave(1)
    a.save()
    for f in (path, *(path.parent / "kopior").glob("*")):
        f.write_bytes(gzip.compress(gzip.decompress(f.read_bytes()).replace(b"sim.ownship:OwnShip", b"sim.ownship:Borta")))
    b = Area("clyde", path, seed=4, now=0.0, world=ws.message())
    assert b.epoch == ws.number and b.why == "driftsattning"
    frames = b.enter(1, key)
    assert any('"epoch_end": "driftsattning"' in text for _, _, text in frames)


# ---------------------------------------------------------------------- granskningen 2026-12-23
def test_open_seas_hear_that_the_end_is_near_also_step_by_step_through_the_war(tmp_path):
    """Kriget har redan börjat, och världen går över gränsen en halvtimme i taget: haven får ändå veta det (`ending_told`)."""
    w = World(tmp_path, "clyde", "karibien")
    w.enter("clyde", 1), w.enter("karibien", 1)
    w.war(WAR_W)
    w.step("clyde", END_W - ENDING_S - 2 * 3600), w.sync()
    assert w.ws.phase == WAR and not w.ws.ending
    th = w.sea("karibien").spawners[0]
    for i in range(1, 7):
        w.step("clyde", END_W - ENDING_S - 2 * 3600 + i * 1800), w.sync("clyde")
        assert th.world_ending == w.ws.ending
    assert th.world_ending
    rev = w.ws.rev
    w.step("clyde", END_W - 20 * 3600), w.sync("clyde")
    assert w.ws.rev == rev                                          # sagt en gång


def test_a_stopped_sea_that_passed_the_limit_makes_it_known_when_it_is_read(tmp_path):
    w = World(tmp_path, "clyde")
    w.step("clyde", AGREEMENT_W - 60), w.sync()
    w.step("clyde", AGREEMENT_W + 60)
    w.close("clyde")
    rev = w.ws.rev
    w.ws.read_sea("clyde", w.ws._store("clyde").read_summary())
    assert w.ws.ending and w.ws.phase == AGREEMENT and w.ws.rev > rev
    rev = w.ws.rev
    w.ws.save()
    again = WorldState(tmp_path, WORLD_AREAS)
    assert again.rev == rev and again.ending_told


def test_an_event_sent_again_after_a_failed_save_is_acknowledged_when_it_is_in_the_file(tmp_path, monkeypatch):
    w = World(tmp_path, "clyde")
    w.enter("clyde", 1)
    w.shoot("clyde", 0, 100)
    (_, _, text), = w.seas["clyde"].world_up(now=True)
    msg, (e,) = json.loads(text), json.loads(text)["handelser"]
    w.ws.save()
    with monkeypatch.context() as m:
        m.setattr(w.ws, "save", lambda: (_ for _ in ()).throw(OSError("fullt")))
        assert w.ws.heard("clyde", msg)[0] == [] == w.ws.heard("clyde", msg)[0]
    assert e["id"] not in (tmp_path / FILE).read_text()
    acks, _ = w.ws.heard("clyde", msg)
    assert acks == [[e["id"], e["rev"]]] and e["id"] in (tmp_path / FILE).read_text() and len(w.ws.events) == 1


def test_a_captain_told_about_an_older_world_is_not_told_again_when_the_next_one_ends(tmp_path):
    """Clyde öppnas aldrig efter att värld 1 slutat: dess läge ligger kvar när värld 2 slutar."""
    w = World(tmp_path, "clyde", "norska")
    _, key = w.enter("clyde", 1)
    w.seas["clyde"].leave(1)
    w.close("clyde")
    w.step("norska", OVER_W), w.sync("norska")
    assert w.ws.why(owner(key)) == "avtal"
    w.ws.told(owner(key))
    w.step("norska", OVER_W + 60), w.sync("norska")
    assert w.ws.number == 3 and w.ws.why(owner(key)) is None


def test_a_sea_put_back_from_a_copy_no_longer_leads(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.enter("clyde", 1), w.enter("norska", 1)
    w.sync()
    w.seas["clyde"].save()
    copy = tmp_path / "omraden" / "kopior"
    copy.mkdir(exist_ok=True)
    w.step("clyde", 20 * 3600), w.sync()
    assert w.ws.pace("clyde") is not None
    w.close("clyde")
    store = w.ws._store("clyde")
    name = store.backups()[-1].name

    async def nothing(*_):
        pass
    asyncio.run(Areas(tmp_path, nothing, world=w.ws).restart("clyde", name))
    assert w.ws.pace("clyde") is None and w.ws.w == 20 * 3600       # världens datum går aldrig bakåt
    w.step("norska", 600), w.sync("norska")
    w.ws.heard("norska", {"nummer": w.ws.number, "w": 300})
    assert w.ws.seas["norska"] == 300 and w.ws.w == 20 * 3600


def test_the_sea_that_played_on_is_built_on_the_new_worlds_day_then(tmp_path):
    w = World(tmp_path, "clyde", "norska")
    w.enter("clyde", 1), w.enter("norska", 1)
    w.step("norska", OVER_W), w.sync("norska")
    a = w.seas["clyde"]
    assert a.next_world["w"] == 0
    w.ws.w = 5 * 3600                                               # en timme i 10× medan de här spelar klart
    a.world_state(w.ws.message())
    a.conns.clear()
    a._restart()
    assert a.epoch == w.ws.number and a._world_t() == 5 * 3600


def test_the_lobby_tells_the_day_to_a_sea_in_the_old_world(tmp_path):
    ws = WorldState(tmp_path, WORLD_AREAS)

    class Sea:
        staff = 0

        def __init__(self, old):
            self.old_world, self.told, self.done, self.aboard, self.conns = old, 0, asyncio.Event(), {1}, {1}

        def tell(self):
            self.told += 1

        def tell_pace(self):
            pass

    async def nothing(*_):
        pass
    areas = Areas(tmp_path, nothing, world=ws)
    areas.open = {"clyde": (old := Sea(True)), "norska": (new := Sea(False))}
    areas._heard("norska", {"nummer": ws.number, "w": 600})
    assert old.told == 1 and new.told == 0
    assert next(r for r in areas.status()["omraden"] if r["nyckel"] == "clyde")["gammal_varld"]
    assert "gammal_varld" not in next(r for r in areas.status()["omraden"] if r["nyckel"] == "norska")


def _sailing(world, key="clyde", to="norska"):
    """En båt som lämnat havet utan att lobbyn kvitterat den: överfarten står bara i havets fil."""
    a = world.seas[key]
    _, player = world.enter(key, 1)
    g = a.room.games[a.owners.index(owner(player))]
    from sim.overfart import DEEP, resolve
    from sim.stations.passage import PassageStation
    assert g.station(PassageStation) is not None
    g.world.end("transferred", boat=g.boat.id, trip=resolve(key, to, DEEP, False, random.Random(1)))
    g.tick()
    assert [k for _, k, _ in a._departures()] == ["f"] and a.posts
    return player


@pytest.mark.parametrize("old_summary", [False, True])
def test_a_boat_on_its_way_out_of_a_sea_from_the_old_world_is_still_the_captains_only_boat(tmp_path, old_summary):
    w = World(tmp_path, "clyde", "norska")
    crossings = w.ws.crossings = Crossings(tmp_path)
    player = _sailing(w)
    w.close("clyde")
    a = w.ws._store("clyde")
    a.write_summary({**a.read_summary(), "pa_vag": w.ws._store("clyde").posts()})
    if old_summary:                                                 # ett läge från före fältet: ur filen
        a.write_summary({k: v for k, v in a.read_summary().items() if k != "pa_vag"})
    w.step("norska", OVER_W), w.sync("norska")
    (post,) = crossings.of(owner(player))
    assert post["bag"]["to"] == "norska" and w.ws.why(owner(player)) is None
    again = w.open("clyde")                                         # havet skickar den själv sedan: samma nummer
    assert list(again.posts) == [post["id"]] and crossings.add(again.posts[post["id"]]) and len(crossings.posts) == 1


def test_an_empty_or_half_copy_does_not_stop_the_whole_one(tmp_path):
    a = Area("clyde", area_path(tmp_path, "clyde"), 3, now=0.0)
    a.save()
    (tmp_path / BEFORE).mkdir()
    (tmp_path / BEFORE / "overfarter.json").write_text("{}")
    WorldState(tmp_path, WORLD_AREAS)
    assert (tmp_path / BEFORE / "omraden" / area_path(tmp_path, "clyde").name).exists()
    assert (next(tmp_path.glob(BEFORE + ".ofullstandig-*")) / "overfarter.json").exists()


def test_the_captains_in_unopened_seas_are_told_also_when_the_lobbys_file_is_gone(tmp_path):
    w = World(tmp_path, "clyde", "norska", "karibien")
    _, gone = w.enter("clyde", 1)
    _, both = w.enter("karibien", 1)
    for k in ("clyde", "karibien"):
        w.seas[k].leave(1)
        w.close(k)
    w.step("norska", OVER_W), w.sync("norska")
    w.enter("norska", 2, both)                                      # han har redan en båt i den nya världen
    w.sync()
    w.close("norska")
    (tmp_path / FILE).unlink()
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == 2 and ws.last["skal"] == "avtal" and ws.last["epok"] == 1
    assert ws.why(owner(gone)) == "avtal" and ws.why(owner(both)) is None


def test_the_world_that_ends_while_it_is_recovered_is_the_last_one(tmp_path):
    w = World(tmp_path, "norska")
    w.step("norska", OVER_W), w.sync()
    w.close("norska")
    w.open("norska")
    _, key = w.enter("norska", 1)
    w.seas["norska"].leave(1)
    w.step("norska", OVER_W + 60)                                    # lobbyn hann aldrig höra det
    w.close("norska")
    (tmp_path / FILE).unlink(missing_ok=True)
    ws = WorldState(tmp_path, WORLD_AREAS)
    assert ws.number == 3 and ws.last == {"epok": 2, "skal": "avtal", "datum": "29 oktober"}
    assert ws.why(owner(key)) == "avtal"


@pytest.mark.parametrize("old", [True, False])
def test_a_boat_that_came_in_while_the_world_ended_goes_with_it(tmp_path, monkeypatch, old):
    from server.app import Server
    srv, h = Server(data=tmp_path), owner(new_key())
    srv.world.last = {"epok": 1, "skal": "avtal", "datum": "29 oktober"}
    srv.world.former = {} if old else {h: "avtal"}
    srv.crossings.posts["x1"] = {"id": "x1", "owner": h, "bag": {"to": "clyde", "name": "B-4"}, "left": 0, "due": 0}
    monkeypatch.setattr(srv.areas, "in_old_world", lambda key: old and key == "clyde")
    srv._arrived("x1")
    assert srv.world.why(h) == ("avtal" if old else None) and "x1" not in srv.crossings.posts
    assert srv._world_number("clyde") == srv.world.number - old and srv._world_number("kola") is None
