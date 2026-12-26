"""Stabens uppdrag i världen (M9, 9.2, `docs/historik/PLAN_VARLDEN_D3.md`): fördelningen, den som kommer in, och takten. Sanning.

`WorldTheatre` ärver delen här. Den gäller bara haven med en epok (servern): i scenarierna är allt som förut.

- **Fördelningen** (`_pick`). Ett uppdrag i taget per båt, och aldrig samma mål åt två (`_taken`). Vid ett sambandstillfälle får
  en båt utan uppdrag alltid ett: helst en av kalenderns rörelser som den når på `PACE_REACH_S`, annars i tur och ordning ett
  upplägg runt båten (9.1, högst ett per `SETUP_EVERY_S`), ett av Karibiens uppdrag (9.3, nedan), att **följa** ett av fiendens örlogsfartyg som redan är i närheten
  (inte under isen), eller att **bevaka** en post vid en led. Inget anfall i fred och kris.
- **Anfallen i krig** (UT6, `_attack_task`): en kapten som haft ett uppdrag i havet (`ATTACK_FIRST`), och sedan efter var tredje (`ATTACK_EVERY`), får härnäst
  en konvoj, kalenderns om hon når den, annars en som läggs ut runt båten (`konvoj`, 9.1: Karibien och Norska havet). Aldrig två anfall i rad om
  något annat går att ge, och inget anfall de sista två timmarna före hemkallelsen eller åt en båt som missat tillfället (`Assignment.unheard`).
  I Clyde och Barents finns ingen konvoj, och där blir det som förut.
- **Karibiens uppdrag** (9.3). **Fraktfartyget**: ett av de sovjetiska på väg mot Kuba (`traffic.MerchantAI.soviet`), i dagsljus, ska
  fotograferas och rapporteras; klart när båda är gjorda för samma fartyg, vilket av dem det än är. **Linjen** (kris och krig):
  en jagare på karantän- eller blockadlinjen rapporteras (`kuba`); är linjen långt borta läggs scenariots jagare ut.
  **Jagad** (kris och krig, aldrig som första order): `jagad`s två jagare kommer mot båten; klart när ingen haft den på
  `HUNT_QUIET_S` (regeln i `goals.ShakeGoal`, per båt, också i ytläge). Ankarplatsen och konvojen är uppläggen från 9.1.
- **Clydes uppdrag** (9.4), bara i mörker. **Inspelningen**: Polarisbåten ut från Holy Loch, kalenderns om den passar, annars en
  som lägger ut nu (`polaris`, 9.1); staben ger platsen den passerar och tiden, så att båten hinner till väntläget
  (`_record_task`). Klart när båten har ett band på en Polarisbåt, vilken det än är, missat en timme efter passagen. **Fyrarna**: en plats där minst två fyrar
  syns; klart när en rapport därifrån säger vilka som lyser.
- **Det första uppdraget** (FU1, `forsta.py`): åt en ny kapten, bara på begäran.
- **Barents uppdrag** (9.5, `isuppdrag.py`): upp genom isen vid platsen i ordern, och en kort rapport därifrån.
- **Norska havets uppdrag** (9.6): Svansen, Duellen och övningsduellen mellan två kaptener, i `norska.py`.
- **Gemensamma uppdrag** för två båtar (KM2): `samarbete.py`, före det vanliga valet. Två som valt att segla ihop (BK2): `paret.py`.
- **Den som kommer in** (`_entry_task`) får sin order genast (`WorldTheatre.standing_orders`), aldrig ett anfall. Platsen
  (`busy_places`) ligger långt från de andras pågående uppdrag.
- **Begäran** (`begär uppdrag`): en kapten som är ensam i havet får välja slag, och staben svarar inom någon minut om
  antennen är uppe. Är flera inne är det staben som fördelar.
- **Ur en rapport** (RA1, RA2, `svaret.py`): en båt skickas dit en annan rapporterat något, eller får det den själv bekräftat.
- **Vilan** (L8, `vilan.py`): fristen står still medan båten vilar, eller så är målet borta när den väcks.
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

from .clyde import TRANSIT_SPEED_KN
from .entities import Vessel
from .entry import neighbours
from .epok import PEACE
from .duellen import DUEL, EXERCISE, TAIL
from .forsta import FIRST, FirstTaskMixin
from .geo import bearing_to, distance
from .isuppdrag import ICE, ICE_LEFT_S, IceTaskMixin
from .medbatar import POST_FAR_NM, WAYS as STAFF_WAYS, far_off, give_way, is_staff, players, post_beside, ranks
from .norska import NORSKA_KINDS, NorskaMixin
from .paret import CompanyMixin
from .radiogram import RadioMessage, second_place
from .samarbete import COOP_KINDS, CoopMixin
from .svaret import AnswerMixin
from .signaler import SignalsMixin
from .seabed import light_visible
from .ship import ShipState
from .theatre import STEP_S, Task, _compass
from .traffic import MerchantAI, soviet_ai, soviet_name
from .vilan import RestTaskMixin

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

FOLLOW, POST = "följ", "bevakning"
FREIGHT, LINE, HUNTED = "frakt", "linjen", "jagad"      # Karibiens (9.3)
RECORD, LIGHTS = "inspelning", "fyrar"                   # Clydes (9.4)
OWN_KINDS = (FOLLOW, POST, FREIGHT, LINE, HUNTED, RECORD, LIGHTS, ICE, FIRST, *NORSKA_KINDS, *COOP_KINDS)     # ICE: Barents (9.5), Norska havets (9.6): `norska.py`
RECORD_FROM_NM = 15.0           # Polarisbåten spelas in tidigast så långt från Holy Loch (söder om hydrofonerna och båtvakten) …
RECORD_EDGE_NM = 3.5            # … och inte närmare områdets kant än så
RECORD_DEPTH_M = 60.0
RECORD_KN = 6.0                 # så fort räknar staben med att båten går dit …
RECORD_DETOUR = 1.15
RECORD_SPARE_S = 25 * 60        # … och så långt före ska den vara framme
RECORD_WAIT_S = 90 * 60         # längre än så väntar ingen på kalenderns båt
RECORD_LAY_S = 6 * 3600         # högst en ny Polarisbåt för ett uppdrags skull på så lång tid i hela havet
RECORD_NEAR_NM = 8.0            # den dyker aldrig upp närmare en båt än så
RECORD_AFTER_S = 3600           # så länge efter passagen gäller uppdraget
RECORD_DARK_S = 30 * 60         # natt till så långt efter passagen
RECORD_SIGMA_NM = 0.2
LIGHTS_NM = (2.5, 5.5)          # platsen där fyrarna ska ses, så långt från båten
LIGHTS_NEED = 2
LIGHTS_NEAR_NM = 4.0            # rapporten ska vara sänd så nära den (utöver rapportens osäkerhet)
LIGHTS_MAX_S = 3 * 3600
LIGHTS_MIN_S = 2 * 3600         # natt minst så länge till
LIGHTS_SPREAD_NM = 1.0          # fyrarna syns också så här långt vid sidan av platsen
LIGHTS_SIGMA_NM = 0.2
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
ATTACK_FIRST = 1                # i krig: efter så många andra uppdrag i havet är det dags för det första anfallet (UT6) …
ATTACK_EVERY = 3                # … och så många mellan två anfall
ATTACK_LEFT_S = 2 * 3600        # närmare hemkallelsen än så väljer staben inget anfall: konvojen hinns inte med
FOLLOW_NM = 12.0                # fartyget att följa så här nära stabens bild av båten
FOLLOW_MAX_S = 3 * 3600         # inte rapporterat på så lång tid: missat
FOLLOW_SIGMA_NM = 1.5
FOLLOW_WORDS = {"destroyer": "AMERIKANSK JAGARE", "patrol": "PATRULLBÅT"}
POST_NM = (3.0, 6.0)            # posten så här långt från båten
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
    """Stabens nej på kaptenens begäran om ett uppdrag: bara text. Eller svaret på en rapport (9.6), med ordern som gäller sedan."""
    text: str
    tasks: tuple[str, ...] = ()
    ask_over: bool = False          # stabens fråga om ett gemensamt uppdrag är avslutad (KM2): radion slutar vänta på svaret
    urgent: bool = False            # genast på långvåg (`WorldTheatre.urgent`): båten ska inte skjuta vidare i en övning som är slut


def post_done(world: World, a: Assignment, kind: str) -> dict | None:
    """Besättningens besked att platsen i ordern är avklarad, sedan den kom (`mission["posts_done"]`, antecknat av radion när den säger
    det till kaptenen): {"boat", "t", "task", "sent"}. Staben räknade förut själv, 5 sjömil från båtens sanna läge mot radions 3,5
    efter besticket, och kunde ge nästa uppdrag medan kaptenen ännu låg på posten: hur nära båten är vet ingen annan än den."""
    return next((r for r in world.mission.get("posts_done", [])
                 if r["boat"] == a.boat_id and r["task"] == kind and a.told_t is not None and r["t"] > a.told_t), None)


class TaskingMixin(IceTaskMixin, FirstTaskMixin, NorskaMixin, CoopMixin, CompanyMixin, SignalsMixin, RestTaskMixin, AnswerMixin):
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
        return any(ranks(world, boat.id, bid) and a.task is not None and (a.task is t or not ids.isdisjoint(self._ship_ids(a.task))
                                                                          or self._sent_same(a.task, t))
                   and bid != boat.id and self._at_sea(world, bid) for bid, a in self.assignments.items())

    @staticmethod
    def _ship_ids(t: Task) -> set[str]:
        """Fartygen i en rörelse, målen och eskorten."""
        return {v.id for v in (*t.targets, *t.vessels)}

    def busy_places(self, world: World, boat: OwnShip) -> list[Busy]:
        """Där de andra båtarnas uppdrag pågår. En båt som vilar håller ingen plats: hennes frist står still (L8), och då stängde hon
        dem som spelar ute i dagar."""
        out, rest = [], {b.id for b in world.resting}
        for bid, a in self.assignments.items():
            if bid == boat.id or bid in rest or a.task is None or a.task.result is not None or not self._at_sea(world, bid) \
                    or not ranks(world, boat.id, bid):
                continue
            plan = self._plan(a.task)
            if plan is not None:
                out.append(Busy(ShipState(x=plan[0], y=plan[1], course=plan[2], speed=plan[3])))
        return out

    def _apart(self) -> float:
        return min(APART_NM, self.area / 4)

    def _pick(self, world: World, boat: OwnShip, a: Assignment, want: str | None = None, attack: bool = True,
              skip: str | None = None) -> Task | None:
        """Nästa uppdrag åt båten (`want`: slaget kaptenen begärt; `attack`: får det vara ett anfall; `skip`: inte det här slaget)."""
        if is_staff(world, boat.id) and far_off(self, world, boat) and (t := self._post_task(world, boat, a)) is not None:
            a.last = POST
            return t
        if want is None and not is_staff(world, boat.id) and (t := self._confirmed_task(world, boat, a)) is not None:
            a.last = t.kind                 # målet som båten bekräftat på stabens fråga (RA2)
            return t
        kinds = (want,) if want is not None else ("anfall", "spaning", "foto")
        due, again = self._attack_turn(a)
        barred = self._attack_barred(world, boat, a)
        if not attack or not self.at_war or want is None and (again or barred):
            kinds = tuple(k for k in kinds if k != "anfall")
        if want is None and "anfall" in kinds and due and (t := self._attack_task(world, boat, a)) is not None:
            a.last = t.kind
            return t
        t = self._choose(world, boat, a, kinds) if kinds else None
        if t is not None:
            a.last = t.kind
            return t
        crisis = world.epoch is not None and world.epoch.phase != PEACE
        staff = is_staff(world, boat.id)        # en medbåt: bara de lugna, som inget läggs ut för (M10.2)
        ways = [(RECORD, lambda: self._record_task(world, boat, a, now=want is not None or not attack)
                 if want in (None, "spaning") else None),
                (LIGHTS, lambda: self._lights_task(world, boat, a) if want in (None, "spaning") else None),
                (ICE, lambda: self._ice_task(world, boat, a) if want in (None, "spaning") else None),
                (FREIGHT, lambda: self._freight_task(world, boat, a) if want in (None, "foto") else None),
                (LINE, lambda: self._line_task(world, boat, a) if want in (None, "spaning") and crisis else None),
                (EXERCISE, lambda: self._exercise_task(world, boat, a) if want is None and attack else None),
                (DUEL, lambda: self._duel_task(world, boat) if want in (None, "spaning") and attack else None),
                (TAIL, lambda: self._tail_task(world, boat) if want is None and attack else None),
                ("upplägg", lambda: self._setup_task(world, boat, kinds, asked=want is not None)),
                (HUNTED, lambda: self._hunted_task(world, boat) if want is None and attack and crisis else None),
                (FOLLOW, lambda: self._follow_task(world, boat, a) if want in (None, "spaning") else None),
                (POST, lambda: self._post_task(world, boat, a) if want in (None, POST) else None)]
        # inte samma sak två gånger i rad om det går, och det som var längst sedan först
        ways.sort(key=lambda w: (w[0] == a.last, self._given_n(boat, w[0])))
        for name, make in ways:
            if name != skip and (not staff or name in STAFF_WAYS) and (t := make()) is not None:
                a.last = name
                return t
        if want is None and attack and self.at_war and again and not barred and (t := self._choose(world, boat, a, ("anfall",))) is not None:
            a.last = t.kind                 # hellre två anfall i rad än ingenting
            return t
        return None

    def _attack_barred(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Inget anfall åt den som inte hörde den förra ordern (staben vet inte var den är), eller som snart ska hem. Gäller också båda
        båtarna i ett gemensamt anfall (`samarbete._convoy_pair`)."""
        return a.unheard or self._recall_at(world, boat) - world.time < ATTACK_LEFT_S

    def _attack_turn(self, a: Assignment) -> tuple[bool, bool]:
        """(är det dags för ett anfall, var det senaste uppdraget ett anfall), ur det båten fått i havet."""
        kinds = {t.n: t.kind for t in self.tasks}
        given = [kinds.get(n) for n in reversed(a.given)]
        if "anfall" not in given:
            return len(given) >= ATTACK_FIRST, False
        return given.index("anfall") >= ATTACK_EVERY, given[0] == "anfall"

    def _attack_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """Anfallet som en spelares båt står på tur för (UT6): en konvoj hon når, annars en ny runt henne. Aldrig åt en medbåt (de får bara
        det som blir över ur kalendern), eller åt en båt som ska hem."""
        if is_staff(world, boat.id) or self._spent(boat):
            return None
        return self._choose(world, boat, a, ("anfall",)) or self._setup_task(world, boat, ("anfall",))

    def _given_n(self, boat: OwnShip, way: str) -> int:
        """Numret på det senaste uppdraget av slaget som båten fått (0: inget)."""
        return max((t.n for t in self.tasks if t.boat == boat.id and t.kind not in ("jagare", "jaktubåt")
                    and way == ("upplägg" if t.setup else t.kind)), default=0)

    @staticmethod
    def _give(a: Assignment, t: Task) -> None:
        a.n += 1
        a.task, a.told_t, a.slot, a.post_s, a.had, a.free = t, None, None, 0, False, False
        a.given.append(t.n)
        a.queue.append(t)

    def take_back(self, world: World, a: Assignment) -> None:
        """Uppgiften går till en annan båt (M10.2, `medbatar.give_way`): inställd, med beskedet i kön om båten hört ordern."""
        told, n = a.told_t is not None, a.n
        self._resolve_for(world, a, "inställd")
        if told:
            a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. UPPGIFT {n} INSTÄLLD. EN ANNAN BÅT HAR DEN. "
                                     f"FORTSÄTT PATRULLERA {self.area_name.upper()}.", ("patrull",)))

    def _entry_task(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Ordern åt den som går in, aldrig ett anfall. Inte på genomresa eller hemkallad. Den väljs, och styrkan läggs ut, först
        när ordern ges (`_staff` väljer inget så länge `entry` gäller): låg styrkan ute under rundturen och manöverprovet avbröt dess pingar dem."""
        if world.epoch is None or self.world_ending or a.recall_queued or a.recalled or a.bound is not None \
                or a.transfer is not None or a.task is not None:
            return
        if (t := self._pick(world, boat, a, attack=False)) is not None:
            self._give(a, t)
            give_way(self, world, a)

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
                and ranks(world, boat.id, b)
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

    # ------------------------------------------------------------------ Clydes uppdrag (9.4)
    def _record_task(self, world: World, boat: OwnShip, a: Assignment, now: bool = False) -> Task | None:
        """Polarisbåten ut från Holy Loch, i mörker, med en plats på dess väg som båten hinner till i god tid. `now`: ordern ges
        genast, inte vid sambandstillfället."""
        if not any(tr.kind == "ssbn" and tr.name == "ut" for tr in (self.adef.transits if self.adef is not None else ())):
            return None
        start = world.time if now else self._window_after(world.time)
        others = self._others_ships(world, boat)
        had = {v.id for t in self.tasks if t.kind == RECORD and t.boat == boat.id and t.result != "inställd" for v in t.targets}
        had |= {r["id"] for r in world.mission.get("recordings", []) if r["boat"] == boat.id}      # på band redan
        for t in self.tasks:                # en som redan är på väg ut
            if t.kind != "ssbn" or t.result is not None or self._transit_of.get(t.n) != "ut" or not t.ais \
                    or t.targets[0].sunk or t.targets[0].id in others | had:
                continue
            spot = self._passage(world, boat, a, t.ais[0], start, wait_s=RECORD_WAIT_S)
            if spot is not None:
                return self._record(world, boat, t.targets[0], spot)
        if world.time - self.record_t < RECORD_LAY_S:
            return None
        setup = self._lay_out(world, boat, "polaris")
        if setup is None:
            return None
        self.record_t, ai = world.time, setup.ais[0]
        ai.depart_t = world.time
        spot = self._passage(world, boat, a, ai, start, wait_s=None)
        if spot is None:
            return None                     # den går ut ändå, som kalenderns
        return self._record(world, boat, setup.targets[0], spot)

    def _record(self, world: World, boat: OwnShip, v: Vessel, spot: tuple[float, float, int, float]) -> Task:
        x, y, t, course = spot
        task = self._own(world, boat, RECORD, [v], t + RECORD_AFTER_S, (x, y))
        task.course = course
        return task

    def _passage(self, world: World, boat: OwnShip, a: Assignment, ai: Any, start: int,
                 wait_s: int | None) -> tuple[float, float, int, float] | None:
        """(x, y, simtid, kurs) där Polarisbåten går förbi och båten kan vänta: närmast båten, i djupt vatten, dit vägen är fri och
        ingen annan båt är. `wait_s` None: båten ligger i Holy Loch och får lägga ut så att det passar (eller ha gjort det)."""
        ox, oy, _ = self._staff_picture(world, boat, a)
        others = [*(b.state for b in neighbours(world, boat)), *(p.state for p in self.busy_places(world, boat))]
        apart = self.adef.apart_nm
        way, run, spots = ai.way(world.time), 0.0, []
        for p, q in zip(way, way[1:]):
            run += distance(p[0], p[1], q[0], q[1])
            x, y, t, c = q
            if wait_s is None and run < RECORD_FROM_NM or wait_s is not None and distance(*way[0][:2], x, y) < RECORD_NEAR_NM / 2 \
                    or y > self._record_north(ai) or not self._inside(x, y, -RECORD_EDGE_NM) or not self._deep(world, x, y, RECORD_DEPTH_M) \
                    or any(distance(x, y, s.x, s.y) < apart for s in others) or not self._open_way(world, ox, oy, x, y):
                continue
            spots.append((distance(ox, oy, x, y), x, y, t, c))
        for d, x, y, t, c in sorted(spots):
            ready = start + int(max(d, 0.5) * RECORD_DETOUR / RECORD_KN * 3600.0) + RECORD_SPARE_S
            if wait_s is not None:
                if ready <= t <= ready + wait_s and self._night(world, t + RECORD_DARK_S):
                    return x, y, t, c
                continue
            if not self._night(world, max(t, ready) + RECORD_DARK_S):
                return None
            if ready >= t:
                ai.depart_t = world.time + ready - t
                return x, y, ready, c
            ahead = self._sail_ahead(world, ai, t - ready)
            return x, y, t - ahead, c
        return None

    @staticmethod
    def _record_north(ai: Any) -> float:
        """Norr om den latituden spelas ingen in: där bevakas farleden (den ligger `RECORD_FROM_NM` ut längs hela vägen)."""
        from .clyde import POLARIS_ROUTE
        return _along(POLARIS_ROUTE)[int(RECORD_FROM_NM)][1]

    def _sail_ahead(self, world: World, ai: Any, seconds: int) -> int:
        """Låt den ha lagt ut för högst `seconds` sedan, aldrig så att den dyker upp nära någon båt. Hur länge sedan det blev."""
        boats = [b.state for b in world.all_boats if not b.sunk]
        way = ai.way(world.time)
        ok = 0
        for x, y, t, _ in way:
            if t - world.time > seconds or any(distance(x, y, s.x, s.y) < RECORD_NEAR_NM for s in boats):
                break
            ok = t - world.time
        if ok > 0:
            ai.under_way(world.time, ok)
        return ok

    def _open_way(self, world: World, x0: float, y0: float, x1: float, y1: float) -> bool:
        """Djupt vatten hela raka vägen, efter kortet (staben har samma)."""
        n = max(1, int(distance(x0, y0, x1, y1) / 0.25))
        return all(self._deep(world, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, RECORD_DEPTH_M * 0.7) for i in range(1, n + 1))

    def _night(self, world: World, until: int) -> bool:
        from .scenario.varldsupplagg import dark
        return dark(world, world.time, until)

    def _too_late(self, world: World, t: Task, origin: tuple[float, float], start: int) -> bool:
        """Hinner båten inte längre till Polarisbåtens väg före den, eller till råken i tid, om ordern når den vid `start`?"""
        if t.kind == ICE:
            return start + ICE_LEFT_S > (t.t_done or 0)
        if t.kind != RECORD:
            return False
        travel = distance(*origin, *t.at) * RECORD_DETOUR / RECORD_KN * 3600.0
        return start + travel > (t.t_done or 0) - RECORD_AFTER_S

    def _recording(self, boat: OwnShip, t: Task) -> bool:
        """Är rörelsen Polarisbåten som båten har (eller har haft) i uppdrag att spela in? Då är det ingen underrättelse."""
        return t.kind == "ssbn" and any(o.kind == RECORD and o.boat == boat.id and o.result != "inställd"
                                        and not self._ship_ids(o).isdisjoint(self._ship_ids(t)) for o in self.tasks)

    def _lights_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """En plats i närheten där minst två fyrar syns, medan det är natt."""
        lights, sb = self.adef.lights if self.adef is not None else (), world.env.seabed
        if len(lights) < LIGHTS_NEED or sb is None or not self._night(world, world.time + LIGHTS_MIN_S):
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        rng = random.Random(f"fyrar:{boat.id}:{world.time}")
        others = [*(b.state for b in neighbours(world, boat)), *(p.state for p in self.busy_places(world, boat))]
        for _ in range(TRIES):
            r, b = rng.uniform(*LIGHTS_NM), math.radians(rng.uniform(0.0, 360.0))
            px, py = x + r * math.sin(b), y + r * math.cos(b)
            if not self._inside(px, py, -1.5) or not self._deep(world, px, py, POST_DEPTH_M) \
                    or any(distance(px, py, s.x, s.y) < self.adef.apart_nm for s in others) or not self._open_way(world, x, y, px, py):
                continue
            around = [(px, py), *((px + LIGHTS_SPREAD_NM * math.sin(c), py + LIGHTS_SPREAD_NM * math.cos(c))
                                  for c in (0.0, math.pi / 2, math.pi, 1.5 * math.pi))]
            if all(sum(light_visible(sb, li, *p) for li in lights) >= LIGHTS_NEED for p in around):
                until = world.time + LIGHTS_MIN_S
                while until < world.time + LIGHTS_MAX_S + PACE_REACH_S and self._night(world, until + 900):
                    until += 900
                return self._own(world, boat, LIGHTS, [], until, (px, py))
        return None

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
        if is_staff(world, boat.id):        # medbåtens post ligger i rutan bredvid en spelares (M10.2)
            far = [(x + 2 * (px - x), y + 2 * (py - y)) for px, py in ring]
            at = post_beside(self, world, boat, [p for p in (*lanes, *ring, *far) if POST_NM[0] <= distance(x, y, *p) <= POST_FAR_NM
                                                 and self._inside(*p, -1.0) and self._deep(world, *p, POST_DEPTH_M)])
            if at is not None:
                return self._own(world, boat, POST, [], world.time + POST_MAX_S + PACE_REACH_S, at)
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
        """Följandet är klart när en rapport bär fartyget; bevakningen när besättningen räknat den som klar (`post_done`)."""
        task, now = a.task, world.time
        if task.kind in NORSKA_KINDS:
            self._judge_norska(world, boat, a)
            return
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
        if task.kind == RECORD:             # för sent avgör `_moves_on` (`t_done`)
            # vilken Polarisbåt det än är: också de ingående går den vägen, och ombord går de inte att skilja åt på ljudet
            if any(r["boat"] == boat.id and r["t"] >= a.told_t for r in world.mission.get("recordings", [])):
                self._resolve_for(world, a, "inspelad")
            return
        if task.kind == LIGHTS:
            if any(len(r.get("lights", ())) >= LIGHTS_NEED
                   and distance(*r["pos"][:2], *task.at) <= LIGHTS_NEAR_NM + r["pos"][2] for r in sent):
                self._resolve_for(world, a, "rapporterad")
            return
        if task.kind == ICE:
            self._judge_ice(world, a, sent)
            return
        if task.kind == FIRST:
            self._judge_first(world, boat, a)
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
        done = post_done(world, a, POST)
        if done is not None:
            self._resolve_for(world, a, "rapporterad" if done["sent"] else "genomförd")
        elif now - a.told_t - a.rested_s >= POST_MAX_S:
            self._resolve_for(world, a, "missad")

    @staticmethod
    def _freight_shot(world: World, a: Assignment) -> dict[str, int]:
        """Fraktfartygen båten fotograferat sedan ordern (id och när): då gäller `FREIGHT_MAX_S`, annars `FREIGHT_GONE_S`."""
        return {p["id"]: p["t"] for p in world.mission.get("ship_photos", []) if p["boat"] == a.boat_id and p["t"] >= a.told_t}

    def _judge_freight(self, world: World, boat: OwnShip, a: Assignment, sent: list[dict]) -> None:
        """Klart när båten fotograferat ett sovjetiskt fraktfartyg och sedan rapporterat det: vilket det än var."""
        shot = self._freight_shot(world, a)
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
        if t.kind in NORSKA_KINDS:
            return self._norska_message(world, boat, a, t)
        if t.kind in COOP_KINDS:
            return self._coop_message(world, boat, a, t)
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
            last = min(world.time + POST_MAX_S, t.t_done or 10**9)
            until = self._clock(last)
            return RadioMessage(head + f"GÅ TILL EN POST {at(mx, my)} OCH BEVAKA DEN EN TIMME, SENAST KL {until}. {what} {fire}",
                                {"tasks": ("rapport", POST), "task_until": last}, (t.name, mx, my, POST_SIGMA_NM, world.time))
        rng = random.Random(f"{t.n}:{world.time}")          # samma telegram vid samma tid
        if t.kind == RECORD:
            return self._record_message(t, rng, head, at)
        if t.kind == LIGHTS:
            return RadioMessage(
                head + f"STABEN VILL VETA VILKA FYRAR SOM LYSER. GÅ TILL EN PLATS {at(mx, my)}, TA I MÖRKER FIX PÅ MINST TVÅ FYRAR "
                f"GENOM PERISKOPET OCH RAPPORTERA LÄGET OCH FYRARNA SENAST KL {self._clock(t.t_done)}. UNDVIK UPPTÄCKT. "
                + ("FIENDENS ÖRLOGSFARTYG FÅR ANGRIPAS NÄR RAPPORTEN ÄR SÄND." if self.at_war else "ANFALL FÅR INTE SKE."),
                {"tasks": ("rapport", LIGHTS), "report_requested": True},
                (t.name, mx, my, LIGHTS_SIGMA_NM, world.time))
        if t.kind == ICE:
            return self._ice_message(world, t, head, at)
        if t.kind == FIRST:
            return self._first_message(world, t, rng, head, at)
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

    def _record_message(self, t: Task, rng: random.Random, head: str, at: Any) -> RadioMessage:
        """Platsen Polarisbåten passerar och när; läget till plottet har den tiden och dess kurs och fart."""
        passes, ai_course = (t.t_done or 0) - RECORD_AFTER_S, t.course
        x, y = t.at[0] + rng.gauss(0, RECORD_SIGMA_NM), t.at[1] + rng.gauss(0, RECORD_SIGMA_NM)
        c10 = int(round(ai_course / 10.0) * 10) % 360
        fire = "DEN FÅR ANGRIPAS NÄR INSPELNINGEN ÄR KLAR." if self.at_war else "ANFALL FÅR INTE SKE."
        return RadioMessage(
            head + f"EN AMERIKANSK UBÅT AV TYP POLARIS GÅR I NATT UT FRÅN HOLY LOCH I YTLÄGE. DEN VÄNTAS KL {self._clock(passes)} PASSERA "
            f"{at(x, y)}, KURS CIRKA {c10:03d}, FART {TRANSIT_SPEED_KN:.0f} KNOP. LIGG I VÄNTLÄGE VID DESS VÄG OCH SPELA IN DEN TIO "
            f"MINUTER MED GOTT LJUD. UNDVIK UPPTÄCKT OCH SÄND INTE FÖRRÄN INSPELNINGEN ÄR KLAR. {fire}",
            {"tasks": (RECORD,)}, (t.name, x, y, RECORD_SIGMA_NM, passes), (float(c10), TRANSIT_SPEED_KN))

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
        give_way(self, world, a)

    def _no_task(self, world: World, boat: OwnShip, a: Assignment, want: str | None) -> str | None:
        if a.recalled or "recall" in a.queue:
            return "NI ÄR HEMKALLADE."
        if a.transfer is not None or a.bound is not None or self.world_ending:
            return "TIDIGARE ORDER GÄLLER."
        if sum(1 for b in players(world) if self._at_sea(world, b.id)) > 1:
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
            if not self._at_sea(world, boat.id) or a.recalled or a.transfer is not None or is_staff(world, boat.id):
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
