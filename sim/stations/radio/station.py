"""Radion: stationen, order, tavlan, förslagen, uppdateringen och radiospaningen."""
from __future__ import annotations

import dataclasses

from ...advice import Concern, Level
from ... import acoustics, rooms
from ...crew import Role
from ...broadcasts import broadcasts_for, first_day
from ...dispatch import TASK_WORDS, SentReport, report_text
from ...headquarters import Headquarters
from ...events import (Boarded, ContactSunk, Handover, InterceptHeard, NuclearOrderRead, OwnActionLogged, PhotoTaken, ReportTransmitted, TasksOrdered)
from ...icemap import HULL_HALF_M, thickness_words
from ...fmt import duration
from ...overfart import AREA_NAMES, AREA_WORDS
from ...signaler import SPEC as SIGNAL_SPEC, SendSignal
from ...orders import DESIG, CommandSpec, Order, desig
from ...overview import Line
from ...reports import Quality
from ...ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH
from ...profile import Cable
from ...profile import Level as DepthLine
from ...systems import INFO, OK, WARN, Gauge
from ...duellen import TAIL, awaits_answer
from ...uppdrag import POST_S
from ..base import Proposal, Station
from ..navigation import NavigationStation
from ..navigation.common import SetDepth
from .common import (
    INTERCEPT_AGAIN_S, INTERCEPT_AIR_NM, INTERCEPT_HUNT_S, INTERCEPT_S, INTERCEPT_SHIP_NM,
    ANSWER_S, ANSWERS, CoopAnswer, REPLY_S, RequestMove, RequestTask, StaffAnswer, CLOSING_RETRY_LEFT_S, CLOSING_WARN_S, ICE_LEAVE_S, ICE_STAY_S, LEAVE_DEPTH, LEAVE_KN, LEAVE_WAIT_S, Intercept, LISTEN_S, ListenBroadcast, OPEN_NOW_S, PlaySpeech, POST_STEP_S, PREWARN_S, RADIO_VAK_MAX_M, RadioStatus, RequestArea, SendReport,
    VLF_DEPTH, VLF_RECEIVE_S, VLF_SLOW_KN, VLF_SPEED, VLF_UP_DEPTH, TELEGRAM_GLOW_S,
)
from . import cabin
from .reception import ReceptionMixin
from .moves import MovesMixin
from .confirm import ConfirmMixin
from .president import PresidentMixin
from .coop import CoopMixin
from .signals import RadioSignalsMixin
from .spot import SpotMixin
from .listen import ListenMixin
from .sending import SendingMixin


# det radion säger om en sambandstid: har den stängt medan båten vilade sägs det inte (`_after_rest`)
THIN_WAIT_S = 120               # stängningsvarningen väntar högst så länge på att en bit nyis ska passera
WINDOW_WORDS = ("radio.prewarn", "radio.window_open", "radio.opening_now", "radio.stay", "radio.wait", "radio.clear", "radio.closing", "radio.missed", "radio.nothing",
                "radio.cable", "radio.ice", "radio.suggest.report", "radio.suggest.look", "radio.suggest.air_clear")


def _task_word(text: str | None) -> str | None:
    """Slaget i `begär uppdrag …`: "" utan ord, None om det inte är ett slag."""
    word = (text or "").strip().lower()
    return word if word == "" or word in TASK_WORDS else None


class RadioStation(SpotMixin, ListenMixin, ReceptionMixin, SendingMixin, MovesMixin, CoopMixin, ConfirmMixin, RadioSignalsMixin, PresidentMixin, Station):
    REACHES_WORLD = True        # sändningar (pejlbara emissioner), stabens meddelanden och krigsskådeplatsen
    role = Role.RADIO
    _thin_told: int = -1        # sambandstiden (index) som förvarnats utan råd, för nyis över oss (klassvärde för äldre sparfiler)
    # radio.clear som väntar på svar: (fönster, när, ordern, kaptenens förslag nu); klassvärde för äldre sparfiler
    _clear_open: tuple[int, int, str, bool] | None = None
    _wait_open: int | None = None        # sambandstiden radion lovat säga till om, och inte gjort det än (`_wait_over`)
    _wait_said: tuple[int, ...] = ()     # sambandstider där radion sagt att rådet väntar (klassvärde, som nedan)
    _awake_t: int | None = None     # senaste sekunden båten var i havet (klassvärde, som nedan)
    moscow_t: int | None = None     # klassvärde för äldre sparfiler: okänt tills radion hör Moskva igen
    news_heard: str = ""            # Moskvas inslag vi senast hörde i världen (E3), och när antennen kom upp
    news_wait: int | None = None
    _reply_t: int | None = None     # när staben svarar på begäran om ett uppdrag (9.2)
    _posts_noted = False            # antecknar radion när posten är klar (`_note_post`)? False: en sparfil från före det (`_note_old_post`)
    _post_s = 0                     # så länge vi bevakat posten, enligt besticket (9.2)
    # stympad text ⇒ den hela, som den lät då (klockslagen ändras medan den väntar): för engelskan (`en._stympat`), också i
    # båtens logg (`keep_whole`)
    _garbled_whole: dict[str, str] = {}
    _post_order_t = 0               # ordern tiden gäller: en ny post räknas från början
    MAST_ORDERS = (SendReport, RequestArea, RequestTask)
    HELP_GROUP = "radion"
    COMMANDS = [
        CommandSpec(r"(?:sänd |sand )?kort rapport|rapportera kort",
                    lambda m: SendReport("short"), "sänd kort rapport"),
        CommandSpec(rf"(?:sänd|sand) rapport (?:om )?{DESIG}|rapportera {DESIG}",
                    lambda m: SendReport("contact", desig(m[1] or m[2]))),
        CommandSpec(r"sänd rapport|sand rapport|rapportera|sänd", lambda m: SendReport(), "sänd rapport"),
        CommandSpec(r"(?:begär|begar) (?:omplacering|omplacera)(?: av)?(?: [bk]?[- ]?(\d+))?",
                    lambda m: RequestMove(f"B-{int(m[1])}" if m[1] else None), "begär omplacering B-130 (i världen)"),
        SIGNAL_SPEC,
        CommandSpec(r"staben (ja|nej)(?: om (uppdraget|omplaceringen))?", lambda m: ANSWERS[m[2]](m[1] == "ja"),
                    "staben ja, staben nej (stabens fråga; väntar två: staben ja om uppdraget)"),
        CommandSpec(r"(?:begär|begar) (?:nytt |ett )?uppdrag(?: (.+))?", lambda m: RequestTask(_task_word(m[1])),
                    "begär uppdrag, begär uppdrag spaning (ensam i havet, i världen)"),
        CommandSpec(r"(?:begär|begar)(?: (?:nytt )?(?:område|omrade)(?: i)?)?(?: (.+))?",
                    lambda m: RequestArea(AREA_WORDS.get((m[1] or "").strip().lower())),
                    "begär norska havet (nytt område, i världen)"),
        CommandSpec(r"radio|meddelanden", lambda m: RadioStatus(), "radio"),
        CommandSpec(r"avlyssna|avlyssning|radiospaning|lyssna(?: på)? trafik(?:en)?",
                    lambda m: Intercept(), "avlyssna"),
        CommandSpec(r"lyssna(?: på)? (?:radio|moskva|radio moskva)|radio moskva|moskva",
                    lambda m: ListenBroadcast(), "radio moskva"),
        CommandSpec(r"(?:spela |lyssna på )?(?:kennedys? tal|kennedy)|spela (?:talet|bandet)",
                    lambda m: PlaySpeech(), "kennedys tal (bandet, i krisen)"),
    ]

    def __init__(self, game):
        super().__init__(game)
        sc = game.scenario
        self.windows: list[int] = list(sc.radio_windows) if sc else []
        self.window_len: int = sc.radio_window_len if sc else 1200
        self.messages = list(sc.radio_messages) if sc else []
        # krigsskådeplatsen (theatre.py, sanning): uppgifter som staben sänder under spelet
        self.theatre = getattr(sc, "theatre", None)
        self.delivered: list[str] = []
        self._next_msg = 0
        self._orders_read = False
        self._listen = 0
        self._handled: set[int] = set()
        self._prewarned: set[int] = set()
        self._opened: set[int] = set()
        self._ice_warned: set[int] = set()
        self.tx_done_t: int | None = None
        self._tx: SentReport | None = None       # rapporten som sänds
        self._tx_start = 0
        self.sent: list[SentReport] = []          # det vi sänt till staben
        self._photo_t: int | None = None          # det som hänt sedan förra rapporten
        self._hit_t: int | None = None
        self._reported_t = -10**9
        self._task_reported_t = -10**9          # senaste rapport med kontakter (spaningsuppgiften), inte den korta
        self._waiting: set[int] = set()       # fönster där vi väntar på djupet på grund av ett hot
        # ordern kräver en rapport under sambandstillfället (kuba-kort)
        self.report_required = bool(sc and sc.report_required)
        # sambandstiderna då ordern väntar en lägesrapport (världspatrullen, 3.10): en rapport sedan förra
        # sambandstiden räcker
        self.report_windows: tuple[int, ...] = tuple(getattr(sc, "report_windows", ()) or ()) if sc else ()
        self._look_asked: dict[int, int] = {}   # sambandstid (index) → när rundblicken föreslogs
        self._answer: tuple[int, str, int] | None = None    # (rapportens nummer, "air"/"hunt", s efter): svaret
        self.hq = Headquarters(expects_report=self.report_required, standing=self.report_required,
                               at_war=bool(getattr(sc, "at_war", False)))   # vet bara vad vi sänt
        self._closed: set[int] = set()
        self._closing_said: set[int] = set()
        self._attack_wait: set[int] = set()    # fönster där vi väntar på djupet för anfallet
        self._lost_wait: dict[int, str] = {}   # fönster där vi väntar på djupet efter en tappad jagare   # fönstren där radion sagt att det stänger utan rapport
        self.broadcasts = broadcasts_for(first_day(sc) if sc else None)
        self._broadcast_day = first_day(sc) if sc else None    # dagen `broadcasts` gäller (3.13)
        self._broadcast_n = 0
        self._listen_until: int | None = None   # radiomannen letar upp Moskva
        self.received = 0                       # mottagningsnummer ombord
        self.moscow_t = game.now                # när vi senast hörde Moskva; ordern räknas (B1, zampolitens fråga)
        self._intercept_until: int | None = None    # radiospaning pågår
        self._intercept_start = 0
        self.cable = False                      # flytkabeln ute (långvåg)
        self._vlf = 0                           # sekunder långvåg i detta fönster
        self._cable_said: set[int] = set()
        self._cable_fast: set[int] = set()
        self._garbled: set[int] = set()
        self._posts_noted = True


    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(Handover, self._on_handover)
        bus.subscribe(Boarded, self._on_boarded)
        self.hq.attach(bus)
        bus.subscribe(PhotoTaken, self._on_photo)
        # sänkt är det sonar hör sjunka (brytningsljudet), inte varje detonation: en torped som gått av
        # i förtid eller på grund är ingen träff
        bus.subscribe(ContactSunk, self._on_sunk)

    def _on_photo(self, e: PhotoTaken) -> None:
        self._photo_t = e.t

    def _on_sunk(self, e: ContactSunk) -> None:
        self._hit_t = e.t

    def _on_boarded(self, e: Boarded) -> None:
        """Båten går in i området nu (M5.4): sambandstiderna som redan gått var inte våra (inget missat, ingen
        rapport som saknas). Ordern kan ha skrivits om efter läget i världens epok (7.8, `Sea.wake`): staben och
        besättningen läser den nya."""
        self.moscow_t = e.t
        self._speech_boarded()
        war = bool(getattr(self.game.scenario, "at_war", False))
        if war != self.hq.at_war:
            self.hq.at_war, self._orders_read = war, False
        for i, w0 in enumerate(self.windows):
            if w0 + self.window_len <= e.t:
                self._handled.add(i)
                self._closed.add(i)
                self._prewarned.add(i)
                self._opened.add(i)

    def vetoes(self, order: str) -> bool:
        """Också svaret till staben när frågan inte gäller längre: ett förslag som står dras tillbaka."""
        return super().vetoes(order) or self._coop is None and isinstance(self.game.registry.parse(order), CoopAnswer)

    def _on_handover(self, e: Handover) -> None:
        """Förvarningar under vakten hörde kaptenen inte: ge dem igen."""
        self._prewarned = {i for i in self._prewarned if self.windows[i] <= self.now}

    def on_order(self, order: Order) -> None:
        match order:
            case SetDepth(depth=d):
                self._deeper_ordered(d)
            case SendSignal():
                self._signal(order)
            case RequestMove():
                self._request_move(order.boat)
            case StaffAnswer():
                self._answer_staff(order)
            case RequestArea() if (why := self._no_request(order.area)) is not None:
                self.say("radio.refused", {"reason": why})
            case RequestTask() if (why := self._no_task_request(order.want)) is not None:
                self.say("radio.refused", {"reason": why})
            case SendReport() | RequestArea() | RequestTask():
                if (why := self._no_send()) is not None:
                    self.say("radio.refused", {"reason": why})
                else:
                    if isinstance(order, RequestArea):
                        r = dataclasses.replace(self.draft("short"), kind="area", events=(), area=order.area)
                    elif isinstance(order, RequestTask):
                        r = dataclasses.replace(self.draft("short"), kind="task", events=(), task=order.want)
                    else:
                        r = self.draft(order.kind, order.target)
                    if r.kind == "contact" and not r.contacts:
                        self.say("radio.refused", {"reason": f"plottet har ingen lösning på "
                                                             f"{order.target} att rapportera"})
                        return
                    self._transmit(r)
            case ListenBroadcast():
                st, sys = self.own.state, self.own.sys
                if st.depth > ANTENNA_DEPTH:
                    self.say("radio.refused", {"reason": "vi måste upp på antenndjup för att höra "
                                                         "Moskva"})
                elif sys.health["radio"] < 0.3:
                    self.say("radio.refused", {"reason": "radion är skadad"})
                elif not self.masts_free:
                    self.say("radio.refused", {"reason": "det är is ovanför, antennen kommer inte upp"})
                elif self._listen_until is None:
                    self._listen_until = self.now + LISTEN_S
                    self.say("radio.listen", kind="ack")
            case PlaySpeech():
                self._ask_speech()
            case Intercept():
                st, sys = self.own.state, self.own.sys
                if st.depth > ANTENNA_DEPTH:
                    self.say("radio.refused", {"reason": "vi måste upp på antenndjup för att "
                                                         "avlyssna"})
                elif sys.health["radio"] < 0.3:
                    self.say("radio.refused", {"reason": "radion är skadad"})
                elif not self.masts_free:
                    self.say("radio.refused", {"reason": "det är is ovanför, antennen kommer inte upp"})
                elif self._intercept_until is None:
                    self._intercept_until = self.now + INTERCEPT_S
                    self._intercept_start = self.now
                    self.say("radio.intercept.start", kind="ack")
            case RadioStatus():
                self.say("radio.status", self._status_data())

    def _no_send(self) -> str | None:
        """Varför vi inte kan sända nu (None: det går)."""
        if self.own.state.depth > PERISCOPE_DEPTH:
            return "vi måste upp på periskopdjup för att sända"
        if self.own.sys.health["radio"] < 0.3:
            return "radion är skadad"
        if not self.masts_free:
            return "det är is ovanför, antennen kommer inte upp"
        return "vi sänder redan" if self.tx_done_t is not None else None

    def _no_request(self, area: str | None) -> str | None:
        """Varför begäran om ett nytt område inte går att sända (None: den går)."""
        if not self.world.separate:
            return "vi har ett uppdrag här, staben ger inget annat område"
        if self.theatre is None:
            return "staben ger oss nästa område när provturen är anmäld"
        here = self.theatre.adef.key
        if area is None:
            names = [AREA_NAMES[k] for k in ("nord3", "norska", "clyde", "karibien") if k != here]
            return f"jag känner inte igen området. Staben har {', '.join(names[:-1])} och {names[-1]}"
        if area == here:
            return f"vi är redan i {AREA_NAMES[area]}"
        if self.game.knowledge.transfer is not None:
            return f"vi har redan order till {AREA_NAMES[self.game.knowledge.transfer]}"
        return None

    def _no_task_request(self, want: str | None) -> str | None:
        """Varför begäran om ett uppdrag inte går att sända (None: den går). Om staben säger ja vet vi först av svaret."""
        if self.world.epoch is None or self.theatre is None:
            return "staben ger bara uppdrag på begäran i världens hav"
        if want is None:
            return "jag känner inte igen uppdraget. Staben har spaning, foto, bevakning och anfall"
        if self.game.knowledge.transfer is not None:
            return f"vi har order till {AREA_NAMES[self.game.knowledge.transfer]}"
        if self._reply_t is not None:
            return "vi väntar redan på stabens svar"
        return None

    def sending(self) -> bool:
        """Sänder vi just nu? Rapporten kommer med i `sent` först när den är ute."""
        return self.tx_done_t is not None

    def busy_up(self) -> bool:
        """Är vi uppe, eller på väg upp, för sambandet: ett tillfälle som pågår och inte är avklarat, eller stabens svar?"""
        i = self.window_pending()
        return self.awaits_reply() or self._report_pending() or i is not None and i not in self._waiting and \
            self.windows[i] <= self.now

    def awaits_reply(self) -> bool:
        """Har vi bett staben om svar, med antennen uppe? Då ligger vi kvar tills svaret kommit eller väntetiden är ute."""
        return self._reply_t is not None and self._antenna_up()

    def concerns(self) -> list[Concern]:
        """Stabens svar kommer om en minut, eller sambandstiden om en kvart (råken): råden på en lägre nivå tar oss inte ned under tiden."""
        return super().concerns() + ([Concern(Level.MISSION, "answer", self._reply_t - REPLY_S, ("down",))]
                                     if self.awaits_reply() else []) \
            + ([Concern(Level.MISSION, "stay", self._stay_t, ("down", "course", "speed"), waits=True)] if self.stays() else [])

    def _staff_reply(self) -> None:
        """Stabens svar på vår begäran, på samma frekvens medan antennen är uppe; går den ned kommer svaret vid nästa
        sambandstillfälle."""
        if self._reply_t is None:
            return
        if not self._antenna_up():
            self._reply_t = None
        elif self.now >= self._reply_t:
            self._reply_t = None
            self._stay_start()                      # vägen till en ny plats väntar också (`stays`); `_leave_advice` säger det, eller släpper
            for msg in self.theatre.deliver(self.world, self.own):
                self.relayed(msg)
            self._leave_advice()

    def _post_watch(self) -> None:
        """Bevakningen (9.2) är gjord när vi legat på posten i en timme eller rapporterat därifrån: då är ordern att patrullera,
        och navigatören slutar föreslå kursen dit. Staben ger nästa uppdrag vid sambandstillfället."""
        k = self.game.knowledge
        if not self._posts_noted:
            self._posts_noted = True
            self._note_old_post()
        task = next((t for t in ("frakt", "linjen") if t in k.order_tasks), None)
        if task is not None and self.now % POST_STEP_S == 0 and self._wanted_sent():
            self.say("radio.task_done", {"task": task, "clock": self._next_window_clock()})
            self.game.bus.publish(TasksOrdered(self.now, ("patrull",), "rapporten"))
            return
        # Clydes (9.4): bandet är klart, eller fyrarna rapporterade. Scenariernas inspelning har sina egna mål
        done = "fyrar" if "fyrar" in k.order_tasks and self._lights_sent() else \
            "råken" if "råken" in k.order_tasks and self._ice_sent() else \
            "avledning" if "avledning" in k.order_tasks and self._decoy_sent() else \
            "inspelning" if self.world.epoch is not None and "inspelning" in k.order_tasks and k.recorded_t >= k.order_tasks_t else None
        if done is not None and self.now % POST_STEP_S == 0:
            if done == "avledning":
                self._note_post(done, True)
            self.say("radio.task_done", {"task": done, "clock": self._next_order_clock()})
            self.game.bus.publish(TasksOrdered(self.now, ("patrull",), "bandet" if done == "inspelning" else "rapporten"))
            return
        if "bevakning" not in k.order_tasks:
            self._post_s = 0
            return
        if self._post_order_t != k.order_tasks_t:
            self._post_order_t, self._post_s = k.order_tasks_t, 0
        if self.now % POST_STEP_S:
            return
        if self._on_post():
            self._post_s += POST_STEP_S
        sent = self._post_reported()
        if sent or self._post_s >= POST_S:
            self._post_s = 0
            self._note_post("bevakning", sent)
            self.say("radio.post_done", {"sent": sent, "clock": self._next_order_clock()})
            self.game.bus.publish(TasksOrdered(self.now, ("patrull",), "posten"))

    def _next_order_clock(self) -> str | None:
        """Klockslaget då nästa order väntas. None för den som seglar ihop med en annan och har ett gemensamt uppdrag (BK2): staben hör av
        sig på långvåg när det är avgjort, och radion lovar inget annat."""
        return None if self.world.epoch is not None and self.theatre.company_calls(self.own.id) else self._next_window_clock()

    def _note_post(self, task: str, sent: bool, t: int | None = None) -> None:
        """Platsen i ordern är avklarad, som vi räknar: staben avgör uppdraget på det (`uppdrag.post_done`), aldrig på ett eget mått."""
        self.world.mission.setdefault("posts_done", []).append(
            {"boat": self.own.id, "t": self.now if t is None else t, "task": task, "sent": sent})

    def _note_old_post(self) -> None:
        """Sparfilen är från före `posts_done`, då staben räknade själv: hade vi redan sagt att platsen är avklarad får staben veta det nu,
        annars väntade den på ett besked som aldrig kom, och uppdraget blev missat. Tiden är när vi sade det: en senare order rörs inte."""
        k, heard = self.game.knowledge, self.__dict__.get("_post_order_t")     # utan fältet har vi aldrig haft en post
        if k.order_tasks != frozenset({"patrull"}):
            return
        said = k.order_tasks_t
        if any(r.kind == "full" and said - 2 * POST_STEP_S <= r.t <= said and self._decoy_at(r.position) for r in self.sent):
            self._note_post("avledning", True, said)
        if heard is not None and heard < said:
            self._note_post("bevakning", any(r.contacts and heard <= r.t <= said and self._decoy_at(r.position) for r in self.sent), said)

    def _status_data(self) -> dict:
        """Radions läge: ett sambandstillfälle som pågår och inte är avklarat, annars nästa som inte
        börjat än, och telegrammen."""
        clock = lambda t: self.game.clock_str(t)[:5]   # noqa: E731
        d: dict = {"received": len(self.delivered),
                   "last": self.delivered[-1] if self.delivered else None}
        for i, w0 in enumerate(self.windows):
            if i not in self._handled and w0 <= self.now < w0 + self.window_len:
                d["open"], d["until"] = clock(w0), clock(w0 + self.window_len)
                break
        nxt = next((w for w in self.windows if w > self.now), None)
        if nxt is not None:
            d["next"] = clock(nxt)
        return d

    def _attacking(self) -> bool:
        nav = self._nav()
        return nav is not None and nav.attack_pending()

    def _nav(self) -> NavigationStation | None:
        try:
            return self.game.station(NavigationStation)
        except KeyError:
            return None

    def _measuring_lead(self, end: int) -> bool:
        """Mäter navigatören en öppning just nu? Han säger om masterna får plats: radions "periskopdjup" kom, och 38 sekunder senare hans
        "för smal, djup 60". Eller har han just bett om vägen upp? Radions "djup 40" för kabeln kom i samma sekund, och tog hans råd från
        kaptenen. Hinner det inte längre vänta (tiden stänger) säger radion till ändå."""
        nav = self._nav()
        return nav is not None and (nav.vak is not None or nav.up_asked()) and end - self.now > CLOSING_WARN_S

    def _ice_above(self) -> bool:
        """Visar navigatörens isekolod is rakt ovanför, också nyis? Skrovet bryter igenom nyisen i ytläge, men masterna gör det inte."""
        nav = self._nav()
        ice = nav.icemap.latest(self.now) if nav is not None else None
        return ice is not None and not ice.open

    def _young_ice(self) -> bool:
        """Ligger vi stilla under nyis? Navigatören säger om den går att bryta (ytläge): radions "periskopdjup" tog hans råd från kaptenen."""
        return self._ice_above() and not self._iced_over() and self.own.state.speed < 0.5

    def _opening_advice(self, i: int) -> bool:
        """Vi går under en öppning, och sambandstiden i väntar: stoppa här. Sant också när det nyss är sagt."""
        nav = self._nav()
        return self.suggest(f"open_now{i}", "radio.opening_now",
                            {"kind": thickness_words(nav.icemap.latest(self.now).thickness), "clock": self.game.clock_str(self.windows[i])[:5]},
                            order="vak", cooldown=OPEN_NOW_S, level=Level.MISSION, needed=True, follows="nav.",
                            deadline=self.windows[i] + self.window_len) or self.now - self._suggested.get(f"open_now{i}", -10**9) < OPEN_NOW_S

    def _over_opening(self, opening: dict) -> bool:
        """I världen: är öppningen att gå till den vi redan är under, i fart (`opening`: `_ice_route`)?"""
        nav = self._nav()
        if not nav.ice_passing() or (last := nav.icemap.latest(self.now)) is None or not last.usable:
            return False
        return nav.opening_now() is not None or bool(opening) and opening["range"] <= HULL_HALF_M

    def _ice_route(self) -> tuple[bool, dict]:
        """Är det is ovanför (enligt navigatörens isekolod), och finns en öppning att gå till?"""
        nav = self._nav()
        if nav is None or not (nav.under_ice() or nav.ice_passing()):
            return False, {}
        o = nav.best_opening()
        d = nav.opening_data(o) if o is not None else {}
        if d and d["range"] > RADIO_VAK_MAX_M:
            d = {}                      # för långt bort för att hinna dit
        return True, d

    def overview_items(self) -> list:
        """Sambandet under UPPDRAG i översikten: öppet nu (och till när), annars nästa tillfälle; och stabens fråga (A4)."""
        return self._window_items() + self._coop_items() + self._confirm_items() + self._signal_items() + self._move_items()

    def _window_items(self) -> list:
        i = self.window_pending()
        if i is not None and self.windows[i] <= self.now:
            end = self.windows[i] + self.window_len
            return [Line("UPPDRAG", "Samband", f"öppet nu, till {self.game.clock_str(end)[:5]}", "varning")]
        nxt = next((w for w in self.windows if w > self.now), None)
        if nxt is None:
            return []
        mins = (nxt - self.now) // 60
        rep = self._report_clock() if self.report_windows else None
        return [Line("UPPDRAG", "Samband", f"nästa {self.game.clock_str(nxt)[:5]}, om {duration(mins)}"
                     + (f"; lägesrapport {rep}" if rep else ""), "info")]

    def room_items(self, at: str) -> list:
        """En punkt på båtremsan medan ett telegram tas emot, och en stund efter att det kommit; rummet när kaptenen är
        där (`cabin`)."""
        k = self.game.knowledge
        new = any(t.kind == "telegram" and self.now - t.t <= TELEGRAM_GLOW_S for t in k.telegrams[-3:])
        glow = [rooms.Glow("radiohytt", "dot", "telegram")] if new or self._receiving() else []
        return glow + (cabin.items(self) if at == "radiohytt" else [])

    def _receiving(self) -> bool:
        """Tar vi emot vid sambandstillfället just nu (masten eller flytkabeln)?"""
        i = self.window_pending()
        if i is None or self.windows[i] > self.now:
            return False
        return self._antenna_up() or (self.cable and self.own.state.speed <= VLF_SPEED + 0.1)

    def _antenna_up(self) -> bool:
        """Når masten upp och går mottagaren?"""
        return self.own.state.depth <= ANTENNA_DEPTH and self.masts_free and self.own.sys.health["radio"] >= 0.3

    def hears_staff(self) -> bool:
        """Når stabens långvåg oss nu, utan sambandstid: antennen uppe, eller flytkabeln vid ytan i låg fart?"""
        s = self.own.state
        return self._antenna_up() or s.depth <= VLF_DEPTH and s.speed <= VLF_SPEED + 0.1 and self.masts_free and self.own.sys.health["radio"] >= 0.3

    def system_items(self) -> list:
        items: list = []
        if self.tx_done_t is not None:
            items.append(Gauge("SAMBAND", "Sändning", f"pågår, {self.tx_done_t - self.now} s kvar",
                               WARN))
        i = self.window_pending()
        if i is not None and self.windows[i] <= self.now:
            if self._listen:
                what = "lyssnar på masten"
            elif self.cable:
                left = max(1, round((VLF_RECEIVE_S - self._vlf) / 60))
                what = f"långvåg, kabeln ute, {left} min kvar"
            elif self.report_required or self._report_due(i):
                what = f"antenndjup ≤ {ANTENNA_DEPTH:.0f} m"
            else:
                what = f"kabeln: ≤ {VLF_DEPTH:.0f} m och ≤ {VLF_SPEED:.0f} kn"
            items.append(Gauge("SAMBAND", "Samband", "öppet nu, " + what,
                               OK if self._listen or self.cable else WARN))
        else:
            # ett pågående fönster som redan är avklarat är inte nästa samband
            nxt = next((w for w in self.windows if w > self.now), None)
            items.append(Gauge("SAMBAND", "Nästa samband",
                               self.game.clock_str(nxt)[:5] if nxt is not None else "inget planerat",
                               WARN if i is not None else INFO))
        items.append(Gauge("SAMBAND", "Mottaget", f"{len(self.delivered)} st", INFO))
        return items

    def profile_items(self) -> list:
        """Flytkabelns djup medan ett sambandstillfälle väntar, och kabeln när den är ute."""
        items: list = []
        if self.window_pending() is not None and not self.report_required and not self._report_pending():
            items.append(DepthLine(VLF_DEPTH, "flytkabel", "cable", "┄"))
        if self.cable:
            items.append(Cable())
        return items

    def needs_mast(self) -> bool:
        """Behöver radion oss uppe: ett sambandstillfälle som inte är avklarat, eller en
        rapport som ordern kräver och som inte är sänd medan fönstret är öppet."""
        return self.up_depth() is not None

    def up_depth(self) -> float | None:
        """Hur grunt radion behöver oss: antenndjup för rapporten som ordern kräver, annars
        flytkabelns djup för ett sambandstillfälle som inte är avklarat; None om inget."""
        if self.report_required and (self.window_pending() is not None or any(
                w0 <= self.now < w0 + self.window_len and self._reported_t < w0 for w0 in self.windows)):
            return ANTENNA_DEPTH
        if self._report_pending():
            return ANTENNA_DEPTH
        if self.window_pending() is not None:
            return VLF_DEPTH
        return None

    def _up_order(self) -> tuple[str | None, dict]:
        """Ordern som tar oss dit radion kan ta emot (beordrat djup och fart), och vad den
        innehåller: periskopdjup när ordern kräver rapport (sändningen kräver det; antenndjup räckte bara
        för att ta emot, och kaptenen fick "vi måste upp på periskopdjup för att sända" mitt i fönstret,
        kuba-kort frö 7), annars långvågen med flytkabeln."""
        st = self.own.state
        if self.report_required or self._report_pending():
            return ("periskopdjup" if st.ordered_depth > PERISCOPE_DEPTH else None), {"up": True, "send": True}
        if st.ordered_speed > VLF_SPEED:        # vi går fort (följer, anfaller): masten i stället
            return ("antenndjup" if st.ordered_depth > ANTENNA_DEPTH else None), {"up": True, "mast": True}
        up, slow = st.ordered_depth > VLF_DEPTH, st.ordered_speed > VLF_SPEED
        parts = ([f"djup {VLF_UP_DEPTH}"] if up else []) + ([f"fart {VLF_SLOW_KN}"] if slow else [])
        return (" och ".join(parts) or None), {"up": up, "slow": slow}

    def _next_window_clock(self) -> str | None:
        """Nästa sambandstillfälle som inte börjat än (då sänder staben om det vi missat)."""
        nxt = next((w for w in self.windows if w > self.now), None)
        return self.game.clock_str(nxt)[:5] if nxt is not None else None

    def window_pending(self) -> int | None:
        """Ett sambandstillfälle som snart börjar eller pågår och inte är avklarat."""
        now, handled, length = self.now, self._handled, self.window_len    # många tillfällen i världen: en gång
        for i, w0 in enumerate(self.windows):
            if w0 - PREWARN_S <= now < w0 + length and i not in handled:
                return i
        return None

    def idle_proposals(self) -> list[Proposal]:
        if self.own.state.depth <= ANTENNA_DEPTH:
            k = self.game.knowledge
            if self._intercept_until is None and self.masts_free and \
                    (k.intercept is None or self.now - k.intercept.t > INTERCEPT_AGAIN_S):
                return [Proposal(5, "idle_intercept", "radio.suggest.intercept", "avlyssna",
                                 cooldown=INTERCEPT_AGAIN_S, level=Level.LEARN)]
            return []
        for i, w0 in enumerate(self.windows):
            # påminnelse: förvarningen är redan given men vi är kvar på djupet
            if i in self._prewarned and i not in self._handled \
                    and self.now < w0 + self.window_len:
                if self._measuring_lead(w0 + self.window_len):
                    return []           # navigatören mäter öppningen: som i förvarningen
                d = {"clock": self.game.clock_str(w0)[:5]}
                ice, opening = self._ice_route()
                if ice:
                    if not opening or self._over_opening(opening):       # under en öppning: `_opening_advice`
                        return []
                    return [Proposal(3, f"idle_window{i}", "radio.prewarn_ice", "vak",
                                     {**d, **opening}, cooldown=900, level=Level.MISSION, needed=True)]
                up, how = self._up_order()
                if up is None or (how.get("send") or how.get("mast")) and self._young_ice() or i in self._waiting or self._threat_near() is not None or self._attacking() or \
                        self._threat_lost() is not None or self.game.knowledge.hunted(self.now):
                    return []           # vi väntar på djupet för ett hot (radio.wait): ingen påminnelse
                return [Proposal(3, f"idle_window{i}", self._prewarn_type(), up,
                                 {**d, **how, "what": up, **self._report_data(i)}, cooldown=900, level=Level.MISSION, needed=True)]
        return []

    def _prewarn_type(self) -> str:
        return "radio.prewarn" if self.report_required or self._report_pending() else "radio.prewarn_vlf"

    # --- sambandstiderna (3.10) ---------------------------------------------------------
    def _report_from(self, i: int) -> int:
        """Sedan när en rapport räknas för sambandstiden i: när den förra sambandstiden stängde."""
        prev = [w for w in self.report_windows if w < self.windows[i]]
        return prev[-1] + self.window_len if prev else 0

    def _report_due(self, i: int) -> bool:
        """Ordern väntar en rapport vid tillfälle i, och den är inte sänd: vid varje tillfälle (`report_required`),
        eller vid sambandstiderna (`report_windows`) om ingen rapport gått sedan förra (inte hemkallade, och inte medan
        ordern är att skaka av jagarna, 9.3, eller spela in Polarisbåten, 9.4: då ska vi vara tysta)."""
        w0 = self.windows[i]
        if self.report_required:
            return self._reported_t < w0
        return w0 in self.report_windows and not self.hq.recalled \
            and not self.game.knowledge.order_tasks & {"jagad", "inspelning", TAIL} and self._reported_t < self._report_from(i)

    def _report_pending(self) -> bool:
        """En sambandstid som snart börjar eller pågår och väntar en rapport som inte är sänd, eller en begäran om
        omplacering som ska sändas då (A4)."""
        if self._move is not None and any(w0 - PREWARN_S <= self.now < w0 + self.window_len for w0 in self.windows):
            return True
        if not self.report_windows:
            return False
        for i, w0 in enumerate(self.windows):
            if w0 - PREWARN_S <= self.now < w0 + self.window_len and self._report_due(i):
                return True
        return False

    def report_ahead(self, span_s: int) -> bool:
        """Väntar staben en lägesrapport vid en sambandstid inom `span_s` som går att sända redan nu (den räknas), och
        som förvarningen inte redan gäller? För vakthavande när barometern faller (`barometer.py`)."""
        return any(self.now + PREWARN_S < w0 <= self.now + span_s and w0 in self.report_windows
                   and self._report_due(i) and self._report_from(i) <= self.now for i, w0 in enumerate(self.windows))

    def _report_clock(self) -> str | None:
        """Nästa sambandstid med lägesrapport som inte är avklarad (klockslaget), för översikten."""
        for i, w0 in enumerate(self.windows):
            if w0 + self.window_len > self.now and w0 in self.report_windows and self._report_due(i):
                return self.game.clock_str(w0)[:5]
        return None

    def _report_data(self, i: int) -> dict:
        """Förvarningens tillägg vid en sambandstid (inte när varje tillfälle kräver rapport): lägesrapporten
        väntas, och vad som kom efter förra sändningen."""
        if self.report_required or self.windows[i] not in self.report_windows or not self._report_due(i):
            return {}
        return {"report": True, **self._after_last()}

    def _after_last(self) -> dict:
        """Vad som kom efter förra sändningen (ur kunskapen: radarvarnaren, jakttecknen), för förvarningen."""
        if self._answer is None or not self.sent or self._answer[0] != self.sent[-1].number:
            return {}
        return {"after": self._answer[1], "after_min": max(1, round(self._answer[2] / 60))}

    def _watch_answer(self) -> None:
        """Flyget eller jagarna inom en timme efter en sändning: det radiomannen minns till nästa gång."""
        if not self.sent or self._answer is not None and self._answer[0] == self.sent[-1].number:
            return
        r, k = self.sent[-1], self.game.knowledge
        if self.now - r.t > ANSWER_S:
            return
        if k.air_close_t is not None and r.t < k.air_close_t:
            self._answer = (r.number, "air", k.air_close_t - r.t)
        elif k.hunt_t > r.t:
            self._answer = (r.number, "hunt", k.hunt_t - r.t)

    air_t: int | None = None        # när masten senast var uppe (klassens standardvärde: äldre sparfiler läses)

    _leave_t: int | None = None     # djupet föreslaget ur råken: farten när vi är nere
    _leave_kn: int = 4
    _leave_again: bool = False      # rådet att lämna platsen görs om efter kaptenens djuporder

    def _leave_deep(self) -> None:
        """Under kölarna efter rapporten ur råken: nu farten därifrån, om ingen annan redan satt den."""
        from ..navigation.common import SAFE_ICE_DEPTH
        st = self.own.state
        if self.now - self._leave_t > LEAVE_WAIT_S or st.ordered_speed > 0 or self.game.knowledge.hunted(self.now):
            self._leave_t = None
        elif st.depth >= SAFE_ICE_DEPTH - 1 and not self.game.queue.has_kind("suggest"):
            self._leave_t = None
            self.suggest("leave", "radio.suggest.leave", {"depth": round(st.depth), "speed": self._leave_kn, "deep": True},
                         order=f"fart {self._leave_kn}", cooldown=0, level=Level.ESCAPE, follows=("radio.", "nav."))

    def _leave_advice(self) -> bool:
        """Rapporten är sänd: lämna platsen, så djupt botten och skrovet tillåter, och inte fortare än utan kavitation.
        Går det inte att komma under periskopdjup blir det bara farten. (clyde-varld frö 8: "djup 100" över 50 m,
        på grund 37 s efter ja.) Har kaptenen beordrat ett större djup gäller det, och
        rådet är bara farten; ger den inget mer föreslår han inget. Falskt: rådet fick inte ges nu."""
        if self._ice_soon():
            self._stay = None
            return True                         # inte förrän staben fått rapporten uppifrån isen (9.5)
        if self._stay_said():
            return True                         # uppe i en råk strax före nästa sambandstid: kvar tills vi tagit emot
        depth, st = self.dive_depth(LEAVE_DEPTH), self.own.state
        ordered = st.ordered_depth > (depth or PERISCOPE_DEPTH)
        kn = LEAVE_KN if self.own.sys.propulsion == "turbine" else 4
        kn = min(kn, int(acoustics.cavitation_speed(st.ordered_depth if ordered else depth or PERISCOPE_DEPTH)))
        if ordered:
            depth = None
        if depth is None and kn <= st.ordered_speed:
            return True
        data = {"depth": depth, "speed": kn}
        if ordered:
            data["ordered"] = True
        elif depth != LEAVE_DEPTH:
            data["shallow"] = True
        elif not self._layer_above(depth):
            data["no_layer"] = True         # under isen: inget skikt att gå under
        from ..navigation import NavigationStation
        from ..navigation.common import SAFE_ICE_DEPTH as ICE_DEPTH
        if depth is not None and depth >= ICE_DEPTH and self.game.station(NavigationStation).ice_first():
            # uppe i en råk: djupet först, ur den i fart tog vi i iskanten (9.5)
            given = self.suggest("leave", "radio.suggest.leave", {**data, "ice": True}, order=f"djup {depth}", cooldown=0,
                                 level=Level.ESCAPE, follows=("radio.", "nav."))
            self._leave_t, self._leave_kn = self.now, kn
            return given
        return self.suggest("leave", "radio.suggest.leave", data,
                            order=f"fart {kn}" if depth is None else f"djup {depth}, fart {kn}", cooldown=0,
                            level=Level.ESCAPE, follows="radio.")

    _stay: int | None = None        # sambandstiden (index) vi väntar på uppe i råken (klassvärde: äldre sparfiler)
    _stay_t: int = 0                # … och sedan när
    _stay_told: int | None = None   # … och den vi senast sagt det om: en gång per sambandstid

    def _stay_danger(self) -> bool:
        """En fara som går före väntan i råken: de har oss, flyg, torped eller radar, eller ett örlogsfartyg eller en okänd ubåt nära eller nyss
        tappad (samma gränser som när radion inte vill gå upp). Egna skador är inget skäl att gå ned."""
        g, k = self.game, self.game.knowledge
        return k.hunted(self.now) or k.air_close_now() or k.torpedo_alarm(self.now) or self._threat_near() is not None \
            or self._threat_lost() is not None or g.threat_close() or any(c.level <= Level.ESCAPE and c.why != "damage" for c in g.concerns())

    def _stay_window(self) -> int | None:
        """Uppe i en råk med antennen fri: sambandstiden som börjar inom `ICE_STAY_S`, eller pågår och inte är avklarad. Förut sade radion
        "djup 100", och fem minuter senare "stoppa här" i samma råk. En fara går före: då går vi ned som förut."""
        nav = self._nav()
        if nav is None or not nav.ice_first() or not self._antenna_up() or self.own.state.ordered_depth > ANTENNA_DEPTH or self._stay_danger():
            return None
        return next((i for i, w0 in enumerate(self.windows) if i not in self._handled and w0 - ICE_STAY_S < self.now < w0 + self.window_len), None)

    def stays(self) -> bool:
        """Väntar vi uppe i råken på sambandstiden? Navigatörens väg till nästa plats väntar med den."""
        return self._stay is not None and self._stay not in self._handled

    def _stay_start(self) -> bool:
        """Vänta uppe i råken på sambandstiden, om den är nära."""
        i = self._stay_window()
        if i is not None and i != self._stay:
            self._stay_t = self.now
        self._stay = i
        return i is not None

    def _stay_said(self, listened: bool = False) -> bool:
        """Säg att vi ligger kvar i öppningen till sambandstiden, om den är nära. Ett besked, inget råd: vi gör inget, och kaptenen kan gå
        ned när han vill. Det är också förvarningen om sambandstiden. listened: vi gick upp för att lyssna (`listen.py`), inte för en rapport."""
        if not self._stay_start():
            return False
        i = self._stay
        self._prewarned.add(i)
        if i != self._stay_told:
            self._stay_told = i
            left = self.windows[i] - self.now
            self.say("radio.stay", {"clock": self.game.clock_str(self.windows[i])[:5], "minutes": max(1, round(left / 60)) if left > 0 else 0,
                                    "depth": self.dive_depth(LEAVE_DEPTH), **({"listened": True} if listened else {})})
        return True

    def _stay_watch(self) -> None:
        """Vi väntar uppe i råken: tills vi tagit emot, och då ned. Kommer en fara, isen eller ett fel på radion före är väntan slut, men rådet att
        gå ned kommer ändå (`_leave_after_radio`). Har kaptenen redan tagit oss ned är det klart."""
        i, up = self._stay, self.own.state.ordered_depth <= ANTENNA_DEPTH
        if i not in self._handled:
            if self._stay_window() == i:
                return
            if up:
                self._prewarned.discard(i)      # tiden är inte avklarad: den förvarnas på nytt
        self._stay = None
        if up:
            self.later("_leave_after_radio", ICE_LEAVE_S)

    def _leave_after_radio(self) -> bool:
        """Väntan i råken är slut: lämna platsen, om inte navigatören redan tar oss ned mot en ny plats. Fixen får bli klar först, och under
        jakten, flyget och torpeden är rådet ned vakthavandes; ligger isen över antennen är det navigatörens."""
        nav, asked, k = self._nav(), self.game.active_suggestion(), self.game.knowledge
        if nav is None or not nav.ice_first() or self.own.state.ordered_depth > ANTENNA_DEPTH:
            return True
        if self.game.queue.has_kind("suggest") or "fix" in nav.tasks or nav.ice_fix_first() \
                or k.hunted(self.now) or k.air_close_now() or k.torpedo_alarm(self.now) or not self.masts_free \
                or asked is not None and asked[0].startswith(("djup", "fix")):
            return False
        return self._leave_advice()

    def _layer_above(self, depth: int) -> bool:
        """Kommer vi under språngskiktet, som sonar mätt det?"""
        from ..sonar_room import SonarRoom
        try:
            layer = self.game.station(SonarRoom).layer_depth()
        except KeyError:
            return False
        return layer is not None and depth > layer

    def _after_rest(self, since: int) -> None:
        """Båten har vilat sedan `since` (`Sea.wake`): sambandstiderna som stängde under tiden var inte våra. De sägs inte, och staben
        saknar ingen rapport från dem; det den ville oss kommer vid nästa. En som ännu är öppen hinner vi ta emot på, men
        den räknas inte som missad."""
        same = False                    # tiden vi förvarnat om, eller som pågick, när båten gick till vila gäller än
        for i, w0 in enumerate(self.windows):
            same = same or w0 - PREWARN_S <= since and self.now < w0 + self.window_len
            if w0 + self.window_len <= since or w0 >= self.now:
                continue
            self._closed.add(i)
            if w0 + self.window_len <= self.now:
                for book in (self._handled, self._prewarned, self._opened):
                    book.add(i)
                self._waiting.discard(i)
                if self._wait_open == i:
                    self._wait_open = None
        if not same:
            self.cable = False
            self.game.queue.drop(lambda r: r.type.startswith(WINDOW_WORDS))

    def _deeper_ordered(self, depth: int) -> None:
        """Kaptenen beordrade ett större djup än det i rådet att lämna platsen, innan rådet hunnit sägas: då är rådet bara farten
        (`_leave_advice`). Annars tog ett ja oss upp igen."""
        if self.game.queue.drop(lambda r: r.type == "radio.suggest.leave" and (r.data.get("depth") or depth) < depth
                                and not r.data.get("ice")):
            self._leave_again = True
            for book in (self._suggested, self._unanswered):
                book.pop("leave", None)         # det nådde aldrig kaptenen

    def update(self) -> None:
        if self.moscow_t is not None and self._awake_t is not None and self.now > self._awake_t + 1:
            self.moscow_t += self.now - self._awake_t       # båten vilade (`Sea.rest`): den tiden är ingen tystnad
        if self._awake_t is not None and self.world.mission.get("woke_t", {}).get(self.own.id, -1) > self._awake_t:
            self._after_rest(self._awake_t)
        self._awake_t = self.now
        if self._leave_t is not None:
            self._leave_deep()
        if self._stay is not None:
            self._stay_watch()
        if self._leave_again:               # hela raden är verkställd: gav den farten också är inget kvar att råda
            self._leave_again = False
            self._leave_advice()
        if self._antenna_up():
            self.air_t = self.now
            if cabin.hears_moscow(self):
                self.moscow_t = self.now
        if not self._orders_read:            # ordern läst vid start: vad den säger om kärnladdningen
            self._orders_read = True
            sc = self.game.scenario
            self.game.bus.publish(NuclearOrderRead(self.now, getattr(sc, "nuclear_order", "order_only"),
                                                   getattr(sc, "at_war", False), "ordern"))
        st = self.own.state
        self._speech_watch()
        if self.now % 10 == 0:
            self._moscow_news()
        if self._listen_until is not None:
            if st.depth > ANTENNA_DEPTH + 1 or not self.masts_free:
                self._listen_until = None
                self.say("radio.listen.lost")
            elif self.now >= self._listen_until:
                self._broadcast()
        if self._intercept_until is not None:
            if st.depth > ANTENNA_DEPTH + 1 or not self.masts_free:
                self._intercept_until = None
                self.say("radio.intercept.lost")
            elif self.now >= self._intercept_until:
                self._intercept_until = None
                self._intercept()
        i = self.window_pending()
        nav = self._nav()
        if i is not None and nav is not None and nav.opening_now() is not None \
                and not self.game.queue.has_kind("suggest") \
                and self.now - self.game.suggested_at.get("vak", -10**9) > 60:
            self._opening_advice(i)
        if self.tx_done_t is not None:
            if st.depth > PERISCOPE_DEPTH + 1:
                self.tx_done_t = None
                self.own.sys.transmit_until = min(self.own.sys.transmit_until, self.now)   # antennen ned
                self._emit_hf(self.now - self._tx_start)
                self.game.bus.publish(ReportTransmitted(self.now, self._tx, complete=False))
                self._tx = None
                self.say("radio.aborted")
            elif self.now >= self.tx_done_t:
                self.tx_done_t = None
                r, self._tx = self._tx, None
                self._emit_hf(self.now - self._tx_start)
                w = self.world
                w.mission["reports_sent"] = w.mission.get("reports_sent", 0) + 1
                w.tally("reports_sent", self.own.id)       # slutrapporten per båt (`World.separate`)
                w.mission["last_report_t"] = self.now
                w.mission.setdefault("report_times", []).append(self.now)
                w.mission.setdefault("reports", []).append(r)
                w.mission.setdefault("report_truth", []).append(self._truth_of(r))
                if r.area is not None:              # staben svarar vid nästa tillfälle (`campaign._staff`)
                    w.mission.setdefault("area_requests", []).append({"boat": self.own.id, "t": self.now, "area": r.area})
                if r.task is not None:              # staben svarar på frekvensen (`_staff_reply`)
                    w.mission.setdefault("task_requests", []).append({"boat": self.own.id, "t": self.now, "want": r.task})
                    self._reply_t = self.now + REPLY_S
                self._reported_t = self.moscow_t = self.now         # kvitterad
                if r.signal is not None:            # staben för den vidare (`signaler.SignalsMixin`)
                    w.mission.setdefault("signals", []).append({"from": self.own.id, "to": r.signal[0], "what": r.signal[1], "t": self.now,
                                                               "pos": list(r.position)})
                if r.move is not None:              # stabens sak är serverns (`server/omplacering.py`)
                    self._move, self._move_sent = None, r.move
                answers = awaits_answer(self.game.knowledge.order_tasks, r.contacts) \
                    or bool(r.ice) and self.theatre.assignment(self.own).first       # råken som första uppdrag (FU1)
                if answers:                         # duellerna (9.6): staben säger genast om det var den
                    self._reply_t = self.now + REPLY_S
                if r.kind not in ("short", "area", "move", "task", "signal") and self._reports_force(r):      # fel fartyg: staben väntar ännu
                    self._task_reported_t = self.now
                self.sent.append(r)
                self.say("radio.sent", {"contacts": len(r.contacts), "telegram": r.number,
                                        "telegram_kind": "outgoing", "text": report_text(r), **({"reply": "begäran" if r.task is not None else "rapport"} if r.task is not None or answers else {})})
                self.hq.asks = w.epoch is None
                self.game.bus.publish(ReportTransmitted(self.now, r))
                self.game.bus.publish(OwnActionLogged(self.now, "report"))
                if self.report_windows and r.task is None and not answers:
                    # sambandstiderna (3.10): pejlades vi söker de här först, så lämna platsen under skiktet
                    self._leave_advice()

        self._staff_reply()
        self._post_watch()
        self._coop_watch()
        self._confirm_watch()
        if self.now % 30 == 0:
            self._task_report_advice()
        if self.report_windows:
            self._watch_answer()
        self._spot_watch()
        self._clear_watch()
        self._listen_watch()
        now = self.now
        for i, w0 in enumerate(self.windows):
            if w0 <= now < w0 + self.window_len:
                if self._move is not None:
                    self._move_advice(i, w0)
                self._report_advice(i, w0)
                self._closing_warning(i, w0)
            if now >= w0 + self.window_len and i not in self._closed:
                if not self.report_required and self._report_due(i):
                    # sambandstiden gick utan lägesrapport: staben frågar efter den vid nästa tillfälle
                    since = self.sent[-1].t if self.sent else None
                    self.hq.schedule_missed(self.game.clock_str(w0)[:5].replace(":", "."),
                                            self.game.clock_str(since)[:5].replace(":", ".") if since is not None
                                            else None)
                self._closed.add(i)
                self.hq.window_closed(reported=self._reported_t >= w0)
            if i in self._handled:
                continue
            if now >= w0 - PREWARN_S and i not in self._prewarned and not self._measuring_lead(w0 + self.window_len):
                self._prewarned.add(i)
                d = {"clock": self.game.clock_str(w0)[:5]}
                ice, opening = self._ice_route()
                if ice and self._over_opening(opening):
                    # isfältet öppnar sig just här: "is ovanför oss, öppning 6 på cirka 0 meter, vi går dit" var fel ord
                    if self.game.queue.has_kind("suggest") or not self._opening_advice(i):
                        self._prewarned.discard(i)
                elif ice and opening:
                    self.suggest(f"window{i}", "radio.prewarn_ice", {**d, **opening}, order="vak",
                                 cooldown=0, level=Level.MISSION, needed=True, follows="nav.", deadline=w0 + self.window_len)
                elif ice:
                    self.say("radio.prewarn_ice", d)
                elif self._up_order()[0] is not None and self._attacking():
                    self.say("radio.wait_attack", d)
                    self._waiting.add(i)
                    self._attack_wait.add(i)
                elif (up := self._up_order())[0] is not None and \
                        (near := self._threat_near()) is not None:
                    tr = self.game.knowledge.tracks.get(near[0])
                    poor = tr is not None and tr.solution is not None and tr.solution.quality < Quality.OSAKER
                    self.say("radio.wait", {**d, "designation": near[0], "range": near[1], "poor": poor})
                    self._waiting.add(i)
                elif up[0] is not None and (lost := self._threat_lost()) is not None:
                    self.say("radio.wait_lost", {**d, "designation": lost[0], "minutes": lost[1]})
                    self._waiting.add(i)
                    self._lost_wait[i] = lost[0]
                elif up[0] is not None and (up[1].get("send") or up[1].get("mast")) and self._young_ice():
                    if self._thin_told != i:
                        self._thin_told = i
                        self.say(self._prewarn_type(), {**d, **self._report_data(i)})
                    if self.now < w0 + self.window_len:
                        self._prewarned.discard(i)      # rådet uteblev bara för nyisens skull: det ges när vattnet är öppet
                elif up[0] is not None:
                    rep = self._report_data(i)
                    if not self._advise(i, f"window{i}", self._prewarn_type(), {**d, **up[1], "what": up[0], **rep},
                                        order=up[0], cooldown=0) and self.now < w0 + self.window_len and \
                            (rep or self.waits is not None):
                        # förslaget fick inte ges nu (kaptenen beordrade just oss ned, `DOWN_ORDER_HOLD_S`, eller det
                        # väntar, `sim/advice.py`): försök igen, annars kom det först med vakthavandes initiativ
                        self._prewarned.discard(i)
                elif self._thin_told != i:      # förvarnad redan, under nyisen
                    self.say(self._prewarn_type(), {**d, **self._report_data(i)})
            if i in self._waiting and self._up_order()[0] is not None and self.now % 30 == 0:
                self._clear_advice(i, w0)
            if w0 <= self.now < w0 + self.window_len:
                if i not in self._opened:
                    self._opened.add(i)
                    self._listen = self._vlf = 0
                    self.say("radio.window_open")
                self._receive(i)
            elif self.now >= w0 + self.window_len:
                self._handled.add(i)
                self.cable = False
                self._missed_window(w0)
                if self._next_msg <= i and self._next_msg < len(self.messages) or \
                        self.theatre is not None and self.theatre.pending(self.world, self.own):
                    self.say("radio.missed", {"next": self._next_window_clock()}, alarm=False)
                elif self._wait_open == i and i not in self._closing_said and self._reported_t < w0:
                    # "jag säger till när vi kan gå upp": det blev aldrig så, och det sägs
                    self.say("radio.wait_over", {"next": self._next_window_clock()})
                if self._wait_open == i:
                    self._wait_open = None

    def _closing_warning(self, i: int, w0: int) -> None:
        """Ordern kräver en rapport och fönstret stänger snart utan den: säg det, och varför vi inte
        sänt (kuba-kort: radion teg medan jagaren hade oss, och spelet tog slut på en missad rapport
        utan att kaptenen hört ett ord om det)."""
        left = w0 + self.window_len - self.now
        if not self._report_due(i) or i in self._closing_said or left > min(CLOSING_WARN_S, self.window_len // 2) \
                or self.tx_done_t is not None:
            return
        k, st = self.game.knowledge, self.own.state
        near, poor = self._threat_near(), self._only_poor_holds()
        iced = not self.masts_free if st.depth <= PERISCOPE_DEPTH + 0.5 else self._ice_above()
        wait_to = max(CLOSING_RETRY_LEFT_S, min(CLOSING_WARN_S, self.window_len // 2) - THIN_WAIT_S)
        if iced and st.speed >= 0.5 and not self._iced_over() and left > wait_to and not (
                k.hunted(self.now) or self._attacking() or near is not None and poor is None or k.air_close_now()):
            return              # i fart under nyis: snart kan det vara öppet vatten, och varningen kommer bara en gång. Tar isen inte slut sägs den ändå
        self._closing_said.add(i)
        if k.hunted(self.now):
            why = {"why": "hunted"}
        elif self._attacking():
            why = {"why": "attack"}
        elif poor is not None and not iced:
            # bara en dålig lösning håller oss nere (handprovet 2026-12-20, kuba-kort frö 4, 12, 15: plottet "kanske
            # 4,7–5,6 nm", sanningen 8–9 nm vid stängningen, och rapporten missades): föreslå att gå upp och sända
            d = {"clock": self.game.clock_str(w0 + self.window_len)[:5], "minutes": max(1, round(left / 60)),
                 "why": "poor", "designation": poor[0], "range": poor[1]}
            up = self._up_order()[0]
            if up is None:
                self.say("radio.closing", d)    # uppe redan: sändningsförslaget kommer (`_report_advice`)
                return
            if self._too_late(w0 + self.window_len, up):
                self.say("radio.closing", {**d, "late": True})
                return
            if self.suggest(f"closing{i}", "radio.closing", {**d, "what": up}, order=up, cooldown=0,
                            level=Level.MISSION, deadline=w0 + self.window_len):
                return
            if left > CLOSING_RETRY_LEFT_S:
                # förslaget fick inte ges nu (en station säger nej, t.ex. kaptenen beordrade just oss ned,
                # `DOWN_ORDER_HOLD_S`, eller det står redan): försök igen nästa sekund (granskningen av H1 (3):
                # radion sa annars "vi är uppe" på 150 m och teg sedan)
                self._closing_said.discard(i)
                return
            self.say("radio.closing", {**d, "what": up, "held": True})
            return
        elif near is not None and poor is None:
            why = {"why": "threat", "designation": near[0], "range": near[1]}
        elif k.air_close_now():
            why = {"why": "air"}
        elif iced:
            why = {"why": "ice", **({} if self._iced_over() else {"thin": True})}
        elif st.depth > PERISCOPE_DEPTH + 0.5:
            why = {"why": "depth"}
        else:
            why = {"why": "ready"}
        self.say("radio.closing", {"clock": self.game.clock_str(w0 + self.window_len)[:5],
                                   "minutes": max(1, round(left / 60)), **why})

    def _intercept(self) -> None:
        """Radiospaning (sensor): amerikansk flygradio, fartygens radiotrafik och om jagarna
        rapporterar kontakt till varandra. Kvaliteten ur hur mycket som hördes."""
        from ...enemy import DestroyerAI
        w = self.world
        air = [v for v in w.contacts if v.kind == "aircraft" and not v.gone
               and w.true_range(v, boat=self.own) <= INTERCEPT_AIR_NM]
        ships = [ai for ai in w.ais if isinstance(ai, DestroyerAI) and not ai.vessel.sunk
                 and w.true_range(ai.vessel, boat=self.own) <= INTERCEPT_SHIP_NM]
        hunting = any(ai.datum is not None and w.time - ai.datum.t <= INTERCEPT_HUNT_S
                      for ai in ships)
        heard = len(air) + len(ships)
        q = Quality.GOD if heard >= 2 else Quality.OSAKER if heard == 1 else Quality.DALIG
        d = {"air": len(air), "ships": len(ships), "hunting": hunting}
        self.game.bus.publish(InterceptHeard(self.now, len(air), len(ships), hunting, q))
        self.say("radio.intercept", d, kind="contact", quality=q, alarm=hunting)
