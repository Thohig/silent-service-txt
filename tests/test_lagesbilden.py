"""Lägesbilden (RA3, `sim/lagesbilden.py`): flera båtars rapporter om samma område blir en sammanfattning på allas sjökort."""
import json

from sim import foljder
from sim.campaign import FriendReport
from sim.chart import Mark, Ring
from sim.dispatch import ReportedContact, ReportedConvoy, SentReport
from sim.en import tr
from sim.events import SituationReported
from sim.lagesbilden import AGAIN_S, FOLLOW_UP, TOGETHER_S, PictureNews
from sim.lagesomrade import FADE_S, MOST, STYLES
from sim.ownship import boat_name
from sim.reports import Quality
from sim.sea import Sea
from test_epoken import _sea
from test_kamrater import _enter


def _contact(x, y, t, what="jagare", course=90.0, speed=0.0):
    return ReportedContact("S-1", what, x, y, course, speed, Quality.GOD, t)


def _report(w, boat, x, y, n=1, **kw):
    w.mission.setdefault("reports", []).append(SentReport(w.time, "full", (0.0, 0.0, 1.0), (_contact(x, y, w.time, **kw),), number=n))
    w.mission.setdefault("report_truth", []).append({"t": w.time, "boat": boat.id, "contacts": []})


def _room(key="norska", seed=4):
    sea, games, th = _sea(key, seed=seed)
    _enter(sea, th)
    return sea.world, games, th, [g.boat for g in games]


def _news(th, w, boat):
    return [i for i in th.assignment(boat).queue if isinstance(i, PictureNews)]


def _relayed(th, boat):
    return [i for i in th.assignment(boat).queue if isinstance(i, FriendReport)]


def test_two_boats_in_the_same_area_become_one_picture_for_everybody():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    th._staff(w)
    assert _relayed(th, b) and not _news(th, w, b)
    w.time += 600
    _report(w, b, 23.0, 20.0, what="transport")
    th._staff(w)
    for boat in (a, b, c):
        assert len(_news(th, w, boat)) == 1
        assert not _relayed(th, boat)               # bilden ersätter de enskilda
    area = th.picture.areas[0].area
    assert area.boats == 2 and abs(area.x - 21.5) < 1e-9 and area.what == ("jagare", "transportfartyg")
    assert foljder.taken(w, b.id, 1) == FOLLOW_UP and foljder.taken(w, a.id, 1) is None
    text = next(m.text for m in th.pending(w, c) if "LÄGESBILD" in m.text)
    assert "TVÅ BÅTAR HAR RAPPORTERAT JAGARE OCH TRANSPORTFARTYG I SAMMA OMRÅDE" in text
    assert not any(boat_name(x.id) in text for x in (a, b))


def test_one_boat_or_two_places_or_too_long_apart_is_no_picture():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0, 1)
    _report(w, a, 20.0, 20.0, 2)
    _report(w, b, 40.0, 40.0, 1)
    th._staff(w)
    assert not th.picture.areas
    w.time += TOGETHER_S + 1
    _report(w, b, 20.0, 20.0, 2)
    th._staff(w)
    assert not th.picture.areas


def test_a_report_that_has_led_to_something_else_makes_no_picture():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _report(w, b, 20.0, 20.0)
    foljder.note(w, b.id, 1, "annat")
    th._staff(w)
    assert not th.picture.areas and _relayed(th, c)


def test_the_same_area_is_told_again_first_when_something_is_new():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _report(w, b, 20.0, 20.0)
    th._staff(w)
    th.deliver(w, c)
    w.time += 300
    _report(w, a, 20.5, 20.0, 2)
    th._staff(w)
    assert not _news(th, w, c) and _relayed(th, c)  # inget nytt: rapporten förs vidare som förut
    _report(w, c, 21.0, 20.0, 1)
    th._staff(w)
    assert _news(th, w, a) and th.picture.areas[0].area.boats == 3 and len(th.picture.areas) == 1
    th.deliver(w, a)
    w.time += AGAIN_S
    _report(w, b, 20.0, 20.0, 2)
    th._staff(w)
    assert not _news(th, w, a)                      # bara en båt sedan sist: ingen ny bild av gamla rapporter
    w.time += 60
    _report(w, a, 20.0, 20.0, 3)
    th._staff(w)
    assert _news(th, w, a)


def test_an_unread_picture_takes_in_newer_reports_instead_of_saying_it_twice():
    w, games, th, (a, b, c) = _room()
    _report(w, b, 20.0, 20.0)
    _report(w, a, 21.0, 20.0)
    th._staff(w)
    for n in range(2, 6):
        w.time += 600
        _report(w, a, 21.0, 20.0, n)
        th._staff(w)
    assert len(_news(th, w, c)) == 1 and not _relayed(th, c)
    clock = th._clock(w.time)
    texts = [m.text for m in th.deliver(w, c)]
    assert any("LÄGESBILD" in t and f"SENAST KL {clock}" in t for t in texts) and not any("RAPPORTERAR KL" in t for t in texts)
    for n in range(6, 18):                          # samma kapten i två timmar till: aldrig en ny bild
        w.time += 600
        _report(w, a, 21.0, 20.0, n)
        th._staff(w)
        assert not _news(th, w, c) and _relayed(th, c)
    _report(w, a, 50.0, 50.0, 18)                   # ett annat ställe förs vidare som vanligt
    th._staff(w)
    assert _relayed(th, c)[-1].x == 50.0


def test_kinds_that_take_turns_are_no_news():
    w, games, th, (a, b, c) = _room()
    kinds = ("jagare", "transport", "patrullbåt")
    for n in range(12):
        w.time += 600
        _report(w, (a, b)[n % 2], 20.0, 20.0, n, what=kinds[n % 3])
        th._staff(w)
    s, = th.picture.areas
    assert s.area.what == ("en patrullbåt", "jagare", "transportfartyg") and s.version <= 4


def test_a_report_becomes_a_picture_or_is_passed_on_but_never_both():
    def run(convoy=None):
        w, games, th, (a, b, c) = _room()
        _report(w, a, 20.0, 20.0)
        th._staff(w)
        th.deliver(w, c)
        w.time += 600
        w.mission["reports"].append(SentReport(w.time, "full", (0.0, 0.0, 1.0),
                                               (_contact(50.0, 50.0, w.time, "transport"), _contact(21.0, 20.0, w.time)), convoy, number=1))
        w.mission["report_truth"].append({"t": w.time, "boat": b.id, "contacts": []})
        th._staff(w)
        return len(_news(th, w, c)), [r.what for r in _relayed(th, c)]
    assert run() == (1, [])
    assert run(ReportedConvoy(50.0, 50.0, 90.0, 8.0, Quality.GOD, 5, 2)) == (0, ["KONVOJ"])       # konvojen går före


def test_at_most_three_areas_are_told_and_drawn():
    w, games, th, (a, b, c) = _room()
    know, seen = games[2].knowledge, []
    for n, (x, y) in enumerate(((10, 10), (26, 10), (42, 10), (10, 42), (42, 42)), 1):
        w.time += 300
        _report(w, a, x, y, n)
        _report(w, b, x + 2.0, y, n)
        th._staff(w)
        for m in th.deliver(w, c):
            if m.area is not None:
                seen.append(m.area.n)
                games[2].bus.publish(SituationReported(w.time, m.area))
        assert len(_news(th, w, a)) <= MOST         # den som inte läser alls har också högst tre i kön
    assert seen == [1, 2, 3, 4, 5] and list(know.situations) == ["3", "4", "5"]


def test_a_boat_that_comes_in_later_gets_the_picture_and_an_old_one_is_gone():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _report(w, b, 20.0, 20.0)
    th._staff(w)
    th.deliver(w, c)
    th.boarded(w, c)
    th._staff(w)
    assert _news(th, w, c)
    w.time += FADE_S[-1]
    assert not any("LÄGESBILD" in m.text for m in th.pending(w, c))


def test_the_area_is_on_the_chart_and_fades():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _report(w, b, 23.0, 20.0)
    th._staff(w)
    g = games[2]
    radio = next(s for s in g.stations if type(s).__name__ == "RadioStation")
    for m in th.deliver(w, c):
        radio._radiogram(m, "mast")
    sent = w.time

    def items():
        g.invalidate_views()
        return [i for i in g.chart().items if isinstance(i, (Mark, Ring)) and i.style in STYLES]
    ring, mark = items()
    assert (ring.x, ring.y, ring.style, mark.style) == (21.5, 20.0, STYLES[0], STYLES[0])
    assert mark.label.startswith("jagare, kl. ") and tr(mark.label).startswith("destroyer, ")
    for age, style in ((FADE_S[0], STYLES[1]), (FADE_S[1], STYLES[2])):
        w.time = sent + age
        assert {i.style for i in items()} == {style}
    w.time = sent + FADE_S[2]
    assert not items()
    # plottet har de senaste rapporterna som när de förs vidare för sig
    assert f"jagare ({boat_name(b.id)})" in g.knowledge.waypoints


def test_the_picture_is_saved_and_nothing_happens_without_an_epoch():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _report(w, b, 20.0, 20.0)
    th._staff(w)
    again = Sea.from_state(json.loads(json.dumps(games[0].to_state()))).games[2]
    t2 = again.scenario.theatre
    assert t2.picture.areas == th.picture.areas
    assert any("LÄGESBILD" in m.text for m in t2.pending(again.world, again.boat))
    w.epoch = None
    assert th._picture_step(w, [c.id], 0) == []
