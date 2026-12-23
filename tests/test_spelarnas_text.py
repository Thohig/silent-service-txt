"""Det kaptenerna skriver (SP1, docs/SERVER.md § 3): texten sparas bara så länge havets uppspelning behöver den, arkivet har
den inte, `fel`-texten är kort, och händelseloggens rader är borta efter 30 dygn."""
import gzip
import json
import os
import time

import pytest

from server import admin, handelser, omrade, sparande
from server.app import Server
from server.handelser import EventLog
from server.omrade import Area, area_path
from server.spelare import new_key
from sim.net import MARK_CHARS
from sim.orders import UNREADABLE, split_orders
from tests.test_spela_upp import _Clock, _cmd, _Reports, _tool

DAY = 86400.0
SECRET = "Anna bor i Lund 5"                      # något en kapten kan råka skriva på orderraden


@pytest.fixture
def real(monkeypatch):
    """Verklig tid åt sparandet."""
    class T:
        t = 1_800_000_000.0
    monkeypatch.setattr(sparande, "_now", lambda: T.t)
    return T


def _all_text(root) -> dict:
    """Allt i filerna under `root`, uppackat."""
    out = {}
    for p in root.rglob("*"):
        if p.is_file():
            data = p.read_bytes()
            out[str(p.relative_to(root))] = (gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data).decode()
    return out


def _orders(state):
    return [r[4] for r in state["journal"] if r[3] == "order"]


def test_text_that_is_no_order_is_not_kept():
    from sim.net import Room
    reg = Room.scenario("ovning-kort", 3).games[0].registry
    for same in ("kurs 090", "djup 60, fart 5", "kurs 90 och fart 4; djup 80", "ja", "kusr 090", "Kurs 090 "):
        assert reg.readable(same) == same, same              # en order, nästan en, eller en som besättningen frågar om
    assert reg.readable(SECRET) == UNREADABLE
    assert reg.readable(f"kurs 090, {SECRET}") == f"kurs 090; {UNREADABLE}"
    assert reg.readable(UNREADABLE) == UNREADABLE
    # fria ord efter en order: bara de den känner står kvar
    world = Room.scenario("karibien", 3).games[0].registry
    for same in ("begär norska havet", "begär uppdrag spaning", "förslag sonar", "ladda tub 7 SET-53", "begär omplacering B-130", "kurs mot kuba"):
        assert world.readable(same) == same, same
    for text, kept in ((f"begär {SECRET}", "begär …"), (f"begär uppdrag {SECRET}", "begär uppdrag …"), ("förslag anna", "förslag …"),
                       ("ladda tub 7 anna", "ladda tub 7 …"), (f"begärr {SECRET}", "begärr …"),
                       (f"kurs 090, begär {SECRET}", "kurs 090; begär …")):
        assert world.readable(text) == kept and world.readable(kept) == kept, text
        for a, b in zip(split_orders(text), split_orders(kept)):                # samma order, så uppspelningen går som förut
            x, y = world.parse(a), world.parse(b)
            assert type(x) is type(y) and getattr(x, "reason", x) == getattr(y, "reason", y), text


def test_the_sea_does_not_remember_the_words_of_a_refused_course():
    from sim.net import Room
    room = Room.scenario("karibien", 3)
    g = room.games[0]
    g.command(f"kurs mot {SECRET}")
    g.command(f"kurs 090, {SECRET}")
    for _ in range(60):                                                         # citatet i svaret är borta när det är läst
        g.tick()
    text = json.dumps(g.sea.to_state(), ensure_ascii=False).lower()
    assert SECRET.lower() not in text and "steerto" in text


def test_the_journal_forgets_the_orders_older_than_the_oldest_copy(tmp_path, real):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, new_key())
    a.message(1, _cmd("kurs 111"))
    a.save()                                                 # den första kopian: ordern före den behövs inte
    assert len(a.store.backups()) == 1
    for n in range(sparande.BACKUPS + 4):
        real.t += sparande.BACKUP_EVERY_S
        a.message(1, _cmd(f"djup {60 + n}"))
        a.save()
    state = sparande.read(path)
    assert len(a.store.backups()) == sparande.BACKUPS
    orders = _orders(state)
    assert orders[0] is None and orders[-1] == f"djup {60 + sparande.BACKUPS + 3}"
    kept = [o for o in orders if o is not None]
    assert sparande.BACKUPS - 1 <= len(kept) <= sparande.BACKUPS + 1
    # Varje kopia går att spela upp till den sista filen: ingen order efter den är struken.
    for copy in a.store.backups():
        seq = sparande.read(copy)["journal_seq"]
        assert all(r[4] is not None for r in state["journal"] if r[3] == "order" and r[0] > seq), copy.name
    b = Area("karibien", path, seed=4, now=0.0)              # efter en omstart minns området var kopiorna börjar
    assert b.saves == a.saves and b.saves
    b.enter(1, new_key())
    real.t += 31 * DAY                                       # en vecka utan sparning: kopiorna är för gamla
    b.save()
    assert all(o is None for o in _orders(sparande.read(path)))


def test_old_copies_are_aged_out_but_the_newest_stay(tmp_path, real):
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    for n in range(6):
        store.save({"n": n})
        store.mark_copy()
        real.t += sparande.BACKUP_EVERY_S
    assert len(store.backups()) == 6 and len(store.marked()) == 6
    real.t += sparande.TEXT_KEPT_S
    assert store.oldest_start() == real.t - sparande.COPY_TEXT_S
    store.save({"n": 9})
    assert [sparande.read(p)["n"] for p in store.backups()] == [9, 5, 4] and store.marked() == []
    assert store.oldest_start() == real.t


def test_no_order_is_kept_longer_than_thirty_days_in_a_sea_that_is_opened(tmp_path, real):
    """De tre nyaste kopiorna står kvar hur gamla de än är, men utan text; och en ny kopia av en gammal fil är lika gammal som den."""
    path = area_path(tmp_path, "karibien")
    first = real.t
    a = _written(path, real)                                                    # order, en kopia vid `fel`, två säkerhetskopior
    n = len(a.store.backups())
    real.t = first + 20 * DAY
    b = Area("karibien", path, seed=4, now=0.0)                                 # öppnas: en ny kopia av den gamla filen
    assert len(b.store.backups()) == n + 1 and len(b.store.marked()) == 1
    for p in b.store.backups() + b.store.marked():
        state = json.loads(gzip.decompress(p.read_bytes()))
        assert state["sea"] and set(_orders(state)) <= {None} and SECRET not in json.dumps(state, ensure_ascii=False), p.name
    b.save()
    assert set(_orders(sparande.read(path))) <= {None}
    # Ett hav som bara öppnas ibland: aldrig en order äldre än 30 dygn någonstans, och kopiorna går att öppna
    given = {}
    for k in range(12):
        real.t += 7 * DAY
        c = Area("karibien", path, seed=5, now=0.0)
        c.enter(1, new_key())
        c.message(1, _cmd(f"djup {60 + k}"))
        given[f"djup {60 + k}"] = real.t
        c.save()
        for p in c.store.candidates() + c.store.marked():
            for o in _orders(sparande.read(p)):
                assert o is None or real.t - given[o] <= sparande.TEXT_KEPT_S, (p.name, o)
    assert len(c.store.backups()) >= sparande.BACKUPS_KEPT


def test_a_copy_is_cleaned_once_and_the_main_file_is_never_touched(tmp_path, real, monkeypatch):
    path = area_path(tmp_path, "karibien")
    a = _written(path, real)
    whole = path.read_bytes()
    real.t += 16 * DAY
    store = sparande.Store(path, "karibien")
    link = store.backup(0.0)                                                    # en hård länk till huvudfilen
    assert path.read_bytes() == whole and link.read_bytes() != whole
    assert sparande.read(link)["sea"] == sparande.read(path)["sea"] and a is not None
    monkeypatch.setattr(sparande, "_stripped", lambda data: pytest.fail("läst en gång till"))
    store._age_out()


def test_an_area_from_before_loses_the_long_text(tmp_path):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, new_key())
    a.message(1, _cmd("kurs 090"))
    a.room.note(0, "x")
    state = a.to_state()
    del state["sparade"]
    long = "å" * 500
    state["marks"][0]["text"] = long
    [r for r in state["journal"] if r[3] == "fel"][0][4] = long
    sparande.write(path, state)
    b = Area("karibien", path, seed=4, now=0.0)
    assert b.room.seed == 3 and b.saves == []
    b.save()
    assert "å" * (MARK_CHARS + 1) not in _all_text(tmp_path)["omraden/karibien.json.gz"]
    assert sparande.read(path)["marks"][0]["text"] == "å" * MARK_CHARS
    b.room.note(0, "ö" * 500)
    assert b.room.marks[-1]["text"] == b.room.journal[-1][4] == "ö" * MARK_CHARS


def _written(path, real):
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, new_key())
    a.message(1, _cmd("kurs 123"))
    a.message(1, _cmd(f"fel {SECRET}"))
    a.leave(1)
    a.save()
    real.t += sparande.BACKUP_EVERY_S
    a.save()
    assert any(SECRET in t for t in _all_text(path.parent).values())
    return a


def _clean(root):
    texts = _all_text(root)
    assert texts
    for name, text in texts.items():
        assert SECRET not in text and "kurs 123" not in text, name
        state = json.loads(text)
        assert state["sea"] and set(_orders(state)) <= {None}, name
    return texts


def test_the_archive_of_an_epoch_has_no_text(tmp_path, real, monkeypatch):
    path = area_path(tmp_path, "karibien")
    a = _written(path, real)
    before = {k: v["sea"] for k, v in {p.name: sparande.read(p) for p in a.store.candidates()}.items()}
    (path.parent / "arkiv" / "karibien-epok1-x.tmp").mkdir(parents=True)       # en process som dog mitt i
    monkeypatch.setattr(omrade, "EPOCH", omrade.EPOCH + 1)
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.epoch == 2 and b.saves == []
    (arch,) = (path.parent / "arkiv").iterdir()
    assert len(_clean(arch)) == 4 and (arch / "fel").is_dir()                   # filen, två kopior och markeringens
    assert {n: sparande.read(arch / n)["sea"] for n in before} == before        # havet är orört


def test_the_archive_of_a_rebuilt_and_of_a_replaced_sea_has_no_text(tmp_path, real):
    path = area_path(tmp_path, "karibien")
    a = _written(path, real)
    whole = path.read_bytes()
    a.store.keep_rebuilt()
    assert path.read_bytes() == whole                                           # huvudfilen gäller tills vidare
    a.store.set_aside(path, "ersatt")
    assert not path.exists() and len(_clean(path.parent / "arkiv")) == 2


def test_a_file_that_cannot_be_read_is_archived_as_it_is(tmp_path, real, capsys):
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    store.save({"n": 1})
    store.path.write_bytes(b"\x1f\x8b trasig")
    dst = store.end_epoch(1)
    assert (dst / store.path.name).read_bytes() == b"\x1f\x8b trasig" and store.files() == []
    assert "arkiveras som den är" in capsys.readouterr().err
    odd = json.dumps({"sea": 1, "journal": [[1, 0, 0, "order", SECRET]], "marks": [{"text": SECRET}]}).encode()
    assert SECRET.encode() not in sparande.without_text(odd)                    # en annan ordning


def test_the_old_archives_are_cleaned_by_the_tool_and_nothing_else_is_touched(tmp_path, real, capsys):
    """`k114-admin rensa-arkiv`: arkiven från före SP1, med hårda länkar från `fore-varlden` till havet som spelas."""
    path = area_path(tmp_path, "karibien")
    a = _written(path, real)
    old = path.parent / "arkiv" / "karibien-epok1-20261201-120000-000"
    before = tmp_path / "fore-varlden" / "omraden"
    for d in (old, before, path.parent / "arkiv" / "karibien-epok2-x.tmp"):
        d.mkdir(parents=True)
        for p in a.store.candidates():
            os.link(p, d / p.name)
    bad = path.parent / "arkiv" / "karibien-olasbar-20261202-120000-000.json.gz"
    bad.write_bytes(b"\x1f\x8b trasig")
    (tmp_path / "fore-varlden" / "overfarter.json").write_text("{}")
    live = {p: p.read_bytes() for p in a.store.candidates()}
    seas = {p.name: sparande.read(p)["sea"] for p in live}
    whole = _files(tmp_path)

    def run(*argv):
        code = admin.main(["--data", str(tmp_path), "rensa-arkiv", *argv])
        return code, capsys.readouterr().out
    code, out = run()
    assert code == 1 and "Inget är ändrat" in out and "olasbar" in out and SECRET not in out
    assert _files(tmp_path) == whole
    code, out = run("--ja")
    assert code == 1 and f"ur {2 * len(live)} filer" in out
    for d in (old, before):
        assert set(_clean(d)) == set(seas) and {p.name: sparande.read(p)["sea"] for p in d.iterdir()} == seas
        assert all(p.stat().st_mtime == (path.parent / rel).stat().st_mtime for p in d.iterdir()
                   for rel in [next(q for q in live if q.name == p.name)])
    assert {p: p.read_bytes() for p in live} == live                            # havet som spelas och dess kopior
    now = _files(tmp_path)
    assert set(now) == set(whole) and {k for k in now if now[k] != whole[k]} == \
        {str((d / n).relative_to(tmp_path)) for d in (old, before) for n in seas}       # inget borta, inget annat ändrat
    bad.unlink()
    assert run("--ja") == (0, "Ingen text från kaptenerna i arkiven.\n") and run()[0] == 0


def _files(root) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_an_archived_file_cannot_be_played_past_its_orders(tmp_path, real):
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = _written(path, real)
    dst = a.store.end_epoch(1)
    with pytest.raises(up.UppError, match="journalen från rad"):
        up.main([str(dst / path.name), "--fel", "1", "--fore", "1m", "--tyst"], out=lambda _: None)


# ---------------------------------------------------------------------- uppspelningen
@pytest.mark.slow
@pytest.mark.parametrize("seed", [11, 12, 13])
def test_the_replay_is_the_same_without_the_text_that_is_no_order(tmp_path, seed):
    up = _tool()
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=seed, now=0.0)
    clock = _Clock()
    a.enter(1, new_key())
    a.message(1, _cmd("tid 10"))
    clock.run(a, 120)
    a.message(1, _cmd("fel"))
    live = _Reports(a.room)
    for text in (SECRET, "kurs 090", f"begär {SECRET}", "förslag anna", "ladda tub 7 anna", "kusr 100", "ja", "anfall", f"djup 80, {SECRET}", "hallå där", "fart 6", "nej"):
        a.message(1, _cmd(text))
        clock.run(a, 90)
    a.save()
    assert SECRET not in json.dumps(sparande.read(path), ensure_ascii=False)
    lines: list[str] = []
    rp = up.main([str(path), "--fel", "1", "--tyst"], out=lines.append)
    assert "uppspelningen följer servern" in "\n".join(lines), lines
    got = [(t, r.type, r.data) for _, t, r, bid in rp.reports if bid == a.room.games[0].boat.id]
    want = live.got[a.room.games[0].boat.id]
    assert [x[:2] for x in got] == [x[:2] for x in want]
    differ = [(g, w) for g, w in zip(got, want) if g != w]
    assert len(differ) <= 1 and all(SECRET in str(w) and UNREADABLE in str(g) for g, w in differ), differ    # bara citatet


# ---------------------------------------------------------------------- händelseloggen
def _log(root, name, *ages, now):
    p = root / "logg" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("".join(json.dumps({"tid": handelser.stamp(now - d * DAY), "slag": "in", "n": d}) + "\n" for d in ages))
    return p


def test_the_event_log_forgets_after_thirty_days(tmp_path):
    now = time.time()
    old = _log(tmp_path, "karibien.2.jsonl", 60, 45, now=now)
    mid = _log(tmp_path, "karibien.1.jsonl", 40, 31, 29, 10, now=now)
    mid.write_text("{halv\n" + mid.read_text() + "{halv också\n")
    new = _log(tmp_path, "karibien.jsonl", 5, 1, now=now)
    inode = new.stat().st_ino
    assert handelser.prune(tmp_path, "karibien", now) == 5
    assert not old.exists() and new.stat().st_ino == inode                      # den nya skrivs inte om
    assert [r["n"] for r in handelser.read(handelser.files(tmp_path, "karibien"))] == [29, 10, 5, 1]
    assert oct(mid.stat().st_mode & 0o777) == "0o600"
    assert handelser.prune(tmp_path, "karibien", now) == 0


def test_the_writer_and_the_lobby_prune_the_logs(tmp_path):
    now = time.time()
    _log(tmp_path, "karibien.jsonl", 40, now=now)
    log = EventLog(tmp_path, "karibien")
    log.write("in", omrade="karibien")                                          # den som skriver gallrar sin egen
    assert [r.get("n") for r in handelser.read(handelser.files(tmp_path, "karibien"))] == [None]
    _log(tmp_path, "clyde.jsonl", 40, 2, now=now)
    _log(tmp_path, "norska.jsonl", 40, 2, now=now)
    srv = Server(data=tmp_path)
    srv.areas.open["norska"] = object()                                         # processen går: den gallrar själv
    srv.prune_logs()
    assert [r["n"] for r in handelser.read(handelser.files(tmp_path, "clyde"))] == [2]
    assert [r["n"] for r in handelser.read(handelser.files(tmp_path, "norska"))] == [40, 2]
    srv.areas.open.clear()
    srv.prune_logs()                                                            # högst en gång i timmen
    assert len(list(handelser.read(handelser.files(tmp_path, "norska")))) == 2
