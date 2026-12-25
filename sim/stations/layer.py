"""Sonars bild av språngskiktet (badytermografen), och rådet när skiktet flyttat sig förbi båten (UT4).

Djupet är det som mättes senast båten var i skiktet. I världens hav går det upp och ned över dygnet (`sim/skiktet.py`), och en
båt på 120 meter märker inte det; men vattnet runt båten säger alltid vilken sida vi är på. Är det varmare eller kallare än
mätningen lovat ligger skiktet åtminstone inte där vi trodde, och mätningen följer båten tills vi hittar det.
"""
from __future__ import annotations

import math

from .. import acoustics, phrases
from .. import russian as R
from ..advice import Level

SEEN_M = 3.0                    # så nära skiktet känner termografen det
SETTLED_M = 3.0                 # så nära det beordrade djupet ligger vi stilla på det
AWAY_S = 60                     # så länge utan ett steg (båten vilade): mätt på nytt på väg in
CLEAR_M = 20.0                  # så långt under skiktet utan ett hot: nog för resten av natten

RU_PHRASES = {
    "sonar.layer.moved": lambda d: f"{R.CAPTAIN}, акустик. Слой скачка теперь на глубине {R.count(d['layer'], R.METER)}, "
    + ("мы над ним." if d["above"] else "мы под ним."),
    "sonar.suggest.layer_moved": lambda d: f"{R.CAPTAIN}, акустик. Слой скачка теперь на глубине "
    f"{R.count(d['layer'], R.METER)}, " + ("мы над ним. " if d["above"] else "мы под ним. ")
    + f"Предлагаю глубину {R.count(d['depth'], R.METER)}.",
}


def _moved(d: dict) -> str:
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
    _layer_t: int = -10**9                              # senaste steget
    _layer_side: tuple[float, bool, float] | None = None    # det beordrade djupet, om det var under skiktet, och skiktet då
    _layer_wrong: str = ""                              # rådet som väntar: "above" eller "below" är sidan vi hamnat på

    def layer_depth(self) -> float | None:
        """Språngskiktet som sonar mätt det (badytermografen)."""
        true = self.world.env.layer_depth
        return true if true is None or self._layer_m is None else self._layer_m

    def _measure_layer(self) -> None:
        """Termografen: skiktet när vi är i det, annars bara vilken sida av det vi är på."""
        true, depth = self.world.env.layer_depth, self.own.state.depth
        fresh = self._layer_m is None or self.now - self._layer_t > AWAY_S
        self._layer_t = self.now
        if true is None:
            self._layer_m = None
        elif fresh:
            self._layer_m, self._layer_side, self._layer_wrong = true, None, ""
        elif abs(depth - true) <= SEEN_M:
            self._layer_m = true
        elif depth > true:
            self._layer_m = min(self._layer_m, float(math.floor(depth - SEEN_M)))
        else:
            self._layer_m = max(self._layer_m, float(math.ceil(depth + SEEN_M)))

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
        data = {"layer": layer, "above": wrong == "above"}
        depth = self._layer_moved_depth(wrong, threat)
        if hunted or depth is None or self._layer_unwanted() or self._up_for_radio():
            self.say("sonar.layer.moved", data)
            return True
        if self.suggest("layer_moved", "sonar.suggest.layer_moved", {**data, "depth": depth}, order=f"djup {depth}", cooldown=1800,
                        level=self.precaution() if threat else Level.LEARN):
            return True
        if self.waits is None:
            return True
        self._layer_wrong = wrong
        return False

    def _layer_moved_depth(self, wrong: str, threat: bool) -> int | None:
        layer = self._layer_m
        if wrong == "above":
            d = self._below_layer(layer)
            return None if d is None else int(d if threat else min(d, 10 * math.ceil((layer + CLEAR_M) / 10)))
        up = self.listening_depth()
        return None if up is None or self.own.state.ordered_speed > acoustics.cavitation_speed(up) else up
