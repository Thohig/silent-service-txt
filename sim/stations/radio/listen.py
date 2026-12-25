"""Radion vill upp och lyssna utanför sambandstiderna (UT10): vi kan ha missat att läget ändrats.

Kriget når på en gång den som har antennen eller flytkabeln uppe (UT7); den som jagats ned och ligger djupt får veta det först vid en
sambandstid han hinner med. Radiomannen vet inget om det. Han vet två saker, och bara dem: att någon skjutit skarpt på oss fast vi inte är i krig, och att
en sambandstid gått förbi utan att vi hörde staben, medan krisen pågår enligt det senaste telegrammet. När faran är över föreslår han antenndjup och säger varför,
en gång för varje sådant skäl. Har vi haft antennen eller kabeln uppe en stund (`HEARD_S`) är skälet borta, vad vi än hörde.

Bara i världens hav, inte i passen (där går vi djupt med flit) och inte under is (där är vägen upp navigatörens)."""
from __future__ import annotations

from ...advice import Level
from ...epok import AGREEMENT, CRISIS
from ...overfart import PASS_AREAS
from ...ownship import ANTENNA_DEPTH
from .common import PREWARN_S, VLF_RECEIVE_S

HEARD_S = 90                # antennen eller kabeln uppe så länge: då har vi hört det staben sänder genast
CALM_S = 300                # så länge efter det senaste jakttecknet, skottet eller flyget är faran över
SOON_S = PREWARN_S + VLF_RECEIVE_S      # är det så nära nästa sambandstid väntar vi på den
STEP_S = 10
BACK_S = 1800               # så länge efter rådet hör lyssnandet ihop med det


class ListenMixin:
    """Del av `RadioStation`. Klassvärden för äldre sparfiler."""
    _listen_why: tuple[str, int] | None = None      # skälet: ("shot", när) eller ("missed", sambandstidens början)
    _listen_since: int = 0                          # när skälet kom
    _listen_back: tuple[int, float] | None = None   # rådet är givet: (när, djupet vi hade)
    _reach_s: int = 0                               # så länge har staben nått oss nu
    _reached_t: int = 0                             # när staben senast nådde oss så länge att vi hört den

    def _missed_window(self, w0: int) -> None:
        """Sambandstiden w0 stängde utan att vi hörde staben (`update`)."""
        if self.game.knowledge.fleet.phase == CRISIS:
            self._need_to_listen("missed", w0)

    def _need_to_listen(self, why: str, t: int) -> None:
        self._listen_why, self._listen_since = (why, t), self.now

    def _shot_at_t(self) -> int:
        """När någon senast sköt skarpt på oss, som besättningen vet det: laddningar nära, en torped eller eld i ytläge."""
        k = self.game.knowledge
        return max([k.torpedo_t, k.shelled_t, *(c.t for c in k.charges if c.real and c.near)])

    def _listen_watch(self) -> None:
        if not self.in_world or self.now % STEP_S:
            return
        self._reach_s = self._reach_s + STEP_S if self.hears_staff() else 0
        if self._reach_s >= HEARD_S:
            self._reached_t, self._listen_why = self.now, None
        k = self.game.knowledge
        known = k.at_war()[0] or k.fleet.phase == AGREEMENT
        if self._listen_back is not None and (known or self._listen_why is None):
            self._listened(known)
        if known:
            self._listen_why = None                 # vi vet hur det är
            return
        if (t := self._shot_at_t()) > self._reached_t and (self._listen_why is None or self._listen_why[0] == "missed"):
            self._need_to_listen("shot", t)
        if self._listen_why is not None:
            self._listen_advice()

    def _listen_advice(self) -> None:
        why, t = self._listen_why
        if self._suggested.get("listen", -1) >= self._listen_since or not self._listen_calm():
            return
        back = self.own.state.ordered_depth
        if self.suggest("listen", "radio.suggest.listen", {"why": why, "clock": self.game.clock_str(t)[:5]}, order="antenndjup",
                        cooldown=0, level=Level.MISSION, needed=True):
            self._listen_back = (self.now, back)

    def _listened(self, known: bool) -> None:
        """Vi gick upp på hans förslag och har lyssnat: han säger att inget nytt kom (annars säger telegrammet det), och föreslår djupet vi hade.
        Behöver något annat antennen, eller har kaptenen själv valt ett djup sedan dess, säger han bara det."""
        (t, back), self._listen_back = self._listen_back, None
        st = self.own.state
        if known or st.ordered_depth > ANTENNA_DEPTH or self.now - t > BACK_S:
            return
        depth = None if self.needs_mast() or self.awaits_reply() or self.tx_done_t is not None else self.dive_depth(round(back))
        data = {"depth": depth, "clock": self._next_window_clock()}
        if depth is None or not self.suggest("listened", "radio.listened", data, order=f"djup {depth}", cooldown=0, level=Level.LEARN,
                                             follows="radio."):
            self.say("radio.listened", {**data, "depth": None})

    def _listen_calm(self) -> bool:
        """Är faran över, går det att komma upp, och är det långt till nästa sambandstid?"""
        k, now, nav = self.game.knowledge, self.now, self._nav()
        if self.own.state.ordered_depth <= ANTENNA_DEPTH or self.own.sys.health["radio"] < 0.3 or \
                self.theatre is None or self.theatre.adef.key in PASS_AREAS or \
                nav is not None and nav.under_ice() or not self.masts_free:
            return False
        if any(w0 - SOON_S <= now < w0 + self.window_len for w0 in self.windows):
            return False
        return not (k.hunted(now) or k.torpedo_alarm(now) or now - max(k.hunt_t, self._shot_at_t()) < CALM_S
                    or k.air_close_now() or self._attacking() or self._threat_near() is not None
                    or self._threat_lost() is not None or self.game.danger_now() is not None)
