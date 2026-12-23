"""Sömmarna mellan delarna i utläggning 7: det som varje gren provat för sig, men inte ihop.

IN1 (staben väljer havet), SP2 (båten till en annan webbläsare), krisen (E3, KM1, KM4, SF1), SL1 (stridslarmet) och
medbåtarna (M10.2)."""
import contextlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from test_intradet import _in, _many, _rows  # noqa: F401  (fixturen)
from test_omraden import lobby  # noqa: F401  (fixturen)

from server.app import LostPlace
from server.intradet import STAFF, offer
from server.nybat import CLOSED_S
from server.spelare import new_key, owner

ROOT = Path(__file__).resolve().parents[1]
FACIT = {"rubrik": "B-4 är förlorad", "rader": [], "ledde": [], "sista": []}


# ---------------------------------------------------------------------- krisens stängda hav och stabens val (SF1 + IN1)
@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_never_sends_him_to_the_sea_closed_after_his_end(lobby):  # noqa: F811
    """Clyde är för litet för 30 nm: stängt i två timmar, också när menyn föreslog det, och han får veta varför."""
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        _in(st, addr, new_key(), "clyde")                   # sällskap: annars det bästa valet
        h = _in(st, addr, key, forslag="clyde", senast="clyde")["hello"]
        assert h["area"] != "clyde" and "är stängt för er en stund, för er förra båt slutade där" in h["bytt"]
        assert _in(st, addr, new_key(), forslag="clyde")["hello"]["area"] == "clyde"       # bara för honom


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_staff_locks_nobody_out_and_keeps_thirty_miles_in_the_big_sea(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    key, other = new_key(), new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    srv.ends.add(owner(other), "karibien", 30.0, 30.0, "y", srv.world.number)
    with contextlib.ExitStack() as st:
        sent = []
        real = srv.areas.enter

        async def enter(area, *a, **more):
            p = await real(area, *a, **more)
            sent.append((area, p.avoid(more["me"], area)))
            return p
        monkeypatch.setattr(srv.areas, "enter", enter)
        assert _in(st, addr, other, forslag="karibien")["hello"]["area"] == "karibien"
        assert sent == [("karibien", [30.0, 30.0])]
        monkeypatch.setattr(srv.areas, "has_room", lambda k, *a: k == "clyde")             # inget annat hav har plats
        assert srv._shut(owner(key), "clyde") is None
        assert _in(st, addr, key, forslag="clyde")["hello"]["area"] == "clyde"


def test_the_staff_reads_the_agreement_as_peace():
    status = {"omraden": _rows(), "kaptener": 0, "max": 12}
    by = {p: offer(status | {"varlden": {"lage": "krig", "skede": p}})["van"][0]["hav"] for p in ("fred", "krig", "avtal")}
    assert by == {"fred": "norska", "krig": "karibien", "avtal": "norska"}


# ---------------------------------------------------------------------- flytten tar med slutet (SP2 + SF1)
@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_notice_and_the_closed_sea_follow_the_boat_to_the_new_browser(lobby):  # noqa: F811
    addr, srv, _ = lobby
    old, new = new_key(), new_key()
    me = owner(old)
    srv.keys.move(me, new)
    srv.ends.add(me, "clyde", 20.0, 20.0, "x", srv.world.number)
    srv.abandoned.add("id1", me, "clyde", "B-4", "forlorad", FACIT)
    with contextlib.ExitStack() as st:
        for area in (STAFF, "clyde", "karibien"):
            lost = _in(st, addr, new, area, kvitterar=True)["borta"]
            assert lost["facit"] == FACIT and lost["stangt"]["omrade"] == "clyde"
            assert 0 < lost["stangt"]["till"] - srv.ends.clock() <= CLOSED_S
        assert "borta" not in _in(st, addr, old, STAFF, kvitterar=True, sett=True)          # den gamla nyckeln gäller inte
        assert srv.abandoned.of(me) is not None
        no = _in(st, addr, new, "clyde", kvitterar=True, sett=True)
        assert no["stangt"]["omrade"] == "clyde" and srv.abandoned.of(me) is None
        assert _in(st, addr, new, STAFF, kvitterar=True, forslag="clyde")["hello"]["area"] != "clyde"


@pytest.mark.slow
@pytest.mark.usefixtures("_many")
def test_the_menu_learns_of_the_closed_sea_when_the_last_sheet_is_read(lobby):  # noqa: F811
    from websockets.sync.client import connect
    from test_omraden import ORIGIN
    addr, srv, _ = lobby
    key = new_key()
    srv.ends.add(owner(key), "clyde", 20.0, 20.0, "x", srv.world.number)
    with contextlib.ExitStack() as st:
        srv.ends.posts, held = {}, srv.ends.posts
        ws = st.enter_context(connect(f"ws://{addr}/k114", origin=ORIGIN, open_timeout=5))
        ws.send(json.dumps({"op": "enter", "area": "clyde", "player": key, "kvitterar": True}))
        assert "hello" in json.loads(ws.recv(timeout=60))
        srv.ends.posts = held                                       # båten slutar här
        ws.send(json.dumps({"op": "sedd", "sedd": 0, "slut": True}))
        for _ in range(200):
            if "stangt" in (msg := json.loads(ws.recv(timeout=20))):
                break
        assert msg["stangt"]["omrade"] == "clyde" and "error" not in msg


def test_the_words_of_the_lost_boat_carry_the_closed_sea():
    post = {"omrade": "clyde", "bat": "B-4", "slut": "forlorad", "facit": FACIT}
    assert "stangt" not in LostPlace(post).lost
    assert LostPlace(post, {"omrade": "clyde", "till": 5.0}).lost["stangt"]["till"] == 5.0


# ---------------------------------------------------------------------- samma namn i två delar
_DUBBLA = """
import sys
from sim import phrases
seen, bad = {}, []
def wrap(name):
    real = getattr(phrases, name)
    def register(d):
        who = sys._getframe(1).f_globals["__name__"]
        for k in d:
            if seen.setdefault((name, k), who) != who:
                bad.append((k, seen[name, k], who))
        real(d)
    setattr(phrases, name, register)
wrap("register"); wrap("register_ru")
import sim.game, sim.campaign, sim.scenario, sim.net  # noqa
assert len(seen) > 500
print(bad)
"""


def test_no_two_modules_have_the_same_phrase():
    out = subprocess.run([sys.executable, "-c", _DUBBLA], capture_output=True, text=True, cwd=ROOT, check=True)
    assert out.stdout.strip() == "[]"


def test_no_order_word_belongs_to_two_stations():
    from sim.game import DEFAULT_STATIONS, build_registry
    from sim.orders import normalize
    specs = build_registry(DEFAULT_STATIONS)._specs
    words = {normalize(w) for s in specs for w in re.findall(r"[a-zåäö]+(?: [a-zåäö]+)*", f"{s.pattern} | {s.help}")}
    twice = {w: [s.help for s in specs if s.regex.fullmatch(w)] for w in words}
    # "begär <hav>" tar det som blir över och prövas sist
    assert not {w: h for w, h in twice.items() if len(h) > 1 and not w.startswith("begär ")}
    # rummets egna ord (KM4, markeringen) når aldrig båten: ingen station får heta så
    for word in ("be om tid", "tid ja", "tid nej"):
        assert not any(s.regex.fullmatch(word) for s in specs), word


# ---------------------------------------------------------------------- stridslarmet och rådens ordning (SL1)
def test_the_alert_is_a_report_and_never_holds_an_advice_back():
    """Beredskapen är en lugn rapport (rang 1), stridslarmet ett larm (2), inget av dem ett råd med nivå (`sim/advice.py`)."""
    from sim import phrases
    from sim.reports import Report
    from sim.stations.starpom import alarm_level
    text = {k: phrases.PHRASES[k]({"why": "sub", "designation": "S-1"}) for k in ("off.ready", "off.battle_stations")}
    ready = Report(0, "Vakthavande", "off.ready", role="officer", text=text["off.ready"])
    battle = Report(0, "Vakthavande", "off.battle_stations", role="officer", text=text["off.battle_stations"], alarm=True)
    assert (phrases.speech_rank(ready), phrases.speech_rank(battle)) == (1, 2)
    assert alarm_level("off.ready") == "question" and alarm_level("off.battle_stations") == "danger"
