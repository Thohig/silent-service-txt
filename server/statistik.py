"""Statistik ur händelseloggen (S1, kaptenens beslut 2026-12-21): `k114-admin statistik [OMRADE] [--dygn N] [--json]`.

Bara antal och tider: aldrig en spelares eller adress hash, ett namn eller ett skäl som någon skrivit. Hasharna i loggen
(`server/handelser.py`) används bara här inne, för att räkna spelarna och para ihop `in` med `ut`.

- **Besöket** är från `in` till `ut` på en plats. Saknas `ut` (kaptenen är inne nu, eller processen dog) räknas det som `utan_slut`
  och har ingen längd.
- **Sessionen** är en spelares besök i följd med högst `PAUS_S` emellan (en bruten anslutning, en driftsättning, ett byte av
  hav), i verklig tid. Den hör till området och sättet den slutade på.
- **Hur man slutar** (`slutar`): båtens utfall om patrullen var slut när kaptenen gick, annars varför han gick (`WAYS`), med
  tidpunkten i patrullen (speltid sedan båten gick in i havet). `sista` är detsamma för de spelare som sedan inte kommit
  tillbaka på minst ett dygn: där tappar spelet folk.
- **Patrullerna** (`patruller`): hur båtarnas patruller slutat, också de som slutade medan kaptenen var borta.
- **Medbåtarna** (`medbatar`, M10.2): de datorstyrda båtarna för sig, aldrig bland spelarna, skotten eller förlusterna.
- **Klockan** (`klockan_foll`, ST2): hur många gånger ett havs klocka fallit (raden `fallen`); var i koden står i loggen.
- **Dötiden** (`server/dotid.py`, speltid): luckorna mellan händelserna i varje besök, som i `kalibrering/`. Mäts sedan S1;
  `besok` är hur många besök som har en mätning.

Med `dygn` räknas besök, sessioner och händelser som slutade (eller hände) de senaste dygnen, och de besök som pågår nu
(`Visit.open`). Loggarna roteras var för sig: `fran` säger hur långt bak områdets egen logg når (för alla hav: den äldsta). Provet efter en utläggning (U2) är en ny spelare med en session på under en minut: `korta`."""
from __future__ import annotations

import calendar
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import dotid, handelser

PAUS_S = 5 * 60                 # verklig tid mellan två besök i samma session
SHORT_S = 60                    # en kortare session är `korta`
GONE_S = 24 * 3600              # så här länge borta är en spelare borta (`sista`)

# hur ett besök eller en patrull slutar: nyckeln (utfallet, eller `skal` i raden `ut`) → orden i utskriften
WAYS = {
    "lost": "sänkt", "own_boat_sunk": "hemkallad, sänkt en egen båt", "neutral_sunk": "avbruten, sänkt ett civilt fartyg",
    "forced": "tvingad upp", "patrol_done": "patrullen klar", "patrol_end": "patrulltiden ute",
    "peace_broken": "hemkallad, bröt freden", "peace_shot": "hemkallad, sköt i fred", "nuclear": "kärnladdningen avfyrad",
    "nuclear_other": "epoken slut, kärnladdning", "epoch_over": "epoken slut",
    "quit": "avbruten av kaptenen", "transferred": "på väg till ett annat hav",
    "utloggad": "utloggad, båten kvar", "overksam": "borta från skärmen", "sparkad": "uttagen av servern",
    "lamnad": "lämnad för ett annat hav", "overgiven": "övergiven, platsen till en annan", "stangd": "servern stängdes",
    "epok": "havet började om",
}


@dataclass
class Visit:
    area: str
    who: str
    t0: float
    t1: float | None = None
    way: str = ""
    patrol: int | None = None           # speltid i patrullen när kaptenen gick
    dead: dict | None = None            # `Dotid.summary`
    open: bool = False                  # kaptenen är inne nu (utan `t1` och inte `open`: avbrutet, processen dog)


def _time(row: dict) -> float | None:
    try:
        return float(calendar.timegm(time.strptime(str(row.get("tid")), "%Y-%m-%dT%H:%M:%SZ")))
    except ValueError:
        return None


def _rows(root: Path) -> list[tuple[float, dict]]:
    out = [(t, r) for r in handelser.read(handelser.files(root)) if (t := _time(r)) is not None]
    out.sort(key=lambda x: x[0])            # stabil: inom samma sekund i filens ordning
    return out


def visits(rows: list[tuple[float, dict]]) -> list[Visit]:
    """Besöken, i den ordning de började. En rad `ut` från före S1 (utan `patrull`) saknar utfall och tid i patrullen:
    de fås ur `bat_sankt` och ur när båten togs första gången (`in` med `ny`), om raderna finns kvar. En rad från S1 utan
    `utfall` är en patrull som pågår, också när båten en gång sänkts (området startat om från en kopia).

    Ett besök utan `ut` pågår (`open`) om det är platsens och spelarens senaste och området inte börjat om sedan dess."""
    out: list[Visit] = []
    inside: dict[tuple, Visit] = {}         # (område, plats) → besöket som pågår
    began: dict[tuple, int] = {}            # (område, båtens id) → havets tid när den togs
    sunk: set[tuple] = set()
    fresh: dict[str, float] = {}            # området → när det senast började om (`epok`, `starta_om`)
    for t, r in rows:
        slag, area = r.get("slag"), r.get("omrade")
        seat, boat = (area, r.get("bat")), (area, r.get("id"))
        if slag in ("epok", "starta_om"):   # ett annat hav, eller en äldre kopia av det: samma id:n en gång till
            fresh[area] = t
            began = {k: v for k, v in began.items() if k[0] != area}
            sunk = {k for k in sunk if k[0] != area}
        elif slag == "bat_sankt":
            sunk.add(boat)
        elif slag == "in" and r.get("spelare"):
            if r.get("ny"):
                began[boat] = r.get("hav", 0)
            inside[seat] = v = Visit(area, r["spelare"], t)
            out.append(v)
        elif slag == "ut" and (v := inside.pop(seat, None)) is not None:
            v.t1 = t
            old = "patrull" not in r        # från före S1
            v.way = r.get("utfall") or ("lost" if old and boat in sunk else r.get("skal") or "utloggad")
            v.patrol = r["hav"] - began[boat] if old and boat in began and "hav" in r else r.get("patrull")
            v.dead = r.get("dotid")
    newest = {v.who: v for v in out}
    for v in inside.values():
        v.open = newest[v.who] is v and v.t0 >= fresh.get(v.area, v.t0)
    return out


def sessions(vs: list[Visit]) -> list[list[Visit]]:
    """Besöken per spelare i följd (`PAUS_S`)."""
    by = defaultdict(list)
    for v in vs:
        by[v.who].append(v)
    out = []
    for mine in by.values():
        run: list[Visit] = []
        for v in mine:
            if run and (run[-1].t1 is None or v.t0 - run[-1].t1 > PAUS_S):
                out.append(run)
                run = []
            run.append(v)
        out.append(run)
    return out


def _spread(xs: list[float]) -> dict:
    """Median och p90 i hela sekunder; None utan värden."""
    return {"median_s": round(dotid.percentile(xs, 50)), "p90_s": round(dotid.percentile(xs, 90))} if xs else \
        {"median_s": None, "p90_s": None}


def _ways(ends: list[tuple[str, int | None]]) -> dict:
    """[(sättet, tid i patrullen)] → per sätt antalet och tidpunkten i patrullen, vanligast först."""
    by = defaultdict(list)
    for way, t in ends:
        by[way].append(t)
    return {w: {"antal": len(ts), "patrull": _spread([t for t in ts if t is not None])}
            for w, ts in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0]))}


def _dead(vs: list[Visit]) -> dict:
    got = [v.dead for v in vs if v.dead]
    if not got:
        return {"besok": 0}
    out = {"besok": len(got)}
    for name, key in (("alla", "gaps"), ("utan_vikt", "gaps_strict")):
        st = dotid.stats(got, key)
        gaps = [g for s in got for g in s[key]]
        out[name] = {**_spread(gaps), "langsta_s": max(gaps, default=None), "andel_over_30_min": round(st["long"], 3),
                     "stunder_per_h": round(st["per_h"], 1)}
        out["jagad_andel"], out["speltid_h"] = round(st["busy"], 3), round(st["hours"], 1)
        out["handelser"] = st["counts"]
    return out


def _since(root: Path, area: str, rows: list[tuple[float, dict]], since: float) -> str | None:
    """Hur långt bak områdets siffror når: dess egen logg (inte lobbyns rader om det, den roteras för sig), eller
    gränsen `since`. Har området ingen egen logg: dess äldsta rad i de andra."""
    own = [t for r in handelser.read(handelser.files(root, area)) if (t := _time(r)) is not None]
    ts = own or [t for t, r in rows if r.get("omrade") == area]
    return handelser.stamp(max(min(ts), since)) if ts else None


def _numbers(rows: list[dict], vs: list[Visit], runs: list[list[Visit]], last: list[Visit]) -> dict:
    """Allt för ett område (eller alla): raderna, besöken, sessionerna som slutade där och de borta spelarnas sista besök."""
    crew, rows = [r for r in rows if r.get("medbat") or r["slag"] == "medbat"], \
        [r for r in rows if not r.get("medbat") and r["slag"] != "medbat"]       # medbåtarna för sig (M10.2)
    n = Counter(r["slag"] for r in rows)
    done = [r for r in runs if r[-1].t1 is not None]
    lengths = [r[-1].t1 - r[0].t0 for r in done]
    ended = [(r["utfall"], r.get("patrull")) for r in rows if r["slag"] == "slut" and r.get("utfall")] + \
        [(r["slag"], None) for r in rows if r["slag"] in ("lamnad", "overgiven")]
    sunk = [r for r in rows if r["slag"] == "sankt"]
    boats = [r for r in rows if r["slag"] == "bat_sankt" and r.get("spelare")]
    moves = [r for r in rows if r["slag"] == "omplacering"]
    votes = [r for r in moves if r.get("vad") == "utfall"]
    asked = [r for r in moves if r.get("vad") == "begaran"]
    return {
        "spelare": len({v.who for v in vs}), "besok": len(vs),
        "sessioner": {"antal": len(done), **_spread(lengths), "korta": sum(x < SHORT_S for x in lengths),
                      "utan_slut": len(runs) - len(done)},
        "slutar": _ways([(r[-1].way, r[-1].patrol) for r in done]),
        "sista": _ways([(v.way, v.patrol) for v in last]),
        "patruller": _ways(ended),
        "dotid": _dead(vs),
        "skott": n["skott"],
        "sankta": {"antal": len(sunk), "av_spelare": sum(bool(r.get("av")) for r in sunk),
                   "neutrala": sum(bool(r.get("neutralt")) for r in sunk)},
        "forluster": {"antal": len(boats), "av_egen_bat": sum(bool(r.get("av")) for r in boats),
                      "kaptenen_borta": sum(not r.get("adress") for r in boats)},
        "omplaceringar": {"begarda": sum(not r.get("nekad") for r in asked), "nekade": sum(bool(r.get("nekad")) for r in asked),
                          "bifallna": sum(bool(r.get("omplaceras")) for r in votes),
                          "fallna": sum(not r.get("omplaceras") for r in votes),
                          "utforda": sum(r.get("vad") == "utford" for r in moves)},
        "klockan_foll": n["fallen"],
        "medbatar": {"ute": sum(r.get("vad") == "in" for r in crew), "platsen_behovdes": sum(r.get("skal") == "plats" for r in crew),
                     **{k: sum(r["slag"] == slag for r in crew) for k, slag in
                        (("skott", "skott"), ("sankta", "sankt"), ("forlorade", "bat_sankt"))}},
    }


def _bans(rows: list[dict]) -> dict:
    """Spärrarna. Efter en omplacering har raden ett område; en annan `auto` är den som sänkt två egna båtar."""
    b = [r for r in rows if r["slag"] == "sparr"]
    n = Counter(r["slag"] for r in rows)
    return {"antal": len(b), "omplacering": sum(bool(r.get("auto") and r.get("omrade")) for r in b),
            "hemkallad": sum(bool(r.get("auto") and not r.get("omrade")) for r in b),
            "administratoren": sum(not r.get("auto") for r in b),
            "havda": n["sparr_hav"], "nekade_inpasseringar": n["nekad"], "sparkade": n["sparkad"]}


def collect(root: Path, area: str | None = None, days: float | None = None, now: float | None = None) -> dict:
    """Statistiken som JSON-bara tal: `alla` (eller bara området) och `omraden` per område."""
    now = time.time() if now is None else now
    rows = _rows(root)
    since = now - days * 86400 if days is not None else float("-inf")
    vs = visits(rows)                       # ur hela loggen: ett besök kan ha börjat före gränsen
    runs = sessions(vs)
    last = [r[-1] for r in {r[-1].who: r for r in runs}.values() if r[-1].t1 is not None and now - r[-1].t1 >= GONE_S]

    def inside(v: Visit) -> bool:
        return (v.open or (v.t0 if v.t1 is None else v.t1) >= since) and (area is None or v.area == area)
    vs, last = [v for v in vs if inside(v)], [v for v in last if inside(v)]
    runs = [r for r in runs if inside(r[-1])]
    use = [r for t, r in rows if t >= since and (area is None or r.get("omrade") == area)]
    keys = sorted({v.area for v in vs} | {r["omrade"] for r in use if r.get("omrade")})
    if area is not None:
        first = _since(root, area, rows, since)
    else:
        first = handelser.stamp(max(rows[0][0], since)) if rows else None
    return {
        "tid": handelser.stamp(now), "fran": first,
        "dygn": days, "omrade": area,
        "alla": {**_numbers(use, vs, runs, last), "sparrar": _bans(use)},
        "omraden": {k: {"fran": _since(root, k, rows, since),
                        **_numbers([r for r in use if r.get("omrade") == k], [v for v in vs if v.area == k],
                                   [r for r in runs if r[-1].area == k], [v for v in last if v.area == k])} for k in keys},
    }


# ---------------------------------------------------------------------- utskriften
def _dur(s: float | None) -> str:
    if s is None:
        return "–"
    if s < 90:
        return f"{s:.0f} s"
    m = round(s / 60)
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min" if h < 48 else f"{h // 24} dygn {h % 24} h"


def _med(d: dict) -> str:
    return f"median {_dur(d['median_s'])}, p90 {_dur(d['p90_s'])}"


def _pct(x: float) -> str:
    return f"{100 * x:.0f} %"


def _way_rows(title: str, ways: dict) -> list[str]:
    if not ways:
        return []
    return [f"  {title}:"] + [f"    {w['antal']:>4}  {WAYS.get(k, k):<34}" +
                              (f" i patrullen: {_med(w['patrull'])}" if w["patrull"]["median_s"] is not None else "")
                              for k, w in ways.items()]


def _block(name: str, n: dict) -> list[str]:
    s, d, k, f, o = n["sessioner"], n["dotid"], n["sankta"], n["forluster"], n["omplaceringar"]
    out = [name, f"  spelare {n['spelare']}, besök {n['besok']}",
           f"  sessioner {s['antal']}: {_med(s)}; {s['korta']} under en minut, {s['utan_slut']} utan slut (inne nu, eller avbrutna)"]
    out += _way_rows("sessionen slutar (speltid)", n["slutar"])
    out += _way_rows("sista gången, för dem som inte kommit tillbaka på ett dygn", n["sista"])
    out += _way_rows("patrullerna slutar", n["patruller"])
    if d["besok"]:
        for key, title in (("alla", "dötid"), ("utan_vikt", "utan rapporter av vikt")):
            g = d[key]
            out.append(f"  {title}: lucka {_med(g)}, längsta {_dur(g['langsta_s'])}; {_pct(g['andel_over_30_min'])} av tiden i "
                       f"luckor över 30 min")
        out.append(f"    ur {d['besok']} besök, {str(d['speltid_h']).replace('.', ',')} h speltid, jagad {_pct(d['jagad_andel'])}")
    else:
        out.append("  dötid: inget mätt")
    out.append(f"  skott {n['skott']}; sänkta fartyg {k['antal']} (av spelare {k['av_spelare']}, neutrala {k['neutrala']}); förlorade "
               f"båtar {f['antal']} (av en egen båt {f['av_egen_bat']}, med kaptenen borta {f['kaptenen_borta']})")
    out.append(f"  omplaceringar: begärda {o['begarda']}, nekade {o['nekade']}, bifallna {o['bifallna']}, fallna {o['fallna']}, "
               f"utförda {o['utforda']}")
    if n["klockan_foll"]:
        out.append(f"  havets klocka föll {n['klockan_foll']} gånger (var i koden: k114-admin logg --slag fallen)")
    if (m := n["medbatar"])["ute"]:
        out.append(f"  medbåtar (datorstyrda, inte i siffrorna ovan): ute {m['ute']}, skott {m['skott']}, sänkta fartyg {m['sankta']}, "
                   f"förlorade {m['forlorade']}, lämnade plats {m['platsen_behovdes']}")
    return out


def text(r: dict) -> str:
    if r["fran"] is None:
        return "Inga händelser."
    out = [f"Statistik {r['fran']} – {r['tid']}"]
    if r["omrade"] is None:
        out += _block("alla hav", r["alla"])
    b = r["alla"]["sparrar"]
    bans = (f"spärrar {b['antal']}: omplacering {b['omplacering']}, två egna båtar sänkta {b['hemkallad']}, administratören "
            f"{b['administratoren']}; hävda {b['havda']}, nekade inpasseringar {b['nekade_inpasseringar']}, "
            f"uttagna {b['sparkade']}")
    for key, n in r["omraden"].items():
        out += ["", *_block(key if r["omrade"] else f"{key} (från {n['fran']})", n)]
    return "\n".join([*out, "", bans])
