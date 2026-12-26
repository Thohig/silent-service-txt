"""Jaktens samlade råd (`sim/advice.py`, regel b): vakthavande väger ihop sonars och maskins bedömning till ett förslag
om djup, fart och motor.

Förut föreslog sonar ett djup ur vårt nuvarande ("djup 140", så att de tappar ekot) och maskin 21 s senare ett annat
("djup 220, turbin, fart 13"), och sonar räknade om från det nya. Nu säger sonar bara vad det hörde (`SonarRoom.evade_call`)
och vakthavande frågar båda: maskins djup när det går att springa (`EngineeringStation.sprint`), annars sonars
(`SonarRoom.evasive_target`), och farten för det djup som valts, och torpedrummets skenmål när det är dags (`decoy_due`).
Faller laddningarna när vi är framme på djupet byter vi, för de är inställda på vårt; på väg dit, och för fortsatta
pingar i samma jakt, ändras inget. Torpeden och torpedluckorna är sonars undanmanöver
(`incoming.py`), och ligger vi bombade på botten lättar maskin (`eng.suggest.lift`)."""
from __future__ import annotations

from .. import phrases
from .. import russian as R
from ..advice import EVASIONS, EVERYTHING, HOLD_S, SHALLOW, Concern, Level, MastRisk, differs
from ..fmt import fmt_course
from ..geo import angle_diff
from .base import Proposal

CALL_S = 60                 # så länge gäller det sonar hörde som skäl för ett råd
PING_COOLDOWN_S = 300
CHARGES_COOLDOWN_S = 60     # plask: nytt djup, som sonars råd förut
RUN_COOLDOWN_S = 600
SLOW_KN = 6                 # bombade i den farten eller lägre (språnget börjar över den): bort från platsen (`_bombed_slow`) …
JINK_DEG = 60               # laddningarna faller och djup och fart är redan rätt: en gir minst så stor (`_jink_course`) …
JINK_AGAIN_S = 240          # … och ingen ny på så länge
AWAY_DEG = 60               # så nära rakt bort från den som pingar räcker: ingen ny kurs (`_away_course`)
SLOW_COOLDOWN_S = 300       # … igen först så här långt efter
TORPEDO_SILENT_S = 60       # torpeden ohörd så länge, medan larmet gäller (döda sektorn): laddningar får ett råd om djupet


class EvasionMixin:
    # klassvärden för äldre sparfiler
    _call_seen: int = -10**9            # sonars senaste signal som vakthavande gett ett råd för
    _shake_depth: tuple[int, float | None] = (-10**9, None)     # det senaste rådets djup, och när det gavs

    _shake_order: str = ""              # det senaste rådets order
    _shake_ran: bool = True             # sade det senaste rådet något om farten?
    _shake_decoy: bool = False          # tog det senaste rådet med skenmålet?
    _shaken_t: int = -10**9             # senaste rådet undan (`attack_hold._may_hold`)
    _jinked_t: int = -10**9             # senaste giren undan laddningarna

    def _evasion_watch(self) -> None:
        k, now = self.game.knowledge, self.now
        t, cause = self._sonar().evade_call
        if self._attack_hold_watch():
            return              # skottet är nära: skjut först, vik undan sedan (`attack_hold.py`)
        fresh = t > self._call_seen and now - t <= CALL_S
        if k.doors_t >= now - 60 or k.torpedo_alarm(now) and not (
                fresh and now - k.torpedo_t > TORPEDO_SILENT_S):
            return              # torpeden är sonars sak; har den tystnat akterut gäller laddningarna och ekot nu
        # ett samlat råd i taget: det som står obesvarat upprepas inte för att skälet är ett annat
        last = max(self._suggested.get(key, -10**9) for key in ("shake", "shake_ping", "shake_charges", "shake_run", "shake_slow"))
        # rådet gavs innan de hade oss (helikoptern doppade, en boj pingade) och gällde bara djupet: farten har ingen spärr
        run_now = k.hunted(now) and not self._shake_ran and bool(k.hunts) and k.hunts[-1].t0 >= last > 0
        slow = not fresh and self._bombed_slow() and now - last >= CHARGES_COOLDOWN_S
        fired = self.fired_lately() and not fresh
        if not fresh and not fired and (not k.hunted(now) or now - last < RUN_COOLDOWN_S and not run_now and not slow):
            return
        plan = self._shake_plan(cause if fresh else None, fired=fired)
        if plan is None:
            return
        if fired:
            if self.suggest("shake", "off.suggest.shake", plan[1], order=plan[0], alarm=True, level=Level.ESCAPE, cooldown=CHARGES_COOLDOWN_S,
                            follows=("off.suggest.attack_hold", "nav.suggest.attack")):
                self._fired_told, self._shake_order, self._shake_depth = self._fired_t, plan[0], (now, plan[1]["depth"])
                self._shake_ran, self._shake_decoy = "speed" in plan[1], False
            return
        order, data = plan
        run_now, slow = run_now and "speed" in data, slow and "speed" in data
        if not fresh and now - last < RUN_COOLDOWN_S and not run_now and not slow:
            return
        if decoy := self._decoy():
            order, data = f"{order}, skenmål", {**data, "decoy": True}
        charges = fresh and cause == "charges"
        if not charges and not slow and order == self._shake_order and now - last < RUN_COOLDOWN_S:
            return              # samma råd, och kaptenen valde något annat: igen först när laddningarna faller, eller efter en stund
        if not charges and "course" in data and "kurs" in self._shake_order and now - last < RUN_COOLDOWN_S:
            return              # kursen bort är redan föreslagen, med skenmålet
        if self.suggest("shake_run" if run_now else "shake_slow" if slow else "shake_charges" if charges else "shake_ping" if fresh else "shake", "off.suggest.shake", data,
                        order=order, alarm=fresh or run_now or slow, level=Level.ESCAPE, follows="off.suggest.attack_hold",
                        cooldown=CHARGES_COOLDOWN_S if charges else SLOW_COOLDOWN_S if slow else PING_COOLDOWN_S if fresh else RUN_COOLDOWN_S):
            self._call_seen, self._shake_order = t, order
            self._shaken_t = now
            self._drop_hold()
            self._shake_depth = (now, data["depth"])
            self._shake_ran = "speed" in data
            self._shake_decoy = decoy
            if charges and "course" in data:
                self._jinked_t = now
            if decoy:
                self._torpedo_room().take_decoy()

    def _bombed_slow(self) -> bool:
        """Faller skarpa laddningar nära medan vi smyger eller ligger stilla? Då vet de var vi är, och tystnad hjälper inte. Eller ligger
        vi kvar i fart 0 efter maskins stopp (`BottomMixin.left_halted`)?"""
        return self.own.state.ordered_speed <= SLOW_KN and self.game.knowledge.charged_close(self.now, CALL_S) or self._nav().left_halted()

    def _torpedo_room(self):
        from .torpedo_room import TorpedoRoom
        return self.game.station(TorpedoRoom)

    def _decoy(self) -> bool:
        room = self._torpedo_room()
        return room.decoy_due() or room.decoy_offered()

    def shake_open(self) -> bool:
        """Är jaktens råd på väg till kaptenen eller obesvarat?"""
        g = self.game
        return any(r.type == "off.suggest.shake" for r in g.queue.queued()) or g.active_suggestion() is not None and \
            (g.suggestion_advice or {}).get("mark") == "off.suggest.shake"

    def put_back(self, advice: dict) -> None:
        super().put_back(advice)
        if advice["key"].startswith("shake") and self._shake_decoy:
            self._shake_decoy = False
            self._torpedo_room().decoy_back()

    def _shake_plan(self, cause: str | None, fired: bool = False) -> tuple[str, dict] | None:
        """(ordern, data) för det samlade rådet, eller None när vi redan gör det. cause: det sonar nyss hörde
        ("charges": laddningar i vattnet, "ping": de fick ekot), None medan jakten pågår. fired: vi sköt nyss, och de har hört det."""
        from .engineering import EngineeringStation
        k = self.game.knowledge
        eng = self.game.station(EngineeringStation)
        hunted = k.hunted(self.now) or fired
        depth = self._sonar().evasive_target() if cause is not None else None
        run = None
        t, last = self._shake_depth
        if depth is not None and last is not None and self.now - t <= HOLD_S and \
                differs("depth", last, self.own.state.ordered_depth):
            limit = self.dive_depth(round(last))
            if limit is not None and (limit > depth or not differs("depth", limit, last)):
                depth = limit           # vårt förra råd står obesvarat: samma djup (så djupt skrovet och bottnen låter
                #                         oss), inte ett nytt varje minut
        torpedo = k.torpedo_alarm(self.now)     # då är farten torpedens undanmanöver, och rådet bara djupet
        if cause == "charges" and depth is not None:
            run = eng.sprint(depth=depth)
        elif hunted and not (torpedo and depth is not None):
            run = eng.sprint()
            if run is not None:
                depth = None if run["depth_ok"] else run["depth"]
            elif depth is None and last is not None and self.now - t < HOLD_S and not (
                    self.own.surfaced and k.followed(self.now)) and \
                    differs("depth", last, self.own.state.ordered_depth):
                # rådet drogs tillbaka obesvarat (reaktorn snabbstoppade: ingen turbin): djupet gäller än
                depth = self.dive_depth(round(last))
        if torpedo:
            run = None
        held = False
        if not torpedo and run is not None and cause != "charges" and not self._bombed_slow() and self._slowed_down(run["speed"]):
            depth = depth if depth is not None else None if run["depth_ok"] else run["depth"]
            run, held = None, True  # kaptenen har saktat för att de hörde farten: djupet, inte fortare igen
        elif not torpedo and run is None and hunted and self._bombed_slow():
            run = eng.slip_away(depth if depth is not None else self.own.state.ordered_depth)
        course = self._away_course() if held and depth is None else self._jink_course() if cause == "charges" and depth is None and run is None else None
        if depth is None and run is None and course is None:
            return None
        parts = ([f"djup {depth:.0f}"] if depth is not None else []) + ([f"kurs {course:03d}"] if course is not None else [])
        data = {"depth": depth, "cause": cause, "pinged": k.hunt_t <= k.pinged_t or self.now - k.pinged_t <= 300, **({"fired": True} if fired else {})}
        if run is not None:
            parts += ["turbin", f"fart {run['speed']}"]
            data["speed"] = run["speed"]
        if course is not None:
            data["course"] = course
        return ", ".join(parts), data

    def _slowed_down(self, speed: int) -> bool:
        """Har kaptenen i ett pass saktat under det språnget vill ha, efter farten som starpom säger att de hörde?"""
        from .passage import PassageStation
        return self.own.state.ordered_speed < speed and self.game.station(PassageStation).was_loud()

    def _slow_holds(self, order: str) -> bool:
        """Skulle rådet få den som saktat i passet att gå fortare igen (`_slowed_down`)? Rådet räknades kanske ut innan han saktade och låg i
        kön. Inte när laddningarna nyss föll (då gäller farten bort från platsen) eller en torped går."""
        from ..orders import split_orders
        from .navigation.common import SetSpeed
        k, (t, cause) = self.game.knowledge, self._sonar().evade_call
        if k.torpedo_alarm(self.now) or cause == "charges" and self.now - t <= CALL_S or self._bombed_slow():
            return False
        orders = (self.game.registry.parse(p) for p in split_orders(order))
        return any(isinstance(o, SetSpeed) and not o.astern and o.speed > SLOW_KN and self._slowed_down(o.speed) for o in orders)

    def _away_course(self) -> int | None:
        """Kursen bort från den som pingar, i hela tiotal: det starpom säger, när vi redan är djupt nog och ska hålla farten nere. None när
        vi redan går ditåt, eller när kortet är för grunt för djupet åt det hållet."""
        nav, st, bearing = self._nav(), self.own.state, self._sonar().pinger_bearing()
        if bearing is None or st.ordered_course is None or nav.vak is not None:
            return None
        away = bearing + 180
        if abs(angle_diff(away, st.ordered_course)) <= AWAY_DEG:
            return None
        for off in (0, 30, -30, 60, -60):
            c = round((away + off) / 10) * 10 % 360
            ahead = nav.chart_ahead(c)
            if nav.course_safe(c) and (ahead is None or nav._over(ahead[0]) >= st.ordered_depth):
                return c
        return None

    def _jink_course(self) -> int | None:
        """Laddningarna faller där vi går, och vi är redan så djupt och går så fort som det går (grunt vatten): en gir ur mönstret, helst bort
        från den som pingar. Förut teg besättningen då, och båten höll samma kurs mönster efter mönster."""
        nav, st, sys = self._nav(), self.own.state, self.own.sys
        if not self.in_world or st.ordered_course is None or nav.vak is not None or sys.on_bottom or sys.settle or self.now - self._jinked_t < JINK_AGAIN_S:
            return None
        bearing = self._sonar().pinger_bearing()
        away = st.ordered_course if bearing is None else bearing + 180
        turns = sorted((d for d in range(-150, 151, 10) if abs(d) >= JINK_DEG), key=lambda d: (abs(angle_diff(st.ordered_course + d, away)), abs(d), d))
        for d in turns:
            c = round((st.ordered_course + d) / 10) * 10 % 360
            ahead = nav.chart_ahead(c)
            if nav.course_safe(c) and (ahead is None or nav._over(ahead[0]) >= st.ordered_depth):
                return c
        return None

    def down_depth(self, want: int) -> int | None:
        """Undan radarn eller flyget medan rådet undan jakten står obesvarat: samma djup som det, inte "djup 60"."""
        depth = super().down_depth(want)
        t, last = self._shake_depth
        if depth is None or last is None or self.now - t > HOLD_S or last <= max(depth, self.own.state.ordered_depth):
            return depth
        return max(depth, self.dive_depth(round(last)) or 0)

    def _idle_shake(self) -> list[Proposal]:
        if not self.game.knowledge.hunted(self.now) or self.game.knowledge.torpedo_alarm(self.now) or self.attack_first() is not None or \
                (plan := self._shake_plan(None)) is None:
            return []
        order, data = plan
        return [Proposal(2, "idle_shake", "off.suggest.shake", order, data, cooldown=600, level=Level.ESCAPE)]

    def mast_risks(self) -> list[MastRisk]:
        k = self.game.knowledge
        radar = max((t for strength, t in self._esm_last.values() if strength == "mycket stark"), default=None)
        seen = (("hunted", k.hunts[-1].last if k.hunts else None), ("radar", radar), ("air", self._air_close_t))
        return super().mast_risks() + [MastRisk(why, t) for why, t in seen if t is not None and t >= 0]

    # --- läget de andra råden får vänta på ------------------------------------------------
    def concerns(self) -> list[Concern]:
        from .officer import AIR_HOLD_S, ESM_STRONG_S
        from .radio.common import AIR_QUIET_S
        k, now, out = self.game.knowledge, self.now, super().concerns()
        if k.hunted(now) and not (self.own.surfaced and k.followed(now)):
            out.append(Concern(Level.ESCAPE, "hunted", k.hunts[-1].t0 if k.hunts else k.hunt_t, EVERYTHING,
                               last=k.hunt_t, answers=EVASIONS))
        if now - self._air_close_t <= AIR_HOLD_S:
            out.append(Concern(Level.ESCAPE, "air", self._air_since, SHALLOW if now - self._air_close_t <= ESM_STRONG_S
                               else (), last=self._air_close_t, eases=AIR_QUIET_S))
        if self._radar_sees_masts():
            out.append(Concern(Level.ESCAPE, "radar", self._radar_since,
                               () if self._nav().fix_first() else SHALLOW))
        if k.order_tasks_t > 0:
            out.append(Concern(Level.MISSION, "task", k.order_tasks_t))
        return out


def _shake(d: dict) -> str:
    parts = (["skenmål"] if d.get("decoy") else []) + ([f"djup {d['depth']:.0f}"] if d.get("depth") is not None else []) + \
        ([f"kurs {fmt_course(d['course'])}"] if d.get("course") is not None else []) + (["turbin", f"fart {d['speed']}"] if d.get("speed") else [])
    what = " och ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x)
    if d.get("cause") == "charges":
        aim = "så att de är inställda på fel djup" if d.get("depth") is not None or d.get("course") is None else "bort från platsen de siktar på"
        return f"Kapten, vakthavande. Laddningar i vattnet! Föreslår {what}, {aim}."
    if d.get("fired"):
        return f"Kapten, vakthavande. Torpederna är ute, och de hör varifrån skotten kom. Föreslår {what}, bort härifrån."
    has = "De har oss på aktiv sonar" if d.get("pinged", True) else "De har oss"
    both = "Sonar och maskin är överens: föreslår" if d.get("depth") is not None and d.get("speed") else "Föreslår"
    return f"Kapten, vakthavande. {has}. {both} {what}, så att de tappar oss."


def _shake_ru(d: dict) -> str:
    parts = ([f"глубину {R.count(d['depth'], R.METER)}"] if d.get("depth") is not None else []) + \
        ([f"курс {R.course(d['course'])}"] if d.get("course") is not None else []) + ([f"турбину и ход {R.count(d['speed'], R.KNOT)}"] if d.get("speed") else []) + \
        (["имитатор"] if d.get("decoy") else [])
    why = "Бомбы в воде!" if d.get("cause") == "charges" else "Торпеды вышли, залп слышали." if d.get("fired") else \
        "Нас держат гидролокатором." if d.get("pinged", True) else "Нас держат."
    return f"{R.CAPTAIN}, вахтенный офицер. {why} Предлагаю {', '.join(parts)}."


phrases.register({"off.suggest.shake": _shake})
phrases.register_ru({"off.suggest.shake": _shake_ru})
