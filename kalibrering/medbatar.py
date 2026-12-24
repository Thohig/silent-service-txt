"""Medbåtarna i mätningen av takten (M10.3): `varld.py takt … medbatar=0,3` med ja- och verktygsboten som spelare.

`Rigg` för in medbåtarna i havet i serverns takt (`server/medbatar.py`), utan server: den första efter en minut, sedan var
femte, och en ny en halvtimme efter en som sänkts eller gått hem, så länge det finns lediga båtar. Spelaren mäts av `varld.py`
som förut. Här räknas hur ofta spelaren märker av en medbåt (målet 1–3 gånger i timmen):

- `telegram`: staben nämner en av dem (inne, borta, tyst, eller hennes rapport);
- `hörd`: sonar får henne (igen efter minst en halvtimme utan);
- `jakten`: besättningen rapporterar pingar eller explosioner medan en medbåt är jagad och spelaren inte är det (högst en gång i
  halvtimmen).

En stund (`MOMENT_S`) räknas en gång. Sanningen läses bara här, aldrig av spelet."""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import statistics
from collections import Counter

from kalibrering import rapporterna  # noqa: E402
from server.medbatar import FIRST_S, GAP_S, REPLACE_S
from sim import medbatar
from sim.events import ReportDelivered, TelegramReceived
from sim.ownship import boat_name

AGAIN_S = 30 * 60
MOMENT_S = 60
NOISE = ("ping", "depth", "explosion", "charge")        # i rapportens typ: jakten hörs


class Rigg:
    def __init__(self, game, most: int, seed: int, first: int = 1) -> None:
        """first: den första platsen som är ledig (de före är kaptener, `krislaget.py`)."""
        self.game, self.most, self.seed, self.first = game, most, seed, first
        self.sea, self.world = game.sea, game.world
        self.t0 = game.now
        self.bots: dict[int, medbatar.Botkapten] = {}
        self.next_in = game.now + FIRST_S
        self.gone: set[int] = set()
        self.marks: list[tuple[float, str]] = []
        self.last: dict[str, float] = {}
        self.names: set[str] = set()
        self.held: dict[int, float] = {}            # platsen → när spelarens sonar senast hade henne
        game.bus.subscribe(TelegramReceived, self._telegram)
        game.bus.subscribe(ReportDelivered, self._report)

    def _mark(self, kind: str, key: str, again: float) -> None:
        now = self.game.now
        if now - self.last.get(key, -1e9) >= again:
            self.marks.append((now - self.t0, kind))
            self.last[key] = now

    def _telegram(self, e) -> None:
        if any(n in e.text for n in self.names):
            self._mark("telegram", "telegram", 0)

    def _report(self, e) -> None:
        if any(w in e.report.type for w in NOISE) and not self.game.knowledge.hunted(self.game.now) and self._hunted():
            self._mark("jakten", "jakten", AGAIN_S)

    def live(self) -> list[int]:
        return [n for n in self.bots if not self.sea.games[n].over]

    def _hunted(self) -> bool:
        return any(self.sea.games[n].knowledge.hunted(self.game.now) for n in self.live())

    def step(self) -> None:
        """Efter spelarens `tick`: de andra båtarnas, och botkaptenerna."""
        now = self.game.now
        for n in self.live():
            self.sea.games[n].tick()
        for n in self.live():
            medbatar.step(self.bots[n], self.sea.games[n])
        for n in self.bots:
            if self.sea.games[n].over and n not in self.gone:
                self.gone.add(n)
                self.next_in = max(self.next_in, now + REPLACE_S)
        if len(self.live()) < self.most and now >= self.next_in and \
                (n := next((n for n in range(self.first, len(self.sea.games)) if n not in self.bots), None)) is not None:
            g = self.sea.games[n]
            self.bots[n] = medbatar.board(g, n, f"{self.seed}:{n}")
            self.names.add(boat_name(g.boat.id))
            self.next_in = now + GAP_S
        if now % 10 == 0:
            for n in self.live():
                if medbatar.held_by(self.game, self.sea.games[n].boat.id):
                    if now - self.held.get(n, -1e9) >= AGAIN_S:
                        self._mark("hörd", f"b{n}", 0)
                    self.held[n] = now

    def summary(self) -> dict:
        moments: list[float] = []
        for t, _ in self.marks:
            if not moments or t - moments[-1] >= MOMENT_S:
                moments.append(t)
        m, by = self.world.mission, self.world.mission.get("sunk_by", {})
        ids = {self.sea.games[n].boat.id for n in self.bots}
        return {"moments": len(moments), "kinds": dict(Counter(k for _, k in self.marks)), "out": len(self.bots),
                "ends": dict(Counter((self.world.boat_outcome(self.sea.games[n].boat.id) or {}).get("outcome", "?") for n in self.gone)),
                "sunk": sum(s in ids for s in by.values()), "own": sum(s[0] in ids for s in m.get("boats_torpedoed", {}).values()),
                "sunk_player": sum(s == self.game.boat.id for s in by.values())}


def report(rows: list[dict]) -> None:
    """Under takten: 0 mot n medbåtar, per skede och bot (raderna har `crew`)."""
    for phase, bot in dict.fromkeys((r["phase"], r["bot"]) for r in rows):
        print(f"\nmedbåtarna, {phase} {bot}:")
        for n in sorted({r["crew"] for r in rows}):
            mine = [r for r in rows if (r["phase"], r["bot"], r["crew"]) == (phase, bot, n)]
            if not mine:
                continue
            h = sum(r["dotid"]["end"] for r in mine) / 3600
            gaps = [x for r in mine for x in r["dotid"]["gaps_strict"]]
            tasks = Counter(t.split(":")[0] for r in mine for t in r["tasks"])
            print(f"  {n}: {len(mine)} frön, {h:.0f} h; förluster {sum(r['out'] == 'lost' for r in mine)}, jagad "
                  f"{100 * sum(r['hunted_s'] for r in mine) / 3600 / h:.1f} % av tiden; dötid median "
                  f"{statistics.median(gaps) / 60:.0f} min, i luckor över 30 min {100 * sum(g for g in gaps if g > 1800) / sum(gaps):.0f} %; "
                  f"uppgifter {sum(r['given'] for r in mine)} ({', '.join(f'{k} {v}' for k, v in tasks.most_common())}), "
                  f"spelaren sänkte {sum(r['marks']['sunk_player'] for r in mine)}")
            rapporterna.report(mine, h)
            if n:
                m = [r["marks"] for r in mine]
                kinds, ends = sum((Counter(x["kinds"]) for x in m), Counter()), sum((Counter(x["ends"]) for x in m), Counter())
                print(f"     märks {sum(x['moments'] for x in m) / h:.1f} gånger i timmen ({', '.join(f'{k} {v / h:.1f}' for k, v in kinds.items())}); "
                      f"ute {sum(x['out'] for x in m)}, slut {dict(ends)}, sänkte {sum(x['sunk'] for x in m)}, egna båtar {sum(x['own'] for x in m)}")
