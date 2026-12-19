"""Inställningar från huvudmenyn: ljud, talets språk och slumpfrö. Värdena bor i SubApp
(sound_wanted, language, fixed_seed) och gäller för alla uppdrag tills de ändras."""
from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Input, OptionList, Static
from textual.widgets.option_list import Option

from . import voices
from .audio import ALARMS, ALL, DEFAULT_LEVEL, IMPORTANT, LEVEL_TEXT, RU_VOICE, SILENT, sound_available
from .keys import SOUND_KEY

SOUND, SPEECH, LEVEL, SEED, BACK = "ljud", "tal", "niva", "fro", "tillbaka"
LEVEL_CYCLE = (IMPORTANT, ALARMS, SILENT, ALL)        # uppläsningen i menyn, standard först
NAME_WIDTH = 12
# texterna (webbklienten får dem ur web/exportera.py)
TITLE = "Inställningar"
NAMES = {SOUND: "Ljud", SPEECH: "Tal", LEVEL: "Uppläsning", SEED: "Slumpfrö"}
ON, OFF, RUSSIAN, SWEDISH, RANDOM = "på", "av", "ryska", "svenska", "slumpat"
BACK_LABEL = "Tillbaka"
KEYS_LINE = "↑ ↓ välj · Enter ändra · Esc tillbaka"
SOUND_HELP = "Tal, larm, hydrofonljud och bakgrundsljud. Går också att slå av och på under spelet med {key}."
SPEECH_HELP = "Besättningen kan tala ryska eller svenska. Loggen är alltid på svenska. Under spelet: tal ryska, tal svenska."
LEVEL_HELP = ("{level}. Viktigt: larm, förslag, kontakter och svar; kvittenserna bara \"Jest\" och samma sak om samma "
              "kontakt högst var 3:e minut. Allt: varje replik. Larm: bara larm och förslag. Loggen har alltid allt. "
              "Under spelet: tal viktigt, tal allt, tal larm, tal av.")
SEED_HELP = "Samma frö ger samma läge: fiendens start, väder, botten och besättningens slump. Tomt ger ett nytt läge varje gång."
SEED_LAST = "Senaste uppdraget hade frö {seed}."
SEED_PLACEHOLDER = "frö, tomt = slumpat"
SEED_BAD = "bara siffror, tomt = slumpat"
BACK_HELP = "Tillbaka till huvudmenyn."


def _row(name: str, value: str) -> Text:
    t = Text(f"{name:<{NAME_WIDTH}}", style="bold")
    t.append(value)
    return t


class SettingsScreen(Screen):
    DEFAULT_CSS = """
    SettingsScreen { background: #120b09; }
    SettingsScreen #settings-help, SettingsScreen #settings-title,
    SettingsScreen #settings-keys { background: #120b09; }
    SettingsScreen #settings-title { height: 3; padding: 1 2 0 2; color: #d8c8a0; }
    SettingsScreen #settings-body { height: 1fr; padding: 1 2 0 2; }
    SettingsScreen #settings-left { width: 40; }
    SettingsScreen #settings-list { height: auto; background: #120b09; border: none;
                                    color: #d8c8a0; scrollbar-size-vertical: 0; }
    SettingsScreen #settings-list > .option-list--option-highlighted {
        background: #4a1a12; color: #f4e6c4; }
    SettingsScreen #seed-input { border: tall #6a2a20; background: #1a100c; margin-top: 1; }
    SettingsScreen #seed-input:focus { border: tall #b8281c; }
    SettingsScreen #settings-help { width: 1fr; padding: 0 2 0 3; color: #d8c8a0;
                                    border-left: vkey #6a2a20; }
    SettingsScreen #settings-keys { height: 1; padding: 0 2; color: #8a7a5c; }
    """
    BINDINGS = [Binding("escape", "back", "Tillbaka")]

    def __init__(self) -> None:
        super().__init__()
        self.sound_available = sound_available()
        self.ru_voice = self.sound_available and voices.backend().voice("ru") is not None

    def compose(self) -> ComposeResult:
        yield Static(Text(TITLE, style="bold"), id="settings-title")
        with Horizontal(id="settings-body"):
            with Vertical(id="settings-left"):
                yield OptionList(*self._options(), id="settings-list")
                yield Input(placeholder=SEED_PLACEHOLDER, id="seed-input")
            yield Static("", id="settings-help")
        yield Static(KEYS_LINE, id="settings-keys")

    def on_mount(self) -> None:
        self.query_one("#seed-input").display = False
        lst = self.query_one("#settings-list", OptionList)
        lst.highlighted = 0
        lst.focus()
        self._help(SOUND)

    # --- värden -----------------------------------------------------------------
    def _options(self) -> list[Option | None]:
        app = self.app
        sound = ON if app.sound_wanted else OFF
        if not self.sound_available:
            sound += " (kräver macOS)"
        speech = RUSSIAN if app.language in (None, "ru") else SWEDISH
        seed = RANDOM if app.fixed_seed is None else str(app.fixed_seed)
        level = getattr(app, "speech_level", DEFAULT_LEVEL)
        return [Option(_row(NAMES[SOUND], sound), id=SOUND), Option(_row(NAMES[SPEECH], speech), id=SPEECH),
                Option(_row(NAMES[LEVEL], level), id=LEVEL),
                Option(_row(NAMES[SEED], seed), id=SEED), None,
                Option(Text(BACK_LABEL, style="bold"), id=BACK)]

    def _refresh(self) -> None:
        lst = self.query_one("#settings-list", OptionList)
        at = lst.highlighted
        lst.clear_options()
        lst.add_options(self._options())
        lst.highlighted = at

    def _help(self, key: str | None) -> None:
        app = self.app
        if key == SOUND:
            t = Text(SOUND_HELP.format(key=SOUND_KEY))
            if not self.sound_available:
                t.append("\n\nLjudet kräver macOS (say och afplay).", style="dim")
        elif key == SPEECH:
            t = Text(SPEECH_HELP)
            if not self.ru_voice:
                t.append(f"\n\nRösten {RU_VOICE} saknas, så besättningen talar svenska. Lägg "
                         "till den under Systeminställningar › Hjälpmedel › Talat innehåll › "
                         "Systemröst.", style="dim")
        elif key == LEVEL:
            level = getattr(app, "speech_level", DEFAULT_LEVEL)
            t = Text(LEVEL_HELP.format(level=LEVEL_TEXT[level].capitalize()))
        elif key == SEED:
            t = Text(SEED_HELP)
            if app.last_seed is not None:
                t.append("\n\n" + SEED_LAST.format(seed=app.last_seed), style="dim")
        else:
            t = Text(BACK_HELP, style="dim")
        self.query_one("#settings-help", Static).update(t)

    # --- händelser ----------------------------------------------------------------
    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        self._help(event.option.id)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        app = self.app
        key = event.option.id
        if key == SOUND:
            app.sound_wanted = not app.sound_wanted
            if hasattr(app, "menu_sound_sync"):
                app.menu_sound_sync()
        elif key == SPEECH:
            app.language = "sv" if app.language in (None, "ru") else "ru"
        elif key == LEVEL:
            level = getattr(app, "speech_level", DEFAULT_LEVEL)
            app.speech_level = LEVEL_CYCLE[(LEVEL_CYCLE.index(level) + 1) % len(LEVEL_CYCLE)]
            self._help(LEVEL)
        elif key == SEED:
            inp = self.query_one("#seed-input", Input)
            inp.value = "" if app.fixed_seed is None else str(app.fixed_seed)
            inp.display = True
            inp.focus()
            return
        elif key == BACK:
            self.action_back()
            return
        self._refresh()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        text = event.value.strip()
        if text and not text.isdigit():
            event.input.value = ""
            event.input.placeholder = SEED_BAD
            return
        self.app.fixed_seed = int(text) if text else None
        self._close_input()
        self._refresh()

    def _close_input(self) -> None:
        inp = self.query_one("#seed-input", Input)
        inp.display = False
        inp.placeholder = SEED_PLACEHOLDER
        self.query_one("#settings-list").focus()

    def action_back(self) -> None:
        if self.query_one("#seed-input").display:
            self._close_input()
            return
        self.app.pop_screen()
