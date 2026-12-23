"""Medbåtarna på servern (M10.2, M10.3): hur många som är ute i ett hav, och när de går in och ut.

Botkaptenerna för sovjetiska båtar i haven så att de inte är tomma när det är få spelare. Havet själv: `sim/medbatar.py`.

- **Antalet** (`Crew.wanted`): spelarnas båtar i havet och medbåtarna är tillsammans `K114_MEDBATAR` + 1 (tre medbåtar åt en
  ensam kapten, ingen när fyra är ute). 0 stänger av dem. Bara i världens hav, aldrig i passen eller hamnen, och inte när
  havet eller världen snart är slut. Är ingen inne står havet stilla, och de med det.
- **Platserna:** en medbåt har aldrig en ägare (`Area.owners`), räknas inte bland de tolv kaptenerna, och går aldrig in på
  den sista lediga platsen. Behövs hennes plats tas den genast (`make_room`), före en frånvarande kaptens: helst en båt som ingen
  spelare hör, men en kapten får aldrig nej för en medbåts skull.
- **Ut** går de annars själva: staben kallar hem dem (`Room.staff_recall`). En som sänkts eller gått hem ersätts först efter
  `REPLACE_S`.
- **Lasten** (`Governor`, lobbyn): blir processorn full eller stegen sena sänks taket för medbåtarna i alla hav ett steg i
  taget, och höjs igen efter en lugn stund. Spelarnas båtar rörs aldrig.
- **Ärligt:** menyn, `/health`, `k114-admin` och händelseloggen har dem för sig (`medbatar`, `medbat`), aldrig som kaptener.
"""
from __future__ import annotations

import math
import os
import sys
import time
from typing import Any, Callable

from sim import medbatar as sea
from sim.area import AREAS
from sim.geo import distance

ENV = "K114_MEDBATAR"
DEFAULT = 3
MOST = 6
STEP_S = 10                     # speltid: så ofta ses antalet över
FIRST_S = 60                    # den första, så långt efter att kaptenen kom …
GAP_S = 5 * 60                  # … och så långt mellan två
REPLACE_S = 30 * 60             # speltid: så länge väntar staben med en ny efter en som sänkts eller gått hem
SURPLUS_S = 10 * 60             # så länge är de för många innan en kallas hem (en kapten som bara tittar in)
LAST_H = 6 * 3600               # inga nya så nära havets slut
ENDED_S = 3600.0                # verklig tid
CLOSE_NM = 6.0                  # så nära en spelare tas en medbåt inte bort om det finns en annan


def from_env() -> int:
    """Medbåtarna åt en ensam kapten, ur `K114_MEDBATAR` (0: av)."""
    try:
        return max(0, min(MOST, int(os.environ.get(ENV, "") or DEFAULT)))
    except ValueError:
        print(f"{ENV}: inget tal, {DEFAULT} gäller", file=sys.stderr, flush=True)
        return DEFAULT


class Crew:
    """Medbåtarna i ett område (`omrade.Area`). Inget sparas här: vilka som är ute står i havet (`Room.bots`)."""

    def __init__(self, area: Any, most: int) -> None:
        self.area = area
        self.most = most                        # åt en ensam kapten; 0: av
        self.cap: int | None = None             # lobbyns tak när lasten är hög (`Governor`)
        self._reset()

    def _reset(self) -> None:
        self.room = self.area.room
        self.next_poll = 0
        now = self.room.games[0].world.time
        self.next_in = now + (GAP_S if self.live() else FIRST_S)
        self.surplus_t: int | None = None
        self._out = {n for n, g in enumerate(self.room.games) if n in self.room.bots and g.over}

    # ------------------------------------------------------------------ läget
    def live(self) -> list[int]:
        """Platserna med en medbåt i havet."""
        return [n for n in sorted(self.room.bots) if not self.room.games[n].over and not self.room.seats[n].resting]

    def _going_home(self, n: int) -> bool:
        g = self.room.games[n]
        return g.scenario.theatre.assignment(g.boat).recalled

    def players(self) -> list[int]:
        """Platserna med en spelares båt i havet."""
        return [s.n for s, g in zip(self.room.seats, self.room.games) if s.claimed and not g.over and not s.resting]

    def free(self) -> list[int]:
        """Platserna en ny medbåt kan ta: först de lediga båtarna, sedan de som är slut (de får en ny båt), men en kapten har
        `ENDED_S` på sig att komma tillbaka och se sin patrulls slut."""
        area, now = self.area, time.time()
        room, away = self.room, self.room.games[0].scenario.theatre.names_away
        idle = [n for n, g in enumerate(room.games) if self.area.owners[n] is None and not g.over and n not in room.bots
                and room.seats[n].resting and g.scenario.boat_name not in away]
        done = [n for n, g in enumerate(room.games) if g.over and not room.seats[n].connected and room.seats[n].resting
                and (area.owners[n] is None or now - (area.seen[n] or 0.0) >= ENDED_S)]
        return idle + done

    def wanted(self) -> int:
        """Så många ska vara ute, den sista lediga platsen oräknad."""
        world = self.room.games[0].world
        most = self.most if self.cap is None else min(self.most, self.cap)
        theatre = self.room.games[0].scenario.theatre
        if theatre is not None and (here := AREAS[theatre.adef.key].staff_most) is not None:     # inte ur sparfilens områdesdefinition
            most = min(most, here)
        if most <= 0 or self.area.next_world is not None or theatre is None or theatre.world_ending or world.outcome is not None:
            return 0
        n = len(self.live())
        return max(0, min(most, self.most + 1 - len(self.players()), n + len(self.free()) - 1))

    def noticed(self, n: int) -> bool:
        """Hör, ser eller har någon spelare medbåten på plats n nära?"""
        b = self.room.games[n].boat
        return any(sea.held_by(self.room.games[p], b.id) for p in self.players()) or self._near(n) < CLOSE_NM

    def _near(self, n: int) -> float:
        b = self.room.games[n].boat.state
        return min((distance(b.x, b.y, (o := self.room.games[p].boat.state).x, o.y) for p in self.players()), default=math.inf)

    def _pick(self, among: list[int]) -> int:
        """Den som märks minst: ingen hör den, och den längst bort."""
        return max(among, key=lambda n: (not self.noticed(n), self._going_home(n), self._near(n), -n))

    # ------------------------------------------------------------------ steget
    def poll(self) -> None:
        """Efter varje steg (`Area.frame`)."""
        if self.area.room is not self.room:
            self._reset()                       # världen började om
        if not self.most and not self.room.bots:
            return
        now = self.room.games[0].world.time
        for n in sorted(self.room.bots):
            if self.room.games[n].over and n not in self._out:
                self._out.add(n)
                self._note(n, "slut", utfall=self.room.games[n].outcome_key())
                self.next_in = max(self.next_in, now + REPLACE_S)
        if now < self.next_poll or self.area.empty:
            return
        self.next_poll = now + STEP_S
        end = self.room.games[0].world.sea_end
        live, want = self.live(), self.wanted()
        staying = [n for n in live if not self._going_home(n)]
        if self.cap is not None and len(live) > max(want, 0) and len(live) > self.cap:     # lasten: genast, om ingen märker det
            unseen = [n for n in live if not self.noticed(n)]
            if unseen:
                self.take_out(self._pick(unseen), "last")
                return
        if len(staying) > want:
            self.surplus_t = now if self.surplus_t is None else self.surplus_t
            if now - self.surplus_t >= SURPLUS_S or want == 0:
                n = self._pick(staying)
                self.room.staff_recall(n)
                self._note(n, "hem")
                self.surplus_t = None
            return
        self.surplus_t = None
        if len(live) < want and now >= self.next_in and (end is None or now < end - LAST_H) and (free := self.free()):
            self.put_in(free[0])
            self.next_in = now + GAP_S

    def put_in(self, n: int) -> None:
        """En ny medbåt på den lediga platsen n."""
        from .omrade import renew_boat
        if self.room.games[n].over:
            renew_boat(self.room, n)
            self.area.owners[n] = self.area.seen[n] = None
        self._out.discard(n)
        g = self.room.games[n]
        self.room.staff_in(n, f"{self.room.seed}:{n}:{g.world.time}")
        self._note(n, "in")

    def take_out(self, n: int, why: str = "plats") -> None:
        """Medbåten på plats n ur havet genast."""
        self._out.add(n)
        self._note(n, "ut", skal=why)
        self.room.staff_out(n)

    def make_room(self) -> int | None:
        """En plats åt en kapten när ingen är ledig: medbåten som märks minst går. Platsen har sedan en båt som är slut."""
        if not (live := self.live()):
            return None
        n = self._pick(live)
        self.take_out(n)
        return n

    def _note(self, n: int, what: str, **more: Any) -> None:
        g = self.room.games[n]
        self.area.events.write("medbat", omrade=self.area.key, hav=int(g.world.time), bat=n, id=g.boat.id, vad=what,
                               ute=len(self.live()), **more)


# ---------------------------------------------------------------------- lasten
HIGH_CPU = 1.1                  # kärnor i alla hav tillsammans: däröver färre medbåtar (`CPUQuota` är 1,5) …
LOW_CPU = 0.85                  # … och därunder så småningom fler igen (en båt till i varje hav kostar ~0,15)
HIGH_LATE = 0.25                # andel av tiden som ett havs klocka ligger efter
SMOOTH = 0.15                   # utjämningen per puls (`omrade.BEAT_S`), lika uppåt och nedåt: medellasten, inte topparna
HOLD_S = 15.0                   # så länge ska det vara för mycket: en enstaka sen puls (sparandet, datorn) räknas inte
DOWN_S = 30.0                   # verklig tid mellan två steg ned
UP_S = 10 * 60.0                # … och så länge lugnt före ett steg upp, dubbelt efter varje bakslag
UP_MAX_S = 2 * 3600.0


class Meter:
    """Processens last mellan två pulser: processortiden, och hur länge klockan låg efter."""

    def __init__(self) -> None:
        self.t, self.cpu, self.late = time.monotonic(), time.process_time(), 0.0

    def gap(self, s: float) -> None:
        """Så lång tid mellan två varv i klockan."""
        self.late += max(0.0, s - 0.3)

    def read(self) -> dict[str, float]:
        t, cpu = time.monotonic(), time.process_time()
        dt = max(1e-3, t - self.t)
        out = {"cpu": round((cpu - self.cpu) / dt, 3), "sen": round(min(1.0, self.late / dt), 3)}
        self.t, self.cpu, self.late = t, cpu, 0.0
        return out


class Governor:
    """Lobbyns tak för medbåtarna i varje hav (None: inget). Läser processernas pulser."""

    def __init__(self, most: int, log: Callable[..., Any] | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self.most, self.cap, self.clock = most, None, clock
        self.log = log
        self.load: dict[str, dict[str, float]] = {}
        self.staff: dict[str, int] = {}
        self._changed = -math.inf
        self._calm: float | None = None
        self._high: float | None = None
        self._wait = UP_S

    def heard(self, key: str, beat: dict[str, float]) -> None:
        old = self.load.get(key)
        self.load[key] = {k: (o := (old or {}).get(k, 0.0)) + (v - o) * SMOOTH
                          for k in ("cpu", "sen") for v in (float(beat.get(k, 0.0)),)}
        self.staff[key] = int(beat.get("medbatar", 0))

    def closed(self, key: str) -> None:
        self.load.pop(key, None)
        self.staff.pop(key, None)

    @property
    def cpu(self) -> float:
        return sum(x["cpu"] for x in self.load.values())

    def step(self) -> bool:
        """Sant om taket ändrades."""
        now, late = self.clock(), max((x["sen"] for x in self.load.values()), default=0.0)
        cap = self.most if self.cap is None else self.cap
        out = max(self.staff.values(), default=0)
        if self.cpu > HIGH_CPU or late > HIGH_LATE:
            self._calm = None
            self._high = now if self._high is None else self._high
            if now - self._high >= HOLD_S and cap > 0 and out > 0 and now - self._changed >= DOWN_S:
                self._wait = min(UP_MAX_S, self._wait * 2) if self.cap is not None or self._changed > -math.inf else UP_S
                return self._set(max(0, min(cap, out) - 1), now, late)
            return False
        self._high = None
        if self.cap is None or self.cpu > LOW_CPU or late > HIGH_LATE / 2:
            self._calm = None
            return False
        self._calm = now if self._calm is None else self._calm
        if now - self._calm < self._wait:
            return False
        self._calm = None
        return self._set(cap + 1, now, late)

    def _set(self, cap: int, now: float, late: float) -> bool:
        self._changed = now
        self.cap = cap if cap < self.most else None
        print(f"medbåtarna: högst {cap} per hav (processor {self.cpu:.2f}, sena steg {late:.2f})", file=sys.stderr, flush=True)
        if self.log is not None:
            self.log("medbat_tak", tak=cap, cpu=round(self.cpu, 2), sen=round(late, 2))
        return True
