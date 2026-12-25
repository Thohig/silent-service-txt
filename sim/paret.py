"""Paret: två kaptener som valt att segla ihop (BK2, `docs/uppdrag/utl14.md`), och stabens uppdrag åt dem. Sanning, bara i haven med en epok.

`uppdrag.TaskingMixin` ärver delen här. Uppdragen är de gemensamma (`samarbete.py`, `Pair`); skillnaden är att staben inte valt paret och inte
frågar före det första: koden är jaet. Utan ett par räknar inget här, och ingen annans uppdrag ändras.

**Gränssnittet** (servern, BK1; tills dess bara testerna och botarna). Mellan två steg i havet, aldrig mitt i ett:
- `sail_together(world, host, guest, new=())`: para ihop två båtar i samma hav (id:n, båda inne: för den som just kommit efter `Sea.wake`).
  `new`: de av dem vars kapten är ny. Svaret är None, eller varför det inte går (en av `REFUSALS`), och då är inget ändrat.
- `part_ways(world, boat_id)`: bryt paret båten är med i. Falskt: den är inte med i något. Ett uppdrag som pågår får de slutföra.
- `together(world, boat_id)`: läget (`dict`, bara namn och ord, aldrig ett läge eller ett id), None: har aldrig varit i ett par.

**Skedena** (`Company.state`):
- `WAITING`: uppdraget läggs ut så snart båda är klara (`_company_ready`): inne, den nyas rundtur och manöverprov över (senast efter 25 min,
  `passage.SHOWN_S`), och ingen uppgift som måste göras klart först (`KEPT`, eller en bild som väntar på sin rapport). Ett lugnt uppdrag byts mot
  det gemensamma. Går inget att lägga ut får båda vanliga, lugna uppdrag, och staben försöker igen vid nästa sambandstillfälle.
- `TASKED`: det gemensamma uppdraget (det sista i `Company.missions`), med `samarbete`s regler. Den vars del är klar får veta att den andra har sin kvar.
- `ASKED`: staben frågar båda om de fortsätter (`staben ja|nej`). Ett nej bryter paret; tystnad är inget nej.
- `OVER`: någon sade nej, bröt det, var borta i `AWAY_S`, förlorades, kallades hem eller skickades till ett annat hav (`Company.why`). Båda får veta
  att de inte längre är ett par, aldrig varför.

**Valet** (`_company_kinds`): vakten först när någon av dem är ny; annars det som var längst sedan av vakten, avledningen och (bara i krig) konvojen.
All slump kommer ur `samarbete`s egna strömmar."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .duellen import DUEL, EXERCISE, TAIL
from .fmt import hours
from .forsta import FIRST
from .geo import bearing_to, distance
from .kamrater import SOLVED
from .medbatar import give_way, is_staff
from .ownship import boat_name
from .radiogram import RadioMessage
from .samarbete import ANSWER_S, AWAY_S, CONVOY, DIVERT, GOON, GUARD, GUARD_REACH_NM, Pair
from .theatre import STEP_S, Task, _compass

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

WAITING, TASKED, ASKED, OVER = "väntar", "uppdrag", "frågar", "slut"
# varför två båtar inte går att para ihop
SAME, NOT_IN, STAFFED, TAKEN, LEAVING = "samma båt", "inte inne", "medbåt", "redan i ett par", "på väg bort"
REFUSALS = (SAME, NOT_IN, STAFFED, TAKEN, LEAVING)
# varför ett par tog slut
NO, BROKEN_UP, AWAY, LOST, SENT_OFF = "nej", "brutet", "borta", "förlorad", "annan order"
# det som görs klart före det gemensamma: anfallet, jakten, ubåtsduellerna och det första uppdraget
KEPT = ("anfall", "jagad", TAIL, DUEL, EXERCISE, FIRST)
RECORD_SOON_S = 30 * 60         # … och inspelningen, när Polarisbåten går förbi så snart (annars väntade kamraten i upp till tre timmar)
REPORT_KEPT_S = 60 * 60         # … och målet ur en rapport så länge: staben vill höra om det igen efter en halvtimme, men uppgiften löper i tre
READY_S = 27 * 60               # så länge väntar den andra utan uppdrag på en ny kamrat: `passage.SHOWN_S`, `ORDERS_S` och lite till
# posten så långt från båten som ska dit, i den ordningen: längre bort än de 3,5 sjömil där radion räknar båten som framme (annars räcker det ofta att
# rapportera det som redan hörs), sedan som i de gemensamma uppdragen, och för två som är långt isär längre bort
GUARD_REACHES = ((4.5, 10.0), GUARD_REACH_NM, (2.0, 18.0))
FILL_S = 30 * 60                # den vars del är klar får ett eget uppdrag om den andras del tar längre än så


@dataclass
class Company:
    """Två båtar som seglar ihop. `boats`: den som bjöd in först."""
    n: int
    boats: list[str]
    since: int
    new: list[str] = field(default_factory=list)            # de vars kapten är ny, tills de haft ett uppdrag tillsammans
    state: str = WAITING
    missions: list[int] = field(default_factory=list)       # deras gemensamma uppdrag i ordning (`Pair.n`); är de `TASKED` pågår det sista
    try_t: int = 0                                          # nästa försök att lägga ut ett, tidigast
    asked_at: int = 0
    said: dict[str, bool] = field(default_factory=dict)     # båten → svaret på frågan om att fortsätta
    away: dict[str, int] = field(default_factory=dict)      # båten → så länge har den varit borta
    owed: list[str] = field(default_factory=list)           # de som ska ha ett vanligt uppdrag genast om det inte blir ett gemensamt
    part_t: dict[str, int] = field(default_factory=dict)    # båten → när dess del av uppdraget var klar
    led: str = ""                                           # den som hade huvudrollen senast
    over_t: int | None = None
    why: str = ""

    def mate(self, boat_id: str) -> str:
        return self.boats[1 - self.boats.index(boat_id)]


@dataclass(frozen=True)
class CompanyWord:
    """Stabens ord till en båt i paret, genast på långvåg. Texten skrivs när radion tar emot den."""
    n: int
    what: str                   # "nu", "inget", "byte", "del", "fråga", "slut"
    task: int = 0               # "byte": uppgiften som ställs in för det gemensamma
    urgent: bool = True


class CompanyMixin:
    """Paren, som `uppdrag.TaskingMixin` ärver. Klassvärdet: äldre sparfiler."""
    _company_read: int = 0

    # ------------------------------------------------------------------ gränssnittet
    def sail_together(self, world: World, host: str, guest: str, new: tuple[str, ...] = ()) -> str | None:
        from .campaign import FriendlyBoat
        two = (host, guest)
        if host == guest:
            return SAME
        here = {b.id: b for b in world.boats}
        if world.epoch is None or any(b not in here or not self._at_sea(world, b) for b in two):
            return NOT_IN
        if any(is_staff(world, b) for b in two):
            return STAFFED
        if any(self._company(b) is not None for b in two):
            return TAKEN
        if self.world_ending or any(self._leaves(self.assignment(here[b])) for b in two):
            return LEAVING
        c = Company(len(self.companies) + 1, [host, guest], world.time, [b for b in two if b in new], try_t=world.time, owed=list(two))
        self.companies.append(c)
        for b in two:
            p = self._pair_of(b)
            if p is not None and p.state == "frågar":
                p.said[b] = False                   # stabens fråga med en annan faller, som vid ett nej
            elif p is not None and guest in p.boats and host in p.boats:
                c.state, c.missions = TASKED, [p.n]     # de har redan ett ihop
            a, mate = self.assignment(here[b]), c.mate(b)
            a.queue = [i for i in a.queue if not (isinstance(i, FriendlyBoat) and i.boat_id == mate)]
            if mate not in a.boats_told:
                a.boats_told.append(mate)           # telegrammet säger var kamraten är
            a.queue.append(CompanyWord(c.n, "nu"))
        return None

    def part_ways(self, world: World, boat_id: str) -> bool:
        c = self._company(boat_id)
        if c is not None:
            self._company_end(world, c, BROKEN_UP)
        return c is not None

    def together(self, world: World, boat_id: str) -> dict[str, Any] | None:
        """`med`: kamratens namn. `skede`: som ovan. `vantar_pa`: namnen på dem som inte är klara. `uppdrag`: slaget som pågår (eller None).
        `uppdragen`: så många de haft, och `losta`. `sedan` och `slut`: havets tid. `skal`: varför det tog slut (aldrig till en spelare)."""
        c = next((c for c in reversed(self.companies) if boat_id in c.boats), None)
        if c is None:
            return None
        late = [boat_name(b) for b in c.boats if not self._company_ready(world, b)] if c.state == WAITING else []
        return {"med": boat_name(c.mate(boat_id)), "skede": c.state, "vantar_pa": late,
                "uppdrag": self._mission(c).kind if c.state == TASKED else None, "uppdragen": len(c.missions),
                "losta": self._company_solved(world, c), "sedan": c.since, "slut": c.over_t, "skal": c.why}

    # ------------------------------------------------------------------ vem och när
    def _company(self, boat_id: str) -> Company | None:
        """Paret båten är med i nu."""
        return next((c for c in reversed(self.companies) if c.state != OVER and boat_id in c.boats), None)

    @staticmethod
    def _leaves(a: Assignment) -> bool:
        return a.recalled or a.recall_queued or a.transfer is not None or a.bound is not None

    def _company_ready(self, world: World, boat_id: str) -> bool:
        """Kan båten få det gemensamma uppdraget nu?"""
        a = self.assignments[boat_id]
        if not any(b.id == boat_id for b in world.boats) or not self._at_sea(world, boat_id) or a.entry or a.asked is not None or self._leaves(a) or self._pair_of(boat_id) is not None:
            return False
        t = a.task
        if t is None or a.told_t is None:
            return True
        if t.kind in KEPT or t.origin is not None and world.time - a.told_t < REPORT_KEPT_S:
            return False
        if t.kind == "inspelning":
            from .uppdrag import RECORD_AFTER_S
            return (t.t_done or 0) - RECORD_AFTER_S - world.time > RECORD_SOON_S
        shot = t.kind == "frakt" and bool(self._freight_shot(world, a)) or t.kind == "foto" and any(
            p[0] >= a.told_t and (len(p) < 3 or p[2] == boat_id) for p in world.mission.get("photos", []))
        return not shot                                 # bilden är tagen: rapporten först

    def _due_in(self, world: World, boat_id: str) -> int | None:
        """När en ny kamrat senast är klar med rundturen och manöverprovet (simtid), None: är det redan, eller tiden har gått."""
        at = world.boarded_t(boat_id) + READY_S
        return at if self.assignments[boat_id].entry and world.time < at else None

    def _company_holds(self, world: World, c: Company, boat_id: str) -> bool:
        """Väntar båten på det gemensamma, så att staben inte ger den något annat?"""
        if c.state == ASKED:
            return True
        if c.state == TASKED:
            return world.time - c.part_t.get(boat_id, world.time) < FILL_S
        return self._due_in(world, c.mate(boat_id)) is not None and any(b.id == c.mate(boat_id) for b in world.boats)

    def _company_pick(self, world: World, boat: OwnShip, a: Assignment, c: Company) -> Task | None:
        """Ett vanligt uppdrag medan paret väntar: ett lugnt, som går att byta mot det gemensamma."""
        return None if self._company_holds(world, c, boat.id) else self._pick(world, boat, a, attack=False, skip="inspelning")

    # ------------------------------------------------------------------ steget
    def _company_step(self, world: World) -> None:
        """Var 10:e s, efter `_coop_step`."""
        if not self.companies:
            return
        answers = world.mission.get("coop_answers", [])
        for r in answers[self._company_read:]:
            c = self._company(r["boat"])
            if c is not None and r["n"] == -c.n and c.state == ASKED and r["t"] >= c.asked_at:
                c.said[r["boat"]] = r["yes"]
        self._company_read = len(answers)
        for c in self.companies:
            if c.state != OVER:
                self._company_one(world, c)

    def _company_one(self, world: World, c: Company) -> None:
        here = {b.id for b in world.boats}
        for b in c.boats:
            c.away[b] = 0 if b in here and self._at_sea(world, b) else c.away.get(b, 0) + STEP_S
        if c.state == TASKED:
            self._company_parts(world, c)
        if (why := self._company_gone(world, c)) is not None:
            self._company_end(world, c, why)
            return
        if c.state == TASKED and self._mission(c).state == "slut":
            c.state, c.asked_at, c.said, c.new, c.part_t = ASKED, world.time, {}, [], {}
            for b in c.boats:
                self.assignments[b].free = False
                self.assignments[b].queue.append(CompanyWord(c.n, "fråga"))
        elif c.state == ASKED:
            if False in c.said.values():
                self._company_end(world, c, NO)
            elif len(c.said) == 2 or world.time - c.asked_at > ANSWER_S:
                c.state, c.try_t, c.owed = WAITING, world.time, list(c.boats)
        if c.state == WAITING:
            self._company_try(world, c)
            for b in [b for b in c.owed if b in here]:
                self._company_fill(world, c, b)

    def _company_in(self, p: Pair) -> bool:
        """Rör det gemensamma uppdraget ett par: är det deras, eller står det i vägen för ett (en av dem har det med en annan)?"""
        return any(p.n in c.missions or c.state != OVER and set(c.boats) & set(p.boats) for c in self.companies)

    def _mission(self, c: Company) -> Pair | None:
        """Parets senaste gemensamma uppdrag."""
        return self.pairs[c.missions[-1] - 1] if c.missions else None

    @staticmethod
    def _solved_ones(world: World) -> set[int]:
        return {r["n"] for r in world.mission.get("coop", []) if r["result"] == "löst"}

    def _company_solved(self, world: World, c: Company) -> int:
        return len(self._solved_ones(world) & set(c.missions))

    def _company_gone(self, world: World, c: Company) -> str | None:
        """Är någon av dem borta för gott? Är uppdraget i gång får en hemkallelse, som båten kanske inte hört, vänta tills dess del är slut.
        Är en förlorad ser det ut som när en kapten loggat ut: staben säger inget förrän efter `AWAY_S`, om inte uppdragets telegram redan sagt det."""
        for b in c.boats:
            if not self._at_sea(world, b):
                if world.boat_outcomes.get(b, {}).get("outcome") not in (None, "lost"):
                    return SENT_OFF
                known = c.missions and c.state != WAITING and c.mate(b) in self._mission(c).told_alone
                if known or c.away[b] >= AWAY_S:
                    return LOST
                continue
            if c.away[b] >= AWAY_S:
                return AWAY
            if self._leaves(self.assignments[b]) and (c.state != TASKED or self._coop_task(self._mission(c), b) is None):
                return SENT_OFF
        return None

    def _company_parts(self, world: World, c: Company) -> None:
        """Den vars del är klar medan den andra har sin kvar får veta det, och har sedan `FILL_S` ingen order."""
        p = self._mission(c)
        for b in c.boats:
            if b not in c.part_t and p.state == "pågår" and self._coop_task(p, b) is None and self._coop_task(p, c.mate(b)) is not None:
                c.part_t[b] = world.time
                if self._coop_result(p, b) not in (None, "inställd"):
                    self.assignments[b].free = False
                    self.assignments[b].queue.append(CompanyWord(c.n, "del"))

    def _company_try(self, world: World, c: Company) -> bool:
        """Lägg ut ett gemensamt uppdrag nu, om båda är klara och det är dags."""
        if world.time < c.try_t or not all(self._company_ready(world, b) for b in c.boats):
            return False
        boats = {b.id: b for b in world.boats}
        if (p := self._company_begin(world, c, boats)) is not None:
            c.state, c.led, c.owed, c.part_t = TASKED, p.boats[0], [], {}
            c.missions.append(p.n)
            for b in c.boats:
                give_way(self, world, self.assignments[b])
                self._order_first(self.assignments[b])
            return True
        c.try_t = self._next_slot(world.time) or 10**9
        for b in c.boats:
            if self.assignments[b].task is None and b in c.owed:
                self.assignments[b].queue.append(CompanyWord(c.n, "inget"))
        return False

    def _company_kinds(self, c: Company) -> list[str]:
        """Slagen att pröva, i ordning."""
        if c.new:
            return [GUARD]
        had = [self.pairs[n - 1].kind for n in c.missions]
        kinds = [CONVOY, DIVERT, GUARD] if self.at_war else [DIVERT, GUARD]
        return sorted(kinds, key=lambda k: max((i for i, x in enumerate(had) if x == k), default=-1))

    def _company_begin(self, world: World, c: Company, boats: dict[str, OwnShip]) -> Pair | None:
        """Ett uppdrag av slagen som går, med deras lugna uppdrag lagda åt sidan så länge. Går inget är allt som förut."""
        two = [boats[b] for b in c.boats]
        if c.led == two[0].id:
            two.reverse()                               # huvudrollen går till den andra
        a, o = (self.assignment(b) for b in two)
        held, laid, n = {b.id: self.assignment(b).task for b in two}, {b.id: self.setup_t.get(b.id) for b in two}, len(self.tasks)
        a.task = o.task = None
        for kind in self._company_kinds(c):
            for (x, xa), (y, ya) in (((two[0], a), (two[1], o)), ((two[1], o), (two[0], a))):
                reach = next((r for r in GUARD_REACHES if self._guard_places(world, x, xa, y, ya, r) is not None), None)
                if reach is None if kind == GUARD else not self._coop_possible(world, kind, x, xa, y, ya):
                    continue
                p = Pair(len(self.pairs) + 1, kind, [x.id, y.id], world.time, said={x.id: True, y.id: True}, reach=reach or GUARD_REACH_NM)
                if self._coop_begin(world, p, x, y, held):
                    p.instead_of = None                 # de har inte svarat ja till något visst
                    self.pairs.append(p)
                    return p
                for t in self.tasks[n:]:                # det som lades ut åt dem och inte dög
                    self._unlay(world, t, None)
                for b, t in laid.items():
                    self.setup_t.pop(b, None)
                    if t is not None:
                        self.setup_t[b] = t
        for b, t in held.items():
            self.assignments[b].task = t
        return None

    def _company_drop(self, world: World, a: Assignment) -> None:
        """Det lugna uppdraget byts mot det gemensamma, som kommer i nästa telegram (`samarbete._coop_begin`)."""
        told, n = a.told_t is not None, a.n
        self._resolve_for(world, a, "utbytt")           # inte mottagen: den dras tillbaka utan ett ord
        if told:
            a.queue.append(CompanyWord(self._company(a.boat_id).n, "byte", n))

    def _company_fill(self, world: World, c: Company, boat_id: str) -> None:
        """Det blev inget gemensamt genast: ett vanligt uppdrag nu, om båten inte har ett och inte väntar på en ny kamrat."""
        a, boat = self.assignments[boat_id], next(b for b in world.boats if b.id == boat_id)
        if a.entry or self._company_holds(world, c, boat_id) or self._pair_of(boat_id) is not None:
            return                                      # den som just gått in får sin order när den visats runt (`_company_entry`)
        c.owed.remove(boat_id)
        if a.task is None and not self._leaves(a) and (t := self._company_pick(world, boat, a, c)) is not None:
            self._give(a, t)
            give_way(self, world, a)
            self._order_first(a)

    @staticmethod
    def _order_first(a: Assignment) -> None:
        """Ordern genast på långvåg, före det andra som väntat i kön på sambandstillfället (och parets egna ord före den)."""
        a.hurry = True
        a.queue.sort(key=lambda i: 0 if isinstance(i, CompanyWord) else 1 if i is a.task else 2)

    def _company_entry(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Båten har gått in och är klar att få sin första order (`standing_orders`). Sant: den har fått den gemensamma, eller väntar på den."""
        c = self._company(boat.id)
        if c is None or c.state != WAITING:
            return c is not None
        self._company_try(world, c)
        if c.state == WAITING and not self._company_holds(world, c, boat.id):
            if boat.id in c.owed:
                c.owed.remove(boat.id)
            return False                                # den vanliga, aldrig ett anfall (`_entry_task`)
        return True

    def _company_end(self, world: World, c: Company, why: str) -> None:
        """Paret är slut. Den som är kvar får veta det, och ett vanligt uppdrag om han inget har. Ett gemensamt uppdrag som pågår löper vidare."""
        c.state, c.why, c.over_t = OVER, why, world.time
        p = self._mission(c)
        for boat in [b for b in world.all_boats if b.id in c.boats]:
            a = self.assignment(boat)
            unheard = CompanyWord(c.n, "nu") in a.queue
            a.queue = [i for i in a.queue if not (isinstance(i, CompanyWord) and i.n == c.n)]
            if not self._at_sea(world, boat.id) or self._leaves(a):
                continue
            if unheard:                                 # han fick aldrig veta det: staben säger var kamraten är som till andra
                a.boats_told = [b for b in a.boats_told if b != c.mate(boat.id)]
            elif p is None or boat.id not in p.told_alone or p.state == "slut":
                a.queue.append(CompanyWord(c.n, "slut"))
            if a.task is None and not a.entry and boat in world.boats and self._pair_of(boat.id) is None \
                    and (t := self._pick(world, boat, a, attack=self.at_war)) is not None:
                self._give(a, t)
                give_way(self, world, a)
                self._order_first(a)

    # ------------------------------------------------------------------ telegrammen
    def _company_message(self, world: World, boat: OwnShip, a: Assignment, item: CompanyWord) -> RadioMessage | None:
        c = next(c for c in self.companies if c.n == item.n)
        mate_id = c.mate(boat.id)
        mate, head = boat_name(mate_id), "FRÅN HUVUDSTABEN. "
        if item.what == "slut":
            return RadioMessage(head + f"NI OCH {mate} OPERERAR INTE LÄNGRE TILLSAMMANS." + (f" UPPGIFT {a.n} GÄLLER." if a.told_t is not None else ""),
                                ask_over=True)
        if item.what == "fråga":
            until = c.asked_at + ANSWER_S
            if c.state != ASKED or world.time >= until or boat.id in c.said:
                return None
            how = "LÖST" if c.missions[-1] in self._solved_ones(world) else "AVSLUTAT"
            return RadioMessage(head + f"DET GEMENSAMMA UPPDRAGET ÄR {how}. VILL NI FORTSÄTTA TILLSAMMANS MED {mate}? SVARA STABEN JA ELLER STABEN NEJ "
                                f"SENAST KL {self._clock(until)}. UTAN SVAR FORTSÄTTER NI TILLSAMMANS.", ask=(-c.n, mate, GOON, until))
        if item.what == "byte":
            return RadioMessage(head + f"UPPGIFT {item.task} INSTÄLLD. NI OCH {mate} FÅR ETT GEMENSAMT UPPDRAG.")
        if item.what == "del":
            return RadioMessage(head + f"ER DEL AV DET GEMENSAMMA UPPDRAGET ÄR AVSLUTAD. {mate} HAR SIN DEL KVAR. FORTSÄTT PATRULLERA.",
                                {"tasks": ("patrull",)}) if c.state == TASKED and self._mission(c).state != "slut" else None
        if item.what == "inget":
            return RadioMessage(head + f"DET FINNS INGET GEMENSAMT UPPDRAG FÖR ER OCH {mate} NU. STABEN FÖRSÖKER IGEN VID NÄSTA SAMBANDSTILLFÄLLE.") \
                if c.state == WAITING else None
        other = next(b for b in world.all_boats if b.id == mate_id)
        x, y, sig = self._staff_picture(world, other, self.assignment(other))
        ox, oy, words = self._origin(world, boat, a)
        text = head + f"NI OCH {mate} OPERERAR TILLSAMMANS TILLS VIDARE. {mate} PATRULLERAR CIRKA {round(distance(ox, oy, x, y))} SJÖMIL " \
            f"{_compass(bearing_to(ox, oy, x, y))} {words}. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR."
        if c.state == WAITING:
            text += self._company_wait(world, a, boat.id, mate_id, mate)
        return RadioMessage(text, {}, (mate, x, y, max(sig, 1.0), world.time), friend=(mate, True), ask_over=True)

    def _company_wait(self, world: World, a: Assignment, me: str, mate_id: str, mate: str) -> str:
        """Varför uppdraget inte kommer genast."""
        out = ""
        if a.task is not None and a.told_t is not None and not self._company_ready(world, me):
            out += f" UPPGIFT {a.n} GÄLLER FÖRST."
        if (at := self._due_in(world, mate_id)) is not None:
            out += f" {mate} GÖR SIG KLAR, SENAST KL {self._clock(at)}."
        elif not self._company_ready(world, mate_id) and self._at_sea(world, mate_id) and any(b.id == mate_id for b in world.boats):
            out += f" {mate} HAR EN EGEN UPPGIFT FÖRST."
        return out + " ORDERN KOMMER NÄR NI BÅDA ÄR KLARA."

    # ------------------------------------------------------------------ slutrapporten
    def company_lines(self, world: World, boat_id: str) -> list[str]:
        """Vem båten seglade ihop med, hur länge och vad de löste: en mening per par."""
        out = []
        for c in (c for c in self.companies if boat_id in c.boats):
            solved, p = self._company_solved(world, c), self._mission(c)
            if p is not None and p.state == "pågår" and self._coop_result(p, p.boats[0]) in SOLVED:
                solved += 1                             # det sista, vars huvuddel är gjord
            what = "" if not solved else " och löste ett gemensamt uppdrag" if solved == 1 else f" och löste {solved} gemensamma uppdrag"
            out.append(f"Vi seglade tillsammans med {boat_name(c.mate(boat_id))} i {hours((c.over_t or world.time) - c.since)}{what}.")
        return out
