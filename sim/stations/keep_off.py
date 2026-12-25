"""Avståndet till eskorten medan kaptenen är utloggad (kaptenens beslut 2026-12-25).

I ett anfall är det kaptenen som skjuter. Är han utloggad har det ingen mening att gå in mot målet: starpom håller då cirka fem sjömil till
örlogsfartygen, så som plottet känner dem och staben gav styrkans läge, och håller sig annars så nära vägen till målet det går. Uppdraget ges aldrig upp, och båten vänder inte
hem. Är vägen fri går han den som förut. En fara (jakten, torpeden) har egna råd och går före. I hytten gäller inget av detta: där svarar
kaptenen i telefonen. Bara kunskap och egna instrument."""
from __future__ import annotations

import math

from ..advice import Level
from ..fmt import fmt_course
from ..geo import angle_diff, distance
from ..reports import Quality
from .navigation import AttackApproach, SetCourse, SteerTo

KEEP_NM = 5.0               # så långt från eskorten
SCREEN_NM = 2.0             # eskorten går så långt ut från styrkans mitt: läget i ordern, innan sonar hört någon
SLACK_NM = 0.5              # kursen vi har duger om den inte för oss närmare än så innanför
AHEAD_MIN = range(6, 91, 6)         # så långt fram räknas avstånden: styrkan är fortare än vi, och framför den hinner vi inte undan i sista stund
ROOM_MIN = 30               # så länge ska vi kunna gå kursen innan havet tar slut
LEG_MIN = 20                # lyssningen akterut och plottets ben är korta: så långt fram räknas de
LEG_S = 600                 # … och så länge får de löpa sedan han sagt ja
LEGS = ("sonar.suggest.clear_baffles", "sonar.suggest.astern_lost", "plot.suggest")
MARCH_KN = 5.0              # kurserna räknas minst med den farten: lyssningens 4 knop är tillfällig
FLIP_DEG = 90               # tvärt om: inte igen …
FLIP_S = 1200               # … inom så här lång tid, om kursen vi har håller avståndet …
FLIP_MIN = 30               # … så här långt fram
STEP_DEG = 15               # kurserna han väljer bland
NUDGE_DEG = 10              # en ny kurs undan: inte för mindre än så
TURN_DEG = 30               # tillbaka mot målet: först när det är värt en gir …
TURN_S = 300                # … och inte oftare än så
GAIN_NM = 0.5               # innanför avståndet: hans egen kurs byts inom den tiden bara om en annan håller oss så mycket längre bort


class KeepOffMixin:
    """Del av `FirstOfficer`. Klassens värden gäller också båtar ur äldre sparfiler."""
    _kept_off: tuple[int, int] | None = None        # (när, kursen) han senast lade för avståndets skull
    _off_turn_t: int = -10**9                       # när han senast girade för det, också sedan vägen blivit fri

    def _keeps_off(self) -> bool:
        return self.in_command and self.logged_out and "anfall" in self.game.knowledge.order_tasks and not self.game.recalled()

    def _escorts(self) -> list[tuple[float, float, float, float, float]]:
        """Örlogsfartygen i plottet: läget nu, farten och hur långt ut från det de kan vara (x, y, vx, vy, nm). Ett utan lösning men med ett känt
        avstånd räknas som stilla. Styrkan i ordern går under eskort: stabens läge räknas medan det duger, för på djupet hör sonar jagarna
        först på ett par sjömil, och då är det för sent."""
        from .steps import PLACE_SIGMA_NM, SEEN_S
        off, out = self._officer(), []
        ex, ey = self.game.own_position_estimate()
        for tr in off._warships():
            if self.now - max(tr.first_t, tr.observations[-1].t if tr.observations else 0) > SEEN_S:
                continue
            if tr.solution is not None and tr.solution.quality >= Quality.OSAKER:
                out.append((*off._at(tr), tr.solution.state[2], tr.solution.state[3], 0.0))
            elif (r := off._range_known(tr)) is not None and tr.last_bearing is not None:
                b = math.radians(tr.last_bearing)
                out.append((ex + r * math.sin(b), ey + r * math.cos(b), 0.0, 0.0, 0.0))
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        if wp is not None and wp.motion is not None and wp.sigma(self.now) <= PLACE_SIGMA_NM:
            c = math.radians(wp.motion[0])
            out.append((*wp.at(self.now), wp.motion[1] * math.sin(c), wp.motion[1] * math.cos(c), SCREEN_NM))
        return out

    def _nearest_ahead(self, course: float, kn: float, ships, until: int = AHEAD_MIN[-1]) -> float:
        """Så nära eskorten kommer vi den närmaste tiden (`AHEAD_MIN`, högst `until` minuter) i den här kursen."""
        ex, ey = self.game.own_position_estimate()
        b = math.radians(course)
        return min(distance(ex + kn * math.sin(b) * h, ey + kn * math.cos(b) * h, x + vx * h, y + vy * h) - out
                   for x, y, vx, vy, out in ships for h in (m / 60.0 for m in AHEAD_MIN if m <= until))

    def _way_in(self) -> float:
        """Kursen till målet i ordern, annars den vi går."""
        nav, k = self._nav(), self.game.knowledge
        c = nav.course_to(k.task_place) if k.task_place in k.waypoints else None
        return float(c) if c is not None else self.own.state.ordered_course

    def _march(self) -> float:
        return max(kn, MARCH_KN) if (kn := self.own.state.ordered_speed) >= 1 else 1.0

    def _on_a_leg(self, ships) -> bool:
        """Lyssnar vi akterut eller mäter plottet, på ett råd han nyss sagt ja till, och hinner det klart innan vi är för nära?"""
        st = self.own.state
        return any(f.axis == "course" and f.mark.partition(":")[0] in LEGS and self.now - f.t < LEG_S and f.new == st.ordered_course
                   for f in self.game.followed) and self._nearest_ahead(st.ordered_course, max(st.ordered_speed, 1.0), ships, LEG_MIN) >= KEEP_NM

    def _keep_off(self) -> bool:
        """Var `STEP_S`: håll avståndet. Sant medan vägen till målet är stängd av eskorten; då väntar direktivets kurs."""
        nav, sys, st = self._nav(), self.own.sys, self.own.state
        if not self._keeps_off() or nav is None or nav.vak is not None or nav.ice_first() or sys.on_bottom or sys.settle or self.own.surfaced:
            return False
        ships = self._escorts()
        if not ships:
            self._kept_off = None
            return False
        want, kn = self._way_in(), self._march()
        shut = self._nearest_ahead(want, kn, ships) < KEEP_NM
        now_ok = self._nearest_ahead(st.ordered_course, kn, ships) >= KEEP_NM - SLACK_NM
        if now_ok and self._kept_off is None and not shut:
            return False                    # kursen vi har och vägen in går fria: uppdragets egna råd styr
        if self._on_a_leg(ships):
            return True                     # lyssningen eller benet löper klart, också för uppdragets kurs
        fresh = self.now - self._off_turn_t < TURN_S        # han girade nyss själv
        if now_ok and fresh:
            return shut
        speed = None if now_ok else self._away_speed()
        course = self._free_course(want, speed or kn, ships)
        if course is None:
            return shut
        turn = abs(angle_diff(course, st.ordered_course))
        if turn > FLIP_DEG and self.now - self._off_turn_t < FLIP_S and \
                self._nearest_ahead(st.ordered_course, kn, ships, FLIP_MIN) >= KEEP_NM - SLACK_NM:
            return shut                     # inte fram och tillbaka för varje ny lösning i plottet
        if fresh and self._nearest_ahead(course, speed or kn, ships) - self._nearest_ahead(st.ordered_course, speed or kn, ships) < GAIN_NM:
            turn = 0.0                      # ingen tydlig vinst: varje ny lösning i plottet bytte annars kursen
        parts = [f"kurs {fmt_course(course)}"] if turn > (TURN_DEG if now_ok else NUDGE_DEG) else []
        if speed is not None:
            parts.append(f"fart {speed}")
        if parts:
            if not any(p.get("kind") == "kept_off" for p in self.pending):
                self._leave_note({"kind": "kept_off", "nm": KEEP_NM, "clock": self.game.clock_str()[:5]})
            self._directs(", ".join(parts), Level.ESCAPE, TURN_S // 5)
            self._kept_off = (self.now, course) if shut else None
            self._off_turn_t = self.now
        return shut

    def _free_course(self, want: float, kn: float, ships) -> int | None:
        """Kursen närmast `want` som håller avståndet, med vatten och hav framför; finns ingen, den som för oss längst från eskorten."""
        nav = self._nav()
        free = [c for c in ((round(want) + d) % 360 for d in range(0, 360, STEP_DEG))
                if self._clear(c) and nav._room_h(c, kn)[0] * 60 >= ROOM_MIN]
        if not free:
            return None
        far = {c: self._nearest_ahead(c, kn, ships) for c in free}
        ok = [c for c in free if far[c] >= KEEP_NM]
        # lika nära vägen åt båda hållen: den kurs som är närmast den vi har
        near = lambda c: (abs(angle_diff(c, want)), abs(angle_diff(c, self.own.state.ordered_course)))      # noqa: E731
        return min(ok, key=near) if ok else max(free, key=lambda c: far[c])

    def _against_escort(self, report, parts) -> dict | None:
        """För rådet oss in mot eskorten medan kaptenen är utloggad? Råden som räddar båten, och vägen in från havets kant, är aldrig det."""
        a = self.game.suggestion_advice
        if not self._keeps_off() or a is None or a["level"] < Level.MISSION or report.type == "nav.suggest.area" or not (ships := self._escorts()):
            return None
        st, nav = self.own.state, self._nav()
        kn, until = self._march(), LEG_MIN if report.type in LEGS else AHEAD_MIN[-1]
        for o in parts:
            if isinstance(o, AttackApproach):
                return {"why": "escort", "nm": KEEP_NM}
            c = o.course if isinstance(o, SetCourse) else nav.course_to(o.name) if isinstance(o, SteerTo) and nav is not None else None
            if c is not None and self._nearest_ahead(c, kn, ships, until) < min(KEEP_NM, self._nearest_ahead(st.ordered_course, kn, ships, until)):
                return {"why": "escort", "nm": KEEP_NM, "course": True}
        return None
