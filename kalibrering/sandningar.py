"""Sändningarna och jagarna (RA5): vad kostar det att sända sällan, ofta, och ofta från samma plats, före och efter?

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/sandningar.py [hav=karibien,clyde,nord3,norska] [skede=kris,krig]
        [kapten=sällan,ofta,platsen] [fiende=före,efter] [frön=1-24] [timmar=8] [visa=1] [--ut fil.json]
    uv run python kalibrering/sandningar.py ihop fil.json … [frön=…] [--ut fil.json]
    uv run python kalibrering/matning_ci.py sändningar [samma argument]     # i Actions, ett frö per jobb

Havet som på servern med en kapten (`varld.epoch_game`), en ja-bot. `sällan`: bara det besättningen föreslår (den vanliga kaptenen).
`ofta`: en kort rapport var 45:e minut, och ja till rådet att lämna platsen. `platsen`: lika många, men hela rapporten tre
gånger med tio minuter emellan och sedan ett längre uppehåll, och han ligger kvar
och säger nej till allt som flyttar båten tills fienden har henne. Ingen sänder medan fienden har båten; radiomannens fråga får ja.
`fiende=före`: pejlplatsen räknas aldrig (`WorldTheatre._spot`), som före RA5; samma frön, så spelen är lika fram till den första.

Kolumnerna: förlorade, sändningar och pejlade per spel, tydliga platser (`war_spots`), jaktgrupper (under isen ubåtens sökningar),
`kom`: gånger en jagare (under isen en amerikansk ubåt) som inte varit inom `NEAR_NM` på en kvart kommer dit, minuterna de är där, `jag`: jagarminuterna (två jagare i en minut är två), `ute`: minuterna en grupp (under isen en ubåt) söker,
andelen av tiden de har båten, jakter med anfall, och radions varningar (frågor och ord i råden) och förklaringar."""
import os

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import json  # noqa: E402
import sys  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import HUNT_SAMPLE_S, Captain, Hunts, epoch_game, hunt_sample, parse_seeds  # noqa: E402

from sim import campaign  # noqa: E402
from sim.arctic import SubmarineAI  # noqa: E402
from sim.enemy import DestroyerAI  # noqa: E402
from sim.events import ReportDelivered  # noqa: E402
from sim.geo import distance  # noqa: E402

SEAS, PHASES = ("karibien", "clyde", "nord3", "norska"), ("fred", "kris", "krig")
CAPTAINS, ENEMIES = ("sällan", "ofta", "platsen"), ("före", "efter")
FIRST_S, EVERY_S = 30 * 60, 45 * 60
BURST, BURST_S = 3, 10 * 60
NEAR_NM, GONE_S = 5.0, 15 * 60
SPOT = campaign.WorldTheatre._spot


class Sender(Captain):
    """Ja-boten som också sänder på egen hand (se modulens text)."""

    def __init__(self, how: str):
        super().__init__("ja")
        self.how, self.next_t, self.sent = how, FIRST_S, 0

    def step(self, g) -> None:
        t = g.now - self.start
        if g.active_question() is not None:
            g.command("ja")                         # sänd ändå
            return
        sug = g.active_suggestion()
        if self.how == "platsen" and self.sent and self.due and g.now >= self.due[0] and sug and \
                sug[0].startswith(("djup", "fart", "kurs", "turbin")) and not g.knowledge.hunted(g.now):
            self.due.pop(0)
            g.command("nej")                        # ligger kvar
            return
        super().step(g)
        if self.how == "sällan" or t < self.next_t or t % 30:
            return
        if g.knowledge.hunted(g.now):
            return
        if g.boat.state.depth > 17.5:
            if t % 300 == 0:
                g.command("fart 4, periskopdjup")
            return
        g.command("sänd rapport" if self.how == "platsen" else "sänd kort rapport")
        if g.boat.sys.transmit_until <= g.now and g.active_question() is None:
            self.next_t = t + 300                   # nekad (is ovanför): försök igen
            return
        self.sent, self.next_t = self.sent + 1, t + EVERY_S
        if self.how == "platsen":
            g.command("fart 2")
            self.next_t = t + (BURST_S if self.sent % BURST else BURST * EVERY_S - (BURST - 1) * BURST_S)


class Near:
    """Hur ofta och länge jagarna är nära (sanning, varje minut)."""

    def __init__(self) -> None:
        self.last: dict[str, int] = {}
        self.came = self.minutes = self.has = self.out = self.ships = self.n = 0

    def sample(self, g) -> None:
        o, now = g.boat.state, g.now
        kinds = (DestroyerAI, SubmarineAI) if g.scenario.theatre.under_ice else (DestroyerAI,)
        near = [ai.vessel.id for ai in g.world.ais if isinstance(ai, kinds) and not ai.vessel.sunk and ai.vessel.side == "enemy"
                and distance(o.x, o.y, ai.vessel.state.x, ai.vessel.state.y) <= NEAR_NM]
        # en grupp är en ankomst: någon nära nu, och ingen de senaste 15 minuterna
        if near:
            if now - max(self.last.values(), default=-10 ** 9) > GONE_S:
                self.came += 1
            self.minutes += 1
            self.ships += len(near)
            self.last = {v: now for v in near}
        self.n += 1
        th = g.scenario.theatre
        self.out += bool(th.sub_searches) or any(not h.leaving for h in th.hunters)
        self.has += g.knowledge.hunted(now)


def run(job) -> dict:
    sea, phase, captain, enemy, seed, hours, show = job
    campaign.WorldTheatre._spot = SPOT if enemy == "efter" else lambda self, world, boat_id, f: (f.x, f.y, f.sigma, 0)
    g = epoch_game(sea, seed, boats=2, phase=phase)
    cap, near, hunts, said = Sender(captain), Near(), Hunts(), {"warn": 0, "came": 0}
    cap.begin(g)

    def heard(e) -> None:
        cap.feed(g, e)
        r = e.report
        said["warn"] += r.type == "radio.spot_confirm" or bool(r.data.get("spot"))
        said["came"] += r.type == "radio.spot_came"
        if show and (r.type.startswith("radio.") or r.kind == "suggest"):
            print(seed, g.clock_str(), r.type, "|", r.text[:400])
    g.bus.subscribe(ReportDelivered, heard)
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        if (g.now - cap.start) % 60 == 0:
            near.sample(g)
        if (g.now - cap.start) % HUNT_SAMPLE_S == 0:
            hunts.step(g.now - cap.start, *hunt_sample(g))
    m = g.world.mission
    lost = (g.world.boat_outcome(g.boat.id) or g.world.outcome or {}).get("outcome") == "lost"
    chases = hunts.finish(g.now - cap.start, lost)
    return {"sea": sea, "phase": phase, "captain": captain, "enemy": enemy, "seed": seed, "lost": lost, "min": near.n,
            "sent": m.get("reports_sent", 0), "df": m.get("war_df", 0), "spots": m.get("war_spots", 0),
            "hunts": g.scenario.theatre._hunter_n + m.get("war_sub_search", 0), "came": near.came, "near": near.minutes, "out": near.out, "ships": near.ships,
            "has": near.has, "chases": len(chases), "warned": said["warn"], "told": said["came"]}


def table(rows: list[dict]) -> str:
    out = [f"{'hav':9}{'skede':6}{'kapten':9}{'fiende':7}{'frön':>5}{'förl':>6}{'sänt':>6}{'pejl':>6}{'plats':>6}{'grupp':>6}{'kom':>6}"
           f"{'min':>6}{'jag':>6}{'ute':>6}{'har %':>7}{'anfall':>7}{'varn':>6}{'förkl':>6}"]

    def line(name: tuple, rs: list[dict]) -> str:
        n = len(rs)

        def mean(k: str) -> float:
            return sum(r[k] for r in rs) / n
        return (f"{name[0]:9}{name[1]:6}{name[2]:9}{name[3]:7}{n:5d}{sum(r['lost'] for r in rs):6d}{mean('sent'):6.1f}{mean('df'):6.1f}"
                f"{mean('spots'):6.1f}{mean('hunts'):6.2f}{mean('came'):6.2f}{mean('near'):6.0f}{mean('ships'):6.0f}{mean('out'):6.0f}"
                f"{100 * sum(r['has'] for r in rs) / max(1, sum(r['min'] for r in rs)):7.1f}{mean('chases'):7.2f}{mean('warned'):6.1f}"
                f"{mean('told'):6.2f}")
    keys = [(s, p, c, e) for s in SEAS for p in PHASES for c in CAPTAINS for e in ENEMIES]
    for k in [*keys, *(("alla", "", c, e) for c in CAPTAINS for e in ENEMIES)]:
        rs = [r for r in rows if (k[0] in ("alla", r["sea"])) and k[1] in ("", r["phase"]) and (r["captain"], r["enemy"]) == k[2:]]
        if rs:
            out.append(line(k, rs))
    return "\n".join(out)


def main() -> int:
    a, out = sys.argv[1:], None
    if "--ut" in a:
        i = a.index("--ut")
        out = Path(a[i + 1])
        del a[i:i + 2]
    o = dict(x.split("=", 1) for x in a if "=" in x and not x.endswith(".json"))
    seeds = parse_seeds(o["frö"], single=True) if "frö" in o else parse_seeds(o.get("frön", "1-24"))
    missing: list[int] = []
    if a[:1] == ["ihop"]:
        rows = [r for f in a[1:] if f.endswith(".json") for r in json.loads(Path(f).read_text())]
        missing = sorted(set(seeds) - {r["seed"] for r in rows}) if "frön" in o else []
    else:
        show = o.get("visa") == "1"
        pick = [o[k].split(",") if k in o else list(d) for k, d in
                (("hav", SEAS), ("skede", ("kris", "krig")), ("kapten", CAPTAINS), ("fiende", ENEMIES))]
        jobs = [(s, p, c, e, seed, float(o.get("timmar", 8)), show) for s in pick[0] for p in pick[1] for c in pick[2] for e in pick[3]
                for seed in seeds]
        if show:
            rows = [run(j) for j in jobs]
        else:
            with ProcessPoolExecutor(int(o["jobb"]) if "jobb" in o else None) as ex:
                rows = list(ex.map(run, jobs))
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows))
    print(table(rows))
    if missing:
        print(f"saknas: frö {', '.join(map(str, missing))}", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
