"""Rapporten som bara kaptenen får sända, medan starpom har befälet (kaptenens beslut 2026-12-25).

Att sända röjer båten och är kaptenens beslut (`starpom.MANDATE`). Förut sade starpom ja till vägen upp, frågade sedan om sändningen och låg
på periskopdjup tills någon svarade. Nu ringer han före uppgången när rapporten är det enda skälet till den. Säger kaptenen nej, eller svarar
han inte, stannar båten på sitt djup; är kaptenen utloggad står det i lägesrapporten.

Andra skäl att gå upp är oförändrade: sambandstiden (mottagningen), fotograferingen, titten, fixen. Bara kunskap och egna instrument."""
from __future__ import annotations

from ..advice import MASTS_M, goes_up
from ..reports import Report

# råden om vägen upp vars enda skäl är en sändning. En sambandstid som väntar eller pågår är också mottagning: då gäller de som förut
REPORT_UP = ("radio.suggest.task_report", "radio.suggest.lights", "radio.suggest.confirm", "radio.suggest.report", "radio.suggest.decoy",
             "radio.suggest.air_clear", "radio.closing")
BEFORE_WEATHER = "off.suggest.before_weather"       # före ovädret: rapporten, fixen eller båda


class ReportAscentMixin:
    """Del av `FirstOfficer`."""

    def _only_for_report(self, report: Report, order: str) -> bool:
        """Tar rådet oss upp till masterna bara för att sända en rapport?"""
        radio, d = self._radio(), report.data
        if report.alarm or radio is None or self.own.state.ordered_depth <= MASTS_M or \
                not goes_up(self.game._parts(order), self.own.state.ordered_depth):
            return False
        if report.type == BEFORE_WEATHER:
            return bool(d.get("report")) and not d.get("fix")
        return report.type in REPORT_UP and radio.window_pending() is None
