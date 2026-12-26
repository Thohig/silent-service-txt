"""Gemensamma uppdrag (KM2) ombord: stabens fråga om ett uppdrag med en annan båt, svaret, och avledarens rapport.

Frågan kommer i ett telegram (`RadioMessage.ask`) och besvaras med stabens ord, `staben ja` eller `staben nej`. Radion föreslår ja, på
uppdragets nivå och aldrig medan de har oss; ett nej på förslaget är också ett nej till staben. Svaret är ett ord och ingen sändning
som går att pejla, som i omplaceringen (`moves.py`). Tyst i tio minuter: staben ger ett vanligt uppdrag.

Två som seglar ihop (BK2, `sim/paret.py`) får samma fråga om de fortsätter (slaget `GOON`): där är tystnad inget nej, utom när telegrammet säger det. Då
påminner radion en gång också medan de har oss."""
from __future__ import annotations

from ...advice import Level
from ...geo import distance
from ...overview import Line
from ...ownship import PERISCOPE_DEPTH
from ...samarbete import GOON
from .common import POST_NEAR_NM, REPORT_SUGGEST_S

DECOY = "avledning"
ASK_STEP_S = 5
ASK_AGAIN_S = 240
REMIND_S = 120                  # så länge efter telegrammet, som själv ställer frågan


class CoopMixin:
    """Det gemensamma, som RadioStation ärver. Klassvärdet: äldre sparfiler."""
    _coop: tuple | None = None          # stabens fråga som väntar på svar: (numret, den andra båten, slaget, senast, när den kom)
    _coop_ends: bool = False            # skiljs vi från den andra utan svar? Tills radion sagt det medan de har oss

    def _coop_asked(self, ask: tuple) -> None:
        n, mate, kind, until, *ends = ask
        self._coop_ends = any(ends)
        self._coop = (n, mate, kind, until, self.now)

    def _coop_answer(self, yes: bool) -> None:
        n, mate, kind, *_ = self._coop
        self._coop = None
        self.world.mission.setdefault("coop_answers", []).append({"boat": self.own.id, "n": n, "yes": yes, "t": self.now})
        self.say("radio.company.answer" if kind == GOON else "radio.coop.answer", {"mate": mate, "yes": yes}, kind="ack")

    def _coop_watch(self) -> None:
        if self._coop is None or self.now % ASK_STEP_S:
            return
        _, mate, kind, until, t = self._coop
        if kind == GOON and self.hq.recalled:       # vi ska hem eller till ett annat hav: frågan gäller inte längre
            self._coop = None
            return
        if self.now >= until:
            self._coop = None
            self.say("radio.company.late" if kind == GOON else "radio.coop.late", {"mate": mate})
            return
        ask = "radio.suggest.company" if kind == GOON else "radio.suggest.coop"
        if any(m.startswith(ask) and at >= t for m, _, at in self.game.declined):
            self._coop_answer(False)
            return
        if not self.game.knowledge.hunted(self.now):
            self.suggest("coop", ask, {"mate": mate, "task": kind, "clock": self.game.clock_str(until)[:5]},
                         order="staben ja om uppdraget", cooldown=ASK_AGAIN_S, level=Level.MISSION, follows="radio.", deadline=until)
        elif self._coop_ends and self.now - t >= REMIND_S:      # inget råd medan de har oss, men tystnaden ska vara kaptenens egen
            self._coop_ends = False
            self.say("radio.company.waits", {"mate": mate, "clock": self.game.clock_str(until)[:5]})

    def _coop_items(self) -> list:
        if self._coop is None:
            return []
        _, mate, kind, until, _ = self._coop
        if kind == GOON:
            return [Line("UPPDRAG", "Staben frågar", f"fortsätta tillsammans med {mate}? staben ja eller staben nej, senast "
                         f"{self.game.clock_str(until)[:5]}", "varning")]
        return [Line("UPPDRAG", "Staben frågar", f"{kind} med {mate}? staben ja eller staben nej, senast {self.game.clock_str(until)[:5]}", "varning")]

    # --- avledningen ----------------------------------------------------------------
    def _decoy_at(self, position) -> bool:
        """Ligger positionen på platsen i ordern (avledningens, eller bevakningens i en äldre sparfil)?"""
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        return wp is not None and distance(*position[:2], wp.x, wp.y) <= POST_NEAR_NM

    def _decoy_sent(self) -> bool:
        """Har vi sänt den fulla rapporten från platsen (rapportens bestick, som staben räknar)?"""
        return any(r.t >= self.game.knowledge.order_tasks_t and r.kind == "full" and self._decoy_at(r.position) for r in self.sent)

    def _decoy_report_advice(self) -> None:
        """Framme på platsen: sänd den fulla rapporten. Fienden ska höra den, så risken är meningen och inget skäl att vänta."""
        if self.tx_done_t is not None or self._decoy_sent() or not self._decoy_at(self.game.own_position_estimate()):
            return
        up = self.own.state.depth <= PERISCOPE_DEPTH + 0.5
        self.suggest("decoy", "radio.suggest.decoy", {"now": up, "seconds": self.draft("full").duration_s},
                     order="sänd rapport" if up else "periskopdjup", cooldown=REPORT_SUGGEST_S, level=Level.MISSION, needed=True,
                     follows=("nav.", "radio."))
