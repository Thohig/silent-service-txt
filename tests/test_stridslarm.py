"""Beredskap och stridslarm i två steg (SL1, `sim/stations/alert.py`): varje rad i tabellen och varje undantag."""
import random

import pytest

from sim.events import AirRadarHeard, ChargeHeard, Handover, HuntSigns, LampSeen, NuclearOrderRead, ReportDelivered, TorpedoInWater
from sim.game import Game
from sim.knowledge import ContactTrack, Waypoint
from sim.reports import Quality
from sim.scenario import default_scenario
from sim.stations import FirstOfficer, OfficerStation
from sim.stations.alert import CALM_S, STEP_S
from sim.stations.navigation import NavigationStation
from sim.stations.navigation.tasks import Attack, Follow
from sim.stations.sonar_room import SonarRoom
from sim.tma import Solution

DD, PB, SUB = "jagare, amerikansk", "patrullbåt, amerikansk", "ubåt, atomdriven"


class Sea:
    """Ett tomt hav (sanningen är borta: allt kommer ur kunskapen) med kontakter som plottet har en lösning på."""

    def __init__(self, seed=2):
        sc = default_scenario(random.Random(seed))
        w = sc.world
        w.contacts, w.ais, w.spawners = [], [], []
        self.g = Game(sc, seed=seed)
        st = self.g.boat.state
        st.speed = st.ordered_speed = 0.0
        st.depth = st.ordered_depth = 100.0
        self.g.boat.sys.auto_trim = True
        self.off = self.g.station(OfficerStation)
        self.nav = self.g.station(NavigationStation)
        self.said = []
        self.g.bus.subscribe(ReportDelivered, lambda e: self.said.append(e.report))
        self.placed: dict[str, tuple] = {}

    def place(self, d, label, nm, closing, quality=Quality.OSAKER, class_quality=Quality.GOD):
        """`d` rakt norrut på `nm` sjömil, på väg mot oss i `closing` knop."""
        self.g.knowledge.tracks[d] = ContactTrack(d, self.g.now, label, class_quality=class_quality)
        self.placed[d] = (nm, closing, quality, self.g.now)

    def run(self, s=2 * STEP_S + 10):
        for _ in range(s):
            now = self.g.now
            ex, ey = self.g.own_position_estimate()
            for d, (nm, closing, q, t0) in self.placed.items():
                r = nm - closing * (now - t0) / 3600
                self.g.knowledge.tracks[d].solution = Solution(
                    t=now, t_ref=now, state=(ex, ey + r, 0.0, -closing), x=ex, y=ey + r, course=180.0, speed=closing, range_nm=r,
                    bearing=0.0, range_sigma=0.3, course_sigma=5.0, speed_sigma=1.0, quality=q, n_obs=40, span_s=1200,
                    own_maneuvered=True, rms_residual=1.0)
            self.g.tick()
        return self

    @property
    def steps(self):
        names = {"off.ready": "beredskap", "off.battle_stations": "stridslarm"}
        return [(names[r.type], r.data.get("why")) for r in self.said if r.type in names]


READY, BATTLE = "beredskap", "stridslarm"
# minuterna räknas till 1,5 sjömil: 4,5 nm i 20 knop är nio minuter dit


@pytest.mark.parametrize("label,nm,kn,step", [
    (DD, 4.5, 20.0, (READY, "destroyer")), (DD, 2.8, 20.0, (BATTLE, "destroyer")), (DD, 6.0, 20.0, None),
    (PB, 4.5, 20.0, (READY, "patrol")), (PB, 2.8, 20.0, (BATTLE, "patrol")), (PB, 1.3, 0.0, (BATTLE, "patrol")),
    (DD, 1.3, 0.0, None),                       # jagaren ligger stilla: inte på väg mot oss
    (DD, 1.8, 3.5, None),                       # närmar sig för långsamt
    (SUB, 3.5, 0.0, (READY, "sub")), (SUB, 4.5, 0.0, None)])
def test_the_plot_gives_the_step(label, nm, kn, step):
    sea = Sea()
    sea.place("S-1", label, nm, kn)
    assert sea.run().steps == ([step] if step else [])


def test_the_words_carry_the_reason_and_the_minutes():
    sea = Sea()
    sea.place("S-1", DD, 4.5, 20.0)
    r = next(r for r in sea.run().said if r.type == "off.ready")
    assert r.text == "Kapten, vakthavande. Jagare S-1 på väg mot oss, 9 minuter. Klart till strid."
    assert not r.alarm and r.kind == "info"


def test_a_poor_solution_says_nothing():
    sea = Sea()
    sea.place("S-1", DD, 2.8, 20.0, quality=Quality.DALIG)
    assert sea.run().steps == []


def test_ready_becomes_battle_stations_at_any_time_and_then_silence():
    sea = Sea()
    sea.place("S-1", DD, 4.5, 20.0)
    sea.run(8 * 60)
    assert sea.steps == [(READY, "destroyer"), (BATTLE, "destroyer")]
    sea.g.bus.publish(HuntSigns(sea.g.now, "ping"))         # de har oss: stridslarmet är redan blåst
    assert len(sea.run().steps) == 2


def test_the_same_step_again_only_after_half_an_hour_of_calm():
    sea = Sea()
    sea.place("S-1", DD, 2.8, 20.0)
    sea.run()
    del sea.placed["S-1"], sea.g.knowledge.tracks["S-1"]
    sea.run(CALM_S - 120)
    sea.place("S-2", DD, 2.8, 20.0)
    assert len(sea.run().steps) == 1
    del sea.placed["S-2"], sea.g.knowledge.tracks["S-2"]
    sea.run(CALM_S + 60)
    sea.place("S-3", DD, 2.8, 20.0)
    assert len(sea.run().steps) == 2


@pytest.mark.parametrize("why", ["torpedo", "charges", "splash", "guns", "doors", "hunted"])
def test_battle_stations_at_once(why):
    sea = Sea()
    now, bus = sea.g.now, sea.g.bus
    match why:
        case "torpedo":
            bus.publish(TorpedoInWater(now, 1, "new", 40.0))
        case "charges":
            bus.publish(ChargeHeard(now, True, Quality.GOD, True, "sonar", 40.0))
        case "hunted":
            bus.publish(HuntSigns(now, "ping"))
        case _:
            bus.publish(HuntSigns(now, why))
    sea.run(20)
    assert sea.steps == [(BATTLE, why)]
    r = next(r for r in sea.said if r.type == "off.battle_stations")
    assert r.alarm and r.text.startswith("Boevaja trevoga! Stridslarm")


def test_charges_far_away_or_practice_are_no_battle_stations():
    sea = Sea()
    sea.g.bus.publish(ChargeHeard(sea.g.now, True, Quality.GOD, False, "sonar", 40.0))
    sea.g.bus.publish(ChargeHeard(sea.g.now, False, Quality.GOD, True, "sonar", 40.0))
    assert sea.run().steps == []


def test_aircraft_and_buoys_give_ready():
    sea = Sea()
    sea.g.bus.publish(AirRadarHeard(sea.g.now, "medel"))
    assert sea.run().steps == []
    sea.g.bus.publish(AirRadarHeard(sea.g.now, "stark"))
    assert sea.run().steps == [(READY, "air")]
    sea = Sea()
    sea.g.station(SonarRoom)._last_sound["buoy_ping"] = sea.g.now
    assert sea.run().steps == [(READY, "air")]


def test_our_own_attack_and_the_firing_position():
    sea = Sea()
    sea.place("S-1", "ytfartyg, stort", 5.0, 0.0)
    sea.nav.steer = Attack("S-1")
    sea.off._battle_watch()
    sea.nav.steer = None
    sea.run(8)
    assert sea.steps == [(READY, "attack")]
    sea.nav._attack_arrived_t = sea.g.now
    assert sea.run().steps == [(READY, "attack"), (BATTLE, "position")]


def test_no_alarm_for_an_exercise_target():
    sea = Sea()
    sea.place("S-1", "bevakningsfartyg, sovjetiskt", 5.0, 0.0)
    sea.nav.steer = Attack("S-1")
    sea.off._battle_watch()
    sea.nav.steer = None
    assert sea.run(8).steps == []


@pytest.mark.parametrize("label", ["handelsfartyg", "bevakningsfartyg, sovjetiskt", "ubåt, sovjetisk"])
def test_civilians_and_friends_are_no_threat(label):
    sea = Sea()
    sea.place("S-1", label, 2.8, 20.0)
    assert sea.run().steps == []


def test_one_of_our_boats_that_the_staff_reported_is_no_threat():
    sea = Sea()
    k = sea.g.knowledge
    ex, ey = sea.g.own_position_estimate()
    k.friendly_boats.append("K-3")
    k.waypoints["K-3"] = Waypoint("K-3", ex, ey + 3.5, 0.5, sea.g.now)
    sea.place("S-1", SUB, 3.5, 0.0)
    assert sea.run().steps == []


def test_the_boat_we_record_and_the_ship_we_follow_are_no_threat():
    sea = Sea()
    sea.g.knowledge.order_tasks = frozenset({"inspelning"})
    sea.place("S-1", "Polarisubåt, amerikansk", 2.0, 0.0)
    assert sea.run().steps == []
    sea = Sea()
    sea.place("S-1", DD, 2.8, 20.0)
    sea.nav.steer = Follow("S-1")
    assert sea.off._plot_threats() == [] and sea.off._ours(sea.g.knowledge.tracks["S-1"])


def test_in_peace_a_destroyer_that_only_follows_us_is_no_threat():
    for war, steps in ((False, []), (True, [(BATTLE, "destroyer")])):
        sea = Sea().run(5)                              # ordern är läst
        sea.g.bus.publish(NuclearOrderRead(sea.g.now, None, war, "ordern"))
        sea.place("S-1", DD, 2.8, 20.0)
        sea.g.bus.publish(LampSeen(sea.g.now, "S-1"))
        assert sea.run().steps == steps
    sea = Sea()                                         # följd, men nu faller laddningarna: larm ändå
    sea.g.bus.publish(LampSeen(sea.g.now, "S-1"))
    sea.g.bus.publish(HuntSigns(sea.g.now, "ping"))
    assert sea.run(20).steps == []
    sea.g.bus.publish(HuntSigns(sea.g.now, "splash"))
    assert sea.run(20).steps == [(BATTLE, "splash")]


def test_ready_lowers_the_time_like_a_new_contact():
    sea = Sea()
    sea.g.set_time_scale(10, "test")
    sea.place("S-1", DD, 4.5, 20.0)
    sea.run()
    assert sea.g.time_scale == 1
    sea = Sea()                                         # kaptenens egen order rör inte tiden
    sea.g.set_time_scale(10, "test")
    sea.off._raise(1, sea.g.now, "attack")
    assert sea.g.time_scale == 10


def test_starpom_rings_for_ready_and_calls_to_central_for_battle_stations():
    sea = Sea()
    xo = sea.g.station(FirstOfficer)
    sea.g.command("starpom har befälet")
    sea.run(3)
    sea.off._raise(1, sea.g.now, "air")
    sea.run(8)
    assert xo.in_command and xo.ring_t is not None
    sea.off._raise(2, sea.g.now, "torpedo")
    sea.run(8)
    assert not xo.in_command and xo.captain_at == "central"


def test_the_clock_slows_in_the_cabin_only_when_the_phone_rings():
    """Beredskapen sänkte tiden när den sades, före telefonen, och också när starpom nyss frågat och inte ringde."""
    sea = Sea()
    xo = sea.g.station(FirstOfficer)
    sea.g.command("starpom har befälet")
    sea.g.command("tid till kontakt")
    sea.run(3)
    assert sea.g.time_scale == 60
    xo._asked["alarm:off.ready"] = sea.g.now             # nyss frågat: ingen ny signal
    sea.off._raise(1, sea.g.now, "air")
    sea.run(20)
    assert xo.ring_t is None and sea.g.time_scale == 60
    xo._asked.clear()
    sea.off._ready_t = -10**9
    sea.off._raise(1, sea.g.now, "air")
    assert sea.g.time_scale == 60
    sea.run(8)
    assert xo.ring_t is not None and sea.g.time_scale == 1


def test_the_state_survives_a_save():
    sea = Sea()
    sea.place("S-1", DD, 2.8, 20.0)
    sea.run()
    g = Game.from_state(sea.g.to_state())
    off = g.station(OfficerStation)
    assert off._ready_t == sea.off._ready_t > 0 and off._hunt_seen == sea.off._hunt_seen > 0


def test_the_last_usable_solution_carries_on_when_the_plot_loses_it():
    sea = Sea()
    sea.place("S-1", DD, 5.6, 20.0)                     # tolv minuter bort: inget än
    assert sea.run().steps == []
    old = sea.g.knowledge.tracks["S-1"].solution
    sea.placed.clear()
    sea.g.knowledge.tracks["S-1"].solution = None
    for _ in range(4 * 60):
        sea.g.knowledge.tracks["S-1"].solution = None
        sea.g.tick()
    assert sea.steps == [(READY, "destroyer")] and old.quality == Quality.OSAKER


def test_the_captain_hears_what_the_watch_before_him_knew():
    """Steget sades under uppvärmningen (konvoj-mot, krig-kort): det som gäller sägs på nytt, gamla tecken gör det inte."""
    sea = Sea()
    sea.place("S-1", DD, 2.8, 20.0)
    sea.g.bus.publish(HuntSigns(sea.g.now, "ping"))
    sea.run()
    n = len(sea.steps)
    sea.placed.clear()
    del sea.g.knowledge.tracks["S-1"]
    sea.g.bus.publish(Handover(sea.g.now, 2400))
    assert len(sea.run().steps) == n
    sea.place("S-2", DD, 2.8, 20.0)
    assert sea.run().steps[n:] == [(BATTLE, "destroyer")]
