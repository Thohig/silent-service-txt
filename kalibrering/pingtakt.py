"""Sonarens larm om ökad pingtakt (AN2): den gamla regeln och den nya på samma pingar, mot sanningen.

Spelet går med reglerna som de är i arbetsträdet. Bredvid sonar lyssnar två skuggor på exakt samma ljud, var och en med eget minne av
pingarna: `gammal` (mellanrummet till den förra pingen i samma bäring, som före utläggning 15) och `ny` (`SonarRoom._pace_up`). Skuggan
`ny` ska larma precis som sonar i spelet, annars säger rapporten det. Ett larm är falskt när ingen jagare har båten i sanningen då eller
30 s senare. "Egna" sanna larm är de där jagaren vars ping utlöste larmet själv har oss. En
episod är en jagare som har oss och pingar nära med ett mellanrum på 6–13 s, räknad för sig och med högst 10 minuters uppehåll; väntan går från
den första täta pingen till första jakttecknet (0: det fanns redan de senaste 60 s). Ett enda mellanrum räcker, annars börjar mätningen först där
regeln fungerar.

  uv run python kalibrering/pingtakt.py [hav=norska,karibien] [skede=krig] [bot=ja] [regel=ny] [timmar=4] [frön=1-4] [kärnor=4] [--ut FIL]
  uv run python kalibrering/pingtakt.py ihop FIL… [--ut FIL]
  uv run python kalibrering/matning_ci.py pingtakt … [namn=…]          # samma argument, ett frö per jobb
`hav` tar också scenarier (jagad-kort …). `regel=ny,gammal`: varje spel går en gång med var regel, parat: vad larmen gör med spelet."""
from __future__ import annotations

import copy
import inspect
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from sim.enemy import DestroyerAI  # noqa: E402
from sim.events import HuntSigns, ReportDelivered  # noqa: E402
from sim.game import Game  # noqa: E402
from sim.scenario import build_scenario  # noqa: E402
from sim.stations.sonar_room import FAST_PING_S, PING_MIN_GAP_S, SonarRoom  # noqa: E402
from skytt import sea_bot  # noqa: E402
from varld import Captain, epoch_game, parse_seeds  # noqa: E402

AREAS = ("karibien", "norska", "clyde", "bjorno", "giuk")
AHEAD_S = 30            # ett larm så strax före att jagaren får oss är sant
EPISODE_S = 600
NEW_RULE = SonarRoom._pace_up
DEFAULTS = {"hav": "norska,karibien", "skede": "krig", "bot": "ja", "regel": "ny", "timmar": "4", "frön": "1-4", "kärnor": "4"}


def old_rule(self, p: dict, rl: float) -> bool:
    return self.now - p["last"] <= FAST_PING_S


class _Bus:
    def __init__(self, out):
        self.out = out

    def publish(self, e):
        if isinstance(e, HuntSigns):
            self.out.append(e.t)


class _Game:
    def __init__(self, game, out):
        self._game, self.bus = game, _Bus(out)

    def __getattr__(self, name):
        return getattr(self._game, name)


class Shadow:
    """Sonar med eget minne av pingarna: metoderna är `SonarRoom`s, det den säger antecknas, och det den inte har själv läses ur den riktiga."""

    def __init__(self, real, rule):
        self.__dict__.update(_real=real, _pings=copy.deepcopy(real._pings), _unknown_pingers=real._unknown_pingers, _ping_levels=real._ping_levels, alarms=[], signs=[], mine=[], hunter=False)
        self.__dict__.update(game=_Game(real.game, self.signs), _pace_up=lambda p, rl: rule(self, p, rl))

    def __getattr__(self, name):
        attr = inspect.getattr_static(SonarRoom, name, None)
        if inspect.isfunction(attr):
            return attr.__get__(self)
        return getattr(self._real, name)

    def say(self, typ, data=None, **_):
        if typ == "sonar.ping.fast":
            self.alarms.append(self.now)
            self.mine.append(self.hunter)

    def later(self, *_):
        pass

    def _suggest_layer(self, *_, **__):
        return True

    def _call_evade(self, *_):
        pass

    def _far_ping(self, *_, **__):
        pass

    def _entry_check(self):
        return False


def play(place: str, phase: str, bot: str, hours: float, seed: int, rule: str) -> dict:
    SonarRoom._pace_up = old_rule if rule == "gammal" else NEW_RULE
    g = epoch_game(place, seed, 4, phase) if place in AREAS else Game(build_scenario(place, random.Random(seed)), seed=seed)
    cap = Captain(bot) if bot in ("ja", "passiv", "undvik", "verktyg") else sea_bot(bot, seed)
    cap.begin(g)
    w, sonar = g.world, g.station(SonarRoom)
    shadows = {"gammal": Shadow(sonar, old_rule), "ny": Shadow(sonar, NEW_RULE)}
    said, fired, pings, has = [], [], [], []
    emit, hear = w.emit, sonar._on_sound

    def on_emit(tr):
        if tr.kind == "ping":
            fired.append((w.time, tr.source_id, tr.x, tr.y, tr.level, tr.depth))
        return emit(tr)

    def on_sound(ev):
        if ev.kind == "ping":
            src, rng = source(ev)
            ai = next((a for a in w.ais if src and a.vessel.id == src), None)
            for s in shadows.values():
                s.hunter = bool(ai and w._hunting_us(ai, boat=g.boat))
                s._on_sound(ev)
            if src:
                pings.append((g.now, src, sonar._ping_near(ev.rl)[0], bool(ai and w._hunting_us(ai, boat=g.boat)), rng, round(ev.bearing), round(ev.rl, 1)))
        elif ev.kind == "breakup" and ev.designation:
            for s in shadows.values():
                s._pings.pop(ev.designation, None)
        hear(ev)

    def source(ev):
        o = g.boat.state
        best = None
        for t, sid, x, y, level, depth in fired:
            if t < w.time - 2 or sid == g.boat.id:
                continue
            off = abs((math.degrees(math.atan2(x - o.x, y - o.y)) - ev.bearing + 180) % 360 - 180)
            cost = off / 2 + 5 * abs(level - w.tl_to_own(x, y, depth, boat=g.boat) - ev.rl)
            if best is None or cost < best[0]:
                best = cost, sid, round(math.hypot(x - o.x, y - o.y), 2)
        return best[1:] if best else (None, None)

    def on_report(e):
        cap.feed(g, e)

    real_say = sonar.say

    def on_say(typ, *a, **k):
        if typ == "sonar.ping.fast":
            said.append(g.now)
        return real_say(typ, *a, **k)

    w.emit, sonar._on_sound, sonar.say = on_emit, on_sound, on_say
    g.bus.subscribe(ReportDelivered, on_report)
    start, hunted, truly = g.now, 0, 0
    for _ in range(int(hours * 3600)):
        if g.over:
            break
        g.tick()
        cap.step(g)
        now = any(isinstance(a, DestroyerAI) and w._hunting_us(a, boat=g.boat) for a in w.ais)
        if not has or has[-1][1] != now:
            has.append((g.now, now))
        hunted += bool(g.knowledge.hunted(g.now))
        truly += now
        del fired[:next((i for i, f in enumerate(fired) if f[0] >= w.time - 2), len(fired))]

    def true(t):
        cur = False
        for a, on in has:
            if a > t:
                break
            cur = on
        return cur or any(on and t < a <= t + AHEAD_S for a, on in has)

    episodes, last, seen = [], {}, {}
    for t, src, near, hunting, *_ in pings:
        if src in last and near and hunting and PING_MIN_GAP_S <= t - last[src] <= FAST_PING_S:
            if t - seen.get(src, -10**9) > EPISODE_S:
                episodes.append(t)
            seen[src] = t
        last[src] = t

    def wait(signs, t):
        return 0 if any(t - 60 <= x <= t for x in signs) else next((x - t for x in signs if x > t), None)

    out = {"plats": place, "skede": phase, "bot": bot, "seed": seed, "regel": rule, "h": round((g.now - start) / 3600, 3), "lost": bool(g.boat.sunk),
           "jagad": hunted / 3600, "sann": truly / 3600, "pingar": len(pings), "lika": said == shadows[rule].alarms, "episoder": [t - start for t in episodes]}
    for name, s in shadows.items():
        out[name] = {"larm": [(t - start, true(t), m) for t, m in zip(s.alarms, s.mine)], "falska_tecken": sum(not true(t) for t in s.signs),
                     "väntan": [wait(s.signs, t) for t in episodes]}
    # pingarna kring varje larm som regeln `ny` gav utan att någon hade oss
    out["ur"] = [[p[0] - start, *p[1:]] for p in pings if any(-130 <= p[0] - t <= 5 for t in shadows["ny"].alarms if not true(t))]
    return out


def show(rows: list[dict]) -> None:
    by = defaultdict(list)
    for r in rows:
        by[r["plats"], r["skede"]].append(r)
        by["alla", ""].append(r)
    for key, rs in sorted(by.items(), key=lambda x: (x[0][0] == "alla", x[0])):
        h = sum(r["h"] for r in rs)
        print(f"{' '.join(key).strip()}: {len(rs)} spel, {h:.0f} h, {sum(r['pingar'] for r in rs)} pingar, "
              f"{sum(len(r['episoder']) for r in rs)} episoder" + ("" if all(r["lika"] for r in rs) else "  SKUGGAN SKILJER FRÅN SPELET"))
        for name in ("gammal", "ny"):
            al = [ok for r in rs for _, ok, _ in r[name]["larm"]]
            wait = [x for r in rs for x in r[name]["väntan"]]
            c = Counter("aldrig" if x is None else "i tid" if x == 0 else "≤ 13 s" if x <= FAST_PING_S else "≤ 60 s" if x <= 60 else "> 60 s" for x in wait)
            print(f"  {name:7} larm {sum(al)} sanna ({sum(ok and m for r in rs for _, ok, m in r[name]['larm'])} egna), {len(al) - sum(al)} falska (i {sum(any(not ok for _, ok, _ in r[name]['larm']) for r in rs)} spel), "
                  f"falska jakttecken {sum(r[name]['falska_tecken'] for r in rs)}; episoder hörda: {dict(sorted(c.items()))}")
        diff = Counter()
        for r in rs:
            for a, b in zip(r["gammal"]["väntan"], r["ny"]["väntan"]):
                if a is None and b is None:
                    diff["ingen"] += 1
                elif b is None or a is None:
                    diff["bara gammal" if b is None else "bara ny"] += 1
                else:
                    d = b - a
                    diff["samma" if d == 0 else "tidigare" if d < 0 else "1–13 s senare" if d <= FAST_PING_S else "14–60 s senare" if d <= 60 else "> 60 s senare"] += 1
        print("  ny mot gammal:", dict(sorted(diff.items())))
        late = [(r["plats"], r["seed"], t, a, b) for r in rs for t, a, b in zip(r["episoder"], r["gammal"]["väntan"], r["ny"]["väntan"]) if a is not None and (b is None or b - a > FAST_PING_S)]
        if late and key[0] == "alla":
            print("  sena (plats, frö, episodens tid, gammal, ny):", late)


def effect(rows: list[dict]) -> None:
    """Hela spel med var regel, parat."""
    pairs = defaultdict(dict)
    for r in rows:
        pairs[r["plats"], r["skede"], r["bot"], r["seed"]][r["regel"]] = r
    both = [v for v in pairs.values() if len(v) == 2]
    if len(both) < 2:
        return
    print(f"Spelen själva, {len(both)} par, gammal ⇒ ny:")
    lost = [(v["gammal"]["lost"], v["ny"]["lost"]) for v in both]
    print(f"  förlorade {sum(a for a, _ in lost)} ⇒ {sum(b for _, b in lost)} (bara gammal {sum(a and not b for a, b in lost)}, bara ny {sum(b and not a for a, b in lost)})")
    for key, name in (("jagad", "jagad"), ("sann", "de har oss")):
        x = [100 * v["ny"][key] / max(v["ny"]["h"], .01) - 100 * v["gammal"][key] / max(v["gammal"]["h"], .01) for v in both]
        old, new = (statistics.mean(100 * v[r][key] / max(v[r]["h"], .01) for v in both) for r in ("gammal", "ny"))
        print(f"  {name} {old:.1f} ⇒ {new:.1f} % av tiden ({statistics.mean(x):+.1f} ± {statistics.stdev(x) / len(x) ** .5:.1f})")


def main(argv: list[str]) -> None:
    out = Path(argv[argv.index("--ut") + 1]) if "--ut" in argv else None
    argv = argv[:argv.index("--ut")] if out else argv
    if argv[:1] == ["ihop"]:
        rows = [r for f in argv[1:] if f.endswith(".json") for r in json.loads(Path(f).read_text())]
    else:
        o = {**DEFAULTS, **dict(x.split("=", 1) for x in argv)}
        seeds = parse_seeds(o["frö"], single=True) if "frö" in o else parse_seeds(o["frön"])
        jobs = [(a, p, b, float(o["timmar"]), s, r) for s in seeds for a in o["hav"].split(",") for p in o["skede"].split(",") for b in o["bot"].split(",")
                for r in o["regel"].split(",")]
        with ProcessPoolExecutor(int(o["kärnor"])) as pool:
            rows = list(pool.map(play, *zip(*jobs)))
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows, ensure_ascii=False))
    show([r for r in rows if r["regel"] == "ny"] or rows)
    effect(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
