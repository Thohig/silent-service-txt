"""Norska havets uppdrag (9.6) var för sig: en bot får ett bestämt uppdrag av staben, och vi ser hur det går.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/norska_uppdrag.py <svansen|duell|övningsduell> [skede=fred|kris|krig] [bot=ja]
        [frön=16 eller 17-32] [visa=1]

Havet är Norska havet med en epok och två båtar. I svansen och duellen är en av dem inne, i övningsduellen båda (samma bot).
Uppdraget läggs ut efter `FORE_S` patrull, som vid ett sambandstillfälle. Raden per frö: utfallet, minuterna till det, det
närmaste vi var målet, och för svansen om skuggaren hade oss när vakthavande sa att vi var fria."""
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import END_W, PHASE_W, Captain  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.duellen import DUEL, EXERCISE, TAIL  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.geo import distance  # noqa: E402
from sim.scenario.varld import world_patrol_room  # noqa: E402
from sim.sea import Sea  # noqa: E402
from sim.stations.radio import RadioStation  # noqa: E402

HOURS, FORE_S, WAIT_S = 5, 20 * 60, 3 * 3600


def games_in(seed, phase, awake):
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS["norska"], boats=2, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(2):
        sea.rest(n)
    for n in range(awake):
        sea.wake(n, fresh=True)
    return games[:awake], scs[0].theatre


def give(th, w, g, kind):
    a = th.assignment(g.boat)
    return th._tail_task(w, g.boat) if kind == TAIL else th._duel_task(w, g.boat) if kind == DUEL else th._exercise_task(w, g.boat, a)


def tell(th, w, g):
    """Ordern når båten nu, med det som annars ligger i kön."""
    for m in th.deliver(w, g.boat):
        g.station(RadioStation).relayed(m)


def run(job):
    kind, phase, bot, seed, show = job
    games, th = games_in(seed, phase, 2 if kind == EXERCISE else 1)
    g, w = games[0], games[0].world
    caps = [Captain(bot) for _ in games]
    for x, cap in zip(games, caps):
        a = th.assignment(x.boat)
        a.entry, a.next_at = False, 10**9           # inga andra uppdrag
        cap.begin(x)
        x.bus.subscribe(ReportDelivered, lambda e, x=x, cap=cap: cap.feed(x, e))
        if show:
            x.bus.subscribe(ReportDelivered, lambda e, x=x: print(seed, x.boat.id, x.clock_str(), e.report.type, "|", e.report.text[:300]))

    def step():
        for x, cap in zip(games, caps):
            if not x.over:
                x.tick()
                cap.step(x)
        for x in games:                             # bara det här uppdraget
            th.assignment(x.boat).next_at = 10**9
    t, waited = None, 0
    while waited < FORE_S:
        step()
        waited += 1
    while t is None and waited < WAIT_S and not g.over:
        if (t := give(th, w, g, kind)) is None:
            for _ in range(60):
                step()
            waited += 60
    if t is None:
        return seed, "inget", 0, 0.0, None
    a = th.assignment(g.boat)
    th._give(a, t)
    for x in games:
        tell(th, w, x)
    t0, near = g.now, 99.0
    while g.now - t0 < HOURS * 3600 and not g.over and not a.done:
        step()
        marks = [v.state for v in t.targets] or [games[-1].boat.state]
        near = min(near, *(distance(g.boat.state.x, g.boat.state.y, s.x, s.y) for s in marks))
    still = next((x["still"] for x in w.mission.get("tails", [])), None)
    end = a.done[-1]["result"] if a.done else f"slut ({(w.boat_outcome(g.boat.id) or {}).get('outcome')})" if g.over else "pågår"
    took = (g.now - t0) // 60
    if kind == TAIL and end == "undkom" and phase == "krig":
        for _ in range(3600):                       # och den närmaste timmen efter beskedet?
            if g.over:
                end = "undkom, sänkt sedan"
                break
            step()
    return seed, end, took, near, still


def main():
    kind, opts = sys.argv[1], dict(x.split("=", 1) for x in sys.argv[2:])
    if kind not in (TAIL, DUEL, EXERCISE):
        raise SystemExit(__doc__)
    phase, bot, span = opts.get("skede", "fred"), opts.get("bot", "ja"), opts.get("frön", "16")
    lo, hi = (int(x) for x in span.split("-")) if "-" in span else (1, int(span))
    jobs = [(kind, phase, bot, s, opts.get("visa") == "1") for s in range(lo, hi + 1)]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    print(kind, phase, bot, dict(Counter(r[1] for r in rows)),
          f"hade oss ändå: {sum(r[4] is True for r in rows)}" if kind == TAIL else "")
    for s, res, m, near, still in rows:
        print(f"  frö {s}: {res} efter {m} min, närmast {near:.1f} nm" + (", hade oss ändå" if still else ""))


if __name__ == "__main__":
    main()
