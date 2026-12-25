"""Omplaceringen genom omröstning (planens A4, mot missbruk; kaptenens beslut 2026-12-20): kaptenerna i ett område kan
begära att staben skickar en annan spelares båt till ett annat område.

Begäran går med radion vid nästa sambandstid (`sim/stations/radio/moves.py`). När den kommit fram frågar staben de andra
kaptenerna i området utom den utpekade. Den som begärt räknas som ett ja och frågas inte: annars kunde tre kaptener, det
minsta antalet, aldrig nå två ja. Efter `VOTE_S` i verklig tid, eller när alla som är kvar svarat, räcker minst `MIN_YES` ja och två
tredjedelar av svaren; den som inte svarar räknas inte. Ja-rösterna ska dessutom komma från minst `MIN_ADDRESSES` olika
nätadresser (kaptenens beslut 2026-12-22): två i samma hem får båda rösta, men behöver ett ja utifrån. Blir det nej händer
inget och ingen får veta något, inte heller varför (skälet står i händelseloggen). Den utpekade får aldrig veta om frågan,
bara ordern om det blir ja.

Adressen är lobbyns saltade hash (`Guard.address`: IPv4-adressen eller IPv6-nätet /64), samma som räknar båtarna per adress
(A1). Den tas när kaptenen ger ordern (`before`, `after`), så att den som sedan tappar förbindelsen eller byter nät räknas
rätt, och finns bara i minnet. Öppnas området igen medan en begäran väntar på sambandstiden gäller adressen när den kommer fram; en
okänd adress räknas inte som en egen.

Blir det ja säger området till lobbyn (ramen `m`), som spärrar kaptenen från området i `HOUR_S` (spärrlistan) och väljer
grannområdet; ordern kommer tillbaka (`Area.moves.go`), och båten går dit med överfarten (7.7).

Skydden: en begäran per kapten och timme, samma båt högst en gång i timmen, ingen begäran under de första `NEW_S` i
området, och den som själv är omplacerad varken begär eller röstar under sin timme (lobbyn säger det med `enter`). En
omröstning i taget: en begäran som kommer under en annan väntar tyst på sin tur (ett nej hade avslöjat den som pågår), och
faller om den som begärde omplaceras eller lämnar havet under tiden.
Allt står i områdets händelselogg, slaget `omplacering`. Tiderna sparas med området; en omröstning som pågår när området
stänger är avbruten.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from sim.orders import split_orders
from sim.stations.radio.common import RequestMove

from .handelser import short

VOTE_S = 600.0
HOUR_S = 3600.0
NEW_S = 900.0
MIN_CAPTAINS = 3
MIN_YES = 2
MIN_ADDRESSES = 2
TIMES = ("asked", "tried", "since")


@dataclass
class Vote:
    boat: str                           # den utpekade båtens namn
    target: str                         # … och dess ägare (SHA-256)
    by: str                             # den som begärde
    until: float
    asked: dict[str, int] = field(default_factory=dict)         # ägaren → platsen, de som frågats
    votes: dict[str, bool] = field(default_factory=dict)        # ägaren → svaret, också den som begärde (ja)
    addrs: dict[str, str | None] = field(default_factory=dict)  # ägaren → adressens hash när svaret gavs


def passes(votes) -> bool:
    """Räcker svaren? Minst `MIN_YES` ja, och minst två tredjedelar av dem som svarat."""
    yes = sum(votes)
    return yes >= MIN_YES and 3 * yes >= 2 * len(votes)


def apart(v: Vote) -> bool:
    """Kommer ja-rösterna från minst `MIN_ADDRESSES` olika nätadresser?"""
    return len({v.addrs.get(h) for h, yes in v.votes.items() if yes} - {None}) >= MIN_ADDRESSES


class Moves:
    """Omplaceringarna i ett område (`Area.moves`). Spelarna som ägarna i `Area.owners` (SHA-256)."""

    def __init__(self, area, clock=time.time) -> None:
        self.area, self.clock = area, clock
        self.asked: dict[str, float] = {}       # när kaptenen senast begärde
        self.tried: dict[str, float] = {}       # när kaptenens båt senast prövades
        self.since: dict[str, float] = {}       # när kaptenen kom in i området med en båt
        self.barred: dict[str, float] = {}      # de omplacerade, till när (lobbyn)
        self.vote: Vote | None = None
        self.waiting: list[tuple[str, str, str | None]] = []    # (vem, båten, adressen): begäran under en omröstning
        self.asked_from: dict[str, str | None] = {}     # adressen när kaptenen begärde, tills begäran är framme
        self.voted_from: dict[str, str | None] = {}     # … och när han svarade, tills svaret är läst

    # ------------------------------------------------------------------ sparfilen
    def state(self) -> dict:
        now = self.clock()
        return {"asked": {h: t for h, t in self.asked.items() if now - t < HOUR_S},
                "tried": {h: t for h, t in self.tried.items() if now - t < HOUR_S},
                "since": {h: t for h, t in self.since.items() if h in self.area.owners}}

    def load(self, state) -> None:
        """Ur sparfilen (en fil från före A4 har inget: alla räknas som gamla i området)."""
        for name in TIMES:
            rows = state.get(name) if isinstance(state, dict) else None
            if isinstance(rows, dict):
                setattr(self, name, {h: float(t) for h, t in rows.items() if isinstance(t, (int, float))})

    def opened(self) -> None:
        """Området har öppnats ur en fil: en fråga från en omröstning som avbröts när det stängde gäller inte."""
        from sim.stations.radio import RadioStation
        for n, g in enumerate(self.area.room.games):
            if g.station(RadioStation)._staff_ask is not None:
                self.area.room.staff_question(n, None)

    def restart(self) -> None:
        """Världen börjar om: omröstningen gällde den gamla."""
        self.vote, self.waiting, self.since = None, [], {}
        self.asked_from, self.voted_from = {}, {}

    # ------------------------------------------------------------------ kaptenerna
    def entered(self, n: int, first: bool, barred: float | None) -> None:
        """Kaptenen på plats n är inne; first: med en ny båt, eller en som kom med överfarten. barred: omplacerad till dess."""
        h = self.area.owners[n]
        if first:
            self.since.setdefault(h, self.clock())
        if barred is not None:
            self.barred[h] = barred

    def _seat(self, h: str) -> int | None:
        """Platsen där ägaren har en båt i havet."""
        return next((n for n, o in enumerate(self.area.owners) if o == h and not self.area.room.games[n].over), None)

    def _captains(self) -> list[int]:
        room = self.area.room
        return [s.n for s in room.seats if s.connected and not room.games[s.n].over and self.area.owners[s.n]]

    def _named(self, boat: str) -> int | None:
        return next((n for n in self._captains() if self.area.room.games[n].scenario.boat_name == boat), None)

    def _is_barred(self, h: str) -> bool:
        return self.clock() < self.barred.get(h, 0.0)

    def _recent(self, times: dict[str, float], h: str, within: float) -> bool:
        return h in times and self.clock() - times[h] < within

    def _target_reason(self, h: str, boat: str) -> str | None:
        """Varför staben inte prövar båten nu, eller None."""
        n = self._named(boat)
        # Den som sover i hytten (`Seat.dozing`) svarar inte och är ingen av de tre, om han inte är den utpekade eller den som begär.
        seats = self.area.room.seats
        captains = [m for m in self._captains() if m == n or self.area.owners[m] == h or not seats[m].dozing]
        if len(captains) < MIN_CAPTAINS:
            return "fa"
        if n is None:
            return "okand"
        target = self.area.owners[n]
        if target == h:
            return "sjalv"
        return "provad" if self._recent(self.tried, target, HOUR_S) else None

    def _waited_reason(self, h: str) -> str | None:
        """Varför en begäran som väntat på sin tur inte längre gäller: den som begärde kan ha blivit omplacerad eller
        lämnat havet under tiden."""
        if self._is_barred(h):
            return "omplacerad"
        return "borta" if self._seat(h) is None else None

    def reason(self, n: int, boat: str) -> str | None:
        """Varför kaptenen på plats n inte får begära att `boat` omplaceras (`radio.moves.REFUSED`), eller None."""
        h = self.area.owners[n]
        if self._is_barred(h):
            return "omplacerad"
        if self._recent(self.since, h, NEW_S):
            return "ny"
        if self._recent(self.asked, h, HOUR_S):
            return "timme"
        return self._target_reason(h, boat)

    def _orders(self, n: int) -> tuple[str | None, bool | None]:
        """Begäran och svaret som väntar i radion på plats n."""
        from sim.stations.radio import RadioStation
        r = self.area.room.games[n].station(RadioStation)
        return r._move, r._vote

    def after(self, n: int, had: tuple[str | None, bool | None], addr: str | None) -> None:
        """Ordern är given (`had`: det `before` gav): blev det en begäran eller ett svar gäller adressen den kom från."""
        h = self.area.owners[n]
        for now, then, table in zip(self._orders(n), had, (self.asked_from, self.voted_from)):
            if now is not None and then is None:
                table[h] = addr

    def before(self, n: int, text: str) -> tuple[str | None, bool | None]:
        """Kaptenen på plats n ger ordern `text`: är det en begäran får radion serverns besked först. Också ett `ja` på
        "Menade ni begär omplacering …?". Ger det som redan väntade i radion, till `after`."""
        had = self._orders(n)
        g = self.area.room.games[n]
        waiting = g.active_suggestion()
        texts = [t for t in (text, g.active_question(), waiting[0] if waiting else None) if t and "omplac" in t.lower()]
        for part in (p for t in texts for p in split_orders(t)):
            order = g.registry.parse(part)
            if isinstance(order, RequestMove) and order.boat is not None:
                self.area.room.move_rule(n, self.reason(n, order.boat) or "")
                break
        return had

    # ------------------------------------------------------------------ omröstningen
    def _log(self, vad: str, h: str, addr: str | None = None, **more) -> None:
        """En rad i händelseloggen: vem (`h`) och hans adress (`addr`, annars den han är inne från)."""
        area = self.area
        n = self._seat(h)
        addr = addr or (area.addr_of(n) if n is not None else None)
        area.events.write("omplacering", omrade=area.key, hav=int(area.room.games[0].world.time), vad=vad, bat=n,
                          spelare=short(h), adress=short(addr), **more)

    def _aimed(self, h: str | None) -> dict:
        n = self._seat(h) if h is not None else None
        return {"mot": short(h), "mot_adress": short(self.area.addr_of(n)) if n is not None else None}

    def poll(self) -> list[tuple[int, str, str]]:
        """Efter varje steg: begäran och svaren som kommit fram, och beslutet. Ramen `m` till lobbyn när det blev ja."""
        if self.since:
            self.since = {h: t for h, t in self.since.items() if h in self.area.owners}
        for table in (self.asked_from, self.voted_from):
            for h in [h for h in table if h not in self.area.owners]:
                del table[h]
        for n in range(len(self.area.owners)):
            boat, answer = self.area.room.staff_inbox(n)
            h = self.area.owners[n]
            if h is None:
                continue
            if boat is not None:
                self._requested(n, h, boat)
            if answer is not None:
                self._answered(h, answer, self.voted_from.pop(h, None))
        out = []
        if self.vote is not None:
            v = self.vote
            if self._seat(v.target) is None:                # han har lämnat området själv, eller patrullen är slut
                self._close()
                self._log("utfall", v.by, avbruten=True, **self._aimed(v.target))
            elif self.clock() >= v.until or all(h in v.votes for h in v.asked if self._seat(h) is not None):
                out = self._decide(v)
        while self.vote is None and self.waiting:
            h, boat, addr = self.waiting.pop(0)
            why = self._waited_reason(h) or self._target_reason(h, boat)
            if why is not None:
                self._log("begaran", h, nekad=why)
            else:
                self._start(h, boat, addr)
        return out

    def _requested(self, n: int, h: str, boat: str) -> None:
        """En begäran är framme hos staben. Reglerna prövas igen: det kan ha gått en timme sedan kaptenen gav ordern."""
        why = self.reason(n, boat)
        addr = self.asked_from.pop(h, None) or self.area.addr_of(n)     # området kan ha öppnats igen sedan han begärde
        aimed = self._named(boat)
        self._log("begaran", h, addr, nekad=why, **self._aimed(self.area.owners[aimed] if aimed is not None else None))
        if why is None:
            self.asked[h] = self.clock()
            self.waiting.append((h, boat, addr))

    def _start(self, h: str, boat: str, addr: str | None) -> None:
        area = self.area
        aimed = self._named(boat)
        target = area.owners[aimed]
        self.tried[target] = self.clock()
        self.vote = v = Vote(boat, target, h, self.clock() + VOTE_S, votes={h: True}, addrs={h: addr})
        for n in self._captains():
            who = area.owners[n]
            if who not in (h, target) and not self._is_barred(who):
                v.asked[who] = n
                area.room.staff_question(n, boat)

    def _answered(self, h: str, yes: bool, addr: str | None) -> None:
        v = self.vote
        if v is None or h not in v.asked or h in v.votes:
            return
        v.votes[h], v.addrs[h] = yes, addr
        self._log("rost", h, addr, svar="ja" if yes else "nej", **self._aimed(v.target))

    def _close(self) -> None:
        """Frågan är inte längre öppen hos dem som inte svarat."""
        v, self.vote = self.vote, None
        for h, n in v.asked.items():
            if h not in v.votes and self.area.owners[n] == h:
                self.area.room.staff_question(n, None)

    def _decide(self, v: Vote) -> list[tuple[int, str, str]]:
        self._close()
        yes = sum(v.votes.values())
        enough, two = passes(v.votes.values()), apart(v)
        ok = enough and two
        self._log("utfall", v.by, ja=yes, nej=len(v.votes) - yes, fragade=len(v.asked), omplaceras=ok,
                  skal=None if ok else "samma_adress" if enough else "roster", **self._aimed(v.target))
        if not ok:
            return []
        self.barred[v.target] = self.clock() + HOUR_S       # han röstar inte medan han är på väg ut
        return [(-1, "m", json.dumps({"spelare": v.target}))]

    def go(self, h: str, to: str, until: float) -> None:
        """Lobbyn har spärrat kaptenen och valt området: båten går dit."""
        n = self._seat(h)
        if n is None:
            return
        self._log("utford", h, till=to)
        self.area.room.move_out(n, to, until)
