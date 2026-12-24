"""De gemensamma uppdragen (KM2, `sim/samarbete.py`): hur ofta löses de, och vad kostar de?

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/samarbete.py <konvojen|avledningen|vakten> [skede=krig] [hav=karibien]
        [med=ja|medbåt|borta|ensam] [bot=ja|verktyg] [frön=1-16] [visa=1]

Två båtar i havet, `APART` sjömil isär (den andra läggs där, på djupt vatten). Efter `FORE_S` patrull frågar staben om just det uppdraget (nytt försök varje minut medan
det inte finns något). Boten svarar ja; ja-boten skjuter aldrig, så konvojen mäts med verktygsboten. `med`: den andra är en ja-bot, en medbåt med botkapten, en ja-bot som loggar ut
`AWAY_AFTER_S` efter ordern, eller ingen (`ensam`: ja-boten får huvudrollens vanliga uppdrag, till jämförelse).

Raden per frö: utfallet (`mission["coop"]`), båtarnas delar, sänkta fartyg, förluster, och minuterna till slutet."""
import math
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from norska_uppdrag import tell  # noqa: E402
from varld import END_W, PHASE_W, Captain  # noqa: E402

from sim import medbatar, samarbete  # noqa: E402
from sim.area import AREAS  # noqa: E402
from sim.botkapten import Botkapten  # noqa: E402
from sim.events import Relocated, ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.geo import distance  # noqa: E402
from sim.kamrater import SOLVED  # noqa: E402
from sim.scenario.varld import world_patrol_room  # noqa: E402
from sim.sea import Sea  # noqa: E402

HOURS, FORE_S, WAIT_S, AWAY_AFTER_S = 5, 15 * 60, 3 * 3600, 10 * 60
APART = (12.0, 18.0)
KINDS = (samarbete.CONVOY, samarbete.DIVERT, samarbete.GUARD)


def games_in(area, seed, phase):
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=2, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    for n in range(2):
        sea.rest(n)
    for n in range(2):
        sea.wake(n, fresh=True)
    th, rng, a = scs[0].theatre, random.Random(f"samarbete:{seed}"), games[0].boat.state
    sea.rest(1)
    b = games[1].boat.state
    for _ in range(2000):
        r, c = rng.uniform(*APART), math.radians(rng.uniform(0, 360))
        x, y = a.x + r * math.sin(c), a.y + r * math.cos(c)
        if th._inside(x, y, -3.0) and th._deep(sea.world, x, y, 120.0) and \
                all(distance(x, y, v.state.x, v.state.y) > 6 for v in sea.world.enemy_ships):
            games[1].bus.publish(Relocated(games[1].now, x - b.x, y - b.y))      # besticket följer med, som i `Sea.wake`
            b.x, b.y = x, y
            break
    sea.wake(1, fresh=True, stay=True)
    return sea, games, th


def ask(th, w, games, kind):
    """Stabens fråga om just det här uppdraget, som `_coop_offer` ställer den."""
    (g, o), (a, b) = games, [th.assignment(x.boat) for x in games]
    if not th._coop_possible(w, kind, g.boat, a, o.boat, b):
        return None
    p = samarbete.Pair(len(th.pairs) + 1, kind, [g.boat.id, o.boat.id], w.time)
    th.pairs.append(p)
    for x, xa in ((g, a), (o, b)):
        if medbatar.is_staff(w, x.boat.id):
            p.said[x.boat.id] = True
        else:
            xa.queue.append(samarbete.CoopAsk(p.n))
            tell(th, w, x)
    return p


def alone(th, w, g, kind):
    a = th.assignment(g.boat)
    kinds = ("anfall",) if kind == samarbete.CONVOY else ("spaning", "foto")
    if kind == samarbete.GUARD:
        t = th._post_task(w, g.boat, a)
    else:
        t = th._choose(w, g.boat, a, kinds) or th._setup_task(w, g.boat, kinds, asked=True)
    if t is not None:
        th._give(a, t)
        tell(th, w, g)
    return t


def run(job):
    kind, phase, area, mate, bot, seed, show = job
    sea, games, th = games_in(area, seed, phase)
    w, bots = games[0].world, {}
    for n, x in enumerate(games):
        a = th.assignment(x.boat)
        a.entry, a.next_at, a.n = False, 10**9, 1
        if n and mate == "medbåt":
            medbatar.mark(w, x.boat.id)
            bots[n] = Botkapten.ny(seed, x.boat.id)
            bots[n].ta_befal(x)
        elif n and mate == "ensam":
            sea.rest(1)
        else:
            cap = bots[n] = Captain(bot)
            cap.begin(x)
            x.bus.subscribe(ReportDelivered, lambda e, x=x, cap=cap: cap.feed(x, e))
        if show:
            x.bus.subscribe(ReportDelivered, lambda e, x=x: print(seed, x.boat.id, x.clock_str(), e.report.type, "|", e.report.text[:400], e.report.data.get("text", "")))

    hunted = [0, 0]

    def step():
        for n, x in enumerate(games):
            if n in sea.resting or x.over:
                continue
            x.tick()
            if x.over:
                continue
            medbatar.step(bots[n], x) if isinstance(bots[n], Botkapten) else bots[n].step(x)
            hunted[n] += x.knowledge.hunted(x.now)
        for x in games:
            th.assignment(x.boat).next_at = 10**9
    waited, p = 0, None
    a = th.assignment(games[0].boat)
    while waited < WAIT_S and p is None and not any(x.over for x in games):
        step()
        waited += 1
        if waited >= FORE_S and waited % 60 == 0:
            p = alone(th, w, games[0], kind) if mate == "ensam" else ask(th, w, games, kind)
    if p is None:
        return seed, "inget", [], 0, 0, 0, []
    t0, began, end = w.time, None, None
    while w.time - t0 < HOURS * 3600 and end is None and not all(x.over or n in sea.resting for n, x in enumerate(games)):
        step()
        if mate == "ensam":
            end = ("löst" if a.done[-1]["result"] in SOLVED else "missat", [a.done[-1]["result"]]) if a.done else None
            continue
        began = began or (w.time if p.state == "pågår" else None)
        if mate == "borta" and began and w.time == began + AWAY_AFTER_S and 1 not in sea.resting and not games[1].over:
            sea.rest(1)
        if done := w.mission.get("coop"):
            end = done[-1]["result"], done[-1]["parts"]
    lost = [x.boat.id for x in games if (w.boat_outcome(x.boat.id) or {}).get("outcome") == "lost"]
    sunk = sum(1 for v in w.contacts if v.sunk and v.side == "enemy")
    return seed, *(end or ("pågår" if not lost else "slut", [])), sunk, len(lost), (w.time - t0) // 60, [h // 60 for h in hunted]


def main():
    kind, opts = sys.argv[1], dict(x.split("=", 1) for x in sys.argv[2:])
    if kind not in KINDS:
        raise SystemExit(__doc__)
    phase, area, mate = opts.get("skede", "krig"), opts.get("hav", "karibien"), opts.get("med", "ja")
    lo, hi = (int(x) for x in opts.get("frön", "1-16").split("-"))
    bot = opts.get("bot", "verktyg" if kind == samarbete.CONVOY else "ja")
    jobs = [(kind, phase, area, mate, bot, s, opts.get("visa") == "1") for s in range(lo, hi + 1)]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run, jobs))
    print(kind, phase, area, mate, bot, dict(Counter(r[1] for r in rows)), "sänkta", sum(r[3] for r in rows), "förluster", sum(r[4] for r in rows))
    for s, res, parts, sunk, lost, took, hunted in rows:
        print(f"  frö {s}: {res} {parts}, {sunk} sänkta, {lost} förlorade, {took} min, jagade {hunted}")


if __name__ == "__main__":
    main()
