"""Kandidaten mot den utlagda versionen (ST6, 2026-12-25): larmen ur två körningar av provköraren med samma spel, slag för slag.

    … skytt.py haven läge=fullt ut=ny.json                       # kandidaten (samma argument åt båda)
    … skytt.py haven läge=fullt mot=origin/main ut=ute.json      # den utlagda, med dagens botar och orakel
    … skytt.py haven ihop ny.json ute=ute.json                   # skillnaden; felkod 1 är rött, 2 att det inte går att jämföra

En ändring i spelet kastar om slumpen, så samma frö blir ett annat spel och enstaka larm byter plats av sig själva. Därför räknas
*lägen* (hav och frö: samma farvatten och samma jagare möter alla botarna, i fred som i krig, så tio larm där är ett fynd och inte tio),
och rött blir det bara av:

- ett larm som variationen aldrig ger (allt som inte står i `VARIES`: undantag, sanningens id:n, trasig text, reglerna för övergångarna)
  och som den utlagda inte har, om så bara en gång; ett annat undantag är ett annat slag (`sort_of`);
- ett uppdrag som förloras tydligt oftare, eller som inte längre går att ge eller nå med övergångarna;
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
                where[k][game_of(r)].add(r["key"])
                example.setdefault(k, f"{r['key']} {r['seed']} {a['klocka']}: {a['text']}")
    return where, example, old


def chance(new: int, old: int) -> float:
    """Så ofta blir minst `new` av de `new + old` lägena den nyas av ren slump, när versionerna är lika."""
    n = new + old
    return sum(comb(n, i) for i in range(new, n + 1)) / 2 ** n


def verdict(kind: tuple[str, str | None], new: int, old: int, games: tuple[int, int] = (0, 0)) -> str | None:
    """Varför slaget är rött, eller None. `new`, `old`: lägena, `games`: spelen."""
    typ, p = kind[0], chance(new, old)
    if games[0] > games[1] and typ in VARIES and chance(*games) < P_GAMES:
        return f"tydligt fler spel ({games[0]} mot {games[1]})"
    if new <= old:
        return None
    if typ not in VARIES:
        return "nytt slag, som variationen aldrig ger" if not old else "fler än i den utlagda" if p < P else None
    danger = typ == DANGER
    if not old and new >= (NEW_DANGER if danger else NEW):
        return "ny fara utan råd" if danger else "nytt slag"
    if p < (P_DANGER if danger else P):
        return f"tydligt fler (p {p:.3f})".replace(".", ",")
    return None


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
    # övergångarna: uppdraget, och varje skede av det
    reached = [Counter(w for r in rows if r.get("över") and "saknas" not in r and not r["key"].endswith("stammen")
                       for w in (r["key"].split()[0],)) for rows in (new, old)]
    for k, m in reached[1].items():
        if not reached[0][k]:
            out.append((("övergången_prövas_inte", k), 0, m, "inget skede av uppdraget nås längre", k))
    return out


def compare(new: list[dict], old: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """(det röda, resten av skillnaden): (slag, lägen nu, lägen i den utlagda, varför, exempel)."""
    (a, ex, _), (b, ex_old, _) = situations(new), situations(old)

    def games(places) -> int:
        return sum(map(len, places.values()))
    red, rest = tasks(new, old), []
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
    hours = [sum(r["mins"] for r in rows) / 60 for rows in (new, old)]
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
    print(f"\n## mot den utlagda, {len(new)} spel mot {len(old)} (lägen: nu mot förut)")

    def row(k, n, m, why, example):
        print(f"   {n:4} mot {m:<4} {k[0]}{' ' + k[1] if k[1] else ''}{': ' + why if why else ''}")
        return example
    for x in red:
        print(f"## rött {x[0][0]}: {x[3]}")
        print(f"        {row(*x)[:230]}")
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
    ways = [(a, b) for a in itertools.combinations(seeds, k) for b in itertools.combinations([s for s in seeds if s not in a], k)]
    for a, b in ways[::max(1, len(ways) // 600)]:
        got, _ = compare([r for r in rows if r["seed"] in a], [r for r in rows if r["seed"] in b])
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
