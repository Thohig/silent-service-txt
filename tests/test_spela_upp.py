"""Felsökningen i världen (planens V3): kaptenens `fel` antecknas i områdets sparfil, och `kalibrering/spela_upp.py`
spelar upp området ur filen med rummets journal och får samma rapporter som servern (tests/test_state.py-principen)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from server import sparande
from server.omrade import VERSION, Area, area_path, migrate
from sim.events import ReportDelivered
from sim.net import MARK_REPLY, MARK_WORD, MARKS_KEPT, Room, mark_text

ROOT = Path(__file__).resolve().parents[1]
KEY = "spelarens-nyckel-0123456789"
KEY2 = "spelarens-nyckel-abcdefghij"


def _tool():
    sys.path.insert(0, str(ROOT / "kalibrering"))
    spec = importlib.util.spec_from_file_location("spela_upp", ROOT / "kalibrering" / "spela_upp.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["spela_upp"] = mod
    spec.loader.exec_module(mod)
    return mod


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


class _Clock:
    def __init__(self):
        self.now = 0.0

    def run(self, area, game_s):
        g = area.room.games[0]
        end = g.now + game_s
        while g.now < end:
            self.now += 2.0
            for c in list(area.conns):
                area.touch(c)                    # kaptenerna är vid skärmen (planens A3: annars starpom efter 20 min)
            area.frame(self.now)


class _Reports:
    """Rapporterna per båt från och med nu (en klass, inte en lambda)."""

    def __init__(self, room):
        self.room = room
        self.got: dict[str, list] = {}
        for g in room.games:
            g.bus.subscribe(ReportDelivered, _Got(self, g))


class _Got:
    def __init__(self, reports, g):
        self.r, self.g = reports, g

    def __call__(self, e):
        self.r.got.setdefault(self.g.boat.id, []).append((self.g.now, e.report.type, e.report.data))


def test_the_word_and_its_text():
    assert mark_text("fel") == "" and mark_text("  FEL sonar hör inget ") == "sonar hör inget"
    assert mark_text("felaktig kurs") is None and mark_text("kurs 090") is None


def test_the_word_and_the_reply_go_to_the_client():
    ord_ = json.loads((ROOT / "web" / "client" / "src" / "ord.json").read_text(encoding="utf-8"))
    assert ord_["fel"] == {"ord": MARK_WORD, "svar": MARK_REPLY}


def test_fel_is_noted_in_the_area_and_saved_at_once(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    clock = _Clock()
    a.message(1, _cmd("tid 10"))
    clock.run(a, 60)
    g = a.room.games[0]
    out = a.message(1, _cmd("fel sonar säger inget om jagaren"))
    push = json.loads(out[0][2])["push"]
    assert push["noted"] == 1                                       # svaret: antecknat, inget annat
    assert not any(e.get("_typ") == "ReportDelivered" for e in push["ev"] if isinstance(e, dict))
    state = sparande.read(path)                                     # sparat genast
    assert state["version"] == VERSION
    [m] = state["marks"]
    assert m["text"] == "sonar säger inget om jagaren" and m["boat"] == 0 and m["t"] == g.now
    assert m["clock"] == g.clock_str() and m["id"] == g.boat.id
    assert [r[3] for r in state["journal"]][-1] == "fel"
    [copy] = sparande.Store(path, "karibien").marked()               # läget när det skrevs
    assert sparande.read(copy)["marks"] == [m]
    a.message(1, _cmd("fel"))                                       # inom 30 s: med nästa sparning
    assert a.room.marks[-1]["text"] == "" and len(sparande.read(path)["marks"]) == 1
    assert len(sparande.Store(path, "karibien").marked()) == 1
    out = a.message(1, _cmd("kurs 090"))                            # en vanlig order: ingen markering, i journalen
    assert "noted" not in json.loads(out[0][2])["push"]
    assert a.room.journal[-1][3:] == ["order", "kurs 090"]


def test_marks_are_capped_and_only_areas_keep_them(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=5, now=0.0)
    a.enter(1, KEY)
    for i in range(MARKS_KEPT + 5):
        a.room.note(0, f"nr {i}")
    assert len(a.room.marks) == MARKS_KEPT and a.room.marks[0]["text"] == "nr 5"
    room = Room.scenario("ovning-kort", 3)                          # ensamspelet och rummen sparas inte: en order
    room.take()
    room.seats[0].handle(_cmd("fel något"))
    assert room.marks is None and room.journal is None and room.seats[0].noted == 0


def test_mark_zero_is_an_error_not_the_last_mark(tmp_path):
    """`--fel 0` gav den sista markeringen (`marks[-1]`); de räknas från 1 i `--lista` (V3-granskningen)."""
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    a.room.note(0, "första")
    a.room.note(0, "andra")
    a.save()
    with pytest.raises(up.UppError, match="från 1"):
        up.plan(path, 0)
    assert up.plan(path, 1)[2]["text"] == "första" and up.plan(path, -1)[2]["text"] == "andra"


def test_the_mark_is_checked_when_the_replay_starts_in_its_own_copy(tmp_path):
    """`--fel N` utan `--fore` börjar i markeringens kopia, där raden `fel` redan står: markeringen prövas mot
    startläget genast (förut prövades den aldrig, V3-granskningen)."""
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    a.message(1, _cmd("tid 10"))
    _Clock().run(a, 30)
    a.message(1, _cmd("fel här"))
    lines: list[str] = []
    up.main([str(path), "--fel", "1", "--tyst"], out=lines.append)
    assert sum("FEL «här» — följer sparfilen" in ln for ln in lines) == 1, lines


def test_an_area_saved_before_the_journal_is_migrated(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=5, now=0.0)
    a.enter(1, KEY)
    a.save()
    old = sparande.read(path)
    for k in ("journal", "journal_seq", "marks", "sea_s"):
        old.pop(k, None)
    old["version"] = 4
    st = migrate(old)
    assert st["version"] == VERSION and st["journal"] == [] and st["marks"] == [] and st["journal_seq"] == 0
    sparande.write(path, old)
    b = Area("karibien", path, seed=5, now=0.0)
    assert b.room.journal == [] and b.room.marks == []


@pytest.mark.slow
def test_the_replay_plays_the_same_reports_as_the_server(tmp_path):
    """Två kaptener, order, en markering, en som går (starpom, sedan vilan), en ny som kommer: uppspelningen ur
    kopian vid markeringen ger samma rapporter per båt som servern gav, och båtarna ligger där den sista filen säger."""
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=11, now=0.0)
    clock = _Clock()
    a.enter(1, KEY)
    a.enter(2, KEY2)
    a.message(1, _cmd("tid 10"))
    a.message(2, _cmd("tid 10"))
    clock.run(a, 240)
    a.message(1, _cmd("kurs 090"))
    a.message(2, _cmd("fel plottet tappade S-1"))
    live = _Reports(a.room)                                         # från markeringen
    a.message(2, _cmd("djup 120"))
    clock.run(a, 120)
    a.leave(2)                                                      # starpom, och efter REST_AFTER_S vilan
    clock.run(a, 1100)
    a.message(1, _cmd("fart 12"))
    a.enter(3, "en-tredje-spelares-nyckel-00")                      # en ny båt går in i havet
    a.message(3, _cmd("tid 10"))
    clock.run(a, 300)
    a.message(3, _cmd("avbryt patrullen bekräftat"))               # den båten slutar …
    a.leave(3)
    a.owners = [o or "0" * 64 for o in a.owners]                    # … och ingen båt är ledig: en ny i dess ställe
    a.enter(4, "en-fjarde-spelares-nyckel-000")
    new = a.room.games[2]
    assert new.boat.id == "OWN3-2"
    new.bus.subscribe(ReportDelivered, _Got(live, new))
    a.message(4, _cmd("kurs 270"))
    clock.run(a, 200)
    a.save()
    kinds = {r[3] for r in a.room.journal}
    assert {"in", "ut", "starpom", "vila", "order", "fel", "takt", "ny"} <= kinds

    lines: list[str] = []
    rp = up.main([str(path), "--fel", "1", "--tyst"], out=lines.append)
    text = "\n".join(lines)
    assert "uppspelningen följer servern" in text, text
    got: dict[str, list] = {}
    for _, t, r, bid in rp.reports:
        got.setdefault(bid, []).append((t, r.type, r.data))
    assert got.keys() == live.got.keys()
    for bid in live.got:
        assert got[bid] == live.got[bid], bid


@pytest.mark.slow
def test_the_replay_keeps_the_language_of_a_captain_already_aboard(tmp_path):
    """En felstavad engelsk order blir en fråga bara för den som spelar på engelska: också när startfilen sparades med
    kaptenen ombord, och raden om språket står före den."""
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=13, now=0.0)
    clock = _Clock()
    a.enter(1, KEY, sprak="en")
    a.enter(2, KEY2)
    a.message(1, _cmd("time 10"))
    clock.run(a, 60)
    a.save()
    early = path.read_bytes()
    live = _Reports(a.room)
    a.message(1, _cmd("coarse 200"))                                # "Menade ni course 200?"
    a.message(2, _cmd("coarse 200"))                                # den svenske: ingen gissning
    clock.run(a, 30)
    a.message(1, _cmd("ja"))
    clock.run(a, 120)
    a.message(1, _cmd("fel provet"))
    a.save()
    store = sparande.Store(path, "karibien")
    for p in store.marked():
        p.unlink()
    (store.copies / "karibien-20000101-000000-000.json.gz").write_bytes(early)
    lines: list[str] = []
    rp = up.main([str(path), "--fel", "-1", "--fore", "2m", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), lines
    kurser = [round(g.boat.state.ordered_course) for g in a.room.games[:2]]
    assert [round(g.boat.state.ordered_course) for g in rp.room.games[:2]] == kurser
    assert kurser[0] == 200 and kurser[1] != 200, kurser
    assert live.got


@pytest.mark.slow
def test_the_replay_from_an_earlier_copy_reaches_the_mark_where_it_was_written(tmp_path):
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=12, now=0.0)
    clock = _Clock()
    a.enter(1, KEY)
    a.message(1, _cmd("tid 10"))
    clock.run(a, 120)
    a.save()                                                        # ett område sparas under spelet
    t0 = a.room.games[0].now                                        # i tid 10 kan steget gå en sekund förbi
    early = tmp_path / "tidig.json.gz"
    early.write_bytes(path.read_bytes())
    a.message(1, _cmd("kurs 200"))
    clock.run(a, 300)
    a.message(1, _cmd("fel båten girar inte"))
    clock.run(a, 60)
    a.save()
    store = sparande.Store(path, "karibien")
    for p in store.marked():                                        # bara den tidiga och den sista bredvid
        p.unlink()
    (store.copies / "karibien-20000101-000000-000.json.gz").write_bytes(early.read_bytes())
    lines: list[str] = []
    up.main([str(path), "--fel", "-1", "--fore", "2m", "--tyst"], out=lines.append)
    text = "\n".join(lines)
    assert f"från t={t0:.0f}" in text and "FEL «båten girar inte» — följer sparfilen" in text, text
    assert "uppspelningen följer servern" in text
    lines = []
    up.main([str(path), "--lista"], out=lines.append)
    assert any("fel 1: B1" in ln and "båten girar inte" in ln for ln in lines)


@pytest.mark.slow
def test_the_replay_follows_a_boat_left_for_another_sea(tmp_path):
    """H2: starpoms erbjudanden till en ny spelare, och en båt som lämnas för ett annat hav, står i journalen."""
    from server.spelare import owner
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=13, now=0.0)
    clock = _Clock()
    a.enter(1, KEY, offers=["rundtur", "manöverprov"], staff={"skal": "Staben behöver er i Karibien."})
    a.enter(2, KEY2)
    clock.run(a, 60)
    a.message(2, _cmd("fel här börjar det"))
    live = _Reports(a.room)
    clock.run(a, 60)
    a.give_up(owner(KEY))
    clock.run(a, 200)
    a.save()
    assert {"erbjud", "staben", "lamnad", "ny"} <= {r[3] for r in a.room.journal}
    lines: list[str] = []
    rp = up.main([str(path), "--fel", "1", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), lines
    got: dict[str, list] = {}
    for _, t, r, bid in rp.reports:
        got.setdefault(bid, []).append((t, r.type, r.data))
    for bid in live.got:
        assert got[bid] == live.got[bid], bid
