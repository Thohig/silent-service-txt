"""Kunskapens bäringar gallras till den senaste timmen per spår (`ContactTrack.prune`, M3), utan att något
som läser dem ändras: de som läser ett fönster läser högst så långt bakåt, och de som läser hela historiken
läser sammanfattningen av det gallrade."""
import json
import math
import random

from sim import knowledge as K
from sim import state as S
from sim import tma
from sim.events import BearingObserved, ContactDetected, EventBus
from sim.knowledge import ContactTrack, Knowledge
from sim.tma import BearingObs


def _feed(hours: float = 3.0, seed: int = 1):
    """Ett spår med bäringar var 20:e s i `hours` timmar: pingar, periskoptittar och egna girar, till
    `Knowledge` och till en ogallrad lista bredvid."""
    rng = random.Random(seed)
    bus = EventBus()
    k = Knowledge()
    k.attach(bus)
    bus.publish(ContactDetected(t=0, designation="S-1"))
    ref: list[BearingObs] = []
    course = 0.0
    tx, ty, ox, oy = 0.0, 6.0, 0.0, 0.0
    for t in range(0, int(hours * 3600), 20):
        if t % 1800 == 0 and t:
            course = (course + rng.choice((-60.0, 60.0))) % 360
        tx += 8 * 20 / 3600
        ox += 5 * 20 / 3600 * math.sin(math.radians(course))
        oy += 5 * 20 / 3600 * math.cos(math.radians(course))
        b = (math.degrees(math.atan2(tx - ox, ty - oy)) + rng.gauss(0, 0.5)) % 360
        source = "ping" if t < 2400 and t % 200 == 0 else "sonar"
        look = t < 3000 and t % 900 == 0
        o = BearingObs(t, b, 0.5, ox, oy, course, se=10.0, designation="S-1", source=source,
                       course_obs=90.0 if look else None, course_sigma=5.0 if look else 0.0)
        ref.append(o)
        bus.publish(BearingObserved(t=t, obs=o))
    return k, k.tracks["S-1"], ref


def _ref_track(ref, tma_from_t=-10**9) -> ContactTrack:
    tr = ContactTrack("S-1", 0, observations=list(ref))
    tr.tma_from_t = tma_from_t
    return tr


def test_the_last_hour_is_kept_and_the_rest_is_pruned():
    k, tr, ref = _feed()
    last = ref[-1].t
    assert tr.pruned_n > 0 and tr.n_bearings() == len(ref)
    kept = tr.observations
    assert kept == ref[-len(kept):]                     # ett suffix, i ordning
    assert kept[0].t <= last - K.OBS_KEEP_S              # täcker hela timmen
    assert last - kept[0].t <= K.OBS_KEEP_S + K.OBS_PRUNE_SLACK_S


def test_the_summary_matches_the_whole_history():
    k, tr, ref = _feed()
    full = _ref_track(ref)
    assert tr.n_bearings() == full.n_bearings() == len(ref)
    assert tr.last_ping_t() == max(o.t for o in ref if o.source == "ping")
    assert tr.last_look_t() == max(o.t for o in ref if o.course_obs is not None)
    assert tr.pruned_ping_t is not None and tr.pruned_look_t is not None   # båda bara bland de gallrade
    assert tr.own_turned() == tma.own_maneuvered(ref) == full.own_turned()


def test_own_turn_only_among_the_pruned_is_remembered():
    tr = ContactTrack("S-1", 0)
    for t in range(0, 3 * 3600, 30):
        course = 90.0 if 600 <= t < 900 else 0.0       # en kort gir långt bak, sedan tillbaka
        tr.observations.append(BearingObs(t, 10.0, 0.5, 0.0, 0.0, course))
        tr.prune(t)
    assert tr.pruned_n > 0 and all(o.own_course == 0.0 for o in tr.observations)
    assert tr.own_turned()


def test_solutions_are_the_same_with_and_without_pruning():
    k, tr, ref = _feed()
    full_k = Knowledge()
    full_k.tracks["S-1"] = _ref_track(ref)
    now = ref[-1].t + 10
    own = (ref[-1].own_x, ref[-1].own_y)
    for tma_from in (-10**9, ref[-1].t - 1500):
        tr.tma_from_t = full_k.tracks["S-1"].tma_from_t = tma_from
        a = k.resolve("S-1", now, own)
        b = full_k.resolve("S-1", now, own)
        assert a is not None and a == b


def test_pinger_q_holds_when_the_ping_is_pruned():
    """Pingarnas q gäller om spåret pingat sedan tma_from_t, också när pingen är gallrad: inte för ett spår som
    aldrig pingat (sentinelvärdet är None, inte -10**9, som alltid är ≥ ett ogirat spårs tma_from_t)."""
    k, tr, ref = _feed()
    assert all(o.source != "ping" for o in tr.observations)
    assert tr.last_ping_t() is not None and tr.last_ping_t() >= tr.tma_from_t
    quiet = ContactTrack("S-2", 0, observations=[BearingObs(o.t, o.bearing, o.sigma, o.own_x, o.own_y,
                                                            o.own_course) for o in ref])
    for o in list(quiet.observations):
        quiet.prune(o.t)
    assert quiet.pruned_n > 0 and quiet.last_ping_t() is None


def test_the_newest_bearings_and_sonar_bearings_are_never_pruned():
    tr = ContactTrack("S-1", 0)
    # sex sonarbäringar för länge sedan, sedan bara pingar
    for t in range(0, 120, 20):
        tr.observations.append(BearingObs(t, 10.0, 0.5, 0.0, 0.0, 0.0, source="sonar"))
    for t in range(5000, 5000 + 15 * 20, 20):
        tr.observations.append(BearingObs(t, 10.0, 0.5, 0.0, 0.0, 0.0, source="ping"))
        tr.prune(t)
    assert sum(o.source == "sonar" for o in tr.observations) == K.OBS_KEEP_SONAR
    # många pingar efter en lång lucka: de 15 senaste står kvar även om de är gamla
    tr2 = ContactTrack("S-2", 0)
    for t in range(0, 15 * 20, 20):
        tr2.observations.append(BearingObs(t, 10.0, 0.5, 0.0, 0.0, 0.0, source="ping"))
    tr2.observations.append(BearingObs(20000, 10.0, 0.5, 0.0, 0.0, 0.0, source="ping"))
    tr2.prune(20000)
    assert len(tr2.observations) == K.OBS_KEEP_LAST


def test_fewer_than_six_sonar_bearings_are_never_pruned():
    """Sonars utrop tar medelvärdet av de sex senaste sonarbäringarna utan tidsgräns: har spåret färre,
    står alla kvar, också efter mer än en timme av bryggbäringar."""
    tr = ContactTrack("S-1", 0)
    ref: list[BearingObs] = []
    for t in range(0, 60, 20):
        ref.append(BearingObs(t, 100.0, 0.5, 0.0, 0.0, 0.0, source="sonar"))
    for t in range(60, 6001, 30):
        ref.append(BearingObs(t, 120.0, 0.5, 0.0, 0.0, 0.0, source="bridge"))
    ref.append(BearingObs(6030, 130.0, 0.5, 0.0, 0.0, 0.0, source="sonar"))
    for o in ref:
        tr.observations.append(o)
        tr.prune(o.t)
    sonar = [o.bearing for o in tr.observations if o.source == "sonar"][-K.OBS_KEEP_SONAR:]
    assert sonar == [o.bearing for o in ref if o.source == "sonar"][-K.OBS_KEEP_SONAR:] == [100.0] * 3 + [130.0]


def test_the_summary_survives_save_and_load():
    k, tr, ref = _feed()
    back = S.load(json.loads(json.dumps(S.save(k), allow_nan=False)))
    t2 = back.tracks["S-1"]
    assert (t2.pruned_n, t2.pruned_ping_t, t2.pruned_look_t, t2.own_course0, t2.pruned_own_turned) == \
        (tr.pruned_n, tr.pruned_ping_t, tr.pruned_look_t, tr.own_course0, tr.pruned_own_turned)
    assert t2.observations == tr.observations


def test_an_old_save_without_the_summary_reads_as_unpruned():
    tr = ContactTrack("S-1", 0, observations=[BearingObs(0, 1.0, 0.5, 0.0, 0.0, 0.0)])
    st = S.save(tr)
    for obj in st["objects"]:
        for f in ("pruned_n", "pruned_ping_t", "pruned_look_t", "own_course0", "pruned_own_turned"):
            obj["s"].pop(f, None)
    back = S.load(st)
    assert back.n_bearings() == 1 and back.last_ping_t() is None and not back.own_turned()


def test_every_reader_looks_back_at_most_the_kept_hour():
    """Fönstren som läser bäringarna bakåt från nu (eller från spårets senaste) får aldrig vara längre än det
    kunskapen behåller."""
    from sim import sonar_view
    from sim.stations import baffles, plot, sonar_room
    from sim.stations.torpedo_room import common as torp
    from sim.scenario import konvoj
    from sim.stations import recording
    for w in (sonar_view.KEEP_S, tma.MAX_SPAN_S, plot.FORGET_S, plot.SONAR_KEEP_S, baffles.ASTERN_LOST_S,
              torp.LOST_LANE_S, torp.UNSURE_LANE_S, plot.HUNTER_PING_WINDOW_S, sonar_view.DRIFT_SPAN_S, plot.NEXT_LEG_WINDOW_S,
              plot.SUGGEST_MIN_LEG_S, K.HUNTER_PING_S, K.GROUP_RECENT_S, K.GAP_S, konvoj.COUNTER_LOOK_FRESH_S,
              recording.RECORD_FRESH_S):
        assert w <= K.OBS_KEEP_S
    assert K.OBS_KEEP_LAST >= plot.TABLE_ROWS
    assert K.OBS_KEEP_SONAR >= sonar_room.SMOOTH_OBS
