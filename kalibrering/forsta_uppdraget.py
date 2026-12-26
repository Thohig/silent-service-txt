"""Det första uppdraget (FU1–FU2) i världens hav: hur ofta staben kan ge det, hur ofta det klaras, och tiden.

Användning (från repots rot):
    uv run python kalibrering/forsta_uppdraget.py [hav=karibien,clyde,nord3,norska] [skede=fred,kris,krig] [bot=ja,själv,tyst,stum] [frön=8]
        [båtar=2] [visa=1] [jobb=3] [omtag=3]

Botarna är nya kaptener: de säger nej till rundturen och manöverprovet och ja till uppdraget.
- `ja` svarar ja på allt besättningen föreslår, efter 8 s.
- `själv` svarar aldrig på starpom utan ger orderna själv, stelt och utan att räkna: lyssna, ett ben, mot fartyget, upp, titta, sänd.
- `nej` säger ja till uppdraget och nej till allt annat.
- `tyst` säger ja till uppdraget och ger sedan ingen order: genomgången ska ändå ta slut, utan tjat.
- `stum` svarar inte ens på frågan: staben ska ge uppdraget efter en minut (FT3), inte under isen.
Avbryts genomgången säger `ja` och `själv` `första uppdraget` igen efter 6 min, högst `omtag` gånger. "Slutord": starpom har sagt att uppdraget är löst,
också mitt i en jakt (`first.solved`). "Botten": spel där navigatören föreslog botten under genomgången. Tiden är spelminuter från starpoms
första mening till slutet. Botarna visar att uppdraget går att klara, inte att en människa förstår det."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from varld import epoch_game  # noqa: E402

from sim.events import ReportDelivered  # noqa: E402
from sim.geo import norm360  # noqa: E402
from sim.stations.first_mission import ORDER, FirstMissionOfficer  # noqa: E402
from sim.stations.harbor_officer import OFFERS, TOUR, TRIAL, HarborOfficer  # noqa: E402

HOURS = 3.0
ANSWER_S = 8
AGAIN_S = 360
ENDS = ("first.done", "first.lost", "first.another_time", "first.refused")


def own_orders(g, xo, said: set) -> None:
    """Kaptenen som ger orderna själv, ur det besättningen säger: en order per steg."""
    if xo.step is None or g.now - xo.step_t < 20:
        return
    name, k, s = xo.steps[xo.step], g.knowledge, g.boat.state
    tr = k.tracks.get(xo._find() or "")
    b = round(tr.last_bearing) if tr is not None and tr.last_bearing is not None else None
    key, order = name, None
    if name == "lyssna":
        order = "fart 3, djup 45"
    elif name == "ben" and b is not None:
        order = f"kurs {round(norm360(b - 60 if (s.course - b) % 360 < 180 else b + 60)) % 360:03d}"
    elif name == "närma" and b is not None:
        key, order = f"närma{(g.now - xo.step_t) // 240}", f"kurs {b:03d}, fart 5"
    elif name in ("bild", "rapport"):
        if s.ordered_depth > 18:
            key, order = name + "upp", "fart 4, periskopdjup"
        elif s.depth < 18 and tr is not None:
            sent = name == "rapport" and xo.photo is not None
            key = f"{name}{(g.now - xo.step_t) // 60}"
            order = "sänd rapport" if sent or name == "rapport" else "foto" if xo._seen() is not None and "titt" in said else f"periskop {tr.designation}"
            said.add("titt")
    if order is not None and key not in said:
        said.add(key)
        g.command(order)


def run(job):
    area, phase, bot, seed, boats, show, *rest = job
    again = rest[0] if rest else 3
    bottom = False
    g = epoch_game(area, seed, boats=boats, phase=phase)
    xo, a = g.station(FirstMissionOfficer), g.scenario.theatre.assignment(g.boat)
    heard, last, tries, said, steps, solved = [], None, 0, set(), 0, False

    def on(e):
        heard.append((g.now, e.report.type, e.report.data))
        nonlocal bottom
        bottom = bottom or e.report.type == "nav.suggest.settle" and xo.active and not g.knowledge.hunted(g.now)
        if show:
            print(seed, g.clock_str(), e.report.type, "|", e.report.text[:400])

    g.bus.subscribe(ReportDelivered, on)
    g.station(HarborOfficer).welcome(list(OFFERS))
    ends = []
    while g.now < HOURS * 3600 and not g.over:
        g.tick()
        ends = [(t, x) for t, x, _ in heard if x in ENDS]
        steps = max(steps, 0 if xo.step is None else xo.step + 1)
        if ends and ends[-1][1] == "first.done" or bot in ("tyst", "stum", "nej") and ends:
            break
        solved = any(d["result"] == "rapporterad" and d["kind"] in ("första", "råken") for d in a.done)
        if solved and ends:
            break
        if ends and tries < again and len(ends) == tries + 1 and g.now - ends[-1][0] >= AGAIN_S:
            tries, said = tries + 1, set()
            g.command(ORDER)
        elif len(ends) > tries and tries >= again:
            break
        sug = g.active_suggestion()
        if bot != "stum" and sug is not None and g.now - sug[2] >= ANSWER_S and (sug[0], sug[2]) != last:
            last = (sug[0], sug[2])
            if sug[0] in (TOUR, TRIAL) or bot == "nej" and sug[0] != ORDER:
                g.command("nej")
            elif sug[0] == ORDER or bot == "ja" or bot == "själv" and (xo.step is None or xo.ice):
                g.command("ja")
        if bot == "själv" and not xo.ice:
            own_orders(g, xo, said)
    start = next((t for t, x, _ in heard if x == "first.start"), None)
    end = ends[-1] if ends else (g.now, "förlorad" if g.over else "pågår")
    done = next((d for _, x, d in heard if x == "first.done"), {})
    first = next((x for _, x in ends), end[1])
    return dict(area=area, phase=phase, bot=bot, seed=seed, given=start is not None, first=first, end=end[1], solved=solved, tries=tries,
                minutes=None if start is None else round((end[0] - start) / 60), good=done.get("good"), better=done.get("better"),
                steps=steps, told=any(x in ("first.done", "first.solved") for _, x, _ in heard), bottom=bottom, rows=sum(x == "first.step" for _, x, _ in heard))


def main():
    o = dict(x.split("=", 1) for x in sys.argv[1:])
    areas, phases = o.get("hav", "karibien,clyde,nord3,norska").split(","), o.get("skede", "fred,kris,krig").split(",")
    bots = o.get("bot", "ja,själv,tyst").split(",")
    jobs = [(a, p, b, s, int(o.get("båtar", 2)), o.get("visa") == "1", int(o.get("omtag", 3)))
            for b in bots for a in areas for p in phases for s in range(1, int(o.get("frön", 8)) + 1)]
    with ProcessPoolExecutor(int(o.get("jobb", 3))) as ex:
        rows = list(ex.map(run, jobs))
    print("bot    hav       skede  gavs  klart (första försöket)  löst  slutord  botten  minuter  slut")
    for b in bots:
        for a in areas:
            for p in phases:
                r = [x for x in rows if (x["bot"], x["area"], x["phase"]) == (b, a, p)]
                mins = sorted(x["minutes"] for x in r if x["end"] == "first.done")
                n = len(r)
                print(f"{b:6} {a:9} {p:5} {sum(x['given'] for x in r)}/{n}  {len(mins)}/{n} ({sum(x['first'] == 'first.done' for x in r)})  "
                      f"{sum(x['solved'] for x in r)}/{n}  {sum(x['told'] for x in r)}/{n}  {sum(x['bottom'] for x in r)}  {f'{mins[0]}–{median(mins):.0f}–{mins[-1]}' if mins else '–'}  "
                      + ", ".join(f"{k} {v}" for k, v in Counter(x["end"].removeprefix("first.") for x in r).items())
                      + (f"; rader {median(x['rows'] for x in r):.0f}" if b in ("tyst", "stum") else "")
                      + "; " + ", ".join(f"{k} {v}" for k, v in Counter(x["better"] for x in r if x["better"]).items()))


if __name__ == "__main__":
    main()
