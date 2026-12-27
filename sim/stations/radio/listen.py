"""Radion vill upp och lyssna utanför sambandstiderna (UT10): vi kan ha missat att läget ändrats.

Kriget når på en gång den som har antennen eller flytkabeln uppe (UT7); den som jagats ned och ligger djupt får veta det först vid en
sambandstid han hinner med. Radiomannen vet inget om det. Han vet två saker, och bara dem: att någon skjutit skarpt på oss fast vi inte är i krig, och att
en sambandstid gått förbi utan att vi hörde staben, medan krisen pågår enligt det senaste telegrammet. När faran är över föreslår han antenndjup och säger varför,
en gång för varje sådant skäl. Har vi haft antennen eller kabeln uppe en stund (`HEARD_S`) är skälet borta, vad vi än hörde.

Bara i världens hav, inte i passen (där går vi djupt med flit) och inte bland is: vägen upp är navigatörens (`vak`), och en råk vi glider under är förbi innan
vi är uppe. Där isen finns krävs öppet vatten en längre stund (`OPEN_S`), eller att vi ligger still under det."""
from __future__ import annotations

from ...advice import Level
from ...duellen import EXERCISE
from ...epok import AGREEMENT, CRISIS
from ...overfart import PASS_AREAS
from ...kennedy import CLIP_S
from ...ownship import ANTENNA_DEPTH
from ...reports import Quality
from .common import PREWARN_S, VLF_RECEIVE_S

HEARD_S = 90                # antennen eller kabeln uppe så länge: då har vi hört det staben sänder genast
CALM_S = 300                # så länge efter det senaste jakttecknet, skottet eller flyget är faran över
SOON_S = PREWARN_S + VLF_RECEIVE_S      # är det så nära nästa sambandstid väntar vi på den
STEP_S = 10
BACK_S = 1800               # så länge efter rådet hör lyssnandet ihop med det
OPEN_S = 1800               # i ett hav med is: så länge har isekolodet bara sett öppet vatten …
STILL_KN = 0.5              # … eller så stilla ligger vi under det
DRILL_S = 1800              # så länge efter att övningsduellen slutat ombord kan en torped ännu vara kamratens: han hör beskedet när han hinner
MARK = "radio.suggest.listen"


class ListenMixin:
    """Del av `RadioStation`. Klassvärden för äldre sparfiler."""
    _listen_why: tuple[str, int] | None = None      # skälet: ("shot", när) eller ("missed", sambandstidens början)
    _listen_since: int = 0                          # när skälet kom
    _listen_back: tuple[int, float, str | None] | None = None       # rådet är givet: (när, djupet vi hade, `speech` då)
    _listen_up: bool = False                        # … och följt
    _listen_stay: tuple[int, int, float] | None = None              # vi ligger kvar till sambandstiden: (när vi sade det, vilken, djupet vi hade)
    _listen_news_t: int | None = None               # … och på vägen hörde vi om talet (`president.py`)
    _shot_told: int = 0                             # det senaste skottet som rådet redan gällt
    _drill_t: int | None = None                     # senast ordern var övningsduellen
    _reach_s: int = 0                               # så länge har staben nått oss nu
    _reached_t: int | None = None                   # när staben senast nådde oss så länge att vi hört den; från början: när vakten började

    def _missed_window(self, w0: int) -> None:
        """Sambandstiden w0 stängde utan att vi hörde staben (`update`)."""
        if self.game.knowledge.fleet.phase == CRISIS:
            self._need_to_listen("missed", w0)

    def _need_to_listen(self, why: str, t: int) -> None:
        self._listen_why, self._listen_since = (why, t), self.now

    def _shot_at_t(self) -> int:
        """När någon senast sköt skarpt på oss, som besättningen vet det: laddningar nära som med god säkerhet var skarpa (samma krav som
        zampolitens), en torped eller eld i ytläge. Torpeden i övningsduellen är kamratens, utan stridsspets."""
        k = self.game.knowledge
        torpedo = k.torpedo_t if self._drill_t is None or k.torpedo_t > self._drill_t + DRILL_S else -10**9
        return max([torpedo, k.shelled_t, *(c.t for c in k.charges if c.real and c.near and c.quality >= Quality.GOD)])

    def _fired_near_t(self) -> int:
        """När något senast small eller gick i vattnet nära oss, skarpt eller inte: så länge väntar vi med vägen upp."""
        k = self.game.knowledge
        return max([k.torpedo_t, k.shelled_t, *(c.t for c in k.charges if c.real and c.near)])

    def _listen_watch(self) -> None:
        if not self.in_world or self.now % STEP_S:
            return
        if self._reached_t is None:                 # inträdet, eller en äldre sparfil: vad som hände före dess vet vi inte att vi missat
            self._reached_t = self.now
        self._reach_s = self._reach_s + STEP_S if self.hears_staff() else 0
        if self._reach_s >= HEARD_S:
            self._reached_t, self._listen_why = self.now, None
        k = self.game.knowledge
        if EXERCISE in k.order_tasks:
            self._drill_t = self.now
        known = k.at_war()[0] or k.fleet.phase == AGREEMENT
        if self._listen_stay is not None:
            self._listen_down()
        if self._listen_back is not None:
            self._listen_after(known)
        if known:
            self._listen_why = None                 # vi vet hur det är
            return
        # ett skott är ett skäl en gång: en missad sambandstid väcker det inte igen
        if (t := self._shot_at_t()) > max(self._reached_t, self._shot_told) and self._listen_why != ("shot", t):
            self._need_to_listen("shot", t)
        if self._listen_why is not None:
            self._listen_advice()

    def _listen_advice(self) -> None:
        why, t = self._listen_why
        if self._suggested.get("listen", -1) >= self._listen_since or not self._listen_calm():
            return
        back = self.own.state.ordered_depth
        if self.suggest("listen", MARK, {"why": why, "clock": self.game.clock_str(t)[:5]}, order="antenndjup",
                        cooldown=0, level=Level.MISSION, needed=True):
            self._listen_back, self._listen_up, self._listen_news_t = (self.now, back, self.speech), False, None
            if why == "shot":
                self._shot_told = self._shot_at_t()

    def _listen_after(self, known: bool) -> None:
        """Rådet är givet: följs det, bryter isen vägen upp, och vad hörde vi? Utan ett ja har han inget att berätta."""
        t, back, speech = self._listen_back
        self._listen_up = self._listen_up or any(f.mark == MARK and f.t >= t for f in self.game.followed)
        if known:
            self._listen_back = None
        elif self.now - t > BACK_S:
            self._listen_back = None
            if self._listen_up and self._reached_t > t and not self.speech_playing():
                self._listened(back, last=True)     # rådet ned har väntat hela tiden: nu eller aldrig
        elif self._reached_t <= t:
            nav = self._nav()
            if self._listen_up and nav is not None and nav._suggested.get("ice_closing", -1) > t:
                self._listen_back, self._listen_since = None, self.now      # vi kom aldrig upp: skälet står kvar
        elif not self._listen_up:
            self._listen_back = None                # han gick upp för något annat
        else:
            if self.speech != speech and self._listen_news_t is None:
                self._listen_news_t = self.now
            if not self.speech_playing() and (self._listen_news_t is None or self.now - self._listen_news_t >= CLIP_S):
                if self._listened(back):
                    self._listen_back = None        # annars får rådet ned vänta (rådens ordning): vi prövar igen, och säger beskedet med det

    def listening(self) -> bool:
        """Lyssnar vi på antenndjup, på hans råd, och har han inte sagt vad vi hörde än? Då är vägen ned hans att föreslå."""
        return self._listen_back is not None and self._listen_up and self.own.state.ordered_depth <= ANTENNA_DEPTH

    def _listened(self, back: float, last: bool = False) -> bool:
        """Vi gick upp på hans förslag och har lyssnat: han säger att staben inte sagt något nytt (annars säger telegrammet det), och föreslår
        djupet vi hade, eller att vi ligger kvar till sambandstiden när den är nära. Behöver något annat antennen säger han bara det; har
        kaptenen själv valt ett djup sedan dess, ingenting. Falskt: rådet ned får inte ges än, och inget är sagt (`last`: säg det ändå)."""
        if self.own.state.ordered_depth > ANTENNA_DEPTH or self._listen_stays(back):
            return True
        nav = self._nav()
        # under råken i ordern väntar ytläget: "djup 60 igen", och en minut senare navigatörens "ytläge" (nord3 kris slump frö 105)
        lead = nav is not None and nav._under_lead()
        depth = None if lead or self.needs_mast() or self.awaits_reply() or self.tx_done_t is not None else self.dive_depth(round(back))
        data = {"depth": depth, "clock": self._next_window_clock()}
        if depth is not None:
            if self.suggest("listened", "radio.listened", data, order=f"djup {depth}", cooldown=0, level=Level.LEARN, follows="radio."):
                return True
            if not last and self.waits is not None and self.waits.rule != "step":
                return False                        # ett uppdrag som behöver oss uppe tar över; allt annat går över
        self.say("radio.listened", {**data, "depth": None})
        return True

    def _listen_stays(self, back: float) -> bool:
        """Är nästa sambandstid så nära att vi strax skulle upp igen? Då ligger vi kvar till den, och han säger det. Inte om en fara är nära."""
        if self._stay_said(listened=True):
            return True                             # uppe i en råk: samma väntan som efter en rapport därifrån
        i = next((i for i, w in enumerate(self.windows) if i not in self._handled and self.now < w <= self.now + SOON_S), None)
        if i is None or self._stay_danger():
            return False
        self._listen_stay = self.now, i, back
        self.say("radio.listened", {"depth": None, "clock": self.game.clock_str(self.windows[i])[:5], "stay": True})
        return True

    def _listen_down(self) -> None:
        """Vi låg kvar uppe till sambandstiden, och den är avklarad: nu djupet vi hade, om inget annat rått oss ned under tiden."""
        t, i, back = self._listen_stay
        if self.own.state.ordered_depth > ANTENNA_DEPTH or self._suggested.get("leave", -1) >= t or self.now - t > SOON_S + BACK_S:
            self._listen_stay = None
        elif i in self._handled and not (self.needs_mast() or self.awaits_reply() or self.tx_done_t is not None or self.speech_playing()):
            depth = self.dive_depth(round(back))
            if depth is None or self.suggest("listen_down", "radio.suggest.listen_down", {"depth": depth}, order=f"djup {depth}", cooldown=0,
                                             level=Level.LEARN, follows="radio.") or self.waits is None:
                self._listen_stay = None

    def _open_above(self) -> bool:
        """Kommer vi upp till antenndjup här, enligt navigatörens isekolod? Sant där ingen is lodats."""
        nav, s = self._nav(), self.own.state
        last = nav.icemap.latest(self.now) if nav is not None else None
        if last is None:
            return True
        if last.open and max(s.speed, s.ordered_speed) <= STILL_KN:
            return True
        seen = nav.icemap.soundings
        return seen[0].t <= self.now - OPEN_S and all(o.open for o in seen if o.t >= self.now - OPEN_S)

    def _listen_calm(self) -> bool:
        """Är faran över, går det att komma upp, och är det långt till nästa sambandstid? Har navigatören nyss bett om ytläge ur råken väntar
        han på svaret: hans "antenndjup" tog rådet från kaptenen, och efter lyssningen låg båten på 60 m igen med råken förlorad."""
        k, now, nav = self.game.knowledge, self.now, self._nav()
        if self.own.state.ordered_depth <= ANTENNA_DEPTH or self.own.sys.health["radio"] < 0.3 or \
                self.theatre is None or self.theatre.adef.key in PASS_AREAS or \
                nav is not None and (nav.vak is not None or nav.up_asked()) or not self._open_above() or not self.masts_free:
            return False
        if any(w0 - SOON_S <= now < w0 + self.window_len for w0 in self.windows):
            return False
        return not (k.hunted(now) or k.torpedo_alarm(now) or now - max(k.hunt_t, self._fired_near_t()) < CALM_S
                    or k.air_close_now() or self._attacking() or self._threat_near() is not None
                    or self._threat_lost() is not None or self.game.danger_now() is not None)
