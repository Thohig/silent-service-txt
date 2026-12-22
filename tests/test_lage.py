"""Lägesbyggaren (`kalibrering/lage.py`): tolkningen av ändringarna och argumenten, och korta lopp."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _lage():
    path = Path(__file__).resolve().parents[1] / "kalibrering" / "lage.py"
    spec = importlib.util.spec_from_file_location("lage", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lage"] = mod           # dataklasserna slår upp sin modul
    spec.loader.exec_module(mod)
    return mod


L = _lage()


@pytest.mark.parametrize("text, s", [("90", 90), ("90s", 90), ("20m", 1200), ("1h30m", 5400), ("1,5h", 5400),
                                     ("@300", 300), (45, 45)])
def test_times(text, s):
    assert L.parse_time(text) == s


@pytest.mark.parametrize("text", ["20 minuter", "m", "1x"])
def test_bad_times(text):
    with pytest.raises(L.LageError):
        L.parse_time(text)


def test_a_boat_is_placed_relative_to_another():
    c = L.parse_change("B2 = 2 nm i 000 från B1, djup 120, kurs 090, fart 5")
    assert (c.op, c.t, c.unit) == ("place", 0, "B2")
    p = c.place
    assert p.rel == (2.0, 0.0, "B1") and (p.depth, p.course, p.speed) == (120, 90, 5)
    c = L.parse_change("dd1 = x 10,5 y 3 mot b1")
    assert c.unit == "DD1" and c.place.xy == (10.5, 3.0) and c.place.toward == "B1" and c.place.rel is None


def test_a_new_contact_with_its_kind_and_flags():
    c = L.parse_change("+jagare DD9 = 3 nm 045 från B1, mot B1, fart 12, jakt B1, skarp")
    assert (c.op, c.kind, c.unit) == ("new", "destroyer", "DD9")
    assert c.place.hunt == "B1" and c.place.lethal and c.place.speed == 12 and c.place.rel == (3.0, 45.0, "B1")
    c = L.parse_change("+jagare DD8 = 2 nm 0 från B1, jakt, tyst")
    assert c.place.hunt == "" and c.place.quiet
    assert L.parse_change("+ubåt U1 = x 1 y 2").kind == "submarine"
    assert L.parse_change("+foxtrot B36 = x 1 y 2 passiv").place.passive
    with pytest.raises(L.LageError):
        L.parse_change("+slagskepp X = x 1 y 2")


def test_orders_at_a_time_and_the_other_changes():
    c = L.parse_change("5m B1 > kurs 180")
    assert (c.op, c.t, c.unit, c.text) == ("order", 300, "B1", "kurs 180")
    assert L.parse_change("B2 > ja").t == 0
    assert L.parse_change("@90 B1 > djup 60").t == 90
    assert L.parse_change("1h30m bort H3").t == 5400
    assert L.parse_change("bort H3").unit == "H3" and L.parse_change("rensa").op == "clear"
    assert L.parse_change("sjö 5").value == 5
    assert L.parse_change("klocka 22:30").value == 22 * 3600 + 30 * 60
    assert L.parse_change("vakna alla").unit == "ALLA"
    for bad in ("B1 = kurs", "B1 = 2 nm från B2", "10m klocka 22:00", "flyg bort"):
        with pytest.raises(L.LageError):
            L.parse_change(bad)


def test_the_command_line_goes_before_the_file(tmp_path):
    f = tmp_path / "l.json"
    f.write_text(json.dumps({"scenario": "kuba", "seed": 3, "andringar": ["sjö 2"], "kor": "8m",
                             "uppvarmning": False, "par": ["B1-DD1"]}))
    o = L.options(["--fil", str(f), "--seed", "5", "--kor", "1m"])
    assert o["scenario"] == "kuba" and o["seed"] == 5 and o["kor"] == "1m" and o["andring"] == ["sjö 2"]
    assert o["utan_uppvarmning"] and L._pairs_arg(o["par"]) == [("B1", "DD1")]
    with pytest.raises(L.LageError):
        L._pairs_arg("B1")


@pytest.mark.slow
def test_a_short_run_places_adds_orders_and_saves(tmp_path):
    from sim.geo import distance
    lines: list[str] = []
    save = tmp_path / "l.json"
    lage = L.main(["--scenario", "kuba", "--seed", "2", "-a", "+jagare DD9 = 3 nm 045 från B1, mot B1, fart 12",
                   "-a", "B1 = djup 120", "-a", "30s B1 > kurs 090", "--kor", "2m", "--par", "B1-DD9",
                   "--plott", "B1", "--oversikt", "B1", "--sjokort", "B1", "--spara", str(save)], out=lines.append)
    text = "\n".join(lines)
    assert "ÄNDRING +jagare DD9" in text and "ÄNDRING B1 > kurs 090" in text and "sant B1-DD9: 3.00 nm i 045" in text
    assert "översikten" in text and "sjökortet" in text and "plottet B1" in text
    assert any(r.type.startswith("nav") or "kurs 090" in r.text for _, _, r in lage.reports)
    g = lage.games[0]
    dd = lage.unit("DD9")
    assert g.now == 120 and g.boat.state.ordered_course == 90 and dd in g.world.contacts
    assert distance(g.boat.state.x, g.boat.state.y, dd.state.x, dd.state.y) < 3.0     # den kommer mot oss
    again = L.build(save_file=str(save))         # sparat läge går att öppna och köra vidare
    assert again.games[0].now == 120 and again.unit("DD9").state.x == pytest.approx(dd.state.x)
    L.run(again, 10, [], out=lines.append)
    assert again.games[0].now == 130


@pytest.mark.slow
def test_two_boats_in_the_world_two_miles_apart():
    from sim.geo import distance
    lines: list[str] = []
    lage = L.main(["--scenario", "karibien", "--batar", "2", "-a", "B2 = 2 nm 000 från B1", "--kor", "30",
                   "--par", "B1-B2"], out=lines.append)
    a, b = (g.boat.state for g in lage.games)
    assert len(lage.games) == 2 and distance(a.x, a.y, b.x, b.y) == pytest.approx(2.0, abs=0.05)
    assert "sant B1-B2: 2.00 nm i 000" in "\n".join(lines)
    with pytest.raises(L.LageError):
        L.build("kuba", boats=2)


def test_a_scenarios_setup_is_laid_out_round_a_boat():
    """9.1: `upplägg jagade B1` i världen; utanför den, eller när världen inte passar, ett fel som säger varför."""
    ch = L.parse_change("5m upplägg konvoj B2")
    assert (ch.op, ch.t, ch.text, ch.unit) == ("setup", 300, "konvoj", "B2") and L.parse_change("upplägg konvoj").unit == "B1"
    lines: list[str] = []
    lage = L.main(["--scenario", "karibien", "-a", "upplägg jagade B1"], out=lines.append)
    assert any("upplägg jagade runt B1" in ln and "destroyer" in ln for ln in lines)
    with pytest.raises(L.LageError, match="pågår"):
        lage.apply(L.parse_change("upplägg konvoj"))
    with pytest.raises(L.LageError, match="inget upplägg"):
        lage.apply(L.parse_change("upplägg kuba"))
    with pytest.raises(L.LageError, match="bara i världen"):
        L.build("kuba").apply(L.parse_change("upplägg konvoj"))
    assert L.build("clyde-varld").world.size_nm > 0
