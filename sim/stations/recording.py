"""Inspelningen: sonarrummet spelar in en Polarisbåt på band (Clyde).

Del av SonarRoom (sonar_room.py). Bara när ordern kräver en inspelning ("inspelning" i
`Knowledge.order_tasks`). Bandspelaren går när en kontakt klassad som Polarisbåt hörs med gott
ljud (`RECORD_SE` över tröskeln, ur sonarens egna bäringar); efter `RECORD_S` sekunder med gott
ljud är inspelningen klar. Sonar säger när bandet börjar gå, halvvägs, när ljudet blir för svagt
och när det är klart. Den klara inspelningen antecknas i `World.mission["recorded"]` (sanningens
id, för uppdragsmålet `RecordGoal`); rapporterna nämner bara beteckningen.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import GROUND, Level
from ..fmt import minutes
from .. import phrases
from .. import russian as R
from ..events import RecordingMade
import math

from .. import acoustics
from ..geo import angle_diff, norm360
from ..reports import Quality

RECORD_SE = 8.0            # dB över tröskeln: gott nog för bandet
RECORD_S = 600             # så länge med gott ljud för en användbar inspelning
RECORD_STEP_S = 5
RECORD_FRESH_S = 12        # en bäring så här gammal räknas
WEAK_AFTER_S = 60          # utan gott ljud så länge (med något på bandet): säg det
WEAK_REPEAT_S = 300
HELD_BEFORE_SUGGEST_S = 60  # kontakten hållen så länge innan sonar föreslår att gå mot den
LISTEN_DEPTH_M = 40         # över skiktet
CLOSE_SPEED_KN = 5          # smygmotorns bästa
OUTRUN_REPEAT_S = 900       # "vi hinner inte ikapp" högst så ofta per kontakt


def _left_ru(n: float) -> str:
    """'осталась 1 минута', 'осталось 5 минут': verbet följer talet."""
    words = R.count(n, R.MINUTE)
    return f"{'осталась' if R.plural(int(round(n)), R.MINUTE) == 'минута' else 'осталось'} {words}"
MEET_LEAD_DEG = 60.0        # mot dess väg: så långt åt det håll målet korsar
CLOSE_MIN_KN = 1.0          # så mycket måste avståndet minska (knop) för att det ska vara värt att gå mot den
RECORD_CLASS = "Polaris"
BAFFLE_MARGIN_DEG = 10.0    # ... och så här långt utanför döda sektorn räknas som akterut


@dataclass
class _Tape:
    seconds: int = 0
    started: int = -10**9       # när bandet började gå (sonars nej till masterna gäller högst RECORD_S därifrån)
    last_good: int = -10**9
    half_said: bool = False
    weak_said: int = -10**9
    done: bool = False


PHRASES = {
    "sonar.record.start": lambda d: f"Kapten, sonar. Bandspelaren går på {d['designation']}, "
    f"Polarisbåten. Vi behöver {d['minutes']} minuter med gott ljud.",
    "sonar.record.half": lambda d: f"Halva inspelningen av {d['designation']} på bandet, "
    f"{minutes(d['left'])} kvar.",
    "sonar.record.weak": lambda d: f"Kapten, sonar. {d['designation']} är för svag för bandet. "
    f"{minutes(d['minutes'])} av {d['need']} inspelade. Vi måste närmare, eller låta den komma till oss.",
    "sonar.suggest.record_up": lambda d: f"Kapten, sonar. Under skiktet hör vi {d['designation']} "
    f"för svagt för bandet. Föreslår djup {d['depth']}, över skiktet.",
    "sonar.suggest.record_close": lambda d: f"Kapten, sonar. {d['designation']} "
    + ("ligger akterut, där skymmer skrovet och skruven bandet. Sista bäringen" if d.get("astern")
       else "ligger på gränsen för bandet, ljudet svajar, bäring" if d.get("marginal")
       else "är för svag för bandet, bäring") + f" {d['bearing']:03d}. Föreslår kurs "
    f"{d.get('course', d['bearing']):03d} och fart {d['speed']} "
    + (("för att möta den där den går fram" if d.get("meet") else "för att skära av den")
       + f", plottet har den på kurs {d['target_course']:03d} i {d['target_speed']} knop."
       if d.get("lead") else "mot den."),
    "sonar.record.outrun": lambda d: f"Kapten, sonar. {d['designation']} är för svag för bandet, och "
    f"plottet har den på kurs {d['target_course']:03d} i {d['target_speed']} knop, bort från oss: under "
    "kavitationsfarten hinner vi inte ikapp. Bandet får vänta tills den vänder eller kommer tillbaka.",
    "sonar.record.done": lambda d: f"Kapten, sonar! Inspelningen av {d['designation']} är klar: "
    f"{minutes(d['minutes'])} med gott ljud, skruven och maskinen hörs tydligt.",
}
phrases.register(PHRASES)

RU_PHRASES = {
    "sonar.record.start": lambda d: f"{R.CAPTAIN}, акустик. Магнитофон включён, "
    f"{R.contact(d['designation'])}.",
    "sonar.record.half": lambda d: f"Половина записи, {_left_ru(d['left'])}.",
    "sonar.record.weak": lambda d: f"{R.CAPTAIN}, акустик. Сигнал слабый для записи.",
    "sonar.suggest.record_up": lambda d: f"{R.CAPTAIN}, акустик. Под слоем слышно слабо. "
    f"Предлагаю глубину {R.count(d['depth'], R.METER)}.",
    "sonar.suggest.record_close": lambda d: f"{R.CAPTAIN}, акустик. Сигнал слабый. Предлагаю курс "
    f"{R.course(d.get('course', d['bearing']))}, ход {R.count(d['speed'], R.KNOT)}.",
    "sonar.record.outrun": lambda d: f"{R.CAPTAIN}, акустик. Сигнал слабый, цель уходит, догнать не успеем.",
    "sonar.record.done": lambda d: f"{R.CAPTAIN}, акустик! Запись готова, "
    f"{R.count(d['minutes'], R.MINUTE)}.",
}
phrases.register_ru(RU_PHRASES)


# kursen mot målet prövas mot kortet (`_course_safe`) och följer målet: den väntar inte på grundet vi rundat
NEXT = (*GROUND, "sonar.suggest.record", "nav.suggest.record", "nav.suggest.task")


class RecordingMixin:
    """Del av SonarRoom: bandspelaren."""

    def _recording_init(self) -> None:
        self._tapes: dict[str, _Tape] = {}
        self._outrun_said: dict[str, int] = {}

    def recorded_s(self, designation: str) -> int:
        t = self._tapes.get(designation)
        return t.seconds if t else 0

    def _recording_watch(self) -> None:
        k = self.game.knowledge
        if "inspelning" not in k.order_tasks or self.now % RECORD_STEP_S:
            return
        for tr in k.tracks.values():
            if not tr.held or RECORD_CLASS not in tr.classification:
                continue
            tape = self._tapes.setdefault(tr.designation, _Tape())
            if tape.done:
                continue
            obs = [o for o in tr.observations if o.source == "sonar" and
                   self.now - o.t <= RECORD_FRESH_S]
            good = bool(obs) and obs[-1].se >= RECORD_SE
            d = {"designation": tr.designation}
            if good:
                if tape.seconds == 0:
                    tape.started = self.now
                    self.say("sonar.record.start", {**d, "minutes": RECORD_S // 60}, kind="contact")
                tape.seconds += RECORD_STEP_S
                tape.last_good = self.now
                if tape.seconds >= RECORD_S:
                    tape.done = True
                    self.say("sonar.record.done", {**d, "minutes": RECORD_S // 60}, kind="contact")
                    self._mark_recorded(tr.designation)
                    self.game.bus.publish(RecordingMade(self.now, tr.designation))
                elif not tape.half_said and tape.seconds >= RECORD_S // 2:
                    tape.half_said = True
                    self.say("sonar.record.half",
                             {**d, "left": round((RECORD_S - tape.seconds) / 60)}, kind="info")
                continue
            # bandet går och ljudet svajar på gränsen: närmare hjälper, men inget "för svag" eller "hinner
            # inte ikapp" (clyde-in frö 11: det sades 18 s före "Halva inspelningen")
            self._suggest_closer(tr, obs, marginal=self.now - tape.last_good < WEAK_AFTER_S)
            if tape.seconds > 0 and self.now - tape.last_good >= WEAK_AFTER_S and \
                    self.now - tape.weak_said >= WEAK_REPEAT_S:
                tape.weak_said = self.now
                self.say("sonar.record.weak", {**d, "minutes": tape.seconds // 60,
                                               "need": RECORD_S // 60}, kind="info")

    def vetoes(self, order: str) -> bool:
        """Medan bandet går föreslår ingen periskopdjup eller en fix (handprovet 2026-12-20, clyde-in: navigatörens fix
        vid 22 min i 11 av 16 spel, radarn på periskopdjup drev oss under skiktet och bandet tappade ljudet; i frö 15
        stod det på 8 av 10 min). Högst RECORD_S från att bandet började gå; förslaget kommer igen efteråt."""
        return super().vetoes(order) or self._taping() and self._goes_up_for_masts(order)

    def _taping(self) -> bool:
        """Bandet går: gott ljud nyss på en inspelning som inte är klar, och inte längre än RECORD_S sedan den började."""
        return any(not t.done and t.seconds > 0 and self.now - t.last_good < WEAK_AFTER_S
                   and self.now - t.started <= RECORD_S for t in self._tapes.values())

    def _goes_up_for_masts(self, order: str) -> bool:
        """Tar ordern oss upp till periskopdjup, eller är det en fix i periskopet eller mot stjärnorna?"""
        from ..orders import split_orders
        from ..ownship import PERISCOPE_DEPTH
        from .navigation.common import SetDepth, StarFix, TakeFix
        ordered = self.own.state.ordered_depth
        for part in split_orders(order):
            o = self.game.registry.parse(part)
            if isinstance(o, (TakeFix, StarFix)):
                return True
            if isinstance(o, SetDepth) and 1 <= o.depth <= PERISCOPE_DEPTH + 1 and o.depth < ordered:
                return True
        return False

    def _course_safe(self, course: float) -> bool:
        """Inte mot kortets land eller grund (clyde-in frö 102: sonar föreslog kurs mot Polarisbåten in
        mot land och navigatören en gir bort, om och om igen)."""
        nav = self._navigator()
        return nav is None or nav.course_safe(course)

    def _suggest_closer(self, tr, obs, marginal: bool = False) -> None:
        """För svagt för bandet: över skiktet om vi är under det, annars mot kontakten (mot sista bäringen
        när den ligger akterut i döda sektorn och vi inte har någon färsk)."""
        k = self.game.knowledge
        if self.now - tr.first_t < HELD_BEFORE_SUGGEST_S or k.hunted(self.now) or \
                k.torpedo_alarm(self.now):
            return
        nav = self._navigator()
        coming = nav is not None and nav.expects_target()       # väntläget (9.4): målet är på väg till oss, vi ligger tyst
        st = self.own.state
        sol = tr.solution
        # "vi hinner inte ikapp" nyss och plottet har ingen lösning (har tappat den efter en manöver): ingen förföljelse
        # mot bäringen (handprovet 2026-12-20, clyde-in: 8 förslag "kurs mot den, fart 5" i 3 av 16 spel efter
        # repliken, medan avståndet växte 0,2–0,4 nm per 5 min). Med en lösning igen räknar avskärningen som förut.
        chase_ok = self.now - self._outrun_said.get(tr.designation, -10**9) >= OUTRUN_REPEAT_S or \
            sol is not None and sol.quality >= Quality.OSAKER
        if not obs:
            if not chase_ok or coming:
                return
            # ingen färsk bäring: ligger den akterut i döda sektorn går vi mot sista bäringen
            b = tr.last_bearing
            if b is None or abs(angle_diff(b, norm360(st.course + 180.0))) > \
                    self.own.baffle_deg + BAFFLE_MARGIN_DEG:
                return
            b = round(b) % 360
            if not self._course_safe(b):
                return
            self.suggest("record_close", "sonar.suggest.record_close",
                         {"designation": tr.designation, "bearing": b, "speed": CLOSE_SPEED_KN,
                          "astern": True, "marginal": marginal},
                         order=f"kurs {b:03d}, fart {CLOSE_SPEED_KN}", cooldown=300, level=Level.MISSION, follows=NEXT)
            return
        layer = self.layer_depth()
        d = {"designation": tr.designation, "marginal": marginal}
        if layer is not None and st.ordered_depth >= layer:
            self.suggest("record_up", "sonar.suggest.record_up", {**d, "depth": LISTEN_DEPTH_M},
                         order=f"djup {LISTEN_DEPTH_M}", cooldown=600, level=Level.MISSION, follows=NEXT)
            return
        if coming:
            return
        b = round(obs[-1].bearing) % 360
        if sol is not None and sol.quality >= Quality.OSAKER and sol.speed >= 1.0:
            # målet går: skär av det med förhåll i stället för att jaga bäringen (clyde-in, ja-boten:
            # "kurs mot den, fart 5" var femte minut efter en Polarisbåt i 10 knop, som drog ifrån)
            plan = self._intercept(b, sol.course, sol.speed)
            tgt = {"target_course": round(sol.course) % 360, "target_speed": round(sol.speed)}
            if plan is None:
                if marginal:
                    return      # bandet går ändå
                # går ifrån oss fortare än vi tyst kan gå: inget att föreslå, säg det en gång
                if self.now - self._outrun_said.get(tr.designation, -10**9) >= OUTRUN_REPEAT_S:
                    self._outrun_said[tr.designation] = self.now
                    self.say("sonar.record.outrun", {**d, **tgt}, kind="info")
                return
            course, speed, meet = plan
            if not self._course_safe(course):
                return
            self.suggest("record_close", "sonar.suggest.record_close",
                         {**d, "bearing": b, "course": course, "speed": speed, "lead": True,
                          "meet": meet, **tgt},
                         order=f"kurs {course:03d}, fart {speed}", cooldown=300, level=Level.MISSION, follows=NEXT)
            return
        if not chase_ok or not self._course_safe(b):
            return
        self.suggest("record_close", "sonar.suggest.record_close",
                     {**d, "bearing": b, "speed": CLOSE_SPEED_KN},
                     order=f"kurs {b:03d}, fart {CLOSE_SPEED_KN}", cooldown=300, level=Level.MISSION, follows=NEXT)

    def _intercept(self, bearing: float, tgt_course: float,
                   tgt_speed: float) -> tuple[int, int, bool] | None:
        """Kurs med förhåll och lägsta fart (smygmotorns, sedan strax under kavitationsfarten) som minskar
        avståndet med minst CLOSE_MIN_KN: (kurs, fart, False). Kommer målet mot oss men korsar för fort för
        en avskärning: kurs mot dess väg (MEET_LEAD_DEG åt det håll det går) i den högsta tysta farten,
        (kurs, fart, True). None om det går ifrån oss fortare än vi tyst kan gå."""
        rel = math.radians(tgt_course - bearing)
        across = tgt_speed * math.sin(rel)          # målets fart tvärs siktlinjen
        away = tgt_speed * math.cos(rel)            # och bort från oss längs den
        cav = int(acoustics.cavitation_speed(max(self.own.state.ordered_depth, self.own.state.depth)))
        most = int(self.own.max_speed())            # på smygmotorn 5 knop: en fart båten inte gör nekas, och då ligger den kvar som den låg
        slow, fast = min(CLOSE_SPEED_KN, most), min(max(CLOSE_SPEED_KN, cav - 1), most)
        for v in sorted({slow, fast} - {0}):
            if abs(across) >= v:
                continue
            lead = math.asin(across / v)
            if v * math.cos(lead) - away >= CLOSE_MIN_KN:
                return round(norm360(bearing + math.degrees(lead))) % 360, v, False
        if away < 0 < fast:
            side = 1.0 if across >= 0 else -1.0
            return round(norm360(bearing + side * MEET_LEAD_DEG)) % 360, fast, True
        return None
