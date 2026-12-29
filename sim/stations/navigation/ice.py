"""Under isen: isekolodet, öppningarna (vak) och drivstationen Nord-7."""
from __future__ import annotations

import math

from ...advice import ANY, MASTS_M, Level
from ...events import IceSounded, OpeningNotFound
from ...acoustics import ASTERN_TRANSIENT_MIN_KN
from ...geo import NM_IN_M, angle_diff, bearing_to, distance, norm360
from ...icemap import (
    BREAKABLE_M,
    HULL_HALF_M,
    LONG_OPENING_M,
    MIN_SURFACE_LEN_M,
    OPEN_M,
    IceMap,
    IceSoundingObs,
    Opening,
    describe_opening,
    round_m,
    thickness_words,
)
from ...orders import DeclineSuggestion, Order
from ...ownship import ANTENNA_DEPTH, BRAKE_KN_PER_S, PERISCOPE_DEPTH
from .common import (
    DECEL_M_PER_S2,
    ICE_FIX_SIGMA_NM,
    JUST_PASSED_S,
    VAK_BACK_KN,
    VAK_CENTRED_M,
    VAK_MEASURE_KN,
    REPORT_OPENING_M,
    SAFE_ICE_DEPTH,
    SOUNDER_INTERVAL_S,
    STATION_ARRIVE_NM,
    STATION_NAME,
    STATION_NEAR_NM,
    STATION_OVERHEAD_SE,
    STATION_SEARCH_GROW_NM_PER_H,
    STATION_SEARCH_MAX_NM,
    STATION_SEARCH_R_NM,
    STATION_SEARCH_SPEED,
    VAK_FAST_SPEED,
    VAK_RUN_OUT_M,
    VAK_SLOW_M,
    VAK_SPEED,
    VAK_TIMEOUT_S,
)
from .ice_task import LEAD_DEEP_M
from .tasks import Lead
from .tasks import Station as StationSteer

VAK_TRIES = 2                   # så många gånger lägger vi om mot mitten innan vi tar det vi har
PASSING_S = 300                 # tjock is lodad så nyss: i fart är öppningen ovanför oss en av flera i ett isfält
UP_ASKED_S = 120                # så länge väntar radions förvarning på svaret om vägen upp
SEARCH_KN = 5                   # sök vidare efter en öppning, under kölarna (frasens fart när inget annat sägs)
SEARCH_WAIT_S = 3600            # så länge väntar vägen ned från flytkabelns djup på att radion blir klar
NARROW_STATION_S = 600          # så länge efter "för smal vid stationen" föreslås inget nytt stopp där



SMOKE_VENT_FIRST = 0.15    # så mycket rök: masterna upp och ventilera före ytläget vid stationen
STILL_S = 90                    # så länge ligger båten still under isen innan vi föreslår fart …
STILL_KN = 5                    # … så här fort
STILL_SLOW_KN = 3               # … grundare än kölarna, eller på posten
STILL_DEPTH_M = 25.0            # grundare ligger vi uppe vid masterna
STILL_NEAR_NM = 2.0             # så nära posten är vi framme
STILL_NO_S = 1800               # efter kaptenens nej
ICE_NO_S = 600                  # så länge får kaptenens nej efter en stöt stå innan vi föreslår att gå vidare


class IceMixin:
    """Del av NavigationStation (station.py)."""
    # i klassen: ett hav sparat före rättelsen har dem inte
    _vak_hits: int = 0                          # iskölar som stoppat oss på väg till öppningen
    _ice_hit_t: int = -1                        # stöten i isen som redan är sedd
    _still_t: int | None = None                 # då båten blev liggande still under isen (`_still_watch`)
    _still_order: str = ""                      # förslaget om farten
    _still_no_t: int = -10**9
    _own_stop: bool = False                     # kaptenen har själv beordrat fart 0
    _ice_shallow_t: int = -1                    # stöten som djup 60 hjälper mot (djupare: `_unstick_watch`)
    _ice_no_t: int = -10**9                     # kaptenens nej till djup 60 (eller ett eget djup) efter stöten
    _ice_to: float = SAFE_ICE_DEPTH             # … så här djupt (eller kaptenens eget djup, minst `LEAD_DEEP_M`)
    _task_dive: str | None = None               # uppgiften vars kurs vi föreslår när vi är under kölarna
    _ice_stop: bool = False                     # stoppade av isen: det som pågår väntar tills vi är under kölarna

    @property
    def icemap(self) -> IceMap:
        return self.game.knowledge.ice

    def under_ice(self) -> bool:
        return self.icemap.under_ice(self.now)

    def ice_passing(self) -> bool:
        """I världen: går vi fram under ett isfält, eller letar vi en råk i det? Då är öppningen ovanför oss förbi innan masterna är uppe: vägen
        är `vak`, inte periskopdjup. Är de redan uppe är det ingen fråga."""
        if not self.in_world or self.ship.depth <= ANTENNA_DEPTH + 0.5 and self.masts_free:
            return False
        return self.goal == "lead" or self.ship.speed >= 0.5 and any(
            not o.usable for o in reversed(self.icemap.soundings) if self.now - o.t <= PASSING_S)

    def up_asked(self) -> bool:
        """I världen: har navigatören nyss bett om vägen upp ur öppningen vi ligger stilla under? Där uppe hör radion staben också."""
        return self.in_world and self.now - self._suggested.get("vak_up", -10**9) < UP_ASKED_S and self.ship.speed < 0.5

    def best_opening(self) -> Opening | None:
        return self.icemap.best(self.now, self.est_x, self.est_y)

    def opening_now(self) -> Opening | None:
        """Ligger vi under en öppning just nu, i fart, utan att redan vara på väg dit?"""
        if self.vak is not None or self.ship.speed < 0.5:
            return None
        latest = self.icemap.latest(self.now)
        if latest is None or not latest.usable:
            return None
        cur = self.icemap.current
        # öppet vatten räcker för masterna; nyis måste vara lång nog att bryta igenom
        if cur is None or not (cur.open or cur.length_m >= MIN_SURFACE_LEN_M):
            return None
        return cur

    def opening_data(self, o: Opening) -> dict:
        return describe_opening(o, self.now, self.est_x, self.est_y)

    # --- isen -----------------------------------------------------------------------
    def _sound_ice(self) -> None:
        """Isekolodet: en sensor, läser isen rakt ovanför och publicerar lodningen."""
        ice = self.world.env.ice
        if ice is None or self.now < self._next_sound:
            return
        self._next_sound = self.now + SOUNDER_INTERVAL_S
        s, rng = self.ship, self.rng
        skill = self.member.effective_skill()
        t_true = ice.thickness_at(s.x, s.y)
        if t_true < OPEN_M:
            t, d = 0.0, 0.0
        else:
            t = max(0.1, t_true + rng.gauss(0, 0.1 + 0.15 * (1 - skill)))
            d = max(0.8 * t, ice.draft_at(s.x, s.y) + rng.gauss(0, 0.5))
        # isekolodet för och akter: ryms hela skrovet under en öppning (inte i isens karta)
        ends = []
        for sgn in (1, -1):
            hx = s.x + sgn * math.sin(math.radians(s.course)) * HULL_HALF_M / NM_IN_M
            hy = s.y + sgn * math.cos(math.radians(s.course)) * HULL_HALF_M / NM_IN_M
            te = ice.thickness_at(hx, hy)
            ends.append(0.0 if te < OPEN_M else max(0.1, te + rng.gauss(0, 0.1 + 0.15 * (1 - skill))))
        self._hull_ice = (self.now, ends[0], ends[1])
        before = self.icemap.current
        obs = IceSoundingObs(self.now, self.est_x, self.est_y, round(t, 2), round(d, 1))
        self.game.bus.publish(IceSounded(self.now, obs))
        closed = before if (before is not None and self.icemap.current is None) else None
        if closed is not None and s.speed < 0.5 and obs.thickness > 2 * BREAKABLE_M:
            # vi låg stilla och isen drev in över oss: öppningen är inte bakom oss, den har drivit bort
            # (arktis frö 21: "vak" gick tillbaka till den, 50 m, och isekolodet visade tjock is)
            self.game.bus.publish(OpeningNotFound(self.now, closed.no))
        if closed is not None and closed.length_m >= REPORT_OPENING_M and self.vak is None:
            self.say("nav.ice.passed", self.opening_data(closed), quality=closed.quality(self.now))
        # isen driver in över oss på grunt vatten, eller medan vi stiger mot en öppning; på väg mot
        # ytläge räcker det att för- eller akterskeppet fått tjock is över sig
        rising = s.ordered_depth <= ANTENNA_DEPTH and s.ordered_depth < s.depth - 1
        hull_blocked = s.ordered_depth == 0 and max(ends) > BREAKABLE_M
        closing = (self._prev_usable and not obs.usable and (s.depth <= ANTENNA_DEPTH + 2 or rising)) \
            or (hull_blocked and rising and obs.usable)
        if self.lead_here() and not self.own.surfaced:      # nyisen är nära det vi kan bryta: inget larm på en enda lodning (9.5)
            closing = self._lead_closing(max([obs.thickness, *(ends if hull_blocked else ())]), rising or s.depth <= ANTENNA_DEPTH + 2)
        if closing:
            # ytläget genom öppningen gick inte: den räknas som för smal, ingen föreslår den igen
            # (arktis frö 13: samma nyis tre gånger medan röken tätnade)
            if self._surfacing_through is not None and s.ordered_depth == 0:
                self.game.bus.publish(OpeningNotFound(self.now, self._surfacing_through))
                self._surfacing_through = None
            self.suggest("ice_closing", "nav.suggest.ice_closing", {"depth": SAFE_ICE_DEPTH},
                         order=f"djup {SAFE_ICE_DEPTH}", cooldown=120, alarm=True, level=Level.SAVE)
        self._prev_usable = obs.usable

    def hull_clear(self) -> bool:
        """Visar isekolodet för och akter is vi kan bryta (eller öppet vatten), nyss?"""
        h = self._hull_ice
        return h is not None and self.now - h[0] <= 2 * SOUNDER_INTERVAL_S and \
            max(h[1], h[2]) <= BREAKABLE_M

    def _ice_report(self) -> None:
        latest = self.icemap.latest(self.now)
        if latest is None:
            self.say("nav.ice.report", {"sounded": False})
            return
        o = self.best_opening()
        self.say("nav.ice.report", {
            "sounded": True, "thickness": latest.thickness, "draft": latest.draft,
            "keel": self.icemap.deepest_keel(self.now) if self.under_ice() else 0.0,
            "opening": self.opening_data(o) if o else None},
            quality=o.quality(self.now) if o else None)

    def _go_to_opening(self, no: int | None = None) -> None:
        s = self.ship
        named = None if no is None else next((o for o in self.icemap.candidates(self.now) if o.no == no), None)
        if no is not None and named is None:
            self.say("nav.vak.unknown", {"no": no})
            return
        self._vak_tries = self._vak_hits = 0
        self._ice_stop = False
        if isinstance(self.steer, Lead):
            self.steer.dive = ""               # kaptenens `vak` går före: sökandet väntar, och går inte ur öppningen när båten går ned
        cur = self.icemap.current
        if named is not None and named is not cur:
            self._steer_for(named)
            return
        if named is None and cur is not None and not cur.open and cur.length_m < MIN_SURFACE_LEN_M and \
                s.speed <= VAK_MEASURE_KN + 0.3:
            # nästan stilla under en liten bit nyis (isen har drivit in över oss): den går varken att bryta
            # igenom eller ta masterna genom. Gå till öppningen som duger, den maskin och radion nämner
            # (arktis frö 16: maskin föreslog öppning 10, 190 m, och vi stoppade under 20 m nyis)
            other = self.best_opening()
            if other is not None and other is not cur:
                self._steer_for(other)
                return
        if cur is not None and self.icemap.latest(self.now) is not None:
            self.vak, self._vak_t, self._vak_here, self._vak_centering = cur, self.now, True, False
            kind = thickness_words(cur.thickest)
            if s.speed <= VAK_MEASURE_KN + 0.3:
                self._vak_stopping, self._vak_phase = True, ""
                s.order_speed(0)
                self.say("nav.vak.here", {"kind": kind}, kind="ack")
                return
            # i fart glider vi förbi innan vi står (5 kn ~130 m; arktis frö 21: förbi, ut och vänd, fyra
            # gånger på 16 min): sakta över råken tills isekolodet ser slutet, sedan back till mitten
            self._vak_stopping, self._vak_phase = False, "measure"
            self._order_ahead(VAK_MEASURE_KN)
            s.order_course(s.course)    # rakt över: ingen gir som sökspiralen redan beordrat (frö 21 vid Nord-7)
            self.say("nav.vak.measure", {"kind": kind, "speed": VAK_MEASURE_KN}, kind="ack")
            return
        # en öppning vi just passerade (förslaget "stoppa här" kom medan vi låg under den, ordern när
        # vi glidit förbi): tillbaka dit, också en liten med öppet vatten som best() inte tar
        # och en som dög när förslaget gavs men hunnit bli osäkrare innan ordern kom (maskins förslag
        # om öppning 19, och 20 s senare "ingen öppning loggad")
        o = named or self.just_passed_opening() or self.best_opening() or \
            self.icemap.best(self.now - JUST_PASSED_S, self.est_x, self.est_y)
        if o is None:
            self.say("nav.vak.none")
            return
        self._steer_for(o)

    def just_passed_opening(self) -> Opening | None:
        """Den öppning vi lämnade senast, om det var nyss (`JUST_PASSED_S`) och masterna går upp där."""
        recent = [o for o in self.icemap.candidates(self.now)
                  if not o.active and self.now - o.last.t <= JUST_PASSED_S
                  and (o.open or o.length_m >= MIN_SURFACE_LEN_M)]
        return max(recent, key=lambda o: o.last.t, default=None)

    def _steer_for(self, o: Opening, quiet: bool = False, centering: bool = False) -> None:
        s = self.ship
        self.vak, self._vak_t, self._vak_stopping, self._vak_here = o, self.now, False, False
        self._vak_phase = ""
        # lägga om mot mitten: stanna där, inte så fort öppningen är ovanför (då stod vi kvar i kanten
        # och sa "lägger oss mitt i den" två gånger på en sekund, arktis frö 51)
        self._vak_centering = centering
        d = self.opening_data(o)
        s.order_course(d["bearing"])
        fast = VAK_FAST_SPEED if d["range"] > VAK_SLOW_M else VAK_SPEED
        speed = min(fast, self.own.max_speed())
        self._order_ahead(speed)
        depth = None
        if s.ordered_depth > SAFE_ICE_DEPTH:
            depth = SAFE_ICE_DEPTH
            s.order_depth(depth)
        if not quiet:
            self.say("nav.vak.ack", {**d, "speed": speed, "depth": depth}, kind="ack",
                     quality=o.quality(self.now))

    def _steer_to_opening(self) -> None:
        o, s = self.vak, self.ship
        if o is None or self._ice_stop:
            return
        if self.now - self._vak_t > VAK_TIMEOUT_S:
            self.vak = None
            self._order_ahead(VAK_SPEED)
            self.say("nav.vak.timeout")
            return
        if self._vak_phase == "measure":
            self._measure_opening(o)
            return
        if self._vak_phase == "back":
            self._back_to_centre(o)
            return
        if not self._vak_stopping:
            course, rng_m = IceMap.course_and_range_m(self.est_x, self.est_y, o)
            off = abs(angle_diff(course, s.course))
            v = s.speed * 1852 / 3600
            stop_m = v * v / (2 * DECEL_M_PER_S2) + 10
            if off > 90 and rng_m < VAK_RUN_OUT_M:
                return                  # vaken ligger bakom: gå rakt ut, vänd sedan
            if rng_m <= VAK_SLOW_M and s.ordered_speed > VAK_SPEED:
                self._order_ahead(VAK_SPEED)
            over = self.icemap.current is not None and rng_m < 150 and off < 90 and \
                not getattr(self, "_vak_centering", False)
            if (rng_m <= stop_m and off < 45) or over:
                s.order_speed(0)
                self._vak_stopping = True
            else:
                s.order_course(course)
            return
        if s.speed > 0.2:
            return
        # stilla: vad säger isekolodet?
        self.vak, self._vak_stopping = None, False
        latest = self.icemap.latest(self.now)
        place = "" if (near := self.near_station()) else self.lead_here()     # platsen i stabens order (9.5)
        near = near or bool(place)
        # ytläge (vid stationen, eller genom nyis) kräver hela skrovet under öppningen; tornet kan
        # stå i kanten eller på tvären. Isekolodet för och akter säger det (periskopdjup räcker med
        # tornet)
        cramped = latest is not None and latest.usable and o.length_m >= MIN_SURFACE_LEN_M \
            and (near or not latest.open) and not self.hull_clear()
        # står vi redan mitt i (enligt kartan) hjälper ingen omläggning: säg att råken inte räcker
        centred = IceMap.course_and_range_m(self.est_x, self.est_y, o)[1] <= VAK_CENTRED_M
        if cramped and self._vak_tries < VAK_TRIES and not centred:
            self._vak_tries += 1
            if self._vak_tries == 1:
                self.say("nav.vak.reposition", {"no": o.no})
            self._steer_for(o, quiet=True, centering=True)
            return
        if latest is not None and latest.open:
            # rök i båten: masterna räcker för att ventilera, ytläget vid stationen får vänta (arktis frö 2:
            # "för smal för ytläge, vi letar vidare" medan röken var mycket tät och öppet vatten ovanför)
            smoky = self.own.sys.smoke >= SMOKE_VENT_FIRST
            if near and (o.length_m < MIN_SURFACE_LEN_M or cramped) and not smoky:
                if o.no not in self._narrow_at_station:
                    # masterna kommer upp, men skrovet ryms inte: leta vidare runt stationen
                    self._narrow_at_station.add(o.no)
                    self._narrow_station_t = self.now
                    self.suggest("vak_narrow_station", "nav.vak.narrow_station",
                                 {"length": round_m(o.length_m), "name": place or STATION_NAME,
                                  "depth": SAFE_ICE_DEPTH, **({"place": True} if place else {}),
                                  **({"cramped": True} if o.length_m >= MIN_SURFACE_LEN_M else {})},
                                 order=f"fart 4, djup {SAFE_ICE_DEPTH}", cooldown=0, level=Level.MISSION, follows=ANY)
                    return
                # redan sagt att den är för smal: vi stoppade här för masterna (fix, radio)
                near = False
            if near and isinstance(self.steer, (StationSteer, Lead)):
                # framme: annars startar sökspiralen nästa sekund och kör oss ur öppningen
                self.steer = None
            surface = near and not (smoky and (o.length_m < MIN_SURFACE_LEN_M or cramped))
            self.suggest("vak_up", "nav.suggest.up",
                         {"kind": "öppet vatten", "open": True, "station": surface, **({"place": True} if place else {})},
                         order="ytläge" if surface else "periskopdjup", cooldown=0, level=Level.MISSION, follows=ANY)
            return
        if latest is not None and latest.usable:
            if o.length_m >= MIN_SURFACE_LEN_M and not cramped:
                self._surfacing_through = o.no
                if isinstance(self.steer, Lead):
                    self.steer = None       # framme: spiralen letar inte vidare medan vi stiger
                self.suggest("vak_up", "nav.suggest.up",
                             {"kind": thickness_words(latest.thickness), "open": False},
                             order="ytläge", cooldown=0, level=Level.MISSION, follows=ANY)
            else:
                # bara tornet ryms: för- och akterskeppet skulle stöta i tjock is (råken är för
                # smal, eller lång nog men vi står snett i den)
                self.game.bus.publish(OpeningNotFound(self.now, o.no))
                self.suggest("vak_narrow", "nav.vak.too_narrow",
                             {"length": round_m(o.length_m), "depth": SAFE_ICE_DEPTH,
                              "cramped": o.length_m >= MIN_SURFACE_LEN_M},
                             order=f"fart 5, djup {SAFE_ICE_DEPTH}", cooldown=0, level=Level.MISSION, follows=ANY)
            return
        if self._vak_here:
            # vi stoppade när vi var under öppningen men gled förbi: backa tillbaka
            self.say("nav.vak.overshot")
            self._steer_for(o)
            return
        self.game.bus.publish(OpeningNotFound(self.now, o.no))
        self.say("nav.vak.missed")
        nxt = self.best_opening()
        if nxt is not None:
            self.suggest("vak_next", "nav.vak.next", self.opening_data(nxt), order="vak",
                         cooldown=0, quality=nxt.quality(self.now), level=Level.MISSION, follows=ANY)
        else:
            self._suggest_search()

    def _suggest_search(self) -> None:
        """Öppningen är borta och ingen annan är loggad: sök vidare."""
        depth = self._search_depth()
        kn = SEARCH_KN if depth >= SAFE_ICE_DEPTH else int(VAK_SPEED)       # bland kölarna går vi aldrig fortare än mot en öppning
        self.suggest("vak_search", "nav.vak.search", {"depth": depth, **({"speed": kn} if kn != SEARCH_KN else {})},
                     order=f"fart {kn}, djup {depth}", cooldown=0, level=Level.MISSION, follows=ANY)
        if depth < SAFE_ICE_DEPTH:
            self.later("_search_deeper", SEARCH_WAIT_S)

    def _search_depth(self) -> int:
        """Djupet att söka vidare på. I världen: är flytkabeln ute (`VLF_DEPTH`) stannar vi där, sakta: radion hade nyss
        bett om djupet, och navigatören tog oss ned en halv minut senare. När radion är klar: ned under kölarna (`_search_deeper`)."""
        from ..radio import RadioStation
        from ..radio.common import VLF_DEPTH
        depth = self.ship.ordered_depth
        if self.in_world and MASTS_M < depth <= VLF_DEPTH and self.game.station(RadioStation).needs_mast():
            return int(depth)
        return SAFE_ICE_DEPTH

    def _search_deeper(self) -> bool:
        """Radion är klar med flytkabeln: sök vidare under kölarna i vanlig fart. Sant när det är sagt, eller när läget är ett annat."""
        from ..radio import RadioStation
        s = self.ship
        if self.vak is not None or self.steer is not None or not MASTS_M < s.ordered_depth < SAFE_ICE_DEPTH or self.icemap.latest(self.now) is None \
                or not self._keels_below() or s.ordered_speed > VAK_SPEED:
            return True             # redan under kölarna, på väg till en öppning eller i kaptenens egen fart (då säger `_ice_advice` till)
        if self.game.station(RadioStation).needs_mast() or self.game.knowledge.hunted(self.now) or self.game.active_suggestion() is not None:
            return False
        if s.ordered_speed == 0:
            return True             # stilla: `_still_watch` och `nav.suggest.resume`
        return self.suggest("vak_search", "nav.vak.search", {"depth": SAFE_ICE_DEPTH},
                            order=f"fart {SEARCH_KN}, djup {SAFE_ICE_DEPTH}", cooldown=0, level=Level.MISSION, follows=("nav.", "radio."))

    # --- stöten i isen ---------------------------------------------------------------
    def _keel_watch(self) -> None:
        """En isköl stoppade oss: föreslå djup 60, under kölarna, likadant i alla lägen. Navigatören ger aldrig djupordern själv.
        Det som pågår (`vak`, `sök råk`) väntar, och går vidare när båten är där."""
        s, sys = self.ship, self.own.sys
        stop = sys.hull_stop
        if stop is not None and stop[2] == "ice" and stop[0] != self._ice_hit_t:
            self._ice_hit_t = stop[0]
            if self.now - stop[0] <= 5 and s.depth < SAFE_ICE_DEPTH - 1 and self._keels_below():
                self._ice_stop, self._ice_to, self._ice_shallow_t = True, SAFE_ICE_DEPTH, stop[0]
                if self.vak is not None:
                    self._vak_hits += 1
                    self._vak_phase, self._vak_stopping = "", False
                    if self._vak_hits > 1:
                        self.game.bus.publish(OpeningNotFound(self.now, self.vak.no))
                        self.vak = None
                        self.say("nav.ice.dropped", {"what": "opening", "again": True})
        if sys.blowing and (self._ice_stop or self.vak is not None or isinstance(self.steer, Lead)):
            self._ice_drop()
        if not self._ice_stop:
            return
        if s.depth >= self._ice_to - 1:
            self._ice_stop = False
            self._ice_go_on()
        elif s.ordered_speed > 0:
            self._ice_stop = False          # kaptenen går vidare som vi ligger
        else:
            if self.game.knowledge.hunted(self.now) and (what := self._ice_let_go()):      # undan går före
                self.say("nav.ice.dropped", {"what": what})
            if s.ordered_depth < self._ice_to and not (self.own.surfaced and self.lead_here()):
                doing = self.vak is not None or isinstance(self.steer, Lead)
                self.suggest("ice_stop", "nav.suggest.ice_stop", {"depth": SAFE_ICE_DEPTH, "goes_on": doing},
                             order=f"djup {SAFE_ICE_DEPTH}", cooldown=120, alarm=True, alarm_backoff=True, level=Level.SAVE)

    def ice_first(self) -> bool:
        """Ligger vi i isen grundare än kölarna, med vatten nog att gå under dem? Då djupet först och farten sedan."""
        return self.icemap.latest(self.now) is not None and self.ship.depth < SAFE_ICE_DEPTH - 1 and self._keels_below()

    def _lead_wait_deep(self) -> bool:
        """Stilla i isen och på väg ned: sökandet börjar när vi är under kölarna (3 knop ur råken tog i kanten)."""
        s = self.ship
        if s.ordered_depth < LEAD_DEEP_M or s.depth >= LEAD_DEEP_M or s.speed > 0.5 or s.ordered_speed > 0:
            return False
        self._ice_stop, self._ice_to = True, min(SAFE_ICE_DEPTH, s.ordered_depth)
        return True

    def _keels_below(self) -> bool:
        """Är vattnet så djupt att vi kan gå under kölarna här?"""
        limit = self.depth_limit()
        return limit is None or limit >= SAFE_ICE_DEPTH

    def _ice_go_on(self) -> None:
        """Under kölarna: vidare dit vi var på väg."""
        if self.vak is not None:
            self._steer_for(self.vak, quiet=True)
        elif isinstance(self.steer, Lead):
            self.steer.dive = ""
            self._lead_speed(self.steer)
        else:
            return
        self.say("nav.ice.on", {"opening": self.vak is not None})

    def _ice_let_go(self) -> str:
        """Släpp öppningen eller sökandet; ger vad det var, eller tomt."""
        what = "opening" if self.vak is not None else "search" if isinstance(self.steer, Lead) else ""
        self.vak, self._vak_phase, self._vak_stopping = None, "", False
        if isinstance(self.steer, Lead):
            self.steer = None
        return what

    def _ice_drop(self) -> None:
        """Kaptenen vill något annat (nej, ett grunt djup, nödblåsning): hans order gäller, och det som pågick är slut. `sök råk`
        föreslås igen om tio minuter."""
        self._ice_stop, self._ice_no_t = False, self.now
        if (what := self._ice_let_go()):
            self._suggested["lead"] = self.now - 1
            self.say("nav.ice.dropped", {"what": what})

    def _ice_declined(self, order: Order) -> None:
        """Nej till djup 60 efter stöten."""
        sug = self.game.active_suggestion()
        if self._ice_stop and isinstance(order, DeclineSuggestion) and sug is not None and sug[0] == f"djup {SAFE_ICE_DEPTH}" \
                and self.game.active_question() is None:
            self._ice_drop()
        elif isinstance(order, DeclineSuggestion) and sug is not None and sug[0] == self._still_order:
            self._still_no_t = self.now
        elif isinstance(order, DeclineSuggestion) and sug is not None and self.game.active_question() is None and \
                (self.game.suggestion_advice or {}).get("mark") == "nav.suggest.way":
            self._own_stop = True               # han vill ligga still: fråga inte igen

    def _still_watch(self) -> None:
        """Världens hav under isen: djupet är nått och båten ligger still utan att kaptenen bett om det (ned ur en råk, undan isen, på
        långvågsdjup). Föreslå fart, mot uppgiften om det finns en: annars låg den där en halvtimme medan kaptenen sa ja till allt. Är uppgiften löst
        (`_task_over`) föreslås bara farten: vägen till platsen hör till sin order och får navigatörens eget veto, och då blev båten liggande."""
        s, k, sys = self.ship, self.game.knowledge, self.own.sys
        if s.ordered_speed > 0:
            self._own_stop = False
        if self.world.epoch is None or s.ordered_speed > 0 or s.speed > 0.3 or self._own_stop or self.vak is not None or self._ice_stop \
                or self.steer is not None or s.depth <= STILL_DEPTH_M or abs(s.depth - s.ordered_depth) > 1 or sys.on_bottom or sys.settle \
                or self.icemap.latest(self.now) is None or k.hunted(self.now) or k.torpedo_alarm(self.now) or self._under_lead():
            self._still_t = None
            return
        if self._still_t is None:
            self._still_t = self.now
        if self.now - self._still_t < STILL_S or self.now - self._still_no_t < STILL_NO_S or self.now - self._ice_no_t < ICE_NO_S \
                or self.game.active_suggestion() is not None or self.game.queue.has_kind("suggest"):
            return
        wp = k.waypoints.get(k.task_place) if k.task_place is not None and "råken" not in k.order_tasks and not self._task_over(k.task_place) else None
        d: dict = {}
        if wp is not None:
            x, y = wp.at(self.now)
            r = distance(self.est_x, self.est_y, x, y)
            if r > STILL_NEAR_NM:
                d = {"name": wp.name, "range": r, "course": bearing_to(self.est_x, self.est_y, x, y)}
        kn = STILL_SLOW_KN if s.depth < LEAD_DEEP_M or wp is not None and not d else STILL_KN
        order = (f"kurs mot {d['name']}, " if d else "") + f"fart {kn}"
        if self.suggest("still", "nav.suggest.still", {"speed": kn, **d}, order=order, cooldown=180, level=Level.ROUTINE, follows="nav."):
            self._still_order = order

    def _vak_stop(self) -> None:
        self._vak_phase, self._vak_stopping = "", True
        self.ship.order_speed(0)

    def _measure_opening(self, o: Opening) -> None:
        """Sakta över råken: stanna när den är lång nog bakom oss, annars back till mitten när
        isekolodet ser dess slut."""
        s = self.ship
        if o.active:
            if o.length_m >= LONG_OPENING_M and s.speed <= VAK_MEASURE_KN + 0.3:
                self._vak_stop()        # lång: skrovet ryms i det vi redan passerat
            return
        if s.speed >= ASTERN_TRANSIENT_MIN_KN:
            s.order_speed(0)            # omkastningen i fart hörs: sakta in först
            return
        if not o.open and o.length_m < MIN_SURFACE_LEN_M:
            # nyis kortare än båten: går inte att bryta igenom, och masterna går inte genom is (arktis frö 16:
            # back till en 50 m råk med nyis, tjock is, och sedan ändå öppning 7 strax akterut)
            self._vak_phase = ""
            nxt = self.just_passed_opening() or self.best_opening()
            self.say("nav.vak.too_short", {"length": round_m(o.length_m), "next": nxt.no if nxt else None})
            if nxt is not None:
                self._steer_for(nxt)
            else:
                self.vak = None
                self._order_ahead(VAK_SPEED)
            return
        course, rng_m = IceMap.course_and_range_m(self.est_x, self.est_y, o)
        if abs(angle_diff(course, s.course)) < 90 or rng_m <= VAK_CENTRED_M:
            self._vak_stop()            # mitten är inte bakom oss: stå här
            return
        self._vak_phase, self._vak_here = "back", False
        s.order_speed(VAK_BACK_KN, astern=True)
        self.say("nav.vak.measured", {"length": round_m(o.length_m), "range": round_m(rng_m),
                                      "speed": VAK_BACK_KN}, quality=o.quality(self.now))

    def _vak_back_ordered(self, o: Opening) -> None:
        """Kaptenen slog back medan vi mätte upp råken: fortare stopp (omkastningen hörs). Navigatören
        behåller vaken och stoppar oss i mitten av det vi mätt."""
        self.vak, self._vak_phase, self._vak_here, self._vak_stopping = o, "back", False, False
        _, rng_m = IceMap.course_and_range_m(self.est_x, self.est_y, o)
        self.say("nav.vak.back_ordered", {"range": round_m(rng_m), "end": not o.active})

    def _back_to_centre(self, o: Opening) -> None:
        """Back mot råkens mitt; stopp när glidet tar oss resten."""
        s = self.ship
        if o.active:
            # slutet inte sett (kaptenens back): råken fortsätter förut, mitten av det mätta ligger mot kanten
            # vi kom in över. Stopp när farten framåt är borta.
            if s.astern or s.speed == 0:
                self._vak_stop()
            return
        course, rng_m = IceMap.course_and_range_m(self.est_x, self.est_y, o)
        v = s.speed * 1852 / 3600
        # stopp ur back: maskinen slår om mot farten och bromsar tre gånger så fort som vid stopp framåt
        brake = BRAKE_KN_PER_S * 1852 / 3600 if s.astern else DECEL_M_PER_S2
        passed = abs(angle_diff(course, s.course)) < 90      # mitten ligger för om oss: förbi den
        if passed or (s.astern and rng_m <= v * v / (2 * brake) + 3):
            self._vak_stop()

    # --- drivstationen ---------------------------------------------------------------
    def station_aim(self) -> tuple[str, float, float | None, dict] | None:
        """Vart vi ska styra mot stationen: ("sonar", kurs, None, data) eller
        ("wp", kurs, avstånd nm, data). Ur kunskapen, aldrig sanningen."""
        k = self.game.knowledge
        tr = k.station_track()
        if tr is not None and tr.held and tr.last_bearing is not None:
            return "sonar", tr.last_bearing, None, {"designation": tr.designation}
        wp = k.waypoints.get(STATION_NAME)
        if wp is None:
            return None
        c = bearing_to(self.est_x, self.est_y, wp.x, wp.y)
        r = distance(self.est_x, self.est_y, wp.x, wp.y)
        return "wp", c, r, {"sigma": wp.sigma(self.now)}

    def station_task(self) -> bool:
        """Är drivstationen vårt mål: ordern kräver den (Arktis, uppgiften "station"), eller kaptenen har beordrat
        `drivstationen` och vi styr dit. I världen (7.2 (3), Barents) är Nord-7 bara en plats på kortet: då föreslår
        navigatören varken att gå dit eller att stoppa och gå upp vid den."""
        return "station" in self.game.knowledge.order_tasks or isinstance(self.steer, StationSteer)

    def near_station(self) -> bool:
        if self.goal == "circle":
            return True
        if not self.station_task():
            return False
        k = self.game.knowledge
        tr = k.station_track()
        if tr is not None and tr.held and tr.observations and tr.observations[-1].se > 6:
            return True
        aim = self.station_aim()
        return aim is not None and aim[0] == "wp" and aim[2] < STATION_NEAR_NM \
            and aim[3]["sigma"] < 1.0

    def _radio_waiting(self) -> bool:
        """Väntar radion på ett sambandstillfälle som snart börjar eller pågår?"""
        from ..radio import RadioStation
        try:
            return self.game.station(RadioStation).window_pending() is not None
        except KeyError:
            return False

    def _radio_stays(self) -> bool:
        """Väntar radion på en sambandstid i råken vi ligger i (`RadioStation.stays`)?"""
        from ..radio import RadioStation
        try:
            return self.game.station(RadioStation).stays()
        except KeyError:
            return False

    def _radio_listens(self) -> bool:
        """Är vi uppe på radions råd och lyssnar (`RadioStation.listening`)?"""
        from ..radio import RadioStation
        try:
            return self.game.station(RadioStation).listening()
        except KeyError:
            return False

    def surface_ok(self) -> bool:
        """Ryms hela skrovet i öppningen vi ligger i, enligt isekolodet?"""
        latest = self.icemap.latest(self.now)
        cur = self.icemap.current
        return latest is not None and latest.usable and cur is not None \
            and cur.length_m >= MIN_SURFACE_LEN_M

    def _go_to_station(self) -> None:
        aim = self.station_aim()
        if aim is None:
            self.say("nav.station.none")
            return
        self.vak = None
        self.steer = StationSteer(source=aim[0])
        src, course, rng, d = aim
        self.ship.order_course(course)
        if src == "sonar":
            self.say("nav.station.sonar", {"name": STATION_NAME, "course": course, **d}, kind="ack")
        else:
            self.say("nav.station.wp", {"name": STATION_NAME, "course": course, "range": rng, **d},
                     kind="ack")

    def _station_overhead(self) -> tuple[float, float] | None:
        """Hörs generatorn så starkt att vi är nära? Då: skattad stationsposition."""
        tr = self.game.knowledge.station_track()
        if tr is None or not tr.held or not tr.observations:
            return None
        recent = [o for o in tr.observations[-3:] if self.now - o.t <= 30]
        if not recent or min(o.se for o in recent) < STATION_OVERHEAD_SE:
            return None
        b = math.radians(recent[-1].bearing)
        d = STATION_SEARCH_R_NM * 0.6
        return self.est_x + d * math.sin(b), self.est_y + d * math.cos(b)

    def _steer_circle(self, task: StationSteer | Lead, grow: float = STATION_SEARCH_GROW_NM_PER_H) -> None:
        cx, cy = task.circle
        s = self.ship
        r = distance(cx, cy, self.est_x, self.est_y)
        out = bearing_to(cx, cy, self.est_x, self.est_y)
        # medurs runt mitten i en växande spiral; styr in eller ut mot banan
        want = min(STATION_SEARCH_MAX_NM, STATION_SEARCH_R_NM
                   + grow * (self.now - task.circle_t) / 3600)
        corr = max(-45.0, min(45.0, (r - want) / want * 60.0))
        s.order_course(norm360(out + 90 + corr))

    def _steer_to_station(self, task: StationSteer) -> None:
        if self.vak is not None:
            return
        if self.ship.ordered_depth <= PERISCOPE_DEPTH:
            return          # på väg upp (ytläge, periskopdjup): ingen spiral som drar ned oss
        if task.circle is not None:
            self._steer_circle(task)
            return
        c = self._station_overhead()
        if c is not None:
            task.circle, task.circle_t = c, self.now
            s = self.ship
            self._order_ahead(min(STATION_SEARCH_SPEED, self.own.max_speed()))
            if s.ordered_depth < SAFE_ICE_DEPTH:
                s.order_depth(SAFE_ICE_DEPTH)
            self.say("nav.station.circle", {"name": STATION_NAME,
                                             "radius": round_m(STATION_SEARCH_R_NM * 1852)})
            self._steer_circle(task)
            return
        aim = self.station_aim()
        if aim is None:
            self.steer = None
            return
        src, course, rng, d = aim
        if src != task.source and src == "sonar":
            task.source = src
            self.say("nav.station.sonar", {"name": STATION_NAME, "course": course, **d})
        self.ship.order_course(course)
        if src == "wp" and rng < STATION_ARRIVE_NM:
            self.steer = None
            self.suggest("station_arrived", "nav.station.arrived",
                         {"name": STATION_NAME, "sigma": d["sigma"]},
                         order="fart 3, smygmotor", cooldown=0, level=Level.MISSION, follows=ANY)

    def _ice_advice(self) -> None:
        # stöten känns i hela båten: i fart under isen ska vi ned
        touching = self.own.sys.ice_contact
        if touching and not self._touching and self.ship.speed > 1.0:
            self.suggest("bumped", "nav.suggest.bumped", {"depth": SAFE_ICE_DEPTH},
                         order=f"djup {SAFE_ICE_DEPTH}", cooldown=60, alarm=True, level=Level.SAVE)
        self._touching = touching
        cur = self.opening_now()
        if cur is not None and self.near_station() and \
                getattr(cur, "no", None) not in self._narrow_at_station and \
                self.now - self._narrow_station_t > NARROW_STATION_S:
            # (inte strax efter "för smal": öppningen vi passerar har kanske inget nummer än)
            latest = self.icemap.latest(self.now)
            self.suggest("station_stop", "nav.suggest.station_stop",
                         {"kind": thickness_words(latest.thickness), "name": STATION_NAME},
                         order="vak", cooldown=300, level=Level.MISSION, follows="nav.suggest.")
        sigma = self.uncertainty()
        if sigma > ICE_FIX_SIGMA_NM and self.opening_now() is not None and "fix" not in self.tasks:
            latest = self.icemap.latest(self.now)
            self.suggest("stop_here", "nav.suggest.stop_here",
                         {"kind": thickness_words(latest.thickness), "sigma": sigma},
                         order="vak", cooldown=600, level=Level.LEARN)
        wp = self.game.knowledge.waypoints.get(STATION_NAME)
        if wp is not None and self.steer is None and self.vak is None and self.station_task() and \
                self.ship.depth > PERISCOPE_DEPTH + 1:
            aim = self.station_aim()
            if aim is not None and aim[0] == "wp" and aim[2] > 2 * STATION_ARRIVE_NM:
                self.suggest("station_go", "nav.suggest.station_go",
                             {"name": STATION_NAME, "course": aim[1], "range": aim[2]},
                             order="drivstationen", cooldown=900, level=Level.MISSION, follows="nav.suggest.")
        s = self.ship
        if self.goal == "station" and s.speed < 0.3 and s.ordered_speed == 0 and self.vak is None \
                and not self.under_ice() and self.icemap.soundings and "fix" not in self.tasks \
                and self.uncertainty() < ICE_FIX_SIGMA_NM and not self._radio_waiting() \
                and self.own.sys.smoke < 0.15 and not self.own.sys.ventilating \
                and not self.near_station() and not self.game.queue.has_kind("suggest"):
            self.suggest("station_continue", "nav.suggest.station_continue",
                         {"name": STATION_NAME, "depth": SAFE_ICE_DEPTH},
                         order=f"fart 5, djup {SAFE_ICE_DEPTH}", cooldown=600,
                         level=Level.MISSION, follows="nav.suggest.")
        if not self.under_ice():
            return
        if s.speed < 0.3 and s.ordered_speed == 0 and self.vak is None and not isinstance(self.steer, Lead) \
                and not self._ice_stop and self.now - self._ice_no_t >= ICE_NO_S and "depth" not in s.changing() and not self.game.queue.has_kind("suggest") \
                and self.game.active_suggestion() is None:
            # (inte när ett förslag står obesvarat: arktis-kort frö 3 fick "öppning 6, 80 meter" och 6 s
            # senare "sök vidare")
            # stilla under isen (medan vi letar råken vid platsen går navigatören vidare själv, `_lead_step`): gå till en känd öppning eller fortsätt söka
            o = self.best_opening()
            d = self.opening_data(o) if o is not None else None
            if d is not None and d["range"] > 150:
                self.suggest("resume_vak", "nav.vak.next", d, order="vak", cooldown=900,
                             quality=o.quality(self.now), level=Level.MISSION, follows=ANY)
            else:
                self.suggest("resume", "nav.suggest.resume", {"depth": SAFE_ICE_DEPTH},
                             order=f"fart 5, djup {SAFE_ICE_DEPTH}", cooldown=900,
                             level=Level.MISSION, follows="nav.suggest.")
        if s.ordered_depth < SAFE_ICE_DEPTH and s.speed > VAK_SPEED + 0.5 and self.vak is None:
            self.suggest("keel", "nav.suggest.keel", {"speed": s.speed, "depth": SAFE_ICE_DEPTH},
                         order=f"djup {SAFE_ICE_DEPTH}", cooldown=900, level=Level.SAVE)
