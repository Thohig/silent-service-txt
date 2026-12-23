"""Beredskap och stridslarm i två steg (SL1, kaptenens beslut 2026-12-23).

Vakthavande ser hotet komma ur plottet och hörseln (kunskapen, aldrig sanningen):

- **Beredskap** (`off.ready`): en lugn rapport utan larmljud, med skälet och minuterna. Kaptenen hinner tänka.
- **Stridslarm** (`off.battle_stations`): revun. Genast när de har oss eller skjuter, annars när hotet är nära.

Samma steg sägs igen först när det varit lugnt en halvtimme (`CALM_S`); höjningen från beredskap till stridslarm får
komma när som helst, och efter ett stridslarm är beredskap ingen nyhet. Det är rapporter: råden följer sina egna nivåer
(`sim/advice.py`). Med starpom i befälet ringer telefonen för beredskap och stridslarmet kallar till centralen (`starpom.py`)."""
from __future__ import annotations

import math

from .. import phrases
from .. import russian as R
from ..fmt import minutes as minutes_text
from ..knowledge import submerged_submarine
from ..reports import Quality
from ..russian import ru

CALM_S = 1800               # så länge utan samma hot innan steget sägs igen
SIGN_DELAY_S = 6            # vakthavande ropar efter sonars rapport
STEP_S = 10                 # plottet prövas så här ofta, och hotet ska stå sig två gånger i rad
READY, BATTLE = 1, 2
NEAR_NM = 1.5               # hit räknas minuterna: anfallsavstånd
READY_MIN, BATTLE_MIN = 10.0, 5.0
CLOSING_KN = 4.0            # långsammare närmande än så är inte "på väg mot oss"
SUB_NM = 4.0
SOLUTION_S = 600            # blir lösningen dålig när de närmar sig räknas den sista användbara fram, högst så länge
FRIEND_NM = 2.0             # en av våra båtar som staben meddelat ligger så nära: det är troligen den
AIR_S = 60                  # så länge efter radarvarnaren eller bojen gäller hotet från luften
WARSHIPS = ("jagare", "örlog", "krigs", "eskort", "fregatt", "korvett")


class AlertMixin:
    # klassvärden för äldre sparfiler (`_hunt_seen`, senast stridslarmets hot gällde, sätts i `OfficerStation.__init__`)
    _ready_t: int = -10**9                      # senast beredskapens hot gällde
    _heard_from_t: int = -10**9                 # tecken från vakten före kaptenen larmar inte
    _alert_sols: dict | None = None             # plottets senaste användbara lösning per kontakt
    _alert_prev: tuple[tuple[str, int], ...] = ()   # förra prövningens hot: (vem, steg)

    def _alert_handover(self) -> None:
        """Kaptenen tar över: stegen under vakten före hörde kaptenen aldrig. Det som ännu gäller sägs på nytt."""
        self._heard_from_t = self.now
        self._hunt_seen = self._ready_t = -10**9

    def _usable(self, tr):
        """Plottets lösning när den är minst osäker, annars den senaste som var det (högst `SOLUTION_S` gammal)."""
        sols = self._alert_sols if self._alert_sols is not None else {}
        self._alert_sols = sols
        if tr.solution is not None and tr.solution.quality >= Quality.OSAKER:
            sols[tr.designation] = tr.solution
        sol = sols.get(tr.designation)
        return sol if sol is not None and self.now - sol.t <= SOLUTION_S else None

    def _battle_watch(self) -> None:
        if (sign := self._alert_sign()) is not None and sign[0] > max(self._hunt_seen, self._heard_from_t):
            self._raise(BATTLE, *sign, delay=SIGN_DELAY_S)
        if (own := self._own_attack()) is not None:
            self._raise(own[0], self.now, own[1])
        if self.now % STEP_S:
            return
        if (air := self._air_t()) > max(self._ready_t, self._heard_from_t) and self.now - air <= AIR_S:
            self._raise(READY, air, "air")
        prev = dict(self._alert_prev)
        threats = self._plot_threats()
        self._alert_prev = tuple((d["designation"], level) for level, _, _, d in threats)
        steady = [(min(level, prev.get(d["designation"], 0)), minutes, why, d) for level, minutes, why, d in threats]
        steady = [s for s in steady if s[0] >= READY]
        if steady:
            level, _, why, d = min(steady, key=lambda s: (-s[0], s[1]))
            self._raise(level, self.now, why, d)

    def _raise(self, level: int, t: int, why: str, data: dict | None = None, delay: int = 0) -> None:
        """Hotet `why` gäller vid `t`: säg steget om det var lugnt."""
        data = {"why": why, **(data or {})}
        if level == BATTLE:
            calm, self._hunt_seen = t - self._hunt_seen > CALM_S, max(t, self._hunt_seen)
            self._ready_t = max(t, self._ready_t)
            if calm:
                self.say("off.battle_stations", data, kind="info", alarm=True, extra_delay=delay)
            return
        calm, self._ready_t = t - self._ready_t > CALM_S, max(t, self._ready_t)
        if calm:
            from .starpom import FirstOfficer
            self.say("off.ready", data, kind="info")
            # Som en ny kontakt. Kaptenens egen order rör inte tiden, och har starpom befälet sänker starpom den med telefonen.
            if why != "attack" and self.game.time_scale > 1 and not self.game.station(FirstOfficer).in_command:
                self.game.set_time_scale(1, "beredskap")

    # --- hoten ur kunskapen -------------------------------------------------------
    def _shadowed(self) -> bool:
        """I fred: följer de oss bara, med signallampan?"""
        k = self.game.knowledge
        return k.followed(self.now) and not k.at_war()[0]

    def _alert_sign(self) -> tuple[int, str] | None:
        """Det senaste tecknet på att de har oss eller skjuter: (tid, skäl)."""
        k = self.game.knowledge
        signs = [(c.t, "charges") for c in k.charges[-5:] if c.real and c.near]
        signs += [(k.torpedo_t, "torpedo"), (k.shelled_t, "guns"), (k.doors_t, "doors")]
        if not (self._shadowed() and k.pinged_t == k.hunt_t):
            signs.append((k.hunt_t, "splash" if k.hunt_why == "splash" else "hunted"))
        t, why = max(signs, key=lambda s: s[0])             # vid lika tid det första: det säger mer än "de har oss"
        return (t, why) if t > -10**9 else None

    def _own_attack(self) -> tuple[int, str] | None:
        nav = self._nav()
        if self.now - nav.attack_arrived_t <= 1 and not self.game.knowledge.torpedo_exercise:
            return BATTLE, "position"
        if nav.goal == "attack" and not self.game.knowledge.torpedo_exercise:
            tr = self.game.knowledge.track(nav.steer.designation)
            if tr is None or not tr.friendly:
                return READY, "attack"
        return None

    def _air_t(self) -> int:
        """Senast flyget var nära: stark flygradar, eller bojar kring oss."""
        t = self.game.knowledge.air_close_t
        return max(t if t is not None else -10**9, self._sonar().buoys_near_t())

    def _ours(self, tr) -> bool:
        """Målet för vår egen uppgift, eller ett vi själva styr mot: inget hot att larma för."""
        k, steer = self.game.knowledge, self._nav().steer
        if "inspelning" in k.order_tasks and ("ubåt" in tr.classification or "Polaris" in tr.classification):
            return True
        return steer is not None and getattr(steer, "designation", None) == tr.designation

    def _plot_threats(self) -> list[tuple[int, float, str, dict]]:
        """(steg, minuter eller avstånd, skäl, data) för varje örlogsfartyg och ubåt som plottet vet nog om."""
        k, now, own = self.game.knowledge, self.now, self.own.state
        ex, ey = self.game.own_position_estimate()
        c = math.radians(own.course)
        ovx, ovy = own.speed * math.sin(c), own.speed * math.cos(c)
        out: list[tuple[int, float, str, dict]] = []
        shadowed = self._shadowed()
        for tr in k.tracks.values():
            label = tr.classification
            sub, patrol = submerged_submarine(label), "patrullbåt" in label
            if not sub and (shadowed or not patrol and not any(w in label for w in WARSHIPS)):
                continue
            if not tr.threat or (sol := self._usable(tr)) is None or self._ours(tr):
                continue
            vx, vy = sol.state[2], sol.state[3]
            x, y = sol.x + vx * (now - sol.t) / 3600.0, sol.y + vy * (now - sol.t) / 3600.0
            r = math.hypot(x - ex, y - ey)
            d = {"designation": tr.designation, "range": r}
            if sub:
                if r <= SUB_NM and k.friendly_boat_near(now, FRIEND_NM, point=(x, y)) is None:
                    out.append((READY, r, "sub", d))        # stridslarmet: luckorna eller torpeden (`_alert_sign`)
                continue
            if patrol and r <= NEAR_NM:
                out.append((BATTLE, 0.0, "patrol", d))
                continue
            ux, uy = (ex - x) / max(r, 0.01), (ey - y) / max(r, 0.01)
            theirs = vx * ux + vy * uy
            closing = theirs - (ovx * ux + ovy * uy)
            if theirs <= 0 or closing <= CLOSING_KN:
                continue
            minutes = max(0.0, r - NEAR_NM) / closing * 60.0
            if minutes <= READY_MIN:
                out.append((BATTLE if minutes <= BATTLE_MIN else READY, minutes, "patrol" if patrol else "destroyer",
                            {**d, "minutes": max(1, round(minutes))}))
        return out


# --- orden --------------------------------------------------------------------------
def _why(d: dict) -> str:
    s = f" {d['designation']}" if d.get("designation") else ""
    m = f", {minutes_text(d['minutes'])}" if "minutes" in d else ""
    match d.get("why"):
        case "destroyer":
            return f"Jagare{s} på väg mot oss{m}."
        case "patrol":
            return f"Patrullbåt{s} på väg mot oss{m}." if m else f"Patrullbåt{s} nära oss."
        case "sub":
            return f"Fientlig ubåt{s} i närheten."
        case "air":
            return "Flyget är nära."
        case "attack":
            return "Vi går till anfall."
        case "position":
            return "Vi är i skjutläge."
        case "torpedo":
            return "Torped i vattnet."
        case "charges":
            return "Skarpa sjunkbomber nära oss."
        case "splash":
            return "Laddningar i vattnet."
        case "guns":
            return "De skjuter på oss."
        case "doors":
            return "De öppnar torpedrören."
    return "Fienden har troligen kontakt med oss."


def _why_ru(d: dict) -> str:
    m = f", {R.count(d['minutes'], R.MINUTE)}" if "minutes" in d else ""
    match d.get("why"):
        case "destroyer":
            return f"Эсминец идёт на нас{m}."
        case "patrol":
            return f"Сторожевой катер идёт на нас{m}." if m else "Сторожевой катер рядом."
        case "sub":
            return "Рядом подводная лодка противника."
        case "air":
            return "Авиация рядом."
        case "attack":
            return "Выходим в атаку."
        case "position":
            return "Мы в точке залпа."
        case "torpedo":
            return "Торпеда в воде."
        case "charges":
            return "Глубинные бомбы рядом."
        case "splash":
            return "Бомбы в воде."
        case "guns":
            return "По нам ведут огонь."
        case "doors":
            return "Противник открывает торпедные аппараты."
    return "Противник, видимо, обнаружил нас."


phrases.register({
    "off.ready": lambda d: f"Kapten, vakthavande. {_why(d)} Klart till strid.",
    "off.battle_stations": lambda d: f"{ru('Boevaja trevoga')}! Stridslarm, alla man till stridsstationerna. {_why(d)}",
})
phrases.register_ru({
    "off.ready": lambda d: f"{R.CAPTAIN}, вахтенный офицер. {_why_ru(d)} К бою готовы.",
    "off.battle_stations": lambda d: f"Боевая тревога! Боевая тревога! {_why_ru(d)}",
})
