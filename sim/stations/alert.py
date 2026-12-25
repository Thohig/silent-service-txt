"""Beredskap och stridslarm i två steg (SL1, kaptenens beslut 2026-12-23).

Vakthavande ser hotet komma ur plottet och hörseln (kunskapen, aldrig sanningen):

- **Beredskap** (`off.ready`): en lugn rapport utan larmljud, med skälet. Kaptenen hinner tänka.
- **Stridslarm** (`off.battle_stations`): revun. Genast när de har oss eller skjuter, annars när hotet är nära.

Minuterna sägs bara ur en minst god lösning, som ett spann ur dess osäkerhet och med kvaliteten; på en osäker säger vakthavande att det är osäkert. "Fientlig"
heter en ubåt bara i krig, när sonar är säker på att den inte är en av våra.

Samma steg sägs igen först när det varit lugnt en halvtimme (`CALM_S`), räknat för sig för luften, vårt eget anfall och
fartygen; höjningen från beredskap till stridslarm får komma när som helst, och efter ett stridslarm är beredskap ingen
nyhet. Ett stridslarm ur plottet tar inte bort larmet när de verkligen har oss, om det inte just blåsts (`JUST_SAID_S`). Det är rapporter: råden följer sina egna nivåer
(`sim/advice.py`). Med starpom i befälet ringer telefonen för beredskap och stridslarmet kallar till centralen (`starpom.py`)."""
from __future__ import annotations

import math

from .. import phrases
from .. import russian as R
from ..duellen import EXERCISE
from ..fmt import minutes as minutes_text
from ..knowledge import foreign_submarine, submerged_submarine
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
SUB_HELD_S = 180            # i krig räknas en ubåt (säkert fientlig, eller trolig och ingen diesel) som hållits så länge också på en dålig lösning …
POOR_NEAR_F = 0.3           # … med avståndet minus 1σ, högst så stor del av det (som radion, `radio/common.py`)
SPAN_MAX_MIN = 20           # är det senaste i minuternas spann längre bort sägs bara det tidigaste
FRESH_S = 120               # en äldre lösning är högst osäker: minuterna sägs inte
SIGN_FRESH_S = 30           # ett äldre tecken är ingen nyhet (följandet med lampan släppte, och den sista pingen gällde åter)
JUST_SAID_S = 300           # så nyss blåst stridslarm blåses inte igen när de får kontakt
FRIEND_NM = 2.0             # en av våra båtar som staben meddelat ligger så nära: det är troligen den
AIR_S = 60                  # så länge efter radarvarnaren eller bojen gäller hotet från luften
KINDS = {"air": "luft", "attack": "eget"}       # slagen av hot med var sitt lugn; de andra skälen är fartyg
WARSHIPS = ("jagare", "örlog", "krigs", "eskort", "fregatt", "korvett")


class AlertMixin:
    # klassvärden för äldre sparfiler (`_hunt_seen`, senast stridslarmets hot gällde, sätts i `OfficerStation.__init__`)
    _ready_t: int = -10**9                      # senast stridslarmets hot gällde: då är beredskap ingen nyhet
    _ready_seen: dict | None = None             # senast beredskapens hot gällde, per slag (`KINDS`)
    _sign_seen: int = -10**9                    # senaste tecknet på att de har oss eller skjuter
    _battle_said_t: int = -10**9                # senast stridslarmet blåstes
    _heard_from_t: int = -10**9                 # tecken från vakten före kaptenen larmar inte
    _alert_sols: dict | None = None             # plottets senaste användbara lösning per kontakt
    _alert_prev: tuple[tuple[str, int], ...] = ()   # förra prövningens hot: (vem, steg)

    def _alert_handover(self) -> None:
        """Kaptenen tar över: stegen under vakten före hörde kaptenen aldrig. Det som ännu gäller sägs på nytt."""
        self._heard_from_t = self.now
        self._hunt_seen = self._ready_t = self._sign_seen = self._battle_said_t = -10**9
        self._ready_seen = None

    def ready_shown_t(self) -> int:
        """Senast något hot gällde (översiktens rad)."""
        return max([self._ready_t, *(self._ready_seen or {}).values()])

    def _usable(self, tr):
        """(lösningen, dess kvalitet nu): plottets när den är minst osäker, annars den senaste som var det (högst `SOLUTION_S`
        gammal), och den är då högst osäker."""
        sols = self._alert_sols if self._alert_sols is not None else {}
        self._alert_sols = sols
        if tr.solution is not None and tr.solution.quality >= Quality.OSAKER:
            sols[tr.designation] = tr.solution
        sol = sols.get(tr.designation)
        if sol is None or self.now - sol.t > SOLUTION_S:
            return None
        fresh = sol is tr.solution and self.now - sol.t <= FRESH_S
        return sol, sol.quality if fresh else min(sol.quality, Quality.OSAKER)

    def _battle_watch(self) -> None:
        sign = self._alert_sign()
        if sign is not None and sign[0] > max(self._sign_seen, self._heard_from_t) and self.now - sign[0] <= SIGN_FRESH_S:
            self._raise(BATTLE, *sign, delay=SIGN_DELAY_S, sign=True)
        if (own := self._own_attack()) is not None:
            self._raise(own[0], self.now, own[1])
        if self.now % STEP_S:
            return
        if (air := self._air_t()) > max(self._ready_t, (self._ready_seen or {}).get("luft", -10**9), self._heard_from_t) and self.now - air <= AIR_S:
            self._raise(READY, air, "air")
        prev = dict(self._alert_prev)
        threats = self._plot_threats()
        self._alert_prev = tuple((d["designation"], level) for level, _, _, d in threats)
        steady = [(min(level, prev.get(d["designation"], 0)), minutes, why, d) for level, minutes, why, d in threats]
        steady = [s for s in steady if s[0] >= READY]
        if steady:
            level, _, why, d = min(steady, key=lambda s: (-s[0], s[1]))
            self._raise(level, self.now, why, d)

    def _raise(self, level: int, t: int, why: str, data: dict | None = None, delay: int = 0, sign: bool = False) -> None:
        """Hotet `why` gäller vid `t`: säg steget om det var lugnt. sign: de har oss eller skjuter."""
        data = {"why": why, **(data or {})}
        quality = Quality(data["sol"]) if "sol" in data else None
        if level == BATTLE:
            calm = t - self._sign_seen > CALM_S and t - self._battle_said_t > JUST_SAID_S if sign else t - self._hunt_seen > CALM_S
            self._hunt_seen, self._ready_t = max(t, self._hunt_seen), max(t, self._ready_t)
            if sign:
                self._sign_seen = max(t, self._sign_seen)
            if calm:
                self._battle_said_t = self.now
                self.say("off.battle_stations", data, kind="info", quality=quality, alarm=True, extra_delay=delay)
            return
        seen, kind = dict(self._ready_seen or {}), KINDS.get(why, "fartyg")
        last = seen.get(kind, -10**9)
        calm = t - max(self._ready_t, last) > CALM_S
        self._ready_seen = {**seen, kind: max(t, last)}
        if calm:
            from .starpom import FirstOfficer
            self.say("off.ready", data, kind="info", quality=quality)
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
        nav, k = self._nav(), self.game.knowledge
        arrived = self.now - nav.attack_arrived_t <= 1
        if k.torpedo_exercise or not arrived and nav.goal != "attack":
            return None
        target = nav.attack_target if arrived else nav.steer.designation
        if (tr := k.track(target) if target else None) is not None and tr.friendly:
            return None                         # `anfall` mot vårt eget fartyg i övningen
        return (BATTLE, "position") if arrived else (READY, "attack")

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

    def _sub_threat(self, tr) -> tuple[int, float, str, dict] | None:
        """En ubåt så nära att vi gör klart till strid; stridslarmet är luckorna eller torpeden (`_alert_sign`)."""
        k, now = self.game.knowledge, self.now
        foreign = foreign_submarine(tr.classification) and tr.class_quality >= Quality.SAKER
        scenario = self.game.scenario
        if "ubåt" not in tr.classification or not foreign and (EXERCISE in k.order_tasks or scenario is not None and scenario.drill):
            return None                         # "möjlig undervattenskontakt", eller båten som ordern säger att vi övar mot
        hostile = foreign and k.at_war()[0]
        # i krig räcker "trolig ubåt" (god): duellens ubåt sköt innan sonar var säker i 6 av 16 spel. En diesel är oftare en av våra: då väntar vi
        likely = tr.held and tr.class_quality >= Quality.GOD and "diesel" not in tr.classification and k.at_war()[0]
        if (found := self._usable(tr)) is not None:
            sol, quality, near = *found, 0.0
        elif (hostile or likely) and tr.solution is not None and now - tr.first_t >= SUB_HELD_S:
            sol, quality = tr.solution, Quality.DALIG
            near = min(sol.range_sigma, POOR_NEAR_F * sol.range_nm)
        else:
            return None
        x, y, r = self._placed(sol)
        if r - near > SUB_NM or k.friendly_boat_near(now, FRIEND_NM, point=(x, y)) is not None:
            return None
        return READY, r, "sub", {"designation": tr.designation, "sol": int(quality), "hostile": hostile,
                                 "ours": not foreign and bool(k.friendly_boats)}

    def _placed(self, sol) -> tuple[float, float, float]:
        """Lösningen framräknad till nu, och avståndet dit från besticket."""
        ex, ey = self.game.own_position_estimate()
        dt = (self.now - sol.t) / 3600.0
        x, y = sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt
        return x, y, math.hypot(x - ex, y - ey)

    def _span(self, sol, r: float, ux: float, uy: float) -> list:
        """Minuterna till `NEAR_NM` ur lösningens osäkerhet (1σ i avstånd, fart och kurs): [tidigast, senast], hela minuter. Senast
        är None när den inte går att säga: med den osäkerheten kan fartyget lika gärna gå förbi oss."""
        own, bear = self.own.state, math.atan2(ux, uy)
        ours = own.speed * math.cos(math.radians(own.course) - bear)
        off = abs((math.radians(sol.course) - bear + math.pi) % (2 * math.pi) - math.pi)
        s = math.radians(sol.course_sigma)
        fast = (sol.speed + sol.speed_sigma) * math.cos(max(0.0, off - s)) - ours
        slow = max(0.0, sol.speed - sol.speed_sigma) * math.cos(min(math.pi, off + s)) - ours
        first = max(1, round(max(0.0, r - sol.range_sigma - NEAR_NM) / fast * 60)) if fast > 0 else 1
        last = math.ceil(max(0.0, r + sol.range_sigma - NEAR_NM) / slow * 60) if slow > 0 else SPAN_MAX_MIN + 1
        return [first, max(first, last) if last <= SPAN_MAX_MIN else None]

    def _plot_threats(self) -> list[tuple[int, float, str, dict]]:
        """(steg, minuter eller avstånd, skäl, data) för varje örlogsfartyg och ubåt som plottet vet nog om."""
        k, own = self.game.knowledge, self.own.state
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
            if not tr.threat or self._ours(tr):
                continue
            if sub:
                if (threat := self._sub_threat(tr)) is not None:
                    out.append(threat)
                continue
            if (found := self._usable(tr)) is None:
                continue
            sol, quality = found
            vx, vy = sol.state[2], sol.state[3]
            x, y, r = self._placed(sol)
            d = {"designation": tr.designation, "sol": int(quality)}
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
                            {**d, "coming": True, **({"minutes": self._span(sol, r, ux, uy)} if quality >= Quality.GOD else {})}))
        return out


# --- orden --------------------------------------------------------------------------
def _ends(m) -> tuple:
    return (m, m) if isinstance(m, int) else tuple(m)


def _when(d: dict) -> str:
    """Minuterna som spann ur lösningens osäkerhet, med dess kvalitet, bara när den är minst god; annars att det är osäkert.
    (En äldre sparfil: ett enda tal och ingen kvalitet.)"""
    if "minutes" in d:
        first, last = _ends(d["minutes"])
        text = f"tidigast om {minutes_text(first)}" if last is None else minutes_text(first) if last == first else f"{first} till {minutes_text(last)}"
        return f", {text}" + (f" ({Quality(d['sol']).label} lösning)" if "sol" in d else "")
    return ", kanske här inom några minuter (osäker lösning)" if "sol" in d else ""


def _near(d: dict) -> str:
    """Hur säkert ubåten är nära."""
    q = Quality(d.get("sol", Quality.OSAKER))
    return " inom 4 sjömil" if q >= Quality.GOD else ", troligen inom 4 sjömil (osäker lösning)" if q == Quality.OSAKER else \
        " kan vara nära, avståndet är osäkert"


def _why(d: dict) -> str:
    s = f" {d['designation']}" if d.get("designation") else ""
    match d.get("why"):
        case "destroyer":
            return f"Jagare{s} på väg mot oss{_when(d)}."
        case "patrol":
            if d.get("coming") or "minutes" in d:
                return f"Patrullbåt{s} på väg mot oss{_when(d)}."
            return f"Patrullbåt{s} " + ("troligen nära oss (osäker lösning)." if d.get("sol", Quality.GOD) < Quality.GOD else "nära oss.")
        case "sub":
            return f"{'Fientlig' if d.get('hostile') else 'Okänd'} ubåt{s}{_near(d)}." + (" Den kan vara en av våra." if d.get("ours") else "")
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


def _when_ru(d: dict) -> str:
    if "minutes" in d:
        first, last = _ends(d["minutes"])
        text = f"не раньше чем через {R.count(first, R.MINUTE, 'acc')}" if last is None else R.count(first, R.MINUTE) if last == first else \
            f"от {R.count(first, R.MINUTE, 'gen')} до {R.count(last, R.MINUTE, 'gen')}"
        return f", {text}" + (f", решение {R.QUALITY_RU[d['sol']]}" if "sol" in d else "")
    return ", возможно, через несколько минут, решение неточное" if "sol" in d else ""


def _why_ru(d: dict) -> str:
    q = d.get("sol", Quality.GOD)
    match d.get("why"):
        case "destroyer":
            return f"Эсминец идёт на нас{_when_ru(d)}."
        case "patrol":
            if d.get("coming") or "minutes" in d:
                return f"Сторожевой катер идёт на нас{_when_ru(d)}."
            return "Сторожевой катер, вероятно, рядом." if q < Quality.GOD else "Сторожевой катер рядом."
        case "sub":
            who = "подводная лодка противника" if d.get("hostile") else "неизвестная подводная лодка"
            where = "Рядом" if q >= Quality.GOD else "Вероятно, рядом" if q == Quality.OSAKER else "Возможно, рядом"
            return f"{where} {who}." + (" Возможно, наша." if d.get("ours") else "")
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
