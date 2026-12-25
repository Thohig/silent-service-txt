"""Provet efter en utläggning (`kalibrering/utlaggningsprov.py`, steg U2): sidan, hälsan, valet av hav, och boten mot en
lokalt startad server. Och `pages.yml`: provet går sist och får veta om servern bytt version."""
import functools
import http.server
import json
import threading
import time
from pathlib import Path

import pytest
from test_omraden import lobby  # noqa: F401  (fixturen)

from kalibrering import utlaggningsprov as prov
from server import granser
from server.app import Server
from server.handelser import recent
from server.omrade import AREA_FULL, BOATS, MAX_WORLD_BOATS, WORLD_AREAS, Area, area_path
from server.spelare import new_key

ROOT = Path(__file__).resolve().parents[1]
HEALTH = {"rum": 0, "spelare": 0, "alla_rum": 0, "omraden": 0, "i_omraden": 0, "tillstand": True, "las": True,
          "proto": prov.PROTOCOL}


def _row(key, kaptener=0, ledig=True, **more):
    return {"nyckel": key, "kaptener": kaptener, "platser": BOATS, "ledig": ledig, "epok": 1, "borjar_om": None,
            "vilar": True, **more}


# ---------------------------------------------------------------------- sidan
@pytest.fixture
def site(tmp_path):
    root = tmp_path / "_site"
    for f in prov.FILES:
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text('x="k114.example"')
    (root / "index.html").write_text(f"<html>{prov.TITLE}</html>")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", root
    srv.shutdown()
    srv.server_close()


def test_the_page_and_what_can_be_wrong_with_it(site):
    url, root = site
    assert prov.page(url, "k114.example") == [] == prov.page(url + "/", "wss://k114.example/k114")
    assert ["pekar inte på servern" in w for w in prov.page(url, "annan.example")] == [True]
    (root / "k114.zip").write_text("x")
    (root / "worker.js").unlink()
    (root / "stil.css").write_text("")
    (root / "index.html").write_text("<title>404</title>")
    wrong = prov.page(url, None)
    assert len(wrong) == 4
    for part in ("inte klienten", "worker.js svarar 404", "stil.css är tom", "k114.zip svarar 200"):
        assert any(part in w for w in wrong), part


def test_the_page_from_before_is_not_the_new_one(site, monkeypatch):
    """Pages visar den förra sidan en stund: provet väntar tills den nya syns, och är den aldrig kommen är det ett fel."""
    url, root = site
    old, new = "a" * 40, "b" * 40
    for f in prov.STAMPED:
        (root / f).write_text(f'/* K-114 {old} */x="k114.example"')
    assert prov.page(url, "k114.example", old) == []
    assert ["bbbbbbb" in w for w in prov.page(url, "k114.example", new)] == [True] * len(prov.STAMPED)
    assert prov.run(url, None, page_wait=0.0, commit=new)[2]
    waits = []

    def deployed(s):
        waits.append(s)
        for f in prov.STAMPED:
            (root / f).write_text(f'/* K-114 {new} */x="k114.example"')
    monkeypatch.setattr(prov.time, "sleep", deployed)
    ok, _, wrong = prov.run(url, None, page_wait=60.0, commit=new)
    assert not wrong and len(waits) == 1 and "byggd ur bbbbbbb" in ok[0]


def test_the_checked_files_are_what_the_build_makes():
    """En fil som byter namn i bygget ska inte göra varje utläggning röd: namnen står i byggets källor."""
    built = "".join((ROOT / f).read_text(encoding="utf-8")
                    for f in ("web/client/bygg.mjs", "web/sim_paket.py", "web/ljud.py", "web/bygg.py"))
    for f in prov.FILES:
        name = f.rsplit("/", 1)[-1].replace("k114-32", "k114-${size}")
        assert name in built, f
    assert prov.TITLE in (ROOT / "web/client/index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------------- hälsan
def test_a_server_that_cannot_save_is_red_and_says_what_to_do():
    assert prov.judge_health(HEALTH) == ([], [])
    for h in ({**HEALTH, "tillstand": False, "las": False}, {**HEALTH, "las": False}):
        (wrong,), said = prov.judge_health(h)
        assert "installeras om för hand (docs/SERVER.md § 5)" in wrong and not said
    assert prov.judge_health(None)[0] and prov.judge_health({"ok": True})[0]


def test_the_old_version_is_only_a_warning_while_the_new_one_waits():
    old = {k: v for k, v in HEALTH.items() if k not in ("tillstand", "las")}
    assert prov.judge_health(old)[0] and not prov.judge_health(old)[1]
    assert prov.judge_health(old, waiting=True)[1] and not prov.judge_health(old, waiting=True)[0]


def test_a_new_sea_or_protocol_is_only_a_warning_while_the_new_server_waits(monkeypatch):
    a = {"omraden": [_row(k) for k in WORLD_AREAS[1:]], "kaptener": 0, "max": MAX_WORLD_BOATS}
    assert prov.judge_areas(a)[0] and not prov.judge_areas(a)[1]
    assert prov.judge_areas(a, waiting=True) == ([], [f"{WORLD_AREAS[0]} saknas i /k114/omraden"])
    a["omraden"] = [_row(k) for k in WORLD_AREAS]
    health = {**HEALTH, "proto": prov.PROTOCOL - 1}
    monkeypatch.setattr(prov, "read_json", lambda url: health if url.endswith("/halsa") else a)
    monkeypatch.setattr(prov, "Bot", None)                              # boten går aldrig in
    for waiting in (True, False):
        ok, said, wrong = prov.run(None, "k114.example", waiting=waiting, server_wait=0.0)
        assert [f"protokoll {prov.PROTOCOL - 1}" in t for t in (said if waiting else wrong)] == [True]
        assert not (wrong if waiting else said)


def test_the_server_says_whether_it_can_save(tmp_path):
    (tmp_path / "fil").write_text("")
    assert Server(data=tmp_path).health()["tillstand"] is True
    srv = Server(data=tmp_path / "fil" / "k114")                        # ingen mapp går att göra där
    assert (srv.health()["tillstand"], srv.health()["las"]) == (False, False)


# ---------------------------------------------------------------------- havet
def test_the_bot_chooses_a_free_sea_without_captains():
    rows = [_row("karibien", 2), _row("clyde", 0, ledig=False), _row("nord3", ny=True), _row("norska")]
    a = {"omraden": rows, "kaptener": 2, "max": MAX_WORLD_BOATS}
    assert prov.choose(a) == ["norska", "nord3", "karibien"]            # aldrig ett hav utan en ledig plats
    assert prov.choose({**a, "kaptener": MAX_WORLD_BOATS}) == []
    rows[3]["vilar"] = False                                            # en frånvarande kaptens båt i ett hav som står
    assert prov.choose(a) == ["nord3", "karibien"]
    rows[3]["borjar_om"] = "havet"                                      # … men den är inte med i det nya havet
    assert prov.choose(a) == ["nord3", "norska", "karibien"]
    # staben väljer (UT9): boten går in som ny eller van, bara där havet duger, helst ett tomt
    staff = {"ny": [{"hav": "karibien"}, {"hav": "norska"}], "van": [{"hav": "norska"}]}
    assert prov.sent_to(a | {"staben": staff}) == [("norska", False), ("karibien", True)]
    assert prov.sent_to(a | {"staben": staff | {"van": [{"hav": "clyde"}]}}) == [("karibien", True)]
    assert prov.sent_to(a | {"staben": {"ny": [], "van": []}}) == prov.sent_to(a) == []
    assert prov.judge_areas(a) == ([], [])
    assert "clyde" in prov.judge_areas({**a, "omraden": rows[:1]})[0][0]
    assert "tjänstens fil" in prov.judge_areas({**a, "max": 8})[1][0]


def test_a_sea_with_only_absent_captains_boats_is_not_free(tmp_path):
    srv = Server(data=tmp_path)
    assert all(r["ledig"] for r in srv.areas.status()["omraden"])
    a = Area("norska", area_path(tmp_path, "norska"), seed=5, now=0.0)
    for i in range(BOATS):
        a.enter(i, new_key())
        a.leave(i, grace=False)
        a.save()
        row = next(r for r in srv.areas.status()["omraden"] if r["nyckel"] == "norska")
        assert row["ledig"] is (i < BOATS - 1)
    assert "plats_fran" not in row and "owners" not in row


def test_a_sea_that_stands_still_with_an_absent_captain_in_it_is_left_alone(tmp_path):
    srv = Server(data=tmp_path)

    def row():
        return next(r for r in srv.areas.status()["omraden"] if r["nyckel"] == "norska")
    assert row()["vilar"] is True                                       # ett nytt hav
    a = Area("norska", area_path(tmp_path, "norska"), seed=5, now=0.0)
    a.save()
    assert row()["vilar"] is True                                       # bara lediga båtar
    a.enter(1, new_key())
    a.leave(1, grace=False)
    a.save()
    assert row()["ledig"] is True and row()["vilar"] is False
    assert "norska" not in prov.choose(srv.areas.status())
    path = tmp_path / "omraden" / "norska.lage.json"
    before = {k: v for k, v in json.loads(path.read_text()).items() if k != "vilar"}
    path.write_text(json.dumps(before))
    assert row()["vilar"] is False                                      # ett läge från före fältet: någon har en båt där
    a.room.rest(0)
    a.save()
    assert row()["vilar"] is True and "norska" in prov.choose(srv.areas.status())


# ---------------------------------------------------------------------- boten
@pytest.mark.slow
def test_the_bot_plays_and_leaves_no_boat_behind(lobby, monkeypatch, capsys):  # noqa: F811
    addr, srv, root = lobby
    srv.choose_sea = False                                              # som den riktiga: staben väljer havet
    made = []
    real = prov.Bot
    monkeypatch.setattr(prov, "Bot", lambda url: made.append(real(url)) or made[-1])
    monkeypatch.setenv("GITHUB_ACTIONS", "1")
    monkeypatch.setattr(prov, "PLAY_S", 3.0)
    assert prov.main(["--server", f"ws://{addr}"]) == 0
    out = capsys.readouterr().out
    assert "starpom hade befälet" in out and "::" not in out and addr not in out
    assert made[0].connections <= prov.MAX_CONNECTIONS < granser.CONNECTIONS_PER_MIN     # A1:s gränser gällde
    # Områdets process skriver sista "ut" först när den märkt att anslutningen stängts, strax efter att provet är klart.
    for _ in range(100):
        rows = [r for r in recent(root) if r["slag"] in ("in", "ut", "overgiven", "skott")]
        if len(rows) >= 4:
            break
        time.sleep(0.1)
    assert [r["slag"] for r in rows] == ["in", "ut", "in", "ut"]
    for _ in range(100):
        if not srv.areas.health()["omraden"]:
            break
        threading.Event().wait(0.1)
    row = next(r for r in srv.areas.status()["omraden"] if r["nyckel"] == rows[0]["omrade"])
    assert row["ledig"] and row["kaptener"] == 0
    summary = json.loads((root / "omraden" / f"{row['nyckel']}.lage.json").read_text())
    assert not summary["owners"]                                      # platsen är fri igen


@pytest.mark.slow
def test_no_from_the_limits_is_a_warning_and_a_broken_world_is_red(lobby, monkeypatch):  # noqa: F811
    addr, srv, _ = lobby
    srv.choose_sea = False                                              # som den riktiga: staben väljer havet
    monkeypatch.setattr(granser, "KEYS_PER_NET", 0)
    ok, said, wrong = prov.run(None, f"ws://{addr}", play_s=1.0)
    assert not wrong and any("boten gick inte in" in s and "samma adress" in s for s in said)
    monkeypatch.setattr(granser, "KEYS_PER_NET", 3)

    async def broken(*a, **k):
        raise RuntimeError("trasigt")
    monkeypatch.setattr(srv.areas, "enter", broken)
    ok, said, wrong = prov.run(None, f"ws://{addr}", play_s=1.0)
    assert len(wrong) == 1 and "släpptes inte in" in wrong[0]


@pytest.mark.slow
def test_the_bot_leaves_no_boat_on_a_server_with_another_protocol(lobby, monkeypatch):  # noqa: F811
    """En äldre server säger inte protokollet i hälsan: boten ser det först i hälsningen, när båten redan är dess."""
    addr, srv, root = lobby
    srv.choose_sea = False                                              # som den riktiga: staben väljer havet
    real = srv.health
    monkeypatch.setattr(srv, "health", lambda: {k: v for k, v in real().items() if k != "proto"})
    monkeypatch.setattr(prov, "PROTOCOL", prov.PROTOCOL + 1)
    ok, said, wrong = prov.run(None, f"ws://{addr}", waiting=True, play_s=1.0)
    assert not wrong and any("servern har protokoll" in s for s in said)
    for _ in range(100):
        if not srv.areas.health()["omraden"]:
            break
        threading.Event().wait(0.1)
    area = next(r["omrade"] for r in recent(root) if r["slag"] == "in")
    assert not json.loads((root / "omraden" / f"{area}.lage.json").read_text())["owners"]
    assert prov.run(None, f"ws://{addr}", play_s=1.0)[2]                # väntar den inte är det ett fel


def test_no_server_is_red_and_no_address_only_a_warning(monkeypatch):
    monkeypatch.delenv("K114_SERVER", raising=False)
    ok, said, wrong = prov.run(None, "ws://127.0.0.1:9", server_wait=0.0)
    assert wrong == ["servern svarar inte på /k114/halsa"]
    assert prov.main([]) == 0
    assert prov.base_url("k114.example") == "wss://k114.example/k114" == prov.base_url("wss://k114.example/k114/")
    assert AREA_FULL in prov.FULL and set(WORLD_AREAS)


# ---------------------------------------------------------------------- arbetsflödet
def test_the_probe_runs_last_and_without_ssh():
    text = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    job = text.split("\n  prov:\n", 1)[1]
    assert "needs: [server, deploy]" in job and "kalibrering/utlaggningsprov.py" in job
    assert "secrets." not in job and "ssh -" not in job and "vars.K114_SERVER" in job
    assert "ny: ${{ steps.skicka.outputs.ny }}" in text and "needs.server.outputs.ny != 'ja'" in job
    sha = "${{ github.event.workflow_run.head_sha || github.sha }}"
    assert f"COMMIT: {sha}" in job and '--commit "$COMMIT"' in job
    assert f"K114_COMMIT: {sha}" in text.split("\n  build:\n", 1)[1].split("\n  sparprov:\n", 1)[0]
