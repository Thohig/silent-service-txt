"""Rapporten till huvudstaben (донесение): byggs ur kunskapen, aldrig ur sanningen.

Radiomannen sätter ihop rapporten när kaptenen beordrar en sändning. Innehållet avgör längden
(grupper), och längden avgör sändningstiden i morse och hur väl fienden hinner pejla den.
Huvudstaben (`headquarters.py`) och slutrapporten (`goals.py`) läser vad vi sänt
(`ReportTransmitted`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .duellen import DUELS
from .fmt import fmt_course, nm
from .geo import distance
from .knowledge import ContactTrack, Knowledge
from .overfart import AREA_NAMES
from .reports import Quality

# Morse 1962: radiomannen sänder en femsiffergrupp på ungefär fyra sekunder; anrop och
# kvittens tar några sekunder till.
BASE_S = 6
GROUP_S = 4
HEADER_GROUPS = 2           # anrop, datum-tid-grupp
POSITION_GROUPS = 2
CONTACT_GROUPS = 3          # klass, läge, kurs och fart
CONVOY_GROUPS = 2
EVENT_GROUPS = 1
LIGHT_GROUPS = 1            # fyrarna som lyser (9.4), alla i en grupp
ICE_GROUPS = 1              # uppe genom isen (9.5): råken och isen runt om
AREA_GROUPS = 1                     # begäran om ett nytt område (7.7), eller om att staben omplacerar en annan båt (A4)
MAX_CONTACTS = 5            # fler än så får inte plats i en rapport: de viktigaste först
REPORT_MIN_QUALITY = Quality.OSAKER
ICE_REPORT_NM = 1.5             # rapporten efter uppgången genom isen (9.5) ska vara sänd så nära platsen i ordern …
ICE_REPORT_SIGMA_NM = 0.7       # … utöver lägets osäkerhet, högst så här mycket
TASK_REPORT_SIGMA_NM = 2.0      # fartyget staben frågat om (9.3): också en dålig lösning, om läget är känt så här väl


AGED_S = 180                # ett läge äldre än så: telegrammet säger hur gammalt det är


@dataclass(frozen=True)
class ReportedContact:
    designation: str
    classification: str
    x: float                # beräknat läge (bestickets koordinater) när rapporten skrevs
    y: float
    course: float
    speed: float
    quality: Quality
    t: int                  # tid lösningen avser
    ship: str = ""          # namnet i fören, om vi läst det (9.3)


@dataclass(frozen=True)
class ReportedConvoy:
    x: float
    y: float
    course: float
    speed: float
    quality: Quality
    members: int
    escorts: int


@dataclass(frozen=True)
class SentReport:
    """Det vi sänt (eller börjat sända) till staben."""
    t: int
    kind: str                           # "full", "short", "contact", "area" (begäran om ett nytt område, 7.7), "move" (A4), "task" (9.2)
    position: tuple[float, float, float]   # bestick x, y, σ nm
    contacts: tuple[ReportedContact, ...] = ()
    convoy: ReportedConvoy | None = None
    events: tuple[str, ...] = ()        # "photo", "hit", "hunted"
    number: int = 0                     # utgående nummer ombord
    area: str | None = None             # begäran: områdets nyckel (`overfart.AREA_NAMES`)
    move: str | None = None             # begäran om omplacering: båtens namn (A4)
    lights: tuple[str, ...] = ()        # fyrarna vi sett lysa, när staben frågat (9.4)
    ice: str = ""                       # uppe genom isen sedan staben frågade: råken och isen runt om (9.5)
    task: str | None = None             # begäran om ett uppdrag: slaget (`TASK_WORDS`), "" vilket som helst (9.2)
    signal: tuple[str, str] | None = None       # en färdig signal till en annan båt: (namnet, orden, `signaler.SIGNALS`) (KM3)

    @property
    def groups(self) -> int:
        return (HEADER_GROUPS + POSITION_GROUPS + CONTACT_GROUPS * len(self.contacts)
                + (CONVOY_GROUPS if self.convoy else 0) + EVENT_GROUPS * len(self.events) + (LIGHT_GROUPS if self.lights else 0)
                + (ICE_GROUPS if self.ice else 0)
                + (AREA_GROUPS if self.area or self.move or self.task is not None or self.signal else 0))

    @property
    def duration_s(self) -> int:
        return BASE_S + GROUP_S * self.groups


def at_ice_place(position: tuple[float, float, float], place: tuple[float, float]) -> bool:
    """Duger läget (x, y, osäkerhet) för rapporten om isen (9.5)? Radion ombord och staben räknar med samma villkor."""
    return distance(position[0], position[1], *place) <= ICE_REPORT_NM + min(position[2], ICE_REPORT_SIGMA_NM)


def reportable(k: Knowledge, tr: ContactTrack) -> bool:
    """Är lösningen bra nog för rapporten? För linjens jagare och det fotograferade fraktfartyget (9.3) räcker det att
    läget är känt på `TASK_REPORT_SIGMA_NM`: jagaren som jagat oss girar jämt, men han var nära. Kvaliteten står med."""
    sol = tr.solution
    if sol is None or sol.quality >= REPORT_MIN_QUALITY:
        return sol is not None
    asked = "linjen" in k.order_tasks and "jagare" in tr.classification or \
        "frakt" in k.order_tasks and tr.photo_t is not None and tr.photo_t >= k.order_tasks_t or \
        bool(k.order_tasks & DUELS) and "ubåt" in tr.classification        # duellerna (9.6): den hörs bara på någon sjömil
    return asked and sol.range_sigma <= TASK_REPORT_SIGMA_NM


def contacts_of(k: Knowledge, target: str | None = None, limit: int | None = MAX_CONTACTS) -> list[ReportedContact]:
    out = []
    for tr in k.tracks.values():
        sol = tr.solution
        if not reportable(k, tr):
            continue
        if target is not None and tr.designation != target:
            continue
        if target is None and (tr.benign and "handelsfartyg" not in tr.classification):
            continue            # isljud och drivstationen hör inte hemma i rapporten
        out.append(ReportedContact(tr.designation, tr.classification, sol.x, sol.y, sol.course,
                                   sol.speed, sol.quality, sol.t, tr.ship_name))
    # det fotograferade fraktfartyget staben frågat om (9.3), hot, sedan bästa lösningen
    out.sort(key=lambda c: (k.tracks[c.designation].photo_t is None, not any(w in c.classification for w in ("jagare", "ubåt", "patrull",
                                                                       "bevakning")),
                            -int(c.quality)))
    return out[:limit]


def _convoy(k: Knowledge, now: int) -> ReportedConvoy | None:
    c = k.convoy
    if c is None:
        return None
    x, y, vx, vy = c.advance(now)
    course, speed = math.degrees(math.atan2(vx, vy)) % 360, math.hypot(vx, vy)
    q = c.base.quality if c.base is not None else Quality.OSAKER
    return ReportedConvoy(x, y, course, speed, q, len(c.members), len(c.escorts))


def compose(k: Knowledge, now: int, position: tuple[float, float, float], kind: str = "full",
            target: str | None = None, events: tuple[str, ...] = (), number: int = 0,
            lights: tuple[str, ...] = (), ice: str = "") -> SentReport:
    """Rapporten ur kunskapen. kind: full (allt), short (läge och det som hänt), contact (en
    kontakt, `target`)."""
    if kind == "short":
        return SentReport(now, kind, position, events=events, number=number, lights=lights, ice=ice)
    contacts = tuple(contacts_of(k, target if kind == "contact" else None))
    convoy = _convoy(k, now) if kind == "full" else None
    return SentReport(now, kind, position, contacts, convoy, events if kind == "full" else (),
                      number, lights=lights if kind == "full" else (), ice=ice if kind == "full" else "")


EVENT_TEXT = {"photo": "SPANINGSFOTO TAGET", "hit": "FARTYG SÄNKT, BRYTNINGSLJUD HÖRT",
              "hunted": "VI HAR VARIT JAGADE"}

# slagen i kaptenens begäran om ett uppdrag (9.2)
TASK_WORDS = {"spaning": "SPANING", "foto": "FOTO", "anfall": "ANFALL", "bevakning": "BEVAKNING"}


def report_text(r: SentReport) -> str:
    """Rapportens klartext, som remsan i loggboken visar den (versaler, som telegrammen)."""
    x, y, sigma = r.position
    parts = [f"TILL HUVUDSTABEN. EGET LÄGE {nm(x)} Ö {nm(y)} N I KVADRATEN, ± {nm(sigma)} NM."]
    for c in r.contacts:
        ship = f", {c.ship.upper()}," if c.ship else ""
        age = f" FÖR {round((r.t - c.t) / 60)} MINUTER SEDAN" if r.t - c.t >= AGED_S else ""
        parts.append(f"{c.designation} {c.classification.upper()}{ship} I {nm(c.x)} Ö {nm(c.y)} N{age}, "
                     f"KURS {fmt_course(c.course)}, {c.speed:.0f} KNOP ({c.quality.label.upper()}).")
    if r.convoy is not None:
        cv = r.convoy
        parts.append(f"KONVOJ {cv.members} FARTYG, {cv.escorts} ESKORT, I {nm(cv.x)} Ö {nm(cv.y)} N, "
                     f"BASKURS {fmt_course(cv.course)}, {cv.speed:.0f} KNOP "
                     f"({cv.quality.label.upper()}).")
    for e in r.events:
        parts.append(EVENT_TEXT.get(e, e.upper()) + ".")
    if r.lights:
        parts.append(f"FYRAR TÄNDA: {', '.join(r.lights).upper()}.")
    if r.ice:
        parts.append(f"UPPE I YTLÄGE GENOM ISEN: {r.ice.upper()}.")
    if r.area is not None:
        parts.append(f"BEGÄR NYTT OMRÅDE: {AREA_NAMES[r.area].upper()}.")
    if r.move is not None:
        parts.append(f"BEGÄR OMPLACERING AV {r.move}.")
    if r.task is not None:
        parts.append(f"BEGÄR UPPDRAG: {TASK_WORDS[r.task]}." if r.task else "BEGÄR UPPDRAG.")
    if r.signal is not None:
        parts.append(f"TILL {r.signal[0]}: {r.signal[1].upper()}.")
    if r.kind == "short" and not r.events and not r.lights and not r.ice:
        parts.append("INGET ATT RAPPORTERA.")
    return " ".join(parts)
