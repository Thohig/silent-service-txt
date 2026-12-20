"""Vyn Hytten ("hytt"): kaptenens hytt medan starpom har befälet, och mässen (kortbordet) som hyttens andra läge.

Visas av sig själv när kaptenen lämnar över och stängs när han är framme i centralen.
Härifrån syns inga kontakter: rapportraden visar bara starpom och telefonen. Enter på
en tom orderrad svarar i telefonen när den ringer; raden ovanför rapporterna säger att det
ringer och, när kaptenen svarat, vilket förslag starpom väntar på ett ja eller nej till.
"""
from __future__ import annotations

import time

from rich.text import Text
from textual.app import ComposeResult
from textual.css.query import NoMatches
from textual.widgets import Static

from sim.reports import Report

from .cabin_render import call_line, footer, render_cabin
from .placards import view_title
from .viewbase import ViewScreen

REDRAW_S = 0.25
# rubriken och orderna (webbklienten får dem ur web/exportera.py)
CABIN_TITLE, CABIN_HINT = "KAPTENENS HYTT", "lägesrapport · svara · sov · mässen · jag har befälet · Esc centralen"
MESS_TITLE, MESS_HINT = "MÄSSEN", "lägg 3 · slå 3 · ta upp · klar · ny giv · spela vidare · lämna mässen · jag har befälet"
SEEN_ROLES = {"starpom", ""}    # rapporter som når hytten: starpom, telefonen, ordonnansen


class CabinScreen(ViewScreen):
    CSS = """
    CabinScreen { background: #15110c; }
    #cabin-head { height: 1; background: #2a2218; color: #d8c89a; }
    #cabin-body { height: 1fr; }
    #cabin-foot { height: 1; background: #1e1810; }
    #cabin-call { height: 1; background: #1e1810; }
    #cabin-ticker { height: 4; background: #1a140e; }
    """
    PREFIX = "cabin"
    REDRAW_S = REDRAW_S
    EMPTY_KEYS = {"escape": "close", "enter": "answer"}

    def compose(self) -> ComposeResult:
        yield Static(id="cabin-head")
        yield Static(id="cabin-body")
        yield Static(id="cabin-foot")
        yield Static(id="cabin-call")
        yield Static(id="cabin-ticker")
        yield self.order_line()

    def action_answer(self) -> None:
        game = getattr(self.app, "game", None)
        if game is None or game.over:
            self.app.return_to_menu()       # uppdraget är slut: Enter tar oss till menyn
            return
        if game.status().phone == "ring":
            self.app.captain_says("svara")

    def add_report(self, clock: str, report: Report) -> None:
        if report.role in SEEN_ROLES:
            super().add_report(clock, report)

    def draw(self) -> None:
        game = getattr(self.app, "game", None)
        if game is None or not self.is_mounted:
            return
        try:
            body = self.query_one("#cabin-body", Static)
            head = self.query_one("#cabin-head", Static)
            foot = self.query_one("#cabin-foot", Static)
            call = self.query_one("#cabin-call", Static)
        except NoMatches:
            return
        w, h = body.content_size.width, body.content_size.height
        if w < 20 or h < 6:
            return
        s = game.status()
        body.update(Text("\n").join(render_cabin(s, time.monotonic(), w, h, game.chart())))
        if s.captain_at == "mess":
            head.update(view_title(MESS_TITLE, f"   {MESS_HINT}"))
        else:
            head.update(view_title(CABIN_TITLE, f"   {CABIN_HINT}"))
        foot.update(footer(s))
        call.update(call_line(s, time.monotonic()))
