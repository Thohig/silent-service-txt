"""Kandidaten mot den utlagda versionen (ST6, 2026-12-25): larmen ur två körningar av provköraren med samma spel, slag för slag.

    … skytt.py haven läge=fullt frön=1-4 ut=ny.json              # kandidaten (samma argument åt båda)
    … skytt.py haven läge=fullt frön=1-4 mot=origin/main ut=ute.json      # den utlagda, med dagens botar och orakel
    … skytt.py haven ihop ny.json ute=ute.json                   # skillnaden; felkod 1 är rött, 2 att det inte går att jämföra

En ändring i spelet kastar om slumpen, så samma frö blir ett annat spel och enstaka larm byter plats av sig själva. Därför räknas
*lägen* (hav och frö: samma farvatten och samma jagare möter alla botarna, i fred som i krig, så tio larm där är ett fynd och inte tio),
och rött blir det bara av:

- ett larm som variationen aldrig ger (allt som inte står i `VARIES`: undantag, sanningens id:n, trasig text, reglerna för övergångarna)
  och som den utlagda har färre av, om så bara ett; ett annat undantag är ett annat slag (`sort_of`);
- fler förlorade båtar (teckentest över spelen som skiljer, per hav, per bot och tillsammans), och spel som slutar för tidigt utan utfall;
- spel som tydligt oftare slutar med ett annat utfall (`neutral_sunk`, `nuclear` …), utom de goda sluten när hem kallats (samma teckentest);
- ett uppdrag som förloras tydligt oftare, eller vars övergångar inte längre prövas (per uppdrag, skede och sätt: `tried_less`);
- ett slag som den utlagda inte har alls i minst `NEW` lägen;
- en fara utan råd (torped, sjunkbomb, jagare) som den utlagda inte har i minst `NEW_DANGER` lägen, eller fler än förut (`P_DANGER`);
- tydligt fler lägen än i den utlagda (`P`), eller så många fler spel att det inte är ett enda läge som går igen (`P_GAMES`: felet som
  bara finns i ett av haven), räknat per slag och för sig per par av råd.

Resten av skillnaden skrivs ut att läsa, och de kända fynden (`skytt.KNOWN`) för sig: de syns men ger aldrig rött. Gränserna är satta ur
samma version med olika frön (`falska`, siffrorna i `kalibrering/README.md`):

    … python kalibrering/jamforelse.py falska fil.json [frön per sida]     # hur ofta en version blir röd mot sig själv
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

# larmen som kommer och går med fröet: där räknas lägen. Allt annat är rött vid det första nya
VARIES = ("fara_utan_råd", "fiende_vid_inträdet", "grund_utan_varning", "låg_fart_kvar", "neutral_utan_varning", "oense_om_uppdraget",
          "råd_mot_varandra", "råd_omöjligt", "råd_vänds", "samma_råd", "skjutläge_för_djupt", "stilla", "säker_men_fel", "tjatar",
          "uppdrag_för_kort", "upprepar")
DANGER = "fara_utan_råd"
NEW, P = 5, 0.01
NEW_DANGER, P_DANGER = 3, 0.05
P_GAMES = 0.002                 # inget på nio spel, eller 5 på 21
P_LOST = 0.01
FEW_SEEDS = 3                   # med färre frön kan ett fel i ett enda hav inte bli rött: varningen skrivs ut
_REPORT = re.compile(r"\b[a-z]+\.[a-z_.]*[a-z_]")


def sort_of(a: dict) -> tuple[str, str]:
    """Slaget av ett larm: typen, och det som skiljer dem åt (paret av råd, rapporten, faran)."""
    from skytt import _pair
    typ, text = a["typ"], a["text"]
    if typ in ("råd_vänds", "råd_mot_varandra"):
        return typ, " > ".join(_pair(a))
    if typ == DANGER:
        return typ, text.split(",")[0].split()[-1]
    if typ in ("tjatar", "samma_råd", "upprepar", "råd_omöjligt", "gammal_rad", "gammalt_samband", "råd_om_slut", "text", "sanningsid"):
        m = _REPORT.search(text)
        return typ, m.group() if m else ""
    if typ == "undantag":                           # felets slag och raden i spelet
        where = [x for x in a.get("sammanhang", []) if x.strip().startswith("File ")]
        m = re.search(r'([^/"]+\.py)", line \d+, in (\S+)', where[-1]) if where else None
        return typ, text.split(":")[0].strip() + (f" {m.group(1)} {m.group(2)}" if m else "")
    if typ not in VARIES and typ != "annan_fortsättning":       # regeln med sina första ord, utan båtens namn och siffror
        words = re.sub(r"^OWN\d*: ", "", text).split()
        return typ, " ".join(w for w in words[:4] if not re.search(r"\d", w))
    return typ, ""


def game_of(r: dict) -> tuple[str, int]:
    """Läget: havet (eller uppdraget) och fröet. Skedet och boten hör inte dit."""
    return r["key"].split()[0], r["seed"]


def situations(rows: list[dict]) -> tuple[dict, dict, Counter]:
    """(slag → läge → spelen med larmet där, slag → ett exempel, de kända fynden → antal). Slaget står också utan sitt par: (typ, None)."""
    from skytt import known
    where, example, old = defaultdict(lambda: defaultdict(set)), {}, Counter()
    for r in rows:
        for a in r["larm"]:
            if (why := known(a)) is not None:
                old[why] += 1
                continue
            typ, detail = sort_of(a)
            for k in {(typ, None), (typ, detail)} if detail else {(typ, None)}:
                where[k][game_of(r)].add("över" if r.get("över") else r["key"])        # grenarna ur en stam delar larmen: ett spel
                example.setdefault(k, f"{r['key']} {r['seed']} {a['klocka']}: {a['text']}")
    return where, example, old


def chance(new: int, old: int) -> float:
    """Så ofta blir minst `new` av de `new + old` lägena den nyas av ren slump, när versionerna är lika."""
    n = new + old
    return sum(comb(n, i) for i in range(new, n + 1)) / 2 ** n


def verdict(kind: tuple[str, str | None], new: int, old: int, games: tuple[int, int] = (0, 0)) -> str | None:
    """Varför slaget är rött, eller None. `new`, `old`: lägena, `games`: spelen."""
    typ, p = kind[0], chance(new, old)
    if typ not in VARIES:
        if new <= old and games[0] <= games[1]:
            return None
        return "nytt slag, som variationen aldrig ger" if not old else "fler än i den utlagda, och variationen ger det aldrig"
    if games[0] > games[1] and chance(*games) < P_GAMES:
        return f"tydligt fler spel ({games[0]} mot {games[1]})"
    if new <= old:
        return None
    danger = typ == DANGER
    if not old and new >= (NEW_DANGER if danger else NEW):
        return "ny fara utan råd" if danger else "nytt slag"
    if p < (P_DANGER if danger else P):
        return f"tydligt fler (p {p:.3f})".replace(".", ",")
    return None


def _by_game(rows: list[dict]) -> dict[tuple, dict]:
    return {(r["key"], r["seed"]): r for r in rows if not r.get("över") and "med" not in r and not r.get("ej_givet")}


def outcomes(new: list[dict], old: list[dict], hit=None) -> list[tuple[str, int, int, int, int, float]]:
    """(hav, bot eller "alla", spelen, förlorade nu, förut, bara i den nya, sannolikheten att det är slump): samma spel mot samma spel.
    `hit(rad)`: vad som räknas i stället för förlusten."""
    if hit is None:
        from skytt import lost as hit
    a, b = _by_game(new), _by_game(old)
    groups = defaultdict(list)
    for k in a.keys() & b.keys():
        now, was = (hit(x[k]) for x in (a, b))
        area, bot = k[0].split()[0], k[0].split()[-1]
        for g in (f"havet {area}", f"boten {bot}", "alla"):
            groups[g].append((now, was))
    from overgangar import tried
    walks = [defaultdict(bool), defaultdict(bool)]                  # övergångarna: ett uppdrag och frö är ett spel, som i larmen
    for rows, got in ((new, walks[0]), (old, walks[1])):
        for r in rows:
            if tried(r):
                got[r["key"].split()[0], r["seed"]] |= hit(r)
    if both := walks[0].keys() & walks[1].keys():
        groups["övergångarna"] = [(walks[0][k], walks[1][k]) for k in both]
    out = []
    for g, xs in sorted(groups.items()):
        worse, better = sum(n and not w for n, w in xs), sum(w and not n for n, w in xs)
        out.append((g, len(xs), sum(n for n, _ in xs), sum(w for _, w in xs), worse, chance(worse, better)))
    return out


def endings(rows: list[dict]) -> Counter:
    """Utfall → antal spel. Ett rum med två båtar räknas i båda båtarnas utfall."""
    from overgangar import tried
    from skytt import outs_of
    return Counter(x for r in rows if "med" not in r and not r.get("ej_givet") and (tried(r) or not r.get("över")) for x in outs_of(r))


def ended(new: list[dict], old: list[dict]) -> list[tuple]:
    """Det röda om de andra utfallen: spelen som slutar med det tydligt oftare. Förlusterna räknas för sig, och kraschen är ett larm."""
    from sim.facit import GOOD_ENDS
    from skytt import HOME, LOST, outs_of
    red = []
    for x in sorted({*endings(new)} - {"pågår", "undantag", *LOST}):
        def hit(r, x=x) -> bool:
            home = HOME in r["key"].split() and x in (*GOOD_ENDS, "patrol_end")      # hemkallade: då ska de hem
            return x in outs_of(r) and not home
        red += [(("slutar_oftare", f"{x}, {g}"), now, was, f"fler spel slutar så (p {p:.4f})".replace(".", ","),
                 f"{worse} av {n} spel bara i den nya") for g, n, now, was, worse, p in outcomes(new, old, hit) if now > was and p < P_LOST]
    return red


def played(new: list[dict], old: list[dict]) -> list[tuple]:
    """Det röda om utfallen: fler förlorade båtar, och spel som slutade i förtid utan utfall (ett spel som pågår ska ha gått tiden ut)."""
    from skytt import outs_of
    red = [(("förlorade_båtar", g), now, was, f"fler förlorade (p {p:.4f})".replace(".", ","), f"{worse} av {n} spel bara i den nya")
           for g, n, now, was, worse, p in outcomes(new, old) if now > was and p < P_LOST]
    a, b = _by_game(new), _by_game(old)
    going = lambda r: "pågår" in outs_of(r)       # noqa: E731
    short = [k for k in a.keys() & b.keys() if going(a[k]) and going(b[k]) and a[k]["mins"] < 0.9 * b[k]["mins"] - 1]
    if short:
        k = min(short)
        red.append((("spelet_slutar_i_förtid", None), len(short), 0, "spel som pågår men inte gått tiden ut",
                    f"{k[0]} {k[1]}: {a[k]['mins']} min mot {b[k]['mins']}"))
    return red


def _tried(rows: list[dict]) -> dict[str, Counter]:
    """Prövade övergångar per uppdrag, per uppdrag och skede, och per sätt."""
    from overgangar import tried
    by = {"uppdraget": Counter(), "skedet": Counter(), "sättet": Counter()}
    for r in rows:
        if tried(r):
            kind, _, _, step, way = r["key"].split()
            by["uppdraget"][kind] += 1
            by["skedet"][f"{kind} {step}"] += 1
            by["sättet"][way] += 1
    return by


def tried_less(new: list[dict], old: list[dict]) -> list[tuple]:
    """Övergångarna som försvunnit: mindre än hälften kvar av minst fyra. Ett skede som nås på något frö i den utlagda och inget nu räknas
    bara från fyra prov och uppåt: att nå fram är delvis tur."""
    a, b = _tried(new), _tried(old)
    return [((f"{what}_prövas_mindre", k), a[what][k], m, "övergångarna prövas inte längre", k) for what in b for k, m in b[what].items()
            if m >= 4 and a[what][k] < m / 2]


def tasks(new: list[dict], old: list[dict]) -> list[tuple]:
    """Det som inte är larm: båtarna förlorade med uppdraget, och uppdragen som inte längre prövas."""
    out = []

    def count(rows, test) -> Counter:
        return Counter(r["key"] for r in rows if test(r))
    lost, lost_old = (count(rows, lambda r: r.get("med")) for rows in (new, old))
    for k, n in lost.items():
        if n > lost_old[k] and chance(n, lost_old[k]) < P:
            out.append((("uppdraget_förlorar", k), n, lost_old[k], "förlorar tydligt oftare med uppdraget", k))
    given, given_old = (count(rows, lambda r: "med" in r) for rows in (new, old))
    for k, m in given_old.items():
        if m >= 4 and given[k] < m / 2:
            out.append((("uppdraget_ges_inte", k), given[k], m, "staben kan sällan ge det nu", k))
    return out + tried_less(new, old)


def compare(new: list[dict], old: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """(det röda, resten av skillnaden): (slag, lägen nu, lägen i den utlagda, varför, exempel)."""
    (a, ex, _), (b, ex_old, _) = situations(new), situations(old)

    def games(places) -> int:
        return sum(map(len, places.values()))
    red, rest = played(new, old) + ended(new, old) + tasks(new, old), []
    for k in sorted({*a, *b}, key=lambda k: (k[0], k[1] or "")):
        x, y = a.get(k, {}), b.get(k, {})
        n, m = len(x), len(y)
        if why := verdict(k, n, m, (games(x), games(y))):
            red.append((k, n, m, why, ex[k]))
        elif x != y:
            rest.append((k, n, m, "", ex.get(k) or ex_old[k]))
    return red, rest


def mismatch(new: list[dict], old: list[dict]) -> str | None:
    """Varför körningarna inte går att jämföra: inte samma spel, eller tomma."""
    if not new or not old:
        return "den ena körningen är tom"
    # raderna i övergångarna beror på vilka skeden uppdraget nådde: där räcker samma uppdrag
    a, b = ({(" ".join(r["key"].split()[:3]), r["seed"]) for r in rows} for rows in (new, old))
    if a != b:
        some = ", ".join(f"{k} {s}" for k, s in sorted(a ^ b)[:4])
        return f"inte samma spel: {len(a - b)} bara i den nya, {len(b - a)} bara i den utlagda ({some} …)"
    n, m = (Counter((r["key"], r["seed"]) for r in rows if not r.get("över")) for rows in (new, old))
    if n != m:
        return "inte lika många spel av varje slag (samma fil två gånger?)"
    place = lambda r: (" ".join(r["key"].split()[:3]), r["seed"])       # noqa: E731
    crashed = {place(r) for r in (*new, *old) if r["out"] == "undantag"}     # aldrig spelat i den ena: ett larm där, inga timmar att jämföra
    hours = [sum(r["mins"] for r in rows if place(r) not in crashed) / 60 for rows in (new, old)]
    if not 0.75 <= (hours[0] + 1) / (hours[1] + 1) <= 1.33:
        return f"{hours[0]:.0f} speltimmar mot {hours[1]:.0f}: samma argument åt båda, eller något som bryter spelen"
    return None


def report(new: list[dict], old: list[dict]) -> int:
    """Skriver skillnaden. Svarar felkoden: 0 grönt, 1 rött, 2 går inte att jämföra."""
    if why := mismatch(new, old):
        print(f"\n## mot den utlagda: går inte att jämföra, {why}")
        return 2
    red, rest = compare(new, old)
    rest.sort(key=lambda x: x[0][0] in VARIES)              # det variationen aldrig ger står överst
    fresh = [x for x in rest if x[0][0] == DANGER and x[1] > x[2]]
    rest = [x for x in rest if x not in fresh]
    print(f"\n## mot den utlagda, {len(new)} spel mot {len(old)} (lägen: nu mot förut)")

    def row(k, n, m, why, example):
        print(f"   {n:4} mot {m:<4} {k[0]}{' ' + k[1] if k[1] else ''}{': ' + why if why else ''}")
        return example
    seeds = {r["seed"] for r in new if not r.get("över")} or {r["seed"] for r in new}
    if len(seeds) < FEW_SEEDS:
        print(f"## VARNING: bara {len(seeds)} frön. Ett fel som finns i ett enda hav, eller hos en enda bot, kan inte bli rött. Kör frön=1-4.")
    for x in red:
        print(f"## rött {x[0][0]}: {x[3]}")
        print(f"        {row(*x)[:230]}")
    if fresh:
        print("\n## LÄS: fler faror utan råd än i den utlagda, men för få för att vara säkra (ger inte rött)")
        for x in fresh:
            print(f"        {row(*x)[:230]}")
    print("\n## förlorade båtar, samma spel (nu mot förut)")
    for g, n, now, was, _, _ in outcomes(new, old):
        print(f"   {now:4} mot {was:<4} av {n:<4} {g}")
    ends = endings(new), endings(old)
    print("\n## utfallen (nu mot förut)")
    for x in sorted({*ends[0], *ends[1]}):
        print(f"   {ends[0][x]:4} mot {ends[1][x]:<4} {x}")
    b = _tried(new), _tried(old)
    if b[0]["sättet"] or b[1]["sättet"]:
        print("\n## prövade övergångar (nu mot förut)")
        for k in sorted({*b[0]["uppdraget"], *b[1]["uppdraget"]}):
            print(f"   {b[0]['uppdraget'][k]:4} mot {b[1]['uppdraget'][k]:<4} {k}")
    if rest:
        print("\n## inom variationen (läs, ger inte rött)")
        for x in rest:
            row(*x)
    known_new, known_old = situations(new)[2], situations(old)[2]
    if known_new or known_old:
        print("\n## kända fynd (ger inte rött)")
        for why in sorted({*known_new, *known_old}):
            print(f"   {known_new[why]:4} mot {known_old[why]:<4} {why}")
    print(f"\n{'RÖTT' if red else 'GRÖNT'} mot den utlagda: {len(red)} slag över gränsen")
    return 1 if red else 0


def false_reds(rows: list[dict], k: int) -> tuple[int, int, Counter]:
    """En version mot sig själv: `k` frön mot `k` andra, alla sätt (högst 600). (röda, jämförelser, slagen som blev röda)."""
    seeds, n, red, why = sorted({r["seed"] for r in rows}), 0, 0, Counter()
    order = lambda rs, chosen: [{**r, "seed": chosen.index(r["seed"])} for r in rs if r["seed"] in chosen]       # noqa: E731
    ways = [(a, b) for a in itertools.combinations(seeds, k) for b in itertools.combinations([s for s in seeds if s not in a], k)]
    for a, b in ways[::max(1, len(ways) // 600)]:
        got, _ = compare(order(rows, a), order(rows, b))
        n, red = n + 1, red + bool(got)
        why.update({x[0][0] for x in got})
    return red, n, why


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] != "falska":
        raise SystemExit(__doc__)
    rows = json.loads(Path(argv[1]).read_text())["rows"]
    seeds = len({r["seed"] for r in rows})
    for k in [int(argv[2])] if len(argv) > 2 else range(1, seeds // 2 + 1):
        red, n, why = false_reds(rows, k)
        print(f"{k} frön mot {k} andra: {red} av {n} jämförelser röda ({100 * red / n:.0f} %) {dict(why.most_common(5))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
