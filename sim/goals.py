"""Uppdragsmål (sanning): scenariot lägger dem i `World.goals`, världen prövar dem varje tick.

Varje mål har `check(world) -> bool`. Sant betyder att kontrollen ska sluta för det här
ticket: målet har avslutat spelet med `world.end(...)`, eller det väntar på något (t.ex.
brytningsljud) och inget annat mål ska få avsluta under tiden. Målen prövas i `RANK`-ordning,
så ett scenario behöver inte bry sig om i vilken ordning det lägger till dem.

Det som sker under spelet (sänkta fartyg, bilder, sända rapporter, grundstötning) skrivs
fortfarande i `World.mission` av de delar som ser det; målen läser därifrån.

Nytt mål: en ny klass här med `RANK` och `check`, ingen ändring i `World`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from .geo import distance

if TYPE_CHECKING:
    from .world import World

NO_DIVE_M = 3.0             # djupare än så räknas som dykt (förbud i fjorden)


@dataclass
class Goal:
    RANK: ClassVar[int] = 50

    def check(self, world: World, boat=None) -> bool:
        raise NotImplementedError


@dataclass
class NuclearFired(Goal):
    """Kärnladdningen har detonerat: spelet slutar (utfallet `nuclear`) efter `delay_s`, före
    sänkt-målen (de väntar 45 s), så att det är detta och inget annat som blir utfallet. Alla
    scenarier har det (`Game` lägger till det). I världen (V1) slutar bara skyttens patrull."""
    delay_s: int = 30
    RANK: ClassVar[int] = 0

    def check(self, world: World, boat=None) -> bool:
        if world.epoch is not None:     # världens hav (V1): bara skyttens patrull är slut, och de andra går vidare
            for bid, t0 in world.mission.get("nuclear_by", {}).items():
                if world.time - t0 >= self.delay_s:
                    world.end("nuclear", boat=bid)
            return False
        t = world.mission.get("nuclear_t")
        if t is None:
            return False
        if world.time - t >= self.delay_s:
            world.end("nuclear")
        return True


@dataclass
class PeaceBroken(Goal):
    """Fredstid (ordern säger inte att det är krig): det första sänkta fiendefartyget avslutar
    spelet (utfallet `peace_broken`) efter brytningsljuden, också när fler fiender finns kvar.
    Sänks den sista fienden gäller scenariots `sank` (världen prövar den före målen). `Game` lägger
    till målet i scenarier utan `Scenario.at_war`."""
    delay_s: int = 45
    RANK: ClassVar[int] = 1

    def check(self, world: World, boat=None) -> bool:
        if not any(v.sunk for v in world.enemy_ships):
            return False
        if world.separate:      # världens områden i fred (7.1): skytten kallas hem, världen och de andra går vidare
            return self._shooters(world)
        t = world.mission.setdefault("peace_broken_t", world.time)
        if world.time - t >= self.delay_s:
            world.end("peace_broken")
        return True


    def _shooters(self, world: World) -> bool:
        by = world.mission.get("sunk_by", {})
        seen = world.mission.setdefault("peace_broken_by", {})
        for v in world.enemy_ships if world.epoch is None or not world.epoch.at_war else ():    # 7.8: krig nu
            shooter = by.get(v.id)
            if world.epoch is not None and shooter not in world.epoch.peace_shots:
                continue                # 7.8: självförsvar, som ordern tillåter
            if v.sunk and shooter is not None and shooter not in seen:
                seen[shooter] = world.time
        for shooter, t in seen.items():
            if world.time - t >= self.delay_s and shooter not in world.boat_outcomes:
                world.end("peace_broken", boat=shooter)
        return False


@dataclass
class PeaceShot(Goal):
    """Världens epok (7.8): en båt som skjutit skarpt i fred eller kris mot stabens order, utan att vara angripen
    (`Epoch.peace_shots`), kallas hem när dess torpeder gått klart, också när de missat. Har de sänkt något är det det
    utfallet som gäller (`peace_broken`, `neutral_sunk`, `own_boat_sunk`). Världen och de andra båtarna går vidare."""
    delay_s: int = 90
    RANK: ClassVar[int] = 3

    def check(self, world: World, boat=None) -> bool:
        from .weapons import Torpedo
        m = world.mission
        for bid, t in world.epoch.peace_shots.items() if world.epoch is not None else ():
            if bid in world.boat_outcomes or world.time - t < self.delay_s or bid in m.get("peace_broken_by", {}) or \
                    bid in m.get("nuclear_by", {}):
                continue
            if any(m.get("sunk_by", {}).get(v) == bid for v in m.get("neutral_sunk_ts", {})) or \
                    any(shooter == bid for shooter, _ in m.get("boats_torpedoed", {}).values()):
                continue
            if not any(isinstance(v, Torpedo) and v.owner_id == bid and not v.done for v in world.contacts):
                world.end("peace_shot", boat=bid)
        return False


@dataclass
class OwnBoatSunk(Goal):
    """En båt har torpederat en annan spelares båt (7.0, världens områden med `World.separate`): skyttens patrull
    slutar för sig (`own_boat_sunk`, återkallad till Poljarnyj) efter brytningsljuden; den träffade båtens förlust
    avgör `OwnShip.update` (`weapons._hit_boat`). Världen och de andra båtarna går vidare."""
    outcome: str = "own_boat_sunk"
    delay_s: int = 45
    RANK: ClassVar[int] = 2

    def check(self, world: World, boat=None) -> bool:
        from .ownship import boat_name
        for victim, (shooter, t) in world.mission.get("boats_torpedoed", {}).items():
            if world.time - t >= self.delay_s and shooter not in world.boat_outcomes:
                world.end(self.outcome, boat=shooter, cause=f"{boat_name(victim)} sänkt av egen torped")
        return False


@dataclass
class StrikeGoal(Goal):
    """Anfall: sänkt minst ett mål och ingen jägare har oss `clear_s` efter senaste
    sänkningen; eller alla mål har passerat och ligger `miss_nm` bort utan att något sänkts."""
    targets: list[str]
    outcome: str
    miss_outcome: str
    clear_s: int = 600
    miss_nm: float = 8.0
    RANK: ClassVar[int] = 10

    def check(self, world: World, boat=None) -> bool:
        targets = [v for v in world.contacts if v.id in self.targets]
        sunk = [v for v in targets if v.sunk]
        if sunk:
            if world.time - world.mission.get("last_sink_t", 0) >= self.clear_s and \
                    not any(world._hunting_us(ai, boat=boat) for ai in world.ais):
                world.end(self.outcome, sunk=len(sunk))
                return True
            return False
        o = world._boat(boat).state
        alive = [v for v in targets if not v.sunk]
        if alive and all(
                distance(o.x, o.y, v.state.x, v.state.y) > self.miss_nm
                and (o.x - v.state.x) * math.sin(math.radians(v.state.course))
                + (o.y - v.state.y) * math.cos(math.radians(v.state.course)) < 0
                for v in alive):
            world.end(self.miss_outcome)
            return True
        return False


@dataclass
class PhotoGoal(Goal):
    """Ett spaningsfoto minst så här bra (`mission["best_photo"]`)."""
    quality: int
    outcome: str
    RANK: ClassVar[int] = 20

    def check(self, world: World, boat=None) -> bool:
        if world.mission.get("best_photo", -1) >= self.quality:
            world.end(self.outcome)
            return True
        return False


@dataclass
class RecordGoal(Goal):
    """Inspelning: sonar har spelat in målet länge nog med gott ljud (`mission["recorded"]`, ids
    som sonarrummet antecknat). `outcome` None: inspelningen avslutar inte spelet (utvägen
    kräver den i stället). Har målet passerat `miss_y` söderut utan inspelning: `miss_outcome`."""
    target_id: str
    outcome: str | None
    miss_outcome: str
    miss_y: float
    RANK: ClassVar[int] = 25

    def check(self, world: World, boat=None) -> bool:
        if self.target_id in world.mission.get("recorded", ()):
            if self.outcome is not None:
                world.end(self.outcome)
                return True
            return False
        target = next((v for v in world.contacts if v.id == self.target_id), None)
        if target is not None and target.state.y < self.miss_y:
            world.end(self.miss_outcome)
            return True
        return False


@dataclass
class ReportGoal(Goal):
    """Rapport sänd inom sambandsfönstret och, när det stängt, ingen jägare som har oss.
    `contact_sigma_nm`: bara ett datum så skarpt räknas (en pejling av sändningen gör det inte)."""
    t_from: int
    t_to: int
    outcome: str
    miss_outcome: str
    contact_sigma_nm: float | None = None
    RANK: ClassVar[int] = 30

    def check(self, world: World, boat=None) -> bool:
        if world.time < self.t_to:
            return False
        # någon rapport i fönstret räcker: en senare rapport (medan vi väntar på att jägaren
        # tappar oss) gör inte den i tid ogiltig
        last = world.mission.get("last_report_t")
        times = world.mission.get("report_times") or ([last] if last is not None else [])
        if not any(self.t_from <= t <= self.t_to for t in times):
            world.end(self.miss_outcome)
            return True
        if not any(world._hunting_us(ai, max_sigma=self.contact_sigma_nm, boat=boat) for ai in world.ais):
            world.end(self.outcome)
            return True
        return False


@dataclass
class SurfaceNearGoal(Goal):
    """I ytläge inom `radius_nm` från ett föremål (t.ex. drivstationen)."""
    target_id: str
    radius_nm: float
    outcome: str
    RANK: ClassVar[int] = 40

    def check(self, world: World, boat=None) -> bool:
        if not world._boat(boat).surfaced:
            return False
        target = next((v for v in world.contacts if v.id == self.target_id), None)
        if target is not None and world.true_range(target, boat=boat) <= self.radius_nm:
            world.end(self.outcome)
            return True
        return False


@dataclass
class GroundingFails(Goal):
    """Grundstötning (`mission["grounded_t"]`) avslutar uppdraget."""
    outcome: str
    RANK: ClassVar[int] = 50

    def check(self, world: World, boat=None) -> bool:
        if "grounded_t" in world.mission:
            world.end(self.outcome)
            return True
        return False


@dataclass
class NoDiveInFjord(Goal):
    """Dykning innanför fjordens mynning avslutar uppdraget."""
    outcome: str
    RANK: ClassVar[int] = 60

    def check(self, world: World, boat=None) -> bool:
        if world._boat(boat).state.depth > NO_DIVE_M and world._in_fjord(boat=boat):
            world.end(self.outcome)
            return True
        return False


@dataclass
class DuelGoal(Goal):
    """Övningsduellen (två båtar): en övningstorped som går under den andra båtens skrov är en träff.
    Första träffen avgör; övningsledningen räknar, båtarna får veta det när duellen är slut."""
    RANK: ClassVar[int] = 40

    def check(self, world: World, boat=None) -> bool:
        from .weapons import Torpedo
        for t in world.contacts:
            if not (isinstance(t, Torpedo) and t.spec.exercise and t.owner_id):
                continue
            for b in world.boats:
                if b.id != t.owner_id and t.under.get(b.id, 9.9) <= 1.0:
                    world.end("duel", winner=t.owner_id,
                              per_boat={x.id: "duel_won" if x.id == t.owner_id else "duel_lost"
                                        for x in world.all_boats})
                    return True
        return False


@dataclass
class TrainingGoal(Goal):
    """Övningen klar: övningsledaren sätter `done_t` när sista steget är avbockat."""
    outcome: str
    done_t: int | None = None
    RANK: ClassVar[int] = 70

    def finish(self, boat_id: str, t: int) -> None:
        """Båten har gjort sista steget: målet räknas från t (en båt: för världen)."""
        self.done_t = t

    def check(self, world: World, boat=None) -> bool:
        if self.done_t is not None and world.time >= self.done_t:
            world.end(self.outcome)
            return True
        return False


@dataclass
class TrialGoal(TrainingGoal):
    """Provturen från Poljarnyj (7.6, `scenario/hamnen.py`), per båt: övningsledaren säger när en båt är klar (`finish`),
    och då slutar den, om den är ensam. I världen (`World.separate`) slutar den inte: staben skickar den vidare till Norska
    havet (`stations/passage.py`, 7.7), och de andra vid kajen och till sjöss går vidare."""
    done: dict[str, int] = field(default_factory=dict)      # båtens id → när dess anmälan nått staben

    def finish(self, boat_id: str, t: int) -> None:
        self.done.setdefault(boat_id, t)

    def check(self, world: World, boat=None) -> bool:
        for bid, t in self.done.items():
            if not world.separate and world.time >= t and bid not in world.boat_outcomes:
                world.end(self.outcome, boat=bid)
        return world.outcome is not None


@dataclass
class EscapeGoal(Goal):
    """Ut ur området (`margin_nm` utanför kvadraten, eller söder om `y_below`), i undervattensläge
    och ingen jägare har oss. `requires_photo`: inte utan ett foto minst så bra."""
    margin_nm: float
    outcome: str
    requires_photo: int | None = None
    y_below: float | None = None
    requires_record: str | None = None     # inte utan inspelningen av detta mål (RecordGoal)
    requires_flag: str | None = None       # inte förrän ett telegram satt flaggan (t.ex. recalled)
    RANK: ClassVar[int] = 90

    def check(self, world: World, boat=None) -> bool:
        if self.requires_flag is not None and not world.mission.get(self.requires_flag):
            return False
        if self.requires_photo is not None and \
                world.mission.get("best_photo", -1) < self.requires_photo:
            return False
        if self.requires_record is not None and \
                self.requires_record not in world.mission.get("recorded", ()):
            return False
        out = world._boat(boat).state.y < self.y_below if self.y_below is not None \
            else world._outside_area(self.margin_nm, boat=boat)
        if not world._boat(boat).surfaced and out and not any(world._hunting_us(ai, boat=boat) for ai in world.ais):
            world.end(self.outcome)
            return True
        return False


@dataclass
class PatrolGoal(Goal):
    """Världspatrullen (`scenario/varld.py`), per båt: en båt är klar när staben kallat hem just den
    (`mission["recalled_boats"]`, `campaign.WorldTheatre`) och den lämnat området i undervattensläge utan att
    någon har den. Världen slutar (`outcome`) när alla båtar är klara eller sänkta, också de som vilar
    (`World.all_boats`); en båt som är klar före de andra ligger kvar utanför kanten, eller (`World.separate`, världens
    områden, M5.4) slutar och tas ur havet (`Sea.retire`)."""
    margin_nm: float
    outcome: str = "patrol_done"
    done: list[str] = field(default_factory=list)
    RANK: ClassVar[int] = 90

    def check(self, world: World, boat=None) -> bool:
        recalled = world.mission.get("recalled_boats", ())
        for b in world.boats:
            if b.id in self.done or b.sunk or b.id not in recalled:
                continue
            if not b.surfaced and world._outside_area(self.margin_nm, boat=b) and \
                    not any(world._hunting_us(ai, boat=b) for ai in world.ais):
                self.done.append(b.id)
                world.mission.setdefault("patrol_done", []).append({"boat": b.id, "t": world.time})
                if world.separate:          # varje båt för sig (M5.4): den här är hemma, de andra går vidare
                    world.end(self.outcome, boat=b.id)
        if self.done and all(b.id in self.done or b.sunk for b in world.all_boats):   # också de som vilar
            world.end(self.outcome)
            return True
        return False


@dataclass
class ShakeGoal(Goal):
    """Skaka av en förföljare (Svansen): ingen jägare har haft oss på `quiet_s` sekunder, i
    undervattensläge. Räknas från `since_t` (överlämnandet), så att vaktens minuter inte räknas."""
    outcome: str
    quiet_s: int = 600
    since_t: int = 0
    last_hunted_t: int = 0
    RANK: ClassVar[int] = 90

    def check(self, world: World, boat=None) -> bool:
        if world._boat(boat).surfaced or any(world._hunting_us(ai, boat=boat) for ai in world.ais):
            self.last_hunted_t = world.time
            return False
        if world.time - max(self.last_hunted_t, self.since_t) >= self.quiet_s:
            world.end(self.outcome)
            return True
        return False


def report_summary(world: World, windows: list[int], window_len: int, boat: str | None = None) -> dict:
    """Radions del i slutrapporten (sanning): sambandstillfällen med rapport och hur väl det vi
    rapporterade stämde (`mission["report_truth"]`, antecknat av radion när den sände). `boat`: bara den båtens
    rapporter och sambandstider från dess inträde (varje båt för sig, M5.4)."""
    truth = world.mission.get("report_truth", [])
    if boat is None:
        times = [r.t for r in world.mission.get("reports", [])]
        since = None
    else:
        truth = [t for t in truth if t.get("boat") == boat]
        times = [t["t"] for t in truth]
        since = world.boarded_t(boat)
    reports = times
    passed = [w0 for w0 in windows if w0 <= world.time and (since is None or w0 + window_len > since)]
    with_report = sum(1 for w0 in passed if any(w0 <= t <= w0 + window_len for t in times))
    own = [t["own_err_nm"] for t in truth]
    contacts = [c for t in truth for c in t["contacts"]]
    return {
        "windows": len(passed),
        "windows_reported": with_report,
        "reports": len(reports),
        "own_err_nm": max(own) if own else None,
        "contact_pos_err_nm": (sorted(c["pos_err_nm"] for c in contacts)[len(contacts) // 2]
                               if contacts else None),
        "contact_course_err": (sorted(c["course_err"] for c in contacts)[len(contacts) // 2]
                               if contacts else None),
        "contacts_reported": len({c["designation"] for c in contacts}),
    }


COUNCIL_TRUTH_S = 30 * 60      # sjunkbomberna så långt tillbaka jämförs med rådets bedömning
COUNCIL_NEAR_M = 600           # och så nära oss


def council_summary(world: World, boat: str | None = None) -> list[dict]:
    """Kärnvapenrådet i slutrapporten (sanning): varje råd med vad zampoliten och starpom sa,
    det de trodde (skarpt angrepp eller inte) och vad sjunkbomberna nära oss verkligen var
    (`mission["councils"]`, antecknat av torpedrummet när rådet hölls). `boat`: bara den båtens råd."""
    return [c for c in world.mission.get("councils", []) if boat is None or c.get("boat") == boat]
