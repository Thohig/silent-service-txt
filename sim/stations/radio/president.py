"""Kennedys tal till nationen (KT1, `sim/kennedy.py`): talet hörs när krisen kommer i världens hav, en gång av sig självt per båt.

Med antennen uppe säger radiomannen till och talet går i högtalaren; översättningen står i loggen, hel på en gång, så att det går att
förstå också när tiden går fort. Låg vi djupt berättar han i korthet när antennen kommer upp. Är fienden nära eller jagar oss
väntar han, och också medan kaptenen är i hytten eller borta med starpom i befälet: där hörs varken högtalaren eller han. Bandet ligger sedan i radiohytten (`kennedys tal`). Rapporterna är inga larm: de rör aldrig havets takt."""
from __future__ import annotations

from ... import kennedy
from ...epok import CRISIS, PEACE
from ...events import TelegramReceived
from .common import SPEECH_UP_S


class PresidentMixin:
    """Talet, som RadioStation ärver. Klassvärdena är för äldre sparfiler."""

    # hur vi fått veta det: "live" (direkt), "brief" (sammanfattningen), "known" (ordern sade det, eller en gammal nyhet); None: inte än
    speech: str | None = None
    speech_t = 0                        # när bandet senast började i högtalaren
    speech_logged = False               # översättningen står i loggen
    speech_up_t: int | None = None      # när antennen kom upp

    def _speech_waits(self) -> bool:
        """Har talet hållits utan att vi vet det? Då kommer Moskvas kommentarer efter det (`_moscow_news`)."""
        epoch = self.world.epoch
        return epoch is not None and epoch.phase == CRISIS and self.speech is None

    def speech_playing(self) -> bool:
        return self.speech is not None and self.speech_logged and 0 <= self.now - self.speech_t < kennedy.CLIP_S

    def _speech_boarded(self) -> None:
        """Båten går in efter talet: ordern säger redan att karantänen är utlyst. Bandet finns ombord."""
        epoch = self.world.epoch
        if epoch is not None and epoch.phase != PEACE and self.speech is None and self.now > epoch.phase_t:
            self.speech = "known"

    def _speech_watch(self) -> None:
        if self.speech is not None or self.world.epoch is None:
            return
        if self._speech_waits() and self.now - self.world.epoch.phase_t >= kennedy.NEWS_S:
            self.speech = "known"               # ingen nyhet mer, också om vi legat djupt eller haft fienden nära hela dygnet
            return
        if not self._antenna_up():
            self.speech_up_t = None
            return
        if self.speech_up_t is None:
            self.speech_up_t = self.now
        if not self._speech_waits():
            return
        age = self.now - self.world.epoch.phase_t
        # den som redan hade antennen uppe när talet började hör det från början
        if age < 0 or self.now - self.speech_up_t < SPEECH_UP_S or self._speech_not_now() is not None \
                or self._threat_near() is not None or self._listen_until is not None or self._intercept_until is not None \
                or self._captain_away():
            return
        if age < kennedy.SPEECH_S:
            self.speech = "live"
            self._play_speech("radio.kennedy")
        else:
            self.speech = "brief"
            at = self.world.epoch.speech_t()
            self.say("radio.kennedy.short", {"clock": self.game.clock_str(at)[:5]} if at is not None else {}, kind="info")

    def _captain_away(self) -> bool:
        """Har starpom befälet medan kaptenen är i hytten eller utloggad (`Seat.hand_over`)? Då hör han inte centralens rapporter."""
        from ..starpom import FirstOfficer
        xo = self.game.station(FirstOfficer)
        return xo.in_command and xo.captain_at == "cabin"

    def _speech_not_now(self) -> str | None:
        """Varför högtalaren måste vara tyst just nu."""
        k = self.game.knowledge
        if k.hunted(self.now) or k.torpedo_alarm(self.now):
            return "fienden har oss, högtalaren är av"
        return "vi sänder" if self.tx_done_t is not None else None

    def _ask_speech(self) -> None:
        """Kaptenen vill höra bandet (`kennedys tal`): det går också på djupet."""
        why = "vi har inget sådant band" if self.speech is None else \
            "radion är skadad" if self.own.sys.health["radio"] < 0.3 else self._speech_not_now()
        if why is not None:
            self.say("radio.refused", {"reason": why})
        else:
            self._play_speech("radio.kennedy.again")

    def _play_speech(self, type_: str) -> None:
        """Talet i högtalaren (`clip`: klienten spelar det), och översättningen i loggen första gången."""
        data: dict = {"clip": kennedy.CLIP}
        if not self.speech_logged:
            self.received += 1
            self.game.bus.publish(TelegramReceived(self.now, kennedy.TEXT, "washington", self.received))
            data |= {"text": kennedy.TEXT, "telegram": self.received, "telegram_kind": "washington"}
        self.speech_t, self.speech_logged = self.now, True
        self.say(type_, data, kind="info")
