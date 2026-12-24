"""Vägen till målet från hytten: `tid till målet` (`cabin.py`) och `direktiv posten` (`directives.py`).

Har kaptenen valt att låta tiden gå till målet är det också dit starpom går: råd som bara vill veta mer (sökbenet,
plottets ben, sonars lyssning bakåt) får nej (`DirectiveMixin._steers_against`), och efter en gir för något viktigare
lägger han tillbaka kursen (`_goal_order`). Valet står kvar under tiden, högst `GIVE_UP_S`.

Går målet i kurs och fart (stabens läge, eller plottets lösning för fraktfartyget) räknas mötet: kursen med förhåll och
tiden dit. Kan vi inte mötas i den fart vi har säger starpom det genast. Allt ur kunskapen och egna instrument.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..fmt import fmt_course
from ..geo import angle_diff, bearing_to, distance
from .freighter import meeting, passing
from .navigation.tasks import Fairway, Lead, Wait

MEET_NM = 1.0           # passerar vi ett mål som går så här nära har vi mött det
MEET_MAX_H = 12.0       # ett möte längre bort än så är inget möte
MISS_NM = 0.25          # ett mål som ligger still: så långt vid sidan av får kursen bära
ON_DEG = 5.0            # … eller så här snett
ARRIVED_NM = 0.3        # försvinner navigatörens mål så här nära är vi framme
GIVE_UP_S = 1800        # så länge utan väg mot målet står valet kvar
CLEAR_NM = 3.0          # så långt fram ska kortet visa vatten innan kursen läggs tillbaka


@dataclass(frozen=True)
class Way:
    """Vägen till en plats. left: sekunderna dit, aldrig för många (None: vi ligger stilla). course: kursen dit, None när
    målet går ifrån oss. on: bär kursen vi har dit?"""
    dist: float
    left: float | None
    course: float | None
    on: bool
    moving: bool = False


class GoalMixin:
    """Delen av `FirstOfficer` som vet vart vi är på väg."""

    def _place_now(self, name: str | None) -> tuple[float, float, tuple[float, float] | None] | None:
        """Platsen nu och dess kurs och fart. Fraktfartyget är där vakthavande har det: plottets lösning går före stabens läge."""
        k = self.game.knowledge
        if (wp := k.waypoints.get(name)) is None:
            return None
        if "frakt" in k.order_tasks and name == k.task_place:
            from .officer import OfficerStation
            try:
                seen = self.game.station(OfficerStation)._freighter_place()
            except KeyError:
                seen = None
            if seen is not None:
                return seen[1], seen[2], (seen[3], seen[4])
        return *wp.at(self.now), wp.motion

    def _way_to(self, name: str | None, under_way_kn: float = 0.0) -> Way | None:
        """Vägen till platsen `name` i den fart vi beordrat (`under_way_kn` om vi ligger stilla)."""
        if (place := self._place_now(name)) is None:
            return None
        x, y, motion = place
        st, (ex, ey) = self.own.state, self.game.own_position_estimate()
        d, b = distance(ex, ey, x, y), bearing_to(ex, ey, x, y)
        v = st.ordered_speed if st.ordered_speed >= 1 else under_way_kn
        if motion is None or motion[1] < 0.5:
            made = abs(st.speed) if abs(st.speed) >= 0.5 else v
            off = abs(angle_diff(b, st.ordered_course))
            on = off <= ON_DEG or off < 90 and d * math.sin(math.radians(off)) <= MISS_NM
            return Way(d, d / made * 3600 if made >= 0.5 else None, b, on)
        c, kn = motion
        own, theirs = math.radians(st.ordered_course), math.radians(c)
        vx = kn * math.sin(theirs) - v * math.sin(own)
        vy = kn * math.cos(theirs) - v * math.cos(own)
        near, hours = passing(x - ex, y - ey, vx, vy)
        on = v >= 1 and (d <= MEET_NM or near <= MEET_NM and 0 < hours <= MEET_MAX_H)
        met = meeting(b, c, kn, (v,)) if v >= 1 else None
        closing = math.hypot(vx, vy) if on else v + kn      # utan kurs mot mötet: aldrig snabbare än rakt mot varandra
        left = max(0.0, d - MEET_NM) / closing * 3600 if v >= 1 else None
        return Way(d, left, st.ordered_course if on else met[0] if met is not None else None, on, moving=True)

    # --- målet kaptenen valt ----------------------------------------------------------
    def _goal_choice(self) -> tuple[str, str, float | None] | str:
        """Det `tid till målet` gäller nu: (namnet, ordern som tar oss dit igen, sjömilen dit), eller varför det inte går.
        Ordern är tom för en plats på kortet (`_goal_order` räknar kursen) och None finns inte för skjutläget."""
        nav, k = self._nav(), self.game.knowledge
        if nav is None:
            return "no_goal"
        goal = nav.goal_left()
        if goal is not None and nav.steer is not None:
            back = {Wait: "väntläget", Fairway: "farleden", Lead: "sök råk"}.get(type(nav.steer), "-")
            return "still" if goal[2] is None else (goal[0], back, goal[1])
        if nav.steer is not None:
            return "no_goal"
        name = goal[0] if goal is not None else None
        if name is None and k.task_place in k.waypoints:
            way = self._way_to(k.task_place)
            if self.directives.task == "post" or way is not None and way.moving and way.on:
                name = k.task_place
        if (way := self._way_to(name)) is None:
            return "no_goal"
        if way.left is None:
            return "still"
        return "too_fast" if way.course is None else (name, "", way.dist)

    def _spool_way(self) -> Way | None:
        """Vägen till det valda målet just nu, eller None: navigatören har det inte längre och ingen plats står på kortet."""
        s, nav = self.spool, self._nav()
        if s.back:
            goal = nav.goal_left() if nav is not None and nav.steer is not None else None
            if goal is not None and goal[0] == s.name:
                return Way(goal[1], goal[2], None, True)
            way = self._way_to(s.name)
            return None if way is None else Way(way.dist, way.left, way.course, False)
        return self._way_to(s.name)

    def _at_goal(self) -> bool:
        """Navigatören har slutat gå mot målet för att vi är framme."""
        s, nav = self.spool, self._nav()
        steer = nav.steer if nav is not None else None
        return bool(s.back) and (isinstance(steer, Wait) and steer.arrived or
                                 isinstance(steer, Lead) and steer.circle is not None or
                                 s.nearest is not None and s.nearest <= ARRIVED_NM)

    def _to_goal(self) -> bool:
        """Går starpom till det kaptenen valt, också medan en fråga avbrutit tiden?"""
        s = self.spool
        return s is not None and s.what == "goal" and self.directives.task not in ("follow", "evade")

    def _stopped_for(self) -> bool:
        """Vaken eller sambandet uppe vid ytan: vi går vidare efteråt, så den väntan räknas inte i `GIVE_UP_S`."""
        nav, radio = self._nav(), self._radio()
        return nav is not None and nav.vak is not None or radio is not None and radio.busy_up()

    def _goal_order(self) -> str | None:
        """Kursen tillbaka mot målet, när vi inte redan går dit."""
        s, nav = self.spool, self._nav()
        if nav is None or nav.steer is not None or nav.vak is not None or self._phoned("course", s.since) or \
                nav.fix_first() or nav.ice_first() or (radio := self._radio()) is not None and radio.busy_up():
            return None
        if s.back:
            return s.back if s.back != "-" else None
        way = self._way_to(s.name)
        if way is None or way.on or way.course is None or \
                not nav._clear_path(*self.game.own_position_estimate(), way.course, min(CLEAR_NM, max(0.2, way.dist))):
            return None
        return f"kurs {fmt_course(way.course)}" if way.moving else f"kurs mot {s.name}"
