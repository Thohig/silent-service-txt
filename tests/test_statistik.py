"""Statistiken ur händelseloggen (S1): `server/statistik.py`, `k114-admin statistik`, och det området skriver för den."""
import json

import pytest

from server import admin, statistik
from server.handelser import EventLog, files, read, stamp
from server.omrade import Area, area_path
from server.spelare import new_key

NOW = 1_800_000_000.0
DAY = 86400
A, B, C = "aaaa1111aaaa1111", "bbbb2222bbbb2222", "cccc3333cccc3333"        # spelarna
ADR = "dddd4444dddd4444"
CMD = json.dumps({"op": "command", "a": ["kurs 90"]})


def _dead(gaps, busy=0):
    end = sum(gaps) + busy
    return {"end": end, "gaps": gaps, "gaps_strict": [sum(gaps)], "busy": busy, "counts": {"kontakt": len(gaps) - 1},
            "moments": len(gaps) - 1, "moments_strict": 0}


def _log(root, name, rows):
    """Raderna (tid i s före NOW, slag, fält) till loggen `name`."""
    d = root / "logg"
    d.mkdir(exist_ok=True)
    with open(d / f"{name}.jsonl", "a") as f:
        for ago, slag, fields in rows:
            f.write(json.dumps({"tid": stamp(NOW - ago), "slag": slag, **fields}) + "\n")


@pytest.fixture
def root(tmp_path):
    k = {"omrade": "karibien"}
    a, b = {**k, "bat": 0, "id": "OWN"}, {**k, "bat": 1, "id": "OWN2"}
    _log(tmp_path, "karibien", [
        # A: 40 min, bruten i 2 min, 18 min till; loggar ut 3 h in i patrullen
        (5 * DAY, "in", {**a, "hav": 0, "spelare": A, "adress": ADR, "ny": True}),
        (5 * DAY - 2400, "ut", {**a, "hav": 7200, "spelare": A, "patrull": 7200, "dotid": _dead([600, 1200, 5400])}),
        (5 * DAY - 2520, "in", {**a, "hav": 7300, "spelare": A}),
        (5 * DAY - 3600, "ut", {**a, "hav": 10800, "spelare": A, "patrull": 10800, "dotid": _dead([600, 600], busy=1200)}),
        # B: sänkt av A:s båt efter 2 h; raden `ut` från före S1 (utan utfall)
        (4 * DAY, "in", {**b, "hav": 20000, "spelare": B, "adress": ADR, "ny": True}),
        (4 * DAY - 600, "bat_sankt", {**b, "hav": 27200, "spelare": B, "adress": ADR, "av": "OWN", "av_spelare": A}),
        (4 * DAY - 660, "ut", {**b, "hav": 27200, "spelare": B, "adress": ADR}),
        # A:s båt sänkt medan han var borta
        (3 * DAY, "bat_sankt", {**a, "hav": 40000, "spelare": A}),
        (3 * DAY, "slut", {**a, "hav": 40000, "spelare": A, "utfall": "lost", "patrull": 40000}),
        (3 * DAY, "skott", {**b, "spelare": B, "torped": "53-61"}),
        (3 * DAY, "sankt", {**k, "fartyg": "DD1", "av": "OWN2", "spelare": B}),
        (3 * DAY, "sankt", {**k, "fartyg": "M3", "neutralt": True}),
        (3 * DAY, "omplacering", {**k, "vad": "begaran", "nekad": "for_fa"}),
        (3 * DAY, "omplacering", {**k, "vad": "begaran"}),
        (3 * DAY, "omplacering", {**k, "vad": "utfall", "ja": 2, "nej": 0, "omplaceras": True}),
        (3 * DAY, "omplacering", {**k, "vad": "utford", "till": "norska"}),
    ])
    c = {"omrade": "clyde", "bat": 0, "id": "OWN"}
    _log(tmp_path, "clyde", [
        (7200, "in", {**c, "hav": 0, "spelare": C, "ny": True}),
        (7170, "ut", {**c, "hav": 30, "spelare": C, "utfall": "quit", "patrull": 30}),
        (600, "in", {**c, "hav": 50, "spelare": A, "ny": True}),                    # inne nu
    ])
    _log(tmp_path, "lobby", [
        (3 * DAY, "sparr", {"omrade": "karibien", "sparr": "spelare", "vem": A, "auto": True, "skal": "omplacerad"}),
        (2 * DAY, "sparr", {"sparr": "spelare", "vem": B, "auto": True, "skal": "två egna båtar sänkta på ett dygn"}),
        (DAY, "sparr", {"sparr": "adress", "vem": ADR, "skal": "Nisse saboterar"}),
        (DAY, "nekad", {"sparr": "adress", "vem": ADR, "adress": ADR}),
        (DAY, "sparr_hav", {"sparr": "adress", "vem": ADR}),
    ])
    return tmp_path


def test_players_sessions_and_how_they_end(root):
    r = statistik.collect(root, now=NOW)
    k = r["omraden"]["karibien"]
    assert r["alla"]["spelare"] == 3 and k["spelare"] == 2 and k["besok"] == 3
    # A:s två besök med 2 min emellan är en session på en timme; B:s är 11 min
    assert k["sessioner"] == {"antal": 2, "median_s": 2130, "p90_s": 3306, "korta": 0, "utan_slut": 0}
    assert k["slutar"]["utloggad"] == {"antal": 1, "patrull": {"median_s": 10800, "p90_s": 10800}}
    assert k["slutar"]["lost"] == {"antal": 1, "patrull": {"median_s": 7200, "p90_s": 7200}}       # ur `bat_sankt` och `ny`
    assert k["patruller"] == {"lost": {"antal": 1, "patrull": {"median_s": 40000, "p90_s": 40000}}}
    # A är tillbaka (i Clyde), C gick för två timmar sedan: bara B har slutat
    assert list(r["alla"]["sista"]) == ["lost"] and r["alla"]["sista"]["lost"]["antal"] == 1
    c = r["omraden"]["clyde"]
    assert c["sessioner"]["korta"] == 1 and c["sessioner"]["utan_slut"] == 1 and list(c["slutar"]) == ["quit"]


def test_dead_time_uses_the_same_definition_as_the_calibration(root):
    from kalibrering import dotid
    d = statistik.collect(root, now=NOW)["omraden"]["karibien"]["dotid"]
    st = dotid.stats([_dead([600, 1200, 5400]), _dead([600, 600], busy=1200)])
    assert d["besok"] == 2 and d["alla"]["median_s"] == st["median"] == 600 and d["alla"]["langsta_s"] == 5400
    assert d["alla"]["andel_over_30_min"] == round(5400 / 9600, 3) == round(st["long"], 3)
    assert d["jagad_andel"] == 0.125 and d["handelser"] == {"kontakt": 3}
    assert statistik.collect(root, now=NOW)["omraden"]["clyde"]["dotid"] == {"besok": 0}


def test_sinkings_moves_and_bans(root):
    r = statistik.collect(root, now=NOW)
    k = r["omraden"]["karibien"]
    assert k["skott"] == 1 and k["sankta"] == {"antal": 2, "av_spelare": 1, "neutrala": 1}
    assert k["forluster"] == {"antal": 2, "av_egen_bat": 1, "kaptenen_borta": 1}
    assert k["omplaceringar"] == {"begarda": 1, "nekade": 1, "bifallna": 1, "fallna": 0, "utforda": 1}
    assert r["alla"]["sparrar"] == {"antal": 3, "omplacering": 1, "hemkallad": 1, "administratoren": 1, "havda": 1,
                                    "nekade_inpasseringar": 1, "sparkade": 0}


def test_an_area_and_the_last_days(root):
    r = statistik.collect(root, "karibien", now=NOW)
    assert list(r["omraden"]) == ["karibien"] and r["alla"]["spelare"] == 2 and r["alla"]["sparrar"]["antal"] == 1
    r = statistik.collect(root, days=1, now=NOW)
    assert list(r["omraden"]) == ["clyde"] and r["alla"]["forluster"]["antal"] == 0 and r["alla"]["spelare"] == 2
    r = statistik.collect(root, "karibien", days=4, now=NOW)            # A:s session slutade före gränsen
    assert r["alla"]["spelare"] == 1 and list(r["alla"]["slutar"]) == ["lost"]


def test_the_output_has_only_numbers_and_times(root, capsys):
    """Inga adresser, namn, skäl som någon skrivit eller hashar, inte ens början av dem."""
    for args in (["statistik"], ["statistik", "--json"], ["statistik", "karibien", "--dygn", "3650", "--json"]):
        assert admin.main(["--data", str(root), *args]) == 0
        out = capsys.readouterr().out
        assert "karibien" in out
        for secret in (A, B, C, ADR, "Nisse", "OWN"):
            assert secret[:6] not in out, (args, secret)
    json.loads(out)


def test_the_text_and_the_empty_log(root, tmp_path_factory, capsys):
    out = statistik.text(statistik.collect(root, now=NOW))
    assert "sänkt" in out and "median 3 h 00 min" in out and "spärrar 3: omplacering 1" in out
    empty = tmp_path_factory.mktemp("tom")
    assert admin.main(["--data", str(empty), "statistik"]) == 0
    assert capsys.readouterr().out == "Inga händelser.\n"
    assert admin.main(["--data", str(empty), "statistik", "atlantis"]) == 1
    with pytest.raises(SystemExit):
        admin.main(["--data", str(empty), "statistik", "--dygn", "0"])


# ---------------------------------------------------------------------- det området skriver
def _rows(root):
    return list(read(files(root, "karibien")))


def _play(area, seconds, t0=0.0):
    for i in range(1, seconds + 1):
        area.frame(t0 + i)


def test_the_area_measures_each_visit(tmp_path):
    from sim.events import ReportDelivered
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, new_key(), "a" * 32)
    g = a.room.games[0]
    before = len(g.bus._handlers[ReportDelivered])
    a.message(1, CMD)
    _play(a, 90)
    a.save()                                            # prenumerationen går aldrig till sparfilen
    a.leave(1)
    ut = _rows(tmp_path)[-1]
    assert ut["slag"] == "ut" and ut["patrull"] == g.now - g.world.boarded_t(g.boat.id) > 0 and "utfall" not in ut
    d = ut["dotid"]
    assert 0 < d["end"] <= ut["patrull"] and sum(d["gaps"]) + d["busy"] <= d["end"] + len(d["gaps"])
    assert set(d) == {"end", "gaps", "gaps_strict", "busy", "counts", "moments", "moments_strict"}
    assert len(g.bus._handlers[ReportDelivered]) == before - 1 and not a.stays
    assert statistik.collect(tmp_path)["omraden"]["karibien"]["dotid"]["besok"] == 1


def test_a_sunk_boat_and_a_closed_area_are_in_the_log(tmp_path):
    a = Area("karibien", area_path(tmp_path, "karibien"), seed=3, now=0.0)
    a.enter(1, new_key(), "a" * 32)
    a.enter(2, new_key(), "b" * 32)
    _play(a, 5)
    b = a.room.games[0].boat
    b.sunk = True
    a.room.games[0].world.end("lost", cause="prov", boat=b.id)
    _play(a, 20, 5.0)
    a.log_closed()                                      # en driftsättning med båda inne
    rows = _rows(tmp_path)
    slut = [r for r in rows if r["slag"] == "slut"]
    assert len(slut) == 1 and slut[0]["utfall"] == "lost" and slut[0]["kapten"] is True
    ut = [r for r in rows if r["slag"] == "ut"]
    assert [(r.get("utfall"), r["skal"]) for r in ut] == [("lost", "stangd"), (None, "stangd")]
    assert ut[0]["patrull"] == slut[0]["patrull"] < ut[1]["patrull"]
    a.log_closed()                                      # en gång
    assert len(_rows(tmp_path)) == len(rows)
    r = statistik.collect(tmp_path)["omraden"]["karibien"]
    assert set(r["slutar"]) == {"lost", "stangd"} and r["patruller"]["lost"]["antal"] == 1


def test_the_log_line_in_the_tool_leaves_out_the_gaps(tmp_path, capsys):
    EventLog(tmp_path, "karibien").write("ut", omrade="karibien", patrull=60, dotid=_dead([10, 20]))
    assert admin.main(["--data", str(tmp_path), "logg"]) == 0
    out = capsys.readouterr().out
    assert "patrull=60" in out and "gaps" not in out
