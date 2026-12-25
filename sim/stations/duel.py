"""Vakthavande i Duellen och övningsduellen (9.6): vägen till rutan, sökningen i den, och tillbaka till en ubåt vi tappat.

En atomubåt i låg fart hörs bara på någon sjömil. Framme föreslår vakthavande därför sökben runt platsen i ordern, på smygmotorn
och under skiktet, där sonar hör längst. Har sonar tappat ubåten nyss går vi dit den bör vara: plottets lösning framräknad, annars
sista bäringen. På vägen dit gäller ordern före fartygen vi möter. Radion föreslår rapporten (`radio/sending.py`)."""
from __future__ import annotations

import math

from ..acoustics import cavitation_speed
from ..advice import HOLD_S, Level
from .. import phrases
from .. import russian as R
from ..duellen import DUELS, EXERCISE, TAIL
from ..events import TasksOrdered
from ..fmt import fmt_course, nm
from ..geo import angle_diff, bearing_to, distance
from ..reports import Quality
from .tail import _submarine

SEARCH_NM = 3.0                 # så nära platsen börjar vi söka
RING_NM = {False: 2.5, True: 1.5}   # sökbenens punkter så långt från platsen (övningsduellen: båda ska till mötesplatsen)
POINTS = 5                      # platsen själv, och fyra runt den
AT_NM = 0.7                     # så nära en punkt är benet gått
SEARCH_KN = 4
SEARCH_DEPTH = 120              # under skiktet
SHALLOW_M = 80                  # grundare än så: ned igen
TRANSIT_NM = 6.0                # längre bort än så: turbin och marschfart
TRANSIT_KN = 8
OFF_DEG = 25.0
WATCH = "bevakning"             # posten (`uppdrag.POST`): tiden i ordern gäller den också
ANSWER_S = 10 * 60               # så länge väntar vi på stabens svar på rapporten
CHASE_S = 25 * 60               # en ubåt tappad så nyss söker vi upp
CHASE_EVERY_S, SEARCH_EVERY_S, GO_EVERY_S = 5 * 60, 8 * 60, 10 * 60

PLAN = ("off.suggest.duel", "nav.suggest.task")       # `follows`: vägen till rutan, sökbenen där och efterföljandet är en plan

PHRASES = {
    "off.suggest.duel_go": lambda d: f"Kapten, vakthavande. {'Mötesplatsen' if d['exercise'] else 'Rutan'} i ordern ligger "
    f"{nm(d['range'])} sjömil bort i {fmt_course(d['course'])}. Föreslår att vi går dit och låter resten vara"
    + (f", {d['speed']} knop på turbinen." if d.get("speed") else "."),
    "off.suggest.duel_search": lambda d: "Kapten, vakthavande. "
    + ("Vi är vid mötesplatsen. " if d["exercise"] else "Vi är i rutan där ubåten patrullerar. ") * d["first"]
    + f"Föreslår nästa sökben: kurs {fmt_course(d['course'])}"
    + (f", smygmotor, fart {d['speed']}" if d.get("speed") else "") + (f", djup {d['depth']}" if d.get("depth") else "")
    + (". I låg fart under skiktet hör sonar längst." if d.get("speed") or d.get("depth") else "."),
    "off.suggest.duel_chase": lambda d: f"Kapten, vakthavande. Vi har tappat {d['designation']}, som kan vara "
    + ("båten vi övar mot" if d["exercise"] else "ubåten vi söker") + ". "
    + ("Enligt plottet bör den ligga" if d["solution"] else "Sista bäringen var")
    + f" {'i ' if d['solution'] else ''}{fmt_course(d['course'])}. Föreslår att vi går dit.",
    "off.task_time_out": lambda d: "Kapten, vakthavande. Tiden i ordern är ute. "
    + {EXERCISE: "Övningen är slut.", TAIL: "Vi söker inte efter skuggaren längre.",
       WATCH: "Vi hann inte bevaka posten i en timme, och staben räknar inte med oss där längre."}.get(d["task"], "Vi avbryter sökandet efter ubåten.")
    + " Vi patrullerar tills staben hör av sig vid nästa sambandstillfälle.",
}
phrases.register(PHRASES)

_OFF = f"{R.CAPTAIN}, вахтенный офицер."
RU_PHRASES = {
    "off.suggest.duel_go": lambda d: f"{_OFF} До района по приказу {R.dec(d['range'], R.MILE)}. Предлагаю идти туда, "
    f"курс {R.course(d['course'])}.",
    "off.suggest.duel_search": lambda d: f"{_OFF} Предлагаю следующий галс поиска, курс {R.course(d['course'])}.",
    "off.suggest.duel_chase": lambda d: f"{_OFF} Потеряли {R.contact(d['designation'])}. Предлагаю идти к ней, "
    f"курс {R.course(d['course'])}.",
    "off.task_time_out": lambda d: f"{_OFF} Срок по приказу истёк. " + ("Учение окончено. " if d["task"] == EXERCISE else "")
    + "Продолжаем патрулирование до следующего сеанса связи.",
}
phrases.register_ru(RU_PHRASES)


class DuelMixin:
    """Del av `OfficerStation`."""
    def _task_time_watch(self) -> None:
        """Tiden i ordern är ute (också för en post vi är på väg till): staben har avslutat uppgiften, och dess telegram hör vi först
        vid ett sambandstillfälle."""
        k = self.game.knowledge
        kind = next(iter(k.order_tasks & (DUELS | {TAIL, WATCH})), None)
        if kind is not None and k.order_until is not None and self.now >= k.order_until:
            self.say("off.task_time_out", {"task": kind})
            self.game.bus.publish(TasksOrdered(self.now, ("patrull",), "vakthavande"))

    # i klassen: ett hav sparat före 9.6 har dem inte
    _duel_order_t = -1              # ordern sökbenen gäller
    _duel_leg = 0
    _duel_from = 0.0                # vårt håll in: första benets punkt ligger på andra sidan platsen

    def _duel_watch(self) -> None:
        from .navigation import NavigationStation
        from .radio import RadioStation
        k, now, s = self.game.knowledge, self.now, self.own.state
        if not k.order_tasks & DUELS or (wp := k.waypoints.get(k.task_place)) is None or k.hunted(now) or k.torpedo_alarm(now):
            return
        nav, radio = self.game.station(NavigationStation), self.game.station(RadioStation)
        sent = radio.quarry_sent()          # sade staben att det inte var den söker vi vidare, utan den
        if radio._quarry() is not None or sent and now - max(r.t for r in radio.sent) < ANSWER_S:
            return                          # rapporten är nästa steg, eller stabens svar
        if radio.busy_up() or self._sonar().mast_errand():
            return                          # sambandstiden, eller stabens svar: eller fixen vi just gick upp för: sökbenet väntar
        if any(f.axis == "course" and f.mark.startswith(("plot.suggest", "sonar.")) and now - f.t < HOLD_S for f in self.game.followed):
            return                          # plottets ben ger lösningen: först det, sedan nästa sökben
        exercise = EXERCISE in k.order_tasks
        if self._duel_order_t != k.order_tasks_t:
            self._duel_order_t, self._duel_leg, self._duel_from = k.order_tasks_t, 0, bearing_to(wp.x, wp.y, *self.game.own_position_estimate())
        subs = [t for t in k.tracks.values() if _submarine(t.classification) and (exercise or not t.friendly) and not t.sunk
                and t.designation not in sent and t.observations and now - t.observations[-1].t <= CHASE_S]
        if any(t.held for t in subs):
            return                          # plottet och sonar har sitt
        ex, ey = self.game.own_position_estimate()
        if subs:
            tr = max(subs, key=lambda t: t.observations[-1].t)
            sol, solved = tr.solution, tr.solution is not None and tr.solution.quality >= Quality.OSAKER
            course = tr.last_bearing
            if solved:
                dt = (now - sol.t) / 3600.0
                course = bearing_to(ex, ey, sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt)
            c = round(course) % 360
            if abs(angle_diff(c, s.ordered_course)) <= OFF_DEG:
                self._heeded("duel_chase")
            elif nav.course_safe(c):
                self._suggest_task("duel_chase", "off.suggest.duel_chase", {"designation": tr.designation, "course": c, "solution": solved,
                                                                       "exercise": exercise}, order=f"kurs {c:03d}", cooldown=CHASE_EVERY_S,
                                   level=Level.MISSION, follows=PLAN)
            return
        if self.in_world and any(f.mark.startswith("off.suggest.duel_chase") and now - f.t < HOLD_S for f in self.game.followed):
            return                          # kaptenen gick nyss mot den vi tappade: inte nästa sökben två minuter senare
        r = distance(ex, ey, wp.x, wp.y)
        if r > SEARCH_NM:
            self._duel_go(k.task_place, r, bearing_to(ex, ey, wp.x, wp.y), exercise)
            return
        px, py = self._duel_point(wp, exercise)
        if distance(ex, ey, px, py) < AT_NM:
            self._duel_leg += 1
            px, py = self._duel_point(wp, exercise)
        c = round(bearing_to(ex, ey, px, py)) % 360
        fast = s.ordered_speed > SEARCH_KN + 1 or s.ordered_speed < SEARCH_KN - 1 or self.own.sys.propulsion == "turbine"
        depth = self.dive_depth(SEARCH_DEPTH) if s.ordered_depth < SHALLOW_M else None
        if abs(angle_diff(c, s.ordered_course)) <= OFF_DEG and not fast and depth is None:
            self._heeded("duel_search")
            return
        if not nav.course_safe(c):
            return
        parts = [f"kurs {c:03d}", *(["smygmotor", f"fart {SEARCH_KN}"] if fast else []), *([f"djup {depth}"] if depth else [])]
        self._suggest_task("duel_search", "off.suggest.duel_search",
                     {"course": c, "speed": SEARCH_KN if fast else None, "depth": depth, "exercise": exercise, "first": self._duel_leg == 0},
                     order=", ".join(parts), cooldown=SEARCH_EVERY_S, level=Level.MISSION, follows=PLAN)

    def _duel_go(self, name: str, r: float, course: float, exercise: bool) -> None:
        """Navigatören föreslår vägen när ordern kommer, men tiger så länge plottet har ett hot, och i det här havet har det nästan
        jämt ett: utan det här kom ja-boten aldrig fram."""
        s = self.own.state
        kn = TRANSIT_KN
        if self.in_world:           # åtta knop på femtio meter kaviterar: maskin bad om sex, och rådet kom igen fyra gånger på en halvtimme
            kn = max(SEARCH_KN, min(kn, int(cavitation_speed(min(s.depth, s.ordered_depth)))))
        crept = self.in_world and any(f.mark == "eng.suggest.creep" and self.now - f.t < HOLD_S for f in self.game.followed)
        fast = r > TRANSIT_NM and s.ordered_speed < kn - 1 and not crept        # maskin bad nyss om smygmotorn: kursen, inte turbinen
        if abs(angle_diff(course, s.ordered_course)) <= OFF_DEG and not fast:
            self._heeded("duel_go")
            return
        if self.now - self.game.knowledge.order_tasks_t < GO_EVERY_S:
            return
        self._suggest_task("duel_go", "off.suggest.duel_go",
                     {"range": r, "course": course, "speed": kn if fast else None, "exercise": exercise},
                     order=f"kurs mot {name}" + (f", turbin, fart {kn}" if fast else ""), cooldown=GO_EVERY_S,
                     level=Level.MISSION, follows=PLAN)

    def _duel_point(self, wp, exercise: bool) -> tuple[float, float]:
        i = self._duel_leg % POINTS
        if i == 0:
            return wp.x, wp.y
        a = math.radians(self._duel_from + 180.0 + (i - 1) * 90.0)
        return wp.x + RING_NM[exercise] * math.sin(a), wp.y + RING_NM[exercise] * math.cos(a)
