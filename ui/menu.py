"""Huvudmenyn: uppdragen grupperade med sina varianter, beskrivningen av det markerade bredvid.

Spelaren kommer tillbaka hit när ett uppdrag är slut. Grupperingen härleds ur scenarierna:
en kort variants nyckel är det långa scenariots nyckel plus "-x" (`kuba`, `kuba-kort`), och
titeln är "Rubrik – variant, datum". Uppdragen står i avdelningar (`ScenarioDef.section`, `SECTIONS`):
övningen först, sedan krisen (fred, förbli oupptäckt) och kriget, inom avdelningen i registreringsordning.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from sim.scenario import SCENARIOS, ScenarioDef

from .keys import SOUND_KEY
from .manual import ManualScreen
from .menu_scene import scene_text
from .menutext import (BG, DIM, HIGHLIGHT_BG, HIGHLIGHT_FG, INK, RED, RULE, TICKER_BG, RadioState, TickerState,
                       header, radio_at, radio_text, stamp_for, stamp_text, ticker_at,
                       ticker_text)
from .settings import SettingsScreen

# menyns avdelningar i ordning: (nyckel, rubrik, vad som gäller). Övningen först: den lär känna båten.
SECTIONS = (("ovning", "ÖVNING", "lär känna båten"),
            ("kris", "KRISEN", "fred, förbli oupptäckt"),
            ("krig", "KRIGET", "vapen fria"))
QUIT_ID = "_avsluta"
SETTINGS_ID = "_installningar"
MANUAL_ID = "_ordlista"
MULTIPLAYER_ID = "_flerspel"
# flerspelet finns i webbklienten på startsidan (web/client/, M8.2, docs/BYTET.md): terminalen öppnar den i
# webbläsaren, där Världen och Flerspel står i menyn
MULTIPLAYER_URL = "https://thohig.github.io/silent-service-txt/"
SHORT_PREFIX = "Kort variant. "
LIST_WIDTH = 44
LABEL_WIDTH = 26
FRAME_S = 0.1               # menyns klocka: fjärrskrivaren och beredskapens blinkning
BLINK_S = 0.6
SCENE_ROWS = 10             # bilden av båten vid kaj, under beskrivningen
SCENE_MIN_HEIGHT = 34       # lägre fönster: ingen bild


@dataclass
class MissionGroup:
    key: str                      # det långa scenariots nyckel
    heading: str                  # "Kvadrat 7"
    date: str                     # "oktober 1962"
    section: str = "kris"         # avdelningen (`SECTIONS`)
    variants: list[ScenarioDef] = field(default_factory=list)

    @property
    def main(self) -> ScenarioDef:
        """Det långa scenariot (utan speltid), annars det första."""
        return next((sd for sd in self.variants if sd.minutes is None), self.variants[0])


def split_title(title: str) -> tuple[str, str | None, str]:
    """"Kvadrat 7 – sambandsfönstret, oktober 1962" ⇒ ("Kvadrat 7", "sambandsfönstret", "oktober 1962")."""
    name, _, date = title.partition(", ")
    heading, _, variant = name.partition(" – ")
    return heading, (variant or None), date


def mission_groups() -> list[MissionGroup]:
    groups: dict[str, MissionGroup] = {}
    for sd in SCENARIOS.values():
        gk = sd.key.split("-")[0]
        if gk not in groups:
            groups[gk] = MissionGroup(gk, "", "")
        groups[gk].variants.append(sd)
    order = [k for k, _, _ in SECTIONS]
    for g in groups.values():
        g.variants.sort(key=lambda sd: (sd.minutes is not None, list(SCENARIOS).index(sd.key)))
        g.heading, _, g.date = split_title(g.main.title)
        g.section = g.main.section
    return sorted(groups.values(), key=lambda g: order.index(g.section))   # stabil: registreringen


def section_label(key: str) -> Text:
    """Avdelningens rad i listan: "── KRIGET · vapen fria ──────"."""
    _, name, what = next(s for s in SECTIONS if s[0] == key)
    text = f"── {name} · {what} "
    t = Text(text, style=f"bold {RED}")
    t.append("─" * max(0, LIST_WIDTH - 2 - len(text)), style=RULE)
    return t


def variant_label(sd: ScenarioDef) -> Text:
    _, variant, _ = split_title(sd.title)
    label = variant or "hela uppdraget"
    length = f"~{sd.minutes} min" if sd.minutes else "lång"
    t = Text("  " + label[:LABEL_WIDTH].ljust(LABEL_WIDTH))
    t.append(length.rjust(9), style="dim")
    return t


def heading_label(g: MissionGroup) -> Text:
    t = Text(g.heading, style="bold")
    t.append("  " + g.date, style="dim")
    return t


def brief(sd: ScenarioDef, group: MissionGroup | None) -> Text:
    """Beskrivningen till höger om listan."""
    t = stamp_text(stamp_for(sd.key, sd.title))
    t.append("\n\n")
    t.append(sd.title, style="bold")
    t.append("\n")
    short = sd.minutes is not None
    sec = next((f"{n.capitalize()}: {w}" for k, n, w in SECTIONS if k == sd.section), "")
    t.append((f"Kort variant · ~{sd.minutes} min" if short else "Hela uppdraget · flera timmar")
             + (f" · {sec}" if sec else "") + "\n\n", style="dim")
    summary = sd.summary.removeprefix(SHORT_PREFIX) if short else sd.summary
    t.append(summary)
    if short and group is not None and group.main is not sd:
        t.append("\n\nUppdraget i sin helhet\n", style="bold dim")
        t.append(group.main.summary, style="italic dim")
    others = [o for o in (group.variants if group else []) if o is not sd]
    if others:
        t.append("\n\nAndra varianter: ", style="dim")
        t.append(", ".join(split_title(o.title)[1] or "hela uppdraget" for o in others),
                 style="dim")
    t.append("\n\nEnter tar dig till den hemliga ordern.", style="dim")
    return t


SETTINGS_BRIEF = "Ljud, talets språk och slumpfrö."
MANUAL_BRIEF = "Alla order ordnade efter vem som utför dem, vyerna, tangenterna och besättningens ryska ord."


def settings_brief(app) -> Text:
    t = Text(SETTINGS_BRIEF + "\n\n", style="dim")
    t.append(f"Ljud      {'på' if getattr(app, 'sound_wanted', False) else 'av'}\n")
    t.append(f"Tal       {'svenska' if getattr(app, 'language', None) == 'sv' else 'ryska'}\n")
    seed = getattr(app, "fixed_seed", None)
    t.append(f"Slumpfrö  {'slumpat' if seed is None else seed}\n")
    return t


def multiplayer_brief() -> Text:
    t = Text()
    t.append("FLERSPEL\n\n", style="bold")
    t.append("Övningsduellen med två kaptener, en i varje båt, i var sin webbläsare. Den ena startar ett rum och "
             "ger koden till den andra. Flerspelet och världen finns i K-114 i webbläsaren: Enter öppnar startsidan",
             style=INK)
    t.append(" (i webbläsaren, om du spelar i terminalen).\n\n", style=DIM)
    t.append(MULTIPLAYER_URL, style=DIM)
    return t


class MenuScreen(Screen):
    """Huvudmenyn. selected: scenariot som markeras (det man nyss spelade)."""

    DEFAULT_CSS = f"""
    MenuScreen {{ background: {BG}; }}
    MenuScreen #menu-title {{ height: 4; color: {INK}; background: {BG}; }}
    MenuScreen #menu-body  {{ height: 1fr; padding: 1 2 0 2; background: {BG}; }}
    MenuScreen #scenarios  {{ width: {LIST_WIDTH}; height: 1fr; background: {BG}; border: none;
                             color: {INK}; scrollbar-size-vertical: 1;
                             scrollbar-color: {RULE}; scrollbar-background: {BG}; }}
    MenuScreen #scenarios > .option-list--option-disabled {{ color: {INK}; }}
    MenuScreen #scenarios > .option-list--option-highlighted {{
        background: {HIGHLIGHT_BG}; color: {HIGHLIGHT_FG}; }}
    MenuScreen #right      {{ width: 1fr; height: 1fr; background: {BG}; }}
    MenuScreen #scene      {{ height: {SCENE_ROWS}; padding: 0 0 0 3; background: {BG};
                             border-left: vkey {RULE}; }}
    MenuScreen #brief      {{ width: 1fr; height: 1fr; padding: 0 2 0 3; color: {INK};
                             background: {BG}; border-left: vkey {RULE}; }}
    MenuScreen #ticker     {{ height: 1; margin: 1 2 0 2; background: {TICKER_BG}; color: {INK}; }}
    MenuScreen #menu-keys  {{ height: 1; padding: 0 2; color: {DIM}; background: {BG}; }}
    """

    def __init__(self, selected: str | None = None) -> None:
        super().__init__()
        self.selected = selected
        self.groups = mission_groups()
        self._group_of = {sd.key: g for g in self.groups for sd in g.variants}
        self._t0 = time.monotonic()
        self.ticker: TickerState = ticker_at(0.0)
        self.radio: RadioState | None = None
        self._radio_heard = -1               # senaste sändningen som skickats till ljudet

    def compose(self) -> ComposeResult:
        yield Static(header(), id="menu-title")
        options: list[Option | None] = []
        section = None
        for g in self.groups:
            if options:
                options.append(None)
            if g.section != section:
                section = g.section
                options.append(Option(section_label(section), id=f"_avd_{section}", disabled=True))
            options.append(Option(heading_label(g), id=f"_grupp_{g.key}", disabled=True))
            options += [Option(variant_label(sd), id=sd.key) for sd in g.variants]
        options += [None, Option(Text("Flerspel", style="bold"), id=MULTIPLAYER_ID),
                    Option(Text("Inställningar", style="bold"), id=SETTINGS_ID),
                    Option(Text("Order och ordlista", style="bold"), id=MANUAL_ID),
                    Option(Text("Avsluta", style="bold"), id=QUIT_ID)]
        with Horizontal(id="menu-body"):
            yield OptionList(*options, id="scenarios")
            with Vertical(id="right"):
                yield Static("", id="brief")
                yield Static("", id="scene")
        yield Static("", id="ticker")
        yield Static(f"↑ ↓ välj · Enter starta eller öppna · {SOUND_KEY} ljud · ctrl+q avsluta", id="menu-keys")

    def on_mount(self) -> None:
        if hasattr(self.app, "menu_sound_sync"):
            self.app.menu_sound_sync()
        self.set_interval(FRAME_S, self.animate)
        self.animate()
        options = self.query_one("#scenarios", OptionList)
        key = self.selected if self.selected in SCENARIOS else self.groups[0].variants[0].key
        options.highlighted = options.get_option_index(key)
        options.focus()
        self._show(key)

    def elapsed(self) -> float:
        return time.monotonic() - self._t0

    def animate(self, t: float | None = None) -> None:
        """Fjärrskrivaren och beredskapen. t: sekunder sedan menyn visades (tester)."""
        t = self.elapsed() if t is None else t
        self.ticker = ticker_at(t)
        self.radio = radio_at(t)
        menu_sound = getattr(self.app, "menu_sound", None)
        if menu_sound is not None and self.is_current:
            menu_sound.set_typing(self.ticker.typing and self.radio is None)
            if self.radio is not None and self.radio.number != self._radio_heard:
                menu_sound.radio(self.radio.bulletin.ru)
        if self.radio is not None:
            self._radio_heard = self.radio.number
        lit = int(t / BLINK_S) % 2 == 0
        width = self.size.width or 100
        line = (radio_text(self.radio, width - 4) if self.radio is not None
                else ticker_text(self.ticker, width - 4, lit))
        try:
            scene = self.query_one("#scene", Static)
            scene.display = self.size.height >= SCENE_MIN_HEIGHT
            if scene.display and scene.size.width:
                scene.update(scene_text(scene.size.width - 3, SCENE_ROWS, t))
            self.query_one("#menu-title", Static).update(header(width, self.ticker.level, lit))
            self.query_one("#ticker", Static).update(line)
        except Exception:                             # noqa: BLE001 – under nedstängning
            pass

    def _show(self, key: str | None) -> None:
        brief_w = self.query_one("#brief", Static)
        if key in SCENARIOS:
            brief_w.update(brief(SCENARIOS[key], self._group_of.get(key)))
        elif key == SETTINGS_ID:
            brief_w.update(settings_brief(self.app))
        elif key == MANUAL_ID:
            brief_w.update(Text(MANUAL_BRIEF, style="dim"))
        elif key == MULTIPLAYER_ID:
            brief_w.update(multiplayer_brief())
        elif key == QUIT_ID:
            brief_w.update(Text("Stäng programmet.", style="dim"))

    def on_screen_suspend(self) -> None:
        """Inställningar eller ordlistan ovanpå: fjärrskrivaren tystnar, musiken går vidare."""
        menu_sound = getattr(self.app, "menu_sound", None)
        if menu_sound is not None and not menu_sound.departing:
            menu_sound.set_typing(False)

    def on_screen_resume(self) -> None:
        """Tillbaka från inställningarna: visa de nya värdena."""
        opt = self.query_one("#scenarios", OptionList).highlighted_option
        self._show(opt.id if opt else None)

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        self._show(event.option.id)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        if event.option.id == QUIT_ID:
            self.app.exit()
        elif event.option.id == SETTINGS_ID:
            self.app.push_screen(SettingsScreen())
        elif event.option.id == MANUAL_ID:
            self.app.push_screen(ManualScreen())
        elif event.option.id == MULTIPLAYER_ID:
            self.app.open_url(MULTIPLAYER_URL, new_tab=False)
        elif event.option.id in SCENARIOS:
            self.app.start_scenario(event.option.id)
