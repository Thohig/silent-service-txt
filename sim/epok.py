"""Världens epok (7.8, sanning): fred, kris, krig, och hur spelarna kan tippa den (`docs/system/scenarier.md`).

Ett hav på servern har en epok i taget (`World.epoch`; None överallt annars: scenarierna, världspatrullen med en båt och
hav sparade före 7.8). Alla fyra haven hör till en värld (V1, `docs/historik/PLAN_EN_VARLD.md`): den börjar den 21 oktober 1962
klockan 19.00 UTC, i fred, och **världstiden W** är sekunder sedan dess. Havets W är `base_s + World.time`. Krisen kommer
när W är `CRISIS_W` och följer sedan de verkliga dagarna (`krisdagar.py`). Den 28 oktober klockan 14.00 UTC (`AGREEMENT_W`) är
den löst: läget blir `avtal`, alla kallas hem, och ett dygn senare är världen slut (`World.sea_end`, utfallet `epoch_over`).
**Kriget** kommer av spelarna, eller av en händelse som ingen av dem styr (UT7, `utbrottet.py`: lottad ur världens nummer, i ungefär
sex världar av tio); då slutar världen en vecka efter utbrottet. Datum och klockslag i havet är lokala: UTC och områdets skillnad (`local_time`).

**Vem som bestämmer läget:** på servern lobbyn (`server/varldslaget.py`), för alla haven på en gång. En sådan epok är
ledd (`led`): den byter läge bara på världens order (`follow`, `campaign.WorldTheatre.world_state`), men räknar sina egna
skott, självförsvaret och `peace_shots`. Utan lobby (testerna, `kalibrering/snabbvarld.py`) avgör epoken själv, med samma
regel (`tips`).

**Spelarna kan tippa den** (kaptenens beslut 2026-12-19, 2026-12-20 och 2026-12-22): skarpa skott och sänkta fartyg är
händelser (`Incident`; en båts skott med mindre än `INCIDENT_GAP_S` emellan, och det de sänker, är en). Ett enda skott eller
en enda sänkning tippar aldrig: det krävs händelser från två kaptener, eller `CHAIN` händelser, inom `CHAIN_S` och sedan
läget senast ändrades. I fred kommer krisen då tidigare, i krisen kriget, men aldrig mer än ett steg per `CHAIN_S` genom
spelarna. Skott i självförsvar (`_defence`) räknas inte. Vem som är samma kapten säger servern (`captains`, ett nummer per
båt utan namn eller adress; utan det är varje båt en kapten). Den som skjuter skarpt i fred eller kris utan att vara
angripen kallas hem (`goals.PeaceShot`). Kärnladdningen tar bara skyttens patrull (`goals.NuclearFired`); skottet räknas
som en händelse med tyngden `HEAVY_WEIGHT`, men tippar aldrig ensamt.

**Övningsladdningarna** (B1): i fred och kris signalerar fiendens jagare med dem att båten ska gå upp. En båt som går upp på
signalerna (`went_up`) lugnar läget när en jagare är framme vid den: beredskapen sjunker, och händelserna före räknas inte
längre. Patrullen går vidare. Ett skarpt skott mot dem som signalerat väger som två händelser (`HEAVY_WEIGHT`) och höjer
beredskapen, men tippar aldrig ensamt.

Epoken ändrar havet genom skådeplatsen (`campaign.WorldTheatre.new_phase`): insatsreglerna, beredskapen, stabens
telegram. Besättningen får veta det bara så; en båt som går in senare får en order efter läget då (`Sea.wake`,
`campaign.WorldTheatre.brief`). Slutrapporten säger när och varför läget ändrades, och vilka båtar som tippade det, också i
ett annat hav.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Iterable

from . import krisdagar, utbrottet
from .area import AREAS, AreaDef, Crisis, date_day
from .overfart import AREA_NAMES
from .ownship import boat_name
from .weapons import Torpedo
from .medbatar import is_staff

if TYPE_CHECKING:
    from .campaign import WorldTheatre
    from .scenario import Scenario
    from .world import World

PEACE, CRISIS, WAR = "fred", "kris", "krig"
PHASES = (PEACE, CRISIS, WAR)           # lägena att spela (och mäta) i
AGREEMENT = "avtal"                     # krisen är löst (E3): båtarna är på väg hem, och världen är snart slut
LAGEN = (*PHASES, AGREEMENT)            # i den ordning de kan komma; efter kriget kommer inget
# världens start: den 21 oktober 1962 klockan 19.00 UTC, i fred (kaptenens beslut 2026-12-22). W räknas därifrån
WORLD_DAY = 21
WORLD_UTC_S = 19 * 3600
CRISIS_W = krisdagar.utc(22, 23)        # karantänen, som Kennedy utlyste i sitt tal: 22 oktober 23.00 UTC (förut 19.00)
AGREEMENT_W = krisdagar.utc(28, 14)     # överenskommelsen, som Radio Moskva sände den, 28 oktober 14.00 UTC
WAR_W = 559800                          # kriget i spelets historia (scenarierna), 28 oktober 06.30 UTC
WAR_DAY, CRISIS_DAY = 28, 22            # dagarna som lägenas egna kalendrar räknar från
WAR_LASTS_S = 7 * 86400                 # världen slutar en vecka efter krigsutbrottet
END_W = WAR_W + WAR_LASTS_S             # … senast då
ENDING_S = 24 * 3600                    # så lång världstid före slutet kallas båtarna hem: hela tiden efter överenskommelsen
INCIDENT_GAP_S = 30 * 60                # en båts skott tätare än så är samma händelse
CHAIN = 3                               # så många händelser tippar läget också från en och samma kapten …
CHAIN_S = 24 * 3600                     # … inom så lång tid i havet
STEP_SLACK_S = 60                       # ett steg i skådeplatsen, med marginal (`_signalled`)
SIGNALLED_S = 60 * 60                   # så länge efter övningsladdningar nära båten gäller signalen
HEAVY_WEIGHT = 2                        # skott mot jagare som bara signalerat, och en kärnladdning, väger som så många händelser
DEFENCE_S = 60 * 60                     # så länge efter ett skarpt angrepp är ett skott självförsvar
CRISIS_FLOOR = 1.0                      # beredskapens golv från karantänen (kriget höjer det efter sin kalender)


def local_time(key: str, w: float) -> tuple[int, int]:
    """Dagen räknad från oktober (32 är den 1 november) och klockslaget i havet `key` vid världstiden w."""
    a = AREAS[key]
    offset = a.place[1] / 15.0 if a.utc_offset_h is None else a.utc_offset_h
    s = WORLD_DAY * 86400 + WORLD_UTC_S + round(offset * 3600) + int(w)
    return s // 86400, s % 86400


def date_text(day: int) -> str:
    """Datumet för dagen räknad från oktober: "1 NOVEMBER 1962" för 32."""
    return f"{day} OKTOBER 1962" if day <= 31 else f"{day - 31} NOVEMBER 1962"


def phase_on(w: int) -> str:
    """Läget vid världstiden w efter kalendern."""
    return AGREEMENT if w >= AGREEMENT_W else CRISIS if w >= CRISIS_W else PEACE


def way(phase: str) -> tuple[str, ...]:
    """Lägena fram till `phase`: krisen slutar i krig eller i ett avtal, aldrig båda."""
    return (*(p for p in (PEACE, CRISIS) if LAGEN.index(p) < LAGEN.index(phase)), phase)


def end_at(phase: str, began: int | None) -> int:
    """Världstiden då världen slutar, i läget `phase` som började vid `began`: krigets vecka, annars ett dygn efter
    överenskommelsen. Kommer kriget innan dess flyttas slutet fram."""
    return min(began + WAR_LASTS_S, END_W) if phase == WAR and began is not None else AGREEMENT_W + ENDING_S


# haven med epok (`server.omrade.WORLD_AREAS`), som de är när världen börjar: dagen (`AreaDef.epoch_start`, samma för alla)
# och det lokala klockslaget, i fred. Kriget, och det krisens kalender i `area.py` säger om det, kommer sedan ur `events`
EPOCH_AREAS: dict[str, AreaDef] = {
    k: replace(a, date=date_text(local_time(k, 0)[0]), start_clock=local_time(k, 0)[1], at_war=False, crisis=())
    for k, a in AREAS.items() if a.epoch_start}


def next_start() -> tuple[str, str]:
    """Hur en ny värld börjar: (dagen, "21 oktober"; läget)."""
    return f"{WORLD_DAY} oktober", phase_on(0)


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
    AGREEMENT: ("FRÅN HUVUDSTABEN TILL ALLA BÅTAR. SOVJETUNIONEN OCH USA HAR KOMMIT ÖVERENS. ROBOTARNA PÅ KUBA FÖRS HEM, OCH USA "
                "HAR LOVAT ATT INTE ANFALLA KUBA. KRISEN ÄR ÖVER. VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR."),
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
    nuclear: bool = False           # en kärnladdning bland skotten
    struck: int | None = None       # när lugnande bevis strök den (RA4, `bevis.py`): räknas inte längre

    @property
    def weight(self) -> int:
        return HEAVY_WEIGHT if self.signalled or self.nuclear else 1


def tips(events: Iterable[Any], now: int, tipped_t: int | None = None) -> list:
    """Händelserna som tippar läget nu, eller inga: regeln som havet och lobbyn (`server/varldslaget.py`) delar. `events`
    (`t`, `who`, `weight`) är de som räknas sedan läget senast ändrades. Det krävs händelser från två kaptener, eller
    `CHAIN` stycken, inom `CHAIN_S`; de tunga väger som två, men en ensam händelse räcker aldrig. `tipped_t`: när spelarna
    senast tippade läget; de kan göra det en gång per `CHAIN_S`."""
    if tipped_t is not None and now - tipped_t < CHAIN_S:
        return []
    got = [e for e in events if now - e.t <= CHAIN_S]
    return got if len(got) > 1 and (len({e.who for e in got}) > 1 or sum(e.weight for e in got) >= CHAIN) else []


@dataclass
class Epoch:
    key: str                                                # havet (`EPOCH_AREAS`)
    phase: str = PEACE
    phase_t: int = 0                                        # när läget började
    steps: list[dict[str, Any]] = field(default_factory=list)   # {phase, t, boats, shots, sunk}: tomt boats = kalendern,
                                                            # eller i krig händelsen `why` (`utbrottet.CAUSES`)
    incidents: list[Incident] = field(default_factory=list)
    captains: dict[str, str] = field(default_factory=dict)  # båtens id → kaptenen (servern; ett nummer)
    attacked: dict[str, int] = field(default_factory=dict)  # båtens id → när den senast angreps skarpt
    attacked_from: dict[str, int] = field(default_factory=dict)     # … och det första angreppet i samma följd
    peace_shots: dict[str, int] = field(default_factory=dict)   # båten som skjutit skarpt mot ordern → när
    signalled: dict[str, int] = field(default_factory=dict)     # båtens id → senaste övningsladdningen nära den (B1)
    calms: list[dict[str, Any]] = field(default_factory=list)   # {t, boat}: båtar som gått upp på signalerna
    _met: set[str] = field(default_factory=set)             # båtarna i ytläge som en jagare varit framme vid
    _calmed: int = 0                                        # så många av dem som skådeplatsen fått veta
    due: list[tuple[int, str, float]] = field(default_factory=list)     # lägets händelser: (tid, namn, frö)
    _seen: set[str] = field(default_factory=set)            # torpederna och sänkningarna som räknats
    start: str = "20 OKTOBER 1962"                          # dagen då havet började (dess klocka var 0). Standardvärdet är
                                                            # för hav sparade i 7.8, som alla började då
    start_clock: int | None = None                          # klockslaget då; None: områdets (hav sparade före V1)
    led: bool = False                                       # världen bestämmer läget (servern, `follow`)
    defended: dict[str, int] = field(default_factory=dict)  # båtens id → dess senaste skott i självförsvar
    days_w: int | None = None                               # krisens dagar är sagda till och med den här världstiden
    evidence: list[tuple[int, bool]] = field(default_factory=list)  # bevisen i världen (RA4): (när, lugnar det)
    number: int | None = None                               # ett hav utan lobby: världens nummer som ödet dras ur (None: aldrig krig av sig självt)
    warnings: list[tuple[int, int]] = field(default_factory=list)   # dagarna läget hårdnat (UT7): (dagen, när)

    @classmethod
    def begin(cls, key: str, led: bool = False, state: dict[str, Any] | None = None, number: int | None = None) -> Epoch:
        """Havet i en ny värld: den 21 oktober, i fred. `state` (V2, ordern `varlden`): havet börjar på världens dag (`w`, hela
        minuter), med dess läge och steg; krisen eller kriget kan ha gått länge (`phase_t` är då negativ). `number`: ett hav utan lobby."""
        w = int(state["w"]) // 60 * 60 if state is not None else 0
        day, clock = local_time(key, w)
        ep = cls(key, start=date_text(day), start_clock=clock, led=led, number=None if led else number)
        if state is not None:
            ep.phase, ep.steps = state["lage"], ep._steps(state)
            ep.phase_t = min(0, ep._began(ep.phase))
            ep.warnings = [(d, min(0, at - ep.base_s)) for d, at in state.get("varningar") or ()]
            if ep.number is not None:
                ep.warnings = [(d, at - w) for d, at in utbrottet.plan(ep.number).warnings if at <= w]
        return ep

    # ------------------------------------------------------------------ tiden
    @property
    def clock0(self) -> int:
        """Klockslaget när havets klocka var 0."""
        return AREAS[self.key].start_clock if self.start_clock is None else self.start_clock

    @property
    def base_s(self) -> int:
        """Världstiden W när havets klocka var 0."""
        day, clock = local_time(self.key, 0)
        return (date_day(self.start) - day) * 86400 + self.clock0 - clock

    @property
    def adef(self) -> AreaDef:
        a = EPOCH_AREAS[self.key]
        return a if (a.date, a.start_clock) == (self.start, self.clock0) else \
            replace(a, date=self.start, start_clock=self.clock0)

    def at(self, when: tuple[int, int]) -> int:
        """Simtiden för (dag i oktober, lokalt klockslag)."""
        return (when[0] - date_day(self.start)) * 86400 + when[1] - self.clock0

    def at_phase(self, phase: str) -> int:
        """Simtiden då läget kommer efter kalendern."""
        return {CRISIS: CRISIS_W, AGREEMENT: AGREEMENT_W}.get(phase, WAR_W) - self.base_s

    def day(self, t: int) -> int:
        """Dagen räknad från oktober (32 är den 1 november)."""
        return date_day(self.start) + (self.clock0 + t) // 86400

    def horizon(self) -> int:
        """Världens längsta tid i havet: tills ett krig som bröt ut så sent det går är slut."""
        return END_W - self.base_s

    def end(self) -> int:
        """När världen slutar, i havets tid, som läget är nu (`end_at`)."""
        return end_at(self.phase, self.phase_t + self.base_s) - self.base_s

    def end_before_war(self) -> int:
        """Slutet i havets tid som det var före kriget: det en båt som inte hört om kriget räknar med (`Station.patrol_end`)."""
        return end_at(CRISIS, None) - self.base_s

    @property
    def at_war(self) -> bool:
        return self.phase == WAR

    def _steps(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        """Världens steg i havets tid."""
        base = self.base_s
        return [{"phase": s["lage"], "t": s["w"] - base, "boats": [list(b) for b in s["batar"]], "shots": s["skott"],
                 "sunk": s["sankt"], **({"why": s["orsak"]} if s.get("orsak") else {})} for s in state["steg"]]

    def cause(self) -> str | None:
        """Händelsen som utlöste kriget (`utbrottet.CAUSES`), eller None: spelarna gjorde det, eller det är inte krig."""
        return next((s.get("why") for s in reversed(self.steps) if s["phase"] == WAR), None) if self.at_war else None

    def _began(self, phase: str) -> int:
        """När läget började, i havets tid: steget dit, annars kalenderns."""
        if phase == PEACE:
            return 0
        return next((s["t"] for s in self.steps if s["phase"] == phase), self.at_phase(phase))

    def quarantine_known(self, now: int) -> bool:
        """Kom karantänen efter kalendern, den 22, och är det en senare dag? Då säger ordern till en båt som går in när det var."""
        tipped = any(s["phase"] == CRISIS and s["boats"] for s in self.steps)
        return self.phase == CRISIS and not tipped and self.day(now) > CRISIS_DAY

    def speech_t(self) -> int | None:
        """När Kennedy talade, i havets tid: när krisen kom. None: krisen kom av kalendern före hans tal (hav från version 9, där den
        började klockan 19.00 UTC), och då säger ingen klockslaget."""
        tipped = any(s["phase"] == CRISIS and s["boats"] for s in self.steps)
        return self.phase_t if tipped or self.phase_t >= self.at_phase(CRISIS) - 3600 else None

    def open(self, world: World, theatre: WorldTheatre) -> None:
        """Havet börjar (innan båtarna läggs ut): i kris och krig är beredskapen höjd, det av lägenas händelser som redan skett
        är gjort, tyst (`WorldTheatre.already`), och resten kommer på sin tid. Dagarna räknas från när läget började, som i
        ett hav som var öppet då (`_turn`); krisens händelser som kriget hann före blev aldrig av."""
        if self.phase == PEACE:
            return
        rng = random.Random(theatre.rng.random())
        war_t = self._began(WAR) if self.at_war else None
        for phase, day in ((CRISIS, CRISIS_DAY), (WAR, WAR_DAY)):
            if phase not in way(self.phase):
                break
            theatre.already(world, phase)
            events = {c.name: c for c in self.events(phase)}
            for t, name, seed in self._schedule(tuple(events.values()), day, self._began(phase), rng):
                if t <= 0 and (phase == WAR or war_t is None or t < war_t):
                    theatre.already(world, name, events[name], seed)
                elif phase == self.phase:
                    self.due.append((t, name, seed))
        if self.phase == CRISIS:
            krisdagar.catch_up(self, world, theatre)
        elif self.phase == AGREEMENT:
            theatre.stand_down(world)

    # ------------------------------------------------------------------ steget
    def step(self, world: World, theatre: WorldTheatre) -> None:
        """Från skådeplatsen (`WorldTheatre.step`), var `STEP_S`."""
        self._met &= {b.id for b in world.boats if b.surfaced}      # dykt sedan dess: nästa uppstigning är en ny
        self._watch(world, theatre)
        if not self.at_war:
            for c in self.calms[self._calmed:]:
                theatre.calmed(world, c["boat"])
            self._calmed = len(self.calms)
            if not self.led and self.phase == CRISIS and self.number is not None:
                self._fate(world, theatre)
            if not self.led and self.phase in (PEACE, CRISIS):
                calendar = CRISIS if self.phase == PEACE else AGREEMENT
                if world.time >= self.at_phase(calendar):
                    self._begin(world, theatre, calendar, [])
                elif by := self.tipping(world.time):
                    self._begin(world, theatre, CRISIS if self.phase == PEACE else WAR, by)
        if self.phase == CRISIS:
            krisdagar.step(self, world, theatre)
        while self.due and self.due[0][0] <= world.time:
            t, name, seed = self.due.pop(0)
            theatre.crisis_event(world, next(c for c in self.events(self.phase) if c.name == name), t, seed)

    def _fate(self, world: World, theatre: WorldTheatre) -> None:
        """Ett hav utan lobby: varningen och utbrottet som ingen spelare styr, när de ligger framför där havet började."""
        fate, w = utbrottet.plan(self.number), self.base_s + world.time
        for day, at in fate.warnings:
            if self.base_s < at <= w and all(d != day for d, _ in self.warnings):
                krisdagar.warn(self, world, theatre, day)
        if fate.war_w is not None and self.base_s < fate.war_w <= w:
            self._begin(world, theatre, WAR, [], fate.cause)

    def hit(self, boat_id: str, t: int) -> None:
        """Båten angreps med skarpa vapen (`weapons`): dess skott är självförsvar en tid framåt."""
        if boat_id not in self.attacked or t - self.attacked[boat_id] > DEFENCE_S:
            self.attacked_from[boat_id] = t
        self.attacked[boat_id] = t

    def _defending(self, boat_id: str | None, t: int) -> bool:
        """Var båten nyss skarpt angripen då? Från det första angreppet i en följd till `DEFENCE_S` efter det senaste: ett
        skott före det första är inget självförsvar, men ett mellan två angrepp är det (`step` ser skotten var tionde sekund)."""
        last = self.attacked.get(boat_id)
        return last is not None and self.attacked_from.get(boat_id, t) <= t <= last + DEFENCE_S

    def went_up(self, world: World, boat_id: str) -> None:
        """En jagare är framme vid båten i ytläge och skjuter inte (`enemy.DestroyerAI._against_surfaced`, varje sekund;
        prövas en gång per uppstigning): den har gått upp på fiendens signaler, om övningsladdningar fallit nära den nyss och
        den inte själv skjutit skarpt det senaste dygnet, inte heller i självförsvar. Gäller i fred och kris."""
        if boat_id in self._met or is_staff(world, boat_id):    # en medbåt lugnar inte läget för spelarna (M10.2)
            return
        self._met.add(boat_id)
        shot = any(i.boat == boat_id and world.time - i.last_t <= CHAIN_S for i in self.incidents) or \
            world.time - self.defended.get(boat_id, -10**9) <= CHAIN_S or \
            any(self._new_shot(v) and v.owner_id == boat_id for v in world.contacts)
        last = max((c["t"] for c in self.calms if c["boat"] == boat_id), default=-10**9)
        if not self.at_war and not shot and self._signalled(boat_id, world.time) and self.signalled[boat_id] > last:
            self.calms.append({"t": world.time, "boat": boat_id})

    def _signalled(self, boat_id: str | None, t: int) -> bool:
        s = self.signalled.get(boat_id)
        # (en ny laddning kan falla mellan skottet och nästa `step`)
        return s is not None and -STEP_SLACK_S <= t - s <= SIGNALLED_S and not self._defending(boat_id, t)

    def _watch(self, world: World, theatre: WorldTheatre) -> None:
        """Skotten och sänkningarna sedan sist. I krig bara till världen (lobbyn säger de andra haven det): inget av dem är
        mot ordern, och inget tippar."""
        for v in world.contacts:
            if not self._new_shot(v):
                continue
            self._seen.add(v.id)
            # självförsvar: ingen händelse, och inte mot ordern (en kärnladdning är det alltid)
            if not self.at_war and self._defence(v) and not v.spec.nuclear:
                self.defended[v.owner_id] = max(v.launch_t, self.defended.get(v.owner_id, v.launch_t))
                continue
            i = self._note(v.owner_id, v.launch_t)
            i.shots += 1
            i.nuclear = i.nuclear or v.spec.nuclear
            if self.at_war:
                continue
            if not i.signalled and self._signalled(v.owner_id, v.launch_t):
                i.signalled = True
                theatre.readiness.rise(world.time, "skott")
            self.peace_shots.setdefault(v.owner_id, v.launch_t)
        for vid, boat in world.mission.get("sunk_by", {}).items():
            if vid not in self._seen:
                self._seen.add(vid)
                i = self._latest(boat)
                if boat in self.defended and (i is None or i.last_t < self.defended[boat]):
                    continue                                # torpeden sköts i självförsvar
                self._note(boat, world.time, shot=False).sunk += 1

    def _new_shot(self, v: Any) -> bool:
        """En skarp torped ur en båt, inte räknad än."""
        return isinstance(v, Torpedo) and v.side == "own" and not v.spec.exercise and v.owner_id is not None and \
            v.id not in self._seen

    def _defence(self, v: Torpedo) -> bool:
        return self._defending(v.owner_id, v.launch_t)

    def broke_peace(self, world: World, boat_id: str) -> bool:
        """Har båten skjutit skarpt mot ordern, också ett skott som `step` inte hunnit räkna? Ändrar inget (servern
        frågar när kaptenen lämnar båten)."""
        return boat_id in self.peace_shots or not self.at_war and any(
            self._new_shot(v) and v.owner_id == boat_id and (v.spec.nuclear or not self._defence(v)) for v in world.contacts)

    def _latest(self, boat: str) -> Incident | None:
        return next((i for i in reversed(self.incidents) if i.boat == boat), None)

    def _note(self, boat: str, t: int, shot: bool = True) -> Incident:
        """Händelsen som skottet eller sänkningen hör till: båtens senaste, eller en ny. Ett skott efter att läget lugnats
        är alltid en ny; en träff hör till skottet före."""
        i = self._latest(boat)
        if i is None or t - i.last_t > INCIDENT_GAP_S or shot and i.t <= self._calm_t() < t:
            i = Incident(boat, self.captains.get(boat, boat), t, t)
            self.incidents.append(i)
        i.last_t = max(i.last_t, t)
        return i

    def _calm_t(self) -> int:
        """När en båt senast lugnade läget (B1)."""
        return self.calms[-1]["t"] if self.calms else -10**9

    def tipping(self, now: int) -> list[Incident]:
        """Händelserna i havet som tippar läget nu (`tips`): sedan läget ändrades, och efter en båts uppgång (B1)."""
        if self.phase == AGREEMENT:
            return []
        return tips(self.counting(), now, max((s["t"] for s in self.steps if s["boats"]), default=None))

    def counting(self) -> list[Incident]:
        """Händelserna som räknas: efter att läget ändrades, efter en båts uppgång (B1), och inte strukna av bevis (RA4)."""
        since = max(self.phase_t, self._calm_t())
        return [i for i in self.incidents if i.t > since and i.struck is None]

    def events(self, phase: str) -> tuple[Crisis, ...]:
        if phase == CRISIS:
            return CRISIS_EVENTS.get(self.key, ())
        return WAR_EVENTS.get(self.key) or AREAS[self.key].crisis if phase == WAR else ()

    def _begin(self, world: World, theatre: WorldTheatre, phase: str, by: list[Incident], cause: str | None = None) -> None:
        """Havet avgör själv: läget ändras nu, efter kalendern, av båtarna i `by` eller av händelsen `cause`."""
        self.steps.append({"phase": phase, "t": world.time, "boats": list(dict.fromkeys(i.boat for i in by)),
                           "shots": sum(i.shots for i in by), "sunk": sum(i.sunk for i in by), **({"why": cause} if cause else {})})
        self._turn(world, theatre, phase, bool(by))
        if world.sea_end is not None:
            world.sea_end = self.end()

    def _turn(self, world: World, theatre: WorldTheatre, phase: str, tipped: bool) -> None:
        """Läget i havet är `phase` från och med nu."""
        now = self.phase_t = world.time
        self.phase = phase
        self.days_w = now + self.base_s             # dagarna före det här läget sägs inte efteråt
        rng = random.Random(theatre.rng.random())
        self.due = self._schedule(self.events(phase), CRISIS_DAY if phase == CRISIS else WAR_DAY, now, rng)
        cause = utbrottet.CAUSES.get(self.cause() or "")
        why = WHY_TIPPED if tipped else f"{cause.staff} " if cause is not None else ""
        theatre.new_phase(world, phase, PHASE_TEXT[phase].format(area=theatre.area_name.upper(), why=why))

    def follow(self, world: World, theatre: WorldTheatre, state: dict[str, Any]) -> bool:
        """Världens läge ur lobbyn (`campaign.WorldTheatre.world_state`): läget, stegen (i alla haven, med båtens hav och
        namn) och när världen slutar. Sant om något ändrades. Går världen två steg medan havet stod still är det bara det
        sista som gäller, med ett telegram."""
        steps, end = self._steps(state), state["slut_w"] - self.base_s
        changed = steps != self.steps or end != world.sea_end
        self.steps, world.sea_end = steps, end
        if self.phase not in (WAR, AGREEMENT) and LAGEN.index(state["lage"]) > LAGEN.index(self.phase):
            self._turn(world, theatre, state["lage"], bool(steps and steps[-1]["boats"]))
            changed = True
        known = {d for d, _ in self.warnings}
        for day, _ in state.get("varningar") or ():             # läget hårdnar (UT7): sagt när lobbyn säger det, vad havets egen klocka än är
            if day not in known:
                changed = True
                if self.phase == CRISIS:
                    krisdagar.warn(self, world, theatre, day)
                else:
                    self.warnings.append((day, world.time))
        return changed

    def _schedule(self, events: tuple[Crisis, ...], base: int, now: int, rng: random.Random) -> list[tuple[int, str, float]]:
        """Lägets händelser så många dagar efter dess början som i kalendern, på samma klockslag (telegrammen säger "i natt").
        Har den första redan passerat i dag flyttas alla lika många hela dygn: ordningen och avstånden är kalenderns."""
        day0 = self.day(now) - date_day(self.start) - base
        due = [((day0 + c.day) * 86400 + c.clock - self.clock0, c.name, rng.random()) for c in events]
        late = now - min((t for t, _, _ in due), default=now)
        shift = -(-late // 86400) * 86400 if late > 0 else 0
        return sorted((t + shift, name, seed) for t, name, seed in due)

    # ------------------------------------------------------------------ slutrapporten
    def debrief(self, scenario: Scenario, key: str, outcome: dict[str, Any]) -> dict[str, Any]:
        """Slutrapportens text efter läget när båtens patrull slutade, och epokens gång: när läget ändrades och vilka
        båtar som tippade det."""
        from .scenario.varld import epoch_outcomes
        texts = epoch_outcomes(scenario.area_name, scenario.boat_name, self.adef, self.at_war,
                               agreed=self.phase == AGREEMENT)
        out: dict[str, Any] = {"epoch": [{**s, "day": self.day(s["t"]), "clock": self._clock(s["t"]),
                                          "boats": [self._words(b) for b in s["boats"]],
                                          **({"why": utbrottet.why_text(s["why"])} if s.get("why") else {})} for s in self.steps]}
        if self.calms:
            out["calms"] = [{"day": self.day(c["t"]), "clock": self._clock(c["t"]), "boat": boat_name(c["boat"])}
                            for c in self.calms]
        # äldre sparfiler: patrullen slutade när båten gick upp ("forced"); nu säger raden `calms` det
        if key == "forced" and outcome.get("boat") in {c["boat"] for c in self.calms}:
            key = "went_up"
        if key in texts:
            out["text"] = texts[key]
        return out

    def _words(self, boat: str | list[str]) -> str:
        """Båten i ett steg: dess namn, i en ledd epok med havet ("K-114 i Norska havet")."""
        return boat_name(boat) if isinstance(boat, str) else f"{boat[1]} i {AREA_NAMES.get(boat[0], boat[0])}"

    def _clock(self, t: int) -> str:
        c = (self.clock0 + t) % 86400
        return f"{c // 3600:02d}.{c % 3600 // 60:02d}"
