"""Övningstorpederna i världens övningsduell (ÖT, `sim/norska.py`), ur ordern och plottet, aldrig ur sanningen.

- **Laddningen.** När ordern om övningen kommer sätter torpedrummet övningsspetsar på raka torpeder, två till tuber och två i
  reserv: helst i tomma tuber, så att de skarpa som är laddade står kvar om en fiende dyker upp. När övningen är över byter de
  tillbaka; under en jakt väntar det (slammer).
- **Skottet.** Mot en ubåt som kan vara båten vi övar mot (`duellen.may_be_rival`) väljer torpedrummet bara övningstorpeder, och
  mot allt annat aldrig dem. En skarp torped under övningen frågar det om en gång (`torp.drill_live`), vart den än ska, utom mot
  ett fartyg som säkert är en fiende långt från våra båtar: där gäller de vanliga frågorna.
"""
from __future__ import annotations

from ...duellen import EXERCISE, may_be_rival
from ...geo import distance
from ...knowledge import foreign_submarine
from ...reports import Quality
from ...weapons import TORPEDO_TYPES
from ...knowledge import OWN_BOAT_NM
from .common import RELOAD_QUIET_S, RELOAD_S

DRILL = "övning"
RAW = "53-61"                   # torpeden som får övningsspets
DRILL_TUBES, DRILL_STOCK = 2, 2
DRILL_STEP_S = 10
WARSHIPS = ("jagare", "patrullbåt")


class DrillMixin:
    """Övningen, som TorpedoRoom ärver."""
    _drill_on = False           # övningsspetsarna är på (klassens värde: äldre sparfiler)

    def _drill(self) -> bool:
        return EXERCISE in self.game.knowledge.order_tasks

    def _rival(self, tr) -> bool:
        """Kan kontakten vara båten ordern säger att vi övar mot?"""
        return self._drill() and tr is not None and may_be_rival(tr.classification)

    def _live_aboard(self) -> bool:
        return any(k != DRILL for k in self._aboard())

    def _wrong_head(self, tr, type_key: str) -> bool:
        """En övningstorped mot något annat än övningens mål (eller vårt eget fartyg i övningen), när vi har skarpa ombord."""
        return TORPEDO_TYPES[type_key].exercise and tr is not None and self._live_aboard() and not tr.friendly \
            and not self._rival(tr)

    def _drill_fits(self, designation: str, type_key: str) -> bool:
        """Passar tuben i en salva mot kontakten som torpedrummet självt väljer?"""
        tr = self.game.knowledge.track(designation)
        return TORPEDO_TYPES[type_key].exercise if self._rival(tr) else not self._wrong_head(tr, type_key)

    def _drill_watch(self) -> None:
        if self.now % DRILL_STEP_S or self._drill() == self._drill_on:
            return
        if self._drill_on:
            self._drill_end()
        else:
            self._drill_begin()

    def _drill_begin(self) -> None:
        self._drill_on = True
        stock, tubes = self.inventory, []
        empty = [t for t in self.tubes if t.load is None and t.loading is None]
        for t in [*empty, *(t for t in reversed(self.tubes) if t.load == RAW)]:
            if len(tubes) == DRILL_TUBES:
                break
            if self.own.sys.health["tubes"] < 0.5 and t.n <= 4 or t.load is None and stock.get(RAW, 0) <= 0:
                continue
            if t.load is None:
                stock[RAW] -= 1
            self._emptied.pop(t.n, None)
            self._put(t, DRILL)
            tubes.append(t.n)
        spare = min(DRILL_STOCK, stock.get(RAW, 0)) if tubes else 0
        if spare:
            stock[RAW] -= spare
            stock[DRILL] = stock.get(DRILL, 0) + spare
        self.say("torp.drill", {"tubes": tubes, "spare": spare, "minutes": (RELOAD_QUIET_S if self._load_quietly() else RELOAD_S) // 60})

    def _drill_end(self) -> None:
        """Stridsspetsarna på igen, först när ingen jagar oss."""
        if self.game.knowledge.hunted(self.now) or self.game.knowledge.torpedo_alarm(self.now):
            return
        self._drill_on = False
        if n := self.inventory.pop(DRILL, 0):
            self.inventory[RAW] = self.inventory.get(RAW, 0) + n
        tubes = [t for t in self.tubes if DRILL in (t.load, t.loading)]
        for t in tubes:
            self._put(t, RAW)
        if n or tubes:
            self.say("torp.drill_end", {"tubes": [t.n for t in tubes]})

    def _put(self, tube, typ: str) -> None:
        tube.load, tube.loading, tube.quiet, tube.clanked = None, typ, self._load_quietly(), 0
        tube.ready_t = self.now + (RELOAD_QUIET_S if tube.quiet else RELOAD_S)

    def _drill_shot(self, designation: str) -> str | None:
        """Varför ingen övningstorped kan skjutas mot övningens mål nu (None: en står redo)."""
        if any(t.load == DRILL for t in self.tubes):
            return None if self._pick_tube(designation) is not None else "ingen övningstorped når " + designation
        if loading := [t for t in self.tubes if t.loading == DRILL]:
            left = max(1, round((min(t.ready_t for t in loading) - self.now) / 60))
            return f"övningstorpederna laddas, klara om {left} minut{'er' if left > 1 else ''}"
        return "ingen övningstorped är laddad" if self.inventory.get(DRILL, 0) else \
            "vi har inga övningstorpeder kvar; den som rapporterar den andra först vinner också"

    def _drill_live(self, designation: str | None, type_key: str) -> bool:
        """En skarp torped medan vi övar mot en av våra egna: torpedrummet frågar en gång, och den frågan räcker."""
        spec = TORPEDO_TYPES[type_key]
        if not self._drill() or spec.exercise or spec.nuclear:
            return False
        tr = self.game.knowledge.track(designation) if designation else None
        if self._surely_enemy(tr):
            return False
        if self.confirm_once(f"drill_live{designation}", "torp.drill_live",
                             {"designation": designation, "type": type_key, "rival": self._rival(tr)}):
            return True
        if not self.game.accepting:         # samma skott frågas inte om för fredens, båtens eller klassningens skull också
            asked = self.__dict__.setdefault("_confirm_asked", {})
            asked["weapons_hold"] = self.now
            if tr is not None:
                asked[f"own_boat{tr.designation}"] = self._confirmed[tr.designation] = self.now
        return False

    def _surely_enemy(self, tr) -> bool:
        """Säkert klassad som fiende, och ingen av våra båtar i närheten, så vitt vi vet."""
        if tr is None or tr.class_quality < Quality.GOD or tr.friendly or \
                not (foreign_submarine(tr.classification) or any(w in tr.classification for w in WARSHIPS)):
            return False
        k, sol = self.game.knowledge, tr.solution
        if sol is None or sol.quality < Quality.OSAKER:
            return False
        dt = (self.now - sol.t) / 3600.0
        x, y = sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt
        if any(self._rival(o) and o.solution is not None and distance(x, y, o.solution.x, o.solution.y) <= OWN_BOAT_NM
               for o in k.tracks.values() if o.held):
            return False
        return k.friendly_boat_near(self.now, OWN_BOAT_NM, point=(x, y)) is None
