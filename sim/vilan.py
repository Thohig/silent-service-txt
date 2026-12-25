"""Uppdraget när båten har vilat (L8): fristen står still, eller så är målet borta. Sanning, bara i haven med en epok.

`WorldTheatre` ärver delen genom `uppdrag.TaskingMixin`. En båt vars kapten är borta vilar utanför havet (`Sea.rest`) medan de andra
spelar. Bara den tiden räknas: medan starpom för båten går den som vanligt, och fristen med den.

- **Uppdrag som bara gäller den egna båten** (`PAUSED`): för varje steg båten vilar flyttas fristen lika långt (`_rest_task`:
  `Assignment.rested_s`, och `Task.t_done`), högst till havets slut. `told_t` rörs inte: det båten sänt och fotograferat före vilan
  räknas ur den, och slutrapporten säger när ordern gavs. Platsen hålls inte åt båten (`busy_places`): de som spelar
  går före. En vila till, eller en omstart av servern mitt i, lägger bara till.
- **Mål som rör sig** väntar inte. Inspelningen hör dit: fristen är Polarisbåtens passage. Det första uppdragets fartyg
  (`forsta.py`) också: det går förbi, och kaptenen kan be om uppdraget igen (`första uppdraget`). Gemensamma uppdrag och övningsduellen
  också: där får kamraten inte vänta på en vilande båt.
- **Väckningen** (`woken`, ur `Sea.wake`): är målet borta, eller tiden slut, är uppdraget `BROKEN` (aldrig "missad"; "borta" om en
  annan båt sänkte målet), och staben ger ett nytt så snart starpom lämnat över (`Assignment.entry`,
  `PassageStation.back`). Annars säger starpom fristen som gäller nu.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .dispatch import ICE_REPORT_NM
from .duellen import DUEL, EXERCISE, TAIL
from .geo import distance
from .isuppdrag import ICE, ICE_GRACE_S, ICE_SEEN_NM, wide_lead
from .theatre import FOTO_MAX_S, STEP_S, TASK_MAX_S, Task

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

# slagen vars frist står still (`uppdrag.POST` och `LIGHTS` med sina namn: `uppdrag` importerar den här filen)
PAUSED = ("foto", "spaning", ICE, "bevakning", "fyrar")
BROKEN = "avbruten"             # uppdragets slut i slutrapporten: båten vilade medan målet gick förbi
REST_LEFT_S = 30 * 60           # mindre tid kvar än så för ett mål som rör sig: det hinner båten inte
FOLLOW_LOST_NM = 24.0           # fartyget i `följ` så långt bort är borta …
HUNT_LOST_NM = 12.0             # … jagarna som kom mot oss …
TAIL_LOST_NM = 4.0              # … och ubåten akter om oss
REST_REACH_S = 4 * 3600         # konvojen, styrkan och fraktfartyget: borta om båten inte når dem på så lång tid


class RestTaskMixin:
    """Del av `uppdrag.TaskingMixin`."""

    def _paused(self, boat_id: str, a: Assignment) -> bool:
        """Står fristen still medan båten vilar?"""
        t = a.task
        return t is not None and a.told_t is not None and t.kind in PAUSED and not self._in_pair(boat_id, t) \
            and (t.origin is None or t.kind == PAUSED[3])      # målet ur en rapport (RA1) går vidare

    def _in_pair(self, boat_id: str, t: Task) -> bool:
        """Hör uppdraget till ett gemensamt (KM2)?"""
        p = self._pair_of(boat_id)
        return p is not None and p.tasks.get(boat_id) == t.n

    def _due(self, a: Assignment, shot: bool = False) -> int | None:
        """När fristen går ut (simtid), så som uppdraget avgörs (`_judge_for`, `_judge_own`, `norska.py`, `samarbete.py`).
        `shot`: båten har fotograferat fraktfartyget (`_freight_shot`)."""
        from .forsta import FIRST, FIRST_MAX_S
        from .norska import DUEL_MAX_S, TAIL_MAX_S
        from .samarbete import DECOY, DECOY_MAX_S, SPOT, SPOT_MAX_S
        from .svaret import SENT_MAX_S
        from .uppdrag import (
            FOLLOW,
            FOLLOW_MAX_S,
            FREIGHT,
            FREIGHT_GONE_S,
            FREIGHT_MAX_S,
            HUNT_MAX_S,
            HUNTED,
            LIGHTS,
            LINE,
            LINE_MAX_S,
            POST,
            POST_MAX_S,
            RECORD,
        )
        t = a.task
        if t.origin is not None and t.kind != POST:
            return a.told_t + SENT_MAX_S
        if t.kind in (RECORD, LIGHTS):
            return t.t_done
        if t.kind == ICE:
            return t.t_done - ICE_GRACE_S
        span = {"foto": FOTO_MAX_S, "spaning": TASK_MAX_S, "anfall": TASK_MAX_S, FOLLOW: FOLLOW_MAX_S, LINE: LINE_MAX_S,
                FREIGHT: FREIGHT_MAX_S if shot else FREIGHT_GONE_S, HUNTED: HUNT_MAX_S, POST: POST_MAX_S, TAIL: TAIL_MAX_S,
                DUEL: DUEL_MAX_S, SPOT: SPOT_MAX_S, DECOY: DECOY_MAX_S, FIRST: FIRST_MAX_S}.get(t.kind)
        if span is None:
            return None
        due = a.told_t + a.rested_s + span
        return min(due, t.t_done) if t.kind in ("foto", POST) and t.t_done is not None else due

    def _rest_task(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Ett steg i vila (`_staff`): fristen flyttas lika långt, högst till havets slut."""
        if world.epoch is None or not self._paused(boat.id, a) or a.task.result is not None:
            return
        end = world.sea_end
        if end is not None and (self._due(a) or 0) + STEP_S > end:
            return
        a.rested_s += STEP_S
        if a.task.t_done is not None:
            a.task.t_done += STEP_S

    def woken(self, world: World, boat: OwnShip) -> dict | None:
        """Båten är tillbaka i havet ur vilan (`Sea.wake`): det starpom säger om uppdraget, eller None utan ett.
        `gone`: varför det inte gäller längre ("target", "time", "ice"), och `new`: staben ger ett nytt nu. Annars `due`: fristen."""
        a = self.assignment(boat)
        if world.epoch is None or a.task is None or a.told_t is None or a.task.kind == EXERCISE:
            return None
        from .uppdrag import FREIGHT
        t, word = a.task, {"n": a.n, "kind": a.task.kind}
        why = self._lost(world, boat, a)
        if why is None:                     # det som är gjort räknas, och "missad" blir det aldrig för att kaptenen var borta
            self._judge_for(world, boat, a)
            if a.task is t:
                due = self._due(a, t.kind == FREIGHT and bool(self._freight_shot(world, a)))
                return {**word, "due": due, "place": self._paused(boat.id, a)} if due is not None else None
            if a.done[-1]["result"] not in ("missad", "borta"):
                return None
            why = "target"
            if a.done[-1]["result"] == "missad":    # "borta": en annan båt sänkte målet, och det står kvar i slutrapporten
                a.done[-1]["result"] = BROKEN       # samma post som i `mission["war_tasks"]`
                t.result = BROKEN if t.result == "missad" else t.result
        else:
            self._resolve_for(world, a, BROKEN)
        new = not (a.recalled or a.recall_queued or a.transfer is not None or a.bound is not None or self.world_ending
                   or self._recall_due_for(world, boat) or self._pair_of(boat.id) is not None)
        if new:                             # som när en båt går in: ordern så snart starpom lämnat över (`standing_orders`)
            a.entry = True
        return {**word, "gone": why, "new": new}

    def _lost(self, world: World, boat: OwnShip, a: Assignment) -> str | None:
        """Varför uppdraget inte går att göra längre, eller None."""
        from .uppdrag import FOLLOW, FREIGHT, HUNTED, LIGHTS, LINE, RECORD
        t, now, o = a.task, world.time, boat.state
        near = min((distance(o.x, o.y, v.state.x, v.state.y) for v in t.targets if not v.sunk and v in world.contacts), default=None)
        if t.kind in (HUNTED, TAIL):        # de tappade oss när vi vilade: det är ingen seger
            return "target" if near is None or near > (TAIL_LOST_NM if t.kind == TAIL else HUNT_LOST_NM) else None
        if t.kind == RECORD:
            return "target" if t.result is not None or self._too_late(world, t, (o.x, o.y), now) else None
        if t.kind == LIGHTS:                # bara i mörker
            while t.t_done > now and not self._night(world, t.t_done):
                t.t_done -= 900
            return "time" if t.t_done - now < REST_LEFT_S else None
        if t.kind == ICE:                   # isen har drivit: finns det någon råk vid platsen än?
            ice, r = world.env.ice, ICE_REPORT_NM - ICE_SEEN_NM
            spots = [t.at, *((t.at[0] + r * math.sin(math.radians(b)), t.at[1] + r * math.cos(math.radians(b))) for b in range(0, 360, 45))]
            return "ice" if ice is not None and all(wide_lead(ice, *p) is None for p in spots) else None
        if t.origin is not None and t.kind != PAUSED[3]:        # ur en annan båts rapport (RA1)
            left = self._due(a) - now
            return "target" if left < REST_LEFT_S or self._reach(world, t, (o.x, o.y), now, REST_REACH_S) is None else None
        if t.targets and all(v.sunk for v in t.targets):
            return None                     # avgörs som vanligt
        if t.result == "borta":
            return "target"
        shot = t.kind == FREIGHT and bool(self._freight_shot(world, a))
        if not self._paused(boat.id, a) and (due := self._due(a, shot)) is not None and due - now < REST_LEFT_S:
            return "time" if t.kind == LINE else "target"
        if t.kind == FOLLOW and (near is None or near > FOLLOW_LOST_NM):
            return "target"
        if shot:
            return None                     # bilden är tagen: bara rapporten är kvar
        if t.kind in ("anfall", "spaning", FREIGHT) and self._reach(world, t, (o.x, o.y), now, REST_REACH_S) is None:
            return "target"
        return None
