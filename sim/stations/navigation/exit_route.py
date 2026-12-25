"""Vägen ut ur området: kanten, hot, grunt vatten och vägsökning på kortets rutnät."""
from __future__ import annotations

import math
from collections import deque

import numpy as np

from ...acoustics import cavitation_speed
from ...advice import Level
from ...fmt import fmt_course
from ...geo import angle_diff, bearing_to, distance
from ...overfart import at_edge
from .common import (
    EXIT_DEEP_M,
    EXIT_FIRST_SUGGEST_S,
    EXIT_RECALC_S,
    EXIT_SAMPLE_NM,
    EXIT_SHALLOW_FACTOR,
    EXIT_QUIET_KN,
    EXIT_TRANSIT_KN,
    EXIT_TRANSIT_NM,
    EXIT_THREAT_PENALTY_NM,
    EXIT_THREAT_SECTOR,
    LAND_CLEAR_M,
    PATH_STEP_NM,
    SAFE_ICE_DEPTH,
)


class ExitMixin:
    """Del av NavigationStation (station.py)."""

    # --- ut ur området -------------------------------------------------------------
    def _escape_line(self) -> float | None:
        sc = self.game.scenario
        return sc.escape_y_below if sc is not None else None

    def outside_area(self) -> bool:
        if (line := self._escape_line()) is not None:
            return self.est_y < line
        m, size = self.game.escape_nm or 0.0, self.area_nm
        return not (-m <= self.est_x <= size + m and -m <= self.est_y <= size + m)

    def _clear_path(self, x: float, y: float, course: float, dist: float) -> bool:
        chart = self.game.knowledge.bathymetry
        if chart is None or not chart.has_land:
            return True
        b = math.radians(course)
        steps = np.arange(0.1, dist + 0.05, 0.1)
        return not (chart.depths(x + steps * math.sin(b), y + steps * math.cos(b))
                    < LAND_CLEAR_M).any()

    def _edge_routes(self, x: float, y: float) -> list[tuple[float, float]]:
        """Raka vägar ut till marginalen utanför varje kant som inte går över land."""
        m, size = self.game.escape_nm or 0.0, self.area_nm
        sigma = self.uncertainty()
        routes = [(90.0, size + m - x), (270.0, x + m), (0.0, size + m - y), (180.0, y + m)]
        if (line := self._escape_line()) is not None:
            routes = [(180.0, y - line)]           # ordern: ut söderut förbi linjen
        return [(c, d + sigma) for c, d in routes if self._clear_path(x, y, c, d + sigma)]

    def _shallow_nm(self, x: float, y: float, course: float, dist: float) -> float:
        """Hur mycket av en rak väg som går över vatten grundare än EXIT_DEEP_M enligt kortet."""
        chart = self.game.knowledge.bathymetry
        if chart is None or dist <= 0:
            return 0.0
        n = max(1, int(dist / EXIT_SAMPLE_NM))
        ts = (np.arange(n) + 0.5) * dist / n
        sx, sy = math.sin(math.radians(course)), math.cos(math.radians(course))
        depths = chart.depths(x + ts * sx, y + ts * sy)
        return float(np.count_nonzero(depths < EXIT_DEEP_M)) * dist / n

    def _water_grid(self):
        """Sjökortets vatten (djupt nog för periskopdjup) på ett rutnät, en gång."""
        if self._water is None:
            chart = self.game.knowledge.bathymetry
            size, m = self.area_nm, (self.game.escape_nm or 0.0) + PATH_STEP_NM * 2
            xs = np.arange(-m, size + m + PATH_STEP_NM / 2, PATH_STEP_NM)
            gx, gy = np.meshgrid(xs, xs)            # [rad=y, kolumn=x]
            self._water = (xs, chart.depths(gx, gy) >= LAND_CLEAR_M)
        return self._water

    def route_to_edge(self, leg) -> tuple[float, float]:
        """Vägen till kanten mot nästa område (7.7, `overfart.Leg`), enligt besticket: (kurs, sjömil). Rakt mot punkten,
        annars rakt mot kanten, annars runt land; går inget av det (utanför kortet, trångt) ändå mot punkten."""
        x, y, size = self.est_x, self.est_y, self.area_nm
        c, d = bearing_to(x, y, *leg.point), distance(x, y, *leg.point)
        if self._clear_path(x, y, c, d):
            return c, d
        straight = [(course, dist) for side, course, dist in
                    (("N", 0.0, size - y), ("S", 180.0, y), ("E", 90.0, size - x), ("W", 270.0, x))
                    if side in leg.sides and self._clear_path(x, y, course, dist)]
        if straight:
            return min(straight, key=lambda r: r[1])
        return self._path_out(x, y, leg) or (c, d)

    def _path_out(self, x: float, y: float, leg=None) -> tuple[float, float] | None:
        """Väg genom vattnet ut ur området (bredden först på kortets rutnät), eller till kanten mot nästa område (`leg`).
        (kurs mot den längsta raka biten av vägen, total längd) eller None."""
        chart = self.game.knowledge.bathymetry
        if chart is None or not chart.has_land:
            return None
        xs, ok = self._water_grid()
        n = len(xs)
        m, size = self.game.escape_nm or 0.0, self.area_nm
        i0 = int(round((y - xs[0]) / PATH_STEP_NM))
        j0 = int(round((x - xs[0]) / PATH_STEP_NM))
        if not (0 <= i0 < n and 0 <= j0 < n):
            return None
        prev = {(i0, j0): None}
        queue = deque([(i0, j0)])
        goal = None
        while queue:
            i, j = queue.popleft()
            px, py = xs[j], xs[i]
            if at_edge(leg, px, py, size) if leg is not None else \
                    not (-m <= px <= size + m and -m <= py <= size + m):
                goal = (i, j)
                break
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                a, b = i + di, j + dj
                if 0 <= a < n and 0 <= b < n and ok[a, b] and (a, b) not in prev:
                    prev[(a, b)] = (i, j)
                    queue.append((a, b))
        if goal is None:
            return None
        path = []
        cur = goal
        while cur is not None:
            path.append((float(xs[cur[1]]), float(xs[cur[0]])))
            cur = prev[cur]
        path.reverse()
        total = sum(distance(*path[k], *path[k + 1]) for k in range(len(path) - 1))
        # styr mot den längsta punkten längs vägen som syns rakt fram
        aim = path[min(1, len(path) - 1)]
        for px, py in path[1:]:
            d = distance(x, y, px, py)
            if d > 0.05 and self._clear_path(x, y, bearing_to(x, y, px, py), d):
                aim = (px, py)
        return bearing_to(x, y, *aim), total

    def exit_route(self) -> tuple[float, float, bool] | None:
        """Kortaste vägen ut ur området enligt besticket, helst inte mot en hotkontakt och
        aldrig över land. (kurs, sjömil, fri från kontakter). Finns ingen rak väg går den
        via en känd plats; `exit_via` säger vilken."""
        self.exit_via = None
        if self.outside_area():
            return None
        x, y = self.est_x, self.est_y
        threats = [t.last_bearing for t in self.game.knowledge.tracks.values()
                   if t.threat and t.last_bearing is not None]
        best = None
        for c, d in self._edge_routes(x, y):
            clear = all(abs(angle_diff(c, b)) > EXIT_THREAT_SECTOR for b in threats)
            cost = d + (0.0 if clear else EXIT_THREAT_PENALTY_NM) \
                + EXIT_SHALLOW_FACTOR * self._shallow_nm(x, y, c, d)
            if best is None or cost < best[0]:
                best = (cost, c, d, clear and bool(threats))
        if best is None and (leg := self._path_out(x, y)) is not None:
            c, total = leg
            best = (total, c, total, False)
            self.exit_via = "runt land"
        if best is None:
            return None
        _, c, d, clear = best
        return c, d, clear

    def _escape_watch(self) -> None:
        if not self.game.escape_ready():
            return
        if self.outside_area():
            if not self._told_out:
                self._told_out = True
                self.say("nav.exit.out", {"area": self.game.area_name})
            return
        self._told_out = False
        if self.now < EXIT_FIRST_SUGGEST_S or not self.game.escape_ready():
            return
        if self._exit_cache is None or self.now - self._exit_cache[0] >= EXIT_RECALC_S:
            self._exit_cache = (self.now, self.exit_route(), self.exit_via)
        _, route, self.exit_via = self._exit_cache
        if route is None:
            return
        c, dist, clear = route
        order, speed = self.exit_order(c, dist)
        if abs(angle_diff(c, self.ship.ordered_course)) <= 20 and speed is None:
            return
        if self.vak is not None:
            return      # på väg till eller stilla under en öppning (duell frö 51: exit avbröt vaken före sambandet)
        if self.game.knowledge.torpedo_alarm(self.now):
            return      # undanmanövern gäller (duell-kort frö 11: kurs ut mitt i "håll farten")
        if self._listening_astern():
            return      # några minuter: sonar har kursen och farten tills det är tomt akterut
        deep = self.exit_depth()
        self.suggest("exit", "nav.suggest.exit",
                     {"course": c, "dist": dist, "clear": clear, "area": self.game.area_name,
                      "via": self.exit_via, **({"speed": speed} if speed else {}),
                      **({"depth": deep} if deep else {})},
                     order=order, cooldown=600 if self.exit_via else 1200,
                     level=Level.ESCAPE if self.game.knowledge.hunted(self.now) else Level.MISSION)

    def _listening_astern(self) -> bool:
        from ..sonar_room import SonarRoom
        return not self.game.knowledge.hunted(self.now) and self.game.station(SonarRoom).listening_astern()

    def exit_depth(self) -> int | None:
        """Under isen och grundare än kölarna (7.2): djupet vägen ut ska gå på. Förut föreslog navigatören vägen ut på
        turbinen i 8 knop på periskopdjup under isen, och båten gick in i en isköl (barents-varld, verktyg frö 3)."""
        if self.under_ice() and self.ship.ordered_depth < SAFE_ICE_DEPTH:
            return SAFE_ICE_DEPTH
        return None

    def exit_order(self, c: float, dist: float) -> tuple[str, int | None]:
        """Ordern ut: kursen, och när staben kallat hem oss (`Scenario.escape_task`) och vägen är
        lång utan hot i plottet även marschfart på turbinen (annars hinner vi inte ut). Under isen och grundare än
        kölarna också djupet (`exit_depth`)."""
        order, speed = self._exit_order(c, dist)
        if (deep := self.exit_depth()) is not None:
            order += f", djup {deep}"
        return order, speed

    def _exit_order(self, c: float, dist: float) -> tuple[str, int | None]:
        sc = self.game.scenario
        k = self.game.knowledge
        if sc is None or sc.escape_task is None:
            return f"kurs {fmt_course(c)}", None
        # inte så fort att maskin genast ber om en knop mindre: grunt kaviterar vi redan i marschfart
        kn = min(EXIT_TRANSIT_KN, int(cavitation_speed(min(self.ship.depth, self.ship.ordered_depth))))
        if dist > EXIT_TRANSIT_NM and self.ship.ordered_speed < min(kn, EXIT_TRANSIT_KN - 1) and \
                not k.threat_held() and not k.hunted(self.now):
            return f"kurs {fmt_course(c)}, turbin, fart {kn}", kn
        quiet = max(1, min(EXIT_QUIET_KN, int(self.own.max_speed()))) if self.in_world else EXIT_QUIET_KN       # skadad: så fort hon går
        if self.ship.ordered_speed < quiet:
            # stilla (på botten, stoppade): hot i plottet, så tyst fart ut i stället för marschfart
            return f"kurs {fmt_course(c)}, fart {quiet}", quiet
        return f"kurs {fmt_course(c)}", None
