"""Buggjakt (ui-rendering): hyttens almanacka över midnatt, profilens tidsskala, provdjupet med
skrovskadan i profil och mätare, periskopremsans klamrar i hög förstoring."""
import random
from dataclasses import replace

from sim.game import Game
from sim.periscope import PeriscopePicture, SightedObject
from sim.profile import DepthTrace, Level, ProfileView
from sim.scenario import build_scenario
from sim.reports import Quality
from ui import instruments as ins
from ui.cabin_render import render_cabin
from ui.periscope_render import FOV_DEG, _strip_col, render_periscope
from ui.profile_render import (MARGIN, RIGHT, TIME_ZOOM, auto_time_zoom, render_gauge,
                               render_profile)


def _styles(lines) -> str:
    return " ".join(str(sp.style) for line in lines for sp in line.spans) + \
        " ".join(str(line.style) for line in lines)


def test_snapshot_counts_days_past_midnight():
    """Clyde börjar 21:30: efter midnatt är vi ett dygn vidare, fast klockan är inom dygnet."""
    g = Game(build_scenario("clyde", random.Random(1)), seed=1)
    s = g.status()
    assert s.days == 0
    g.world.time = 3 * 3600                              # 00:30
    later = g.status()
    assert later.clock < 3600 and later.days == 1
    if later.order_day:                                  # almanackan i hytten följer med
        room0 = "\n".join(r.plain for r in render_cabin(replace(later, days=0), 0.0, 120, 30))
        room1 = "\n".join(r.plain for r in render_cabin(later, 0.0, 120, 30))
        assert room0 != room1
        assert f" {later.order_day + 1} " in room1


def _trace_view(history: int) -> ProfileView:
    now = 1000 + history
    v = ProfileView("00:00:00", now, 0, 50.0, 50.0, 5.0, 0.0)
    v.items += [Level(0, "yta", "surface", "≈"),
                DepthTrace(tuple((t, 50.0) for t in range(1000, now + 1, 10)))]
    return v


def test_auto_time_zoom_fits_the_history_in_the_profile_columns():
    """Fönstret är profilens kolumner (bredden utan etiketterna), inte hela bredden."""
    for width in (53, 80, 120):
        cols = max(10, width - MARGIN - RIGHT)
        for history in (300, 500, 1200, 2500):
            spc = TIME_ZOOM[auto_time_zoom(_trace_view(history), width)]
            if history <= (cols - 1) * TIME_ZOOM[-1]:
                assert (cols - 1) * spc >= history, (width, history, spc)
    assert TIME_ZOOM[auto_time_zoom(_trace_view(500), 53)] == 30   # 31 · 10 s räcker inte


def _damaged_view(depth: float) -> ProfileView:
    v = ProfileView("04:00:00", 3600, 4 * 3600, depth, depth, 5.0, 0.0)
    v.items += [Level(0, "yta", "surface", "≈"), Level(225, "provdjup", "test", "╌"),
                Level(337.5, "krossdjup", "crush", "━")]
    return v


def test_profile_warns_at_the_damaged_test_depth():
    """Skrovet på 50 %: provdjup 225 m. På 250 m varnar både profilen och mätaren."""
    deep = _damaged_view(250.0)
    assert "bold yellow" in _styles(render_profile(deep, 90, 30, max_depth=400))
    assert "bold red" in _styles(render_profile(deep, 90, 30, max_depth=400))
    assert "bold yellow" in _styles(render_gauge(deep))
    assert "bold red" in _styles(render_gauge(deep))
    calm = _damaged_view(150.0)
    assert "bold yellow" not in _styles(render_profile(calm, 90, 30, max_depth=400))
    assert "bold red" not in _styles(render_gauge(calm))


def test_depth_gauge_follows_the_damaged_test_depth():
    P = {"needle": "white"}
    d = ins.depth_gauge(250, None, P, 225.0, 337.5)
    assert "ff5f5f" in d.needles[0][2]
    assert d.zones[0][0] == ins.depth_angle(225.0)
    assert "ff5f5f" not in ins.depth_gauge(250, None, P).needles[0][2]   # helt skrov: 300 m


def test_snapshot_carries_the_damaged_test_depth():
    g = Game(build_scenario("kuba", random.Random(1)), seed=1)
    g.world.own.sys.hull = 0.5
    s = g.status()
    assert s.test_depth == g.world.own.test_depth() < 300
    assert s.crush_depth == g.world.own.crush_depth() < 450


def test_strip_brackets_match_a_high_power_picture():
    """En bild tagen i hög förstoring, bläddrad med periskopet nere: klamrarna spänner 8°."""
    ship = SightedObject("destroyer", "jagare", 90.0, 2.0, Quality.GOD, designation="S-1",
                         aob=60.0, aob_quality=Quality.GOD, course=0.0, speed=12)
    w = 120
    for power, fov in (("hög", FOV_DEG / 4), ("låg", FOV_DEG)):
        pic = PeriscopePicture(100, True, 8.0, 0.0, "periskop", (ship,), power=power)
        strip = render_periscope(pic, w, 30, 0, 0)[1].plain
        assert strip.index("[") == _strip_col(90.0 - fov / 2, 0.0, w), power
        assert strip.index("]") == _strip_col(90.0 + fov / 2, 0.0, w), power
