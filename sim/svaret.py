"""Vad en rapport leder till hos staben (RA1 och RA2, `docs/historik/uppdrag/rapporterna.md`): en annan båt skickas, eller en fråga tillbaka.
Sanning: `uppdrag.TaskingMixin` ärver delen här. Bara i haven med en epok.

Allt räknas ur det som sänts (`dispatch.SentReport`): läget, kursen och farten i rapporten, framräknade med dem. Är rapporten fel blir
följden också fel, och staben säger aldrig mer om fienden än en båt har rapporterat. Högst en följd per rapport (`foljder.py`).

- **En annan båt skickas** (`_send_other`). En rapport om en konvoj eller ett fartyg med god lösning: en spelares båt utan uppdrag, annars en
  medbåt med ett lugnt uppdrag, som når dit får ordern genast på långvåg. Konvojen och transportfartygen ska följas, i krig anfallas,
  jagaren ska följas, och ubåtens väg ska bevakas (den går inte att följa). Uppgiften är en vanlig (`theatre.Task` med `origin`), så
  ombord är allt som i de andra uppdragen. Har en båt redan order om målet skickas ingen. Den som rapporterade får veta vem som går och,
  när den båten själv har rapporterat eller tiden är ute, hur det gick. Når ingen dit och är båten som rapporterade ledig får den målet
  själv (`_take_it`): så gör rapporten skillnad också för en ensam kapten. Det gör den också när den är ledig och klart närmare än den
  andra kaptenen, och en kapten som själv nyss rapporterat ett mål skickas inte till någon annans (`_own_find`).
- **En medbåt** skickas bara mot det hon hinner (`_staff_can`): konvojen, tankfartyget och transportfartyget, posten på en ubåts väg, och
  annat vars rapporterade fart inte är högre än hennes. En jagare i 15 knop fann hon nästan aldrig (`kalibrering/rapportens_vag.py`).
- **Ingen båt** (`_nobody`): går ingen dit får den som rapporterade ett kort besked, om inget annat blivit rapportens följd vid nästa
  steg. Högst ett per båt och `SEND_EVERY_S`, och inte igen om samma mål. Inget till den som ska vara tyst eller vars rapport fått ett
  eget svar (`QUIET`: duellen, det första uppdraget). Beskedet hindrar ingen följdfråga.
- **Följdfrågan** (`_ask`). Är lösningen osäker ber staben samma båt att rapportera kontakten igen inom `ANSWER_S`. Svaret avgör:
  stämmer det ger det båten nästa uppgift, om den är fri, annars går en annan båt, annars väntar uppgiften tills båten är fri
  (`_confirmed_task`). Stämmer det inte, eller var kontakten något annat, skickas ingen. Ingen kapten tas från ett uppdrag han har,
  och ingen fråga ställs till den som ska vara tyst (`QUIET`), eller nyss var jagad. Får båten en sådan order medan frågan är öppen faller
  frågan (`_silenced`). En god rapport om samma mål, från vilken kapten som helst, avgör den (`_replaces`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .duellen import DUEL, EXERCISE, QUARRY_NM, TAIL
from .foljder import note, taken
from .geo import bearing_to, distance
from .medbatar import is_staff
from .radiogram import RadioMessage
from .reports import Quality
from .theatre import CLEAR_S, TASK_ORDER, Task, _compass

if TYPE_CHECKING:
    from .campaign import Assignment, FriendReport
    from .dispatch import SentReport
    from .ownship import OwnShip
    from .world import World

READ_MAX_S = 10 * 60            # en äldre rapport ger ingen följd (hav sparade före den här delen)
CONTACT_MAX_S = 30 * 60         # inte heller en kontakt vars lösning var äldre än så när rapporten skrevs
MEET_MAX_S = 2 * 3600            # den andra båten når målet, eller dess väg, på så lång tid
SENT_MAX_S = 3 * 3600    # så länge gäller uppgiften …
SILENT_S = 20 * 60              # … och så länge till väntar staben på ett ord om hur det gick
SHOT_NM = 2.0                    # ett anfall på målet i båtens egen rapport: så nära ska den komma …
SHOT_AFTER_S = 10 * 60          # … och inte tidigare än så, för ordern ska höras och målet kan redan gå ifrån den (UT6)
SAME_NM, SAME_KN = 5.0, 4.0     # så nära det rapporterade, och så mycket till per timme, är det samma mål
ANSWER_S = 60 * 60              # svaret på följdfrågan, från att den nått båten
UNHEARD_S = 40 * 60
ASK_EVERY_S = 90 * 60           # högst en fråga per båt och så lång tid
AGAIN_S = 30 * 60               # får båten målet den själv rapporterade: så länge följer den det innan den rapporterar igen
KEPT_S = 3600                   # så länge väntar den bekräftade kontakten på att båten blir fri
FORGET_S = 12 * 3600            # avgjorda följder glöms efter så lång tid
SEND_EVERY_S = 60 * 60          # högst en båt skickad för en båts rapporter på så lång tid
CLOSER_S = 20 * 60              # är den lediga båten som rapporterade framme så mycket före den andra kaptenen får den målet själv
QUIET = ("inspelning", "jagad", "avledning", "första", TAIL, DUEL, EXERCISE)       # uppdrag där ordern är att tiga, eller rapporten har ett eget svar
CONVOY, TANKER, TRANSPORT, SUB, DESTROYER, PATROL = "KONVOJ", "TANKFARTYG", "TRANSPORTFARTYG", "UBÅT", "JAGARE", "PATRULLBÅT"
ORDER = (CONVOY, TANKER, TRANSPORT, SUB, DESTROYER, PATROL)     # det viktigaste först
BIG, ESCORTS = (CONVOY, TANKER, TRANSPORT), (DESTROYER, PATROL)
THE = {CONVOY: "KONVOJEN", TANKER: "TANKFARTYGET", TRANSPORT: "TRANSPORTFARTYGET", SUB: "DEN FRÄMMANDE UBÅTEN", DESTROYER: "JAGAREN", PATROL: "PATRULLBÅTEN"}
A = {CONVOY: "EN KONVOJ", TANKER: "ETT TANKFARTYG", TRANSPORT: "ETT TRANSPORTFARTYG", SUB: "EN FRÄMMANDE UBÅT", DESTROYER: "EN JAGARE",
     PATROL: "EN PATRULLBÅT"}
NOBODY = "ingen båt"             # följden: beskedet att ingen annan båt kan gå dit
SHIP_KINDS = ("transport", "tanker", "destroyer")
SUB_KINDS = ("submarine", "ssbn")
STAFF_NEAR_NM = 2.0             # så nära målet ska en medbåt hinna: i 8 knop når hon aldrig det som redan gått förbi
HEAR_NM = {"anfall": 4.0, "spaning": 9.0, "följ": 9.0, "bevakning": 1.0}


@dataclass(frozen=True)
class Sighting:
    """En kontakt eller en konvoj i en rapport: läget vid rapportens tid."""
    what: str
    x: float
    y: float
    course: float
    speed: float
    quality: Quality
    t: int
    designation: str = ""
    heard_t: int = -1               # lösningens tid ombord: ett svar på följdfrågan bygger på något hört efter den

    def at(self, now: int) -> tuple[float, float]:
        run, c = self.speed * (now - self.t) / 3600.0, math.radians(self.course)
        return self.x + run * math.sin(c), self.y + run * math.cos(c)

    @property
    def sigma(self) -> float:
        return 1.5 if self.quality >= Quality.GOD else 3.0


@dataclass
class FollowUp:
    """En rapport som staben gjort något av."""
    boat: str                           # den som rapporterade
    report: int                         # rapportens nummer ombord
    seen: Sighting
    state: str                          # frågad, bekräftad, skickad, ingen (beskedet väntar ett steg), slut
    t: int                              # när staben gjorde det
    heard: int | None = None            # frågan nådde båten
    receiver: str = ""                  # båten som skickats, och dess uppgift (`Task.n`)
    task: int = 0
    told: int | None = None             # när den hörde ordern
    sunk: list[str] = field(default_factory=list)       # fartygen den sänkt före ordern
    hits: list[str] = field(default_factory=list)       # sänkta efter den, där målet borde vara …
    others: list[str] = field(default_factory=list)     # … och någon annanstans
    other_told: bool = False            # den har rapporterat en sänkning som inte var målet
    confirmed: bool = False             # målet svarade på följdfrågan
    found: bool = False                 # den har rapporterat målet
    result: str = ""


@dataclass(frozen=True)
class ConfirmAsk:
    """Stabens följdfråga i båtens kö: rapportens nummer."""
    report: int
    urgent: bool = True


@dataclass(frozen=True)
class FollowWord:
    """Vad en rapport ledde till, i kön hos den som sände den; med den andra båtens rapport när den har en."""
    text: str
    report: FriendReport | None = None
    urgent: bool = True
    over: bool = False                  # följdfrågan är avgjord: radion ombord väntar inte på något mer svar


def same(a: Sighting, b: Sighting) -> bool:
    """Kan `b`, som rapporterats senare, vara samma mål som `a`? Konvojen, dess fartyg och dess eskort är ett mål."""
    if a.what != b.what and not (a.what in BIG and b.what in (*BIG, *ESCORTS)) and not (a.what in ESCORTS and b.what in ESCORTS):
        return False
    return near(a, b.x, b.y, b.t)


def near(a: Sighting, x: float, y: float, t: int) -> bool:
    """Ligger (x, y) där det rapporterade målet kan vara vid tiden `t`?"""
    return distance(*a.at(t), x, y) <= SAME_NM + a.sigma + SAME_KN * max(0, t - a.t) / 3600.0


class AnswerMixin:
    """Del av `uppdrag.TaskingMixin`."""

    # ------------------------------------------------------------------ det rapporten säger
    def _sightings(self, world: World, boat_id: str, r: SentReport) -> list[Sighting]:
        """Målen i rapporten, de viktigaste först. En ubåt som kan vara en av våra räknas inte."""
        from .campaign import FRIEND_REPORT_WORDS
        from .knowledge import foreign_submarine
        out = []
        if (cv := r.convoy) is not None:
            near = [c.t for c in r.contacts if distance(*Sighting(CONVOY, c.x, c.y, c.course, c.speed, c.quality, c.t).at(r.t), cv.x, cv.y) <= SAME_NM]
            out.append(Sighting(CONVOY, cv.x, cv.y, cv.course, cv.speed, cv.quality, r.t, heard_t=max(near, default=-1)))
        friends = [b for b in self._friend_boats(world) if b != boat_id]
        for c in r.contacts:
            word = next((w for k, w in FRIEND_REPORT_WORDS if k in c.classification), None)
            if word is None or "sovjetisk" in c.classification or r.t - c.t > CONTACT_MAX_S:
                continue
            x, y = Sighting(word, c.x, c.y, c.course, c.speed, c.quality, c.t).at(r.t)
            if word in BIG and cv is not None and distance(x, y, cv.x, cv.y) <= SAME_NM:
                word = CONVOY                       # ett av konvojens fartyg: ofta säkrare än konvojens egen lösning
            s = Sighting(word, x, y, c.course, c.speed, c.quality, r.t, c.designation, c.t)
            if word == SUB and not foreign_submarine(c.classification) and self._may_be_ours(world, friends, x, y, s.sigma):
                continue
            out.append(s)
        return sorted(out, key=lambda s: (0 if s.what in BIG else ORDER.index(s.what), -int(s.quality), ORDER.index(s.what)))

    def _report_unread(self, world: World, boat_id: str) -> bool:
        """Har båten sänt en rapport som staben inte läst än? Då avgör den nästa uppgift, och valet väntar till nästa steg (10 s)."""
        by = world.mission.get("report_truth", [])
        return world.epoch is not None and any(r.get("boat") == boat_id and world.time - r["t"] <= READ_MAX_S for r in by[self._answers_read:])

    def _reads_reports(self, world: World) -> None:
        """Var 10:e s, efter stabens val: rapporterna som kommit sedan sist, och båtarna som skickats."""
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        n = min(len(reports), len(by))
        for r, truth in zip(reports[self._answers_read:n], by[self._answers_read:n]):
            bid = truth.get("boat")
            if bid is None or world.time - truth["t"] > READ_MAX_S or r.kind not in ("full", "contact", "short"):
                continue
            seen = self._sightings(world, bid, r)
            self._sent_reported(world, bid, r, seen)
            if r.kind == "short" or is_staff(world, bid) or self.world_ending or taken(world, bid, r.number) is not None:
                continue
            boat = next((b for b in world.boats if b.id == bid), None)
            if boat is None or not self._at_sea(world, bid) or self.assignment(boat).first:
                continue
            if not self._answered(world, boat, r, seen):
                self._replaces(world, boat, r, seen)
                self._answers(world, boat, r, seen)
        self._answers_read = n
        self.followups = [f for f in self.followups if f.state != "slut" or world.time - f.t <= FORGET_S]
        for f in list(self.followups):
            if f.state == "skickad":
                self._sent_watch(world, f)
            elif f.state == "frågad" and self._silenced(f):
                self._close(world, f, "ska tiga")
            elif f.state == "frågad" and world.time - (f.heard if f.heard is not None else f.t) > (ANSWER_S if f.heard is not None else UNHEARD_S):
                self._close(world, f, "inget svar")
            elif f.state == "bekräftad" and world.time - f.t > KEPT_S:
                self._close(world, f, "för sent")
            elif f.state == "ingen" and world.time > f.t:
                self._say_nobody(world, f)

    def _close(self, world: World, f: FollowUp, result: str) -> None:
        f.state, f.result = "slut", result
        a = self.assignments.get(f.boat)
        if a is not None:
            a.queue = [i for i in a.queue if not (isinstance(i, ConfirmAsk) and i.report == f.report)]

    def _answers(self, world: World, boat: OwnShip, r: SentReport, seen: list[Sighting]) -> None:
        """Det viktigaste i rapporten som går att göra något av: skicka en annan båt, eller fråga."""
        nobody = None
        for s in seen:
            if self._known(world, s):
                continue
            # under isen är en ny rapport en råk bort: där räcker en osäker lösning
            if s.quality >= (Quality.OSAKER if self.under_ice else Quality.GOD):
                if self._closest(world, boat, s) and self._take_it(world, boat, r.number, s) or self._send_other(world, boat, r.number, s) or self._take_it(world, boat, r.number, s):
                    return
                nobody = nobody or s
            elif self._ask(world, boat, r, s):
                return
        if nobody is not None:
            self._nobody(world, boat, r.number, nobody)

    def _nobody(self, world: World, boat: OwnShip, report: int, s: Sighting) -> None:
        """Ingen båt går till målet. Beskedet väntar till nästa steg: bevisen (`bevis.py`) läser rapporten efter det här, och går före."""
        a = self.assignment(boat)
        if self._sent_kind(s) is None or a.recalled or a.recall_queued or a.quiet_t == world.time or self._told_quiet(a) or self._just_sent(world, boat):
            return
        if any(f.boat == boat.id and f.result in ("", NOBODY) and f.state in ("ingen", "slut") and (
                world.time - f.t < SEND_EVERY_S or world.time - f.t < SENT_MAX_S and (same(f.seen, s) or s.designation and f.seen.designation == s.designation))
               for f in self.followups):
            return
        self.followups.append(FollowUp(boat.id, report, s, "ingen", world.time))

    @staticmethod
    def _told_quiet(a: Assignment) -> bool:
        """Har båten ett uppdrag där den ska tiga, eller där staben svarar på rapporten i uppdraget?"""
        return a.task is not None and a.task.kind in QUIET

    def _say_nobody(self, world: World, f: FollowUp) -> None:
        a = self.assignments.get(f.boat)
        if taken(world, f.boat, f.report) is not None or a is None or self._told_quiet(a):
            self.followups.remove(f)            # inget sades: som om det aldrig varit på väg
            return
        self._close(world, f, NOBODY)
        if self._at_sea(world, f.boat) and not a.recalled and not a.recall_queued:
            note(world, f.boat, f.report, NOBODY)
            a.queue.append(FollowWord(f"FRÅN HUVUDSTABEN. ER RAPPORT NR {f.report} OM {THE[f.seen.what]} ÄR LÄST. "
                                      "INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT."))

    def _known(self, world: World, s: Sighting) -> bool:
        """Har staben redan gjort något av målet, eller har en båt order om det?"""
        if any(f.result not in ("ersatt", NOBODY) and f.state != "ingen" and world.time - f.t < SENT_MAX_S and (same(f.seen, s) or f.state != "slut" and same(s, f.seen)) for f in self.followups):
            return True
        for bid, a in self.assignments.items():
            if a.task is not None and self._at_sea(world, bid) and self._place_has(world, a.task, s):
                return True
            if a.task is None or a.task.at is not None and a.task.origin is None or not a.task.targets and a.task.origin is None \
                    or not self._at_sea(world, bid):
                continue
            plan = self._plan(a.task)
            if plan is not None and distance(plan[0], plan[1], *s.at(world.time)) <= SAME_NM + s.sigma:
                return True
        return False

    @staticmethod
    def _place_has(world: World, t: Task, s: Sighting) -> bool:
        """En uppgift med en plats och ett mål (duellen, linjen, inspelningen): är det målet som rapporterats? Duellens ubåt är den som
        rapporteras nära platsen i ordern (`duellen.is_quarry`), de andra målen är där de är, som i uppgifterna utan plats."""
        if t.at is None or t.origin is not None:
            return False
        x, y = s.at(world.time)
        if t.kind == DUEL:
            return s.what == SUB and distance(x, y, *t.at) <= QUARRY_NM
        return any(not v.sunk and (v.kind in SUB_KINDS) == (s.what == SUB) and distance(x, y, v.state.x, v.state.y) <= SAME_NM + s.sigma
                   for v in t.targets)

    # ------------------------------------------------------------------ en annan båt skickas
    def _sent_kind(self, s: Sighting) -> str | None:
        if s.what == SUB:
            return "bevakning"
        if self.under_ice:
            return None
        return ("anfall" if self.at_war else "spaning") if s.what in BIG else "följ"

    def _meet(self, world: World, s: Sighting, kind: str, x: float, y: float, hear: float | None = None,
              after: int = 0) -> tuple[int, float, float] | None:
        """Hur snart en båt på (x, y) når målet, eller en plats på dess väg, och var det är då: så nära att hon hör det (`hear`, `HEAR_NM`).
        `after`: tidigast så många sekunder från nu."""
        from .campaign import REACH_KN
        from .uppdrag import POST_DEPTH_M
        hear = HEAR_NM[kind] if hear is None else min(hear, HEAR_NM[kind])
        for m in range(after // 60, MEET_MAX_S // 60 + 1, 5):
            tx, ty = s.at(world.time + 60 * m)
            if not self._inside(tx, ty, -1.0 if kind == "bevakning" else 0.0):
                return None
            if distance(x, y, tx, ty) <= REACH_KN * m / 60.0 + hear and (kind != "bevakning" or self._deep(world, tx, ty, POST_DEPTH_M)):
                return 60 * m, tx, ty
        return None

    def _free_boat(self, world: World, boat: OwnShip, s: Sighting, kind: str) -> tuple[OwnShip, tuple[int, float, float]] | None:
        """En spelares båt före en medbåt, sedan den som är framme först. Aldrig ett anfall åt den som staben inte vet var den är (UT6)."""
        found = []
        for o in world.boats:
            if o is boat or (oa := self.assignments.get(o.id)) is None:
                continue
            staff = is_staff(world, o.id)
            if not self._may_coop(world, o, oa, staff) or oa.task is not None and oa.task.origin is not None \
                    or not staff and (oa.n == 0 or oa.first or oa.asked_task is not None):
                continue
            if kind == "anfall" and (self._spent(o) or self._astray(world, o, oa)) or (not self._staff_can(s) if staff else self._own_find(world, o, s)):
                continue
            x, y, _ = self._staff_picture(world, o, oa)
            if (at := self._meet(world, s, kind, x, y, STAFF_NEAR_NM if staff else None)) is not None:
                found.append((staff, at[0], o.id, o, at))
        return min(found, key=lambda e: e[:3])[3:] if found else None

    @staticmethod
    def _staff_can(s: Sighting) -> bool:
        """Hinner en medbåt målet? Hon går i `REACH_KN`, och posten på ubåtens väg når hon före den (`_meet`)."""
        from .campaign import REACH_KN
        return s.what in (*BIG, SUB) or s.speed <= REACH_KN

    def _own_find(self, world: World, o: OwnShip, s: Sighting) -> bool:
        """Har båten själv nyss rapporterat ett annat mål som staben kan ge den? Då skickas den inte till någon annans."""
        x, y, _ = self._staff_picture(world, o, self.assignment(o))
        return any((kind := self._sent_kind(f)) is not None and f.what != SUB and f.quality >= Quality.GOD and not same(s, f)
                   and self._meet_own(world, f, kind, x, y) is not None and not self._known(world, f)
                   for r, truth in zip(world.mission.get("reports", []), world.mission.get("report_truth", []))
                   if truth.get("boat") == o.id and world.time - truth["t"] <= READ_MAX_S for f in self._sightings(world, o.id, r))

    def _closest(self, world: World, boat: OwnShip, s: Sighting) -> bool:
        """Är båten som rapporterade klart före den andra kaptenen vid målet? En medbåt skickas hellre: kaptenen är fri för annat."""
        kind = self._sent_kind(s)
        got = self._free_boat(world, boat, s, kind) if kind is not None else None
        if got is None or is_staff(world, got[0].id):
            return False
        x, y, _ = self._staff_picture(world, boat, self.assignment(boat))
        me = self._meet(world, s, kind, x, y)
        return me is not None and got[1][0] - me[0] >= CLOSER_S

    def _just_sent(self, world: World, boat: OwnShip) -> bool:
        """Har en annan båt nyss skickats för den här båtens rapporter?"""
        return any(f.boat == boat.id and f.receiver not in ("", boat.id) and world.time - f.t < SEND_EVERY_S for f in self.followups)

    def _send_other(self, world: World, boat: OwnShip, report: int, s: Sighting, confirmed: bool = False) -> bool:
        kind = self._sent_kind(s)
        if kind is None or not confirmed and self._just_sent(world, boat):
            return False
        got = self._free_boat(world, boat, s, kind)
        if got is None:
            return False
        other, at = got
        o = self.assignment(other)
        if o.task is not None:                      # medbåtens lugna uppdrag
            self.take_back(world, o)
        self._sent_task(world, boat, report, s, kind, other, at)
        from .campaign import FriendReport
        o.queue = [i for i in o.queue if not (isinstance(i, FriendReport) and i.boat_id == boat.id)]     # samma rapport: ordern bär den
        what = {"anfall": "ANFALLA DEN", "bevakning": "BEVAKA DESS VÄG"}.get(kind, "FÖLJA DEN")
        head = f"ER RAPPORT NR {report} BEKRÄFTAR {THE[s.what]}." if confirmed else f"ER RAPPORT NR {report} OM {THE[s.what]} ÄR VIKTIG."
        self.assignment(boat).queue.append(
            FollowWord(f"FRÅN HUVUDSTABEN. {head} {self._coop_name(world, other.id)} HAR FÅTT ORDER ATT {what}. NI FÅR VETA HUR DET GÅR.", over=confirmed))
        return True

    def _sent_task(self, world: World, boat: OwnShip, report: int, s: Sighting, kind: str, other: OwnShip,
                   at: tuple[int, float, float]) -> Task:
        a, now = self.assignment(other), world.time
        until = now + SENT_MAX_S + SILENT_S
        t = self._own(world, other, kind, [], until, at[1:] if kind == "bevakning" else s.at(now))
        t.origin, t.course = (boat.id, report, s.what, s.x, s.y, s.course, s.speed, s.sigma, s.t), s.course
        self._give(a, t)
        a.last, a.hurry = kind, True
        by = world.mission.get("sunk_by", {})
        f = next((f for f in self.followups if f.boat == boat.id and f.state in ("frågad", "bekräftad") and same(f.seen, s)), None)
        if f is None:
            f = FollowUp(boat.id, report, s, "skickad", now)
            self.followups.append(f)
        f.report, f.seen, f.state, f.t = report, s, "skickad", now
        f.receiver, f.task, f.sunk = other.id, t.n, [v for v, b in by.items() if b == other.id]
        note(world, boat.id, report, "skickad")
        return t

    @staticmethod
    def _origin_seen(t: Task) -> Sighting:
        _, _, what, x, y, course, speed, sigma, seen_t = t.origin
        return Sighting(what, x, y, course, speed, Quality.GOD if sigma < 2.0 else Quality.OSAKER, seen_t)

    def _meet_own(self, world: World, s: Sighting, kind: str, x: float, y: float) -> tuple[int, float, float] | None:
        """`_meet` för båten som själv rapporterade: ett anfall bara om den kommer på skotthåll. Ett mål som redan gått ifrån den räckte
        förut, om det ännu hördes (UT6)."""
        return self._meet(world, s, kind, x, y, SHOT_NM, SHOT_AFTER_S) if kind == "anfall" else self._meet(world, s, kind, x, y)

    def _sent_reach(self, world: World, t: Task, x: float, y: float) -> bool:
        """Når båten på (x, y) ännu målet i sin order ur en rapport?"""
        meet = self._meet_own if t.origin[0] == t.boat else self._meet
        return meet(world, self._origin_seen(t), t.kind, x, y) is not None

    def _sent_moves(self, world: World) -> None:
        """Var 10:e s: målet flyttas med den kurs och fart som rapporten sade, och sänkningarna räknas till det eller inte."""
        self._sent_sinkings(world)
        for a in self.assignments.values():
            t = a.task
            if t is not None and t.origin is not None and t.kind != "bevakning":
                t.at = self._origin_seen(t).at(world.time)

    def _sent_sinkings(self, world: World) -> None:
        """Det båtarna sänkt sedan ordern: var det där det rapporterade målet borde vara?"""
        by = world.mission.get("sunk_by", {})
        for f in self.followups:
            if not f.receiver or f.state != "skickad" and not any(a.task is not None and a.task.n == f.task for a in self.assignments.values()):
                continue
            for v in world.contacts:
                if by.get(v.id) == f.receiver and v.kind in SHIP_KINDS and v.id not in (*f.sunk, *f.hits, *f.others):
                    (f.hits if near(f.seen, v.state.x, v.state.y, world.time) else f.others).append(v.id)

    def _sent_same(self, t: Task, u: Task) -> bool:
        """Är den ena uppgiften ur en rapport, och ligger den andras mål där? Staben ger inte två båtar det."""
        if t.origin is None and u.origin is None or "bevakning" in (t.kind, u.kind):
            return False
        p, q = self._plan(t), self._plan(u)
        return p is not None and q is not None and distance(*p[:2], *q[:2]) <= SAME_NM + (t.origin or u.origin)[7]

    def _judge_sent(self, world: World, boat: OwnShip, a: Assignment) -> bool:
        """Uppgiften ur en annan båts rapport (utom posten, som avgörs som alla poster). Sant: avgjord eller pågår här."""
        t, now = a.task, world.time
        if t.origin is None or t.kind == "bevakning":
            return False
        if a.told_t is None:
            return True
        if t.kind == "anfall":
            f = next((f for f in self.followups if f.task == t.n), None)
            self._sent_sinkings(world)
            mine = [v for v in world.contacts if f is not None and v.id in f.hits]      # ett annat fartyg löser inte uppgiften
            late = now - a.told_t >= SENT_MAX_S
            if mine and (late or now - world.mission.get("last_sink_t", 0) >= CLEAR_S and not self._hunts(world, boat)):
                t.targets = mine
                self._resolve_for(world, a, "sänkt")
            elif late:
                self._resolve_for(world, a, "missad")
            return True
        want = self._origin_seen(t)
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        after = a.told_t + (AGAIN_S - 5 * 60 if t.origin[0] == boat.id else 0)
        if any(truth["t"] >= after and any(same(want, s) for s in self._sightings(world, boat.id, r))
               for r, truth in zip(reports[t.read_t + 1:], by[t.read_t + 1:]) if truth.get("boat") == boat.id):
            self._resolve_for(world, a, "rapporterad")
        elif now - a.told_t >= SENT_MAX_S:
            self._resolve_for(world, a, "missad")
        t.read_t = min(len(reports), len(by)) - 1
        return True

    @staticmethod
    def _hunts(world: World, boat: OwnShip) -> bool:
        from .enemy import DestroyerAI
        return any(world._hunting_us(ai, boat=boat) for ai in world.ais if isinstance(ai, DestroyerAI))

    # ------------------------------------------------------------------ hur det gick
    def _tell(self, world: World, f: FollowUp, text: str, result: str, report: FriendReport | None = None) -> None:
        """Den som rapporterade får veta det, om båten finns kvar."""
        self._close(world, f, result)
        a = self.assignments.get(f.boat)
        if f.boat != f.receiver and a is not None and self._at_sea(world, f.boat) and not a.recalled:
            a.queue.append(FollowWord(text, report))

    def _sent_reported(self, world: World, boat_id: str, r: SentReport, seen: list[Sighting]) -> None:
        """En båt som skickats har rapporterat: bar rapporten målet, eller en sänkning?"""
        from .campaign import FriendReport
        self._sent_sinkings(world)
        for f in self.followups:
            a = self.assignments.get(boat_id)
            if f.state != "skickad" or f.receiver != boat_id or a is None:
                continue
            told = a.told_t if a.task is not None and a.task.n == f.task else f.told or f.t
            if told is None or r.t < told:
                continue
            name = self._coop_name(world, boat_id)
            t = next((t for t in self.tasks if t.n == f.task), None)
            if t is not None and t.kind == "anfall":
                f.other_told = f.other_told or "hit" in r.events and not f.hits and bool(f.others)
                if "hit" in r.events and f.hits:
                    self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} RAPPORTERAR ATT {THE[f.seen.what]} NI RAPPORTERADE ÄR ANFALLEN "
                                         "OCH ETT FARTYG SÄNKT. BRA ARBETE.", "sänkt")
                    continue
                f.found = f.found or any(same(f.seen, s) for s in seen)
                continue
            if (s := next((s for s in seen if same(f.seen, s)), None)) is None:
                continue
            a = self.assignments.get(f.boat)
            if a is not None:                       # samma rapport skulle annars komma två gånger
                a.queue = [i for i in a.queue if not (isinstance(i, FriendReport) and i.boat_id == boat_id)]
            self._tell(world, f, f"DET ÄR {THE[f.seen.what]} NI RAPPORTERADE. BRA ARBETE.", "funnen",
                       FriendReport(boat_id, r.t, s.what, s.x, s.y, s.course, s.speed, s.sigma))

    def _sent_watch(self, world: World, f: FollowUp) -> None:
        """Uppgiften är slut utan ett ord från båten om målet: staben säger det till den som rapporterade."""
        a = self.assignments.get(f.receiver)
        what, name = f"{THE[f.seen.what]} NI RAPPORTERADE", self._coop_name(world, f.receiver)
        if a is not None and a.task is not None and a.task.n == f.task and self._at_sea(world, f.receiver):
            f.told = a.told_t
            if world.time - f.t > SENT_MAX_S + SILENT_S:        # båten vilar, eller hörde aldrig ordern
                self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} HAR INTE SVARAT OM {what}.", "tyst")
            return
        result = next((d["result"] for d in a.done if d.get("task") == f.task), None) if a is not None else None
        silent = not f.found and not any(r.get("boat") == f.receiver and r["t"] > (f.told or f.t) for r in world.mission.get("report_truth", []))
        if result == "missad" and silent:
            self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} HAR INTE SVARAT OM {what}.", "tyst")     # inte ett ord: staben vet inte
        elif result in ("missad", "genomförd", "rapporterad") and not silent:       # de två sista: posten, utan ubåten
            self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} {'FANN' if f.found else 'FANN INTE'} {what} MEN SÄNKTE ETT ANNAT FARTYG." if f.other_told
                       else f"FRÅN HUVUDSTABEN. {name} FANN {what} MEN SÄNKTE INGET FARTYG." if f.found else
                       f"FRÅN HUVUDSTABEN. {name} FANN INTE {what}.", "missad")
        elif result in ("inställd", "avbruten", "utbytt") or result is None and self._at_sea(world, f.receiver):
            self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} SÖKER INTE LÄNGRE EFTER {what}.", "avbruten")
        elif world.time - f.t > SENT_MAX_S + SILENT_S:          # sänkt utan att staben vet det, eller en post utan ett ord
            self._tell(world, f, f"FRÅN HUVUDSTABEN. {name} HAR INTE SVARAT OM {what}.", "tyst")

    # ------------------------------------------------------------------ följdfrågan
    def _may_ask(self, world: World, boat: OwnShip, r: SentReport) -> bool:
        a = self.assignment(boat)
        return not self.under_ice and "hunted" not in r.events and not a.recalled and not a.recall_queued and not a.entry \
            and a.transfer is None and a.bound is None and a.asked is None and self._pair_of(boat.id) is None \
            and (a.task is None or a.task.kind not in QUIET) and not any(isinstance(i, Task) and i.kind in QUIET for i in a.queue) \
            and not any(f.boat == boat.id and (f.state in ("frågad", "bekräftad") or f.heard is not None and world.time - f.heard < ASK_EVERY_S)
                        for f in self.followups)

    def _asked_of(self, boat_id: str, s: Sighting) -> bool:
        """Har staben redan gjort något av båtens rapport om samma beteckning? Målet kan ha girat, eller den första lösningen var fel:
        det är ändå samma kontakt ombord, och ingen ny fråga. Beskedet att ingen båt går dit är inget svar om målet, och räknas inte."""
        return any(f.boat == boat_id and f.state != "ingen" and f.result != NOBODY and f.seen.designation == s.designation and (s.designation or f.seen.what == s.what)
                   for f in self.followups if s.t - f.t < SENT_MAX_S)

    def _silenced(self, f: FollowUp) -> bool:
        """Har båten fått en order som säger att den ska tiga? Har frågan inte nått den räcker det att ordern är på väg."""
        a = self.assignments.get(f.boat)
        if a is None:
            return True
        quiet = a.task is not None and a.task.kind in QUIET
        if f.heard is None:
            return quiet or a.recall_queued or a.recalled or a.transfer is not None
        from .campaign import Transfer
        return quiet and a.told_t is not None or a.recalled or a.transfer is not None and not any(isinstance(i, Transfer) for i in a.queue)

    def _replaces(self, world: World, boat: OwnShip, r: SentReport, seen: list[Sighting]) -> None:
        """En god rapport om målet i en öppen fråga: frågan är avgjord, och rapporten får sin vanliga följd. Båtens egen räknas här bara
        om den sändes innan frågan kom fram, annars är den svaret (`_answered`)."""
        for f in self.followups:
            own = f.boat == boat.id
            if own and f.heard is not None and r.t >= f.heard:
                continue
            if f.state != "frågad" or not any(s.quality >= Quality.GOD and (same(f.seen, s) or same(s, f.seen)) for s in seen):
                continue
            self._close(world, f, "ersatt")
            if f.heard is not None and self._at_sea(world, f.boat):
                by = f"ER RAPPORT NR {r.number} BEKRÄFTAR {THE[f.seen.what]}." if own else \
                    f"{self._coop_name(world, boat.id)} HAR BEKRÄFTAT {THE[f.seen.what]} NI RAPPORTERADE."
                self.assignments[f.boat].queue.append(FollowWord(f"FRÅN HUVUDSTABEN. {by} ER BEKRÄFTELSE BEHÖVS INTE.", over=True))

    def _ask(self, world: World, boat: OwnShip, r: SentReport, s: Sighting) -> bool:
        if self._asked_of(boat.id, s) or not self._may_ask(world, boat, r):
            return False
        self.followups.append(FollowUp(boat.id, r.number, s, "frågad", world.time))
        self.assignment(boat).queue.append(ConfirmAsk(r.number))
        note(world, boat.id, r.number, "frågad")
        return True

    def _open_question(self, boat_id: str) -> FollowUp | None:
        return next((f for f in self.followups if f.boat == boat_id and f.state == "frågad"), None)

    def _answered(self, world: World, boat: OwnShip, r: SentReport, seen: list[Sighting]) -> bool:
        """Är rapporten svaret på frågan? Då avgör den, och det är dess följd."""
        f = self._open_question(boat.id)
        if f is None or f.heard is None or r.t < f.heard:
            return False
        the, name = THE[f.seen.what], f.seen.designation
        s = next((s for s in seen if name and s.designation == name), None) or next((s for s in seen if same(f.seen, s)), None)
        if s is not None and s.heard_t < f.heard:       # samma gamla lösning, framräknad: den bekräftar ingenting
            return False
        if s is None:
            c = next((c for c in r.contacts if name and c.designation == name), None)
            if c is None or c.t < f.heard:
                return False
            self._settle(world, f, boat, r.number, "avskriven", f"{name} ÄR INTE {the} NI RAPPORTERADE FÖRST. STABEN SKICKAR INGEN BÅT.")
            return True
        if not (same(f.seen, s) if s.designation != name or not name else s.quality >= Quality.GOD or same(f.seen, s)):
            self._settle(world, f, boat, r.number, "avskriven", f"LÄGET STÄMMER INTE MED ER FÖRRA RAPPORT OM {the}. STABEN SKICKAR INGEN BÅT.")
            return True
        f.state, f.seen, f.t, f.confirmed = "bekräftad", s, world.time, True
        a = self.assignment(boat)
        if self._may_coop(world, boat, a, False) and (t := self._confirmed_task(world, boat, a, r.number)) is not None:
            self._give(a, t)
            a.hurry = True
            return True
        if self._send_other(world, boat, r.number, s, confirmed=True):
            return True
        f.report = r.number
        note(world, boat.id, r.number, "bekräftad")
        a.queue.append(FollowWord(f"FRÅN HUVUDSTABEN. ER RAPPORT NR {r.number} BEKRÄFTAR {the}. " + (
            f"UPPGIFT {a.n} GÄLLER FÖRST. {the} KAN BLI ER NÄSTA." if a.task is not None else "INGEN BÅT NÅR DIT I TID."), over=True))
        return True

    def _settle(self, world: World, f: FollowUp, boat: OwnShip, report: int, result: str, text: str) -> None:
        note(world, boat.id, report, result)
        self._close(world, f, result)
        self.assignment(boat).queue.append(FollowWord(f"FRÅN HUVUDSTABEN. {text}", over=True))

    def _confirmed_task(self, world: World, boat: OwnShip, a: Assignment, report: int | None = None) -> Task | None:
        """Uppgiften som båtens eget svar gav den: målet den bekräftat, om den når det."""
        f = next((f for f in self.followups if f.boat == boat.id and f.state == "bekräftad"), None)
        return self._own_sent(world, boat, a, f, report) if f is not None and world.time - f.t <= KEPT_S else None

    def _take_it(self, world: World, boat: OwnShip, report: int, s: Sighting) -> bool:
        """Ingen annan når målet: den lediga båten som rapporterade får det själv. Ubåten har den redan lyssnat på."""
        a = self.assignment(boat)
        if s.what == SUB or a.asked_task is not None or not self._may_coop(world, boat, a, False) \
                or any(f.receiver == boat.id and world.time - f.t < SEND_EVERY_S for f in self.followups):
            return False
        f = FollowUp(boat.id, report, s, "skickad", world.time)
        if (t := self._own_sent(world, boat, a, f, report)) is None:
            return False
        self.followups.append(f)
        self._give(a, t)
        a.last, a.hurry = t.kind, True
        return True

    def _own_sent(self, world: World, boat: OwnShip, a: Assignment, f: FollowUp, report: int | None) -> Task | None:
        """Målet i `f` som båtens egen uppgift, om den når det."""
        kind = self._sent_kind(f.seen)
        if kind is None or kind == "anfall" and self._spent(boat):
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        if (at := self._meet_own(world, f.seen, kind, x, y)) is None:
            return None
        t = self._own(world, boat, kind, [], world.time + SENT_MAX_S, at[1:] if kind == "bevakning" else f.seen.at(world.time))
        s = f.seen
        t.origin, t.course = (boat.id, report or f.report, s.what, s.x, s.y, s.course, s.speed, s.sigma, s.t), s.course
        f.state, f.receiver, f.task, f.result = "slut", boat.id, t.n, "egen"
        f.sunk = [v for v, b in world.mission.get("sunk_by", {}).items() if b == boat.id]
        note(world, boat.id, report or f.report, "egen")
        return t

    # ------------------------------------------------------------------ telegrammen
    def _confirm_message(self, world: World, boat: OwnShip, a: Assignment, item: ConfirmAsk) -> RadioMessage | None:
        f = self._open_question(boat.id)
        if f is None or f.report != item.report or self._silenced(f):
            return None
        s, until = f.seen, world.time + ANSWER_S
        who = THE[s.what] + (f", KONTAKT {s.designation}," if s.designation else "")
        after = f"UPPGIFT {a.n} GÄLLER." if a.task is not None and a.told_t is not None else "SVARET AVGÖR ER NÄSTA UPPGIFT."
        return RadioMessage(f"FRÅN HUVUDSTABEN. ER RAPPORT NR {f.report} OM {who} ÄR OSÄKER. BEKRÄFTA GENOM ATT RAPPORTERA LÄGE, KURS OCH FART "
                            f"IGEN SENAST KL {self._clock(until)}. UNDVIK UPPTÄCKT. {after}", confirm=(s.designation, THE[s.what].lower(), until))

    def _follow_word(self, world: World, boat: OwnShip, a: Assignment, item: FollowWord) -> RadioMessage:
        if item.report is None:
            return RadioMessage(item.text, confirm_over=item.over)
        m = self._friend_report_message(world, boat, a, item.report)
        m.text = f"{m.text} {item.text}"
        return m

    def _confirm_heard(self, world: World, boat: OwnShip) -> None:
        if (f := self._open_question(boat.id)) is not None:
            f.heard = world.time

    def _sent_message(self, world: World, boat: OwnShip, a: Assignment, t: Task) -> RadioMessage:
        """Ordern ur en rapport: vad, var, kurs och fart som båten sade dem, räknade från stabens bild av den som ska dit."""
        from .uppdrag import FOLLOW, POST, POST_SIGMA_NM
        by, report, what, *_, course, speed, sigma, _ = t.origin
        own = by == boat.id
        confirmed = own and any(f.task == t.n and f.confirmed for f in self.followups)
        head = f"FRÅN HUVUDSTABEN. UPPGIFT {a.n}. " + ("" if not own else f"ER RAPPORT NR {report} BEKRÄFTAR {THE[what]}. " if confirmed else f"ER RAPPORT NR {report} OM {THE[what]} ÄR VIKTIG. ")
        ox, oy, words = self._origin(world, boat, a)

        def at(x: float, y: float) -> str:
            return f"CIRKA {round(distance(ox, oy, x, y))} SJÖMIL {_compass(bearing_to(ox, oy, x, y))} {words}"
        name, c10, kn, clock = self._coop_name(world, by), int(round(course / 10.0) * 10) % 360, int(round(speed)), self._clock(world.time)
        if t.kind == POST:
            seen = "" if own else f"{name} HAR RAPPORTERAT {A[what]}, KURS CIRKA {c10:03d}, FART {kn} KNOP. "
            fire = "FIENDENS ÖRLOGSFARTYG FÅR ANGRIPAS." if self.at_war else "ANFALL FÅR INTE SKE."
            return RadioMessage(head + seen + f"GÅ TILL EN POST PÅ DESS VÄG {at(*t.at)} OCH BEVAKA DEN EN TIMME, SENAST KL "
                                f"{self._clock(t.t_done)}. LYSSNA EFTER UBÅTEN OCH RAPPORTERA DEN. {fire}",
                                {"tasks": ("rapport", POST), "task_until": t.t_done}, (t.name, *t.at, POST_SIGMA_NM, world.time), confirm_over=confirmed)
        x, y = self._origin_seen(t).at(world.time)
        where = f"BERÄKNAT LÄGE KL {clock} {at(x, y)}, KURS CIRKA {c10:03d}, FART {kn} KNOP. "
        seen = "" if own else f"{name} HAR RAPPORTERAT {A[what]}. "
        wp, motion = (t.name, x, y, sigma, world.time), (float(c10), float(kn))
        if t.kind == "anfall":
            return RadioMessage(head + seen + where + "SÖK UPP MÅLET OCH ANFALL.", {"tasks": TASK_ORDER["anfall"]}, wp, motion, confirm_over=confirmed)
        fire = "MÅLET FÅR ANGRIPAS NÄR RAPPORTEN ÄR SÄND." if self.at_war else "ANFALL FÅR INTE SKE."
        follow = "FÖLJ MÅLET UTAN ATT UPPTÄCKAS OCH RAPPORTERA LÄGE, KURS OCH FART IGEN OM EN HALVTIMME." if own else \
            "FÖLJ MÅLET UTAN ATT UPPTÄCKAS OCH RAPPORTERA LÄGE, KURS OCH FART."
        return RadioMessage(head + seen + where + f"{follow} {fire}",
                            {"tasks": ("rapport", FOLLOW) if t.kind == FOLLOW else TASK_ORDER["spaning"], "report_requested": True}, wp, motion,
                            again=AGAIN_S if own else 0, confirm_over=confirmed)
