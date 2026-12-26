"""Rapporten som bara kaptenen får sända, medan starpom har befälet (kaptenens beslut 2026-12-25).

Att sända röjer båten och är kaptenens beslut (`starpom.MANDATE`). Förut sade starpom ja till vägen upp, frågade sedan om sändningen och låg
på periskopdjup tills någon svarade. Nu ringer han före uppgången när rapporten är det enda skälet till den. Säger kaptenen nej, eller svarar
han inte, stannar båten på sitt djup; är kaptenen utloggad står det i lägesrapporten. Är båten redan uppe när frågan om sändningen ställs går han ned igen när den stått obesvarad i
tio minuter. Upp igen för samma rapport kommer båten bara på kaptenens ja.

Andra skäl att gå upp är oförändrade: sambandstiden när mottagningen kräver masterna, fotograferingen, titten, fixen. Räcker flytkabeln på 40 m
för mottagningen är den inget skäl. Bara kunskap och egna instrument."""
from __future__ import annotations

from typing import Any

from ..advice import MASTS_M, goes_up, mark
from ..orders import Order
from ..reports import Report
from .navigation import NavigationStation, SetDepth, SettleOnBottom
from .periscope import PeriscopeWatch
from .radio.common import SendReport
from .trim import Hover

# råden om vägen upp vars enda skäl är en sändning. Kräver en sambandstid själv masterna gäller de som förut (`_schedule_up`)
REPORT_UP = ("radio.suggest.task_report", "radio.suggest.lights", "radio.suggest.confirm", "radio.suggest.report", "radio.suggest.decoy",
             "radio.suggest.air_clear", "radio.closing")
BEFORE_WEATHER = "off.suggest.before_weather"       # före ovädret: rapporten, fixen eller båda
UNANSWERED_S = 600          # så länge ligger båten uppe med frågan om sändningen obesvarad
DOWN_M = 60                 # ned till djupet vi kom ifrån, annars hit
TASK_HOLD_S = 300           # uppgiften behövde masterna nyss: en jagare som skymtar förbi tar inte ned oss för rapportens skull
OPEN_S = 3600               # så länge gäller kaptenens ja eller nej på frågan om rapporten, också när förslaget gått ut
NO_REPORT = ("area", "move", "task", "signal")      # sändningarna som inte är en rapport (`dispatch.SentReport.kind`)


class ReportAscentMixin:
    """Del av `FirstOfficer`. Klassens värden gäller också båtar ur äldre sparfiler."""
    _send_asked_t: int | None = None    # sedan när frågan om sändningen står obesvarad med båten uppe
    _send_asked: tuple[str, ...] = ()   # rapporterna den tiden gäller: rådets typ och fartyget, eller sambandstiden som väntar lägesrapporten
    _send_first_t: int | None = None    # när den första av de frågorna ställdes: ett nytt fartyg förlänger tiden, men inte utan gräns
    _send_marks: tuple[tuple[str, str], ...] = ()       # rådet (typen och fartyget) → rapporten i `_send_asked`: vilken kaptenen svarar om
    _send_no: tuple[str, ...] = ()      # rapporterna kaptenen sagt nej till sedan båten kom upp: påminnelsen är ingen ny fråga
    _deep_m: float | None = None        # det senast beordrade djupet under masterna, sedan han tog befälet
    _task_up_t: int | None = None       # när uppgiften senast behövde masterna för annat än rapporten
    _report_ask: tuple[str, str, str, dict[str, Any] | None, int] | None = None     # frågan han väntar svar på: order, text, vem, rådet, när
    _told_t: int | None = None          # när han senast lade en lapp om rapporten till kaptenen
    _captains_depth: bool = False       # det beordrade djupet är kaptenens egen order per telefon, inte ett råd han sagt ja till

    def _only_for_report(self, report: Report, order: str) -> bool:
        """Tar rådet oss upp till masterna bara för att sända en rapport?"""
        radio, d = self._radio(), report.data
        if report.alarm or radio is None or self.own.state.ordered_depth <= MASTS_M or \
                not goes_up(self.game._parts(order), self.own.state.ordered_depth):
            return False
        if report.type == BEFORE_WEATHER:
            return bool(d.get("report")) and not d.get("fix")
        return report.type in REPORT_UP and not self._schedule_up(radio)

    def _schedule_up(self, radio) -> bool:
        """Kräver sambandstiden själv masterna: staben väntar lägesrapporten, eller vi går för fort för flytkabeln? Annars tas den emot på 40 m."""
        if radio.window_pending() is None:
            return False
        _, how = radio._up_order()
        return bool(how.get("send") or how.get("mast"))

    # --- kaptenens svar -------------------------------------------------------------
    def _ask_open(self, report: Report) -> None:
        """Han väntar på kaptenens ja eller nej om rapporten, längre än ett förslag annars lever (`game.SUGGESTION_TTL`)."""
        self._told_t = self.now
        self._report_ask = None if self.logged_out else \
            (report.data["order"], report.text, report.speaker, self.game.suggestion_advice, self.now)

    def _open_ask(self) -> str | None:
        """Ordern han ännu väntar svar om. Gäller kaptenens senaste samtal ett annat förslag är svaret inte hit."""
        if self._report_ask is None:
            return None
        order, *_, t = self._report_ask
        if self.now - t > OPEN_S or self.game.knowledge.order_tasks_t > t or \
                (self._radio().vetoes(order) if self._sends(order) else self.own.state.ordered_depth <= MASTS_M) or \
                self.asking is not None and self.asking["proposed"] != order:
            return None
        return order

    def _sends(self, order: str) -> bool:
        return any(isinstance(o, SendReport) for o in self.game._parts(order))

    def _late_answer(self) -> None:
        """Kaptenens ja eller nej: har förslaget gått ut, men starpom väntar ännu, är det frågan om rapporten det gäller."""
        g = self.game
        if g.active_suggestion() is None and g.active_question() is None and self._open_ask() is not None:
            order, text, by, advice, _ = self._report_ask
            g.suggestion, g.suggestion_by, g.suggestion_alarm, g.suggestion_advice = (order, text, self.now), by, False, advice
        if g.active_question() is None and (s := g.active_suggestion()) is not None and self._report_ask is not None and s[0] == self._report_ask[0]:
            self._report_ask = None         # besvarad

    def _drop_sent_notes(self) -> None:
        """Rapporten är sänd sedan han lade lappen: då gäller den inte längre, och ingen ska få höra att den inte är sänd."""
        radio = self._radio()
        if self._told_t is None or radio is None or not (sent := [r for r in radio.sent if r.t >= self._told_t and r.kind not in NO_REPORT]):
            return
        self._told_t = None
        self.pending = [r for r in self.pending if r.get("report") is None and r["kind"] != "unanswered" and
                        not (r["kind"] == "suggestion" and self._sends(r["proposed"]))]
        if not self.pending:
            self._clear_calls()
        self.game.log(f"STARPOM: rapporten är sänd ({sent[-1].kind}), lappen om den stryks")

    # --- ned igen -------------------------------------------------------------------
    def _new_watch(self) -> None:
        # frågade radion redan när kaptenen hade befälet räknas de tio minuterna från nu, inte från radions nästa påminnelse
        waits = self._send_asked_t is not None and self._send_asked_t >= self.game.knowledge.order_tasks_t and \
            self.own.state.ordered_depth <= MASTS_M
        self._send_asked_t, self._deep_m, self._captains_depth = self.now if waits else None, None, False
        self._send_first_t = self._send_asked_t     # också taket för nästa fartyg: annars räknades det från frågan i centralen
        self._task_up_t = self._report_ask = self._told_t = None

    def _note_send_question(self, report: Report) -> bool:
        """Frågan om sändningen gick till kaptenen, också medan han har befälet: från den första räknas tiden, inte från påminnelserna.
        Gäller frågan en rapport han inte hört om sedan vi kom upp börjar tiden om (en gång per rapport). Då är svaret sant, och telefonen
        ringer om den fast samma ordertext nyss ringt: annars gick tiden ut på en fråga som kaptenen aldrig fått. Byter samma slags rapport
        fartyg förlängs tiden också, men båten går ned senast dubbla tiden efter den första frågan."""
        if self.own.state.ordered_depth > MASTS_M or not self._sends(report.data["order"]):
            return False
        window = self._report_window()
        about = mark(report.type, report.data)
        what = about if window is None else f"window:{window}"
        self._send_marks = (*((m, w) for m, w in self._send_marks if m != about), (about, what))
        if what in self._send_no:
            return False
        if self._send_asked_t is None:
            asked, self._send_first_t = (), self.now
        else:
            asked = self._send_asked
        if what in asked:
            return False
        t = self.now
        if window is None and self._send_first_t is not None and any(a.partition(":")[0] == report.type for a in asked):
            t = min(t, self._send_first_t + UNANSWERED_S)       # ännu ett fartyg
        self._send_asked_t, self._send_asked = t, (*asked, what)
        return True

    def _report_window(self) -> int | None:
        """Sambandstiden som är öppen och väntar vår lägesrapport (när den började)."""
        radio = self._radio()
        return next((w0 for i, w0 in enumerate(radio.windows) if w0 <= self.now < w0 + radio.window_len and radio._report_due(i)), None)

    def _window_asks(self) -> bool:
        """En sambandstid har öppnat och väntar lägesrapporten, men radion har inte frågat om den än: en äldre fråga tar oss inte ned."""
        window = self._report_window()
        return window is not None and self.now - window < UNANSWERED_S and f"window:{window}" not in self._send_asked

    def _note_answer(self, order: Order, by: str) -> None:
        """Kaptenens svar på frågan, och vems djupet är."""
        if isinstance(order, SendReport):
            self._send_asked_t = self._report_ask = None
            self._send_no = ()                  # nästa rapport är en ny fråga
        elif isinstance(order, (SetDepth, SettleOnBottom, Hover)):
            self._captains_depth = by == "captain" and not self.game.accepting
            if self._captains_depth:
                self._report_ask = None         # kaptenen har själv sagt vilket djup vi ska ha
            if not isinstance(order, SetDepth) or order.depth > MASTS_M:
                self._send_asked_t, self._send_no = None, ()        # på väg ned: uppe väntar ingen fråga längre

    def _note_no(self) -> None:
        """Kaptenen säger nej: gäller det sändningen är frågan besvarad."""
        s = self.game.active_suggestion() if self.game.active_question() is None else None
        if s is not None and self._sends(s[0]):
            if self._send_asked_t is not None:
                advice = self.game.suggestion_advice        # nejet gäller rapporten i det rådet, inte den senast tillagda
                what = dict(self._send_marks).get(advice["mark"]) if advice is not None else None
                self._send_no = (*self._send_no, *((what,) if what is not None else self._send_asked[-1:]))
            self._send_asked_t = None

    def _unanswered_watch(self) -> None:
        """Uppe för en rapport som ingen svarat om: ned igen."""
        deep = self.own.state.ordered_depth
        if self._report_ask is not None and (self._in_danger() or self._officer().vetoes(self._report_ask[0])):
            self._report_ask = None             # läget är ett annat: radion frågar igen när det går
        if self._officer().masts_for_task():
            self._task_up_t = self.now
        if deep > MASTS_M:
            self._deep_m, self._send_asked_t, self._send_no = deep, None, ()
            return
        if self._send_asked_t is None or self.now - self._send_asked_t < UNANSWERED_S or self._captains_depth or self._stays_up():
            return
        depth = self.dive_depth(int(self._deep_m)) if self._deep_m else self.hiding_depth(DOWN_M)
        if depth is None or depth <= MASTS_M:
            return                              # för grunt här: det finns inget djup att gå ned till
        self._send_asked_t = self._report_ask = None
        self._told_t = self.now
        order = f"djup {depth}"
        self.decisions.append((self.game.clock_str()[:5], order))
        self.game.log(f"STARPOM: ingen har svarat om rapporten, {order}")
        if not self.logged_out:
            self.say("xo.unanswered", {"depth": depth, "minutes": UNANSWERED_S // 60}, kind="ack", extra_delay=-1)
        self._wake("info", {"kind": "unanswered", "depth": depth, "minutes": UNANSWERED_S // 60})
        self.game.command(order, by="starpom")

    def _stays_up(self) -> bool:
        """Har båten ett annat skäl att vara uppe än rapporten? En fara har egna råd ned."""
        own, sys, radio, nav, scope = self.own, self.own.sys, self._radio(), self.game.station(NavigationStation), self.game.station(PeriscopeWatch)
        return self._in_danger() or own.surfaced or own.bridge_open or sys.on_bottom or bool(sys.settle) or sys.ventilating or \
            radio.tx_done_t is not None or radio.awaits_reply() or radio.window_pending() is not None or self._window_asks() or \
            radio._listen_until is not None or radio._intercept_until is not None or \
            nav.vak is not None or nav.fix_first() or "fix" in nav.tasks or nav.goal == "attack" or \
            scope.mode in ("sweep", "look") or scope.mode == "hold" and not self.logged_out or \
            self._task_up_t is not None and self.now - self._task_up_t < TASK_HOLD_S
