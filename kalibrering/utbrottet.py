"""Kriget som ingen spelare styr (UT7, `sim/utbrottet.py`): hur ofta och när, och vad kaptenerna hör när det bryter ut.

  uv run python kalibrering/utbrottet.py varldar [antal=1000]
      # världar utan spel, genom lobbyns läge (`server/varldslaget.py`): andelen krig, dagen, händelsen, och hur ofta en varning stämmer
  uv run python kalibrering/utbrottet.py spel [hav=karibien] [frö=1] [båtar=3] [fore=6] [efter=5] [varning=krig|falsk]
      # ja-kaptener i ett hav över utbrottet (eller den falska varningen): timmarna före och efter, och för varje båt vad den hör, när och på vilket djup
"""
import random
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

STEP = 600


def worlds(a: dict) -> None:
    from server.omrade import WORLD_AREAS
    from server.varldslaget import WorldState
    from sim.epok import AGREEMENT_W, WAR, local_time
    from sim.utbrottet import WAR_ODDS, plan
    n, days, why, said, right = int(a["antal"]), Counter(), Counter(), Counter(), Counter()
    with tempfile.TemporaryDirectory() as d:
        ws = WorldState(d, WORLD_AREAS)
        ws._saved = lambda: True
        for number in range(1, n + 1):
            ws.__dict__.update(ws._blank())
            ws.number, ws.secret = number, ""
            for w in range(STEP, AGREEMENT_W + STEP, STEP):
                ws.heard("clyde", {"nummer": number, "w": w})
            war = next((s for s in ws.steps if s["lage"] == WAR), None)
            assert (war and war["w"]) == plan(number).war_w
            day = war and local_time("norska", war["w"])[0]
            days[day] += 1
            why[war and war["orsak"]] += 1
            for x, _ in ws.warned:
                said[x] += 1
                right[x] += x == day
    print(f"{n} världar: krig i {1 - days[None] / n:.1%}")
    print("| dagen | krig | önskat | varnad | varningen stämde |\n| --- | --- | --- | --- | --- |")
    for x, odds in WAR_ODDS.items():
        print(f"| den {x} | {days[x] / n:.1%} | {odds:.0%} | {said[x] / n:.1%} | {right[x] / max(1, said[x]):.0%} |")
    print({k or "avtalet": v for k, v in why.most_common()})


def play(a: dict) -> None:
    from skytt import Answer
    from sim.area import AREAS
    from sim.epok import CRISIS, END_W
    from sim.events import Boarded, ReportDelivered
    from sim.game import Game
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    from sim.utbrottet import CAUSES, WARNINGS, plan
    seed, false = int(a["frö"]), a["varning"] == "falsk"
    numbers = (n for n in range(1, 100_000) if ((p := plan(n)).war_w is None and bool(p.warnings) if false else p.war_w is not None))
    number = [next(numbers) for _ in range(seed)][-1]
    fate = plan(number)
    at = fate.war_w or fate.warnings[0][1]
    w = at - int(float(a["fore"]) * 3600)
    state = {"w": w, "lage": CRISIS, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False}
    scs = world_patrol_room(random.Random(seed), AREAS[a["hav"]], boats=int(a["båtar"]), epoch=True, state=state, number=number)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    caps, base = [Answer("ja") for _ in games], scs[0].world.epoch.base_s
    print(f"{a['hav']}, frö {seed}, värld {number}: {fate}")

    def heard(e, g, c):
        c.feed(g, e)
        text = str(e.report.data.get("text", ""))
        ours = any(x.staff in text for x in (*CAUSES.values(), *WARNINGS.values()))
        if e.t and (e.report.type in ("radio.moscow", "radio.moscow.silent", "crisis.war") or e.report.type == "radio.message" and ours):
            print(f"  {(e.t + base - at) / 60:+7.1f} min  {g.boat.id}  {g.boat.state.depth:4.0f} m  {e.report.type:20} {(text or e.report.text)[:150]}")
    for g, c in zip(games, caps):
        g.bus.subscribe(ReportDelivered, lambda e, g=g, c=c: heard(e, g, c))
        g.bus.publish(Boarded(0))
    for _ in range(int((float(a["fore"]) + float(a["efter"])) * 3600)):
        for g, c in zip(games, caps):
            if not g.over:
                g.tick()
                c.step(g)
    print([(g.boat.id, (g.world.boat_outcome(g.boat.id) or {}).get("outcome") or "pågår", g.knowledge.at_war()[0]) for g in games], sea.world.epoch.phase)


def main(argv: list[str]) -> int:
    a = {"antal": "1000", "hav": "karibien", "frö": "1", "båtar": "3", "fore": "6", "efter": "5", "varning": "krig"}
    if not argv or argv[0] not in ("varldar", "spel") or any(x.partition("=")[0] not in a for x in argv[1:]):
        print(__doc__)
        return 2
    a.update(x.split("=", 1) for x in argv[1:])
    (worlds if argv[0] == "varldar" else play)(a)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
