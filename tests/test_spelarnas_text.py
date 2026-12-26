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


WORD = "zqxvord"                                  # ett ord som inget annat i havet har


def _run(g, seconds):
    got = []
    for _ in range(seconds):
        got += [(r.t_due, r.type, r.text) for r in g.tick()]
    return got


def _text(state) -> str:
    return json.dumps(state, ensure_ascii=False).lower()


def _patrol(seed=3):
    from sim.net import Room
    return Room.scenario("karibien", seed).games[0]


@pytest.mark.parametrize("orders", [
    (f"kurs mott {WORD}",),                                                     # frågan "Menade ni …?" och förslagen som getts
    (f"kurs mott {WORD}", "ja"),
    (f"begärr {WORD}",),
    (f"kurs 090, {WORD}",),                                                     # citatet i rapporten som väntar
    ("starpom har befälet", f"kurs mot {WORD}"),                                # per telefon till starpom
    ("starpom har befälet", f"kurs mot {WORD}, fart 5"),
    *(("starpom has the conn", f"{order} {WORD}{rest}") for order in ("course for", "steer to", "make for", "go to") for rest in ("", ", speed 5")),
])
def test_a_captains_word_is_in_no_saved_sea(orders):
    g = _patrol()
    for text in orders:
        g.command(text)
        for wait in (0, 1, 2, 6, 60):                                           # genast, medan svaret är på väg, och efteråt
            _run(g, wait)
            assert WORD not in _text(g.sea.to_state()), (text, wait)
            assert WORD not in "".join(g.sea.state_text()).lower(), (text, wait)


@pytest.mark.parametrize("phone", [False, True])
@pytest.mark.parametrize("wait", [0, 2, 30])
def test_the_saved_question_still_knows_the_place(phone, wait):
    """Sparat medan frågan står: `ja` styr dit efter inläsningen, som i havet som gick vidare."""
    from sim.game import Game
    g = _patrol()
    place = next(iter(g.knowledge.waypoints))
    if phone:
        g.command("starpom har befälet")
    g.command(f"kurs mott {place}")
    _run(g, wait)
    h = Game.from_state(json.loads(json.dumps(g.sea.to_state())))
    out = []
    for x in (g, h):
        got = _run(x, 30)
        asked = x.active_suggestion()
        x.command("ja")
        out.append((got, asked, _run(x, 120), x.boat.state.ordered_course, _text(x.sea.to_state())))
    assert out[0] == out[1]
    assert out[0][1][0] == f"kurs mot {place}".lower() and any(t == "nav.steer" for _, t, _ in out[0][2])


def test_the_game_goes_on_the_same_after_an_unknown_place():
    """Bara citatet i svaret som väntade när havet sparades är borta."""
    from sim.game import Game
    for text in (f"kurs mot {WORD}", f"kurs mott {WORD}", f"kurs 090, {WORD}"):
        g = _patrol()
        g.command(text)
        h = Game.from_state(json.loads(json.dumps(g.sea.to_state())))
        a, b = _run(g, 900), _run(h, 900)
        assert [x[:2] for x in a] == [x[:2] for x in b], text
        assert all(WORD in x[2] for x, y in zip(a, b) if x != y) and sum(x != y for x, y in zip(a, b)) <= 1, text
        assert _text(g.sea.to_state()) == _text(h.sea.to_state()), text


def test_a_place_typed_carelessly_is_remembered_by_its_own_name():
    g = _patrol()
    place = next(n for n in g.knowledge.waypoints if len(n) > 5).lower()
    assert g.own_words(f"kurs mot {place[:6]} {WORD}") == f"kurs mot {place}"
    assert g.own_words(f"kurs mot {WORD}, fart 5") == f"kurs mot {UNREADABLE}, fart 5"
    for same in (f"kurs mot {place}", f"Kurs mot {place.title()}", "kurs 090, fart 5; djup 60", "eld S-1", "begär norska havet"):
        assert g.own_words(same) == same, same


def _older(monkeypatch):
    """Ett hav som en version före rättelsen sparade det, med ordet överallt där den hade det, och en plats som besättningen känner."""
    from sim.orders import UNREADABLE as DOTS
    from sim.reports import Report
    from sim.stations.navigation import SteerTo
    from sim.stations.starpom import FirstOfficer
    g = _patrol()
    place = next(iter(g.knowledge.waypoints))
    g.command("starpom har befälet")
    _run(g, 60)
    xo = g.station(FirstOfficer)
    bad = f"kurs mot {WORD}"
    g.suggested_at |= {bad: g.now - 5, f"begär {WORD}": 1, f"kurs mot {DOTS}": 3, f"kurs mot {place}, fart 5": 2}
    g.question = (bad, g.now)
    g.suggestion = (bad, f'Kapten? Menade ni "{bad}"?', g.now)
    g._ordered[SteerTo] = (SteerTo(WORD), g.now)
    xo.phone_orders = {"course": (g.now, bad), "speed": (g.now, "fart 5")}
    call = {"kind": "phone_order", "who": "Sonar", "proposed": "kurs 090", "why": {"type": "x", "data": {}}, "ordered": bad, "clock": "19.00"}
    xo.pending = [call]
    for n, (typ, data) in enumerate([("order.did_you_mean", {"text": f"kurs mott {WORD}", "order": bad}), ("nav.steer.none", {"name": WORD, "known": [place]}),
                                     ("order.unknown", {"reason": f'förstod inte "{WORD} \"å\""'}), ("xo.call", {"reasons": [call]})]):
        g.queue.submit(Report(g.now + 3 + n, "Navigatör", typ, data, role="navigator", kind="suggest" if n == 0 else "info"))
    monkeypatch.delattr(Report, "_save_state")
    state = json.loads(json.dumps(g.sea.to_state()))
    monkeypatch.undo()
    assert _text(state).count(WORD) >= 12
    return state, place


def test_the_words_an_older_version_left_in_the_sea_are_struck_in_the_archive(monkeypatch):
    from sim.game import Game
    state, place = _older(monkeypatch)
    file = {"journal": [[1, 0, 0, "order", f"kurs mot {WORD}"]], "marks": [], "sea": state}
    for order in (file, dict(reversed(file.items()))):                          # havet sist, som servern skriver det, och först
        raw = json.dumps(order, separators=(",", ":")).encode()
        for data in (raw, gzip.compress(raw)):
            out, n = sparande._stripped(data)
            assert n > 8 and sparande._stripped(out) == (out, 0)                # en gång räcker
            new = json.loads(gzip.decompress(out) if data is not raw else out)
            assert WORD not in _text(new) and f"kurs mot {place}, fart 5".lower() in _text(new)
    assert [o["c"] for o in new["sea"]["objects"]] == [o["c"] for o in state["objects"]]
    assert sum(a != b for a, b in zip(new["sea"]["objects"], state["objects"])) <= 8      # bara spelet, starpom och rapporterna
    _run(Game.from_state(new["sea"]), 60)                                       # det går att öppna och spela


@pytest.mark.parametrize("key", ["karibien", "clyde", "nord3", "norska"])
def test_a_sea_without_the_captains_words_is_archived_as_it_is(tmp_path, key):
    from sim import own_words
    a = Area(key, area_path(tmp_path, key), seed=3, now=0.0)
    a.enter(1, new_key())
    g = a.room.games[a.conns[1].n]
    for text in ("starpom har befälet", f"kurs mot {next(iter(g.knowledge.waypoints), 'x')}", "kurs 100, fart 6"):
        g.command(text)
    _run(g, 30)
    text = "".join(g.sea.state_text())
    assert own_words.strip(text) == (text, 0)


def test_an_older_sea_forgets_the_words_when_it_is_opened(monkeypatch):
    from sim.game import Game
    state, place = _older(monkeypatch)
    g = Game.from_state(state)
    assert WORD not in _text(g.sea.to_state()) and f"kurs mot {place}, fart 5" in g.suggested_at
    _run(g, 60)
    assert WORD not in _text(g.sea.to_state())


def _before(monkeypatch):
    """Spelet som det var före rättelsen: det minns, frågar om och sparar ordern som kaptenen skrev den."""
    from sim.game import Game
    from sim.reports import Report
    from sim.patrullogg import PatrolLog
    monkeypatch.setattr(Game, "own_words", lambda self, text: text)
    monkeypatch.setattr(PatrolLog, "report", lambda *a: None)       # loggen fanns inte då (LB1)
    monkeypatch.delattr(Report, "_save_state")


def _forgotten(state) -> None:
    """Ordet är borta ur en sådan fil, både struken (arkivet) och öppnad."""
    from sim import own_words
    from sim.game import Game
    text = json.dumps(state, separators=(",", ":"))
    out, _ = own_words.strip(text)
    assert WORD in text.lower() and WORD not in out.lower() and own_words.strip(out) == (out, 0)
    for s in (json.loads(out), state):
        g = Game.from_state(s)
        assert WORD not in _text(g.sea.to_state())
        said = _run(g, 60)
        assert WORD not in str(said).lower() and WORD not in _text(g.sea.to_state())


@pytest.mark.parametrize("typ", ["order.did_you_mean", "xo.call", "xo.orderly"])
def test_an_older_sea_saved_the_second_the_report_was_said_loses_the_words(monkeypatch, typ):
    """Rapporten som just levererats (`Game._due_now`) har sin färdiga text."""
    from sim.reports import Report
    from sim.stations.starpom import FirstOfficer
    g = _patrol()
    with monkeypatch.context() as m:
        _before(m)
        if typ != "order.did_you_mean":
            call = {"kind": "phone_order", "who": "Sonar", "proposed": "kurs 090", "ordered": f"kurs mot {WORD}", "clock": "19.00"}
            if typ == "xo.orderly":                                             # samtalet väntar också på svar: en delad dict
                g.command("starpom har befälet")
                _run(g, 30)
                g.station(FirstOfficer).pending = [call]
            g.queue.submit(Report(g.now + 2, "Starpom", typ, {"reasons": [call]}, role="xo"))
        else:
            g.command(f"kurs mott {WORD}")
        while not any(r.type == typ for r in g.tick()):
            assert g.now < 60
        (r,) = [r for r in g._due_now if r.type == typ]
        assert WORD in r.text.lower()
        state = json.loads(json.dumps(g.sea.to_state()))
    _forgotten(state)


def test_an_older_sea_with_the_question_waiting_behind_an_alarm_loses_the_words(monkeypatch):
    """Frågan väntar i `Game.held` medan larmet står, och ställs när havet öppnats."""
    from sim.game import Game
    g = _patrol()
    with monkeypatch.context() as m:
        _before(m)
        g.suggestion, g.suggestion_alarm = ("djup 120", "Djup 120!", g.now), True
        g.command(f"kurs mott {WORD}")
        _run(g, 9)
        assert g.held is not None and WORD in g.held.data["order"]
        state = json.loads(json.dumps(g.sea.to_state()))
    _forgotten(state)
    h = Game.from_state(state)
    assert "order.did_you_mean" in [t for _, t, _ in _run(h, 60)] and f"kurs mot {UNREADABLE}" in h.suggested_at


def test_an_older_sea_loses_the_words_in_the_first_officers_note(monkeypatch):
    """Starpom ringer om ett förslag mot telefonordern: samtalet, svaret och lappen på skrivbordet säger den."""
    from sim.stations.starpom import FirstOfficer
    g = _patrol()
    place = next(iter(g.knowledge.waypoints))
    with monkeypatch.context() as m:
        _before(m)
        g.command("starpom har befälet")
        _run(g, 60)
        g.command(f"kurs mot {place[:5]} {WORD}")
        xo = g.station(FirstOfficer)
        _, ordered = xo.phone_orders["course"]
        assert WORD in ordered
        xo._wake("question", {"kind": "phone_order", "who": "Sonar", "proposed": "kurs 090", "why": None, "ordered": ordered, "clock": "19.01"})
        ringing = json.loads(json.dumps(g.sea.to_state()))
        g.command("svara")
        _run(g, 60)
        assert any(WORD in text.lower() for _, text in xo.notes)
        later = json.loads(json.dumps(g.sea.to_state()))
    for state in (ringing, later):
        _forgotten(state)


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
