"""Vakthavande i Karibiens uppdrag (9.3): fraktfartygen mot Kuba, och jagarna som kommer mot oss. Bara i världen.

**Fraktfartyget** (`frakt` i ordern). Vakthavande räknar vägen dit med förhåll, först ur stabens läge och sedan ur plottets
lösning, och föreslår periskopdjup, en titt och bilden. Nära nog (en god bild) ser utkiken flaggan, och på nära håll i
dagsljus läser kameran namnet i fören. Ett fartyg med annan flagga lämnar vi. Rapporten är radions (`radio/sending.py`).

**Jagade** (`jagad`): en väg tvärs undan jagarna medan de ännu är långt borta, och beskedet när vi är fria. Under jakten
gäller besättningens vanliga undanmanövrar.
"""
from __future__ import annotations

import math

from ..advice import HOLD_S, Level
from .. import acoustics, phrases
from .. import russian as R
from ..events import PhotoTaken, TasksOrdered
from ..fmt import fmt_course, nm
from ..geo import angle_diff, bearing_to, distance, norm360
from ..moteskurs import meeting, passing
from ..ownship import PERISCOPE_DEPTH
from ..radiogram import second_place
from ..reports import Quality
from ..traffic import SOVIET_NAMES, soviet_ai, soviet_name

SOVIET = "handelsfartyg, sovjetiskt"
CLOSE_NM = 1.0              # så nära vill vi passera: bilden blir säker, och namnet går att läsa
FLAG_NM = 2.0               # flaggan sedd och så här nära: fotografera
LOOK_NM = 4.0               # så nära: upp och titta
LOOK_EVERY_S = 240
COURSE_EVERY_S = 480
LEG_S = 300                 # plottets ben, på kaptenens ja: så länge väntar kursen dit, annars gav benet ingen lösning
COURSE_SOON_S = 60          # så strax före det rådet ber ingen annan om en gir
# sonars gir för att lyssna akterut: kursen dit är steget efter den, aldrig mitt i (`_sonar_listens`), så vakthavande säger inte
# "Vi avbryter lyssnandet akterut" nio sekunder efter sonars "Akterut är tomt"
ASTERN = "sonar.suggest.clear_baffles"
# … och giren som hämtar fram en kontakt sonar tappat akterut: kursen dit väntar tills sonar sagt att den hörs igen, högst så länge som ett
# följt råd står fast (`advice.HOLD_S`). Förut kom den två och en halv minut in på den nya kursen, med "Vi avbryter lyssnandet akterut".
# Uppdraget går ändå före (rådens ordning): går fraktfartyget ifrån oss väntar kursen inte, och rådet säger det (`AWAY`)
ASTERN_LOST = "sonar.suggest.astern_lost"
AWAY = "away"               # rådets eget skäl (`data["news"]`, `phrases.WHY`): "Fraktfartyget går ifrån oss."
FOG_MEMORY_S, FOG_MARGIN_NM = 1800, 0.3     # som konvojens titt (`officer.py`)
COURSE_OFF_DEG = 15.0
APPROACH_KN = (5, 9)        # tyst fart, annars högst så här fort under kavitationsfarten
CHASE_KN = 14               # det går ifrån oss i tyst fart (vi lämnade det för en fara): på turbinen, högst så fort och aldrig så att vi kaviterar …
CHASE_H = 1.0               # … om vi är framme inom så lång tid
SLOW_S = 600                # rådet om farten kommer så länge efter det (`steady` kan hålla det en stund)
GONE_S = 300                # ingen väg till det så länge: vakthavande säger det
LOST_NM = 4.0               # stabens läge osäkrare än så: ingen idé att gå på det
EVADE_DEPTH, EVADE_KN, EVADE_NM = 100, 8, 4.0
EVADE_OFF_DEG = 110.0       # tvärs undan: så långt från jagarnas bäring räcker …
EVADE_MIN_DEG = 60.0        # … och närmare någon av dem än så är ingen väg undan
EVADE_WITHIN_S = 20 * 60    # vägen undan föreslås så länge efter ordern
FREE_S = 20 * 60            # inga jakttecken på så lång tid: vi är fria (staben räknar likadant, `uppdrag.HUNT_QUIET_S`) …
NEVER_S = 60 * 60           # … eller så länge efter ordern om de aldrig hade oss


def _ship_ru(d: dict) -> str:
    return f", «{SOVIET_NAMES[d['ship']]}»" if d.get("ship") else ""


PHRASES = {
    "off.flag": lambda d: f"Periskop: {d['designation']} för " + (
        "sovjetisk flagg. Ett av fraktfartygen mot Kuba." if d["soviet"] else "inte sovjetisk flagg. Inte fartyget vi söker."),
    "off.photo.ship": lambda d: f"Bilder tagna på {d['designation']}, kapten, på cirka {nm(d['range'])} sjömil. "
    + ("Sovjetiskt fraktfartyg" if d["soviet"] else "Ingen sovjetisk flagg")
    + (f", {d['ship']} i fören" if d.get("ship") else "") + f". Bildkvaliteten är {d['quality']}. Periskop ner.",
    "off.photo.first": lambda d: f"Bilder tagna på {d['designation']}, kapten, på cirka {nm(d['range'])} sjömil. Det är ett "
    f"handelsfartyg. Bildkvaliteten är {d['quality']}. Periskop ner.",
    "off.photo.ship_nothing": lambda d: "Kapten, bilderna visar inget fartyg så att det går att känna igen. "
    + ("Vi måste närmare." if d["day"] else "I mörkret måste vi nära."),
    "off.freight.gone": lambda d: "Kapten, vakthavande. Fraktfartyget går ifrån oss, cirka "
    f"{nm(d['range'])} sjömil bort i bäring {fmt_course(d['bearing'])}. Vi hinner inte ikapp det.",
    "off.freight.lost": lambda d: "Kapten, vakthavande. Stabens läge på fraktfartyget är för gammalt, och vi har det inte i plottet. "
    "Vi vet inte längre var det är.",
    "off.suggest.freight_slow": lambda d: "Kapten, vakthavande. Vi hinner inte ikapp fraktfartyget. Föreslår "
    f"fart {d['speed']}, så hör vi bättre om det kommer ett till.",
    "off.suggest.freight_course": lambda d: "Kapten, vakthavande. Fraktfartyget "
    + (f"är {d['designation']}" if d.get("designation") else "bör vara")
    + f" cirka {nm(d['range'])} sjömil bort i bäring {fmt_course(d['bearing'])}. Föreslår kurs {fmt_course(d['course'])}, "
    f"fart {d['speed']}, så " + ("hinner vi ikapp det." if d["speed"] > APPROACH_KN[1] else "möter vi det."),
    "off.suggest.freight_up": lambda d: f"Kapten, vakthavande. Fraktfartyget bör vara cirka {nm(d['range'])} sjömil bort. "
    "Föreslår periskopdjup för en titt.",
    "off.suggest.freight_look": lambda d: "Kapten, vakthavande. Föreslår en titt efter fraktfartyget"
    + (f", {d['designation']}." if d.get("designation") else "."),
    "off.suggest.freight_photo": lambda d: f"Kapten, vakthavande. {d['designation']} är det sovjetiska fraktfartyget, cirka "
    f"{nm(d['range'])} sjömil bort, nära nog för {d['quality']} bild. Föreslår fotografering.",
    "off.suggest.evade": lambda d: f"Kapten, vakthavande. Jagarna väntas i bäring {fmt_course(d['bearing'])}, cirka "
    f"{nm(d['range'])} sjömil bort" + (f", och i bäring {fmt_course(d['bearing2'])}, cirka {nm(d['range2'])} sjömil bort"
                                       if "bearing2" in d else "")
    + f". Föreslår att vi går undan tvärs deras väg innan de är här: kurs {fmt_course(d['course'])}"
    + (f", djup {d['depth']}" if d.get("depth") else "") + f", fart {d['speed']}.",
    "off.shaken": lambda d: "Kapten, vakthavande. " + (
        f"Inga jakttecken på {d['minutes']} minuter. Vi har skakat av dem." if d["had"] else
        "Jagarna har inte hittat oss. Vi är fria.") + " Uppgiften är löst.",
}
phrases.register(PHRASES)

_OFF = f"{R.CAPTAIN}, вахтенный офицер."
RU_PHRASES = {
    "off.flag": lambda d: f"Перископ: {R.contact(d['designation'])}, " + (
        "флаг советский. Наш транспорт на Кубу." if d["soviet"] else "флаг не советский. Не тот."),
    "off.photo.ship": lambda d: f"Снимки сделаны, {R.CAPTAIN.lower()}. {R.contact(d['designation']).capitalize()}, "
    + ("советский транспорт" if d["soviet"] else "флаг не советский") + _ship_ru(d) + ". Перископ опустить.",
    "off.photo.first": lambda d: f"Снимки сделаны, {R.CAPTAIN.lower()}. {R.contact(d['designation']).capitalize()}, торговое судно. Перископ опустить.",
    "off.photo.ship_nothing": lambda d: f"{_OFF} На снимках судно не опознать. Надо подойти ближе.",
    "off.freight.gone": lambda d: f"{_OFF} Транспорт уходит, до него около {R.dec(d['range'], R.MILE, 'gen')}. Не догнать.",
    "off.freight.lost": lambda d: f"{_OFF} Данные штаба о транспорте устарели. Где он сейчас, не знаем.",
    "off.suggest.freight_slow": lambda d: f"{_OFF} Транспорт не догнать. Предлагаю ход {R.count(d['speed'], R.KNOT)}, будем слушать.",
    "off.suggest.freight_course": lambda d: f"{_OFF} До транспорта около {R.dec(d['range'], R.MILE, 'gen')}. "
    f"Предлагаю курс {R.course(d['course'])}, пойдём ему навстречу.",
    "off.suggest.freight_up": lambda d: f"{_OFF} До транспорта около {R.dec(d['range'], R.MILE, 'gen')}. "
    "Предлагаю всплыть под перископ и осмотреться.",
    "off.suggest.freight_look": lambda d: f"{_OFF} Предлагаю осмотреться в перископ, поискать транспорт.",
    "off.suggest.freight_photo": lambda d: f"{_OFF} {R.contact(d['designation']).capitalize()}, советский транспорт, "
    "достаточно близко. Предлагаю фотографировать.",
    "off.suggest.evade": lambda d: f"{_OFF} Эсминцы ожидаются по пеленгу {R.course(d['bearing'])}, около "
    f"{R.dec(d['range'], R.MILE, 'gen')}" + (f", и по пеленгу {R.course(d['bearing2'])}, около "
                                             f"{R.dec(d['range2'], R.MILE, 'gen')}" if "bearing2" in d else "")
    + f". Предлагаю уйти в сторону, курс {R.course(d['course'])}.",
    "off.shaken": lambda d: f"{_OFF} " + ("Мы оторвались от противника." if d["had"] else
                                          "Эсминцы нас не нашли.") + " Задание выполнено.",
}
phrases.register_ru(RU_PHRASES)


class FreighterMixin:
    """Delen av `OfficerStation`."""
    REACHES_WORLD = True        # utkiken och kameran ser flaggan och namnet i periskopet (sensorer)
    _other_flags: tuple[str, ...] = ()      # de vi sett med annan flagga (standardvärde: äldre sparfiler läses)
    _freight_told: int = -10**9             # sade att fraktfartyget är utom räckhåll …
    _freight_shut: int | None = None        # … och sedan när det inte finns någon väg till det

    # --- utkiken och kameran (sensorer) ---------------------------------------------
    def see_flag(self, v, designation: str, bearing: float, r: float) -> None:
        """Utkiken har fartygets siluett: nära nog för en god bild syns flaggan. Bara i världen."""
        k = self.game.knowledge
        q = self._photo_quality(r) if self.world.epoch is not None else None
        if q is None or q < Quality.GOD:
            return
        from .lookout import plot_type          # den läser `officer`, som ärver den här
        wanted, tr = "frakt" in k.order_tasks, k.track(designation)
        if soviet_ai(self.world, v) is not None:
            if tr is None or not tr.freighter:
                plot_type(self, designation, bearing, SOVIET, True, True)
                self.say("off.flag", {"designation": designation, "soviet": True}, kind="contact", quality=Quality.GOD)
            if wanted and not self._photographed():
                self.suggest("freight_photo", "off.suggest.freight_photo",
                             {"designation": designation, "range": r * self.rng.uniform(0.9, 1.1), "quality": q.label},
                             order="foto", cooldown=120, quality=q, level=Level.MISSION)
        elif wanted and designation not in self._other_flags:
            self._other_flags = (*self._other_flags, designation)
            self.say("off.flag", {"designation": designation, "soviet": False}, kind="contact", quality=Quality.GOD)

    def _freighter_photo(self) -> None:
        """Bilden på fraktfartyget: helst ett med sovjetisk flagg, annars det närmaste handelsfartyget."""
        from .lookout import plot_type
        world, sonar = self.world, self._sonar().sensor
        seen = []
        for v in self._surface_ships():
            r = world.true_range(v, boat=self.own)
            q = self._photo_quality(r) if v.kind == "merchant" else None
            if q is not None and q >= Quality.GOD:
                seen.append((soviet_ai(world, v) is None, r, v.id, v, q))
        if not seen:
            self.say("off.photo.ship_nothing", {"day": world.env.daylight(self.now)})
            return
        other, r, _, v, q = min(seen)
        d = sonar.designate(v.id)
        ship = soviet_name(soviet_ai(world, v)) if q >= Quality.SAKER and not other else ""
        if not other:
            b = world.true_bearing(v, boat=self.own)
            if self.game.knowledge.track(d) is None:        # fotot utan en titt före: bäringen genom okularet, inte den sanna
                b += self.rng.gauss(0, 1.0)
            plot_type(self, d, norm360(b), SOVIET, True, True)
            world.mission.setdefault("ship_photos", []).append({"t": self.now, "q": int(q), "boat": self.own.id, "id": v.id})
            self.game.bus.publish(PhotoTaken(self.now, q, d, ship))
        elif d not in self._other_flags:
            self._other_flags = (*self._other_flags, d)
        self.say("off.photo.ship", {"designation": d, "range": r * self.rng.uniform(0.9, 1.1), "soviet": not other,
                                    "ship": ship, "quality": q.label}, quality=q)

    def _first_photo(self) -> None:
        """Bilden i det första uppdraget (FU1): fartyget starpom går igenom uppdraget med, om kameran når det, annars det närmaste
        handelsfartyget som går att känna igen, vems det än är."""
        from .first_mission import FirstMissionOfficer
        from .lookout import plot_type
        xo, heard = self.game.station(FirstMissionOfficer), self._sonar().sensor.designation_of
        seen = [(r, v.id, v, q) for v in self._surface_ships() if v.kind == "merchant"
                and (q := self._photo_quality(r := self.world.true_range(v, boat=self.own))) is not None and q >= Quality.OSAKER]
        if not seen:
            self.say("off.photo.ship_nothing", {"day": self.world.env.daylight(self.now)})
            return
        r, _, v, q = min(seen, key=lambda s: (not (xo.active and xo.target is not None and heard(s[1]) == xo.target), *s[:2]))
        d = self._sonar().sensor.designate(v.id)
        b = norm360(self.world.true_bearing(v, boat=self.own) + self.rng.gauss(0, 1.0))
        plot_type(self, d, b, "handelsfartyg", True, q >= Quality.GOD)
        self.game.bus.publish(PhotoTaken(self.now, q, d))
        self.say("off.photo.first", {"designation": d, "range": r * self.rng.uniform(0.9, 1.1), "quality": q.label}, quality=q)

    # --- vägen dit (kunskap) ----------------------------------------------------------
    def _photographed(self) -> bool:
        k = self.game.knowledge
        return any(t.freighter and t.photo_t is not None and t.photo_t >= k.order_tasks_t for t in k.tracks.values())

    def _freighter_place(self) -> tuple[str | None, float, float, float, float] | None:
        """Fraktfartyget nu: (beteckning, x, y, kurs, fart) ur plottets bästa handelsfartyg, annars ur stabens läge."""
        k = self.game.knowledge
        wp, best = k.waypoints.get(k.task_place), None
        for tr in k.tracks.values():
            r = self._predicted_range(tr, Quality.OSAKER)
            if r is None or tr.sunk or tr.designation in self._other_flags or "handelsfartyg" not in tr.classification:
                continue
            dt = (self.now - tr.solution.t) / 3600.0
            sx, sy, vx, vy = tr.solution.state
            x, y = tr.solution.x + vx * dt, tr.solution.y + vy * dt
            off = distance(x, y, *wp.at(self.now)) if wp is not None else r
            if best is None or (not tr.freighter, off) < best[0]:
                best = ((not tr.freighter, off), (tr.designation, x, y, tr.solution.course, tr.solution.speed))
        if best is not None:
            return best[1]
        if wp is None or wp.motion is None or wp.sigma(self.now) > LOST_NM:
            return None
        return None, *wp.at(self.now), *wp.motion

    def _freight_way(self, place, again: bool = False) -> tuple[int, int] | None:
        """(kursen, farten) till mötet med fraktfartyget (`_freighter_place`), eller None: nära nog, eller vi går redan dit (`again`: vägen
        också då, för den som tänker ta oss av den)."""
        d, x, y, course, speed = place
        st = self.own.state
        ex, ey = self.game.own_position_estimate()
        r = distance(ex, ey, x, y)
        near, hours = passing(x - ex, y - ey,
                              speed * math.sin(math.radians(course)) - st.ordered_speed * math.sin(math.radians(st.ordered_course)),
                              speed * math.cos(math.radians(course)) - st.ordered_speed * math.cos(math.radians(st.ordered_course)))
        flagged = d is not None and self.game.knowledge.tracks[d].freighter and r <= FLAG_NM      # nära nog redan: bilden, inte vägen
        if r <= CLOSE_NM or flagged or near <= CLOSE_NM and hours <= 2.0 and not again:
            return None
        deep = max(st.ordered_depth, PERISCOPE_DEPTH)
        fast = min(APPROACH_KN[1], int(acoustics.cavitation_speed(deep) - 0.5))
        way = meeting(bearing_to(ex, ey, x, y), course, speed, sorted({APPROACH_KN[0], max(APPROACH_KN[0], fast)}))
        if way is None:
            way = self._chase(bearing_to(ex, ey, x, y), r, course, speed, int(acoustics.cavitation_speed(deep) - 0.5))
        if way is None or not again and abs(angle_diff(way[0], st.ordered_course)) <= COURSE_OFF_DEG and way[1] <= st.ordered_speed:
            return None
        return way

    def _chase(self, bearing: float, r: float, course: float, speed: float, quiet: int) -> tuple[int, int] | None:
        """Vägen ikapp ett fraktfartyg som går ifrån oss i tyst fart: på turbinen, utan att kavitera, och bara om det går inom `CHASE_H`."""
        for v in range(APPROACH_KN[1] + 1, min(CHASE_KN, quiet, int(self.own.turbine_max_speed()) if self.own.power else 0) + 1):
            if (way := meeting(bearing, course, speed, (v,))) is not None:
                closing = v * math.cos(math.radians(way[0] - bearing)) - speed * math.cos(math.radians(course - bearing))
                if r / closing <= CHASE_H:
                    return way
        return None

    def freight_open(self) -> bool:
        """Går det att ta upp fraktfartyget igen: är vi nära nog för titten, på väg dit, eller finns det en väg?"""
        if (place := self._freighter_place()) is None:
            return False
        ex, ey = self.game.own_position_estimate()
        return distance(ex, ey, place[1], place[2]) <= LOOK_NM or self._freight_way(place, again=True) is not None

    def _freight_missed(self, place) -> None:
        """Fraktfartyget är ogjort och utom räckhåll: en gång säger vakthavande det, och att vi ska slå av på farten."""
        k = self.game.knowledge
        if self._freight_told >= k.order_tasks_t:
            if self.now - self._freight_told <= SLOW_S and place is not None and not self.freight_open():
                self._freight_slow()
            return
        if place is None:
            wp = k.waypoints.get(k.task_place)
            if wp is not None and wp.motion is not None and wp.sigma(self.now) > LOST_NM:
                self._freight_told = self.now
                self.say("off.freight.lost")
            return
        if self.freight_open():
            self._freight_shut = None
            return
        if self._freight_shut is None:
            self._freight_shut = self.now
        if self.now - self._freight_shut < GONE_S:
            return
        ex, ey = self.game.own_position_estimate()
        self.say("off.freight.gone", {"range": distance(ex, ey, *place[1:3]), "bearing": bearing_to(ex, ey, *place[1:3])})
        self.freight_gone()

    def freight_gone(self) -> None:
        """Det är sagt att fraktfartyget är utom räckhåll (här eller av starpom): då är det ingen brådska, och vi slår av på farten."""
        self._freight_told = self.now
        self._freight_slow()

    def freight_out(self) -> bool:
        """Är fraktfartyget ogjort och utom räckhåll, och rådet om lägre fart på väg? Då ber sonar inte om den gamla farten: "fart 13 igen", och
        fem minuter senare "fart 5"."""
        k = self.game.knowledge
        return "frakt" in k.order_tasks and not k.hunted(self.now) and not self._photographed() and self._freighter_place() is not None \
            and not self.freight_open() and (self._freight_told < k.order_tasks_t or self.now - self._freight_told <= SLOW_S)

    def _freight_slow(self) -> None:
        if self.own.state.ordered_speed > APPROACH_KN[0] + 1 and self.game.danger_now() is None:
            self.suggest("freight_slow", "off.suggest.freight_slow", {"speed": APPROACH_KN[0]}, order=f"fart {APPROACH_KN[0]}",
                         cooldown=EVADE_WITHIN_S, level=Level.MISSION, follows="off.suggest.freight")

    def _freighter_watch(self) -> None:
        k, st = self.game.knowledge, self.own.state
        if "frakt" not in k.order_tasks or k.hunted(self.now) or self._photographed():
            return
        place = self._freighter_place()
        self._freight_missed(place)
        if place is None:
            return
        d, x, y, course, speed = place
        ex, ey = self.game.own_position_estimate()
        r, b = distance(ex, ey, x, y), bearing_to(ex, ey, x, y)
        way = self._freight_way(place)
        data = {"range": r, "bearing": b, **({"designation": d} if d else {})}
        # går det ifrån oss (vägen dit är en upphinnare) väntar kursen inte på giren mot en tappad kontakt: uppdraget före att veta mer.
        # Då är giren inte steget före, utan bryts, och rådet säger varför (frö 443: tio minuters väntan, och fraktfartyget missades)
        away = way is not None and way[1] > APPROACH_KN[0] and self._sonar_listens(lost=True)
        if way is not None and not (way[1] > APPROACH_KN[1] and self.game.danger_now() is not None) and (away or not self._sonar_listens()) \
                and not self._plot_leg():    # ikapp i hög fart: inte under en fara
            turbine = "" if way[1] <= APPROACH_KN[0] or self.own.sys.propulsion == "turbine" else "turbin, "
            before = ("off.suggest.freight", "nav.suggest.task", ASTERN)
            if self.suggest("freight_course", "off.suggest.freight_course",
                            {**data, "course": way[0], "speed": way[1], **({"news": AWAY} if away else {})},
                            order=f"kurs {way[0]:03d}, {turbine}fart {way[1]}", cooldown=COURSE_EVERY_S,
                            level=Level.MISSION, follows=before if away else (*before, ASTERN_LOST)):
                return
        if r > LOOK_NM or self._too_thick(r):
            return
        if self._freight_ship_near():
            if st.ordered_depth > PERISCOPE_DEPTH:
                self._say_waits("freight", "ship")
            return
        if st.ordered_depth > PERISCOPE_DEPTH:
            self.suggest("freight_up", "off.suggest.freight_up", data, order="periskopdjup", cooldown=600,
                         level=Level.MISSION, needed=True)
            self._say_waits("freight")
        elif st.depth <= PERISCOPE_DEPTH + 0.5 and self._periscope().mode is None and self.photo_done_t is None and \
                self.now - self._periscope().last_look_t >= LOOK_EVERY_S:
            self.suggest("freight_look", "off.suggest.freight_look", data,
                         order=f"periskop {d}" if d else "periskop", cooldown=LOOK_EVERY_S, level=Level.MISSION)

    def _sonar_listens(self, lost: bool = False) -> bool:
        """Lyssnar sonar akterut på kaptenens ja? Det tar ett par minuter, och sonar tar oss själv tillbaka till kursen: rådet om samma kurs
        kom en halv minut in i lyssningen. Också giren mot en kontakt sonar tappat akterut (`ASTERN_LOST`): den är gjord när sonar sagt att
        kontakten hörs igen, och annars när rådet inte står fast längre. `lost`: bara den giren."""
        turns = [f for f in self.game.followed if f.axis == "course"]
        if not lost and self._sonar().listening_astern() and any(f.mark.startswith(ASTERN) for f in turns):
            return True
        return any(f.mark.startswith(ASTERN_LOST) and self.now - f.t < HOLD_S and not self._heard_since(f.mark.partition(":")[2], f.t) for f in turns)

    def _heard_since(self, designation: str, t: int) -> bool:
        """Har sonar hört kontakten sedan `t`, och sagt det? Raden "S-5 hörs igen" samlas en stund (`SonarRoom.regain_unsaid`), och kursen
        kom före den två gånger av tre. En kontakt som plottet strukit finns inget att vänta på."""
        tr = self.game.knowledge.tracks.get(designation)
        if tr is None:
            return True
        return (tr.held or bool(tr.observations) and tr.observations[-1].t > t) and not self._sonar().regain_unsaid(designation)

    def _plot_leg(self) -> bool:
        """Går vi plottets ben på kaptenens ja? Kursen mot fraktfartyget avbröt det efter en och en halv minut, och då hade det inte gett något."""
        return any(f.axis == "course" and f.mark.startswith("plot.suggest") and self.now - f.t < LEG_S for f in self.game.followed)

    def _freight_ship_near(self) -> bool:
        return self.game.knowledge.threat_held() and self._escort_close() is not None

    def freight_course_due(self, on_way: bool = False) -> bool:
        """Kommer rådet om kursen mot fraktfartyget strax? Då ber ingen annan om en gir dessförinnan (navigatörens sökben, plottets ben).
        `on_way`: också när vi redan går dit, och rådet kommer genast igen om någon tar oss av kursen (sökbenet: vi vet vart vi ska).
        Plottets ben får komma: utan dem missades fler fraktfartyg."""
        k = self.game.knowledge
        return "frakt" in k.order_tasks and self.now - self._suggested.get("freight_course", -10**9) >= COURSE_EVERY_S - COURSE_SOON_S \
            and not k.hunted(self.now) and not self._photographed() and (place := self._freighter_place()) is not None \
            and self._freight_way(place, again=on_way) is not None

    def _too_thick(self, r: float) -> bool:
        """Såg periskopet nyss att sikten är kortare än avståndet? Då ger en titt till inget (var femte minut i 0,3 sjömils sikt)."""
        seen = self._periscope().seen_visibility
        return seen is not None and self.now - seen[0] <= FOG_MEMORY_S and r > seen[1] + FOG_MARGIN_NM

    # --- jagade ------------------------------------------------------------------------
    def _escape_watch(self) -> None:
        k, now = self.game.knowledge, self.now
        if "jagad" not in k.order_tasks:
            return
        had = k.hunt_t >= k.order_tasks_t
        quiet = now - max(k.hunt_t, k.order_tasks_t)
        if quiet >= (FREE_S if had else NEVER_S):
            self.say("off.shaken", {"had": had, "minutes": quiet // 60})
            self.game.bus.publish(TasksOrdered(now, ("patrull",), "vakthavande"))
            return
        places = [wp for name in (k.task_place, second_place(k.task_place or "")) if (wp := k.waypoints.get(name)) is not None]
        if had or not places or now - k.order_tasks_t > EVADE_WITHIN_S:
            return
        ex, ey = self.game.own_position_estimate()
        near = sorted((distance(ex, ey, *wp.at(now)), bearing_to(ex, ey, *wp.at(now))) for wp in places)
        (r, b), more = near[0], {"range2": near[1][0], "bearing2": near[1][1]} if len(near) > 1 else {}
        course = self._way_out([b for _, b in near])
        if course is None:
            return
        depth = self.down_depth(EVADE_DEPTH)
        turbine = "" if self.own.sys.propulsion == "turbine" else "turbin, "
        order = f"kurs {course:03d}" + (f", djup {depth}" if depth is not None else "") + f", {turbine}fart {EVADE_KN}"
        self.suggest("evade", "off.suggest.evade", {"bearing": b, "range": r, "course": course, "depth": depth,
                                                    "speed": EVADE_KN, **more}, order=order, cooldown=EVADE_WITHIN_S,
                     level=Level.ESCAPE)

    def _way_out(self, bearings: list[float]) -> int | None:
        """Tvärs undan: `EVADE_OFF_DEG` från den jagare som ligger närmast kursen, eller så långt det går när de kommer från
        var sitt håll; helst med liten gir, och där kortet är fritt. None: ingen väg som inte går mot någon av dem."""
        from .navigation import NavigationStation
        nav = self.game.station(NavigationStation)
        ex, ey = self.game.own_position_estimate()
        cur = self.own.state.ordered_course
        ways = []
        for c in range(0, 360, 5):
            off = min(abs(angle_diff(c, b)) for b in bearings)
            if off >= EVADE_MIN_DEG:
                ways.append((-min(off, EVADE_OFF_DEG), abs(angle_diff(c, cur)), c))
        for _, _, c in sorted(ways):
            if nav.path_clear(ex + EVADE_NM * math.sin(math.radians(c)), ey + EVADE_NM * math.cos(math.radians(c))):
                return c
        return None
