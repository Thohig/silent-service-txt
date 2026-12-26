"""Ett fel som består i sparfilen (granskningens S2): havet öppnas ur kopian före, och ingen båt försvinner."""
import json
import time

import pytest

from server import omrade, sparande
from server.omrade import FALL_NEAR_S, LOAD_HUNG_S, Area, AreaProcess, area_path
from server.spelare import new_key, owner

HOUR = 3600.0


class Hav:
    """Ett område med verklig tid som provet ställer (`t`), för kopiornas ålder. `decimals`: sekundens decimaler, alltid samma."""

    def __init__(self, root, monkeypatch, decimals=0.0):
        self.root, self.t = root, int(time.time()) - 10 * HOUR + decimals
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
        """Som i `_serve`: minns fallet, spara, och processen är borta. En minut senare går någon in igen. Fallet kommer en sekund efter
        det förra som sparades: kopians namn har bara millisekunder, så på samma tid avgjorde klockans decimaler vilken som var äldst."""
        self.t += 1
        self.area.fell()
        self.save()
        self.t += 60


def _seat(a, key):
    return a.owners.index(owner(key))


@pytest.fixture
def hav(tmp_path, monkeypatch, request):
    return Hav(tmp_path, monkeypatch, getattr(request, "param", 0.0))


# Decimalerna där kopians namn (millisekunder) är exakt (.0, .3) och där det är avrundat nedåt
DECIMALS = pytest.mark.parametrize("hav", [0.0, 0.000001, 0.0004, 0.3, 0.9996], indirect=True)


@DECIMALS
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


# ---------------------------------------------------------------------- havet hänger, och lobbyn dödar processen
def _hang(hav, t=None, opened=None, key="nord3"):
    """Lobbyn dödade havets process: t och opened som den sade dem, None: medan havet lästes in. En minut senare går någon in igen."""
    async def deliver(*_):
        pass
    p = AreaProcess(key, area_path(hav.root, key), 1, deliver)
    if t is not None:
        p.sea_t, p.opened_t = t, opened
        p.loaded.set()
    hav.t += 1                                      # efter det som sparades (som i `Hav.fall`)
    p._note_hang()
    hav.t += 60
    return p


def _played(hav, *seconds):
    """Ett hav med en kapten och en kopia i timmen; (nyckeln, havets tid i varje kopia)."""
    a, k, times = hav.open(), hav.enter(1), []
    for s in seconds:
        hav.play(s)
        hav.save(1.1)
        times.append(a.room.games[0].now)
    return k, times


def _now(a):
    return a.room.games[0].now


@DECIMALS
def test_a_fault_that_hangs_the_clock_goes_back_too(hav):
    k, (good, bad) = _played(hav, 30, 30)
    _hang(hav, bad + 12, 0)
    a = hav.open()
    assert a.went_back is None and _now(a) == bad               # en gång: det nyaste
    _hang(hav, bad + 12, bad)
    a = hav.open()                                              # två gånger på samma ställe: kopiorna från före det första
    assert a.went_back is not None and _now(a) == bad           # den nyaste kopian är samma hav
    _hang(hav, bad + 12, bad)
    a = hav.open()
    assert a.went_back is not None and _now(a) == good and _seat(a, k) >= 0
    hav.enter(1, k)
    hav.play(bad + 12 - good + FALL_NEAR_S + 10)
    hav.save()
    assert a.store.read_fall() is None


def test_two_hangs_far_apart_are_not_the_same_fault(hav):
    """Havet gick vidare förbi stället, och långt senare hängde det igen."""
    _, (t,) = _played(hav, 30)
    _hang(hav, t, 0)
    _hang(hav, t + 5 * FALL_NEAR_S, t)
    assert hav.open().store.read_fall()["i_rad"] == 1 and hav.area.went_back is None


def test_a_sea_that_hangs_while_it_is_read_is_opened_from_a_copy_without_being_read(hav, monkeypatch):
    k, (good,) = _played(hav, 30)
    late = hav.enter(2)
    name = hav.area.room.games[_seat(hav.area, k)].scenario.boat_name
    hav.area.leave(2)
    hav.play(30)
    hav.save()
    bad = _now(hav.area)
    _hang(hav), _hang(hav)
    real = omrade.Sea.from_state

    def read(state):
        sea = real(state)
        assert sea.world.time != bad, "filen som hänger lästes igen"
        return sea
    monkeypatch.setattr(omrade.Sea, "from_state", read)
    a = hav.open()
    assert a.went_back is not None and _now(a) == good
    assert a.room.games[_seat(a, k)].scenario.boat_name == name
    assert sorted(o for o in a.owners if o) == sorted((owner(k), owner(late)))      # hon kom in efter kopian: en ny båt
    hav.enter(1, k), hav.enter(2, late)
    hav.play(5)


def test_a_copy_that_hangs_too_gives_the_one_before(hav, monkeypatch):
    _, (first, second, _) = _played(hav, 10, 10, 10)
    copies = [a for a in reversed(hav.area.store.backups())]
    _hang(hav), _hang(hav)

    class Killed(BaseException):
        pass

    def hangs(state):
        raise Killed
    with monkeypatch.context() as m:
        m.setattr(omrade.Sea, "from_state", hangs)
        for _ in range(2):                                      # den nyaste kopian, och nästa
            with pytest.raises(Killed):
                hav.open()
            _hang(hav)
    a = hav.open()
    assert a.went_back == copies[0] and _now(a) == first < second


def test_a_sea_that_could_be_read_after_all_has_no_fault(hav):
    """Datorn var långsam en gång, och en gång till en annan dag."""
    _played(hav, 30)
    for _ in range(3):
        _hang(hav)
        a = hav.open()
        assert a.went_back is None and a.store.read_fall() is None


@pytest.mark.parametrize("hung", [True, False])
def test_a_fall_and_one_slow_read_long_after_are_not_the_same_fault(hav, hung):
    """Havets tid står still medan det ligger stängt: samma sekund en vecka senare säger inget om felet."""
    _, (t,) = _played(hav, 30)
    hav.play(30)
    hav.save()
    if hung:
        _hang(hav, t + 30, 0)
    else:
        hav.fall()
    before = hav.area.store.read_fall()
    hav.t += 7 * 24 * HOUR
    _hang(hav)
    a = hav.open()
    assert a.went_back is None and _now(a) == t + 30
    left = a.store.read_fall()                                  # klockans fall räknas som förut
    assert (left["hav"], left["i_rad"], left["fore"], left["hangt"]) == (before["hav"], 1, before["fore"], 0)
    _hang(hav, t + 32, t + 30)
    assert hav.open().went_back is not None


def test_one_slow_read_after_a_copy_does_not_take_an_older_one(hav):
    k, (_, _, good) = _played(hav, 30, 30, 30)
    _hang(hav, good + 5, 0), _hang(hav, good + 5, good)
    a = hav.open()
    assert a.went_back is not None and _now(a) == good
    hav.enter(1, k)
    hav.play(20)
    hav.save()
    hav.t += 7 * 24 * HOUR
    _hang(hav)
    a = hav.open()
    assert a.went_back is None and _now(a) == good + 20


def test_a_sea_that_is_over_and_hangs_while_it_is_read_gives_the_new_epoch(hav, monkeypatch):
    k, _ = _played(hav, 30)
    store, epoch = hav.area.store, hav.area.epoch
    store.write_summary({**store.read_summary(), "over": True, "forra": {"epok": epoch, "skal": "krigsslut", "datum": None}})
    _hang(hav), _hang(hav)
    monkeypatch.setattr(omrade.Sea, "from_state", lambda state: pytest.fail("filen som hänger lästes igen"))
    a = hav.open()
    assert a.epoch == epoch + 1 and a.why == "krigsslut" and owner(k) in a.former and a.store.read_fall() is None


def test_a_slow_computer_is_not_a_fault_in_the_sea():
    assert not AreaProcess._slow(omrade.HUNG_S * 1.1, int(omrade.HUNG_S / omrade.WATCH_S))
    assert AreaProcess._slow(3600.0 + omrade.HUNG_S, int(omrade.HUNG_S))        # en timmes viloläge
    assert AreaProcess._slow(LOAD_HUNG_S * 2, int(LOAD_HUNG_S))                 # lobbyns egna varv tog dubbelt så lång tid
