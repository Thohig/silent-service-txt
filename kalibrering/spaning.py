"""Spaningen i världen med ja-boten: hur ofta blir styrkan rapporterad, och vad kostar det?

Räknar per hav och läge: stabens spaningsuppdrag (rapporterade av alla avgjorda), råd upp till masterna som följs av ett råd ned
inom tio minuter (och hur många av dem utan att något ärende blev gjort: fix, svep, foto, sändning), råd per timme, tid under jakt,
förlorade båtar, och minuter båten legat i fart 0 inom två minuter efter att ha lättat från botten.

Användning (från repots rot):
    uv run python kalibrering/spaning.py [hav:läge,…] [frön] [timmar]

Standard karibien:fred,karibien:krig,norska:krig, frön 800-839, 4 h. Högst 5 processer. Siffrorna i `kalibrering/README.md`
(Spaningen).
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import collections
import sys
from concurrent.futures import ProcessPoolExecutor

from sim.events import ReportDelivered
from sim.orders import split_orders

from varld import epoch_game

DONE = ("nav.fix.done", "nav.starfix.done", "radio.sent", "radio.message", "off.photo.done")     # ärendet uppe blev gjort
UP_M, DOWN_M, WITHIN_S = 30, 40, 600


def _depth(g, order: str) -> float | None:
    for part in split_orders(order):
        o = g.registry.parse(part)
        if type(o).__name__ == "SetDepth":
            return float(o.depth)
    return 17.0 if "periskopdjup" in order else None


def run(args) -> tuple[str, collections.Counter]:
    key, seed, hours = args
    area, phase = key.split(":")
    g = epoch_game(area, seed, boats=2, phase=phase)
    n: collections.Counter = collections.Counter()
    due: list[tuple[int, str, float]] = []
    t0, up, errand, lifted, lay, still = g.now, None, False, None, False, 0

    def on(e):
        nonlocal errand
        r = e.report
        errand = errand or r.type in DONE or r.type.startswith("off.periscope")
        if r.kind == "suggest" and r.data.get("order"):
            n["råd"] += 1
            due.append((g.now + 20, r.data["order"], g.boat.state.ordered_depth))
    g.bus.subscribe(ReportDelivered, on)
    while not g.over and g.now - t0 < hours * 3600:
        g.tick()
        s, sys_ = g.boat.state, g.boat.sys
        n["jakt"] += bool(g.knowledge.hunted(g.now))
        if lay and not sys_.on_bottom:
            lifted, still = g.now, 0
        lay = sys_.on_bottom
        if not lay and not sys_.settle and s.ordered_speed == 0 and s.speed < 0.5 and not g.boat.surfaced:
            still += 1
            if still == 180 and lifted is not None and g.now - lifted <= 300:
                n["stilla"] += 180
            elif still > 180 and lifted is not None and g.now - still - lifted <= 120:
                n["stilla"] += 1
        else:
            still = 0
        while due and g.now >= due[0][0]:
            _, order, was = due.pop(0)
            active = g.active_suggestion()
            if not active or active[0] != order:
                continue
            to = _depth(g, order)
            if to is not None:
                if up is not None and g.now - up < WITHIN_S and to > DOWN_M:
                    n["ned"] += 1
                    n["utan ärende"] += not errand
                n["upp"] += to <= UP_M < was
                up, errand = (g.now, False) if to <= UP_M else (None, False)
            g.command("ja")
    n["s"], n["spel"] = g.now - t0, 1
    n["förlorade"] = (g.world.boat_outcome(g.boat.id) or {}).get("outcome") == "lost"
    for done in g.scenario.theatre.assignment(g.boat).done:
        if done["kind"] == "spaning":
            n["avgjorda"] += 1
            n["rapporterade"] += done["result"] == "rapporterad"
    return key, n


def main() -> None:
    a = sys.argv[1:]
    keys = (a[0] if a else "karibien:fred,karibien:krig,norska:krig").split(",")
    lo, _, hi = (a[1] if len(a) > 1 else "800-839").partition("-")
    hours = float(a[2]) if len(a) > 2 else 4.0
    total: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    with ProcessPoolExecutor(5) as ex:
        for key, n in ex.map(run, [(k, s, hours) for k in keys for s in range(int(lo), int(hi or lo) + 1)]):
            total[key] += n
            total["alla"] += n
    for key, n in total.items():
        h = n["s"] / 3600
        print(f"{key:15s} {n['spel']:3d} spel {h:4.0f} h  spaning {n['rapporterade']} av {n['avgjorda']}  upp {n['upp']}, ned inom 10 min "
              f"{n['ned']} (utan ärende {n['utan ärende']})  råd/h {n['råd'] / h:.1f}  jakt {100 * n['jakt'] / n['s']:.0f} %  "
              f"förlorade {n['förlorade']}  stilla efter botten {n['stilla'] / 60:.0f} min")


if __name__ == "__main__":
    main()
