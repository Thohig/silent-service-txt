"""Möteskursen: kursen till ett mål som går i känd kurs och fart. Ren geometri på kunskap, aldrig sanning.

Navigatören räknar `kurs mot <plats>` med den när staben sagt att målet rör sig (`navigation/steering.py`), vakthavande vägen till
fraktfartyget (`freighter.py`) och starpom vägen till målet från hytten (`cabin_goal.py`)."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from .geo import angle_diff, bearing_to, norm360

CLOSING_KN = 1.5            # avståndet ska minska minst så fort
MEET_MAX_H = 12.0           # ett möte längre bort än så är inget möte
MET_NM = 0.5                # passerar vi så nära har vi mött målet (kursen är i hela grader)
GAIN_NM = 0.1               # kommer vi inte så mycket närmare än nu är det ingen väg dit

MEET, NEAR, LATE, AWAY = "meet", "near", "late", "away"
AREA, TIME = "area", "time"             # det som tar slut innan vi hinner fram: området eller patrulltiden


def meeting(bearing: float, course: float, speed: float, speeds, closing: float = CLOSING_KN) -> tuple[int, int] | None:
    """Kursen med förhåll och lägsta farten av `speeds` som för oss mot ett fartyg i `bearing` som går `course` i `speed`
    knop. None: det går ifrån oss."""
    rel = math.radians(course - bearing)
    across, away = speed * math.sin(rel), speed * math.cos(rel)
    for v in speeds:
        if abs(across) < v and v * math.cos(lead := math.asin(across / v)) - away >= closing:
            return round(norm360(bearing + math.degrees(lead))) % 360, v
    return None


def passing(dx: float, dy: float, vx: float, vy: float) -> tuple[float, float]:
    """Närmaste passage: (avstånd nm, timmar dit; 0 om den varit) för ett mål i (dx, dy) med relativ fart (vx, vy)."""
    v2 = vx * vx + vy * vy
    t = max(0.0, -(dx * vx + dy * vy) / v2) if v2 > 1e-6 else 0.0
    return math.hypot(dx + vx * t, dy + vy * t), t


def passing_on(dx: float, dy: float, motion: tuple[float, float], course: float, speed: float) -> tuple[float, float]:
    """`passing` när vi går `course` i `speed` knop."""
    a, b = math.radians(motion[0]), math.radians(course)
    return passing(dx, dy, motion[1] * math.sin(a) - speed * math.sin(b), motion[1] * math.cos(a) - speed * math.cos(b))


@dataclass(frozen=True)
class Meet:
    """Vägen till ett mål som går. kind: MEET (vi möts), NEAR (vi hinner inte fram, men så här nära), LATE (vi kommer närmare, men det tar mer
    än `MEET_MAX_H`) eller AWAY (vi kommer inte närmare än nu: kursen är bäringen till det). nearest och hours: närmaste passagen och
    tiden dit. edge: AREA eller TIME när det är områdets kant eller patrullens slut som hindrar oss från att komma ända fram."""
    kind: str
    course: int
    nearest: float
    hours: float
    edge: str | None = None


def rendezvous(dx: float, dy: float, motion: tuple[float, float], speed: float) -> Meet:
    """Den bästa kursen i `speed` knop mot ett mål i (dx, dy) sjömil som går `motion` (kurs, fart)."""
    r, b = math.hypot(dx, dy), bearing_to(0.0, 0.0, dx, dy)
    met = meeting(b, *motion, (speed,), closing=max(1e-3, r / MEET_MAX_H))
    if met is not None:
        return Meet(MEET, met[0], *passing_on(dx, dy, motion, met[0], speed))
    course = _closest(b, motion, speed)
    if course is not None:
        near, hours = passing_on(dx, dy, motion, course, speed)
        if 0 < hours <= MEET_MAX_H and near <= r - GAIN_NM:
            return Meet(MEET if near <= MET_NM else NEAR, course, near, hours)
    slow = meeting(b, *motion, (speed,), closing=GAIN_NM / MEET_MAX_H)
    if slow is not None:                # vi är fortare, men bara lite: förr sade han att målet gick ifrån oss
        course = slow[0]
    if course is not None:
        near, hours = passing_on(dx, dy, motion, course, speed)
        if hours > MEET_MAX_H and near <= r - GAIN_NM:
            return Meet(LATE, course, near, hours)
    return Meet(AWAY, round(b) % 360, r, 0.0)


def within(dx: float, dy: float, motion: tuple[float, float], speed: float, limit: Callable[[float], tuple[float, str]]) -> Meet:
    """`rendezvous` innan området eller patrulltiden tar slut. limit: timmarna vi kan gå en kurs, och vad som tar slut (AREA, TIME).
    Ligger mötet bortom det: kursen som för oss närmast målet innan dess."""
    way = rendezvous(dx, dy, motion, speed)
    if way.kind == AWAY or way.hours <= limit(way.course)[0] or way.kind == LATE and limit(way.course)[0] >= MEET_MAX_H:
        return way
    r, a, best = math.hypot(dx, dy), math.radians(motion[0]), None
    for course in range(360):
        end, b = limit(course)[0], math.radians(course)
        vx, vy = motion[1] * math.sin(a) - speed * math.sin(b), motion[1] * math.cos(a) - speed * math.cos(b)
        t = min(passing(dx, dy, vx, vy)[1], end, MEET_MAX_H)
        near = math.hypot(dx + vx * t, dy + vy * t)
        if best is None or near < best[0] - 1e-6:
            best = near, t, course
    near, t, course = best
    edge = limit(way.course)[1]
    if t > 0 and near <= r - GAIN_NM:
        return Meet(MEET, course, near, t) if near <= MET_NM else Meet(NEAR, course, near, t, edge)
    return Meet(AWAY, round(bearing_to(0.0, 0.0, dx, dy)) % 360, r, 0.0, edge)


def _closest(bearing: float, motion: tuple[float, float], speed: float) -> int | None:
    """Kursen som tar oss närmast ett mål som är fortare än vi och vars väg vi inte hinner till: vinkelrätt mot dess väg så som vi ser
    den. None när vi är lika fort: då möts vi, eller så går det ifrån oss."""
    c, u = motion
    if speed >= u:
        return None
    side = angle_diff(bearing + 180.0, c)                   # från dess kurs till riktningen rakt mot oss
    seen = math.radians(c + math.copysign(math.degrees(math.asin(speed / u)), side))
    w = math.sqrt(u * u - speed * speed)
    vx = u * math.sin(math.radians(c)) - w * math.sin(seen)
    vy = u * math.cos(math.radians(c)) - w * math.cos(seen)
    return round(norm360(math.degrees(math.atan2(vx, vy)))) % 360
