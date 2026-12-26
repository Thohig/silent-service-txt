"""Uppdragets pågående steg: vad det behöver av djupet, kursen och farten just nu. Kunskap.

Kaptenens beslut: bevara båten är prio 1, därefter uppdraget. Rådens ordning (`sim/advice.py`) lät ett råd om att veta mer
ta båten från uppdraget så snart det sista uppdragsrådet var tio minuter gammalt: i en patrull sade starpom ja till titten mot
fraktfartyget och samma minut till djup 120, under skiktet. Därför säger vakthavande här vilket steg som pågår, som ett
`Concern` med ett `Step`: det som steget behöver rörs inte av råden på en lägre nivå, så länge steget pågår. Faran går före.

Platsen i ordern hålls tills uppgiften där är gjord (`task_waits`): ingen kurs mer än 60 grader från vägen dit, vart vi än är på
väg just nu, tills vi är framme (`ARRIVED_NM`), och inga sökben. Förut gällde vägen bara när vi gick den: ett enda ben bröt den, och
skyddet var borta. Har kaptenen själv styrt åt ett annat håll pågår inget. Ett mål som går hålls så länge stabens läge duger
(`PLACE_SIGMA_NM`). Masterna behövs när vi är nära nog för titten eller har något att sända. Ett råd som bara är försiktigt, för ett
fartyg långt borta som inte har oss, är ingen fara här (`Station.precaution`): skiktet, botten och smygmotorn väntar då.
"""
from __future__ import annotations

import math
from dataclasses import replace

from ..advice import MOVED_NM, WAY_OFF_DEG, Concern, Level, Step
from ..duellen import DUELS
from ..forsta import FIRST
from ..geo import angle_diff, bearing_to, distance
from ..knowledge import hunter_class
from ..ownship import PERISCOPE_DEPTH
from ..reports import Quality
from .base import NOTED_S

WAY_KN = 5.0                    # så fort går vi minst på väg till uppgiften
CLOSE_BY_NM = 2.0               # vid ankarplatsen eller fyrarna: då får farten vara lägre
ARRIVED_NM = {"foto": 1.0, "fyrar": 1.0}        # så nära platsen spelar kursen ingen roll …
POST_ARRIVED_NM = 2.5           # … posten och de andra: innanför stabens 3,5
PLACE_SIGMA_NM = 6.0            # ett mål som går, osäkrare än så (nära två timmar efter telegrammet): ingen plats att hålla
SEEN_S = 1200                   # ett örlogsfartyg som ingen hört eller sett på så länge är inte längre nära: varken avståndet eller att det är okänt gäller
RADAR_NEAR_S = 1800             # en mycket stark fartygsradar är ett örlogsfartyg inom fyra sjömil: så länge efter att vi dök för den räknas det som nära …
RADAR_NEAR_MAX_S = 3600         # … dubbelt så länge när det hänt igen, annars gick vi upp mot samma fartyg varje halvtimme …
RADAR_AGAIN_S = 10800           # … inom så här lång tid
WARSHIPS = ("patrullbåt", "eskort")     # utöver det som kan jaga oss (`hunter_class`)
SAME_NM = 8.0                   # en kontakt längre från stabens läge är inte den ordern gäller
FREIGHT_UP_NM = 5.0             # fraktfartyget så nära: masterna behövs nu eller strax (`freighter.LOOK_NM`)
FREIGHT_STAY_NM = 2.0           # … och uppe redan: plottets läge hoppar ett par sjömil när det byter beteckning, och båten pendlade
PHOTO_SOON_H = 1 / 6             # tio minuter från bilderna går båten inte ned för rapportens skull
PLACED = frozenset({"foto", "linjen", "följ", "bevakning", "fyrar", "råken", "inspelning", "avledning", "rapport", "anfall"}) | DUELS
LISTEN = ("off.suggest.duel", "sonar.suggest.clear_baffles",)               # duellens egna sökben, och att lyssna akterut i tre minuter: sonar tar oss tillbaka till kursen
HEARS = ("linjen", "följ", "bevakning", "rapport", "anfall")     # här är plottets ben om ett örlogsfartyg själva uppdraget


class StepMixin:
    """Del av `OfficerStation`."""
    _radar_at: tuple[int, float, float] | None = None       # senast en fartygsradar var mycket stark, och var vi var (klassens värden: äldre sparfiler)
    _radar_heard_t: int = -10**9
    _kept: tuple[tuple[int, str, float, float], ...] = ()   # (tid, beteckning, plats) ur den senaste lösningen som duger (`_keep_near`)
    _radar_times: tuple[int, ...] = ()                      # tillfällena

    def concerns(self) -> list[Concern]:
        step = self.step_now()
        return super().concerns() + ([Concern(Level.MISSION, "step", self.game.knowledge.order_tasks_t, step=step)] if step is not None else [])

    def step_now(self) -> Step | None:
        """Steget som pågår, eller None: inget uppdrag, de har oss, eller så är vi inte igång med det."""
        k = self.game.knowledge
        if k.hunted(self.now) or k.torpedo_alarm(self.now) or (step := self.mission_step()) is None:
            return None
        if step.up and step.name != "rapporten" and self.threat_close():
            return replace(step, up=False)          # ett örlogsfartyg nära: masterna väntar, och rådet ned får komma
        return step

    def mission_step(self) -> Step | None:
        k = self.game.knowledge
        if self.own.surfaced or not k.order_tasks & (PLACED | {"frakt"}) or FIRST in k.order_tasks or self.game.recalled():
            return None
        return self._report_step() or (self._freight_step() if "frakt" in k.order_tasks else self._place_step())

    def task_waits(self) -> tuple[float, float] | None:
        """Platsen i ordern nu, medan uppgiften där är ogjord och vi vet nog om var den är. Så länge är sökben ingen idé: vi vet vart vi ska."""
        k = self.game.knowledge
        t, wp = k.order_tasks, k.waypoints.get(k.task_place)
        if FIRST in t or self.game.recalled():
            return None
        if "frakt" in t:
            place = None if self._photographed() else self._freighter_place()
            return place[1:3] if place is not None else None
        if wp is None or not t & PLACED or "foto" in t and self._task_photo_done() or "fyrar" in t and self._steps_nav().lights_done():
            return None
        if wp.motion is not None and (wp.sigma(self.now) > PLACE_SIGMA_NM or self._force_reported()):
            return None
        return wp.at(self.now)

    def task_left(self) -> bool:
        """Är något av uppgiften ogjort: platsen, eller rapporten staben väntar på?"""
        radio = self._radio()
        return self.task_waits() is not None or radio is not None and (
            radio._task_target() is not None or "fyrar" in self.game.knowledge.order_tasks and not radio._lights_sent())

    def _force_reported(self) -> bool:
        """Spaningen: har staben fått kursen och farten på styrkan?"""
        from .radio.sending import NOT_THE_FORCE
        t, radio = self.game.knowledge.order_tasks, self._radio()
        return "rapport" in t and not t & (NOT_THE_FORCE | {"anfall"}) and radio is not None and not radio.scouting()

    def photo_waits(self, tr) -> bool:
        """Är kontakten ett av fartygen till ankars som ska fotograferas? De ligger still: bilden behövs, inte ett ben till."""
        return "foto" in self.game.knowledge.order_tasks and "ankar" in tr.classification and self.task_waits() is not None

    def _steps_nav(self):
        from .navigation import NavigationStation
        return self.game.station(NavigationStation)

    def _serves(self, *designations: str | None) -> tuple[str, ...]:
        """Råden som hjälper steget: plottets ben och sonars gir om fartyget det gäller."""
        return tuple(f"{t}:{d}" for d in designations if d is not None for t in ("plot.suggest", "sonar.suggest.astern_lost"))

    def _elsewhere(self, x: float, y: float, meet: float | None = None) -> bool:
        """Har kaptenen själv, sedan ordern kom, styrt åt ett annat håll än platsen (`meet`: och än mötet med ett mål som går)? Då är vägen
        dit hans sak."""
        own = self._steps_nav().captains_course
        return own is not None and own[0] >= self.game.knowledge.order_tasks_t and \
            all(abs(angle_diff(c, self.own.state.ordered_course)) > WAY_OFF_DEG for c in (bearing_to(own[1], own[2], x, y), meet) if c is not None)

    def _report_step(self) -> Step | None:
        """Rapporten staben väntar på går att sända nu: vi är uppe, eller på väg upp, för den."""
        k, radio = self.game.knowledge, self._radio()
        if self.own.state.ordered_depth > 30.0 or radio is None or k.air_close_now():
            return None
        if radio.tx_done_t is not None:
            return Step("rapporten", up=True)       # vi sänder: antennen ska vara uppe tills den är ute
        if "fyrar" in k.order_tasks:
            nav = self._steps_nav()
            return Step("fyrarna", up=True) if nav.lights_done() and not radio._lights_sent() else None
        if (best := radio._task_target()) is None or radio._too_near_to_report():
            return None
        return Step("rapporten", up=True, serves=self._serves(best[0]))

    def masts_for_task(self) -> bool:
        """Behöver uppgiften masterna för något annat än rapporten: titten, bilden eller fyrarna? Då går starpom inte ned för att ingen svarat om
        sändningen (`report_ascent.py`)."""
        t = self.game.knowledge.order_tasks
        if not t & (PLACED | {"frakt"}) or FIRST in t or self.game.recalled():
            return False
        if "frakt" in t:                        # samma villkor som rådet om att gå upp (`_freighter_watch`), annars pendlar båten
            return (step := self._freight_step()) is not None and step.up and not self._freight_ship_near()
        if "foto" in t:
            return self._photo_soon()
        step = self._place_step()
        return step is not None and step.up and not self.threat_close()

    def _photo_soon(self) -> bool:
        """Är bilden nära: föreslår vakthavande vägen upp för den nu, eller inom tio minuter som vi går (`_photo_task_watch`)?"""
        from .officer import PHOTO_SAFE_NM, PHOTO_TASK_NM
        from .radio.common import RADIO_SAFE_NM
        if (at := self.task_waits()) is None:
            return False
        ex, ey, k, st = *self.game.own_position_estimate(), self.game.knowledge, self.own.state
        r = distance(ex, ey, *at)
        nears = abs(angle_diff(bearing_to(ex, ey, *at), st.ordered_course)) <= WAY_OFF_DEG
        return r <= PHOTO_TASK_NM + k.waypoints[k.task_place].sigma(self.now) + (st.ordered_speed * PHOTO_SOON_H if nears else 0.0) and \
            self.warship_close(PHOTO_SAFE_NM if r <= PHOTO_TASK_NM else RADIO_SAFE_NM) is None

    def _freight_step(self) -> Step | None:
        if self._photographed() or (place := self._freighter_place()) is None:
            return None
        d, x, y, *_ = place
        k = self.game.knowledge
        ex, ey = self.game.own_position_estimate()
        r, wp = distance(ex, ey, x, y), k.waypoints.get(k.task_place)
        met = self._freight_way(place, again=True)
        b = float(met[0]) if met is not None else bearing_to(ex, ey, x, y)
        near = FREIGHT_UP_NM + (FREIGHT_STAY_NM if self.own.state.ordered_depth <= PERISCOPE_DEPTH else 0.0)
        up, going = r <= near and not self._too_thick(r), r > ARRIVED_NM["foto"] and not self._elsewhere(x, y)
        ships = (d,) if d is not None else [t.designation for t in k.tracks.values() if t.threat and wp is not None and self._near_place(t, wp)]
        return Step("fraktfartyget", up=up, way=b if going else None, speed=WAY_KN if going and self.own.state.ordered_speed >= 1 else 0.0,
                    serves=self._serves(*ships) + (() if up else LISTEN), goals=self._goals()) if up or going else None

    def _goals(self) -> tuple[str, ...]:
        return (str(self.game.knowledge.task_place).strip().lower(),)

    def _place_step(self) -> Step | None:
        """Vägen till platsen i ordern, och det som görs där."""
        from .radio.common import POST_NEAR_NM
        k, nav, at = self.game.knowledge, self._steps_nav(), self.task_waits()
        if at is None:
            return None
        t, wp, st = k.order_tasks, k.waypoints[k.task_place], self.own.state
        ex, ey = self.game.own_position_estimate()
        r, b = distance(ex, ey, *at), bearing_to(ex, ey, *at)
        ships = [c.designation for c in k.tracks.values() if c.threat and self._near_place(c, wp)] if t & set(HEARS) else \
            [c.designation for c in k.tracks.values() if "ubåt" in c.classification] if t & DUELS else []
        serves = self._serves(*ships) + LISTEN + ("first.step",)        # genomgångens råd (`first_mission.py`) är uppdraget: "sök råk" är vägen dit
        if nav.goal in ("wait", "lead", "circle") and t & {"inspelning", "råken"}:
            return Step("väntläget" if "inspelning" in t else "råken", stay=True, serves=serves)
        up = "foto" in t and r <= FREIGHT_UP_NM or "fyrar" in t and r <= POST_NEAR_NM
        afloat = "bevakning" in t and r <= POST_NEAR_NM
        way, meet = None, nav.course_to(k.task_place) if wp.motion is not None else None      # navigatörens egen kurs till mötet
        if nav.steer is None and not self._elsewhere(*at, meet) and \
                r > next((nm for kind, nm in ARRIVED_NM.items() if kind in t), POST_ARRIVED_NM):
            way = float(meet) if meet is not None else b
        if not (up or afloat or way is not None):
            return None
        name = "fotograferingen" if up and "foto" in t else "fyrarna" if up else "posten" if afloat else "vägen till uppgiften"
        return Step(name, up=up, way=way, speed=min(WAY_KN, st.ordered_speed) if way is not None and r > CLOSE_BY_NM and not st.ordered_astern else 0.0,
                    afloat=afloat, serves=serves, goals=self._goals())

    def _near_place(self, tr, wp) -> bool:
        """Kan kontakten vara den ordern gäller: nära stabens läge enligt plottet, eller åt det hållet när plottet inte vet var den är?"""
        sol, at = tr.solution, wp.at(self.now)
        if sol is not None and sol.quality >= Quality.OSAKER:
            return distance(sol.x, sol.y, *at) <= SAME_NM + wp.sigma(self.now)
        ex, ey = self.game.own_position_estimate()
        return distance(ex, ey, *at) <= SAME_NM or tr.last_bearing is not None and \
            abs(angle_diff(bearing_to(ex, ey, *at), tr.last_bearing)) <= WAY_OFF_DEG

    def _task_photo_done(self) -> bool:
        k = self.game.knowledge
        return k.photo_t is not None and k.photo_t >= k.order_tasks_t and k.best_photo is not None and k.best_photo >= Quality.OSAKER

    def threat_close(self, deep: bool = False) -> bool:
        """Är ett örlogsfartyg eller ett okänt fartyg, som ordern inte säger att vi ska söka upp, så nära att det är en fara i sig? deep: för den
        som håller sig på djupet (`warship_close`)."""
        from .radio.common import RADIO_SAFE_NM
        radio = self._radio()
        return radio is not None and radio.warship_near() or self.warship_close(RADIO_SAFE_NM, deep) is not None

    def warship_close(self, within: float, deep: bool = False) -> str | None:
        """Närmaste kända örlogsfartyg inom `within`, också patrullbåten: ur plottets lösning, annars ur det senaste avståndet i periskopet,
        radarn eller ekot. Vet ingen avståndet räknas det som nära, utom det ordern säger att vi ska söka upp. Inte de till ankars.
        Har sonar tappat det är det kvar en stund (`SEEN_S`), och har ingen hört eller sett det sedan dess räknas det inte. Tomt: vi vet
        det bara av radarn (`radar_near`), som på djupet (deep) inte räknas längre än de andra tecknen."""
        from .radio.common import SCOUT_NEAR_S
        k, near = self.game.knowledge, []
        wp = k.waypoints.get(k.task_place)
        for t in self._warships():
            heard = max(t.first_t, t.observations[-1].t if t.observations else 0)
            solved = t.held and t.solution is not None and t.solution.quality >= Quality.OSAKER
            if self.now - heard > SEEN_S and not solved:
                continue
            r = self._range_known(t)
            if r is not None and not solved:        # plottet började om: den nya gissningen (0,8 sjömil blev 7) gör henne inte längre bort
                r = min([r, *(distance(*self.game.own_position_estimate(), x, y) for at, d, x, y in self._kept if d == t.designation
                              and self.now - at < SCOUT_NEAR_S)])
            if r is None and (wp is None or not k.order_tasks & set(HEARS) or not self._near_place(t, wp)):
                r = 0.0
            if r is not None and r < within:
                near.append((r, t.designation))
        if near:
            return min(near)[1]
        return "" if self.radar_near(SEEN_S if deep else RADAR_NEAR_MAX_S) else None

    def _warships(self) -> list:
        k, radio = self.game.knowledge, self._radio()
        return [t for t in k.tracks.values() if not (t.benign or t.friendly or t.sunk or "ankar" in t.classification)
                and (hunter_class(t.classification) or "ubåt" in t.classification or any(w in t.classification for w in WARSHIPS))
                and not (radio is not None and radio._sought(t))]

    def _keep_near(self) -> None:
        """Var örlogsfartygen var när plottet senast hade en lösning som duger (som radions `_keep_ranges`)."""
        from .radio.common import SCOUT_NEAR_S
        new = [(self.now, t.designation, *self._at(t)) for t in self._warships()
               if t.held and t.solution is not None and t.solution.quality >= Quality.OSAKER]
        names = {d for _, d, *_ in new}
        self._kept = (*(x for x in self._kept if self.now - x[0] < SCOUT_NEAR_S and x[1] not in names), *new)

    def _at(self, tr) -> tuple[float, float]:
        h = (self.now - tr.solution.t) / 3600.0
        return tr.solution.x + tr.solution.state[2] * h, tr.solution.y + tr.solution.state[3] * h

    def _note_radar(self, near: bool) -> None:
        """Radarvarnarens svep på periskopdjup: var en fartygsradar mycket stark, eller är den svagare nu?"""
        if near:
            again = self.now - self._radar_heard_t > NOTED_S        # ett nytt tillfälle
            self._radar_times = (*(t for t in self._radar_times if self.now - t < RADAR_AGAIN_S), *((self.now,) if again else ()))
            self._radar_heard_t = self.now
        self._radar_at = (self.now, *self.game.own_position_estimate()) if near else None

    def radar_near(self, most: int = RADAR_NEAR_MAX_S) -> bool:
        """Var en fartygsradar mycket stark när vi senast var uppe, för inte så länge sedan och inte långt härifrån? Då är ett örlogsfartyg nära,
        fast varken plottet eller periskopet vet var."""
        if self._radar_at is None:
            return False
        t, x, y = self._radar_at
        hold = RADAR_NEAR_S if len(self._radar_times) < 2 else RADAR_NEAR_MAX_S
        return self.now - t <= min(hold, most) and distance(*self.game.own_position_estimate(), x, y) < MOVED_NM

    def _range_known(self, tr) -> float | None:
        """Avståndet till kontakten nu: en lösning som duger, annars det senast mätta, annars den dåliga lösningen. Har sonar tappat den kan
        den ha girat: då det närmaste av där den var och där den skulle vara nu."""
        from .radio.common import POOR_NEAR_F
        sol, r = tr.solution, self._predicted_range(tr)
        if sol is not None and not tr.held:
            here, lost = self.game.own_position_estimate(), tr.observations[-1].t if tr.observations else sol.t
            r = min(distance(*here, sol.x + sol.state[2] * h, sol.y + sol.state[3] * h) for h in ((t - sol.t) / 3600.0 for t in (lost, self.now)))
        if r is not None and sol.quality < Quality.GOD:
            r -= min(sol.range_sigma, POOR_NEAR_F * r)      # kanske närmare (`sending._at_least`)
        if r is not None and sol.quality >= Quality.OSAKER:
            return r
        o = next((o for o in reversed(tr.observations) if o.range_nm is not None), None)
        if o is not None and self.now - o.t <= SEEN_S:
            a = math.radians(o.bearing)
            return distance(*self.game.own_position_estimate(), o.own_x + o.range_nm * math.sin(a), o.own_y + o.range_nm * math.cos(a))
        return r
