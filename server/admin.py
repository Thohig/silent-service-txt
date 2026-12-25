"""`k114-admin`: serverns administratörsverktyg (planens A2, mot missbruk), ett underkommando per sak.

Körs på servern som tjänstens användare, med `deploy/k114-admin` (`sudo k114-admin …`, `docs/SERVER.md` § 7), och
lokalt med `uv run python -m server.admin [--data MAPP] …`. Det talar med lobbyn (`server/app.py`) genom en unix-socket i
datamappen (`<datamapp>/admin.sock`, rättigheterna 0600), aldrig över nätet; loggen, kopiorna och de stängda
områdena läser det direkt ur datamappen.

    k114-admin batar                          båtarna per område: plats, id, läge, ägare och adress (hashernas början)
    k114-admin logg [-n 50] [--omrade K] [--slag S] [--vem HASH] [--json]
                                              händelseloggens senaste rader (`server/handelser.py`); `--typ` är
                                              detsamma som `--slag` (`logg --typ omplacering`, planens A4)
    k114-admin statistik [OMRADE] [--dygn N] [--json]
                                              antal och tider ur loggen (`server/statistik.py`): spelare, sessioner,
                                              hur patrullerna slutar, dötiden, sänkningar, omplaceringar och spärrar
    k114-admin last [--json]                  lasten per hav (`server/last.py`): processorn, minnet och sparandet, det
                                              senaste och dygnets högsta
    k114-admin sparka HASH                    ta ut en spelare eller adress: båten till starpom
    k114-admin sparra spelare|adress HASH TID [--skal TEXT]
                                              spärra till en tid (30m, 12h, 7d, 2w); den som är inne tas ut
    k114-admin hav HASH                       häv spärren
    k114-admin sparrar                        spärrarna som gäller
    k114-admin kopior OMRADE                  områdets säkerhetskopior (och kopiorna vid `fel`), nyast först
    k114-admin starta-om OMRADE [KOPIA]       starta om området från en kopia (utan: den nyaste som inte är samma
                                              hav som huvudfilen)
    k114-admin rensa-arkiv [--ja]             stryk kaptenernas text ur arkiven från före SP1 (utan --ja: visa bara)

HASH är början av en hash som i loggen (minst 12 tecken): en spelare (spelarnyckelns SHA-256) eller en adress (den
saltade hashen). En spelarnyckel som någon själv lämnat (22 tecken, `k114.spelare` i webbläsaren) går också för en
spelare, också när den börjar med "-": verktyget gör om den till hashen och skriver den aldrig.
Går servern inte (ingen socket) gör `sparra`, `hav` och `starta-om` ändringen i filerna, och `batar` läser bara filerna;
men aldrig medan en lobby håller sitt lås i datamappen (`sparande.lobby_running`: den går utan socket), då säger det nej.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from pathlib import Path

from . import handelser, last, sparande, sparrar, statistik
from .omrade import area_path, data_dir, migrate, all_areas
from .spelare import owner, valid_key

TIMEOUT_S = 30.0


class NoServer(Exception):
    """Ingen lobby lyssnar på socketen."""


def ask(sock: Path, req: dict, timeout: float = TIMEOUT_S) -> dict:
    """En begäran till lobbyn; svaret. NoServer om ingen lyssnar."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        try:
            s.connect(str(sock))
        except (FileNotFoundError, ConnectionRefusedError) as e:
            raise NoServer(str(e)) from None
        s.sendall((json.dumps(req) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    finally:
        s.close()
    return json.loads(buf or b"{}")


class Running(Exception):
    """Lobbyn går (håller låset i datamappen) men svarar inte på socketen: filerna får inte ändras under den."""


def files_free(root: Path) -> None:
    """Får verktyget ändra filerna själv? Running om en lobby går i datamappen utan socket (`--data` saknades när den
    startade, eller socketen gick inte att öppna): den har spärrarna i minnet och skriver över filen, och ett öppet
    område skriver över huvudfilen."""
    if sparande.lobby_running(root):
        raise Running(f"Lobbyn går i {root} men svarar inte på {root / 'admin.sock'} (se dess stderr): "
                      "ändrar inga filer under den. Starta om lobbyn med --data, eller stoppa den först.")


def who_hash(text: str) -> str:
    """HASH ur kommandoraden: hashens början, eller en spelarnyckel gjord om till sin hash."""
    t = text.strip()
    try:
        return sparrar.normalize(t)
    except sparrar.BanError:
        if (key := valid_key(t)) is not None:
            return owner(key)
        raise


def dash_keys(argv: list[str]) -> list[str]:
    """Kommandoraden med spelarnycklar som börjar med "-" gjorda om till sina hashar (`who_hash`) före argparse, som annars
    läser dem som flaggor (var 64:e nyckel gör det). Verktygets egna flaggor är kortare än en nyckel (16 tecken)."""
    return [owner(a.strip()) if a.startswith("-") and valid_key(a.strip()) else a for a in argv]


def _out(rows: list[str]) -> None:
    for r in rows:
        print(r)


def _boat_line(b: dict) -> str:
    return (f"  {b.get('bat', '?'):>2}  {str(b.get('id', '')):<8} {str(b.get('lage', '')):<8} "
            f"spelare {b.get('spelare') or '-':<16}  adress {b.get('adress') or '-':<16}  sedd {b.get('sedd') or '-'}")


def closed_boats(root: Path, key: str) -> list[dict] | None:
    """Båtarna i ett stängt område ur dess sparfil (ägaren och när den senast hade sin kapten); None utan fil."""
    store = sparande.Store(area_path(root, key), key)
    for path in store.candidates():
        try:
            state = migrate(sparande.read(path))
        except (*sparande.READ_ERRORS, ValueError, KeyError, TypeError):
            continue
        out = []
        for n, s in enumerate(state["seats"]):
            lage = "starpom" if s.get("starpom") else "tagen" if s.get("claimed") else "ledig"
            out.append({"bat": n, "id": "", "lage": lage, "spelare": handelser.short(s.get("owner")),
                        "sedd": handelser.stamp(s["seen"]) if s.get("seen") else None})
        return out
    return None


def cmd_batar(args) -> int:
    try:
        r = ask(args.socket, {"op": "batar"})
    except NoServer:
        r = {"ok": True, "omraden": {}, "rum": [], "stangd": True}
        print("Servern går inte: bara sparfilerna.")
    if "fel" in r:
        print(r["fel"], file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    for key in all_areas():
        live = r["omraden"].get(key)
        if live is not None:
            print(f"{key} (öppet, {sum(1 for b in live if b.get('anslutning') is not None)} kaptener inne)")
            _out([_boat_line(b) for b in live])
        elif key in r["omraden"]:
            print(f"{key} (öppet, svarar inte)")
        else:
            boats = closed_boats(args.data, key)
            if boats is None:
                print(f"{key} (ingen sparfil)")
            else:
                print(f"{key} (stängt, ur sparfilen)")
                _out([_boat_line(b) for b in boats])
    for room in r.get("rum", []):
        print(f"rum {room['kod']} {room['rum']}: {room['kaptener']} kaptener")
    return 0


def _row_text(row: dict) -> str:
    rest = " ".join(f"{k}={v}" for k, v in row.items() if k not in ("tid", "slag", "omrade", "dotid"))
    return f"{row.get('tid', '?')}  {row.get('omrade') or handelser.LOBBY:<10} {row.get('slag', '?'):<10} {rest}"


def cmd_logg(args) -> int:
    who = who_hash(args.vem)[:handelser.PREFIX] if args.vem else None
    rows = handelser.recent(args.data, args.n, area=args.omrade, slag=args.slag, who=who)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False) if args.json else _row_text(row))
    if not rows and not args.json:
        print("Inga händelser.")
    return 0


def cmd_statistik(args) -> int:
    if args.omrade is not None and args.omrade not in all_areas() and \
            not handelser.files(args.data, args.omrade):
        print("det finns inget sådant område", file=sys.stderr)
        return 1
    r = statistik.collect(args.data, args.omrade, args.dygn)
    print(json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False) if args.json else statistik.text(r))
    return 0


def cmd_last(args) -> int:
    """Det senaste frågar lobbyn haven om (pulsen), och dygnets högsta läses ur händelseloggen."""
    try:
        r = ask(args.socket, {"op": "last"})
    except NoServer:
        r = {"ok": True, "omraden": {}, "lobbyn_mb": None}
        print("Servern går inte: bara händelseloggen.", file=sys.stderr)
    if _reply(r):
        return 1
    since = handelser.stamp(time.time() - last.DAY_S)
    tops = last.day((x for x in handelser.read(handelser.files(args.data)) if str(x.get("tid")) >= since), r["omraden"])
    if args.json:
        print(json.dumps({"omraden": r["omraden"], "dygnet": tops, "lobbyn_mb": r["lobbyn_mb"]}, ensure_ascii=False, indent=1))
    else:
        print(last.text(r["omraden"], tops, r["lobbyn_mb"], sorted({*r["omraden"], *tops})))
    return 0


def _reply(r: dict) -> int:
    if "fel" in r:
        print(r["fel"], file=sys.stderr)
        return 1
    return 0


def cmd_sparka(args) -> int:
    try:
        r = ask(args.socket, {"op": "sparka", "vem": who_hash(args.vem)})
    except NoServer:
        print("Servern går inte: ingen är inne.", file=sys.stderr)
        return 1
    if _reply(r):
        return 1
    print(f"{r['sparkade']} anslutningar tagna ur spelet.")
    return 0


def _ban_line(b: dict) -> str:
    till = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(b["till"]))
    return f"{b['slag']:<8} {b['hash']}  till {till}" + (f"  från {b['omrade']}" if b.get("omrade") else "") + (f"  ({b['skal']})" if b.get("skal") else "")


def cmd_sparra(args) -> int:
    h = who_hash(args.vem)
    s = sparrar.parse_duration(args.tid)
    try:
        r = ask(args.socket, {"op": "sparra", "slag": args.slag, "vem": h, "s": s, "skal": args.skal or ""})
    except NoServer:
        files_free(args.data)
        ban = sparrar.Bans(args.data).add(args.slag, h, s, args.skal or "")
        handelser.EventLog(args.data, "admin").write("sparr", sparr=ban.slag, vem=ban.hash,
                                                     till=handelser.stamp(ban.till), skal=ban.skal or None)
        r = {"ok": True, "sparr": ban.__dict__, "sparkade": 0}
        print("Servern går inte: spärren står i filen och gäller när den startar.")
    if _reply(r):
        return 1
    print("Spärrad: " + _ban_line(r["sparr"]) + (f"; {r['sparkade']} anslutningar tagna ur spelet" if r["sparkade"] else ""))
    return 0


def cmd_hav(args) -> int:
    h = who_hash(args.vem)
    try:
        r = ask(args.socket, {"op": "hav", "vem": h})
    except NoServer:
        files_free(args.data)
        gone = sparrar.Bans(args.data).lift(h)
        for b in gone:
            handelser.EventLog(args.data, "admin").write("sparr_hav", sparr=b.slag, vem=b.hash)
        r = {"ok": True, "havda": [b.__dict__ for b in gone]}
    if _reply(r):
        return 1
    if not r["havda"]:
        print("Ingen spärr för den hashen.")
        return 1
    _out(["Hävd: " + _ban_line(b) for b in r["havda"]])
    return 0


def cmd_sparrar(args) -> int:
    try:
        r = ask(args.socket, {"op": "sparrar"})
    except NoServer:
        r = {"ok": True, "sparrar": [b.__dict__ for b in sparrar.Bans(args.data).active()]}
    if _reply(r):
        return 1
    _out([_ban_line(b) for b in r["sparrar"]] or ["Inga spärrar."])
    return 0


def cmd_kopior(args) -> int:
    if args.omrade not in all_areas():
        print("det finns inget sådant område", file=sys.stderr)
        return 1
    store = sparande.Store(area_path(args.data, args.omrade), args.omrade)
    rows = [f"{p.name}  kopia" for p in store.backups()] + [f"{p.name}  vid fel" for p in store.marked()]
    _out(rows or ["Inga kopior."])
    return 0


def cmd_starta_om(args) -> int:
    try:
        r = ask(args.socket, {"op": "starta_om", "omrade": args.omrade, "kopia": args.kopia}, timeout=60.0)
    except NoServer:
        files_free(args.data)
        import asyncio
        from .omrade import Areas

        async def nothing(*_):
            pass

        async def go():
            return await Areas(args.data, nothing).restart(args.omrade, args.kopia)
        try:
            r = {"ok": True, **asyncio.run(go())}
        except ValueError as e:
            r = {"fel": str(e)}
        if "ok" in r:
            handelser.EventLog(args.data, "admin").write("starta_om", omrade=args.omrade, kopia=r["kopia"], kaptener=0)
    if _reply(r):
        return 1
    print(f"{r['omrade']} startar om från {r['kopia']} när nästa båt går in"
          + (f"; {r['kaptener']} kaptener ute" if r["kaptener"] else "")
          + (f"; huvudfilen i arkivet ({', '.join(r['arkiverad'])})" if r["arkiverad"] else "") + ".")
    return 0


def cmd_rensa_arkiv(args) -> int:
    """Rör bara arkiven, som lobbyn aldrig skriver om: servern får gå."""
    try:
        found, unread = sparande.clean_archives(args.data, args.ja)
    except OSError as e:
        print(f"Det gick inte: {e}. Det som hunnit rensas är rensat; kör igen.", file=sys.stderr)
        return 1
    _out([f"{p.relative_to(args.data)}  {n} texter" for p, n in found])
    if not found:
        print("Ingen text från kaptenerna i arkiven.")
    elif args.ja:
        print(f"Texten är struken ur {len(found)} filer. Haven står kvar.")
    else:
        print(f"{len(found)} filer har text. Inget är ändrat: kör igen med --ja för att stryka den. Det går inte att ångra.")
    if unread:
        _out([f"{p.relative_to(args.data)}  går inte att läsa" for p in unread])
        print(f"{len(unread)} filer gick inte att läsa och är orörda: de kan ha text kvar.")
    return 1 if unread else 0


def _days(text: str) -> float:
    n = float(text.replace(",", "."))
    if not 0 < n <= 3650:
        raise argparse.ArgumentTypeError("antal dygn, mer än 0")
    return n


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="k114-admin", description="K-114 – serverns administratörsverktyg")
    p.add_argument("--data", type=Path, default=None, help="datamappen (standard: $STATE_DIRECTORY, annars ~/.local/state/k114)")
    p.add_argument("--socket", type=Path, default=None, help="lobbyns socket (standard: <data>/admin.sock)")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="KOMMANDO")
    s = sub.add_parser("batar", help="båtarna per område")
    s.add_argument("--json", action="store_true")
    s.set_defaults(go=cmd_batar)
    s = sub.add_parser("logg", help="händelseloggens senaste rader")
    s.add_argument("-n", type=int, default=50)
    s.add_argument("--omrade")
    s.add_argument("--slag", "--typ", help="ett slag av händelse, t.ex. skott eller omplacering")
    s.add_argument("--vem", help="en spelares eller adress hash (början)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(go=cmd_logg)
    s = sub.add_parser("statistik", help="antal och tider ur händelseloggen (inga hashar)")
    s.add_argument("omrade", nargs="?")
    s.add_argument("--dygn", type=_days, help="bara de senaste N dygnen (standard: hela loggen)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(go=cmd_statistik)
    s = sub.add_parser("last", help="lasten per hav: det senaste och dygnets högsta")
    s.add_argument("--json", action="store_true")
    s.set_defaults(go=cmd_last)
    s = sub.add_parser("sparka", help="ta ut en spelare eller adress (båten till starpom)")
    s.add_argument("vem")
    s.set_defaults(go=cmd_sparka)
    s = sub.add_parser("sparra", help="spärra en spelare eller adress till en tid")
    s.add_argument("slag", choices=sparrar.KINDS)
    s.add_argument("vem")
    s.add_argument("tid", help="30m, 12h, 7d, 2w")
    s.add_argument("--skal", default="")
    s.set_defaults(go=cmd_sparra)
    s = sub.add_parser("hav", help="häv en spärr")
    s.add_argument("vem")
    s.set_defaults(go=cmd_hav)
    s = sub.add_parser("sparrar", help="spärrarna som gäller")
    s.set_defaults(go=cmd_sparrar)
    s = sub.add_parser("kopior", help="områdets säkerhetskopior")
    s.add_argument("omrade")
    s.set_defaults(go=cmd_kopior)
    s = sub.add_parser("starta-om", help="starta om ett område från en säkerhetskopia")
    s.add_argument("omrade")
    s.add_argument("kopia", nargs="?")
    s.set_defaults(go=cmd_starta_om)
    s = sub.add_parser("rensa-arkiv", help="stryk kaptenernas text ur arkiven från före SP1")
    s.add_argument("--ja", action="store_true", help="gör det (utan: visa bara vilka filer)")
    s.set_defaults(go=cmd_rensa_arkiv)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(dash_keys(sys.argv[1:] if argv is None else argv))
    args.data = Path(args.data) if args.data is not None else data_dir()
    args.socket = Path(args.socket) if args.socket is not None else args.data / "admin.sock"
    try:
        return args.go(args)
    except sparrar.BanError as e:
        print(e, file=sys.stderr)
        return 2
    except Running as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
