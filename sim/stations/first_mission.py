"""Det första uppdraget (FU1–FU2): starpom går igenom ett helt uppdrag med en ny kapten, ett steg i taget.

Det första starpom frågar en ny kapten är om vi ska ta ett lugnt första uppdrag, en gång, före rundturen och manöverprovet (under
isen efter dem; `harbor_officer.py`); ordet `första uppdraget` startar det när som helst. Säger kaptenen ja, eller inget alls på en minut
(`give_unasked`, inte under isen), ber vi staben om det
(`passage.py`, `sim/forsta.py`): ett ensamt, okänt fartyg några sjömil bort. Uppdraget är på riktigt och följer samma regler
som de andra; det här är bara rösten bredvid.

**Stegen**: lyssna, första kontakten, ett ben till, närma oss, bilden, rapporten. I varje steg säger starpom en mening om varför och
föreslår ordern; kaptenen kan lika gärna ge den själv, i vilken ordning han vill. Stegen bockas av ur egna instrument och plottet.
`nej` hoppar över ett steg. Under packisen är uppdraget råken (9.5): där föreslår navigatören och radion orderna som alltid, och
starpom säger varför. Medan det pågår väntar de andras råd om att veta mer och om rutinen (`concerns`): en sak i taget.

**Slutet**: staben svarar, och starpom säger en sak som gick bra och en att göra bättre, ur det som hände (`_good`, `_better`).

**Fara går före**: ett larm, jakten, en torped, ett annat hot nära eller vapen avslutar genomgången genast. Uppdraget gäller då ändå,
och ordet tar upp den igen. Tar starpom befälet stannar den tyst, och han frågar när kaptenen är tillbaka (`_remind`). Har rapporten
gått säger han att uppdraget är löst också medan de jagar oss (`first.solved`), och resten när det är lugnt. Aldrig vapen."""
from __future__ import annotations

from dataclasses import dataclass

from ..acoustics import cavitation_speed
from ..advice import ANY, EVERYTHING, SIGN_NEEDED_S, Concern, Level, steady
from .. import phrases
from .. import russian as R
from ..crew import Role
from ..dispatch import contacts_of
from ..events import OrderIssued, PhotoTaken, ReportDelivered, TelegramReceived
from ..fmt import fmt_course, nm
from ..geo import angle_diff, bearing_to, distance, norm360
from ..orders import CommandSpec, DeclineSuggestion, Order, split_orders
from ..overview import Line
from ..ownship import PERISCOPE_DEPTH
from ..reports import Quality
from .base import Station
from .maneuver_trial import CALM_S, TURNED, ManeuverTrial, ManeuverTrialOfficer
from .navigation import NavigationStation
from .navigation.tasks import Lead
from .sonar_room import LISTEN_ABOVE_M, SonarRoom
from .starpom import FirstOfficer

ORDER = "första uppdraget"
FIRST, ICE = "första", "råken"          # uppdraget i ordern (`sim/forsta.py`, `sim/isuppdrag.py`)
STEPS = ("lyssna", "kontakt", "ben", "närma", "bild", "rapport")
ICE_STEPS = ("väg", "råk", "upp", "israpport")
PAUSE_S = 12                # mellan två steg, och efter telegrammet: hinna läsa
START_S = 10                # … och innan starpom börjar
CHECK_S = 5
REMIND_S = 150              # samma råd en gång till
ASKS_N = 3                  # … men inte fler gånger än så
OTHERS_S = 40               # så länge får ett annat förslag stå ifred
QUIET_KN = 4                # så sakta lyssnar vi …
QUIET_OK_KN = 5.5           # … och så sakta räcker
LISTEN_M = 60               # djupet vi lyssnar på när vi ligger grundare än `SHALLOW_M`
SHALLOW_M = 40
SECTOR_DEG = 50.0           # kontakten ska ligga så nära bäringen till stabens läge …
OLD_DEG = 30.0              # … och en vi redan hade före ordern är mindre trolig
FIRST_LEG_S = 60            # så länge på första benet innan vi girar
UNHEARD_S = 150             # inget hörs: vänd mot platsen …
GONE_S = 20 * 60            # … och så länge letar vi
LEG_DEG = 55                # nästa ben: fartyget så här långt från fören, på andra bogen
LEG_LEAST_DEG = 35
LEG_S, LEG_MOST_S = 90, 150     # benet: tidigast klart, och längst
NEAR_NM = 2.9               # så nära: upp och titta (bilden tas några minuter senare, närmare två)
NEAR_SAID_NM = 3.3          # … och så nära säger starpom att det är nära nog, om lösningen är osäker eller bättre
NEAR_MOST_S = 40 * 60
COURSE_S, COURSE_DEG = 240, 20  # en ny kurs mot fartyget
LOST_S = 10 * 60
LOOKS_N, LOOK_S = 3, 75
UNSEEN_S = 45               # periskopet såg inget, men plottet har en lösning att rapportera: så länge efter titten går vi vidare
PHOTO_NM = {True: 3.3, False: 1.1}      # så nära duger kameran, i dag och natt (`officer.PHOTO_RANGES`)
AFTER_S = 45 * 60           # blev det bråttom efter rapporten väntar slutet så länge på lugnet
REPLY_S = 240               # svarar staben inte på så lång tid kommer svaret vid sambandstillfället
ALL_S = 100 * 60            # så länge pågår genomgången som mest
RESUME_S = 20 * 60          # ordern är så ny: ta upp genomgången, inget nytt fartyg
MASTS_S = 10 * 60           # masterna uppe längre än så: värt att säga
SLOW_MIN = 40
KEPT_S = 30 * 60            # ett tappat fartyg: så gammal lösning är ännu något för staben (`svaret.CONTACT_MAX_S`)
# larm som hör till uppdraget: telegrammet, kontakten vi väntar på, isen som driver in medan vi letar råk, och sjön på periskopdjup
NO_DANGER = ("radio.message", "sonar.new_contact", "nav.suggest.ice_closing", "ice.bump", "trim.heave",
             # … och grundet framför oss: navigatörens djup eller gir är svaret. Så länge det väntar tiger starpom (`_warned`)
             "nav.suggest.shoal", "nav.suggest.shoal_turn")
COLLISION = "sonar.collision_course"    # från fartyget vi går mot: ned under det, och sedan vidare
PASSES_S = 240              # … så länge väntar vi nere medan det går förbi
PLOT_WAIT_S = 150           # så länge väntar starpom på plottets första lösning innan han visar kontakten
ICE_IDLE_S = 30 * 60        # under isen: ingen på väg till råken på så lång tid
RETURN_S = 15               # kaptenen har tagit tillbaka befälet: så länge innan starpom påminner om uppdraget


@dataclass(frozen=True)
class FirstMission(Order):
    """Börja det första uppdraget, ta upp det igen, eller säg steget igen."""


@dataclass(frozen=True)
class FirstMissionEnd(Order):
    """Avsluta genomgången (uppdraget gäller)."""


_WORD = r"(?:det )?(?:första|forsta) (?:uppdraget|uppdrag)"


class FirstMissionOfficer(Station):
    role = Role.XO
    unasked = False             # staben ger uppdraget fast kaptenen inte svarat (FT3; på klassen: hav sparade före fältet)
    leg_before: Quality | None = None       # lösningen när vi girade in på benet, dålig också utan lösning (på klassen, som ovan)
    declined = False            # genomgången kommer inte igen av sig själv: kaptenen har sagt nej till den, inte bara till ett steg, eller den gav upp (på klassen, som ovan)
    COMMANDS = [
        CommandSpec(rf"{_WORD}", lambda m: FirstMission(), "första uppdraget (ett lugnt uppdrag, ett steg i taget)"),
        CommandSpec(rf"{_WORD} slut|(?:avsluta|avbryt) {_WORD}", lambda m: FirstMissionEnd()),
    ]

    def __init__(self, game):
        super().__init__(game)
        self.wanted = False                     # kaptenen vill ha uppdraget: `passage.py` ber staben om det
        self.step: int | None = None            # steget, None: ingen genomgång
        self.step_t = self.begun_t = 0
        self.ice = False                        # råken i stället för fartyget
        self.order: str | None = None           # det starpom föreslog senast i steget
        self.asked_t = -10**9
        self.part = ""                          # … och vad det gällde
        self.asked_n = 0                        # så många gånger
        self.skipped: tuple[str, ...] = ()      # det kaptenen sagt nej till i steget
        self.target: str | None = None
        self.wrong: tuple[str, ...] = ()        # kontakterna som staben sagt inte är fartyget
        self.leg_t: int | None = None           # sedan när vi ligger på det andra benet
        self.looks = 0
        self.sent_t: int | None = None          # rapporten är sänd: vi väntar på svaret
        self.reply_t: int | None = None         # stabens telegram efter den
        self.photo: Quality | None = None
        # det starpom minns till slutet
        self.fast = self.loud = False
        self.found = False                      # de kom efter rapporten
        self.leg_quality: Quality | None = None
        self.masts_s = 0
        self.clear_t: int | None = None         # fartyget var på väg rakt över oss: vi gick undan
        self.idle_t = 0                         # under isen: då vi senast var på väg mot råken
        self.solved = False                     # det korta slutordet är sagt, medan de jagade oss
        self.away = False                       # genomgången stannade när starpom fick befälet
        self.back_t: int | None = None          # … och då kaptenen kom tillbaka
        self.alarm_t = -10**9                   # senaste larmet som är en fara, eller när kriget eller avtalet kom

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(TelegramReceived, self._on_telegram)
        bus.subscribe(PhotoTaken, self._on_photo)
        bus.subscribe(ReportDelivered, self._on_report)

    def _on_telegram(self, e: TelegramReceived) -> None:
        if self.sent_t is not None and self.reply_t is None:
            self.reply_t = e.t

    def _on_report(self, e: ReportDelivered) -> None:
        if e.report.type == COLLISION and self.target is not None and e.report.data.get("designation") == self.target \
                and (self.step is not None or self.sent_t is not None):
            self.clear_t = e.t
        elif e.report.alarm and e.report.type not in NO_DANGER or e.report.type in TURNED:
            self.alarm_t = e.t

    def _on_photo(self, e: PhotoTaken) -> None:
        if self.step is not None and e.target == self.target:
            self.photo = max(e.quality, self.photo or e.quality)

    # --- läget ------------------------------------------------------------------
    @property
    def active(self) -> bool:
        return self.step is not None

    @property
    def steps(self) -> tuple[str, ...]:
        return ICE_STEPS if self.ice else STEPS

    def _nav(self) -> NavigationStation:
        return self.game.station(NavigationStation)

    def _trials(self) -> ManeuverTrialOfficer:
        return self.game.station(ManeuverTrialOfficer)

    def _ours(self) -> str | None:
        """Uppdraget i ordern som genomgången kan gälla."""
        return next((t for t in (FIRST, ICE) if t in self.game.knowledge.order_tasks), None)

    def overview_items(self) -> list:
        if self.step is None:
            return []
        return [Line("UPPDRAG", "Genomgång", f"{NAMES[self.steps[self.step]]}, {self.step + 1} av {len(self.steps)}", "info")]

    def concerns(self) -> list[Concern]:
        """En sak i taget: de andras råd om att veta mer och om rutinen väntar medan starpom går igenom uppdraget."""
        out = super().concerns()
        return out + [Concern(Level.MISSION, "first", self.begun_t, EVERYTHING)] if self.step is not None else out

    def to_report(self) -> tuple[str, Quality] | None:
        """Till radion, när ingen genomgång pågår: fartyget (beteckning, lösningens kvalitet) som staben väntar på."""
        k = self.game.knowledge
        if self.step is not None or self._sent():
            return None
        d = self._find()
        return (d, k.tracks[d].solution.quality) if d is not None and contacts_of(k, d) else None

    def _gone(self, tr) -> bool:
        """Hörs fartyget inte längre, och är lösningen för gammal för en rapport?"""
        return not tr.held and (tr.solution is None or self.now - tr.solution.t > KEPT_S)

    def _sent(self) -> bool:
        """Har vi sedan ordern sänt en rapport om ett fartyg (under isen: om isen)?"""
        from .radio import RadioStation
        since = self.game.knowledge.order_tasks_t if not self.ice or self.step is None else self.begun_t
        return any(r.t >= since and (r.ice if self.ice else r.contacts) for r in self.game.station(RadioStation).sent)

    def vetoes(self, order: str) -> bool:
        """En sak i taget: tuberna laddas efter genomgången. Och frågan om uppdraget ställs, och står, bara när `ja` också ger det."""
        if order == ORDER:
            k = self.game.knowledge
            return self.active or self.wanted or self._refusal() is not None or bool(k.order_tasks & TASKS) and self._ours() is None
        return self.step is not None and order.startswith("ladda ")

    # --- order ------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        if isinstance(order, DeclineSuggestion):
            sug = self.game.active_suggestion()
            if self.step is None:
                if sug is not None and sug[0] == ORDER and self._ours() is not None:
                    self.declined = True            # nej på påminnelsen (`_remind`)
            elif sug is not None and sug[0] == self.order:
                self.skipped = (*self.skipped, self.part)
                if self.steps[self.step] == "rapport" and self.part == "sänd":
                    self._stop("first.another_time")
        return False

    def _on_order_issued(self, e: OrderIssued) -> None:
        if self.step is not None and e.by == "captain" and e.order.WEAPON:
            self._stop("first.another_time")
        super()._on_order_issued(e)

    def on_order(self, order: Order) -> None:
        from .harbor_officer import Tour
        if isinstance(order, (Tour, ManeuverTrial)) and self.step is not None:       # en genomgång i taget
            self._stop("first.ended")
        if isinstance(order, FirstMissionEnd):
            if self.step is None and self.wanted and self.unasked:
                self.decline()
            elif self.step is None:
                self.say("first.none")
            else:
                self._stop("first.ended")
                self.declined = True
        elif isinstance(order, FirstMission):
            if self.step is not None:
                self.part, self.asked_t, self.skipped = "", -10**9, ()          # säg steget igen
            elif self.wanted:
                self.accept()
            elif why := self._refusal():
                self.say("first.refused", {"why": why})
            else:
                self.away, self.back_t, self.declined = False, None, False
                if self._trials().active:
                    self._trials()._stop("trial.ended")
                if self._resumes():
                    self._begin()
                else:
                    self.wanted = True
                    self.say("first.ack", kind="ack")

    def give_unasked(self) -> None:
        """Kaptenen har inte svarat på frågan (`HarborOfficer._no_answer`): staben ger uppdraget ändå."""
        self.wanted = self.unasked = True
        self.away, self.back_t, self.declined = False, None, False

    def accept(self) -> None:
        """Ja medan ordern är på väg, eller när uppdraget som staben gav oombedd just har kommit: då börjar vi genast."""
        came, self.unasked = self.unasked and self._ours() is not None, False
        if came:
            self._begin()
        else:
            self.say("first.ack", kind="ack")

    def decline(self) -> None:
        """Nej till uppdraget som staben gav oombedd, innan genomgången börjat: har ordern inte kommit blir det en vanlig uppgift."""
        self.wanted = self.unasked = False
        self.declined = True
        self.say("first.ended" if self._ours() is not None else "first.declined", kind="ack")

    def opening(self) -> bool:
        """Har starpom börjat men inte hunnit till det första rådet? Han har bett kaptenen svara: ett `ja` eller `nej` gäller också nu."""
        return self.step == 0 and self.part == ""

    def answer_opening(self, yes: bool) -> None:
        if yes:
            self.step_t = min(self.step_t, self.now - PAUSE_S)      # han har läst klart: det första rådet kommer strax
            self.say("first.go", kind="ack")
        else:
            self._stop("first.ended")
            self.declined = True

    def under_way(self) -> bool:
        """Är kaptenen mitt i det första uppdraget? Då frågar starpom inget annat (`HarborOfficer`). Också när genomgången stannat, för ett nej till ett steg,
        ett larm eller starpoms befäl, medan ordern är ny eller rapporten väntar på svar; inte när kaptenen sagt nej till själva genomgången (också på
        påminnelsen), eller när den gett upp (`first.lost`)."""
        if self.wanted or self.active or self.sent_t is not None:
            return True
        if self._ours() is None:
            return False
        if self._reported_s() < REPLY_S:            # också medan den sänds
            return True
        return not self.declined and (self.away or self.now - self.game.knowledge.order_tasks_t < RESUME_S)

    def _reported_s(self) -> int:
        """Så länge sedan vi började sända den senaste rapporten sedan ordern (0: vi sänder ännu)."""
        from .radio import RadioStation
        since, radio = self.game.knowledge.order_tasks_t, self.game.station(RadioStation)
        return 0 if radio.sending() else self.now - max((r.t for r in radio.sent if r.t >= since), default=-10**9)

    def _refusal(self) -> str | None:
        """Varför det inte går nu (nyckel i `WHY_PHRASES`)."""
        from .passage import PassageStation
        if self.own.sys.moored:
            return "quay"
        if why := self.game.station(PassageStation).first_refusal():
            return why
        if self.game.station(FirstOfficer).in_command:
            return "command"
        if self._warned() or self._trials().trouble(self.now - CALM_S, but=self._find() if self._ours() == FIRST else None,
                                                    alarm_t=self.alarm_t, sure=True):
            return "trouble"
        if self.own.surfaced:
            return "surface"
        return None

    def _warned(self) -> bool:
        """Väntar ett larm på kaptenens svar just nu?"""
        return self.game.active_suggestion() is not None and self.game.suggestion_alarm

    def offer(self) -> bool | None:
        """Kan starpom fråga kaptenen nu (`HarborOfficer`)? None: inte alls, frågan stryks (en annan order gäller redan, eller staben
        har inget lugnt uppdrag här nu: då får vi den vanliga ordern)."""
        from .passage import PassageStation
        if self.active or self.wanted or self.game.station(PassageStation).first_refusal() is not None \
                or self.game.knowledge.order_tasks & TASKS:
            return None
        if self._refusal() is not None:
            return False
        return self.game.station(PassageStation).first_ready() or None

    def _resumes(self) -> bool:
        """Gäller uppdraget redan, och är fartyget kvar? Då tar vi upp genomgången där vi är."""
        k, task = self.game.knowledge, self._ours()
        if task == ICE:
            return not self._nav().lead_late()
        return task == FIRST and not self._sent() and (self.now - k.order_tasks_t < RESUME_S or self._find() is not None)

    def _begin(self) -> None:
        self.wanted, self.ice = False, self._ours() == ICE
        self.step, self.step_t, self.begun_t = 0, self.now, self.now
        self.order, self.part, self.skipped, self.asked_t = None, "", (), -10**9
        self.target, self.wrong, self.leg_t, self.looks = None, (), None, 0
        self.sent_t = self.reply_t = self.photo = self.leg_quality = self.leg_before = None
        self.fast = self.loud = self.found = self.solved = self.away = False
        self.clear_t = self.back_t = None
        self.masts_s, self.idle_t = 0, self.now
        self.say("first.start", {"n": len(self.steps), "ice": self.ice, **({"unasked": True} if self.unasked else {})})
        self.unasked = False

    def _go(self, i: int) -> None:
        self.step, self.step_t = i, self.now
        self.order, self.part, self.skipped, self.asked_t = None, "", (), -10**9

    def _stop(self, type: str | None, data: dict | None = None) -> None:
        """Slut före slutet: en rad (None: tyst), och förslaget som stod gäller inte längre. Uppdraget gäller ännu."""
        sug = self.game.active_suggestion()
        if sug is not None and self.order is not None and sug[0] == self.order:
            self.game.suggestion = None
        self.step, self.order, self.sent_t = None, None, None
        self.declined = self.declined or type == "first.lost"       # inget mer kommer av sig självt: rundturen väntar inte
        if type is not None:
            self.say(type, data or {})

    def refused(self, why: str) -> None:
        """Staben kan inte ge uppdraget (`passage.py`)."""
        asked, self.wanted, self.unasked = not self.unasked, False, False
        if asked:                       # annars har kaptenen inte bett om något
            self.say("first.refused", {"why": why})

    # --- varje sekund -------------------------------------------------------------
    def update(self) -> None:
        if self.step is None and self.sent_t is not None:       # rapporten är sänd, men det blev bråttom: slutet när det är lugnt
            late = self.now - self.sent_t > AFTER_S
            if self.now % CHECK_S == 0 and not self._danger(self.now - (PAUSE_S if late else CALM_S)):
                self._answered()
            elif self.now % CHECK_S == 0 and not self.solved and not self._starpom_leads() and self._replied() is not None:
                self.solved = True                  # de jagar oss, kanske länge: att det är löst får han veta nu
                got = self._replied()
                self.say("first.solved", {"good": self._good(got), "reply": got, "hunted": self.game.knowledge.hunted(self.now)})
            elif late and self.now - self.sent_t > 2 * AFTER_S:
                self.sent_t = None
            return
        if self.step is None:
            if self.away:
                self._remind()
            if self.wanted and self._ours() is not None and START_S <= self.now - self.game.knowledge.order_tasks_t < 60:
                self._begin()
            return
        if self._danger(self.begun_t):
            if self._sent():                        # uppdraget är gjort: undan först, och slutet sedan
                self.sent_t, self.step, self.order, self.found = self.sent_t or self.now, None, None, True
            elif self._starpom_leads() and not self._trouble(self.begun_t):
                self._stop(None)                    # kaptenen är borta: påminn honom när han är tillbaka
                self.away, self.back_t = True, None
            else:
                self._stop("first.another_time")
            return
        self._remember()
        if self.now % CHECK_S:
            return
        if self.sent_t is not None:
            self._answered()
            return
        self._drop_pinger()
        if self._sent():
            self.sent_t = self.now
            if self.step < len(self.steps) - 1:
                self._go(len(self.steps) - 1)
            return
        if self._ours() is None or self.ice != (self._ours() == ICE):
            self._stop("first.another_time")        # staben har gett en annan order
        elif self.now - self.begun_t > ALL_S and not self.ice or self.ice and self._nav().lead_late():
            self._stop("first.lost")
        elif self.ice and self._idle():
            self._stop("first.another_time")        # kaptenen vill inte dit nu
        elif self.now - self.step_t >= PAUSE_S:
            name = self.steps[self.step]
            if self.step + 1 < len(self.steps) and self._done(name, self.now - self.step_t):
                self._go(self.step + 1)
            elif (what := self._next(name, self.now - self.step_t)) is not None:
                self._ask(*what)

    def _danger(self, since: int) -> bool:
        """Något som går före genomgången sedan `since`, eller starpom i befälet."""
        return self._trouble(since) or self._starpom_leads()

    def _trouble(self, since: int) -> bool:
        return self._trials().trouble(since, but=self.target, alarm_t=self.alarm_t, sure=True)

    def _starpom_leads(self) -> bool:
        return self.game.station(FirstOfficer).in_command

    def _idle(self) -> bool:
        """Under isen: ingen är på väg till råken, för att kaptenen sagt nej till den, eller sedan länge."""
        nav, name = self._nav(), self.steps[self.step]
        if isinstance(nav.steer, Lead) or nav.vak is not None or self.own.surfaced and name != "israpport":
            self.idle_t = self.now
            return False
        return self.now - self.idle_t >= ICE_IDLE_S or name == "väg" and "väg" in self.skipped and self.now - self.asked_t >= REMIND_S

    def _remind(self) -> None:
        """Kaptenen har varit borta (`starpom har befälet`, eller utloggad): är han tillbaka och uppdraget gäller säger starpom det, en gång."""
        if self._starpom_leads():
            self.back_t = None
            return
        if self.back_t is None:
            self.back_t = self.now
        if self._ours() is None or self._sent() or self.active or self.wanted:
            self.away, self.back_t = False, None
        elif self.now % CHECK_S == 0 and self.now - self.back_t >= RETURN_S and self.game.active_suggestion() is None and \
                self.suggest(f"first_still{self.back_t}", "first.still", order=ORDER, cooldown=0, level=Level.LESSON):
            self.away, self.back_t = False, None

    def _remember(self) -> None:
        s, name = self.own.state, self.steps[self.step]
        if name in ("kontakt", "ben") and s.speed > QUIET_OK_KN + 1:
            self.fast = True
        if s.speed > cavitation_speed(s.depth):
            self.loud = True
        if not self.ice and s.depth <= PERISCOPE_DEPTH + 1:
            self.masts_s += 1

    def _answered(self) -> None:
        """Rapporten är sänd: slutet när staben svarat, eller när det dröjer."""
        k = self.game.knowledge
        if not self.ice and FIRST in k.order_tasks and k.order_tasks_t > self.sent_t:       # fel fartyg: en gång till
            self.wrong = (*self.wrong, *(c.designation for c in contacts_of(k)))
            self.target, self.sent_t, self.reply_t, self.leg_t, self.photo = None, None, None, None, None
            self._go(1)
            return
        if (got := self._replied()) is not None:
            minutes = max(1, round((self.now - self.begun_t) / 60))
            better = self._better(minutes, got)
            self.step = self.sent_t = None
            self.say("first.done", {"good": self._good(got), **({"solved": True} if self.solved else {}), "better": better, "minutes": minutes, "reply": got, "ice": self.ice})

    def _replied(self) -> bool | None:
        """Har staben svarat på rapporten? None: inte än (eller den söker ett annat fartyg), och vi väntar."""
        k = self.game.knowledge
        if not self.ice and FIRST in k.order_tasks and k.order_tasks_t > self.sent_t:
            return None
        got = self.reply_t is not None and (self.ice or FIRST not in k.order_tasks)
        return got if got and self.now - self.reply_t >= PAUSE_S or self.now - self.sent_t >= REPLY_S else None

    def _good(self, replied: bool) -> str:
        if self.ice:
            return "is"
        if self.photo is not None and self.photo >= Quality.GOD:
            return "bild"
        if self.leg_t is not None and self.leg_quality is not None and self.leg_quality >= Quality.GOD:
            return "ben"
        if self.leg_t is not None and None not in (self.leg_quality, self.leg_before) and self.leg_quality > self.leg_before:
            return "ben_mer"             # god kräver tio minuters bäringar, och benet är högst två och en halv
        return "tyst" if not (self.fast or self.loud or self.found) else "rapport" if replied else "sänt"

    def _better(self, minutes: int, accepted: bool = False) -> str:
        if self.found:
            return "sändning"
        if self.loud:
            return "kavitation"
        if self.ice:
            return "själv"
        if self.clear_t is not None:
            return "undan"
        if self.fast:
            return "fart"
        if self.leg_t is None:
            return "ben"
        pic = self.game.knowledge.periscope
        dark = pic is not None and not pic.day
        if dark and (self.photo is None or self.photo < Quality.GOD):
            return "natt"
        if self.photo is not None and self.photo < Quality.GOD and not accepted:    # har staben godtagit rapporten räckte bilden: avståndet valde starpom
            return "bild"
        return "master" if self.masts_s > MASTS_S else "tid" if minutes > SLOW_MIN else "själv"

    def put_back(self, advice: dict) -> None:
        super().put_back(advice)
        if advice["key"].startswith("first_still"):         # påminnelsen nådde aldrig fram
            self.away = True

    # --- det vi vet om fartyget --------------------------------------------------------
    def _place_bearing(self) -> float | None:
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        return bearing_to(*self.game.own_position_estimate(), *wp.at(self.now)) if wp is not None else None

    def _find(self) -> str | None:
        """Kontakten som ligger åt det håll staben sagt: den vi följer redan, annars den som passar bäst. Utan genomgången glöms den
        som är borta sedan länge: ett annat spår åt samma håll kan vara den."""
        k, b = self.game.knowledge, self._place_bearing()
        tr = k.tracks.get(self.target) if self.target is not None else None
        if tr is not None and tr.sunk_t is None and not tr.warship and tr.last_ping_t() is None and (self.step is not None or not self._gone(tr)):
            return self.target
        best = None
        for tr in k.tracks.values():
            if b is None or not tr.held or tr.sunk or tr.warship or tr.designation in self.wrong or tr.last_bearing is None \
                    or tr.last_ping_t() is not None or tr.benign and "handelsfartyg" not in tr.classification or tr.friendly:
                continue
            off = abs(angle_diff(tr.last_bearing, b)) + (OLD_DEG if tr.first_t < k.order_tasks_t else 0.0)
            if off <= SECTOR_DEG and (best is None or off < best[0]):
                best = (off, tr.designation)
        return best[1] if best is not None else None

    def _drop_pinger(self) -> None:
        """Pingar fartyget vi valt är det inget handelsfartyg: då börjar vi om vid kontakten, och jagaren är en fara som alla andra (`_trouble`)."""
        tr = self.game.knowledge.tracks.get(self.target)
        if tr is None or tr.last_ping_t() is None or self._sent():
            return
        self.wrong = (*self.wrong, self.target)
        self.target = self.leg_t = self.photo = None
        self.looks = 0
        self._go(STEPS.index("kontakt"))

    def _ship(self) -> tuple[str, float, float, float, float] | None:
        """Fartyget nu, ur plottets lösning: (beteckning, x, y, kurs, fart)."""
        tr = self.game.knowledge.tracks.get(self.target)
        if tr is None or tr.solution is None:
            return None
        sol, dt = tr.solution, (self.now - tr.solution.t) / 3600.0
        return tr.designation, sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt, sol.course, sol.speed

    def _range(self) -> float | None:
        s = self._ship()
        return distance(*self.game.own_position_estimate(), s[1], s[2]) if s is not None else None

    def _quality(self) -> Quality | None:
        tr = self.game.knowledge.tracks.get(self.target)
        return tr.solution.quality if tr is not None and tr.solution is not None else None

    def _unsure(self) -> bool:
        """Vet plottet inte avståndet, eller är lösningen dålig? Då säger starpom det, och aldrig att vi är nära eller vet nog."""
        q = self._quality()
        return q is None or q < Quality.OSAKER

    def _silent_s(self) -> int:
        tr = self.game.knowledge.tracks.get(self.target)
        return self.now - tr.observations[-1].t if tr is not None and tr.observations else 0

    # --- stegen: är det klart? ------------------------------------------------------------
    def _done(self, name: str, t: int) -> bool:
        s, nav = self.own.state, self._nav()
        if name in ICE_STEPS:
            up = nav.vak is not None or nav._under_lead() or s.ordered_depth < 5
            on = self.part == "väg" and self.now - self.asked_t >= REMIND_S and isinstance(nav.steer, Lead)
            return {"väg": on or up, "råk": up, "upp": self.own.surfaced and bool(nav.lead_here())}[name]
        if name == "lyssna":
            return s.speed <= QUIET_OK_KN and self.game.station(SonarRoom).listening_depth() is None and abs(s.depth - s.ordered_depth) < 5 \
                and self.part == "fart" and self.now - self.asked_t >= PAUSE_S \
                or "fart" in self.skipped or t >= 240
        if name == "kontakt":
            self.target = self._find()
            tr = self.game.knowledge.tracks.get(self.target)
            asked = self.part == "fråga" and (self.now - self.asked_t >= 45 or "fråga" in self.skipped)
            return tr is not None and asked and self.now - max(tr.first_t, self.begun_t) >= FIRST_LEG_S
        if name == "ben":
            if self.leg_t is None:
                if self.part == "ben" and self.order is not None and \
                        abs(angle_diff(s.ordered_course, float(self.order.split()[1]))) < 10:
                    self.leg_t, self.leg_before = self.now, self._quality() or Quality.DALIG
                return "ben" in self.skipped or t >= LEG_MOST_S or self._range() is not None and self._range() <= NEAR_NM \
                    and self._quality() >= Quality.GOD
            leg, q = self.now - self.leg_t, self._quality()
            done = leg >= LEG_MOST_S or q is not None and leg >= LEG_S and (q >= Quality.GOD or leg >= 1.5 * LEG_S and q >= Quality.OSAKER)
            if done:
                self.leg_quality = q
            return done
        if name == "närma":
            r = self._range()
            return r is not None and r <= NEAR_NM or "kurs" in self.skipped or t >= NEAR_MOST_S
        if name == "bild":
            if self.photo is not None or "upp" in self.skipped or "titt" in self.skipped or "foto" in self.skipped:
                return True
            seen = self._seen()
            if seen is None and self.part == "titt" and self.now - self.asked_t >= UNSEEN_S and self._peeked() \
                    and contacts_of(self.game.knowledge, self.target):
                return True                     # mörkret, oftast: staben får det plottet vet
            return seen is not None and not self._camera(seen) or seen is None and self.looks >= LOOKS_N and self.now - self.asked_t >= LOOK_S
        return False

    def _seen(self) -> float | None:
        """Såg vi fartyget i periskopet sedan steget började? Avståndet utkiken bedömde."""
        pic = self.game.knowledge.periscope
        if pic is None or pic.t < self.step_t:
            return None
        return next((o.range_nm for o in pic.ships() if o.designation == self.target), None)

    def _peeked(self) -> bool:
        """Är titten som starpom senast föreslog gjord?"""
        pic = self.game.knowledge.periscope
        return pic is not None and pic.t >= self.asked_t

    def _looked(self) -> bool:
        """Såg vi fartyget den senaste titten, i det här steget eller det förra? Då är det bara plottet som inte är klart."""
        pic = self.game.knowledge.periscope
        return pic is not None and pic.t >= self.begun_t and any(o.designation == self.target for o in pic.ships())

    def _camera(self, r: float) -> bool:
        return r <= PHOTO_NM[self.game.knowledge.periscope.day]

    # --- … annars: vad starpom säger, och ordern ------------------------------------------------
    def _next(self, name: str, t: int) -> tuple[str, str | None, dict] | None:
        """(vad det gäller, ordern eller None: bara en mening, uppgifterna till texten)."""
        s, nav = self.own.state, self._nav()
        if name == "väg":
            quiet = self.part == "väg" and t >= REMIND_S and self.game.active_suggestion() is None and nav.steer is None
            return "väg", "sök råk" if quiet else None, {}
        if name in ICE_STEPS:
            return name, None, {}
        d = {"designation": self.target} if self.target is not None else {}
        if name == "lyssna":
            up = self.game.station(SonarRoom).listening_depth()
            deep = up or (self._listen_deeper() if s.ordered_depth < SHALLOW_M else None)
            slow = f"fart {QUIET_KN}" if s.ordered_speed > QUIET_OK_KN or s.ordered_speed < 1 else ""
            order = ", ".join(x for x in (slow, f"djup {deep}" if deep else "") if x)
            return "fart", order or None, {"layer": True} if up else {}
        if name == "kontakt":
            return self._contact(t, d)
        if self._silent_s() > LOST_S and (self._range() is None or self._range() > NEAR_NM or name == "bild" and self.looks >= LOOKS_N):
            self._stop("first.lost")
            return None
        if name == "ben":
            if self.leg_t is not None:
                return None
            c = self._leg_course()
            return ("ben", f"kurs {c:03d}", {**d, "course": c}) if c is not None else None
        if name == "närma":
            return self._closing(d)
        return self._masts(name, d)

    def _listen_deeper(self) -> int | None:
        """Djupet att lyssna på när vi ligger grunt, men aldrig ned under skiktet som vi nyss gick upp över."""
        layer = self.game.station(SonarRoom).layer_depth()
        deep = self.dive_depth(LISTEN_M if layer is None else min(LISTEN_M, round(layer - LISTEN_ABOVE_M)))
        return deep if deep is not None and deep >= SHALLOW_M else None

    def _contact(self, t: int, d: dict) -> tuple[str, str | None, dict] | None:
        k, b = self.game.knowledge, self._place_bearing()
        if self.target is not None:
            tr = k.tracks[self.target]
            if tr.solution is None and self.now - max(tr.first_t, self.step_t) < PLOT_WAIT_S:
                return None                     # `S-1` skulle bara ge "för få bäringar"
            few = tr.solution is None
            return "fråga", None if few else self.target, {**d, "bearing": tr.last_bearing, **({"few": True} if few else {})}
        if t >= GONE_S or b is None:
            self._stop("first.lost")
        elif t >= UNHEARD_S and self._nav().course_safe(c := round(b) % 360) and abs(angle_diff(c, self.own.state.ordered_course)) > COURSE_DEG:
            return "vänd", f"kurs {c:03d}", {"bearing": b}
        elif self.part == "":
            return "vänta", None, {"bearing": b}
        return None

    def _leg_course(self) -> int | None:
        """Kursen för nästa ben: fartyget på andra bogen, ännu närmare, och fritt på kortet."""
        b, now = self.game.knowledge.tracks[self.target].last_bearing, self.own.state.ordered_course
        ways = sorted((round(norm360(b + a)) % 360 for a in (LEG_DEG, -LEG_DEG)), key=lambda c: -abs(angle_diff(c, now)))
        return next((c for c in ways if abs(angle_diff(c, now)) >= LEG_LEAST_DEG and self._nav().course_safe(c)), None)

    def _closing(self, d: dict) -> tuple[str, str | None, dict] | None:
        from .officer import OfficerStation
        ship = self._ship()
        if ship is None:
            return None
        way = self.game.station(OfficerStation)._freight_way(ship, again=True)
        if way is None:
            if self.part != "kurs":             # det går ifrån oss: det vi vet får räcka
                self.skipped = (*self.skipped, "kurs")
            return None
        c, kn = way
        kn = max(QUIET_KN, min(kn, int(cavitation_speed(self.own.state.ordered_depth))))      # aldrig så fort att propellern hörs
        s = self.own.state
        if abs(angle_diff(c, s.ordered_course)) <= COURSE_DEG and s.ordered_speed >= kn - 1 or not self._nav().course_safe(c):
            return None
        turbine = "" if kn <= QUIET_OK_KN or self.own.sys.propulsion == "turbine" else "turbin, "
        return "kurs", f"kurs {c:03d}, {turbine}fart {kn}", {**d, "range": self._range(), "course": c, "speed": kn, **({"unsure": True} if self._unsure() else {})}

    def _masts(self, name: str, d: dict) -> tuple[str, str | None, dict] | None:
        """Bilden och rapporten: upp, titta, fotografera, sänd."""
        from .officer import OfficerStation
        from .periscope import PeriscopeWatch
        s, scope = self.own.state, self.game.station(PeriscopeWatch)
        if self.clear_t is not None and self.now - self.clear_t < PASSES_S:
            return "undan", None, d
        if s.ordered_depth > PERISCOPE_DEPTH:
            risk = self.game.mast_risk()
            if risk is not None and risk.why != "ship" and self.now - risk.t < SIGN_NEEDED_S:
                return None                     # någon pingade nyss: vi väntar på djupet
            slow = f"fart {QUIET_KN}, " if s.ordered_speed > QUIET_OK_KN else ""
            how = {"unsure": True} if self._unsure() else {"far": True} if self._range() > NEAR_SAID_NM else {}
            return "upp", f"{slow}periskopdjup", {**d, "send": name == "rapport", **how}
        if s.depth > PERISCOPE_DEPTH + 0.5 or scope.mode is not None or self.game.station(OfficerStation).photo_done_t is not None:
            return None
        if name == "bild" and (r := self._seen()) is not None:
            return "foto", "foto", {**d, "range": r}
        if name == "rapport" and contacts_of(self.game.knowledge, self.target):
            return "sänd", "sänd rapport", d
        if self.looks >= LOOKS_N + (name == "rapport"):
            if name == "rapport" and self.now - self.asked_t >= LOOK_S:
                self._stop("first.lost")        # vi vet inte var det är
            return None
        return "titt", f"periskop {self.target}", {**d, "again": self.looks > 0, **({"seen": True} if self.looks > 0 and self._looked() else {})}

    def _turns_followed(self, order: str) -> bool:
        """Vänder ordern ett råd som en annan station gav och kaptenen nyss följde? En påminnelse väntar då; ett nytt steg gör det inte. Bara den
        regeln: masternas väntan och kaptenens nej gäller inte genomgången, som då stannade på `väg` och `titt`."""
        g = self.game
        return steady(Level.LEARN, [g.registry.parse(p) for p in split_orders(order)], g.followed, g.concerns(), self.now, ("first.",)) is not None

    def _ask(self, part: str, order: str | None, data: dict) -> None:
        """Säg det, en gång, och igen när det dröjer eller ordern blivit en annan."""
        same = part == self.part
        wait = 0 if not same else LOOK_S if part == "titt" else COURSE_S if part == "kurs" else REMIND_S
        if same and self.asked_n >= ASKS_N and part != "titt":
            if part == "väg" and self.now - self.asked_t >= REMIND_S:
                self._stop("first.another_time")        # kaptenen vill något annat
            return
        if part in self.skipped or same and (order is None or part == "fråga" and self.game.last_command_t >= self.asked_t or self.now - self.asked_t < wait):
            return
        sug = self.game.active_suggestion()
        if sug is not None and sug[0] != self.order and self.now - sug[2] < OTHERS_S:
            return
        d = {"part": part, "n": self.step + 1, "of": len(self.steps), **data, **({"again": True} if same and part != "titt" else {})}
        if order is None or self.game.suggestion_redundant(order, self.now):
            if same:
                return
            self.say("first.step", {**d, "told": True})
        elif same and self._turns_followed(order) or \
                not self.suggest(f"first{self.begun_t}:{self.step}:{part}:{self.now}", "first.step", d, order=order, cooldown=0,
                              level=Level.LEARN, follows=ANY):
            return
        self.part, self.order, self.asked_t, self.asked_n = part, order, self.now, self.asked_n + 1 if same else 1
        self.looks += part == "titt"


# uppdragen staben redan gett: då erbjuder starpom inget första uppdrag
TASKS = frozenset({"rapport", "anfall", "foto", "inspelning", "överfart", "svansen", "jagad", "avledning"})

# --------------------------------------------------------------------------- fraser
NAMES = {"lyssna": "lyssna", "kontakt": "första kontakten", "ben": "ett ben till", "närma": "närma oss", "bild": "bilden",
         "rapport": "rapporten", "väg": "vägen dit", "råk": "leta råk", "upp": "upp genom isen", "israpport": "rapporten"}


def _about(d: dict) -> str:
    return d.get("designation") or "fartyget"


PART_PHRASES = {
    "fart": lambda d: "Först lyssnar vi. Ju saktare vi går, desto mindre brusar det i våra egna hydrofoner."
    + (" Och vi går upp en bit, över språngskiktet: det ligger som ett lock mellan oss och fartygen." if d.get("layer") else "")
    + (" Vi går redan sakta nog." if d.get("told") else ""),
    "vänta": lambda d: f"Sonar lyssnar åt {fmt_course(d['bearing'])}, dit staben pekade. Det kan ta några minuter.",
    "vänd": lambda d: f"Vi hör den inte än. Akterut är vi nästan döva, så vi vänder fören mot platsen, {fmt_course(d['bearing'])}.",
    "fråga": lambda d: f"Där är den: {_about(d)}, bäring {fmt_course(d['bearing'])}. Bäringen säger riktningen, inte avståndet. "
    + ("Plottet behöver höra den längre för att räkna ut det." if d.get("few") else f"Skriv {_about(d)} så säger plottet vad vi vet."),
    "undan": lambda d: f"{_about(d)} går rakt över oss. Först ned under kölen på den; vi fortsätter när den gått förbi.",
    "ben": lambda d: "Nu girar vi och lyssnar från ett nytt håll. När bäringen ändras kan plottet räkna ut avståndet.",
    "kurs": lambda d: f"Plottet gissar att {_about(d)} är cirka {nm(d['range'])} sjömil bort, men är inte säkert. Vi går dit det tror att vi möts." if d.get("unsure") else
    (f"{_about(d)} är cirka {nm(d['range'])} sjömil bort. " + (
        "Vi rättar kursen så att vi möts." if d.get("again") else "Nu vet vi nog för att gå och möta den. Vi siktar framför den, inte på den.")),
    "upp": lambda d: "Upp till periskopdjup igen: antennen måste över ytan för att staben ska höra oss." if d.get("send") else
    ("Plottet vet inte avståndet säkert än. Vi går upp och tittar i stället, för periskopet mäter det bättre." if d.get("unsure") else
     "Den är en bit bort än, men vi går upp och ser efter." if d.get("far") else "Nära nog. Vi går upp och tittar.")
    + " Däruppe kan andra se oss också, så vi stannar inte längre än vi måste.",
    "titt": lambda d: f"Vi såg den. En titt till mot {_about(d)}, så kan plottet räkna ut kursen." if d.get("seen") else
    f"Vi såg den inte. En titt till mot {_about(d)}." if d.get("again") else
    f"Periskopet upp mot {_about(d)}. En kort titt räcker, och den ger avståndet säkrare än sonar.",
    "foto": lambda d: "Vi behöver en bild till, av rätt fartyg och så tydlig det går." if d.get("again") else      # avståndet är från första titten
    f"Där är den, cirka {nm(d['range'])} sjömil bort. En bild visar vad det är.",
    "sänd": lambda d: "Nu vet vi det staben frågade om. Rapporten är kort, för sändaren går att pejla.",
    "väg": lambda d: "Platsen ligger under isen. Navigatören tar oss dit och letar efter en öppning; vi säger bara ja.",
    "råk": lambda d: "Isekolodet mäter isen rakt ovanför oss. En råk är en spricka med tunn is, och där kan vi gå upp.",
    "upp_is": lambda d: "Där är råken. Vi stannar helt under den och stiger rakt upp, sakta.",
    "israpport": lambda d: "Vi är uppe. Antennen är fri, så nu kan staben få veta hur isen är.",
}
GOOD_PHRASES = {
    "bild": "Det gick bra: bilden är tydlig, och staben kan se vad det var.",
    "ben": "Det gick bra: ni tog ett ben till, och därför visste vi var fartyget var innan vi gick upp.",
    "ben_mer": "Det gick bra: ni tog ett ben till, och sedan visste plottet mer om avståndet än förut.",
    "tyst": "Det gick bra: vi gick sakta hela vägen, och ingen verkar ha hört oss.",
    "rapport": "Det gick bra: staben fick svaret den ville ha.",
    "sänt": "Det gick bra: ni fann fartyget, och rapporten är på väg till staben.",
    "is": "Det gick bra: upp genom isen är det svåraste vi gör.",
}
BETTER_PHRASES = {
    "kavitation": "Till nästa gång: propellern kaviterade ett tag, och det hörs långt. Saktare, eller djupare.",
    "sändning": "Till nästa gång: gå ned och lämna platsen så snart staben svarat. De kan pejla sändaren, och då kommer de hit.",
    "undan": "Till nästa gång: håll en sjömil till fartyget, så går det förbi oss och inte över oss.",
    "fart": "Till nästa gång: gå saktare medan sonar lyssnar, fart 4 räcker.",
    "ben": "Till nästa gång: ta ett ben till innan vi går närmare, så vet plottet avståndet.",
    "bild": "Till nästa gång: två sjömil eller närmare ger en bättre bild.",
    "natt": "Till nästa gång: i mörkret syns bara lanternor, så då måste vi mycket nära för en bild.",
    "master": "Till nästa gång: gå ned så snart vi sett det vi ska, masterna syns.",
    "tid": "Till nästa gång: möt fartyget tidigare, så går det fortare.",
    "själv": "Till nästa gång: ge gärna orderna innan jag föreslår dem. Ni kan det här nu.",
}
WHY_PHRASES = {
    "quay": "vi ligger vid kajen. Det första uppdraget tar vi till sjöss",
    "mission": "det första uppdraget ger staben bara i världens hav",
    "order": "staben har redan gett oss en annan order, och den går före",
    "pair": "en annan båt räknar med oss i det uppdrag vi har. Vi tar det efteråt",
    "company": "vi seglar ihop med en annan båt, och staben ger oss uppdrag tillsammans. Det går före",
    "command": "jag har befälet. Ta tillbaka det först, med `jag har befälet`",
    "trouble": "inte nu, vi har annat att göra. Säg till igen när det är lugnt",
    "surface": "vi börjar i undervattensläge. Dyk först",
    "none": "staben har inget lugnt uppdrag här just nu. Vi tar den vanliga ordern så länge, och ni kan fråga igen senare",
}
PHRASES = {
    "first.offer": lambda d: ("Kapten, starpom. " if d.get("met") else f"Välkommen ombord på {d['boat']}, kapten. Jag är er starpom. ")
    + "Ska vi ta ett lugnt första uppdrag, ett steg i taget? "
    f"Det tar {'en timme eller mer, för vi ska gå under isen' if d.get('ice') else 'tio till femton minuter'}. "
    + ("Sedan visar jag er båten. " if d.get("tour") else "") + "Svara ja eller nej; `första uppdraget` startar det senare också.",
    "first.ack": lambda d: "Bra, kapten. Jag ber staben om det. Ordern kommer på radion.",
    "first.go": lambda d: "Bra, kapten. Första steget kommer strax.",
    "first.declined": lambda d: "Uppfattat, kapten. Då tar vi en vanlig order från staben i stället.",
    "first.start": lambda d: ("Kapten, staben har gett oss ett lugnt uppdrag. Jag går igenom det med er. " if d.get("unasked") else "Då börjar vi. ")
    + ("Staben vill veta hur isen är: vi ska dit, upp genom en råk, och rapportera." if d["ice"] else
       "Staben vill veta vad det är för ett fartyg: vi ska höra det, hitta det, se det och rapportera.")
    + f" {d['n']} steg. Jag säger varför och föreslår ordern: svara ja, eller skriv den själv."
    + (" Vi håller kurs och fart tills ni svarar. Vill ni vara ifred, skriv `första uppdraget slut`." if d.get("unasked") else ""),
    "first.step": lambda d: ("Jag säger det igen. " if d.get("again") and d["part"] not in ("kurs", "titt") else "")
    + PART_PHRASES["upp_is" if d["part"] == "upp" and d["of"] == len(ICE_STEPS) else d["part"]](d) + f" (Första uppdraget, {d['n']} av {d['of']}.)",
    "first.done": lambda d: f"Nu är det lugnt igen, kapten. {BETTER_PHRASES[d['better']]}" if d.get("solved") else ("" if d["reply"] else "Rapporten är sänd. Staben svarar vid nästa sambandstillfälle. ")
    + f"Det var ert första uppdrag, kapten. {GOOD_PHRASES[d['good']]} {BETTER_PHRASES[d['better']]}",
    "first.solved": lambda d: ("Uppdraget är löst, kapten. " if d["reply"] else "Rapporten är sänd, kapten; staben svarar senare. ") + f"{GOOD_PHRASES[d['good']]} "
    + ("De har nog pejlat sändaren, så nu ska vi bort härifrån. " if d["hunted"] else "") + "Resten tar vi när det är lugnt.",
    "first.still": lambda d: "Kapten, starpom. Det första uppdraget gäller ännu. Svara ja, eller skriv `första uppdraget`, så fortsätter vi.",
    "first.ended": lambda d: "Uppfattat, jag tiger. Uppdraget gäller ännu. Skriv `första uppdraget` så hjälper jag till igen.",
    "first.another_time": lambda d: "Vi tar genomgången en annan gång, kapten. Skriv `första uppdraget` när det är lugnt.",
    "first.lost": lambda d: "Den här gången kom vi inte ända fram, kapten. Det händer alla. Skriv `första uppdraget` så försöker vi igen.",
    "first.none": lambda d: "Kapten, ingen genomgång pågår. Skriv `första uppdraget` så börjar vi.",
    "first.refused": lambda d: f"Kapten, {WHY_PHRASES[d['why']]}.",
}
phrases.register(PHRASES)

RU_PARTS = {
    "fart": "Сначала слушаем. Нужен малый ход.", "vänta": "Акустик слушает.", "vänd": "Цели не слышно. Повернём на неё.",
    "undan": "Цель идёт прямо на нас. Уходим под неё.",
    "fråga": "Есть контакт. Пеленг известен, дистанция пока нет.", "ben": "Ложимся на новый курс, чтобы определить дистанцию.",
    "kurs": "Идём на сближение.", "upp": "Предлагаю всплыть под перископ.", "titt": "Предлагаю взгляд в перископ.",
    "foto": "Предлагаю сделать снимок.", "sänd": "Предлагаю передать донесение.", "väg": "Идём подо льдом к заданному месту.",
    "råk": "Ищем полынью.", "upp_is": "Полынья над нами. Всплываем.", "israpport": "Мы наверху. Можно передать донесение.",
}
RU_PHRASES = {
    "first.offer": lambda d: f"{R.CAPTAIN}, старпом. Есть спокойное первое задание. Разрешите начать?",
    "first.ack": lambda d: "Есть. Запрашиваю штаб.",
    "first.go": lambda d: "Есть. Начинаем.",
    "first.declined": lambda d: "Есть. Ждём обычного приказа.",
    "first.start": lambda d: "Начинаем первое задание.",
    "first.step": lambda d: RU_PARTS["upp_is" if d["part"] == "upp" and d["of"] == len(ICE_STEPS) else d["part"]],
    "first.done": lambda d: f"{R.CAPTAIN}, первое задание выполнено. Хорошая работа.",
    "first.solved": lambda d: f"{R.CAPTAIN}, задание выполнено. Остальное потом.",
    "first.still": lambda d: f"{R.CAPTAIN}, старпом. Первое задание остаётся в силе. Продолжим?",
    "first.ended": lambda d: "Есть. Задание остаётся в силе.",
    "first.another_time": lambda d: "Продолжим в другой раз, товарищ командир.",
    "first.lost": lambda d: f"{R.CAPTAIN}, на этот раз не получилось. Попробуем ещё раз.",
    "first.none": lambda d: f"{R.CAPTAIN}, сейчас первое задание не выполняется.",
    "first.refused": lambda d: f"{R.CAPTAIN}, сейчас первое задание начать нельзя.",
}
phrases.register_ru(RU_PHRASES)
