"""Sparandet på servern (`server/sparande.py`, planens M5.5): packad fil, säkerhetskopior, och epoken som slutar när
havets tid är slut eller vid en driftsättning som inte går att migrera."""
import gzip
import json

import pytest

from server import omrade, sparande
from server.omrade import Area, area_path
from server.spelare import new_key, owner


class _Clock:
    """Verklig tid åt sparandet (`sparande._now`)."""

    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = _Clock()
    monkeypatch.setattr(sparande, "_now", c)
    return c


def _cmd(text):
    return json.dumps({"op": "command", "a": [text]})


def test_the_file_is_packed_and_written_whole(tmp_path):
    path = tmp_path / "omraden" / "x.json.gz"
    state = {"a": [1, 2.5, "å"], "b": None}
    n = sparande.write(path, state)
    data = path.read_bytes()
    assert data[:2] == b"\x1f\x8b" and n == len(data) and json.loads(gzip.decompress(data)) == state
    assert sparande.read(path) == state
    plain = tmp_path / "y.json"
    plain.write_text(json.dumps(state))                      # en opackad fil från före 5.5 läses också
    assert sparande.read(plain) == state
    assert sorted(p.name for p in path.parent.iterdir()) == ["x.json.gz"]
    plain.write_bytes(data[:len(data) // 2])                  # en halv fil: ett läsfel, inget annat
    with pytest.raises(sparande.READ_ERRORS):
        sparande.read(plain)


def test_a_sea_that_fails_halfway_through_encoding_leaves_no_temporary_file(tmp_path):
    from sim.state import StateError
    path = tmp_path / "omraden" / "x.json.gz"
    sparande.write_parts(path, ['{"a": ', "1}"])
    before = path.read_bytes()

    def parts():
        yield '{"a": ' + "x" * 100_000                      # en bit hinner skrivas innan fältet som inte går att spara
        raise StateError("fältet går inte att spara")
    with pytest.raises(StateError):
        sparande.write_parts(path, parts())
    assert sorted(p.name for p in path.parent.iterdir()) == ["x.json.gz"]   # ingen halv .tmp kvar
    assert path.read_bytes() == before                      # och den gamla filen står kvar


def test_backups_are_spaced_and_the_newest_are_kept(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    store = sparande.Store(path, "karibien")
    store.save({"n": 0})
    assert [sparande.read(p) for p in store.backups()] == [{"n": 0}]
    clock.t += 60
    store.save({"n": 1})                                     # för tätt: ingen ny kopia
    assert len(store.backups()) == 1 and sparande.read(path) == {"n": 1}
    for n in range(2, 2 + sparande.BACKUPS + 3):
        clock.t += sparande.BACKUP_EVERY_S
        store.save({"n": n})
    kept = store.backups()
    assert len(kept) == sparande.BACKUPS
    assert [sparande.read(p)["n"] for p in kept] == list(range(n, n - sparande.BACKUPS, -1))   # nyast först
    clock.t += 1
    store.save({"n": "efter"})
    assert sparande.read(kept[0])["n"] == n                  # kopian står kvar: filen skrevs om med en ny
    assert all(p.stat().st_ino != path.stat().st_ino for p in store.backups())   # ingen kopia är huvudfilen på disken


def test_an_area_reads_an_unpacked_file_from_before_and_packs_it(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(omrade, "EPOCH", 1)                  # filen är från kodens första epok, som migreringen skriver
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    key = new_key()
    a.enter(1, key)
    a.leave(1)
    state = a.to_state()
    del state["epoch"], state["code_epoch"], state["former"], state["why"]
    state["version"] = 2                                     # som 5.4 sparade: opackad, utan epok
    legacy = path.parent / "karibien.json"
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text(json.dumps(state))
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 3 and b.epoch == 1 and b.owners[0] == owner(key)
    assert len(b.store.backups()) == 1                       # kopian när området öppnades, packad
    b.save()
    assert not legacy.exists() and sparande.read(path)["version"] == omrade.VERSION


def test_an_unreadable_file_is_read_from_the_newest_backup_that_works(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    key = new_key()
    a.enter(1, key)
    a.message(1, _cmd("kurs 123"))
    a.leave(1)
    a.save()
    clock.t += sparande.BACKUP_EVERY_S
    a.save()
    newest = a.store.backups()[0]
    assert newest.stat().st_ino != path.stat().st_ino        # en riktig kopia: en skada på huvudfilen når den inte
    whole = path.read_bytes()
    path.write_bytes(whole[:len(whole) // 2])                # en halv fil (en disk som fallerat): gzip-huvudet är helt
    assert path.read_bytes()[:2] == b"\x1f\x8b" and newest.read_bytes() != path.read_bytes()
    with pytest.raises(sparande.READ_ERRORS):
        sparande.read(path)
    newest.unlink()
    newest.write_bytes(b"\x1f\x8b trasig")                    # den nyaste kopian är också trasig
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 3 and b.epoch == 1 and b.owners[0] == owner(key)
    assert b.room.games[0].status().ordered_course == 123
    assert not path.exists() and [p.name.split("-")[1] for p in (path.parent / "arkiv").iterdir()] == ["olasbar"]
    b.save()
    assert sparande.read(path)["seed"] == 3


def test_a_deploy_that_cannot_migrate_ends_the_epoch_and_the_old_captains_are_told_once(tmp_path, clock, monkeypatch):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    key, other = new_key(), new_key()
    a.enter(1, key)
    a.leave(1)
    a.save()
    clock.t += sparande.BACKUP_EVERY_S
    a.save()
    assert len(a.store.backups()) == 2

    monkeypatch.setattr(omrade, "EPOCH", omrade.EPOCH + 1)   # en ändring i sim/ som inte går att migrera
    clock.t += 60
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 9 and b.epoch == 2 and b.why == "driftsattning" and b.former == {owner(key): "driftsattning"}
    assert not path.exists() and b.store.backups() == []
    (arch,) = (path.parent / "arkiv").iterdir()
    assert arch.name.startswith("karibien-epok1-") and len(list(arch.iterdir())) == 3     # filen och kopiorna
    hello = json.loads(b.enter(2, other)[0][2])["hello"]
    assert hello["epoch"] == 2 and "epoch_end" not in hello                   # en ny spelare: inget att säga
    hello = json.loads(b.enter(3, key)[0][2])["hello"]
    assert hello["epoch_end"] == "driftsattning" and hello["new_boat"] and b.former == {}
    b.leave(3)
    b.save()
    c = Area("karibien", path, seed=10, now=0.0)                             # samma epok i koden: går vidare
    assert c.room.seed == 9 and c.epoch == 2 and c.former == {}
    assert "epoch_end" not in json.loads(c.enter(4, key)[0][2])["hello"]     # bara en gång


def test_a_sea_the_code_cannot_read_ends_the_epoch_when_no_backup_can_be_read(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    key = new_key()
    a.enter(1, key)
    a.leave(1)
    state = a.to_state()
    state["sea"]["objects"][0]["c"] = "sim.borta:Klass"     # en klass som koden inte längre har
    a.store.save(state)
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 9 and b.epoch == 2 and b.former == {owner(key): "driftsattning"} and b.why == "driftsattning"


def test_old_epochs_are_archived_and_only_the_latest_are_kept(tmp_path, clock):
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    for epoch in range(1, sparande.ARCHIVED_EPOCHS + 3):
        store.save({"epoch": epoch})
        clock.t += 1
        assert store.end_epoch(epoch) is not None and store.files() == [] and store.backups() == []
    assert store.epochs() == list(range(3, sparande.ARCHIVED_EPOCHS + 3))
    assert store.end_epoch(99) is None                       # inget att arkivera


def _saved_area(path, clock, key):
    """Ett område med nyckelns båt, sparat två gånger med en timme emellan (två kopior)."""
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, key)
    a.message(1, _cmd("kurs 123"))
    a.leave(1)
    a.save()
    clock.t += sparande.BACKUP_EVERY_S
    a.save()
    return a


@pytest.mark.parametrize("bad", [
    {"format": "k114-omrade", "version": 1, "seats": [{"claimed": True, "starpom": False}]},   # utan token
    "utan code_epoch",
    "platserna är inga",
])
def test_a_file_with_the_wrong_shape_is_read_from_a_backup(tmp_path, clock, bad):
    path = area_path(tmp_path, "karibien")
    key = new_key()
    a = _saved_area(path, clock, key)
    if bad == "utan code_epoch":
        bad = a.to_state()
        del bad["code_epoch"]
    elif bad == "platserna är inga":
        bad = a.to_state()
        bad["seats"] = [None] * len(bad["seats"])
    sparande.write(path, bad)                                # går att läsa, men har fel form
    b = Area("karibien", path, seed=9, now=0.0)              # förut KeyError/TypeError: området gick inte att öppna
    assert b.room.seed == 3 and b.epoch == 1 and b.owners[0] == owner(key)
    assert b.room.games[0].status().ordered_course == 123


def test_a_file_with_the_wrong_shape_and_no_backup_starts_a_new_epoch(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    sparande.write(path, {"format": "k114-omrade", "version": 3, "seats": "inga"})
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 9 and b.epoch == 2 and b.why == "driftsattning" and b.former == {}


def test_a_version_3_file_keeps_its_former_captains_with_the_reason(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    a = Area("karibien", path, seed=3, now=0.0)
    state = a.to_state()
    state.update(version=3, former=["a" * 64], why="havet")    # som 5.5 sparade: en lista och ett skäl
    sparande.write(path, state)
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 3 and b.former == {"a" * 64: "havet"}


def test_a_captain_away_for_two_epochs_is_still_told(tmp_path, clock, monkeypatch):
    path = area_path(tmp_path, "karibien")
    key, other = new_key(), new_key()
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, key)
    a.leave(1)
    a.save()
    monkeypatch.setattr(omrade, "EPOCH", omrade.EPOCH + 1)   # epok 1 slutar vid en driftsättning
    b = Area("karibien", path, seed=9, now=0.0)
    b.enter(2, other)                                        # en annan kapten i epok 2; den förste är borta
    b.leave(2)
    b.room.games[0].world.end("patrol_end")                  # epok 2:s hav tar slut
    b.save()
    c = Area("karibien", path, seed=10, now=0.0)
    assert c.epoch == 3 and c.why == "havet"
    assert c.former == {owner(key): "driftsattning", owner(other): "havet"}   # förut bara epok 2:s ägare
    hello = json.loads(c.enter(3, key)[0][2])["hello"]
    assert hello["epoch_end"] == "driftsattning" and owner(key) not in c.former
    assert json.loads(c.enter(4, other)[0][2])["hello"]["epoch_end"] == "havet"


def test_the_world_starts_over_when_a_new_player_comes_after_the_sea_ended(tmp_path, clock):
    path = area_path(tmp_path, "karibien")
    key, newcomer = new_key(), new_key()
    a = Area("karibien", path, seed=3, now=0.0)
    a.enter(1, key)                                          # kaptenen stannar och ser slutet
    world = a.room.games[0].world
    world.sea_end = world.time + 2                           # havets tid tar slut
    for t in range(1, 6):
        a.frame(float(t))                                    # förut gick havet utan slut här (`Sea._ready`)
    assert world.outcome is not None and a.room.games[0].over and world.time == 2
    (_, kind, why), = a.enter(2, newcomer)                   # kaptenen får läsa slutrapporten (7.8)
    assert kind == "e" and why == omrade.SEA_ENDING.format(n=15) and list(a.conns) == [1]
    a.ended_t -= omrade.RESTART_AFTER_S
    out = a.enter(2, newcomer)
    assert (1, "e", omrade.SEA_OVER) in out
    (hello,) = [json.loads(t)["hello"] for c, kind, t in out if c == 2 and kind == "o" and '"hello"' in t]
    assert hello["epoch"] == 2 and hello["new_boat"] and "epoch_end" not in hello
    assert a.epoch == 2 and a.why == "krigsslut" and a.room.games[0].world.outcome is None and a.room.seed != 3
    assert list(a.conns) == [2] and a.former == {owner(key): "krigsslut"}
    (arch,) = (path.parent / "arkiv").iterdir()
    assert arch.name.startswith("karibien-epok1-")
    assert sparande.read(arch / path.name)["sea"]                          # den gamla världen sparad i arkivet
    a.leave(1)                                               # lobbyn stänger den gamla anslutningen: inget händer
    a.frame(2.0)
    hello = json.loads(a.enter(3, key)[0][2])["hello"]
    assert hello["epoch_end"] == "krigsslut" and hello["new_boat"] and hello["epoch"] == 2
    a.leave(2)
    a.leave(3)
    a.save()
    b = Area("karibien", path, seed=11, now=0.0)
    assert b.epoch == 2 and b.room.seed == a.room.seed and b.room.games[0].world.outcome is None


def test_the_sea_stops_when_the_last_boat_in_it_ends_while_the_others_rest(tmp_path, clock):
    """`Sea._ready`: förut steg världen utan slut när den enda båten i havet slutade och de lediga vilade."""
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, new_key())
    game = a.room.games[0]
    game.world.end("patrol_end", boat=game.boat.id)          # båtens egen patrull slut, havet går vidare
    for t in range(1, 4):
        a.frame(float(t))
    assert game.over and game.world.outcome is None and game.world.time <= 2
