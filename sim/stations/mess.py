"""Mässen (кают-компания): det andra läget i hytten, där kaptenen spelar durak medan starpom har befälet (5.3).

Kaptenen går till mässen (`mässen`): starpom tar befälet om han inte redan har det, och tiden går fort (`MESS_SCALE`,
som sömnen). Korten (`sim/durak.py`) ligger kvar när han går: given fortsätter där den låg nästa gång. Det som väcker
kaptenen i hytten avbryter också kortspelet, och mer: i mässen sänker också det som bara tänder lampan
(en ny kontakt i sonar) tiden till 1× (`FirstOfficer._wake`, `keeps_time_scale`). Telefonen hänger i mässen
också; ringer den spelas inga kort förrän kaptenen svarat. Larmet tar honom till centralen som förut, och korten
ligger kvar på bordet. Tystnad i båten (`off.hush`) stoppar också spelet. `spela vidare` sätter tiden fort igen.

Orderna: `lägg 3` (lägg ut eller lägg på kort nummer 3 på handen), `slå 3` (slå det som ligger med kort 3), `ta upp`,
`klar` (inget mer att lägga på), `ny giv`, `spela vidare`, `lämna mässen` (till hytten). Motspelarna är bara kort på
bordet: de lägger med `PACE_REAL_S` sekunders mellanrum i verklig tid (i den takt havet faktiskt går: rummets, som är
den lägsta bland kaptenerna, `Game.real_scale`), och
bara medan kaptenen sitter vid bordet. Inga figurer och inga namn: korten, systemrader när något inte går, och ibland en
replik runt bordet (R6, `sim/stations/mess_talk.py`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .. import phrases
from ..durak import CAPTAIN, Durak, name
from ..orders import CommandSpec, Order
from ..rooms import Cue

MESS_SCALE = 60         # tiden i mässen, som sömnen
PACE_REAL_S = 2         # motspelarna lägger med så här många sekunder emellan, i verklig tid
DEALT_HEARD_S = 120     # så länge kan given höras för den som sitter i mässen (speltid; i tid 60 två sekunder)
RNG = "mässen"          # kortspelets egen slumpström (`Game.rng_for`), aldrig världens


@dataclass(frozen=True)
class GoToMess(Order):
    """Kaptenen går till mässen och spelar kort; starpom har befälet."""


@dataclass(frozen=True)
class LeaveMess(Order):
    """Från mässen till hytten."""


@dataclass(frozen=True)
class PlayCard(Order):
    n: int              # kortet på handen, från 1


@dataclass(frozen=True)
class BeatCard(Order):
    n: int


@dataclass(frozen=True)
class TakeCards(Order):
    pass


@dataclass(frozen=True)
class DoneAdding(Order):
    pass


@dataclass(frozen=True)
class NewDeal(Order):
    pass


@dataclass(frozen=True)
class KeepPlaying(Order):
    pass


def _play(m: re.Match) -> Order:
    return PlayCard(int(m[1]))


def _beat(m: re.Match) -> Order:
    return BeatCard(int(m[1]))


COMMANDS = [
    CommandSpec(r"(?:gå |ga )?(?:till )?(?:mässen|massen)|spela kort|kortspel", lambda m: GoToMess(), "mässen"),
    CommandSpec(r"(?:lämna|lamna) (?:mässen|massen)|(?:lägg|lagg) korten", lambda m: LeaveMess(), "lämna mässen"),
    CommandSpec(r"(?:lägg|lagg|lägger|lagger) (\d{1,2})", _play, "lägg 3"),
    CommandSpec(r"(?:slå|sla|slår|slar) (\d{1,2})", _beat, "slå 3"),
    CommandSpec(r"(?:ta|tar) upp", lambda m: TakeCards(), "ta upp"),
    CommandSpec(r"klar|passar|passa", lambda m: DoneAdding(), "klar"),
    CommandSpec(r"ny giv|giv", lambda m: NewDeal(), "ny giv"),
    CommandSpec(r"spela vidare", lambda m: KeepPlaying(), "spela vidare"),
]
CARD_ORDERS = (PlayCard, BeatCard, TakeCards, DoneAdding, NewDeal)

# systemrader (läses aldrig upp: `phrases.NO_SPEECH`)
PHRASES = {
    "mess.refused": lambda d: {
        "not_there": "Korten ligger i mässen (mässen).",
        "ringing": "Telefonen ringer (svara).",
        "hush": "Tystnad i båten, korten ligger.",
        "no_card": f"Ni har inget kort nummer {d.get('n')}.",
        "not_turn": "Det är inte er tur.",
        "cannot_add": f"{d.get('card')} går inte att lägga nu.",
        "cannot_beat": f"{d.get('card')} slår inte {d.get('on')}.",
        "cannot_take": "Bara den som försvarar tar upp.",
        "cannot_pass": "Ni lägger ut först; klar säger ni när ni inte vill lägga på mer.",
        "over": "Given är slut (ny giv).",
    }.get(d["why"], ""),
    "mess.result": lambda d: "Given är slut: " + (
        "ni är durak." if d["durak"] == 0 else "ingen blev durak." if d["durak"] < 0 else "ni gick ut.")
    + f" Givar: {d['played']}, durak {d['lost']} gånger.",
}
phrases.register(PHRASES)


class MessMixin:
    """Mässen i `FirstOfficer`: kortspelet och orderna för det. `cards` och räknarna är klassens standardvärden,
    så att en sparfil från före mässen läses som om ingen spelat."""
    cards: Durak | None = None
    cards_played: int = 0
    cards_lost: int = 0
    dealt_t: int | None = None    # när korten blandades senast (rummets ljud)
    cards_wait_s: float = 0.0     # verkliga sekunder kvar tills motspelaren på tur lägger

    def _mess_order(self, order: Order) -> bool:
        """Mässens order; True om ordern var en av dem."""
        match order:
            case GoToMess():
                if not self.in_command:
                    self._take_command()
                self.captain_at = "mess"
                self.sleeping = False
                if self.cards is None or self.cards.over:
                    self._deal()
                if not self._hushed():
                    self.game.set_time_scale(MESS_SCALE, "mässen")
                self.cards_wait_s = PACE_REAL_S
                self.say("xo.mess", kind="ack")
            case LeaveMess():
                if self.captain_at != "mess":
                    self._refuse("not_there")
                    return True
                self.captain_at = "cabin"
                self.game.set_time_scale(1, "hytten")
                self.say("xo.mess_left", kind="ack")
            case KeepPlaying():
                if self.captain_at != "mess":
                    self._refuse("not_there")
                elif self.ring_t is not None:
                    self._refuse("ringing")
                elif self._hushed():
                    self._refuse("hush")
                else:
                    self.game.set_time_scale(MESS_SCALE, "mässen")
            case NewDeal():
                if self.captain_at != "mess":
                    self._refuse("not_there")
                else:
                    self._deal()
            case PlayCard() | BeatCard() | TakeCards() | DoneAdding():
                self._card_order(order)
            case _:
                return False
        return True

    def _refuse(self, why: str, **d) -> None:
        self.say("mess.refused", {"why": why, **d}, kind="system", extra_delay=-1)

    def _hushed(self) -> bool:
        """Tystnad i båten (vakthavande): ingen spelar kort medan de lyssnar efter oss."""
        from .officer import OfficerStation
        try:
            return self.game.station(OfficerStation).hushed
        except KeyError:
            return False

    def _deal(self) -> None:
        self.cards = Durak.deal(self.game.rng_for(RNG))
        self.dealt_t = self.now
        self.cards_wait_s = PACE_REAL_S

    def _card_order(self, order: Order) -> None:
        g = self.cards
        if self.captain_at != "mess" or g is None:
            self._refuse("not_there")
            return
        if self.ring_t is not None:
            self._refuse("ringing")
            return
        if self._hushed():
            self._refuse("hush")
            return
        if g.over:
            self._refuse("over")
            return
        hand = g.hands[CAPTAIN]
        if isinstance(order, (PlayCard, BeatCard)):
            if not 1 <= order.n <= len(hand):
                self._refuse("no_card", n=order.n)
                return
            c = hand[order.n - 1]
            if isinstance(order, PlayCard):
                if g.actor != CAPTAIN or g.phase != "attack":
                    self._refuse("not_turn")
                elif not g.can_add(CAPTAIN, c):
                    self._refuse("cannot_add", card=name(c))
                else:
                    g.add(CAPTAIN, c)
            elif not g.can_take(CAPTAIN):
                self._refuse("not_turn")
            elif not g.can_beat(CAPTAIN, c):
                self._refuse("cannot_beat", card=name(c), on=name(g.table[-1][0]))
            else:
                g.beat(CAPTAIN, c)
        elif isinstance(order, TakeCards):
            if not g.can_take(CAPTAIN):
                self._refuse("cannot_take")
                return
            g.take(CAPTAIN)
        elif not g.can_pass(CAPTAIN):
            self._refuse("not_turn" if g.actor != CAPTAIN else "cannot_pass")
            return
        else:
            g.pass_(CAPTAIN)
        self.cards_wait_s = PACE_REAL_S
        self._after_move()


    def _after_move(self) -> None:
        g = self.cards
        if g is not None and g.over:
            self.cards_played += 1
            self.cards_lost += g.durak == CAPTAIN
            self.say("mess.result", {"durak": g.durak, "played": self.cards_played, "lost": self.cards_lost},
                     kind="system", extra_delay=-1)

    def _mess_update(self) -> None:
        """Motspelarna lägger när de står på tur, medan kaptenen sitter vid bordet och telefonen är tyst."""
        g = self.cards
        if self.captain_at != "mess" or g is None or g.over or self._hushed():
            return
        # en spelsekund är 1/takten verkliga sekunder, i den takt havet faktiskt går (rummets, `Game.real_scale`)
        self.cards_wait_s -= 1.0 / max(1, self.game.real_scale())
        if g.actor == CAPTAIN or self.ring_t is not None or self.cards_wait_s > 1e-9:
            return
        g.move(g.actor)
        self.cards_wait_s = PACE_REAL_S
        self._after_move()

    def _mess_cues(self) -> list:
        """Ljudets läge i avdelning 2: sorlet, tyst när båten är tyst, och given i mässen."""
        out = [] if self._hushed() else [Cue("sorl")]
        if self.captain_at == "mess" and self.dealt_t is not None and self.now - self.dealt_t <= DEALT_HEARD_S:
            out += [Cue("kort_blandas", 1.0, self.dealt_t), Cue("kort_laggs", 1.0, self.dealt_t)]
        return out

    def _mess_fields(self) -> dict:
        g = self.cards
        if self.captain_at != "mess" or g is None:
            return {"cards": None}
        return {"cards": g.view(self.cards_played, self.cards_lost)}
