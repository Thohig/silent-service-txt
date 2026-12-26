"""Havsbotten och land: djupkurvor, kortets djup framåt, ekolodet, ligga på botten,
grundvarning och landvarning."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from ...advice import ANY, Level
from ... import acoustics
from ...chart import LAYER_CONTOUR, Mark, Track
from ...entities import Transient
from ...fmt import fmt_course
from ...geo import angle_diff, bearing_to, distance, norm360
from ...orders import split_orders
from ...ownship import PERISCOPE_DEPTH
from ...profile import BottomSounding
from ...seabed import WRECK_ECHO_NM, wreck_near
from ...reports import Quality
from ...seabed import contours
from ..base import Proposal
from .tasks import Lead
from .common import (
    CONTOUR_LABEL_SPOTS,
    CONTOUR_MARGIN_NM,
    DECEL_M_PER_S2,
    SAFE_ICE_DEPTH,
    LAND_CLEAR_M,
    LAND_MARK_STEP_NM,
    LAND_SAFE_NM,
    LAND_TURNS,
    SHOAL_MARGIN_M,
    SHOAL_TURN_DEPTH_M,
    SETTLE_AFTER_BOMBED_S,
    SETTLE_DESCEND_KN,
    SETTLE_EXTRA_M,
    SETTLE_SPEED,
    SETTLE_SUGGEST_MAX_M,
    SHOAL_CHECK_S,
    SHOAL_LOOK_MIN,
    SHOAL_LOOK_MIN_NM,
    SOUNDING_TRUST_S,
    UNSTICK_AHEAD_KN,
    UNSTICK_CLEAR_S,
    UNSTICK_KN,
    UNSTICK_WINDOW_S,
    WATER_LOOK_NM,
    SettleOnBottom,
)

GUARD_AHEAD_NM = 0.05       # så långt före stoppsträckan stoppar `_shoal_guard`
GUARD_SIGMA_NM = 0.25       # och bestickets osäkerhet, men inte mer: annars stoppar han genast
WRECK_FIX_NM = 0.8          # ett vrak på kortet så nära besticket: det är det vi lodade
WRECK_FIX_SIGMA_NM = 0.05
WRECK_SUGGEST_NM = 2.0      # jagade: ett vrak på kortet så nära föreslås att gömma sig vid
WRECK_ON_WAY_DEG = 20.0      # beordrad kurs så nära den mot vraket: vi går redan dit
ONE_TURN_S = 150             # två varningar om samma grund eller land så tätt: samma gir (landet sägs om var 120:e s)
SEEKS = frozenset({"följ", "duell", "linjen"})     # uppdragen där vi ska efter ett mål: inte till botten medan ingen jagar oss
TASK_NEW_S = 600            # … och inte så här snart efter rådet om kursen mot ett uppdrag
WAY_IN_DEG = 45             # utanför kanten: så nära kursen mot havets mitt är vi på väg in
EDGE_NM = 0.5               # så nära områdets kant ber navigatören oss vända (`nav.suggest.area`): dit räknar han en möteskurs
EDGE_LEG_NM = 1.5           # så långt ska en lyssningsgir eller plottets ben ha kvar dit (tio minuter i marschfart)
CHARGED_LATELY_S = 300      # skarpa laddningar så nyss, nära eller inte: inte till botten
WRECK_AT_NM = 0.1           # framme vid vraket: botten


@lru_cache(maxsize=4)
def contour_items(chart, size: float) -> tuple:
    """Land, djupkurvor och deras djup på kortet `chart` (`seabed.Seabed`) över `size` nm, som ritelement. Räknas en
    gång per kort i processen: båtarna i samma hav delar dem, och områdenas filer (`sim/chartfile.py`) är desamma."""
    items: list = []
    m = CONTOUR_MARGIN_NM
    if chart.has_land:
        step = LAND_MARK_STEP_NM
        xs = np.arange(-m, size + m + step / 2, step)
        gx, gy = np.meshgrid(xs, xs)
        for x, y in zip(gx[chart.depths(gx, gy) <= 0], gy[chart.depths(gx, gy) <= 0]):
            items.append(Mark(float(x), float(y), "░", "land", layer=LAYER_CONTOUR - 0.2))
    for level, segs in contours(chart, -m, -m, size + m, size + m, levels=chart.contour_levels).items():
        style = "coast" if level == 0 else "contour"
        items.extend(Track(seg, style, LAYER_CONTOUR, None) for seg in segs)
        if level == 0 or not segs:
            continue
        labelled: set[tuple[int, int]] = set()
        for fx, fy in CONTOUR_LABEL_SPOTS:
            px, py = fx * size / 20, fy * size / 20
            (ax, ay), _ = min(segs, key=lambda sg: (sg[0][0] - px) ** 2 + (sg[0][1] - py) ** 2)
            key = (round(ax / 3), round(ay / 3))
            if (ax - px) ** 2 + (ay - py) ** 2 < 9 and key not in labelled:
                labelled.add(key)
                items.append(Mark(ax, ay, "╴", "contour_label", f"{level}", layer=LAYER_CONTOUR + 0.1))
    return tuple(items)


def wreck_items(chart) -> tuple:
    """Kortets vrak."""
    return tuple(Mark(w.x, w.y, "Ш", "wreck", "vrak", layer=LAYER_CONTOUR + 0.1) for w in chart.wrecks)


def light_items(lights) -> tuple:
    """Fyrlistan: fyrarna på kortet."""
    return tuple(Mark(light.x, light.y, "✶", "light", light.name) for light in lights)


LIFTED_ASK_S = 30           # lättat från botten utan fart: så länge har kaptenen på sig att ge den själv …
HALTED_ASK_S = 90           # utan fart av något annat skäl (rodren, grundet)
LIFTED_AGAIN_S = 300        # … och så ofta ber navigatören om den
LIFTED_KN = 4               # tyst, och nog för att rodren ska bära
LIFT_CLEAR_S = 180          # lättat från botten: så länge kan kölen ha kontakt utan att vi sitter fast


class BottomMixin:
    """Del av NavigationStation (station.py)."""

    # djupet navigatören höll oss kvar på under jakt fast det är grundare framåt (`_shoal_guard`); i klassen, så att
    # äldre sparfiler utan fältet går att läsa
    _stay_down_depth: int | None = None
    _lay: bool = False                          # låg vi på botten förra sekunden
    _lifted_t: int = -1                         # när vi lättade från botten utan fart (`_lifted_watch`)
    _halted_t: int = -1                         # … eller när båten annars blev utan fart utan att kaptenen bett om det
    _shoal_turned: tuple[int, float] = (-10**9, 0.0)     # senaste giren för ett grund eller land: (när, kursen) (`_land_watch`)
    _off_bottom_t: int = -10**9                 # när vi senast lättade från botten (`_unstick_watch`)
    _stay_down_course: float | None = None      # kursen då: girar kaptenen gäller de vanliga varningarna

    def _contours(self) -> tuple:
        """Sjökortets djupkurvor, beräknade en gång ur det gamla kortet."""
        if self._contour_items is None:
            chart = self.game.knowledge.bathymetry
            self._contour_items = () if chart is None else contour_items(chart, self.area_nm)
        return self._contour_items

    def chart_depth_at(self, x: float, y: float) -> float | None:
        """Sjökortets djup på en (beräknad) plats, om kortet har djupkurvor."""
        chart = self.game.knowledge.bathymetry
        return None if chart is None else chart.depth_at(x, y)

    # --- grunt vatten -------------------------------------------------------------
    def chart_ahead(self, course: float | None = None) -> tuple[float, float] | None:
        """Grundaste kortdjup framåt längs kursen (akterut när vi backar), med bestickets
        osäkerhet åt sidorna och framåt (vi kan vara längre fram än besticket säger; utan den gick
        ja-boten i Clyde på grund mot en brant strand 0,25 nm från besticket): (djup, avstånd nm).
        None om kortet saknar djup."""
        chart = self.game.knowledge.bathymetry
        if chart is None:
            return None
        s, sigma = self.ship, self.uncertainty()
        reach = max(SHOAL_LOOK_MIN_NM, s.speed * SHOAL_LOOK_MIN / 60) + sigma
        dist = np.arange(0.0, reach + 0.05, 0.1)
        side = np.array([-sigma, 0.0, sigma])
        b = math.radians(s.track if course is None else course)
        ux, uy = math.sin(b), math.cos(b)
        dd, ss = np.meshgrid(dist, side)
        xs = self.est_x + dd * ux + ss * uy
        ys = self.est_y + dd * uy - ss * ux
        z = chart.depths(xs, ys)
        i = np.unravel_index(np.argmin(z), z.shape)
        return float(z[i]), float(dd[i])

    def path_clear(self, x: float, y: float) -> bool:
        """Går raka vägen dit utan att kortet visar grundare än LAND_CLEAR_M, med bestickets osäkerhet
        åt sidorna? (sundet-in frö 22: vrakförslaget gick genom grundet, och navigatören vände oss
        bort en halv minut senare, två gånger)."""
        chart = self.game.knowledge.bathymetry
        if chart is None:
            return True
        r = distance(self.est_x, self.est_y, x, y)
        if r < 1e-6:
            return True
        sigma = self.uncertainty()
        ux, uy = (x - self.est_x) / r, (y - self.est_y) / r
        dd, ss = np.meshgrid(np.arange(0.0, r + 0.05, 0.05), np.array([-sigma, 0.0, sigma]))
        z = chart.depths(self.est_x + dd * ux + ss * uy, self.est_y + dd * uy - ss * ux)
        return float(z.min()) >= LAND_CLEAR_M

    def known_bottom(self) -> tuple[float, float, bool] | None:
        """Grundaste botten vi känner till här och framåt: (djup, avstånd nm, lodat).
        Kortet framåt, och senaste lodning om den är färsk och grundare."""
        ahead = self.chart_ahead()
        s = self.ship
        if ahead is not None and s.ordered_course is not None and abs(angle_diff(s.ordered_course, s.track)) > 10:
            # mitt i en gir: också längs den beordrade kursen, det grundaste (sundet-in frö 22: "botten
            # cirka 20 meter" under giren och vakthavandes "djup 50" en halv minut senare)
            turned = self.chart_ahead(s.ordered_course)
            if turned is not None and turned[0] < ahead[0]:
                ahead = turned
        recent = [b for b in self.bottom_soundings if self.now - b.t <= SOUNDING_TRUST_S]
        best = (ahead[0], ahead[1], False) if ahead else None
        if recent and (best is None or recent[-1].depth < best[0]):
            best = (recent[-1].depth, 0.0, True)
        return best

    def depth_limit(self) -> float | None:
        """Djupaste djup navigatören går med på här, eller None om botten är okänd."""
        kb = self.known_bottom()
        return None if kb is None else self._over(kb[0])

    @staticmethod
    def _over(bottom: float) -> float:
        """Djupet med marginalen över en botten, i hela tiotal och aldrig över periskopdjup."""
        return max(PERISCOPE_DEPTH, math.floor((bottom - SHOAL_MARGIN_M) / 10) * 10)

    # --- ligga på botten -----------------------------------------------------------
    def bottom_here(self) -> tuple[float, str | None, bool] | None:
        """Botten där vi tror att vi är: (djup, bottentyp enligt kortet, lodat)."""
        chart = self.game.knowledge.bathymetry
        kind = chart.bottom_type(self.est_x, self.est_y) if chart is not None else None
        recent = [b for b in self.bottom_soundings if self.now - b.t <= SOUNDING_TRUST_S]
        if recent:
            return recent[-1].depth, kind, True
        if chart is None:
            return None
        depth = chart.depth_at(self.est_x, self.est_y)
        if depth <= self.ship.depth + 5:
            return None         # kortet visar land eller grundare än vi går: kortet eller besticket har fel
        return depth, kind, False

    def _settle(self) -> None:
        s, sys = self.ship, self.own.sys
        if sys.on_bottom:
            self.say("nav.settle.already", kind="ack")
            return
        here = self.bottom_here()
        if here is None:
            self.say("nav.settle.refused", {"reason": "vi vet inte djupet här. Ekolodet först"})
            return
        depth, kind, sounded = here
        if depth > self.own.test_depth():
            self.say("nav.settle.refused",
                     {"reason": f"botten ligger på cirka {round(depth, -1):.0f} meter, under provdjup"})
            return
        self.vak = None
        self.steer = None
        sys.settle = True
        self._settle_aim = min(s.max_depth, depth + SETTLE_EXTRA_M)
        s.order_speed(min(s.ordered_speed, SETTLE_SPEED) if s.ordered_speed > 0 else SETTLE_SPEED)
        # först sakta in, sedan ned: botten ska nås i krypfart
        s.order_depth(self._settle_aim if s.speed <= SETTLE_DESCEND_KN else s.depth)
        self._pending.discard("depth")
        self._pending.discard("speed")
        self.say("nav.settle.ack", {"depth": round(depth, -1), "kind": kind, "sounded": sounded},
                 kind="ack")

    def _lift(self, new_depth: bool = False) -> None:
        """Lättar från botten, eller avbryter vägen dit. Nedläggningen beordrade ett djup under kortets botten
        (`SETTLE_EXTRA_M`): utan ett nytt djup från kaptenen (`new_depth`) går vi till ett säkert, annars bar det
        i grunden med fart utan att någon sade något (clyde-varld frö 13)."""
        s, sys = self.ship, self.own.sys
        if new_depth:
            self._forget_lift_depth()
        lying = sys.on_bottom
        if not (sys.settle or lying):
            return
        sys.settle = sys.on_bottom = False
        data = {}
        if not new_depth and not sys.blowing:
            safe = self._depth_off_bottom(lying)
            if s.ordered_depth > safe:
                s.order_depth(safe)
                data["depth"] = safe
                if abs(s.depth - safe) > 1:
                    self._pending.add("depth")
        if lying:
            self._lifted_t = self._off_bottom_t = self.now
            self.say("nav.settle.lift", data, kind="ack")
        elif not new_depth:
            self.say("nav.settle.aborted", data, kind="ack")

    def left_halted(self) -> bool:
        """Ligger båten kvar utan fart fast kaptenen inte bett om det, och skälet är över? Under jakt är det vakthavandes sak."""
        return self._halted_t >= 0 and self.ship.ordered_speed == 0 and not self.own.sys.dmg.planes_jam and self.now - self._halted_t >= HALTED_ASK_S

    def _lifted_watch(self) -> None:
        """Båten har ingen fart, och kaptenen har inte bett om det: lättad från botten på en djuporder (clyde i krig, frö 70: still i en
        timme medan han sa ja till allt), eller stoppad av något som är över (maskins stopp för de fastnade djuprodren, frö 88: 78
        minuter). Navigatören ber om fart. Kaptenens eget fart 0 gäller."""
        s, sys, k = self.ship, self.own.sys, self.game.knowledge
        if s.ordered_speed > 0 or sys.on_bottom or sys.settle or self.own.surfaced or self._own_stop or sys.trim.hover or self.steer is not None \
                or self.vak is not None or sys.moored or self.icemap.latest(self.now) is not None:
            self._lifted_t = self._halted_t = -1    # farten är given, vi ligger där igen, eller så ska vi vara stilla (isen: `_still_watch`)
            return
        if self._halted_t < 0:
            self._halted_t = self.now
        if sys.dmg.planes_jam or s.speed > 0.3:
            self._halted_t = self.now               # stoppet behövs än
            return
        since = self._halted_t + HALTED_ASK_S if self._lifted_t < 0 else self._lifted_t + LIFTED_ASK_S
        if self.now < since or k.hunted(self.now) or k.torpedo_alarm(self.now):
            return                                  # jagade: farten är vakthavandes råd (`evasion.py`)
        # runt ett grund är kursen båtens, inte ett råd uppdragets steg får stoppa (`advice.Step`): annars låg vi kvar stilla
        data: dict = {"speed": LIFTED_KN, **({} if self._lifted_t >= 0 else {"halted": True})}
        turn = None if self.keeps_depth(s.course, min(s.ordered_depth, SHOAL_TURN_DEPTH_M)) else self._deep_turn()
        if turn is not None:
            data["course"] = turn                   # stoppade före ett grund: inte rakt på det igen
        self.suggest("lifted", "nav.suggest.way", data, order=(f"kurs {fmt_course(turn)}, " if turn is not None else "") + f"fart {LIFTED_KN}",
                     cooldown=LIFTED_AGAIN_S, level=Level.MISSION if turn is not None else Level.LEARN, follows=ANY)

    def _forget_lift_depth(self) -> None:
        """Kaptenen gav ett eget djup innan navigatören hunnit säga sitt ("fart 4, djup 60"): det sägs inte."""
        for r in self.game.queue.queued():
            if r.type in ("nav.settle.lift", "nav.settle.aborted"):
                r.data.pop("depth", None)

    def _depth_off_bottom(self, lying: bool) -> int:
        """Djupet när vi lämnar botten eller vägen dit: där vi är, men med marginalen över botten vi känner till
        (kortet, en färsk lodning, och ligger vi på den vår egen djupmätare). Har fienden oss går vi inte upp i
        skiktet eller genom det för det som ligger framåt, om djupet räcker där vi är: då håller `_shoal_guard` oss
        från grundet."""
        from ..officer import HUNTED_UP_DEPTH       # här: vakthavandes modul läser navigatörens
        depth = self.ship.depth - (SHOAL_MARGIN_M if lying else 0)
        limit = self.depth_limit()
        self._stay_down_depth = None
        if limit is None:
            return int(max(PERISCOPE_DEPTH, depth))
        if self.game.knowledge.hunted(self.now) and limit <= max(HUNTED_UP_DEPTH, self._layer()):
            here = [self.chart_depth_at(self.est_x, self.est_y)]
            here += [b.depth for b in self.bottom_soundings[-1:] if self.now - b.t <= SOUNDING_TRUST_S]
            safe = int(min(depth, self._over(min(here))))
            if safe > limit:
                self._stay_down_depth = safe
                self._stay_down_course = self.ship.ordered_course
                return safe
        return int(max(PERISCOPE_DEPTH, min(depth, limit)))

    def _layer(self) -> float:
        """Språngskiktet som sonar mäter det, 0 utan skikt."""
        from ..sonar_room import SonarRoom
        return self.game.station(SonarRoom).layer_depth() or 0.0

    def _shoal_guard(self) -> None:
        """Navigatören höll oss kvar under skiktet när vi lättade (`_depth_off_bottom`), och kaptenen har varken
        girat undan eller gett ett djup: stoppa före grundet, hellre än att gå upp till dem eller på grund."""
        s, held = self.ship, self._stay_down_depth
        if held is None:
            return
        if s.ordered_depth != held or self.own.sys.blowing:
            self._stay_down_depth = None        # ett annat djup är beordrat: det gäller
            return
        if self.steer is None and s.ordered_course is not None and self._stay_down_course is not None \
                and abs(angle_diff(s.ordered_course, self._stay_down_course)) > 10:
            self._stay_down_depth = None        # kaptenen har girat: `_shoal_watch` varnar för det nya
            return
        if s.ordered_speed <= 0:
            return
        v = s.speed * 1852 / 3600
        reach = v * v / (2 * DECEL_M_PER_S2) / 1852 + min(self.uncertainty(), GUARD_SIGMA_NM) + GUARD_AHEAD_NM
        # mitt i en gir gäller kursen vi går till
        b = math.radians(s.track if s.astern or s.ordered_course is None else s.ordered_course)
        dist = np.arange(0.0, reach + 0.02, 0.02)
        z = self.game.knowledge.bathymetry.depths(self.est_x + dist * math.sin(b), self.est_y + dist * math.cos(b))
        near = np.nonzero(z < held + SHOAL_MARGIN_M / 2)[0]
        if not len(near):
            return
        self._stay_down_depth = None
        self.steer = None
        s.order_speed(0)
        self._pending.discard("speed")
        self.say("nav.settle.shoal_stop", {"shoal": max(0.0, round(float(z.min()), -1)), "dist": float(dist[near[0]]),
                                           "depth": held, "astern": bool(s.astern)}, alarm=True)

    def _hunted_turn(self, limit: float, depth: float) -> float | None:
        """Jagade på `depth`, och grundet framåt kräver `limit`, så grunt att vakthavande säger nej till det:
        giren dit vi kan gå kvar under det. None om vi inte är jagade, farleden styr eller ingen gir räcker."""
        from ..officer import HUNTED_UP_DEPTH
        need = min(HUNTED_UP_DEPTH + 10, depth)
        if limit > HUNTED_UP_DEPTH or limit >= need or self.goal == "fairway" or \
                not self.game.knowledge.hunted(self.now):
            return None
        return self._deep_turn(max(SHOAL_TURN_DEPTH_M, need))

    def _order_ahead(self, v: float) -> None:
        """Fart framåt ur ett styruppdrag (följ, väntläget, vaken, stationen): på botten lättar vi först,
        annars ligger båten kvar medan navigatören säger kurs och fart (World flyttar den inte)."""
        if v > 0:
            self._lift()
        self.ship.order_speed(v)

    def _settle_watch(self) -> None:
        self._shoal_guard()
        s, sys = self.ship, self.own.sys
        if sys.on_bottom and not self._lay:
            self._own_stop = False              # ett fart 0 före nedläggningen gäller inte längre, ett som ges här gör det
        self._lay = sys.on_bottom
        if sys.blowing and (sys.settle or sys.on_bottom):
            sys.settle = sys.on_bottom = False
            return
        if sys.settle and not sys.on_bottom and s.speed <= SETTLE_DESCEND_KN \
                and s.ordered_depth < self._settle_aim:
            s.order_depth(self._settle_aim)
        if sys.on_bottom and self.game.knowledge.charged_close(self.now, window=10):
            self._bombed_on_bottom_t = self.now     # de hittade oss på botten: de kan det igen
        if sys.settle and not sys.on_bottom and s.depth >= self._settle_aim - 0.5:
            sys.settle = False
            self.say("nav.settle.not_reached", {"depth": s.depth}, alarm=True)

    def _settle_proposal(self) -> Proposal | None:
        """Förslag att lägga oss på botten: hot hållet, grunt och mjukt enligt kortet. Inte när de redan har oss:
        då ligger vi stilla under sjunkbomberna (mätt i Karibien, `kalibrering/README.md`); vid ett vrak gäller det än."""
        sys = self.own.sys
        k = self.game.knowledge
        if sys.settle or sys.on_bottom or not k.threat_held() \
                or self.own.surfaced or self._dive_forbidden_here():
            return None
        if {"inspelning", "första"}.intersection(k.order_tasks) and not k.hunted(self.now):
            return None                 # vi ska höra målet, inte gömma oss för det (FU1: starpom går igenom hur)
        if not k.hunted(self.now) and ("fyrar" in k.order_tasks and not self.lights_done() or self._mast_errand()):
            return None                 # staben väntar på fyrarna, eller vi gick just upp för en fix eller titt: inte till botten nu
        if self.in_world and not k.hunted(self.now) and (k.order_tasks & SEEKS or self.attack_pending() or self._task_just_given()):
            return None                 # vi ska efter målet, inte ligga still: starpom följde båda råden och lade oss på botten
        if (self.game.recalled() or self.crossing()) and not k.hunted(self.now):
            return None                 # hemkallade: vi ska ut, inte ligga still
        if not k.hunted(self.now) and self._radio_window_pending():
            return None                 # radion ska upp och ta emot: lägg oss inte på botten nu
        if k.charged_close(self.now) or self.in_world and k.hunted(self.now) and self.now - k.charged_t() <= CHARGED_LATELY_S:
            return None                 # de bombar redan där vi är, också när det senaste mönstret föll en bit bort: botten gömmer oss inte nu
        if k.hunted(self.now) and self.now - self._bombed_on_bottom_t < SETTLE_AFTER_BOMBED_S:
            return None                 # samma jagare hittade oss på botten nyss: inte en gång till
        if (p := self._wreck_proposal()) is not None:
            return p
        if k.hunted(self.now):
            return None
        here = self.bottom_here()
        if here is None or here[1] is None or here[1] == "klippa" or here[0] > SETTLE_SUGGEST_MAX_M:
            return None
        return Proposal(2, "settle", "nav.suggest.settle", "botten",
                        {"depth": round(here[0], -1), "kind": here[1]},
                        quality=self._shoal_quality(), cooldown=1200, level=self._hide_level())

    def _task_just_given(self) -> bool:
        """Föreslog navigatören nyss kursen mot uppdraget?"""
        return any(key.startswith("task_") and self.now - t < TASK_NEW_S for key, t in self._suggested.items())

    def _hide_level(self) -> Level:
        """Nivån för botten och vraket. Pågår uppdraget krävs en fara som gäller oss (ekot, radarn, flyget): mot ett fartyg som bara är nära
        räcker djupet, och botten är att ge upp (starpom lade båten där fem gånger under ett fotouppdrag)."""
        return Level.LEARN if self.game.step() is not None and self.game.danger_now() in (None, "ship", "close") else Level.ESCAPE

    def _mast_errand(self) -> str:
        from ..sonar_room import SonarRoom
        return self.game.station(SonarRoom).mast_errand()

    def _bottom_vetoed(self, order: str) -> bool:
        """Botten medan de har oss: nej, också till ett förslag som gjordes innan jakten började (det står
        obesvarat eller väntar bakom ett larm). Vid ett vrak gäller botten än."""
        if not self.game.knowledge.hunted(self.now) or \
                not any(isinstance(self.game.registry.parse(p), SettleOnBottom) for p in split_orders(order)):
            return False
        p = self._wreck_proposal()
        return p is None or p.key != "wreck_settle"

    def _wreck_proposal(self) -> Proposal | None:
        """Ett vrak på kortet nära, på ett djup vi kan ligga på: kurs dit, och vid det botten (vårt eko
        smälter ihop med vrakets)."""
        chart = self.game.knowledge.bathymetry
        if chart is None or not chart.wrecks:
            return None
        w = min(chart.wrecks, key=lambda w: distance(self.est_x, self.est_y, w.x, w.y))
        r = distance(self.est_x, self.est_y, w.x, w.y)
        depth = chart.depth_at(w.x, w.y)
        if r > WRECK_SUGGEST_NM or depth > min(SETTLE_SUGGEST_MAX_M, self.hull_depth()) or \
                chart.bottom_type(w.x, w.y) == "klippa":
            return None
        if r <= WRECK_AT_NM:
            return Proposal(2, "wreck_settle", "nav.suggest.wreck_settle", "botten", {}, cooldown=600,
                            level=self._hide_level())
        name = next((n for n, wp in self.game.knowledge.waypoints.items()
                     if wp.source == "kortet" and (wp.x, wp.y) == (w.x, w.y)), None)
        if name is None or not self.path_clear(w.x, w.y):
            return None
        if self.heading_for is not None and self.heading_for[0] == name and self.ship.ordered_speed > 0 and \
                abs(angle_diff(self.ship.ordered_course, bearing_to(self.est_x, self.est_y, w.x, w.y))) < WRECK_ON_WAY_DEG:
            return None                 # vi är redan på väg dit
        return Proposal(2, "wreck", "nav.suggest.wreck", f"kurs mot {name}",
                        {"range": r, "course": bearing_to(self.est_x, self.est_y, w.x, w.y), "depth": depth},
                        quality=self._shoal_quality(), cooldown=1200, level=self._hide_level())

    def _radio_window_pending(self) -> bool:
        """Väntar eller pågår ett sambandstillfälle som radion inte klarat av (eget instrument:
        radions schema)?"""
        from ..radio import RadioStation
        try:
            radio = self.game.station(RadioStation)
        except KeyError:
            return False
        return radio.window_pending() is not None

    def _unstick_watch(self) -> None:
        """Fast mot land eller stoppade tvärt mot en isvägg: föreslå att gå loss åt andra
        hållet, sakta (back om fören tog i, framåt om aktern gjorde det). Efter en grundstötning
        behövs det inte: båten lyfts upp från botten och kommer loss av sig själv. Inte heller när vi just lättat från
        botten (kölen har kontakt några sekunder till), och aldrig under jakt: med rådet gick båten akterut i 2 knop
        mitt under bomberna."""
        s, sys = self.ship, self.own.sys
        if sys.settle or sys.on_bottom or self.now % 5 or self.now - self._off_bottom_t < LIFT_CLEAR_S or \
                self.game.knowledge.hunted(self.now):
            return
        stop = sys.hull_stop
        if stop is not None and stop[2] == "ice" and not sys.bottom_contact and \
                (stop[0] == self._ice_shallow_t or s.depth < SAFE_ICE_DEPTH - 1 and self._keels_below()):
            return                          # ned under kölen som stoppade oss (`_keel_watch`): back och fart gav nya stötar
        if s.astern and stop is not None and not stop[1] and stop[2] != "bottom" and \
                not sys.bottom_contact and \
                UNSTICK_CLEAR_S <= self.now - stop[0] <= 3 * UNSTICK_CLEAR_S:
            # backat loss: fören är fri, gå framåt bort från grundet (en gir i fart framåt)
            c = self._away_course()
            self.suggest("unstuck", "nav.suggest.unstuck", {"course": c, "speed": UNSTICK_AHEAD_KN},
                         order=f"kurs {fmt_course(c)}, fart {UNSTICK_AHEAD_KN:.0f}", cooldown=900,
                         level=Level.SAVE)
            return
        if s.speed > 0.3:
            return
        pressed = sys.bottom_contact and s.ordered_speed > 0
        recent = stop is not None and stop[2] == "ice" and self.now - stop[0] <= UNSTICK_WINDOW_S \
            and s.ordered_speed == 0
        if not (pressed or recent):
            return
        stern = s.ordered_astern if pressed else stop[1]
        order = f"fart {UNSTICK_KN:.0f}" if stern else f"back {UNSTICK_KN:.0f}"
        self.suggest("unstick", "nav.suggest.unstick",
                     {"stern": stern, "speed": UNSTICK_KN, "ice": not pressed and self.under_ice()},
                     order=order, cooldown=300, level=Level.SAVE)

    def _away_course(self) -> float:
        """Kursen bort från grundet: den med djupast vatten framåt på kortet, annars motsatt."""
        s = self.ship
        options = [(c, self.chart_ahead(c)) for c in
                   (norm360(s.course + sgn * a) for a in LAND_TURNS for sgn in (1, -1))]
        options = [(c, a[0]) for c, a in options if a is not None]
        if not options:
            return norm360(s.course + 180)
        return max(options, key=lambda o: o[1])[0]

    def _shoal_quality(self) -> Quality:
        sigma = self.uncertainty()
        return Quality.GOD if sigma < 0.25 else Quality.OSAKER if sigma < 0.6 else Quality.DALIG

    def _shoal_watch(self) -> None:
        if self.now % SHOAL_CHECK_S:
            return
        if self.own.sys.settle or self.own.sys.on_bottom:
            return
        if (p := self._settle_proposal()) is not None:
            self.propose(p)
        if self._land_watch():
            return
        kb = self.known_bottom()
        if kb is None:
            return
        shoal, dist, sounded = kb
        s = self.ship
        limit = self.depth_limit()
        if s.ordered_depth <= limit:
            return                          # på väg upp, eller redan grunt nog
        turn = None
        if not sounded and not s.astern:
            # jagade säger vakthavande nej till djupet: då är giren det enda som håller oss från grundet
            turn = self._hunted_turn(limit, s.ordered_depth)
            if turn is None and limit < SHOAL_TURN_DEPTH_M and self.steer is None:
                turn = self._deep_turn()
        if turn is not None:
            # hellre en gir än upp på periskopdjup för en bank (clyde-in frö 11: "djup 18" för 40 m
            # framåt, fartygsradarn "mycket stark" och ned igen en minut senare)
            if self.suggest("shoal_turn", "nav.suggest.shoal_turn",
                            {"shoal": round(shoal, -1), "dist": dist, "depth": limit, "course": turn},
                            order=f"kurs {fmt_course(turn)}", cooldown=300, quality=self._shoal_quality(),
                            alarm=dist * 60 / max(s.speed, 0.5) < 3, level=Level.SAVE):
                self._shoal_turned = (self.now, turn)
            return
        minutes = dist * 60 / max(s.speed, 0.5)
        self.suggest("shoal", "nav.suggest.shoal",
                     {"shoal": round(shoal, -1), "dist": dist, "depth": limit, "sounded": sounded,
                      **({"astern": True} if s.astern else {})},
                     order=f"djup {limit:.0f}", cooldown=300,
                     quality=Quality.SAKER if sounded else self._shoal_quality(),
                     alarm=minutes < 3, level=Level.SAVE)

    def keeps_depth(self, course: float, depth: float = SHOAL_TURN_DEPTH_M) -> bool:
        """Går kursen utan att kortet tvingar oss grundare än `depth`? För andra stationers
        kursförslag (bandet i Clyde) när navigatören hellre girar än går upp för en bank."""
        ahead = self.chart_ahead(course)
        return ahead is None or ahead[0] - SHOAL_MARGIN_M >= depth

    def _deep_turn(self, depth: float = SHOAL_TURN_DEPTH_M) -> float | None:
        """Närmaste gir (LAND_TURNS) där kortet framåt låter oss stanna på minst `depth`."""
        s = self.ship
        for a in LAND_TURNS:
            for sgn in (1, -1):
                c = norm360(s.course + sgn * a)
                if self.keeps_depth(c, depth):
                    return round(c) % 360
        return None

    def water_dist(self, course: float) -> float:
        """Avstånd (nm) längs kursen tills kortet visar vatten nog för periskopdjup; inf om inte
        inom WATER_LOOK_NM. Används när kortet visar land där besticket står."""
        chart = self.game.knowledge.bathymetry
        if chart is None:
            return math.inf
        b = math.radians(course)
        dist = np.arange(0.0, WATER_LOOK_NM + 0.01, 0.02)
        z = chart.depths(self.est_x + dist * math.sin(b), self.est_y + dist * math.cos(b))
        ok = np.nonzero(z >= LAND_CLEAR_M)[0]
        return float(dist[ok[0]]) if len(ok) else math.inf

    def on_chart_land(self) -> bool:
        """Visar kortet land där besticket står? Vi flyter, så kortet (eller besticket) är fel."""
        chart = self.game.knowledge.bathymetry
        return chart is not None and chart.depth_at(self.est_x, self.est_y) <= 0

    def course_safe(self, course: float) -> bool:
        """Går kursen bort från kortets land? För andra stationers kursförslag (plottets ben)."""
        if self.game.knowledge.bathymetry is None:
            return True
        if self.on_chart_land():
            best = min(self.water_dist(c) for c in range(0, 360, 15))
            return self.water_dist(course) <= best + 0.1
        ahead = self.chart_ahead(course)
        return ahead is None or ahead[0] >= LAND_CLEAR_M or ahead[1] >= LAND_SAFE_NM

    def inside(self, course: float) -> bool:
        """Håller kursen oss kvar i havet en bit till (`EDGE_LEG_NM`), innan navigatören ber oss vända (`EDGE_NM`)? För sonars gir och plottets
        ben: de förde oss ut över kanten, och en stund senare kom "vi är på väg ut". Är vi redan utanför håller bara en kurs nära vägen in
        (`WAY_IN_DEG`). Bara i världen; på väg ut gäller ingen kant."""
        if not self.in_world or self.game.escape_nm is not None or self.crossing():
            return True
        if self.outside():
            return self.heads_in(course)
        b, far = math.radians(course), self.area_nm - EDGE_NM
        return not any(v > 1e-9 and at + EDGE_LEG_NM * v > far or v < -1e-9 and at + EDGE_LEG_NM * v < EDGE_NM
                       for at, v in ((self.est_x, math.sin(b)), (self.est_y, math.cos(b))))

    def outside(self) -> bool:
        """Är vi enligt besticket utanför linjen där navigatören ber oss vända?"""
        return not all(EDGE_NM <= at <= self.area_nm - EDGE_NM for at in (self.est_x, self.est_y))

    def heads_in(self, course: float) -> bool:
        """För kursen oss in mot havets mitt, dit navigatören vill?"""
        mid = self.area_nm / 2
        return abs(angle_diff(course, bearing_to(self.est_x, self.est_y, mid, mid))) <= WAY_IN_DEG

    def _out_of_area(self) -> bool:
        """Ska navigatören be oss vända in i området? I världen inte när kursen redan för oss in: vi är då inte på väg ut."""
        s = self.ship
        return not self.crossing() and self.outside() and not (
            self.in_world and s.ordered_speed > 0 and s.ordered_course is not None and self.heads_in(s.ordered_course))

    def leg_ok(self, course: float) -> bool:
        """Kursen för en lyssningsgir eller ett ben: fri från kortets land och kvar i havet."""
        return self.course_safe(course) and self.inside(course)

    def turn_asked_t(self) -> int:
        """När navigatören senast bad om en gir undan land, grund eller havets kant: de andras råd om kursen väntar då."""
        return max(self._suggested.get(k, -10**9) for k in ("land", "shoal_turn", "chart_land", "area"))

    def _land_watch(self) -> bool:
        """Land eller vatten för grunt även på periskopdjup framåt: föreslå en gir."""
        s = self.ship
        if s.speed < 0.5:
            return False
        if self.on_chart_land():
            # kortet ligger fel här (strandlinjen är förskjuten): närmaste vatten på kortet
            dists = [(self.water_dist(c), c) for c in range(0, 360, 15)]
            d, c = min(dists)
            if d == math.inf or abs(angle_diff(c, s.course)) < 20 and \
                    self.water_dist(s.course) <= d + 0.1:
                return True
            self.suggest("chart_land", "nav.suggest.chart_land", {"course": c, "dist": d},
                         order=f"kurs {fmt_course(c)}", cooldown=300,
                         quality=self._shoal_quality(), alarm=True, level=Level.SAVE)
            return True
        ahead = self.chart_ahead()
        if ahead is None or ahead[0] >= LAND_CLEAR_M:
            return False
        if s.astern:
            # vi backar mot land: en gir hjälper inte (rodret tar dåligt), stoppa
            minutes = ahead[1] * 60 / max(s.speed, 0.5)
            self.suggest("land_astern", "nav.suggest.land_astern",
                         {"shoal": ahead[0], "dist": ahead[1]}, order="stopp", cooldown=120,
                         quality=self._shoal_quality(), alarm=minutes < 4, level=Level.SAVE)
            return True
        if self.goal == "fairway" and (p := self._fairway_point()) is not None and \
                ahead[1] > distance(self.est_x, self.est_y, *p) + 0.1:
            return True                         # landet ligger bortom girpunkten i farleden
        options = [(c, self.chart_ahead(c)) for c in
                   (norm360(s.course + sgn * a) for a in LAND_TURNS for sgn in (1, -1))]
        options = [(c, a[0]) for c, a in options if a is not None]
        if not options:
            return True
        best = max(options, key=lambda o: o[1])
        t, turn = self._shoal_turned
        if self.now - t <= ONE_TURN_S and (way := self.chart_ahead(turn)) is not None and way[0] >= LAND_CLEAR_M:
            best = (turn, way[0])           # giren vi nyss föreslog går klar också här: inte åt andra hållet en minut senare
        if best[1] < ahead[0] + 10:
            return True                     # ingen kurs är bättre: säg inget nytt
        minutes = ahead[1] * 60 / max(s.speed, 0.5)
        if self.suggest("land", "nav.suggest.land",
                        {"shoal": ahead[0], "dist": ahead[1], "course": best[0]},
                        order=f"kurs {fmt_course(best[0])}", cooldown=120,
                        quality=self._shoal_quality(), alarm=minutes < 4, level=Level.SAVE):
            self._shoal_turned = (self.now, best[0])        # samma gir medan vi svänger dit, om den fortfarande går klar
        return True

    def _echo(self) -> float:
        """Ekolodet: en sensor. Lodar botten rakt under oss (hörs) och loggar lodningen."""
        world, s = self.world, self.ship
        world.emit(Transient("echosounder", s.x, s.y, s.depth,
                             acoustics.ECHO_SOUNDER_LEVEL, self.own.id, self.now))
        bottom = world.env.bottom_at(s.x, s.y)
        under = round(bottom - s.depth + self.rng.gauss(0, 2 + bottom * 0.005), -1)
        self.bottom_soundings.append(BottomSounding(self.now, s.depth + under,
                                                    self.est_x, self.est_y))
        self._wreck_echo(world, s, s.depth + under)
        return s.depth + under

    def _wreck_echo(self, world, s, bottom: float) -> None:
        """Ekolodet rakt över ett vrak: ett föremål som reser sig ur botten. Står ett vrak på kortet nära
        besticket är det det: en fix (kortets läge, kortets fel)."""
        w = wreck_near(world.env.seabed, s.x, s.y, WRECK_ECHO_NM)
        if w is None:
            return
        chart = self.game.knowledge.bathymetry
        charted = wreck_near(chart, self.est_x, self.est_y, WRECK_FIX_NM)
        data = {"height": round(w.height_m), "depth": round(bottom, -1)}
        if charted is None:
            self.say("nav.wreck", {**data, "charted": False})
            return
        sigma = max(WRECK_FIX_SIGMA_NM, chart.accuracy_nm * 0.3)
        self._apply_fix(charted.x, charted.y, sigma)
        self.say("nav.wreck", {**data, "charted": True, "what": charted.what, "sigma": sigma})
