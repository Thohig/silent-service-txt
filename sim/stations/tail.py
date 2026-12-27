"""Vakthavande i Svansen (9.6): en amerikansk atomubåt följer oss i vårt eget kölvatten, och staben vill att vi skakar av den.

Skrovet och skruven skymmer akterut, så vi hör den inte medan vi går rakt fram, och den följer ljudet av vår turbin. Vakthavande
föreslår därför en gir åt sidan på smygmotorn: den tar kölvattnet ur döda sektorn och tystar oss på samma gång. Har den kommit
efter hörs den; annars en andra gir efter `SECOND_S`, för den kan ligga i den nya döda sektorn. Hör vi den, bort tvärs dess bäring.

**Fria** är vi när vi smugit utan avbrott så länge (`FREE_S`, i krig `FREE_WAR_S`: den söker längre då) utan att höra den och
utan jakttecken, och girat under tiden. Allt ur kunskapen. Staben räknar uppdraget som löst på vakthavandes besked
(`mission["shaken"]`, `norska.py`), så de kan aldrig tycka olika. Om den hade oss ändå vet ingen ombord.

**En jagare på väg mot oss** (UT10, bara i världens hav): sonar föreslår inte skiktet under uppdraget (`SonarRoom._layer_unwanted`), och utan ett
ord om det trodde kaptenen att ingen sett den. Vakthavande säger en gång per jagare varför vi ligger kvar och vad det kostar att gå ned, och föreslår
inget: valet är kaptenens. Har den oss gäller jaktens råd som vanligt."""
from __future__ import annotations

from collections.abc import Iterable

from ..advice import Level
from .. import phrases
from .. import russian as R
from ..duellen import TAIL
from ..events import TasksOrdered
from ..fmt import fmt_course, nm
from ..geo import angle_diff, norm360
from ..reports import Quality

SNEAK_KN = 3                    # så fort föreslås vi smyga …
QUIET_KN = 4.0                  # … och så fort räknas som tyst, på smygmotorn
SNEAK_DEPTH = 50                # över skiktet: där hör en ubåt på djupet oss sämst
DEPTH_OFF_M = 15.0
TURN_DEG = 100.0                # girens storlek: kölvattnet ut ur döda sektorn, och bort från vår gamla väg
TURNED_DEG = 45.0               # så långt måste vi ha girat för att ha lyssnat i vårt eget kölvatten
SECOND_S = 10 * 60
UNKNOWN = "okänd kontakt"       # `ContactTrack.classification` innan sonar vet
HEARD_S = 60 * 60               # så länge minns vi åt vilket håll vi hörde den: nästa gir går inte dit
AWAY_DEG = 60.0                 # hörs den: närmare dess bäring än så är vår kurs inte undan
FREE_S = 20 * 60
FREE_WAR_S = 35 * 60
SUGGEST_S = 5 * 60
AWAY_EVERY_S = 10 * 60
PLAN = "off.suggest.tail"       # `follows`: smyget, nästa gir och kursen undan är en plan
DESTROYER_NM, DESTROYER_S = 5, 60     # utan lösning: en jagare vars pingar är så starka (`PING_RANGE_DB`), nyss hörda, är på väg in
RENAMED_S, RENAMED_DEG = 15 * 60, 40.0      # tappade plottet jagaren vi sagt, och kommer en ny beteckning så snart och åt samma håll: samma jagare
UNHEEDED_MAX_S = 2 * 3600        # längsta väntan mellan förslag som kaptenen inte följer

PHRASES = {
    "off.suggest.tail_sneak": lambda d: "Kapten, vakthavande. "
    + ("Ubåten akterut följer ljudet av vår turbin. " if d["turbine"] else "Vi måste gå tystare för att bli av med ubåten akterut. ")
    + "Föreslår att vi girar ut ur vårt eget kölvatten och smyger: "
    + (f"kurs {fmt_course(d['course'])}, " if d.get("course") is not None else "") + "smygmotor, "
    + (f"djup {d['depth']}, " if d.get("depth") else "") + f"fart {d['speed']}. Då hör sonar vad som kommer efter oss.",
    "off.suggest.tail_turn": lambda d: "Kapten, vakthavande. " + (
        f"Det är {d['minutes']} minuter sedan vi hörde ubåten, och vi går samma kurs." if d.get("heard") else
        f"{d['minutes']} minuter på den här kursen, och ingen ubåt hörd.") + " Den kan "
    f"ligga akterut igen. Föreslår kurs {fmt_course(d['course'])}, så lyssnar vi där också.",
    "off.suggest.tail_away": lambda d: f"Kapten, vakthavande. {d['designation']} i bäring {fmt_course(d['bearing'])} kan vara skuggaren. "
    f"Föreslår kurs {fmt_course(d['course'])}, bort från den, och tyst.",
    "off.tail_free": lambda d: "Kapten, vakthavande. " + (
        f"Vi har inte hört skuggaren på {d['minutes']} minuter." if d["heard"] else
        f"Vi har smugit i {d['minutes']} minuter och lyssnat akterut utan att höra någon.")
    + " Jag bedömer att vi är fria. Uppgiften är löst.",
    "off.tail_destroyer": lambda d: f"Kapten, vakthavande. Jagaren {d['designation']} "
    + (f"pingar starkt, den är troligen inom {d['within']} sjömil" if d.get("range") is None else
       f"är på väg mot oss, cirka {nm(d['range'])} sjömil ({Quality(d['sol']).label} lösning)")
    + (f". Vi ligger kvar över språngskiktet för uppgiftens skull: på {d['now']} meter hör ubåten akterut oss sämst, men jagarens sonar når oss här. "
       if d["sneak"] else ". Vi är över språngskiktet, och där når jagarens sonar oss. ") +
    f"Djup {d['depth']} är under skiktet. Där når jagaren oss sämre, men ubåten hör oss bättre, och vi kan få svårare att bli av med den.",
}
phrases.register(PHRASES)

_OFF = f"{R.CAPTAIN}, вахтенный офицер."
_MIN = ("минуту", "минуты", "минут")
RU_PHRASES = {
    "off.suggest.tail_sneak": lambda d: f"{_OFF} За кормой возможна американская лодка. Предлагаю отвернуть и идти на малошумном ходу"
    + (f", курс {R.course(d['course'])}" if d.get("course") is not None else "") + ".",
    "off.suggest.tail_turn": lambda d: f"{_OFF} Лодку не слышим, она может быть за кормой. Предлагаю курс {R.course(d['course'])}, "
    "прослушаем и там.",
    "off.suggest.tail_away": lambda d: f"{_OFF} {R.contact(d['designation']).capitalize()}, пеленг {R.course(d['bearing'])}, возможно, "
    f"следит за нами. Предлагаю отойти, курс {R.course(d['course'])}.",
    "off.tail_free": lambda d: f"{_OFF} Лодку не слышим {R.count(d['minutes'], _MIN)}. Считаю, что мы оторвались. Задание выполнено.",
    "off.tail_destroyer": lambda d: f"{_OFF} Эсминец, {R.contact(d['designation'])}, "
    + ("близко, работает активным" if d.get("range") is None else f"идёт на нас, решение {R.QUALITY_RU[d['sol']]}")
    + (". Мы над слоем скачка из-за задания. " if d["sneak"] else ". Мы над слоем скачка. ") + "Под слоем эсминцу труднее, но лодке за кормой легче нас слышать.",
}
phrases.register_ru(RU_PHRASES)


def _submarine(classification: str) -> bool:
    return any(w in classification for w in ("ubåt", "undervatten")) and "ytläge" not in classification


class TailMixin:
    """Del av `OfficerStation`."""
    # i klassen: ett hav sparat före 9.6 har dem inte
    _tail_noisy_t = -1              # senast vi gick för högt
    _tail_leg: tuple[int, float] | None = None      # sedan när, och vilken kurs, vi går nu
    _tail_turned_t = -1             # senast vi girade minst `TURNED_DEG`

    # (ordern, jagarna vi sagt till om: beteckningen, när plottet senast höll den, bäringen då)
    _tail_told: tuple[int, tuple[tuple[str, int, float], ...]] | None = None
    _unheeded: tuple[int, dict[str, int]] | None = None     # (ordern, förslag → gånger givet utan att vi gjort så)

    def _suggest_task(self, key: str, type_: str, data: dict, order: str, cooldown: int, *, level: Level, follows: str) -> None:
        """Ett förslag i uppdraget. Går kaptenen sin egen väg, med eller utan ett nej, dubblas väntan för varje gång: `suggest` glesar
        bara ut det som inte besvarats alls. `_heeded` börjar om när vi gjort som förslaget sa."""
        t = self.game.knowledge.order_tasks_t
        if self._unheeded is None or self._unheeded[0] != t:
            self._unheeded = (t, {})
        n = self._unheeded[1].get(key, 0)
        if self.suggest(key, type_, data, order=order, cooldown=min(cooldown * 2 ** n, max(cooldown, UNHEEDED_MAX_S)),
                        level=level, follows=follows):
            self._unheeded[1][key] = n + 1

    def _heeded(self, key: str) -> None:
        if self._unheeded is not None:
            self._unheeded[1].pop(key, None)

    def _tail_watch(self) -> None:
        k, now, s = self.game.knowledge, self.now, self.own.state
        if TAIL not in k.order_tasks:
            return
        self._tail_held()
        if self._tail_noisy_t < k.order_tasks_t:            # ny order: börja om
            self._tail_noisy_t, self._tail_leg, self._tail_turned_t = k.order_tasks_t, None, -1
        creeping = self.own.sys.propulsion != "turbine"
        quiet = creeping and max(s.speed, s.ordered_speed) <= QUIET_KN
        if not quiet:
            self._tail_noisy_t = now
        if self._tail_leg is None or abs(angle_diff(s.course, self._tail_leg[1])) > TURNED_DEG:
            if self._tail_leg is not None:
                self._tail_turned_t = now
            self._tail_leg = (now, s.course)
            self._heeded("tail_turn")
            self._heeded("tail_away")
        subs = [t for t in k.tracks.values() if _submarine(t.classification) and not t.friendly and not t.sunk and t.observations
                and t.observations[-1].t >= k.order_tasks_t]
        heard_t = max((now if t.held else t.observations[-1].t for t in subs), default=-1)
        quiet_since = max(self._tail_noisy_t, heard_t, k.hunt_t)
        if now - quiet_since >= (FREE_WAR_S if k.at_war()[0] else FREE_S) and self._tail_turned_t >= k.order_tasks_t:
            self._log_shaken()
            self.say("off.tail_free", {"minutes": (now - quiet_since) // 60, "heard": heard_t >= 0})
            self.game.bus.publish(TasksOrdered(now, ("patrull",), "vakthavande"))
            return
        if k.hunted(now) or k.torpedo_alarm(now):
            if self._tail_told is not None:
                self._tail_renamed(self._destroyers_coming())       # tappad och funnen igen mitt i jakten: ännu samma jagare
            return                          # då gäller besättningens vanliga undanmanövrar
        self._tail_destroyer(quiet)
        if not quiet:
            self._suggest_sneak(turbine=not creeping)
            return
        self._heeded("tail_sneak")
        near = min((t for t in subs if t.held), key=lambda t: abs(angle_diff(t.last_bearing, s.ordered_course)), default=None)
        if near is not None:
            off = abs(angle_diff(near.last_bearing, s.ordered_course))
            course = self._tail_course(near.last_bearing, 120.0) if off < AWAY_DEG else None
            if course is not None:
                self._suggest_task("tail_away", "off.suggest.tail_away", {"designation": near.designation, "bearing": near.last_bearing,
                                                                     "course": course}, order=f"kurs {course:03d}", cooldown=AWAY_EVERY_S,
                             level=Level.ESCAPE, follows=PLAN)
        elif now - (alone_t := max(self._tail_leg[0], heard_t)) >= SECOND_S and \
                (course := self._tail_course(s.course, TURN_DEG, self._tail_heard(subs))) is not None:
            # hörde vi den nyss gäller kursen undan den: "35 minuter, och ingen ubåt hörd" kom fem minuter efter den, med en gir tillbaka mot den
            self._suggest_task("tail_turn", "off.suggest.tail_turn", {"minutes": (now - alone_t) // 60, "course": course, **({"heard": True} if heard_t > self._tail_leg[0] else {})},
                         order=f"kurs {course:03d}", cooldown=SECOND_S, level=self._tail_level(), follows=PLAN)

    def _tail_destroyer(self, quiet: bool) -> None:
        """En jagare närmar sig medan uppdraget håller oss över skiktet: säg det, och vad det kostar att gå ned. En gång per jagare."""
        k, sonar, s = self.game.knowledge, self._sonar(), self.own.state
        layer = sonar.layer_depth()
        if not self.in_world or layer is None or max(s.depth, s.ordered_depth) >= layer:
            return
        t0, told = self._tail_told if self._tail_told is not None and self._tail_told[0] == k.order_tasks_t else (k.order_tasks_t, ())
        coming = self._destroyers_coming()
        for name in sonar.pingers_within(DESTROYER_NM, DESTROYER_S):
            tr = k.track(name)
            if tr is not None and "jagare" in tr.classification and tr.threat and not tr.friendly:
                coming.setdefault(name, None)
        new = next(iter(self._tail_renamed(coming)), None)
        told = self._tail_told[1] if told else ()
        depth = sonar._below_layer(layer) if new is not None else None
        if depth is None:                       # ingen ny, eller inget djup under skiktet här: då finns inget val
            return
        self._tail_told = (t0, (*told, (new, self.now, k.track(new).last_bearing)))
        r, q = coming[new] or (None, None)
        self.say("off.tail_destroyer", {"designation": new, "range": None if r is None else round(r, 1), "sol": q, "within": DESTROYER_NM,
                                        "sneak": quiet and abs(s.ordered_depth - SNEAK_DEPTH) <= DEPTH_OFF_M,
                                        "now": round(s.ordered_depth), "depth": round(depth)}, quality=None if q is None else Quality(q))

    def _tail_held(self) -> None:
        """När plottet senast höll jagarna vi sagt, och bäringen då: också medan de har oss, annars glöms de under en lång jakt."""
        if self._tail_told is not None and self._tail_told[1]:
            k = self.game.knowledge
            self._tail_told = (self._tail_told[0], tuple(
                (n, self.now, tr.last_bearing) if (tr := k.track(n)) is not None and tr.held and tr.last_bearing is not None else (n, t, b)
                for n, t, b in self._tail_told[1]))

    def _tail_renamed(self, coming: Iterable[str]) -> list[str]:
        """Jagarna i `coming` som vi inte sagt i den här ordern. En vi sagt, tappad och funnen igen, får sin nya beteckning."""
        if self._tail_told is None or self._tail_told[0] != self.game.knowledge.order_tasks_t:
            return list(coming)
        t0, told = self._tail_told
        new = [n for n in coming if n not in [name for name, _, _ in told]]
        for n in list(new):
            if (old := self._renamed(n, told)) is not None:
                told = tuple((n, t, b) if name == old else (name, t, b) for name, t, b in told)
                new.remove(n)
        self._tail_told = (t0, told)
        return new

    def _renamed(self, name: str, told: tuple[tuple[str, int, float], ...]) -> str | None:
        """Jagaren vi redan sagt, som plottet nyss tappade åt samma håll: den som `name` troligen är. Hålls den än är de två."""
        k = self.game.knowledge
        b = k.track(name).last_bearing
        return next((n for n, t, at in told if self.now > t and self.now - t <= RENAMED_S and None not in (b, at)
                     and abs(angle_diff(b, at)) <= RENAMED_DEG), None)

    def _destroyers_coming(self) -> dict[str, tuple[float, int] | None]:
        """Jagarna som plottet räknar som på väg mot oss (beredskapens regel, `alert.py`): avståndet nu och lösningens kvalitet."""
        k, out = self.game.knowledge, {}
        for _, _, why, d in self._plot_threats():
            tr = k.track(d["designation"])
            if why == "destroyer" and "jagare" in tr.classification and (found := self._usable(tr)) is not None:
                out[tr.designation] = self._placed(found[0])[2], d["sol"]
        return out

    def _tail_level(self) -> Level:
        """I krig anfaller den om den får ha oss: då är det att undkomma, annars uppdraget."""
        return Level.ESCAPE if self.game.knowledge.at_war()[0] else Level.MISSION

    def _suggest_sneak(self, turbine: bool) -> None:
        s = self.own.state
        course = self._tail_course(s.course, TURN_DEG) if self._tail_turned_t < self.game.knowledge.order_tasks_t else None
        depth = self.dive_depth(SNEAK_DEPTH) if abs(s.ordered_depth - SNEAK_DEPTH) > DEPTH_OFF_M else None
        order = ", ".join([*([f"kurs {course:03d}"] if course is not None else []), "smygmotor",
                           *([f"djup {depth}"] if depth is not None else []), f"fart {SNEAK_KN}"])
        self._suggest_task("tail_sneak", "off.suggest.tail_sneak",
                     {"turbine": turbine, "course": course, "depth": depth, "speed": SNEAK_KN}, order=order, cooldown=SUGGEST_S,
                     level=self._tail_level(), follows=PLAN)

    def _tail_heard(self, subs: list) -> float | None:
        """Bäringen till ubåten vi hörde senast, om det var inom `HEARD_S`; annars till den nyaste kontakten som sonar hör men inte vet vad det är:
        den kan vara skuggaren (norska krig frö 501: giren gick 11 grader från S-7, och två minuter senare var det S-7)."""
        t, b = max(((t.observations[-1].t, t.last_bearing) for t in subs), default=(-HEARD_S, None))
        if self.now - t < HEARD_S:
            return b
        unknown = [t for t in self.game.knowledge.tracks.values()
                   if t.held and t.last_bearing is not None and t.classification == UNKNOWN and not t.friendly and not t.sunk]
        return max(unknown, key=lambda t: t.first_t).last_bearing if unknown else None

    def _tail_course(self, from_deg: float, off: float, heard: float | None = None) -> int | None:
        """`off` grader från en riktning, åt det håll som är närmast vår kurs och fritt på kortet; heard: helst inte mot den bäringen."""
        from .navigation import NavigationStation
        nav, cur = self.game.station(NavigationStation), self.own.state.course
        ways = sorted((round(norm360(from_deg + o)) % 360 for o in (off, -off)),
                      key=lambda c: (heard is not None and abs(angle_diff(c, heard)) < AWAY_DEG, abs(angle_diff(c, cur))))
        return next((c for c in ways if nav.course_safe(c)), None)
