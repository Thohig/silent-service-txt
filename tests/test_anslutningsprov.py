"""Anslutningsprovet (`kalibrering/anslutningsprov.py`, planens V6): reglerna för platserna utan nät, och ett kort lopp
mot en lokalt startad server med kortade `GRACE_S` och `REST_AFTER_S`."""
import json

import pytest

from types import SimpleNamespace

from kalibrering.anslutningsprov import FIRST_PLAN, Bot, Larm, Prov, Watch, names_differ, parse, run, server_lines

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


def test_a_staff_boat_is_a_known_place_and_nothing_else_is():
    """Medbåten kommer på en egen plats medan havet går (M10.2): den har ingen kapten, och det är inget larm."""
    w, larm = _watch()
    w.see([["K-114", "kapten"]], 0, 0.0)
    w.see([["K-114", "kapten"], ["B-135", "staben"]], 60, 6.0)
    assert larm.items == []
    w.see([["K-114", "kapten"], ["B-135", "ingen"]], 60, 6.0)
    assert _kinds(larm) == ["utan_befäl"]



def test_rest_too_early_too_late_or_never():
    w, larm = _watch()
    w.see([["A", "kapten"], ["B", "kapten"], ["C", "kapten"], ["D", "kapten"]], 0, 0.0)
    w.see([["A", "starpom"], ["B", "starpom"], ["C", "starpom"], ["D", "kapten"]], 0, 0.0)
    w.see([["A", "vila"], ["B", "starpom"], ["C", "starpom"], ["D", "kapten"]], 600, 60.0)
    w.see([["A", "vila"], ["B", "vila"], ["C", "starpom"], ["D", "kapten"]], 1000, 100.0)
    w.tick(1100, 110.0, True)
    assert sorted(_kinds(larm)) == ["vila_för_tidigt", "vila_sent", "vila_uteblir"]


def test_an_older_row_through_a_slower_bot_is_no_change():
    """Botarna har var sin anslutning: en som ligger efter lämnar raden från före vilan, i samma spelsekund eller strax före."""
    w, larm = _watch()
    w.see([["A", "kapten"]], 0, 0.0)
    w.see([["A", "starpom"]], 100, 10.0)
    for game, who in ((1000, "vila"), (1000, "starpom"), (998, "starpom"), (1000, "vila")):
        w.see([["A", who]], game, 100.0)
    assert larm.items == []
    assert w.who(0) == "vila" and w.changes[("starpom", "vila")] == 1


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


def test_a_key_whose_boat_ended_while_all_were_gone_gets_a_new_boat_without_alarm():
    """Båten slutade strax innan alla gick: provets bild har den gamla platsen som kapten (ingen såg något efter),
    men nyckeln får rätteligen en ledig båt, eller platsen förnyad under nytt namn när ingen är ledig."""
    larm = Larm()
    prov = SimpleNamespace(larm=larm, watch=Watch(larm, GRACE, REST), scale=10)
    prov.watch.see([["K-114", "kapten"], ["K-119", "kapten"], ["K-120", "ledig"]], 0, 0.0)
    bot = Bot(prov, 0)
    bot.n, bot.name = 2, "K-120"        # en ledig båt; botens egen bild såg slutet
    bot._judge_return({"new_boat": True}, {"seats": [["K-114", "starpom"]]}, 0, "K-114", True)
    assert larm.items == [] and bot.renewed_from == 0
    bot.n, bot.name = 0, "K-131"        # ingen ledig båt: platsen förnyad (`Room.renew`), syns i första sändningen
    bot._judge_return({"new_boat": True}, {"seats": [["K-131", "kapten"]]}, 0, "K-114", False)
    assert larm.items == [] and bot.renewed_from == 0
    assert not names_differ(["K-114", "K-119"], ["K-131", "K-119"], 0)
    assert names_differ(["K-114", "K-119"], ["K-114", "K-140"], 0)
    bot.n, bot.name = 2, "K-120"        # båten gick och ändå en annan: fel
    bot._judge_return({"new_boat": True}, {"seats": [["K-114", "starpom"]]}, 0, "K-114", False)
    assert _kinds(larm) == ["fel_båt"]


def test_seats_nobody_comes_back_to_are_checked_again_after_the_reopening():
    w, larm = _watch()
    w.see([["A", "kapten"], ["B", "kapten"]], 0, 0.0)
    w.see([["A", "starpom"], ["B", "kapten"]], 0, 1.0)   # A: en lämnad nyckel, starpom för båten
    w.exempt_all()                      # alla går
    w.tick(REST + 600, 100.0, True)
    assert larm.items == []
    w.lift()                            # öppnat igen och botarna tillbaka; A vilar aldrig
    w.tick(REST + 600, 200.0, True)
    assert _kinds(larm) == ["vila_uteblir"]


class _Running:
    def done(self):
        return False


def test_the_first_plan_is_done_in_order_whatever_else_happens(tmp_path):
    prov = Prov("ws://x", "http://x", 0, tmp_path, 4, 1.0, 10, 1, 1.0, 1000.0, 1.0, 6.0, 60)
    for b in prov.bots:
        b.ws = object()
    kinds = []
    for _ in FIRST_PLAN:
        prov.done["slut"] += 1          # en båt som slutat och kommit in igen, och alla går: inga steg ur planen
        prov.done["alla går"] += 1
        prov.tasks.add(_Running())      # in igen efter slut
        kinds.append(prov.choose()[1])
    assert tuple(kinds) == FIRST_PLAN


def test_the_server_log_skips_only_what_is_known_and_harmless(tmp_path):
    p = tmp_path / "server.log"
    p.write_text("karibien: epok 1 slut (havet), arkiverad i x\n\nTraceback (most recent call last):\n")
    assert server_lines(p) == ["Traceback (most recent call last):"]


def test_the_arguments():
    a = parse(["botar=4", "timmar=1", "grace=10", "vila=60"])
    assert (a["bots"], a["hours"], a["grace"], a["rest"]) == (4, 1.0, 10.0, 60)
    assert a["pause"] == 0.0 and parse(["paus=60"])["pause"] == 60.0        # utan pauser om inget annat sägs
    with pytest.raises(SystemExit):
        parse(["botar=9"])


@pytest.mark.slow
def test_without_pauses_the_sea_runs_at_full_speed(tmp_path):
    """paus=0: ingen bot går ut utom när alla går, och 9 spelminuter tar högst ett par minuter."""
    r = run(bots=4, hours=0.15, scale=10, seed=1, wall_min=4, grace=6, rest=60, out=tmp_path)
    assert r["larm"] == [], json.dumps(r["larm"], ensure_ascii=False, indent=1)
    assert set(r["steg"]) <= {"alla går", "slut"} and r["steg"]["alla går"] == 3
    assert r["spel_h"] >= 0.15 and r["vägg_min"] <= 3.5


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
