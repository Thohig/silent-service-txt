"""Lägesbilden (RA3, `docs/uppdrag/rapporterna.md`, sanning): flera båtars rapporter om samma område blir en sammanfattning till alla.

`campaign.WorldTheatre` ärver delen. Bara i haven med en epok. Staben vet bara det som sänts: konvojen och de
kontakter som kan vara fiendens (`WorldTheatre._relayed_contact`, med rapportens eget fel). Är de fel blir bilden också fel.

- **Ett område** (`Seen`) blir till när minst två båtar inom `TOGETHER_S` rapporterat något inom `NEAR_NM` från varandra. Medbåtarna
  räknas: en ensam kapten får också en bild. En rapport till från samma område flyttar det.
- **Telegrammet** (`PictureNews`) kommer vid nästa sambandstillfälle till alla båtar i havet, också dem som går in senare, och ersätter
  de enskilda rapporterna ur området. Samma område sägs igen bara när något är nytt (en båt till, ett slag som inte sagts där på fyra
  timmar), eller efter `AGAIN_S` när minst två båtar rapporterat därifrån sedan sist. Däremellan förs rapporterna vidare som förut till den
  som hört bilden; för den som inte läst den än räknas de in i den (`_refresh`), så att staben inte säger samma sak två gånger.
- **En följd per rapport** (`foljder.py`): en rapport som blev en bild förs inte också vidare för sig, inte heller om det var en annan kontakt
  i den. Vidarebefordran i sig räknas inte som en följd (varje rapport förs vidare). En konvoj går före: då prövas bara den.
- **Kortet**: `lagesomrade.py`. Området bleknar och är borta efter fyra timmar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from . import foljder
from .geo import bearing_to, distance
from .lagesomrade import FADE_S, SituationArea, newest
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
RADIUS_NM = (2.0, 15.0)         # områdets storlek på kortet
NAMED = {"ubåt": "en ubåt", "patrullbåt": "en patrullbåt"}      # en ensam "UBÅT" kunde vara vilken båt som helst
COUNT = {2: "TVÅ", 3: "TRE", 4: "FYRA", 5: "FEM", 6: "SEX", 7: "SJU", 8: "ÅTTA"}


@dataclass
class Seen:
    """Ett område så som det senast sades. `version` ökar när det ska sägas igen. `said`: slagen som sagts → när de senast rapporterades."""
    area: SituationArea
    version: int
    told_t: int                                         # när versionen skrevs
    reports: list[Any] = field(default_factory=list)    # rapporterna i det (`FriendReport`), den nyaste sist
    said: dict[str, int] = field(default_factory=dict)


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
        det främsta. Svaret: innehållet i rapporterna som blev ett område, och därför inte förs vidare för sig."""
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
            if foljder.taken(world, bid, sent.number) is None:      # annars räknas den i nästa bild, men har redan fått sin följd
                for r in seen[:1] if cv is not None else seen:
                    if self._picture_add(world, r):
                        foljder.note(world, bid, sent.number, FOLLOW_UP)
                        out += seen
                        break
            p.reports += seen
        return out

    def _picture_add(self, world: World, r: FriendReport) -> bool:
        p, latest = self.picture, {}
        near = min(NEAR_NM, self.adef.apart_nm)     # i de små haven är hela havet annars ett område
        for old in p.reports:                       # den senaste från var båt
            if old.boat_id != r.boat_id and (at := _together(r, old, near)) is not None:
                latest[old.boat_id] = (old, at)
        if not latest:
            return False
        points = [(r.x, r.y, r.sigma), *((*at, old.sigma) for old, at in latest.values())]
        x, y = (sum(q[i] for q in points) / len(points) for i in (0, 1))
        radius = min(RADIUS_NM[1], max(RADIUS_NM[0], *(distance(x, y, px, py) + s for px, py, s in points)))
        old = min((s for s in p.areas if distance(s.area.x, s.area.y, x, y) <= near),
                  key=lambda s: distance(s.area.x, s.area.y, x, y), default=None)
        said = {} if old is None else {w: t for w, t in old.said.items() if world.time - t < TOGETHER_S}
        kinds: dict[str, int] = {}
        for o in (r, *(o for o, _ in latest.values())):
            w = NAMED.get(o.what.lower(), o.what.lower())
            kinds[w] = max(o.t, kinds.get(w, 0))
        if old is not None and len(points) <= old.area.boats and set(kinds) <= set(said) and \
                (world.time - old.told_t < AGAIN_S or not any(o.t > old.told_t for o, _ in latest.values())):
            old.said = {w: max(t, kinds.get(w, 0)) for w, t in said.items()}
            self._refresh(old, r)
            return False
        if old is None:
            p.n += 1
            old = Seen(SituationArea(p.n, 0.0, 0.0, 0.0, (), 0, 0), 0, 0)
            p.areas.append(old)
        old.said = {w: max(said.get(w, 0), kinds.get(w, 0)) for w in sorted({*said, *kinds})}
        old.area = SituationArea(old.area.n, x, y, radius, tuple(old.said), len(points), r.t)
        old.version, old.told_t = old.version + 1, world.time
        old.reports = [*sorted((o for o, _ in latest.values()), key=lambda o: o.t), r]
        return True

    @staticmethod
    def _refresh(s: Seen, r: FriendReport) -> None:
        """Inget nytt, men en färskare rapport ur området: den som inte läst bilden än får den i den, med rätt klockslag."""
        if distance(s.area.x, s.area.y, r.x, r.y) <= s.area.radius:
            s.reports = [*(o for o in s.reports if o.boat_id != r.boat_id or o.t == r.t), r]
            s.area = replace(s.area, t=r.t)

    def _picture_has(self, boat: OwnShip, a: Assignment, item: FriendReport) -> bool:
        """Står rapporten i en lägesbild som båten inte läst än? Då sägs den där (utom från båten vi har ett gemensamt uppdrag med)."""
        return not self.mates(boat.id, item.boat_id) and any(
            item in s.reports and PictureNews(s.area.n) in a.queue for s in self.picture.areas)

    def _picture_tell(self, world: World, boat: OwnShip, a: Assignment) -> None:
        """Områdena som båten inte hört om läggs i kön, i stället för rapporterna de bygger på (utom den från båten vi har ett
        gemensamt uppdrag med)."""
        if world.epoch is None or is_staff(world, boat.id):
            return
        from .campaign import FriendReport
        told = self.picture.told.setdefault(boat.id, {})
        now = {area.n for area in newest(s.area for s in self.picture.areas)}
        for i in [i for i in a.queue if isinstance(i, PictureNews) and i.n not in now]:     # oläst, och tre nyare har kommit
            a.queue.remove(i)
            told.pop(str(i.n), None)
        for s in sorted((s for s in self.picture.areas if s.area.n in now), key=lambda s: s.area.t):
            if told.get(str(s.area.n)) == s.version:
                continue
            told[str(s.area.n)] = s.version
            a.queue = [i for i in a.queue if i != PictureNews(s.area.n)
                       and not (isinstance(i, FriendReport) and i in s.reports and not self.mates(boat.id, i.boat_id))]
            a.queue.append(PictureNews(s.area.n))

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
        marks = [self._report_mark(o) for o in reversed(s.reports) if o.boat_id in a.boats_told][:2]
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
