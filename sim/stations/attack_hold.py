"""Anfallet före undanmanövern (AN1): har kaptenen order att anfalla och är skottet nära stöder råden anfallet, också när eskorten pingar.

Förut avbröt den första snabba pingtakten anfallet: "djup 220, turbin, fart 13", med de stora fartygen 3–5 sjömil bort. Därifrån går det inte
att skjuta (`MAX_LAUNCH_DEPTH`, `MAX_LAUNCH_SPEED`), och konvojen gick förbi. Nu säger vakthavande i stället vad skottet behöver: ett djup där tuberna går att
skjuta, tyst fart, kursen mot mötet, och en egen ping för avståndet när de redan har oss på sin. "Skjut först, vik undan sedan": skottet självt
är kaptenens (aldrig ett ja-råd), och när torpederna är ute kommer undanmanövern (`evasion.py`).

Bevara båten går först (`_attack_threatened`): laddningar, en torped, öppnade luckor eller en jagare nära på väg mot oss ger undanmanövern som förut, och
så gör en jakt som pågått längre än `HOLD_MAX_S` utan skott. Allt ur kunskapen: plottets lösning, annars stabens konvoj i ordern. Bara i världens hav."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .. import phrases
from .. import russian as R
from ..advice import MASTS_M, Level
from ..events import ReportDelivered
from ..fmt import fmt_course, nm
from ..geo import angle_diff, distance
from ..knowledge import hunter_class
from ..moteskurs import passing_on, rendezvous
from ..orders import DeclineSuggestion, Order, split_orders
from ..reports import Quality

SHOT_NEAR_NM = 6.0          # de stora fartygen så nära …
SHOT_PASS_NM = 3.5          # … och närmare än så när de går förbi: då är skottet nära
SHOT_MIN = 30.0             # … inom så många minuter
PLACE_NEAR_NM = 8.0         # utan plottets lösning: stabens konvoj så nära, och vi hör den …
PLACE_SIGMA_NM = 5.0        # … osäkrare än så räknas den inte
PLACE_DEG = 30.0            # fartygen vi hör så nära bäringen till den, och vad dess osäkerhet gör, är konvojens
SOLUTION_S = 180            # plottets lösning gäller så länge
HOLD_MAX_S = 900            # så länge efter att jakten börjat håller vi anfallet
ESCORT_NEAR_NM = 0.8        # ett örlogsfartyg så nära enligt plottet, ett eko eller pingens styrka (`PING_RANGE_DB`): undan
CLOSE_S = 60                # … ekot eller pingen så nyss
DANGER_S = 300              # laddningar, luckor, en torped eller eld mot oss så nyss: undan
SHAKEN_S = 120              # så nyss rådde vi till undanmanöver: vänd inte på det för att plottet fått ett bättre mål
CREEP_KN, CLOSE_KN = 5, 8   # smygmotorn, och turbinen när vi annars inte kommer nära nog (kaviterar inte på skjutdjupet)
TURN_DEG = 25.0             # en mindre gir är ingen idé
FIRED_S = 600               # så nyss sköt vi: nu gäller undanmanövern
FIRED_WAIT_S = 60           # inte jagade: så länge efter det senaste skottet kommer rådet att vika undan (den andra salvan hinner ut)
AGAIN_S = 240
PING_AGAIN_S = 60           # en ny ping för avståndet: plottet behöver två eller tre …
PINGS = 3                   # … och fler blir det inte i samma jakt
PING_NM = 5.0
HOLD_NO_S = 180             # så länge efter "vi ligger kvar" är ett nej ett nej till det
LOOK_EVERY_S = 10
LOST_S = 90                 # så länge håller vi anfallet fast målet är borta ur plottet

HOLDS = ("off.suggest.attack_hold", "off.attack.hold", "off.suggest.attack_ping")


@dataclass(frozen=True)
class Shot:
    """Målet vi har nära: var det är och hur det går, enligt plottet eller staben."""
    designation: str | None         # None: bara stabens konvoj
    range_nm: float
    dx: float
    dy: float
    motion: tuple[float, float]     # (kurs, fart)
    quality: Quality | None         # plottets lösning; None: bäringen är sonars och avståndet stabens
    sigma: float = 0.0              # stabens osäkerhet


class AttackHoldMixin:
    """Del av `OfficerStation`."""
    _fired_t: int = -10**9              # senaste skottet (klassvärden för äldre sparfiler)
    _shot_t: int = -10**9               # senast skottet var nära (`attack_first`)
    _fired_told: int = -10**9           # skottet vi sagt undan för
    _hold_said: int = -10**9            # jakten (dess början) som vi sagt att vi håller anfallet i …
    _hold_pings: int = 0                # … och våra pingar i den
    _hold_no: int = -10**9              # jakten (dess början) där kaptenen sagt nej till att hålla anfallet
    _hold_heard: int = -10**9           # när kaptenen hörde att vi ligger kvar, om inget råd kommit sedan dess
    _held_t: int = -10**9               # senast anfallet hölls medan de hade oss

    # --- läget ur kunskapen ----------------------------------------------------------------------
    def _wants_attack(self) -> bool:
        """Staben har beordrat anfallet, eller det är krig och kaptenen har själv valt ett mål (`anfall S-x`; i fred lägger han sig i läge för att
        öva, och då stöder ingen ett skott). Har starpom befälet är ingen i centralen som får skjuta: då är det undan som gäller."""
        from .starpom import FirstOfficer
        if not self.in_world or self.own.surfaced or self.game.recalled() or self.game.station(FirstOfficer).in_command:
            return False
        nav = self._nav()
        k = self.game.knowledge
        return "anfall" in k.order_tasks or k.at_war()[0] and nav._attack_own and nav.attack_pending()

    def _armed(self) -> bool:
        from .torpedo_room.drill import DRILL
        broken = self.own.sys.health["tubes"] < 0.5         # torpedrummet vägrar tub 1–4 då (`_refusal`)
        return any(t.load and not t.loading and t.load not in ("T-5", DRILL) and not (broken and t.n <= 4) for t in self._torpedo_room().tubes)

    def shot_near(self) -> Shot | None:
        """Skottet är nära: ett stort fartyg som plottet har inom räckhåll, eller som vi hör där staben säger att konvojen är."""
        if not self._wants_attack() or not self._armed():
            return None
        shots = [s for s in self._shots() if self._comes_near(s)]
        return min(shots, key=lambda s: (s.quality is None, s.range_nm), default=None)

    def _shots(self) -> list[Shot]:
        from .officer import is_big_ship
        k, now = self.game.knowledge, self.now
        ex, ey = self.game.own_position_estimate()
        # en eskort som ännu bara är "ytfartyg" får aldrig bli målet: skottet kräver ett stort fartyg, de andra säger bara att vi hör konvojen
        ships = [t for t in k.tracks.values() if t.threat and not hunter_class(t.classification) and
                 (is_big_ship(t) or t.last_ping_t() is None and ("ytfartyg" in t.classification or "okänd" in t.classification))]
        out = []
        for t in ships:
            if is_big_ship(t) and (s := t.solution) is not None and s.quality >= Quality.OSAKER and now - s.t <= SOLUTION_S:
                h = (now - s.t) / 3600.0
                dx, dy = s.x + s.state[2] * h - ex, s.y + s.state[3] * h - ey
                out.append(Shot(t.designation, math.hypot(dx, dy), dx, dy, (s.course, s.speed), s.quality))
        wp = k.waypoints.get(k.task_place) if "anfall" in k.order_tasks else None
        if min(self._echoes(big=True), default=0.0) > SHOT_NEAR_NM:
            wp = None                   # vår egen ping sade att de är längre bort än staben tror
        if wp is not None and wp.motion is not None and wp.sigma(now) <= PLACE_SIGMA_NM:
            x, y = wp.at(now)
            d, sigma, b = distance(ex, ey, x, y), wp.sigma(now), math.degrees(math.atan2(x - ex, y - ey))
            wide = 180.0 if d <= sigma else PLACE_DEG + math.degrees(math.asin(sigma / d))
            heard = [t for t in ships if t.last_bearing is not None and abs(angle_diff(t.last_bearing, b)) <= wide]
            if heard and d <= PLACE_NEAR_NM:
                best = min(heard, key=lambda t: (not is_big_ship(t), abs(angle_diff(t.last_bearing, b))))
                a = math.radians(best.last_bearing)
                out.append(Shot(best.designation, d, d * math.sin(a), d * math.cos(a), wp.motion, None, sigma))
            elif d <= PLACE_NEAR_NM / 2 and k.hunted(now):
                out.append(Shot(None, d, x - ex, y - ey, wp.motion, None, sigma))      # eskorten har oss, och de den vaktar är intill
        return out

    def _pass(self, s: Shot, course: float, speed: float) -> tuple[float, float]:
        """(närmaste avståndet, minuterna dit) på den kursen."""
        near, hours = passing_on(s.dx, s.dy, s.motion, course, speed)
        return near, hours * 60

    def _comes_near(self, s: Shot) -> bool:
        if s.quality is None:
            return True                 # vi hör dem åt det hållet, och staben har dem nära: vägen förbi vet ingen än
        ways = ((self._ordered_course(), self.own.state.speed), (rendezvous(s.dx, s.dy, s.motion, CLOSE_KN).course, CLOSE_KN))
        return s.range_nm <= SHOT_NEAR_NM and any(self._in_reach_min(s, *way) <= SHOT_MIN for way in ways)

    def _in_reach_min(self, s: Shot, course: float, speed: float) -> float:
        """Minuterna tills målet är inom `SHOT_PASS_NM` på den kursen: 0 om det är det nu, oändligt om det inte kommer så nära."""
        if s.range_nm <= SHOT_PASS_NM:
            return 0.0
        near, minutes = self._pass(s, course, speed)
        if near > SHOT_PASS_NM or minutes <= 0:
            return math.inf
        return minutes * (1 - math.sqrt((SHOT_PASS_NM ** 2 - near ** 2) / (s.range_nm ** 2 - near ** 2)))

    def _ordered_course(self) -> float:
        st = self.own.state
        return st.ordered_course if st.ordered_course is not None else st.course

    def _attack_threatened(self) -> bool:
        """Är båten i verklig fara nu? Då gäller undanmanövern, vad skottet än är värt."""
        from .officer import is_big_ship
        k, now, sonar = self.game.knowledge, self.now, self._sonar()
        t, cause = sonar.evade_call
        if k.torpedo_alarm(now) or cause == "charges" and now - t <= DANGER_S or self.own.sys.flooding > 0 or \
                now - max(k.charged_t(), k.torpedo_t, k.doors_t, k.shelled_t) <= DANGER_S:
            return True
        if sonar.ping_within(ESCORT_NEAR_NM, CLOSE_S):
            return True                 # rakt över oss: plottets lösning börjar ofta om just när jagaren girar in
        for tr in k.tracks.values():
            if not tr.threat or is_big_ship(tr):
                continue
            if any(o.range_nm is not None and o.range_nm <= ESCORT_NEAR_NM and now - o.t <= CLOSE_S for o in tr.observations[-20:]):
                return True             # vårt eget eko
            if (found := self._usable(tr)) is not None:
                sol, _ = found
                x, y, r = self._placed(sol)
                ex, ey = self.game.own_position_estimate()
                if r <= ESCORT_NEAR_NM and sol.state[2] * (ex - x) + sol.state[3] * (ey - y) >= 0:
                    return True
        return False

    def attack_first(self) -> Shot | None:
        """Går anfallet före undanmanövern nu? Målet i så fall."""
        shot = self.shot_near() if self._may_hold() else None
        if shot is not None:
            self._shot_t = self.now
        return shot

    def _may_hold(self) -> bool:
        """Får anfallet hållas? Inte i fara, inte när vi skjutit, inte hur länge som helst, och inte upp igen när vi redan är på väg undan."""
        from .torpedo_room.common import MAX_LAUNCH_DEPTH
        k, now = self.game.knowledge, self.now
        if now - self._fired_t <= FIRED_S or self._attack_threatened():
            return False
        if k.hunted(now) and (self._hold_no == self._hunt_began() or now - self._shaken_t <= SHAKEN_S):
            return False
        return not k.hunted(now) or now - self._hunt_began() <= HOLD_MAX_S and self.own.state.ordered_depth <= MAX_LAUNCH_DEPTH + 20

    # --- råden ---------------------------------------------------------------------------------------
    def _attack_hold_watch(self) -> bool:
        """Sant när anfallet går före: jaktens råd väntar."""
        from .torpedo_room.drill import DRILL
        launched = max((r.launch_t for r in self._torpedo_room().in_water if r.type != DRILL), default=-10**9)     # övningstorpeden röjer oss för ingen fiende
        if launched > self._fired_t:
            self._fired_t = launched
            self._drop_hold()
        k = self.game.knowledge
        hunted = k.hunted(self.now)
        if not hunted and self.now % LOOK_EVERY_S:
            return False
        if (shot := self.attack_first()) is None:
            # plottet började om, eller sonar tappade dem en stund: inte undan och tillbaka för det
            held = hunted and self.now - self._shot_t <= LOST_S and self._may_hold()
            self._held_t = self.now if held else -10**9        # släppt: undanrådets djup är fritt i samma stund
            return held
        self._held_t = self.now if hunted else -10**9
        parts, data = self._shot_needs(shot, hunted)
        if parts:
            if hunted or self._too_deep_to_shoot():
                self.suggest("attack_hold", "off.suggest.attack_hold", data, order=", ".join(parts), cooldown=AGAIN_S,
                             alarm=hunted, level=Level.ESCAPE if hunted else Level.MISSION, quality=shot.quality)
        elif hunted:
            if self._hold_said != self._hunt_began():
                self._hold_said = self._hunt_began()
                self._hold_pings = 0
                self.say("off.attack.hold", data, quality=shot.quality, alarm=True)
            elif self._hold_pings < PINGS and self._ping_helps(shot):
                self._hold_pings += self.suggest("attack_ping", "off.suggest.attack_ping", data, order="aktiv sonar", cooldown=PING_AGAIN_S,
                             alarm=True, level=Level.ESCAPE)
        return hunted

    def _hunt_began(self) -> int:
        """När den pågående jakten började, efter det första tecknet (utan antecknad jakt: det senaste)."""
        k = self.game.knowledge
        return k.hunts[-1].t0 if k.hunts else k.hunt_t

    def _drop_hold(self) -> None:
        """Skottet har gått, eller faran är här: det som ligger i kön om att hålla anfallet gäller inte längre."""
        self.game.queue.drop(lambda r: r.type in HOLDS)

    def intercept(self, order: Order) -> bool:
        """Nej till att hålla anfallet: undan, så länge den här jakten pågår. Också när vakthavande nyss sagt att vi ligger kvar, och inget annat
        råd kommit eller fått svar sedan dess (`_note_hold`). Nej till vår egen ping: ingen fler fråga om den i jakten. Ordern går vidare som vanligt."""
        k, a = self.game.knowledge, self.game.suggestion_advice
        if isinstance(order, DeclineSuggestion) and self.game.active_question() is None and k.hunted(self.now):
            mark = a["mark"].split(":")[0] if a is not None and self.game.active_suggestion() is not None else None    # utan kontakten: `advice.mark`
            told = self.game.active_suggestion() is None and self.now - self._hold_heard <= HOLD_NO_S and self.now - self._held_t <= 1
            self._hold_heard = -10**9
            if mark == "off.suggest.attack_hold" or told:
                self._hold_no = self._hunt_began()
            elif mark == "off.suggest.attack_ping":
                self._hold_pings = PINGS
        return super().intercept(order)

    def _note_hold(self, e: ReportDelivered) -> None:
        """Hör kaptenen att vi ligger kvar för skottet? Ett råd som kommer efter det är det som ett nej gäller."""
        if e.report.type == "off.attack.hold":
            self._hold_heard = self.now
        elif e.report.kind == "suggest":
            self._hold_heard = -10**9

    def _below_the_shot(self, order: str) -> bool:
        """Medan anfallet hålls: tar rådet oss djupare än tuberna klarar? Sonar ville under skiktet, och vakthavande upp igen tio sekunder senare."""
        from .navigation.common import SetDepth
        from .torpedo_room.common import MAX_LAUNCH_DEPTH
        if not 0 <= self.now - self._held_t <= 1 or self._attack_threatened():
            return False                # torpeden eller luckorna hörs innan vakthavande hunnit släppa hållet: rådet undan ges bara en gång
        return any(isinstance(o, SetDepth) and o.depth > MAX_LAUNCH_DEPTH for o in map(self.game.registry.parse, split_orders(order)))

    def _too_deep_to_shoot(self) -> bool:
        from .torpedo_room.common import MAX_LAUNCH_DEPTH
        return self.own.state.ordered_depth > MAX_LAUNCH_DEPTH

    def _shot_needs(self, s: Shot, hunted: bool) -> tuple[list[str], dict]:
        """Orderna som fattas för skottet (djupet, farten, kursen), och vad rådet säger."""
        from .navigation.common import ATTACK_DEPTH_MARGIN_M
        from .torpedo_room.common import MAX_LAUNCH_DEPTH
        st, nav = self.own.state, self._nav()
        d = {"designation": s.designation, "range": s.range_nm, "within": math.ceil(s.range_nm + s.sigma), "sol": None if s.quality is None else int(s.quality), "hunted": hunted}
        parts = []
        good = self.dive_depth(MAX_LAUNCH_DEPTH - ATTACK_DEPTH_MARGIN_M)
        if st.ordered_depth > MAX_LAUNCH_DEPTH or hunted and st.ordered_depth <= MASTS_M and good is not None and good > MASTS_M:
            d["depth"] = good if st.ordered_depth <= MASTS_M else MAX_LAUNCH_DEPTH - ATTACK_DEPTH_MARGIN_M      # inte upp mot masterna medan de letar
            parts.append(f"djup {d['depth']}")
        course = self._ordered_course()
        speed = min(st.ordered_speed, CLOSE_KN)
        if s.quality is not None and nav.steer is None and s.range_nm > 2.0 and self._pass(s, course, max(speed, 3.0))[0] > SHOT_PASS_NM - 1.0:
            # vi kommer inte nära nog som vi går: tyst om det räcker, annars på turbinen
            for kn in (CREEP_KN, CLOSE_KN):
                way = rendezvous(s.dx, s.dy, s.motion, kn)
                if self._pass(s, way.course, kn)[0] <= SHOT_PASS_NM - 1.5:
                    break
            if kn > speed + 1 and (kn <= CREEP_KN or self.own.power):
                d["turbine"] = kn > CREEP_KN and self.own.sys.propulsion != "turbine"
                parts += (["turbin"] if d["turbine"] else []) + [f"fart {kn}"]
                d["speed"] = speed = kn
            if abs(angle_diff(way.course, course)) > TURN_DEG and nav.course_safe(way.course):
                parts.append(f"kurs {way.course:03d}")
                d["course"] = way.course
        if st.ordered_speed > CLOSE_KN and "speed" not in d:
            parts.append(f"fart {CREEP_KN}")
            d["speed"] = CREEP_KN
        return parts, d

    def _ping_helps(self, s: Shot) -> bool:
        """De har oss redan på sin sonar: en egen ping röjer inget nytt, och den ger avståndet som skottet väntar på."""
        k, echoes = self.game.knowledge, self._echoes()
        if echoes and min(echoes) > PING_NM:
            return False                # ekona vi redan fått säger att de är längre bort än så
        return (s.quality is None or s.quality < Quality.GOD) and s.range_nm - s.sigma <= PING_NM and self.now - k.pinged_t <= 120 \
            and self.own.sys.health["sonar"] >= 0.3

    def _echoes(self, big: bool = False) -> list[float]:
        """Avstånden vår egen ping nyss gav till dem som inte är eskorter; ett stort fartyg räknas också när sonar tappat det sedan dess."""
        from .officer import is_big_ship
        tracks = [t for t in self.game.knowledge.tracks.values() if not hunter_class(t.classification) and
                  (is_big_ship(t) and not t.sunk and not t.friendly or not big and t.threat)]
        return [o.range_nm for t in tracks for o in t.observations[-20:] if o.range_nm is not None and self.now - o.t <= SOLUTION_S]

    def fired_lately(self) -> bool:
        """Sköt vi nyss, och har ingen sagt att vi ska vika undan för det?"""
        return self.in_world and FIRED_WAIT_S <= self.now - self._fired_t <= FIRED_S and self._fired_told != self._fired_t


# --- orden --------------------------------------------------------------------------------------------
def _target(d: dict) -> str:
    if d.get("sol") is None:
        near = f"konvojen ska vara inom {d['within']} sjömil enligt staben"
        return f"vi hör {d['designation']}, och {near}" if d.get("designation") else near
    return f"{d['designation']} är {nm(d['range'])} sjömil bort ({Quality(d['sol']).label} lösning)"


def _needs(d: dict) -> str:
    parts = ([f"djup {d['depth']}"] if d.get("depth") else []) + (["turbin"] if d.get("turbine") else []) + ([f"fart {d['speed']}"] if d.get("speed") else []) + \
        ([f"kurs {fmt_course(d['course'])}"] if d.get("course") is not None else [])
    return " och ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x)


def _target_ru(d: dict) -> str:
    if d.get("sol") is None:
        return f"По данным штаба, конвой не дальше {R.count(d['within'], R.MILE, 'gen')}"
    return f"До {R.contact(d['designation'], True)} {R.dec(d['range'], R.MILE)}, решение {R.QUALITY_RU[d['sol']]}"


def _needs_ru(d: dict) -> str:
    return ", ".join(([f"глубину {R.count(d['depth'], R.METER)}"] if d.get("depth") else []) +
                     ([f"{'турбину и ' if d.get('turbine') else ''}ход {R.count(d['speed'], R.KNOT)}"] if d.get("speed") else []) +
                     ([f"курс {R.course(d['course'])}"] if d.get("course") is not None else []))


phrases.register({
    "off.suggest.attack_hold": lambda d: "Kapten, vakthavande. " + (
        f"De har troligen oss, men {_target(d)}. Viker vi undan nu förlorar vi skottet. Föreslår {_needs(d)}. Skjut först, vik undan sedan."
        if d.get("hunted") else f"{_target(d)[0].upper()}{_target(d)[1:]}, och härifrån kan vi inte skjuta. Föreslår {_needs(d)}."),
    "off.attack.hold": lambda d: f"Kapten, vakthavande. De har troligen oss, men {_target(d)}. Djupet och farten går att skjuta på, och vi håller oss tysta. "
    "Skjut först, vik undan sedan. Går jagaren på oss säger jag till.",
    "off.suggest.attack_ping": lambda d: f"Kapten, vakthavande. De har oss redan på aktiv sonar, och {_target(d)}. En egen ping röjer inte mycket mer, "
    "och den ger plottet avståndet. Föreslår aktiv sonar.",
})
phrases.register_ru({
    "off.suggest.attack_hold": lambda d: f"{R.CAPTAIN}, вахтенный офицер. {'Нас, видимо, держат. ' if d.get('hunted') else ''}{_target_ru(d)}. "
    f"Предлагаю {_needs_ru(d)}." + (" Сначала залп, потом уклонение." if d.get("hunted") else ""),
    "off.attack.hold": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Нас, видимо, держат. {_target_ru(d)}. Глубина и ход для залпа годятся. "
    "Сначала залп, потом уклонение.",
    "off.suggest.attack_ping": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Нас уже держат гидролокатором. {_target_ru(d)}. "
    "Предлагаю измерить дистанцию активной посылкой.",
})
