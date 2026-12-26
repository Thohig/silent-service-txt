"""Kandidaten mot den utlagda versionen (`kalibrering/jamforelse.py`, ST6): en version mot sig själv är grön, ett nytt fel rött."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kalibrering"))

import jamforelse as j  # noqa: E402
import skytt  # noqa: E402

SEAS, SEEDS = ("nord3", "norska", "clyde", "karibien"), (1, 2, 3)


def _rows() -> list[dict]:
    rows = [{"key": f"{sea} {phase} {bot}", "seed": s, "out": "pågår", "mins": 60, "shots": [], "larm": []}
            for sea in SEAS for phase in ("kris", "krig") for bot in ("ja", "nej", "slump") for s in SEEDS]
    _add(rows[:2], "råd_vänds", "plot.suggest (kurs 90 ⇒ 270), 3 min senare nav.suggest.lead 'kurs 270'")
    _add(rows[5:6], "fara_utan_råd", "jagare, inget råd på 61 s (djup 100, fart 6, inte jagade)")
    return rows


def _add(rows: list[dict], typ: str, text: str) -> None:
    for r in rows:
        r["larm"].append({"typ": typ, "klocka": "20:00:00", "text": text, "sammanhang": []})


CLASH = "sonar.suggest.slow 'fart 4' och 20 s senare eng.suggest.cavitation 'fart 12'"


def test_a_version_against_itself_is_green(capsys):
    rows = _rows()
    assert j.report(rows, copy.deepcopy(rows)) == 0
    assert "GRÖNT" in capsys.readouterr().out


def test_a_planted_clash_between_two_pieces_of_advice_is_red(capsys):
    new, old = _rows(), _rows()
    _add([r for r in new if r["key"].endswith("ja")], "råd_mot_varandra", CLASH)
    assert j.report(new, old) == 1
    out = capsys.readouterr().out
    assert "## rött råd_mot_varandra: " in out and "sonar.suggest.slow > eng.suggest.cavitation" in out
    assert j.report(old, new) == 0          # åt andra hållet är den rättad


def test_a_clash_in_one_sea_only_is_red_though_its_situations_are_few():
    new = _rows()
    _add([r for r in new if r["key"].startswith("nord3") and r["seed"] < 3], "råd_mot_varandra", CLASH)
    red, _ = j.compare(new, _rows())
    assert {k[0] for k, *_ in red} == {"råd_mot_varandra"}


def test_a_single_new_alarm_of_a_kind_that_varies_is_shown_but_not_red(capsys):
    new = _rows()
    _add(new[-3:], "råd_mot_varandra", CLASH)            # ett läge, tre botar
    assert j.report(new, _rows()) == 0
    assert "råd_mot_varandra" in capsys.readouterr().out


@pytest.mark.parametrize("typ", ["undantag", "sanningsid", "annan_fortsättning", "gammal_rad", "något_helt_nytt"])
def test_an_alarm_that_never_comes_by_chance_is_red_at_once(typ):
    new = _rows()
    _add(new[-1:], typ, "sonar.new: vad som helst")
    assert j.report(new, _rows()) == 1
    assert j.report(new, copy.deepcopy(new)) == 0        # men inte när den utlagda har det


def test_a_new_danger_without_advice_is_red_in_fewer_situations():
    new = _rows()
    _add([r for r in new if r["key"] == "norska krig ja"], "fara_utan_råd", "torped, inget råd på 61 s (djup 100, fart 6, inte jagade)")
    red, _ = j.compare(new, _rows())
    assert ("fara_utan_råd", "torped") in [k for k, *_ in red]


def test_the_known_ones_are_shown_and_never_red(capsys):
    new = _rows()
    _add(new, "säker_men_fel", "S-1 (destroyer): plottet 4,0 nm")
    assert j.report(new, _rows()) == 0
    assert "kända fynd" in capsys.readouterr().out


def test_different_games_are_not_compared(capsys):
    assert j.report(_rows()[:-1], _rows()) == 2
    assert "inte samma spel" in capsys.readouterr().out
    assert j.report([], []) == 2
    assert j.report(_rows(), _rows() * 2) == 2              # samma fil två gånger
    short = _rows()
    for r in short:
        r["mins"] = 1
    assert j.report(short, _rows()) == 2


def _boom(rows: list[dict], error: str, line: str) -> None:
    rows[-1]["larm"].append({"typ": "undantag", "klocka": "20:00:00", "text": error, "sammanhang": [f'  File "/x/sim/{line}', error]})


def test_another_exception_is_a_new_kind():
    new, old, same = _rows(), _rows(), _rows()
    _boom(old, "KeyError: 'x'", 'sea.py", line 10, in wake')
    _boom(same, "KeyError: 'y'", 'sea.py", line 12, in wake')
    _boom(new, "ZeroDivisionError: division by zero", 'plot.py", line 3, in solve')
    assert j.report(same, old) == 0
    assert j.report(new, old) == 1


def _pairs(lost: int, given: int = 24) -> list[dict]:
    row = {"key": "duell krig ja", "out": "", "mins": 480, "shots": [], "larm": []}
    return [{**row, "seed": s, "med": s <= lost, "utan": False} if s <= given else {**row, "seed": s, "ej_givet": True} for s in range(1, 25)]


def test_a_task_lost_more_often_or_never_given_is_red():
    assert j.report(_pairs(7), _pairs(7)) == 0
    assert j.report(_pairs(8), _pairs(7)) == 0
    assert j.report(_pairs(24), _pairs(7)) == 1
    assert j.tasks(_pairs(0, given=0), _pairs(0))[0][0][0] == "uppdraget_ges_inte"


def test_a_transition_no_longer_reached_is_red():
    row = {"seed": 1, "out": "pågår", "mins": 60, "shots": [], "larm": [], "över": True}
    old = [{**row, "key": f"följ karibien kris {s}"} for s in ("stammen", *(f"{a} {b}" for a in ("order", "råd", "framme", "svar")
                                                                           for b in ("ut", "vila", "hytten", "spara")))]
    new = [old[0], *({**r, "saknas": "nåddes inte"} for r in old[1:])]
    assert j.report(old, old) == 0
    assert j.report(new, old) == 1
    assert j.report([*old[:2], *({**r, "saknas": "nåddes inte"} for r in old[2:])], old) == 1       # 1 av 16 kvar
    assert j.report([{**r, "saknas": "x"} if r["key"].endswith("vila") else r for r in old], old) == 1       # ett sätt borta
    assert j.report([{**r, "saknas": "x"} if "framme" in r["key"] else r for r in old], old) == 1       # ett skede borta


def test_every_rule_of_the_oracle_that_varies_exists():
    """Ett slag i `VARIES` som ingen regel ger är felskrivet, och blir då rött vid det första larmet."""
    import re
    text = (Path(skytt.__file__).parent / "orakel.py").read_text()
    assert set(j.VARIES) <= set(re.findall(r'self\.flag\("(\w+)"', text))


def test_ihop_ignores_the_commit_the_measurement_ran_against(tmp_path):
    """Flödet i Actions (`matning.yml`) skickar alla argumenten till `ihop`, också `mot=<commit>`."""
    (tmp_path / "a.json").write_text(json.dumps({"rows": _rows()}))
    assert skytt.sea_main(["ihop", str(tmp_path / "a.json"), "läge=snabbt", f"mot={'5' * 40}", "frön=1,2", "--ut", str(tmp_path / "b.json")]) == 1


def test_ihop_takes_the_deployed_result_and_gives_its_verdict(tmp_path):
    new, old = _rows(), _rows()
    _add(new, "råd_mot_varandra", CLASH)
    for name, rows in (("ny", new), ("ute", old)):
        (tmp_path / f"{name}.json").write_text(json.dumps({"rows": rows}, ensure_ascii=False))
    ny, ute = str(tmp_path / "ny.json"), str(tmp_path / "ute.json")
    assert skytt.sea_main(["ihop", ny, f"ute={ute}"]) == 1
    assert skytt.sea_main(["ihop", ute]) == 1            # utan jämförelsen är varje larm rött …
    assert skytt.sea_main(["ihop", ute, f"ute={ute}"]) == 0     # … med den bara de nya


def test_boats_lost_everywhere_is_red_and_the_losses_are_always_told(capsys):
    lost = [{**r, "out": "lost"} for r in _rows()]
    assert j.report(lost, _rows()) == 1 and "förlorade båtar" in capsys.readouterr().out
    assert j.report(_rows(), lost) == 0
    assert j.report(lost, lost) == 0
    one = _rows()
    one[0]["out"] = "lost"
    assert j.report(one, _rows()) == 0                       # en båt är slump
    assert "1 mot 0" in capsys.readouterr().out


def _with_borta() -> list[dict]:
    """Också spelen med två båtar i rummet: utfallet är båda båtarnas, "lost, pågår"."""
    return _rows() + [{"key": f"{sea} {phase} borta", "seed": s, "out": "pågår", "mins": 120, "shots": [], "larm": []}
                      for sea in SEAS for phase in ("kris", "krig") for s in SEEDS]


def test_one_of_the_two_boats_lost_is_a_loss(capsys):
    """Granskningen av PR 43: alla borta-spel "lost, pågår" gav grönt och "0 mot 0"."""
    new = _with_borta()
    for r in new:
        if r["key"].endswith("borta"):
            r["out"] = "lost, pågår"
    assert j.report(new, _with_borta()) == 1
    out = capsys.readouterr().out
    assert "24 mot 0    av 24   boten borta" in out and "## rött förlorade_båtar" in out
    assert j.report(_with_borta(), new) == 0


def test_a_room_with_one_boat_left_must_still_play_its_time_out():
    old = _with_borta()
    for r in old:
        if r["key"].endswith("borta"):
            r["out"] = "lost, pågår"
    new = copy.deepcopy(old)
    for r in new:
        if r["key"].endswith("borta"):
            r["mins"] = 5
    assert "spelet_slutar_i_förtid" in {x[0][0] for x in j.played(new, old)}


def test_many_games_that_end_with_another_outcome_are_red_and_told(capsys):
    """Granskningen av PR 43: alla spel i ett hav slut med `neutral_sunk` efter fem minuter gav grönt, och inget skrevs ut."""
    new = _rows()
    for r in new:
        if r["key"].startswith("clyde"):
            r.update(out="neutral_sunk", mins=50)
    assert j.report(new, _rows()) == 1
    out = capsys.readouterr().out
    assert "## rött slutar_oftare" in out and "slutar_oftare neutral_sunk, havet clyde" in out
    assert "18 mot 0    neutral_sunk" in out and "54 mot 72   pågår" in out
    assert j.report(_rows(), new) == 0
    one = _rows()
    one[0]["out"] = "neutral_sunk"
    assert j.report(one, _rows()) == 0                       # ett spel är slump, men det skrivs ut
    assert "1 mot 0    neutral_sunk" in capsys.readouterr().out


def test_coming_home_when_called_home_is_no_fault():
    old = [{**r, "key": r["key"].replace("kris", "hem")} for r in _rows()]
    new = [{**r, "out": "patrol_done"} if " hem " in r["key"] else r for r in old]
    assert j.report(new, old) == 0
    assert j.report([{**r, "out": "nuclear"} if " hem " in r["key"] else r for r in old], old) == 1


def test_a_task_that_crashes_before_it_is_given_is_compared(monkeypatch, capsys):
    """Granskningen av PR 43: kraschen gav "samma fil två gånger?" och felkod 2 åt båda håll."""
    import overgangar

    def boom(job):
        raise ZeroDivisionError("planterat")
    row = {"seed": 1, "out": "pågår", "mins": 160, "shots": [], "larm": [], "över": True}
    walks = lambda k: [{**row, "key": f"{k} karibien kris {s}"} for s in ("stammen", "order ut", "råd vila", "framme spara")]      # noqa: E731
    monkeypatch.setattr(overgangar, "run", boom)
    crash = skytt._job(("över", "följ", "karibien", "kris", 1, overgangar.STEG, overgangar.SÄTT, False))
    crash = crash if isinstance(crash, list) else [crash]
    whole, broken = walks("följ") + walks("frakt"), crash + walks("frakt")
    assert j.report(broken, whole) == 1
    assert "## rött undantag" in capsys.readouterr().out
    assert j.report(whole, broken) == 0                      # kandidaten har rättat felet
    assert skytt.sea_report(crash) and "INGET PRÖVAT" in capsys.readouterr().out


def test_the_full_mode_against_another_version_needs_its_seeds():
    """Annars tar övergångarna fröet ur dagens datum, i varje körning för sig."""
    import matning_ci
    with pytest.raises(SystemExit, match="frön="):
        skytt.sea_main(["läge=fullt", f"mot={'5' * 40}"])
    with pytest.raises(SystemExit, match="frön="):
        matning_ci.sea_plan({"argument": {"läge": "fullt", "mot": "5" * 40}})
    assert matning_ci.sea_plan({"argument": {"läge": "fullt", "mot": "5" * 40, "frön": "1-2"}})


def test_the_freight_course_after_the_baffles_is_a_known_find_and_other_pairs_are_not():
    known = lambda text: skytt.known({"typ": "råd_vänds", "text": text})        # noqa: E731
    assert known("OWN2: plot.suggest (kurs 44 ⇒ 344), 2 min senare off.suggest.freight_course 'kurs 053, fart 5'")
    assert known("OWN2: sonar.baffles.clear (fart 4 ⇒ 13), 2 min senare off.suggest.freight_course 'kurs 054, fart 5'")
    assert not known("OWN2: eng.suggest.cavitation (fart 4 ⇒ 13), 2 min senare off.suggest.freight_course 'kurs 054, fart 5'")
    assert not known("OWN2: off.suggest.freight_course (kurs 54 ⇒ 13), 2 min senare plot.suggest 'kurs 013'")
    assert skytt._pair({"text": "OWN: first.step (djup 36 ⇒ 60), 8 min senare first.step 'periskopdjup'"}) == ["first.step"] * 2


def test_games_that_stop_early_are_red():
    new = _rows()
    for r in new[::5]:
        r["mins"] = 0
    assert j.report(new, _rows()) == 1
    gone = _rows()
    for r in gone[::5]:
        r["mins"], r["out"] = r["mins"] // 2, "patrol_done"        # hemma: ett spel med utfall får vara kort
    assert "spelet_slutar_i_förtid" not in {x[0][0] for x in j.played(gone, _rows())}


def test_every_increase_of_what_never_varies_is_red():
    assert j.verdict(("sanningsid", None), 9, 2, (9, 2))
    assert j.verdict(("sanningsid", None), 3, 2, (3, 2))
    assert j.verdict(("sanningsid", None), 2, 2, (20, 2))
    assert j.verdict(("sanningsid", None), 2, 2, (2, 2)) is None


def test_few_seeds_are_warned_about_and_a_new_danger_is_shown_first(capsys):
    new, old = ([r for r in _rows() if r["seed"] == 1] for _ in range(2))
    new[0]["larm"].append({"typ": "fara_utan_råd", "klocka": "20:00:00", "text": "torped, inget råd på 61 s", "sammanhang": []})
    assert j.report(new, old) == 0
    out = capsys.readouterr().out
    assert "VARNING: bara 1 frön" in out and out.index("LÄS: fler faror") < out.index("förlorade båtar")


def test_the_attacks_are_measured_in_parts_against_a_commit(capsys, tmp_path):
    """`matning_ci.py anfall`: delarna tar alla anfall en gång, okända argument går inte vidare till skalet, och ett borta anfall sägs."""
    import json

    import anfallsrad
    import matning_ci
    config, name = matning_ci.to_config(["anfall", "frön=301-303", "delar=2", "namn=prov"])
    assert name == "prov" and config["läge"] == "anfall"
    plan = matning_ci.plan(config)
    assert plan["script"] == "anfallsrad" and plan["seeds_csv"] == "1,2" and "anfall=301-303" in plan["args"]
    for bad in ({"anfall": "1;ls"}, {"mot": "main"}, {"okänt": "1"}, {"hav": "clyde"}):
        with pytest.raises(SystemExit):
            matning_ci.plan({"läge": "anfall", "argument": bad})
    assert anfallsrad.seeds_of("3,7-9") == [3, 7, 8, 9]
    row = {"none": False, "shot_t": None, "result": "missad", "hunted": 60, "window": 0, "window_ok": 0, "near": 2.0, "fired": 0, "sunk": 0, "lost": False, "hull": 1.0}
    files = []
    for i, seed in enumerate((301, 302)):
        files.append(tmp_path / f"{i}.json")
        before = {**row, "hav": "karibien", "seed": seed}
        files[-1].write_text(json.dumps({"efter": [{**before, "shot_t": 600, "fired": 2, "sunk": 1, "result": "sänkt"}], "före": [before]}))
    args = ["ihop", *map(str, files), "hav=karibien", f"mot={'5' * 40}"]
    assert not anfallsrad.main([*args, "anfall=301-302"])
    assert "sköt: bara efter 2, bara före 0" in capsys.readouterr().out
    assert anfallsrad.main([*args, "anfall=301-303"])
    assert "efter karibien 303" in capsys.readouterr().err
