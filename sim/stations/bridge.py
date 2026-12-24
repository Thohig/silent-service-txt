"""Bryggan: utkiken i tornet när vi ligger i ytläge.

Luckan och bryggan är sanning (`OwnSystems.bridge` i sim/ownship.py): bryggan
bemannas när vi kommit upp och måste utrymmas innan vi kan dyka. Stationen läser
luckan som ett eget instrument och säger när det händer.

Utkiken är en sensor. Medan bryggan är bemannad ser den sig runt varannan sekund
(World) och publicerar `BridgeSighted` med en `PeriscopePicture` (eye "brygga"):
samma regler för horisont, synlig del och natt som periskopet, men med ögat 8 m
upp, bäring med pejlskivan och avståndet bedömt med ögat (σ 15 % + 0,05 nm).
Bedömningsfelen dras om en gång i minuten per föremål, så att bilden inte
fladdrar; vid varje ny bedömning får plottet en observation. Nya föremål ropas ut,
och flyg i sikte, en jagare nära eller på väg mot oss och granater mot oss ger förslag
att dyka. Följer den oss och signalerar med lampan utan att skjuta föreslås inget.
"""
from __future__ import annotations

from ..advice import Level
from .. import phrases, rooms
from .. import russian as R
from ..arctic import STATION_LIGHT_NM
from ..crew import Role
from ..events import (BearingObserved, BridgeSighted, EventSighted, HuntSigns, LampSeen, PositionReported)
from ..fishing import lit_at_night
from ..fmt import fmt_course, kn, nm
from ..geo import NM_IN_M, bearing_to, distance, norm360, velocity
from ..ice import ice_view
from ..knowledge import FOLLOWED_S
from ..ownship import BRIDGE_CLEAR_S, BROACH_S
from ..seabed import shore_ranges
from ..periscope import (above_water, MAST_KINDS, EVENT_S, sea_sigma_f, wave_height_m, sky_of, AOB_SIGMA, TWILIGHT_AOB_F, EYE_BRIDGE_M, IceBearing, Judgement, Judges, LandBearing,
                         PeriscopePicture, SightedObject, angle_on_bow, aob_quality, lights,
                         detectable, range_quality, visible_part)
from ..reports import Quality
from ..signaler import SendSignal
from ..systems import INFO, OK, WARN, Gauge
from ..tma import BearingObs
from . import tower
from .base import Station
from .lamp import LampMixin
from .lookout import masts_show, plot_type, ship_type, visible_events
from .officer import PHOTO_TARGET_KIND, SIGHTED, OfficerStation, _view_object
from .sonar_room import SonarRoom
from .sweep import SweepCalls

LOOK_EVERY_S = 2
BEARING_SIGMA = 1.0          # pejlskivan på bryggan, grader
RANGE_REL_SIGMA = 0.15       # avstånd med ögat: σ = 15 % + 0,05 nm (land, händelser)
RANGE_ABS_SIGMA = 0.05
# Utkiken tittar på fartyg i kikaren (7×50 med strecksskala): ser det som hög förstoring ser
# och bedömer avståndet bättre än med ögat
BINOC_POWER = 7.0
BINOC_RANGE_REL = 0.12
BINOC_RANGE_ABS = 0.03
SPEED_SIGMA = 3.0            # fart ur bogvåg och svall, knop
JUDGE_EVERY_S = 60           # ny bedömning (och observation till plottet) så här ofta
RESIGHT_S = 300              # ett föremål ur sikte så länge ropas ut igen när det syns
CLOSE_NM = 3.0               # en jagare så nära: föreslå att dyka
DIVE_DEPTH = 60
CLOSING_AOB = 15.0           # så rakt mot oss, och så fort: ett örlogsfartyg på väg mot oss
CLOSING_KN = 12
SHELL_NEAR_NM = 0.5          # nedslag så nära: de skjuter på oss
SHELL_SAY_S = 60             # nedslagen sägs högst så här ofta
WAKE_NM = 1.5                # torpedspår syns i dagsljus så här långt

PART_TEXT = {"helt": "", "överbyggnad": ", skrovet under horisonten",
             "mastoppar": ", bara mastopparna syns"}
LIGHT_TEXT = {"topp": "topplanterna", "grön": "grön sidolanterna", "röd": "röd sidolanterna",
              "akter": "akterlanterna"}
LABEL_RU = {"jagare": "эсминец", "handelsfartyg": "транспорт", "patrullbåt": "сторожевой катер",
            "fartyg till ankars": "судно на якоре", "trupptransport": "войсковой транспорт",
            "tankfartyg": "танкер", "fartyg": "судно", "snorkeln från en ubåt": "шноркель подводной лодки",
            "master från en ubåt på periskopdjup": "перископ подводной лодки"}


def _lights_text(ls: tuple[str, ...]) -> str:
    words = [LIGHT_TEXT[x] for x in ls if x in LIGHT_TEXT]
    return " och ".join(words) if words else "ljus"


def _contact(d: dict) -> str:
    where = f"i bäring {fmt_course(d['bearing'])}, cirka {nm(d['range'])} sjömil"
    if d["lights"] and d.get("course") is None:
        return f"Bryggan: {d['designation']}, ankarljus {where}. Ligger still."
    if d["lights"]:
        return (f"Bryggan: {d['designation']}, lanternor {where}. Vi ser "
                f"{_lights_text(tuple(d['lights']))}.")
    out = f"Bryggan: {d['designation']}, {d['label']} {where}{PART_TEXT[d['visible']]}."
    if d.get("course") is None:
        out += " Ligger still."
    elif d["visible"] != "mastoppar":
        out += f" Går ungefär {fmt_course(round(d['course'] / 5) * 5)}, fart cirka {kn(d['speed'])} knop."
    return out



ROLL_FROM_B = 3         # så grov sjö rullar båten i ytläge
HEAVE_FELT_M = 0.5      # så mycket sug på djupet märks i avdelningarna
SEA_WORDS = ((0, "Spegelblankt"), (2, "Lugn sjö"), (4, "Måttlig sjö"), (6, "Grov sjö"),
             (99, "Hård sjö"))


def sea_words(beaufort: int) -> str:
    """Vakthavandes ord om sjögången, med vindstyrkan."""
    word = next(w for top, w in SEA_WORDS if beaufort <= top)
    return word if beaufort == 0 else f"{word}, vind {beaufort}"

PHRASES = {
    "bridge.manned": lambda d: "Luckan öppen, utkikarna på bryggan."
                               + (f" {sea_words(d['sea'])}." if "sea" in d else "")
                               + (f" Tät dimma, sikten cirka {kn(d['fog'])} sjömil." if d.get("fog") is not None
                                  else " Regn." if d.get("rain") else ""),
    "bridge.fog": lambda d: f"Bryggan: dimman kommer in, sikten cirka {kn(d['fog'])} sjömil." if d.get("fog")
    is not None else "Bryggan: dimman lättar, sikten är god igen.",
    "bridge.sea": lambda d: f"Bryggan: sjön {'ökar' if d['up'] else 'mojnar'}. {sea_words(d['sea'])}.",
    "bridge.clearing": lambda d: f"Utrym bryggan! Alla man ned, luckan stängs. "
    f"Cirka {d['seconds']} sekunder.",
    "bridge.shut": lambda d: "Bryggan utrymd, tornluckan stängd. Klart att dyka.",
    "bridge.contact": _contact,
    "bridge.aircraft": lambda d: f"Bryggan: flygplan i bäring {fmt_course(d['bearing'])}, cirka "
    f"{nm(d['range'])} sjömil, " + ("lågt över vattnet!" if d["low"] else "på höjd."),
    "bridge.station": lambda d: f"Bryggan: ljus på isen i bäring {fmt_course(d['bearing'])}, "
    f"cirka {nm(d['range'])} sjömil. Det är stationen!",
    "bridge.closing": lambda d: f"Bryggan: {d['designation']} styr rakt mot oss, bäring {fmt_course(d['bearing'])}, "
    f"cirka {nm(d['range'])} sjömil, fart cirka {kn(d['speed'])} knop!",
    "bridge.shells": lambda d: f"Bryggan: {d['designation']} skjuter mot oss" + (" fortfarande" if d["again"] else "")
    + f", bäring {fmt_course(d['bearing'])}, cirka {nm(d['range'])} sjömil! "
    + (f"Nedslag cirka {d['off']} meter från oss." if d["off"] is not None else "Träff!"),
    "bridge.lamp": lambda d: f"Bryggan: {d['designation']} följer oss, cirka {nm(d['range'])} sjömil i bäring "
    f"{fmt_course(d['bearing'])}, och signalerar med lampan. Den skjuter inte.",
    "bridge.suggest.dive": lambda d: f"Kapten, bryggan. {d['reason']} Föreslår att vi dyker, "
    f"djup {d['depth']:.0f}.",
    "bridge.land": lambda d: f"Bryggan: land i sikte, närmast i bäring {fmt_course(d['bearing'])}, "
    f"cirka {nm(d['range'])} sjömil.",
    "bridge.column": lambda d: f"Bryggan: vattenpelare i bäring {fmt_course(d['bearing'])}, cirka "
    f"{nm(d['range'])} sjömil. Sjunkbomber" + (", övningsladdningar." if d["practice"] else "!"),
    "bridge.hit": lambda d: f"Bryggan: explosion i bäring {fmt_course(d['bearing'])}, cirka "
    f"{nm(d['range'])} sjömil! " + ("Ett eldklot, kapten!" if d["nuclear"] else "Eld och rök."),
}
phrases.register(PHRASES)


def _contact_ru(d: dict) -> str:
    what = "ходовые огни" if d["lights"] else LABEL_RU.get(d["label"], "судно")
    return (f"Мостик: {R.contact(d['designation'])}, {what}, пеленг {R.course(d['bearing'])}, "
            f"дистанция {R.dec(d['range'], R.MILE)}.")


RU_PHRASES = {
    "bridge.fog": lambda d: "Мостик: туман, видимость плохая." if d.get("fog") is not None
    else "Мостик: туман рассеивается.",
    "bridge.manned": lambda d: "Рубочный люк открыт, сигнальщики на мостике."
                               + (f" Волнение {R.count(d['sea'], ('балл', 'балла', 'баллов'))}."
                                  if "sea" in d else ""),
    "bridge.sea": lambda d: f"Мостик: волнение {'усиливается' if d['up'] else 'стихает'}, "
    f"{R.count(d['sea'], ('балл', 'балла', 'баллов'))}.",
    "bridge.clearing": lambda d: "Все вниз! Задраить рубочный люк!",
    "bridge.shut": lambda d: "Рубочный люк задраен, мостик пуст. К погружению готовы.",
    "bridge.contact": _contact_ru,
    "bridge.aircraft": lambda d: f"Мостик: самолёт, пеленг {R.course(d['bearing'])}"
    + (", низко над водой!" if d["low"] else "."),
    "bridge.station": lambda d: f"Мостик: огни на льду, пеленг {R.course(d['bearing'])}. Это станция!",
    "bridge.closing": lambda d: f"Мостик: {R.contact(d['designation'])} идёт прямо на нас, пеленг {R.course(d['bearing'])}, "
    f"дистанция {R.dec(d['range'], R.MILE)}!",
    "bridge.shells": lambda d: f"Мостик: {R.contact(d['designation'])} ведёт огонь по нам, пеленг "
    f"{R.course(d['bearing'])}! " + (f"Недолёт {R.count(d['off'], R.METER)}." if d["off"] is not None else "Попадание!"),
    "bridge.lamp": lambda d: f"Мостик: {R.contact(d['designation'])} идёт рядом, пеленг {R.course(d['bearing'])}, "
    "сигналит прожектором. Огня не ведёт.",
    "bridge.suggest.dive": lambda d: f"{R.CAPTAIN}, мостик. Предлагаю срочное погружение.",
    "bridge.land": lambda d: f"Мостик: вижу берег, пеленг {R.course(d['bearing'])}.",
    "bridge.column": lambda d: f"Мостик: столб воды, пеленг {R.course(d['bearing'])}. "
    "Глубинные бомбы!",
    "bridge.hit": lambda d: f"Мостик: взрыв, пеленг {R.course(d['bearing'])}! Огонь и дым.",
}
phrases.register_ru(RU_PHRASES)


class BridgeWatch(LampMixin, Station):
    """Utkiken på bryggan i ytläge. Vakthavande har bryggan, därför samma roll."""
    REACHES_WORLD = True        # utkiken på bryggan (sensor)
    role = Role.OFFICER
    # när vi bröt ytan och när sjön drog upp tornet, för tornet som rum (`tower`); klassens värden: äldre sparfiler
    surfaced_t: int = -10**9
    broach_t: int = -10**9
    _was_up: bool = True
    _shells_t: int = -10**9         # när nedslagen senast sades
    _lamps: tuple = ()              # (kontakten, när) lampan senast syntes

    def __init__(self, game):
        super().__init__(game)
        self._fog_said: float | None = None
        # egen slump, så att utkiken inte flyttar resten av spelets dragningar;
        # fröet ur spelets (oanvända) tillstånd, alltså samma för samma frö
        self.rng = game.rng_for("bridge")
        self._hatch = self.own.sys.bridge
        self._judges = Judges(JUDGE_EVERY_S)
        self._seen: dict[str, int] = {}
        self._ice_f: tuple[int, list[float]] = (-10**9, [])
        self._land_f: tuple[int, float] = (-10**9, 1.0)
        self._events: list[tuple[int, SightedObject]] = []    # (syns till, händelsen)
        self._sea_said: int | None = None   # sjögången utkiken senast sagt
        self._sweep_calls = SweepCalls(self, "bridge")   # en titt med många fartyg: en rad och en tabell


    def on_order(self, order) -> None:
        if isinstance(order, SendSignal):
            self._signal_order(order)

    def update(self) -> None:
        if self.own.surfaced and not self._was_up:
            self.surfaced_t = self.now
        self._was_up = self.own.surfaced
        if self.own.broached(self.now):
            self.broach_t = self.broach_t if self.now - self.broach_t <= BROACH_S else self.now
        self._watch_hatch()
        self._lamp_watch()
        if self.own.sys.bridge != "manned":
            self._events.clear()
            return
        self._watch_guns()
        new = self._watch_events()
        if new or self.now % LOOK_EVERY_S == 0:
            self._look()
            self._sweep_calls.flush(force=True)
        fog = self.world.env.fog_vis()       # utkiken ser dimman komma och lätta
        if (fog is None) != (self._fog_said is None):
            self.say("bridge.fog", {"fog": fog})
        self._fog_said = fog
        sea = self.world.env.sea_state       # utkiken ser sjön ändras (vädret)
        if self._sea_said is not None and sea != self._sea_said:
            self.say("bridge.sea", {"sea": sea, "up": sea > self._sea_said})
        self._sea_said = sea

    # --- luckan ---------------------------------------------------------------------
    def _watch_hatch(self) -> None:
        b = self.own.sys.bridge
        if b == self._hatch:
            return
        prev, self._hatch = self._hatch, b
        if b == "manned":
            self._sea_said = self.world.env.sea_state
            self._fog_said = self.world.env.fog_vis()
            self.say("bridge.manned", {"sea": self._sea_said, "fog": self._fog_said,
                                       "rain": self.world.env.raining()})
        elif b == "clearing":
            self.game.bus.publish(BridgeSighted(self.now, None))
            self.say("bridge.clearing", {"seconds": BRIDGE_CLEAR_S}, kind="ack")
        elif b == "shut" and prev == "clearing":
            self.say("bridge.shut", kind="done")

    def room_items(self, at: str) -> list:
        """Sjögången, så som den märks i båten: i ytläge från måttlig sjö, på litet djup när sjön suger. Och tornet när
        kaptenen står där (`tower`)."""
        own, sea = self.own, self.world.env.sea_state
        felt = own.surfaced and sea >= ROLL_FROM_B or own.heave_amp_m >= HEAVE_FELT_M
        return ([rooms.sense("sea", {"surfaced": own.surfaced})] if felt else []) + (tower.items(self) if at == rooms.TOWER else [])

    def system_items(self) -> list:
        s = self.own.sys
        left = max(0, s.bridge_t - self.now)
        text, state = {"manned": ("bemannad, luckan öppen", INFO),
                       "manning": (f"luckan öppnas, {left} s", INFO),
                       "clearing": (f"utryms, {left} s", WARN)}.get(s.bridge, ("luckan stängd", OK))
        return [Gauge("NAVIGATION", "Bryggan", text, state)]

    # --- utkiken --------------------------------------------------------------------
    def _judgement(self, key: str) -> tuple[Judgement, bool]:
        """Bedömningen för ett föremål; sant om den är ny (dragen nu)."""
        return self._judges.get(key, self.now, self.rng)

    def _call_out(self, key: str) -> bool:
        """Sant om föremålet ska ropas ut: nytt, eller ur sikte länge."""
        last = self._seen.get(key)
        self._seen[key] = self.now
        return last is None or self.now - last > RESIGHT_S

    def _look(self) -> None:
        world, now = self.world, self.now
        light = world.env.light(now)
        day, vis = light.daylight, light.visibility_nm
        objects: list[SightedObject] = []
        for v in above_water(world, self.own):
            if v.kind == "torpedo" and not v.sunk and day:
                if (w := self._wake(v)) is not None:
                    objects.append(w)
                continue
            if v.side == "own" or v.sunk or getattr(v, "gone", False):
                continue
            r = world.true_range(v, boat=self.own)
            if r <= vis and not world.in_sight(v.state.x, v.state.y, boat=self.own):
                continue                        # bakom land
            lit = lit_at_night(v, r, day, world.env.fog_vis())         # fiskelamporna på natten
            if v.is_ship and (r <= vis or lit) and (r <= vis or world.in_sight(v.state.x, v.state.y, boat=self.own)):
                if not masts_show(v.kind, light, world.true_bearing(v, boat=self.own)) or \
                        not detectable(v.kind, r, EYE_BRIDGE_M, BINOC_POWER, wave_height_m(world.env.sea_state)):
                    continue                    # under horisonten eller för litet i kikaren
                objects.append(self._ship(v, r, light))
            elif v.kind == "aircraft" and day and r <= vis:
                objects.append(self._aircraft(v, r))
            elif v.kind == "station" and r <= STATION_LIGHT_NM:
                objects.append(self._station(v, r))
        for sp in world.spawners:
            if hasattr(sp, "periscope_view"):
                for type_, d in sp.periscope_view(world, self.rng, boat=self.own):
                    if obj := _view_object(type_, d):
                        objects.append(obj)
        self._events = [(until, o) for until, o in self._events if until >= now]
        objects += [o for _, o in self._events]
        self.game.bus.publish(BridgeSighted(now, PeriscopePicture(
            now, day, vis, self.own.state.course, "brygga", tuple(objects), None, self._ice(),
            self._land(vis), **sky_of(light, world.env),
            sea_state=world.env.sea_state)))

    # --- land, händelser och torpedspår ------------------------------------------------
    def _seen_at(self, x: float, y: float, key: str | None) -> tuple[float, float]:
        """Bäring och avstånd med ögat till en punkt. Med nyckel hålls bedömningen en
        minut (något som rör sig); utan dras den en gång (en händelse)."""
        o = self.own.state
        if key is None:
            g = self.rng.gauss
            j = Judgement(self.now, g(0, 1), g(0, 1), g(0, 1), 0.0, 0.0)
        else:
            j, _ = self._judgement(key)
        r = distance(o.x, o.y, x, y)
        b = norm360(bearing_to(o.x, o.y, x, y) + j.bearing * BEARING_SIGMA)
        return b, max(0.02, r * (1 + j.range_rel * RANGE_REL_SIGMA) + j.range_abs * RANGE_ABS_SIGMA)

    def _land(self, reach: float) -> tuple[LandBearing, ...]:
        """Stranden i varje riktning ut till sikten (landet är högre än horisonten)."""
        o = self.own.state
        shore = shore_ranges(self.world.env.seabed, o.x, o.y, reach)
        if not shore:
            return ()
        t, f = self._land_f
        if self.now - t >= JUDGE_EVERY_S:
            f = 1 + self.rng.gauss(0, RANGE_REL_SIGMA)
            self._land_f = (self.now, f)
        out = [LandBearing(b, max(0.05, r * f)) for b, r in shore]
        if out:
            near = min(out, key=lambda lb: lb.range_nm)
            if self._call_out("land"):
                self.say("bridge.land", {"bearing": near.bearing, "range": near.range_nm},
                         kind="contact", quality=Quality.GOD)
        return tuple(out)

    def _watch_events(self) -> bool:
        """Plask, vattenpelare och träffar (`lookout.visible_events`). Sant om något nytt syntes."""
        now = self.now
        new = False
        for ev in visible_events(self.world, self.own, EYE_BRIDGE_M):
            b, r_meas = self._seen_at(ev.x, ev.y, None)
            label = {"splash": "plask", "column": "vattenpelare", "hit": "explosion"}[ev.kind]
            detail = "kärnladdning" if ev.nuclear else ("övning" if ev.practice else "")
            o = SightedObject(ev.kind, label, b, r_meas, range_quality(r_meas, RANGE_REL_SIGMA * r_meas),
                              detail=detail, seen_t=now)
            self._events.append((now + EVENT_S[ev.kind], o))
            self.game.bus.publish(EventSighted(now, ev.kind, b, r_meas, ev.practice, "brygga"))
            new = True
            if ev.kind == "column" and self._call_out("column"):
                self.say("bridge.column", {"bearing": b, "range": r_meas, "practice": ev.practice},
                         kind="contact", alarm=not ev.practice)
            elif ev.kind == "hit":
                self.say("bridge.hit", {"bearing": b, "range": r_meas, "nuclear": ev.nuclear},
                         kind="contact", alarm=True)
        return new

    def _watch_guns(self) -> None:
        """Jagarens kanoner och signallampa (`enemy.DestroyerAI._against_surfaced`): nedslagen kring oss, eller lampan
        från fartyget som följer oss."""
        o = self.own.state
        for em in self.world.emissions:
            shell = em.kind == "shell" and distance(o.x, o.y, em.x, em.y) <= SHELL_NEAR_NM
            if not shell and (em.kind != "lamp" or em.target != self.own.id):   # lampan är riktad: en annan båts är inte vår
                continue
            v = next((c for c in self.world.contacts if c.id == em.source_id), None)
            if v is None or self.world.true_range(v, boat=self.own) > self.world.env.visibility_nm(self.now):
                continue
            desig = self.game.station(SonarRoom).sensor.designate(v.id)
            b, r = self._seen_at(v.state.x, v.state.y, v.id)
            if not shell:
                self.game.bus.publish(LampSeen(self.now, desig))
                self._lamps = tuple(x for x in self._lamps if x[0] != desig) + ((desig, self.now),)
                if self._call_out(f"lamp{desig}"):
                    self.say("bridge.lamp", {"designation": desig, "bearing": b, "range": r}, kind="contact")
                continue
            self.game.bus.publish(HuntSigns(self.now, "guns"))
            off = distance(o.x, o.y, em.x, em.y) * NM_IN_M
            hit = em.hit and em.target == self.own.id       # inte ur läget: båten har rört sig sedan skottet
            if hit or self.now - self._shells_t >= SHELL_SAY_S:
                self.say("bridge.shells", {"designation": desig, "bearing": b, "range": r,
                                           "again": self.now - self._shells_t <= RESIGHT_S,
                                           "off": None if hit else max(50, round(off / 50) * 50)},
                         kind="contact", alarm=True)
                self._shells_t = self.now
            self._suggest_dive("bridge_dive_guns", f"{desig} skjuter mot oss.", 60)

    def _suggest_dive(self, key: str, reason: str, cooldown: int = 300) -> None:
        self.note("close")
        if (d := self.down_depth(DIVE_DEPTH)) is not None:
            self.suggest(key, "bridge.suggest.dive", {"reason": reason, "depth": d}, order=f"djup {d}",
                         cooldown=cooldown, alarm=True, alarm_backoff=True, level=Level.ESCAPE)

    def _wake(self, t) -> SightedObject | None:
        """Spåret efter en ångtorped (inte den eldrivna) på nära håll i dagsljus."""
        if t.spec.key == "SET-53" or getattr(t, "done", False):
            return None
        r = self.world.true_range(t, boat=self.own)
        if r > WAKE_NM:
            return None
        b, r_meas = self._seen_at(t.state.x, t.state.y, t.id)
        course = t.state.course
        return SightedObject("wake", "torpedspår", b, r_meas, range_quality(r_meas, 0.15 * r_meas),
                             aob=angle_on_bow(b, course), course=course, seen_t=self.now)

    def _ice(self) -> tuple[IceBearing, ...]:
        view = ice_view(self.world, boat=self.own)
        t, f = self._ice_f
        if self.now - t >= JUDGE_EVERY_S or len(f) != len(view):
            f = [self.rng.uniform(0.85, 1.15) for _ in view]
            self._ice_f = (self.now, f)
        return tuple(IceBearing(b, None if e is None else e * k, ridged)
                     for (b, e, ridged), k in zip(view, f))

    def _ship(self, v, r: float, light) -> SightedObject:
        world = self.world
        desig = self.game.station(SonarRoom).sensor.designate(v.id)
        j, fresh = self._judgement(v.id)
        full = SIGHTED.get(v.kind, ("ytfartyg", "fartyg"))[0]
        day = light.phase == "dag"
        sil = light.silhouette(world.true_bearing(v, boat=self.own))     # siluett, eller bara lanternor
        kind, short = ship_type(self.game.knowledge, v, desig, sil)      # det utkiken kan säga, inte sanningen
        sea = world.env.sea_state
        part = visible_part(v.kind, r, EYE_BRIDGE_M, wave_height_m(sea)) if sil else "ljus"
        c_sig = AOB_SIGMA[part] if day or not sil else min(AOB_SIGMA["mastoppar"],
                                                           AOB_SIGMA[part] * TWILIGHT_AOB_F)
        f = sea_sigma_f(sea)                              # grov sjö: sämre bedömning
        c_sig = min(c_sig * f, 60.0)
        known = sil and light.daylight                    # klassning god ur siluetten
        typed = sil or v.kind == PHOTO_TARGET_KIND        # typen syns, som i rapporten (ship_type)
        bearing = norm360(world.true_bearing(v, boat=self.own) + j.bearing * BEARING_SIGMA)
        rel, ab = BINOC_RANGE_REL * f, BINOC_RANGE_ABS * f
        r_meas = max(0.05, r * (1 + j.range_rel * rel) + j.range_abs * ab)
        r_sig = rel * r_meas + ab                         # utkiken vet bara sitt mätta avstånd
        course = norm360(v.state.course + j.course * c_sig)
        speed = max(0, round(v.state.speed + j.speed * SPEED_SIGMA))
        moored = v.kind == "moored"     # ankarkulan, ankarljusen: det ligger still, ingen kurs att säga
        if moored:
            speed = 0
        aob = angle_on_bow(bearing, course)
        ls = () if day or v.kind in MAST_KINDS else lights(aob)
        if fresh:
            self._plot(desig, full if typed else "ytfartyg", typed, known, bearing, r_meas, r_sig,
                       None if moored else course, c_sig, speed)
        if self._call_out(v.id):
            self._sweep_calls.add("bridge.contact", {"designation": desig, "label": short, "bearing": bearing,
                                                     "range": r_meas, "visible": part,
                                                     "course": None if moored else course,
                                                     "speed": speed, "lights": list(ls)},
                                  kind="contact", quality=range_quality(r_meas, r_sig))
            if v.kind == "merchant" and sil:
                self.game.station(OfficerStation).see_flag(v, desig, bearing, r)
        self._lamp_sighted(desig, kind, bearing, r_meas)          # det utkiken ser, aldrig `v.kind`
        warship = kind in ("destroyer", "patrol")
        if warship and sil and abs(aob) <= CLOSING_AOB and speed >= CLOSING_KN:
            if self._call_out(f"closing{v.id}"):
                self.say("bridge.closing", {"designation": desig, "bearing": bearing, "range": r_meas, "speed": speed},
                         kind="contact", alarm=True)
                self._suggest_dive("bridge_dive", f"{desig} är på väg mot oss.")
        if warship and r_meas < CLOSE_NM and not any(x == desig and self.now - t <= FOLLOWED_S for x, t in self._lamps):
            self._suggest_dive("bridge_dive", f"{desig} är nära, cirka {nm(r_meas)} sjömil.")
        return SightedObject(kind, short, bearing, r_meas, range_quality(r_meas, r_sig),
                             designation=desig, visible=part, aob=aob,
                             aob_quality=aob_quality(c_sig), course=course, speed=speed,
                             lights=ls, seen_t=self.now)

    def _plot(self, desig: str, label: str, typed: bool, day: bool, bearing: float, r_meas: float,
              r_sig: float, course: float | None, c_sig: float, speed: float) -> None:
        """En observation till plottet: bäring, avstånd, kurs och fart med utkikens σ."""
        bus, now = self.game.bus, self.now
        plot_type(self, desig, bearing, label, typed, day)
        ex, ey = self.game.own_position_estimate()
        bus.publish(BearingObserved(now, BearingObs(
            now, bearing, BEARING_SIGMA, ex, ey, self.own.state.course, designation=desig,
            range_nm=r_meas, range_sigma=r_sig, source="brygga", course_obs=course,
            course_sigma=c_sig, speed_obs=speed, speed_sigma=SPEED_SIGMA)))

    def _aircraft(self, v, r: float) -> SightedObject:
        world = self.world
        j, _ = self._judgement(v.id)
        bearing = norm360(world.true_bearing(v, boat=self.own) + j.bearing * 2.0)
        r_meas = max(0.2, r * (1 + 0.2 * j.range_rel))
        low = v.altitude < 150
        if self._call_out(v.id):
            self.say("bridge.aircraft", {"bearing": bearing, "range": r_meas, "low": low},
                     kind="contact", alarm=True)
        self.note("air")
        if (d := self.down_depth(DIVE_DEPTH)) is not None:
            self.suggest("bridge_dive_air", "bridge.suggest.dive",
                         {"reason": "Flygplan i sikte.", "depth": d},
                         order=f"djup {d}", cooldown=300, alarm=True, level=Level.ESCAPE)
        return SightedObject("aircraft", "flygplan", bearing, r_meas, Quality.OSAKER,
                             detail="lågt" if low else "")

    def _station(self, v, r: float) -> SightedObject:
        world = self.world
        j, fresh = self._judgement(v.id)
        bearing = norm360(world.true_bearing(v, boat=self.own) + j.bearing * BEARING_SIGMA)
        r_sig = 0.1 * r + 0.03
        r_meas = max(0.05, r + j.range_rel * r_sig)
        if fresh:
            ex, ey = self.game.own_position_estimate()
            dx, dy = velocity(bearing, r_meas * 3600)      # en timme i r_meas knop = r_meas nm
            self.game.bus.publish(PositionReported(self.now, "Nord-7", ex + dx, ey + dy,
                                                   0.1 * r_meas + 0.05, self.now, "brygga"))
        if self._call_out(v.id):
            self.say("bridge.station", {"bearing": bearing, "range": r_meas}, kind="contact",
                     quality=Quality.GOD, alarm=True)
        return SightedObject("station", "drivstation", bearing, r_meas,
                             range_quality(r_meas, r_sig), lights=("ljus",))
