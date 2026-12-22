"""Världens epok (7.8, sanning): fred, kris, krig, och hur spelarna kan tippa den (`docs/system/scenarier.md`).

Ett hav på servern har en epok i taget (`World.epoch`; None överallt annars: scenarierna, världspatrullen med en båt och
hav sparade före 7.8). Den börjar på havets egen dag (`AreaDef.epoch_start`, K1: Clyde den 20 oktober 1962 i fred, Barents
den 24, Karibien den 26 och Norska havet den 27 i kris) och följer krisens kalender: karantänen den 22 oktober
(`CRISIS_AT`) och kriget den 28 (`WAR_AT`). Ett hav som börjar efter karantänen är i kris från första sekunden: det som
redan hänt har hänt (`Epoch.open`), utan telegram i efterhand, och ordern säger det. En vecka efter krigsutbrottet är epoken slut (`World.sea_end`,
utfallet `epoch_over`), och en kärnladdning avslutar den genast för alla båtar (`goals.NuclearFired`).

**Spelarna kan tippa den** (kaptenens beslut 2026-12-19 och 2026-12-20): skarpa skott och sänkta fartyg är händelser
(`Incident`; en båts skott med mindre än `INCIDENT_GAP_S` emellan, och det de sänker, är en). Ett enda skott eller en enda
sänkning tippar aldrig: det krävs händelser från två kaptener, eller `CHAIN` händelser, inom `CHAIN_S` och sedan läget
senast ändrades. I fred kommer krisen då tidigare, i krisen kriget. Vem som är samma kapten säger servern
(`captains`, ett nummer per båt utan namn eller adress; utan det är varje båt en kapten). Den som skjuter skarpt i fred
eller kris utan att vara angripen kallas hem (`goals.PeaceShot`).

**Övningsladdningarna** (B1): i fred och kris signalerar fiendens jagare med dem att båten ska gå upp. En båt som går upp på
signalerna (`went_up`) lugnar läget när en jagare är framme vid den: beredskapen sjunker, och händelserna före räknas inte
längre. Patrullen går vidare. Ett skarpt skott mot dem
som signalerat väger som två händelser (`SIGNALLED_WEIGHT`) och höjer beredskapen, men tippar aldrig ensamt.

Epoken ändrar havet genom skådeplatsen (`campaign.WorldTheatre.new_phase`): insatsreglerna, beredskapen, stabens
telegram. Besättningen får veta det bara så; en båt som går in senare får en order efter läget då (`Sea.wake`,
`campaign.WorldTheatre.brief`). Slutrapporten säger när och varför läget ändrades, och vilka båtar som tippade det.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from .area import AREAS, AreaDef, Crisis, date_day
from .ownship import boat_name
from .weapons import Torpedo

if TYPE_CHECKING:
    from .campaign import WorldTheatre
    from .scenario import Scenario
    from .world import World

PEACE, CRISIS, WAR = "fred", "kris", "krig"
CRISIS_AT = (22, 19 * 3600)             # (dag i oktober, klockslag i områdets tid): karantänen
WAR_AT = (28, 6 * 3600 + 30 * 60)       # kriget i spelets historia
WAR_LASTS_S = 7 * 86400                 # epoken slutar en vecka efter krigsutbrottet
INCIDENT_GAP_S = 30 * 60                # en båts skott tätare än så är samma händelse
CHAIN = 3                               # så många händelser tippar läget också från en och samma kapten …
CHAIN_S = 24 * 3600                     # … inom så lång tid i havet
STEP_SLACK_S = 60                       # ett steg i skådeplatsen, med marginal (`_signalled`)
SIGNALLED_S = 60 * 60                   # så länge efter övningsladdningar nära båten gäller signalen
SIGNALLED_WEIGHT = 2                    # skott mot jagare som bara signalerat väger som så många händelser
DEFENCE_S = 60 * 60                     # så länge efter ett skarpt angrepp är ett skott självförsvar
CRISIS_FLOOR = 1.0                      # beredskapens golv från karantänen (kriget höjer det efter sin kalender)

# haven med epok (`server.omrade.WORLD_AREAS`), som de är när en ny epok börjar: på sin egen dag, i fred eller kris. Kriget,
# och det krisens kalender i `area.py` säger om det, kommer sedan ur `events`
EPOCH_AREAS: dict[str, AreaDef] = {
    k: replace(a, date=a.epoch_start, at_war=False, crisis=()) for k, a in AREAS.items() if a.epoch_start}


def phase_on(date: str, clock: int) -> str:
    """Läget när ett hav börjar på dagen `date` klockan `clock`: kris från karantänen, annars fred. Aldrig krig: epoken är
    vägen dit."""
    now = (date_day(date), clock)
    if now >= WAR_AT:
        raise ValueError(f"epoken kan inte börja {date}: kriget har redan börjat")
    return CRISIS if now >= CRISIS_AT else PEACE


def next_start(key: str) -> tuple[str, str]:
    """Hur en ny epok börjar i havet: (dagen, "26 oktober"; läget)."""
    a = EPOCH_AREAS[key]
    return " ".join(a.date.lower().split()[:2]), phase_on(a.date, a.start_clock)


_QUARANTINE = ("FRÅN HUVUDSTABEN. USA:S KARANTÄN MOT KUBA HAR TRÄTT I KRAFT. KARANTÄNLINJEN GÅR FRÅN {a} TILL {b}. "
               "JAGARE BEVAKAR LINJEN OCH STOPPAR FARTYG MOT KUBA. ANFALL FÅR INTE SKE.")
# krisens egna händelser, och krigets i de hav där `area.py` inte har några
CRISIS_EVENTS: dict[str, tuple[Crisis, ...]] = {
    "karibien": (Crisis("karantänlinjen", 24, 10 * 3600, "linje", line=(24.0, 46.0, 60.0, 46.0), text=_QUARANTINE),),
}
WAR_EVENTS: dict[str, tuple[Crisis, ...]] = {
    "clyde": (Crisis("beredskapen", 28, 18 * 3600, "beredskap", level=1.5,
                     text="FRÅN HUVUDSTABEN. BRITTISKA FLOTTAN ÄR I HÖGSTA BEREDSKAP. FLER PATRULLBÅTAR I {area} "
                          "FRÅN I KVÄLL."),),
    "nord3": (Crisis("beredskapen", 28, 18 * 3600, "beredskap", level=1.5,
                     text="FRÅN HUVUDSTABEN. DEN AMERIKANSKA FLOTTAN ÄR I HÖGSTA BEREDSKAP. FIENDEN LEDER SINA UBÅTAR "
                          "TILL VARJE PEJLING I {area}."),),
}
# stabens telegram när läget ändras: {area}, och {why} när spelarna tippat det
PHASE_TEXT = {
    CRISIS: ("FRÅN HUVUDSTABEN. {why}USA HAR UTLYST KARANTÄN MOT KUBA. FIENDENS STRIDSKRAFTER HÖJER BEREDSKAPEN. "
             "FORTSÄTT ER UPPGIFT I {area}. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR."),
    WAR: ("FRÅN HUVUDSTABEN. {why}KRIG MED USA OCH NATO. FIENDENS ÖRLOGSFARTYG, UBÅTAR OCH KONVOJER I {area} FÅR ANGRIPAS. "
          "FIENDEN ANFALLER MED SKARPA VAPEN. KÄRNVAPEN FÅR INTE ANVÄNDAS. NEUTRAL SJÖFART FÅR INTE ANGRIPAS."),
}
WHY_TIPPED = "SKARPA SKOTT HAR FALLIT MELLAN VÅRA UBÅTAR OCH NATO. "


@dataclass
class Incident:
    """Skarpa skott av en båt och det de sänkt. `who`: kaptenen (`Epoch.captains`)."""
    boat: str
    who: str
    t: int
    last_t: int
    shots: int = 0
    sunk: int = 0
    signalled: bool = False         # mot jagare som bara fällt övningsladdningar (B1)

    @property
    def weight(self) -> int:
        return SIGNALLED_WEIGHT if self.signalled else 1


@dataclass
class Epoch:
    key: str                                                # havet (`EPOCH_AREAS`)
    phase: str = PEACE
    phase_t: int = 0                                        # när läget började
    steps: list[dict[str, Any]] = field(default_factory=list)   # {phase, t, boats, shots, sunk}: tomt boats = kalendern
    incidents: list[Incident] = field(default_factory=list)
    captains: dict[str, str] = field(default_factory=dict)  # båtens id → kaptenen (servern; ett nummer)
    attacked: dict[str, int] = field(default_factory=dict)  # båtens id → när den senast angreps skarpt
    peace_shots: dict[str, int] = field(default_factory=dict)   # båten som skjutit skarpt mot ordern → när
    signalled: dict[str, int] = field(default_factory=dict)     # båtens id → senaste övningsladdningen nära den (B1)
    calms: list[dict[str, Any]] = field(default_factory=list)   # {t, boat}: båtar som gått upp på signalerna
    _met: set[str] = field(default_factory=set)             # båtarna i ytläge som en jagare varit framme vid
    _calmed: int = 0                                        # så många av dem som skådeplatsen fått veta
    due: list[tuple[int, str, float]] = field(default_factory=list)     # lägets händelser: (tid, namn, frö)
    _seen: set[str] = field(default_factory=set)            # torpederna och sänkningarna som räknats
    start: str = "20 OKTOBER 1962"                          # dagen då den här epoken började. Standardvärdet är för hav
                                                            # sparade i 7.8, som alla började då

    @classmethod
    def begin(cls, key: str) -> Epoch:
        """En ny epok i havet, på dess startdag. Börjar den efter karantänen är det kris sedan den 22."""
        a = EPOCH_AREAS[key]
        ep = cls(key, start=a.date)
        if phase_on(a.date, a.start_clock) == CRISIS:
            ep.phase, ep.phase_t = CRISIS, ep.at(CRISIS_AT)
            ep.steps.append({"phase": CRISIS, "t": ep.phase_t, "boats": [], "shots": 0, "sunk": 0})
        return ep

    # ------------------------------------------------------------------ tiden
    @property
    def adef(self) -> AreaDef:
        a = EPOCH_AREAS[self.key]
        return a if a.date == self.start else replace(a, date=self.start)

    def at(self, when: tuple[int, int]) -> int:
        """Simtiden för (dag i oktober, klockslag)."""
        return (when[0] - date_day(self.start)) * 86400 + when[1] - EPOCH_AREAS[self.key].start_clock

    def day(self, t: int) -> int:
        """Dagen räknad från oktober (32 är den 1 november)."""
        return date_day(self.start) + (EPOCH_AREAS[self.key].start_clock + t) // 86400

    def horizon(self) -> int:
        """Epokens längsta tid: en vecka efter kalenderns krigsutbrott."""
        return self.at(WAR_AT) + WAR_LASTS_S

    @property
    def at_war(self) -> bool:
        return self.phase == WAR

    @property
    def began_in_crisis(self) -> bool:
        """Karantänen kom före epokens början: ordern säger vad som hänt, och inget telegram gör det."""
        return self.at(CRISIS_AT) <= 0

    def open(self, world: World, theatre: WorldTheatre) -> None:
        """Havet börjar (innan båtarna läggs ut): i kris är beredskapen höjd, det av krisens händelser som redan skett är
        gjort, tyst (`WorldTheatre.already`), och resten kommer på sin tid."""
        if self.phase != CRISIS:
            return
        rng = random.Random(theatre.rng.random())
        theatre.already(world, CRISIS)
        for c in self.events(CRISIS):
            t, seed = self.at((c.day, c.clock)), rng.random()
            if t <= 0:
                theatre.already(world, c.name, c, seed)
            else:
                self.due.append((t, c.name, seed))
        self.due.sort()

    # ------------------------------------------------------------------ steget
    def step(self, world: World, theatre: WorldTheatre) -> None:
        """Från skådeplatsen (`WorldTheatre.step`), var `STEP_S`."""
        self._met &= {b.id for b in world.boats if b.surfaced}      # dykt sedan dess: nästa uppstigning är en ny
        if not self.at_war:
            self._watch(world, theatre)
            for c in self.calms[self._calmed:]:
                theatre.calmed(world, c["boat"])
            self._calmed = len(self.calms)
            nxt, when = (CRISIS, CRISIS_AT) if self.phase == PEACE else (WAR, WAR_AT)
            by = self.tipping(world.time)
            if by or world.time >= self.at(when):
                self._begin(world, theatre, nxt, by)
        while self.due and self.due[0][0] <= world.time:
            t, name, seed = self.due.pop(0)
            theatre.crisis_event(world, next(c for c in self.events(self.phase) if c.name == name), t, seed)

    def hit(self, boat_id: str, t: int) -> None:
        """Båten angreps med skarpa vapen (`weapons`): dess skott är självförsvar en tid framåt."""
        self.attacked[boat_id] = t

    def went_up(self, world: World, boat_id: str) -> None:
        """En jagare är framme vid båten i ytläge och skjuter inte (`enemy.DestroyerAI._against_surfaced`, varje sekund;
        prövas en gång per uppstigning): den har gått upp på fiendens signaler, om övningsladdningar fallit nära den nyss och
        den inte själv skjutit skarpt det senaste dygnet, inte heller i självförsvar. Gäller i fred och kris."""
        if boat_id in self._met:
            return
        self._met.add(boat_id)
        shot = any(i.boat == boat_id and world.time - i.last_t <= CHAIN_S for i in self.incidents) or \
            any(self._new_shot(v) and v.owner_id == boat_id for v in world.contacts)
        last = max((c["t"] for c in self.calms if c["boat"] == boat_id), default=-10**9)
        if not self.at_war and not shot and self._signalled(boat_id, world.time) and self.signalled[boat_id] > last:
            self.calms.append({"t": world.time, "boat": boat_id})

    def _signalled(self, boat_id: str | None, t: int) -> bool:
        s, hit = self.signalled.get(boat_id), self.attacked.get(boat_id)
        # (en ny laddning kan falla mellan skottet och nästa `step`)
        return s is not None and -STEP_SLACK_S <= t - s <= SIGNALLED_S and (hit is None or t - hit > DEFENCE_S)

    def _watch(self, world: World, theatre: WorldTheatre) -> None:
        for v in world.contacts:
            if not self._new_shot(v):
                continue
            self._seen.add(v.id)
            i = self._note(v.owner_id, v.launch_t)
            i.shots += 1
            if not i.signalled and self._signalled(v.owner_id, v.launch_t):
                i.signalled = True
                theatre.readiness.rise(world.time, "skott")
            if not self._defence(v):
                self.peace_shots.setdefault(v.owner_id, v.launch_t)
        for vid, boat in world.mission.get("sunk_by", {}).items():
            if vid not in self._seen:
                self._seen.add(vid)
                self._note(boat, world.time, shot=False).sunk += 1

    def _new_shot(self, v: Any) -> bool:
        """En skarp torped ur en båt, inte räknad än."""
        return isinstance(v, Torpedo) and v.side == "own" and not v.spec.exercise and v.owner_id is not None and \
            v.id not in self._seen

    def _defence(self, v: Torpedo) -> bool:
        hit = self.attacked.get(v.owner_id)
        return hit is not None and v.launch_t - hit <= DEFENCE_S

    def broke_peace(self, world: World, boat_id: str) -> bool:
        """Har båten skjutit skarpt mot ordern, också ett skott som `step` inte hunnit räkna? Ändrar inget (servern
        frågar när kaptenen lämnar båten)."""
        return boat_id in self.peace_shots or not self.at_war and any(
            self._new_shot(v) and v.owner_id == boat_id and not self._defence(v) for v in world.contacts)

    def _note(self, boat: str, t: int, shot: bool = True) -> Incident:
        """Händelsen som skottet eller sänkningen hör till: båtens senaste, eller en ny. Ett skott efter att läget lugnats
        är alltid en ny; en träff hör till skottet före."""
        i = next((i for i in reversed(self.incidents) if i.boat == boat), None)
        if i is None or t - i.last_t > INCIDENT_GAP_S or shot and i.t <= self._calm_t() < t:
            i = Incident(boat, self.captains.get(boat, boat), t, t)
            self.incidents.append(i)
        i.last_t = max(i.last_t, t)
        return i

    def _calm_t(self) -> int:
        """När en båt senast lugnade läget (B1)."""
        return self.calms[-1]["t"] if self.calms else -10**9

    def tipping(self, now: int) -> list[Incident]:
        """Händelserna som tippar läget nu, eller inga: från två kaptener, eller `CHAIN` stycken (ett skott mot jagare som
        bara signalerat väger som två, men en ensam händelse räcker aldrig). De före en båts uppgång räknas inte (B1)."""
        got = [i for i in self.incidents if i.t > self.phase_t and now - i.t <= CHAIN_S and i.t > self._calm_t()]
        return got if len({i.who for i in got}) > 1 or len(got) > 1 and sum(i.weight for i in got) >= CHAIN else []

    def events(self, phase: str) -> tuple[Crisis, ...]:
        if phase == CRISIS:
            return CRISIS_EVENTS.get(self.key, ())
        return WAR_EVENTS.get(self.key) or AREAS[self.key].crisis if phase == WAR else ()

    def _begin(self, world: World, theatre: WorldTheatre, phase: str, by: list[Incident]) -> None:
        now = world.time
        self.phase, self.phase_t = phase, now
        self.steps.append({"phase": phase, "t": now, "boats": list(dict.fromkeys(i.boat for i in by)),
                           "shots": sum(i.shots for i in by), "sunk": sum(i.sunk for i in by)})
        base = (CRISIS_AT if phase == CRISIS else WAR_AT)[0]
        rng = random.Random(theatre.rng.random())
        self.due = self._schedule(self.events(phase), base, now, rng)
        if phase == WAR and world.sea_end is not None:
            world.sea_end = min(world.sea_end, now + WAR_LASTS_S)
        theatre.new_phase(world, phase, PHASE_TEXT[phase].format(area=theatre.area_name.upper(),
                                                                 why=WHY_TIPPED if by else ""))

    def _schedule(self, events: tuple[Crisis, ...], base: int, now: int, rng: random.Random) -> list[tuple[int, str, float]]:
        """Lägets händelser så många dagar efter dess början som i kalendern, på samma klockslag (telegrammen säger "i natt").
        Har den första redan passerat i dag flyttas alla lika många hela dygn: ordningen och avstånden är kalenderns."""
        day0 = self.day(now) - date_day(self.start) - base
        due = [((day0 + c.day) * 86400 + c.clock - self.adef.start_clock, c.name, rng.random()) for c in events]
        late = now - min((t for t, _, _ in due), default=now)
        shift = -(-late // 86400) * 86400 if late > 0 else 0
        return sorted((t + shift, name, seed) for t, name, seed in due)

    # ------------------------------------------------------------------ slutrapporten
    def debrief(self, scenario: Scenario, key: str, outcome: dict[str, Any]) -> dict[str, Any]:
        """Slutrapportens text efter läget när båtens patrull slutade, och epokens gång: när läget ändrades och vilka
        båtar som tippade det."""
        from .scenario.varld import epoch_outcomes
        by = outcome.get("by")
        texts = epoch_outcomes(scenario.area_name, scenario.boat_name, self.adef, self.at_war,
                               boat_name(by) if by else None)
        out: dict[str, Any] = {"epoch": [{**s, "day": self.day(s["t"]), "clock": self._clock(s["t"]),
                                          "boats": [boat_name(b) for b in s["boats"]]} for s in self.steps]}
        if self.calms:
            out["calms"] = [{"day": self.day(c["t"]), "clock": self._clock(c["t"]), "boat": boat_name(c["boat"])}
                            for c in self.calms]
        # äldre sparfiler: patrullen slutade när båten gick upp ("forced"); nu säger raden `calms` det
        if key == "forced" and outcome.get("boat") in {c["boat"] for c in self.calms}:
            key = "went_up"
        if key in texts:
            out["text"] = texts[key]
        return out

    def _clock(self, t: int) -> str:
        c = (self.adef.start_clock + t) % 86400
        return f"{c // 3600:02d}.{c % 3600 // 60:02d}"
