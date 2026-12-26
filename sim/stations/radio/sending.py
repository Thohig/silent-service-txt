"""Sändningen: rapporten, pejlrisken, kortvågens utstrålning och råden om när vi går upp."""
from __future__ import annotations

import dataclasses
import math

from ...advice import EVASIONS, Level
from ...duellen import DUELS, KEPT_S, is_quarry
from ...entities import Emission
from ...dispatch import MAX_CONTACTS, ReportedContact, SentReport, compose, contacts_of, reportable
from ...geo import angle_diff, distance
from ...reports import Quality
from ...ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH
from ...pejlplatsen import LONG_S
from ..officer import is_big_ship
from .common import (
    AIR_LEFT_S, AIR_QUIET_S, CLEAR_REPEAT_S, CLOSING_WARN_S, HURRY_KN, ICE_SUGGEST_S, LOOK_WAIT_S, LOST_RECENT_S, LIGHTS_NEED, LINE_KEPT_S, LINE_NEAR_NM, POOR_NEAR_F, POST_NEAR_NM, PREWARN_S, RADIO_SAFE_NM, REPORT_SUGGEST_S, SCOUT_KEPT_S, SCOUT_NEAR_S, SCOUT_SAFE_NM,
    RISK_LONG_S, RISK_MID_NM,
    RISK_MID_S, RISK_NEAR_NM, UP_RECEIVE_S, VLF_DEPTH, VLF_RECEIVE_S, VLF_UP_DEPTH, WAIT_SOON_S,
)

HELO_TIME_LEFT_S = 3600      # så nära orderns slut väntar rapporten inte på helikoptern
NOT_THE_FORCE = frozenset({"följ", "bevakning", "frakt", "linjen", "fyrar", "råken", "avledning", "första"}) | DUELS     # `rapport` om något annat än styrkan


FORCE_RADIUS_NM = 3.0       # styrkan i spaningen: så långt från dess mitt går fartygen och eskorten …
FORCE_SIGMAS = 2.5          # … utöver osäkerheten i läget staben gav, framräknat med kursen och farten i ordern …
FORCE_OWN_SIGMA_NM = 2.0    # … och i vår egen lösning, högst så här mycket
FORCE_COURSE = 75.0         # eskorten sicksackar kring styrkans kurs; en jagare på väg åt ett annat håll hör inte dit …
FORCE_MOVES_KN = 4.0        # … om den går


def _warship(tr) -> bool:
    return "jagare" in tr.classification or "ubåt" in tr.classification


def _at_least(sol) -> float:
    """Avståndet att räkna med. En dålig lösning: kanske närmare (1σ, högst POOR_NEAR_F av avståndet: annars var varje
    örlogsfartyg med dålig lösning nära), avståndet är bara en gissning."""
    return sol.range_nm - (min(sol.range_sigma, POOR_NEAR_F * sol.range_nm) if sol.quality < Quality.OSAKER else 0.0)


class SendingMixin:
    """Sändningen och dess risk, som RadioStation ärver. Risken bedöms ur plottet (kunskap)."""

    _force: tuple[ReportedContact, ...] = ()     # spaningens lösningar, antecknade medan plottet har dem (`_keep_force`)
    _ranges: tuple[tuple[int, str, float], ...] = ()     # örlogsfartygens avstånd i plottet nyss: (tid, beteckning, sjömil) (`_keep_ranges`)

    # --- rapporten ------------------------------------------------------------------
    def _events(self) -> tuple[str, ...]:
        """Det som hänt sedan förra rapporten (ur kunskapen)."""
        since = self.sent[-1].t if self.sent else -10**9
        out = []
        if self._photo_t is not None and self._photo_t > since:
            out.append("photo")
        if self._hit_t is not None and self._hit_t > since:
            out.append("hit")
        if self.game.knowledge.hunt_t > since:
            out.append("hunted")
        return tuple(out)

    def draft(self, kind: str = "full", target: str | None = None) -> SentReport:
        """Rapporten som den skulle se ut nu (för sändningen och för förslagen)."""
        nav = self._nav()
        x, y = self.game.own_position_estimate()
        sigma = nav.uncertainty() if nav is not None else 0.0
        lights = nav.lights_seen() if nav is not None else ()
        r = compose(self.game.knowledge, self.now, (x, y, sigma), kind, target, self._events(), number=len(self.sent) + 1, lights=lights,
                    ice=nav.ice_word() if nav is not None else "")
        if kind == "full":
            now = {c.designation for c in r.contacts}
            found = (*(contacts_of(self.game.knowledge, limit=None) if self.scouting() else r.contacts),
                     *(c for c in self._kept_force() if c.designation not in now))
            if self.scouting():             # styrkan först: fem får plats
                found = sorted(found, key=lambda c: not self._of_the_force(c))
            r = dataclasses.replace(r, contacts=tuple(found[:MAX_CONTACTS]))
            if r.duration_s >= LONG_S and self.scouting() and self._spots():
                r = self._under_long(r)
        elif kind == "contact" and not r.contacts and self.world.epoch is not None:      # styrkan vi antecknat men tappat: `sänd rapport S-x` duger
            r = dataclasses.replace(r, contacts=tuple(c for c in self._kept_force() if c.designation == target)[:1])
        return r

    def _under_long(self, r: SentReport) -> SentReport:
        """Spaningens rapport utan det som gör den så lång att de pejlar oss säkert och söker här (RA5). Flera kontakter får plats (tre är 58 s):
        vilken av dem som är styrkan vet plottet inte säkert. Styrkans fartyg först, de vi hör nu före de gamla, transporterna före
        eskorten: en ensam jagare nära kan höra till någon annan."""
        tracks = self.game.knowledge.tracks
        best = sorted(r.contacts, key=lambda c: (not self._of_the_force(c), self.now - c.t > LOST_RECENT_S,
                                                 not is_big_ship(tracks[c.designation]), -int(c.quality)))
        while r.duration_s >= LONG_S and len(best) > 1:
            best.pop()
            r = dataclasses.replace(r, contacts=tuple(best))
        return r

    def _of_the_force(self, c: ReportedContact, sigma: float = 0.0) -> bool:
        """Spaningen: ligger fartyget där staben sagt att styrkan är? Läget i ordern, framräknat med dess kurs och fart till lösningens
        tid; ett örlogsfartyg ska också gå åt samma håll (eskorten). Förut dög vilket fartyg som helst som kommit efter ordern: en
        ensam jagares läge sändes, och uppgiften blev "missad"."""
        k = self.game.knowledge
        wp, tr = k.waypoints.get(k.task_place), k.tracks.get(c.designation)
        if wp is None:
            return True
        if wp.motion is not None and (tr is None or not is_big_ship(tr)) and c.speed >= FORCE_MOVES_KN \
                and abs(angle_diff(c.course, wp.motion[0])) > FORCE_COURSE:
            return False
        return distance(c.x, c.y, *wp.at(c.t)) <= FORCE_RADIUS_NM + FORCE_SIGMAS * wp.sigma(c.t) + min(sigma, FORCE_OWN_SIGMA_NM)

    def _reports_force(self, r: SentReport) -> bool:
        """Svarar rapporten på spaningsuppgiften? Andra uppgifter: varje rapport, som förut."""
        return not self.scouting() or any(self._of_the_force(c) for c in r.contacts)

    def _keep_force(self) -> None:
        """Spaningen: medan plottet har lösningar på det som kommit efter uppgiften antecknar radion dem. Jagade, eller med eskorten nära,
        sänder vi dem när det blivit lugnare; förut var lösningen då för gammal för plottet och uppgiften förlorad."""
        k = self.game.knowledge
        if not self.scouting():
            self._force = ()
            return
        new = {c.designation: c for c in contacts_of(k, limit=None) if (tr := k.tracks[c.designation]).held and not tr.friendly and not tr.benign
               and tr.first_t >= k.order_tasks_t and self._of_the_force(c, tr.solution.range_sigma)}
        self._force = (*(c for c in self._force if c.designation not in new and self.now - c.t <= SCOUT_KEPT_S), *new.values())

    def _kept_force(self) -> tuple[ReportedContact, ...]:
        """De antecknade lösningarna som är yngre än SCOUT_KEPT_S, den senaste först."""
        since = max(self.now - SCOUT_KEPT_S, self.game.knowledge.order_tasks_t)
        return tuple(sorted((c for c in self._force if c.t >= since), key=lambda c: -c.t)) if self.scouting() else ()

    def risk(self, seconds: float) -> tuple[str, Quality]:
        """Radiomannens bedömning av pejlrisken: sändningens längd och hotet i plottet."""
        near = self._far_threat()
        r_nm = near[1] if near else None
        q = Quality.GOD
        if near is not None:
            tr = next((t for t in self.game.knowledge.tracks.values()
                       if t.designation == near[0]), None)
            if tr is not None and tr.solution is not None:
                q = tr.solution.quality
        if seconds >= RISK_LONG_S or (r_nm is not None and r_nm <= RISK_NEAR_NM):
            return "stor", q
        if seconds >= RISK_MID_S or (r_nm is not None and r_nm <= RISK_MID_NM):
            return "måttlig", q
        return "liten", q

    def _truth_of(self, r: SentReport) -> dict:
        """Hur väl rapporten stämde (sanningen, bara för slutrapporten; staben vet det inte).
        Kontakternas läge räknas fram till nu med rapporterad kurs och fart."""
        from ..sonar_room import SonarRoom
        w, own = self.world, self.own.state
        x, y, _ = r.position
        out = {"t": self.now, "own_err_nm": distance(x, y, own.x, own.y), "contacts": [],
               "boat": self.own.id, "pos": [x, y, r.position[2]]}      # det staben fick veta om vårt läge
        if r.lights:
            out["lights"] = list(r.lights)
        if r.ice:
            out["ice"], out["ice_t"] = r.ice, r.t
        sensor = next((st.sensor for st in self.game.stations if isinstance(st, SonarRoom)), None)
        others = [b for b in w.all_boats if b is not self.own] if w.epoch is not None else []      # de andra spelarnas båtar (9.6)
        for c in r.contacts:
            v = next((v for v in (*w.contacts, *others) if sensor is not None
                      and sensor.designation_of(v.id) == c.designation), None)
            if v is None:
                continue
            dt_h = (self.now - c.t) / 3600.0
            px = c.x + c.speed * dt_h * math.sin(math.radians(c.course))
            py = c.y + c.speed * dt_h * math.cos(math.radians(c.course))
            out["contacts"].append({
                "designation": c.designation,
                "id": v.id,                     # sanningens id (krigsskådeplatsen, aldrig till spelaren)
                "pos_err_nm": distance(px, py, v.state.x, v.state.y),
                "course_err": abs(angle_diff(c.course, v.state.course)),
                "speed_err": abs(c.speed - v.state.speed)})
        return out

    def _transmit(self, r: SentReport) -> None:
        """Börja sända rapporten r på kortvåg."""
        secs = r.duration_s
        self.own.sys.transmit_until = self.now + secs
        self.tx_done_t = self.now + secs
        self._tx, self._tx_start = r, self.now
        self._tx_advised = not self.game.captains_own()      # besättningens förslag (RA5)
        risk, q = self.risk(secs)
        self.say("radio.sending", {"kind": r.kind, "groups": r.groups, "seconds": secs,
                                   "contacts": len(r.contacts), "risk": risk},
                 kind="ack", quality=q)

    def _emit_hf(self, seconds: float) -> None:
        """Sändningen hörs i etern så länge den pågick: fiendens pejlnät (enemy.py)."""
        self._note_sent(seconds)
        st = self.own.state
        self.world.emit_em(Emission("hf", st.x, st.y, self.own.id, self.now, duration=seconds))

    def _sought(self, tr) -> bool:
        """Ubåten duellernas order (9.6) säger att vi ska söka upp och rapportera: den är inget skäl att vänta på djupet. Förut
        "vi väntar på djupet för S-1" och strax "gå upp och rapportera S-1"."""
        return bool(self.game.knowledge.order_tasks & DUELS) and "ubåt" in tr.classification and "ytläge" not in tr.classification \
            and tr.designation not in self.quarry_sent()

    def scouting(self) -> bool:
        """Spaningsuppgiften (`rapport` i stabens order): väntar staben ännu på kurs och fart på styrkan? Då är titten mot den och
        rapporten uppdraget, och anfall får enligt ordern ske först när rapporten är sänd."""
        k = self.game.knowledge
        return "rapport" in k.order_tasks and not self.report_required and not k.order_tasks & NOT_THE_FORCE \
            and self._task_reported_t < k.order_tasks_t

    def warship_near(self, within: float = RADIO_SAFE_NM) -> bool:
        """Spaningen: har vi en jagare, patrullbåt eller ett okänt fartyg inom `within`, inte styrkans egna transporter? Inte bara
        enligt plottet nu: börjar lösningen om hoppar avståndet ut (1,9 sjömil blev 7,0 ± 6,5), och tappar sonar honom är han ändå
        kvar. I SCOUT_NEAR_S gäller därför det närmaste vi haft honom på, om inte en ny lösning som duger säger något annat, och
        så stark ping att han är där."""
        from ..sonar_room import SonarRoom
        return self._threat_near(transports=False, within=within) is not None \
            or any(r < within and self.now - t < SCOUT_NEAR_S for t, _, r in self._ranges) \
            or self.game.station(SonarRoom).ping_within(within, SCOUT_NEAR_S)

    def _keep_ranges(self) -> None:
        """Plottets avstånd till örlogsfartygen, för `warship_near`. En lösning som duger ersätter det vi antecknat."""
        old = [x for x in self._ranges if self.now - x[0] < SCOUT_NEAR_S]
        for tr in self.game.knowledge.tracks.values():
            if (sol := tr.solution) is None or not tr.threat or not _warship(tr) or self._sought(tr):
                continue
            if sol.quality >= Quality.OSAKER:
                old = [x for x in old if x[1] != tr.designation]
            old.append((self.now, tr.designation, _at_least(sol)))
        self._ranges = tuple(old)

    def _too_near_to_report(self) -> bool:
        """Är hotet för nära för uppgiftens rapport? Styrkan har alltid eskort: med fem sjömil till varje jagare blev
        rapporten aldrig sänd, så spaningen tar risken ned till tre, och säger den (`escort_word`)."""
        return self.warship_near(SCOUT_SAFE_NM) if self.scouting() else self._threat_near() is not None

    def escort_word(self) -> dict:
        """Risken att säga i spaningens råd: örlogsfartyget inom RADIO_SAFE_NM och hur säkert avståndet är, annars det som
        plottet tappat och inte vet var det är."""
        if not self.scouting():
            return {}
        near = self._threat_near(transports=False)
        if near is not None:
            q = self.game.knowledge.tracks[near[0]].solution.quality
            return {"escort": near[0], "escort_range": near[1], **({"escort_q": int(q)} if q < Quality.GOD else {})}
        lost = self._threat_lost()
        return {"escort": lost[0], "escort_lost": lost[1]} if lost is not None else {}

    def _threat_near(self, sure_only: bool = False, transports: bool = True, within: float = RADIO_SAFE_NM) -> tuple[str, float] | None:
        """Närmaste hotkontakt som plottet har inom `within` (beteckning, sjömil). transports: falskt räknar inte de stora
        fartygen (de är målet, och har varken sonar eller sjunkbomber). sure_only: bara de med en
        lösning som är minst osäker (inte örlogsfartygen på en dålig lösning). Ubåten ordern säger att vi ska rapportera räknas inte (`_sought`)."""
        best = None
        for tr in self.game.knowledge.tracks.values():
            sol = tr.solution
            if not tr.threat or not tr.held or sol is None or sure_only and sol.quality < Quality.OSAKER \
                    or self._sought(tr) or not transports and is_big_ship(tr):
                continue
            # ett örlogsfartyg räknas också på en dålig lösning (konvoj-kort frö 5: jagaren var säker på
            # 4,1 nm, plottet började om efter en manöver och radion föreslog djup 40; två minuter senare
            # hade jagaren oss)
            if sol.quality < Quality.OSAKER and not _warship(tr):
                continue
            if _at_least(sol) < within and (best is None or sol.range_nm < best[1]):
                best = (tr.designation, sol.range_nm)
        return best

    def _threat_lost(self, sure_only: bool = False) -> tuple[str, int] | None:
        """Ett örlogsfartyg (jagare, ubåt) som plottet tappat de senaste LOST_RECENT_S och som inte var
        säkert långt bort: (beteckning, minuter sedan). Konvoj-kort frö 5: jagaren tappades nära, radion
        föreslog djup 40 för långvågen elva minuter senare, och två minuter därefter hade jagaren oss.
        sure_only: inte de som bara har en dålig lösning (de räknas som den dåliga lösningen, `_only_poor_holds`)."""
        best = None
        for tr in self.game.knowledge.tracks.values():
            if tr.held or tr.sunk or tr.benign or tr.friendly or not tr.observations or self._sought(tr):
                continue
            c = tr.classification
            if "jagare" not in c and "ubåt" not in c:
                continue
            age = self.now - tr.observations[-1].t
            sol = tr.solution
            if sure_only and sol is not None and sol.quality < Quality.OSAKER:
                continue
            if age > LOST_RECENT_S or sol is not None and sol.quality >= Quality.OSAKER \
                    and sol.range_nm >= RADIO_SAFE_NM:
                continue
            if best is None or age < best[1]:
                best = (tr.designation, age)
        return (best[0], max(1, round(best[1] / 60))) if best else None

    def _only_poor_holds(self) -> tuple[str, float] | None:
        """Det enda som håller oss på djupet är en dålig lösning på ett örlogsfartyg (POOR_NEAR_F), hållet eller tappat
        nyss med bara den dåliga lösningen: (beteckning, plottets avstånd). None om något annat håller oss: jagade,
        anfall, flyget nära, ett hot med en lösning minst osäker inom RADIO_SAFE_NM, ett örlogsfartyg tappat nyss utan
        lösning eller med en som duger (handprovet 2026-12-20, kuba-kort frö 4, 12, 15: jagaren med "kanske 4,7–5,6
        nm" tappades under väntan och var 8–9 nm bort vid stängningen)."""
        k = self.game.knowledge
        if k.hunted(self.now) or self._attacking() or k.air_close_now() or \
                self._threat_near(sure_only=True) is not None or self._threat_lost(sure_only=True) is not None:
            return None
        near = self._threat_near()
        if near is not None:
            return near
        lost = self._threat_lost()
        if lost is None:
            return None
        tr = k.tracks.get(lost[0])
        return (lost[0], tr.solution.range_nm) if tr is not None and tr.solution is not None else None

    def _closing_time(self, i: int, w0: int) -> bool:
        """Fönstret stänger snart (CLOSING_WARN_S, högst halva fönstret): då räcker inte en dålig lösning för att vänta."""
        return w0 + self.window_len - self.now <= min(CLOSING_WARN_S, self.window_len // 2)

    def _clear_watch(self) -> None:
        """Radions "föreslår periskopdjup" (radio.clear): besvarat (ja eller nej medan det var kaptenens förslag) eller
        uppe ⇒ klart; annars (ett annat förslag kom i samma sekund, kuba-kort frö 3) upprepas det en gång efter
        CLEAR_REPEAT_S (`_clear_advice`)."""
        if self._clear_open is None:
            return
        i, t, order, seen = self._clear_open
        sug = self.game.suggestion
        ours = sug is not None and sug[0] == order and sug[2] >= t
        if self._up_order()[0] is None or i >= len(self.windows) or \
                self.now >= self.windows[i] + self.window_len or seen and sug is None:
            self._clear_open = None
            self._waiting.discard(i)
        elif ours and not seen:
            self._clear_open = (i, t, order, True)
        elif seen and not ours:
            self._clear_open = (i, t, order, False)     # ett annat förslag tog dess plats: obesvarat

    def _far_threat(self) -> tuple[str, float] | None:
        """Närmaste hotkontakt med en lösning, för att säga hur långt bort den är."""
        sols = [(tr.designation, tr.solution.range_nm) for tr in self.game.knowledge.tracks.values()
                if tr.threat and tr.held and tr.solution is not None
                and tr.solution.quality >= Quality.OSAKER]
        return min(sols, key=lambda p: p[1]) if sols else None

    def _too_late(self, end: int, up: str) -> bool:
        """Hinner vi inte upp och lyssna innan tiden stänger? Rodrens djupändring i farten vi går (som navigatören
        räknar); kräver ordern rapporten räknar radion med att vi ökar farten."""
        st = self.own.state
        vlf = up.startswith(f"djup {VLF_UP_DEPTH}")
        climb = max(0.0, st.depth - (VLF_DEPTH if vlf else ANTENNA_DEPTH if up == "antenndjup" else PERISCOPE_DEPTH))
        rate = 0.25 + 0.12 * max(st.speed, HURRY_KN if self.report_required else 0.0)
        return end - self.now < climb / rate + (VLF_RECEIVE_S if vlf else UP_RECEIVE_S)

    def _clear_advice(self, i: int, w0: int) -> None:
        """Vi väntar på djupet: föreslå antenndjup när hotet gått längre bort."""
        if self._threat_near() is not None or self.game.knowledge.hunted(self.now) or \
                self._threat_lost() is not None or self._attacking():
            return
        again = self._clear_open is not None and self._clear_open[0] == i
        if again and self.now - self._clear_open[1] < CLEAR_REPEAT_S:
            return
        far = self._far_threat()
        lost = self._lost_wait.get(i)
        d = {"designation": far[0] if far else "kontakten", "range": far[1] if far else RADIO_SAFE_NM,
             "close": self.game.clock_str(w0 + self.window_len)[:5]}
        if i in self._attack_wait:
            d = {**d, "attack_over": True}
        elif far is None and lost is not None and not (
                (risk := self.game.mast_risk()) is not None and risk.why == "hunted"):     # då säger rådet jakten i stället
            d = {"designation": lost, "quiet": LOST_RECENT_S // 60, "close": d["close"]}
        elif far is None:
            d = {"none": True, "close": d["close"]}    # förut "plottet har nu kontakten på 5,0 sjömil"
        up, _ = self._up_order()
        if up is None:
            return
        if self._too_late(w0 + self.window_len, up):
            self._waiting.discard(i)                # "vi kan gå upp", och fyrtio sekunder senare "vi missade tillfället"
            return
        if again:
            self._clear_open = None
            self._waiting.discard(i)
            self._advise(i, f"clear{i}again", "radio.clear", {**d, "what": up, "again": True}, order=up, cooldown=0)
        elif self._advise(i, f"clear{i}", "radio.clear", {**d, "what": up}, order=up, cooldown=0):
            self._waiting.add(i)                    # en gång till om det inte besvaras (`_clear_watch`)
            self._clear_open = (i, self.now, up, False)
            self._lost_wait.pop(i, None)
            self._attack_wait.discard(i)
        elif self.game.suggestion_redundant(up, self.now):
            self._waiting.discard(i)                # redan beslutat

    def _advise(self, i: int, key: str, type: str, data: dict, **kw) -> bool:
        """Ett förslag för sambandstiden i. Får det vänta (en fara går före, eller ett råd vi nyss följt) säger radion det
        en gång, och varför: en tid som stänger försvinner inte tyst."""
        end = self.windows[i] + self.window_len
        if self.suggest(key, type, data, level=Level.MISSION, deadline=end, **kw):
            self._wait_open = None if self._wait_open == i else self._wait_open
            return True
        if self.waits is not None and self.waits.until is not None and self.waits.until - self.now <= WAIT_SOON_S:
            return False                # släpper strax: inget "får vänta" och ett råd om att gå upp i samma minut
        why = self.waits.why if self.waits is not None else \
            next((c.why for c in self.game.concerns() if "shallow" in c.blocks and c.level <= Level.ESCAPE), None)
        if why is not None and i not in self._wait_said:
            self._wait_said = (*(j for j in self._wait_said if j >= i - 1), i)
            self._wait_open = i
            steady = self.waits is not None and self.waits.rule == "steady"
            self.say("radio.wait_advice", {"why": "steady" if steady else why, "close": self.game.clock_str(end)[:5]})
        return False

    def _task_target(self) -> tuple[str, Quality] | None:
        """Spaningsuppgiftens fartyg som rapporten kan säga något om (beteckning, lösningens kvalitet), eller None:
        staben vill ha rapporten och ingen rapport med kontakter har gått sedan uppgiften. Den korta lägesrapporten
        vid sambandstiderna (3.10) bär inga kontakter och räknas inte (`_task_reported_t`)."""
        k = self.game.knowledge
        if k.order_tasks & {"fyrar", "råken", "avledning"}:
            return None                     # staben vill veta om fyrarna, inte om fartygen (`_lights_report_advice`)
        if k.order_tasks & {"frakt", "linjen"}:
            return self._wanted_ship() if self.tx_done_t is None else None
        if k.order_tasks & DUELS:
            return self._quarry() if self.tx_done_t is None else None
        if "första" in k.order_tasks:
            from ..first_mission import FirstMissionOfficer
            return self.game.station(FirstMissionOfficer).to_report() if self.tx_done_t is None else None
        if self.report_required or "rapport" not in k.order_tasks or self.tx_done_t is not None \
                or ("bevakning" not in k.order_tasks and self._task_reported_t >= k.order_tasks_t):
            return None
        best = None
        # världens uppdrag (9.2): på posten gäller också handelsfartygen, och det vi ska följa kan vi ha hört redan
        post, follow = "bevakning" in k.order_tasks, "följ" in k.order_tasks
        if post and (not self._on_post() or self._post_reported()):
            return None                     # en rapport på vägen dit räknas inte: staben vill ha den från posten
        if self._too_soon_again():
            return None
        for tr in k.tracks.values():
            sol = tr.solution
            trader = post and "handelsfartyg" in tr.classification
            if not tr.held and not self._sought_kept(tr) or tr.benign and not trader or tr.friendly or sol is None or sol.quality < Quality.OSAKER:
                continue
            if follow and not any(w in tr.classification for w in ("jagare", "patrull", "ubåt")) \
                    or tr.first_t < k.order_tasks_t and not follow and not post and self._again is None:
                continue
            if self.scouting() and not any(self._of_the_force(c, sol.range_sigma) for c in contacts_of(k, tr.designation)):
                continue
            if best is None or sol.quality > best[1]:
                best = (tr.designation, sol.quality)
        return best

    def quarry_sent(self) -> set[str]:
        """Kontakterna vi sedan ordern rapporterat som ubåten staben söker."""
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        return {c.designation for kind in k.order_tasks & DUELS for r in self.sent if r.t >= k.order_tasks_t for c in r.contacts
                if is_quarry(kind, c.classification, c.x, c.y, (wp.x, wp.y))} if wp is not None else set()

    def _quarry(self) -> tuple[str, Quality] | None:
        """Ubåten staben söker i duellerna (9.6), klassad och med en lösning, och inte redan rapporterad sedan ordern: svarade
        staben att det inte var den, rapporterar vi inte samma kontakt en gång till."""
        k, best = self.game.knowledge, None
        kind, wp, sent = next(iter(k.order_tasks & DUELS)), k.waypoints.get(k.task_place), self.quarry_sent()
        for tr in k.tracks.values():
            sol = tr.solution
            if wp is None or tr.sunk or tr.designation in sent or sol is None or not reportable(k, tr) \
                    or not tr.held and self.now - sol.t > KEPT_S \
                    or not is_quarry(kind, tr.classification, sol.x, sol.y, (wp.x, wp.y)):
                continue
            if best is None or sol.quality > best[1]:
                best = (tr.designation, sol.quality)
        return best

    def _wanted(self, tr) -> bool:
        """Är spåret det staben frågat om (9.3): ett sovjetiskt fraktfartyg vi fotograferat, eller en jagare vid linjen?"""
        k = self.game.knowledge
        if "frakt" in k.order_tasks:
            return tr.freighter and tr.photo_t is not None and tr.photo_t >= k.order_tasks_t
        wp, sol = k.waypoints.get(k.task_place), tr.solution
        return "jagare" in tr.classification and wp is not None and sol is not None and not tr.sunk \
            and distance(sol.x, sol.y, wp.x, wp.y) <= LINE_NEAR_NM

    def _wanted_ship(self) -> tuple[str, Quality] | None:
        """Fartyget staben frågat om och som inte är rapporterat än (beteckning, lösningens kvalitet)."""
        k, best = self.game.knowledge, None
        if self._wanted_sent():
            return None
        for tr in k.tracks.values():
            sol = tr.solution
            if not reportable(k, tr) or not self._wanted(tr) or \
                    not tr.held and "linjen" in k.order_tasks and self.now - sol.t > LINE_KEPT_S:
                continue
            if best is None or sol.quality > best[1]:
                best = (tr.designation, sol.quality)
        return best

    def _wanted_sent(self) -> bool:
        """Har vi sedan ordern (fraktfartyget: sedan fotot) sänt en rapport med fartyget?"""
        k = self.game.knowledge
        return any(r.t >= (tr.photo_t or 0 if "frakt" in k.order_tasks else k.order_tasks_t) for r in self.sent
                   if r.t >= k.order_tasks_t for c in r.contacts
                   if (tr := k.tracks.get(c.designation)) is not None and self._wanted(tr))

    def _on_post(self) -> bool:
        """Är vi framme vid posten, enligt besticket?"""
        wp = self.game.knowledge.waypoints.get(self.game.knowledge.task_place)
        return wp is not None and distance(*self.game.own_position_estimate(), *wp.at(self.now)) <= POST_NEAR_NM

    def _post_reported(self) -> bool:
        """Har vi sedan ordern sänt en rapport med kontakter från posten (rapportens bestick, som staben räknar)?"""
        k = self.game.knowledge
        wp = k.waypoints.get(k.task_place)
        return wp is not None and any(r.contacts and r.t >= k.order_tasks_t
                                      and distance(*r.position[:2], *wp.at(self.now)) <= POST_NEAR_NM for r in self.sent)

    def _task_report_advice(self) -> None:
        """Staben har gett en spaningsuppgift (`rapport` i ordern, krigspatrullen och världspatrullen): när plottet
        har en lösning på ett fartyg som kommit efter uppgiften, föreslå att sända rapporten (inte medan fienden har
        oss), först periskopdjup om vi är djupt. Under en sambandstid gäller den också som lägesrapport, och då
        föreslås den i stället för den korta (efter rundblicken, `_report_advice`)."""
        k = self.game.knowledge
        self._keep_force()
        self._keep_ranges()
        if k.hunted(self.now) or self._too_near_to_report() or k.air_close_now() or self._attacking():
            return
        if "fyrar" in k.order_tasks:
            self._lights_report_advice()
            return
        if "råken" in k.order_tasks:
            self._ice_report_advice()
            return
        if "avledning" in k.order_tasks:
            self._decoy_report_advice()
            return
        best = self._task_target()
        kept = self._kept_force() if best is None and self.tx_done_t is None and not self._too_soon_again() else ()
        if kept:
            best = (kept[0].designation, kept[0].quality)
        if best is None:
            return
        word = {"age": max(1, round((self.now - kept[0].t) / 60))} if kept else {}
        word |= self.escort_word()
        kind = next(({"task": t} for t in ("följ", "bevakning", "frakt", "linjen", "första", *DUELS) if t in k.order_tasks), {})
        i = next((i for i, w0 in enumerate(self.windows) if w0 <= self.now < w0 + self.window_len
                  and self._report_due(i)), None) if self._report_pending() else None
        st = self.own.state
        if i is not None and st.depth <= PERISCOPE_DEPTH + 0.5 and self._look_first(i, self.windows[i]):
            return
        if st.depth <= PERISCOPE_DEPTH + 0.5:
            r, order = self.draft("full"), "sänd rapport"
            if r.duration_s >= LONG_S and self._spots() and (one := self.draft("contact", best[0])).contacts:
                # hela rapporten pejlas säkert och drar hit dem ensam (RA5); staben räknar en kontakt som svar på uppgiften
                word["whole"], r, order = r.duration_s, one, f"sänd rapport om {best[0]}"
            risk, q = self.risk(r.duration_s)
            self.suggest("task_report", "radio.suggest.task_report",
                         {"now": True, "designation": best[0], "seconds": r.duration_s,
                          "risk": risk, **kind, **word, **self.spot_word(r.duration_s)},
                         order=order, cooldown=REPORT_SUGGEST_S, quality=q, level=Level.MISSION)
        elif not self._iced_over() and not self._helo_waits():
            self.suggest("task_report_up", "radio.suggest.task_report",
                         {"now": False, "designation": best[0], **kind, **word}, order="periskopdjup",
                         cooldown=REPORT_SUGGEST_S, quality=best[1], level=Level.MISSION, needed=True,
                         about="" if kept or self.scouting() and self.game.driven_lately() else best[0],
                         follows=EVASIONS)       # jakten är över och tyst: undanmanövern är klar

    def _helo_waits(self) -> bool:
        """Väntar vägen upp för rapporten på en helikopter som doppar nära (HE1)? Förut gick vi upp mellan två dopp, och ned igen en minut senare.
        Inte när ordern har ett klockslag (duellen, eller strax före ordern går ut): där är en sen rapport ingen rapport."""
        k = self.game.knowledge
        if not self.in_world or k.order_tasks & DUELS or k.order_until is not None and k.order_until - self.now <= HELO_TIME_LEFT_S:
            return False
        from ..sonar_room import SonarRoom
        return self.game.station(SonarRoom).helo_near()

    def _iced_over(self) -> bool:
        """Är det is vi inte kan bryta ovanför, enligt navigatörens isekolod? Då kommer masterna inte upp: vägen är `vak`
        (`radio.prewarn_ice`). Radion bad om periskopdjup två minuter efter att vi stött i isen, och igen."""
        nav = self._nav()
        ice = nav.icemap.latest(self.now) if nav is not None else None
        return ice is not None and not ice.usable

    def _lights_sent(self) -> bool:
        """Har vi sedan ordern sänt en rapport som staben godtar: fyrarna, och läget vid platsen (rapportens, som staben räknar)?"""
        k, nav = self.game.knowledge, self._nav()
        return nav is not None and any(r.t >= k.order_tasks_t and len(r.lights) >= LIGHTS_NEED and nav.near_lights_place(r.position)
                                       for r in self.sent)

    def _lights_report_advice(self) -> None:
        """Fyrarna (9.4): när navigatören har sin fix på dem, sänd läget och vilka som lyste."""
        nav = self._nav()
        if nav is None or not nav.lights_done() or self._lights_sent() or self.tx_done_t is not None:
            return
        r = self.draft("short")
        if not nav.near_lights_place(r.position):
            return                          # vi har gått från platsen sedan fixen: navigatören föreslår kursen dit
        now = self.own.state.depth <= PERISCOPE_DEPTH + 0.5
        risk, q = self.risk(r.duration_s)
        self.suggest("lights_report" if now else "lights_report_up", "radio.suggest.lights",
                     {"now": now, "n": len(r.lights), "seconds": r.duration_s, "risk": risk,
                      **(self.spot_word(r.duration_s) if now else {})},
                     order="sänd kort rapport" if now else "periskopdjup",
                     cooldown=REPORT_SUGGEST_S if now else 2 * REPORT_SUGGEST_S, quality=q, level=Level.MISSION,
                     needed=True)

    def _ice_sent(self) -> bool:
        """Har vi sedan ordern sänt en rapport som staben godtar (9.5): uppe genom isen, vid platsen i ordern?"""
        k, nav = self.game.knowledge, self._nav()
        wp = nav.lead_place() if nav is not None else None
        return wp is not None and any(k.order_tasks_t <= r.t <= wp.t and r.ice and nav.near_lead_place(r.position) for r in self.sent)

    def _ice_soon(self) -> bool:
        """Är vi på väg upp, eller uppe, i råken vid platsen i ordern, och rapporten därifrån inte sänd (9.5)?"""
        nav = self._nav()
        return nav is not None and bool(nav.lead_here()) and not nav.lead_late() and not self._ice_sent() \
            and self.own.state.ordered_depth < 5        # ytläge beordrat; på periskopdjup gäller lägesrapporten som förut

    def _ice_report_advice(self) -> None:
        """Uppe i råken (9.5): sänd läget och isen. Är antennen under isen är det navigatören som tar oss dit igen."""
        if self.tx_done_t is not None or self.own.state.depth > PERISCOPE_DEPTH + 0.5 or not self.masts_free or self._ice_sent() or self._nav().lead_late():
            return
        r, nav = self.draft("short"), self._nav()
        if not r.ice or not nav.near_lead_place(r.position):
            return
        risk, q = self.risk(r.duration_s)
        self.suggest("ice_report", "radio.suggest.ice", {"seconds": r.duration_s, "risk": risk, **self.spot_word(r.duration_s)},
                     order="sänd kort rapport", cooldown=ICE_SUGGEST_S, quality=q, level=Level.MISSION, follows=("nav.", "radio."))

    def _look_first(self, i: int, w0: int) -> bool:
        """Vid sambandstiden (3.10): en rundblick i periskopet före sändningen (flyg eller fartyg nära ser vi först).
        Sant så länge vi väntar på den: ett svep eller en titt pågår, eller förslaget är yngre än `LOOK_WAIT_S`.
        Kaptenen som håller periskopet uppe har redan tittat."""
        from ..periscope import PeriscopeWatch
        try:
            p = self.game.station(PeriscopeWatch)
        except KeyError:
            return False
        if self.own.bridge_open:
            return False
        if p.mode == "hold" or p.last_look_t >= w0 - PREWARN_S:
            return False                        # periskopet hålls uppe, eller vi har tittat sedan förvarningen
        if p.mode is not None:
            return True                         # svepet eller titten pågår: sändningen efter den
        asked = self._look_asked.get(i)
        if asked is None:
            self._look_asked[i] = self.now
            self.suggest(f"report_look{i}", "radio.suggest.look", {}, order="periskop", cooldown=LOOK_WAIT_S,
                         level=Level.MISSION)
            return True
        return self.now - asked < LOOK_WAIT_S

    def _report_advice(self, i: int, w0: int) -> None:
        """Ordern kräver en rapport: föreslå periskopdjup och sedan sändningen, men inte
        medan fienden har oss (sändningen pejlas). Vid sambandstiderna (`report_windows`, 3.10) vill staben bara ha
        läget: den korta rapporten."""
        if not self._report_due(i) or self.tx_done_t is not None:
            return
        position_only = not self.report_required
        if position_only and self._ice_soon():
            return                              # rapporten uppifrån isen är också lägesrapporten (`_ice_report_advice`)
        poor_closing = self._closing_time(i, w0) and self._only_poor_holds() is not None
        if self.game.knowledge.hunted(self.now) or self._threat_near() is not None and not poor_closing or \
                self._attacking():
            return
        st, k = self.own.state, self.game.knowledge
        air_recent = k.air_close_t is not None and self.now - k.air_close_t < AIR_QUIET_S
        if st.depth <= PERISCOPE_DEPTH + 0.5:
            if not self.masts_free:
                return                          # isen ligger på masterna: sändningen nekas, fyra gånger på åtta minuter
            if position_only and self._look_first(i, w0):
                return
            if position_only and (self._task_target() is not None or self._kept_force()):
                return                          # spaningens rapport gäller som lägesrapport (`_task_report_advice`)
            if not k.air_close_now():           # flyget nära: vakthavande föreslår djup 60
                full, short = self.draft("full"), self.draft("short")
                risk, q = self.risk(full.duration_s)
                use_short = risk == "stor" and self.risk(short.duration_s)[0] != "stor"
                if position_only:
                    use_short = True
                    risk, q = self.risk(short.duration_s)
                self._advise(i, "report_send", "radio.suggest.report",
                                {"now": True, "seconds": full.duration_s, "risk": risk,
                                 "short": use_short, "short_s": short.duration_s,
                                 **({"position": True} if position_only else {}),
                                 **self.spot_word((short if use_short else full).duration_s)},
                                order="sänd kort rapport" if use_short else "sänd rapport",
                                cooldown=REPORT_SUGGEST_S, quality=q)
        elif st.depth > ANTENNA_DEPTH + 0.5 and not self._iced_over() and k.air_close_t is not None and k.air_close_t >= w0 \
                and not air_recent \
                and w0 + self.window_len - self.now >= AIR_LEFT_S:
            # flyget drev ned oss under fönstret: gå upp och se om det gått
            self._advise(i, f"report_air{k.air_close_t}", "radio.suggest.air_clear",
                            {"minutes": round((self.now - k.air_close_t) / 60),
                             "close": self.game.clock_str(w0 + self.window_len)[:5]},
                            order="periskopdjup", cooldown=REPORT_SUGGEST_S)
        elif st.depth <= VLF_DEPTH + 0.5 and not air_recent and not self._iced_over() and any(
                i in self._handled for i, w in enumerate(self.windows) if w == w0):
            self._advise(i, "report_depth", "radio.suggest.report", {"now": False},
                            order="periskopdjup", cooldown=REPORT_SUGGEST_S)
