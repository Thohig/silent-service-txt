"""De färdiga signalerna med radio (KM3): sändningen till staben, och det mottagna. Mottagaren kan stänga av en båt (`signal B-59 av`)."""
from __future__ import annotations

import dataclasses

from ...overview import Line
from ...ownship import PERISCOPE_DEPTH
from ...signaler import EVERY_S, OFF, ON, UNKNOWN, WORDS_SV, SendSignal


class RadioSignalsMixin:
    """Signalerna, som RadioStation ärver. Klassvärdet: äldre sparfiler."""
    _signal_off: tuple = ()             # båtarna vars signaler vi inte vill ha

    def muted(self, boat: str) -> bool:
        return boat in self._signal_off

    def _known_boats(self) -> set[str]:
        """Våra båtar här, så vitt vi vet: de staben meddelat, och de vi talat med på lampan."""
        k = self.game.knowledge
        return {*k.friendly_boats, *(tr.comrade for tr in k.tracks.values() if tr.comrade)}

    def _no_signal(self, o: SendSignal) -> str | None:
        """Varför signalen inte går att sända (None: den går)."""
        if self.world.epoch is None or self.theatre is None:
            return "det finns ingen annan av våra kaptener här att signalera till"
        if o.what in (None, UNKNOWN):
            return f"jag behöver signalen. Vi har {WORDS_SV}"
        if o.boat not in self._known_boats():
            return f"staben har inte nämnt någon {o.boat} här"
        last = next((r.t for r in reversed(self.sent) if r.signal is not None and r.signal[0] == o.boat), None)
        if last is not None and self.now - last < EVERY_S:
            return f"vi signalerade till {o.boat} för {max(1, round((self.now - last) / 60))} minuter sedan, högst en signal var tionde minut"
        if self.own.state.depth > PERISCOPE_DEPTH:
            return "vi måste upp på periskopdjup för att sända"
        if self.own.sys.health["radio"] < 0.3:
            return "radion är skadad"
        if not self.masts_free:
            return "det är is ovanför, antennen kommer inte upp"
        return "vi sänder redan" if self.tx_done_t is not None else None

    def _signal(self, o: SendSignal) -> None:
        from ..bridge import BridgeWatch
        if o.boat is None:
            return                                      # en kontakt i sikte: bryggans lampa
        if o.what in (OFF, ON):
            self._signal_off = tuple(b for b in self._signal_off if b != o.boat) + ((o.boat,) if o.what == OFF else ())
            self.say("radio.signal.mute", {"boat": o.boat, "off": o.what == OFF}, kind="ack")
        elif self.game.station(BridgeWatch).lamp_open(o.boat):
            return                                      # inom sikte: lampan, utan pejlrisk
        elif (why := self._no_signal(o)) is not None:
            self.say("radio.refused", {"reason": why})
        else:
            self._transmit(dataclasses.replace(self.draft("short"), kind="signal", events=(), signal=(o.boat, o.what)))

    def _signal_items(self) -> list:
        return [Line("UPPDRAG", "Avstängda", f"signalerna från {' och '.join(self._signal_off)}", "ok")] if self._signal_off else []
