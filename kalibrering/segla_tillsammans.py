"""Två som seglar ihop (BK2, `sim/paret.py`) mot två ensamma i samma hav: hur snart har båda ordern, hur ofta löses uppdraget, och vad kostar det?

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/segla_tillsammans.py [hav=karibien,clyde,nord3,norska] [skede=fred,krig] [frön=1-8]
        [timmar=4] [hur=par|ensamma|båda] [ny=1] [bot=ja|verktyg] [passiv=1|2] [extra=0] [slag=konvojen,avledningen] [visa=1] [rader=1] [jobb=3]

Båt 1 går in, och `HOST_S` senare båt 2, `APART` sjömil bort där det går (så ska BK1 placera den) och paras ihop med den. `ny`: båt 2:s kapten är ny och får rundturen och
manöverprovet erbjudna, som i menyn. `extra`: så många andra båtar i havet, också med ja-botar. `ensamma`: samma båtar på samma platser, utan paret.
`slag`: de här gemensamma uppdragen i stället för valet i `paret._company_kinds` (går inget av dem ges vanliga uppdrag). `passiv`: den båten (1 värden, 2 gästen) gör ingenting alls. Väntan: från att den enas del var klar till att han har en order eller en fråga igen.
Botarna svarar ja till besättningen och till staben. Tiderna räknas från att de parades ihop."""
import math
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import END_W, PHASE_W, Captain  # noqa: E402

from sim.area import AREAS  # noqa: E402
from sim.events import Relocated, ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.geo import distance  # noqa: E402
from sim.kamrater import SOLVED  # noqa: E402
from sim.scenario.varld import world_patrol_room  # noqa: E402
from sim.sea import Sea  # noqa: E402
from sim.stations.harbor_officer import HarborOfficer  # noqa: E402
from sim.stations.radio.common import POST_NEAR_NM  # noqa: E402
from sim.uppdrag import POST  # noqa: E402

HOST_S = 20 * 60                # värden har varit ute så länge
APART = (8.0, 15.0)             # dit ska platsen läggas (BK1) …
DEEP_M, CLEAR_NM = 100.0, 6.0   # … på djupt vatten, inte närmare fienden än så


def beside(sea, th, host, guest, rng):
    """Båt 2 en bit från båt 1. Ryms det inte: så nära måttet det går."""
    a, b, best = host.boat.state, guest.boat.state, None
    foes = [v.state for v in sea.world.enemy_ships if not v.sunk]
    for i in range(3000):
        r, c = rng.uniform(*APART) if i < 2000 else rng.uniform(4.0, 25.0), math.radians(rng.uniform(0, 360))
        x, y = a.x + r * math.sin(c), a.y + r * math.cos(c)
        if th._inside(x, y, -2.0) and th._deep(sea.world, x, y, DEEP_M) and all(distance(x, y, s.x, s.y) >= CLEAR_NM for s in foes):
            best = x, y
            break
    if best is not None:
        guest.bus.publish(Relocated(guest.now, best[0] - b.x, best[1] - b.y))
        b.x, b.y = best


def run(job):
    area, phase, seed, hours, paired, new, bot, extra, show, passive, kinds = job
    w = PHASE_W[phase]
    state = {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=2 + extra, epoch=True, state=state)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    th, world = scs[0].theatre, sea.world
    if kinds:
        type(th)._company_kinds = lambda self, c: list(kinds)
    for n in range(len(games)):
        sea.rest(n)
    bots = {}

    def board(n, stay=False):
        g = games[n]
        sea.wake(n, fresh=True, stay=stay)
        bots[n] = cap = Captain(bot)
        cap.begin(g)

        def hear(e, g=g, cap=cap, n=n):
            if n != passive - 1:
                cap.feed(g, e)
                if e.report.type == "radio.company.waits":      # ingen ja-order: kaptenen svarar själv medan de har oss
                    g.command("staben ja")
            if show:
                print(f"{seed}.{n + 1} {g.clock_str()} {e.report.type} | {e.report.text[:300]} {e.report.data.get('text', '')}")
        g.bus.subscribe(ReportDelivered, hear)

    def step():
        for n in bots:
            if not games[n].over:
                games[n].tick()
                if not games[n].over and n != passive - 1:
                    bots[n].step(games[n])
    for n in (0, *range(2, 2 + extra)):
        board(n)
    for _ in range(HOST_S):
        step()
    beside(sea, th, games[0], games[1], random.Random(f"plats:{seed}"))
    board(1, stay=True)
    apart = distance(games[0].boat.state.x, games[0].boat.state.y, games[1].boat.state.x, games[1].boat.state.y)
    if new:
        games[1].station(HarborOfficer).welcome(["rundtur", "manöverprov"])
    ids = [g.boat.id for g in games[:2]]
    if paired and (why := th.sail_together(world, *ids, new=(ids[1],) if new else ())) is not None:
        raise SystemExit(f"{area} {phase} {seed}: {why}")
    t0, order, idle, since, waits, asked = world.time, None, [0, 0], [None, None], [], set()
    posts, had = [], 0
    for _ in range(int(hours * 3600)):
        step()
        if order is None:
            a, b = (th.assignments[i] for i in ids)
            p = th._mission(th._company(ids[0])) if paired and th._company(ids[0]) is not None else None
            if (p is not None and all(x.told_t is not None and x.task is not None and x.task.n == p.tasks.get(x.boat_id) for x in (a, b))) \
                    if paired else (a.told_t is not None and b.told_t is not None):
                order = world.time - t0
        if not world.time % 10:
            co = th._company(ids[0]) if paired else None
            for i in (0, 1):
                a = th.assignments[ids[i]]
                if order is not None and not games[i].over and a.told_t is None and not a.recalled:
                    idle[i] += 10
                if co is not None and co.state == "uppdrag" and ids[i] in co.part_t and a.told_t is None:
                    since[i] = since[i] if since[i] is not None else co.part_t[ids[i]]
                elif since[i] is not None:
                    waits.append((world.time - since[i]) / 60)
                    since[i] = None
            if co is not None and len(co.missions) > had:
                had = len(co.missions)
                for i in (0, 1):
                    t, s = th.assignments[ids[i]].task, games[i].boat.state
                    if had > 1 and t is not None and t.kind == POST:
                        held = th._coop_result(th.pairs[co.missions[-2] - 1], ids[i]) in SOLVED
                        posts.append((round(distance(s.x, s.y, *t.at), 1), "höll" if held else "avbröts"))
            if co is not None and co.asked_at:
                asked.add(co.asked_at)
        if all(games[n].over for n in (0, 1)):
            break
    waits += [(world.time - s) / 60 for s in since if s is not None]
    c = th.companies[0] if th.companies else None
    coop = [r for r in world.mission.get("coop", []) if c is not None and r["n"] in c.missions]
    own = [t["result"] for t in world.mission.get("war_tasks", []) if t.get("boat") in ids]
    lost = [(world.boat_outcome(i) or {}).get("outcome") == "lost" for i in ids]
    return {"hav": area, "skede": phase, "par": paired, "frö": seed, "nm": round(apart, 1), "order_min": None if order is None else round(order / 60, 1),
            "gemensamma": [(r["kind"], r["result"], r["parts"]) for r in coop], "pågår": c is not None and c.state == "uppdrag",
            "egna_lösta": sum(r in SOLVED for r in own), "egna_missade": sum(r == "missad" for r in own), "förlorade": sum(lost),
            "utan_order_h": sum(idle) / 3600, "väntan": [round(x) for x in waits], "frågan": len(asked), "nya_poster": posts,
            "h": sum(games[n].now - (0 if n == 0 else t0) for n in (0, 1)) / 3600, "slut": c.why if c is not None else ""}


def waited(ws):
    ws = sorted(ws)
    return f"{ws[len(ws) // 2]}, {ws[-1]} min, {sum(x > 45 for x in ws)} av {len(ws)}" if ws else "–"


def main():
    o = dict(x.split("=", 1) for x in sys.argv[1:])
    lo, hi = (int(x) for x in o.get("frön", "1-8").split("-"))
    how = {"par": [True], "ensamma": [False], "båda": [True, False]}[o.get("hur", "båda")]
    keys = [(a, p, h) for a in o.get("hav", "karibien,clyde,nord3,norska").split(",") for p in o.get("skede", "fred,krig").split(",") for h in how]
    jobs = [(a, p, s, float(o.get("timmar", 4)), h, o.get("ny", "1") == "1", o.get("bot", "ja"), int(o.get("extra", 0)), o.get("visa") == "1", int(o.get("passiv", 0)), tuple(o["slag"].split(",")) if "slag" in o else ())
            for a, p, h in keys for s in range(lo, hi + 1)]
    with ProcessPoolExecutor(int(o.get("jobb", 3))) as ex:
        rows = list(ex.map(run, jobs))
    print("hav       skede  hur       ordern (median, längst, inom 30 min)  gemensamma uppdrag                    egna lösta/missade  förluster/båttimmar  utan order  frågan nådd  väntan (median, längst, över 45 min)")
    for a, p, h in keys:
        rs = [r for r in rows if (r["hav"], r["skede"], r["par"]) == (a, p, h)]
        t = sorted(r["order_min"] for r in rs if r["order_min"] is not None)
        got = Counter(f"{k} {res}" for r in rs for k, res, _ in r["gemensamma"])
        words = f"{t[len(t) // 2]:.0f}, {t[-1]:.0f} min, {sum(x <= 30 for x in t)} av {len(rs)}" if t else f"aldrig ({len(rs)})"
        print(f"{a:9} {p:6} {'par' if h else 'ensamma':8}  {words:36}  {', '.join(f'{k} {n}' for k, n in sorted(got.items())) or '–':40} "
              f"pågår {sum(r['pågår'] for r in rs)}  {sum(r['egna_lösta'] for r in rs)}/{sum(r['egna_missade'] for r in rs)}  "
              f"{sum(r['förlorade'] for r in rs)}/{sum(r['h'] for r in rs):.0f}  {100 * sum(r['utan_order_h'] for r in rs) / sum(r['h'] for r in rs):.0f} %  "
              f"{sum(r['frågan'] > 0 for r in rs)} av {len(rs)}  {waited([x for r in rs for x in r['väntan']])}")
    for how in ("höll", "avbröts"):
        ds = sorted(d for r in rows for d, x in r["nya_poster"] if x == how)
        if ds:
            print(f"nästa post, för den vars förra del {how if how == 'avbröts' else 'hölls'}: {len(ds)}, närmast {ds[0]} sjömil från båten, median {ds[len(ds) // 2]}, "
                  f"{sum(d <= POST_NEAR_NM for d in ds)} inom {POST_NEAR_NM}")
    if o.get("rader") == "1":
        for r in rows:
            print("  ", r)


if __name__ == "__main__":
    main()
