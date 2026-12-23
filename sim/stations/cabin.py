"""Kaptenens hytt (H1): avdelning 2, där kaptenen leder patrullen medan starpom för båten.

`gå hytten` (`gå 2`, `starpom har befälet`): starpom har alltid befälet när kaptenen är i hytten, och `gå centralen` ger
det tillbaka. Härifrån går tiden till en vald händelse (`SpoolTo`): `tid till samband`, `tid till målet`,
`tid till kontakt`, `tid till 04:30`. Den går i `SPOOL_SCALE`, saktar `SLOW_S` före händelsen och är 1× `STOP_S` före
den, aldrig efter. Fara tar kaptenen till centralen i 1× som förut (`FirstOfficer._wake`), och då är valet borta. En fråga
ringer i 1×, och `fortsätt` tar upp valet igen. Allt annat nytt är en lapp på skrivbordet (`_note`), och tiden går.

Flera kaptener i havet: rummets takt är den lägsta (`Room.scale`), som förut; valet gäller bara den egna önskan.
Kunskap: sambandstiderna står i ordern, avståndet till målet är navigatörens, kontakterna är plottets.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .. import phrases
from .. import russian as R
from ..fmt import clock
from ..orders import CommandSpec, Order, Unknown
from .directives import words as directive_words

SPOOL_SCALE = 60        # tiden till en vald händelse
NEAR_SCALE = 10         # … när den är nära
SLOW_S = 300            # så långt före saktar tiden
STOP_S = 60             # och så långt före är den 1×
NOTES_MAX = 8           # lapparna på skrivbordet: de äldsta försvinner
PASSED_NM = 0.5         # så mycket längre bort än som närmast: vi kommer inte närmare målet


@dataclass(frozen=True)
class SpoolTo(Order):
    """Låt tiden gå till en händelse: window, goal, contact eller clock (`clock_s` efter midnatt)."""
    what: str
    clock_s: int = 0


@dataclass(frozen=True)
class SpoolOn(Order):
    """Tiden går vidare mot det kaptenen valde, efter en fråga."""


@dataclass(frozen=True)
class Spool:
    """Det valda. t: sekunden det händer (None: målet eller kontakten). known: kontakterna när valet gjordes.
    nearest: som närmast målet hittills. paused: en fråga har avbrutit."""
    what: str
    t: int | None = None
    name: str = ""
    known: tuple[str, ...] = ()
    nearest: float | None = None
    paused: bool = False


def _clock(m: re.Match) -> Order:
    h, mi = int(m[1]), int(m[2])
    if not (h < 24 and mi < 60):
        return Unknown("", "klockslaget som tt:mm, t.ex. tid till 04:30")
    return SpoolTo("clock", h * 3600 + mi * 60)


TO = r"(?:låt tiden gå|lat tiden ga|tid|tiden) (?:till|tills) "
COMMANDS = [
    CommandSpec(TO + r"(?:(?:nästa |nasta )?samband(?:et|stid|stiden|stillfället|stillfallet)?)", lambda m: SpoolTo("window"),
                "tid till samband (målet, kontakt, 04:30; i hytten)"),
    CommandSpec(TO + r"(?:målet|malet|mål|mal|vi är framme|vi ar framme)", lambda m: SpoolTo("goal")),
    CommandSpec(TO + r"(?:nästa |nasta )?kontakt(?:en)?", lambda m: SpoolTo("contact")),
    CommandSpec(TO + r"(?:klockan |kl\.? )?(\d{1,2})[:.](\d{2})", _clock),
    CommandSpec(r"fortsätt|fortsatt|(?:låt tiden gå|lat tiden ga|tiden) vidare", lambda m: SpoolOn(), "fortsätt"),
]


def spool_words(s: Spool, clock_str) -> str:
    """Valet i ord: "till sambandet 04:30"."""
    return {"window": lambda: f"till sambandet {clock_str(s.t)[:5]}", "clock": lambda: f"till {clock_str(s.t)[:5]}",
            "goal": lambda: f"till målet ({s.name})", "contact": lambda: "till nästa kontakt"}[s.what]()


REFUSED = {
    "not_here": "Det väljer ni i hytten (gå hytten).",
    "ringing": "Telefonen ringer (svara).",
    "danger": "Inte nu, kapten. Vi har fienden över oss.",
    "no_window": "Ordern har inga fler sambandstider.",
    "no_goal": "Navigatören har inget mål att gå mot.",
    "still": "Vi ligger stilla, så vi kommer inte fram till målet.",
    "nothing": "Ni har inte valt något att låta tiden gå till.",
}
phrases.register({
    "cabin.spool": lambda d: f"Uppfattat, kapten. Jag låter er vara {d['until']}.",
    "cabin.refused": lambda d: f"Kapten, starpom. {REFUSED[d['why']]}",
    "cabin.reached": lambda d: "Kapten, starpom. " + {
        "window": f"Det är strax sambandstid, klockan {d.get('clock')}.",
        "clock": f"Klockan är snart {d.get('clock')}.",
        "goal": f"Vi är strax framme vid {d.get('name')}.",
        "goal_off": f"Vi går inte längre mot {d.get('name')}.",
        "goal_missed": f"Vi kommer inte närmare {d.get('name')} på den här kursen.",
        "contact": f"Vi har en ny kontakt, {d.get('name')}.",
    }[d["what"]],
})
phrases.register_ru({
    "cabin.spool": lambda d: "Есть. Если что, позвоню.",
    "cabin.refused": lambda d: f"{R.CAPTAIN}, старпом. Выполнить не могу.",
    "cabin.reached": lambda d: f"{R.CAPTAIN}, старпом. Время.",
})


class CabinMixin:
    """Hytten i `FirstOfficer`. Fälten är klassens standardvärden, så att äldre sparfiler läses utan migrering."""
    spool: Spool | None = None
    notes: tuple[tuple[int, str], ...] = ()     # lapparna: (när, texten), den nyaste sist
    _settle: bool = False                       # läst ur en sparfil där kaptenen var i mässen eller vid kojerna

    def load_state(self, state: dict) -> None:
        """Mässen och kojerna finns inte längre: den som var där är i hytten, och starpom har befälet."""
        super().load_state(state)
        if self.captain_at in ("mess", "kojer"):
            self._settle = not self.in_command
            self.captain_at, self.in_command = "cabin", True

    # --- order ----------------------------------------------------------------
    def _cabin_order(self, order: Order) -> bool:
        match order:
            case SpoolTo():
                why = self._no_spool()
                new = None if why else self._new_spool(order)
                if isinstance(new, Spool):
                    self._start_spool(new)
                else:
                    self.say("cabin.refused", {"why": why or new})
            case SpoolOn():
                why = self._no_spool() or ("nothing" if self.spool is None else None)
                if why:
                    self.say("cabin.refused", {"why": why})
                else:
                    self._start_spool(Spool(**{**self.spool.__dict__, "paused": False}))
            case _:
                return False
        return True

    def _no_spool(self) -> str | None:
        k = self.game.knowledge
        if not self.in_command or self.captain_at != "cabin":
            return "not_here"
        if self.ring_t is not None:
            return "ringing"
        return "danger" if k.hunted(self.now) or self.now < k.torpedo_astern_until or self.now - k.torpedo_t <= 60 else None

    def _new_spool(self, o: SpoolTo) -> Spool | str:
        now = self.now
        if o.what == "clock":
            t = o.clock_s - self.game.start_clock % 86400
            while t <= now:
                t += 86400
            return Spool("clock", t)
        if o.what == "window":
            radio = self._radio()
            t = next((w for w in sorted(radio.windows) if w > now + STOP_S), None) if radio is not None else None
            return "no_window" if t is None else Spool("window", t)
        if o.what == "goal":
            goal = self._goal()
            if goal is None:
                return "no_goal"
            return "still" if goal[2] is None else Spool("goal", name=goal[0], nearest=goal[1])
        return Spool("contact", known=tuple(t.designation for t in self.game.knowledge.tracks.values()))

    def _goal(self) -> tuple[str, float, float | None] | None:
        nav = self._nav()
        return nav.goal_left() if nav is not None else None

    def _start_spool(self, s: Spool) -> None:
        self.spool = s
        self.sleeping = False
        self.say("cabin.spool", {"until": spool_words(s, self.game.clock_str)}, kind="ack", extra_delay=-1)
        self._spool_step()

    # --- tiden ------------------------------------------------------------------
    def _spool_step(self) -> None:
        """Varje sekund: hur fort får tiden gå, och är vi där?"""
        s = self.spool
        if s is None or s.paused:
            return
        left: float | None = None
        if s.t is not None:
            left = s.t - self.now
        elif s.what == "contact":
            new = next((t for t in self.game.knowledge.tracks.values() if t.held and t.designation not in s.known), None)
            if new is not None:
                self._reached({"what": "contact", "name": new.designation})
                return
        else:
            goal = self._goal()
            if goal is None or goal[0] != s.name:
                self._reached({"what": "goal_off", "name": s.name})
                return
            _, dist, left = goal
            if dist > (s.nearest or dist) + PASSED_NM:
                self._reached({"what": "goal_missed", "name": s.name})
                return
            if s.nearest is None or dist < s.nearest:
                self.spool = s = Spool(**{**s.__dict__, "nearest": dist})
        if left is not None and left <= STOP_S:
            self._reached({"what": s.what, "name": s.name,
                           "clock": clock(self.game.start_clock + s.t)[:5] if s.t is not None else ""})
            return
        self.game.set_time_scale(NEAR_SCALE if left is not None and left <= SLOW_S else SPOOL_SCALE, "hytten")

    def _reached(self, d: dict) -> None:
        self.spool = None
        self.game.set_time_scale(1, "hytten")
        self.say("cabin.reached", d, extra_delay=-1)

    def _pause_spool(self) -> None:
        """En fråga: tiden står på 1× tills kaptenen säger `fortsätt`."""
        if self.spool is not None:
            self.spool = Spool(**{**self.spool.__dict__, "paused": True})

    # --- lapparna -----------------------------------------------------------------
    def _note(self, text: str) -> None:
        if text and (not self.notes or self.notes[-1][1] != text):
            self.notes = (*self.notes, (self.now, text))[-NOTES_MAX:]

    def _cabin_fields(self) -> dict:
        """Skrivbordet i statusen, som rena värden: en sida laddad före H1 känner inga nya klasser."""
        s = self.spool
        return {"spool": spool_words(s, self.game.clock_str) if s is not None else None,
                "spool_paused": s is not None and s.paused,
                "directives": directive_words(self.directives),
                "notes": tuple((self.game.clock_str(t)[:5], text) for t, text in self.notes) if self.in_command else ()}

    def _cabin_update(self) -> None:
        if self._settle:
            self._settle = False
            self._mark_seen()           # det kaptenen visste när han satt i mässen eller vid kojerna
        self._spool_step()
