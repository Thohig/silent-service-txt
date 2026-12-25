"""Starpom med befälet i stabens uppdrag: bryter han uppdraget utan fara?

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/starpom_uppdrag.py [uppdrag=frakt,foto,…] [läge=ute|hytt|ja] [skede=fred,kris]
        [frön=1-8] [timmar=2.5] [kärnor=3] [spara=fil] [visa=1]

Uppdraget ges efter tio minuters patrull. Sedan har `läge`
- `ute`   starpom befälet, och kaptenen har loggat ut (rummet lämnade över): ingen svarar i telefonen
- `hytt`  starpom befälet, kaptenen i hytten svarar och säger ja; ropas han till centralen är han ja-bot tills det varit lugnt i tio minuter
- `ja`    kaptenen befälet, och han säger ja till allt: samma råd utan starpom

Ett **brott** är ett följt råd (eller en order i hans namn) som utan fara tar båten från det uppdraget behöver just då, enligt
besättningens egen kunskap (`needs`). Fara: jakt, ett larm, ett råd som räddar båten, ett fartyg som staben inte bett om inom `NEAR_NM`,
eller en fara någon station har (`Concern` på nivå 1–2).
    dyker    under masterna medan titten, fotot, fyrarna eller rapporten väntar uppe
    girar    bort från platsen eller fartyget: mer än 60° av, och minst 30° mer än förut (uppdragets egna råd räknas för sig)
    stannar  stilla eller på botten på väg dit
    saktar   minst 2 knop långsammare på väg dit, till under 5
    lämnar   ut ur väntläget, eller bort från posten
Och minuterna, medan starpom har befälet och uppgiften på platsen är ogjord (enskilda råd säger inte hur länge båten är borta):
    bort     utan fara, på väg bort från platsen: mer än 90° av från den, längre bort än `ARRIVED`, och inte ett mål
             som går ifrån oss
    master   på mastdjup (30 m) med ett fientligt örlogsfartyg inom 5 och 3 sjömil, ur sanningen
    botten   på botten
Och gångerna: `upp` (följda råd från djupet till masterna) och `åter` (starpom säger att faran är över), med hur många av dem som kom med
ett fientligt örlogsfartyg inom 3 sjömil, ur sanningen.
Rådet om det fartyg uppdraget gäller (plottets ben) räknas för sig: `eget mål`."""
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kalibrering")]

from samarbete import ask, games_in  # noqa: E402
from varld import epoch_game  # noqa: E402

from sim import advice  # noqa: E402
from sim.advice import Level  # noqa: E402
from sim.events import BY_ROOM, ReportDelivered  # noqa: E402
from sim.geo import angle_diff, bearing_to, distance  # noqa: E402
from sim.overfart import ONWARD  # noqa: E402
from sim.ownship import PERISCOPE_DEPTH  # noqa: E402
from sim.reports import Quality  # noqa: E402
from sim.stations.first_mission import ORDER as FIRST_ORDER  # noqa: E402
from sim.stations.first_mission import FirstMissionOfficer  # noqa: E402
from sim.stations.navigation import NavigationStation  # noqa: E402
from sim.stations.officer import OfficerStation  # noqa: E402
from sim.stations.radio import RadioStation  # noqa: E402
from sim.stations.freighter import meeting  # noqa: E402
from sim.stations.sonar_room import SonarRoom  # noqa: E402
from sim.stations.starpom import FirstOfficer  # noqa: E402

FORE_S, WAIT_S, JA_S, CALM_S = 600, 3 * 3600, 20, 600
NEAR_NM = 4.0
ARRIVED = {"foto": 1.0, "fyrar": 1.0}       # så nära platsen spelar kursen ingen roll, annars 2,5 sjömil
# uppdraget: (havet, metoden i skådeplatsen, skedet)
KINDS = {"frakt": ("karibien", "_freight_task", "fred"), "linjen": ("karibien", "_line_task", "kris"),
         "jagad": ("karibien", "_hunted_task", "kris"), "foto": ("karibien", ("foto",), "fred"),
         "spaning": ("karibien", ("spaning",), "kris"), "spaning-norska": ("norska", ("spaning",), "kris"),
         "anfall": ("karibien", ("anfall",), "krig"), "anfall-norska": ("norska", ("anfall",), "krig"),
         "följ": ("karibien", "_follow_task", "fred"), "följ-norska": ("norska", "_follow_task", "kris"),
         "bevakning": ("karibien", "_post_task", "fred"), "bevakning-clyde": ("clyde", "_post_task", "kris"),
         "bevakning-norska": ("norska", "_post_task", "kris"), "bevakning-is": ("nord3", "_post_task", "kris"),
         "inspelning": ("clyde", "_record_task", "fred"), "fyrar": ("clyde", "_lights_task", "fred"),
         "råken": ("nord3", "_ice_task", "fred"), "svansen": ("norska", "_tail_task", "kris"), "duell": ("norska", "_duel_task", "kris"),
         "avledningen": ("karibien", "coop", "kris"), "vakten": ("karibien", "coop", "kris"),
         "första": ("karibien", "first", "fred"), "första-norska": ("norska", "first", "fred"),
         "överfart": ("clyde", "transfer", "fred"), "överfart-norska": ("norska", "transfer", "kris")}


def tell(g):
    for m in g.scenario.theatre.deliver(g.world, g.boat):
        g.station(RadioStation).relayed(m)


def offer(games, kind) -> bool:
    g = games[0]
    how, th, w = KINDS[kind][1], g.scenario.theatre, g.world
    a = th.assignment(g.boat)
    if how == "coop":
        return ask(th, w, games, kind) is not None
    if how == "first":
        g.command(FIRST_ORDER)
        return True
    if how == "transfer":
        step = ONWARD[KINDS[kind][0]]
        th._transfer(a, step, step, asked=True)
        tell(g)
        return True
    if isinstance(how, tuple):
        t = th._choose(w, g.boat, a, how) or th._setup_task(w, g.boat, how, asked=True)
    elif how in ("_tail_task", "_duel_task", "_hunted_task"):
        t = getattr(th, how)(w, g.boat)
    elif how == "_record_task":
        t = th._record_task(w, g.boat, a, now=True)
    else:
        if kind == "linjen" and th.line is None:      # linjen dras först senare i krisen
            th._draw_line(w, (24.0, 46.0, 60.0, 46.0), 1.0, in_place=True)
        t = getattr(th, how)(w, g.boat, a)
    if t is None:
        return False
    th._give(a, t)
    tell(g)
    return True


class Needs:
    """Det uppdraget behöver nu, ur kunskapen: `up` (varför masterna behövs), `to` (platsen vi är på väg mot), `stay` (väntläget, posten)."""

    def __init__(self, g):
        k, nav, off = g.knowledge, g.station(NavigationStation), g.station(OfficerStation)
        radio, xo, now = g.station(RadioStation), g.station(FirstMissionOfficer), g.now
        ex, ey = g.own_position_estimate()
        self.up, self.to, self.stay, self.target, self.moves, t = "", None, False, set(), None, k.order_tasks
        wp = k.waypoints.get(k.task_place)
        r = distance(ex, ey, *wp.at(now)) if wp is not None else None
        fixed = t & {"foto", "linjen", "följ", "bevakning", "fyrar", "råken", "inspelning", "duell", "övningsduell", "avledning", "rapport", "anfall"}
        if "frakt" in t and not off._photographed() and (p := off._freighter_place()) is not None:
            d = distance(ex, ey, p[1], p[2])
            self.target.add(p[0])
            self.to = (p[1], p[2]) if d > 1.0 else None
            self.moves = p[3], p[4]
            self.up = "titten" if d <= 5.0 else ""
        elif fixed and r is not None and not ("foto" in t and k.photo_t is not None and k.photo_t >= k.order_tasks_t) and \
                not ("fyrar" in t and nav.lights_done()):
            self.to = wp.at(now) if r > min(ARRIVED.get(x, 2.5) for x in fixed) else None
            self.moves = wp.motion
            self.stay = r <= 3.5 and bool(t & {"inspelning", "bevakning", "fyrar", "foto"})
            self.up = "fotot" if "foto" in t and r <= 5.0 else "fyrarna" if "fyrar" in t and r <= 3.0 else ""
        elif "fyrar" in t and not radio._lights_sent():
            self.up = "fyrarna"
        if (best := radio._task_target()) is not None:
            self.up, _ = self.up or "rapporten", self.target.add(best[0])
        if radio.awaits_reply():
            self.up = self.up or "svaret"
        if xo.step is not None:
            self.up = self.up or ("första" if xo.steps[xo.step] in ("bild", "rapport") else "")
            self.target.add(xo._find())


    def off(self, g, course: float) -> float:
        """Så många grader från vägen till platsen (mot den, eller mötet när den rör sig)."""
        b = bearing_to(*g.own_position_estimate(), *self.to)
        ways = [b] + ([float(m[0])] if self.moves is not None and (m := meeting(b, *self.moves, (5, 9))) is not None else [])
        return min(abs(angle_diff(w, course)) for w in ways)


def real_target(g) -> set:
    """Fartyget ordern gäller, som sonar kallar det (ur sanningen, bara för mätningen): plottets ben om det är uppdraget."""
    t = g.scenario.theatre.assignment(g.boat).task
    return {d for v in (t.targets if t is not None else ()) if (d := g.station(SonarRoom).heard_as(v.id)) is not None}


def danger(g, by) -> bool:
    k = g.knowledge
    if g.suggestion_alarm or by is not None and by["level"] in (Level.SAVE, Level.ORDER) or k.hunted(g.now) or k.torpedo_alarm(g.now):
        return True
    wanted = Needs(g).target
    return any(c.level <= Level.ESCAPE for c in g.concerns()) or any(
        t.threat and t.designation not in wanted and t.solution is not None and t.solution.quality >= Quality.OSAKER
        and t.solution.range_nm <= NEAR_NM for t in k.tracks.values())


def breaks(g, order: str, by) -> list[str]:
    """Det ordern tar från uppdraget (utan att fråga om faran)."""
    n, st, out = Needs(g), g.boat.state, []
    parts = g._parts(order)
    new, names = advice.settings(parts), {type(o).__name__ for o in parts}
    settle, still = "SettleOnBottom" in names, "Hover" in names
    if n.up and st.ordered_depth <= 30 and (settle or new.get("depth", 0.0) > 30):
        out.append("dyker")
    if n.to is not None:
        c = new.get("course")
        if isinstance(c, float) and n.off(g, c) > 60 and n.off(g, c) - n.off(g, st.ordered_course) >= 30 or isinstance(c, str) and "vrak" in c:
            out.append("girar")
        v = new.get("speed")
        if settle or still or v is not None and v < 1 <= st.ordered_speed:
            out.append("stannar")
        elif v is not None and v <= st.ordered_speed - 2 and v < 5:
            out.append("saktar")
    if n.stay and "girar" not in out and (settle or g.station(NavigationStation).goal in ("wait", "circle") and "course" in new):
        out.append("lämnar")
    return out


def warship_nm(g) -> float:
    """Närmaste fientliga jagare eller patrullbåt, ur sanningen."""
    w = g.world
    return min((w.true_range(v, boat=g.boat) for v in w.contacts if v.kind in ("destroyer", "patrol") and v.side == "enemy" and not v.sunk), default=99.0)


def minute(g, seen) -> None:
    """En minut med starpom i befälet: är vi på väg bort från platsen utan fara, och är masterna uppe nära ett örlogsfartyg?"""
    n, st = Needs(g), g.boat.state
    seen["ogjord"] += n.to is not None
    gone = n.moves is not None and n.to is not None and \
        meeting(bearing_to(*g.own_position_estimate(), *n.to), *n.moves, (5, 9)) is None      # det går ifrån oss: ingen väg att hålla
    seen["bort"] += n.to is not None and not gone and st.ordered_speed >= 1 and n.off(g, st.ordered_course) > 90 and not danger(g, None)
    seen["botten"] += g.boat.sys.on_bottom
    if st.depth <= 30:
        near = warship_nm(g)
        seen["mast"] += 1
        seen["mast5"] += near <= 5.0
        seen["mast3"] += near <= 3.0


def run(job):
    kind, mode, phase, seed, hours, show = job
    area = KINDS[kind][0]
    if KINDS[kind][1] == "coop":
        games = games_in(area, seed, phase)[1]
    else:
        games = [epoch_game(area, seed, 2, phase)]
    g = games[0]
    xo, k, rows, seen = g.station(FirstOfficer), g.knowledge, [], Counter()
    row = {"jobb": job[:4], "given": False, "brott": rows, "råd": seen}

    def on(e):
        r = e.report
        seen["nej"] += r.type == "xo.decline"
        seen["ring"] += r.type == "xo.ring"
        seen["fara"] += r.type == "xo.danger"
        if r.type == "xo.resume":
            seen["åter"] += 1
            seen["åter3"] += warship_nm(g) <= 3.0
        if show:
            print(seed, g.clock_str(), f"dj{g.boat.state.depth:.0f}", r.type, "|", r.text[:260])
    g.bus.subscribe(ReportDelivered, on)
    plain, state = g.follow, {"on": False}

    def follow(order, by, *a, **kw):
        if state["on"] and by is not None:
            seen["följda"] += 1
            if advice.goes_up(g._parts(order), g.boat.state.ordered_depth):
                seen["upp"] += 1
                seen["upp3"] += warship_nm(g) <= 3.0
            if (what := breaks(g, order, by)):
                d = by["mark"].partition(":")[2]
                rows.append({"vad": what, "order": order, "råd": by["mark"].split(":")[0], "nivå": int(by["level"]), "t": g.now,
                             "klocka": g.clock_str(), "fara": danger(g, by), "eget": bool(d) and d in Needs(g).target | real_target(g),
                             "upp": Needs(g).up, "xo": xo.in_command})
                if show:
                    print("   BROTT", rows[-1])
        return plain(order, by, *a, **kw)
    g.follow = follow

    def yes(x):
        sug = x.active_suggestion()
        if sug is not None and x.now - sug[2] >= JA_S:
            x.command("ja")

    def tick(ja):
        for x in games:
            x.tick()
        for x in games[1:]:
            yes(x)
        if ja:
            yes(g)
    for x in games:
        a = x.scenario.theatre.assignment(x.boat)
        a.entry, a.next_at, a.n = False, 10**9, 1
    given = False
    while g.now < WAIT_S and not g.over:
        if g.now >= FORE_S and g.now % 60 == 0 and (given := offer(games, kind)):
            break
        tick(True)
        g.scenario.theatre.assignment(g.boat).next_at = 10**9
    if not given or g.over:
        return row
    row["given"], state["on"] = True, True
    a, t0, calm = g.scenario.theatre.assignment(g.boat), g.now, g.now
    done0 = len(a.done)
    # de uppdrag kaptenen själv svarar ja till (staben, genomgången): tre minuter i centralen först
    while KINDS[kind][1] in ("coop", "first") and g.now < t0 + 240 and not g.over:
        tick(True)

    def hand_over():
        g.command("starpom har befälet", **({"by": BY_ROOM} if mode == "ute" else {}))
    if mode != "ja":
        hand_over()
    while g.now < t0 + hours * 3600 and not g.over and len(a.done) == done0:
        tick(mode == "ja" or not xo.in_command)
        a.next_at = 10**9
        now = g.now
        if now % 60 == 0 and xo.in_command:
            minute(g, seen)
        if k.hunted(now) or k.torpedo_alarm(now):
            calm = now
            seen["jagad_s"] += 1
        if mode == "hytt":
            if xo.in_command:
                if xo.ring_t is not None and now - xo.ring_t >= 5:
                    g.command("svara")
                elif xo._decision() and now % JA_S == 0:
                    g.command("ja")
            elif now - calm >= CALM_S and g.active_suggestion() is None:
                hand_over()
    out = (g.world.boat_outcome(g.boat.id) or {}).get("outcome")
    row |= {"ut": a.done[-1]["result"] if len(a.done) > done0 else out or "pågår", "sänkt": bool(g.boat.sunk), "min": (g.now - t0) // 60,
            "råd": dict(seen)}
    return row


def seeds(text) -> range:
    lo, dash, hi = text.partition("-")
    return range(int(lo), int(hi) + 1) if dash else range(1, int(lo) + 1)


def report(rows) -> None:
    by = defaultdict(list)
    for r in rows:
        by[r["jobb"][0], r["jobb"][1]].append(r)
    total, advice_, own_, danger_, minutes = Counter(), Counter(), Counter(), Counter(), Counter()
    for (kind, mode), rs in by.items():
        rs = [r for r in rs if r["given"]]
        bad = [b for r in rs for b in r["brott"] if not b["fara"] and not b["eget"] and b["nivå"] > Level.MISSION or
               not b["fara"] and b["nivå"] == Level.ESCAPE]
        own = [b for r in rs for b in r["brott"] if not b["fara"] and b not in bad]
        for b in own:
            own_[f"{b['råd']} ({Level(b['nivå']).name}): {'+'.join(b['vad'])}"] += 1
        m = Counter({x: sum(r["råd"].get(x, 0) for r in rs) for x in ("ogjord", "bort", "mast", "mast5", "mast3", "botten", "upp", "upp3", "åter", "åter3")})
        minutes += m
        for b in bad:
            total[mode] += 1
            for w in b["vad"]:
                advice_[f"{b['råd']} ({Level(b['nivå']).name}): {w}"] += 1
        for r in rs:
            for b in r["brott"]:
                danger_[mode] += b["fara"]
        hours = sum(r["min"] for r in rs) / 60
        print(f"{kind:17} {mode:4} {len(rs):2} spel {hours:5.1f} h  brott {len(bad):3} i {sum(any(b in bad for b in r['brott']) for r in rs):2} spel "
              f"{dict(Counter(w for b in bad for w in b['vad']))}  uppdragets egna {len(own)}  nej {sum(r['råd'].get('nej', 0) for r in rs)}"
              f"  bort {m['bort']} av {m['ogjord']} min  mast {m['mast']} (5 nm {m['mast5']}, 3 nm {m['mast3']})  "
              f"botten {m['botten']}  upp {m['upp']} (3 nm {m['upp3']})  åter {m['åter']} (3 nm {m['åter3']})  sänkta {sum(r['sänkt'] for r in rs)}  jagad {sum(r['råd'].get('jagad_s', 0) for r in rs) // 60} min  {dict(Counter(r['ut'] for r in rs))}")
    print("\nbrotten utan fara per råd:")
    for what, n in advice_.most_common():
        print(f"  {n:4} {what}")
    print("\nuppdragets egna:", ", ".join(f"{n} {what}" for what, n in own_.most_common(12)))
    print("minuter", dict(minutes))
    print("summa", dict(total), "| med fara", dict(danger_), "| sänkta", sum(r.get("sänkt", False) for r in rows), "av", sum(r["given"] for r in rows))


def main() -> None:
    opt = dict(a.split("=", 1) for a in sys.argv[1:])
    kinds = opt.get("uppdrag", ",".join(KINDS)).split(",")
    jobs = [(kind, mode, ph, s, float(opt.get("timmar", 2.5)), opt.get("visa") == "1") for kind in kinds for mode in opt.get("läge", "ute").split(",")
            for ph in ([KINDS[kind][2]] if "skede" not in opt else opt["skede"].split(",")) for s in seeds(opt.get("frön", "1-8"))]
    random.Random(1).shuffle(jobs)          # de dyra haven utspridda
    saved = Path(opt["spara"]) if "spara" in opt else None
    done = {}
    if saved is not None and saved.exists():
        done = {tuple(r["jobb"]): r for r in map(json.loads, saved.read_text().splitlines())}
    with ProcessPoolExecutor(int(opt.get("kärnor", 3))) as ex:
        for f in as_completed([ex.submit(run, j) for j in jobs if j[:4] not in done]):
            r = f.result()
            done[tuple(r["jobb"])] = r
            if saved is not None:
                with saved.open("a") as out:
                    print(json.dumps(r, ensure_ascii=False), file=out)
    order = {kind: i for i, kind in enumerate(KINDS)}
    report(sorted((r for j in jobs if (r := done.get(j[:4]))), key=lambda r: (order[r["jobb"][0]], *r["jobb"][1:])))


if __name__ == "__main__":
    main()
