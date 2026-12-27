"""Starpom välkomnar kaptenen: genomgången, rundturen och (i verkstadens hamn, 7.6) kajen i Poljarnyj.

Starpom
- håller en **rundtur** (`rundtur`): centralen, sjökortet, sonar, ubåten, utsikten, hytten och loggboken, ett steg i taget.
  Till sjöss (H2) erbjuds den en gång, när kaptenen går in i ett hav och klienten säger att han inte erbjudits den
  (`welcome`), efter genomgången. Först frågar starpom om det första uppdraget (`first_mission.py`); rundturen kommer efter
  det, eller efter ett nej, och sist manöverprovet (`maneuver_trial.py`). Under isen kommer uppdraget sist. Till sjöss provar
  kaptenen bara frågor, inga order som rör båten, och rundturen slutar när något händer (`ManeuverTrialOfficer.trouble`). Stationerna presenterar sig, kaptenen provar en order per steg, och `vidare` (i klienten
  också Esc) går till nästa; `rundtur slut` avbryter. Vyn byts av starpoms rad: `StatusSnapshot.tour` säger vilken vy
  steget gäller, och klienten öppnar den. Rundturen är rapporter och förslag, ingen egen vy och inget eget läge;
- håller **genomgången** när båten börjar en patrull (`Boarded`), och en längre vid kajen (Operation Anadyr, de fyra
  Foxtrot-båtarna, det som är sant just då och ordern): ur ordern och kalendern (`crisis_story.py`);
- föreslår vid kajen att vi lägger ut (`farleden, fart 8`).

Medan vi ligger förtöjda verkställs inget som kräver vatten under kölen: ett djup förbereds bara, och kurser och vapen får
svaret att vi ligger vid kajen (`intercept`). De andra stationerna föreslår då inget (`vetoes`). Fart framåt lossar trossarna.
Stationen gör ingenting i scenarierna av sig själv.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import Level
from .. import phrases
from .. import russian as R
from ..broadcasts import day_now, day_words, first_day
from ..crew import Role
from ..crisis_story import FACTS, FOXTROTS, facts_for
from ..epok import PEACE
from ..events import Boarded, OrderIssued
from ..orders import AcceptSuggestion, CommandSpec, DeclineSuggestion, Order, Quit, Unknown
from ..overfart import AREA_NAMES, PASS_AREAS
from ..russian import ru
from .base import Station
from .engineering import EmergencyBlow
from .first_mission import ORDER as FIRST
from .first_mission import FirstMission, FirstMissionOfficer
from .maneuver_trial import CALM_S, ManeuverTrial, ManeuverTrialOfficer
from .maneuver_trial import ORDER as TRIAL
from .navigation import AttackApproach, GoToOpening, GoToStation, GoToWait, NavigationStation, SetCourse, SetDepth, \
    SetSpeed, SettleOnBottom, SteerTo
from .navigation.common import FollowContact
from .passage import PassageStation
from .sonar_room import ActivePing
from .starpom import FirstOfficer
from .torpedo_room import LaunchDecoy
from .trim import Hover

OFFER_S = 5                 # så långt efter att kaptenen kommit ombord hålls genomgången
OFFER_SEA_S = 20            # … och så långt efter ställs den första frågan till sjöss (H2): före sonars samlade pingrapport (P1)
TRIAL_OFFER_S = 15          # efter rundturen, provet eller ett nej: så länge innan starpom ställer nästa fråga
AFTER_FIRST_S = 60          # … och efter det första uppdragets slutord
OFFER_WAIT_S = 180          # obesvarat erbjudande: genomgången hålls ändå
INTRO_S = 4                 # mellan stationerna som presenterar sig
TRY_WAIT_S = 120            # kaptenen har inte provat ordern: `vidare` föreslås ändå
DEPART_S = 25               # efter genomgången: så länge innan utläggningen föreslås
DEPART_EVERY_S = 900
OFFER_STANDS_S = 300        # ett erbjudande till sjöss utan svar: så länge innan nästa (så länge står ett förslag, `game.SUGGESTION_TTL`)
OFFER_SEEN_S = 60           # så länge ska frågan ha stått för att räknas som ställd
OFFER_COMES_S = 90          # … eller senare, när det väntat bakom ett larm (`Game.held`)
UNANSWERED_S = 60           # det första uppdraget: har frågan stått så länge (verklig tid) utan ett ord från kaptenen ger staben uppdraget ändå (FT3)
UNANSWERED_CHECK_S = 5      # … och kan staben inte just då, så ofta hör starpom efter igen
ARRIVES_S = 8               # förslaget levereras några sekunder efter att det gjordes
TOUR_WAITS_S = 15 * 60      # så länge har rundturen väntat på att örlogsfartyget inte hörs innan manöverprovet frågas före den
OFFERS_N = 6                # så många frågor ställs som mest, omtagningarna medräknade
TOUR = "rundtur"
OFFERS = (FIRST, TOUR, TRIAL)      # det starpom erbjuder en gång var till sjöss, i ordning; klienten minns vad som erbjudits
OFFERS_ICE = (TOUR, TRIAL, FIRST)  # … under isen: där tar uppdraget en timme eller mer
GUESS_S = 10                # "Menade ni …?" får komma så här länge efter en order ingen förstod
DEPART_ORDER = "farleden, fart 8"
DEPART_SPEED = "fart 8"     # farleden är beordrad men farten inte: trossarna sitter kvar
AT_QUAY: tuple[type[Order], ...] = (SetCourse, SteerTo, AttackApproach, FollowContact, GoToOpening, GoToStation, GoToWait,
                                    SettleOnBottom, Hover, EmergencyBlow, ActivePing, LaunchDecoy)


@dataclass(frozen=True)
class Tour(Order):
    """Starpom visar båten."""


@dataclass(frozen=True)
class TourNext(Order):
    """Nästa steg i rundturen."""


@dataclass(frozen=True)
class TourEnd(Order):
    """Avbryt rundturen."""


@dataclass(frozen=True)
class Stop:
    """Ett steg i rundturen: vyn (namnet i `ui/views.py`), vilka som presenterar sig, ordern kaptenen provar, och så länge
    svaret på den tar innan starpom föreslår nästa steg."""
    view: str
    crew: tuple[Role, ...]
    order: str
    answer_s: int = 15
    at_sea: str | None = ""     # till sjöss (H2): en fråga som inte rör båten, i stället för ordern (None: inget att prova)


# centralen är översikten i klienten; ordningen är Tab-ordningen, sedan hytten och loggboken
STOPS = (
    Stop("översikt", (Role.OFFICER, Role.ENGINEER), "maskin"),
    Stop("sjökort", (Role.NAVIGATOR,), "fix", answer_s=60, at_sea="position"),
    Stop("sonar", (Role.SONAR, Role.PLOT), "plott"),
    Stop("ubåt", (Role.TRIM, Role.TORPEDO), "djup 30", at_sea="trim"),
    Stop("utsikt", (Role.OFFICER,), "periskop", answer_s=40, at_sea=None),
    Stop("hytt", (Role.XO,), "lägesrapport"),
    Stop("logg", (Role.RADIO,), "radio"),
)
OWN_ORDERS = frozenset({"rundtur", "vidare", DEPART_ORDER, DEPART_SPEED, *(s.order for s in STOPS)})


class HarborOfficer(Station):
    role = Role.XO
    COMMANDS = [
        CommandSpec(r"(?:rundtur|rundturen)", lambda m: Tour(), "rundtur (båten och besättningen)"),
        CommandSpec(r"vidare", lambda m: TourNext()),
        CommandSpec(r"(?:rundtur|rundturen) slut|(?:avsluta|avbryt) (?:rundtur|rundturen)", lambda m: TourEnd()),
    ]

    offers: tuple[str, ...] = ()            # kvar att erbjuda till sjöss (H2; på klassen: hav sparade före fältet)
    offer_t = 0                             # tidigast då
    offered: tuple[str, int] | None = None  # det senaste erbjudandet, medan det väntar på svar
    offer_n = 0                             # så många gånger har något erbjudits
    stood = 0                               # frågan om det första uppdraget: så länge har kaptenen tigit, i sextiondels verkliga sekunder (TK1)
    tour_waits_t: int | None = None         # sedan när rundturen väntar på att örlogsfartyget inte hörs (`_warship_heard`)

    def __init__(self, game):
        super().__init__(game)
        sc = getattr(game, "scenario", None)
        self.order_day = first_day(sc) if sc and sc.secret_order else None
        self.stop: int | None = None            # steget i rundturen, None: ingen rundtur
        self.stop_t = 0
        self.answered_t: int | None = None      # kaptenen provade stegets order, eller sa nej
        self.offered_t: int | None = None       # rundturen erbjuden
        self.toured = False                     # gjord, avbruten eller avböjd
        self.briefed_t: int | None = None       # genomgången hållen
        self._patrol_t: int | None = None       # en ny patrull började (`Boarded`)
        self._unknown_t = -10**9

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(Boarded, self._on_boarded)

    def _on_boarded(self, e: Boarded) -> None:
        self.offers, self.offered = (), None        # en ny kaptens båt: det den förra hade kvar att svara på gäller inte honom
        th = self.game.scenario.theatre
        if not self.own.sys.moored and th is not None and th.adef.key not in PASS_AREAS:    # i ett pass: `passage.pass_in`
            self._patrol_t = e.t

    def welcome(self, what: list[str]) -> None:
        """Kaptenen är inne till sjöss, och klienten säger att han inte erbjudits det här (`Room.offer`)."""
        if not self.own.sys.moored:
            order = OFFERS_ICE if self.game.station(PassageStation).first_ice() else OFFERS
            # frågan om det första uppdraget drogs tillbaka medan han var borta (`put_back`): klienten har visat den, men han har inte svarat
            again = order is OFFERS and FIRST in self.offers
            self.offers, self.offer_t = tuple(o for o in order if o in what or o == FIRST and again), self.now + OFFER_SEA_S
            if self.offered is None:            # laddar han om sidan medan frågan står går minuten vidare
                self.stood = 0

    def _try(self) -> str | None:
        """Ordern kaptenen provar i det här steget."""
        stop = STOPS[self.stop]
        return stop.order if self.own.sys.moored or stop.at_sea == "" else stop.at_sea

    def _on_order_issued(self, e: OrderIssued) -> None:
        if isinstance(e.order, Unknown):
            self._unknown_t = e.t
        elif self.stop is not None and self.answered_t is None and e.by == "captain" and \
                (text := self._try()) is not None and e.order == self.game.registry.parse(text):
            self.answered_t = e.t
        super()._on_order_issued(e)

    # --- läget ------------------------------------------------------------------
    def status_fields(self) -> dict:
        return {"tour": STOPS[self.stop].view if self.stop is not None else None}

    def _starpom_leads(self) -> bool:
        return self.game.station(FirstOfficer).in_command

    # --- order ------------------------------------------------------------------
    def intercept(self, order: Order) -> bool:
        if isinstance(order, (AcceptSuggestion, DeclineSuggestion)) and self._late_answer(isinstance(order, AcceptSuggestion)):
            return True
        if isinstance(order, DeclineSuggestion):
            self._declined()
            return False
        if not self.own.sys.moored:
            return False
        if isinstance(order, SetDepth) and order.depth > 0:
            self.game.say(Role.TRIM, "harbor.prepared", {"depth": round(order.depth)}, kind="ack")
        elif isinstance(order, AT_QUAY) or order.WEAPON or isinstance(order, SetSpeed) and order.astern:
            self.game.say(Role.OFFICER, "harbor.at_quay", {})
        else:
            return False
        if self.stop is not None and order == self.game.registry.parse(STOPS[self.stop].order):
            self.answered_t = self.now
        return True

    def _late_answer(self, yes: bool) -> bool:
        """Kaptenen svarade just när frågan togs bort (`_no_answer`): svaret gäller ändå. Sant om det är besvarat här."""
        xo = self.game.station(FirstMissionOfficer)
        opening = xo.opening()                  # … eller när starpom just börjat och bett om svar
        if not (opening or xo.unasked and xo.wanted) or self.game.active_suggestion() is not None or self.game.active_question() is not None:
            return False
        if opening:
            xo.answer_opening(yes)
        elif yes:
            xo.accept()
        else:
            xo.decline()
        if not yes:
            self.offer_t = self.now + TRIAL_OFFER_S
        return True

    def _declined(self) -> None:
        """`nej`: på erbjudandet går vi direkt till genomgången, på en order i rundturen till nästa steg."""
        sug = self.game.active_suggestion()
        if sug is None:
            return
        if sug[0] in OFFERS:                    # tillfrågad: inte igen, också om frågan var på väg att göras om
            self.offers, self.offered = tuple(o for o in self.offers if o != sug[0]), None
        if sug[0] in OFFERS:
            self.toured = self.toured or sug[0] == TOUR
            self.offer_t = self.now + TRIAL_OFFER_S
        elif self.stop is not None and sug[0] == self._try():
            self.answered_t = self.now - STOPS[self.stop].answer_s

    def on_order(self, order: Order) -> None:
        match order:
            case ManeuverTrial():                       # ja på frågan, eller ordet självt: fråga inte igen
                self.offers, self.offered = tuple(o for o in self.offers if o != TRIAL), None
                if self.stop is not None and (self._trials().active or self._trials().ready()):
                    self._drop_step()                   # en sak i taget: provet i stället för rundturen
                    self._end("tour.ended")
            case FirstMission():
                self.offers, self.offered = tuple(o for o in self.offers if o != FIRST), None
                if self.stop is not None and (self.game.station(FirstMissionOfficer).wanted or self.game.station(FirstMissionOfficer).active):
                    self._drop_step()
                    self._end("tour.ended")
            case Tour():
                if self.stop is None and self._trials().active:
                    self.say("tour.not_now", {"trial": True})
                elif self.stop is None and not self.own.sys.moored and self._trials().trouble(self.now - CALM_S):
                    self.say("tour.not_now")
                elif self.stop is None:
                    self.toured = False
                    self.offers, self.offered = tuple(o for o in self.offers if o != TOUR), None
                    self._go(0)
                else:
                    self._go(self.stop)                 # säg steget igen
            case TourNext():
                if self.stop is None:
                    self.say("tour.none")
                elif self.stop + 1 < len(STOPS):
                    self._go(self.stop + 1)
                else:
                    self._end("tour.done")
            case TourEnd():
                if self.stop is None:
                    self.say("tour.none")
                else:
                    self._end("tour.ended")

    def _go(self, i: int) -> None:
        """Till steg i: starpom säger vart, och stationerna där presenterar sig, en i taget."""
        self.stop, self.stop_t, self.answered_t = i, self.now, None
        stop = STOPS[i]
        sea = {} if self.own.sys.moored else {"sea": "is" if self._trials().ice_above() else "hav"}
        self.say("tour.stop", {"view": stop.view, "n": i + 1, "of": len(STOPS)}, extra_delay=-1)
        for k, role in enumerate(stop.crew, start=1):
            self.game.say(role, "tour.crew", {"role": role.value, "view": stop.view,
                                              "name": self.game.crew[role].name, **sea}, extra_delay=INTRO_S * k)

    def _drop_step(self) -> None:
        """Rundturens förslag, om det är det som står, gäller inte längre."""
        sug = self.game.active_suggestion()
        if sug is not None and sug[0] in ("vidare", self._try()):
            self.game.suggestion = None

    def _end(self, type: str) -> None:
        self.stop, self.answered_t, self.toured = None, None, True
        self.offer_t = self.now + TRIAL_OFFER_S
        self.say(type, {} if self.own.sys.moored else {"sea": True})

    # --- förslagen vid kajen ------------------------------------------------------
    def vetoes(self, order: str) -> bool:
        """Förtöjda: bara starpoms egna förslag. "Menade ni …?" och frågan om att avbryta får komma."""
        if not self.own.sys.moored or order in OWN_ORDERS:
            return False
        return self.now - self._unknown_t > GUESS_S and not isinstance(self.game.registry.parse(order), Quit)

    def update(self) -> None:
        if self._patrol_t is not None and self.now >= self._patrol_t + OFFER_S:
            self._patrol_t = None
            self.say("brief.patrol", self._story())
        sys = self.own.sys
        if not sys.moored:
            self._at_sea()
            return
        if self.own.state.ordered_speed > 0:
            sys.moored = False
            if self.stop is not None:
                self.stop, self.toured = None, True
            self.game.say(Role.OFFICER, "harbor.cast_off", {})
            return
        if self._starpom_leads():
            return
        if self.stop is not None:
            self._tour_step()
            return
        if self.game.station(NavigationStation).goal == "fairway":
            self.suggest("depart_speed", "harbor.suggest.speed", order=DEPART_SPEED, cooldown=DEPART_EVERY_S,
                         level=Level.MISSION)
            return
        if self.offered_t is None:
            self.offered_t = self.now
            self.suggest("tour_offer", "tour.offer", {"boat": self.game.scenario.boat_name}, order="rundtur",
                         cooldown=3600, level=Level.LESSON)
            return
        if self.briefed_t is None and (self.toured or self.now - self.offered_t >= OFFER_WAIT_S):
            self.briefed_t = self.now
            self.say("brief.quay", self._story(), extra_delay=3)
        if self.briefed_t is not None and self.now - self.briefed_t >= DEPART_S:
            self.suggest("depart", "harbor.suggest.depart", order=DEPART_ORDER, cooldown=DEPART_EVERY_S,
                         level=Level.MISSION)

    def _trials(self) -> ManeuverTrialOfficer:
        return self.game.station(ManeuverTrialOfficer)

    def _at_sea(self) -> None:
        """Till sjöss (H2): rundturen steg för steg, avbruten när något händer, och det starpom har kvar att erbjuda: en
        gång var, i tur och ordning, bara när det är lugnt och ingenting annat väntar på kaptenens svar."""
        if self.stop is None and not self.offers and self.offered is None:
            return
        trials, xo = self._trials(), self.game.station(FirstMissionOfficer)
        self._silence()
        self._answered()
        self._no_answer()
        if xo.under_way():
            self.offer_t = max(self.offer_t, self.now + AFTER_FIRST_S)      # ingen annan fråga mitt i det första uppdraget
        if self.stop is not None:
            if trials.trouble(self.stop_t) or self._starpom_leads():
                self._drop_step()
                self._end("tour.interrupted")
            else:
                self._tour_step()
            return
        if trials.active:
            self.offer_t = self.now + TRIAL_OFFER_S         # nästa fråga strax efter provet
        if not self.offers or self.now < self.offer_t or trials.active or self._starpom_leads() or self.game.active_suggestion() is not None:
            return
        what = self.offers[0]
        if what == TOUR and self._warship_heard():
            self.tour_waits_t = self.now if self.tour_waits_t is None else self.tour_waits_t
            if TRIAL not in self.offers or self.now - self.tour_waits_t < TOUR_WAITS_S:
                return
            what = TRIAL                        # rundturen väntar ännu, manöverprovet gör det inte
        # det första uppdraget räknar själv larmen: ett besvarat grundråd är ingen fara för det
        if trials.trouble(self.now - CALM_S, alarm_t=xo.alarm_t if what == FIRST else None):
            return
        if what == TRIAL and not trials.ready():
            return
        if what == FIRST and not (may := xo.offer()):
            if may is None:
                self.offers = self.offers[1:]       # staben har redan gett oss en annan order, eller har inget lugnt uppdrag här nu
            elif self.own.surfaced:
                self.offers = (*self.offers[1:], FIRST)     # uppdraget börjar i undervattensläge: de andra frågorna väntar inte på det
            return
        offer = {TOUR: "tour.offer", TRIAL: "trial.offer", FIRST: "first.offer"}[what]
        more = {"met": True} if self.offer_n else {}            # han har redan presenterat sig
        if what == FIRST:
            more |= {"ice": True} if self.game.station(PassageStation).first_ice() else {}
            more |= {"tour": True} if TOUR in self.offers else {}
        if self.suggest(f"offer{self.offer_n}", offer, {"boat": self.game.scenario.boat_name, "sea": True, **more}, order=what, cooldown=3600,
                        level=Level.LESSON):
            self.offers, self.offered, self.offer_n = tuple(o for o in self.offers if o != what), (what, self.now), self.offer_n + 1
            # en sak i taget: obesvarad står frågan kvar så länge förslaget gör det
            self.offer_t = self.now + OFFER_STANDS_S

    def _warship_heard(self) -> bool:
        """Hör sonar ett klassat örlogsfartyg just nu? Då avbryts rundturen oftast av ett larm, och den erbjuds bara en gång. Väntar stabens första
        uppgift på att kaptenen fått båten visad frågar vi ändå."""
        return self.game.station(PassageStation).orders_t is None and \
            self._trials().warship_heard()

    def showing(self) -> bool:
        """Har starpom något kvar att erbjuda den nya kaptenen, eller visar han båten just nu? Stabens första uppgift väntar."""
        return bool(self.offers) or self.offered is not None or self.stop is not None or self._trials().active

    def _silence(self) -> None:
        """Hur länge frågan om det första uppdraget har stått medan kaptenen tiger, i verklig tid: varje sekund räknas i den takt den gick (en sextiondel
        är delbar med alla takter). Ett ord börjar om från noll, en ändrad takt gör det inte (TK1)."""
        sug = self.game.active_suggestion()
        if self.game.last_word_t >= self.now - 1:
            self.stood = 0
        elif self.offered is not None and self.offered[0] == FIRST and sug is not None and sug[0] == FIRST:
            self.stood += 60 // self.game.time_scale
            # i `tid 10` går frågan ut efter en halv minut: den står kvar tills minuten är slut, så att ett svar alltid gäller den
            if self.now - sug[2] >= OFFER_STANDS_S and self.stood < 60 * UNANSWERED_S and self.game.last_word_t < self.offered[1] and \
                    not self.game.station(PassageStation).first_ice() and self.game.station(FirstMissionOfficer).offer():
                self.game.suggestion = (*sug[:2], self.now)

    def _answered(self) -> None:
        """Frågan är besvarad, eller har stått länge nog; gick ett annat förslag före den nyss kommer den en gång till."""
        if self.offered is None:
            return
        (what, t), sug = self.offered, self.game.active_suggestion()
        if sug is not None and sug[0] == what or self.now - t < ARRIVES_S:
            return                  # så länge `ja` svarar på frågan väntar stabens första uppgift
        if self.game.suggested_at.get(what, -1) < t and self.now - t < OFFER_COMES_S:
            return                  # inte levererad än: ett larm går före
        self.offered = None
        # den tysta kaptenen ska få det första uppdraget: frågan om det hinner aldrig ha stått länge nog (`_no_answer`; i `tid 5` tar det 300 s)
        first = what == FIRST and not self.game.station(PassageStation).first_ice()
        soon = self.now - t < OFFER_SEEN_S or first
        # bara för den frågan är en ändrad takt inget ord (TK1)
        if not soon or self.offer_n >= OFFERS_N or (self.game.last_word_t if first else self.game.last_command_t) >= t:
            return
        if sug is not None and sug[0] != what:
            self.stood = 0                      # … och minuten börjar om med den nya frågan
            self._again(what, OFFER_SEEN_S)

    def _again(self, what: str, wait: int) -> None:
        """Frågan ställs en gång till, på sin plats: ett manöverprov som gick före rundturen (`_warship_heard`) håller aldrig inne den."""
        i = int(what == TRIAL and self.offers[:1] == (TOUR,))
        self.offers, self.offer_t = (*self.offers[:i], what, *self.offers[i:]), self.now + wait

    def _no_answer(self) -> None:
        """Frågan om det första uppdraget har stått en minut och kaptenen har inte sagt något, annat än om takten (FT3, TK1): staben ger det lugna uppdraget i
        stället för den vanliga första uppgiften. Bara ordern: kurs, fart och djup ändras inte utan kaptenens ja. Under isen tar det en timme: där väntar vi."""
        sug = self.game.active_suggestion()
        if self.offered is None or self.offered[0] != FIRST or sug is None or sug[0] != FIRST or self.game.last_word_t >= self.offered[1]:
            return
        # en minut på kaptenens klocka, också när han ändrar takten medan frågan står (`_silence`)
        if self.stood < 60 * UNANSWERED_S or (self.now - sug[2]) % UNANSWERED_CHECK_S or self.game.station(PassageStation).first_ice():
            return
        xo = self.game.station(FirstMissionOfficer)
        if xo.offer():
            self.offered = self.game.suggestion = None          # tyst: telegrammet och starpoms första mening säger det
            self.offer_t = self.now + AFTER_FIRST_S
            xo.give_unasked()

    def put_back(self, advice: dict) -> None:
        """Frågan nådde aldrig kaptenen, eller drogs tillbaka innan han svarat (läget ändrades): den ställs igen när det går."""
        super().put_back(advice)
        if self.offered is not None and advice["key"].startswith("offer") and self.offer_n < OFFERS_N:
            what, self.offered, self.stood = self.offered[0], None, 0
            self._again(what, TRIAL_OFFER_S)

    def _tour_step(self) -> None:
        stop, key = STOPS[self.stop], f"tour{self.stop}:{self.stop_t}"
        said = self.stop_t + INTRO_S * (len(stop.crew) + 1)
        if self.now < said:
            return
        if self.answered_t is None and self._try() is None:
            self.answered_t = self.now
        if self.answered_t is None and self.now < said + TRY_WAIT_S:
            self.suggest(f"{key}:try", "tour.try", {"view": stop.view, "try": self._try()}, order=self._try(),
                         cooldown=3600, level=Level.LESSON)
            return
        if self.answered_t is None or self.now >= self.answered_t + stop.answer_s:
            nxt = STOPS[self.stop + 1].view if self.stop + 1 < len(STOPS) else None
            self.suggest(f"{key}:next", "tour.next", {"next": nxt}, order="vidare", cooldown=600, level=Level.LESSON)

    # --- genomgången -------------------------------------------------------------
    def _story(self) -> dict:
        sc = self.game.scenario
        day = day_now(self.order_day, self.game.start_clock, self.now)
        k = self.game.knowledge
        onward = "hem" if self.game.recalled() else k.transfer      # ordern gällde redan när vi gick in (V2)
        waiting = not onward and any(st.orders_waiting() for st in self.game.stations if isinstance(st, PassageStation))
        return {**({"onward": onward} if onward else {}), **({"orders": True} if waiting else {}), "boat": sc.boat_name, "day": day, "facts": facts_for(min(day, 21) if k.fleet.phase == PEACE else day), "area": sc.area_name, "at_war": sc.at_war,
                "no_nuclear": sc.nuclear_order == "forbidden",
                "exercise": "övning" in self.game.knowledge.order_tasks}


# --------------------------------------------------------------------------- fraser
VIEW_WORDS = {"översikt": "centralen", "sjökort": "sjökortet", "sonar": "sonar", "ubåt": "ubåten", "utsikt": "utsikten",
              "hytt": "hytten", "logg": "loggboken"}
VIEW_RU = {"översikt": "центральный пост", "sjökort": "штурманская карта", "sonar": "акустика",
           "ubåt": "корабль и его системы", "utsikt": "мостик и перископ", "hytt": "каюта командира",
           "logg": "вахтенный журнал"}
STOP_TEXT = {
    "översikt": "Här är centralen. Överst instrumenten, i mitten kontakterna och läget, underst loggen med allt vi säger. "
                "Tab går till nästa panel.",
    "sjökort": "Sjökortet. Vår plats är besticket, det navigatören räknat fram; ringen omkring är hur osäker den är.",
    "sonar": "Sonar. Vattenfallet visar bäringarna vi hör över tiden.",
    "ubåt": "Ubåten: tankarna, tuberna, avdelningarna och djupprofilen.",
    "utsikt": "Utsikten: bryggan när vi är uppe, periskopbilden när vi är nere.",
    "hytt": "Er hytt. Säg `starpom har befälet` när ni vill vila; jag ringer om något händer. `jag har befälet` tar er tillbaka.",
    "logg": "Loggboken: allt som sagts och varje telegram. PageUp och PageDown bläddrar.",
}
CREW_TEXT = {
    ("officer", "översikt"): "Vakthavande {name}. Jag håller ihop vakten och säger till om fara. `läget` ger er allt i korthet.",
    ("engineer", "översikt"): "Maskin, {name}. Reaktorn, turbinen och den tysta smygmotorn är mina. `maskin` ger er maskinläget.",
    ("navigator", "sjökort"): "Navigatören, {name}. Jag styr efter `kurs`, `fart` och `djup` och räknar vår plats. "
                              "`fix` rättar den mot landmärkena.",
    ("sonar", "sonar"): "Sonar, {name}. Jag hör dem innan vi ser dem, men bara bäringen. Tyst båt hör bäst.",
    ("plot", "sonar"): "Plottet, {name}. Ur bäringarna räknar vi avstånd, kurs och fart. `plott` visar kontakterna, `S-1` en av dem.",
    ("trim", "ubåt"): "Trimmaren, {name}. Jag håller båten på djupet ni beordrar.",
    ("torpedo", "ubåt"): "Torpedrummet, {name}. Vi har bara övningstorpeder under provturen. `torped` säger vad som ligger i "
                         "tuberna; elden är alltid er order.",
    ("officer", "utsikt"): "Utkiken lyder under mig. `periskop` ger ett varv runt horisonten.",
    ("starpom", "hytt"): "Det här är mitt jobb: jag håller befälet medan ni är i hytten. `lägesrapport` ger er läget i telefonen.",
    ("radio", "logg"): "Radion, {name}. Stabens telegram hamnar här. På patrull säger `radio` när staben sänder nästa gång; "
                        "under provturen är det tyst.",
}
# till sjöss (H2): bara det som skiljer sig, med is över oss ("is") eller inte ("hav")
CREW_SEA = {
    ("navigator", "sjökort", "hav"): "Navigatören, {name}. Jag styr efter `kurs`, `fart` och `djup` och räknar vår plats. "
                                     "`fix` på periskopdjup rättar den.",
    ("navigator", "sjökort", "is"): "Navigatören, {name}. Jag styr efter `kurs`, `fart` och `djup` och räknar vår plats. "
                                    "`isekolod` säger hur tjock isen är ovanför oss.",
    ("torpedo", "ubåt", "hav"): "Torpedrummet, {name}. `torped` säger vad som ligger i tuberna; elden är alltid er order.",
    ("officer", "utsikt", "hav"): "Utkiken lyder under mig. På periskopdjup ger `periskop` ett varv runt horisonten.",
    ("officer", "utsikt", "is"): "Utkiken lyder under mig. Här ligger isen över oss: periskopet använder vi bara i en öppning.",
    ("radio", "logg", "hav"): "Radion, {name}. Stabens telegram hamnar här. `radio` säger när staben sänder nästa gång.",
}
TRY_TEXT = {
    "position": "Pröva att fråga var vi är.",
    "trim": "Pröva att fråga trimmaren.",
    "maskin": "Pröva att fråga maskin.",
    "fix": "Pröva en fix; från bryggan tar navigatören den på landmärkena.",
    "plott": "Pröva att fråga plottet.",
    "djup 30": "Pröva en djuporder. Vid kajen förbereds den bara.",
    "periskop": "Pröva periskopet.",
    "lägesrapport": "Pröva att begära läget.",
    "radio": "Pröva att fråga radion.",
}


def _crew(d: dict) -> str:
    sea, key = d.get("sea"), (d["role"], d["view"])
    text = CREW_SEA.get((*key, sea)) or CREW_SEA.get((*key, "hav")) if sea else None
    return (text or CREW_TEXT[key]).format(name=d["name"])


def _dated(day: int | None) -> str:
    return f"den {day_words(day)}" if day else "oktober 1962"


def _facts(d: dict) -> str:
    return " ".join(FACTS[i].sv + "." for i in d["facts"])


def _facts_ru(d: dict) -> str:
    return " ".join(FACTS[i].ru + "." for i in d["facts"])


def _quay(d: dict) -> str:
    ours = "vi är en av dem" if d["boat"] in FOXTROTS else "vi följer efter dem"
    return (f"Kapten, starpom. Genomgång vid kajen, {_dated(d['day'])}. {_facts(d)} Fyra av flottans båtar, "
            f"{', '.join(FOXTROTS[:-1])} och {FOXTROTS[-1]}, är utsedda att gå till Kuba; {ours}. "
            "Först en provtur enligt ordern: ut genom fjorden i ytläge, dykning utanför mynningen, en fix, provdjup och "
            "kontakt med vårt bevakningsfartyg. Sedan väntar Norska havet och vägen mot Karibien.")


def _patrol(d: dict) -> str:
    war = ("Ordern säger krig." if d["at_war"] else "Ordern säger fred: vapen bara i självförsvar.")
    to = d.get("onward")
    what = ("Patrullen är slut: staben har kallat hem oss." if to == "hem"
            else f"Patrullen här är slut: staben skickar oss vidare till {AREA_NAMES[to]}." if to
            else "Staben söker oss på radion: nya order kommer strax." if d.get("orders")
            else f"Vi patrullerar {d['area']} tills staben kallar hem oss.")
    return (f"Kapten, starpom. Genomgång{'' if to else ' inför patrullen'}, {_dated(d['day'])}. {_facts(d)} {war} "
            f"{'Kärnvapen får inte användas. ' if d['no_nuclear'] else ''}{what}")


PHRASES = {
    "tour.offer": lambda d: ("Kapten, starpom. " if d.get("met") else f"{ru('Zdravija zjelaju')}, kapten. Välkommen ombord på {d['boat']}. Jag är er starpom. ")
    + ("Ska jag visa er runt i båten? Händer något avbryter vi. Svara ja eller nej; `rundtur` börjar den senare också." if d.get("sea")
       else "Vi ligger vid kajen i Poljarnyj. Ska jag visa er runt i båten innan vi går ut? Svara ja, eller nej för att gå "
       "direkt till ordern."),
    "tour.stop": lambda d: f"{STOP_TEXT[d['view']]} (Rundturen, {d['n']} av {d['of']}.)",
    "tour.crew": _crew,
    "tour.try": lambda d: f"{TRY_TEXT[d['try']]} Säg ja, eller skriv ordern själv.",
    "tour.next": lambda d: f"Ska vi gå vidare till {VIEW_WORDS[d['next']]}, kapten? `rundtur slut` avbryter." if d["next"]
    else "Det var allt, kapten. Är ni klar med rundturen?",
    "tour.done": lambda d: "Det var båten, kapten. Skriv `hjälp` när ni vill se alla order, och `rundtur` om ni vill gå runt igen.",
    "tour.ended": lambda d: "Uppfattat, vi avbryter rundturen. Skriv `rundtur` om ni vill ta den senare"
    + ("." if d.get("sea") else ", medan vi ligger här."),
    "tour.interrupted": lambda d: "Kapten, vi avbryter rundturen. `rundtur` börjar den igen när det är lugnt.",
    "tour.none": lambda d: "Kapten, ingen rundtur pågår. Skriv `rundtur` så börjar vi.",
    "tour.not_now": lambda d: "Kapten, vi håller på med manöverprovet. Rundturen tar vi efter det; `manöverprov slut` avslutar provet."
    if d.get("trial") else "Kapten, inte nu, vi har annat att göra. Vi tar rundturen när det är lugnt.",
    "harbor.prepared": lambda d: f"{ru('Jest')}. Djup {d['depth']} meter är förberett: rodren och tankarna är provade. Vi ligger "
    "vid kajen, så vi dyker först på en ny order utanför fjorden.",
    "harbor.at_quay": lambda d: f"Kapten, vi ligger förtöjda vid kajen. Först lägger vi ut: {DEPART_ORDER}.",
    "harbor.cast_off": lambda d: "Trossarna loss. Vi lägger ut från Poljarnyj.",
    "harbor.suggest.depart": lambda d: "Kapten, starpom. Båten är klar att gå till sjöss. Jag föreslår att vi lägger ut och "
    "följer farleden ut i 8 knop.",
    "harbor.suggest.speed": lambda d: "Kapten, starpom. Kursen ut är klar, men vi ligger still. Jag föreslår 8 knop, så lossar "
    "vi trossarna.",
    "brief.quay": _quay,
    "brief.patrol": _patrol,
}
phrases.register(PHRASES)

CREW_RU = {"officer": "вахтенный офицер", "engineer": "пульт", "navigator": "штурман", "sonar": "акустик",
           "plot": "планшет", "trim": "трюмный", "torpedo": "торпедный отсек", "starpom": "старпом", "radio": "радист"}
TRY_RU = {"maskin": "Запросите пульт.", "fix": "Прикажите определить место.", "plott": "Запросите планшет.",
          "djup 30": "Прикажите глубину тридцать метров.", "periskop": "Прикажите поднять перископ.",
          "lägesrapport": "Запросите доклад об обстановке.", "position": "Запросите наше место.",
          "trim": "Запросите трюмного.", "radio": "Запросите радиста."}
RU_PHRASES = {
    "tour.offer": lambda d: "Здравия желаю, товарищ командир! Добро пожаловать на борт. Показать вам корабль?",
    "tour.stop": lambda d: f"{R.CAPTAIN}, {VIEW_RU[d['view']]}.",
    "tour.crew": lambda d: f"{R.CAPTAIN}, {CREW_RU[d['role']]}. Пост к походу готов.",
    "tour.try": lambda d: TRY_RU[d["try"]],
    "tour.next": lambda d: f"Дальше {VIEW_RU[d['next']]}. Идём, товарищ командир?" if d["next"]
    else "Это всё, товарищ командир. Закончим осмотр?",
    "tour.done": lambda d: "Осмотр корабля закончен.",
    "tour.ended": lambda d: "Есть закончить осмотр.",
    "tour.none": lambda d: f"{R.CAPTAIN}, осмотр не проводится.",
    "tour.not_now": lambda d: f"{R.CAPTAIN}, сейчас не время. Осмотр проведём, когда будет спокойно.",
    "tour.interrupted": lambda d: f"{R.CAPTAIN}, осмотр прерываем.",
    "harbor.prepared": lambda d: f"Есть. Глубина {R.count(d['depth'], R.METER)}, к погружению готовы. Стоим у причала.",
    "harbor.at_quay": lambda d: f"{R.CAPTAIN}, стоим у причала, швартовы заведены.",
    "harbor.cast_off": lambda d: "Швартовы отданы. Отходим от причала.",
    "harbor.suggest.depart": lambda d: f"{R.CAPTAIN}, старпом. Корабль к бою и походу готов. Прошу разрешения отойти "
    "от причала.",
    "harbor.suggest.speed": lambda d: f"{R.CAPTAIN}, старпом. Предлагаю ход {R.count(8, R.KNOT)} и отдать швартовы.",
    "brief.quay": lambda d: f"{R.CAPTAIN}, старпом. Докладываю задачу. {_facts_ru(d)} К походу на Кубу назначены четыре "
    "лодки. Сначала контрольный выход: погружение, определение места, рабочая глубина, связь со сторожевым кораблём.",
    "brief.patrol": lambda d: f"{R.CAPTAIN}, старпом. Докладываю обстановку. {_facts_ru(d)} "
    + ("По приказу: война." if d["at_war"] else "По приказу: мир, оружие только для самообороны."),
}
phrases.register_ru(RU_PHRASES)
