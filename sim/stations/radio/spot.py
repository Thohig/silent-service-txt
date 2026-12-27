"""Pejlplatsen ombord (RA5, `sim/pejlplatsen.py`): radiomannen minns varifrån vi sänt, varnar innan vi sänder igen från samma
plats eller länge, och säger efteråt varför de troligen kom, om inget annat förklarar det bättre.

Kunskap: våra egna sändningar med bestickets läge, och det plottet och sonar hört. Om nätet pejlat oss vet han aldrig. Bara i
världens hav (`World.epoch`), inte i passen, där ingen jaktgrupp kommer, och aldrig i avledningen (KM2), där de ska höra oss."""
from __future__ import annotations

import dataclasses

from ...dispatch import SentReport
from ...geo import distance
from ...knowledge import ContactTrack, Hunt
from ...orders import Order
from ...overfart import PASS_AREAS
from ...pejlplatsen import HEARD_S, LONG_S, MOVE_NM, SPOT_NM, SPOT_S, Fix, same_place, weight
from ...reports import Quality
from ...signaler import OFF, ON, SendSignal
from .common import RequestArea, RequestTask, SendReport

CAME_S = 2 * 3600               # de kom så här långt efter sändningen: då var det troligen den
CAME_MIN_S = 10 * 60            # … men inte förr: den som är här fortare än så var redan nära
CAME_NM = 10.0                  # … och så nära platsen, eller vi är kvar där
CAME_STEP_S = 30
OLD_HEARD_S = 10 * 60           # hördes ett känt örlogsfartyg så här nyss när jakten började kan det vara det som har oss
NEW_JOIN_S = 300        # så långt efter jaktens början kan den som började den ha fått sin beteckning
GIVEN = frozenset({"bevakning", "fyrar", "råken", "inspelning"})     # platsen står i ordern: rådet att gå härifrån går inte att följa


class SpotMixin:
    """Pejlplatsen, som RadioStation ärver. Klassvärdena: äldre sparfiler."""
    _sent_from: tuple[Fix, ...] = ()            # sändningarna de senaste timmarna, också de avbrutna, med bestickets läge
    _spot_asked: tuple[int, float, float] | None = None     # frågan inför en sändning härifrån: (när, var)
    _spot_told_t: int = -10**9                  # då vi senast sade varför de kom
    _tx_advised: bool = False                   # sändningen som pågår föreslog besättningen själv
    _sent_advised: tuple[int, ...] = ()         # … och när de sändes (`Fix.t`): dem lovar han inte att göra kortare

    def _spots(self) -> bool:
        """Räknas platsen här, och nu?"""
        return self.world.epoch is not None and "avledning" not in self.game.knowledge.order_tasks \
            and not (self.theatre is not None and self.theatre.adef.key in PASS_AREAS)

    def _move_word(self) -> int:
        """Så långt borde vi gå innan vi sänder igen (sjömil), 0 när ordern säger var vi ska vara."""
        return 0 if self.game.knowledge.order_tasks & GIVEN else MOVE_NM

    def _note_sent(self, seconds: float) -> None:
        if seconds < HEARD_S or not self._spots():
            return                              # för kort för nätet, eller stabens lockbete: de ska komma
        nav = self._nav()
        x, y = self.game.own_position_estimate()
        old = [f for f in self._sent_from if self.now - f.t <= SPOT_S + CAME_S]
        self._sent_from = (*old, Fix(self.now, x, y, nav.uncertainty() if nav is not None else 0.0, seconds))
        self._sent_advised = (*(t for t in self._sent_advised if t >= self._sent_from[0].t), *((self.now,) if self._tx_advised else ()))

    def spot_word(self, seconds: float) -> dict:
        """Sänder vi så länge nu: blir platsen tydlig för dem? Tom om inte, annars hur ofta och när vi sänt härifrån, för fraserna."""
        if not self._spots():
            return {}
        x, y = self.game.own_position_estimate()
        old = same_place(self._sent_from, x, y, self.now)
        if not weight([*old, Fix(self.now, x, y, 0.0, seconds)]):
            return {}
        return {"spot": {"n": len(old), "min": max(1, round((self.now - old[-1].t) / 60)) if old else 0, "long": seconds >= LONG_S,
                         "move": self._move_word()}}

    def intercept(self, order: Order) -> bool:
        """Kaptenens egen order om en sändning från en plats som blir tydlig: radiomannen säger det en gång per plats, och frågar."""
        if super().intercept(order):
            return True
        if not self._spots() or self.game.knowledge.hunted(self.now):
            return False
        r = self._would_send(order)
        word = self.spot_word(r.duration_s) if r is not None else {}
        if not word:
            return False
        x, y = self.game.own_position_estimate()
        a = self._spot_asked
        if a is not None and self.now - a[0] <= SPOT_S and distance(a[1], a[2], x, y) <= SPOT_NM \
                and "spot" not in (getattr(self, "_confirm_asked", None) or {}):
            return False                        # sagt, och kaptenen sände ändå
        self._spot_asked = (self.now, x, y)
        return self.confirm_once("spot", "radio.spot_confirm", {**word, "seconds": r.duration_s})

    def _would_send(self, order: Order) -> SentReport | None:
        """Rapporten ordern skulle sända nu; None om den inte sänder något (också när den nekas, med sitt eget skäl)."""
        if isinstance(order, SendSignal):
            from ..bridge import BridgeWatch
            if order.boat is None or order.what in (OFF, ON) or self.game.station(BridgeWatch).lamp_open(order.boat) \
                    or self._no_signal(order) is not None:
                return None
        elif not isinstance(order, (SendReport, RequestArea, RequestTask)) or self._no_send() is not None \
                or isinstance(order, RequestArea) and self._no_request(order.area) is not None \
                or isinstance(order, RequestTask) and self._no_task_request(order.want) is not None:
            return None
        if not isinstance(order, SendReport):
            return dataclasses.replace(self.draft("short"), events=())
        r = self.draft(order.kind, order.target)
        return None if r.kind == "contact" and not r.contacts else r

    def _spot_watch(self) -> None:
        """Kom de efter sändningarna härifrån? Fienden har oss, eller ett örlogsfartyg vi inte hört förut nära platsen, och så långt
        efter att det hunnit hit. En gång, sedan tyst i `CAME_S`."""
        if self.now % CAME_STEP_S or not self._sent_from or self.now - self._spot_told_t < CAME_S:
            return
        last = self._sent_from[-1]
        here = [*same_place(self._sent_from[:-1], last.x, last.y, last.t), last]
        # sändningarna från och med den som gjorde platsen tydlig, den senaste först; ett "troligen" går före ett "kanske"
        best = None
        for i in range(len(here), 0, -1):
            sent = here[:i]
            if not weight(sent) or self.now - sent[-1].t > CAME_S:
                break
            found = self._came(sent[-1])
            if found is not None and (best is None or found[3] > best[1][3]):
                best = (sent, found)
        if best is None:
            return
        sent, (why, minutes, designation, q) = best
        self._spot_told_t = self.now
        # kortare nästa gång: bara om kaptenen själv beordrade en lång
        short = any(f.seconds >= LONG_S and f.t not in self._sent_advised for f in sent)
        self.say("radio.spot_came", {"why": why, "minutes": minutes, "designation": designation, "n": len(sent), "short": short,
                                     "seconds": round(sum(f.seconds for f in sent)), "move": self._move_word()}, quality=q)

    def _came(self, sent: Fix) -> tuple[str, int, str | None, Quality] | None:
        """Tecknet på att de kom efter sändningen: varför, minuterna, kontakten och hur säkert det är. None också när något annat
        förklarar det bättre: vi har själva skjutit eller pingat, eller den som har oss var här redan före sändningen."""
        k, since = self.game.knowledge, sent.t + CAME_MIN_S
        near = distance(*self.game.own_position_estimate(), sent.x, sent.y) <= CAME_NM
        nav = self._nav()
        hunters = ("jagare", "patrullbåt", *(("ubåt",) if nav is not None and nav.under_ice() else ()))     # under isen söker deras ubåtar
        ships = [tr for tr in k.tracks.values() if not (tr.benign or tr.friendly or tr.sunk) and any(w in tr.classification for w in hunters)]
        hunt = k.hunt_now(self.now)
        if hunt is not None and hunt.t0 >= since and near:
            if self._gave_away(hunt.t0) or (q := self._hunter_is_new(hunt, ships, since)) is None:
                return None
            return "hunted" if q >= Quality.GOD else "hunted_maybe", round((hunt.t0 - sent.t) / 60), None, q
        for tr in ships:
            if not tr.held or tr.first_t < since or self._gave_away(tr.first_t):
                continue
            sol = tr.solution
            placed = sol is not None and sol.quality >= Quality.OSAKER
            if distance(sol.x, sol.y, sent.x, sent.y) <= CAME_NM if placed else near:
                return "heard", round((tr.first_t - sent.t) / 60), tr.designation, Quality.OSAKER
        return None

    def _gave_away(self, t: int) -> bool:
        """Har vi själva skjutit eller pingat den senaste timmen före `t` (sonars märken), eller sågs vi i ytläge?"""
        from ..sonar_room import SonarRoom
        k = self.game.knowledge
        return any(m.kind in ("ping", "launch") and 0 <= t - m.t <= 3600 for m in self.game.station(SonarRoom).own_marks) \
            or any(0 <= t - seen <= 3600 for seen in (k.shelled_t, k.followed_t))

    def _hunter_is_new(self, hunt: Hunt, ships: list[ContactTrack], since: int) -> Quality | None:
        """Är den som har oss någon som kommit efter sändningen? Den som pingar, om sonar vet vem det är; annars bara "kanske" när ett
        örlogsfartyg vi redan hade hördes då jakten började."""
        from ..sonar_room import SonarRoom
        k = self.game.knowledge
        named = [tr for d in self.game.station(SonarRoom).hunting_pingers(hunt.t0) if (tr := k.tracks.get(d)) is not None]
        # en ny räknas bara om den var här när jakten började, och de som var kända före sändningen får radion att tiga hela jakten
        if any(since <= tr.first_t <= hunt.t0 + NEW_JOIN_S for tr in named):
            return Quality.GOD
        if any(tr.first_t < since for tr in named):
            return None
        old = any(tr.first_t < since and (tr.held or tr.observations and tr.observations[-1].t >= hunt.t0 - OLD_HEARD_S) for tr in ships)
        return Quality.OSAKER if old else Quality.GOD
