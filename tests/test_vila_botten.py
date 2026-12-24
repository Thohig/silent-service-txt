"""En båt på botten som väcks ur vilan (`Sea.wake`): den ligger kvar, och måste den undan har den lättat (S5, granskningen
av utläggning 7: den flyttades varje gång, svävade på det gamla djupet och räknades som på botten)."""
import math
import random

import pytest

from sim.area import AREAS
from sim.events import ReportDelivered
from sim.game import Game
from sim.geo import distance
from sim.ice import ceiling
from sim.scenario.varld import world_patrol_room
from sim.sea import RETURN_CLEAR_NM, RETURN_KEEL_M, Sea
from sim.seabed import bottom_clutter


_patched = []


def bottom(w, depth):
    """En annan botten i havet. Havsbotten är densamma i alla havets världar (cachad): den läggs tillbaka efter testet."""
    object.__setattr__(w.env.seabed, "depth_at", depth)
    _patched.append(w.env.seabed)


@pytest.fixture(autouse=True)
def _same_bottom():
    yield
    while _patched:
        object.__delattr__(_patched.pop(), "depth_at")


class Lying:
    """Två båtar i ett hav; den andra (`g`) ligger på botten i (x, y), har lämnat över och vilar. Inga fiender nära."""

    def __init__(self, key="karibien", seed=2, at=None):
        scs = world_patrol_room(random.Random(seed), AREAS[key], boats=2)
        self.sea = Sea(scs[0].world)
        self.other, self.g = (Game(sc, seed=seed, sea=self.sea) for sc in scs)
        self.w, self.boat = self.sea.world, self.g.boat
        self.heard = []
        self.g.bus.subscribe(ReportDelivered, lambda e: self.heard.append(e.report))
        sb, n = self.w.env.seabed, int(self.w.size_nm)
        if self.w.env.ice is not None:                  # i spelet når ingen botten under isen (875 m som grundast)
            bottom(self.w, lambda x, y: 200.0)
        x, y = at(self) if at else next((x, y) for x in range(4, n - 4) for y in range(4, n - 4) if 60 < sb.depth_at(x, y) < 250)
        for v in self.w.enemy_ships:                    # långt undan: bara det testet lägger nära prövas
            v.state.x, v.state.y = x + 100.0, y
        self.other.boat.state.x, self.other.boat.state.y = x + 60.0, y
        st, sys = self.boat.state, self.boat.sys
        self.g.command("starpom har befälet")
        st.x, st.y = x, y
        st.halt()
        st.depth = st.ordered_depth = sb.depth_at(x, y)
        sys.on_bottom = sys.bottom_contact = True
        self.at = (st.x, st.y, st.depth)
        self.sea.rest(1)

    def foe_near(self, nm=1.0):
        v = next(iter(self.w.enemy_ships), self.other.boat)     # under isen: den andra kaptenens båt
        v.state.x, v.state.y = self.at[0] + nm, self.at[1]
        return v

    def back(self):
        self.sea.wake(1)
        self.g.command("gå centralen")
        for _ in range(20):
            self.other.tick(), self.g.tick()
        return next(r.text for r in self.heard if r.type == "xo.handback")

    def water(self):
        return self.w.env.seabed.depth_at(self.boat.state.x, self.boat.state.y)


def _wreck(lying):
    return next((v.x, v.y) for v in lying.w.env.seabed.wrecks if v.x > 0)


@pytest.mark.parametrize("key, at", [("karibien", None), ("karibien", _wreck), ("clyde", None), ("nord3", None)],
                         ids=["botten", "vrak", "clyde", "is"])
def test_a_boat_on_the_bottom_stays_there(key, at):
    b = Lying(key, at=at)
    text = b.back()
    st, hidden = b.boat.state, bottom_clutter(b.w, b.boat)
    assert (st.x, st.y, st.depth) == b.at and b.boat.sys.on_bottom and hidden > 0
    assert "flyttat" not in text and "lättat" not in text and b.boat.sys.hull == 1.0


@pytest.mark.parametrize("key, at", [("karibien", None), ("karibien", _wreck), ("nord3", None)], ids=["botten", "vrak", "is"])
def test_moved_for_a_ship_it_has_left_the_bottom(key, at):
    b = Lying(key, at=at)
    foe = b.foe_near()
    b.sea.wake(1)
    st, sys = b.boat.state, b.boat.sys
    assert distance(st.x, st.y, foe.state.x, foe.state.y) >= RETURN_CLEAR_NM
    assert not (sys.on_bottom or sys.settle or sys.bottom_contact)
    assert 0 < st.depth <= b.water() - RETURN_KEEL_M and st.ordered_depth <= st.depth
    if b.w.env.ice is not None:
        assert st.depth > ceiling(b.w.env.ice, st.x, st.y, st.course)
    b.g.command("gå centralen")
    for _ in range(20):
        b.other.tick(), b.g.tick()
    text = next(r.text for r in b.heard if r.type == "xo.handback")
    assert "lättat från botten och flyttat båten" in text and "undan från andra fartyg" in text
    assert sys.hull == 1.0 and not sys.bottom_contact


def test_where_the_water_is_shallower_the_boat_goes_shallower():
    """Grundare vatten runt om: förut fanns ingen plats alls, och båten låg kvar bredvid fartyget."""
    b = Lying()
    bottom(b.w, lambda x, y: b.at[2] if math.hypot(x - b.at[0], y - b.at[1]) < 0.2 else 70.0)
    b.foe_near()
    b.sea.wake(1)
    st = b.boat.state
    assert (st.x, st.y) != b.at[:2] and st.depth == st.ordered_depth == 70.0 - RETURN_KEEL_M


def test_moved_for_the_depth_starpom_does_not_blame_other_ships():
    b = Lying()
    b.boat.sys.on_bottom = b.boat.sys.bottom_contact = False        # svävar strax över botten
    b.boat.state.depth = b.boat.state.ordered_depth = b.at[2] - 5
    text = b.back()
    assert "till djupare vatten" in text and "andra fartyg" not in text and "lättat" not in text


def test_an_older_save_with_a_move_still_to_tell():
    b = Lying()
    b.foe_near()
    b.sea.wake(1)
    from sim.stations.starpom import FirstOfficer
    xo = b.g.station(FirstOfficer)
    del xo.moved_why                                    # sparat före fältet
    b.g.command("gå centralen")
    for _ in range(20):
        b.other.tick(), b.g.tick()
    assert any("undan från andra fartyg" in r.text for r in b.heard if r.type == "xo.handback")


@pytest.mark.parametrize("leak", [False, True], ids=["vatten", "läcka"])
def test_a_waterlogged_boat_is_not_lifted_over_deep_water(leak):
    """Granskningen av rättelsen: tung och utan fart lades den över djupt vatten och sjönk förbi krossdjupet."""
    b = Lying()
    bottom(b.w, lambda x, y: b.at[2] if math.hypot(x - b.at[0], y - b.at[1]) < 0.5 else 2000.0)
    if leak:
        b.boat.sys.leak_rate = 0.4                      # vattnet har inte hunnit in än
    else:
        b.boat.sys.dmg.water[4] = b.boat.sys.dmg.water[5] = 15.0
        b.boat.sys.flooding = b.boat.sys.dmg._flood_seen = 30.0
    b.foe_near()
    text = b.back()
    for _ in range(280):
        b.other.tick(), b.g.tick()
    st = b.boat.state
    assert (st.x, st.y, st.depth) == b.at and b.boat.sys.on_bottom and not b.boat.sunk
    assert "lättat" not in text and "flyttat" not in text


@pytest.mark.parametrize("flooding", [0.0, 30.0])
def test_an_older_save_hovering_but_counted_as_on_the_bottom(flooding):
    b = Lying(seed=21)
    st, sys = b.boat.state, b.boat.sys
    st.depth = st.ordered_depth = b.at[2] - 30          # så lämnade den gamla väckningen den
    sys.flooding = flooding
    b.sea.wake(1)
    assert (sys.on_bottom, sys.bottom_contact) == ((True, True) if flooding else (False, False))
    assert (st.x, st.y, st.depth) == (*b.at[:2], b.at[2] - 30)
