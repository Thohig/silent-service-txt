"""Tiden i ett delat hav (KM4): varför havet går långsammare eller fortare än kaptenen valt, och frågan om fortare tid.

Takten är rummets (`net.Room.scale`): den lägsta någon kapten valt. Här står bara vem som håller den, med båtens namn och ett av
skälen `jagad`, `vald`, `delat` (taket med flera båtar) och `framst` (havet ligger främst i världen). Aldrig var båten är.

Frågan (`be om tid`) går till de båtar som håller takten, och bara när ett ja verkligen höjer den: är en av dem jagad, eller är det ett
tak som gäller, finns ingen fråga. Ingen ombeds om mer än taken tillåter (`_wanted`). De svarar `tid ja` eller `tid nej` med en knapp; ja ger
deras egen order om tiden, nej och tystnad ändrar inget. En fråga i taget i havet och högst var `ASK_GAP_S`: ingen tvingas och ingen
tjatas på. Orden går som order över nätet men når aldrig båten, som `fel`. Allt är i verklig tid (`Room.real_s`) och sparas inte.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .en.order import svensk_order

if TYPE_CHECKING:
    from .net import Room

ASK, YES, NO = "be om tid", "tid ja", "tid nej"
ASK_GAP_S = 300.0       # så ofta får någon i havet fråga
ANSWER_S = 60.0         # så länge står frågan
SHOWN_S = 20.0          # … och så länge står svaret för den som frågade
MOST = 10               # fortare än så ber ingen om
HUNTED, CHOSEN, SHARED, LEADS = "jagad", "vald", "delat", "framst"
LIFTED, SILENT = "lyft", "tyst"     # varför havet går fortare än kaptenen valt (planens A3, `net.Room.scale`)


def tempo_text(order: str) -> str | None:
    """`be om tid`, `tid ja` eller `tid nej` (också på engelska, `en/order.py`), eller None: en vanlig order."""
    t = " ".join(order.lower().split())
    t = t if t in (ASK, YES, NO) else svensk_order(t) or t
    return t if t in (ASK, YES, NO) else None


@dataclass
class Asked:
    """En fråga: plats `by` vill ha tid `scale`; platserna som ska svara, och deras svar."""
    by: int
    scale: int
    t: float
    to: tuple[int, ...]
    answers: dict[int, bool] = field(default_factory=dict)
    done_t: float | None = None


class Tempo:
    def __init__(self, room: Room) -> None:
        self.room = room
        self.asked: Asked | None = None
        self.last_t = -ASK_GAP_S

    # ------------------------------------------------------------------ varför
    def hunted(self, n: int) -> bool:
        g = self.room.games[n]
        return not g.over and g.knowledge.hunted(g.now)

    def _occupied(self, n: int) -> bool:
        """Kan hon inte svara på frågan nu? Jagad, i hytten med telefonen ringande, eller med ett eget val av tid som går
        (`tid till …`): ett ja hade strukit valet utan ett ord."""
        from .stations.starpom import FirstOfficer
        xo = self.room.games[n].station(FirstOfficer)
        return self.hunted(n) or xo.ring_t is not None or xo.spool is not None and not xo.spool.paused

    def _cap(self) -> tuple[int, str] | None:
        """Det lägsta taket som gäller nu, och skälet."""
        room = self.room
        caps = [(room.world_cap, LEADS)] if room.world_cap is not None else []
        if room.shared_cap is not None and room.in_sea - room.staff_n > 1:      # som `Room.scale`: medbåtarna räknas inte
            caps.append((room.shared_cap, SHARED))
        return min(caps, key=lambda c: c[0], default=None)

    def _wanted(self, n: int) -> int:
        """Takten kaptenen på plats n valt, som högst så hög som havet kan gå."""
        own, cap = self.room.games[n].time_scale, self._cap()
        return own if cap is None else min(own, cap[0])

    def _holding(self, n: int) -> list[int]:
        """De andra kaptenerna vars takt är den som havet går i, medan plats n vill högre och taken tillåter det."""
        scale = self.room.scale()
        return [s.n for s, g in self.room._captains() if s.n != n and g.time_scale <= scale < self._wanted(n)]

    def why(self, n: int) -> dict[str, Any] | None:
        """Varför havet går långsammare än kaptenen på plats n valt: {skal, batar}, eller None."""
        room, g = self.room, self.room.games[n]
        scale = room.scale()
        if g.over or room.seats[n].resting or not room.seats[n].connected or g.time_scale <= scale:
            return None
        if held := self._holding(n):
            hunted = [i for i in held if self.hunted(i)]
            return {"skal": HUNTED if hunted else CHOSEN, "batar": [room.seats[i].name for i in hunted or held]}
        cap = self._cap()
        return {"skal": cap[1], "batar": []} if cap is not None and scale == cap[0] else None

    def faster(self, n: int) -> str | None:
        """Varför havet går fortare än kaptenen på plats n valt, eller None: han har ensam hållit det nere för länge (`LIFTED`), eller
        räknas inte, för att han inte gett någon order på ett tag (`SILENT`). Aldrig vem som vill gå fortare."""
        room, g = self.room, self.room.games[n]
        if g.over or room.seats[n].resting or not room.seats[n].connected or g.time_scale >= room.scale():
            return None
        if room.seats[n].lifted:
            return LIFTED
        return SILENT if all(s.n != n for s, _ in room._captains()) else None

    # ------------------------------------------------------------------ frågan
    def _wait_s(self) -> float:
        return max(0.0, self.last_t + ASK_GAP_S - self.room.real_s)

    def _open(self) -> Asked | None:
        a = self.asked
        return a if a is not None and a.done_t is None else None

    def can_ask(self, n: int) -> bool:
        held = self._holding(n)
        return self._open() is None and self._wait_s() <= 0 and bool(held) and not any(self._occupied(i) for i in held) \
            and self.room.scale() < MOST

    def order(self, n: int, text: str) -> None:
        """Kaptenen på plats n frågar eller svarar. Det som inte går gör inget: knappen finns bara när det går."""
        a = self._open()
        if text == ASK:
            if self.can_ask(n):
                self.asked = Asked(n, min(self._wanted(n), MOST), self.room.real_s, tuple(self._holding(n)))
                self.last_t = self.room.real_s
        elif a is not None and n in a.to and n not in a.answers and not self._occupied(n):
            a.answers[n] = text == YES
            if text == YES and self.room.games[n].time_scale < a.scale:
                self.room.record(n, "order", f"tid {a.scale}")      # hans egen order, i journalen som en skriven
                self.room.games[n].command(f"tid {a.scale}")
                self.room.seats[n].order_real = self.room.real_s
            if len(a.answers) == len(a.to) or text == NO:           # ett nej räcker: då går det inte fortare
                a.done_t = self.room.real_s

    def tend(self) -> None:
        """Varje steg: frågan faller när tiden är ute, när den som frågade gått eller bytt takt, och när ingen kvar kan svara."""
        a = self.asked
        if a is None:
            return
        now, room = self.room.real_s, self.room
        if a.done_t is not None:
            if now - a.done_t >= SHOWN_S:
                self.asked = None
            return
        if not room.seats[a.by].connected or room.games[a.by].over or room.games[a.by].time_scale < a.scale:
            self.asked = None
            return
        left = [i for i in a.to if i not in a.answers and room.seats[i].connected and not room.games[i].over and not self._occupied(i)]
        if now - a.t >= ANSWER_S or not left:
            a.done_t = now

    def view(self, n: int) -> dict[str, Any]:
        """Det plats n ser, i sändningens `s.takt`: varför (långsammare: `skal`, fortare: `fortare`), om hon kan fråga, frågan till henne, och svaret på hennes egen."""
        out: dict[str, Any] = {}
        if (why := self.why(n)) is not None:
            out = {**why, "fragbar": self.can_ask(n)}
        elif (faster := self.faster(n)) is not None:
            out = {"fortare": faster}
        a = self.asked
        if a is None:
            return out
        if a.by == n:
            no = [self.room.seats[i].name for i, yes in a.answers.items() if not yes]
            silent = [self.room.seats[i].name for i in a.to if i not in a.answers]
            out["svar"] = {"lage": "vantar" if a.done_t is None else "nej" if no else "tyst" if silent else "ja", "batar": no or silent}
        elif a.done_t is None and n in a.to and n not in a.answers and not self._occupied(n):
            out["fraga"] = {"bat": self.room.seats[a.by].name, "tid": a.scale}
        return out
