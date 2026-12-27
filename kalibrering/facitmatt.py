"""Facitmätaren (MD2, 2026-12-27): det besättningen sade mot sanningen i botarnas spel, som några tal per spel. Följer ett spel bredvid
oraklet (`orakel.py`) och ändrar det aldrig: ingen slump, inga skrivningar i spelets objekt. Besättningen ska kunna ha fel; det
som prövas är om orden om säkerheten betyder något.

    m = Facitmatt(game); varje tick m.tick(); m.facit() är raden (`skytt.py haven` lägger den som "facit"), m.exempel det värsta med klockslag
    uv run python kalibrering/facitmatt.py alla.json …      # tabellerna ur sparade rader, per hav och per läge

Flera filer: bara frön från samma version och samma slags dator (raderna säger inte vilken). Samma spel två gånger räknas en gång.

Talen (nycklar som är noll står inte med; allt är antal, sekunder eller summor, så att spel går att lägga ihop):
- lös_<kvalitet>_…: plottets lösning, en gång när kvaliteten ändras eller lösningen är ny: n; r10, r25, r50 (avståndet inom så många
  procent, samma gränser som `tma.quality_from`); grov (avståndet > 50 % fel eller kursen > 90°, som `tma_kvalitet.py`); s3 (> 3σ);
  rsum (felet i procent, högst 500 var); och för mål över 3 knop (som oraklet) kn, k30, k90, ksum (kursen); f3, fsum (farten, alla mål).
- min_<kvalitet>_n, _grov, _s3: samma sak varje minut lösningen räknas om (så räknar `tma_kvalitet.py`).
- kl_<kvalitet>_n, _allmän (inget slag sagt), _rätt, _fel: klassningen när den ändras; klfel_<sagt>_<sant>: felen.
- hot_…: fientliga fartyg inom 5 nm (en jagare hörs på 5–6 nm och pingar till 4,4) och ubåtar inom 3 (oraklets `DANGER_NM`): möten,
  haft (kontakten hölls någon gång), missat (gick att höra en minut i sträck men hölls aldrig), kort (hördes kortare), ohörbart. Sekunderna
  nära: nära_s, därav utan kontakt borde_s, akterut_s (bara döda sektorn dolde), ohörbar_s. Gick att höra: sonarens signalöverskott
  utan fluktuationen är minst `MARGIN_DB`.
- dröj_…: från att ett nytt fientligt fartyg gick att höra (inom 15 nm, signalöverskottet noll; tyst längre än `LOSE_AFTER` börjar om) till
  första rapporten med beteckningen: n, 60, 180 (inom så många sekunder), sum, och aldrig (hade gått att höra i minst tre minuter vid
  slutet, och var inte nämnt). utan_start: nämnda utan att ha gått att höra så innan (fluktuationen lyfte dem, de pingade eller var
  längre bort): de har inget dröjsmål att mäta.
- rap_n: rapporter om en kontakt; rap_sänkt (fartyget är sänkt och besättningen vet det inte), rap_borta (fartyget finns inte kvar i havet),
  rap_aldrig (beteckningen hör inte till något). spöke_s: sekunder som besättningen håller en kontakt vars källa är borta, sänkt eller tyst
  sedan längre än sonaren väntar (`LOSE_AFTER`).
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot
import json
import math
import re
import sys
from collections import Counter, defaultdict

from sim.events import ReportDelivered
from sim.geo import angle_diff, distance
from sim.knowledge import classified_type
from sim.reports import Quality
from sim.sonar import LOSE_AFTER, baffle_loss
from sim.stations.sonar_room import SonarRoom

STEP_S = 10
SURFACE_NM, SUB_NM, FAR_NM = 5.0, 3.0, 15.0
LEAVE = 1.2                     # mötet är slut när fartyget är så många gånger längre bort
MARGIN_DB = 3.0                 # två σ av operatörens fluktuation (`SonarStation.update`: 0,5/√(1 − 0,95²) = 1,6 dB)
MISSED_S, NEVER_S = 60, 180
MIN_N, MIN_PLACES = 30, 5       # underlaget (lösningar, farvatten) för att säga att en högre kvalitet inte är bättre
SUBS = ("submarine", "ssbn", "foxtrot", "sub627")
# ord utan fartygsslag i `knowledge.TYPE_KINDS`, och vad de säger
OTHER = (("isljud", "ice"), ("isskruvning", "ice"), ("drivstation", "station"), ("isstation", "station"), ("undervattens", "ubåt"))
_NAME = re.compile(r"^S-\d+$")
QUALITIES = tuple(q.label for q in Quality)


def names_in(x) -> set[str]:
    """Kontakternas beteckningar i en rapports `data`."""
    if isinstance(x, str):
        return {x} if _NAME.match(x) else set()
    items = x.values() if isinstance(x, dict) else x if isinstance(x, (list, tuple, set, frozenset)) else ()
    return set().union(*(names_in(v) for v in items))


def said_kind(classification: str) -> str | None:
    """Slaget en klassning säger ("ubåt" för alla ubåtar utom Polarisbåten), eller None."""
    for word, kind in OTHER:
        if word in classification:
            return kind
    t = classified_type(classification)
    return None if t is None else "ubåt" if t[0] == "ship" else t[0]


def true_kind(v) -> str:
    return "fishing" if v.kind == "spytrawler" else v.kind         # spaningstrålaren är också en trålare


def right_kind(said: str, v) -> bool:
    return true_kind(v) in SUBS if said == "ubåt" else said == true_kind(v)


def hostile(v) -> bool:
    return v.side == "enemy" and v.is_ship and not v.airborne


class Facitmatt:
    def __init__(self, game):
        self.g, self.n = game, Counter()
        self.exempel: list[tuple[str, str, str]] = []       # (slag, klocka, text)
        self.truth: dict[str, object] = {}                  # beteckningen → fartyget
        self.alive: set[str] = set()                        # … de som finns i havet nu
        self.quality: dict[str, Quality | None] = {}
        self.classed: dict[str, tuple] = {}
        self.meets: dict[str, dict] = {}
        self.heard: dict[str, list[int]] = {}               # nytt fientligt fartyg → [sedan när det går att höra, senast]
        self.gone: dict[str, int] = {}                      # hållen kontakt → när källan försvann
        self.known: set[str] = set()                        # … de som besättningen redan har eller har nämnt
        self.said: set[str] = set()
        self._safe(self._begin)
        game.bus.subscribe(ReportDelivered, self._on)

    def _begin(self) -> None:
        self._pair()
        self.known |= {v.id for d, v in self.truth.items() if d in self.g.knowledge.tracks}

    def _safe(self, part, *a) -> None:
        """Mätarens eget fel ska varken se ut som spelets eller fälla körningen: den slutar mäta och säger det."""
        if self.n["mätaren_föll"]:
            return
        try:
            part(*a)
        except Exception as e:
            self.n["mätaren_föll"] = 1
            self.exempel.append(("mätaren_föll", self.g.clock_str(), repr(e)))

    # --- sanningen -----------------------------------------------------------------
    def _sensor(self):
        return self.g.station(SonarRoom).sensor

    def _pair(self) -> None:
        w, sensor, self.alive = self.g.world, self._sensor(), set()
        for v in (*w.contacts, *w.boats):
            if (d := sensor.designation_of(v.id)) is not None:
                self.truth[d] = v
                self.alive.add(d)

    def _note(self, kind: str, text: str) -> None:
        if sum(k == kind for k, *_ in self.exempel) < 20:
            self.exempel.append((kind, self.g.clock_str(), text))

    # --- varje tick ----------------------------------------------------------------
    def tick(self) -> None:
        if self.g.now % STEP_S == 0:
            self._safe(self._step)

    def _step(self) -> None:
        g = self.g
        self._pair()
        self._threats()
        for d, tr in g.knowledge.tracks.items():
            v = self.truth.get(d)
            if v is None:
                continue
            if (tr.classification, tr.class_quality) != self.classed.get(d):
                self.classed[d] = (tr.classification, tr.class_quality)
                self._class(d, tr, v)
            if not tr.held:
                self.quality.pop(d, None)
                self.gone.pop(d, None)
                continue
            if d not in self.alive or v.sunk:
                if g.now - self.gone.setdefault(d, g.now) > LOSE_AFTER + STEP_S:
                    self.n["spöke_s"] += STEP_S
                    self._note("spöke", f"{d} ({v.kind}) hålls, men är {'sänkt eller tyst' if v.sunk else 'borta'}")
                continue
            self.gone.pop(d, None)
            sol = tr.solution
            if sol is None:
                self.quality.pop(d, None)
            elif sol.t == g.now:
                changed = self.quality.get(d) != sol.quality
                self.quality[d] = sol.quality
                if changed or g.now % 60 == 0:
                    self._solution(d, sol, v, changed)

    def _solution(self, d: str, sol, v, changed: bool) -> None:
        n, o, q = self.n, self.g.boat.state, sol.quality.label
        r = max(distance(o.x, o.y, v.state.x, v.state.y), 0.05)
        off = abs(sol.range_nm - r)
        moving = v.state.speed > 3
        crs = abs(angle_diff(sol.course, v.state.course)) if moving else 0.0
        bad, far = off / r > 0.5 or crs > 90, off > 3 * max(sol.range_sigma, 1e-6)
        if self.g.now % 60 == 0:
            n[f"min_{q}_n"] += 1
            n[f"min_{q}_grov"] += bad
            n[f"min_{q}_s3"] += far
        if not changed:
            return
        k = f"lös_{q}_"
        spd = abs(sol.speed - v.state.speed)
        n[k + "n"] += 1
        for lim in (10, 25, 50):
            n[f"{k}r{lim}"] += off / r <= lim / 100
        n[k + "grov"] += bad
        n[k + "s3"] += far
        n[k + "rsum"] += min(500, round(100 * off / r))
        n[k + "f3"] += spd <= 3
        n[k + "fsum"] += round(spd)
        if moving:
            n[k + "kn"] += 1
            n[k + "k30"] += crs <= 30
            n[k + "k90"] += crs > 90
            n[k + "ksum"] += round(crs)
        if bad and sol.quality >= Quality.GOD:
            self._note(f"grov_{q}", f"{d} ({v.kind}): plottet {sol.range_nm:.1f} ± {sol.range_sigma:.1f} nm kurs {sol.course:.0f} fart {sol.speed:.0f}, "
                       f"sant {r:.1f} nm kurs {v.state.course:.0f} fart {v.state.speed:.0f}")

    def _class(self, d: str, tr, v) -> None:
        k, said = f"kl_{tr.class_quality.label}_", said_kind(tr.classification)
        self.n[k + "n"] += 1
        if said is None:
            self.n[k + "allmän"] += 1
        elif right_kind(said, v):
            self.n[k + "rätt"] += 1
        else:
            self.n[k + "fel"] += 1
            self.n[f"klfel_{said}_{true_kind(v)}"] += 1
            self._note("klass", f"{d} sägs vara {tr.classification!r} ({tr.class_quality.label}), sant {v.kind}")

    # --- hoten ---------------------------------------------------------------------
    def _threats(self) -> None:
        g, w, n, me = self.g, self.g.world, self.n, self.g.boat
        sensor, o = self._sensor(), me.state
        limit = noise = None
        here = set()
        for v in w.contacts:
            if not hostile(v) or v.sunk:
                continue
            r = distance(o.x, o.y, v.state.x, v.state.y)
            near_nm = SUB_NM if v.kind in SUBS else SURFACE_NM
            meet = self.meets.get(v.id)
            near = r <= near_nm * (LEAVE if meet else 1.0)
            tr = g.knowledge.tracks.get(sensor.designation_of(v.id) or "")
            held = tr is not None and tr.held
            fresh = r <= FAR_NM and v.id not in self.known
            se = loss = None
            if not held and (near or fresh):
                if noise is None:
                    limit, noise = sensor.threshold(w) + MARGIN_DB, w.hydrophones(me)
                loss = baffle_loss(w, v.state.x, v.state.y, me)
                se = w.raw_signal_excess(v, boat=me, heard=noise) - limit
            if fresh and not held and se - loss + MARGIN_DB >= 0:
                self.heard.setdefault(v.id, [g.now, g.now])[1] = g.now
            elif not held and v.id in self.heard and g.now - self.heard[v.id][1] > LOSE_AFTER:
                del self.heard[v.id]                # tystnade innan den hann höras: om från början
            if not near:
                continue
            here.add(v.id)
            if meet is None:
                meet = self.meets[v.id] = {"haft": False, "sträck": 0, "längst": 0, "kind": v.kind, "r": 99.0, "t": g.clock_str()}
            meet["haft"] |= held
            if r < meet["r"]:
                meet["r"], meet["då"] = r, f"han {v.state.speed:.0f} kn på {v.depth:.0f} m, vi {o.speed:.0f} kn på {o.depth:.0f} m"
            n["hot_nära_s"] += STEP_S
            if held:
                continue
            if se - loss >= 0:
                n["hot_borde_s"] += STEP_S
                meet["sträck"] += STEP_S
                meet["längst"] = max(meet["längst"], meet["sträck"])
            else:
                n["hot_akterut_s" if se >= 0 else "hot_ohörbar_s"] += STEP_S
                meet["sträck"] = 0
        for i in [i for i in self.meets if i not in here]:
            self._over(self.meets.pop(i))

    def _over(self, m: dict) -> None:
        end = "haft" if m["haft"] else "missat" if m["längst"] >= MISSED_S else "kort" if m["längst"] else "ohörbart"
        self.n["hot_möten"] += 1
        self.n[f"hot_{end}"] += 1
        if end in ("missat", "ohörbart"):
            self._note(end, f"{m['kind']} från {m['t']}, närmast {m['r']:.1f} nm ({m['då']}), gick att höra {m['längst']} s i sträck")

    # --- rapporterna ---------------------------------------------------------------
    def _on(self, e) -> None:
        self._safe(self._report, e.report)

    def _report(self, r) -> None:
        g, n = self.g, self.n
        if not (names := names_in(r.data)):
            return
        self._pair()
        n["rap_n"] += 1
        for d in names:
            v, tr = self.truth.get(d), g.knowledge.tracks.get(d)
            if v is None:
                n["rap_aldrig"] += 1
                self._note("aldrig", f"{r.type}: {(r.text or '')[:120]}")
                continue
            if hostile(v) and v.id not in self.known:
                if (start := self.heard.get(v.id)) is None:
                    n["dröj_utan_start"] += 1
                else:
                    late = g.now - start[0]
                    n["dröj_n"] += 1
                    n["dröj_60"] += late <= 60
                    n["dröj_180"] += late <= 180
                    n["dröj_sum"] += late
                    if late > NEVER_S:
                        self._note("sent", f"{d} ({v.kind}) efter {late} s: {r.type}")
            self.known.add(v.id)
            if r.type.startswith("sonar.lost") or tr is not None and tr.sunk:
                continue                            # tappad, eller sänkt och det vet de: sant
            if v.sunk or d not in self.alive:
                what = "sänkt" if v.sunk else "borta"
                n[f"rap_{what}"] += 1
                self._note(what, f"{d} ({v.kind}) {r.type}: {(r.text or '')[:120]}")

    def facit(self) -> dict:
        """Raden: bara tal, och bara de som inte är noll. Kallas när spelet är slut."""
        self._safe(self._end)
        return {k: v for k, v in sorted(self.n.items()) if v}

    def _end(self) -> None:
        for i in list(self.meets):
            self._over(self.meets.pop(i))
        for v in self.g.world.contacts:
            start, last = self.heard.get(v.id, (0, 0))
            if not v.sunk and v.id not in self.known and last - start >= NEVER_S and self.g.now - last <= STEP_S:
                self.n["dröj_aldrig"] += 1
                self._note("aldrig nämnd", f"{v.kind} har gått att höra i {last - start} s")
        self.heard.clear()


# ---------------------------------------------------------------------- sammanfattningen
def total(rows: list[dict]) -> Counter:
    out = Counter()
    for r in rows:
        out.update(r["facit"])
    return out


def place(r: dict) -> tuple[str, int]:
    """Farvattnet: havet och fröet. Det är samma i fred, kris och krig och för alla botar (som `jamforelse.game_of`), och för uppdragen där."""
    from skytt import TASKS
    name = r["key"].split()[0]
    return TASKS[name][0] if name in TASKS else name, r["seed"]


def share(rows: list[dict], part: str, whole: str) -> tuple[float, float, int]:
    """(andelen, medelfelet, farvatten med underlag): farvattnen är de oberoende bitarna, inte lösningarna eller spelen."""
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["facit"].get(whole):
            by[place(r)][0] += r["facit"].get(part, 0)
            by[place(r)][1] += r["facit"][whole]
    x = list(by.values())
    n = sum(b for _, b in x)
    if not n:
        return 0.0, 0.0, 0
    p = sum(a for a, _ in x) / n
    k = len(x)
    return p, math.sqrt(sum((a - p * b) ** 2 for a, b in x) * k / max(k - 1, 1)) / n, k


def compared(rows: list[dict]) -> list[tuple[str, str, float, float, float]]:
    """(högre, lägre, andelen grova fel i den högre, i den lägre, medelfelet i skillnaden) där båda har underlag (`MIN_N`, `MIN_PLACES`)."""
    f, out = total(rows), []
    for lo, hi in zip(QUALITIES, QUALITIES[1:]):
        (a, ea, ka), (b, eb, kb) = (share(rows, f"lös_{q}_grov", f"lös_{q}_n") for q in (lo, hi))
        if min(f[f"lös_{lo}_n"], f[f"lös_{hi}_n"]) >= MIN_N and min(ka, kb) >= MIN_PLACES:
            out.append((hi, lo, b, a, math.hypot(ea, eb)))
    return out


def not_better(rows: list[dict]) -> list[str]:
    """Kvaliteterna som inte är bättre än den närmast lägre: lika många eller fler grova fel."""
    return [f"{hi} är inte bättre än {lo}: grovt fel {_pct(b)} mot {_pct(a)}" + ("" if b - a > 2 * e else " (kan vara slump)")
            for hi, lo, b, a, e in compared(rows) if b >= a and b]


def _pct(x: float) -> str:
    return f"{100 * x:.1f} %".replace(".", ",")


def _table(rows: list[dict]) -> None:
    f = total(rows)
    print(f"   {'':7}{'n':>6} {'inom 10 %':>10} {'25 %':>8} {'50 %':>8} {'grovt fel':>16} {'> 3σ':>8} {'kurs ≤ 30°':>11} {'fart ≤ 3 kn':>12} {'grovt/minut':>12}")
    for q in QUALITIES:
        if not (n := f[f"lös_{q}_n"]):
            continue
        part = lambda k, of=n: _pct(f[f"lös_{q}_{k}"] / of) if of else "–"      # noqa: E731, B023
        p, e, _ = share(rows, f"lös_{q}_grov", f"lös_{q}_n")
        print(f"   {q:7}{n:6} {part('r10'):>10} {part('r25'):>8} {part('r50'):>8} {_pct(p) + ' ± ' + _pct(e)[:-2]:>16} {part('s3'):>8} "
              f"{part('k30', f[f'lös_{q}_kn']):>11} {part('f3'):>12} {_pct(share(rows, f'min_{q}_grov', f'min_{q}_n')[0]):>12}")


def _rest(rows: list[dict]) -> None:
    f = total(rows)
    said = [(q, f[f"kl_{q}_rätt"], f[f"kl_{q}_fel"]) for q in QUALITIES if f[f"kl_{q}_rätt"] + f[f"kl_{q}_fel"]]
    wrong = ", ".join(f"{k[6:].replace('_', ' var ')} {v}" for k, v in f.most_common() if k.startswith("klfel_"))
    print("   slaget rätt: " + ", ".join(f"{q} {a} av {a + b}" for q, a, b in said) + (f"; fel: {wrong}" if wrong else ""))
    near = f["hot_nära_s"] or 1
    print(f"   hot nära: {f['hot_möten']} möten, hade {f['hot_haft']}, missade {f['hot_missat']}, för kort {f['hot_kort']}, gick inte att höra "
          f"{f['hot_ohörbart']}; av tiden nära utan kontakt fast den gick att höra {_pct(f['hot_borde_s'] / near)}, i döda sektorn "
          f"{_pct(f['hot_akterut_s'] / near)}, ohörbar {_pct(f['hot_ohörbar_s'] / near)}")
    if f["dröj_n"] or f["dröj_aldrig"] or f["dröj_utan_start"]:
        print(f"   från hörbar till första rapporten: {f['dröj_n']}, inom en minut {f['dröj_60']}, tre {f['dröj_180']}, snitt "
              f"{f['dröj_sum'] / max(f['dröj_n'], 1):.0f} s; aldrig nämnda {f['dröj_aldrig']}; nämnda utan att ha gått att "
              f"höra innan {f['dröj_utan_start']}")
    print(f"   rapporter om kontakter: {f['rap_n']}, om sänkta {f['rap_sänkt']}, borta {f['rap_borta']}, som aldrig fanns {f['rap_aldrig']}; "
          f"hållna fast de är borta {f['spöke_s'] // 60} min" + (f"; mätaren föll i {f['mätaren_föll']} spel" if f["mätaren_föll"] else ""))


def groups(rows: list[dict]) -> dict[str, list[dict]]:
    """Raderna per hav (eller uppdrag) och per läge; nyckeln är "hav läge bot"."""
    by = defaultdict(list)
    for i in (0, 1):
        for r in rows:
            by[r["key"].split()[i]].append(r)
    return by


def once(rows: list[dict]) -> list[dict]:
    """Varje spel en gång (det första), och en varning om dubbletterna: samma spel med andra tal är en annan version, dator eller längd."""
    seen, other = {}, 0
    for r in rows:
        other += seen.setdefault((r["key"], r["seed"]), r)["facit"] != r["facit"]
    if n := len(rows) - len(seen):
        print(f"   OBS: {n} rader är spel som redan är med och räknas inte" +
              (f"; {other} av dem har andra tal (en annan version, dator eller längd): läs filerna var för sig" if other else ""))
    return list(seen.values())


def report(rows: list[dict], full: bool = False) -> None:
    """Stycket i havens rapport, uppdragsspelen för sig; `full` skriver också tabellen per hav och läge. Aldrig rött: en avvikelse är inte
    ett fel i sig."""
    rows = [r for r in rows if "facit" in r and len(r["key"].split()) == 3]
    for name, rs in (("", [r for r in rows if "med" not in r]), (", uppdragsspelen", [r for r in rows if "med" in r])):
        if rs:
            print(f"\n## det besättningen sade mot facit{name}")
            _part(once(rs), full)


def _part(rows: list[dict], full: bool) -> None:
    mins = [r.get("mins_med", r["mins"]) for r in rows]
    print(f"   {len(rows)} spel i {len({place(r) for r in rows})} farvatten (hav och frö), {'–'.join(map(str, sorted({min(mins), max(mins)})))} minuter, "
          f"botar: {', '.join(sorted({r['key'].split()[2] for r in rows}))}")
    _table(rows)
    _rest(rows)
    by = groups(rows)
    if full:
        for name, rs in by.items():
            print(f"\n{name} ({len(rs)} spel)")
            _table(rs)
            _rest(rs)
        print()
    parts, tried = {"alla": rows, **by}, defaultdict(list)
    for name, rs in parts.items():
        for hi, lo, b, a, e in compared(rs):
            tried[f"{hi} mot {lo}"].append(name + ("*" if abs(a - b) <= 2 * e else ""))
    if not tried:
        print("   för lite underlag för att jämföra kvaliteterna")
        return
    for x in [f"{name}: {x}" for name, rs in parts.items() for x in not_better(rs)] or ["högre kvalitet är bättre överallt där underlaget räcker"]:
        print(f"   {x}")
    print("   underlaget räcker för " + "; ".join(f"{k}: {', '.join(v)}" for k, v in tried.items()) + " (* skillnaden kan vara slump)")


if __name__ == "__main__":
    report([r for f in sys.argv[1:] for r in json.loads(_Path(f).read_text())["rows"]], full=True)
