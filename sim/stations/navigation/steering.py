"""Styruppdragen: följ, anfall, väntläget, farleden och konvojvakten."""
from __future__ import annotations

import math

import numpy as np

from ...advice import Level, hearing
from ...geo import angle_diff, bearing_to, distance, norm360, offset_starboard
from ...moteskurs import AREA, AWAY, GAIN_NM, LATE, MEET_MAX_H, TIME, Meet, passing_on, within
from ...reports import Quality
from ..engineering import CREEP_AFTER_HUNT_S, ReactorOrder, SetPropulsion
from .bottom import EDGE_NM
from .common import (
    ATTACK_IN_POSITION_H,
    ATTACK_IN_POSITION_NM,
    ATTACK_LEAD_H,
    ATTACK_AGAIN_S, ATTACK_BLIND_BASE_S, ATTACK_BLIND_S, ATTACK_DEPTH_MARGIN_M, ATTACK_MAX_H,
    ATTACK_OFFSET_NM,
    ATTACK_PASSED_NM,
    ATTACK_REST_S,
    ATTACK_SUGGEST_S,
    BANK_LOOK_NM,
    BANK_MAX_M,
    BANK_MIN_M,
    FAIRWAY_RIGHT_NM,
    FAIRWAY_SUGGEST_S,
    FAIRWAY_TURN_NM,
    SetSpeed,
    WAIT_ARRIVED_NM,
    WAIT_MIN_DEPTH_M,
    WAIT_NAME,
    WAIT_OUT_NM,
    WAIT_QUIET_KN,
    WAIT_QUIET_NM,
    WAIT_SIDE_NM,
    WAIT_SUGGEST_S,
    WAIT_TRANSIT_KN,
)
from .ice import STILL_KN
from .tasks import Attack, Fairway, Follow, Wait

OTHER_TASKS = frozenset({"frakt", "linjen", "jagad", "följ", "bevakning", "inspelning", "fyrar", "råken", "första",
                         "svansen", "duell", "övningsduell"})   # stabens uppdrag som inte är anfall (9.2–9.6)
PEACE_TASKS = frozenset({"patrull", "foto"})       # … och de som är det först när ordern säger krig
MOVES_KN = 0.5            # går målet långsammare än så ligger det stilla
MEET_TOLD_DEG = 3         # en ny fart som flyttar möteskursen mindre än så ändrar inget, och navigatören tiger
THERE_NM = 1.0            # så nära målet är vi framme: mötet räknas inte om för en ny fart
ATTACK_UNHELD_S = 300     # anfallet styr så länge på lösningen efter att kontakten tappats

class SteeringMixin:
    """Del av NavigationStation (station.py)."""

    def _start_follow(self, designation: str) -> None:
        tr = self.game.knowledge.track(designation)
        if tr is None or not tr.held or tr.last_bearing is None:
            self.say("nav.follow.none", {"designation": designation.upper()})
            return
        self.vak = None
        self.steer = task = Follow(tr.designation)
        self._follow_step(task, announce=True)

    def _follow_step(self, task: Follow, announce: bool = False) -> None:
        """Gå i kontaktens kölvatten: styr på bäringen, håll plottets fart."""
        tr = self.game.knowledge.tracks.get(task.designation)
        s = self.ship
        if tr is None or not tr.held:
            self.steer = None
            self.say("nav.follow.lost", {"designation": task.designation}, alarm=True)
            return
        c = round(tr.last_bearing) % 360
        s.order_course(c)
        sol = tr.solution
        speed = None
        if task.hold_speed and sol is not None and sol.quality >= Quality.OSAKER \
                and self.now - sol.t < 600:
            speed = max(2, min(round(sol.speed), int(self.own.max_speed())))
            self._order_ahead(speed)
        if announce:
            self.say("nav.follow", {"designation": task.designation, "course": c, "speed": speed, **self._lying()},
                     kind="ack")

    # --- anfall: till skjutläge vid sidan av målets väg -----------------------------
    def _fire_depth_watch(self) -> None:
        """I skjutläget men djupare än torpederna går ut, efter en undanmanöver: när jakten lugnat sig och
        målet ännu inte är tvärs föreslår navigatören skjutdjupet. (krig-kort frö 12: skjutläget och
        sprinten till 220 m samma sekund; förslaget om 90 m släpptes, kaptenen hade beslutat, och sedan
        sa ingen något när jakten var över.)"""
        from ..torpedo_room.common import MAX_LAUNCH_DEPTH
        s = self.ship
        if self.now >= self._attack_pass_t or self.steer is not None or \
                s.ordered_depth <= MAX_LAUNCH_DEPTH or self.game.knowledge.hunted(self.now):
            return
        data = dict(self._attack_what, fire_depth=MAX_LAUNCH_DEPTH - ATTACK_DEPTH_MARGIN_M,
                    max_depth=MAX_LAUNCH_DEPTH, minutes=(self._attack_pass_t - self.now) / 60)
        self.suggest("attack_depth", "nav.suggest.attack_depth", data,
                     order=f"djup {data['fire_depth']}", cooldown=600,
                     level=self._attack_level(), follows="nav.suggest.attack", deadline=self._attack_pass_t)

    def _attack_level(self) -> Level:
        """Har kaptenen själv beordrat anfallet följer råden hans order, också under jakt; är det besättningens
        väntar de som resten av uppdraget (`sim/advice.py`)."""
        return Level.ORDER if self._attack_own else Level.MISSION

    def _attack_slow_again(self) -> bool:
        """Rådet i skjutläget fick vänta (de jagade oss): farten nu, om målet ännu inte är tvärs (djupet:
        `_fire_depth_watch`)."""
        if self.now >= self._attack_pass_t or self.steer is not None or self.ship.ordered_speed <= 3.5:
            return True
        return self.suggest("attack_slow", "nav.suggest.attack_slow", {**self._attack_what, "slow": True}, order="fart 3",
                            cooldown=120, level=self._attack_level(), follows="nav.suggest.attack",
                            deadline=self._attack_pass_t)

    def attack_pending(self) -> bool:
        """Styr vi mot skjutläget, eller ligger vi där och väntar på målet (och skottet strax efter)?
        Radion går inte upp då (krig-kort frö 11: "djup 40" i skjutläget, konvojen tvärs om 7 minuter)."""
        from .common import ATTACK_SHOT_S
        from .tasks import Attack
        return isinstance(self.steer, Attack) or self.now < self._attack_pass_t + ATTACK_SHOT_S

    def _start_attack(self, designation: str) -> None:
        self.vak = None
        d = (designation or "").upper().replace(" ", "")
        if not d.startswith("S-"):
            d = "S-" + d.lstrip("S")
        self.steer = task = Attack(d, own=self.game.captains_own())
        self._attack_own = task.own
        self._attack_step(task, announce=True)

    def _attack_target(self, designation: str):
        """Målets mitt nu och fart (knop) enligt plottet: konvojens baskurs om vi har den."""
        k = self.game.knowledge
        tr = k.track(designation)
        if tr is None:
            return None
        c = k.convoy
        if c is not None and tr.designation in c.members:
            x, y, vx, vy = c.advance(self.now)
            basis = "base" if c.base is not None and c.base.quality >= Quality.OSAKER else "leg"
            seen = k.last_seen_t(c.members) if self.in_world else None
            if seen is not None and self.now - seen > (ATTACK_BLIND_BASE_S if basis == "base" else ATTACK_BLIND_S):
                return None             # konvojen räknas fram i det oändliga: utan ett nytt tecken på den är anfallet över
            q = c.base.quality if basis == "base" else Quality.DALIG
            return x, y, vx, vy, "konvojen", basis, q
        sol = tr.solution
        # tappad en kort stund (vi gick djupt på turbinen): lösningen räcker att styra efter en stund till
        if sol is None or sol.quality < Quality.OSAKER or self.now - sol.t > 600 or \
                (not tr.held and self.now - sol.t > ATTACK_UNHELD_S):
            return None
        dt = (self.now - sol.t) / 3600.0
        vx, vy = sol.state[2], sol.state[3]
        return sol.x + vx * dt, sol.y + vy * dt, vx, vy, tr.designation, "solution", sol.quality

    def _attack_step(self, task: Attack, announce: bool = False) -> None:
        from ...firecontrol import approach
        tgt = self._attack_target(task.designation)
        if tgt is None:
            self.steer = None
            tr = self.game.knowledge.track(task.designation)
            sol = tr.solution if tr is not None else None
            why = "unknown" if tr is None else "lost" if not tr.held else \
                "poor" if sol is None or sol.quality < Quality.OSAKER else "old"
            self.say("nav.attack.none" if announce else "nav.attack.lost",
                     {"designation": task.designation, "why": why}, alarm=not announce)
            return
        x, y, vx, vy, what, basis, q = tgt
        s = self.ship
        ex, ey = self.game.own_position_estimate()
        speed = max(3.0, s.ordered_speed if s.ordered_speed is not None else s.speed)
        res = approach(ex, ey, x, y, vx, vy, speed, ATTACK_OFFSET_NM, ATTACK_LEAD_H)
        data = {"designation": task.designation, "what": what, "basis": basis, "quality": q,
                "offset": ATTACK_OFFSET_NM, "speed": speed,
                "target_course": norm360(math.degrees(math.atan2(vx, vy))),
                "target_speed": math.hypot(vx, vy)}
        v = math.hypot(vx, vy)
        if v > 0.5:
            # var vi ligger i förhållande till målets väg: framför (+) eller bakom, och åt sidan
            along = ((ex - x) * vx + (ey - y) * vy) / v
            across = abs((ex - x) * vy - (ey - y) * vx) / v
            # bakom målet: säkert bara med baskursen eller nära; två gånger i rad
            behind = along < -ATTACK_PASSED_NM and (basis != "leg" or math.hypot(ex - x, ey - y) < 3.0)
            task.behind = task.behind + 1 if behind else 0
            # vid ordern räcker en gång: annars "I 24 knop … 87 minuter" och strax efter "redan passerat" (krig-kort frö 11)
            if task.behind >= 2 or (behind and announce):
                self.steer = None
                self.say("nav.attack.passed", data, quality=q, alarm=not announce)
                return
            # ordern kommer just när målet är tvärs (inte framför, inte passerat): skjutläget är nu, ingen jakt ikapp i
            # en timme ("fart 3" följd och en minut senare "fart 14", anfall norska krig framme ut 363)
            abeam = announce and -ATTACK_PASSED_NM <= along < 0
            if (0 <= along / v <= ATTACK_IN_POSITION_H or abeam) and across <= ATTACK_IN_POSITION_NM:
                self.steer = None
                data.update(passage_min=max(0.0, along / v * 60), dist=across, **({"abeam": True} if abeam else {}),
                            side=1 if (ex - x) * vy - (ey - y) * vx > 0 else -1)
                self._attack_arrived_t = self.now
                self._attack_pass_t = self.now + round(along / v * 3600)
                self._attack_what = {"what": data["what"], "designation": data["designation"]}
                # tyst medan de kommer, och upp till skjutdjup om vi ligger för djupt för avfyring
                from ..torpedo_room.common import MAX_LAUNCH_DEPTH
                parts = []
                if s.speed > 3.5 and not abeam:        # "tyst medan de kommer": inte när de redan är här
                    parts.append("fart 3")
                if s.ordered_depth > MAX_LAUNCH_DEPTH:
                    data["fire_depth"] = MAX_LAUNCH_DEPTH - ATTACK_DEPTH_MARGIN_M
                    data["max_depth"] = MAX_LAUNCH_DEPTH
                    parts.append(f"djup {data['fire_depth']}")
                    # de har oss (krig-kort: sjunkbomber en minut före): kaptenen ska veta vad det kostar
                    data["hunted"] = self.game.knowledge.hunted(self.now)
                wait = self.game.advice_wait(", ".join(parts), self._attack_level(), "nav.suggest.attack",
                                             self._attack_pass_t) if parts else None
                # besättningens anfall väntar på jakten som resten av uppdraget, men inte tyst
                self.say("nav.attack.arrived", {**data, **({"waits": wait.why, "advice": " och ".join(parts)} if wait else {})},
                         quality=q, alarm=True)
                if parts:
                    data["slow"] = "fart 3" in parts
                    if not self.suggest("attack_slow", "nav.suggest.attack_slow", data,
                                        order=", ".join(parts), cooldown=120,
                                        level=self._attack_level(), follows="nav.suggest.attack",
                                        deadline=self._attack_pass_t) and self.waits:
                        self.later("_attack_slow_again", ATTACK_AGAIN_S)
                return
        if res is None or res[1] > ATTACK_MAX_H:
            need = None
            for v in range(int(speed) + 1, 26):
                r2 = approach(ex, ey, x, y, vx, vy, float(v), ATTACK_OFFSET_NM, ATTACK_LEAD_H)
                if r2 is not None and r2[1] <= ATTACK_MAX_H:
                    need, res = v, r2
                    break
            if need is None:
                self.steer = None
                self.say("nav.attack.cannot", data, quality=q)
                return
            s.order_course(round(res[0]) % 360)
            task.eta_t = self.now + round(res[1] * 3600)
            if announce:
                limit = self.own.max_speed()
                data.update(course=res[0], minutes=res[1] * 60, need=need, side=res[4],
                            turbine=need > limit, **self._lying())
                self.say("nav.attack.speed", data, kind="ack", quality=q)
                if need <= limit:
                    self.suggest("attack_speed", "nav.suggest.attack_speed", data,
                                 order=f"fart {need}", cooldown=120, level=self._attack_level(),
                                 follows="nav.suggest.attack")
            return
        course, t_h, _px, _py, side = res
        s.order_course(round(course) % 360)
        task.eta_t = self.now + round(t_h * 3600)
        if announce:
            data.update(course=course, minutes=t_h * 60, side=side, **self._lying())
            self.say("nav.attack", data, kind="ack", quality=q)

    # --- väntläget utanför grinden -------------------------------------------------
    def _wait_point(self) -> tuple[float, float, float] | None:
        """Väntläget utanför nätet: ut längs farleden (dit kortet visar djupast vatten), åt vår sida."""
        k = self.game.knowledge
        if self._record_place() is not None:
            return self._record_wait_point()        # vid Polarisbåtens väg (9.4)
        net = next((w for n, w in k.waypoints.items() if n.lower() == "nätet"), None)
        chart = k.bathymetry
        if net is None or chart is None:
            return None
        dirs = [math.radians(a) for a in range(0, 360, 10)]
        depth, b = max((float(chart.depth_at(net.x + WAIT_OUT_NM * math.sin(b),
                                             net.y + WAIT_OUT_NM * math.cos(b))), b) for b in dirs)
        if depth < WAIT_MIN_DEPTH_M:
            return None
        ux, uy = math.sin(b), math.cos(b)                       # ut mot havet längs farleden
        nx, ny = uy, -ux
        side = 1.0 if (self.est_x - net.x) * nx + (self.est_y - net.y) * ny >= 0 else -1.0
        for sd in (side, -side):
            x = net.x + ux * WAIT_OUT_NM + sd * nx * WAIT_SIDE_NM
            y = net.y + uy * WAIT_OUT_NM + sd * ny * WAIT_SIDE_NM
            if float(chart.depth_at(x, y)) >= WAIT_MIN_DEPTH_M:
                return x, y, net.sigma(self.now)
        return None

    def _publish_wait_point(self) -> tuple[float, float] | None:
        wp = self._wait_point()
        if wp is None:
            return None
        x, y, sigma = wp
        from ...events import PositionReported
        self.game.bus.publish(PositionReported(self.now, WAIT_NAME, x, y, sigma, self.now,
                                               "navigatören"))
        return x, y

    def _harbor_watch(self) -> None:
        """Före bilderna, utanför nätet: föreslå väntläget (resten upptäcker kaptenen själv)."""
        k = self.game.knowledge
        if k.best_photo is not None or self.steer is not None or self.now - k.hunt_t < CREEP_AFTER_HUNT_S:
            return                  # jakten ska ha varit tyst så länge som för smygmotorn (förut turbin igen en minut senare)
        net = next((w for n, w in k.waypoints.items() if n.lower() == "nätet"), None)
        if net is None or distance(self.est_x, self.est_y, net.x, net.y) < WAIT_OUT_NM - 0.3:
            return
        p = self._publish_wait_point()
        if p is None or distance(self.est_x, self.est_y, *p) < 0.3:
            return
        self.suggest("harbor_wait", "nav.suggest.wait",
                     {"out": WAIT_OUT_NM, "range": distance(self.est_x, self.est_y, *p)},
                     order="smygmotor, väntläget", cooldown=WAIT_SUGGEST_S, level=Level.MISSION)

    def _start_wait(self) -> None:
        p = self._publish_wait_point()
        if p is None:
            self.say("nav.wait.none")
            return
        self.vak = None
        self.steer = task = Wait()
        c = round(bearing_to(self.est_x, self.est_y, *p)) % 360
        self.ship.order_course(c)
        self._wait_step(task)
        self.say("nav.wait", {"course": c, "range": distance(self.est_x, self.est_y, *p)},
                 kind="ack")

    def _wait_step(self, task: Wait) -> None:
        """Styr mot väntläget och håll det mot tidvattnet: 3 kn dit, 1–2 kn när vi är framme."""
        wp = self.game.knowledge.waypoints.get(WAIT_NAME)
        if wp is None:
            self.steer = None
            return
        s = self.ship
        d = distance(self.est_x, self.est_y, wp.x, wp.y)
        s.order_course(round(bearing_to(self.est_x, self.est_y, wp.x, wp.y)) % 360)
        if d <= WAIT_ARRIVED_NM and not task.arrived:
            task.arrived = True
            if self._record_place() is not None:
                self._record_arrived()
            else:
                self.say("nav.wait.arrived", {"sigma": self.uncertainty()}, alarm=True)
        if task.arrived and self._record_place() is not None:
            self._record_hold(task, d)
        elif task.arrived:
            self._order_ahead(1.0 if d <= WAIT_ARRIVED_NM else 2.0)
        elif self._record_place() is not None:
            self._order_ahead(self._record_speed(d))
        else:
            # fortare långt ute; tyst genom patrullbåtens skärm (1,5–2,5 nm ut) och sista biten
            net = next((w for n, w in self.game.knowledge.waypoints.items()
                        if n.lower() == "nätet"), None)
            far = net is not None and distance(self.est_x, self.est_y, net.x, net.y) > WAIT_QUIET_NM
            self._order_ahead(min(WAIT_TRANSIT_KN, self.own.max_speed()) if far else WAIT_QUIET_KN)

    # --- farleden ------------------------------------------------------------------
    def _fairway_points(self) -> list[tuple[float, float]]:
        """Farleden enligt kortet, förskjuten till styrbord: där vi styr."""
        fw = self.game.knowledge.fairway
        if len(fw) < 2:
            return list(fw)
        return offset_starboard(fw, FAIRWAY_RIGHT_NM)

    def _fairway_point(self) -> tuple[float, float] | None:
        """Nästa punkt på farleden medan vi går den, annars None."""
        task = self.steer
        if not isinstance(task, Fairway):
            return None
        pts = self._fairway_points()
        return pts[task.index] if task.index < len(pts) else None

    def _fairway_passed(self, pts: list[tuple[float, float]], i: int) -> bool:
        """Är vi framme vid, eller förbi, punkt i (längs benet som leder dit)?"""
        px, py = pts[i]
        if distance(self.est_x, self.est_y, px, py) < FAIRWAY_TURN_NM:
            return True
        ax, ay = pts[i - 1] if i > 0 else (self.est_x, self.est_y)
        if i == 0:
            return False
        dx, dy = px - ax, py - ay
        return (self.est_x - px) * dx + (self.est_y - py) * dy > 0

    def _fairway_index(self) -> int:
        pts = self._fairway_points()
        # närmaste ben framför oss: hoppa över punkter vi redan passerat
        i = 0
        if pts:
            i = min(range(len(pts)), key=lambda k: distance(self.est_x, self.est_y, *pts[k]))
            if i + 1 < len(pts) and self._fairway_passed(pts, i):
                i += 1
            elif i > 0 and not self._fairway_passed(pts, i - 1):
                i -= 1
        return i

    def _fairway_left(self) -> bool:
        """Finns det farled kvar framför oss?"""
        pts = self._fairway_points()
        if len(pts) < 2 or self._fw_done:
            return False
        i = self._fairway_index()
        return not (i == len(pts) - 1 and self._fairway_passed(pts, i))

    def _start_fairway(self) -> None:
        if not self._fairway_left():
            self.say("nav.fairway.none", {"done": self._fw_done})
            return
        self.vak = None
        self.steer = task = Fairway(self._fairway_index())
        self.course_set_t = self.now
        pts = self._fairway_points()
        c = round(bearing_to(self.est_x, self.est_y, *pts[task.index])) % 360
        self.ship.order_course(c)
        self.say("nav.fairway", {"course": c, "legs": len(pts) - task.index,
                                 "dist": self._fairway_dist(pts, task.index), **self._lying()}, kind="ack")

    def _fairway_dist(self, pts: list[tuple[float, float]], i: int) -> float:
        d, x, y = 0.0, self.est_x, self.est_y
        for p in pts[i:]:
            d += distance(x, y, *p)
            x, y = p
        return d

    def _fairway_step(self, task: Fairway) -> None:
        """Styr längs farleden; gir mot nästa ben strax före brytpunkten."""
        pts = self._fairway_points()
        if task.index >= len(pts):
            self.steer = None
            return
        if self._fairway_passed(pts, task.index):
            task.index += 1
            if task.index >= len(pts):
                self.steer = None
                self._fw_done = True
                k = self.game.knowledge
                depth = self.chart_depth_at(self.est_x, self.est_y)
                self.say("nav.fairway.done", {"to": k.fairway_to, "surfaced": self.own.surfaced,
                                              "depth": round(depth, -1) if depth else None})
                if k.fairway_to and k.fairway_to in k.waypoints:
                    wp = k.waypoints[k.fairway_to]
                    c = bearing_to(self.est_x, self.est_y, wp.x, wp.y)
                    self.suggest("fairway_to", "nav.suggest.fairway_to",
                                 {"name": wp.name, "course": c,
                                  "range": distance(self.est_x, self.est_y, wp.x, wp.y)},
                                 order=f"kurs mot {wp.name.lower()}", cooldown=600,
                                 level=Level.MISSION, follows="nav.suggest.")
                return
            c = round(bearing_to(self.est_x, self.est_y, *pts[task.index])) % 360
            self.ship.order_course(c)
            self.say("nav.fairway.leg", {"course": c, "legs": len(pts) - task.index})
            return
        self.ship.order_course(round(bearing_to(self.est_x, self.est_y, *pts[task.index])) % 360)

    def _fairway_watch(self) -> None:
        """I fjorden utan lots: föreslå att följa farleden ut."""
        if self.steer is not None or not self.game.knowledge.fairway or \
                self.now - self.course_set_t < 120 and self.course_set_t > 0:
            return
        if not self._fairway_left():
            return
        k = self.game.knowledge
        if k.fairway_to in k.waypoints and \
                self._fairway_index() >= len(self._fairway_points()) - 1:
            return      # bara sista benet kvar och farleden leder till ett känt mål: gå dit direkt
                        # (förut gick förslagen fram och tillbaka med övningens "kurs mot området")
        self.suggest("fairway", "nav.suggest.fairway",
                     {"to": self.game.knowledge.fairway_to, "surfaced": self.own.surfaced},
                     order="farleden", cooldown=FAIRWAY_SUGGEST_S, level=Level.MISSION)

    def _convoy_watch(self) -> None:
        """Plottet har en konvoj och vi ligger framför den: föreslå anfall (aldrig avfyring)."""
        from ..officer import is_big_ship
        k = self.game.knowledge
        if k.hunted(self.now) or self.now - self._attack_arrived_t < ATTACK_REST_S:
            return
        # inte medan staben vill ha något annat, och inte i världens fred och kris (9.3; världens order har sambandstider)
        if k.order_tasks & OTHER_TASKS or k.order_tasks & PEACE_TASKS and not k.at_war()[0] \
                and getattr(self.game.scenario, "report_windows", ()):
            return
        if self._report_first():
            return                              # stabens order: anfall först när rapporten är sänd
        c = k.convoy
        if c is not None:
            tracks = [t for m in c.members if (t := k.track(m)) is not None]
        else:                                   # ett ensamt stort fartyg med en färsk lösning
            tracks = [t for t in k.tracks.values() if t.held and is_big_ship(t)
                      and t.solution is not None and t.solution.quality >= Quality.OSAKER
                      and self.now - t.solution.t <= 600]
        if not tracks:
            return
        # helst ett klassat mål: trupptransport eller tankfartyg
        best = next((t for t in tracks if "transport" in t.classification
                     or "tank" in t.classification), tracks[0])
        tgt = self._attack_target(best.designation)
        if tgt is None:
            return
        x, y, vx, vy, what, _basis, q = tgt
        v = math.hypot(vx, vy)
        ex, ey = self.game.own_position_estimate()
        if v < 0.5 or ((ex - x) * vx + (ey - y) * vy) / v < 0:
            return                              # målet har redan passerat
        self.suggest("convoy_attack", "nav.suggest.attack",
                     {"designation": best.designation, "convoy": what == "konvojen",
                      "course": norm360(math.degrees(math.atan2(vx, vy))),
                      "classification": best.classification if best.classification
                      != "okänd kontakt" else ""},
                     order=f"anfall {best.designation}", cooldown=ATTACK_SUGGEST_S, quality=q, level=Level.MISSION,
                     follows=(*hearing(best.designation), "nav.suggest.task"))       # lösningen är klar, eller vi är framme

    def _report_first(self) -> bool:
        from ..radio import RadioStation
        try:
            return self.game.station(RadioStation).scouting()
        except KeyError:
            return False

    def _waypoint(self, name: str) -> str | None:
        """Platsens namn i kunskapen: det kaptenen skrev, eller det första som börjar likadant."""
        wps, key = self.game.knowledge.waypoints, name.strip().lower()
        return next((n for n in wps if n.lower() == key), None) or next((n for n in wps if n.lower().startswith(key[:5])), None)

    def _means_bank(self, name: str) -> bool:
        return name.strip().lower().startswith(("bank", "grund")) and self._chart_has_bank()

    def place(self, name: str) -> str | None:
        found = self._waypoint(name)
        return found.lower() if found is not None else "banken" if self._means_bank(name) else None

    def _steer_to(self, name: str) -> None:
        wps = self.game.knowledge.waypoints
        wp = wps.get(self._waypoint(name))
        if wp is None and self._means_bank(name):
            self._steer_to_bank()
            return
        if wp is None:
            known = sorted(wps) + (["banken"] if self._chart_has_bank() else [])
            self.say("nav.steer.none", {"name": name, "known": known})
            return
        wx, wy = wp.at(self.now)                # ett rörligt mål: framräknat med meddelad kurs
        b = bearing_to(self.est_x, self.est_y, wx, wy)
        c, moves = round(b) % 360, {}
        if self._moves(wp):
            kn, still = self._meet_speed()
            way = self._way(wp, kn)
            c, moves = way.course, {"bearing": b, "speed": kn, **self._way_data(way), **({"still": True} if still else {})}
            self._meet, self._meet_due = (wp.name, kn, way.kind), False
        self.vak = None
        self.steer = None
        self.course_set_t = self.now
        self.ship.order_course(c)
        self.heading_for = (wp.name, c)          # sonars lyssningsgir drar oss inte av den här kursen
        self.say("nav.steer", {"name": wp.name, "course": c,
                               "range": distance(self.est_x, self.est_y, wx, wy),
                               "sigma": wp.sigma(self.now) + self.uncertainty(), **moves, **self._lying()}, kind="ack")

    # --- möteskursen: ett mål som går ----------------------------------------------
    def _moves(self, wp) -> bool:
        """Går målet, enligt staben? Ett läge som gäller senare (Polarisbåten passerar där klockan …) är en plats tills dess."""
        return wp is not None and wp.motion is not None and wp.motion[1] >= MOVES_KN and wp.t <= self.now

    def _way(self, wp, kn: float) -> Meet:
        wx, wy = wp.at(self.now)
        return within(wx - self.est_x, wy - self.est_y, wp.motion, kn, lambda course: self._room_h(course, kn))

    def _room_h(self, course: float, kn: float) -> tuple[float, str]:
        """Timmarna vi kan gå `course` i `kn` knop, och vad som tar slut då: området (dit han ändå ber oss vända) eller patrulltiden.
        På väg ut ur området (hemkallade, på väg till nästa hav) gäller inte kanten."""
        end = self.patrol_end
        left = (max(0.0, (end - self.now) / 3600.0) if end is not None else math.inf), TIME
        if self.game.escape_nm is not None or self.crossing() or kn <= 0:
            return left
        b, out = math.radians(course), math.inf
        for at, v in ((self.est_x, math.sin(b)), (self.est_y, math.cos(b))):
            if v > 1e-9:
                out = min(out, max(0.0, self.area_nm - EDGE_NM - at) / v)
            elif v < -1e-9:
                out = min(out, max(0.0, at - EDGE_NM) / -v)
        return min(left, (out / kn, AREA))

    def _passage(self, wp, course: float, kn: float) -> tuple[float, float]:
        """Närmaste passagen av ett mål som går, i den här kursen och farten, innan området eller tiden tar slut: (sjömil, timmar dit;
        0 när den varit)."""
        wx, wy = wp.at(self.now)
        dx, dy = wx - self.est_x, wy - self.est_y
        near, hours = passing_on(dx, dy, wp.motion, course, kn)
        if hours > (room := self._room_h(course, kn)[0]):
            a, b, hours = math.radians(wp.motion[0]), math.radians(course), room
            near = math.hypot(dx + (wp.motion[1] * math.sin(a) - kn * math.sin(b)) * hours,
                              dy + (wp.motion[1] * math.cos(a) - kn * math.cos(b)) * hours)
        return near, hours

    def _to_meeting(self) -> bool:
        """Håller vi en möteskurs (`kurs mot <plats>`) och har mötet, eller närmaste passagen, framför oss?"""
        s, head = self.ship, self.heading_for
        wp = self.game.knowledge.waypoints.get(head[0]) if head is not None else None
        if not self._moves(wp) or s.ordered_astern or s.ordered_speed < 1 or abs(angle_diff(s.ordered_course, head[1])) >= 0.5:
            return False
        near, hours = self._passage(wp, s.ordered_course, s.ordered_speed)
        return 0 < hours <= MEET_MAX_H and near <= distance(self.est_x, self.est_y, *wp.at(self.now)) - GAIN_NM

    def _way_data(self, way: Meet) -> dict:
        return {"way": way.kind, **({"edge": way.edge, "area": self.game.area_name} if way.edge else {}), **({} if way.kind in (AWAY, LATE) else {"minutes": way.hours * 60, "nearest": way.nearest})}

    def _engine_after(self, o, drive: str, power: bool) -> tuple[str, bool]:
        """Maskineriet (framdrivningen, och om reaktorn är i drift) när ordern `o` på raden är verkställd. En nekad turbin ändrar inget."""
        match o:
            case SetPropulsion(mode=mode) if mode == "electric" or power and not self.own.turbine_fire:
                return mode, power
            case ReactorOrder(action="stop") if power:
                return "electric", False
        return drive, power

    def _speed_taken(self, o: SetSpeed, drive: str, power: bool) -> bool:
        """Tar maskinen farten på det maskineriet, eller nekas den (`nav.limit`)?"""
        if not o.astern:
            return o.speed <= self.own.max_speed_on(drive, power)
        limit = self.own.max_astern_speed_on(drive, power)
        return limit > 0 and (o.level is not None or 0 < o.speed <= limit)

    def _meet_speed(self) -> tuple[float, bool]:
        """Farten mötet räknas i, och om den är antagen: den beordrade, eller den som står efter på samma rad; ligger vi stilla (eller
        backar) farten navigatören själv skulle föreslå."""
        s, own = self.ship, self.own
        kn, drive, power = 0.0 if s.ordered_astern else s.ordered_speed, own.sys.propulsion, own.power
        for o in self.game.rest_of_line():
            drive, power = self._engine_after(o, drive, power)
            if isinstance(o, SetSpeed) and self._speed_taken(o, drive, power):      # en fart vi inte orkar nekas: den gamla gäller
                kn = 0.0 if o.astern else o.speed
        kn = min(kn, own.max_speed_on(drive, power))
        return (kn, False) if kn >= 1 else (float(STILL_KN), True)

    def way_to(self, name: str) -> Meet | None:
        """Vägen `kurs mot <plats>` ger nu mot ett mål som går. None: en fast plats, eller ingen."""
        wp = self.game.knowledge.waypoints.get(name)
        return self._way(wp, self._meet_speed()[0]) if self._moves(wp) else None

    def course_to(self, name: str) -> int | None:
        """Kursen `kurs mot <plats>` ger nu: mötet med ett mål som går, annars bäringen dit."""
        wp = self.game.knowledge.waypoints.get(name)
        if wp is None:
            return None
        way = self.way_to(name)
        return way.course if way is not None else round(bearing_to(self.est_x, self.est_y, *wp.at(self.now))) % 360

    def _meet_again(self) -> None:
        """Kaptenen ändrade farten medan vi håller möteskursen: räkna om den, och säg den nya om den flyttat sig. Aldrig när han beordrat
        en annan kurs (`on_order` glömmer då mötet), när något annat styr, under jakten eller med en torped i vattnet, och aldrig när vi
        är framme eller mötet har varit: då lyssnar han, och kursen ligger. Finns inget möte i den nya farten säger navigatören det, och
        vi håller kursen."""
        if not self._meet_due:
            return
        self._meet_due = False
        if self._meet is None:
            return
        (name, kn, kind), s, k = self._meet, self.ship, self.game.knowledge
        wp = k.waypoints.get(name)
        if k.hunted(self.now) or k.torpedo_alarm(self.now) or not self._moves(wp) or self.steer is not None or self.vak is not None \
                or s.ordered_astern or self.heading_for is None or self.heading_for[0] != name \
                or abs(angle_diff(s.ordered_course, self.heading_for[1])) >= 0.5:
            self._meet = None
            return
        near = distance(self.est_x, self.est_y, *wp.at(self.now))
        if near <= THERE_NM or kn >= 1 and kind not in (AWAY, LATE) and self._passage(wp, s.ordered_course, kn)[1] <= 0:
            self._meet = None
            return
        v = s.ordered_speed
        if v < 1:
            self._meet = (name, 0.0, kind)      # stopp: kursen väntar på farten
            return
        if abs(v - kn) < 0.5:
            return
        way = self._way(wp, v)
        held = way.kind in (AWAY, LATE)         # inget möte att gira till
        turned = not held and abs(angle_diff(way.course, s.ordered_course)) >= MEET_TOLD_DEG
        self._meet = (name, v, way.kind)
        if not turned and way.kind == kind:
            return
        wx, wy = wp.at(self.now)
        if not held:
            self.course_set_t = self.now
            s.order_course(way.course)
            self.heading_for = (name, way.course)
        self.say("nav.steer.speed", {"name": name, "course": round(s.ordered_course) % 360, **({"held": True} if held else {}), "bearing": bearing_to(self.est_x, self.est_y, wx, wy),
                                     "range": distance(self.est_x, self.est_y, wx, wy), "speed": v,
                                     "sigma": wp.sigma(self.now) + self.uncertainty(), **self._way_data(way)})

    def _chart_has_bank(self) -> bool:
        from ...seabed import Bank
        chart = self.game.knowledge.bathymetry
        return chart is not None and any(isinstance(f, Bank) for f in chart.features)

    def _steer_to_bank(self) -> None:
        """Kurs mot närmaste vatten där kortet visar botten grundare än provdjupet (att lägga sig på)."""
        chart = self.game.knowledge.bathymetry
        here = float(chart.depth_at(self.est_x, self.est_y))
        if BANK_MIN_M <= here <= BANK_MAX_M:
            self.say("nav.steer.bank_here", {"depth": round(here, -1)}, kind="ack")
            return
        dist = np.arange(0.1, BANK_LOOK_NM + 0.01, 0.1)
        best = None
        for c in range(0, 360, 5):
            b = math.radians(c)
            z = chart.depths(self.est_x + dist * math.sin(b), self.est_y + dist * math.cos(b))
            ok = np.nonzero((z >= BANK_MIN_M) & (z <= BANK_MAX_M))[0]
            if len(ok) and (best is None or dist[ok[0]] < best[0]):
                best = (float(dist[ok[0]]), c, float(z[ok[0]]))
        if best is None:
            self.say("nav.steer.none", {"name": "banken", "known": sorted(self.game.knowledge.waypoints)})
            return
        d, c, z = best
        self.vak = None
        self.steer = None
        self.course_set_t = self.now
        self.ship.order_course(c)
        self.say("nav.steer.bank", {"course": c, "range": d, "depth": round(z, -1),
                                    "sigma": self.uncertainty(), **self._lying()}, kind="ack")
