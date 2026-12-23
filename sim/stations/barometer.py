"""Vakthavande läser barometern (D1): trycket faller ett par timmar före grövre sjö (`weather.Weather.pressure_mm`).

Inne i en ubåt på djupet säger barometern inget om vädret. Trycket får han när en mast är uppe (periskopdjup eller
ytläge), och på långvåg ur väderrapporten medan flytkabeln tar emot. Han jämför med sina egna avläsningar de senaste
timmarna och med sjön som den är: har trycket fallit, till den nivå där sjön brukar göra periskopdjupet svårt och under
det som passar sjön nu, säger han det. Har omslaget redan kommit medan vi låg djupt säger han inget.
Sedan föreslår han att göra klart det som kräver periskopdjup innan, men bara om det finns något: lägesrapporten staben
väntar vid nästa sambandstid, eller en gammal fix. Först upp, sedan sändningen (den korta) eller fixen, inte medan ett
hot är nära. Bara i världen (`Station.on_world_patrol`); scenarierna är som förut.
"""
from __future__ import annotations

from ..advice import Level
from .. import phrases
from .. import russian as R
from ..fmt import nm
from ..ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH
from ..weather import steady_mm

READ_EVERY_S = 10 * 60          # så ofta läser han av
MEMORY_S = 5 * 3600             # avläsningarna han jämför med
FALL_MM = 1.2                   # så mycket ska trycket ha fallit (en fjärdedels steg sjö)
ROUGH_MM = 752.0                # och hit ned: sjögång 5 på väg eller mer (sjögång 4 är 753)
AGAIN_S = 6 * 3600              # ett omslag sägs en gång
ADVICE_S = 90 * 60              # så länge efter det föreslår han att göra klart det som kräver periskopdjup
ADVICE_EVERY_S = 30
REPORT_AHEAD_S = 6 * 3600       # lägesrapporten vid en sambandstid så långt fram kan sändas nu
FIX_SIGMA_NM = 1.0              # en gammal fix: så osäkert besticket …
FIX_AGE_S = 2 * 3600            # … och så länge sedan den togs


def _when(d: dict) -> str:
    return "i natt" if d.get("night") else "om några timmar"


def _what(d: dict) -> str:
    return " och ".join([*(["sänder lägesrapporten"] if d.get("report") else []),
                         *(["tar en fix"] if d.get("fix") else [])])


def _what_ru(d: dict) -> str:
    return " и ".join([*(["передать донесение"] if d.get("report") else []),
                       *(["определить место"] if d.get("fix") else [])])


PHRASES = {
    "off.barometer": lambda d: "Kapten, vakthavande. " + (
        "Väderrapporten på långvåg: trycket faller" if d.get("radio") else "Barometern faller")
    + f", {nm(d['fall'])} millimeter på {d['hours']} {'timme' if d['hours'] == 1 else 'timmar'}. "
    f"Sjön blir grövre, och periskopdjupet blir svårt {_when(d)}.",
    "off.suggest.before_weather": lambda d: "Kapten, vakthavande. Vädret slår om "
    + ("i natt" if d.get("night") else "snart") + ". " + (
        f"Föreslår periskopdjup nu, så att vi {_what(d)} innan sjön blir för grov." if d.get("up") else
        "Föreslår att vi " + ("sänder lägesrapporten" if d.get("report") else "tar en fix") + " nu, innan sjön blir för grov."),
}
phrases.register(PHRASES)

RU_PHRASES = {
    "off.barometer": lambda d: f"{R.CAPTAIN}, вахтенный офицер. "
    + ("По сводке погоды давление падает" if d.get("radio") else "Барометр падает")
    + ". Волнение усилится, " + ("ночью" if d.get("night") else "через несколько часов")
    + " на перископной глубине будет трудно.",
    "off.suggest.before_weather": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Погода портится. Предлагаю "
    + (f"всплыть под перископ и {_what_ru(d)}, пока волна позволяет." if d.get("up") else
       ("передать донесение" if d.get("report") else "определить место") + " сейчас, пока волна позволяет."),
}
phrases.register_ru(RU_PHRASES)


class BarometerMixin:
    """Barometern, som vakthavande (`OfficerStation`) ärver. Klassvärdena gäller äldre sparfiler."""
    REACHES_WORLD = True        # barometern: ett eget instrument som läser lufttrycket (sensor)
    _baro: tuple[tuple[int, float], ...] = ()       # avläsningarna: (tid, mm)
    _baro_next: int = 0
    _baro_said_t: int = -10**9

    def _barometer_watch(self) -> None:
        if not self.on_world_patrol or self.world.env.weather is None:
            return
        if self.now >= self._baro_next:
            self._read_barometer()
        if self.now - self._baro_said_t <= ADVICE_S and self.now % ADVICE_EVERY_S == 0:
            self._before_weather()

    def _radio(self):
        from .radio import RadioStation
        return self.game.station(RadioStation)

    def _read_barometer(self) -> None:
        mast = self.own.state.depth <= PERISCOPE_DEPTH + 0.5 and self.masts_free
        if not mast and not self._radio().cable:
            return
        now, env = self.now, self.world.env
        self._baro_next = now + READ_EVERY_S
        mm = env.weather.pressure_mm(env.sea_state, now)
        old = [r for r in self._baro if now - r[0] <= MEMORY_S]
        self._baro = (*old, (now, mm))
        if not old or now - self._baro_said_t < AGAIN_S or mm > ROUGH_MM:
            return
        t0, top = max(old, key=lambda r: r[1])
        if top - mm < FALL_MM or mm > steady_mm(env.sea_state) - FALL_MM:
            return                      # inget fall, eller så är sjön redan så grov som trycket säger
        self._baro_said_t = now
        self.say("off.barometer", {"fall": top - mm, "hours": max(1, round((now - t0) / 3600)),
                                   "night": self._weather_at_night(), **({} if mast else {"radio": True})})

    def _weather_at_night(self) -> bool:
        """"I natt": omslaget väntas om ett par timmar, och då är det sen kväll eller natt."""
        h = (self.game.start_clock + self.now) % 86400 / 3600.0 + 2.0
        return h >= 22.0 or h < 5.0

    def _before_weather(self) -> None:
        k, radio, now = self.game.knowledge, self._radio(), self.now
        if radio.tx_done_t is not None or k.hunted(now) or k.torpedo_alarm(now) or k.air_close_now() \
                or radio._attacking() or radio._threat_near() is not None or radio._threat_lost() is not None:
            return
        d = {"night": self._weather_at_night(), "report": radio.report_ahead(REPORT_AHEAD_S), "fix": self._fix_is_old()}
        if not d["report"] and not d["fix"]:
            return
        st = self.own.state
        if st.ordered_depth > PERISCOPE_DEPTH:
            self.suggest("before_weather_up", "off.suggest.before_weather", {**d, "up": True}, order="periskopdjup",
                         cooldown=AGAIN_S, level=Level.MISSION if d["report"] else Level.LEARN)
        elif st.depth <= PERISCOPE_DEPTH + 0.5 and st.depth <= ANTENNA_DEPTH:
            if d["report"]:
                self.suggest("before_weather_report", "off.suggest.before_weather", d, order="sänd kort rapport",
                             cooldown=AGAIN_S, level=Level.MISSION if d["report"] else Level.LEARN)
            else:
                self.suggest("before_weather_fix", "off.suggest.before_weather", d, order="fix", cooldown=AGAIN_S,
                             level=Level.MISSION if d["report"] else Level.LEARN)

    def _fix_is_old(self) -> bool:
        from .navigation import NavigationStation
        nav = self.game.station(NavigationStation)
        return nav.uncertainty() > FIX_SIGMA_NM and self.now - nav.last_fix_t >= FIX_AGE_S \
            and "fix" not in nav.tasks and nav.lights_expected() is not False
