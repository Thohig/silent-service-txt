"""Huvudfönstret. Simuleringen tickar i realtid oberoende av inmatningen.

Skärmarna: huvudmenyn (MenuScreen) → spelet (GameScreen, med vyerna ovanpå) → huvudmenyn
när uppdraget är slut och kaptenen trycker Enter. Appen håller spelet, ljudet och
inställningarna; varje uppdrag får ett nytt Game, en ny buss och en ny sanningslogg.
"""
from __future__ import annotations

import asyncio
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Input

from sim.events import GameEnded, ReportDelivered, TimeScaleChanged
from sim.game import Game
from sim.protocol import GameView
from sim.fmt import fmt_course, kn, kn_dir
from sim.scenario import ROOMS, SCENARIOS, build_scenario
from sim.truthlog import TruthLog

from .audio import DEFAULT_LEVEL, LEVEL_TEXT, LEVELS, SoundBoard, make_soundboard, sound_available
from .cabin import CabinScreen
from .keys import SOUND_KEY, SOUND_KEYS
from .logdrawer import close_drawer, drawer_on, open_drawer, page_down, page_up
from .menu import MenuScreen
from .menu_audio import MenuSound
from .menutext import INK as PAPER_INK
from .menutext import stamp_for
from .strips import TelegramStrip
from .telegram import (crew_announcement, order_header, order_signature, report_header,
                       telegram_number)
from .teletype import Teletype
from .views import SCREENS as VIEWS, ViewContext, tab_order, view_for
from .widgets import DepthGauge, OverviewPanel, ReportLog, StatusBar

MAX_TICKS_PER_FRAME = 20
GAUGE_EVERY_S = 0.5
OVERVIEW_EVERY_S = 0.5                 # översikten på huvudskärmen
BIG_MIN = (100, 30)                    # minst så stort: loggremsan 9 rader (annars 7)
SOUND_WORDS = {"ljud", "ljud av", "ljud på", "ljud pa"}
SPEECH_WORDS = {"tal ryska": "ru", "tal svenska": "sv"}
SPEECH_LEVEL_WORDS = {f"tal {lv}": lv for lv in LEVELS}      # tal allt, tal viktigt, tal larm, tal av


FRAME_S = 0.05
THREADS = sys.platform != "emscripten"   # webbläsaren (Pyodide) har inga trådar
OVER_PLACEHOLDER = "Uppdraget är slut – Enter: tillbaka till huvudmenyn"
# fjärrskrivarens fot medan ordern skrivs ut, och raderna när kaptenen tar befälet (_start; webbklienten får dem
# ur web/exportera.py)
FOOTER_READY = "Tryck Enter för att ta befälet."
FOOTER_WAIT = "Vakthavande gör klart vakten …"
COMMAND_TAKEN = "Du har befälet. Ubåten går kurs {course}, fart {speed} knop, djup {depth} meter."
HELP_LINE = "Skriv hjälp för en lista över order. Besättningens förslag godkänns med ja, avslås med nej."
RUSSIAN_LINE = "Besättningen talar ryska, loggen är på svenska. tal svenska byter språk."
VIEWS_LINE = ("Översikten visar allt vi vet. Tab växlar till centralen, sjökort, sonar (vattenfallet), ubåten "
              "(djupprofil och systemtavla) och utsikten (periskopet, i ytläge bryggan); Esc tillbaka till översikten.")
ROOM_LINE = "Flera båtar i samma hav: tiden går när alla kaptener har tagit befälet, och i den lägsta takt någon av er valt."
LOGBOOK_LINE = "PageUp fäller ned loggboken i vilken vy som helst och bläddrar bakåt, PageDown framåt, Esc fäller upp den."
ANNOUNCE_LINE = "Vakthavande i högtalaren: {text}"


class GameScreen(Screen):
    """Spelets huvudskärm: statusrad, fjärrskrivaren, översikten, loggen, djupmätaren och orderraden.
    Logiken bor i SubApp; vyerna läggs ovanpå den här skärmen."""

    def compose(self) -> ComposeResult:
        yield StatusBar(id="status")
        yield Teletype("", id="intro")
        with Vertical(id="main"):
            yield OverviewPanel(id="overview")
            with Horizontal(id="lower"):
                yield ReportLog(id="log", wrap=True, markup=False, max_lines=2000)
                yield DepthGauge(id="gauge")
        yield Input(placeholder="Order …   (skriv hjälp för en lista)", id="order")

    def on_mount(self) -> None:
        self.query_one("#main").display = False
        self.app._begin()

    def on_resize(self, event) -> None:
        """Översikten fyller vyn och loggen är en remsa under den (hela loggen: PageUp, `logg`);
        i stort fönster är remsan längre."""
        w, h = event.size.width, event.size.height
        self.set_class(w >= BIG_MIN[0] and h >= BIG_MIN[1], "big")
        if (d := drawer_on(self)) is not None:
            d.place()

    @property
    def big(self) -> bool:
        return self.has_class("big")


def _title(key: str | None) -> str:
    """Scenariots eller rummets titel (tom om nyckeln är okänd)."""
    if key in SCENARIOS:
        return SCENARIOS[key].title
    return ROOMS[key].title if key in ROOMS else ""


class SubApp(App):
    TITLE = "K-114"
    ENABLE_COMMAND_PALETTE = False      # ctrl+p mitt i spelet trasslade till skärmstacken
    CSS = """
    Screen { background: #0b0f0c; }
    #status { height: 2; background: #1c2a20; color: #c8d0b0; }
    #intro  { height: 1fr; padding: 2 6; background: #120b09; }
    #main   { height: 1fr; }
    #overview { height: 1fr; padding: 0 1; background: #0b0f0c; }
    #lower  { height: 7; }
    GameScreen.big #lower { height: 9; }
    #log    { width: 1fr; padding: 0 1; background: #0b0f0c; scrollbar-size-vertical: 1; }
    #gauge  { width: 26; height: 1fr; padding: 1 1 0 1; background: #0f1611; color: #7f9a80; }
    #order  { border: tall #2f4a36; background: #0f1611; }
    #order:focus { border: tall #5f8a66; }
    """
    BINDINGS = [Binding("ctrl+q", "quit", "Avsluta", priority=True),
                Binding("tab", "cycle", "Nästa vy", priority=True),
                Binding("pageup", "log_page(-1)", "Loggboken", priority=True),
                Binding("pagedown", "log_page(1)", "Loggboken", priority=True),
                Binding("escape", "log_close", "Loggboken upp", show=False),
                Binding(SOUND_KEYS, "sound", "Ljud", priority=True)]

    def __init__(self, seed: int | None = None, log_dir: Path | str = "logs",
                 scenario: str | None = None, sound: bool = False, game_factory=Game,
                 remote: GameView | None = None):
        """scenario: nyckel i SCENARIOS. Utan scenario börjar spelet med huvudmenyn.
        sound: tal och larm (macOS). Av som standard så att testerna är tysta.
        game_factory: skapar spelet som `Game` (scenario, seed, truth_log, warm_up); gränssnittet når
        det bara genom `GameView` (`sim/protocol.py`), så det kan vara ett `RemoteGame`.
        remote: ett spel på en server (`sim.net.connect`): en båt i ett rum med flera; `remote.hello`
        har rummet och fröet."""
        super().__init__()
        self.fixed_seed = seed               # inställning: samma frö varje uppdrag (None: slumpat)
        self.seed: int | None = None         # det pågående uppdragets frö
        self.last_seed: int | None = None
        self.log_dir = Path(log_dir)
        self.game_factory = game_factory
        self.game: GameView | None = None
        self.truth_log: TruthLog | None = None
        self.running = False
        # blickens sanna bäring, delad mellan bryggvyn och periskopvyn (None: inte satt)
        self.look_bearing: float | None = None
        self._in_cabin = False               # starpom har befälet och hytten har visats
        self._game_ready = False             # spelet är klart att ta över (efter ev. uppvärmning)
        self._acc = 0.0
        self._last = 0.0
        self.sound_wanted = sound
        self.sound: SoundBoard | None = None
        self.menu_sound: MenuSound | None = None   # musiken och hamnen i huvudmenyn
        self._sound_note: str | None = None
        self._gauge_t = 0.0
        self._overview_t = 0.0
        self._spoke: dict[str, float] = {}   # roll → när den senast rapporterade (väggklocka)
        self.language: str | None = None     # talets språk, gäller över uppdragen
        self.speech_level: str = DEFAULT_LEVEL   # vad som läses upp (ui/audio.py), gäller över uppdragen
        self.scenario_key: str | None = None
        self._screen: GameScreen | None = None
        self._pump_timer: Timer | None = None
        self.remote = remote
        if scenario is not None:
            self._create_game(scenario)
        elif remote is not None:
            hello = getattr(remote, "hello", {})
            self.game = remote
            self.scenario_key = hello.get("room")
            self.seed = self.last_seed = hello.get("seed", 0)
            self.title = hello.get("name", self.TITLE)

    def _create_game(self, key: str) -> None:
        self.seed = self.fixed_seed if self.fixed_seed is not None else random.randrange(1_000_000)
        self.last_seed = self.seed
        self.scenario_key = key
        scenario = build_scenario(key, random.Random(self.seed))
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.log_dir / f"truth-{stamp}-{self.seed}.log"
        n = 2
        while path.exists():                 # samma frö igen inom samma sekund
            path = self.log_dir / f"truth-{stamp}-{self.seed}-{n}.log"
            n += 1
        self.truth_log = TruthLog(path)
        self.truth_log.write(f"# seed={self.seed} scenario={key}")
        # en kort variants uppvärmning körs i en tråd medan ordern skrivs ut (_begin)
        self.game = self.game_factory(scenario, seed=self.seed, truth_log=self.truth_log, warm_up=False)

    def gs(self) -> GameScreen:
        """Spelskärmen (även när en vy ligger ovanpå)."""
        if self._screen is None:
            raise NoMatches("ingen spelskärm")
        return self._screen

    def main_log(self) -> ReportLog:
        """Huvudloggen under översikten (`#log`), inte loggbokens lager (`DrawerLog` är också en
        `ReportLog` och ligger först i sökningen när lagret är nere på översikten)."""
        return self.gs().query_one("#log", ReportLog)

    def on_mount(self) -> None:
        if self.game is not None:            # --scenario eller --anslut: spelet finns redan
            self._show_game()
        else:
            self.push_screen(MenuScreen())

    def start_scenario(self, key: str) -> None:
        """Huvudmenyn: skapa spelet och visa den hemliga ordern."""
        if self.game is not None:
            return
        if self.menu_sound is not None:
            self.menu_sound.depart()         # telegrafen ringer, musiken tonar bort
        self._create_game(key)
        self._show_game()

    def _show_game(self) -> None:
        self._screen = GameScreen()
        if isinstance(self.screen, MenuScreen):
            self.switch_screen(self._screen)
        else:
            self.push_screen(self._screen)       # _begin när skärmen är monterad

    def _begin(self) -> None:
        """Scenariot är valt: visa den hemliga ordern på fjärrskrivaren."""
        game = self.game
        gs = self.gs()
        gs.query_one(StatusBar).show(game.status())
        gs.query_one("#order", Input).focus()
        tt = gs.query_one(Teletype)
        tt.full_text = game.secret_order
        title = _title(self.scenario_key)
        tt.header = order_header(self.scenario_key or "", title, game.secret_order, self.seed)
        tt.signature = order_signature(game.secret_order)
        tt.style = f"bold {PAPER_INK}"
        tt.start()
        if self.menu_sound is not None:
            self.menu_sound.set_typing(True)
        if game.warmup_pending and THREADS:
            self.run_worker(self._run_warmup, thread=True, exclusive=True, group="warmup")
        elif game.warmup_pending:
            self.run_worker(self._run_warmup_steps(), exclusive=True, group="warmup")
        else:
            self._attach_game()

    def _run_warmup(self) -> None:
        """Tråd: vakten före kaptenen. Inget annat rör spelet förrän den är klar."""
        self.game.warm_up()
        self.call_from_thread(self._attach_game)

    async def _run_warmup_steps(self) -> None:
        """Utan trådar (webbläsaren): vakten i bitar, och fjärrskrivaren ritar emellan."""
        for _ in self.game.warm_up_steps():
            await asyncio.sleep(0)
        self._attach_game()

    def _attach_game(self) -> None:
        """Lyssna på spelet först nu, så att vaktens rapporter inte syns."""
        game = self.game
        game.bus.subscribe(ReportDelivered, self._on_report)
        game.bus.subscribe(TimeScaleChanged, self._on_time_scale)
        game.bus.subscribe(GameEnded, self._on_game_ended)
        self._make_sound(self.sound_wanted)
        self._game_ready = True
        self._spoke = {}
        try:
            self.gs().query_one(StatusBar).show(game.status())
            self._show_overview()
            if self.gs().query_one(Teletype).done:
                self._show_footer()
        except NoMatches:
            pass

    def _show_footer(self) -> None:
        self.gs().query_one(Teletype).set_footer(
            FOOTER_READY if self._game_ready else FOOTER_WAIT)

    def on_teletype_finished(self, _: Teletype.Finished) -> None:
        if self.menu_sound is not None:
            self.menu_sound.set_typing(False)
        self._show_footer()

    # ------------------------------------------------------------------ order
    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        event.input.value = ""
        if self.game is None:
            return
        if not self.running:
            tt = self.gs().query_one(Teletype)
            if not tt.done:
                tt.finish()
            elif self._game_ready:
                self._start()
            return
        if self._view_word(text.lower()):
            return
        if self.game.over:
            if not text:
                self.return_to_menu()
            else:
                self.main_log().add_system(
                    self.game.clock_str(), "Uppdraget är slut. Enter tar dig tillbaka till huvudmenyn.")
            return
        if not text:
            return
        if text.lower() in SOUND_WORDS:
            want = {"ljud av": False, "ljud på": True, "ljud pa": True}.get(text.lower())
            self.action_sound(want)
            return
        if text.lower() in SPEECH_WORDS:
            self.action_speech(SPEECH_WORDS[text.lower()])
            return
        if text.lower() in SPEECH_LEVEL_WORDS:
            self.action_speech_level(SPEECH_LEVEL_WORDS[text.lower()])
            return
        self.captain_says(text)

    def captain_says(self, text: str) -> None:
        """Kaptenens order: i loggen, i vyns rapportrad och till spelet."""
        self.main_log().add_captain(self.game.clock_str(), text)
        if isinstance(self.screen, VIEWS):
            self.screen.add_captain(self.game.clock_str(), text)
        self.game.command(text)
        self._follow_command(self.game.status())

    def _view_word(self, text: str) -> bool:
        """Ord som öppnar en vy (registret i `ui/views.py`) eller stänger den. Sant om ordet var ett sådant."""
        view = view_for(text)
        if view is None:
            return False
        if view.word_action:
            getattr(self, view.word_action)()
        else:
            self._toggle_view(view.screen)
        return True

    def _overview_word(self) -> None:
        """Översikten är huvudskärmen: ordet stänger den vy som är öppen."""
        if isinstance(self.screen, VIEWS):
            self.pop_screen()

    def _log_word(self) -> None:
        """Loggboken (lagret över vyn): från telegrammen till hela loggen, annars av och på."""
        d = drawer_on(self.screen)
        if d is not None and not d.only_telegrams:
            close_drawer(self.screen)
        else:
            open_drawer(self.screen)

    # ------------------------------------------------------------------ loggboken som lager
    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Tab och PageUp/PageDown är prioritetsbindningar: utan spel (menyn, ordlistan,
        inställningarna, ordern som skrivs ut) går tangenten vidare till skärmen."""
        if action in ("cycle", "log_page"):
            if not self.running or self.game is None:
                return False
            if action == "log_page" and isinstance(self.screen, CabinScreen):
                return False
        return True

    def action_log_page(self, step: int) -> None:
        """PageUp: fäll ned loggboken, sedan en sida bakåt; PageDown framåt och upp förbi slutet."""
        if not self.running or self.game is None or isinstance(self.screen, CabinScreen):
            return
        if step < 0:
            page_up(self.screen)
        else:
            page_down(self.screen)

    def action_log_close(self) -> None:
        """Esc på huvudskärmen: fäll upp loggboken (i vyerna gör orderraden det, `OrderLine`)."""
        close_drawer(self.screen)

    def _start(self) -> None:
        self.close_menu_sound()
        self.gs().query_one(Teletype).display = False
        self.gs().query_one("#main").display = True
        log = self.main_log()
        self._log_order(log)
        st = self.game.status()
        log.add_system(self.game.clock_str(), COMMAND_TAKEN.format(
            course=fmt_course(st.course), speed=kn_dir(st.speed, st.astern), depth=f"{st.depth:.0f}"))
        log.add_system(self.game.clock_str(), HELP_LINE)
        if self.sound is not None and self.sound.enabled and self.sound.speaks_russian:
            log.add_system(self.game.clock_str(), RUSSIAN_LINE)
        log.add_system(self.game.clock_str(), VIEWS_LINE)
        if self.remote is not None:
            log.add_system(self.game.clock_str(), ROOM_LINE)
        log.add_system(self.game.clock_str(), LOGBOOK_LINE)
        key = self.scenario_key or ""
        ru, sv = crew_announcement(key, _title(key))
        log.add_system(self.game.clock_str(), ANNOUNCE_LINE.format(text=sv))
        if self.sound is not None:
            self.sound.announce(ru, sv)
        if self._sound_note:
            log.add_system(self.game.clock_str(), self._sound_note)
        elif self.sound and self.sound.enabled:
            log.add_system(self.game.clock_str(), f"{SOUND_KEY} slår av och på ljudet.")
        self.running = True
        self._last = time.monotonic()
        self._pump_timer = self.set_interval(FRAME_S, self._pump)

    def _log_order(self, log: ReportLog) -> None:
        """Den hemliga ordern som loggbokens första remsa."""
        key = self.scenario_key or ""
        title = SCENARIOS[key].title if key in SCENARIOS else ""
        log.emit(TelegramStrip(telegram_number(self.seed), "order", self.game.clock_str()[:5],
                               self.game.secret_order, stamp_for(key, title).sv))

    # ------------------------------------------------------------------ vyer
    def _toggle_view(self, cls: type[Screen]) -> None:
        """Visa eller stäng en helskärmsvy. Spelet går vidare under tiden."""
        if not self.running or self.game is None:
            return
        if isinstance(self.screen, cls):
            self.pop_screen()
            return
        if isinstance(self.screen, VIEWS):
            self.pop_screen()
        self.push_screen(cls())

    def _telegrams(self) -> None:
        """Loggboken med bara telegrammen, över den vy som är öppen; igen fäller upp den."""
        if not self.running or self.game is None:
            return
        d = drawer_on(self.screen)
        if d is not None and d.only_telegrams:
            close_drawer(self.screen)
        else:
            open_drawer(self.screen, telegrams=True)

    def tab_views(self) -> tuple[type[Screen], ...]:
        """Tab-ordningen efter läget (`ui/views.tab_order`): hytten när starpom har befälet."""
        st = self.game.status() if self.game is not None else None
        return tab_order(ViewContext(big=self._screen is not None and self._screen.big,
                                     command=st.command if st else "captain"))

    def action_cycle(self) -> None:
        """Tab: översikten (huvudskärmen) → centralen → sjökort → sonar → ubåten → utsikten →
        översikten."""
        if not self.running or self.game is None:
            return
        views = self.tab_views()
        cur = next((i for i, cls in enumerate(views) if isinstance(self.screen, cls)), None)
        if cur is None and isinstance(self.screen, VIEWS):
            cur = len(views) - 1            # en vy utanför ordningen
        if cur is None:
            self._toggle_view(views[0])
        elif cur + 1 < len(views):
            self._toggle_view(views[cur + 1])
        else:
            self.pop_screen()

    # ------------------------------------------------------------------ ljud
    def menu_sound_sync(self) -> None:
        """Huvudmenyn visas: musik och hamn om ljudet är påslaget, annars tyst."""
        if self.game is not None:
            return
        if self.sound_wanted and self.menu_sound is None:
            self.menu_sound = MenuSound(threaded=THREADS)
        elif not self.sound_wanted:
            self.close_menu_sound()

    def close_menu_sound(self) -> None:
        if self.menu_sound is not None:
            self.menu_sound.close()
            self.menu_sound = None

    def action_sound(self, want: bool | None = None) -> None:
        """ctrl+t/ctrl+l eller "ljud": slå av och på tal och larm."""
        if self.game is None:                # huvudmenyn
            self.sound_wanted = not self.sound_wanted if want is None else want
            self.menu_sound_sync()
            self.notify("Ljudet på." if self.sound_wanted else "Ljudet av.", timeout=2)
            for refresh in ("on_screen_resume", "_refresh"):   # menyn, inställningarna
                if hasattr(self.screen, refresh):
                    getattr(self.screen, refresh)()
            return
        if not self.running or self.sound is None:
            return
        if not self.sound.available and want is not False and sound_available():
            # Ljudet var avslaget när uppdraget började: bygg ljudbordet nu.
            self.sound.close()
            self._make_sound(True)
            self.sound_wanted = self.sound.enabled
            log = self.main_log()
            log.add_system(self.game.clock_str(), "Ljudet på.")
            if self._sound_note:
                log.add_system(self.game.clock_str(), self._sound_note)
            return
        if not self.sound.available:
            self.main_log().add_system(
                self.game.clock_str(), self._sound_note or "Ljudet är avstängt.")
            return
        if want is None or want != self.sound.enabled:
            self.sound.toggle()
        self.sound_wanted = self.sound.enabled
        self.main_log().add_system(
            self.game.clock_str(), "Ljudet på." if self.sound.enabled else "Ljudet av.")

    def _make_sound(self, enabled: bool) -> None:
        game = self.game
        self.sound, self._sound_note = make_soundboard(
            game.bus, enabled, heading=lambda: game.status().course)
        if self.language is not None:
            self.sound.set_language(self.language)
        self.sound.set_level(self.speech_level)

    def action_speech(self, language: str) -> None:
        """"tal ryska" / "tal svenska": vilket språk besättningen talar. Loggen är alltid svensk."""
        if self.sound is None:
            return
        russian = self.sound.set_language(language)
        self.language = language
        if language == "ru" and not russian:
            msg = ("Rösten Milena saknas, besättningen talar svenska. Lägg till den under "
                   "Systeminställningar › Hjälpmedel › Talat innehåll › Systemröst.")
        else:
            msg = "Besättningen talar ryska. Loggen är på svenska." if russian \
                else "Besättningen talar svenska."
        self.main_log().add_system(self.game.clock_str(), msg)

    def action_speech_level(self, level: str) -> None:
        """"tal allt" / "tal viktigt" / "tal larm" / "tal av": vad som läses upp. Loggen har allt."""
        self.speech_level = level
        if self.sound is not None:
            self.sound.set_level(level)
        self.main_log().add_system(
            self.game.clock_str(), f"Talet: {LEVEL_TEXT[level]}. Loggen har allt.")

    # ------------------------------------------------------------------ realtid
    def _pump(self) -> None:
        if not self.is_running or self.game is None:
            return
        self.game.poll()                    # på en server: det rummet skickat sedan förra bildrutan
        now = time.monotonic()
        if self.sound:
            self.sound.update(now)          # slutrapporten läses upp även när spelet är slut
        if self.game.over:
            if self.sound:
                self.sound.ambient(None)
            return
        self._acc += (now - self._last) * self.game.time_scale
        self._last = now
        n = 0
        while self._acc >= 1.0 and n < MAX_TICKS_PER_FRAME:
            scale_before = self.game.time_scale
            self.game.tick()
            self._acc -= 1.0
            n += 1
            if self.game.time_scale < scale_before:
                self._acc = 0.0      # larm: släpp resterande komprimerad tid
                break
        self._acc = min(self._acc, 2.0)
        status = self.game.status()
        self._follow_command(status)
        if self.sound:
            self.sound.ambient(status, self.game.heard_contacts())
        try:
            gs = self.gs()
            if self.screen is not gs:
                self._gauge_t = self._overview_t = 0.0  # tillbaka på huvudskärmen: allt ritas om direkt
                return                          # en vy ligger över: att uppdatera under den skriver om hela skärmen
            gs.query_one(StatusBar).show(status)
            if now - self._gauge_t >= GAUGE_EVERY_S:
                self._gauge_t = now
                gs.query_one(DepthGauge).show(self.game.profile())
            if now - self._overview_t >= OVERVIEW_EVERY_S:
                self._overview_t = now
                self._show_overview()
        except NoMatches:
            pass

    def _follow_command(self, status) -> None:
        """Kaptenen lämnar över: hytten visas. Framme i centralen: hytten stängs."""
        cabin = status.command == "starpom"
        if cabin == self._in_cabin:
            return
        self._in_cabin = cabin
        try:
            if cabin and not isinstance(self.screen, CabinScreen):
                if isinstance(self.screen, VIEWS):
                    self.pop_screen()
                self.push_screen(CabinScreen())
            elif not cabin and isinstance(self.screen, CabinScreen):
                self.pop_screen()
        except NoMatches:
            pass

    def _show_overview(self) -> None:
        gs = self.gs()
        if self.screen is not gs or self.game is None:
            return                          # en vy ligger över: ingen ser den
        gs.query_one(OverviewPanel).show(self.game)

    # ------------------------------------------------------------------ händelser
    def _on_report(self, e: ReportDelivered) -> None:
        self._spoke[e.report.role] = time.monotonic()
        self.main_log().add_report(self.game.clock_str(), e.report)
        if isinstance(self.screen, VIEWS):
            self.screen.add_report(self.game.clock_str(), e.report)

    def _on_time_scale(self, e: TimeScaleChanged) -> None:
        log = self.main_log()
        if e.reason == "larm":
            log.add_system(self.game.clock_str(), "Tidskomprimering avbruten – 1×.", "bold red")
        else:
            log.add_system(self.game.clock_str(), f"Tidskomprimering {e.scale}×.")
        self.gs().query_one(StatusBar).show(self.game.status())

    def _on_game_ended(self, e: GameEnded) -> None:
        if isinstance(self.screen, VIEWS):
            self.pop_screen()               # slutrapporten visas i loggen
        gs = self.gs()
        key = self.scenario_key or ""
        title = SCENARIOS[key].title if key in SCENARIOS else ""
        self.main_log().add_ending(
            e.summary, header=report_header(key, title, self.game.secret_order))
        open_drawer(gs, full=True)          # slutrapporten får inte plats i remsan
        inp = gs.query_one("#order", Input)
        inp.placeholder = OVER_PLACEHOLDER
        inp.focus()
        gs.query_one(StatusBar).show(self.game.status())

    def return_to_menu(self) -> None:
        """Uppdraget är slut: stäng spelet och visa huvudmenyn med samma scenario markerat."""
        key = self.scenario_key
        game_screen = self._screen
        self._close_game()
        # allt ovanpå spelskärmen bort (vyer, men också annat som lagts där), sedan menyn i dess ställe
        while len(self.screen_stack) > 1 and (
                self.screen is not game_screen if game_screen is not None
                else isinstance(self.screen, VIEWS)):
            self.pop_screen()
        self.switch_screen(MenuScreen(selected=key))

    def _close_game(self) -> None:
        if self._pump_timer is not None:
            self._pump_timer.stop()
            self._pump_timer = None
        if self.sound:
            self.sound.close()
            self.sound = None
        if self.truth_log:
            self.truth_log.close()
            self.truth_log = None
        self.game = None
        self._screen = None
        self.running = False
        self._game_ready = False
        self.look_bearing = None
        self._in_cabin = False
        self._acc = 0.0

    def on_unmount(self) -> None:
        self.close_menu_sound()
        if self.sound:
            self.sound.close()
        if self.truth_log:
            self.truth_log.close()
