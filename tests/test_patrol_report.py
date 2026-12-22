"""Patrullrapporten (B1, `sim/patrol_report.py`): tre till fem meningar ur loggboken och kunskapen, aldrig sanningens id:n."""
import json
import random
import re

import pytest

from sim.events import GameEnded, ReportDelivered
from sim.game import Game
from sim.knowledge import Hunt, Knowledge
from sim.logbook import Logbook
from sim.patrol_report import patrol_report
from sim.reports import Quality, Report
from sim.scenario import build_scenario
from sim.sea import Sea
from tests.test_epoken import _sea

DAY = 86400


def _clock(t):
    return f"{t // 3600 % 24:02d}:{t // 60 % 60:02d}:00"


def _log(*reports, start=9 * 3600):
    log = Logbook(_clock, start_t=start)
    for t, typ in reports:
        log._on_report(ReportDelivered(t, Report(t, "Sonar", typ)))
    return log


def _story(log, k=None, now=2 * DAY, outcome="patrol_done", **kw):
    return patrol_report(log, k or Knowledge(), boat="B-59", area="Karibien", now=now, outcome=outcome, depth=210.0,
                         day=kw.get("day", lambda t: 26 + t // DAY))


def test_a_quiet_patrol_is_three_sentences():
    assert _story(_log()) == ["Den 26 oktober klockan 09.00 började B-59 patrullen i Karibien.",
                              "Vi hörde inga andra fartyg.",
                              "Den 28 oktober klockan 00.00 lämnade vi Karibien på stabens order."]


def test_the_moment_the_hunt_and_the_date_only_when_it_changes():
    k = Knowledge()
    k.hunts.append(Hunt(DAY + 3600, DAY + 5 * 3600, [[DAY + 4000 + i, False, Quality.GOD, True] for i in range(7)]))
    out = _story(_log((DAY + 4 * 3600, "council.raised"), (DAY + 4 * 3600 + 900, "surfaced"), (5 * 3600 * 3, "radio.sent")),
                 k, now=DAY + 5 * 3600, outcome="forced")
    assert out[2:] == [
        "Den 27 oktober klockan 01.00 fick fienden kontakt med oss och jagade oss i fyra timmar, med sju fällningar med "
        "övningsladdningar.",
        "Klockan 04.00 tog zampoliten upp frågan om kärnladdningen, och vi gick upp.",
        "Klockan 05.00 låg vi i ytläge med fienden omkring oss, och patrullen var slut."]


@pytest.mark.parametrize("answer, now, said", [
    ((600, "torp.fired"), DAY, "kärnladdningen, och vi sköt."), (None, DAY, "kärnladdningen, och vi höll ut."),
    ((6000, "surfaced"), DAY, "kärnladdningen, och vi höll ut."),       # uppe långt efter att jakten slutat
    (None, 60, "kärnladdningen.")])                                     # slut strax efter frågan: inget svar
def test_what_we_did_after_the_question(answer, now, said):
    k = Knowledge()
    k.hunts.append(Hunt(DAY - 7200, DAY + 700))
    log = _log((DAY, "council.raised"), *([(DAY + answer[0], answer[1])] if answer else []))
    assert said in " ".join(_story(log, k, now=DAY + now))


def test_only_our_own_hits_and_a_hunt_from_the_watch_before():
    k = Knowledge()
    k.hunts.append(Hunt(9 * 3600 - 60, 12 * 3600))
    text = " ".join(_story(_log((9 * 3600 + 5, "sonar.breakup"), (DAY, "torp.fired")), k))
    assert "sjunka" not in text and "träff" not in text and "klockan 09.00 fick fienden kontakt" in text.lower()
    assert "en träff" in " ".join(_story(_log((DAY, "torp.fired"), (DAY + 90, "torp.run.hit"))))


def test_the_last_line_of_a_lost_boat():
    assert _story(_log(), outcome="lost")[-1].endswith("slutar loggboken, på 210 meters djup.")


def test_november_and_no_date():
    assert _story(_log(), now=7 * DAY)[-1].startswith("Den 2 november klockan")
    assert _story(_log(), day=lambda t: None)[0].startswith("Klockan 09.00 började")


def test_never_more_than_five_sentences():
    k = Knowledge()
    k.hunts += [Hunt(DAY, DAY + 3000), Hunt(DAY + 9000, DAY + 9900)]
    out = _story(_log((DAY, "council.raised"), (DAY + 9, "torp.fired"), (DAY + 60, "sonar.breakup"), (DAY + 90, "radio.sent")), k)
    assert len(out) == 5 and all(s.endswith(".") and s[0].isupper() for s in out)


def test_the_logbook_is_saved_with_the_times():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    for _ in range(120):
        g.tick()
    back = Game.from_state(json.loads(json.dumps(g.to_state())))
    assert back.logbook.times == g.logbook.times != {}


def test_an_older_save_gets_the_start_from_when_the_boat_went_in():
    """Före B1 stod loggbokens början kvar på 0 för en båt som gått in i ett hav som redan pågick."""
    sea, games, _ = _sea()
    sea.rest(1)
    sea.world.time = 50 * 3600
    sea.wake(1, fresh=True)
    assert games[1].logbook.start_t == 50 * 3600
    games[1].logbook.start_t = 0
    back = Sea.from_state(json.loads(json.dumps(sea.to_state())))
    assert [g.logbook.start_t for g in back.games] == [0, 50 * 3600, 0]
    end = back.games[1]
    assert dict(end.logbook.report(end.now, end.knowledge)["rows"])["Tid i befäl"].endswith("(0 h 00 min)")


@pytest.mark.slow
@pytest.mark.parametrize("key, hours", [("kuba-kort", 1.0), ("jagad-kort", 0.75), ("konvoj-kort", 1.0)])
def test_the_story_in_a_whole_game_never_shows_the_truths_ids(key, hours):
    for seed in (1, 2):
        g = Game(build_scenario(key, random.Random(seed)), seed=seed)
        ended, asked = [], []
        g.bus.subscribe(GameEnded, ended.append)
        g.bus.subscribe(ReportDelivered, lambda e: asked.append(e) if e.report.kind == "suggest" else None)
        ids = {v.id for v in g.world.contacts}
        while g.now < hours * 3600 and not g.over:
            g.tick()
            ids |= {v.id for v in g.world.contacts}
            if asked:
                asked.clear()
                g.command("ja")
        if not g.over:
            g.command("avbryt uppdraget bekräftat")
            g.tick()
        story = ended[0].summary["story"]
        text = " ".join(story)
        assert 3 <= len(story) <= 5 and re.match(r"Den \d+ oktober klockan", text)
        assert not {w.strip(".,;:") for w in text.split()} & (ids - {g.boat.id}), text
