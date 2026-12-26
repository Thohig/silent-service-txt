"""Sonars bild av språngskiktet (badytermografen), och rådet när skiktet flyttat sig förbi båten (UT4).

Djupet är det som mättes senast båten var i skiktet. I världens hav går det upp och ned över dygnet (`sim/skiktet.py`), och en
båt på 120 meter märker inte det; men vattnet runt båten säger alltid vilken sida vi är på. Är det varmare eller kallare än
mätningen lovat ligger skiktet åtminstone inte där vi trodde, och mätningen följer båten tills vi hittar det. Då är djupet bara
en gräns (`_layer_bound`), och sonar säger det så.
"""
from __future__ import annotations

import math

from .. import acoustics, phrases
from .. import russian as R
from ..advice import Level

SEEN_M = 3.0                    # så nära skiktet känner termografen det
SETTLED_M = 3.0                 # så nära det beordrade djupet ligger vi stilla på det
AWAY_S = 60                     # så länge utan ett steg (båten vilade): sidan börjar om, mätningen är den gamla
CLEAR_M = 20.0                  # så långt under skiktet utan ett hot: nog för resten av natten
BOUND_M = 20.0                  # så långt bortom en gräns kan skiktet ligga (det rör sig högst så mycket på ett dygn)
SHALLOWEST_M = 35               # grundare än så går vi inte för att komma över ett skikt vi inte hittat
ONCE_S = 1800                   # ett råd om skiktet i taget, vilket av de två det än är
QUIET_S = 4 * 3600              # i världen, i fred eller utan hot: ligger kaptenen kvar på samma djup har han hört det

RU_PHRASES = {
    "sonar.layer.moved": lambda d: _moved_ru(d),
    "sonar.suggest.layer_moved": lambda d: f"{_moved_ru(d)} Предлагаю глубину {R.count(d['depth'], R.METER)}.",
}


def below(layer: float, want: int) -> int:
    """Djupet för ett råd ned undan något: `want` om det är under skiktet (minst `SEEN_M`), annars `CLEAR_M` under det, i hela tiotal."""
    return want if want >= layer + SEEN_M else max(want, 10 * math.ceil((layer + CLEAR_M) / 10))


def _moved_ru(d: dict) -> str:
    where = ("опустился" if d["above"] else "поднялся") if d.get("bound") else f"теперь на глубине {R.count(d['layer'], R.METER)}"
    return f"{R.CAPTAIN}, акустик. Слой скачка {where}, " + ("мы над ним." if d["above"] else "мы под ним.")


def _moved(d: dict) -> str:
    if d.get("bound"):          # vi har inte varit i det: bara sidan är säker
        return f"Kapten, sonar. Språngskiktet har {'sjunkit' if d['above'] else 'stigit'} och ligger " \
            f"{'djupare' if d['above'] else 'grundare'} än {d['layer']:.0f} meter. Vi är {'ovanför' if d['above'] else 'under'} det nu."
    return f"Kapten, sonar. Språngskiktet har {'sjunkit' if d['above'] else 'stigit'} till {d['layer']:.0f} meter, och vi ligger " \
        + ("ovanför det nu." if d["above"] else "under det nu.")


phrases.register({
    "sonar.layer.moved": _moved,
    "sonar.suggest.layer_moved": lambda d: _moved(d) + (
        f" Föreslår djup {d['depth']:.0f}, så är vi under det igen." if d["above"] else
        f" Vi hör fartygen sämre. Föreslår djup {d['depth']:.0f}, så är vi över det igen."),
})
phrases.register_ru(RU_PHRASES)


class LayerMixin:
    """Mätningen och rådet, i `SonarRoom`. Klassvärden för äldre sparfiler."""
    REACHES_WORLD = True        # badytermografen (sensor): vattnet där båten är
    _layer_m: float | None = None                       # skiktet som vi mätt det
    _layer_bound: bool = False                          # bara en gräns: skiktet ligger bortom `_layer_m`, sett från båten
    _layer_risen: bool = False                          # … och den gränsen är nedåt: skiktet har stigit och ligger grundare
    _layer_told: float | None = None                    # det beordrade djupet när rådet om skiktet senast gavs
    _layer_t: int = -10**9                              # senaste steget
    _layer_side: tuple[float, bool, float] | None = None    # det beordrade djupet, om det var under skiktet, och skiktet då
    _layer_wrong: str = ""                              # rådet som väntar: "above" eller "below" är sidan vi hamnat på

    def layer_depth(self) -> float | None:
        """Språngskiktet som sonar mätt det (badytermografen)."""
        true = self.world.env.layer_depth
        return true if true is None or self._layer_m is None else self._layer_m

    def layer_reach(self) -> float | None:
        """Så djupt kan skiktet ligga: mätningen, eller bortom den när vi bara vet att det ligger djupare."""
        layer = self.layer_depth()
        return layer if layer is None or not self._layer_bound or self._layer_risen else layer + BOUND_M

    def _measure_layer(self) -> None:
        """Termografen: skiktet när vi är i det, annars bara vilken sida av det vi är på."""
        true, depth = self.world.env.layer_depth, self.own.state.depth
        if self._layer_m is None or self.now - self._layer_t > AWAY_S:
            self._layer_side, self._layer_wrong = None, ""      # ny här, eller vaknat: inget har gått förbi oss
        self._layer_t = self.now
        if true is None:
            self._layer_m = None
        elif self._layer_m is None or abs(depth - true) <= SEEN_M:
            self._layer_m, self._layer_bound = true, False
        else:
            edge = float(math.floor(depth - SEEN_M)) if depth > true else float(math.ceil(depth + SEEN_M))
            if (edge < self._layer_m) if depth > true else (edge > self._layer_m):
                self._layer_m, self._layer_bound, self._layer_risen = edge, True, depth > true

    def _layer_watch(self) -> None:
        """Har skiktet gått förbi oss medan vi låg på samma djup? Då säger sonar till."""
        self._measure_layer()
        layer, st = self._layer_m, self.own.state
        if layer is None:
            return
        want = st.ordered_depth
        if self._layer_side is None or self._layer_side[0] != want:
            self._layer_side, self._layer_wrong = (want, want >= layer, layer), ""
            return
        if abs(st.depth - want) > SETTLED_M or abs(st.depth - layer) < 1.0 or self.own.surfaced or self.own.bridge_open:
            return
        below = st.depth > layer
        if below == self._layer_side[1] or layer == self._layer_side[2]:
            return                                      # samma sida, eller bara båten som gungar i skiktet
        self._layer_side = (want, below, layer)
        self._layer_wrong = "below" if below else "above"
        if not self._suggest_layer_moved():
            self.later("_suggest_layer_moved")

    def _suggest_layer_moved(self) -> bool:
        """Falskt: rådet får vänta (`Station.later`). Under skiktet är vi gömda men hör sämre: över det igen bara när inget hot
        är i plottet. Över det syns vi: under det igen, om uppdraget inte vill ha oss uppe. Under jakt väger vakthavande djupet."""
        wrong, self._layer_wrong = self._layer_wrong, ""
        if not wrong or self.own.sys.settle or self.own.sys.on_bottom:
            return True
        k, layer = self.game.knowledge, self._layer_m
        threat, hunted = k.threat_held(), k.hunted(self.now)
        if wrong == "below" and (threat or hunted):
            return True                                 # skiktet kom till oss: vi är gömda där vi ligger
        if wrong == "above" and self._layer_told == self.own.state.ordered_depth and \
                self.now - self._suggested.get("layer", -10**9) < ONCE_S:
            return True                                 # "vi ligger ovanför språngskiktet" är nyss sagt, med ett djup
        data = {"layer": layer, "above": wrong == "above", "bound": self._layer_bound}
        depth = self._layer_moved_depth(wrong, threat)
        if hunted or depth is None or self._layer_unwanted() or self._up_for_radio():
            self.say("sonar.layer.moved", data)
            return True
        if self.suggest("layer_moved", "sonar.suggest.layer_moved", {**data, "depth": depth}, order=f"djup {depth}", cooldown=ONCE_S,
                        level=self.precaution() if threat else Level.LEARN):
            self._layer_told = self.own.state.ordered_depth
            return True
        if self.waits is None:
            return True
        self._layer_wrong = wrong
        return False

    def _layer_known(self) -> bool:
        """Har kaptenen redan hört rådet om skiktet? Ett i taget, och i världen inte om och om igen till den som ligger kvar där han
        ligger (60 meter på natten): i fred, eller utan hot i plottet. Jagade, eller när någon pingar nära, kommer rådet ändå."""
        k = self.game.knowledge
        if self.world.epoch is None or k.hunted(self.now) or self._layer_for == "ping":
            return False
        if any(m == "_suggest_layer_moved" for m, _ in self._later):
            return True                                 # det andra rådet väntar redan
        stays = self._layer_told == self.own.state.ordered_depth and not (k.at_war()[0] and k.threat_held())
        last = max(self._suggested.get(key, -10**9) for key in ("layer", "layer_moved", "idle_layer"))
        return self.now - last < (QUIET_S if stays else ONCE_S)

    def _layer_moved_depth(self, wrong: str, threat: bool) -> int | None:
        layer, more = self._layer_m, BOUND_M if self._layer_bound else 0.0
        if wrong == "above":
            d = self._below_layer(layer)
            return None if d is None else int(d if threat else min(d, 10 * math.ceil((layer + more + CLEAR_M) / 10)))
        up = self.listening_depth()
        if up is not None and more:
            up = max(round(up - more), min(up, SHALLOWEST_M))
        return None if up is None or self.own.state.ordered_speed > acoustics.cavitation_speed(up) else up
