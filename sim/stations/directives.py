"""Direktiven till starpom (H2): kaptenen säger från hytten vad patrullen ska göra, hur försiktigt och när han vill bli ringd.

    direktiv posten | patrullera | följ S-3 | håll undan | inget      uppgiften
    direktiv tyst | normal | snabb                                    försiktigheten: farten (tyst: smygmotorn, snabbt: djupare)
    direktiv ring alltid | örlog | fara                               när starpom ringer

Starpom ger vanliga order inom sitt mandat (`FirstOfficer`, `by="starpom"`), var `STEP_S`. Rådens ordning gäller: har
fienden oss, eller pågår en fara (`Concern` på nivå 1–2), väntar direktivet, och ett råd som just följts står fast
(`Game.advice_wait`). Det kaptenen beordrat per telefon efter direktivet gäller före det: en kurs avslutar uppgiften, en
fart gäller tills nästa direktiv. Uppgiften gäller medan starpom har befälet; försiktigheten och ringandet står kvar till nästa gång.
Allt ur kunskapen och egna instrument.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

from .. import acoustics, phrases
from .. import russian as R
from ..advice import Level
from ..fmt import fmt_course
from ..geo import angle_diff, bearing_to, distance
from ..moteskurs import AWAY, LATE, MEET_MAX_H, NEAR, Meet
from ..orders import DESIG, CommandSpec, Order, desig
from ..reports import Quality
from .navigation import SetSpeed, SettleOnBottom
from .trim import Hover

STEP_S = 30
AGAIN_S = 300                   # samma order igen (den gick inte att utföra) tidigast så här långt efter
QUIET_KN, NORMAL_KN, FAST_KN = 4, 8, 14
CARE_KN = {"quiet": QUIET_KN, "normal": NORMAL_KN, "fast": FAST_KN}
CAVITATION_MARGIN_KN = 1        # aldrig närmare farten där propellern kaviterar
FAST_DEPTH_M = 150              # snabbt: så djupt, där propellern tål mer
CREEP_BATTERY = 0.6             # tyst: smygmotorn när batteriet räcker
POST_NEAR_NM = 2.0              # framme vid posten: då patrullerar vi där
LATE_HOLD_S = 300               # hinner vi inte fram ska det stå sig så länge innan starpom säger det
AREA_NM = 3.0                   # patrullera: så långt från mitten vänder vi
AREA_KN = 5
EDGE_GAIN_NM = 1.0             # hindrar områdets kant mötet går starpom bara dit om vi kommer så mycket närmare
EVADE_NM = 10.0                 # håll undan: fartyg närmare än så (eller utan avstånd)
EVADE_OFF_DEG = 60              # kursen duger när den bär så här långt från fartyget
EVADE_DEPTH_M = 100
EVADE_KN = 8                    # utan ett direktiv om farten; alltid under kavitationsfarten
CLEAR_NM = 3.0                  # så långt fram ska kortet visa vatten på kursen
TASKS = ("post", "area", "follow", "evade")


@dataclass(frozen=True)
class Directive(Order):
    """axis: task, care eller ring; value: det som gäller (None: ingen uppgift)."""
    axis: str
    value: str | None = None
    designation: str | None = None


@dataclass(frozen=True)
class Directives:
    """Det som gäller. centre: mitten vi patrullerar kring; t: när uppgiften och farten gavs."""
    task: str | None = None
    designation: str | None = None
    centre: tuple[float, float] | None = None
    task_t: int = 0
    care: str | None = None         # None: farten står som den är
    care_t: int = 0
    ring: str = "warships"


def _spec(pattern: str, axis: str, value: str | None, help: str = "") -> CommandSpec:
    return CommandSpec(r"(?:direktiv|starpom) " + pattern, lambda m: Directive(axis, value), help)


COMMANDS = [
    _spec(r"(?:gå |ga )?(?:till )?posten", "task", "post", "direktiv posten (patrullera, följ S-1, håll undan, inget)"),
    _spec(r"patrullera(?: här| har)?", "task", "area"),
    CommandSpec(r"(?:direktiv|starpom) (?:följ|folj) " + DESIG, lambda m: Directive("task", "follow", desig(m[1]))),
    _spec(r"(?:håll|hall) undan", "task", "evade"),
    _spec(r"(?:inget|ingen uppgift|håll kursen|hall kursen)", "task", None),
    _spec(r"tyst", "care", "quiet", "direktiv tyst (normal, snabb)"),
    _spec(r"normal(?:t)?", "care", "normal"),
    _spec(r"snabb(?:t)?", "care", "fast"),
    _spec(r"ring (?:alltid|(?:vid )?varje kontakt)", "ring", "contacts", "direktiv ring alltid (örlog, fara)"),
    _spec(r"ring (?:(?:vid )?(?:örlogsfartyg|orlogsfartyg|örlog|orlog))", "ring", "warships"),
    _spec(r"ring (?:bara )?(?:vid )?fara", "ring", "danger"),
]

DIVING_M = 5                    # så långt kvar till det beordrade djupet: vi är på väg ned (`_care_order`)
TASK_WORDS = {"post": "till posten", "area": "patrullera här", "evade": "håll undan", None: "håll kursen"}
CARE_WORDS = {"quiet": "tyst", "normal": "normal", "fast": "snabb"}
RING_WORDS = {"contacts": "varje kontakt", "warships": "örlogsfartyg", "danger": "bara fara"}
# det som ringer också när kaptenen bara vill bli ringd vid fara: fristerna i ordern, och telegrammen om vändpunkten och hemkallelsen
ALWAYS_RINGS = frozenset({"time", "window", "turned"})
REFUSED = {
    "post": "Ordern har ingen post att gå till.",
    "follow": "Vi har ingen kontakt med {designation}.",
    "not_xo": "Direktiven gäller när jag har befälet (gå hytten).",
}


def task_words(d: Directives) -> str:
    return f"följ {d.designation}" if d.task == "follow" else TASK_WORDS[d.task]


def words(d: Directives) -> tuple[str, str, str]:
    """Uppgiften, försiktigheten och när han ringer, som de står på skrivbordet."""
    return task_words(d), CARE_WORDS.get(d.care, "farten som den är"), RING_WORDS[d.ring]


phrases.register({
    "xo.directive": lambda d: "Uppfattat, kapten. " + {
        "task": {"post": "Vi går till posten.", "area": "Vi patrullerar här.", "evade": "Vi håller undan från fartygen.",
                 "follow": f"Vi följer {d.get('designation')}.", None: "Vi håller kursen vi har."},
        "care": {"quiet": "Vi går tyst.", "normal": "Vi går normal fart.",
                 "fast": "Vi går djupt och fort, så länge propellern inte kaviterar."},
        "ring": {"contacts": "Jag ringer vid varje kontakt.", "warships": "Jag ringer när vi får ett örlogsfartyg i plottet.",
                 "danger": "Jag ringer bara vid fara och när en tid i ordern går ut. Resten läggs på skrivbordet."},
    }[d["axis"]][d["value"]],
    "xo.directive.refused": lambda d: "Kapten, starpom. " + REFUSED[d["why"]].format(**d),
})
phrases.register_ru({
    "xo.directive": lambda d: "Есть, товарищ командир.",
    "xo.directive.refused": lambda d: f"{R.CAPTAIN}, старпом. Выполнить не могу.",
})


class DirectiveMixin:
    """Direktiven i `FirstOfficer`. Klassens värde gäller också båtar ur äldre sparfiler."""
    directives: Directives = Directives()
    _directed: tuple[tuple[str, int], ...] = ()     # orderna direktivet gett: (ordern, när)
    _post_noted: tuple[int, int] | None = None          # … och att vi inte kommer närmare posten
    _late: tuple[int, int, int | None] | None = None    # … och att vi inte hinner fram till målet: (ordern, direktivet, sedan när; None: sagt)
    _way_told: tuple[int, int, int, str] | None = None  # det av de två han senast sagt: (ordern, direktivet, farten, NEAR, LATE eller AWAY)
    _tail_noted: tuple[int, int, int] | None = None     # (ordern, direktiven) då starpom sagt att farten väntar (svansen)
    stopped_t: int | None = None    # kaptenens egen stopporder (`fart 0`, `ligg still`), tills någon ger en ny fart

    def _directive_order(self, o: Order) -> bool:
        if not isinstance(o, Directive):
            return False
        why = self._refuse_directive(o)
        if why is not None:
            self.say("xo.directive.refused", {"why": why, "designation": o.designation})
            return True
        d, now = self.directives, self.now
        if o.axis == "task":
            if self.spool is not None and self.spool.what == "goal" and o.value != "post":
                self._reached({"what": "goal_off", "name": self.spool.name})
            nav = self._nav()
            if d.task == "follow" and o.value != "follow" and nav is not None and nav.goal == "follow":
                self._xo_command(f"kurs {fmt_course(self.own.state.ordered_course)}")
            self.directives = replace(d, task=o.value, designation=o.designation, task_t=now,
                                      centre=self.game.own_position_estimate() if o.value == "area" else None)
        elif o.axis == "care":
            self.directives = replace(d, care=o.value, care_t=now)
        else:
            self.directives = replace(d, ring=o.value)
        self._directed = ()
        self.say("xo.directive", {"axis": o.axis, "value": o.value, "designation": o.designation}, kind="ack", extra_delay=-1)
        if self.directives.task == "evade" and self._lies_still():
            self._note("Vi ligger still, som ni beordrade. För att hålla undan behöver jag fart: ge en fart eller direktiv tyst.")
        self._direct()
        return True

    def _refuse_directive(self, o: Directive) -> str | None:
        if not self.in_command:
            return "not_xo"
        if o.value == "post" and self._post_order() is None:
            return "post"
        if o.value == "follow":
            tr = self.game.knowledge.track(o.designation)
            if tr is None or not tr.held or tr.last_bearing is None:
                return "follow"
        return None

    def _end_task(self, note: str = "") -> None:
        self.directives = replace(self.directives, task=None, designation=None, centre=None)
        self._note(note)

    # --- så här utförs de -------------------------------------------------------
    def _directs(self, order: str | None, level: Level, again_s: int = AGAIN_S) -> None:
        """Ge ordern om inget viktigare går före, och inte samma order om och om igen."""
        old = tuple(x for x in self._directed if self.now - x[1] < again_s)
        if order is None or any(o == order for o, _ in old) or self.game.advice_wait(order, level) is not None:
            return
        self._directed = (*old, (order, self.now))
        self._xo_command(order)

    def _xo_command(self, order: str) -> None:
        self.decisions.append((self.game.clock_str()[:5], order))
        self.game.log(f"STARPOM enligt direktivet: {order!r}")
        self.game.command(order, by="starpom")

    def _in_danger(self) -> bool:
        """Rädda båten och undkomma går före direktivet (`sim/advice.py`)."""
        k = self.game.knowledge
        return k.hunted(self.now) or any(c.level <= Level.ESCAPE for c in self.game.concerns())

    def _direct(self) -> None:
        if not self.in_command or self._in_danger():
            return
        if self._keep_off():                # utloggad i ett anfall: eskorten stänger vägen in (`keep_off.py`)
            pass
        elif self._to_goal():               # `tid till målet`: dit går vi, också de sista sjömilen vid posten
            self._directs(self._under_way(self._goal_order()), Level.MISSION, STEP_S)     # nära målet ändras bäringen fort
        elif self.directives.task is not None:
            self._directs(self._under_way(self._task_order()), Level.MISSION)
        self._directs(self._care_order(), Level.ROUTINE)

    def _under_way(self, order: str | None) -> str | None:
        """Till posten eller runt den ligger vi inte stilla: utan ett direktiv om farten går vi `AREA_KN`."""
        d, st, own = self.directives, self.own.state, self.own
        if d.task not in ("post", "area") or d.care is not None or st.ordered_speed >= 1 or self._phoned("speed", d.task_t) or \
                own.sys.on_bottom or own.sys.settle or (order or "").startswith(("väntläget", "sök")) or \
                (nav := self._nav()) is None or nav.steer is not None or nav.vak is not None or nav.ice_first() or \
                (radio := self._radio()) is not None and radio.busy_up():
            return order
        return ", ".join(x for x in (order, f"fart {AREA_KN}") if x)

    def _phoned(self, slot: str, since: int) -> bool:
        """Har kaptenen beordrat något annat per telefon sedan direktivet?"""
        return slot in self.phone_orders and self.phone_orders[slot][0] > since

    def _note_stop(self, o: Order, own: bool) -> None:
        """Kaptenens egen stopporder gäller tills någon ger en annan fart. own: ordern är hans, inte ett råd han sagt ja till."""
        if isinstance(o, (SetSpeed, SettleOnBottom, Hover)):
            stop = isinstance(o, Hover) or isinstance(o, SetSpeed) and o.speed == 0 and not o.astern
            self.stopped_t = self.now if own and stop else None

    def _lies_still(self) -> bool:
        """Ligger vi still för att kaptenen själv beordrat det, och har han inte sagt något om farten sedan dess?"""
        return self.stopped_t is not None and self.own.state.ordered_speed < 1 and \
            (self.directives.care is None or self.directives.care_t < self.stopped_t)

    def _shaking_tail(self) -> bool:
        """Skakar vi av oss en skuggare (uppdraget svansen) bestämmer vakthavandes råd farten och framdrivningen: gick starpom upp på turbin
        enligt `normal` eller `snabb` började den tysta tiden om var gång. Han säger det en gång per order och direktiv. `tyst` står kvar."""
        k, d = self.game.knowledge, self.directives
        if "svansen" not in k.order_tasks or d.care == "quiet" or d.care is None and d.task != "evade":
            return False
        if self._tail_noted != (key := (k.order_tasks_t, d.care_t, d.task_t)):
            self._tail_noted = key
            self._note("Så länge vi skakar av oss skuggaren går vi tyst: farten i direktivet väntar.")
        return True

    def _task_order(self) -> str | None:
        d, nav = self.directives, self._nav()
        if nav is None:
            return None
        if self._phoned("course", d.task_t):
            self._end_task("Uppgiften är avslutad: ni gav en ny kurs.")
            return None
        if nav.fix_first() or (radio := self._radio()) is not None and radio.busy_up():
            return None                     # fixen, eller sambandet uppe vid ytan: först det
        match d.task:
            case "post":
                return self._to_post()
            case "area":
                return self._around(*d.centre)
            case "follow":
                tr = self.game.knowledge.track(d.designation)
                if tr is None or not tr.held:
                    self._end_task(f"Vi har tappat {d.designation} och håller kursen.")
                    return None
                return None if nav.goal == "follow" else f"följ {d.designation}"
            case "evade":
                return self._away()
        return None

    # posten
    def _post_order(self) -> str | None:
        """Ordern dit staben vill ha oss, eller None om ordern inte har någon plats."""
        k = self.game.knowledge
        if "råken" in k.order_tasks:
            return "sök råk"
        if "inspelning" in k.order_tasks and k.task_place is not None or \
                "foto" in k.order_tasks and any(n.lower() == "nätet" for n in k.waypoints):
            return "väntläget"
        return f"kurs mot {k.task_place}" if k.task_place in k.waypoints else None

    def _to_post(self) -> str | None:
        k, nav, order = self.game.knowledge, self._nav(), self._post_order()
        if order is None:
            self._end_task("Ordern har ingen post längre, vi håller kursen.")
            return None
        if not order.startswith("kurs"):
            return None if nav.steer is not None else order
        if nav.steer is not None:
            return None                     # navigatören styr redan (farleden, anfallet)
        x, y = k.waypoints[k.task_place].at(self.now)
        if distance(*self.game.own_position_estimate(), x, y) <= POST_NEAR_NM:
            if k.waypoints[k.task_place].motion is None:
                self.directives = replace(self.directives, task="area", centre=(x, y))
                self._note(f"Vi är framme vid posten ({k.task_place}) och patrullerar där.")
            return None
        if nav.ice_first():
            return None                     # först ned under kölarna: navigatören föreslår djupet
        met = nav.way_to(k.task_place)
        if met is not None and met.edge is not None and (       # området eller tiden tar slut före mötet: bara om det för oss närmare
                met.kind == AWAY or distance(*self.game.own_position_estimate(), x, y) - met.nearest < EDGE_GAIN_NM):
            return self._no_closer(met)
        self._late_note(met)
        if met is not None and met.edge is not None:
            return order if abs(angle_diff(met.course, self.own.state.ordered_course)) > 5 else None
        way = self._way_to(k.task_place, AREA_KN)
        if way is not None and way.moving:  # ett mål som går: mötet, samma väg som vakthavandes råd (`freighter.py`)
            if way.on:
                return None
            if way.course is not None:
                return f"kurs {fmt_course(way.course)}"
        if met is not None and met.kind == AWAY:
            return self._no_closer(met)
        c = nav.course_to(k.task_place)     # också mot det vi inte hinner: navigatörens kurs, inte bäringen
        return order if abs(angle_diff(c, self.own.state.ordered_course)) > 5 else None

    def _late_note(self, met: Meet | None) -> None:
        """Hinner vi inte fram till ett mål som går, säger starpom det på väg dit, en gång per order och direktiv: förut kom beskedet först
        när målet redan gick ifrån oss. `LATE_HOLD_S`: farten kan vara sänkt en stund för att lyssna."""
        k, d = self.game.knowledge, self.directives
        order = (k.order_tasks_t, d.task_t)
        if self._late is not None and self._late[:2] == order and self._late[2] is None:
            return
        if met is None or met.kind not in (NEAR, LATE) or met.kind == NEAR and met.nearest <= POST_NEAR_NM or self._way_said(AWAY):
            self._late = None
            return
        if self._late is None or self._late[:2] != order:
            self._late = (*order, self.now)
        if self.now - self._late[2] < LATE_HOLD_S:
            return
        self._late = (*order, None)
        self._way_told = (*order, self._way_kn(), met.kind)
        self._note(f"Vi hinner inte fram till {k.task_place} i den här farten: som närmast {max(1, round(met.nearest))} sjömil, "
                   f"om cirka {max(1, round(met.hours * 60))} minuter." if met.kind == NEAR else
                   f"Vi når inte {k.task_place} inom {MEET_MAX_H:.0f} timmar i den här farten.")

    def _way_kn(self) -> int:
        return round(self.own.state.ordered_speed)

    def _way_said(self, *kinds: str) -> bool:
        """Har starpom redan sagt något av det om vägen till posten, i den här ordern, det här direktivet och den här farten?"""
        return self._way_told is not None and self._way_told[3] in kinds and \
            self._way_told[:3] == (self.game.knowledge.order_tasks_t, self.directives.task_t, self._way_kn())

    def _no_closer(self, met: Meet) -> None:
        """Målet går ifrån oss: starpom följer det inte ut över områdets kant (navigatören bad honom vända, och tio minuter senare gick han
        ut igen). Han håller kursen och säger det en gång per order och direktiv. Har han sagt hur nära vi kommer säger han inte emot det
        medan den passagen ännu är framför oss."""
        k, d = self.game.knowledge, self.directives
        self._late = None if self._late is not None and self._late[2] is not None else self._late
        if met.kind != AWAY and self._way_said(NEAR, LATE):
            return
        if self._post_noted != (key := (k.order_tasks_t, d.task_t)):
            self._post_noted = key
            self._way_told = (*key, self._way_kn(), AWAY)
            self._note(f"Vi kommer inte närmare posten ({k.task_place}) i den här farten och håller kursen.")

    # patrullera
    def _clear(self, course: float) -> bool:
        return self._nav()._clear_path(*self.game.own_position_estimate(), course, CLEAR_NM)

    def _pick(self, want: float) -> str | None:
        """Kursen närmast `want` med vatten framför enligt kortet."""
        for off in (0, 30, -30, 60, -60, 90, -90):
            if self._clear(c := (want + off) % 360):
                return f"kurs {fmt_course(c)}"
        return None

    def _around(self, x: float, y: float) -> str | None:
        ex, ey = self.game.own_position_estimate()
        if distance(ex, ey, x, y) < AREA_NM:
            return None
        home = bearing_to(ex, ey, x, y)
        # förbi mitten med en sned kurs: benen täcker området i stället för en linje
        return None if abs(angle_diff(home, self.own.state.ordered_course)) <= 60 else self._pick(home + 20)

    # håll undan
    def _close(self) -> list[tuple[float, float]]:
        """Fartygen vi håller undan från, ur plottet: (vikt, bäring), det närmaste tyngst."""
        near = []
        for tr in self.game.knowledge.tracks.values():
            if not tr.threat or tr.last_bearing is None:
                continue
            sol = tr.solution
            r = sol.range_nm if sol is not None and sol.quality >= Quality.OSAKER else None
            if r is None or r <= EVADE_NM:
                near.append((1.0 / max(r or EVADE_NM, 0.5), tr.last_bearing))
        return near

    def _away(self) -> str | None:
        nav, sys, near = self._nav(), self.own.sys, self._close()
        if nav.goal in ("wait", "circle") or sys.on_bottom or sys.settle:
            return None                     # i väntläget och på botten ligger vi kvar, också utan jakt: besättningens råd (nivå 2) lade
                                            # oss där och tar oss därifrån. Lättade vi med fart tog fören i botten (mätt, clyde i kris)
        if not near:
            return None
        sx = sum(w * math.sin(math.radians(b)) for w, b in near)
        sy = sum(w * math.cos(math.radians(b)) for w, b in near)
        away = (math.degrees(math.atan2(sx, sy)) + 180) % 360
        st, parts = self.own.state, []
        if abs(angle_diff(away, st.ordered_course)) > EVADE_OFF_DEG and (c := self._pick(away)):
            parts.append(c)
        if st.ordered_depth < EVADE_DEPTH_M / 2 and (deep := self.dive_depth(EVADE_DEPTH_M)) and deep > st.ordered_depth + 10:
            parts.append(f"djup {deep}")
        if (v := self._away_speed()) is not None:
            parts.append(f"fart {v}")
        return ", ".join(parts) or None

    def _away_speed(self) -> int | None:
        """Farten undan: kursen bort hjälper inte en båt som ligger nästan stilla. Tyst, alltså under kavitationsfarten där vi är.
        Den fart vi redan har duger om den är minst så hög och tyst; ett direktiv om farten sänker den i `_care_order`."""
        d, st, nav = self.directives, self.own.state, self._nav()
        if self._shaking_tail() or self._lies_still() or self._phoned("speed", max(d.task_t, d.care_t)) or nav.vak is not None or nav.ice_first():
            return None
        limit = self._quiet_limit()
        want = min(CARE_KN.get(d.care, EVADE_KN), limit, self._pass_cap() or limit)
        return want if want >= 1 and (st.ordered_speed <= want - 1 or st.ordered_speed > limit) else None      # 0: maskin har ingen kraft

    def _pass_cap(self) -> int | None:
        """I ett bevakat pass: högsta farten starpom själv väljer (`PassageStation.run_kn`)."""
        from .passage import PassageStation
        return self.game.station(PassageStation).run_kn()

    def _quiet_limit(self) -> int:
        """Högsta farten där propellern inte kaviterar, på det grundaste av djupet nu och det beordrade, och som maskin klarar."""
        st = self.own.state
        return min(math.floor(acoustics.cavitation_speed(min(st.depth, st.ordered_depth))) - CAVITATION_MARGIN_KN,
                   math.floor(self.own.max_speed()))

    # försiktigheten
    def _care_order(self) -> str | None:
        d, nav, own = self.directives, self._nav(), self.own
        st = own.state
        if d.care is None or self._shaking_tail() or self._phoned("speed", d.care_t) or d.task == "evade" and self._lies_still() or nav is None or nav.vak is not None or \
                own.sys.on_bottom or own.sys.settle or own.surfaced or (radio := self._radio()) is not None and radio.busy_up():
            return None
        # navigatören håller farten när han följer, anfaller eller ligger i väntläget: tyst sänker den bara
        if nav.goal in ("follow", "attack", "wait", "lead", "circle") and \
                not (d.care == "quiet" and nav.goal == "follow" and st.ordered_speed > QUIET_KN):
            return None
        want = CARE_KN[d.care]
        if d.task == "area" and d.care == "normal":
            want = AREA_KN
        if (cap := self._pass_cap()) is not None:
            want = min(want, cap)
        want = max(2, min(want, self._quiet_limit()))
        parts = []
        if d.care == "fast" and not self._phoned("depth", d.care_t) and st.ordered_depth < FAST_DEPTH_M - 20 and \
                (deep := self.dive_depth(FAST_DEPTH_M)) and deep >= st.ordered_depth + 20:
            parts.append(f"djup {deep}")
        if d.care == "quiet" and own.sys.propulsion == "turbine" and own.sys.battery > CREEP_BATTERY:
            parts.append("smygmotor")
        elif d.care != "quiet" and own.sys.propulsion != "turbine" and own.sys.reactor == "online":
            parts.append("turbin")
        # på väg ned tål propellern mer för varje meter: högre fart en gång, när vi är nere, inte ett steg i taget
        diving = st.ordered_speed >= 2 and want > st.ordered_speed and st.ordered_depth - st.depth > DIVING_M
        if abs(st.ordered_speed - want) >= 1 and not diving:
            parts.append(f"fart {want}")
        return ", ".join(parts) or None

    # --- när han ringer -----------------------------------------------------------
    def _ring_level(self, level: str, kind: str) -> str:
        """Kaptenens val av vad som ringer: en fråga blir en lapp, eller en lapp ett samtal."""
        ring = self.directives.ring
        if ring == "contacts" and level == "info" and kind == "civil":
            return "question"
        if ring == "danger" and level == "question" and kind not in ALWAYS_RINGS:
            return "info"
        return level

    def _steers_against(self, report, steering: bool) -> dict | None:
        """Styr rådet bort från uppgiften eller målet kaptenen valt?
        Rådens ordning: bara det som är viktigare än uppdraget går före. Navigatörens sökben är ett råd bland de andra: vägen till posten föreslår han på uppdragets nivå."""
        a = report.data.get("advice") or self.game.suggestion_advice
        if not steering or a is None or a["level"] < Level.MISSION:
            return None
        if a["level"] == Level.MISSION:     # uppdragets egna vägar, om inte kaptenen valt en annan plats än uppdragets
            own = not self._to_goal() or self.spool.back or self.spool.name == self.game.knowledge.task_place
            return None if own or a.get("needed") else {"why": "goal", "name": self.spool.name}
        if self._to_goal():
            return {"why": "goal", "name": self.spool.name}
        d = self.directives
        return {"why": "directive", "task": d.task, "designation": d.designation} if d.task in ("post", "follow", "evade") else None
