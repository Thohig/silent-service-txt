"""Buggjakt i gränssnittets vyer: loggen med lagret nere, lagrets spegel, prioritetstangenterna
utan spel och sjökortets hjälprad."""
import asyncio

import pytest

from ui.app import SubApp
from ui.widgets import ReportLog


def _text(log: ReportLog) -> str:
    return "\n".join(e.plain if hasattr(e, "plain") else str(e) for e in log.entries)


@pytest.mark.slow
def test_orders_reach_the_main_log_while_the_drawer_is_down_on_the_overview(tmp_path):
    """`query_one(ReportLog)` fann lagrets `DrawerLog` när det låg nere på översikten: kaptenens
    order och rapporterna hamnade bara i lagret och var borta när det fälldes upp."""
    from ui.logdrawer import drawer_on

    async def run():
        app = SubApp(seed=1, log_dir=tmp_path, scenario="kuba")
        async with app.run_test(size=(110, 40)) as pilot:
            await pilot.press("enter", "enter")
            await pilot.pause()
            main = app.gs().query_one("#log", ReportLog)
            assert app.main_log() is main
            await pilot.press("pageup")
            await pilot.pause()
            assert drawer_on(app.gs()) is not None
            assert app.main_log() is main
            await pilot.press(*"kurs 090", "enter")
            await pilot.pause()
            assert "kurs 090" in _text(main)
            assert "kurs 090" in _text(drawer_on(app.gs()).log)       # speglat till lagret
            await pilot.press("escape")
            await pilot.pause()
            await pilot.press("pageup")
            await pilot.pause()
            assert "kurs 090" in _text(drawer_on(app.gs()).log)

    asyncio.run(run())


@pytest.mark.slow
def test_the_ending_reaches_the_main_log_with_the_telegram_drawer_down(tmp_path):
    from ui.logdrawer import drawer_on

    async def run():
        app = SubApp(seed=1, log_dir=tmp_path, scenario="kuba")
        async with app.run_test(size=(110, 40)) as pilot:
            await pilot.press("enter", "enter")
            await pilot.pause()
            await pilot.press(*"telegram", "enter")
            await pilot.pause()
            assert drawer_on(app.gs()).only_telegrams
            await pilot.press(*"avbryt uppdraget", "enter")
            await pilot.press(*"ja", "enter")
            await pilot.pause(0.5)
            assert app.game.over
            main = app.gs().query_one("#log", ReportLog)
            assert "avbryt uppdraget" in _text(main)
            assert "ДОНЕСЕНИЕ" in _text(main)              # slutrapporten i huvudloggen
            d = drawer_on(app.gs())
            assert d is not None and not d.only_telegrams and d.full
            await pilot.pause(0.3)
            assert "ДОНЕСЕНИЕ" in _text(d.log)             # och i lagret, fyllt ur huvudloggen

    asyncio.run(run())


@pytest.mark.slow
def test_the_overview_drawer_gets_the_mirror_back_when_a_view_drawer_goes(tmp_path):
    """`on_unmount` gick ut på NoMatches (barnen redan borta) och lämnade spegeln på ett lager
    som inte längre fanns; översiktens lager tog aldrig emot rader igen."""
    from ui.central import CentralScreen
    from ui.logdrawer import drawer_on

    async def run():
        app = SubApp(seed=1, log_dir=tmp_path, scenario="kuba")
        async with app.run_test(size=(110, 40)) as pilot:
            await pilot.press("enter", "enter")
            await pilot.pause()
            main = app.main_log()
            await pilot.press("pageup")                    # lagret över översikten
            await pilot.pause()
            over = drawer_on(app.gs())
            await pilot.press("tab")
            await pilot.pause()
            assert isinstance(app.screen, CentralScreen)
            await pilot.press("pageup")                    # centralens lager tar spegeln
            await pilot.pause()
            assert main.mirror is drawer_on(app.screen).log
            await pilot.press(*"kurs 120", "enter")        # medan översiktens lager är dolt
            await pilot.press(*"översikt", "enter")
            await pilot.pause(0.3)
            assert app.screen is app.gs()
            assert drawer_on(app.gs()) is over
            assert main.mirror is over.log and main.mirror.is_attached
            assert "kurs 120" in _text(over.log)           # fyllt om med det som kom under tiden
            await pilot.press(*"kurs 150", "enter")
            await pilot.pause()
            assert "kurs 150" in _text(over.log)

    asyncio.run(run())


@pytest.mark.slow
def test_page_keys_scroll_the_manual_without_a_game(tmp_path):
    """PageUp/PageDown och Tab är prioritetsbindningar och svaldes i menyns skärmar."""
    from ui.manual import ManualScreen

    async def run():
        app = SubApp(seed=1, log_dir=tmp_path)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.push_screen(ManualScreen())
            await pilot.pause()
            scroll = app.screen.query_one("#manual-scroll")
            assert scroll.max_scroll_y > 0
            await pilot.press("pagedown")
            await pilot.pause()
            assert scroll.scroll_y > 0

    asyncio.run(run())


def test_check_action_lets_tab_and_page_keys_through_without_a_game():
    app = SubApp(seed=1)
    assert app.game is None
    assert app.check_action("cycle", ()) is False
    assert app.check_action("log_page", (1,)) is False
    assert app.check_action("quit", ()) is True


def test_chart_help_line_does_not_promise_the_boat_view():
    """Tab från sjökortet går till sonar (registrets ordning), inte ubåten."""
    from pathlib import Path
    src = Path(__file__).resolve().parent.parent.joinpath("ui", "chart.py").read_text()
    assert "Tab ubåten" not in src and "Tab vidare" in src
