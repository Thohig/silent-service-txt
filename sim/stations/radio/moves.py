"""Omplaceringen (A4): kaptenens begäran till staben om en annan spelares båt, och stabens fråga till de andra.

Radion bär bara orden: begäran går vid nästa sambandstid som en rapport (pejlrisken är den vanliga), och frågan besvaras
med egna ord (`staben ja`, `staben nej`), aldrig med ett `ja` till besättningen. Vem som får begära, vem som frågas och
vad som beslutas är serverns (`server/omplacering.py`), som når stationen genom rummet (`sim.net.Room.move_rule`,
`staff_question`, `staff_inbox`). Utan server nekas begäran."""
from __future__ import annotations

import dataclasses

from ...advice import Level
from ...overfart import PASS_AREAS
from ...orders import Order
from ...overview import Line
from ...ownship import PERISCOPE_DEPTH
from .common import RECEIVE_S, REPORT_SUGGEST_S, CoopAnswer, MoveAnswer, StaffAnswer

# varför servern säger nej (`server.omplacering.Moves.reason`), som radiomannen säger det
REFUSED = {
    "sjalv": "det där är vi själva",
    "fa": "staben prövar en omplacering bara när minst tre av våra kaptener är i området",
    "okand": "staben har ingen {boat} med sin kapten ombord här",
    "ny": "vi måste ha varit i området i en kvart innan staben hör på det",
    "timme": "vi har redan begärt en omplacering den senaste timmen",
    "provad": "staben prövar samma båt högst en gång i timmen",
    "omplacerad": "vi är själva nyss omplacerade, staben tar inte emot en sådan begäran från oss än",
}


class MovesMixin:
    """Omplaceringen, som RadioStation ärver. Klassvärden: hav sparade före A4 har inte fälten."""

    _move: str | None = None            # begäran som väntar på nästa sambandstid: båtens namn
    _move_rule: str | None = None       # serverns besked om nästa begäran: skälet till nej, "" ja, None ingen server
    _move_sent: str | None = None       # begäran är framme hos staben, och servern har inte läst den
    _staff_ask: str | None = None       # stabens fråga som väntar på svar: båtens namn
    _vote: bool | None = None           # svaret, som servern inte har läst

    # --- begäran --------------------------------------------------------------------
    def _request_move(self, boat: str | None) -> None:
        rule, self._move_rule = self._move_rule, None
        if not self.world.separate or self.theatre is None:
            why = "staben omplacerar bara båtar i världens hav, när flera kaptener är där"
        elif self.theatre.adef.key in PASS_AREAS:
            why = "staben omplacerar ingen båt som är på väg genom ett pass"
        elif boat is None:
            why = "jag behöver båtens namn, till exempel begär omplacering B-130"
        elif self._move is not None:
            why = f"begäran om {self._move} väntar redan på nästa sambandstid"
        elif rule is None:
            why = "staben svarar inte på det nu"
        elif rule:
            why = REFUSED[rule].format(boat=boat)
        else:
            self._move = boat
            i = self.window_pending()
            self.say("radio.move.queued", {"boat": boat, "clock": self.game.clock_str(self.windows[i])[:5]
                                           if i is not None else self._next_window_clock()}, kind="ack")
            return
        self.say("radio.refused", {"reason": why})

    def _move_advice(self, i: int, w0: int) -> None:
        """Sambandstiden är öppen: sänd begäran på periskopdjup, som en rapport med läget. Inte medan fienden har oss
        eller är nära (sändningen pejlas); då väntar den till nästa."""
        k, st = self.game.knowledge, self.own.state
        if self.tx_done_t is not None or not self.masts_free or self.own.sys.health["radio"] < 0.3 or \
                k.hunted(self.now) or k.air_close_now() or self._threat_near() is not None or self._attacking():
            return
        if st.depth <= PERISCOPE_DEPTH:
            if self._report_due(i) and self._look_first(i, w0):
                return
            self._transmit(dataclasses.replace(self.draft("short"), kind="move", events=(), move=self._move))
        elif st.ordered_depth > PERISCOPE_DEPTH and self.now >= w0 + RECEIVE_S:
            self.suggest("move_up", "radio.move.up", {"boat": self._move}, order="periskopdjup",
                         cooldown=REPORT_SUGGEST_S, level=Level.MISSION, needed=True)

    # --- frågan ---------------------------------------------------------------------
    def staff_asks(self, boat: str | None) -> None:
        """Staben frågar om båten `boat` ska omplaceras; None: svaret väntas inte längre. Servern sänder frågan genast,
        inte vid nästa sambandstid: svarstiden går i verklig tid."""
        self._staff_ask, self._vote = boat, None
        if boat is not None:
            self._telegram(f"FRÅN HUVUDSTABEN. STABEN HAR FÅTT BEGÄRAN OM ATT OMPLACERA {boat}. INSTÄMMER NI? "
                           "SVARA STABEN JA ELLER STABEN NEJ.", ask=boat)

    def resolve(self, order: Order) -> Order:
        """Ett svar utan namn på frågan gäller den enda som väntar."""
        if type(order) is StaffAnswer and (self._staff_ask is None) != (self._coop is None):
            return (CoopAnswer if self._staff_ask is None else MoveAnswer)(order.yes)
        return order

    def _answer_staff(self, order: StaffAnswer) -> None:
        yes, word = order.yes, "ja" if order.yes else "nej"
        if isinstance(order, CoopAnswer) and self._coop is not None:        # ett gemensamt uppdrag (KM2)
            self._coop_answer(yes)
        elif isinstance(order, MoveAnswer) and self._staff_ask is not None:
            boat, self._staff_ask, self._vote = self._staff_ask, None, yes
            self.say("radio.vote", {"boat": boat, "yes": yes}, kind="ack")
        elif type(order) is StaffAnswer and self._staff_ask is not None and self._coop is not None:
            self.say("radio.refused", {"reason": f"staben väntar på två svar. Säg staben {word} om uppdraget, det med {self._coop[1]}, "
                                                 f"eller staben {word} om omplaceringen, den av {self._staff_ask}"})
        else:                                   # samma ord för alla: den omröstningen gäller får aldrig veta om den
            self.say("radio.refused", {"reason": "staben väntar inte på något svar från oss"})

    def staff_inbox(self) -> tuple[str | None, bool | None]:
        """Det staben fått av oss sedan sist, en gång: (båten i begäran, svaret på frågan)."""
        if self._move_sent is None and self._vote is None:
            return None, None
        out = self._move_sent, self._vote
        self._move_sent = self._vote = None
        return out

    def _move_items(self) -> list:
        out = []
        if self._staff_ask is not None:
            out.append(Line("UPPDRAG", "Staben frågar", f"omplacera {self._staff_ask}? svara staben ja eller staben nej",
                            "varning"))
        if self._move is not None:
            out.append(Line("UPPDRAG", "Begäran", f"omplacering av {self._move}, sänds vid sambandstiden", "info"))
        return out
