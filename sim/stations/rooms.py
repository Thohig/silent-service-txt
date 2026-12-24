"""Kaptenen går i båten (R1, båten som karta): platsen, tiden och kallelsen. Vyn är `sim/rooms.py`.

`gå torpedrummet`, `gå 1` … `gå 5`, `gå tornet` flyttar kaptenen (`FirstOfficer.captain_at`); `gå mässen` är mässens
order och `gå centralen` starpoms (`TakeBack`). Att gå lämnar inte över befälet: orderraden och snabbtelefonen
fungerar i alla avdelningar. Har starpom befälet behåller han det tills kaptenen är i centralen.

Tiden går `REST_SCALE` utanför centralen medan läget är lugnt (`_calm`), det fortaste utan starpom, och kommer
tillbaka till det den var när kaptenen är i centralen igen. Vid larm, förslag och telegram går den till 1× och
vakthavande kallar kaptenen till centralen (`off.call_room`), högst varannan minut. Kaptenen går själv. Tornet följer
inte den regeln medan periskopet eller bryggan kan användas: där arbetar kaptenen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar

from .. import phrases
from .. import russian as R
from .. import rooms
from ..crew import Role
from ..orders import REST_SCALE, CommandSpec, Order, Unknown
from ..ownship import PERISCOPE_DEPTH
from ..russian import ru

CALL_REPEAT_S = 120     # vakthavande kallar inte oftare än så
CALL_SHOWN_S = 300      # så länge står kallelsen i rummet
TORPEDO_NEAR_S = 60     # en torped hörd så nyligen: inte lugnt
TELEGRAMS = ("radio.message",)
OWN_WORDS = ("order.did_you_mean", "off.confirm_quit")      # svar på det kaptenen själv skrev: han kallas inte för dem


@dataclass(frozen=True)
class GoTo(Order):
    """Kaptenen går till en avdelning eller tornet."""
    INSTRUMENT: ClassVar[bool] = True       # kaptenens egna steg, ingen order till besättningen
    room: str


def _numbered(m: re.Match) -> Order:
    n = int(m[1])
    if not 1 <= n <= len(rooms.ROOMS):
        return Unknown("", f"avdelningarna är 1–{len(rooms.ROOMS)} och tornet")
    return GoTo(rooms.ROOMS[n - 1])


GO = r"(?:gå|ga) (?:till |upp i |upp till )?"
COMMANDS = [
    CommandSpec(GO + r"(?:avdelning )?([0-24-9])", _numbered, "gå 1 (torpedrummet, 2 kojerna, 4 radiohytten, 5 maskin)"),
    CommandSpec(GO + r"torpedrum(?:met)?", lambda m: GoTo("torpedrum"), "gå torpedrummet"),
    CommandSpec(GO + r"(?:kojerna|kojen|hytten)", lambda m: GoTo("kojer")),
    CommandSpec(GO + r"radio(?:hytten|rummet|n)?", lambda m: GoTo("radiohytt")),
    CommandSpec(GO + r"maskin(?:rummet)?", lambda m: GoTo("maskinrum")),
    CommandSpec(GO + r"(?:kommando)?torn(?:et)?", lambda m: GoTo("torn"), "gå tornet"),
]

phrases.register({
    "off.call_room": lambda d: f"{ru('Komandir, v tsentralnyj')}. Kapten, vakthavande. Ni behövs i centralen: "
    + {"alarm": "{who} larmar.", "suggestion": "{who} har ett förslag.",
       "telegram": "telegram från staben.", "ready": "klart till strid."}[d["why"]].format(who=d.get("who", "")),
})
phrases.register_ru({
    "off.call_room": lambda d: f"{R.CAPTAIN}, вахтенный. Просим в центральный.",
})


class RoomsMixin:
    """Platsen i `FirstOfficer`. Fälten är klassens standardvärden: en sparfil från före rummen läses som om
    kaptenen aldrig lämnat centralen."""
    scale_before: int | None = None         # tiden i centralen när kaptenen gick; None: han valde själv
    called_t: int | None = None             # vakthavandes senaste kallelse som inte är besvarad
    call_data: dict | None = None
    call_order: str | None = None           # förslaget kallelsen gäller: besvarat behövs han inte längre

    @property
    def away(self) -> bool:
        """Är kaptenen i en avdelning, borta från instrumenten? Inte i tornet när det går att se ut därifrån."""
        if self.captain_at == "central":
            return False
        return self.captain_at != "torn" or self.own.state.depth > PERISCOPE_DEPTH

    def _room_order(self, order: Order) -> bool:
        if not isinstance(order, GoTo):
            return False
        # med starpom i befäl är avdelning 2 hytten, där kaptenen vilar
        to = "cabin" if order.room == "kojer" and self.in_command else order.room
        if to == "central":
            return False
        if to != self.captain_at:
            self._walk(to)
        return True

    def _walk(self, to: str) -> None:
        was, self.captain_at = self.captain_at, to
        self.sleeping = False
        g = self.game
        if to == "central":
            self.called_t = self.call_data = self.call_order = None
        if self.in_command:                 # starpom har befälet: hyttens regler, men inte sömnens och mässens fart
            if was == "mess":
                g.set_time_scale(1, "hytten")
            elif g.time_scale > REST_SCALE:
                g.set_time_scale(REST_SCALE, "avdelningarna")
            return
        if self.away:
            if g.time_scale < REST_SCALE and self._calm():
                if self.scale_before is None:
                    self.scale_before = g.time_scale
                g.set_time_scale(REST_SCALE, "avdelningarna")
        elif self.scale_before is not None:
            if g.time_scale == REST_SCALE:
                g.set_time_scale(self.scale_before, "centralen")
            self.scale_before = None

    def _calm(self) -> bool:
        """Lugnt nog att låta tiden gå: ingen jakt, inga torpeder i vattnet, inget som läcker, brinner eller sänds, och
        inget som väntar på kaptenens svar."""
        from .torpedo_room import TorpedoRoom
        g, k, now, s = self.game, self.game.knowledge, self.now, self.own.sys
        if k.hunted(now) or now - k.torpedo_t <= TORPEDO_NEAR_S or now < k.torpedo_astern_until:
            return False
        try:
            if g.station(TorpedoRoom).in_water:
                return False
        except KeyError:
            pass
        return not (s.leak_rate > 0 or s.fire or s.transmit_until > now or
                    g.active_suggestion() or g.active_question())

    def _call_to_central(self, report) -> None:
        """Ett larm, beredskapen (inte för vårt eget anfall), ett förslag eller ett telegram medan kaptenen är borta: 1× och vakthavande kallar."""
        why = "telegram" if report.type in TELEGRAMS else "alarm" if report.alarm else \
            "suggestion" if report.kind == "suggest" and report.data.get("order") else \
            "ready" if report.type == "off.ready" and report.data.get("why") != "attack" else None
        if why is None or not self.away or self.in_command or report.type == "off.call_room" or \
                report.type in OWN_WORDS or self._asked_back(report):
            return
        self.game.set_time_scale(1, "vakthavande")
        again = self.called_t is not None and self.now - self.called_t < CALL_REPEAT_S
        if again and why != "alarm" and self._call_stands():
            return
        self.call_data = {"why": why, "who": report.speaker.split(" (")[0]}
        self.call_order = report.data.get("order") if report.kind == "suggest" else None
        if again:                           # lappen i rummet byts, men han ringer inte igen
            return
        self.called_t = self.now
        self.game.say(Role.OFFICER, "off.call_room", self.call_data, extra_delay=-1)

    def _asked_back(self, report) -> bool:
        """Frågar en station om ordern kaptenen nyss gav (`Station._ask`)? Frågan är hans egen."""
        return self.game.active_question() is not None and \
            any(st.confirm_type == report.type for st in self.game.stations)

    def _call_stands(self) -> bool:
        """Gäller kallelsen än: nyss given, och förslaget den gällde är inte besvarat eller tillbakadraget."""
        if self.called_t is None or self.now - self.called_t > CALL_SHOWN_S:
            return False
        sug = self.game.active_suggestion()
        return self.call_order is None or (sug is not None and sug[0] == self.call_order)

    def _room_items(self) -> list:
        if self.away and self._call_stands():
            return [rooms.Call(phrases.PHRASES["off.call_room"](self.call_data))]
        return []
