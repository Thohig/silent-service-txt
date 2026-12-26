"""Lägesbilden (RA3, `docs/historik/uppdrag/rapporterna.md`, sanning): flera båtars rapporter om samma område blir en sammanfattning till alla.

`campaign.WorldTheatre` ärver delen. Bara i haven med en epok. Staben vet bara det som sänts: konvojen och de
kontakter som kan vara fiendens (`WorldTheatre._relayed_contact`, med rapportens eget fel). Är de fel blir bilden också fel.

- **Ett område** (`Seen`) blir till när minst två båtar inom `TOGETHER_S` rapporterat något inom `NEAR_NM` från varandra. Medbåtarna
  räknas: en ensam kapten får också en bild. En rapport till från samma område flyttar det, också när den inte blir ett nytt telegram:
  av varje båt räknas den senaste rapporten, med allt den säger om området.
- **Telegrammet** (`PictureNews`) kommer vid nästa sambandstillfälle till alla båtar i havet, också dem som går in senare, och ersätter
  de enskilda rapporterna ur området, också dem som kommer medan det väntar. Samma område sägs igen bara när något är nytt (fler båtar
  än någonsin, ett slag som inte sagts om det) eller efter `AGAIN_S`; däremellan förs rapporterna vidare som förut, till dem som redan
  hört det. Det är rapportens enda följd (`foljder.py`).
- **Kortet**: `lagesomrade.py`. Området bleknar och är borta efter fyra timmar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from . import foljder
from .geo import bearing_to, distance
from .lagesomrade import FADE_S, MOST, ORDER, SituationArea
from .medbatar import is_staff
from .ownship import boat_name
from .radiogram import RadioMessage

if TYPE_CHECKING:
    from .campaign import Assignment, FriendReport
    from .ownship import OwnShip
    from .world import World

FOLLOW_UP = "lägesbilden"
NEAR_NM = 15.0                  # så nära varandra är två rapporter om samma område, eller havets `apart_nm` om den är mindre …
TOGETHER_S = 4 * 3600           # … och så nära i tiden
AGAIN_S = 3600                  # utan något nytt sägs samma område högst så ofta
RADIUS_NM = (2.0, 20.0)         # områdets storlek på kortet
ONE = {"konvoj": "en konvoj", "jagare": "en jagare", "tankfartyg": "ett tankfartyg",
       "transportfartyg": "ett transportfartyg"}       # … så som de står i telegrammet
NAMED = {"ubåt": "en ubåt", "patrullbåt": "en patrullbåt"}      # en ensam "UBÅT" kunde vara vilken båt som helst
COUNT = {2: "TVÅ", 3: "TRE", 4: "FYRA", 5: "FEM", 6: "SEX", 7: "SJU", 8: "ÅTTA"}


@dataclass
class Seen:
    """Ett område så som det senast sades. `version` ökar när det ska sägas igen."""
    area: SituationArea
    version: int
    told_t: int                                         # när versionen skrevs
    reports: list[Any] = field(default_factory=list)    # rapporterna i det (`FriendReport`), den nyaste sist
    most: int = 0                                       # flest båtar som sagts om det …
    kinds: tuple[str, ...] = ()                         # … och alla slag: det som varit med en gång är inget nytt


@dataclass
class Picture:
    """Stabens bild av havet: rapporterna, områdena och vad varje båt hört (båtens id → {områdets nummer: versionen})."""
    reports: list[Any] = field(default_factory=list)
    areas: list[Seen] = field(default_factory=list)
    told: dict[str, dict[str, int]] = field(default_factory=dict)
    n: int = 0


@dataclass(frozen=True)
class PictureNews:
    """Ett område i båtens kö. Texten skrivs när radion tar emot den."""
    n: int


def _words(words: tuple[str, ...]) -> str:
    words = tuple(ONE.get(w, w) for w in words)
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} OCH {words[-1]}"


def _convoy(bid: str, t: int, cv) -> FriendReport:
    from .campaign import FriendReport
    return FriendReport(bid, t, "KONVOJ", cv.x, cv.y, cv.course, cv.speed)


def _place(r: FriendReport, t: int) -> tuple[float, float]:
    """Det rapporterade, framräknat till t med rapporterad kurs och fart."""
    d, c = (r.speed or 0.0) * max(0, t - r.t) / 3600.0, math.radians(r.course or 0.0)
    return r.x + d * math.sin(c), r.y + d * math.cos(c)


def _together(new: FriendReport, old: FriendReport, near: float) -> tuple[float, float] | None:
    """Var den äldre rapporten räknas, om den gäller samma område: där den var, eller dit den hunnit om den höll kursen."""
    if not 0 <= new.t - old.t <= TOGETHER_S:
        return None
    at = min(((old.x, old.y), _place(old, new.t)), key=lambda p: distance(*p, new.x, new.y))
    return at if distance(*at, new.x, new.y) <= near else None


class PictureMixin:
    """Del av `campaign.WorldTheatre` (fältet `picture`)."""

    def _picture_step(self, world: World, friends: list[str], first: int) -> list[FriendReport]:
        """Rapporterna från och med nummer `first` i `mission["reports"]` läggs till bilden: allt i dem som kan vara fiendens, inte bara
        det främsta. Svaret: det som blev ett område, och därför inte förs vidare för sig."""
        if world.epoch is None:
            return []
        p, now, out = self.picture, world.time, []
        p.reports = [r for r in p.reports if now - r.t <= TOGETHER_S]
        p.areas = [s for s in p.areas if now - s.area.t < FADE_S[-1]]
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        for sent, truth in zip(reports[first:self._relayed], by[first:self._relayed]):
            bid = truth.get("boat")
            if bid is None or now - sent.t > TOGETHER_S:
                continue
            seen = [r for c in sent.contacts if (r := self._relayed_contact(world, friends, bid, sent.t, c)) is not None]
            if (cv := sent.convoy) is not None:
                seen.insert(0, _convoy(bid, sent.t, cv))
            free = foljder.taken(world, bid, sent.number) is None       # annars räknas den i nästa bild, men har redan fått sin följd
            left = seen
            while left:
                mine, told = self._picture_add(world, left[0], seen, free)
                if told:                    # högst ett område per rapport blir ett telegram
                    foljder.note(world, bid, sent.number, FOLLOW_UP)
                    out += mine
                    free = False
                left = [r for r in left[1:] if r not in mine]
            p.reports += seen
        return out

    def _picture_add(self, world: World, r: FriendReport, seen: list[FriendReport], free: bool) -> tuple[list[FriendReport], bool]:
        """Området kring r, om en annan båt rapporterat därifrån: nytt eller flyttat. `seen`: allt i samma rapport. `free`: får det bli
        ett telegram? Svaret: det i rapporten som hör till området, och om det sägs."""
        p, latest = self.picture, {}
        near = min(NEAR_NM, self.adef.apart_nm)     # i de små haven är hela havet annars ett område
        for old in p.reports:                       # den senaste rapporten från var båt, allt i den
            if old.boat_id != r.boat_id and (at := _together(r, old, near)) is not None:
                had = latest.get(old.boat_id)
                latest[old.boat_id] = [*(had if had and had[0][0].t == old.t else ()), (old, at)]
        mine = [r, *(x for x in seen if x is not r and distance(x.x, x.y, r.x, r.y) <= near)]
        if not latest:
            return [r], False
        others = sorted((m for ms in latest.values() for m in ms), key=lambda m: m[0].t)
        points = [*((*at, o.sigma) for o, at in others), *((x.x, x.y, x.sigma) for x in mine)]
        x, y = ((min(q[i] for q in points) + max(q[i] for q in points)) / 2 for i in (0, 1))
        radius = min(RADIUS_NM[1], max(RADIUS_NM[0], *(distance(x, y, px, py) + s for px, py, s in points)))
        members = [*(o for o, _ in others), *reversed(mine)]
        what = tuple(sorted({NAMED.get(w := o.what.lower(), w) for o in members}, key=ORDER.index))
        boats = 1 + len(latest)
        # samma område som förut: det bygger på samma rapporter (en konvoj har gått vidare), annars det närmaste
        old = min((s for s in p.areas if distance(s.area.x, s.area.y, x, y) <= near or any(o in s.reports for o, _ in others)),
                  key=lambda s: (not any(o in s.reports for o, _ in others), distance(s.area.x, s.area.y, x, y)), default=None)
        tell = free and (old is None or boats > old.most or not set(what) <= set(old.kinds) or world.time - old.told_t >= AGAIN_S)
        if old is None:
            if not tell:
                return mine, False
            p.n += 1
            old = Seen(SituationArea(p.n, 0.0, 0.0, 0.0, (), 0, 0), 0, 0)
            p.areas.append(old)
        old.area = SituationArea(old.area.n, x, y, radius, what, boats, r.t)
        old.reports = members
        if tell:
            old.version, old.told_t = old.version + 1, world.time
            old.most, old.kinds = max(old.most, boats), tuple(sorted({*old.kinds, *what}))
        return mine, tell

    def _picture_tell(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Områdena som båten inte hört om läggs i kön, i stället för rapporterna de bygger på (utom den från båten vi har ett
        gemensamt uppdrag med)."""
        if world.epoch is None or is_staff(world, boat.id):
            return
        from .campaign import FriendReport
        told = self.picture.told.setdefault(boat.id, {})
        for s in sorted(self.picture.areas, key=lambda s: s.area.t)[-MOST:]:
            if told.get(str(s.area.n)) == s.version:
                continue
            told[str(s.area.n)] = s.version
            a.queue = [*(i for i in a.queue if i != PictureNews(s.area.n)), PictureNews(s.area.n)]
        said = [o for s in self.picture.areas if PictureNews(s.area.n) in a.queue for o in s.reports]
        if said:
            a.queue = [i for i in a.queue if not (isinstance(i, FriendReport) and i in said and not self.mates(boat.id, i.boat_id))]

    def _picture_message(self, world: World, boat: OwnShip, a: Assignment, item: PictureNews) -> RadioMessage | None:
        """Telegrammet: hur många båtar, vad, när och var, räknat från stabens bild av vårt läge. De senaste rapporterna går till
        plottet som när de förs vidare en och en, om båten vet vem som sände."""
        s = next((s for s in self.picture.areas if s.area.n == item.n), None)
        if s is None or world.time - s.area.t >= FADE_S[-1]:
            return None
        from .theatre import _compass
        ox, oy, words = self._origin(world, boat, a)
        r = s.area
        text = (f"FRÅN HUVUDSTABEN. LÄGESBILD. {COUNT.get(r.boats, r.boats)} BÅTAR HAR RAPPORTERAT {_words(r.what).upper()} I SAMMA OMRÅDE, "
                f"SENAST KL {self._clock(r.t)}. OMRÅDET LIGGER CIRKA {round(distance(ox, oy, r.x, r.y))} SJÖMIL "
                f"{_compass(bearing_to(ox, oy, r.x, r.y))} {words}. RADIEN ÄR {round(r.radius)} SJÖMIL.")
        latest = {o.boat_id: o for o in s.reports if o.boat_id in a.boats_told}         # ett läge per båt, den senaste sist
        marks = [self._report_mark(o) for o in sorted(latest.values(), key=lambda o: -o.t)][:2]
        m = RadioMessage(text, area=r)
        if marks:
            m = replace(m, waypoint=marks[0][0], motion=marks[0][1])
        if len(marks) > 1:
            m = replace(m, also=marks[1])
        return m

    @staticmethod
    def _report_mark(r: FriendReport) -> tuple[tuple, tuple[float, float] | None]:
        """Rapportens läge till plottet, som i telegrammet om den (`_friend_report_message`)."""
        moving = r.course is not None and round(r.speed or 0) >= 1
        return ((f"{r.what.lower()} ({boat_name(r.boat_id)})", r.x, r.y, r.sigma, r.t),
                (float(int(round(r.course / 10.0) * 10) % 360), float(round(r.speed))) if moving else None)
