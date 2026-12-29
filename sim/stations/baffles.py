"""Döda sektorn akterut: sonarrummet lyssnar i kölvattnet (del av SonarRoom, sonar_room.py).

Båten har en död sektor i alla scenarier (`OwnShip.baffle_deg`, sedan 2026-11-23; förut bara Svansen; modellen
i sim/sonar.py `baffle_loss`). Har vi gått rakt (inom `STRAIGHT_DEG`) i `CLEAR_AFTER_S` i minst `CLEAR_MIN_KN` vet
sonar att den inte hört något akterut: den föreslår en gir `CLEAR_TURN_DEG` åt sidan och `CLEAR_KN` en
stund (i vår marschfart dränker vårt eget brus en tyst ubåt även på sidan). Har vi legat på den nya kursen
`CLEAR_LISTEN_S` utan att sonar fått en ny kontakt säger sonar att det är tomt akterut och föreslår den
gamla kursen och farten igen. Ingen ny order: det är `kurs` och `fart`. Inte medan de har oss, inte när
navigatören styr (`steer`, `vak`), och inte mot kortets land eller ut över havets kant
(`leg_ok`, båda sidorna prövas).
"""
from __future__ import annotations

from .. import phrases
from .. import russian as R
from ..acoustics import cavitation_speed
from ..advice import ANY, Level, hearing
from ..fmt import fmt_course
from ..geo import angle_diff, bearing_to, norm360
from ..reports import Quality

CLEAR_AFTER_S = 10 * 60        # så länge rakt innan sonar vill lyssna akterut
CLEAR_EMPTY_MAX = 2            # varje tom lyssning fördubblar väntan, högst så många gånger (10, 20, 40 min)
CLEAR_MIN_KN = 6.0             # långsammare än så hörs kölvattnet ändå någorlunda
STRAIGHT_DEG = 20.0            # mindre kursändringar räknas inte som gir
CLEAR_TURN_DEG = 60.0          # så långt åt sidan: kölvattnet kommer ut ur döda sektorn
CLEAR_KN = 4                   # lyssningsfarten
CLEAR_LISTEN_S = 120           # så länge på den nya kursen innan sonar säger att det är tomt
CLEAR_COOLDOWN_S = 10 * 60
ASTERN_LOST_S = 30 * 60        # en tappad kontakt så nyss hörd: sonar vill höra den igen
ASTERN_MARGIN_DEG = 10.0       # ... och den ligger inom sektorn och så här mycket till
ASTERN_COOLDOWN_S = 10 * 60
BACK_HOLD_S = 60               # … och så länge har kaptenen på sig att svara på vägen tillbaka innan navigatören säger sitt
APPROACH_KN = 5                # vakthavandes tysta fart när fraktfartyget är utom räckhåll (`freighter.APPROACH_KN`; testet jämför)
ONE_TURN_S = 120               # sonar ber om en gir i taget: den ena för döda sektorn inte strax efter den andra
TORPEDO_QUIET_S = 5 * 60       # så länge efter en torped (eller medan den troligen går akterut) ingen gir
OWN_SPEED = ("sonar.suggest.clear_baffles", "sonar.baffles.")      # sonars egna råd om farten: giren och vägen tillbaka
CABLE_SPEED = ("radio.garbled", "radio.cable.fast")                # radions fart för flytkabeln: tillfällig, och ingen tar tillbaka den


PHRASES = {
    "sonar.suggest.clear_baffles": lambda d: f"Kapten, sonar. Vi har gått rakt i {d['minutes']} "
    "minuter och hör ingenting akterut, där skymmer skrovet och skruven. Föreslår kurs "
    f"{fmt_course(d['course'])} och fart {d['speed']} en stund, så lyssnar vi i kölvattnet.",
    "sonar.baffles.clear": lambda d: "Kapten, sonar. Akterut är tomt, ingenting i kölvattnet."
    + (f" Föreslår kurs {fmt_course(d['course'])}{' igen' if d.get('calm') else ''} och fart {d['speed']}{'' if d.get('calm') else ' igen'}." if d.get("course") is not None
       else f" Föreslår fart {d['speed']}{'' if d.get('calm') else ' igen'}." if d.get("speed") is not None else ""),
    "sonar.baffles.speed": lambda d: f"Kapten, sonar. Vi lyssnar inte akterut längre. Föreslår "
    f"fart {d['speed']}{'' if d.get('calm') else ' igen'}.",
    "sonar.suggest.astern_lost": lambda d: f"Kapten, sonar. {d['designation']} ligger akterut nu, "
    f"{'enligt plottet' if d.get('solution') else 'sista bäringen'} {fmt_course(d['bearing'])}, där "
    f"skymmer skrovet och skruven. Föreslår kurs {fmt_course(d['course'])}, så hör vi den igen.",
}
phrases.register(PHRASES)

RU_PHRASES = {
    "sonar.suggest.clear_baffles": lambda d: f"{R.CAPTAIN}, акустик. Идём прямо "
    f"{R.count(d['minutes'], ('минуту', 'минуты', 'минут'))}, за кормой ничего не слышим. "
    f"Предлагаю курс {R.course(d['course'])} и ход {R.count(d['speed'], R.KNOT)} на время, "
    "прослушаем кильватер.",
    "sonar.baffles.clear": lambda d: f"{R.CAPTAIN}, акустик. За кормой чисто."
    + (" Предлагаю " + (f"курс {R.course(d['course'])} и " if d.get("course") is not None else "")
       + f"ход {R.count(d['speed'], R.KNOT)}{'' if d.get('calm') else ' снова'}." if d.get("speed") is not None else ""),
    "sonar.baffles.speed": lambda d: f"{R.CAPTAIN}, акустик. Предлагаю ход "
    f"{R.count(d['speed'], R.KNOT)}{'' if d.get('calm') else ' снова'}.",
    "sonar.suggest.astern_lost": lambda d: f"{R.CAPTAIN}, акустик. "
    f"{R.contact(d['designation']).capitalize()} за кормой, в мёртвой зоне. Предлагаю курс "
    f"{R.course(d['course'])}, услышим снова.",
}
phrases.register_ru(RU_PHRASES)


def _dangerous(classification: str) -> bool:
    """En jagare, eskort eller ubåt i undervattensläge: tappar vi den akterut söker vi inte upp den
    (i Svansen gav giren tillbaka lösningen, ubåten märkte det och sköt)."""
    c = classification
    return any(w in c for w in ("jagare", "eskort", "patrullbåt", "undervattens")) or \
        ("ubåt" in c and "ytläge" not in c)


class BafflesMixin:
    """Del av SonarRoom: lyssna i kölvattnet."""

    _back_asked: tuple[int, int] | None = None      # (när, farten) sonar bad om den gamla farten: står lyssningsfarten kvar påminner den en gång
    _back_low: tuple[int, int] | None = None        # (påminnelsens tid, farten) radions lägre fart för flytkabeln medan påminnelsen väntar
    _astern_t: int = -10**9                 # när sonar senast bad om en gir mot en tappad kontakt (klassvärde för äldre sparfiler)

    def _baffles_init(self) -> None:
        self._straight_course: float | None = None   # kursen vi gått rakt på (efter giren)
        self._straight_since = 0                     # sedan när
        self._straight_kn = 0                        # marschfarten (beordrad) före giren
        # sonars egen gir: (kursen vi föreslog, kurs och fart att gå tillbaka till)
        self._clear_plan: tuple[float, float, int] | None = None
        self._clear_t: int | None = None             # när vi låg på den föreslagna kursen
        self._clear_asked_t = 0                      # när sonar föreslog giren
        self._clear_known: set[str] = set()          # kontakterna sonar hade innan
        self._clear_new = False                      # en ny kontakt under lyssningen
        self._clear_empty = 0                        # tomma lyssningar i rad (Clyde: var 15:e min hela natten)
        self._clear_tracks = 0                       # kontakterna i plottet när vi senast lyssnade
        self._astern_asked: set[tuple[str, int]] = set()   # (kontakt, sista bäringens tid) vi föreslagit gir för

    def _baffles_watch(self) -> None:
        if self.own.baffle_deg <= 0 or self.now % 5:
            return
        if self.now % 30 == 0:
            self._astern_lost_watch()
        st = self.own.state
        # också mitt i en gir: en undanmanöver ut och tillbaka till nästan samma kurs är ingen rak gång
        if self._straight_course is None or abs(angle_diff(st.course, self._straight_course)) > STRAIGHT_DEG:
            self._straight_course, self._straight_since = st.course, self.now
        if abs(angle_diff(st.course, st.ordered_course)) > 5:
            return                                   # mitt i en gir
        if self._clear_plan is not None:
            self._clear_listen(st)
            return
        if self._back_asked is not None and self._back_again(st):
            return
        self._straight_kn = round(st.ordered_speed)
        if len(self.game.knowledge.tracks) > self._clear_tracks:
            self._clear_empty = 0                    # en ny kontakt sedan sist: lyssna som vanligt igen
        wait = CLEAR_AFTER_S * 2 ** min(self._clear_empty, CLEAR_EMPTY_MAX)
        if st.speed < CLEAR_MIN_KN or self.now - self._straight_since < wait:
            return
        if self.game.knowledge.hunted(self.now) or \
                self.game.knowledge.torpedo_alarm(self.now, window=TORPEDO_QUIET_S):
            return                                   # då styr undanmanövern
        if self.game.knowledge.threat_held():
            return      # ett hot i plottet (Kuba: jagaren pingade på 2 nm): inte nu, i 4 knop
        nav = self._navigator()
        if nav is not None and (nav.steer is not None or nav.vak is not None):
            return                                   # navigatören styr (anfall, följa, farleden …)
        if nav is not None and nav.heading_for is not None and \
                abs(angle_diff(st.ordered_course, nav.heading_for[1])) < 5:
            return      # "kurs mot övningsområdet": övningen sa tillbaka dit var tionde minut (frö 51)
        if self._held_course() or self.now - self._astern_t < ONE_TURN_S or self._course_asked():
            return
        first = 1 if (self.now // CLEAR_COOLDOWN_S) % 2 == 0 else -1
        course = None
        for side in (first, -first):                 # inte mot kortets land eller grund, inte ut ur havet
            c = round(norm360(st.course + side * CLEAR_TURN_DEG))
            if nav is None or nav.leg_ok(c):
                course = c
                break
        if course is None:
            return
        if self.suggest("clear_baffles", "sonar.suggest.clear_baffles",
                        {"minutes": (self.now - self._straight_since) // 60, "course": course,
                         "speed": CLEAR_KN},
                        order=f"kurs {course:03d}, fart {CLEAR_KN}", cooldown=CLEAR_COOLDOWN_S, level=Level.LEARN):
            self._clear_plan = (course, st.course, self._straight_kn)
            self._clear_asked_t = self.now
            self._clear_t = None
            self._clear_known = set(self.game.knowledge.tracks)   # allt sonar redan känner
            self._clear_new = False

    def _course_asked(self) -> bool:
        """Står ett råd om kursen obesvarat, eller är på väg? Då är den gamla kursen snart fel att gå tillbaka till (hemkallade: "kurs 270"
        och sonars gir samma sekund, och sedan "tomt akterut, kurs 015 igen", bort från vägen ut)."""
        g = self.game
        orders = [r.data.get("order") for r in (*g.queue.queued(), *([g.held] if g.held is not None else [])) if r.kind == "suggest"]
        if (sug := g.active_suggestion()) is not None:
            orders.append(sug[0])
        return any(o and "kurs " in o for o in orders)

    def _held_course(self) -> bool:
        """Har navigatören en plan för kursen genom ett pass (`PassageStation.hold_course`)? Då föreslår sonar ingen gir."""
        from .passage import PassageStation
        try:
            return self.game.station(PassageStation).hold_course()
        except KeyError:
            return False

    def _astern_lost_watch(self) -> None:
        """En kontakt vi tappat nyss ligger (enligt plottet, annars sista bäringen) i döda sektorn:
        föreslå en gir som lägger den tvärs. Bara fartyg vi vill höra (övningsfartyget, stora fartyg,
        Polarisbåten i ytläge), inte handel, is eller jägare: en som är klassad så (`_dangerous`), eller en som sonar sagt har oss
        ("De har troligen kontakt med oss", `hunting_pingers` utan nedre gräns: också den som hade oss innan vi hörde maskinerna och gav den namnet), vad den än är klassad som och hur länge sedan det
        än var. Inte medan de har oss eller navigatören styr, inte mot kortets land; en gång per gång vi tappat kontakten (tills den
        hörts igen)."""
        st = self.own.state
        k = self.game.knowledge
        if k.hunted(self.now) or k.torpedo_alarm(self.now, window=TORPEDO_QUIET_S) or st.speed < 0.5 \
                or self.own.surfaced:
            return
        if self.game.recalled():
            return              # på väg hem söker vi inte upp någon
        if self._clear_plan is not None:
            return              # vi lyssnar redan akterut, eller har just bett om det: först den giren, och vägen tillbaka
        nav = self._navigator()
        if nav is not None and (nav.steer is not None or nav.vak is not None) or self._held_course():
            return
        if abs(angle_diff(st.course, st.ordered_course)) > 5:
            return                                   # mitt i en gir
        ex, ey = self.game.own_position_estimate()
        stern = norm360(st.course + 180.0)
        for tr in k.tracks.values():
            if tr.held or tr.sunk or not tr.observations or tr.benign or _dangerous(tr.classification):
                continue                             # inget att söka upp: handel, is, eller en jägare vi blivit av med
            if tr.designation in self.hunting_pingers(since=0):
                continue                             # sonar har sagt att den har oss: en jägare, vad den än hunnit klassas som
            last_t = tr.observations[-1].t
            if self.now - last_t > ASTERN_LOST_S or (tr.designation, last_t) in self._astern_asked:
                continue                             # en gång per gång vi tappat den
            sol = tr.solution
            if sol is not None and sol.quality >= Quality.OSAKER:
                dt = (self.now - sol.t) / 3600.0
                b = bearing_to(ex, ey, sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt)
            else:
                b, sol = tr.last_bearing, None
            if abs(angle_diff(b, stern)) > self.own.baffle_deg + ASTERN_MARGIN_DEG:
                continue
            # tvärs om kontakten, åt det håll som är närmast vår kurs
            options = sorted((norm360(b + 90), norm360(b - 90)), key=lambda c: abs(angle_diff(c, st.course)))
            course = next((round(c) % 360 for c in options if nav is None or nav.leg_ok(c)), None)
            if course is None:
                continue
            if self.suggest(f"astern_lost{tr.designation}", "sonar.suggest.astern_lost",
                            {"designation": tr.designation, "bearing": b, "course": course,
                             "solution": sol is not None},
                            order=f"kurs {course:03d}", cooldown=ASTERN_COOLDOWN_S, level=Level.LEARN,
                            follows=hearing(tr.designation)):
                self._astern_asked.add((tr.designation, last_t))
                self._astern_t = self.now
                return

    def _took_other_course(self, planned: float) -> bool:
        """Kaptenen har beordrat en annan kurs än lyssningskursen (eller navigatören styr)."""
        st = self.own.state
        nav = self._navigator()
        return self.now - self._clear_asked_t > 60 and not self._clear_pending() and (
            abs(angle_diff(st.ordered_course, planned)) > STRAIGHT_DEG
            or (nav is not None and (nav.steer is not None or nav.vak is not None)))

    def listening_astern(self) -> bool:
        """Lyssnar sonar akterut nu (från förslaget om giren tills det är tomt), eller har den just bett om den gamla kursen? Då väntar
        navigatören med vägen ut: hemkallade avbröt den lyssningen några sekunder efter kaptenens ja."""
        return self._clear_plan is not None or self.now - self._back_t < BACK_HOLD_S

    def _back_speed(self, kn: int) -> int | None:
        """Farten att gå tillbaka till: den före giren, men inte så att propellern kaviterar här. None: ett annat råd om farten har
        följts sedan sonar bad om giren (maskins för kavitationen, vakthavandes för uppdraget), eller vi går redan så. Sonars eget
        "kurs 306 och fart 4" med flytkabeln ute är inget annat råd (svansen frö 6: påminnelsen ströks, 4 knop i en halvtimme), och
        i världen inte heller radions "fart 3" för kabeln (jagad frö 17: 3 knop resten av spelet). I scenarierna är radions fart ett
        annat råd som förut: där väntar sonar inte på radion (`_cable_out`), och "fart 7 igen" drog kabeln under mitt i sambandet."""
        st = self.own.state
        mine = (*OWN_SPEED, *CABLE_SPEED) if self.in_world else OWN_SPEED
        if any(f.axis == "speed" and f.t > self._clear_asked_t and not f.mark.startswith(mine) for f in self.game.followed):
            return None
        if self._freight_calm(kn):
            kn = APPROACH_KN
        if kn > (limit := cavitation_speed(min(st.depth, st.ordered_depth))):
            kn = int(limit - 0.5)
        return kn if kn > st.ordered_speed else None

    def _freight_calm(self, kn: int) -> bool:
        """I världen: hinner vi inte ikapp fraktfartyget? Då är vakthavandes tysta fart (`_freight_slow`) den att gå tillbaka till."""
        from .officer import OfficerStation
        return self.in_world and kn > APPROACH_KN + 1 and self.game.station(OfficerStation).freight_out()

    def _back_data(self, kn: int, old_kn: int) -> dict:
        """Farten till frasen, och om den är en annan än den vi hade (då säger sonar inte "igen")."""
        return {"speed": kn, **({"calm": True} if self._freight_calm(old_kn) else {})}

    def _clear_pending(self) -> bool:
        """Står förslaget om lyssningsgiren obesvarat (i kön, väntande bakom ett larm eller levererat)?
        Då är det inget avslag: ett sent ja ska ha planen kvar, annars kom aldrig vägen tillbaka och
        båten blev kvar i 4 knop (`nej` och kaptenens egen kursorder tar bort förslaget)."""
        if self._clear_plan is None:
            return False
        course = self._clear_plan[0]
        order = f"kurs {course:03d}, fart {CLEAR_KN}"
        g = self.game
        sug = g.active_suggestion()
        if sug is not None and sug[0] == order:
            return True
        if g.held is not None and g.held.data.get("order") == order:
            return True
        return any(r.kind == "suggest" and r.data.get("order") == order for r in g.queue.queued())

    def turn_pending(self) -> bool:
        """Har sonar nyss bett om lyssningsgiren, och har kaptenen inte svarat? Då väntar plottet med sitt ben."""
        return self._clear_pending() and self.now - self._clear_asked_t < ONE_TURN_S

    def _navigator(self):
        from .navigation import NavigationStation
        try:
            return self.game.station(NavigationStation)
        except KeyError:
            return None

    def _clear_listen(self, st) -> None:
        """Vår gir: ligger vi på den föreslagna kursen lyssnar vi `CLEAR_LISTEN_S` och säger sedan
        att det är tomt (och föreslår vägen tillbaka), om inget nytt som kan vara ett hot hörts
        (handel och övningsfartyget räknas inte). Går kaptenen någon annanstans, eller sa nej, glömmer
        vi giren, och står lyssningsfarten kvar föreslår sonar den gamla farten."""
        course, old, old_kn = self._clear_plan
        on_course = abs(angle_diff(st.course, course)) <= STRAIGHT_DEG
        if not on_course:
            # kaptenen valde en annan väg: lämnade kursen, eller girade inte dit inom spärrtiden.
            # (Förut räknades tiden från när vi började gå rakt, minst CLEAR_AFTER_S sedan, så planen
            # glömdes fem sekunder efter förslaget och "tomt akterut" kom aldrig: farten blev kvar.)
            if self._clear_t is not None or self.now - self._clear_asked_t > CLEAR_COOLDOWN_S \
                    or self._took_other_course(course):
                self._clear_plan = None
                if round(st.ordered_speed) == CLEAR_KN and (kn := self._back_speed(old_kn)) is not None:
                    # lyssningsfarten står kvar fast giren är övergiven: den gamla farten igen
                    if self.suggest("baffles_speed", "sonar.baffles.speed", self._back_data(kn, old_kn),
                                    order=f"fart {kn}", cooldown=CLEAR_COOLDOWN_S, level=Level.LEARN, follows=ANY):
                        self._back_t, self._back_asked = self.now, (self.now, kn)
            return
        if self._clear_t is None:
            self._clear_t = self.now
        if self.now - self._clear_t < CLEAR_LISTEN_S:
            return
        self._clear_plan = None
        k = self.game.knowledge
        new = [t for d, t in k.tracks.items() if d not in self._clear_known]
        self._clear_new = any(not (t.benign or t.friendly) for t in new)
        if self._clear_new or k.hunted(self.now):
            if self.in_world and old_kn > CLEAR_KN and self._still_slow(st, self.now):
                self._back_asked = (self.now, old_kn)       # farten: sonar påminner när det är lugnt, annars blev båten kvar i 4 knop
            # något nytt som kan vara ett hot (inte handel eller övningsfartyget): kaptenen beslutar
            return                                      # sonar har redan sagt vad den hört
        self._clear_empty += 1
        self._clear_tracks = len(k.tracks)
        if self._freight_next():
            # farten och kursen är vakthavandes nu: "fart 13 igen", och två minuter senare "kurs 118, fart 5" mot fraktfartyget
            self.say("sonar.baffles.clear")
            self._back_asked = (self.now, old_kn) if old_kn > CLEAR_KN else None       # … och uteblir hans råd påminner sonar om farten
            return
        nav = self._navigator()
        back = None
        for off in (0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90):
            c = round(norm360(old + off)) % 360       # den gamla kursen, annars närmaste säkra
            if nav is None or nav.leg_ok(c):
                back = c
                break
        step = self.game.step()
        if back is not None and step is not None and step.breaks(self.game._parts(f"kurs {back:03d}"), st.ordered_depth):
            back = None             # bort från platsen i ordern: bara farten igen, navigatören har vägen dit
        if back is not None and self.in_world and nav is not None and nav.turn_asked_t() > self._clear_asked_t:
            back = None             # navigatören bad om en gir från kanten eller landet medan vi lyssnade: den gamla kursen gäller inte
        cable = self._cable_out()
        kn = None if cable else self._back_speed(old_kn)
        if back is None:
            # ingen kurs nära den gamla går: tillbaka till farten, navigatören tar kursen
            if kn is not None and self.suggest("baffles_back", "sonar.baffles.clear", self._back_data(kn, old_kn),
                                               order=f"fart {kn}", cooldown=CLEAR_COOLDOWN_S, level=Level.LEARN, follows=ANY):
                self._back_t, self._back_asked = self.now, (self.now, kn)
            elif cable and old_kn > CLEAR_KN:
                self._back_asked = (self.now, old_kn)       # ingen kurs och ingen fart nu: farten när radion är klar
            return
        kn = round(st.ordered_speed) if kn is None else kn
        if self.suggest("baffles_back", "sonar.baffles.clear", {"course": back, **self._back_data(kn, old_kn)},
                     order=f"kurs {back:03d}, fart {kn}", cooldown=CLEAR_COOLDOWN_S, level=Level.LEARN, follows=ANY):
            self._back_t = self.now
            self._back_asked = (self.now, old_kn if cable else kn) if cable and old_kn > CLEAR_KN or kn > CLEAR_KN else None

    def _freight_next(self) -> bool:
        """I världen: ger vakthavande kursen mot fraktfartyget så fort sonar lyssnat klart?"""
        from .officer import OfficerStation
        return self.in_world and self.game.station(OfficerStation).freight_course_due()

    def _cable_out(self) -> bool:
        """I världen: ligger vi på flytkabelns djup för ett sambandstillfälle? Kabeln tål inte farten: sonar bad om 7 knop, och radion om 3
        en minut senare. Den gamla farten kommer när radion är klar."""
        from .radio.common import VLF_DEPTH
        return self.in_world and self.own.state.ordered_depth <= VLF_DEPTH and self._up_for_radio()

    def _back_again(self, st) -> bool:
        """Svarade kaptenen inte på den gamla farten, och ligger vi kvar i lyssningsfarten, påminner sonar en gång efter
        `CLEAR_COOLDOWN_S`: båten blev kvar i 4 knop i en halvtimme. Inte efter ett nej, inte medan de har oss eller navigatören styr."""
        t, old_kn = self._back_asked
        if not self._still_slow(st, t) or any(m.startswith("sonar.baffles.") and at >= t for m, _, at in self.game.declined):
            self._back_asked = None
            return False
        k, nav = self.game.knowledge, self._navigator()
        if self.now - t < CLEAR_COOLDOWN_S or k.hunted(self.now) or k.threat_held() or self._cable_out() or self.own.sys.propulsion == "electric" \
                or nav is not None and (nav.steer is not None or nav.vak is not None):
            return False
        if (kn := self._back_speed(old_kn)) is None:
            self._back_asked = None
            return False
        if not self.suggest("baffles_speed", "sonar.baffles.speed", self._back_data(kn, old_kn), order=f"fart {kn}", cooldown=CLEAR_COOLDOWN_S,
                            level=Level.LEARN, follows=ANY):
            return False
        self._back_t, self._back_asked = self.now, None
        return True

    def _still_slow(self, st, t: int) -> bool:
        """Står lyssningsfarten kvar? Också radions lägre fart för flytkabeln (stympat: "fart 3"), följd sedan sonar bad om giren, är
        den: ingen tar tillbaka den när radion är klar. `t`: påminnelsen det gäller (rådet glöms efter tio minuter, farten står kvar)."""
        kn = round(st.ordered_speed)
        if kn == CLEAR_KN or self._back_low is not None and tuple(self._back_low) == (t, kn):
            return True
        if self.in_world and 0 < kn < CLEAR_KN and any(f.axis == "speed" and f.t > self._clear_asked_t and f.mark.startswith(CABLE_SPEED)
                                                       for f in self.game.followed):
            self._back_low = (t, kn)
            return True
        return False
