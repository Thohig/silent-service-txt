"""Stabens uppdrag i Firth of Clyde (9.4): väntläget vid Polarisbåtens väg, och fixen vid fyrarna.

**Väntläget.** Staben säger var Polarisbåten väntas passera, när, och med vilken kurs (`Knowledge.task_place`, ett läge med
tid i framtiden). Navigatören lägger väntläget `RECORD_SIDE_NM` vid sidan av den vägen där kortet visar djupt vatten, på vår
sida om det går, och föreslår `väntläget` genast. Farten dit räknas ur tiden som är kvar, aldrig så att propellern kaviterar.
Handprovet 2026-12-20: utan väntläge var vi 4,6–18 nm bort och hörde den aldrig i 6 av 8 spel.

**Fyrarna.** På platsen staben gett föreslår navigatören periskopdjup och `fix`; radion föreslår rapporten.

Allt ur kunskapen (kortet, besticket, telegrammet). Del av NavigationStation (station.py)."""
from __future__ import annotations

import math

from ...advice import Level
from ...events import TasksOrdered
from ...geo import distance, norm360
from ...knowledge import Waypoint
from ...ownship import PERISCOPE_DEPTH
from .tasks import Wait

RECORD_SIDE_NM = 0.7            # så långt vid sidan av vägen: gott ljud från 2 nm före till 2 nm efter (~16 min i 10 knop)
RECORD_ALONG_NM = (0.0, -0.5, 0.5, -1.0, 1.0, -2.0, 2.0)    # går det inte tvärs platsen: så långt längs vägen
RECORD_MIN_DEPTH_M = 60.0       # kortets djup i väntläget
RECORD_DEPTH_M = 50             # över skiktet
RECORD_READY_S = 25 * 60        # så långt före ska djupet och driften vara rätta
RECORD_FIX_S = 600          # så lång tid tar en fix, upp och ned igen
RECORD_DEPTH_OFF_M = 5          # så nära `RECORD_DEPTH_M` duger
RECORD_EARLY_S = 600            # framme så långt före
RECORD_QUIET_KN = 5.0           # hinner vi i den farten går vi på smygmotorn
RECORD_MAX_KN = 7.0             # på turbinen, under kavitationen på `RECORD_DEPTH_M`
RECORD_NEAR_NM = 0.3
RECORD_HOLD_NM = 0.3            # så långt får vi driva från väntläget …
RECORD_STAY_S = 20 * 60         # … och så långt före ligger vi kvar hur det än är
RECORD_SUGGEST_S = 300
RECORD_LATE_S = 45 * 60         # inte hörd så långt efter den väntade tiden: den har gått förbi
RECORD_GIVE_UP_S = 60 * 60      # … och hörd men inte inspelad
RECORD_CLASS = "Polaris"
LIGHTS_AT_NM = 1.5              # så nära platsen räknas som framme
LIGHTS_KN = 6                   # periskopet uppe högst i den farten
LIGHTS_SUGGEST_S = 600
LIGHTS_UP_S = 900               # upp igen: radarn driver oss ofta ned, och då är samma förslag var tionde minut tjat
LIGHTS_NEED = 2                 # så många fyrar vill staben ha
LIGHTS_NEAR_NM = 4.0            # … från högst så långt från platsen, utöver lägets osäkerhet (staben räknar likadant, `uppdrag.py`)


class StaffTaskMixin:
    """Del av NavigationStation: väntläget vid Polarisbåtens väg och fyrarna."""
    # i klassen: ett hav sparat före 9.4 har dem inte
    _record_steer = False           # styr vi till väntläget vid Polarisbåtens väg?
    # senaste fixen på fyrar: (tid, fyrarna som lyste, besticket efter den: x, y och osäkerhet)
    light_fix: tuple[int, tuple[str, ...], tuple[float, float, float]] | None = None

    # --- väntläget -----------------------------------------------------------------
    def _record_place(self) -> Waypoint | None:
        """Där staben väntar Polarisbåten, medan inspelningen gäller. Scenariernas inspelning har ingen sådan plats."""
        k = self.game.knowledge
        if "inspelning" not in k.order_tasks or k.task_place is None:
            return None
        wp = k.waypoints.get(k.task_place)
        return wp if wp is not None and wp.motion is not None else None

    def _record_wait_point(self) -> tuple[float, float, float] | None:
        wp, chart = self._record_place(), self.game.knowledge.bathymetry
        if wp is None or chart is None:
            return None
        c = math.radians(wp.motion[0])
        ux, uy = math.sin(c), math.cos(c)
        nx, ny = uy, -ux
        side = 1.0 if (self.est_x - wp.x) * nx + (self.est_y - wp.y) * ny >= 0 else -1.0
        for sd in (side, -side):
            for along in RECORD_ALONG_NM:
                x = wp.x + along * ux + sd * RECORD_SIDE_NM * nx
                y = wp.y + along * uy + sd * RECORD_SIDE_NM * ny
                if float(chart.depth_at(x, y)) >= RECORD_MIN_DEPTH_M and self.path_clear(x, y):
                    return x, y, wp.sigma0
        return None

    def _polaris_held(self) -> bool:
        return any(t.held and RECORD_CLASS in t.classification for t in self.game.knowledge.tracks.values())

    def expects_target(self) -> bool:
        """Ligger vi i (eller går vi till) väntläget och målet är på väg hit? Då låter sonar det komma till oss."""
        wp = self._record_place()
        return wp is not None and isinstance(self.steer, Wait) and self.now < wp.t

    def _record_near(self) -> bool:
        """Kommer Polarisbåten snart, eller hör vi den redan? Då är det bandet som gäller: inte upp på periskopdjup för en fix som
        en minut senare avbryts av djupet där sonar hör den (`_record_ready`)."""
        wp = self._record_place()
        return wp is not None and (wp.t - self.now <= RECORD_READY_S + RECORD_FIX_S or self._polaris_held())

    def _record_watch(self, new: bool = False) -> None:
        """Föreslå väntläget medan Polarisbåten är på väg; när den borde ha gått förbi gäller patrullen igen."""
        wp, k = self._record_place(), self.game.knowledge
        if wp is None:
            if isinstance(self.steer, Wait) and self._record_steer:
                self.steer, self._record_steer = None, False        # bandet är klart, eller staben har gett en ny order
            return
        self._record_steer = isinstance(self.steer, Wait)
        late = self.now - wp.t
        if late >= RECORD_GIVE_UP_S or late >= RECORD_LATE_S and not self._polaris_held():
            self.say("nav.record.gone", {"clock": self.game.clock_str(wp.t)[:5]})
            self.game.bus.publish(TasksOrdered(self.now, ("patrull",), "navigatören"))
            return
        if self._record_steer and -RECORD_READY_S <= late < 0:
            self._record_ready()
        if self.steer is not None or late >= 0 or k.hunted(self.now) or self._polaris_held():
            return
        p = self._publish_wait_point()
        if p is None:
            return
        r = distance(self.est_x, self.est_y, *p)
        if r < RECORD_NEAR_NM:
            return
        quiet = r / RECORD_QUIET_KN * 3600.0 <= -late - RECORD_EARLY_S
        self.suggest("record_wait", "nav.suggest.record_wait",
                     {"range": r, "side": RECORD_SIDE_NM, "minutes": round(-late / 60), "quiet": quiet,
                      "depth": RECORD_DEPTH_M},
                     order=f"{'smygmotor' if quiet else 'turbin'}, djup {RECORD_DEPTH_M}, väntläget",
                     cooldown=0 if new else RECORD_SUGGEST_S, level=Level.MISSION)

    def _record_speed(self, d: float) -> float:
        """Farten dit: i tid, tyst, och aldrig så att propellern kaviterar."""
        wp = self._record_place()
        left = max(60.0, wp.t - RECORD_EARLY_S - self.now)
        most = min(RECORD_MAX_KN, 5.0 + self.ship.depth / 25.0, self.own.max_speed())
        return min(most, max(4.0, math.ceil(d / left * 3600.0)))

    def _record_hold(self, task: Wait, d: float) -> None:
        """Håll läget med fören mot dess väg: då kommer, passerar och går den förut, aldrig i döda sektorn akterut (utan det
        hörde vi den inte alls de sista tio minuterna före passagen). Driver vi för långt går vi tillbaka, men inte när den är nära."""
        wp = self._record_place()
        near = self.now >= wp.t - RECORD_STAY_S
        task.back = not near and d > (RECORD_HOLD_NM / 3 if task.back else RECORD_HOLD_NM)
        if task.back:
            self._order_ahead(3.0)          # kursen mot platsen har `_wait_step` satt
            return
        c = math.radians(wp.motion[0])
        right = (self.est_x - wp.x) * math.cos(c) - (self.est_y - wp.y) * math.sin(c) > 0      # vi ligger till höger om vägen
        self.ship.order_course(round(norm360(wp.motion[0] + (-90.0 if right else 90.0))) % 360)
        self._order_ahead(1.0)

    def _record_arrived(self) -> None:
        wp = self._record_place()
        self.say("nav.record.arrived", {"minutes": max(0, round((wp.t - self.now) / 60)), "sigma": self.uncertainty()})
        self._record_ready()

    def _record_ready(self) -> None:
        """I väntläget, eller nästan, och den kommer snart: smygmotorn och djupet där sonar hör den bäst. Radarn kan ha drivit
        oss under skiktet (frö 2: band på 6 av 10 minuter), eller en fix hållit oss uppe vid ytan."""
        s, k = self.ship, self.game.knowledge
        deep = s.ordered_depth >= RECORD_DEPTH_M + RECORD_DEPTH_OFF_M
        shallow = s.ordered_depth <= PERISCOPE_DEPTH and "fix" not in self.tasks
        turbine = self.own.sys.propulsion == "turbine" and self.steer.arrived
        if k.hunted(self.now) or not (deep or shallow or turbine):
            return
        parts = (["smygmotor"] if turbine else []) + ([f"djup {RECORD_DEPTH_M}"] if deep or shallow else [])
        self.suggest("record_ready", "nav.suggest.record_ready",
                     {"creep": turbine, "depth": RECORD_DEPTH_M if deep or shallow else None},
                     order=", ".join(parts), cooldown=RECORD_SUGGEST_S, level=Level.MISSION, follows="nav.suggest.record")

    # --- fyrarna -------------------------------------------------------------------
    def _lights_watch(self) -> None:
        """Framme vid stabens plats: upp på periskopdjup och fix på fyrarna."""
        k = self.game.knowledge
        if "fyrar" not in k.order_tasks or k.task_place is None or k.hunted(self.now) or "fix" in self.tasks \
                or self.lights_done():
            return
        wp, s = k.waypoints.get(k.task_place), self.ship
        if wp is None or distance(self.est_x, self.est_y, wp.x, wp.y) > LIGHTS_AT_NM or self.lights_expected() is None:
            return
        slow = f"fart {LIGHTS_KN - 2}, " if s.ordered_speed > LIGHTS_KN else ""
        up = s.depth > PERISCOPE_DEPTH + 0.5
        if up and s.ordered_depth <= PERISCOPE_DEPTH:
            return                          # på väg upp
        self.suggest("lights_up" if up else "lights_fix", "nav.suggest.lights", {"up": up},
                     order=slow + ("periskopdjup" if up else "fix"),
                     cooldown=LIGHTS_UP_S if up else LIGHTS_SUGGEST_S, level=Level.MISSION, needed=True,
                     follows="nav.suggest.lights")

    def lights_done(self) -> bool:
        """Har vi sedan ordern en fix på så många fyrar som staben vill ha, tagen vid stabens plats? Fyrarna syns långt: en fix
        redan där ordern kom duger inte."""
        return len(self.lights_seen()) >= LIGHTS_NEED and self.near_lights_place(self.light_fix[2])

    def near_lights_place(self, position: tuple[float, float, float]) -> bool:
        """Är läget (x, y, osäkerhet) så nära platsen i ordern att staben godtar en rapport därifrån?"""
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        return wp is not None and distance(*position[:2], wp.x, wp.y) <= LIGHTS_NEAR_NM + position[2]

    def lights_seen(self) -> tuple[str, ...]:
        """Fyrarna i den senaste fixen sedan ordern att se efter dem; annars inga."""
        k, fix = self.game.knowledge, self.light_fix
        return fix[1] if "fyrar" in k.order_tasks and fix is not None and fix[0] >= k.order_tasks_t else ()
