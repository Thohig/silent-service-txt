"""Stabens följdfråga (RA2, `sim/svaret.py`) ombord: en kontakt vi rapporterat är osäker, och staben vill ha den bekräftad.

Frågan kommer i ett telegram (`RadioMessage.confirm`) och ändrar inte ordern. Svaret är en vanlig rapport om kontakten, så ingen ny order
behövs. Radion föreslår den när plottets lösning är god, eller osäker när tiden snart är ute, och aldrig medan de har oss eller är nära."""
from __future__ import annotations

from ...advice import Level
from ...overview import Line
from ...ownship import PERISCOPE_DEPTH
from ...reports import Quality
from .common import REPORT_SUGGEST_S

CONFIRM_STEP_S = 30
LAST_S = 20 * 60        # så nära tiden är också en osäker lösning ett svar


class ConfirmMixin:
    """Följdfrågan, som RadioStation ärver. Klassvärdet: äldre sparfiler."""
    _confirm: tuple | None = None       # (beteckningen eller "" (konvojen), målet, senast, när den kom)

    _again: int | None = None           # ordern gäller ett mål någon redan rapporterat (`RadioMessage.again`)

    def _too_soon_again(self) -> bool:
        """Vi fick målet vi själva rapporterade: staben vill veta var det är senare, inte samma sak en gång till."""
        return self.now < self.game.knowledge.order_tasks_t + (self._again or 0)

    def _confirm_asked(self, ask: tuple[str, str, int]) -> None:
        self._confirm = (*ask, self.now)

    def _confirm_watch(self) -> None:
        if self._confirm is None or self.now % CONFIRM_STEP_S:
            return
        name, what, until, t = self._confirm
        if any(r.t >= t and (r.convoy is not None if not name else any(c.designation == name for c in r.contacts)) for r in self.sent):
            self._confirm = None
            return
        if self.now >= until:
            self._confirm = None
            self.say("radio.confirm.late", {"name": name, "what": what})
            return
        k = self.game.knowledge
        if self.tx_done_t is not None or k.hunted(self.now) or self._too_near_to_report() or k.air_close_now() or self._attacking() \
                or self._iced_over():
            return
        r = self.draft("contact", name) if name else self.draft("full")
        q = next((c.quality for c in r.contacts if c.designation == name), None) if name else r.convoy.quality if r.convoy is not None else None
        if q is None or q < (Quality.OSAKER if until - self.now <= LAST_S else Quality.GOD):
            return
        up = self.own.state.depth <= PERISCOPE_DEPTH + 0.5
        self.suggest("confirm" if up else "confirm_up", "radio.suggest.confirm",
                     {"now": up, "name": name, "what": what, "seconds": r.duration_s, "risk": self.risk(r.duration_s)[0],
                      "clock": self.game.clock_str(until)[:5]},
                     order=(f"sänd rapport om {name}" if name else "sänd rapport") if up else "periskopdjup", cooldown=REPORT_SUGGEST_S,
                     quality=q, level=Level.MISSION, needed=not up, follows="radio.", deadline=until, about=name)

    def _confirm_items(self) -> list:
        if self._confirm is None:
            return []
        name, what, until, _ = self._confirm
        return [Line("UPPDRAG", "Bekräfta", f"{name or what}, rapportera läge, kurs och fart senast {self.game.clock_str(until)[:5]}", "varning")]
