"""Orakel: larm mot sanningen för botarna (skytt.py och andra). Följer ett spel och flaggar det som
troligen är en bugg, med tid och de senaste rapporterna. Varje larm är ett fel vi hittat för hand
förut (2026-11-23), nu automatiskt:

- grund_utan_varning: grundstötning utan navigatörens varning (land, grund, kortets land) de sista
  10 min (Clyde: kortet framåt utan bestickets osäkerhet framåt).
- skjutläge_för_djupt: "vi är i skjutläge" djupare än torpedernas skjutdjup utan förslag om att gå upp
  (inte när de har oss: då är djupet kaptenens val).
- tjatar: samma förslag (samma typ och order) levererat 4+ gånger på 20 min (pingpongen periskopdjup/djup 50).
- upprepar: samma rapporttyp (om samma kontakt, eller samma föreslagna order) 4+ gånger på 60 s (länsningens "farligt mycket vatten" var 2–4:e s,
  handprovet 2026-12-20), utom det som följer händelser en och en (`REPEAT_OK`: bäringen på en torped,
  detonationerna, tryckvågorna, radarvarnaren, verkställda order, tätade läckor).
- låg_fart_kvar: en tillfällig låg fart (lyssningsgiren, ≤ 4 kn) som ingen tagit tillbaka efter
  30 min, utan jakt, styruppdrag eller smygmotor (lyssningsgiren som glömdes).
- säker_men_fel: plottet säger säker och avståndet är > 50 % fel eller kursen > 90° fel (mål > 3 kn).
- neutral_utan_varning: ett neutralt fartyg sjunker utan torpedrummets varning (neutral, bekräftelse)
  de senaste 15 min.
- söker_upp_jägaren: sonar ber om en gir för att höra en tappad kontakt igen (`sonar.suggest.astern_lost`) som den själv sagt har oss
  ("Pingtakten från S-5 har ökat kraftigt. De har troligen kontakt med oss!", `sonar.ping.fast` med samma beteckning, eller "Pingtakten
  från S-5 har minskat igen", `sonar.ping.slow`, som bara sägs om den som haft oss: pingaren som fick namnet efter larmet). Bara på rapporterna:
  en pingare sonar aldrig gav namn kan oraklet inte heller knyta till kontakten (frakt karibien kris råd vila 363, 2026-12-29).
- text: oifyllda fält, punkt som decimaltecken, kurs utan tre siffror, sanningens id:n.
- undantag: ett undantag i spelet (fångas av boten).

Användning: o = Orakel(game); varje tick o.tick(); o.larm är listan (typ, klocka, text, sammanhang).

`HavsOrakel(Orakel)` (VK1, 2026-12-23) lägger till reglerna för världens hav och passen, ur det granskarna hittade för hand
22–23 december (9.2–9.6, V1–V4). Reglerna läser spelet bara genom det som finns i alla commits sedan 9.2, så att samma
orakel går att köra på en gammal commit (`skytt.py haven mot=<commit>`):

- stilla: båten ligger still > 10 min i undervattensläge fast kaptenen säger ja till allt (`says_yes`) och ingen bett om det:
  inte på botten, inte vid en vak eller råk, inte jagad, inte i ett styruppdrag som väntar.
- råd_vänds: ett råd kaptenen följt tas tillbaka av ett nytt råd på samma axel (kurs, fart, djup, drivning) inom 10 min,
  utan att något hänt däremellan (`_reason`) och utan att det första rådet var gjort (`PLANNED`: upp för masterna och ned).
  Kursen mot fraktfartyget efter sonars gir för att lyssna akterut är nästa steg först när sonar sagt "Akterut är tomt" (`LISTENED_ASTERN`),
  och efter giren mot en kontakt som tappats akterut först när sonar sagt att den hörs igen (`HEARD_AGAIN`).
- samma_råd: samma råd (typ och order) > 3 gånger på en timme fast kaptenen svarat ja och inte gett någon egen order emellan.
- råd_mot_varandra: två råd på samma axel åt var sitt håll inom 1 min, det andra utan nytt skäl.
  Sonars gir och kursen mot fraktfartyget är nästa steg bara när just den giren följdes och sonar sedan sagt att det är tomt.
- råd_omöjligt: djup under den sanna botten eller provdjupet, master medan det beordrade djupet är för djupt.
- oense_om_uppdraget: besättningen säger att uppdraget är klart och staben har det kvar > 5 min, eller staben har avgjort det
  och besättningen håller på > 5 min efter att telegrammet kommit.
- uppdrag_för_kort: platsen i ordern går inte att nå i tid ens i marschfart (`TASK_KN`), eller tiden är ute när ordern kommer.
- fiende_vid_inträdet: ett fientligt fartyg eller en ubåt inom 6 nm de första 5 min efter inträdet (områdets egen
  jaktubåt inom 3).
- ny_order_under_pågående: staben ger ett nytt uppdrag innan det förra är avgjort.
- fara_utan_råd: en torped, en skarp sjunkbomb nära eller (i krig, eller jagade) en jagare som plottet har, < 3 nm och närmande, och inget råd
  inom 60 s, fast båten inte redan undviker.
- sanningsid: ett råd eller en rapport bär ett id ur sanningen (texten eller `data`).
"""
from __future__ import annotations

import math
import re
from collections import deque

from sim.acoustics import cavitation_speed
from sim.events import ChargeHeard, OrderIssued, ReportDelivered
from sim.geo import angle_diff, distance
from sim.icemap import HULL_HALF_M
from sim.orders import split_orders
from sim.reports import Quality

NAV_WARN = ("nav.suggest.land", "nav.suggest.shoal", "nav.suggest.shoal_turn", "nav.suggest.chart_land", "nav.suggest.land_astern",
            "nav.shoal", "nav.echo")
WARN_S = 600
NAG_N, NAG_S = 4, 1200
LOOK_GAVE_S = 600               # en titt mot fraktfartyget var fjärde minut: så nyss ska någon av dem ha sett det
NAG_ANY_N = 6                   # samma order ur flera råd
# förslag som ska upprepas: korta periskoptittar mot konvojen och fraktfartyget (så länge de ger något, `_vain_look`), upp för en titt
LOOKS = ("off.suggest.convoy_look", "off.suggest.freight_look")
NAG_OK = (*LOOKS, "off.suggest.convoy_up", "torp.ready", "torp.ready_unsure")
REPEAT_N, REPEAT_S = 4, 60
# rapporter som följer händelser en och en och får komma tätt (torpedens bäring var 20:e s, en serie sjunkbomber)
REPEAT_OK = ("sonar.torpedo.bearing", "sonar.explosion", "shock", "off.esm", "order.executing", "leak_stopped",
             "sonar.bearing", "sonar.new_contact", "torp.ready", "torp.ready_unsure")
SLOW_KN, SLOW_S = 4, 1800
# förslag om låg fart som ska tas tillbaka (sonars "Vi hör dåligt" är menat att stå kvar)
TEMP_SLOW = ("sonar.suggest.clear_baffles", "sonar.suggest.record_close")
NEUTRAL_WARN_S = 900
FIRE_DEPTH_M = 100
TRUTH_ID = re.compile(r"\b(DD|T|SS|M|CV|P|AC|N)\d+\b")
DOT_DEC = re.compile(r"\b\d+\.\d+\s*(nm|kn|m\b|knop|sjömil|meter|grader|°)")
SHORT_COURSE = re.compile(r"\bkurs (\d{1,2})\b")
TEXT_SKIP = ("system.help", "order.unknown")


# sonar söker inte upp en kontakt den sagt har oss (`baffles._astern_lost_watch`, `SonarRoom.hunting_pingers`): rapporterna som säger det
# ("har minskat igen" sägs bara om en jakt på oss, och bär namnet också när larmet kom innan maskinerna hördes), och rådet
HAD_US, SEEKS = ("sonar.ping.fast", "sonar.ping.slow"), "sonar.suggest.astern_lost"


class Orakel:
    warn_s = WARN_S                             # så gammal får varningen före en grundstötning vara

    def __init__(self, game, context: int = 8):
        self.g = game
        self.larm: list[tuple[str, str, str, list[str]]] = []
        self.recent: deque = deque(maxlen=context)
        self.last_nav_warn = -10**9
        self.suggested: dict[tuple[str, str], list[int]] = {}
        self.said: dict[tuple[str, str, str], list[int]] = {}
        self.slow_since: int | None = None              # när perioden av låg fart började (larmets nyckel)
        self.slow_rest = 0                              # tiden i vila under perioden (`varldsorakel.py`), räknas inte
        self.slow_suggested = (-10**9, 0, 0.0)          # rådet om en tillfällig låg fart: (när, farten, den beordrade farten då)
        self.neutral_warn_t = -10**9
        self.sunk_seen: set[str] = set()
        self.grounded = False
        self.arrived_t: int | None = None
        self.fire_depth_suggested = False
        self._said: set[tuple[str, str]] = set()
        self.had_us: dict[str, str] = {}                # kontakten → klockan när sonar sade att den har oss (`söker_upp_jägaren`)
        game.bus.subscribe(ReportDelivered, self._on)

    # --- hjälp ---------------------------------------------------------------------
    def flag(self, kind: str, text: str, once_key: str | None = None) -> None:
        key = (kind, once_key or text)
        if key in self._said:
            return
        self._said.add(key)
        self.larm.append((kind, self.g.clock_str(), text, list(self.recent)))

    def _truth(self, designation: str):
        from sim.stations.sonar_room import SonarRoom
        sensor = self.g.station(SonarRoom).sensor
        for v in self.g.world.contacts:
            if sensor.designation_of(v.id) == designation:
                return v
        return None

    def _grounded(self) -> bool:
        """Båten har gått på grund (med en båt: världens `grounded_t`; `varldsorakel.py` frågar båten själv)."""
        return "grounded_t" in self.g.world.mission

    def _mine(self, v) -> bool:
        """Det sänkta fartyget räknas för den här båten (med en båt: alla)."""
        return True

    # --- rapporterna ---------------------------------------------------------------
    def _on(self, e) -> None:
        r, g = e.report, self.g
        txt = r.text or ""
        self.recent.append(f"{g.clock_str()} {r.type}: {txt[:140]}")
        if r.type in NAV_WARN:
            self.last_nav_warn = g.now
        who = r.data.get("designation")
        if r.type in HAD_US and who:
            self.had_us.setdefault(who, g.clock_str())
        elif r.type == SEEKS and who in self.had_us:
            self.flag("söker_upp_jägaren", f"sonar ber om '{r.data.get('order')}' för att höra {who} igen, som den {self.had_us[who]} sade "
                      f"har oss: {txt[:120]}", once_key=f"{who}{g.now}")
        if r.role and r.kind != "system" and r.type not in REPEAT_OK:
            # om samma kontakt: beteckningen, telegrammets nummer, annars bäringen i 30°-steg (två okända pingare i olika
            # bäringar är två källor; i världen hörs flera på en gång), och det starpom svarar på (fyra "Verkställ" om fyra råd)
            d = r.data
            b = d.get("bearing")
            key = (r.type, str(d.get("designation") or d.get("telegram") or
                               (round(b / 30) % 12 if isinstance(b, (int, float)) else "")), str(d.get("proposed") or ""))
            ts = [t for t in self.said.get(key, []) if g.now - t <= REPEAT_S] + [g.now]
            self.said[key] = ts
            if len(ts) >= REPEAT_N:
                self.flag("upprepar", f"{r.type} {len(ts)} gånger på {ts[-1] - ts[0]} s: {txt[:100]}",
                          once_key=r.type)
        if r.type.startswith(("torp.neutral", "torp.confirm")):
            self.neutral_warn_t = g.now
        if r.kind == "suggest" and r.data.get("order") and (r.type not in NAG_OK or self._vain_look(r)):
            m = re.search(r"\bfart (\d+)", r.data["order"])
            if m and int(m.group(1)) <= SLOW_KN and r.type in TEMP_SLOW:
                self.slow_suggested = (g.now, int(m.group(1)), g.boat.state.ordered_speed)
            elif m and int(m.group(1)) == self.slow_suggested[1] and g.boat.state.ordered_speed > SLOW_KN:
                self.slow_suggested = (-10**9, 0, 0.0)      # samma fart, men den ska stå kvar, och den tillfälliga var inte följd än: hans ja gäller den här
            nag = (r.type, r.data["order"])         # samma order ur två stationer av två skäl är två råd (undan jagaren, och upp från bottnen)
            ts = [t for t in self.suggested.get(nag, []) if g.now - t <= NAG_S] + [g.now]
            self.suggested[nag] = ts
            if len(ts) >= NAG_N and not self._may_nag(r.type, r.data["order"]):
                self.flag("tjatar", f"{r.type} '{r.data['order']}' {len(ts)} gånger på "
                          f"{(ts[-1] - ts[0]) // 60} min", once_key=f"{r.type}{r.data['order']}")
            same = [t for (what, o), when in self.suggested.items() if o == r.data["order"] and not self._may_nag(what, o) for t in when if g.now - t <= NAG_S]
            if len(same) >= NAG_ANY_N > len(ts) and not self._may_nag(r.type, r.data["order"]):     # … men sex gånger är för många, vem som än säger det
                self.flag("tjatar", f"'{r.data['order']}' {len(same)} gånger på {(g.now - min(same)) // 60} min, ur flera råd", once_key=f"alla{r.data['order']}")
        if r.type == "nav.attack.arrived":
            self.arrived_t = g.now
            self.fire_depth_suggested = False
        if self.arrived_t is not None and r.kind == "suggest" and \
                re.search(r"\bdjup (\d+)", r.data.get("order", "")) and \
                int(re.search(r"\bdjup (\d+)", r.data["order"]).group(1)) <= FIRE_DEPTH_M:
            self.fire_depth_suggested = True       # navigatören föreslår skjutdjup
        if r.type == "plot.improved" and r.quality == Quality.SAKER and r.data.get("designation"):
            self._check_solution(r.data["designation"])
        if r.type not in TEXT_SKIP:
            for bad in ("None", " nan", "{", "}", "inf ", "Traceback", "[]", "()"):
                if bad in txt:
                    self.flag("text", f"'{bad}' i {r.type}: {txt[:160]}", once_key=r.type + bad)
            m = TRUTH_ID.search(txt)
            if m and not re.search(r"\b[A-Z]-\d", txt[max(0, m.start() - 2):m.end()]):
                self.flag("text", f"sanningsid {m.group()} i {r.type}: {txt[:160]}", once_key=r.type)
            if DOT_DEC.search(txt):
                self.flag("text", f"punktdecimal i {r.type}: {txt[:160]}", once_key=r.type + ".")
            if SHORT_COURSE.search(txt):
                self.flag("text", f"kurs utan tre siffror i {r.type}: {txt[:160]}", once_key=r.type + "k")

    def _vain_look(self, r) -> bool:
        """En titt mot konvojen när ingen har märkt fartyget på `NAG_S`: titterna innan gav inget. Fraktfartyget hörs hela tiden, så där är det
        periskopet som ska ha sett det sedan förra titten men en; och en titt utan beteckning letar bara."""
        if r.type not in LOOKS:
            return False
        tr = self.g.knowledge.track(r.data.get("designation") or "")
        if r.type == "off.suggest.freight_look":
            return tr is None or not any(o.source == "periskop" and self.g.now - o.t <= LOOK_GAVE_S for o in tr.observations)
        return tr is not None and bool(tr.observations) and self.g.now - tr.observations[-1].t > NAG_S

    def _may_nag(self, type_: str, order: str) -> bool:
        """Får förslaget upprepas ändå?"""
        return False

    def _check_solution(self, designation: str) -> None:
        g = self.g
        tr = g.knowledge.track(designation)
        v = self._truth(designation)
        if tr is None or tr.solution is None or v is None:
            return
        sol, o = tr.solution, g.boat.state
        r = distance(o.x, o.y, v.state.x, v.state.y)
        rel = abs(sol.range_nm - r) / max(r, 0.05)
        crs = abs(angle_diff(sol.course, v.state.course)) if v.state.speed > 3 else 0.0
        if rel > 0.5 or crs > 90:
            self.flag("säker_men_fel", f"{designation} ({v.kind}): plottet {sol.range_nm:.1f} nm kurs "
                      f"{sol.course:.0f}, sant {r:.1f} nm kurs {v.state.course:.0f}",
                      once_key=f"{designation}{g.now // 600}")

    # --- varje tick ----------------------------------------------------------------
    def tick(self) -> None:
        g = self.g
        w, o = g.world, g.boat.state
        if not self.grounded and self._grounded():
            self.grounded = True
            if g.now - self.last_nav_warn > self.warn_s:
                self.flag("grund_utan_varning", f"på grund i {o.speed:.1f} kn på {o.depth:.0f} m, "
                          f"senaste varning {(g.now - self.last_nav_warn) // 60} min sedan")
        if self.arrived_t is not None and g.now - self.arrived_t == 10:
            self.arrived_t = None
            # jagade: djupt är kaptenens val (sprinten samma sekund, krig-kort 12); navigatören
            # föreslår skjutdjupet när jakten lugnat sig (_fire_depth_watch)
            if o.ordered_depth > FIRE_DEPTH_M and not self.fire_depth_suggested and \
                    not g.knowledge.hunted(g.now):
                self.flag("skjutläge_för_djupt", f"i skjutläget på {o.ordered_depth:.0f} m beordrat djup")
        for v in w.contacts:
            if v.sunk and v.side == "neutral" and getattr(v, "is_ship", False) and v.id not in self.sunk_seen \
                    and self._mine(v):
                self.sunk_seen.add(v.id)
                if g.now - self.neutral_warn_t > NEUTRAL_WARN_S:
                    self.flag("neutral_utan_varning", f"neutralt {v.kind} sänkt utan varning")
        if g.now % 60:
            return
        from sim.stations.navigation import NavigationStation
        nav = g.station(NavigationStation)
        busy = g.knowledge.hunted(g.now) or nav.steer is not None or nav.vak is not None or \
            g.boat.sys.propulsion == "electric" or o.depth < 1
        if 0 < o.ordered_speed <= SLOW_KN and not busy and \
                (self.slow_since is not None or self._slowed_by_advice(o)):
            # bara en låg fart som besättningen föreslog (i Kuba går vi 3 kn från start), inte kaptenens egen
            self.slow_since = self.slow_since if self.slow_since is not None else g.now
            if g.knowledge.threat_held():
                self.slow_rest += 60        # ett hot hörs: den tysta farten har ett skäl (sonar väntar också med farten tillbaka)
            slow = g.now - self.slow_since - self.slow_rest
            if slow >= SLOW_S:
                self.flag("låg_fart_kvar", f"fart {o.ordered_speed:.0f} beordrad i "
                          f"{slow // 60} min utan jakt eller uppdrag",
                          once_key=str(self.slow_since))
        else:
            self.slow_since, self.slow_rest = None, 0

    def _slowed_by_advice(self, o) -> bool:
        """Kommer den låga farten av rådet? Kaptenens egen "fart 3", 30 s före sonars råd om fart 4, är hans (karibien stavfel frö 1)."""
        t, kn, before = self.slow_suggested
        return self.g.now - t <= 180 and before > SLOW_KN and round(o.ordered_speed) == kn


# ---------------------------------------------------------------------- haven (VK1)
AXES = {"SetCourse": ("kurs", "course"), "SetSpeed": ("fart", "speed"), "SetDepth": ("djup", "depth"),
        "SetPropulsion": ("drivning", "mode")}
AXIS_STEP = {"kurs": 60.0, "fart": 3.0, "djup": 20.0}     # mindre ändringar än så är ingen vändning
STILL_KN, STILL_S, STILL_DEPTH_M = 0.3, 600, 25.0
TURNED_S = 600                  # ett följt råd som vänds inom så lång tid
SAME_N, SAME_S = 3, 3600        # samma råd fler gånger än så på en timme
DEEPER_M, CRAWL_KN = 20, 6       # mindre djup än så att vinna, och ingen fart över smygfarten: då finns inget råd mot bomberna
WITHDRAWN_S = 120                # ett uppdragsråd som dras undan så snart: jakten hade bara gjort ett uppehåll
APART_S = 60                    # två råd åt var sitt håll
DISAGREE_S = 300
ENTRY_NM, ENTRY_S = 6.0, 300
DANGER_NM, DANGER_S = 3.0, 60
NEAR_S = 300                    # en jagare som närmar sig: ett råd så nyss räcker
SUB_NM = 3.0                    # områdets egen jaktubåt får finnas utanför det vid inträdet (`entry.place`); uppdragets inte inom ENTRY_NM
TASK_KN = 12.0                  # marschfarten navigatören föreslår mot en uppgift
MAST_M = 18.0                   # periskopdjupet
HOSTILE = ("destroyer", "patrol", "submarine")
GOOD = ("genomförd", "rapporterad", "inspelad", "sänkt", "undkom", "fotograferad")
# det besättningen själv vet när det är gjort (staben räknar likadant, 9.2–9.6): uppdraget är då borta ur ordern ombord
CREW_KNOWS = ("bevakning", "frakt", "linjen", "inspelning", "fyrar", "råken")
SAME_OK = (*NAG_OK, "sonar.suggest.depth_change", "eng.suggest.sprint", "off.suggest.shake", "trim.suggest", "torp.suggest.decoy", "nav.suggest.up")      # undanmanövern i steg, och det som ska göras om
# rapporter som är ett skäl att ändra ett råd (utöver larmen, jakten, torpederna och nya order, `_state`)
REASONS = ("sonar.new_contact", "sonar.classified", "plot.maneuver", "nav.shoal", "nav.echo", "off.esm", "radio.message",
           "sonar.lost", "sonar.regained")
SAFETY = ("off.suggest.shake", "nav.suggest.land", "nav.suggest.shoal", "nav.suggest.shoal_turn", "nav.suggest.chart_land", "nav.suggest.ice_stop", "nav.suggest.ice_closing",
          "sonar.suggest.depth_change")
# råd som hör ihop: (axeln, det första rådets typ, det som tar tillbaka det). Ett tomt namn är vilket råd som helst
PLANNED: tuple[tuple[str, str, str], ...] = (
    ("kurs", "sonar.suggest.clear_baffles", "sonar.baffles."), ("fart", "sonar.suggest.clear_baffles", "sonar.baffles."),
    ("djup", "sonar.suggest.depth_change", "sonar.suggest.depth_change"),       # undan pingarna, i steg
    ("djup", "", "nav.suggest.shoal"), ("djup", "", "nav.suggest.ice_closing"), ("djup", "", "nav.suggest.keel"),      # botten, isen
    ("djup", "nav.suggest.ice_closing", "nav.suggest.up"),                      # isen drev in och bort igen
    ("djup", "nav.suggest.up", "radio.suggest.leave"), ("djup", "radio.", "radio.suggest.leave"),      # uppe, klart, och därifrån
    ("djup", "radio.suggest.listen", "radio.listened"), ("djup", "radio.suggest.listen", "radio.suggest.listen_down"),      # upp för att lyssna, och ned igen
    ("djup", "", "sonar.suggest.depth_change"),                                 # de pingar oss: ett nytt läge
    ("kurs", "", "nav.suggest.area"),                                           # kanten av havet kommer när den kommer
    ("kurs", "", "nav.suggest.shoal_turn"),                                     # grundet också
    ("kurs", "plot.suggest", "plot.suggest"),                                   # nästa ben i sicksacken
    ("kurs", "plot.suggest", "sonar.suggest.astern_lost"), ("kurs", "sonar.suggest.astern_lost", "plot.suggest"),
    # … benet lägger kontakten akterut, och giren som hämtar den är nästa ben (`advice.hearing`)
    ("djup", "nav.suggest.keel", "nav.suggest.up"), ("fart", "radio.suggest.leave", "nav.vak."),      # en ny öppning, eller en missad
    ("fart", "eng.suggest.cavitation", "off.suggest.shake"),                    # jakten började: språnget, på djupet där det inte kaviterar
    ("djup", "nav.vak.narrow_station", "nav.suggest.up"),                       # råken var för smal, nästa duger
    ("djup", "", "radio.prewarn"), ("djup", "", "radio.clear"), ("djup", "", "radio.closing"),      # klockan: sambandstillfället
    ("djup", "sonar.collision_course", "off.suggest.freight_up"),               # fartyget har gått över oss: upp till fraktfartyget igen
    ("fart", "nav.suggest.exit", "radio.cable.fast"),                           # också på väg hem: flytkabeln tål inte farten
    ("djup", "radio.", "nav.suggest.resume"), ("djup", "radio.suggest.leave", "nav.suggest.up"),
    ("fart", "eng.suggest.cavitation", "eng.suggest.sprint"),                   # djupare kaviterar vi inte i den farten
    ("djup", "", "passage.suggest.ridge"),                                      # ryggen i passet är botten, den också
    ("djup", "off.suggest.attack", "off.suggest.shake"), ("fart", "off.suggest.attack", "off.suggest.shake"),      # skjut först, vik undan sedan
    ("kurs", "off.suggest.attack", "off.suggest.shake"), ("djup", "nav.suggest.attack", "off.suggest.shake"), ("fart", "nav.suggest.attack", "off.suggest.shake"),
    ("djup", "off.suggest.shake", "off.suggest.shake"),                         # de fick oss igen på det nya djupet: undan i steg
    ("fart", "nav.suggest.land_astern", "nav.suggest.way"),                     # stopp i backen, sedan framåt igen
    ("fart", "nav.suggest.ice_closing", "nav.suggest.resume"), ("djup", "nav.suggest.bumped", "nav.suggest.up"),    # isen: vidare, och nästa öppning
    ("djup", "passage.suggest.ridge", "passage.suggest.deep"),                  # förbi ryggen (navigatören väntar i `HOLD_S`)
    # under isen: ned och vidare, och upp i nästa öppning; upp föreslås bara när båten ligger stilla under en
    ("djup", "nav.suggest.resume", "nav.suggest.up"), ("djup", "nav.suggest.ice_stop", "nav.suggest.up"), ("djup", "nav.suggest.task_dive", "nav.suggest.up"),
    ("djup", "nav.suggest.lead", "nav.suggest.up"),       # också vägen till råken i ordern
    ("djup", "nav.suggest.up", "nav.suggest.resume"),                           # öppningen var borta när vi kom upp
    ("djup", "nav.suggest.up", "nav.suggest.task_dive"),                        # klara uppe (spelet väntar med rådet medan fixen tas)
)
# … och de som bara hör ihop när läget är ett annat (`HavsOrakel._elsewhere`): råken var för trång, och nästa duger; grundet är rundat, och sonar
# vill mot fartyget igen (`recording.NEXT`)
NARROW = ("djup", "nav.vak.too_narrow", "nav.suggest.up")
LISTENED = ("djup", "radio.listened", "nav.suggest.up")         # ned efter lyssningen, och upp i en råk: en annan än den vi låg i
MOVED_NM = 2 * HULL_HALF_M / 1852       # … när båten flyttat sig sin egen längd
TAIL_FOUND = ("kurs", "off.suggest.tail_turn", "off.suggest.tail_away")         # giren hämtade fram skuggaren, och nu gäller kursen undan den
UP_AND_ON = ("djup", "nav.suggest.up", "nav.suggest.lead")
# lyssningen akterut är klar ("Akterut är tomt", utan väg tillbaka: `baffles._freight_next`), och kursen och farten mot fraktfartyget är nästa steg.
# Mitt under lyssningen är samma råd en vändning
LISTENED_ASTERN = (("kurs", "fart"), "sonar.suggest.clear_baffles", "off.suggest.freight_course", "sonar.baffles.clear")
# giren mot en kontakt sonar tappat akterut är gjord när sonar sagt att just den hörs igen: då är kursen mot fraktfartyget nästa steg
# (`freighter._sonar_listens` väntar så länge). Innan dess är samma råd en vändning mitt under lyssningen
# Sonar säger det på tre sätt (`SonarRoom._say_regained`): en kontakt, flera på en rad, och konvojen som en enhet
HEARD_AGAIN = ("kurs", "sonar.suggest.astern_lost", "off.suggest.freight_course", "sonar.regained")
HEARD_AGAIN_MANY, HEARD_AGAIN_CONVOY = "sonar.regained.many", "sonar.convoy.regained"
ROUNDED = ("kurs", ("nav.suggest.shoal_turn", "nav.suggest.land"), "sonar.suggest.record_close")
ROUNDED_CLEAR_M, ROUNDED_AGAIN_S = 21, 3600     # med navigatörens marginal (`LAND_CLEAR_M`), och en gång i timmen: tillbaka igen är pendling
ROUNDED_NM = 1.0                # så långt fram på den nya kursen ska bottnen bära
CAPTAINS_S = 1200               # ett råd utanför starpoms mandat: så länge väntar båten på kaptenen (navigatören säger det igen efter 10 min, radion 15)
# råden som svarar på en fara (`fara_utan_råd`): undan, ned, tyst eller skenmål. Alla andra råd räknas inte
ANSWERS = ("sonar.suggest.depth_change", "sonar.suggest.evade", "sonar.suggest.spoil", "sonar.suggest.layer", "off.suggest.evade",
           "off.suggest.down", "off.suggest.shake", "eng.suggest.lift", "eng.suggest.sprint", "eng.suggest.creep", "torp.suggest.decoy")
BOMBED_KN = 6                   # bombade i den farten eller lägre har besättningen ett råd (`evasion.SLOW_KN`)
STAYS = ("off.attack.hold", "off.suggest.attack", "off.tail_destroyer")       # början på typen: vakthavande säger att vi ligger kvar, och varför: också ett svar
NO_LEVEL = 9
WAIT_S = 1200                   # ett följt råd om sambandet: så länge får båten ligga still och vänta på det
_ID = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?")
_DESIGNATION = re.compile(r"^S-\d+$")


def truth_ids(x, ids: set[str]) -> set[str]:
    """Id:n ur sanningen (`ids`) i en text eller i en rapports `data`; en kontakts beteckning (S-1) är inget id."""
    if isinstance(x, str):
        return {tok for tok in _ID.findall(x) if tok in ids and not _DESIGNATION.match(tok)}
    if isinstance(x, dict):
        return set().union(*(truth_ids(v, ids) for v in x.values())) if x else set()
    if isinstance(x, (list, tuple, set, frozenset)):
        return set().union(*(truth_ids(v, ids) for v in x)) if x else set()
    return set()


class HavsOrakel(Orakel):
    """Reglerna för en båt i världens hav (modulens text). `says_yes`: kaptenen säger ja till allt (boten ja), och då är en
    båt som ligger still besättningens fel. `ids_too`: pröva sanningens id:n (`varldsorakel.py` gör det själv för alla båtar)."""

    def __init__(self, game, context: int = 8, says_yes: bool = True, ids_too: bool = True):
        super().__init__(game, context)
        self.says_yes, self.ids_too = says_yes, ids_too
        self.entered_t = game.now
        self.still_t: int | None = None
        self.wait_until = -10**9                # … väntar på sambandet
        self.own_stop = False                   # kaptenen har själv beordrat fart 0
        self.followed: dict[str, tuple] = {}    # axeln → (tid, före, efter, rådets typ) för det senast följda rådet
        self.advice: dict[str, tuple] = {}      # axeln → (tid, åt vilket håll, typ, order) för det senast givna rådet
        self.answered_t = -10**9                # när ett råd som svarar på en fara (`ANSWERS`) senast kom
        self.escape: tuple[float, float] | None = (-1.0, -1.0)      # (djup, fart) beordrade på ett sådant råd: undanmanövern som pågår
        self.escape_t = -10**9                  # när det rådet följdes
        self.evaded_t = -10**9                  # när båten senast fick order djupare eller upp i språngfart
        self.reason_t = -10**9                  # när något senast hände som kan ändra ett råd
        self.same: dict[tuple[str, str], list[int]] = {}
        self.accepted: dict[tuple[str, str], int] = {}
        self.pending: tuple[str, str] | None = None
        self.pending_level = NO_LEVEL
        self.pending_t = self.own_up_t = -10**9     # när det rådet gavs, och kaptenens egen order uppåt
        # måtten bredvid larmen: sekunder jagad, råd, uppdragsråd (nivå 3–5), de som drogs undan när jakten började, klara uppgifter, vraket medan de har oss
        self.measure = dict.fromkeys(("jagad", "råd", "uppdragsråd", "undandragna", "klara", "vrak_jagad"), 0)
        self.task_advice_t = -10**9
        self.ids: set[str] = set()
        self.crew_done: tuple[int, int] | None = None       # (uppdragets nummer, tiden) när besättningen sagt klart
        self.staff_done: tuple[int, int, frozenset] | None = None
        self.told_n: int | None = None
        self.rounded_t = -10**9         # så sent godtogs kursen tillbaka efter grundet
        self.followed_at: dict[str, tuple[float, float]] = {}       # … och var båten var då
        self.heard_at_turn: set[str] = set()    # kontakterna som hördes när vakthavande bad om giren (`TAIL_FOUND`)
        self.shadower: str | None = None        # … och den som rådet nu gäller
        self.narrow: tuple[float, float, float] | None = None       # den trånga råken: var båten låg, och hur lång den var (sjömil)
        self.captains_t = -10**9                # rådet om att flytta båten som bara kaptenen kan svara ja på, och som ingen svarat på
        self.danger: dict[str, int] = {}        # faran → när den började och väntar på ett råd
        self.stays_t = -10**9                   # när vakthavande senast sade varför vi ligger kvar (`STAYS`): svar på jagaren, aldrig på torpeden eller bomberna
        self.danger_by: dict[str, int] = {}     # jagarna som är faran, och när de kom
        self.near: dict[str, tuple[float, int]] = {}        # jagarna inom räckhåll → (avståndet, tiden)
        self.up_t = -10**9                      # när båten senast låg på periskopdjup eller grundare
        self.astern_clear_t = -10**9            # när sonar senast sade att det är tomt akterut (`LISTENED_ASTERN`)
        self.lost_astern: tuple[int, str] | None = None     # sonars senaste gir mot en tappad kontakt: när rådet gavs, och kontakten (`HEARD_AGAIN`)
        self.heard_again: dict[str, int] = {}               # … och när sonar senast sade att en kontakt hörs igen
        self.prev: dict = {}
        self.state = self._state()
        self.charge_t = -10**9
        game.bus.subscribe(OrderIssued, self._ordered)
        game.bus.subscribe(ChargeHeard, self._charge)

    @property
    def warn_s(self) -> int:
        """Den som inte lyssnar hör varningen glesare. `says_yes` byts under spelet när befälet gör det (`varldsorakel.py`)."""
        return WARN_S if self.says_yes else 2 * WARN_S

    def _may_nag(self, type_: str, order: str) -> bool:
        """En kapten som säger nej (eller tiger) med land, grund, pingar eller radarn över sig ska få höra det igen; varje öppning i
        isen är en ny."""
        return order == "vak" or not self.says_yes and type_ in (*SAFETY, "off.suggest.down")

    # --- det reglerna läser --------------------------------------------------------
    def _state(self) -> tuple:
        k, now = self.g.knowledge, self.g.now
        return (k.hunted(now), k.torpedo_alarm(now), frozenset(k.order_tasks), k.transfer)

    def _staff(self):
        th = getattr(self.g.scenario, "theatre", None)
        return th.assignment(self.g.boat) if th is not None and hasattr(th, "assignment") else None

    def _nav(self):
        from sim.stations.navigation import NavigationStation
        return self.g.station(NavigationStation)

    def _moves(self, order: str) -> dict[str, tuple]:
        """Axlarna ett råd ändrar: axeln → (före, efter), efter det beordrade läget nu."""
        o, out = self.g.boat.state, {}
        for part in split_orders(order):
            try:
                parsed = self.g.registry.parse(part)
                for st in self.g.stations:
                    parsed = st.resolve(parsed)
            except Exception:                    # en order som inte går att tolka fångas av spelets egna tester
                continue
            axis = AXES.get(type(parsed).__name__)
            if axis is None:
                continue
            new = getattr(parsed, axis[1])
            if axis[0] == "fart" and getattr(parsed, "astern", False):
                new = -new
            old = {"kurs": o.ordered_course, "fart": o.ordered_speed, "djup": o.ordered_depth,
                   "drivning": self.g.boat.sys.propulsion}[axis[0]]
            out[axis[0]] = (old, new)
        return out

    @staticmethod
    def _way(axis: str, old, new) -> float:
        """Åt vilket håll och hur långt (0: ingen ändring att tala om)."""
        if old is None or new is None:
            return 0.0
        if axis == "drivning":
            return 0.0 if old == new else (1.0 if new == "turbine" else -1.0)
        d = angle_diff(new, old) if axis == "kurs" else new - old
        return d if abs(d) >= AXIS_STEP[axis] else 0.0

    # --- rapporterna ---------------------------------------------------------------
    def _on(self, e) -> None:
        super()._on(e)
        r, g = e.report, self.g
        if self.ids_too:
            bad = truth_ids(r.text or "", self.ids) | truth_ids(r.data, self.ids)
            if bad:
                self.flag("sanningsid", f"{', '.join(sorted(bad))} i {r.type}: {(r.text or '')[:140]}", once_key=r.type)
        if r.type in REASONS or r.alarm and r.kind != "suggest":
            self.reason_t = g.now
        if r.type == LISTENED_ASTERN[3]:
            self.astern_clear_t = g.now
        if r.type in (HEARD_AGAIN[3], HEARD_AGAIN_MANY, HEARD_AGAIN_CONVOY):
            for d in self._heard(r):
                self.heard_again[d] = g.now
        if r.type == "order.declined":
            self.captains_t = -10**9
        if r.type in ("radio.task_done", "radio.post_done"):
            a = self._staff()
            if a is not None and a.task is not None and a.told_t is not None:
                self.crew_done = (a.n, g.now)
        if r.type == "reactor.scram":           # en ny tryckvåg stoppade den igen: omstarten är ett nytt råd, inte samma
            self.same = {k: ts for k, ts in self.same.items() if k[0] != "eng.suggest.restart"}
        self._count(r)
        order = r.data.get("order") if r.kind == "suggest" else None
        if order and r.type != "order.did_you_mean":
            self._advice(r, order)
        elif order:                             # "Menade ni …?": svarar han ja är det hans egen order, inte det förra rådet
            self.pending = None

    def _count(self, r) -> None:
        m, g = self.measure, self.g
        if r.kind == "suggest" and r.data.get("order") and r.type != "order.did_you_mean":
            m["råd"] += 1
            self.task_advice_t = g.now if 3 <= self._level(r) <= 5 else -10**9
            m["uppdragsråd"] += self.task_advice_t == g.now
            m["vrak_jagad"] += r.type.startswith("nav.suggest.wreck") and g.knowledge.hunted(g.now)
        elif r.type == "order.suggestion_dropped" and g.knowledge.hunted(g.now) and g.now - self.task_advice_t <= WITHDRAWN_S:
            m["undandragna"] += 1
        if r.type.startswith(STAYS):
            self.stays_t = g.now                    # vakthavande har sett jagaren, och säger varför vi ligger kvar
        m["klara"] += r.type in ("radio.task_done", "radio.post_done")

    def _heard(self, r) -> list[str]:
        """Kontakterna sonar säger hörs igen: en, flera på en rad, eller konvojen ("Konvojen hörs igen": dem av dess fartyg vi hör nu)."""
        if r.type == HEARD_AGAIN_MANY:
            return [c.get("designation") for c in r.data.get("contacts", ())]
        if r.type == HEARD_AGAIN_CONVOY:
            k = self.g.knowledge
            c = getattr(k, "convoy", None)
            return [] if c is None else [d for d in (*c.members, *c.escorts) if d in k.tracks and k.tracks[d].held]
        return [r.data.get("designation")]

    def _advice(self, r, order: str) -> None:
        g, key = self.g, (r.type, order)
        if r.type.startswith(ANSWERS):
            self.answered_t = g.now
        self.pending, self.pending_level, self.pending_t = key, self._level(r), g.now
        self._possible(r, order)
        if r.type == HEARD_AGAIN[1]:
            self.lost_astern = (g.now, r.data.get("designation"))
        if r.type == TAIL_FOUND[1]:
            self.heard_at_turn = {d for d, tr in g.knowledge.tracks.items() if tr.held}
        self.shadower = r.data.get("designation")
        if r.type == NARROW[1]:
            self.narrow = (g.boat.state.x, g.boat.state.y, r.data.get("length", 0) / 1852)
        if self._moves(order).keys() & {"djup", "fart"} and self._captains(r, order):
            self.captains_t = g.now
        # samma råd igen fast kaptenen sagt ja till det förra
        ts = [t for t in self.same.get(key, []) if g.now - t <= SAME_S] + [g.now]
        self.same[key] = ts
        yes = self.accepted.get(key, -10**9)
        if len(ts) > SAME_N and r.type not in (*SAME_OK, *SAFETY) and order != "vak" and yes >= ts[-2]:
            self.flag("samma_råd", f"{r.type} '{order}' {len(ts)} gånger på {(ts[-1] - ts[0]) // 60} min, ja varje gång",
                      once_key=f"{r.type}{order}")
        made = r.data.get("made_t", g.now)
        for axis, (old, new) in self._moves(order).items():
            if axis == "fart" and new > SLOW_KN and not self.says_yes:
                self.slow_since, self.slow_rest = None, 0       # besättningen bad om farten igen: att den blev kvar är kaptenens sak
            way = self._way(axis, old, new)
            if (f := self.followed.get(axis)) is not None and way:
                t, before, after, typ, level, given = f
                first = self._way(axis, before, after)
                back = self._way(axis, after, new)
                if made - t < TURNED_S and first * back < 0 and self.reason_t <= given and not self._planned(axis, typ, r.type) \
                        and not self._elsewhere(axis, typ, r.type, new) \
                        and not (r.type == "nav.suggest.lead" and r.data.get("outside")) and not self._back_again(axis, new) and not self._saves(r, level) and not (r.data.get("change") or {}).get("why"):
                    self.flag("råd_vänds", f"{typ} ({axis} {_val(before)} ⇒ {_val(after)}), {(made - t) // 60} min senare {r.type} "
                              f"'{order}'", once_key=f"{typ}>{r.type}")
            if (p := self.advice.get(axis)) is not None and way and p[2] != r.type:
                t, way0, typ, order0, level, new0 = p
                if g.now - t <= APART_S and way * way0 < 0 and self._way(axis, new0, new) and self.reason_t < t and not r.alarm \
                        and not self._planned(axis, typ, r.type) and not self._elsewhere(axis, typ, r.type, new, given=t) and not self._saves(r, level):
                    self.flag("råd_mot_varandra", f"{typ} '{order0}' och {g.now - t} s senare {r.type} '{order}'",
                              once_key=f"{typ}>{r.type}{axis}")
            if way:
                self.advice[axis] = (g.now, way, r.type, order, self._level(r), new)

    def _back_again(self, axis: str, new) -> bool:
        """Har sonar redan själv bett om samma väg tillbaka efter lyssningen akterut? Då vänder rådet inget, det upprepar."""
        p = self.advice.get(axis)
        return p is not None and p[2].startswith("sonar.baffles.") and not self._way(axis, p[5], new)

    def _level(self, r) -> int:
        """Rådets nivå i rådens ordning (1 är viktigast), som spelet minns den: ur rapporten är den borta vid leveransen. Commits
        före ordningen, och råd utan nivå, har `NO_LEVEL`."""
        a = getattr(self.g, "suggestion_advice", None)
        if not a or a.get("mark", "").split(":")[0] != r.type:
            return NO_LEVEL
        return int(a["level"]) or NO_LEVEL          # 0: följdrådet på kaptenens egen order

    def _saves(self, r, level: int) -> bool:
        """Rådens ordning (`sim/advice.py`): att rädda båten (1) eller undkomma (2) är skälet mot ett råd på en lägre nivå."""
        return self._level(r) <= 2 and self._level(r) < level

    def _planned(self, axis: str, first: str, then: str) -> bool:
        if then == "eng.suggest.cavitation" and "djup" in self.followed:        # grundare, på besättningens eget råd: farten är för hög nu
            t, before, after, *_ = self.followed["djup"]
            if self.g.now - t <= TURNED_S and after < before:
                return True
        if then == "eng.suggest.cavitation" and self.g.now - self.own_up_t <= TURNED_S:         # … eller på kaptenens egen order
            return True
        return any(a == axis and first.startswith(f) and then.startswith(t) for a, f, t in PLANNED)

    def _elsewhere(self, axis: str, first: str, then: str, new, given: float | None = None) -> bool:
        """Är läget ett annat än när det första rådet kom? Efter en för trång råk: båten har flyttat sig längre än råken var lång, så det är en
        annan; efter "djup 60 igen" när radion lyssnat: minst en båtlängd bort. Efter en gir från grundet: bottnen bär på den nya kursen. Annars
        är det samma råk som först dömts ut, eller tillbaka mot grundet, och kommer kursen tillbaka en gång till inom timmen är det pendling. Ned mot råken i ordern efter vägen upp: bara om masterna var uppe däremellan.
        Mot fraktfartyget efter lyssningen akterut: bara när sonar sagt att det är tomt, och efter giren mot en tappad kontakt bara när sonar
        sagt att den hörs igen. `given` är tiden för det första rådet när paret är två
        givna råd (`råd_mot_varandra`), där `first` inte behöver vara följt: då gäller beskedet bara om just det rådet följdes."""
        o = self.g.boat.state
        if (axis, first, then) == TAIL_FOUND:
            return self.shadower not in self.heard_at_turn      # hördes den redan gick giren mot den, och det är ett fel
        if axis in LISTENED_ASTERN[0] and first.startswith(LISTENED_ASTERN[1]) and then == LISTENED_ASTERN[2]:
            f = self.followed.get(axis)         # sonar har sagt att det är tomt sedan giren följdes: lyssningen är gjord
            if f is None or not f[3].startswith(LISTENED_ASTERN[1]) or self.astern_clear_t < f[0]:
                return False
            return given is None or f[0] >= given       # en ny gir som ingen följt ursäktas inte av den förra lyssningen
        if axis == HEARD_AGAIN[0] and first.startswith(HEARD_AGAIN[1]) and then == HEARD_AGAIN[2]:
            f, lost = self.followed.get(axis), self.lost_astern     # sonar har sagt att kontakten hörs igen sedan giren mot den följdes
            if f is None or lost is None or not f[3].startswith(HEARD_AGAIN[1]) or f[5] != lost[0] or self.heard_again.get(lost[1], -10**9) < f[0]:
                return False
            return given is None or f[0] >= given
        if (axis, first, then) == UP_AND_ON:
            return self.up_t >= self.followed["djup"][0]        # masterna var uppe: ärendet är gjort, och nu gäller platsen i ordern
        if (axis, first, then) == LISTENED:
            return distance(o.x, o.y, *self.followed_at["djup"]) > MOVED_NM
        if axis == NARROW[0] and first == NARROW[1] and then == NARROW[2]:
            return self.narrow is not None and distance(o.x, o.y, *self.narrow[:2]) > self.narrow[2]
        if axis != ROUNDED[0] or first not in ROUNDED[1] or then != ROUNDED[2]:
            return False
        if 0 < self.g.now - self.rounded_t < ROUNDED_AGAIN_S:
            return False
        sb, a = self.g.world.env.seabed, math.radians(new)
        if sb is not None and any(sb.depth_at(o.x + r * math.sin(a), o.y + r * math.cos(a)) <= max(o.depth, o.ordered_depth) + ROUNDED_CLEAR_M
                                  for r in (ROUNDED_NM * i / 20 for i in range(1, 21))):
            return False
        self.rounded_t = self.g.now
        return True

    def _captains(self, r, order: str) -> bool:
        """Får bara kaptenen svara ja på rådet, inte starpom (`starpom.in_mandate`: ytläget, och vägen upp bara för en rapport)?"""
        from sim.stations.starpom import FirstOfficer, in_mandate
        return not in_mandate(self.g, order) or self.g.station(FirstOfficer)._only_for_report(r, order)

    def waits_for_captain(self) -> bool:
        """Ligger båten rätt i starpoms befäl: under råken vid platsen i ordern, eller med ett obesvarat råd om att gå någonstans som bara kaptenen
        kan svara på? Rådet går ut efter fem minuter, så oraklet minns det självt."""
        return self._nav()._under_lead() or self.g.now - self.captains_t <= CAPTAINS_S

    def _possible(self, r, order: str) -> None:
        """Råd som inte går att följa."""
        g, b = self.g, self.g.boat
        moves = self._moves(order)
        o = b.state
        if "djup" in moves:
            new = moves["djup"][1]
            sb = g.world.env.seabed
            if sb is not None and new >= sb.depth_at(o.x, o.y) - 1 and new > o.depth + 1:
                self.flag("råd_omöjligt", f"{r.type} '{order}': botten på {sb.depth_at(o.x, o.y):.0f} m här", once_key=r.type)
            elif new > b.test_depth() + 1 and new > o.ordered_depth:
                self.flag("råd_omöjligt", f"{r.type} '{order}': provdjupet är {b.test_depth():.0f} m", once_key=r.type)
        if "fart" in moves and moves["fart"][1] > b.turbine_max_speed() + 0.5:
            self.flag("råd_omöjligt", f"{r.type} '{order}': maskinen gör {b.turbine_max_speed():.0f} kn", once_key=r.type)
        depth = moves["djup"][1] if "djup" in moves else o.ordered_depth
        if depth > MAST_M:
            for part in split_orders(order):
                parsed = g.registry.parse(part)
                if any(isinstance(parsed, st.MAST_ORDERS) for st in g.stations if st.MAST_ORDERS):
                    self.flag("råd_omöjligt", f"{r.type} '{order}': masterna på {depth:.0f} m", once_key=r.type + "mast")

    # --- orderna -------------------------------------------------------------------
    def _ordered(self, e) -> None:
        """En order: är det besättningens råd kaptenen följer? Läget före ordern är sekundens (`prev`): stationerna kan ha verkställt den."""
        g, axis = self.g, AXES.get(type(e.order).__name__)
        # starpom ger också order enligt kaptenens direktiv (`stations/directives.py`): de är inget råd han följt
        followed = g.accepting or e.by == "starpom" and self.pending is not None and e.text in split_orders(self.pending[1])
        if followed or axis is not None and e.by == "captain":
            self.captains_t = -10**9                # han har svarat ja, eller själv flyttat båten (nej: `order.declined`)
        if followed and self.pending is not None:
            self.accepted[self.pending] = g.now
            if self.pending[0].startswith(("radio.prewarn", "radio.clear", "radio.closing", "radio.opening")):
                self.wait_until = g.now + WAIT_S
        if not followed and e.by == "captain" and not type(e.order).__name__.startswith(("Accept", "Decline", "Ask")):
            self.same.clear()                       # kaptenen gör något annat: samma råd igen är då inget tjat
            self.suggested.clear()
        if followed and self.pending is not None and self.pending[0].startswith(ANSWERS):
            self.escape, self.escape_t = None, g.now    # det beordrade läget läses när ordern är verkställd (`tick`)
        elif followed and self.pending is not None and self.pending[0] == "nav.suggest.shoal" and g.now - self.escape_t <= TURNED_S and self.escape == (self.prev.get("djup"), self.prev.get("fart")):
            self.escape = None                          # navigatören lyfte oss över ett grund mitt i undanmanövern: den pågår ännu
        if axis is None:
            return
        name, new = axis[0], getattr(e.order, axis[1])
        if name == "djup" and new >= g.boat.state.depth + 20 or name == "fart" and new >= 18 and not getattr(e.order, "astern", False):
            self.evaded_t = g.now
        if name == "fart":
            self.own_stop = new == 0 and not followed
            new = -new if getattr(e.order, "astern", False) else new
        if followed and self.pending is not None:
            if self._way(name, self.prev.get(name), new):
                self.followed_at[name] = (g.boat.state.x, g.boat.state.y)
                self.followed[name] = (g.now, self.prev.get(name), new, self.pending[0], self.pending_level, self.pending_t)
        else:
            if name == "djup" and self.prev.get(name) is not None and new < self.prev[name]:
                self.own_up_t = g.now
            self.followed.pop(name, None)           # kaptenens egen order: ett nytt läge
            self.advice.pop(name, None)

    # --- varje tick ----------------------------------------------------------------
    def tick(self) -> None:
        super().tick()
        g, b = self.g, self.g.boat
        now, o = g.now, b.state
        self.measure["jagad"] += g.knowledge.hunted(now)
        if o.depth <= MAST_M:
            self.up_t = now
        if self.escape is None:
            self.escape = (o.ordered_depth, o.ordered_speed)
        self.prev = {"kurs": o.ordered_course, "fart": o.ordered_speed, "djup": o.ordered_depth, "drivning": b.sys.propulsion}
        if (st := self._state()) != self.state:
            self.state, self.reason_t = st, now
        if now % 60 == 0 or not self.ids:
            self.ids |= {v.id for v in g.world.contacts} | {x.id for x in g.world.all_boats}
        if now % 10 == 0:
            self._still()
            self._tasks()
            self._entry()
        self._dangers()

    def _still(self) -> None:
        g, b, nav = self.g, self.g.boat, self._nav()
        o, k, s = b.state, g.knowledge, b.sys
        if not self.says_yes or abs(o.speed) > STILL_KN or o.depth <= STILL_DEPTH_M or s.on_bottom or s.settle or self.own_stop or g.now < self.wait_until \
                or nav.vak is not None or k.hunted(g.now) or k.torpedo_alarm(g.now) or g.over \
                or nav.steer is not None and type(nav.steer).__name__ in ("Wait", "Station"):
            self.still_t = None
            return
        self.still_t = g.now if self.still_t is None else self.still_t
        if g.now - self.still_t >= STILL_S:
            self.flag("stilla", f"still på {o.depth:.0f} m i {(g.now - self.still_t) // 60} min, beordrad fart {o.ordered_speed:.0f}, "
                      f"uppdrag {', '.join(sorted(k.order_tasks)) or 'inget'}", once_key=str(self.still_t))

    def _tasks(self) -> None:
        g, a = self.g, self._staff()
        if a is None or getattr(g.world, "epoch", None) is None:
            return
        now, k = g.now, g.knowledge
        told = a.n if a.task is not None and a.told_t is not None else None
        if told is not None and told != self.told_n:
            done = {d["n"] for d in a.done}
            if self.told_n is not None and self.told_n not in done and a.transfer is None and not a.recall_queued:
                self.flag("ny_order_under_pågående", f"uppdrag {told} ({a.task.kind}) innan uppdrag {self.told_n} är avgjort",
                          once_key=str(told))
            self.told_n = told
            self.staff_done = None
            self._in_time(a)
        if self.crew_done is not None:
            n, t = self.crew_done
            if told != n:
                self.crew_done = None
            elif now - t > DISAGREE_S:
                self.flag("oense_om_uppdraget", f"besättningen sa klart för {(now - t) // 60} min sedan, staben har kvar "
                          f"uppdrag {n} ({a.task.kind})", once_key=str(n))
                self.crew_done = None
        if a.done and a.done[-1]["n"] == self.told_n and told is None and a.done[-1]["result"] in GOOD:
            if self.staff_done is None or self.staff_done[0] != self.told_n:
                self.staff_done = (self.told_n, now, frozenset(k.order_tasks))
            n, t, tasks = self.staff_done
            if a.done[-1]["kind"] in CREW_KNOWS and now - t > DISAGREE_S and tasks == k.order_tasks and a.done[-1]["kind"] in tasks:
                self.flag("oense_om_uppdraget", f"staben avgjorde uppdrag {n} ({a.done[-1]['kind']}: {a.done[-1]['result']}) för "
                          f"{(now - t) // 60} min sedan, ordern ombord är {', '.join(sorted(tasks))}", once_key=str(n))

    def _in_time(self, a) -> None:
        """Går platsen att nå innan tiden är ute, när ordern kommer?"""
        g, t = self.g, a.task
        end = getattr(t, "t_done", None)
        if end is None:
            return
        left = end - g.now
        at = getattr(t, "at", None)
        if at is None and not (t.targets and t.targets[0].state.speed < 1):
            at = None
        elif at is None:
            at = (t.targets[0].state.x, t.targets[0].state.y)
        o = g.boat.state
        need = distance(o.x, o.y, *at) / TASK_KN * 3600.0 if at is not None else 0.0
        if need > left:
            self.flag("uppdrag_för_kort", f"uppdrag {a.n} ({t.kind}): {need / 60:.0f} min dit i {TASK_KN:.0f} kn, "
                      f"{left / 60:.0f} min kvar", once_key=str(a.n))

    def _entry(self) -> None:
        g = self.g
        if g.now - self.entered_t > ENTRY_S or self.entered_t == 0 and getattr(g.world, "epoch", None) is None:
            return
        o, a = g.boat.state, self._staff()
        mine = {v.id for v in (*a.task.targets, *a.task.vessels)} if a is not None and a.task is not None else set()
        for v in g.world.contacts:
            limit = SUB_NM if v.kind == "submarine" and v.id not in mine else ENTRY_NM
            if v.side == "enemy" and not v.sunk and v.kind in HOSTILE and (r := distance(o.x, o.y, v.state.x, v.state.y)) < limit:
                self.flag("fiende_vid_inträdet", f"{v.kind} på {r:.1f} nm {(g.now - self.entered_t) // 60} min efter inträdet",
                          once_key=v.id)

    # --- faran ---------------------------------------------------------------------
    def _charge(self, e) -> None:
        if e.real and e.near:
            if self.g.now - self.charge_t > 300:            # den första i en serie
                self.danger["sjunkbomb"] = self.g.now
            self.charge_t = self.g.now

    def _dangers(self) -> None:
        g, k, now = self.g, self.g.knowledge, self.g.now
        if g.over:
            self.danger.clear()
            return
        if k.torpedo_t == now and now - self.danger.get("torped sedd", -10**9) > 300:
            self.danger["torped"] = now
        if k.torpedo_t == now:
            self.danger["torped sedd"] = now
        if now % 10 == 0:
            self._destroyers()
        for what in ("torped", "sjunkbomb", "jagare"):
            t = self.danger.get(what)
            if t is None:
                continue
            if what == "jagare" and not self.says_yes:           # tiger han eller säger nej glesas råden ut: bara torpeden och bomberna
                del self.danger[what]
            elif what == "sjunkbomb" and self._cornered():
                del self.danger[what]
            elif what == "jagare" and self.stays_t >= t - NEAR_S:
                del self.danger[what]
            elif self.answered_t >= t - (DANGER_S if what == "torped" else NEAR_S) or self._evading(what, t):
                del self.danger[what]
            elif now - t > DANGER_S:
                if what == "jagare" and not k.hunted(now) and self._gone_by():
                    continue
                del self.danger[what]
                o = g.boat.state
                self.flag("fara_utan_råd", f"{what}, inget råd på {now - t} s (djup {o.depth:.0f}, fart {o.speed:.0f}, "
                          f"{'jagade' if k.hunted(now) else 'inte jagade'})", once_key=f"{what}{now // 1800}")

    def _gone_by(self) -> bool:
        """Jagaren snuddade vid gränsen och är utanför den igen utan att ha jagat oss: ingen fara att svara på. Är en annan innanför räknas faran
        från när den kom."""
        o = self.g.boat.state
        near = {v.id for v in self.g.world.contacts if not v.sunk and distance(o.x, o.y, v.state.x, v.state.y) < DANGER_NM}
        self.danger_by = {i: t for i, t in self.danger_by.items() if i in near}
        self.danger.pop("jagare", None)
        if self.danger_by:
            self.danger["jagare"] = min(self.danger_by.values())
        return self.g.now - self.danger.get("jagare", self.g.now) <= DANGER_S

    def _cornered(self) -> bool:
        """Inget kvar att föreslå mot bomberna: så djupt som botten eller skrovet tillåter, och båten kan inte springa (reaktorn nere) eller gör redan
        det besättningen nyss föreslog, fortare än smygfarten (i den har den ett råd, `evasion._bombed_slow`). Eller den går redan i den högsta
        farten utan kavitation på djupet: en gir i det läget prövades och hjälpte inte (`kalibrering/README.md`, Fara utan råd)."""
        return self._deepest() and (self.g.boat.max_speed() <= CRAWL_KN or self._as_fast_as_it_goes() or self.g.now - self.escape_t <= TURNED_S and
                                    self.escape is not None and CRAWL_KN < self.escape[1] <= self.g.boat.state.ordered_speed)

    def _as_fast_as_it_goes(self) -> bool:
        """Går båten (inte bara beordrad: den kan ligga på botten) i den högsta farten utan kavitation? Är farten över gränsen, hur lite det än
        är, finns det ett råd kvar: sakta (`EngineeringStation._cavitates_steadily`)."""
        o, cav = self.g.boat.state, cavitation_speed(self.g.boat.state.ordered_depth)
        return int(cav) - 1 <= o.ordered_speed <= cav and o.ordered_speed > BOMBED_KN and o.speed > CRAWL_KN and not self.g.boat.sys.on_bottom

    def _deepest(self) -> bool:
        """Ligger vi så djupt som botten tillåter här?"""
        from sim.stations.navigation import NavigationStation
        limit = self.g.station(NavigationStation).depth_limit()
        return limit is not None and self.g.boat.state.ordered_depth > limit - DEEPER_M

    def _destroyers(self) -> None:
        g, now, o = self.g, self.g.now, self.g.boat.state
        war = getattr(getattr(g.world, "epoch", None), "phase", "krig") == "krig" or g.knowledge.hunted(now)
        for v in g.world.contacts:
            if v.kind != "destroyer" or v.side != "enemy" or v.sunk:
                continue
            r = distance(o.x, o.y, v.state.x, v.state.y)
            r0, t0 = self.near.get(v.id, (r, now))
            if war and r < DANGER_NM <= r0 and self._held(v) and not self._known_near(v):
                continue                    # besättningen vet inte avståndet än: räknas från när den vet det
            if r >= DANGER_NM * 1.5:
                self.near.pop(v.id, None)
                continue
            if v.id not in self.near or now - t0 >= 60:
                self.near[v.id] = (r, now)
            if war and r < DANGER_NM <= r0 and self._held(v):
                if "jagare" not in self.danger:
                    self.danger["jagare"], self.danger_by = now, {}
                self.danger_by[v.id] = now
                self.near[v.id] = (r, now)

    def _known_near(self, v) -> bool:
        """Kan besättningen veta att jagaren är nära: plottets lösning (minst osäker) eller en ping så stark (`SonarRoom.ping_within`)?"""
        from sim.stations.sonar_room import SonarRoom
        sonar, now = self.g.station(SonarRoom), self.g.now
        tr = self.g.knowledge.track(sonar.sensor.designation_of(v.id))
        if sonar.ping_within(DANGER_NM, 60):
            return True
        if (s := tr.solution) is None or s.quality < Quality.OSAKER:
            return False
        h = (now - s.t) / 3600
        return distance(*self.g.own_position_estimate(), s.x + s.state[2] * h, s.y + s.state[3] * h) < DANGER_NM * 1.5

    def _held(self, v) -> bool:
        from sim.stations.sonar_room import SonarRoom
        d = self.g.station(SonarRoom).sensor.designation_of(v.id)
        tr = self.g.knowledge.track(d) if d else None
        return tr is not None and tr.held

    def _evading(self, what: str, since: int) -> bool:
        """Båten undviker: order djupare eller språng sedan faran började, eller (en jagare) tyst under skiktet eller så djupt det går, eller mitt i
        undanmanövern besättningen föreslog (samma beordrade djup och fart som då), eller på väg till botten."""
        o, layer = self.g.boat.state, getattr(self.g.world.env.profile, "layer_depth", None)
        return what == "jagare" and layer is not None and o.depth > layer and o.ordered_speed <= 6 or \
            what == "jagare" and (self.g.boat.sys.on_bottom or self.g.boat.sys.settle) or \
            what == "jagare" and o.ordered_speed <= CRAWL_KN and self._deepest() or \
            what == "jagare" and self.escape == (o.ordered_depth, o.ordered_speed) or \
            self.evaded_t >= since


def _val(x) -> str:
    return f"{x:.0f}" if isinstance(x, (int, float)) else str(x)
