"""Patrullen dag för dag åt den som var borta när båten slutade (LB4, `server/berattelser.py`): med beskedet från havets process genom
lobbyn till klienten, på hans språk, tills han läst den; aldrig hans egna ord, och ett besked utan den är som förut."""
import base64
import contextlib
import json
import lzma
import re

import pytest
from test_berattelse import SWEDISH
from test_byt_hav import _answer, _area, _ws
from test_nybat import _frames, _lose, _posts
from test_omraden import _until, lobby  # noqa: F401  (fixturen)

from server import berattelser, overgivna
from server.berattelser import MOST, NAME, Stories, ended_at, pack
from server.overgivna import Abandoned
from server.spelare import new_key, owner

WORD = "zqxvord"


def _order(a, c: int, text: str) -> None:
    a.message(c, json.dumps({"op": "command", "a": [text]}))


def _unpack(packed: str) -> dict:
    return json.loads(lzma.decompress(base64.b64decode(packed)))


def _files(root) -> list[str]:
    return sorted(p.name for p in root.glob("berattelse-*"))


@pytest.fixture
def ended(tmp_path):
    """Två kaptener i Karibien; den ene ger order, går, och båten går förlorad. Ger havet, hans båts plats och sändningarna."""
    a, me = _area(tmp_path, "karibien"), new_key()
    a.enter(1, me)
    a.enter(2, new_key())
    n = a.conns[1].n
    for text in ("kurs 090", f"kurs mot {WORD}", f"{WORD} nu", "djup 60"):
        _order(a, 1, text)
        _frames(a, 10)
    for _ in range(60):
        a.room.step(1.0)
    a.leave(1, grace=False)
    _lose(a, n)
    return a, me, n, _frames(a)


def test_the_story_goes_with_the_notice_in_both_languages(ended):
    a, me, n, frames = ended
    (post,) = _posts(frames, "t")
    g, days = a.room.games[n], _unpack(post["dagar"])
    said = {k: [r["text"] for d in v for r in d["rader"]] for k, v in days.items()}
    assert set(days) == {"sv", "en"} and len(said["sv"]) == len(said["en"]) == len(g.patrol_log()) >= 3
    assert any("Kurs 090" in t or "kurs 090" in t for t in said["sv"])
    assert not SWEDISH.search(json.dumps([d["rader"] for d in days["en"]], ensure_ascii=False)), said["en"]
    text = json.dumps(days, ensure_ascii=False)
    assert WORD not in text.lower() and owner(me) not in text and me not in text
    for b in g.world.all_boats:
        if b is not g.boat:
            assert not re.search(rf"\b{re.escape(b.id)}\b", text), b.id
    assert all(set(r["data"]) <= {"hushed", "telegram", "telegram_kind", "text"} for v in days.values() for d in v for r in d["rader"])
    assert "dagar" not in json.dumps(a.summary())                           # läget som menyn frågar efter


def test_the_story_waits_in_the_sea_until_the_lobby_has_it(ended, tmp_path):
    a, _, _, frames = ended
    (post,) = _posts(frames, "t")
    a.save()
    b = _area(tmp_path, "karibien")
    assert b.taken[post["id"]]["dagar"] == post["dagar"]
    b.told(post["id"])
    b.save()
    assert post["dagar"] not in "".join(json.dumps(p) for p in _area(tmp_path, "karibien").taken.values())


def test_the_last_day_is_when_the_patrol_ended_not_when_it_is_told(ended):
    a, _, n, _ = ended
    g = a.room.games[n]
    before, at = pack(g), ended_at(g)
    assert 0 <= g.now - at < 60
    g.world.time += 20 * 3600                       # havet gick vidare över midnatt innan beskedet byggdes
    assert ended_at(g) == at and pack(g) == before


def test_the_notice_goes_also_without_a_story(ended, monkeypatch, capsys):
    a, _, n, _ = ended
    g = a.room.games[n]
    log = g.logbook.log
    rows, log.rows = log.rows, []                   # ett hav från före loggen
    assert pack(g) is None and "dagar" not in a._end_post("i1", "h", g, False)
    log.rows = rows
    monkeypatch.setattr(berattelser, "days_of", lambda *a: 1 / 0)
    post = a._end_post("i1", "h", g, False)
    assert "dagar" not in post and post["facit"] and "ZeroDivisionError" in capsys.readouterr().err


DAYS = {"sv": [{"dag": 26, "text": [], "rader": []}], "en": [{"dag": 27, "text": [], "rader": []}]}
PACKED = base64.b64encode(lzma.compress(json.dumps(DAYS).encode())).decode()


def test_the_lobby_keeps_it_as_long_as_the_notice(tmp_path, monkeypatch):
    ab = Abandoned(tmp_path)
    assert ab.add("a1", "h1", "karibien", "B-4", "forlorad", {"rubrik": "x"}, days=PACKED)
    path = tmp_path / NAME.format("a1")
    assert path.stat().st_mode & 0o777 == 0o600 and PACKED not in ab.path.read_text() and "dagar" not in ab.path.read_text()
    ab = Abandoned(tmp_path)                        # en omstart
    assert ab.days("a1", "sv") == DAYS["sv"] and ab.days("a1", "en") == DAYS["en"] and ab.days("a1", "de") == DAYS["sv"]
    ab.add("a1", "h1", "karibien", "B-4", "forlorad", {"rubrik": "x"}, days=PACKED)      # samma besked en gång till
    assert _files(tmp_path) == [path.name]
    ab.add("a2", "h1", "norska", "B-5", "slut", days=PACKED)                    # ett nyare i stället
    assert _files(tmp_path) == [NAME.format("a2")]
    ab.told("h1")                                                               # läst
    assert _files(tmp_path) == [] and ab.days("a2", "sv") is None
    ab.add("a2", "h1", "norska", "B-5", "slut", days=PACKED)                    # kvittensen kom inte fram: den är läst ändå
    assert _files(tmp_path) == []
    monkeypatch.setattr(overgivna, "KEPT", 2)
    for i in range(4):
        ab.add(f"b{i}", f"k{i}", "karibien", "B-4", "slut", days=PACKED)
    assert _files(tmp_path) == [NAME.format("b2"), NAME.format("b3")] and list(ab.owed) == ["k2", "k3"]


def test_files_without_a_notice_go_when_the_lobby_starts(tmp_path):
    ab = Abandoned(tmp_path)
    ab.add("a1", "h1", "karibien", "B-4", "slut", days=PACKED)
    for name in (NAME.format("borta"), NAME.format("halv") + ".tmp"):
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "slut.json").write_text("{}")
    Abandoned(tmp_path)
    assert _files(tmp_path) == [NAME.format("a1")] and (tmp_path / "slut.json").exists()


def test_a_bad_story_never_stops_the_notice(tmp_path, capsys):
    s = Stories(tmp_path / "data")
    for id, packed in (("../ut", PACKED), ("a", 7), ("b", "x" * (MOST + 1)), ("c", "inte base64 å"), ("d", "%%%")):
        s.keep(id, packed)
    assert not list(tmp_path.rglob("berattelse*")) and s.read("../ut", "sv") is None and s.read(None, "sv") is None
    ab = Abandoned(tmp_path)
    ab.add("a1", "h1", "karibien", "B-4", "slut", days=PACKED)
    for raw in (b"trasig", lzma.compress(b"[]"), lzma.compress(b"{}"), lzma.compress(b'{"sv": 3}')):
        (tmp_path / NAME.format("a1")).write_bytes(raw)
        assert ab.days("a1", "sv") is None
    assert ab.of("h1")["bat"] == "B-4"


def test_an_older_file_is_read_as_before(tmp_path):
    post = {"id": "gammal", "omrade": "karibien", "bat": "B-4", "slut": "slut", "facit": {"rubrik": "x"}}
    (tmp_path / overgivna.FILE).write_text(json.dumps({"vantar": {"h1": post}, "klara": ["f"]}))
    ab = Abandoned(tmp_path)
    assert ab.of("h1") == post and ab.days("gammal", "sv") is None and ab.done == ["f"]


@pytest.mark.slow
def test_the_captain_reads_it_in_his_language_until_he_has_read_it(lobby):  # noqa: F811
    addr, srv, root = lobby
    new, old = new_key(), new_key()
    facit = {"rubrik": "B-4 är förlorad", "rader": [], "ledde": [], "sista": []}
    srv._taken("karibien", {"id": "s1", "spelare": owner(new), "bat": "B-4", "slut": "forlorad", "facit": facit, "dagar": PACKED})
    srv._taken("karibien", {"id": "s2", "spelare": owner(old), "bat": "B-6", "slut": "forlorad", "facit": facit})
    with contextlib.ExitStack() as stack:
        for more, lang in (({}, "sv"), ({"sprak": "en"}, "en"), ({"sprak": "xx"}, "sv")):       # laddar han om sidan ligger den kvar
            no = _answer(_ws(stack, addr, "clyde", new, kvitterar=True, **more))
            assert no["borta"]["dagar"] == DAYS[lang] and no["borta"]["facit"] == facit
        assert "dagar" not in _answer(_ws(stack, addr, "clyde", old, kvitterar=True))["borta"]
        assert _answer(_ws(stack, addr, "clyde", new, kvitterar=True, sett=True))["hello"]["new_boat"]
        assert _until(lambda: not _files(root))
