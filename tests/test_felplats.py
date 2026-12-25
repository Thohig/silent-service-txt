"""Var i koden ett fel uppstod (ST2, `server/felplats.py`): platsen i tjänstens logg och i händelseloggen, aldrig felets text."""
import asyncio
import inspect
import json
import logging
import subprocess
import sys

import pytest

from server import admin, app, felplats, statistik
from server.handelser import files, read
from server.omrade import Area, area_path
from server.spelare import new_key
from sim.net import Seat
from sim.state import StateError

TEXT = "hemlig-order-från-Nisse"
HERE = "tests/test_felplats.py"


def _line(fn, needle: str) -> int:
    """Raden i den här filen där `needle` står i funktionen."""
    rows, first = inspect.getsourcelines(fn)
    return first + next(i for i, r in enumerate(rows) if needle in r)


def _boom(text=TEXT):
    int(text)                                           # felets text har det som stod där


def _outer():
    try:
        _boom()
    except ValueError as e:
        raise KeyError(TEXT) from e


def _caught(fn, *args) -> Exception:
    try:
        fn(*args)
    except Exception as e:
        return e
    raise AssertionError("kastade inte")


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def test_the_place_is_file_line_and_function_and_never_the_text():
    e = _caught(_outer)
    told = felplats.tell(e)
    assert f"KeyError i {HERE}:" in told and f"{HERE}:{_line(_outer, 'raise KeyError')} _outer" in told
    assert f"; efter ValueError i {HERE}:" in told and told.endswith(f"{HERE}:{_line(_boom, 'int(text)')} _boom")
    assert TEXT not in told and "\n" not in told
    assert felplats.place(e) == f"{HERE}:{_line(_outer, 'raise KeyError')} _outer"
    assert felplats.place(ValueError(TEXT)) is None and felplats.tell(ValueError(TEXT)) == "ValueError"     # aldrig kastat


def test_the_innermost_calls_of_a_deep_error():
    def deep(n):
        return deep(n - 1) if n else _boom()
    assert len(felplats.calls(_caught(deep, 50))) == felplats.CALLS

    def for_ever():
        return for_ever()
    assert felplats.tell(_caught(for_ever)).startswith("RecursionError i ")
    ring = _caught(_outer)
    ring.__cause__.__cause__ = ring                                             # en ring av orsaker
    assert felplats.tell(ring).count("efter") == 1


def test_a_librarys_file_has_no_path_to_someones_home():
    where = felplats.calls(_caught(json.loads, "{" + TEXT))
    assert where[-1].startswith("json/decoder.py:") and not any("/home" in w or w.startswith("/") for w in where)


def test_only_the_systems_and_the_saves_own_words_are_kept(tmp_path):
    told = felplats.tell(_caught(open, tmp_path / TEXT))
    assert told.startswith("FileNotFoundError: No such file or directory i ") and TEXT not in told
    assert felplats.kind(StateError("sparfilens version 9 är nyare än koden (8)")) == \
        "StateError: sparfilens version 9 är nyare än koden (8)"               # docs/SERVER.md § 5 letar efter orden
    assert felplats.kind(StateError(f"Klass.falt: <bound method X.f of Lapp(text='{TEXT}')> går inte att spara")) == \
        "StateError: Klass.falt: … går inte att spara"
    assert TEXT not in felplats.kind(StateError(f"okänt värde i sparfilen: ['a', '{TEXT}']\n{TEXT!r}"))


def test_an_order_that_throws_says_where_and_not_what(tmp_path, monkeypatch, capsys):
    a = Area("nord3", area_path(tmp_path, "nord3"), 3)
    a.enter(1, new_key())

    def handle(self, text):
        raise RuntimeError(f"kan inte tolka {json.loads(text)['a'][0]}")
    monkeypatch.setattr(Seat, "handle", handle)
    capsys.readouterr()
    assert a.message(1, _cmd(TEXT)) == [(1, "e", "felaktigt meddelande")]
    err = capsys.readouterr().err
    assert f"nord3: anslutning 1: RuntimeError i server/omrade.py:{_calls_handle()} Area.message > {HERE}:" in err and TEXT not in err


def _calls_handle() -> int:
    rows, first = inspect.getsourcelines(Area.message)
    return first + next(i for i, r in enumerate(rows) if "seat.handle(text)" in r)


# processen själv, med ett planterat fel i klockan eller i orderna från lobbyn
PLANTED = """
import sys
from server import omrade
from sim.net import Seat
mode, text = sys.argv[1], sys.argv[2]
kept = omrade.Area.frame
def frame(self, now=None):
    if mode == "klockan" and self.conns:
        raise KeyError(text)
    return kept(self, now)
omrade.Area.frame = frame
if mode == "spara":
    def save(self, parts):
        raise ValueError(text)
    omrade.sparande.Store.save = save
if mode == "start":
    def start(*a, **k):
        raise ValueError(text)
    omrade.Area.__init__ = start
omrade.main(sys.argv[3:])
"""


def _process(tmp_path, mode, rows):
    """Processen tills den går av sig själv; dess logg. Röret in hålls öppet: stängs det stannar den innan klockan gått ett varv."""
    path, log = area_path(tmp_path, "nord3"), tmp_path / "stderr"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as f:
        p = subprocess.Popen([sys.executable, "-c", PLANTED, mode, TEXT, "nord3", str(path), "5"],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=f)
        try:
            p.stdin.write("".join(json.dumps(r) + "\n" for r in rows).encode())
            p.stdin.flush()
            p.wait(60)
        finally:
            p.kill()
            p.stdin.close()
    return log.read_text()


@pytest.mark.slow
def test_a_clock_that_falls_is_an_event_with_the_place_and_counted(tmp_path, capsys):
    key = new_key()
    err = _process(tmp_path, "klockan", [{"op": "enter", "c": 1, "player": key}])
    assert "nord3: klockan: KeyError i server/omrade.py:" in err and "_serve.<locals>.clock > <string>:9 frame" in err
    assert TEXT not in err and key not in err
    (row,) = [r for r in read(files(tmp_path)) if r["slag"] == "fallen"]
    assert row["omrade"] == "nord3" and isinstance(row["hav"], int) and row["fel"] == "KeyError"
    assert row["plats"] == "<string>:9 frame" and row["anrop"][-1] == row["plats"] and len(row["anrop"]) == 2
    assert TEXT not in json.dumps(list(read(files(tmp_path))), ensure_ascii=False)
    r = statistik.collect(tmp_path)
    assert r["alla"]["klockan_foll"] == r["omraden"]["nord3"]["klockan_foll"] == 1
    assert "havets klocka föll 1 gånger" in statistik.text(r)
    admin.main(["--data", str(tmp_path), "logg", "--slag", "fallen"])
    assert "plats=<string>:9 frame" in capsys.readouterr().out


@pytest.mark.slow
@pytest.mark.parametrize("mode,said", [
    ("spara", "nord3: kunde inte spara: ValueError i server/omrade.py:"),
    ("start", "processen föll: ValueError i "),                                 # Pythons egen spårning hade haft texten
])
def test_the_process_never_prints_the_errors_text(tmp_path, mode, said):
    err = _process(tmp_path, mode, [{"op": "enter", "c": 1, "player": new_key()}, {"op": "close"}])
    assert said in err and TEXT not in err and "Traceback" not in err


@pytest.mark.slow
def test_an_order_from_the_lobby_that_throws_says_where(tmp_path):
    err = _process(tmp_path, "", [{"op": "enter", "c": TEXT}, {"op": "close"}])
    assert "nord3: en order från lobbyn: ValueError i server/omrade.py:" in err and TEXT not in err


def test_the_lobbys_own_errors_have_the_place(tmp_path, capsys):
    srv = app.Server(data=tmp_path)
    srv._safe("klockan", _boom)
    srv.lobby.broken["ABCD"] = _caught(_boom)
    srv._close_broken()
    err = capsys.readouterr().err
    where = f"{HERE}:{_line(_boom, 'int(text)')} _boom"
    assert "klockan: ValueError i server/app.py:" in err and err.count(where) == 2 and TEXT not in err
    (row,) = [r for r in read(files(tmp_path)) if r["slag"] == "rum_fel"]
    assert row["fel"] == "ValueError" and row["plats"] == where


def test_what_nobody_caught_is_told_without_its_text(capsys, monkeypatch):
    """asyncio och websockets skriver annars felets text och uppgiftens värden."""
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(__import__("threading"), "excepthook", __import__("threading").excepthook)
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        felplats.quiet()
        felplats.quiet()                                                        # två gånger är en gång
        assert len(root.handlers) == len(before) + 1
        capsys.readouterr()

        async def lost(text):
            _boom(text)

        async def go():
            asyncio.ensure_future(lost(TEXT))
            asyncio.get_running_loop().call_soon(_boom, TEXT)
            await asyncio.sleep(0.01)
            __import__("gc").collect()
        asyncio.run(go())
        logging.getLogger("websockets.server").error("opening handshake failed %s", TEXT)
        sys.excepthook(ValueError, ValueError(TEXT), None)
        err = capsys.readouterr().err
    finally:
        root.handlers[:] = before
    assert err.count("asyncio: error: ValueError i ") == 2 and "websockets.server: error: i " in err
    assert "processen föll: ValueError" in err and TEXT not in err


def test_the_servers_own_modules_never_print_an_error_as_it_is():
    """`{e}` i en utskrift är felets text. `admin.py` skriver till den som kör verktyget, inte till loggen."""
    allowed = {"app.py": 4, "varldslaget.py": 2, "admin.py": 1}                 # filfel och spärrens egna ord, aldrig en order
    for p in sorted((felplats.ROOT / "server").glob("*.py")):
        rows = [r for r in p.read_text().split("\n") if "print(" in r and ("{e}" in r or "str(e)" in r or "{error}" in r)]
        assert len(rows) == allowed.get(p.name, 0), (p.name, rows)
