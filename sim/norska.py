"""Norska havets uppdrag (9.6): Svansen och Duellen. Sanning; en del av `uppdrag.TaskingMixin`.

- **Svansen** (`_tail_task`, aldrig som första order eller på begäran). `svansen`s jaktubåt läggs i båtens döda sektor. Den håller
  sig till att följa tills ordern nått båten (`_tail_told`); i krig anfaller den om den har oss `TAIL_ATTACK_MIN` minuter efter det,
  i fred och kris aldrig. Klart när besättningen konstaterar att vi är fria (`stations/tail.py`, `mission["shaken"]`): staben har inget annat att
  gå på, och räknar därför aldrig annorlunda än de. Hade den oss ändå står det i `mission["tails"]`, för mätningen.
- **Duellen mot den amerikanska ubåten** (`_duel_task`). Den vaktar en ruta; vi ska finna och rapportera den. I krig får den
  sänkas, men den skjuter bara
  om den hört oss skjuta, som områdets andra jaktubåtar (`subpatrol.py`): scenariots skjuter så fort den hör oss, och i världen följde den
  oss osedd medan jagarna jagade och fällde ja-boten i 5 av 16 spel. Klart när en rapport bär den (`duellen.is_quarry`, samma fråga som radion ställer), eller den är sänkt.
- **Övningsduellen** (`_exercise_task`, bara utan krig, bara med två kaptener utan uppdrag). Båda får ordern vid samma
  tillfälle, samma mötesplats och varandras namn. Den som först rapporterar den andra, klassad, eller vars övningstorped går under
  den andras skrov (ÖT, som `goals.DuelGoal`) vinner. Torpedrummet laddar övningstorpeder av ordern (`torpedo_room/drill.py`); de
  sänker inget och gör ingen jagare skarp. Staben svarar på rapporten
  (`TaskReply`): den vet var båtarna är, besättningen kan inte skilja två av våra åt på ljudet. En kapten som lämnar ställer in den.
  Att den är slut sägs genast på långvåg, till båda: då vet besättningen att en ubåt inte längre är övningens.
"""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Any

from .duellen import DUEL, EXERCISE, TAIL, is_quarry
from .geo import bearing_to, distance
from .medbatar import is_staff
from .ownship import boat_name
from .radiogram import RadioMessage
from .theatre import STEP_S, Task, _compass
from .weapons import Torpedo

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ownship import OwnShip
    from .world import World

NORSKA_KINDS = (TAIL, DUEL, EXERCISE)
AREA = "norska"
TAIL_MAX_S = 3 * 3600
TAIL_EVERY_S = 3 * 3600
# i krig, efter ordern: scenariots 12–16 räcker inte för att höra om den och skaka av den (ja-boten sänkt i 7 av 16), och fri blir
# man i krig först efter 35 tysta minuter (`tail.FREE_WAR_S`): med 25–35 förlorade den 9 av 48, med 40–50 5 av 48
TAIL_ATTACK_MIN = (40, 50)
DUEL_MAX_S = 3 * 3600
DUEL_SIGMA_NM = 1.0
DUEL_BOX_NM = 2.0               # upplägget har ± 4: den hörs på 1,5 och hittades då i 5 av 16 (ja-boten, fred och kris)
EXERCISE_MAX_S = 4 * 3600
EXERCISE_NM = (6.0, 24.0)       # så långt mellan båtarna: nära nog för en timmes väg var, inte redan inom hörhåll
EXERCISE_DEPTH_M = 150.0
EXERCISE_SIGMA_NM = 0.3
RIVAL_AWAY_S = 15 * 60          # den andra kaptenen borta så länge: övningen ställs in


class NorskaMixin:
    """Norska havets uppdrag, som `uppdrag.TaskingMixin` ärver."""

    def _in_norska(self) -> bool:
        return self.adef is not None and self.adef.key == AREA

    def _norska_home(self, world: World) -> None:
        """Uppdraget är avgjort (eller tillbakadraget): ubåten som låg ute för det går hem utan att skjuta, och upplägget är slut.
        Annars låg den kvar i timmar, i krig med order att skjuta, och båten fick inget nytt upplägg under tiden. Avgjort är det också
        när båten är sänkt, omplacerad eller har en annan uppgift: annars gick ubåten på närmaste båt i stället."""
        for t in self.tasks:
            if t.kind not in (TAIL, DUEL):
                continue
            if t.result is None and (not self._at_sea(world, t.boat) or (a := self.assignments.get(t.boat)) is None or a.task is not t):
                t.result = "inställd"
            if t.result is None:
                continue
            for s in self.tasks:
                if s.setup and s.result is None and s.targets == t.targets:
                    s.result = "borta"
                    for ai in self._tail_ais(world, t):
                        ai.until, ai.roe, ai.provoked, ai.shadow_until = min(ai.until, world.time), "observe", False, None
                        ai.state, ai.datum, ai.datums = "patrol", None, []

    # ------------------------------------------------------------------ svansen
    def _tail_task(self, world: World, boat: OwnShip) -> Task | None:
        from .scenario.varldsupplagg import lay_out
        # egen takt, inte uppläggens (`SETUP_EVERY_S`): duellen kommer före, och svansen fick då nästan aldrig plats
        if not self._in_norska() or world.time - max((t.t_spawn for t in self.tasks if t.kind == TAIL and t.boat == boat.id
                                                      and t.result != "inställd"),
                                                     default=-10**9) < TAIL_EVERY_S \
                or (setup := lay_out(self, world, boat, "svansen")) is None:
            return None
        ai = setup.ais[0]
        ai.provoked, ai.roe, ai.shadow_until = False, "observe", None       # den väntar med anfallet tills ordern nått båten
        return self._own(world, boat, TAIL, list(setup.targets), world.time + TAIL_MAX_S + 3600)

    def _tail_told(self, world: World, t: Task) -> None:
        """Ordern är mottagen: tiden räknas härifrån, också skuggarens (i krig)."""
        now = world.time
        t.t_done = now + TAIL_MAX_S + 3600
        for ai in self._tail_ais(world, t):
            ai.shadow_until = self._attack_from(t, now) if self.at_war else None

    @staticmethod
    def _attack_from(t: Task, now: int) -> int:
        return now + 60 * random.Random(f"svans:{t.n}:{now}").randint(*TAIL_ATTACK_MIN)

    @staticmethod
    def _tail_ais(world: World, t: Task) -> list[Any]:
        return [ai for ai in world.ais if any(ai.vessel is v for v in t.targets)]

    def _judge_tail(self, world: World, boat: OwnShip, a: Assignment) -> None:
        t, now, ais = a.task, world.time, self._tail_ais(world, a.task)
        for ai in ais:                      # skakad av i tid anfaller den inte; hittar den oss igen efter det gör den det
            if self.at_war and ai.shadow_until is None:         # kriget kom medan den följde oss: tiden räknas härifrån
                ai.shadow_until = self._attack_from(t, now)
            ai.provoked = ai.provoked or self.at_war and now >= ai.shadow_until and ai.aware()
        free = any(r["boat"] == boat.id and r["t"] >= a.told_t for r in world.mission.get("shaken", []))
        if free or not ais:
            world.mission.setdefault("tails", []).append(
                {"boat": boat.id, "t": now, "still": any(ai.aware() for ai in ais)})
            self._resolve_for(world, a, "undkom")
        elif now - a.told_t >= TAIL_MAX_S:
            self._resolve_for(world, a, "missad")

    # ------------------------------------------------------------------ duellen mot den amerikanska ubåten
    def _duel_task(self, world: World, boat: OwnShip) -> Task | None:
        if not self._in_norska() or (setup := self._lay_out(world, boat, "jakten")) is None:
            return None
        ai = setup.ais[0]
        x, y = (ai.box[0] + ai.box[2]) / 2, (ai.box[1] + ai.box[3]) / 2
        ai.box = (x - DUEL_BOX_NM, y - DUEL_BOX_NM, x + DUEL_BOX_NM, y + DUEL_BOX_NM)
        return self._own(world, boat, DUEL, list(setup.targets), world.time + DUEL_MAX_S + 3600, (x, y))

    def _judge_duel(self, world: World, a: Assignment, new: list[tuple[Any, dict]]) -> None:
        from .uppdrag import TaskReply
        t, n = a.task, a.n
        if any(is_quarry(DUEL, c.classification, c.x, c.y, t.at) for r, _ in new for c in r.contacts):
            self._resolve_for(world, a, "rapporterad")
            more = " DEN FÅR ANGRIPAS." if self.at_war else ""
            a.free = False
            a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. RAPPORTEN OM DEN AMERIKANSKA UBÅTEN ÄR MOTTAGEN. UPPGIFT {n} ÄR LÖST.{more} "
                                     "NY ORDER VID NÄSTA SAMBANDSTILLFÄLLE.", ("patrull",)))
        elif world.time - a.told_t >= DUEL_MAX_S:
            self._resolve_for(world, a, "missad")
        elif any("ubåt" in c.classification for r, _ in new for c in r.contacts):
            self._not_it(a, "DEN AMERIKANSKA UBÅTEN VI SÖKER")

    @staticmethod
    def _not_it(a: Assignment, what: str) -> None:
        from .uppdrag import TaskReply
        a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. UBÅTEN I ER RAPPORT GODTAS INTE SOM {what}. UPPGIFT {a.n} GÄLLER."))

    # ------------------------------------------------------------------ övningsduellen
    def _exercise_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        """Mot en annan kapten som också är utan uppdrag. Ger den andra sin order med detsamma."""
        if not self._in_norska() or self.at_war:
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        for other in world.boats:
            o = self.assignments.get(other.id)
            if other is boat or o is None or is_staff(world, other.id) or not self._may_exercise(world, other, o):
                continue
            ox, oy, _ = self._staff_picture(world, other, o)
            at = (x + ox) / 2, (y + oy) / 2
            if not EXERCISE_NM[0] <= distance(x, y, ox, oy) <= EXERCISE_NM[1] or not self._inside(*at, -2.0) \
                    or not self._deep(world, *at, EXERCISE_DEPTH_M):
                continue
            until = world.time + EXERCISE_MAX_S + 600
            mine, theirs = (self._own(world, b, EXERCISE, [], until, at) for b in (boat, other))
            mine.rival, theirs.rival = other.id, boat.id
            o.last = EXERCISE
            self._give(o, theirs)
            return mine
        return None

    def _may_exercise(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        return self._at_sea(world, boat.id) and a.task is None and not a.entry and not a.recalled and not a.recall_queued \
            and a.transfer is None and a.bound is None and a.asked is None and self._pair_of(boat.id) is None \
            and self._company(boat.id) is None              # (ett gemensamt, frågat eller lovat)

    def _judge_exercise(self, world: World, boat: OwnShip, a: Assignment, new: list[tuple[Any, dict]]) -> None:
        t, o = a.task, self.assignments.get(a.task.rival)
        paired = o is not None and o.task is not None and o.task.kind == EXERCISE and o.task.rival == boat.id
        a.post_s = 0 if any(b.id == t.rival for b in world.boats) else a.post_s + STEP_S
        if not paired or not self._at_sea(world, t.rival) or a.post_s >= RIVAL_AWAY_S or self.at_war:
            why = "KRIGET HAR BÖRJAT" if self.at_war else f"{boat_name(t.rival)} HAR LÄMNAT DEN"
            self._exercise_over(world, a, "inställd", f"ÖVNINGEN ÄR INSTÄLLD, {why}.")
            if paired:
                self._exercise_over(world, o, "inställd", "ÖVNINGEN ÄR INSTÄLLD.")
            return
        if (hit := self._drill_hit(world, boat.id, t.rival, min(x.told_t for x in (a, o) if x.told_t is not None))) is not None:
            clock, won = self._clock(world.time), hit == boat.id
            for x, me, other in ((a, won, t.rival), (o, not won, boat.id)):
                self._exercise_over(world, x, "vunnen" if me else "förlorad",
                                    f"ER ÖVNINGSTORPED GICK UNDER {boat_name(other)} KL {clock}. ÖVNINGEN ÄR VUNNEN." if me else
                                    f"EN ÖVNINGSTORPED FRÅN {boat_name(other)} GICK UNDER ER KL {clock}. ÖVNINGEN ÄR FÖRLORAD.")
            return
        # klassningen ur rapporten (samma krav som radion ombord), och vems båt det var ur det staben vet om sina egna båtar
        if any(c["id"] == t.rival and is_quarry(EXERCISE, s.classification, s.x, s.y, t.at)
               for r, truth in new for c in truth["contacts"] for s in r.contacts if s.designation == c["designation"]):
            clock = self._clock(world.time)
            self._exercise_over(world, a, "vunnen", f"NI FANN {boat_name(t.rival)} FÖRST. ÖVNINGEN ÄR VUNNEN.")
            self._exercise_over(world, o, "förlorad", f"{boat_name(boat.id)} RAPPORTERADE ERT LÄGE KL {clock}. ÖVNINGEN ÄR FÖRLORAD.")
        elif world.time - t.t_spawn >= EXERCISE_MAX_S:
            for x in (a, o):
                self._exercise_over(world, x, "oavgjord", "INGEN FANN DEN ANDRA I TID. ÖVNINGEN SLUTADE OAVGJORD.")
        elif any("ubåt" in c.classification for r, _ in new for c in r.contacts):
            self._not_it(a, boat_name(t.rival))

    @staticmethod
    def _drill_hit(world: World, one: str, other: str, since: int) -> str | None:
        """Vems övningstorped har gått under den andras skrov sedan `since`: båtens id, den först skjutna."""
        hits = [(c.launch_t, c.owner_id) for c in world.contacts if isinstance(c, Torpedo) and c.spec.exercise and c.launch_t >= since
                and (c.owner_id == one and c.under.get(other, 9.9) <= 1.0 or c.owner_id == other and c.under.get(one, 9.9) <= 1.0)]
        return min(hits)[1] if hits else None

    def _exercise_over(self, world: World, a: Assignment, result: str, text: str) -> None:
        """Avgjord, med beskedet i kön. Den som aldrig fick ordern får inget veta."""
        from .uppdrag import TaskReply
        told, n = a.told_t is not None, a.n
        self._resolve_for(world, a, result)
        if told:
            a.free = False
            a.queue.append(TaskReply(f"FRÅN HUVUDSTABEN. UPPGIFT {n}: {text}", ("patrull",), urgent=True))

    # ------------------------------------------------------------------ avgörandet och telegrammen
    def _judge_norska(self, world: World, boat: OwnShip, a: Assignment) -> None:
        t = a.task
        if t.kind == TAIL:
            self._judge_tail(world, boat, a)
            return
        since = max(a.told_t, t.read_t + 1)
        new = [(r, by) for r, by in zip(world.mission.get("reports", []), world.mission.get("report_truth", []))
               if r.t >= since and by.get("boat") == boat.id]
        if new:
            t.read_t = max(r.t for r, _ in new)
        if t.kind == DUEL:
            self._judge_duel(world, a, new)
        else:
            self._judge_exercise(world, boat, a, new)

    def _norska_message(self, world: World, boat: OwnShip, a: Assignment, t: Task) -> RadioMessage | None:
        if t.result is not None:
            return None
        head = f"FRÅN HUVUDSTABEN. UPPGIFT {a.n}. "
        if t.kind == TAIL:
            until = world.time + TAIL_MAX_S
            fire = "DEN FÅR ANGRIPAS, OCH DEN KAN ANFALLA." if self.at_war else "ANFALL FÅR INTE SKE."
            return RadioMessage(
                head + "EN AMERIKANSK ATOMUBÅT SKUGGAR ER TROLIGEN AKTERIFRÅN, I ERT EGET KÖLVATTEN. LYSSNA AKTERUT, SKAKA AV DEN "
                f"OCH SÄND INTE FÖRRÄN NI ÄR FRIA. UPPGIFTEN GÄLLER TILL KL {self._clock(until)}. {fire}", {"tasks": (TAIL,), "task_until": until})
        ox, oy, words = self._origin(world, boat, a)

        def at(x: float, y: float) -> str:
            return f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        if t.kind == DUEL:
            fire = "DEN FÅR ANGRIPAS." if self.at_war else "ANFALL FÅR INTE SKE."
            return RadioMessage(
                head + f"EN AMERIKANSK ATOMUBÅT PATRULLERAR EN RUTA {at(*t.at)}. SÖK UPP DEN UTAN ATT UPPTÄCKAS OCH RAPPORTERA DESS "
                f"LÄGE, KURS OCH FART SENAST KL {self._clock(world.time + DUEL_MAX_S)}. {fire}",
                {"tasks": ("rapport", DUEL), "report_requested": True, "task_until": world.time + DUEL_MAX_S}, (t.name, *t.at, DUEL_SIGMA_NM, world.time))
        other = next((b for b in world.all_boats if b.id == t.rival), None)
        if other is None:
            return None
        x, y, _ = self._staff_picture(world, other, self.assignment(other))
        name = boat_name(t.rival)
        return RadioMessage(
            head + f"ÖVNING MOT {name}, SOM NU LIGGER {at(x, y)} OCH HAR SAMMA ORDER. GÅ I UNDERVATTENSLÄGE TILL MÖTESPLATSEN "
            f"{at(*t.at)}. DEN SOM FÖRST RAPPORTERAR DEN ANDRES LÄGE, KURS OCH FART, ELLER SKJUTER EN ÖVNINGSTORPED SOM GÅR UNDER DESS SKROV, "
            "HAR VUNNIT. ÖVNINGEN SLUTAR KL "
            f"{self._clock(t.t_spawn + EXERCISE_MAX_S)}. INGA SKARPA VAPEN FÅR ANVÄNDAS.",
            {"tasks": ("rapport", EXERCISE), "report_requested": True, "task_until": t.t_spawn + EXERCISE_MAX_S}, (t.name, *t.at, EXERCISE_SIGMA_NM, world.time))
