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
    assert sparande.read(kept[0])["n"] == n                  # kopian är en hård länk: filen skrevs om med en ny


def test_an_area_reads_an_unpacked_file_from_before_and_packs_it(tmp_path, clock):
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
    newest.write_bytes(b"\x1f\x8b trasig")                    # den nyaste kopian är också trasig
    path.write_bytes(path.read_bytes()[:1000])               # en halv fil (en disk som fallerat)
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

    monkeypatch.setattr(omrade, "EPOCH", 2)                  # en ändring i sim/ som inte går att migrera
    clock.t += 60
    b = Area("karibien", path, seed=9, now=0.0)
    assert b.room.seed == 9 and b.epoch == 2 and b.why == "driftsattning" and b.former == [owner(key)]
    assert not path.exists() and b.store.backups() == []
    (arch,) = (path.parent / "arkiv").iterdir()
    assert arch.name.startswith("karibien-epok1-") and len(list(arch.iterdir())) == 3     # filen och kopiorna
    hello = json.loads(b.enter(2, other)[0][2])["hello"]
    assert hello["epoch"] == 2 and "epoch_end" not in hello                   # en ny spelare: inget att säga
    hello = json.loads(b.enter(3, key)[0][2])["hello"]
    assert hello["epoch_end"] == "driftsattning" and hello["new_boat"] and b.former == []
    b.leave(3)
    b.save()
    c = Area("karibien", path, seed=10, now=0.0)                             # samma epok i koden: går vidare
    assert c.room.seed == 9 and c.epoch == 2 and c.former == []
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
    assert b.room.seed == 9 and b.epoch == 2 and b.former == [owner(key)] and b.why == "driftsattning"


def test_old_epochs_are_archived_and_only_the_latest_are_kept(tmp_path, clock):
    store = sparande.Store(area_path(tmp_path, "karibien"), "karibien")
    for epoch in range(1, sparande.ARCHIVED_EPOCHS + 3):
        store.save({"epoch": epoch})
        clock.t += 1
        assert store.end_epoch(epoch) is not None and store.files() == [] and store.backups() == []
    assert store.epochs() == list(range(3, sparande.ARCHIVED_EPOCHS + 3))
    assert store.end_epoch(99) is None                       # inget att arkivera
