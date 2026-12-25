"""Dötiden (9.2): tiden mellan händelser per båt, i speltid och i väggtid i tid 10.

En händelse är något i världen som kaptenen får veta och kan behöva göra något åt (slagen i `KINDS`):

- `kontakt`: en ny beteckning (S-n) någonstans i en rapports data (första gången, också i svepens tabeller);
- `order`: staben ger en ny uppgift (`TasksOrdered` på bussen: telegrammet bär `tasks`);
- `telegram`: ett telegram från staben (`radio.message`; inte Radio Moskva, `radio.moscow`);
- `förslag`: ett förslag från besättningen som inte är skötsel (`ROUTINE_SUGGESTIONS`) och inte samma förslag (typ och
  order) igen inom 30 min eller utan att något annat hänt sedan (tjatet när kaptenen inte svarar);
- `larm`: en rapport med `alarm` (utom telegrammen och förslagen, som har sina egna slag);
- `vikt`: en rapport av vikt, `Report.rank` ≥ 1 (`phrases.speech_rank`), som inte är ett svar på kaptenens egen order
  (`ack`, `done`), en systemrad eller något av slagen ovan.

Händelser inom `MOMENT_S` efter föregående stund är samma stund (en kontakt och förslaget om den). Dötiden är luckorna
mellan stunderna, från början (överlämnandet) till slutet. Tiden då fienden har oss (`busy`, minut för minut från
`Knowledge.hunted`) räknas inte i någon lucka och bryter en lucka som en stund: kaptenens beslut 2026-12-19, "att vara
jagad är inte dötid" (som riktmärket i `varld.py`). Väggtiden är speltiden delad med tidskomprimeringen (`TID`, 10).

Användning: `d = follow(game)` efter överlämnandet (prenumererar på båtens buss), `d.busy(t)` en gång i minuten när
fienden har oss, `d.summary(end)` i slutet; `stats([summary, …])` slår ihop båtar och frön och `fmt(stats)` skriver en
rad. `d.close()` avslutar prenumerationen. Utan spel: `Dotid.report(t, r)` och `Dotid.event(t, slag)`.

Används av händelseloggen (`handelser.Stay`, en mätning per besök, och `k114-admin statistik`, `server/statistik.py`) och
av mätningarna (`kalibrering/dotid.py` tar in allt härifrån; `kalibrering/README.md`, Snabbmätningen). Modulen är
fristående och importerar `sim` bara i `follow`.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter

TID = 10                    # tidskomprimeringen väggtiden räknas i
MOMENT_S = 60               # händelser så här nära föregående stund är samma stund
REPEAT_S = 30 * 60          # samma förslag (typ, order) igen inom så här lång tid räknas inte
LONG_GAP_S = 30 * 60        # luckorna som räknas som långa (andelen av speltiden)
KINDS = ("kontakt", "order", "telegram", "förslag", "larm", "vikt")
STRICT = ("kontakt", "order", "telegram", "förslag", "larm")    # utan rapporterna av vikt
TELEGRAM_TYPES = frozenset({"radio.message"})
NOT_WEIGHT_KINDS = frozenset({"ack", "done", "system", "suggest"})
NOT_WEIGHT_TYPES = frozenset({"radio.moscow", "radio.kennedy.again", "radio.nothing"})
# Förslag som är skötsel och inte något i världen (samma som riktmärket i `varld.py`): vakthavandes initiativ efter
# tystnad (stationernas idle_proposals) och det som kommer efter klockan (fix, döda sektorn, skiktet, laddningen,
# sambandets förvarning, rundblicken före lägesrapporten).
ROUTINE_SUGGESTIONS = frozenset({
    "nav.suggest.search", "nav.suggest.fix", "nav.suggest.fix_now", "nav.suggest.starfix", "nav.suggest.bfix",
    "nav.suggest.test_depth", "nav.suggest.area", "off.suggest.look", "sonar.suggest.clear_baffles",
    "sonar.baffles.clear", "sonar.baffles.speed", "sonar.suggest.layer", "sonar.suggest.layer_moved", "sonar.suggest.slow",
    "eng.suggest.cavitation", "torp.suggest.reload", "trim.suggest", "trim.suggest.speed",
    "radio.prewarn_vlf", "radio.cable.fast", "radio.garbled", "radio.suggest.intercept", "radio.suggest.look"})
_DESIGNATION = re.compile(r"^S-\d+$")


def designations(x, out: set[str] | None = None) -> set[str]:
    """Alla beteckningar (S-n) någonstans i en rapports data (också svepens tabeller och listor)."""
    out = set() if out is None else out
    if isinstance(x, str):
        if _DESIGNATION.match(x):
            out.add(x)
    elif isinstance(x, dict):
        for v in x.values():
            designations(v, out)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            designations(v, out)
    return out


class Dotid:
    """Händelserna för en båt. Tiderna är speltid (s) från början (överlämnandet); `known` är beteckningarna som
    fanns redan då (uppvärmningen), `kinds` slagen som räknas."""

    def __init__(self, known=(), kinds=KINDS, routine=ROUTINE_SUGGESTIONS):
        self.kinds = frozenset(kinds)
        self.routine = routine
        self.seen: set[str] = set(known)
        self.last_suggest: dict[tuple, tuple[float, int]] = {}    # (typ, order) -> (t, händelser då)
        self.events: list[tuple[float, str]] = []                 # (t, slag)
        self.busy_t: list[float] = []                             # minuterna då fienden har oss
        self.t0 = 0.0                                             # spelets tid för 0 (`follow`)
        self._subs: list[tuple] = []                              # (buss, händelse, funktion) att avsluta (`close`)

    def close(self) -> None:
        """Sluta lyssna på båtens buss (`follow`)."""
        for bus, event, fn in self._subs:
            bus.unsubscribe(event, fn)
        self._subs = []

    def classify(self, t: float, r) -> list[str]:
        """Slagen en rapport är (kan vara flera: en ny kontakt i ett larm)."""
        kinds = []
        new = designations(r.data) - self.seen
        if new:
            self.seen |= new
            kinds.append("kontakt")
        if r.type in TELEGRAM_TYPES:
            kinds.append("telegram")
        elif r.kind == "suggest":
            if r.type not in self.routine:
                key = (r.type, r.data.get("order"))
                last_t, n_then = self.last_suggest.get(key, (-10 ** 9, -1))
                if t - last_t >= REPEAT_S and len(self.events) + len(kinds) > n_then:
                    kinds.append("förslag")
                self.last_suggest[key] = (t, len(self.events) + len(kinds))
        elif r.alarm:
            kinds.append("larm")
        elif getattr(r, "rank", 1) >= 1 and r.kind not in NOT_WEIGHT_KINDS and r.type not in NOT_WEIGHT_TYPES \
                and not kinds:
            kinds.append("vikt")
        return kinds

    def report(self, t: float, r) -> None:
        for k in self.classify(t, r):
            self.event(t, k)

    def event(self, t: float, kind: str) -> None:
        self.events.append((float(t), kind))

    def busy(self, t: float) -> None:
        """Fienden har oss minuten från `t` (inte dötid)."""
        self.busy_t.append(float(t))

    def moments(self, kinds=None, end: float = float("inf")) -> list[float]:
        """Stunderna: händelser av slagen `kinds` (alla räknade), de inom `MOMENT_S` efter föregående stund ihop."""
        use = self.kinds if kinds is None else frozenset(kinds) & self.kinds
        out: list[float] = []
        for t, k in sorted(self.events):
            if k in use and t <= end and (not out or t - out[-1] >= MOMENT_S):
                out.append(t)
        return out

    def _busy_spans(self, end: float) -> list[tuple[float, float]]:
        spans: list[list[float]] = []
        for t in sorted(self.busy_t):
            a, b = t, min(end, t + 60.0)
            if a >= end:
                break
            if spans and a <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], b)
            else:
                spans.append([a, b])
        return [(a, b) for a, b in spans]

    def spans(self, end: float, kinds=None) -> list[tuple[float, float]]:
        """Luckorna som sträckor (från, till) mellan stunderna från 0 till `end`; tiden då fienden har oss är ingen lucka."""
        busy = [(t, t) for t in self.moments(kinds, end)] + self._busy_spans(end)
        busy.sort()
        out, at = [], 0.0
        for a, b in busy:
            if a > at:
                out.append((at, a))
            at = max(at, b)
        if end > at:
            out.append((at, end))
        return out

    def gaps(self, end: float, kinds=None) -> list[float]:
        """Luckorna (s), se `spans`."""
        return [b - a for a, b in self.spans(end, kinds)]

    def summary(self, end: float, boat: str = "") -> dict:
        """Det som behövs för `stats` (JSON-bart: kan sparas och slås ihop som `varld.py --ut`)."""
        end = float(end)
        return {"boat": boat, "end": end, "gaps": self.gaps(end), "gaps_strict": self.gaps(end, STRICT),
                "busy": sum(b - a for a, b in self._busy_spans(end)),
                "counts": dict(Counter(k for t, k in self.events if t <= end)),
                "moments": len(self.moments(None, end)), "moments_strict": len(self.moments(STRICT, end))}


def follow(game, known=None, start: float | None = None, kinds=KINDS) -> Dotid:
    """En `Dotid` för spelets båt från nu (eller `start`): rapporterna som levereras (`ReportDelivered`) och stabens
    nya uppgifter (`TasksOrdered`) på båtens buss. `known`: beteckningarna som redan finns (standard plottets)."""
    from sim.events import ReportDelivered, TasksOrdered
    t0 = game.now if start is None else start
    d = Dotid(game.knowledge.tracks if known is None else known, kinds=kinds)
    d.t0 = t0
    d._subs = [(game.bus, ReportDelivered, lambda e: d.report(game.now - t0, e.report)),
               (game.bus, TasksOrdered, lambda e: d.event(game.now - t0, "order"))]
    for bus, event, fn in d._subs:              # aldrig i sparfilen: bara prenumerationer ur `sim/` sparas
        bus.subscribe(event, fn)
    return d


def percentile(xs: list[float], p: float) -> float:
    """p-percentilen (0–100) med linjär interpolation, som numpy.percentile."""
    s = sorted(xs)
    if not s:
        return float("nan")
    i = (len(s) - 1) * p / 100
    lo = int(i)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def stats(summaries: list[dict], key: str = "gaps", tid: int = TID) -> dict:
    """Luckorna ur flera båtar och frön ihop: median, 95:e percentilen och längsta (speltid och väggtid i `tid`, s),
    andelen speltid i luckor över 30 min, stunder per timme, den jagade andelen och händelserna per slag."""
    gaps = [g for s in summaries for g in s[key]]
    moments = "moments_strict" if key == "gaps_strict" else "moments"
    total = sum(s["end"] for s in summaries)
    med = statistics.median(gaps) if gaps else float("nan")
    p95 = percentile(gaps, 95)
    top = max(gaps, default=float("nan"))
    return {"n": len(gaps), "median": med, "p95": p95, "max": top,
            "wall": {"median": med / tid, "p95": p95 / tid, "max": top / tid}, "tid": tid,
            "long": sum(g for g in gaps if g > LONG_GAP_S) / total if total else 0.0,
            "per_h": sum(s[moments] for s in summaries) / (total / 3600) if total else 0.0,
            "busy": sum(s.get("busy", 0.0) for s in summaries) / total if total else 0.0,
            "counts": dict(sum((Counter(s["counts"]) for s in summaries), Counter())), "hours": total / 3600}


def _mm(s: float) -> str:
    """Speltid i minuter."""
    return "–" if s != s else f"{s / 60:.0f} min"


def _ms(s: float) -> str:
    """Väggtid: minuter och sekunder."""
    if s != s:
        return "–"
    m, sec = divmod(round(s), 60)
    return f"{m}:{sec:02d}"


def fmt(st: dict) -> str:
    """En rad: luckorna i speltid och (inom parentes) i väggtid i tid 10."""
    w = st["wall"]
    return (f"lucka median {_mm(st['median'])} ({_ms(w['median'])}), p95 {_mm(st['p95'])} ({_ms(w['p95'])}), "
            f"längsta {_mm(st['max'])} ({_ms(w['max'])}); i luckor > 30 min {100 * st['long']:.0f} %, "
            f"{st['per_h']:.1f} stunder/h, jagade {100 * st['busy']:.0f} %")


def fmt_counts(st: dict) -> str:
    c, h = st["counts"], st["hours"] or float("nan")
    return ", ".join(f"{k} {c.get(k, 0)}" for k in KINDS) + f" (på {h:.0f} h)"
