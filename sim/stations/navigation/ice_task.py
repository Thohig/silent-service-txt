"""Stabens uppdrag under packisen (9.5): till platsen i ordern, upp genom en råk där, och rapporten.

Staben säger var isflyget sett råkar (`Knowledge.task_place`). Navigatören föreslår `sök råk`: han tar oss dit på djupet under
isens kölar och går sedan i en vidgande spiral runt platsen medan isekolodet letar. Under en öppning föreslår han att stoppa
(`vak`), och när skrovet ryms ytläge (`ice.py`, som vid drivstationen). Radion föreslår rapporten (`radio/sending.py`), som säger
hur isen såg ut (`ice_word`). Duger inte läget, därför att en fix flyttat besticket, säger han det och föreslår att leta närmare.

Allt ur kunskapen (telegrammet, besticket, isekolodet) och ur egen båts djup. Del av NavigationStation (station.py)."""
from __future__ import annotations

import math
import statistics

from ...advice import ANY, Level
from ...acoustics import cavitation_speed
from ...dispatch import ICE_REPORT_NM, at_ice_place
from ...geo import bearing_to, distance
from ...icemap import BREAKABLE_M, Opening, thickness_words
from ...knowledge import Waypoint
from ...orders import split_orders
from ...ownship import PERISCOPE_DEPTH
from ...reports import Quality
from .common import SAFE_ICE_DEPTH, GoToOpening, SetCourse, TurnBy
from .tasks import Lead

LEAD_ORDER = "råken"
LEAD_SEARCH_NM = 0.3            # så nära är vi framme …
LEAD_CENTER_NM = 0.05           # … och så nära går vi innan spiralen börjar: råken är troligast just där
LEAD_KN = 6.0                   # dit: fortare hör sonar dåligt, aldrig så att propellern kaviterar …
LEAD_QUIET_KN = 5.0             # … och med ett hot i plottet så här
LEAD_SLOW_KN = 3.0              # tills vi är djupt nog för isens kölar
LEAD_DEEP_M = 45.0
LEAD_SUGGEST_S = 600
LEAD_STILL_S = 120              # ligger vi stilla utan råk (isen drev in över oss): tidigare
LEAD_STOP_S = 180               # en öppning till: tidigast så länge efter förra förslaget att stoppa
LEAD_SPIRAL_KN = 5.0
LEAD_GROW_NM_PER_H = 1.2        # besticket är osäkrare än drivstationens generator: spiralen vidgas fortare än runt den
LEAD_ROUND_S = 45 * 60          # ett varv ut till spiralens kant
LEAD_MIN_M = 150.0              # så lång ska råken vara: skrovet är 107 m, och isen driver medan vi stiger
LEAD_RESUME_S = 40              # så länge ligger vi stilla efter en råk som inte höll
LEAD_NOISE_M = 0.3              # isekolodets fel …
LEAD_THICK_N = 3                # … så många för tjocka lodningar i rad är det isen och inte felet
LEAD_LATE_S = 60                # en sändning som började i tid hinner klart innan vi säger att tiden gått ut
LEAD_OWN_COURSE_S = 300         # efter kaptenens egen kurs
LEAD_MASTS_S = 600              # så länge på periskopdjup (en fix, sambandstiden) innan vi föreslår att gå vidare
LEAD_FIX_SIGMA_NM = 0.8         # på periskopdjup: så osäkert besticket får vara innan fixen går före ordern dit (`fix_now`) …
LEAD_FIX_WAIT_S = 120           # … och så länge väntar vi på svaret om den
LEAD_UP_S = 600                 # stoppa, ytläge, rapporten: så mycket tid måste finnas kvar när vi är framme
LEAD_NARROW_S = 120             # efter "för smal": inget nytt stopp strax intill
LEAD_AROUND_M = 1.0             # tjockare is än så är isen runt råken


class LeadMixin:
    """Del av NavigationStation: upp genom isen vid platsen i ordern."""
    # i klassen: ett hav sparat före 9.5 har den inte
    ice_up: tuple[int, str] | None = None       # när vi senast låg uppe genom isen vid platsen, och hur isen såg ut

    _lead_thick_n: int = -1                     # lodningar i rad som är för tjocka; −1: larmet är givet (eller ingen råk än)
    _lead_masts_t: int = 0                      # då vi senast inte låg på periskopdjup
    _lead_wait_t: int | None = None             # ordern kom medan fixen på periskopdjup väntade: vi föreslår vägen efter den
    _lead_short_t: int | None = None            # ordern vars tid vi sagt inte räcker
    _lead_late_t: int | None = None             # ordern vars klockslag vi sagt har gått

    def lead_place(self) -> Waypoint | None:
        """Platsen där staben vill ha oss upp genom isen, medan ordern gäller."""
        k = self.game.knowledge
        return k.waypoints.get(k.task_place) if LEAD_ORDER in k.order_tasks and k.task_place is not None else None

    def lead_late(self) -> bool:
        """Klockslaget i ordern har gått: staben räknar inte med rapporten längre."""
        wp = self.lead_place()
        return wp is not None and self.now > wp.t

    def near_lead_place(self, position: tuple[float, float, float]) -> bool:
        """Godtar staben en rapport från läget (x, y, osäkerhet)? Samma villkor som staben räknar med."""
        wp = self.lead_place()
        return wp is not None and at_ice_place(position, (wp.x, wp.y))

    def _lead_range(self) -> float | None:
        wp = self.lead_place()
        return None if wp is None else distance(self.est_x, self.est_y, wp.x, wp.y)

    def lead_here(self) -> str:
        """Platsens namn om en öppning här är värd ett ytläge för stabens skull, annars tomt."""
        return self.lead_place().name if self._near_lead() and not self.lead_late() else ""

    def _near_lead(self) -> bool:
        """Godtar staben en rapport härifrån? Ett villkor för allt ombord: stoppet, ytläget, rapporten."""
        return self.near_lead_place((self.est_x, self.est_y, self.uncertainty()))

    def _lead_closing(self, thickest: float, high: bool) -> bool:
        """Driver tjock is in över råken vid platsen? En lodning kan slå fel på ett par decimeter: tydligt för tjockt, eller några i rad."""
        if thickest <= BREAKABLE_M:
            self._lead_thick_n = 0
            return False
        if self._lead_thick_n < 0:
            return False                    # redan sagt
        self._lead_thick_n += 1
        if not high or thickest <= BREAKABLE_M + LEAD_NOISE_M and self._lead_thick_n < LEAD_THICK_N:
            return False
        self._lead_thick_n = -1
        return True

    def _under_lead(self) -> bool:
        """Ligger vi stilla under en råk vid platsen, med hela skrovet under den?"""
        latest = self.icemap.latest(self.now)
        return bool(self.lead_here()) and self.vak is None and not self.own.surfaced and self.ship.ordered_speed == 0 \
            and self.ship.speed < 0.5 and latest is not None and latest.usable and self.hull_clear()

    def ice_word(self) -> str:
        """Till rapporten: råken vi gick upp i och isen runt om. Tomt om vi inte varit uppe vid platsen sedan ordern."""
        k = self.game.knowledge
        return self.ice_up[1] if LEAD_ORDER in k.order_tasks and self.ice_up is not None and self.ice_up[0] >= k.order_tasks_t else ""

    def _lead_watch(self) -> None:
        """Ligger vi uppe i råken vid platsen? Då kan rapporten säga hur isen är. Under en öppning på vägen: föreslå att stoppa."""
        if self.lead_place() is None or self.lead_late():
            return
        if self.own.surfaced:
            if self._near_lead():
                self.ice_up = (self.now, self._ice_words())
            return
        cur = self.opening_now()
        if cur is None or cur.length_m < LEAD_MIN_M or not self.lead_here() or self.now - self._narrow_station_t < LEAD_NARROW_S \
                or cur.no in self._narrow_at_station \
                or self.game.knowledge.hunted(self.now) or self.ship.ordered_depth <= PERISCOPE_DEPTH:
            return
        self.suggest("lead_stop", "nav.suggest.lead_stop", {"kind": thickness_words(self.icemap.latest(self.now).thickness)},
                     order="vak", cooldown=LEAD_STOP_S, level=Level.MISSION, follows="nav.")

    def _ice_words(self) -> str:
        cur = self.icemap.current
        lead = thickness_words(cur.thickest) if cur is not None else "öppet vatten"
        around = [o.thickness for o in self.icemap.soundings if o.thickness > LEAD_AROUND_M]
        return lead + (f", isen runt om cirka {statistics.median(around):.0f} meter" if around else "")

    def _lead_advice(self, new: bool = False) -> None:
        """Dit, eller tillbaka dit, så länge staben väntar på rapporten."""
        k, s, r = self.game.knowledge, self.ship, self._lead_range()
        if self.lead_late():
            if self._lead_late_t != k.order_tasks_t and self.now > self.lead_place().t + LEAD_LATE_S:        # en gång per order; staben ger en ny vid nästa sambandstillfälle
                self._lead_late_t = k.order_tasks_t
                self.say("nav.lead.late", {"clock": self.game.clock_str(self.lead_place().t)[:5]})
                if isinstance(self.steer, Lead):
                    self.steer = None
            return
        if self._lead_too_far(r):
            return
        if self._lead_waits_for_fix(new):
            return
        new = new or self._lead_wait_t is not None
        up, outside = s.ordered_depth <= PERISCOPE_DEPTH, False
        if not up or self.own.surfaced or s.ordered_depth < 5:
            self._lead_masts_t = self.now
        idle = self.now - self._lead_masts_t >= LEAD_MASTS_S and not self._radio_waiting()     # klara med masterna
        busy = self.steer is not None and not (isinstance(self.steer, Lead) and (self.own.surfaced or idle))
        if r is None or busy or self.vak is not None or k.hunted(self.now) or "fix" in self.tasks \
                or not new and (self.game.queue.has_kind("suggest") or self.game.active_suggestion() is not None):
            return
        self._lead_wait_t = None
        if self.own.surfaced and self._near_lead():
            return                          # uppe vid platsen: rapporten är radions sak
        if self._under_lead():
            # råken räcker: ytläget är det som återstår (kaptenen sa nej, eller periskopdjup). Inte iväg från den
            latest = self.icemap.latest(self.now)
            if s.ordered_depth >= 5:
                # isen drev in medan vi steg och är borta igen: det var inte kaptenens nej
                closed = self._suggested.get("ice_closing", -1) > self._suggested.get("vak_up", -1)
                self.suggest("vak_up", "nav.suggest.up",
                             {"kind": thickness_words(latest.thickness), "open": latest.open, "station": True, "place": True},
                             order="ytläge", cooldown=0 if new else LEAD_STILL_S if closed else LEAD_SUGGEST_S,
                             level=Level.MISSION, follows=ANY)
            return
        if not new and self.course_set_t and self.now - self.course_set_t < LEAD_OWN_COURSE_S:
            return                          # kaptenen styr själv just nu
        if self._radio_listens():
            return                          # "djup 60, sök råk" medan radion lyssnade på sitt eget råd: hans besked först
        if up and not new and not idle:
            # uppe: vänta på rapporten, eller på fixen som visar var vi är; duger inte läget går vi ned och letar närmare
            if not self.own.surfaced or self._near_lead():
                return
            outside = r <= 2 * ICE_REPORT_NM
        wp = self.lead_place()
        depth = SAFE_ICE_DEPTH if s.ordered_depth < SAFE_ICE_DEPTH else None
        # isen drev in över oss: snart. Har kaptenen svarat nej, eller stoppat själv, får det stå som i fart
        drifted = s.speed < 0.3 and not up and self.game.last_command_t <= self._suggested.get("lead", 0)
        self.suggest("lead", "nav.suggest.lead",
                     {"range": r, "course": bearing_to(self.est_x, self.est_y, wp.x, wp.y), "here": r <= LEAD_SEARCH_NM, "depth": depth,
                      **({"outside": True} if outside else {})},
                     order=(f"djup {depth}, " if depth else "") + "sök råk", cooldown=0 if new else LEAD_STILL_S if drifted else LEAD_SUGGEST_S,
                     level=Level.MISSION, follows=("nav.", "radio."))

    def _lead_too_far(self, r: float | None) -> bool:
        """Hinner vi omöjligt fram, upp och sända före klockslaget? Sägs en gång per order, och då föreslår vi inte vägen."""
        k = self.game.knowledge
        if r is None or self._near_lead():
            return False
        s, left = self.ship, self.lead_place().t - self.now
        kn = LEAD_KN if s.astern else max(LEAD_KN, s.ordered_speed)
        need = self._lead_need(r, kn)
        if need <= left:
            return False
        if self._lead_short_t != k.order_tasks_t:
            self._lead_short_t = k.order_tasks_t
            self.say("nav.lead.short", {"range": r, "speed": kn, "need": math.ceil(need / 60), "left": max(0, int(left // 60)),
                                          **self._lead_faster(r, left)})
        return True

    @staticmethod
    def _lead_need(r: float, kn: float) -> float:
        """Sekunder till platsens kant i `kn` knop, och upp med rapporten."""
        return max(0.0, r - ICE_REPORT_NM) / kn * 3600 + LEAD_UP_S

    def _lead_faster(self, r: float, left: float) -> dict:
        """Farten som räcker, om båten kan gå så fort nu."""
        if left <= LEAD_UP_S:
            return {}
        kn = math.ceil((r - ICE_REPORT_NM) / (left - LEAD_UP_S) * 3600 + 0.5)
        return {"faster": kn} if kn <= self.own.max_speed() else {}

    def _lead_waits_for_fix(self, new: bool) -> bool:
        """Kom ordern på periskopdjup medan besticket är osäkert är fixen först: ett förslag om vägen skulle tränga undan den."""
        s = self.ship
        fixing = "fix" in self.tasks
        if new:
            self._lead_wait_t = None
            if fixing or s.ordered_depth <= PERISCOPE_DEPTH and s.depth <= PERISCOPE_DEPTH + 1 and s.speed <= 7 \
                    and self.uncertainty() > LEAD_FIX_SIGMA_NM and self.lights_expected() is not False:
                self._lead_wait_t = self.now
                return True
            return False
        if self._lead_wait_t is None:
            return False
        if fixing:
            return True
        asked = self.game.active_suggestion() is not None or self.game.queue.has_kind("suggest")
        return self.uncertainty() > LEAD_FIX_SIGMA_NM and (asked or self.now - self._lead_wait_t < LEAD_FIX_WAIT_S)

    def _search_lead(self) -> None:
        r, wp = self._lead_range(), self.lead_place()
        if r is None or self.lead_late():
            self.say("nav.lead.none")
            return
        self.vak = None
        self.steer = task = Lead(start_t=self.now)
        s, d = self.ship, {}
        if s.ordered_depth <= PERISCOPE_DEPTH:
            d = {"first": True}             # masterna är uppe, eller vi ligger i ytläge: ingen kurs förrän vi är på väg ned
            task.dive = "order"
        elif s.ordered_depth < LEAD_DEEP_M:
            d = {"slow": LEAD_SLOW_KN, "at": s.ordered_depth}
        self.say("nav.lead.ack", {"range": r, "course": bearing_to(self.est_x, self.est_y, wp.x, wp.y), "here": r <= LEAD_SEARCH_NM, **d},
                 kind="ack")
        if d:
            self.suggest("lead_dive", "nav.suggest.lead_dive", {"depth": SAFE_ICE_DEPTH, **d}, order=f"djup {SAFE_ICE_DEPTH}", cooldown=0,
                         level=Level.MISSION, follows="nav.")
        self._vak_hits = 0
        if self._ice_stop and s.ordered_depth >= LEAD_DEEP_M:
            return                          # isen stoppade oss: vi går när vi är under kölarna
        self._ice_stop = False
        if not task.dive and not self._lead_wait_deep():
            if s.ordered_speed > LEAD_KN and s.depth >= LEAD_DEEP_M and not s.astern and self._lead_need(r, LEAD_KN) > wp.t - self.now:
                task.under_way = True       # kaptenen har satt farten som krävs för att hinna: den gäller
            else:
                self._order_ahead(min(LEAD_SLOW_KN, self.own.max_speed()))
            self._lead_step(task, quiet=True)

    def _lead_speed(self, task: Lead) -> None:
        """Djupt nog: farten dit, eller spiralens. Grundare (kaptenens djup) sakta."""
        s = self.ship
        if s.depth < LEAD_DEEP_M:
            task.under_way = False
            self._order_ahead(min(LEAD_SLOW_KN, self.own.max_speed()))
            return
        task.under_way = True
        most = LEAD_SPIRAL_KN if task.circle is not None else LEAD_QUIET_KN if self.game.knowledge.threat_held() else LEAD_KN
        self._order_ahead(min(most, int(cavitation_speed(s.depth)), self.own.max_speed()))

    def _lead_shallow(self, depth: float) -> bool:
        """Kaptenen tar oss grundare än kölarna medan vi letar: sakta (en högre fart får han beordra efter det)."""
        s = self.ship
        if not isinstance(self.steer, Lead) or self.vak is not None or depth >= LEAD_DEEP_M or s.astern or s.ordered_speed <= LEAD_SLOW_KN:
            return False
        self.steer.under_way = False
        s.order_speed(LEAD_SLOW_KN)
        return True

    def _lead_step(self, task: Lead, quiet: bool = False) -> None:
        r, wp, s = self._lead_range(), self.lead_place(), self.ship
        if r is None:
            self.steer = None               # rapporten är sänd, eller staben har gett en ny order
            return
        if self.game.knowledge.hunted(self.now):
            self.steer = None               # undan går före: vi föreslår platsen igen när de tappat oss
            return
        if self.vak is not None:
            task.still_t, task.tried = self.now, True
            return
        if self._ice_stop or s.ordered_depth <= PERISCOPE_DEPTH:
            task.still_t = self.now
            return
        if task.dive == "order":            # kaptenen tar oss ned: nu går vi
            task.dive = ""
            if self._lead_wait_deep():
                return
            self._order_ahead(min(LEAD_SLOW_KN, self.own.max_speed()))
        if s.ordered_speed == 0 and not quiet:
            # råken höll inte: vidare av oss själva när ingen fråga om en annan väntar
            # (har kaptenen svarat nej eller gett en order sedan dess väntar vi längre)
            wait = LEAD_SUGGEST_S if self.game.last_command_t > task.still_t else LEAD_RESUME_S
            if self.now - task.still_t >= wait and self.game.active_suggestion() is None \
                    and not self.game.queue.has_kind("suggest"):
                task.under_way = False      # grunt: sakta tills vi är under kölarna
                self._order_ahead(min(LEAD_SLOW_KN, self.own.max_speed()))
                self.say("nav.lead.resume", {"here": self._near_lead(), "tried": task.tried})
                task.tried = False
            return
        if not task.under_way and s.ordered_speed > LEAD_SLOW_KN + 0.1:
            task.under_way = True           # kaptenen har satt en högre fart: den gäller
        if not task.under_way and min(s.depth, s.ordered_depth) >= LEAD_DEEP_M:
            self._lead_speed(task)
        if task.circle is None and r > LEAD_CENTER_NM:
            s.order_course(bearing_to(self.est_x, self.est_y, wp.x, wp.y))
            return
        if task.circle is None:
            task.circle, task.circle_t = (wp.x, wp.y), self.now
            if task.under_way:
                self._order_ahead(min(LEAD_SPIRAL_KN, self.own.max_speed()))
            if not quiet and not task.again:
                self.say("nav.lead.search")
        self._steer_circle(task, LEAD_GROW_NM_PER_H)
        if self.now - task.circle_t >= LEAD_ROUND_S:
            task.circle, task.again = None, True    # ytterst: in till mitten och ut igen, isen har drivit under tiden
        self._known_lead()

    def _lead_vetoes(self, order: str) -> bool:
        """Medan vi letar eller ligger i råken vid platsen: ingen annan föreslår att vi stoppar under en råk som är för kort för
        skrovet (fixen och sambandstiden tar vi uppe), eller att vi går därifrån med en kurs. Inte medan fienden har oss."""
        k = self.game.knowledge
        if not self.lead_here() or self.lead_late() or k.hunted(self.now) or k.torpedo_alarm(self.now):
            return False
        parsed = [self.game.registry.parse(p) for p in split_orders(order)]
        if isinstance(self.steer, Lead) and any(isinstance(o, GoToOpening) for o in parsed):
            o = self.icemap.current or self.just_passed_opening() or self.best_opening()
            return o is None or o.length_m < LEAD_MIN_M
        latest = self.icemap.latest(self.now)
        still = self.vak is not None or self.own.surfaced or self.ship.ordered_speed == 0 and latest is not None and latest.usable
        return still and not self.ice_word() and any(isinstance(o, (SetCourse, TurnBy)) for o in parsed)

    def _known_lead(self) -> bool:
        """Isekolodet har redan sett en råk som duger vid platsen: föreslå den hellre än att leta vidare."""
        good = [o for o in self.icemap.candidates(self.now) if not o.active and o.length_m >= LEAD_MIN_M and o.no not in self._narrow_at_station
                and o.quality(self.now) >= Quality.OSAKER and self.near_lead_place((*o.center, self.uncertainty()))]
        if not good or self.game.active_suggestion() is not None or self.game.queue.has_kind("suggest") or self.game.knowledge.hunted(self.now):
            return False
        o = min(good, key=lambda o: distance(self.est_x, self.est_y, *o.center))
        if o is not self.best_opening() and o is not self.just_passed_opening():
            return False                    # `vak` skulle gå någon annanstans
        return self.suggest("lead_known", "nav.vak.next", self.opening_data(o), order="vak", cooldown=LEAD_STOP_S,
                            quality=o.quality(self.now), level=Level.MISSION, follows="nav.")
