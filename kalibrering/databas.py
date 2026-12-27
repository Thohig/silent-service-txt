"""Mätdatabasen (MD1, 2026-12-27): botarnas spel ur provköraren för haven (`skytt.py haven`), en rad per spel, i en enda fil.

Filen är huvudmappens `.matning/matdatabas.sqlite3`: den versionshanteras inte, och alla arbetskopior delar den. `K114_MATDATABAS=<fil>` väljer
en annan, `K114_MATDATABAS=av` stänger av. Bara botarnas spel, aldrig något om spelare. Bara standardbiblioteket.

    python3 kalibrering/databas.py bas                                    # vad som finns
    … databas.py larm <typ> [text=…] [hav=…] [plats=…]                    # när larmet först syntes, och i vilka spel (början av typen räcker)
    … databas.py förluster [hav=…] [skede=…] [bot=…] [version=…] [plats=…]     # per hav och version, med 95 % intervall
    … databas.py jämför <version> <version> [hav=…] [plats=…] [längd=3]    # samma spel i båda: vad skiljer
    … databas.py skriv <version> <fil.json> [som=ny.json] [plats=…] [längd=3]     # raderna till `skytt.py haven ihop ny.json ute=fil.json`
    … databas.py läs <fil.json> … commit=<sha|okänd> [plats=mac|linux] [läge=snabbt|fullt] [timmar=3] [regler=<sha>] [namn=…]
    … databas.py natt [dagar=3]                                           # provkörarens nattkörningar från GitHub (delarna sparas fjorton dygn)

`matning_ci.py haven` och `skytt.py haven` med `ut=` eller `mot=` lägger in sina spel själva (`spara`), aldrig i Actions.

Versionen är commiten; var spelet eller verktygen ändrade i arbetsträdet står `+` och ett tal ur ändringarna efter. `regler` är versionen som
oraklet och botarna kom från (en annan än spelets med `mot=`). Mac och Linux skiljer sig i sista decimalen, och ett längre spel är ett annat
spel: platser och längder jämförs aldrig med varandra. Samma spel, version, regler, plats och längd ska ge samma rad. Gör den inte det sparas
båda, den nya som `variant` 2, och det sägs till.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = "K114_MATDATABAS"
WAIT_S = 10                                 # så länge väntar en skrivning på en annan arbetskopia
# uppdragen mot utan uppdrag: nyckeln har inget hav (`skytt.TASKS`, `tests/test_databas.py` jämför)
PAIRS = {"svansen": "norska", "duell": "norska", "inspelning": "clyde", "fyrar": "clyde", "frakt": "karibien", "linjen": "karibien",
         "jagad": "karibien", "råken": "nord3"}
LOST = ("lost", "sunk", "grounded", "crushed")      # `skytt.LOST`
HOURS = {"snabbt": 3.0, "fullt": 6.0}               # `skytt.sea_plan`
PAIR_HOURS = 4.0
FEW_GAMES, FEW_SEEDS = 100, 4               # färre spel eller frön: varningen (32 spel utan förlust kan ändå vara 11 %)
GAME = ("sim", "server", "kalibrering", "uv.lock")
RULES = tuple(f"kalibrering/{x}.py" for x in ("orakel", "varldsorakel", "overgangar", "skytt"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS spel (id INTEGER PRIMARY KEY, version TEXT NOT NULL, datum TEXT NOT NULL, regler TEXT NOT NULL, nyckel TEXT NOT NULL,
  hav TEXT NOT NULL, skede TEXT NOT NULL, bot TEXT NOT NULL, uppdrag TEXT NOT NULL, frö INTEGER NOT NULL, utfall TEXT NOT NULL, minuter INTEGER NOT NULL,
  längd TEXT NOT NULL, läge TEXT NOT NULL, plats TEXT NOT NULL, körning TEXT NOT NULL, inlagd TEXT NOT NULL, variant INTEGER NOT NULL, rad TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS samma ON spel (version, nyckel, frö);
CREATE TABLE IF NOT EXISTS larm (spel INTEGER NOT NULL REFERENCES spel, typ TEXT NOT NULL, klocka TEXT NOT NULL, text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS typen ON larm (typ);
"""


class Fel(Exception):
    """Något går inte att göra, med skälet i klartext."""


def git(*args: str, root: Path = ROOT) -> str | None:
    """Svaret, None när git säger nej."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def path_of() -> Path | None:
    """Filen; None: avstängd."""
    if given := os.environ.get(ENV):
        return None if given == "av" else Path(given)
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return (Path(common).parent if common else ROOT) / ".matning" / "matdatabas.sqlite3"


def connect() -> sqlite3.Connection:
    path = path_of()
    if path is None:
        raise Fel(f"avstängd ({ENV}=av)")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=WAIT_S)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


# ---------------------------------------------------------------------- att lägga in

def here() -> str:
    return "mac" if sys.platform == "darwin" else "linux" if sys.platform.startswith("linux") else sys.platform


def version(root: Path = ROOT) -> str:
    """Arbetsträdets version, "" när den inte går att få. Tas före mätningen: filerna kan ändras medan den går."""
    head = git("rev-parse", "HEAD", root=root)
    changed = git("diff", "--name-only", "-z", "HEAD", "--", *GAME, root=root)
    new = git("ls-files", "-z", "--others", "--exclude-standard", "--", "sim", "server", root=root)
    if head is None or changed is None or new is None:
        return ""
    paths = sorted({p for p in (changed + "\0" + new).split("\0") if p and not p.endswith(".md")})
    if not paths:
        return head
    h = hashlib.sha256()
    for p in paths:
        f = root / p
        h.update(p.encode() + b"\0" + (f.read_bytes() if f.is_file() else b"") + b"\0")
    return f"{head}+{h.hexdigest()[:8]}"


def date_of(v: str) -> str:
    """Commitens datum i UTC, "" när commiten inte finns här."""
    s = git("show", "-s", "--format=%ct", v.split("+")[0]) if v else None
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(s))) if s else ""


def split(row: dict) -> tuple[str, str, str, str]:
    """(hav, skede, bot, uppdrag) ur radens nyckel. Övergångarna (`overgangar.py`) har uppdraget, havet och skedet, och ingen bot."""
    w = row["key"].split()
    if row.get("över"):
        return w[1], w[2], "", w[0]
    return (PAIRS[w[0]], w[1], w[2], w[0]) if w[0] in PAIRS else (w[0], w[1], w[2], "")


def is_sea(row: dict) -> bool:
    """En rad ur `skytt.py haven`? Världspatrullens mätningar (`varld.py`) har också `rows`, men andra."""
    return isinstance(row.get("key"), str) and len(row["key"].split()) >= 3 and {"seed", "out", "larm"} <= set(row)


def lengths(rows: list[dict], hours: float | None, mode: str) -> list[str]:
    """Hur långt varje spel skulle vara. Ett spel som pågick till slutet visar det: säger argumenten något annat är det fel fil. Uppdragen
    har sin egen längd: fyra timmar bredvid havens spel (`skytt.sea_plan`), annars det man bad om."""
    whole = [r for r in rows if not r.get("över") and not any(a["typ"] in ("undantag", "havet_står") for a in r["larm"])]
    pairs, alone = [r for r in whole if split(r)[3] and "med" in r], all(split(r)[3] and not r.get("över") for r in rows)
    ran = Counter(r["mins"] / (120 if r["key"].endswith(" borta") else 60) for r in whole if r["out"] == "pågår" and not split(r)[3])
    # sidorna där båten klarade sig; äldre rader har bara summan. En ensam sida kan ha slutat i förtid
    sides = Counter(m / 60 for r in pairs for m in (
        [m for m, sunk in ((r["mins_med"], r["med"]), (r["mins"] - r["mins_med"], r["utan"])) if not sunk] if "mins_med" in r
        else [r["mins"] / 2] * 2 if not r["med"] and not r["utan"] else []))
    seen = ran.most_common(1)[0][0] if ran else None
    pair = next((h for h, n in sides.most_common(1) if n > 1), None)
    told = hours or HOURS.get(mode)
    for a, b in ((seen, told), (pair, hours if alone else None)):
        if a and b and abs(a - b) > 0.02:
            raise Fel(f"spelen är {a:g} timmar långa, inte {b:g}".replace(".", ","))
    pair = pair or (hours or (PAIR_HOURS if mode else None) if alone else PAIR_HOURS)
    word = lambda h: f"{h:g} h".replace(".", ",") if h else "okänd"       # noqa: E731
    return ["egen" if r.get("över") else word(pair) if split(r)[3] else word(told or seen) for r in rows]


def _content(row: dict) -> str:
    """Det som ska vara lika när samma spel spelas om. Inte sammanhanget: ett undantag har filernas platser där."""
    larm = [{k: v for k, v in a.items() if k != "sammanhang"} for a in row["larm"]]
    return json.dumps({**{k: v for k, v in row.items() if k != "facit"}, "larm": larm}, sort_keys=True, ensure_ascii=False)


def add(db: sqlite3.Connection, rows: list[dict], *, commit: str, plats: str, körning: str, regler: str = "", läge: str = "",
        timmar: float | str | None = None, datum: str = "") -> Counter:
    """Lägger in spelen. Svarar hur många som var nya, redan fanns, avvek (samma spel, annat innehåll) och har okänd längd."""
    if plats not in ("mac", "linux"):
        raise Fel(f"plats {plats!r}: mac eller linux")
    rows = json.loads(json.dumps(rows, ensure_ascii=False, default=str))        # som i filen
    if bad := sum(not is_sea(r) for r in rows):
        raise Fel(f"{bad} av {len(rows)} rader är inte ur skytt.py haven")
    long = lengths(rows, float(timmar) if timmar else None, läge)
    regler, datum, now, n = regler or commit, date_of(commit) or datum, time.strftime("%Y-%m-%d %H:%M", time.gmtime()), Counter()
    if blind := long.count("okänd"):
        n["okänd"] = blind
    db.execute("BEGIN IMMEDIATE")
    with db:
        for r, längd in zip(rows, long):
            same = db.execute("SELECT id, rad FROM spel WHERE version=? AND nyckel=? AND frö=? AND regler=? AND plats=? AND längd=?"
                              + ("" if commit else " AND körning=?") + " ORDER BY variant",
                              (commit, r["key"], r["seed"], regler, plats, längd) + (() if commit else (körning,))).fetchall()
            for s in same:
                old = json.loads(s["rad"])
                if _content(old) == _content(r) and ("facit" not in old or "facit" not in r or old["facit"] == r["facit"]):
                    n["fanns"] += 1
                    if "facit" in r and "facit" not in old:
                        db.execute("UPDATE spel SET rad=? WHERE id=?", (json.dumps(r, ensure_ascii=False), s["id"]))
                    break
            else:
                n["avvek" if same else "nya"] += 1
                hav, skede, bot, uppdrag = split(r)
                i = db.execute(f"INSERT INTO spel VALUES (NULL{', ?' * 18})", (
                    commit, datum, regler, r["key"], hav, skede, bot, uppdrag, r["seed"], r["out"], r.get("mins", 0), längd, läge, plats, körning, now,
                    len(same) + 1, json.dumps(r, ensure_ascii=False))).lastrowid
                db.executemany("INSERT INTO larm VALUES (?, ?, ?, ?)", [(i, a["typ"], a["klocka"], a["text"]) for a in r["larm"]])
    return n


def told(n: Counter, körning: str) -> str:
    text = f"mätdatabasen: {körning}: {n['nya']} nya spel" + (f", {n['fanns']} fanns redan" if n["fanns"] else "")
    if n["okänd"]:
        text += f"\n  VARNING: längden syns inte för {n['okänd']} spel, och då går de inte att jämföra: säg läge= eller timmar="
    return text + (f"\n  VARNING: {n['avvek']} spel gick annorlunda än förra gången med samma version och regler (inte deterministiskt): "
                   "båda är sparade" if n["avvek"] else "")


def spara(rows: list[dict] | Path, **meta) -> None:
    """Från mätskripten: lägger in, och fäller aldrig mätningen. Gör inget i Actions."""
    if os.environ.get("GITHUB_ACTIONS") or os.environ.get(ENV) == "av":
        return
    try:
        if isinstance(rows, Path):
            rows = json.loads(rows.read_text())["rows"]
        db = connect()
        try:
            text = told(add(db, rows, **meta), meta["körning"])
        finally:
            db.close()
    except Exception as e:                  # trasig, låst, full disk: mätningen är viktigare
        text = f"mätdatabasen: spelen kom inte in ({e or type(e).__name__}); mätningen är hel, läs in filen senare med databas.py läs"
    print(text, file=sys.stderr)


def read(names: list[str], o: dict) -> int:
    """`läs`: filer för hand. Filer med annat än havens spel hoppas över."""
    if not (given := o.get("commit")):
        raise Fel("commit=<sha> behövs, eller commit=okänd när den inte går att belägga")
    commit = "" if given == "okänd" else full(given)
    regler, db, bad = full(o["regler"]) if o.get("regler") else "", connect(), 0
    for name in names:
        f = Path(name).resolve()
        try:
            d = json.loads(f.read_text())
            rows = d.get("rows") if isinstance(d, dict) else None
            if not rows or not is_sea(rows[0]):
                print(f"{name}: inte havens spel, hoppas över")
                continue
            plats = o.get("plats") or d.get("plats")
            if not plats:
                raise Fel("säg plats=mac eller plats=linux (Actions)")
            if d.get("plats", plats) != plats:
                raise Fel(f"filen är spelad på {d['plats']}")
            körning = o.get("namn") or (f.parent.name if f.stem == "alla" else f.stem)
            print(told(add(db, rows, commit=commit, regler=regler, plats=plats, läge=o.get("läge", ""), timmar=o.get("timmar"), körning=körning), körning))
        except (Fel, OSError, ValueError, KeyError) as e:
            bad += 1
            print(f"{name}: kom inte in: {e}")
    return 1 if bad else 0


def full(rev: str) -> str:
    sha = git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if sha is None and not re.fullmatch(r"[0-9a-f]{40}", rev):
        raise Fel(f"commiten {rev} finns inte här")
    return sha or rev


def gh(*args: str) -> str:
    try:
        r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True)
    except OSError as e:
        raise Fel(f"gh: {e}") from None
    if r.returncode:
        raise Fel(f"gh {' '.join(args[:2])}: {r.stderr.strip()[:200]}")
    return r.stdout


def nights(days: float) -> int:
    """`natt`: provkörarens nattkörningar (fullt läge på main). Delarna (`del-*`) hämtas till en ny tom mapp, som tas bort efteråt."""
    db, bad = connect(), 0
    runs = json.loads(gh("run", "list", "--workflow", "provkorare.yml", "--event", "schedule", "--branch", "main", "--limit", "20",
                         "--json", "databaseId,headSha,createdAt,status"))
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
    runs = [r for r in runs if r["createdAt"] >= since and r["status"] == "completed"]
    if not runs:
        print("inga färdiga nattkörningar")
    for r in runs:
        name, sha = f"natt-{r['databaseId']}", r["headSha"]
        try:
            jobs = json.loads(gh("run", "view", str(r["databaseId"]), "--json", "jobs"))["jobs"]
            wanted = sum(j["name"].startswith("spel") for j in jobs)
            with tempfile.TemporaryDirectory(prefix=f"{name}-", dir=path_of().parent) as tmp:
                gh("run", "download", str(r["databaseId"]), "--pattern", "del-*", "--dir", tmp)
                files = sorted(Path(tmp).rglob("*.json"))
                rows = [x for f in files for x in json.loads(f.read_text())["rows"]]
            when = date_of(sha) or r["createdAt"][:16].replace("T", " ")       # commiten kan saknas här tills nästa git fetch
            print(told(add(db, rows, commit=sha, plats="linux", läge="fullt", körning=name, datum=when), f"{name} ({short(sha)})"))
            if len(files) < wanted:
                bad += 1
                print(f"  VARNING: {len(files)} av {wanted} delar kom fram")
        except (Fel, OSError, ValueError, KeyError) as e:
            bad += 1
            print(f"{name} ({short(sha)}): kom inte in: {e}")
    return 1 if bad else 0


# ---------------------------------------------------------------------- frågorna

def short(v: str) -> str:
    return "okänd" if not v else v[:8] + v[40:]


def find(db: sqlite3.Connection, word: str) -> str:
    """Versionen i basen: början av commiten, eller en gren eller tagg."""
    have = [r[0] for r in db.execute("SELECT DISTINCT version FROM spel WHERE version != ''")]
    hits = [v for v in have if v.startswith(word) or short(v) == word]
    if not hits and (sha := git("rev-parse", "--verify", "--quiet", f"{word}^{{commit}}")):
        hits = [v for v in have if v.startswith(sha)]
    clean = [v for v in hits if "+" not in v]
    if len(hits) > 1 and len(clean) != 1:
        raise Fel(f"{word} kan vara {', '.join(map(short, hits))}")
    if not hits:
        raise Fel(f"{word} finns inte i basen (databas.py bas visar vad som finns)")
    return (clean or hits)[0]


def word_of(längd: str) -> str:
    """`längd=` som det står i basen."""
    return längd if längd in ("egen", "okänd") else längd.replace(".", ",").removesuffix("h").strip() + " h"


def same_game(r: sqlite3.Row) -> tuple:
    return r["version"] or r["körning"], r["plats"], r["längd"], r["nyckel"], r["frö"]


def games(db: sqlite3.Connection, o: dict, v: str | None = None, every: bool = False) -> list[sqlite3.Row]:
    """Ett spel per version, plats, längd, nyckel och frö: med de senast inlagda reglerna, och den första varianten. `every`: alla rader."""
    where, args = ["1" if every else "variant = 1"], []
    want = {**{k: o[k] for k in ("hav", "skede", "bot", "plats") if o.get(k)}, **({"version": v} if v is not None else {})}
    if o.get("längd"):
        want["längd"] = word_of(o["längd"])
    for k, x in want.items():
        where.append(f"{k} = ?")
        args.append(x)
    rows = db.execute(f"SELECT * FROM spel WHERE {' AND '.join(where)} ORDER BY id", args).fetchall()
    return rows if every else list({same_game(r): r for r in rows}.values())


def lost(utfall: str) -> bool:
    return any(x in LOST for x in utfall.split(", "))


def interval(k: int, n: int) -> tuple[float, float]:
    """Wilsons 95 % intervall för andelen."""
    z, p = 1.96, k / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (mid - half) / (1 + z * z / n)), min(1.0, (mid + half) / (1 + z * z / n))


def rules_differ(a: list[sqlite3.Row], b: list[sqlite3.Row]) -> bool:
    """Kan larmen vara räknade med olika regler? Går det inte att se efter: ja."""
    rules = {r["regler"] for r in (*a, *b)}
    first = next(iter(rules), "")
    return any("+" in x + first or not x or git("diff", "--quiet", first, x, "--", *RULES) is None for x in rules - {first})


RULES_NOTE = "reglerna (orakel.py med flera) är inte säkert desamma: ett larm kan ha kommit eller gått med dem, inte med spelet"


def contents(db: sqlite3.Connection) -> int:
    rows = db.execute("SELECT version, max(datum) datum, plats, längd, group_concat(DISTINCT körning) körning, count(*) n, count(DISTINCT frö) frön, "
                      "sum(variant > 1) avvek, sum((SELECT count(*) FROM larm WHERE spel = spel.id)) larm, max(inlagd) inlagd "
                      "FROM spel GROUP BY version, plats, längd, CASE version WHEN '' THEN körning END ORDER BY datum, version, plats, längd").fetchall()
    print(f"{path_of()}: {sum(r['n'] for r in rows)} spel (tiderna i UTC)" if rows else "basen är tom")
    for r in rows:
        print(f"  {short(r['version']):17} {r['datum'] or 'okänt datum':16}  {r['plats']:5} {r['längd']:5} {r['n']:5} spel, {r['frön']} frön, {r['larm']} larm"
              f"  ({r['körning']}, inlagd {r['inlagd']})" + (f"  VARNING: {r['avvek']} avvikande" if r["avvek"] else ""))
    return 0


def alarm(db: sqlite3.Connection, typ: str, o: dict) -> int:
    """När larmet först syntes. Versionerna i commitens ordning, en plats för sig. Ett spel som finns flera gånger (avvikande, eller med andra
    regler) räknas som ett, och larmet räcker i en av dem."""
    hit = defaultdict(list)
    for a in db.execute("SELECT * FROM larm"):
        if a["typ"].startswith(typ) and o.get("text", "").lower() in a["text"].lower():
            hit[a["spel"]].append(a)
    times = defaultdict(list)
    for r in games(db, o, every=True):
        times[same_game(r)].append(r)
    every = [next((r for r in rs if r["id"] in hit), rs[-1]) for rs in times.values()]
    if not any(r["id"] in hit for r in every):
        print(f"{typ}: inget sådant larm i {len(every)} spel")
        kinds = Counter(r[0] for r in db.execute("SELECT typ FROM larm"))
        print("  larmen i basen: " + (", ".join(f"{k} {n}" for k, n in kinds.most_common()) or "inga"))
        return 0
    for plats in sorted({r["plats"] for r in every}):
        by = defaultdict(list)
        for r in every:
            if r["plats"] == plats:
                by[(not r["datum"], r["datum"], r["version"])].append(r)
        order = sorted(by)
        seen = [k for k in order if any(r["id"] in hit for r in by[k])]
        if not seen:
            print(f"{plats}: aldrig, i {len(order)} versioner")
            continue
        dated = [k for k in seen if k[1]]
        if dated:
            first, before = dated[0], order[:order.index(dated[0])]
            games_hit = {(r["nyckel"], r["frö"], r["längd"]) for r in by[first] if r["id"] in hit}
            tried = {k for k in before if games_hit & {(r["nyckel"], r["frö"], r["längd"]) for r in by[k]}}
            print(f"{plats}: först i {short(first[2])} ({first[1]}). " + (
                f"{len(before)} äldre versioner utan det, {len(tried)} av dem med något av samma spel" if before else "Ingen äldre version i basen: det kan vara äldre"))
        for k in seen:
            rs = [r for r in by[k] if r["id"] in hit]
            print(f"  {short(k[2]):17} {k[1] or 'okänt datum':16}  {sum(len(hit[r['id']]) for r in rs)} larm i {len(rs)} av {len(by[k])} spel")
            for r in rs[:8]:
                a, again = hit[r["id"]][0], times[same_game(r)]
                k = sum(x["id"] in hit for x in again)
                print(f"      {r['nyckel']} frö {r['frö']} ({r['längd']}) {a['klocka']} {a['typ']}: {a['text'][:110]}"
                      + (f"  [bara {k} av {len(again)} gånger: " + ("avvikande" if any(x["variant"] > 1 for x in again) else "olika regler") + "]"
                         if k < len(again) else ""))
            if len(rs) > 8:
                print(f"      … och {len(rs) - 8} spel till")
        newest = [k for k in order if k[1]][-1:]
        if newest and newest[0] not in seen:
            print(f"  borta i den senaste versionen, {short(newest[0][2])}, {len(by[newest[0]])} spel")
    return 0


def losses(db: sqlite3.Connection, o: dict) -> int:
    """Förlusterna i havens egna spel (inte uppdragen för sig och övergångarna: där är läget valt)."""
    by, plans = defaultdict(list), defaultdict(set)
    for r in games(db, o, find(db, o["version"]) if o.get("version") else None):
        if not r["uppdrag"] and r["utfall"] != "undantag":
            by[(r["hav"], r["plats"], r["längd"], r["datum"] or "~", r["version"] or r["körning"])].append(r)
    if not by:
        print("inga spel")
        return 0
    print("spel där en båt förlorades, 95 % intervall")
    last = None
    for (hav, plats, längd, datum, v), rs in sorted(by.items()):
        if (hav, plats, längd) != last:
            last = (hav, plats, längd)
            print(f"{hav}, {plats}, {längd}")
        k, n, seeds = sum(lost(r["utfall"]) for r in rs), len(rs), len({r["frö"] for r in rs})
        low, high = interval(k, n)
        plans[last].add(frozenset((r["nyckel"], r["frö"]) for r in rs))
        few = f"  för litet underlag ({n} spel, {seeds} frön)" if n < FEW_GAMES or seeds < FEW_SEEDS else ""
        print(f"  {short(v) if rs[0]['version'] else 'okänd: ' + v:17} {k:3} av {n:4}  {100 * k / n:3.0f} % ({100 * low:.0f}–{100 * high:.0f}){few}")
    if mixed := [", ".join(x) for x, p in plans.items() if len(p) > 1]:
        print("inte samma spel i alla versioner, använd databas.py jämför: " + "; ".join(mixed))
    print("Samma frö möter alla botarna, så spelen är inte helt oberoende: osäkerheten är snarare större än intervallet.")
    return 0


def places(*sides: list[sqlite3.Row]) -> list[tuple[str, str]]:
    """(plats, längd) som finns på alla sidor."""
    return sorted(set.intersection(*({(r["plats"], r["längd"]) for r in s if r["längd"] != "okänd"} for s in sides)))


def compare(db: sqlite3.Connection, old: str, new: str, o: dict) -> int:
    a, b = (games(db, o, find(db, v)) for v in (old, new))
    if not (shared := places(a, b)):
        have = [", ".join(sorted({f"{r['plats']} {r['längd']}" for r in s})) or "inga spel" for s in (a, b)]
        raise Fel(f"inget att jämföra: {old} har {have[0]}, {new} har {have[1]} (Mac och Linux, och olika längder, jämförs aldrig)")
    common = 0
    for plats, längd in shared:
        x, y = ({(r["nyckel"], r["frö"]): r for r in s if (r["plats"], r["längd"]) == (plats, längd)} for s in (a, b))
        both = sorted(x.keys() & y.keys())
        common += len(both)
        print(f"{short(find(db, old))} ⇒ {short(find(db, new))}, {plats}, {längd}: {len(both)} gemensamma spel"
              + (f" ({len(x) - len(both)} och {len(y) - len(both)} finns bara i den ena)" if len(x) + len(y) > 2 * len(both) else ""))
        if not both:
            continue
        rows = {k: (json.loads(x[k]["rad"]), json.loads(y[k]["rad"])) for k in both}
        # uppdragen mot utan: raden säger om båten sänktes med uppdraget
        gone = {k: tuple(bool(r["med"]) if "med" in r else lost(r["out"]) for r in p) for k, p in rows.items()}
        worse, better = sum(q > p for p, q in gone.values()), sum(p > q for p, q in gone.values())
        n = worse + better
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(max(worse, better), n + 1)) / 2 ** n) if n else 1.0
        print(f"  förlorade {sum(p for p, _ in gone.values())} ⇒ {sum(q for _, q in gone.values())}: {worse} nya, {better} borta"
              + (f" (så stor skillnad av slump: {100 * p:.0f} %)" if n else ""))
        same = sum(_content(p) == _content(q) for p, q in rows.values())
        print(f"  {same} spel har samma rad, {len(both) - same} skiljer")
        turned = [k for k in both if rows[k][0]["out"] != rows[k][1]["out"]]
        print(f"  utfallet skiljer i {len(turned)}" + (":" if turned else ""))
        for k in turned[:20]:
            print(f"    {k[0]} frö {k[1]}: {rows[k][0]['out']} ({rows[k][0].get('mins', 0)} min) ⇒ {rows[k][1]['out']} ({rows[k][1].get('mins', 0)} min)")
        if len(turned) > 20:
            print(f"    … och {len(turned) - 20} till")
        kinds = [Counter(z["typ"] for p in rows.values() for z in p[i]["larm"]) for i in (0, 1)]
        print("  larmen: " + (", ".join(f"{t} {kinds[0][t]} ⇒ {kinds[1][t]}" for t in sorted(kinds[0] | kinds[1])) or "inga i någon"))
        shown = 0
        for k in both:
            for mark, i in (("borta", 0), ("nytt", 1)):
                other = Counter(z["typ"] for z in rows[k][1 - i]["larm"])
                for z in rows[k][i]["larm"]:
                    other[z["typ"]] -= 1
                    if other[z["typ"]] < 0:
                        shown += 1
                        if shown <= 20:
                            print(f"    {mark}: {k[0]} frö {k[1]} {z['klocka']} {z['typ']}: {z['text'][:110]}")
        if shown > 20:
            print(f"    … och {shown - 20} till")
        if any(kinds) and rules_differ([x[k] for k in both], [y[k] for k in both]):
            print(f"  OBS: {RULES_NOTE}")
        ids = [r["version"] for r in (x[both[0]], y[both[0]])]
        if odd := db.execute("SELECT count(*) FROM spel WHERE variant > 1 AND version IN (?, ?) AND plats = ? AND längd = ?", (*ids, plats, längd)).fetchone()[0]:
            print(f"  VARNING: {odd} spel har gått olika med samma version; den första gången räknas")
    return 0 if common else 2


def export(db: sqlite3.Connection, v: str, out: str, o: dict) -> int:
    """`skriv`: versionens rader som en `alla.json`. Med `som=` just de spel den nya körningen har."""
    v = find(db, v)
    ny = json.loads(Path(o["som"]).read_text()) if o.get("som") else None
    if ny and ny.get("plats"):
        if o.get("plats", ny["plats"]) != ny["plats"]:
            raise Fel(f"{o['som']} är spelad på {ny['plats']}")
        o = {**o, "plats": ny["plats"]}
    rows = games(db, o, v)
    if len(where := {r["plats"] for r in rows}) > 1:
        raise Fel("versionen finns från både mac och linux: säg plats= (samma som den nya körningen)")
    place = lambda key, seed: (" ".join(key.split()[:3]), seed)       # noqa: E731  (övergångarnas rader beror på vad uppdraget nådde)
    if ny:
        want = {(*place(r["key"], r["seed"]), längd) for r, längd in zip(ny["rows"], lengths(ny["rows"], None, ""))}
        if any(längd == "okänd" for *_, längd in want):
            if not o.get("längd"):
                raise Fel(f"längden syns inte i {o['som']}: säg längd=")
            want = {(k, s, word_of(o["längd"]) if längd == "okänd" else längd) for k, s, längd in want}
        rows = [r for r in rows if (*place(r["nyckel"], r["frö"]), r["längd"]) in want]
        if missing := sorted(want - {(*place(r["nyckel"], r["frö"]), r["längd"]) for r in rows}):
            if all(h == "egen" for *_, h in missing):
                raise Fel(f"{len(missing)} av den nya körningens övergångar finns inte i {short(v)} med samma frö. Nätternas frö är dagens nummer: "
                          "utan frön= är de aldrig samma spel (databas.py jämför tar det som är gemensamt)")
            raise Fel(f"{len(missing)} av den nya körningens spel finns inte i {short(v)} med samma längd: "
                      + ", ".join(f"{k} frö {s} ({h})" for k, s, h in missing[:4]) + (" …" if len(missing) > 4 else ""))
    if not rows:
        raise Fel("inga sådana spel")
    if len({(r["nyckel"], r["frö"]) for r in rows}) < len(rows):
        raise Fel("samma spel finns med flera längder: säg längd=")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"rows": [json.loads(r["rad"]) for r in rows], "plats": rows[0]["plats"], "version": v}, ensure_ascii=False))
    print(f"{out}: {len(rows)} spel ur {short(v)}, {where.pop()}, {', '.join(sorted({r['längd'] for r in rows}))}. Jämför bara med en körning på samma ställe.")
    print(f"  Larmen är räknade med reglerna i {', '.join(sorted({short(r['regler']) for r in rows}))}. Har orakel.py ändrats sedan dess: mät om med mot=.")
    return 0


OPTIONS = {"bas": (), "larm": ("text", "hav", "plats", "skede", "bot", "längd"), "förluster": ("hav", "skede", "bot", "version", "plats", "längd"),
           "jämför": ("hav", "skede", "bot", "plats", "längd"), "skriv": ("som", "plats", "längd"),
           "läs": ("commit", "plats", "läge", "timmar", "regler", "namn"), "natt": ("dagar",)}
WORDS = {"bas": 0, "larm": 1, "förluster": 0, "jämför": 2, "skriv": 2, "natt": 0}


def main(argv: list[str]) -> int:
    what, rest = (argv[0] if argv else ""), argv[1:]
    if what not in OPTIONS:
        raise SystemExit(__doc__)
    o = dict(x.split("=", 1) for x in rest if "=" in x)
    words = [x for x in rest if "=" not in x]
    if bad := [k for k in o if k not in OPTIONS[what]]:
        raise SystemExit(f"{what}: okänt {', '.join(bad)}; {', '.join(OPTIONS[what]) or 'inga argument'}")
    if len(words) != WORDS.get(what, len(words) or 1):
        raise SystemExit(__doc__)
    try:
        if what == "läs":
            return read(words, o)
        if what == "natt":
            return nights(float(o.get("dagar", 3)))
        db = connect()
        return {"bas": lambda: contents(db), "larm": lambda: alarm(db, words[0], o), "förluster": lambda: losses(db, o),
                "jämför": lambda: compare(db, *words, o), "skriv": lambda: export(db, *words, o)}[what]()
    except (Fel, sqlite3.Error, OSError, ValueError) as e:
        print(f"mätdatabasen: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
