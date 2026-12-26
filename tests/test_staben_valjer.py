"""Spelaren väljer aldrig hav (UT9, `docs/historik/uppdrag/utl13.md`): servern som den är för spelarna, utan `choose_sea`. Han når den på
egen websocket, med en äldre klient eller med en nyckel som redan använts; det klienten ber om ger bara beskedet om varför."""
import contextlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_byt_hav import _answer, _put_boat, _ws
from test_intradet import _in, _many  # noqa: F401  (fixturen)
from test_omraden import _until, lobby  # noqa: F401  (fixturen)
from test_overfarter import _bag
from test_passen_pa_servern import _into

from server import overfarter, sparande
from server.app import BOAT_ENDED, NO_AREA, Server
from server.intradet import FILE, STAFF, TASKS, Turns, changed, choose, has_boat, offer, ranked
from server.omrade import AREA_FULL, BOATS, HARBOR_CLOSED, WORLD_AREAS, AreaFull, area_path
from server.spelare import new_key, owner
from sim.overfart import PASS_AREAS

ROOT = Path(__file__).resolve().parents[1]


def _rows(**captains) -> list[dict]:
    return [{"nyckel": k, "kaptener": captains.get(k, 0), "platser": 8, "ledig": True, "borjar_om": None} for k in WORLD_AREAS]


# ---------------------------------------------------------------------- turordningen
def test_the_turns_share_the_boats_by_the_tasks_there_are():
    """Lika bra hav får båtar i tur och ordning, i samma mån som staben har uppdrag där."""
    for phase, i in (("fred", 0), ("krig", 2)):
        turns, went = Turns(), []
        for _ in range(sum(t[i] for t in TASKS.values()) * 3):
            went.append(choose(ranked(_rows(), phase, False, 0.0, turns))["hav"])
            turns.sent(went[-1], phase)
        assert {k: went.count(k) for k in TASKS} == {k: 3 * t[i] for k, t in TASKS.items()}


def test_the_turns_never_come_before_the_other_rules():
    turns = Turns()
    for _ in range(50):
        turns.sent("clyde")                                     # Clyde står allra sist på tur
    assert ranked(_rows(clyde=1), "fred", False, 0.0, turns)[0]["hav"] == "clyde"         # sällskap går före
    for _ in range(50):
        turns.sent("norska")
    order = ranked(_rows(), "fred", True, 0.0, turns)
    assert order[0]["hav"] == "karibien" and "nord3" not in [o["hav"] for o in order]
    total = sum(t[0] for t in TASKS.values())
    assert all(abs(p) <= total for p in turns.points.values())  # ett hav som var fullt länge får inte alla båtar sedan


def test_the_turns_survive_a_restart_and_a_broken_file(tmp_path, capsys):
    t = Turns(tmp_path)
    t.sent("norska")
    assert Turns(tmp_path).points == t.points and set(json.loads((tmp_path / FILE).read_text())) == set(TASKS)   # bara haven
    for bad in ("{", "[1]", '{"norska": "x", "kola": 3, "clyde": true}', "\xff"):
        (tmp_path / FILE).write_bytes(bad.encode("latin-1"))
        assert Turns(tmp_path).points == {}


def test_the_distribution_over_time():
    """UT9: 1, 2, 5 och 12 spelare, tjugo inträden var. Alla fyra haven kommer, aldrig Barents först, och aldrig samma hav igen när
    ett annat är lika bra."""
    spec = importlib.util.spec_from_file_location("fordelning", ROOT / "kalibrering" / "intradet_fordelning.py")
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    for players in (1, 2, 5, 12):
        rows = [sim.play(players, 20, s, True) for s in range(10)]
        assert not any(r["igen"] or r["barents"] for r in rows)
        assert all(set(r["hav"]) == set(WORLD_AREAS) for r in rows), players
        assert sum(r["alla"] for r in rows) >= 0.6 * players * len(rows), players
    assert all(sim.play(1, 20, s, True)["foljd"] == 1 for s in range(10))


def test_the_menu_shows_the_same_turn_as_the_server_uses():
    status = {"omraden": _rows(), "kaptener": 0, "max": 12, "varlden": {"lage": "fred"}}
    turns = Turns()
    turns.sent("norska", "fred")
    assert offer(status, turns)["van"][0]["hav"] == "karibien" != offer(status)["van"][0]["hav"]


def test_the_words_when_the_staff_chose_another_sea():
    assert changed("clyde", None, "norska").startswith("Staben väljer havet")
    assert changed("clyde", "är fullt", "norska") == "Firth of Clyde är fullt: staben skickar er till Norska havet i stället."
    assert "Karibien" in has_boat("karibien")


# ---------------------------------------------------------------------- startsättet
def test_choosing_is_never_on_by_itself_and_never_on_the_real_server():
    assert Server(data=None).choose_sea is False
    for f in (*(ROOT / "deploy").rglob("*"), *(ROOT / ".github").rglob("*")):
        if f.is_file():
            assert "--valj-hav" not in f.read_text(errors="replace"), f
    r = subprocess.run([sys.executable, "-m", "server", "--valj-hav", "--port", "0"], cwd=ROOT, capture_output=True, text=True,
                       timeout=60, env=os.environ | {"STATE_DIRECTORY": "/nonexistent"})
    assert r.returncode == 2 and "där väljer staben havet" in r.stderr


# ---------------------------------------------------------------------- genom lobbyn
@pytest.fixture
def real(lobby, _many):  # noqa: F811
    lobby[1].choose_sea = False
    return lobby


def _shut_down(srv) -> None:
    assert _until(lambda: not srv.areas.open, timeout=60)


@pytest.mark.slow
def test_a_sea_asked_for_is_never_the_players_choice(real):
    """En egen websocket och en äldre klient: `area` är ett hav. Han kommer in, dit staben vill, och får veta varför."""
    addr, srv, _ = real
    with contextlib.ExitStack() as st:
        for asked in ("clyde", "nord3", "norska"):
            h = _in(st, addr, new_key(), asked)["hello"]        # en ny nyckel börjar i Karibien
            assert h["area"] == "karibien" and h["new_boat"] and h["bytt"] == changed(asked, None, "karibien"), h
            assert "VARFÖR HIT" in h["secret_order"]
        assert "bytt" not in _in(st, addr, new_key(), "karibien")["hello"]
        for lie in ({"ny": False, "senast": "karibien", "forslag": "clyde"}, {"ny": False, "forslag": "nord3", "senast": ["norska"]}):
            want = choose(srv.areas.status()["staben"]["van"])["hav"]                  # `senast` och `forslag` styr inget
            assert _in(st, addr, new_key(), STAFF, **lie)["hello"]["area"] == want


@pytest.mark.slow
def test_only_the_seas_can_be_asked_for(real):
    addr, srv, _ = real
    with contextlib.ExitStack() as st:
        assert _in(st, addr, new_key(), "kola")["error"] == HARBOR_CLOSED
        assert _in(st, addr, new_key(), "atlantis")["error"] == NO_AREA
        for strait in PASS_AREAS:                               # passen är inga val: staben placerar honom i ett av haven
            assert _in(st, addr, new_key(), strait)["hello"]["area"] in WORLD_AREAS


@pytest.mark.slow
def test_the_one_with_a_boat_always_comes_to_it(real):
    addr, srv, root = real
    key = new_key()
    with contextlib.ExitStack() as st:
        name = _in(st, addr, key, ny=True)["hello"]["name"]
    for how in ({"area": "clyde"}, {"area": "clyde", "lamna": ["karibien"]}, {"area": "norska", "igen": True}, {"area": STAFF, "ny": True},
                {"area": STAFF, "lamna": ["karibien"], "ny": True}, {"area": "karibien"}):
        with contextlib.ExitStack() as st:
            h = _in(st, addr, key, **how)["hello"]
        assert (h["area"], h["name"], h["new_boat"]) == ("karibien", name, False), how
        asks = how["area"] not in (STAFF, "karibien") and "igen" not in how
        assert h.get("bytt") == (has_boat("karibien") if asks else None), how
    _shut_down(srv)                                             # också när havet sover
    with contextlib.ExitStack() as st:
        h = _in(st, addr, key, "nord3")["hello"]
        assert (h["area"], h["name"], h["new_boat"]) == ("karibien", name, False)


@pytest.mark.slow
def test_a_boat_between_two_seas_is_followed_and_left_only_at_a_full_sea(real):
    addr, srv, _ = real
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    post = srv.crossings.of(owner(key))[0]
    with contextlib.ExitStack() as st:
        for how in ({"area": "karibien"}, {"area": "norska"}, {"area": "clyde"}, {"area": "karibien", "lamna": ["clyde"]}, {"area": STAFF, "lamna": ["clyde"]}):
            assert _in(st, addr, key, **how)["overfart"]["till"] == "clyde", how
        post["full"] = "area"                                   # hon väntar vid kanten: då får han lämna henne, och staben väljer
        srv.areas.place_free = lambda k: False
        assert _in(st, addr, key, STAFF)["overfart"]["till"] == "clyde"
        h = _in(st, addr, key, STAFF, lamna=["clyde"])["hello"]
        assert h["new_boat"] and h["area"] != "clyde"
        assert _until(lambda: not srv.crossings.posts)


@pytest.mark.slow
def test_a_used_key_is_no_new_captain_and_never_repeats_the_sea(real):
    """Nyckeln från en förlorad båt: servern vet var hon slutade, vad klienten än säger."""
    addr, srv, _ = real
    key = new_key()
    srv.ends.add(owner(key), "karibien", 10.0, 10.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        assert _in(st, addr, key, "karibien", igen=True)["error"] == BOAT_ENDED        # aldrig en ny båt under slutrapporten
        assert _in(st, addr, key, STAFF, igen=True)["error"] == BOAT_ENDED
        h = _in(st, addr, key, "karibien", ny=True)["hello"]                           # inte tillbaka dit, och inte som ny
        assert h["area"] == "norska" and h["bytt"] == changed("karibien", None, "norska")


@pytest.mark.slow
def test_a_sea_shut_to_him_is_not_opened_by_asking_for_it(real):
    addr, srv, _ = real
    key = new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        h = _in(st, addr, key, "clyde")["hello"]
    assert h["area"] != "clyde" and "är stängt för er en stund" in h["bytt"]


@pytest.mark.slow
def test_the_staff_remembers_where_it_sent_him_when_the_patrol_was_called_off(real):
    """Ett avbrutet uppdrag lämnar inget slut efter sig (`Ends`): han får ändå inte samma hav igen."""
    addr, srv, _ = real
    key, went = new_key(), []
    for _ in range(3):
        with contextlib.ExitStack() as st:
            ws = _ws(st, addr, STAFF, key)
            went.append(_answer(ws)["hello"]["area"])
            ws.send(json.dumps({"op": "command", "a": ["avbryt uppdraget bekräftat"]}))
            assert _until(lambda: _heard_end(ws), timeout=60)
        _shut_down(srv)
    assert all(a != b for a, b in zip(went, went[1:])), went


def _heard_end(ws) -> bool:
    """Slutet har nått klienten."""
    with contextlib.suppress(TimeoutError):
        while True:
            if '"over"' in ws.recv(timeout=0.2):
                return True
    return False


@pytest.mark.slow
def test_a_boat_from_before_is_found_wherever_it_is(real):
    """En båt som sparats av en tidigare version, med en klient som ber om ett annat hav."""
    addr, _, root = real
    key = new_key()
    name = _put_boat(root, "nord3", key)
    for how in ("karibien", STAFF):
        with contextlib.ExitStack() as st:
            m = _in(st, addr, key, how)
        assert "hello" in m, m
        assert (m["hello"]["area"], m["hello"]["name"], m["hello"]["new_boat"]) == ("nord3", name, False)


@pytest.mark.slow
def test_a_boat_in_a_strait_is_found_too(real, monkeypatch):
    """Passen (V4): båten är där, inte i ett av haven som staben väljer bland."""
    addr, srv, _ = real
    monkeypatch.setattr(overfarter, "TRIP_BASE_S", 1.0)
    monkeypatch.setattr(overfarter, "TRIP_PER_DAY_S", 0.0)
    key = new_key()
    srv.crossings.add({"id": "a", "owner": owner(key), "bag": _into()})
    with contextlib.ExitStack() as st:
        ws = _ws(st, addr, "karibien", key)
        while "hello" not in (m := _answer(ws)):
            assert "error" not in m, m
        assert m["hello"]["area"] == "bjorno" and _until(lambda: not srv.crossings.posts)
    for how in ("clyde", STAFF):
        with contextlib.ExitStack() as st:
            h = _in(st, addr, key, how)["hello"]
        assert h["area"] == "bjorno" and not h["new_boat"] and h.get("bytt") == (has_boat("bjorno") if how == "clyde" else None)


# ---------------------------------------------------------------------- ur den fristående granskningen
def _refuse(srv, seas: set[str], times: int = 99) -> list[str]:
    """Haven i `seas` säger nej när spelaren redan är på väg in (två om den sista platsen). Svaret: haven som sagt nej."""
    said, real_enter = [], srv.areas.enter

    async def enter(key, c, *a, **kw):
        if key in seas and len(said) < times:
            said.append(key)
            raise AreaFull(AREA_FULL)
        return await real_enter(key, c, *a, **kw)
    srv.areas.enter = enter
    return said


@pytest.mark.slow
def test_a_boat_left_at_the_edge_is_gone_though_the_first_sea_says_no(real):
    """Karibien lovar en ledig plats men säger nej när ordern kommit fram: båten som lämnas ska ändå bort, annars har han två."""
    addr, srv, root = real
    with contextlib.ExitStack() as st:
        for _ in range(BOATS):
            _in(st, addr, new_key(), STAFF, ny=True)
    _shut_down(srv)
    store = sparande.Store(area_path(root, "karibien"), "karibien")
    state = sparande.read(area_path(root, "karibien"))
    for seat in state["seats"]:
        seat["seen"] -= 30 * 3600
    store.save(iter([json.dumps(state)]))
    store.write_summary(store.read_summary() | {"plats_fran": 0.0})
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    srv.crossings.of(owner(key))[0]["full"] = "area"
    srv.areas.turns.points = {"karibien": 100}
    with contextlib.ExitStack() as st:
        h = _in(st, addr, key, STAFF, lamna=["clyde"], forslag="karibien")["hello"]
        assert h["new_boat"] and h["area"] != "clyde" and h["bytt"].startswith("Karibien har ingen ledig plats"), h["bytt"]
        assert _until(lambda: not srv.crossings.posts)


@pytest.mark.slow
def test_the_sea_he_took_the_boat_to_is_the_last_one(real):
    addr, srv, _ = real
    key = new_key()
    srv._sent(owner(key), "karibien")
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("clyde", "norska")})
    srv.crossings.of(owner(key))[0]["due"] = 0.0
    with contextlib.ExitStack() as st:
        ws = _ws(st, addr, STAFF, key)
        while "hello" not in _answer(ws):
            pass
        assert srv._sent_to[owner(key)] == "norska"


@pytest.mark.slow
def test_a_new_captain_who_was_refused_is_still_new(real):
    """Alla hav sa nej första gången, fast han redan fått sitt kaptensnummer: nästa gång är det fortfarande hans första, aldrig Barents."""
    addr, srv, _ = real
    key = new_key()
    said = _refuse(srv, set(WORLD_AREAS), len(WORLD_AREAS) - 1)             # Barents prövas aldrig för en ny
    with contextlib.ExitStack() as st:
        assert "error" in _in(st, addr, key, STAFF, ny=True) and "nord3" not in said
        srv.world.captains[owner(key)] = "K9"
        srv.areas.turns.points = {"nord3": 100}
        assert _in(st, addr, key, STAFF, ny=True)["hello"]["area"] == "karibien"
    with contextlib.ExitStack() as st:                          # men den som haft en båt är inte ny, vad han än säger
        other = new_key()
        srv.world.captains[owner(other)] = "K10"
        assert _in(st, addr, other, STAFF, ny=True)["hello"]["area"] == "nord3"


@pytest.mark.slow
def test_an_older_client_is_asked_about_a_boat_waiting_at_a_full_sea(real):
    """Klienten från före UT9 har ingen rad "Lämna båten": att välja ett annat hav är dess enda väg, och hytten lovar en. Havet väljer staben."""
    addr, srv, _ = real
    key = new_key()
    srv.crossings.add({"id": "x", "owner": owner(key), "bag": _bag("norska", "clyde")})
    srv.crossings.of(owner(key))[0]["full"] = "area"
    srv.areas.turns.points = {"karibien": 100}
    with contextlib.ExitStack() as st:
        assert _in(st, addr, key, "norska")["har"]["omrade"] == "clyde"
        assert _in(st, addr, key, "clyde")["overfart"]["till"] == "clyde"
        assert _in(st, addr, key, "norska", igen=True)["overfart"]["till"] == "clyde"
        h = _in(st, addr, key, "norska", lamna=["clyde"])["hello"]
        assert h["new_boat"] and h["area"] == "karibien" and h["bytt"] == changed("norska", None, "karibien")


@pytest.mark.slow
def test_an_old_end_elsewhere_does_not_stop_a_reconnection(real):
    """`igen` nekas när hans senaste båt slutade, inte för ett äldre slut i ett annat hav: staben har skickat ut honom sedan dess."""
    addr, srv, _ = real
    key = new_key()
    srv.ends.add(owner(key), "karibien", 10.0, 10.0, "x", srv.world.number)
    srv._sent(owner(key), "norska")
    with contextlib.ExitStack() as st:
        assert _in(st, addr, key, "norska", igen=True)["hello"]["new_boat"]
    other = new_key()                                           # men en båt som slutade i passet på väg ut är hans senaste
    srv._sent(owner(other), "norska")
    srv.ends.add(owner(other), "giuk", 5.0, 5.0, "y", srv.world.number)
    with contextlib.ExitStack() as st:
        assert _in(st, addr, other, "norska", igen=True)["error"] == BOAT_ENDED
