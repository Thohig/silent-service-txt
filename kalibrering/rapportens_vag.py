"""En sann, god rapport om ett riktigt fartyg efter en timme (RA1, `sim/svaret.py`): hur går det för båten som skickas?

    uv run python kalibrering/rapportens_vag.py [karibien|norska] [fred,krig] [1,2,3]

Kaptenen är passiv, tre medbåtar är inne. Närmaste jagare, transport eller tankfartyg inom 25 nm rapporteras med sitt sanna läge var tionde
minut tills en medbåt skickas. Skriver utfallet, hur nära båten kom det sanna målet och när den själv rapporterade, och före det vad de
andra rapporterna ledde till: målet blev kaptenens eget, eller beskedet att ingen båt kan gå dit."""
from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]

import medbatar  # noqa: E402
from varld import Captain, epoch_game  # noqa: E402

from sim.dispatch import ReportedContact, SentReport  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.reports import Quality  # noqa: E402

KINDS = {"destroyer": "jagare, amerikansk", "transport": "transportfartyg, amerikansk", "tanker": "tankfartyg, amerikanskt"}
NEAR_NM, FIRST_S, HOURS = 25.0, 3600, 7.5


def _dist(a, b) -> float:
    return math.dist((a.state.x, a.state.y), (b.state.x, b.state.y))


def _send(g, v) -> None:
    m, s = g.world.mission, g.boat.state
    n = sum(t["boat"] == g.boat.id for t in m.setdefault("report_truth", [])) + 1
    c = ReportedContact("S-3", KINDS[v.kind], v.state.x, v.state.y, v.state.course, v.state.speed, Quality.GOD, g.now)
    m.setdefault("reports", []).append(SentReport(g.now, "full", (s.x, s.y, 0.3), (c,), None, (), number=n))
    m["report_truth"].append({"boat": g.boat.id, "t": g.now, "pos": (s.x, s.y, 0.3), "contacts": [], "own_err_nm": 0.0})
    g.scenario.theatre._reads_reports(g.world)


def play(area: str, phase: str, seed: int) -> str:
    g = epoch_game(area, seed, phase=phase)
    cap, rigg, th, w = Captain("passiv"), medbatar.Rigg(g, 3, seed), g.scenario.theatre, g.world
    cap.begin(g)
    g.bus.subscribe(ReportDelivered, lambda e: cap.feed(g, e))
    f, target, start, best, sent_of = None, None, 0, 99.0, {}
    while not g.over and g.now < HOURS * 3600:
        g.tick()
        cap.step(g)
        rigg.step()
        if f is None and g.now >= FIRST_S and g.now % 600 == 0:
            near = [v for v in w.contacts if v.kind in KINDS and not v.sunk and _dist(v, g.boat) < NEAR_NM]
            for v in sorted(near, key=lambda v: _dist(v, g.boat)):
                _send(g, v)
                sent_of[w.mission["reports"][-1].number] = v
                if (f := next((f for f in th.followups if f.receiver not in ("", f.boat)), None)) is not None:
                    target, start = v, g.now
                    break
        if f is not None:
            other = next((b for b in w.boats if b.id == f.receiver), None)
            if other is not None:
                best = min(best, _dist(other, target))
            if f.state == "slut":
                break
    noted = w.mission.get("foljder", {}).get(g.boat.id, {})
    rest = Counter(f"{noted[str(n)]} ({v.kind})" for n, v in sent_of.items() if str(n) in noted and noted[str(n)] != "skickad")
    extra = f"; {len(sent_of)} rapporter, andra följder: {', '.join(f'{n} {k}' for k, n in rest.items()) or 'inga'}"
    if f is None:
        return f"{area} {phase} {seed}: ingen medbåt skickad{extra}"
    sent = [t["t"] // 60 for t in w.mission.get("report_truth", []) if t["boat"] == f.receiver and t["t"] >= start]
    return (f"{area} {phase} {seed}: {target.kind} i {f.seen.speed:.0f} kn, {f.result or f.state} efter {(g.now - start) // 60} min, "
            f"närmast {best:.1f} nm, rapporter vid {sent}{extra}")


def main(argv: list[str]) -> None:
    area, phases, seeds = (argv + ["karibien", "fred", "1,2,3"][len(argv):])[:3]
    for phase in phases.split(","):
        for seed in seeds.split(","):
            print(play(area, phase, int(seed)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
