"""Stabens uppdrag i världen (M9, 9.2, `docs/PLAN_VARLDEN_D3.md`): fördelningen, den som kommer in, och takten. Sanning.

`WorldTheatre` ärver delen här. Den gäller bara haven med en epok (servern): i scenarierna är allt som förut.

- **Fördelningen** (`_pick`). Ett uppdrag i taget per båt, och aldrig samma mål åt två (`_taken`). Vid ett sambandstillfälle får
  en båt utan uppdrag alltid ett: helst en av kalenderns rörelser som den når på `PACE_REACH_S`, annars i tur och ordning ett
  upplägg runt båten (9.1, högst ett per `SETUP_EVERY_S`), ett av Karibiens uppdrag (9.3, nedan), att **följa** ett av fiendens örlogsfartyg som redan är i närheten
  (inte under isen), eller att **bevaka** en post vid en led. Inget anfall i fred och kris.
- **Karibiens uppdrag** (9.3). **Fraktfartyget**: ett av de sovjetiska på väg mot Kuba (`traffic.MerchantAI.soviet`), i dagsljus, ska
  fotograferas och rapporteras; klart när båda är gjorda för samma fartyg, vilket av dem det än är. **Linjen** (kris och krig):
  en jagare på karantän- eller blockadlinjen rapporteras (`kuba`); är linjen långt borta läggs scenariots jagare ut.
  **Jagad** (kris och krig, aldrig som första order): `jagad`s två jagare kommer mot båten; klart när ingen haft den på
  `HUNT_QUIET_S` (regeln i `goals.ShakeGoal`, per båt, också i ytläge). Ankarplatsen och konvojen är uppläggen från 9.1.
- **Den som kommer in** (`_entry_task`) får sin order genast (`WorldTheatre.standing_orders`), aldrig ett anfall. Platsen
  (`busy_places`) ligger långt från de andras pågående uppdrag.
- **Begäran** (`begär uppdrag`): en kapten som är ensam i havet får välja slag, och staben svarar inom någon minut om
  antennen är uppe. Är flera inne är det staben som fördelar.
- **Takten** (`_pace`): en båt som varit utan kontakt och uppdrag i `EMPTY_S` får ett handelsfartyg mot sig, under isen ubåten på
  väg till drivstationen. Bevakningen räknas inte som ett uppdrag här: på posten ska något komma. Att båten hör något vet
  havet av sonar (`mission["contact_t"]`); staben i spelet får aldrig veta det.

Uppdragen i `OWN_KINDS` är båtens egna rörelser: de lägger inget i havet och försvinner med uppdraget.
All slump kommer ur egna strömmar.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .entities import Vessel
from .entry import neighbours
from .epok import PEACE
from .geo import bearing_to, distance
from .radiogram import RadioMessage, second_place
from .ship import ShipState
from .theatre import STEP_S, Task, _compass
from .traffic import MerchantAI, soviet_ai, soviet_name

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

FOLLOW, POST = "följ", "bevakning"
FREIGHT, LINE, HUNTED = "frakt", "linjen", "jagad"      # Karibiens (9.3)
OWN_KINDS = (FOLLOW, POST, FREIGHT, LINE, HUNTED)
FREIGHT_MAX_S = 3 * 3600        # inte fotograferat och rapporterat på så lång tid: missat …
FREIGHT_GONE_S = 2 * 3600       # … och utan foto redan här: det har gått förbi, och en ny order är bättre än tystnad
FREIGHT_SIGMA_NM = 1.0
FREIGHT_NM = (9.0, 13.0)        # det är så långt bort när ordern ges …
FREIGHT_OFF_NM = 5.0            # … och går förbi högst så långt från stabens bild av båten
FREIGHT_SIDE_DEG = 25.0
FREIGHT_LIGHT_S = 75 * 60       # dagsljus minst så länge till
LINE_MAX_S = 4 * 3600           # en jakt på vägen tar sin tid
LINE_SIGMA_NM = 1.5
LINE_NEAR_NM = 15.0             # en rapporterad jagare så nära stabens läge hör till linjen
HUNT_QUIET_S = 20 * 60          # ingen har haft båten på så lång tid …
HUNT_MISSED_S = 60 * 60         # … eller så lång tid efter ordern om de aldrig fick den: undkommen
HUNT_MAX_S = 3 * 3600
SHIP_WAY = {"transit": "på väg mot Kuba", "stopped": "stoppat", "homeward": "på väg hem"}
PACE_REACH_S = 3600             # rörelserna högst så långt bort i patrullfart
SETUP_EVERY_S = 3 * 3600        # högst ett nytt upplägg per båt och så lång tid
FOLLOW_NM = 12.0                # fartyget att följa så här nära stabens bild av båten
FOLLOW_MAX_S = 3 * 3600         # inte rapporterat på så lång tid: missat
FOLLOW_SIGMA_NM = 1.5
FOLLOW_WORDS = {"destroyer": "AMERIKANSK JAGARE", "patrol": "PATRULLBÅT"}
POST_NM = (3.0, 6.0)            # posten så här långt från båten
POST_NEAR_NM = 5.0              # så nära är båten på posten (ombord räknar de 3,5 efter besticket, `radio.common`)
POST_S = 3600                   # så länge på posten: genomfört
POST_MAX_S = 4 * 3600           # så länge gäller ordern
POST_DEPTH_M = 60.0
POST_SIGMA_NM = 0.3
APART_NM = 15.0                 # så långt mellan två båtars uppdrag (i de små haven en fjärdedel av havet)
EMPTY_S = 20 * 60               # så länge utan kontakt och uppdrag; fartyget hörs då inom ungefär 30 min
EMPTY_AGAIN_S = 5 * 60          # rymdes inget: nytt försök
ICE_SETUP_S = 4 * 3600          # under isen: högst en ubåt till drivstationen per så lång tid
PACE_STEP_S = 60
TRADER_NM = (8.0, 10.0)         # handelsfartyget börjar så här långt bort …
TRADER_PASS_NM = (1.0, 3.0)     # … och går förbi så här nära
TRADER_KN = (10.0, 14.0)
TRADER_DEPTH_M = 15.0
TRADER_CLEAR_NM = 5.0           # inte så här nära en annan båt när det dyker upp
LANE_PASS_NM = 5.0              # en led så här nära båten: fartyget går på den
TRIES = 60


@dataclass(frozen=True)
class Busy:
    """En plats där det pågår något, med `state` som en båt (`entry.place` läser den)."""
    state: ShipState


@dataclass(frozen=True)
class TaskReply:
    """Stabens nej på kaptenens begäran om ett uppdrag: bara text."""
    text: str


class TaskingMixin:
    """Uppdragen, som `campaign.WorldTheatre` ärver."""

    # ------------------------------------------------------------------ fördelningen
    @staticmethod
    def _at_sea(world: World, boat_id: str) -> bool:
        return any(b.id == boat_id and not b.sunk for b in world.all_boats) and world.boat_outcome(boat_id) is None

    def _taken(self, world: World, t: Task, boat: OwnShip) -> bool:
        """Har en annan båt till sjöss rörelsen, eller ett av dess fartyg (den följer konvojens eskort), som uppdrag? Bara i
        haven med en epok."""
        if world.epoch is None:
            return False
        ids = self._ship_ids(t)
        return any(a.task is not None and (a.task is t or not ids.isdisjoint(self._ship_ids(a.task)))
                   and bid != boat.id and self._at_sea(world, bid) for bid, a in self.assignments.items())

    @staticmethod
    def _ship_ids(t: Task) -> set[str]:
        """Fartygen i en rörelse, målen och eskorten."""
        return {v.id for v in (*t.targets, *t.vessels)}

    def busy_places(self, world: World, boat: OwnShip) -> list[Busy]:
        """Där de andra båtarnas uppdrag pågår."""
        out = []
        for bid, a in self.assignments.items():
            if bid == boat.id or a.task is None or a.task.result is not None or not self._at_sea(world, bid):
                continue
            plan = self._plan(a.task)
            if plan is not None:
                out.append(Busy(ShipState(x=plan[0], y=plan[1], course=plan[2], speed=plan[3])))
        return out

    def _apart(self) -> float:
        return min(APART_NM, self.area / 4)

    def _pick(self, world: World, boat: OwnShip, a: Assignment, want: str | None = None, attack: bool = True) -> Task | None:
        """Nästa uppdrag åt båten (`want`: slaget kaptenen begärt; `attack`: får det vara ett anfall)."""
        kinds = (want,) if want is not None else ("anfall", "spaning", "foto")
        if not attack or not self.at_war:
            kinds = tuple(k for k in kinds if k != "anfall")
        t = self._choose(world, boat, a, kinds) if kinds else None
        if t is not None:
            a.last = t.kind
            return t
        crisis = world.epoch is not None and world.epoch.phase != PEACE
        ways = [(FREIGHT, lambda: self._freight_task(world, boat, a) if want in (None, "foto") else None),
                (LINE, lambda: self._line_task(world, boat, a) if want in (None, "spaning") and crisis else None),
                ("upplägg", lambda: self._setup_task(world, boat, kinds, asked=want is not None)),
                (HUNTED, lambda: self._hunted_task(world, boat) if want is None and attack and crisis else None),
                (FOLLOW, lambda: self._follow_task(world, boat, a) if want in (None, "spaning") else None),
                (POST, lambda: self._post_task(world, boat, a) if want in (None, POST) else None)]
        # inte samma sak två gånger i rad om det går, och det som var längst sedan först
        ways.sort(key=lambda w: (w[0] == a.last, self._given_n(boat, w[0])))
        for name, make in ways:
            if (t := make()) is not None:
                a.last = name
                return t
        return None

    def _given_n(self, boat: OwnShip, way: str) -> int:
        """Numret på det senaste uppdraget av slaget som båten fått (0: inget)."""
        return max((t.n for t in self.tasks if t.boat == boat.id and t.kind not in ("jagare", "jaktubåt")
                    and way == ("upplägg" if t.setup else t.kind)), default=0)

    @staticmethod
    def _give(a: Assignment, t: Task) -> None:
        a.n += 1
        a.task, a.told_t, a.post_s, a.had, a.free = t, None, 0, False, False
        a.given.append(t.n)
        a.queue.append(t)

    def _entry_task(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Ordern åt den som går in, aldrig ett anfall. Inte på genomresa eller hemkallad. Den väljs, och styrkan läggs ut, först
        när ordern ges (`_staff` väljer inget så länge `entry` gäller): låg styrkan ute under rundturen och manöverprovet avbröt dess pingar dem."""
        if world.epoch is None or self.world_ending or a.recall_queued or a.recalled or a.bound is not None \
                or a.transfer is not None or a.task is not None:
            return
        if (t := self._pick(world, boat, a, attack=False)) is not None:
            self._give(a, t)

    def _setup_task(self, world: World, boat: OwnShip, kinds: tuple[str, ...], asked: bool = False) -> Task | None:
        """Ett av scenariernas upplägg runt båten (9.1), av de slag staben kan ge."""
        from .scenario.varldsupplagg import SETUPS, lay_out, possible
        if not asked and world.time - self.setup_t.get(boat.id, -10**9) < SETUP_EVERY_S:
            return None
        keys = [k for k in possible(self, world, boat) if SETUPS[k].kind in kinds]
        random.Random(f"uppdrag:{boat.id}:{world.time}").shuffle(keys)
        for key in keys:
            if (t := lay_out(self, world, boat, key)) is not None:
                self.setup_t[boat.id] = world.time
                return t
        return None

    def _follow_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """Närmaste fientliga örlogsfartyg i närheten som ingen annan båt har. Inte under isen: ubåten är för tyst för att
        följas, och rapporten kräver en öppning (mätt 2026-12-23: ja-boten klarade ingen av 23)."""
        if self.under_ice:
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        others = self._others_ships(world, boat)
        reserved = {v.id for t in self.tasks if self._reserved(world, t, boat) for v in t.vessels}
        leaving = {id(ai.vessel) for ai in self._leaving_ais()}
        had = self._had_ships(boat, FOLLOW)
        near = [(distance(x, y, v.state.x, v.state.y), v.id, v) for v in world.enemy_ships
                if v.kind in FOLLOW_WORDS and not v.sunk and v.id not in others | reserved | had and id(v) not in leaving
                and self._inside(v.state.x, v.state.y, 0.0)]
        near = [e for e in near if e[0] <= FOLLOW_NM]
        if not near:
            return None
        return self._own(world, boat, FOLLOW, [min(near)[2]], world.time + FOLLOW_MAX_S + PACE_REACH_S)

    def _others_ships(self, world: World, boat: OwnShip) -> set[str]:
        """Fartygen i de andra båtarnas uppdrag."""
        return {i for b, o in self.assignments.items() if b != boat.id and o.task is not None and self._at_sea(world, b)
                for i in self._ship_ids(o.task)}

    def _had_ships(self, boat: OwnShip, kind: str) -> set[str]:
        return {v.id for t in self.tasks if t.kind == kind and t.boat == boat.id for v in t.targets}

    # ------------------------------------------------------------------ Karibiens uppdrag (9.3)
    def _freight_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """Ett sovjetiskt fraktfartyg som passerar nära båten medan det är dag (flaggan och namnet ska gå att se): ett av dem
        som redan är på väg, annars kommer ett till, så länge Moskva inte beordrat dem att vända."""
        now = world.time
        if self.under_ice or not all(world.env.daylight(t) for t in (now, now + FREIGHT_LIGHT_S)) or not self._soviet_lanes():
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        not_these = self._others_ships(world, boat) | self._had_ships(boat, FREIGHT)
        near = []
        for ai in world.ais:
            if not isinstance(ai, MerchantAI) or not ai.soviet or ai.state not in SHIP_WAY or ai.vessel.sunk \
                    or ai.vessel.id in not_these:
                continue
            s = ai.vessel.state
            c = math.radians(s.course)
            ahead = (x - s.x) * math.sin(c) + (y - s.y) * math.cos(c)
            off = abs((x - s.x) * math.cos(c) - (y - s.y) * math.sin(c))
            if ai.state == "stopped":
                ahead, off = 0.0, distance(x, y, s.x, s.y)
            if 0.0 <= ahead <= FREIGHT_NM[1] + 2.0 and off <= FREIGHT_OFF_NM and (ahead >= FREIGHT_NM[0] or ai.state == "stopped"):
                near.append((ahead + off, ai.vessel.id, ai.vessel))
        v = min(near)[2] if near else self._send_freighter(world, boat)
        return None if v is None else self._own(world, boat, FREIGHT, [v], now + FREIGHT_MAX_S + PACE_REACH_S)

    def _soviet_lanes(self) -> list:
        traffic = self.adef.traffic if self.adef is not None else None
        return [lane for lane in traffic.lanes if lane.soviet >= 1.0] if traffic is not None else []

    def _send_freighter(self, world: World, boat: OwnShip) -> Vessel | None:
        """Ett fraktfartyg till på väg mot Kuba, åt det håll de sovjetiska lederna går och förbi båten."""
        if self.soviet_turned or any(getattr(s, "soviet_turned", False) for s in world.spawners):
            return None
        rng = random.Random(f"frakt:{boat.id}:{world.time}:{boat.state.x:.4f}:{boat.state.y:.4f}")
        lane = rng.choice(self._soviet_lanes())
        way = self._line_past(world, boat, rng, FREIGHT_NM, bearing_to(*lane.end, *lane.start))
        return None if way is None else self._sail_past(world, rng, way, lane.speed, soviet=True)

    def _line_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        x, y, _ = self._staff_picture(world, boat, a)
        not_these = self._others_ships(world, boat) | self._had_ships(boat, LINE)
        near = [(d, v.id, v) for g in self.pickets for v in g.vessels if not v.sunk and v.id not in not_these
                and self._inside(v.state.x, v.state.y, 0.0) and (d := distance(x, y, v.state.x, v.state.y)) <= FOLLOW_NM]
        v = min(near)[2] if near else None
        if v is None:                       # linjen är långt borta: en av dess jagare i kvadraten kring oss, som i `kuba`
            setup = self._lay_out(world, boat, "karantän") if self.line is not None else None
            if setup is None:
                return None
            v = setup.targets[0]
        return self._own(world, boat, LINE, [v], world.time + LINE_MAX_S + PACE_REACH_S, (v.state.x, v.state.y))

    def _hunted_task(self, world: World, boat: OwnShip) -> Task | None:
        setup = self._lay_out(world, boat, "jagade")
        return None if setup is None else \
            self._own(world, boat, HUNTED, list(setup.targets), world.time + HUNT_MAX_S + PACE_REACH_S)

    def _lay_out(self, world: World, boat: OwnShip, key: str) -> Task | None:
        """Ett upplägg som styrkan i ett av båtens egna uppdrag, inom samma takt som de andra (`SETUP_EVERY_S`)."""
        from .scenario.varldsupplagg import lay_out
        if world.time - self.setup_t.get(boat.id, -10**9) < SETUP_EVERY_S:
            return None
        if (t := lay_out(self, world, boat, key)) is not None:
            self.setup_t[boat.id] = world.time
        return t

    def _own(self, world: World, boat: OwnShip, kind: str, targets: list[Vessel], until: int,
             at: tuple[float, float] | None = None) -> Task:
        from .campaign import NAME
        n = len(self.tasks) + 1
        t = Task(n, kind, f"{NAME[kind]} {n}", world.time, targets, [], [], [], boat=boat.id, at=at)
        t.t_done = until
        self.tasks.append(t)
        return t

    def _deep(self, world: World, x: float, y: float, depth_m: float) -> bool:
        sb = world.env.seabed
        return sb is None or float(sb.depth_at(x, y)) >= depth_m

    def _post_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """En post vid en led (under isen, eller långt från lederna, i öppet vatten), långt från de andra båtarna."""
        x, y, _ = self._staff_picture(world, boat, a)
        rng = random.Random(f"post:{boat.id}:{world.time}")
        others = [*(b.state for b in neighbours(world, boat)), *(p.state for p in self.busy_places(world, boat))]
        lanes = [p for lane in self._lanes() for p in _along(lane)]
        rng.shuffle(lanes)
        ring = []
        for _ in range(TRIES):
            r, b = rng.uniform(*POST_NM), math.radians(rng.uniform(0.0, 360.0))
            ring.append((x + r * math.sin(b), y + r * math.cos(b)))
        for px, py in [*lanes, *ring]:
            if POST_NM[0] <= distance(x, y, px, py) <= POST_NM[1] and self._inside(px, py, -1.0) \
                    and self._deep(world, px, py, POST_DEPTH_M) \
                    and all(distance(px, py, s.x, s.y) >= self._apart() for s in others):
                return self._own(world, boat, POST, [], world.time + POST_MAX_S + PACE_REACH_S, (px, py))
        return None

    def _lanes(self) -> list[tuple[tuple[float, float], ...]]:
        traffic = self.adef.traffic if self.adef is not None else None
        return [(lane.start, *lane.via, lane.end) for lane in traffic.lanes] if traffic is not None else []

    # ------------------------------------------------------------------ avgörandet
    def _judge_own(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Följandet är klart när en rapport bär fartyget; bevakningen när båten rapporterat en kontakt från posten eller
        legat där i `POST_S`."""
        task, now = a.task, world.time
        sent = [r for r in world.mission.get("report_truth", []) if r["t"] >= a.told_t and r.get("boat", boat.id) == boat.id]
        if task.kind == FOLLOW:
            ids = {v.id for v in task.targets}
            if any(c.get("id") in ids for r in sent for c in r["contacts"]):
                self._resolve_for(world, a, "rapporterad")
            elif now - a.told_t >= FOLLOW_MAX_S:
                self._resolve_for(world, a, "missad")
            return
        if task.kind == FREIGHT:
            self._judge_freight(world, boat, a, sent)
            return
        if task.kind == LINE:
            ids = {v.id for v in world.enemy_ships if v.kind == "destroyer"
                   and distance(v.state.x, v.state.y, *task.at) <= LINE_NEAR_NM} | {v.id for v in task.targets}
            if any(c.get("id") in ids for r in sent for c in r["contacts"]):
                self._resolve_for(world, a, "rapporterad")
            elif now - a.told_t >= LINE_MAX_S:
                self._resolve_for(world, a, "missad")
            return
        if task.kind == HUNTED:
            hunted = any(world._hunting_us(ai, boat=boat) for ai in world.ais)
            if hunted:
                a.post_s, a.had = 0, True
            else:
                a.post_s += STEP_S
            gone = not any(v in world.contacts for v in task.targets if not v.sunk)     # de har lämnat havet
            if a.post_s >= (HUNT_QUIET_S if a.had else HUNT_MISSED_S) or gone and not hunted:
                self._resolve_for(world, a, "undkom")
            elif now - a.told_t >= HUNT_MAX_S:
                self._resolve_for(world, a, "missad")
            return
        if distance(boat.state.x, boat.state.y, *task.at) <= POST_NEAR_NM:
            a.post_s += STEP_S
        if any(r["contacts"] and distance(r["pos"][0], r["pos"][1], *task.at) <= POST_NEAR_NM + r["pos"][2]
               for r in sent if "pos" in r):
            self._resolve_for(world, a, "rapporterad")
        elif a.post_s >= POST_S:
            self._resolve_for(world, a, "genomförd")
        elif now - a.told_t >= POST_MAX_S:
            self._resolve_for(world, a, "missad")

    def _judge_freight(self, world: World, boat: OwnShip, a: Assignment, sent: list[dict]) -> None:
        """Klart när båten fotograferat ett sovjetiskt fraktfartyg och sedan rapporterat det: vilket det än var."""
        shot = {p["id"]: p["t"] for p in world.mission.get("ship_photos", [])
                if p["boat"] == boat.id and p["t"] >= a.told_t}
        done = next((c["id"] for r in sent for c in r["contacts"] if r["t"] >= shot.get(c.get("id"), 10**9)), None)
        if done is None:
            if world.time - a.told_t >= (FREIGHT_MAX_S if shot else FREIGHT_GONE_S):
                self._resolve_for(world, a, "missad")
            return
        v = next((v for v in world.contacts if v.id == done), None)
        ai = soviet_ai(world, v) if v is not None else None
        self._resolve_for(world, a, "rapporterad")
        if ai is not None:                  # till slutrapporten: vilket det var, och vad det gjorde då
            a.done[-1]["name"] = f"fraktfartyget {soviet_name(ai)}, {SHIP_WAY.get(ai.state, 'framme')} {a.done[-1]['n']}"

    def _line_word(self) -> str:
        return "BLOCKADLINJEN" if self.at_war else "KARANTÄNLINJEN"

    def _own_message(self, world: World, boat: OwnShip, a: Assignment, t: Task) -> RadioMessage | None:
        """Telegrammet om ett följande eller en bevakning, räknat från stabens bild av båtens läge."""
        plan = self._plan(t)
        if t.result is not None or plan is None:
            return None
        mx, my, course, speed = plan
        ox, oy, words = self._origin(world, boat, a)
        head = f"FRÅN HUVUDSTABEN. UPPGIFT {a.n}. "

        def at(x: float, y: float) -> str:
            return f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        if t.kind == POST:
            what = "LYSSNA EFTER AMERIKANSKA UBÅTAR OCH RAPPORTERA DEM." if self.under_ice \
                else "RAPPORTERA FARTYGEN SOM PASSERAR."
            fire = "FIENDENS ÖRLOGSFARTYG FÅR ANGRIPAS." if self.at_war else "ANFALL FÅR INTE SKE."
            until = self._clock(min(world.time + POST_MAX_S, t.t_done or 10**9))
            return RadioMessage(head + f"GÅ TILL EN POST {at(mx, my)} OCH BEVAKA DEN EN TIMME, SENAST KL {until}. {what} {fire}",
                                {"tasks": ("rapport", POST)}, (t.name, mx, my, POST_SIGMA_NM, world.time))
        rng = random.Random(f"{t.n}:{world.time}")          # samma telegram vid samma tid
        if t.kind == HUNTED:
            return self._hunted_message(world, t, rng, head, at, (ox, oy))
        sig = {FREIGHT: FREIGHT_SIGMA_NM, LINE: LINE_SIGMA_NM}.get(t.kind, FOLLOW_SIGMA_NM)
        mx, my = mx + rng.gauss(0, sig), my + rng.gauss(0, sig)
        clock, wp = self._clock(world.time), (t.name, mx, my, sig, world.time)
        if t.kind == LINE:
            fire = "DE FÅR ANGRIPAS NÄR RAPPORTEN ÄR SÄND." if self.at_war else "ANFALL FÅR INTE SKE."
            return RadioMessage(
                head + f"AMERIKANSKA JAGARE BEVAKAR {self._line_word()}. EN AV DEM LÅG KL {clock} {at(mx, my)}. "
                f"NÄRMA ER UTAN ATT UPPTÄCKAS OCH RAPPORTERA LÄGE, KURS OCH FART. {fire}",
                {"tasks": ("rapport", LINE), "report_requested": True}, wp)
        c10, v1 = int(round(course / 10.0) * 10) % 360, int(round(speed))
        moving = f"KL {clock} {at(mx, my)}, KURS CIRKA {c10:03d}, FART {v1} KNOP"
        motion = (float(c10), float(v1))
        if t.kind == FREIGHT:
            what = "OM DE GÅR FRAM" if self.line is None else f"VILKA SOM PASSERAT {self._line_word()} OCH VILKA SOM VÄNT"
            still = f"KL {clock} {at(mx, my)}, STILLALIGGANDE" if v1 < 2 else moving
            return RadioMessage(
                head + f"STABEN VILL VETA OM DE SOVJETISKA FRAKTFARTYGEN MOT KUBA, {what}. ETT AV DEM {still}. "
                "FOTOGRAFERA DET GENOM PERISKOPET, HELST I DAGSLJUS, OCH RAPPORTERA KURS OCH FART, OCH NAMNET OM DET GÅR ATT LÄSA. ANFALL FÅR INTE SKE.",
                {"tasks": ("rapport", FREIGHT), "report_requested": True}, wp, motion)
        fire = "DEN FÅR ANGRIPAS NÄR RAPPORTEN ÄR SÄND." if self.at_war else "ANFALL FÅR INTE SKE."
        return RadioMessage(
            head + f"{FOLLOW_WORDS[t.targets[0].kind]} KL {self._clock(world.time)} {at(mx, my)}, KURS CIRKA {c10:03d}, "
            f"FART {v1} KNOP. FÖLJ DEN UTAN ATT UPPTÄCKAS OCH RAPPORTERA DESS KURS OCH FART. {fire}",
            {"tasks": ("rapport", FOLLOW), "report_requested": True}, (t.name, mx, my, FOLLOW_SIGMA_NM, world.time),
            (float(c10), float(v1)))

    def _hunted_message(self, world: World, t: Task, rng: random.Random, head: str, at: Any,
                        origin: tuple[float, float]) -> RadioMessage:
        """Jagarna var för sig, den närmaste först: de kommer från var sitt håll, och mitt emellan dem finns ingen."""
        seen = []
        for v in (v for v in t.targets if not v.sunk):
            x, y = v.state.x + rng.gauss(0, FOLLOW_SIGMA_NM), v.state.y + rng.gauss(0, FOLLOW_SIGMA_NM)
            c10, kn = int(round(v.state.course / 10.0) * 10) % 360, int(round(v.state.speed))
            seen.append((distance(*origin, x, y), x, y, c10, kn))
        seen.sort()
        words = [f"{at(x, y)}, KURS CIRKA {c10:03d}, FART {kn} KNOP" for _, x, y, c10, kn in seen]
        names = (t.name, second_place(t.name))
        places = [((name, x, y, FOLLOW_SIGMA_NM, world.time), (float(c10), float(kn)))
                  for name, (_, x, y, c10, kn) in zip(names, seen)]
        fire = "FARTYGEN FÅR ANGRIPAS." if self.at_war else "ANFALL FÅR INTE SKE."
        clock = self._clock(world.time)
        where = f"KL {clock}: EN {words[0]}, OCH EN {words[1]}" if len(words) > 1 else f"EN KL {clock} {words[0]}"
        return RadioMessage(
            head + f"AMERIKANSKA JAGARE ÄR PÅ VÄG MOT ERT LÄGE. {where}. TA ER UNDAN, SKAKA AV DEM OCH SÄND INTE "
            f"FÖRRÄN NI ÄR FRIA. {fire}", {"tasks": (HUNTED,)}, *places[0], also=places[1] if len(places) > 1 else None)

    # ------------------------------------------------------------------ begäran
    def _read_task_requests(self, world: World) -> None:
        """Kaptenernas begäran om ett uppdrag, sända med radion (`mission["task_requests"]`)."""
        asked = world.mission.get("task_requests", [])
        for r in asked[self._task_asked_n:]:
            if r["boat"] in self.assignments:
                self.assignments[r["boat"]].asked_task = r["want"]
        self._task_asked_n = len(asked)

    def _answer_task(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Svaret: ett uppdrag av slaget (tomt: vilket som helst), eller nej med skälet."""
        want, a.asked_task = a.asked_task or None, None
        if (why := self._no_task(world, boat, a, want)) is not None:
            a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. NYTT UPPDRAG AVSLÅS. {why}"))
            return
        if a.task is not None and a.told_t is None:
            return                              # ligger redan i kön: det är svaret
        # en pågående bevakning får bytas, men först när det finns något att byta till
        old, last = a.task, a.last
        if old is not None:
            a.last = POST
        t = self._pick(world, boat, a, want)
        if t is None:
            a.last = last
            a.queue.append(TaskReply("FRÅN HUVUDSTABEN. NYTT UPPDRAG AVSLÅS. INGET SÅDANT INOM RÄCKHÅLL FÖR ER."))
            return
        if old is not None:
            self._resolve_for(world, a, "utbytt")
        self._give(a, t)

    def _no_task(self, world: World, boat: OwnShip, a: Assignment, want: str | None) -> str | None:
        if a.recalled or "recall" in a.queue:
            return "NI ÄR HEMKALLADE."
        if a.transfer is not None or a.bound is not None or self.world_ending:
            return "TIDIGARE ORDER GÄLLER."
        if sum(1 for b in world.boats if self._at_sea(world, b.id)) > 1:
            return "STABEN FÖRDELAR UPPDRAGEN NÄR FLERA AV VÅRA BÅTAR ÄR I OMRÅDET."
        if want == "anfall" and not self.at_war:
            return "ANFALL FÅR INTE SKE."
        if a.task is not None and a.told_t is not None and a.task.kind != POST:
            return f"UPPGIFT {a.n} GÄLLER."
        return None

    # ------------------------------------------------------------------ takten
    def _pace(self, world: World) -> None:
        """Ingen båt går länge utan att något händer (`EMPTY_S`)."""
        if world.epoch is None or world.time % PACE_STEP_S:
            return
        now, heard = world.time, world.mission.get("contact_t", {})
        awake = {b.id for b in world.boats}
        for bid in [b for b in self.quiet_t if b not in awake]:
            del self.quiet_t[bid]               # vilar: tiden räknas från att den vaknar
        for boat in world.boats:
            a = self.assignment(boat)
            if not self._at_sea(world, boat.id) or a.recalled or a.transfer is not None:
                self.quiet_t[boat.id] = now     # på väg ut: där ska den vara ifred
                continue
            busy = a.task is not None and a.told_t is not None and a.task.kind != POST \
                or now - heard.get(boat.id, -10**9) <= PACE_STEP_S
            if busy or boat.id not in self.quiet_t:
                self.quiet_t[boat.id] = now
            elif now - self.quiet_t[boat.id] >= EMPTY_S:
                came = self._ice_visitor(world, boat) if self.under_ice else self._send_trader(world, boat)
                self.quiet_t[boat.id] = now if came else now - EMPTY_S + EMPTY_AGAIN_S

    def _ice_visitor(self, world: World, boat: OwnShip) -> bool:
        from .scenario.varldsupplagg import lay_out
        if world.time - self.setup_t.get(boat.id, -10**9) < ICE_SETUP_S or lay_out(self, world, boat, "packisen") is None:
            return False
        self.setup_t[boat.id] = world.time
        return True

    def _send_trader(self, world: World, boat: OwnShip) -> bool:
        """Ett handelsfartyg som går förbi båten: på en led om en går nära, annars rakt förbi där vattnet räcker."""
        rng = random.Random(f"trafik:{boat.id}:{world.time}")
        way = self._lane_past(world, boat, rng) or self._line_past(world, boat, rng)
        if way is None:
            return False
        self._sail_past(world, rng, way, TRADER_KN)
        return True

    def _sail_past(self, world: World, rng: random.Random, way: Any, kn: tuple[float, float], soviet: bool = False) -> Vessel:
        (x, y), via, end, moor = way
        first = via[0] if via else end
        self.trader_n += 1
        speed = rng.uniform(*kn)
        v = Vessel(f"HT{self.trader_n}", "merchant",
                   ShipState(x=x, y=y, course=bearing_to(x, y, *first), speed=speed, turn_rate=0.5, accel=0.03, max_speed=16),
                   side="neutral")
        world.contacts.append(v)
        world.ais.append(MerchantAI(v, random.Random(rng.random()), end, (x, y), soviet, speed, moor=moor, via=via))
        return v

    def _free_start(self, world: World, boat: OwnShip, x: float, y: float) -> bool:
        return self._inside(x, y, 3.0) and self._deep(world, x, y, TRADER_DEPTH_M) \
            and all(distance(x, y, b.state.x, b.state.y) >= TRADER_CLEAR_NM for b in world.boats if b is not boat) \
            and all(distance(x, y, v.state.x, v.state.y) >= 1.5 for v in world.contacts if v.is_ship and not v.sunk)

    def _lane_past(self, world: World, boat: OwnShip, rng: random.Random) -> Any:
        o = boat.state
        traffic = self.adef.traffic if self.adef is not None else None
        lanes = list(traffic.lanes) if traffic is not None else []
        rng.shuffle(lanes)
        for lane in lanes:
            if lane.soviet >= 1.0:
                continue
            pts = _along((lane.start, *lane.via, lane.end), 0.5)
            near = min(range(len(pts)), key=lambda i: distance(o.x, o.y, *pts[i]))
            if distance(o.x, o.y, *pts[near]) > LANE_PASS_NM:
                continue
            for i in range(near, -1, -1):       # uppströms längs leden till lagom avstånd
                d = distance(o.x, o.y, *pts[i])
                if d > TRADER_NM[1] + 2.0:
                    break
                if d >= TRADER_NM[0] and self._free_start(world, boat, *pts[i]):
                    return pts[i], _ahead((lane.start, *lane.via, lane.end), i * 0.5), lane.end, lane.moor
        return None

    def _line_past(self, world: World, boat: OwnShip, rng: random.Random, nm: tuple[float, float] = TRADER_NM,
                   side: float | None = None) -> Any:
        """Rakt förbi båten, från `nm` bort: från vilket håll som helst, eller från `side` ± `FREIGHT_SIDE_DEG`."""
        o = boat.state
        for _ in range(TRIES):
            r = rng.uniform(*nm)
            b = rng.uniform(0.0, 360.0) if side is None else side + rng.uniform(-FREIGHT_SIDE_DEG, FREIGHT_SIDE_DEG)
            x, y = o.x + r * math.sin(math.radians(b)), o.y + r * math.cos(math.radians(b))
            if not self._free_start(world, boat, x, y):
                continue
            off = math.degrees(math.asin(rng.uniform(*TRADER_PASS_NM) / r)) * rng.choice((-1, 1))
            c = math.radians(b + 180.0 + off)
            ux, uy = math.sin(c), math.cos(c)
            if all(self._deep(world, x + k * ux, y + k * uy, TRADER_DEPTH_M) for k in range(int(2 * r) + 1)
                   if self._inside(x + k * ux, y + k * uy, 0.0)):
                # målet långt utanför kanten, eller (i trånga vatten) så långt vattnet räcker
                run = next((k for k in range(1, 200) if not self._deep(world, x + k * ux, y + k * uy, TRADER_DEPTH_M)
                            and self._inside(x + k * ux, y + k * uy, 0.0)), None)
                far = 2 * self.area if run is None else run - 1.0
                return (x, y), (), (x + far * ux, y + far * uy), run is not None
        return None


def _along(points: tuple[tuple[float, float], ...], step: float = 1.0) -> list[tuple[float, float]]:
    """Punkter längs en bruten linje, `step` sjömil isär."""
    out, left = [], 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        d = distance(x0, y0, x1, y1)
        s = left
        while s < d:
            out.append((x0 + (x1 - x0) * s / d, y0 + (y1 - y0) * s / d))
            s += step
        left = s - d
    return out


def _ahead(points: tuple[tuple[float, float], ...], run: float) -> tuple[tuple[float, float], ...]:
    """Brytpunkterna som är kvar efter `run` sjömil längs linjen."""
    at = 0.0
    for i, (p, q) in enumerate(zip(points, points[1:])):
        at += distance(*p, *q)
        if at > run:
            return tuple(points[i + 1:-1])
    return ()
