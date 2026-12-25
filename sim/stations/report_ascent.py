"""Rapporten som bara kaptenen får sända, medan starpom har befälet (kaptenens beslut 2026-12-25).

Att sända röjer båten och är kaptenens beslut (`starpom.MANDATE`). Förut sade starpom ja till vägen upp, frågade sedan om sändningen och låg
på periskopdjup tills någon svarade. Nu ringer han före uppgången när rapporten är det enda skälet till den. Säger kaptenen nej, eller svarar
han inte, stannar båten på sitt djup; är kaptenen utloggad står det i lägesrapporten. Är båten redan uppe när frågan om sändningen ställs går han ned igen när den stått obesvarad i
tio minuter. Upp igen för samma rapport kommer båten bara på kaptenens ja.

Andra skäl att gå upp är oförändrade: sambandstiden (mottagningen), fotograferingen, titten, fixen. Bara kunskap och egna instrument."""
from __future__ import annotations

from ..advice import MASTS_M, goes_up
from ..orders import Order
from ..reports import Report
from .navigation import NavigationStation, SetDepth, SettleOnBottom
from .periscope import PeriscopeWatch
from .radio.common import SendReport
from .trim import Hover

# råden om vägen upp vars enda skäl är en sändning. En sambandstid som väntar eller pågår är också mottagning: då gäller de som förut
REPORT_UP = ("radio.suggest.task_report", "radio.suggest.lights", "radio.suggest.confirm", "radio.suggest.report", "radio.suggest.decoy",
             "radio.suggest.air_clear", "radio.closing")
BEFORE_WEATHER = "off.suggest.before_weather"       # före ovädret: rapporten, fixen eller båda
UNANSWERED_S = 600          # så länge ligger båten uppe med frågan om sändningen obesvarad
DOWN_M = 60                 # ned till djupet vi kom ifrån, annars hit


class ReportAscentMixin:
    """Del av `FirstOfficer`. Klassens värden gäller också båtar ur äldre sparfiler."""
    _send_asked_t: int | None = None    # sedan när frågan om sändningen står obesvarad med båten uppe
    _deep_m: float | None = None        # det senast beordrade djupet under masterna, sedan han tog befälet
    _captains_depth: bool = False       # det beordrade djupet är kaptenens egen order per telefon, inte ett råd han sagt ja till

    def _only_for_report(self, report: Report, order: str) -> bool:
        """Tar rådet oss upp till masterna bara för att sända en rapport?"""
        radio, d = self._radio(), report.data
        if report.alarm or radio is None or self.own.state.ordered_depth <= MASTS_M or \
                not goes_up(self.game._parts(order), self.own.state.ordered_depth):
            return False
        if report.type == BEFORE_WEATHER:
            return bool(d.get("report")) and not d.get("fix")
        return report.type in REPORT_UP and radio.window_pending() is None

    # --- ned igen -------------------------------------------------------------------
    def _new_watch(self) -> None:
        self._send_asked_t, self._deep_m, self._captains_depth = None, None, False

    def _note_send_question(self, order: str) -> None:
        """Frågan om sändningen gick till kaptenen: från den första räknas tiden, inte från påminnelserna."""
        if self._send_asked_t is None and self.own.state.ordered_depth <= MASTS_M and \
                any(isinstance(o, SendReport) for o in self.game._parts(order)):
            self._send_asked_t = self.now

    def _note_answer(self, order: Order, by: str) -> None:
        """Kaptenens svar på frågan, och vems djupet är."""
        if isinstance(order, SendReport):
            self._send_asked_t = None
        elif isinstance(order, (SetDepth, SettleOnBottom, Hover)):
            self._captains_depth = by == "captain" and not self.game.accepting

    def _note_no(self) -> None:
        """Kaptenen säger nej: gäller det sändningen är frågan besvarad."""
        s = self.game.active_suggestion()
        if s is not None and any(isinstance(o, SendReport) for o in self.game._parts(s[0])):
            self._send_asked_t = None

    def _unanswered_watch(self) -> None:
        """Uppe för en rapport som ingen svarat om: ned igen."""
        deep = self.own.state.ordered_depth
        if deep > MASTS_M:
            self._deep_m, self._send_asked_t = deep, None
            return
        if self._send_asked_t is None or self.now - self._send_asked_t < UNANSWERED_S or self._captains_depth or self._stays_up():
            return
        depth = self.dive_depth(int(self._deep_m or DOWN_M))
        if depth is None or depth <= MASTS_M:
            return                              # för grunt här: det finns inget djup att gå ned till
        self._send_asked_t = None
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
            radio.tx_done_t is not None or radio.awaits_reply() or radio.window_pending() is not None or \
            radio._listen_until is not None or radio._intercept_until is not None or \
            nav.vak is not None or nav.fix_first() or "fix" in nav.tasks or nav.goal == "attack" or \
            scope.mode in ("sweep", "look") or scope.mode == "hold" and not self.logged_out or self._officer().masts_for_task()
