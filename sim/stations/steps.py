"""Uppdragets pågående steg: vad det behöver av djupet, kursen och farten just nu. Kunskap.

Kaptenens beslut: bevara båten är prio 1, därefter uppdraget. Rådens ordning (`sim/advice.py`) lät ett råd om att veta mer
ta båten från uppdraget så snart det sista uppdragsrådet var tio minuter gammalt: i en patrull sade starpom ja till titten mot
fraktfartyget och samma minut till djup 120, under skiktet. Därför säger vakthavande här vilket steg som pågår, som ett
`Concern` med ett `Step`: det som steget behöver rörs inte av råden på en lägre nivå, så länge steget pågår. Faran går före.

Ett steg pågår medan det görs: vägen räknas bara när vi går den, masterna när vi är nära nog för titten eller har något att
sända. Styr kaptenen själv någon annanstans pågår inget. Ett råd som bara är försiktigt, för ett fartyg långt borta som inte har
oss, är ingen fara här (`Station.precaution`): skiktet, botten och smygmotorn väntar då.
"""
from __future__ import annotations

import math

from ..advice import WAY_OFF_DEG, Concern, Level, Step
from ..duellen import DUELS
from ..forsta import FIRST
from ..geo import angle_diff, bearing_to, distance
from ..reports import Quality

WAY_KN = 5.0                    # så fort går vi minst på väg till uppgiften
PHOTO_NM = 2.0                  # längre bort än så går vi närmare ankarplatsen
SAME_NM = 8.0                   # en kontakt längre från stabens läge är inte den ordern gäller
FREIGHT_UP_NM = 5.0             # fraktfartyget så nära: masterna behövs nu eller strax (`freighter.LOOK_NM`)
PLACED = frozenset({"foto", "linjen", "följ", "bevakning", "fyrar", "råken", "inspelning", "avledning", "rapport"}) | DUELS
LISTEN = ("sonar.suggest.clear_baffles",)               # att lyssna akterut i tre minuter: sonar tar oss tillbaka till kursen
HEARS = ("linjen", "följ", "bevakning", "rapport")      # här är plottets ben om ett örlogsfartyg själva uppdraget


class StepMixin:
    """Del av `OfficerStation`."""

    def concerns(self) -> list[Concern]:
        step = self.step_now()
        return super().concerns() + ([Concern(Level.MISSION, "step", self.game.knowledge.order_tasks_t, step=step)] if step is not None else [])

    def step_now(self) -> Step | None:
        """Steget som pågår, eller None: inget uppdrag, de har oss, eller så är vi inte igång med det."""
        k = self.game.knowledge
        if k.hunted(self.now) or k.torpedo_alarm(self.now) or self.own.surfaced or not k.order_tasks & (PLACED | {"frakt"}) \
                or FIRST in k.order_tasks or self.game.recalled():
            return None
        return self._report_step() or (self._freight_step() if "frakt" in k.order_tasks else self._place_step())

    def _steps_nav(self):
        from .navigation import NavigationStation
        return self.game.station(NavigationStation)

    def _serves(self, *designations: str | None) -> tuple[str, ...]:
        """Råden som hjälper steget: plottets ben och sonars gir om fartyget det gäller."""
        return tuple(f"{t}:{d}" for d in designations if d is not None for t in ("plot.suggest", "sonar.suggest.astern_lost"))

    def _under_way(self, b: float) -> bool:
        st = self.own.state
        return st.ordered_speed >= 1 and not st.ordered_astern and abs(angle_diff(b, st.ordered_course)) <= WAY_OFF_DEG

    def _report_step(self) -> Step | None:
        """Rapporten staben väntar på går att sända nu: vi är uppe, eller på väg upp, för den."""
        k, radio = self.game.knowledge, self._radio()
        if self.own.state.ordered_depth > 30.0 or radio is None or k.air_close_now():
            return None
        if "fyrar" in k.order_tasks:
            nav = self._steps_nav()
            return Step("fyrarna", up=True) if nav.lights_done() and not radio._lights_sent() else None
        if (best := radio._task_target()) is None or radio._too_near_to_report():
            return None
        return Step("rapporten", up=True, serves=self._serves(best[0]))

    def _freight_step(self) -> Step | None:
        if self._photographed() or (place := self._freighter_place()) is None:
            return None
        d, x, y, *_ = place
        ex, ey = self.game.own_position_estimate()
        r = distance(ex, ey, x, y)
        way = self._freight_way(place, again=True)
        b = float(way[0]) if way is not None else bearing_to(ex, ey, x, y)
        up, going = r <= FREIGHT_UP_NM and not self._too_thick(r), self._under_way(b)
        return Step("fraktfartyget", up=up, way=b if going else None, speed=WAY_KN if going else 0.0,
                    serves=self._serves(d) + (() if up else LISTEN)) if up or going else None

    def _place_step(self) -> Step | None:
        """Vägen till platsen i ordern, och det som görs där."""
        from .radio.common import POST_NEAR_NM
        k, nav = self.game.knowledge, self._steps_nav()
        wp = k.waypoints.get(k.task_place)
        if wp is None or not k.order_tasks & PLACED:
            return None
        ex, ey = self.game.own_position_estimate()
        r, b = distance(ex, ey, *wp.at(self.now)), bearing_to(ex, ey, *wp.at(self.now))
        ships = [t.designation for t in k.tracks.values() if t.threat and self._near_place(t, wp)] if k.order_tasks & set(HEARS) else \
            [t.designation for t in k.tracks.values() if "ubåt" in t.classification] if k.order_tasks & DUELS else []
        serves = self._serves(*ships) + LISTEN
        if nav.goal in ("wait", "lead", "circle") and k.order_tasks & {"inspelning", "råken"}:
            return Step("väntläget" if "inspelning" in k.order_tasks else "råken", stay=True, serves=serves)
        if "foto" in k.order_tasks and not self._task_photo_done() and r <= FREIGHT_UP_NM:
            going = r > PHOTO_NM and self._under_way(b)
            return Step("fotograferingen", up=True, way=b if going else None, speed=min(WAY_KN, self.own.state.ordered_speed) if going else 0.0,
                        serves=serves)
        if "fyrar" in k.order_tasks and r <= POST_NEAR_NM and self._radio() is not None and not self._radio()._lights_sent():
            return Step("fyrarna", up=True, serves=serves)
        if "bevakning" in k.order_tasks and r <= POST_NEAR_NM:
            return Step("posten", afloat=True, serves=serves)
        # ett mål som går kommer oftast själv; det vi ska följa får vi gå till
        if wp.motion is not None and "följ" not in k.order_tasks or r <= POST_NEAR_NM or nav.steer is not None or not self._under_way(b):
            return None
        return Step("vägen till uppgiften", way=b, speed=min(WAY_KN, self.own.state.ordered_speed), serves=serves)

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

    def threat_close(self) -> bool:
        """Är ett örlogsfartyg eller ett okänt fartyg, som ordern inte säger att vi ska söka upp, så nära att det är en fara i sig?"""
        radio = self._radio()
        return radio is not None and radio.warship_near()
