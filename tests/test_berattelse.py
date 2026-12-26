"""Patrullen dag för dag i slutrapporten (LB2, `sim/berattelse.py`): dagarna, meningarna, urvalet, språken, och att den varken sparas eller
visar något besättningen inte rapporterat."""
import json
import re
from collections import Counter

import pytest

from sim import en
from sim.berattelse import APART_S, TOP, TOP_LONG, chosen, days, sentences
from sim.net import Room
from sim.overfart import AREA_NAMES
from sim.patrullogg import COUNTED, EARLIER, MARKS, WEIGHT, PatrolLog, weight
from sim.phrases import PHRASES
from sim.reports import Report
from sim.sea import Sea
from sim.stations.radio import RadioStation

SWEDISH = re.compile(r"[åäöÅÄÖ]|\b(och|inte|Kapten|kurs|djup|knop|från)\b")
DAY = 86400


def _r(typ="nav.course.done", text="Kurs 090.", alarm=False, kind="info", **data):
    return Report(0, "Navigatör", typ, data, role="navigator", text=text, alarm=alarm, kind=kind)


def _days(rows, marks=(), first=27, start_clock=0, **kw):
    return days(rows, marks, first=first, start_clock=start_clock, **kw)


def test_each_day_has_its_date_its_rows_and_the_ones_that_mattered():
    rows = [(100, _r()), (200, _r("torp.fired", "Torped avfyrad.")), (DAY - 1, _r()), (DAY, _r("radio.sent", "Rapport sänd.")), (3 * DAY, _r())]
    out = _days(rows)
    assert [(d["dag"], [r["kl"] for r in d["rader"]]) for d in out] == [(27, ["00:01", "00:03", "23:59"]), (28, ["00:00"]), (30, ["00:00"])]
    assert [[r["text"] for r in d["rader"] if r.get("top")] for d in out] == [["Torped avfyrad."], ["Rapport sänd."], []]
    assert [d["dag"] for d in _days(rows, first=None)] == [None] * 3
    assert [d["dag"] for d in _days([(-3600, _r()), (0, _r())])] == [26, 27]            # rader från ett annat hav är äldre än havet


def _at(sea, *a, **data):
    return _r(*a, **data, **{EARLIER: sea})


def test_the_days_stand_as_they_came_also_when_the_clock_goes_back():
    """Clyde den 27 och 28, sedan Karibien, där det ännu är den 27 (sett 2026-12-27): förut sorterades dagarna på datum."""
    seas = ["Firth of Clyde", "Karibien"]
    rows = [(DAY - 60, _at(0, text="Ett.")), (DAY + 60, _at(0, text="Två.")), (DAY - 9000, _r(text="Tre.")), (DAY - 8000, _r(text="Fyra.")), (DAY + 5, _r(text="Fem."))]
    marks = [(DAY - 60, "torp.fired", 1, 0), (DAY + 60, "torp.fired", 2, 0), (DAY - 9000, "torp.fired", 3, 1)]
    out = _days(rows, marks, seas=seas)
    assert [(d["dag"], d["hav"], [r["text"] for r in d["rader"]]) for d in out] == [
        (27, "Firth of Clyde", ["Ett."]), (28, "Firth of Clyde", ["Två."]), (27, "Karibien", ["Tre.", "Fyra."]), (28, "Karibien", ["Fem."])]
    assert [d["text"] for d in out] == [["Vi sköt en torped."], ["Vi sköt två torpeder."], ["Vi sköt tre torpeder."], []]
    assert "hav" not in _days(rows[2:])[0]                                             # bara ett hav: ingen behöver veta vilket


def test_a_crossing_on_the_same_day_is_a_new_heading_and_a_rebuilt_sea_is_not():
    rows = [(5000, _at(0, text="Ett.")), (4000, _at(1, text="Två.")), (4500, _r(text="Tre."))]
    marks = [(5000, "torp.fired", 1, 0), (4000, "torp.fired", 1, 1), (4500, "torp.fired", 1, 2)]
    out = _days(rows, marks, seas=["Clyde", "Karibien", "Karibien"])
    assert [(d["dag"], d["hav"], len(d["rader"]), d["text"]) for d in out] == [
        (27, "Clyde", 1, ["Vi sköt en torped."]), (27, "Karibien", 2, ["Vi sköt två torpeder."])]
    (d,) = _days(rows, marks, seas=["Clyde"] * 3)
    assert "hav" not in d and [r["text"] for r in d["rader"]] == ["Ett.", "Två.", "Tre."]


def test_the_day_the_patrol_ended_stands_last_also_without_a_row():
    rows = [(DAY - 60, _r())]
    assert [(d["dag"], len(d["rader"])) for d in _days(rows, end=DAY + 60)] == [(27, 1), (28, 0)]
    assert [d["dag"] for d in _days(rows, end=DAY - 1)] == [27] and _days([], end=5) == []


def test_the_headings_with_a_sea_are_english():
    for sea in AREA_NAMES.values():
        for text in (f"Den 21 oktober, {sea}", f"1 november, {sea}", f"Dygn 2, {sea}"):
            assert not en.saknas(text) and not SWEDISH.search(en.tr(text).replace("Färö", "")), en.tr(text)
    assert en.tr("Den 21 oktober, Karibien") == "21 October, the Caribbean"


def test_a_day_is_told_in_a_few_sentences():
    c = Counter({"sonar.new_contact": 17, "sonar.explosion": 2, "torp.fired": 2, "torp.run.hit": 1, "radio.sent": 3, "radio.message": 1,
                 "off.battle_stations": 1, "damage": 1, "damage.more": 1})
    assert sentences(c) == ["Vi hörde 17 nya kontakter och två skarpa sjunkbomber.",
                            "Vi sköt två torpeder, räknade till en träff och sände tre rapporter till staben.",
                            "Det blev ett telegram från staben, ett stridslarm och två skaderapporter."]
    assert sentences(Counter()) == []


@pytest.mark.parametrize("n", [1, 2, 12, 13, 1200])
def test_the_sentences_have_english_in_every_form(n):
    keys = ["sonar.new_contact", "sonar.explosion", "practice", "torp.fired", "torp.run.hit", "radio.sent", "radio.message", "off.battle_stations", "damage"]
    for m in range(1, 1 << len(keys)):
        for text in sentences(Counter({k: n for i, k in enumerate(keys) if m >> i & 1})):
            said = en.tr(text)
            assert not en.saknas(text) and not SWEDISH.search(said), text
            for part in re.split(r", | och ", text.rstrip(".")):                # varje led som när det står ensamt
                assert en.tr(part).removeprefix("The day brought ").removeprefix("We ") in said, (text, said)


def test_the_day_counts_what_was_said_also_after_the_rows_are_gone():
    log = PatrolLog()
    for t in range(5):
        log.report(t, _r("sonar.new_contact"), t > 0)
    log.report(6, _r("damage.more", count=3), False)
    log.report(7, _r("sonar.explosion", practice=True), False)
    log.rows = log.rows[-1:]
    (d,) = _days(log.read(()), log.marks)
    assert d["text"] == ["Vi hörde fem nya kontakter och en signalladdning.", "Det blev tre skaderapporter."]
    full = [(t, "torp.fired", 1, 0) for t in range(DAY - 10, DAY - 10 + MARKS)]           # de äldsta räknade är borta: dagen är inte hel
    assert [d["text"] for d in _days([(1, _r()), (DAY, _r())], full)] == [[], [f"Vi sköt {MARKS - 10} torpeder."]]


def test_the_choice_prefers_what_mattered_and_different_things():
    rows = [(i * 60, _r("sonar.new_contact", alarm=True)) for i in range(600)]
    rows[300] = (300 * 60, _r("sonar.torpedo", alarm=True))
    rows[10] = (600, _r("off.suggest.shake", alarm=True, kind="suggest"))
    top = sorted(chosen(rows))
    assert 300 in top and 0 in top and 10 not in top and len(top) <= TOP
    same = [i for i in top if i != 300]
    assert all(b - a >= APART_S / 60 for a, b in zip(same, same[1:]))
    many = [(d * DAY + i * 3600, _r(typ, alarm=True)) for d in range(6) for i, typ in enumerate(sorted(WEIGHT)[:12])]
    assert {sum(r.get("top", 0) for r in d["rader"]) for d in _days(many)} == {TOP_LONG}


def test_the_types_that_weigh_and_count_are_real_reports():
    assert set(WEIGHT) | COUNTED <= set(PHRASES)
    assert weight(_r("radio.message", text="", telegram=1, telegram_kind="telegram")) == 1


def _ended(lang):
    room = Room("duell-ovning", 4)
    a, _ = room.take(), room.take()
    a.speak(lang)
    for text in ("kurs 090", "djup 60", "kurs mot zqxvord"):
        a.handle(json.dumps({"op": "command", "a": [text]}))
    room.games[0].station(RadioStation)._telegram("FRÅN HUVUDSTABEN. ER RAPPORT NR 3 MOTTAGEN.")
    for _ in range(90):
        room.step(1.0)
    a.push()
    a.handle(json.dumps({"op": "command", "a": ["avbryt uppdraget bekräftat"]}))
    room.step(1.0)
    ev = [e["f"] for e in json.loads(a.push())["push"]["ev"] if e["__c"].endswith(":GameEnded")]
    return room, ev[0]["summary"]


@pytest.mark.parametrize("lang", ["sv", "en"])
def test_the_final_report_has_the_days_in_the_captains_language(lang):
    room, summary = _ended(lang)
    g = room.games[0]
    said = [r["text"] for d in summary["days"] for r in d["rader"]]
    assert len(said) == len(g.patrol_log()) >= 5 and any("090" in t for t in said)
    assert "zqxvord" not in json.dumps(summary["days"])
    if lang == "en":
        assert not SWEDISH.search(json.dumps([[d["rader"]] for d in summary["days"]], ensure_ascii=False))
    for id in (b.id for b in g.world.all_boats if b is not g.boat):
        assert not re.search(rf"\b{re.escape(id)}\b", json.dumps(summary["days"]))


def test_the_days_are_never_saved():
    room, summary = _ended("sv")
    g = room.games[0]
    assert summary["days"] and "days" not in g.ending and '"days"' not in json.dumps(g.sea.to_state())
    assert Sea.from_state(json.loads(json.dumps(g.sea.to_state()))).games[0].ending == g.ending


def test_our_own_report_about_a_named_ship_is_english():
    """Rapportens remsa står i dagens logg: med ett sovjetiskt fartygs namn blev resten av meningen kvar på svenska (sett 2026-12-26)."""
    text = "S-90 HANDELSFARTYG, SOVJETISKT, METALLURG ANOSOV, I 49,2 Ö 22,8 N, KURS 253, 11 KNOP (GOD)."
    assert not en.saknas(text) and en.tr(text) == "S-90 MERCHANT, SOVIET, METALLURG ANOSOV, AT 49.2 E 22.8 N, COURSE 253, 11 KNOTS (GOOD)."
