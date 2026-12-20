"""Anslutningsprovet (`kalibrering/anslutningsprov.py`, planens V6): reglerna för platserna utan nät, och ett kort lopp
mot en lokalt startad server med kortade `GRACE_S` och `REST_AFTER_S`."""
import json

import pytest

from types import SimpleNamespace

from kalibrering.anslutningsprov import Bot, Larm, Watch, parse, run, server_lines

GRACE, REST = 120.0, 900


def _watch():
    larm = Larm()
    return Watch(larm, GRACE, REST), larm


def _kinds(larm):
    return [a["typ"] for a in larm.items]


def test_starpom_on_time_and_rest_on_time_give_no_alarm():
    w, larm = _watch()
    w.see([["K-114", "kapten"], ["K-119", "kapten"]], 0, 0.0)
    w.dropped(0, 10.0)
    w.see([["K-114", "borta"], ["K-119", "kapten"]], 0, 10.5)
    w.tick(0, 100.0, True)
    w.see([["K-114", "starpom"], ["K-119", "kapten"]], 0, 130.5)
    w.see([["K-114", "vila"], ["K-119", "kapten"]], 905, 220.0)
    w.see([["K-114", "kapten"], ["K-119", "kapten"]], 1000, 230.0)
    w.tick(1000, 300.0, True)
    assert larm.items == []
    assert w.changes[("starpom", "vila")] == 1


def test_starpom_before_grace_is_an_alarm_but_not_when_all_left():
    w, larm = _watch()
    w.see([["K-114", "kapten"], ["K-119", "kapten"]], 0, 0.0)
    w.dropped(0, 10.0)
    w.see([["K-114", "starpom"], ["K-119", "kapten"]], 0, 20.0)
    assert _kinds(larm) == ["starpom_för_tidigt"]
    w2, larm2 = _watch()
    w2.see([["K-114", "kapten"]], 0, 0.0)
    w2.dropped(0, 10.0)
    w2.exempt_all()                     # den siste gick: starpom genast, med flit
    w2.see([["K-114", "starpom"]], 0, 10.5)
    assert larm2.items == []


def test_rest_too_early_too_late_or_never():
    w, larm = _watch()
    w.see([["A", "kapten"], ["B", "kapten"], ["C", "kapten"], ["D", "kapten"]], 0, 0.0)
    w.see([["A", "starpom"], ["B", "starpom"], ["C", "starpom"], ["D", "kapten"]], 0, 0.0)
    w.see([["A", "vila"], ["B", "starpom"], ["C", "starpom"], ["D", "kapten"]], 600, 60.0)
    w.see([["A", "vila"], ["B", "vila"], ["C", "starpom"], ["D", "kapten"]], 1000, 100.0)
    w.tick(1100, 110.0, True)
    assert sorted(_kinds(larm)) == ["vila_för_tidigt", "vila_sent", "vila_uteblir"]


def test_a_boat_without_captain_or_starpom_and_a_captain_left_standing():
    w, larm = _watch()
    w.see([["A", "kapten"], ["B", "kapten"], ["C", "kapten"]], 0, 0.0)
    w.dropped(0, 1.0)
    w.dropped(1, 1.0)
    w.see([["A", "borta"], ["B", "kapten"], ["C", "kapten"]], 0, 1.2)
    w.tick(0, 10.0, True)
    assert larm.items == []             # inom GRACE_S: havet väntar, och servern har 15 s på sig att märka B
    w.tick(0, 140.0, False)             # ingen bot ser platserna: provet vet inget nytt
    assert larm.items == []
    w.tick(0, 140.0, True)
    assert sorted(_kinds(larm)) == ["kapten_kvar", "utan_befäl"]


def test_a_new_boat_on_the_seat_starts_over_and_an_unknown_seat_is_an_alarm():
    w, larm = _watch()
    w.see([["A", "starpom"]], 0, 0.0)
    w.see([["E", "ledig"]], 500, 50.0)  # `Room.renew`: en ny båt, ingen vila att räkna
    w.see([["E", "vila"]], 510, 51.0)
    assert larm.items == []
    w.see([["E", "spöke"]], 520, 52.0)
    assert _kinds(larm) == ["utan_befäl"]


def _report(typ):
    return {"__c": "sim.events:ReportDelivered", "f": {"report": {"f": {"type": typ, "text": ""}}}}


def test_a_captain_back_from_starpom_gets_the_situation_report():
    larm = Larm()
    prov = SimpleNamespace(larm=larm, watch=Watch(larm, GRACE, REST), scale=10)
    bot = Bot(prov, 0)
    bot.handback_by = 280
    bot._push({"s": {"now": 110}, "ev": [_report("xo.handback")]})
    bot._push({"s": {"now": 400}, "ev": []})
    assert larm.items == []
    bot.handback_by = 580                # tillbaka, men ingen lägesrapport kom
    bot._push({"s": {"now": 600}, "ev": []})
    bot.handback_by = 900                # starpom hade redan lämnat befälet (ett larm kallade kaptenen)
    bot._push({"s": {"now": 720}, "ev": [_report("xo.captain_has")]})
    assert _kinds(larm) == ["ingen_lägesrapport", "utan_befäl"]


def test_the_server_log_skips_only_what_is_known_and_harmless(tmp_path):
    p = tmp_path / "server.log"
    p.write_text("karibien: epok 1 slut (havet), arkiverad i x\n\nTraceback (most recent call last):\n")
    assert server_lines(p) == ["Traceback (most recent call last):"]


def test_the_arguments():
    a = parse(["botar=4", "timmar=1", "grace=10", "vila=60"])
    assert (a["bots"], a["hours"], a["grace"], a["rest"]) == (4, 1.0, 10.0, 60)
    with pytest.raises(SystemExit):
        parse(["botar=9"])


@pytest.mark.slow
def test_bots_that_drop_log_out_and_change_keys_break_no_rule(tmp_path):
    """Fyra botar i Karibien genom lobbyn, `GRACE_S` 6 s och `REST_AFTER_S` 60 spelsekunder: varje slags avbrott,
    utloggning och ny nyckel minst en gång, alla går mitt i och sist (området stängs och öppnas likadant), och inget
    larmar: samma båt tillbaka, starpom och vilan i tid, lägesrapporten, inga felrader i serverns logg."""
    r = run(bots=4, hours=0.15, scale=10, seed=1, pause=4, wall_min=4, grace=6, rest=60, out=tmp_path)
    assert r["larm"] == [], json.dumps(r["larm"], ensure_ascii=False, indent=1)
    for kind in ("kort", "långt (vila)", "långt (starpom)", "utloggning", "ny nyckel"):
        assert r["steg"].get(kind, 0) >= 1, r["steg"]
    assert r["steg"]["alla går"] == 3 and r["öppnat_igen"] == 2
    assert r["byten"].get("starpom ⇒ vila", 0) >= 1 and r["byten"].get("vila ⇒ kapten", 0) >= 1
    log = (tmp_path / "karibien-1.jsonl").read_text()
    assert '"xo.handback"' in log
