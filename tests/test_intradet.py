"""Staben väljer havet (IN1, `server/intradet.py`, `docs/uppdrag/intradet.md`): ett test per regel, inträdet genom lobbyn,
två om den sista platsen, och skälet i ordern."""
import asyncio
import contextlib
import json
import os
import signal
import threading
import time

import pytest
from test_omraden import KEY, ORIGIN, lobby  # noqa: F401  (fixturen)
from websockets.sync.client import connect as ws_connect

from server import granser, omrade
from server import lobby as server_lobby
from server.app import ALL_FULL
from server.intradet import COMPANY_MAX, STAFF, TAKES, TASKS, choose, closed, offer, pick, ranked, taken_last
from server.omrade import AREA_FULL, BOATS, NO_ANSWER, WORLD_AREAS, Area, area_path
from server.spelare import new_key, owner

NOW = 1_000_000.0


def _row(sea: str, captains: int = 0, **more) -> dict:
    return {"nyckel": sea, "kaptener": captains, "platser": BOATS, "ledig": captains < BOATS, "borjar_om": None, **more}


def _rows(**captains) -> list[dict]:
    return [_row(k, captains.get(k, 0)) for k in WORLD_AREAS]


def _seas(rows, phase="fred", new=False) -> list[str]:
    return [o["hav"] for o in ranked(rows, phase, new, NOW)]


# ---------------------------------------------------------------------- reglerna
def test_a_sea_that_takes_no_new_boat_is_never_chosen():
    """Regel 1: fullt, frånvarande på alla platser, håller på att sluta, spelar klart en gammal värld."""
    bad = {"karibien": _row("karibien", BOATS), "clyde": _row("clyde", 2, plats_kl=NOW + 60, ledig=False),
           "nord3": _row("nord3", 1, borjar_om="havet"), "norska": _row("norska", 2, gammal_varld=True)}
    assert all(closed(r, NOW) for r in bad.values()) and _seas(list(bad.values())) == []
    for sea in WORLD_AREAS:
        assert _seas([_row(sea) if k == sea else r for k, r in bad.items()]) == [sea]
    # slut men tomt: det börjar om när nästa går in, också om den förra världens platser var tagna
    for why in ("havet", "driftsattning"):
        assert closed(_row("clyde", 0, borjar_om=why, ledig=False, plats_kl=NOW + 60), NOW) is None
    assert closed(_row("clyde", 2, plats_kl=NOW - 1, ledig=False), NOW) is None        # platsen har blivit ledig


def test_a_sea_closed_to_the_player_is_never_chosen():
    order = ranked(_rows(clyde=2), "fred", False, NOW)
    assert choose(order)["hav"] == "clyde" and choose(order, shut={"clyde"})["hav"] == "norska"
    assert choose(order, shut=set(WORLD_AREAS)) is None and choose([]) is None


def test_a_new_captain_begins_in_the_caribbean_and_never_under_the_ice():
    """Regel 2, vad de andra reglerna än säger."""
    order = ranked(_rows(norska=2, karibien=7), "fred", True, NOW)
    assert [o["hav"] for o in order] == ["karibien", "norska", "clyde"]
    assert choose(order)["hav"] == "karibien" and choose(order, shut={"karibien"})["hav"] == "norska"
    full = _rows(karibien=BOATS, nord3=3)
    assert set(_seas(full, new=True)) == {"norska", "clyde"}
    assert _seas(_rows(karibien=BOATS, clyde=1), new=True)[0] == "clyde"
    assert _seas(_rows(karibien=BOATS, clyde=BOATS, norska=BOATS), new=True) == []


def test_nobody_takes_an_absent_captains_place_while_another_sea_has_a_free_one():
    """Regel 2 och 3: inte heller en ny kapten i Karibien, och inte för att menyn hann föreslå havet."""
    rows = [_row("karibien", 2, ledig=False), _row("clyde"), _row("nord3"), _row("norska")]
    assert _seas(rows, new=True) == ["norska", "clyde", "karibien"]
    order = ranked(rows, "fred", True, NOW)
    assert pick(order, "karibien")["hav"] == "norska" and pick(order, "clyde")["hav"] == "clyde"
    assert pick(order, "karibien", shut={"norska", "clyde"})["hav"] == "karibien"
    assert pick(order, "karibien", shut=set(WORLD_AREAS)) is None and pick(order, ["x"])["hav"] == "norska"
    assert _seas([r | {"ledig": False} for r in rows], new=True)[0] == "norska"        # ingen ledig alls: som vanligt
    # läget sade att det fanns en ledig, havet självt att det inte gjorde det
    free = ranked(_rows(), "fred", True, NOW)
    assert [o["hav"] for o in taken_last(free, {"karibien"})] == ["norska", "clyde", "karibien"]
    assert taken_last(free, {"karibien"})[-1]["grupp"] == TAKES and taken_last(free, ()) == free


def test_the_sea_itself_refuses_when_the_staff_promised_a_free_place(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=5, now=0.0)
    keys = [new_key() for _ in range(BOATS)]
    for c, k in enumerate(keys):
        a.enter(c, k)
    for c in range(BOATS):
        a.leave(c)
        a.seen[c] = time.time() - 30 * 3600
        a.room.rest(c)
    staff = {"skal": "x", "ledig": True}
    assert a.enter(50, new_key(), staff=staff)[-1] == (50, "e", AREA_FULL) and not a.taken
    assert not _hello(a.enter(51, keys[0], staff=staff))["new_boat"]                    # hans egen båt får han
    assert _hello(a.enter(52, new_key(), staff=staff | {"ledig": False}))["new_boat"] and len(a.taken) == 1


def test_company_but_not_a_crowd():
    """Regel 3: ett till tre kaptener, sedan ett tomt hav, sedan ett trångt; en frånvarandes plats tas sist."""
    assert _seas(_rows(clyde=1))[0] == "clyde"
    assert _seas(_rows(clyde=COMPANY_MAX))[0] == "clyde"
    crowd = _rows(karibien=COMPANY_MAX + 1, clyde=1)
    assert _seas(crowd)[0] == "clyde" and _seas(crowd)[-1] == "karibien"
    crowd[1]["ledig"] = False
    assert _seas(crowd)[-1] == "clyde"


def test_not_the_same_sea_as_last_time_when_two_are_as_good():
    """Regel 4: bara bland de lika bra."""
    order = ranked(_rows(karibien=1, norska=3), "krig", False, NOW)
    assert choose(order)["hav"] == "karibien" and choose(order, "karibien")["hav"] == "norska"
    assert choose(ranked(_rows(karibien=1), "krig", False, NOW), "karibien")["hav"] == "karibien"


def test_otherwise_where_the_staff_has_most_to_give():
    """Regel 5, efter världens läge. Tabellen följer uppläggen."""
    assert _seas(_rows()) == ["norska", "karibien", "clyde", "nord3"]
    assert _seas(_rows(), "krig") == ["karibien", "norska", "clyde", "nord3"]
    from sim.scenario.varldsupplagg import SETUPS
    assert set(TASKS) == set(WORLD_AREAS)
    for sea, (peace, _, war) in TASKS.items():
        mine = [s for s in SETUPS.values() if sea in s.areas and s.kind in ("anfall", "spaning", "foto")]
        assert peace >= sum(1 for s in mine if not s.war) and war >= len(mine), sea


def test_the_reason_says_only_what_the_menu_shows():
    by = {o["hav"]: o["skal"] for o in ranked(_rows(karibien=2, clyde=1), "fred", False, NOW)}
    assert by["karibien"] == "Staben behöver er i Karibien. Två kaptener är där."
    assert by["clyde"].endswith("En kapten är där.") and by["norska"].endswith("Ingen kapten är där nu.")
    status = {"omraden": [_row("karibien", 2, batar=[{"namn": "B-59"}])], "kaptener": 2, "max": 12}
    assert "B-59" not in json.dumps(offer(status)) and offer(status)["ny"]
    assert offer(status | {"kaptener": 12}) == {"ny": [], "van": []}


# ---------------------------------------------------------------------- ordern
def _hello(out) -> dict:
    return json.loads(next(t for _, k, t in out if k == "o" and "hello" in t))["hello"]


def test_the_order_says_why_and_a_saved_sea_keeps_it(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=5, now=0.0)
    why = "Staben behöver er i Karibien. Två kaptener är där."
    h = _hello(a.enter(1, KEY, staff={"skal": why, "bytt": "Norska havet hann bli fullt."}))
    assert "VARFÖR HIT:\nSTABEN BEHÖVER ER I KARIBIEN. TVÅ KAPTENER" in h["secret_order"] and h["bytt"].startswith("Norska havet")
    assert h["secret_order"].rstrip().endswith("SLUT") and h["secret_order"].count("SLUT\n") == 1
    assert [r[4] for r in a.room.journal if r[3] == "staben"] == [why]
    other = _hello(a.enter(2, new_key()))                                   # valt själv: inget skäl
    assert "VARFÖR HIT" not in other["secret_order"] and "bytt" not in other
    a.save()
    b = Area("karibien", area_path(tmp_path, "karibien"), seed=9, now=0.0)
    again = _hello(b.enter(1, KEY, staff={"skal": "Något annat."}))         # hans båt sedan förut: ordern står kvar
    assert again["secret_order"] == h["secret_order"] and not again["new_boat"]


# ---------------------------------------------------------------------- genom lobbyn
@pytest.fixture
def _many(monkeypatch):
    for name in ("BOATS_PER_ADDRESS", "KEYS_PER_NET", "NEW_KEYS_PER_HOUR", "CONNECTIONS_PER_MIN"):
        monkeypatch.setattr(granser, name, 1000)
    monkeypatch.setattr(server_lobby, "MAX_CONNECTIONS_PER_IP", 1000)


def _in(stack, addr, key, area=STAFF, **more) -> dict:
    ws = stack.enter_context(ws_connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5, max_size=None))
    ws.send(json.dumps({"op": "enter", "area": area, "player": key, **more}))
    return json.loads(ws.recv(timeout=60))


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_sends_the_player_and_finds_his_boat_again(lobby):  # noqa: F811
    addr, srv, _ = lobby
    key = new_key()
    with contextlib.ExitStack() as st:
        h = _in(st, addr, key, ny=True, senast=None, forslag="karibien")["hello"]
        assert h["area"] == "karibien" and h["new_boat"] and "bytt" not in h and "I KARIBIEN BÖRJAR NYA" in h["secret_order"]
    for _ in range(100):
        if not srv.areas.open:
            break
        time.sleep(0.1)
    with contextlib.ExitStack() as st:                                       # en båt per spelare: tillbaka till den, inte till förslaget
        h2 = _in(st, addr, key, ny=False, senast="clyde", forslag="norska")["hello"]
        assert (h2["area"], h2["name"], h2["new_boat"]) == ("karibien", h["name"], False)
        for bad in ({"forslag": 7, "senast": ["x"], "ny": "ja"}, {"forslag": "kola"}, {"forslag": "bjorno"}):
            other = _in(st, addr, new_key(), **bad)["hello"]                 # skräp ur klienten: staben väljer ändå
            assert other["area"] in WORLD_AREAS and "bytt" not in other


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
@pytest.mark.parametrize("stale", [False, True])
def test_two_for_the_last_place_get_a_sea_each_and_the_second_is_told(lobby, monkeypatch, stale):  # noqa: F811
    """`stale`: lobbyn tror att det finns en plats, och havet självt säger nej: klienten får aldrig se det nejet."""
    addr, srv, _ = lobby
    with contextlib.ExitStack() as st:
        for _ in range(BOATS - 1):                                           # sju kaptener, som går igen: platserna är deras
            _in(st, addr, new_key(), "karibien")
    if stale:
        real = srv.areas.status

        def status():
            s = real()
            for r in s["omraden"]:
                r.pop("plats_kl", None)
            return s | {"staben": offer(s)}
        monkeypatch.setattr(srv.areas, "status", status)
    got: list[dict] = []
    with contextlib.ExitStack() as st:
        th = [threading.Thread(target=lambda: got.append(_in(st, addr, new_key(), ny=True, forslag="karibien"))) for _ in range(2)]
        for t in th:
            t.start()
        for t in th:
            t.join(90)
        assert len(got) == 2 and all("hello" in g for g in got), got
        first, second = sorted((g["hello"] for g in got), key=lambda h: "bytt" in h)
        assert first["area"] == "karibien" and "bytt" not in first
        assert second["area"] in ("norska", "clyde") and second["bytt"].startswith("Karibien ") and ("fullt" in second["bytt"] or "ingen ledig plats" in second["bytt"])
        assert "VARFÖR HIT" in second["secret_order"]
        assert not srv._refusals
        monkeypatch.setattr(omrade, "MAX_WORLD_BOATS", 2)
        assert _in(st, addr, new_key())["error"].startswith("världen är full")


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_a_sea_shut_to_the_player_is_passed_over_and_he_is_told(lobby, monkeypatch):  # noqa: F811
    """`Server._shut`: menyn kan ha föreslagit havet utan att veta det."""
    addr, srv, _ = lobby
    monkeypatch.setattr(srv, "_shut", lambda me, key: "tar inte emot er just nu" if key == "norska" else None)
    with contextlib.ExitStack() as st:
        h = _in(st, addr, new_key(), senast="norska", forslag="norska")["hello"]
    assert h["area"] == "karibien" and h["bytt"] == "Norska havet tar inte emot er just nu: staben skickar er till Karibien i stället."


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_when_no_sea_takes_him_the_player_is_told(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    monkeypatch.setattr(srv.bans, "match", lambda slag, h, area=None: object() if area is not None else None)
    with contextlib.ExitStack() as st:
        assert _in(st, addr, new_key(), forslag="karibien")["error"] == ALL_FULL
    assert not srv.areas.open and not srv._refusals


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_a_new_captain_leaves_the_absent_their_boats_also_when_the_summary_is_old(lobby, monkeypatch):  # noqa: F811
    addr, srv, root = lobby
    with contextlib.ExitStack() as st:
        for _ in range(BOATS):
            _in(st, addr, new_key(), "karibien")
    for _ in range(300):
        if not srv.areas.open:
            break
        time.sleep(0.1)
    assert not srv.areas.open
    store = omrade.sparande.Store(area_path(root, "karibien"), "karibien")
    state = omrade.sparande.read(area_path(root, "karibien"))
    for s in state["seats"]:
        s["seen"] -= 30 * 3600
    store.save(iter([json.dumps(state)]))
    row = store.read_summary()
    with contextlib.ExitStack() as st:
        store.write_summary(row | {"plats_fran": 0.0})                  # läget lovar en ledig plats: havet säger nej
        h = _in(st, addr, new_key(), ny=True, forslag="karibien")["hello"]
        assert h["area"] in ("norska", "clyde") and h["bytt"].startswith("Karibien har ingen ledig plats"), h["bytt"]
        assert not srv.abandoned.owed
        # inget annat hav tar emot honom: då tar han den
        monkeypatch.setattr(srv, "_shut", lambda me, key: None if key == "karibien" else "tar inte emot er just nu")
        store.write_summary(row | {"plats_fran": 0.0})
        assert _in(st, addr, new_key(), ny=True, forslag="karibien")["hello"]["area"] == "karibien"
        assert len(srv.abandoned.owed) == 1


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
@pytest.mark.parametrize("dead", [False, True])
def test_a_sea_that_hangs_never_gives_a_second_boat(lobby, monkeypatch, dead):  # noqa: F811
    """Processen hänger längre än svarstiden när han just gått in: han får ett nej, och aldrig en båt till i ett annat hav. Är
    den död (och ingen båt sparad) prövas nästa hav."""
    addr, srv, _ = lobby
    monkeypatch.setattr(omrade, "ASK_TIMEOUT_S", 2.0)
    real, hung = srv.areas.enter, []

    async def enter(key, *a, **kw):
        p = await real(key, *a, **kw)
        if not hung:
            hung.append(key)
            if not dead:
                await asyncio.wait_for(p.loaded.wait(), 30)
                os.kill(p.proc.pid, signal.SIGSTOP)
                asyncio.get_running_loop().call_later(4, os.kill, p.proc.pid, signal.SIGCONT)
            else:
                p.proc.kill()
        return p
    monkeypatch.setattr(srv.areas, "enter", enter)
    key = new_key()
    with contextlib.ExitStack() as st:
        first = _in(st, addr, key, ny=True, forslag="karibien")
        assert hung == ["karibien"]
        if dead:
            assert first["hello"]["area"] in ("norska", "clyde") and first["hello"]["bytt"].startswith("Karibien svarar inte")
            return
        assert first == {"error": NO_ANSWER}
    monkeypatch.setattr(omrade, "ASK_TIMEOUT_S", 60.0)
    with contextlib.ExitStack() as st:
        h = _in(st, addr, key, ny=True, forslag="norska")["hello"]
        loop = next(iter(srv.areas.open.values())).proc._transport._loop
        boats = asyncio.run_coroutine_threadsafe(srv._elsewhere(owner(key), ""), loop).result(60)
        assert [b.has["omrade"] for b in boats] == [h["area"]]


@pytest.mark.slow
@pytest.mark.parametrize("key", ["karibien", "clyde", "nord3", "norska"])
def test_the_staff_waits_until_the_order_is_read(tmp_path, key):
    """Kaptenen 2026-12-24: radiogrammen kom innan den hemliga ordern var utskriven."""
    from server.omrade import Area
    from server.spelare import new_key
    from sim.events import ReportDelivered
    a = Area(key, tmp_path / f"{key}.json", seed=3, now=0.0)
    a.enter(1, new_key())
    g = a.room.games[next(iter(a.conns.values())).n]
    t0, got = g.now, []

    def heard(e):
        if e.report.type == "radio.message":
            got.append(g.now - t0)
    g.bus.subscribe(ReportDelivered, heard)
    for _ in range(180):
        a.room.advance(1.0)
    assert got and 60 <= got[0] <= 120


def _entered(area="norska", seed=8):
    from test_uppdrag import _sea
    sea, games, th = _sea(area, seed=seed, boats=2, awake=2)
    said = {g.boat.id: [] for g in games}
    from sim.events import ReportDelivered
    for g in games:
        g.bus.subscribe(ReportDelivered, lambda e, g=g: said[g.boat.id].append((g.now, e.report.type)))
    return sea, games, th, said


def _tick(games, n):
    for _ in range(n):
        for g in games:
            g.tick()


def test_a_radio_window_and_the_turning_point_wait_until_the_order_is_read():
    """Ett sambandstillfälle som är öppet vid inträdet, och överenskommelsen strax efter: inget radiogram före ordern, och
    ingen säger att vi missade tiden."""
    from sim.epok import AGREEMENT, CRISIS
    from sim.stations.passage import ORDERS_S, PassageStation
    from sim.stations.radio import RadioStation
    sea, games, th, said = _entered()
    g, t0 = games[0], games[0].now
    radio = g.station(RadioStation)
    radio.windows = [t0, *[t for t in radio.windows if t > t0]]
    g.boat.state.depth = g.boat.state.ordered_depth = 17.0
    assert g.station(PassageStation).reading() == t0 + ORDERS_S
    sea.world.epoch.phase = CRISIS
    sea.world.epoch._begin(sea.world, th, AGREEMENT, [])
    _tick(games, ORDERS_S - 5)
    assert not any(t in ("radio.message", "radio.nothing") for _, t in said[g.boat.id])
    _tick(games, 90)
    assert any(t == "radio.message" for _, t in said[g.boat.id]) and g.station(PassageStation).reading() is None


def test_the_wait_is_kept_when_the_sea_is_saved_in_the_middle():
    from sim.events import ReportDelivered
    from sim.sea import Sea
    sea, games, _, said = _entered()
    _tick(games, 40)
    back = Sea.from_state(sea.to_state()).games
    late = []
    back[0].bus.subscribe(ReportDelivered, lambda e: late.append((back[0].now, e.report.type)))
    n = len(said[games[0].boat.id])
    _tick(games, 120)
    _tick(back, 120)
    assert late == said[games[0].boat.id][n:] and any(t == "radio.message" for _, t in late)
