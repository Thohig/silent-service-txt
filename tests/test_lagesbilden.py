"""Lägesbilden (RA3, `sim/lagesbilden.py`): flera båtars rapporter om samma område blir en sammanfattning på allas sjökort."""
import itertools
import json
import math
import re

import pytest

from sim import foljder
from sim.campaign import FRIEND_REPORT_WORDS, FriendReport
from sim.chart import Mark, Ring
from sim.dispatch import ReportedContact, SentReport
from sim.en import tr
from sim.events import SituationReported
from sim.lagesbilden import AGAIN_S, FOLLOW_UP, TOGETHER_S, PictureNews, _words
from sim.lagesomrade import FADE_S, MOST, ORDER, STYLES, SituationArea, label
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


def _full(w, boat, n, *contacts):
    """En rapport med flera kontakter: (x, y, slag)."""
    w.mission.setdefault("reports", []).append(
        SentReport(w.time, "full", (0.0, 0.0, 1.0), tuple(_contact(x, y, w.time, what) for x, y, what in contacts), number=n))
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
    assert foljder.taken(w, b.id, 1) == FOLLOW_UP and foljder.taken(w, a.id, 1) != FOLLOW_UP
    text = next(m.text for m in th.pending(w, c) if "LÄGESBILD" in m.text)
    assert "TVÅ BÅTAR HAR RAPPORTERAT EN JAGARE OCH ETT TRANSPORTFARTYG I SAMMA OMRÅDE" in text
    assert not any(boat_name(x.id) in text for x in (a, b))


@pytest.mark.parametrize("what", [c for n in range(1, len(ORDER) + 1) for c in itertools.combinations(ORDER, n)])
def test_the_telegram_has_its_articles_in_english(what):
    text = tr(f"TVÅ BÅTAR HAR RAPPORTERAT {_words(what).upper()} I SAMMA OMRÅDE, SENAST KL 20.11.")
    said = text.removeprefix("TWO BOATS HAVE REPORTED ").removesuffix(" IN THE SAME AREA, LAST AT 20.11.")
    assert all(re.fullmatch("AN? [A-Z ]+", w) for w in re.split(", | AND ", said)), text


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
    assert _news(th, w, a)


def test_a_captain_who_reports_over_and_over_does_not_make_the_staff_repeat_itself():
    """Granskningen: slagen växlade med vilken kontakt som prövades först, så var och en av rapporterna var något nytt."""
    w, games, th, (a, b, c) = _room()
    _full(w, b, 1, (20.0, 20.0, "transport"))
    _full(w, a, 1, (20.0, 20.0, "jagare"), (21.0, 20.0, "tankfartyg"))
    th._staff(w)
    area = th.picture.areas[0]
    assert area.area.what == ("jagare", "tankfartyg", "transportfartyg")        # allt båtarna rapporterat därifrån
    for n in range(2, 8):
        w.time += 300
        _full(w, a, n, *((20.0, 20.0, "jagare"), (21.0, 20.0, "tankfartyg"))[::1 if n % 2 else -1][:1 + n % 2])
        th._staff(w)
    assert len(th.picture.areas) == 1 and area.version == 1
    assert area.area.t == w.time and area.area.boats == 2
    for n in range(8, 60):                          # hela natten: högst ett telegram i timmen, om samma område
        w.time += 300
        _full(w, a, n, (20.0, 20.0, "jagare"))
        _full(w, b, n, (20.0, 20.0, "transport"))
        th._staff(w)
        th.deliver(w, c)
    assert len(th.picture.areas) == 1 and area.version <= 2 + 52 * 300 // AGAIN_S


def test_the_same_window_never_has_both_the_picture_and_the_reports_in_it():
    w, games, th, (a, b, c) = _room()
    _full(w, a, 1, (20.0, 20.0, "jagare"), (21.0, 20.0, "transport"))
    th._staff(w)
    assert _relayed(th, c)
    _report(w, b, 20.0, 21.0)
    th._staff(w)
    assert _news(th, w, c) and not _relayed(th, c)  # också den främsta kontakten i en rapport med flera
    w.time += 900
    _report(w, a, 24.0, 20.0, 2)                    # medan telegrammet väntar
    th._staff(w)
    assert len(_news(th, w, c)) == 1 and not _relayed(th, c)
    assert th.picture.areas[0].area.t == w.time and th.picture.areas[0].area.x == 22.0         # det som sägs är det senaste
    m = next(m for m in th.deliver(w, c) if "LÄGESBILD" in m.text)
    names = [m.waypoint[0], m.also[0][0]]
    assert sorted(names) == sorted(f"jagare ({boat_name(x.id)})" for x in (a, b))               # ett läge per båt
    w.time += 900
    _report(w, a, 24.0, 20.0, 3)
    th._staff(w)
    assert _relayed(th, c) and not _news(th, w, c)  # den som hört bilden får rapporten


def test_a_convoy_that_goes_on_is_the_same_area():
    """Bilden följer konvojen: ett nytt område bredvid det gamla vore samma konvoj två gånger på kortet."""
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0, course=90.0, speed=15.0)
    _report(w, b, 20.0, 21.0, course=90.0, speed=15.0)
    th._staff(w)
    w.time += 5400
    _report(w, c, 42.5, 20.0, course=90.0, speed=15.0)
    th._staff(w)
    assert len(th.picture.areas) == 1 and abs(th.picture.areas[0].area.x - 42.5) < 0.1
    assert th.picture.areas[0].area.boats == 3


def test_the_ring_holds_everything_reported_from_the_area():
    w, games, th, (a, b, c) = _room()
    _report(w, a, 20.0, 20.0)
    _full(w, b, 1, *((44.0, 20.0 + i / 10, "transport") for i in range(5)))
    th._staff(w)
    _report(w, c, 32.0, 20.0)
    th._staff(w)
    r = th.picture.areas[0].area
    assert r.boats == 3
    assert all(math.hypot(x - r.x, y - r.y) <= r.radius for x, y in ((20.0, 20.0), (44.0, 20.4), (32.0, 20.0)))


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
    # tre slag eller fler: de två viktigaste, så att klockslaget får plats på en telefon
    many = SituationArea(1, 0.0, 0.0, 2.0, ("konvoj", "jagare", "en ubåt"), 2, 0)
    assert label(many, 14 * 3600) == "konvoj, jagare m.m., kl. 14.00" and tr(label(many, 14 * 3600)) == "convoy, destroyer etc., 14.00"
    assert {w.lower() for _, w in FRIEND_REPORT_WORDS} | {"konvoj"} == {w.removeprefix("en ") for w in ORDER}
    # plottet har de senaste rapporterna som när de förs vidare för sig
    assert f"jagare ({boat_name(b.id)})" in g.knowledge.waypoints


def test_the_chart_keeps_only_the_newest_areas():
    """Granskningen: taket gällde bara stabens kö, så en båt som hört om många områden hade alla ringarna i fyra timmar."""
    w, games, th, (a, b, c) = _room()
    g = games[2]
    for n, t in enumerate((0, 600, 1200, 1800, 2400), 1):
        g.bus.publish(SituationReported(t, SituationArea(n, 5.0 * n, 20.0, 3.0, ("jagare",), 2, t)))
    assert list(g.knowledge.situations) == ["3", "4", "5"] and len(g.knowledge.situations) == MOST
    g.bus.publish(SituationReported(2500, SituationArea(3, 15.0, 21.0, 3.0, ("jagare",), 3, 2500)))     # ett som flyttat tar ingen ny plats
    assert set(g.knowledge.situations) == {"3", "4", "5"} and g.knowledge.situations["3"].boats == 3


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
