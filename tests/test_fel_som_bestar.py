"""Ett fel som består i sparfilen (granskningens S2): havet öppnas ur kopian före, och ingen båt försvinner."""
import json
import time

import pytest

from server import omrade, sparande
from server.omrade import FALL_NEAR_S, Area, area_path
from server.spelare import new_key, owner

HOUR = 3600.0


class Hav:
    """Ett område med verklig tid som provet ställer (`clock`), för kopiornas ålder."""

    def __init__(self, root, monkeypatch):
        self.root, self.t = root, time.time() - 10 * HOUR
        monkeypatch.setattr(sparande, "_now", lambda: self.t)

    def open(self, key="nord3"):
        self.area = Area(key, area_path(self.root, key), 3)
        return self.area

    def enter(self, c, key=None, **kw):
        key = key or new_key()
        frames = self.area.enter(c, key, **kw)
        assert not [t for _, k, t in frames if k == "e"], frames
        return key

    def play(self, s):
        for _ in range(s):
            for g in self.area.room.games:
                if g.sea.games.index(g) not in g.sea.resting:
                    g.tick()

    def save(self, hours=0.0):
        self.t += hours * HOUR
        self.area.save()

    def fall(self):
        """Som i `_serve`: minns fallet, spara, och processen är borta. En minut senare går någon in igen."""
        self.area.fell()
        self.save()
        self.t += 60


def _seat(a, key):
    return a.owners.index(owner(key))


@pytest.fixture
def hav(tmp_path, monkeypatch):
    return Hav(tmp_path, monkeypatch)


def test_the_first_fall_keeps_the_newest_and_the_second_goes_back(hav, tmp_path):
    a = hav.open()
    k = hav.enter(1)
    hav.play(30)
    hav.save()                                      # tar den första kopian
    good = a.room.games[0].world.time
    hav.play(30)
    hav.fall()
    a = hav.open()
    assert a.went_back is None and a.room.games[0].world.time == good + 30      # ett enstaka fel: det nyaste
    hav.enter(1, k)
    hav.fall()
    main = area_path(tmp_path, "nord3").read_bytes()
    copies = {p.name for p in a.store.backups()}
    a = hav.open()
    assert a.went_back is not None and a.room.games[0].world.time == good
    assert a.owners.count(owner(k)) == 1 and copies <= {p.name for p in a.store.backups()}
    kept = list((tmp_path / "omraden" / "arkiv").glob("nord3-fallen-*"))
    assert len(kept) == 1 and sparande.read(kept[0])["sea"] == json.loads(__import__("gzip").decompress(main))["sea"]
    hav.enter(1, k)
    hav.play(30 + FALL_NEAR_S + 10)                 # förbi stället: minnet städas
    hav.save()
    assert a.store.read_fall() is None
    assert hav.open().went_back is None


def test_a_fault_that_is_in_the_copy_too_takes_the_one_before(hav):
    a = hav.open()
    k = hav.enter(1)
    times = []
    for _ in range(3):
        hav.play(10)
        hav.save(1.1)
        times.append(a.room.games[0].world.time)
    for want in (None, times[2], times[1], times[0]):
        if want is not None:
            assert a.room.games[0].world.time == want
        hav.enter(1, k) if want is not None else None
        hav.fall()
        a = hav.open()
        if want is None:
            hav.enter(1, k)
            hav.fall()
            a = hav.open()
    assert a.went_back is None and _seat(a, k) >= 0         # inga äldre kopior: det som är, som förut


def test_no_boat_is_lost_or_doubled_when_the_copy_is_older(hav):
    a = hav.open()
    stays, leaves = hav.enter(1), hav.enter(2)
    hav.play(20)
    hav.save()
    names = {k: a.room.games[_seat(a, k)].scenario.boat_name for k in (stays, leaves)}
    a.leave(2)
    a.give_up(owner(leaves))                        # han har en båt i ett annat hav nu
    comes = hav.enter(3)
    n = _seat(a, comes)
    a.room.games[n].boat.sys.hull = 0.6
    names[comes] = a.room.games[n].scenario.boat_name
    a.posts["x1"] = {"id": "x1", "owner": "f" * 64, "bag": {"name": "K-1", "to": "norska"}}
    hav.play(10)
    hav.fall()
    a = hav.open()
    assert "x1" in a.posts
    hav.enter(1, stays)
    hav.fall()
    a = hav.open()
    assert a.went_back is not None and "x1" in a.posts
    assert owner(leaves) not in a.owners and sorted(o for o in a.owners if o) == sorted((owner(stays), owner(comes)))
    for k in (stays, comes):
        g = a.room.games[_seat(a, k)]
        assert g.scenario.boat_name == names[k] and not g.over
    assert a.room.games[_seat(a, comes)].boat.sys.hull == pytest.approx(0.6)
    hav.enter(1, stays), hav.enter(3, comes)
    hav.play(60)
    hav.save()
    assert sorted(o for o in hav.open().owners if o) == sorted((owner(stays), owner(comes)))


def test_a_boat_that_cannot_be_packed_gives_its_captain_a_new_one(hav, monkeypatch):
    from sim.scenario import inpassering
    hav.open()
    hav.enter(1)
    hav.play(10)
    hav.save()
    late = hav.enter(2)
    hav.fall()
    a = hav.open()
    hav.fall()

    def broken(g):
        raise RuntimeError("trasig")
    monkeypatch.setattr(inpassering, "rebuilt", broken)
    a = hav.open()
    assert a.went_back is not None and owner(late) in a.owners
    hav.enter(2, late)
    hav.play(5)


def test_a_fall_far_from_the_last_one_starts_the_count_over(hav):
    a = hav.open()
    k = hav.enter(1)
    hav.play(10)
    hav.save()
    hav.fall()
    a = hav.open()
    hav.enter(1, k)
    hav.play(FALL_NEAR_S + 20)
    hav.fall()
    assert a.store.read_fall()["i_rad"] == 1 and hav.open().went_back is None


def test_the_fall_file_may_be_broken(hav):
    a = hav.open()
    hav.enter(1)
    hav.save()
    a.store.fall_path.write_text("[1")
    assert hav.open().went_back is None
    assert omrade.FALLS_BACK == 2
