"""Provet efter en utläggning (steg U2, docs/SERVER.md § 5): laddar klienten på Pages, svarar servern, sparar den, och går det
att spela i världen?

    uv run python kalibrering/utlaggningsprov.py --sida https://…/silent-service-txt/ --server <värd>   # jobbet `prov` i pages.yml
    uv run python -m server --data /tmp/k114 --port 8802                                               # lokalt, i ett fönster
    uv run python kalibrering/utlaggningsprov.py --server ws://127.0.0.1:8802                          # … och i ett annat

1. **Sidan** (`--sida`): titeln, klientens huvudfiler (200), den gamla webbens `k114.zip` (404), att `app.js` pekar på
   servern, och att `app.js` och `worker.js` är byggda ur den utlagda commiten (`--commit`), inte den förra sidan.
2. **Hälsan** (`/k114/halsa`): att servern har sin tillståndsmapp (`tillstand`) och håller låset där (`las`). Saknas de sparas
   varken världen eller spärrarna, och ingen utläggning rättar det: tjänstens fil installeras för hand.
3. **Områdena** (`/k114/omraden`): alla världens hav, och hur många kaptener servern släpper in.
4. **En bot** i ~30 s: en ny anonym spelarnyckel går in i ett hav, ber om tid 10 och `läget`, loggar ut, går in igen med samma
   nyckel (samma båt, som starpom haft befälet över), avbryter patrullen och loggar ut.

Staben väljer havet åt boten som åt en spelare (UT9): det finns ingen väg att välja själv på den riktiga servern. Menyns läge säger i
förväg vart en ny spelare skickas och vart en van (`staben` i `/k114/omraden`), och boten går in som den av dem vars hav duger.

Boten ska störa så lite som möjligt. Den går bara in där en plats är ledig (`ledig`; i ett fullt hav hade den annars kunnat
ta en frånvarande kaptens plats), och aldrig i ett hav som står stilla med en frånvarande kaptens båt kvar i det (`vilar`):
havet hade börjat gå, med hans båt under starpom. Den tar helst ett hav där ingen är inne, ber genast om tid 10
så att den inte håller havet i tid 1, och avbryter patrullen så att platsen blir ledig igen. Går inte det sista ligger båten
kvar tills någon behöver platsen. Högst `MAX_CONNECTIONS` anslutningar med en och samma nyckel: under A1:s gränser per adress
(`server/granser.py`).

Är världen full, duger inget av haven staben skulle skicka den till, eller släpper gränserna inte in boten, är det en
varning: servern gör som den ska. `--vantar`: servern byter version först när rummen stängts, och då kan den som går vara den
förra; det den saknar (ett hav, hälsans uppgifter) eller gör annorlunda (protokollet) är då en varning. Skiljer sig
protokollet går boten inte in; säger hälsan inte vilket det är, och hälsningen har fel, avbryter boten patrullen först.

Felkod 0: allt gick (varningarna skrivs ut). 1: något gick inte, och raderna säger vad. Serverns värd skrivs aldrig ut.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server import granser  # noqa: E402
from server.intradet import STAFF  # noqa: E402
from server.omrade import AREA_FULL, MAX_WORLD_BOATS, WORLD_AREAS, WORLD_FULL  # noqa: E402
from server.spelare import new_key  # noqa: E402
from sim.remote import PROTOCOL  # noqa: E402

ORIGIN = "https://thohig.github.io"
TITLE = "<title>K-114</title>"
FILES = ("app.js", "worker.js", "stil.css", "siluetter.json", "k114-32.png", "py/k114-sim.zip", "ljud/ljud.json")
GONE = "k114.zip"                       # den gamla webben (Textual i Pyodide), borta sedan M8
STAMPED = ("app.js", "worker.js")       # har commiten i första raden (`web/client/bygg.mjs`)
PAGE_WAIT_S = 180.0                     # så länge får Pages på sig att visa det som nyss lades ut
SERVER_WAIT_S = 30.0
PLAY_S = 20.0                           # botens första tur; hela provet ~30 s
STEP_S = 25.0                           # längsta väntan på ett svar
MAX_CONNECTIONS = 6                     # under `granser.CONNECTIONS_PER_MIN` (10)
RETRY = ("båten har redan en kapten", "området stängdes")       # som klienten: servern har inte hunnit stänga än
FULL = (AREA_FULL, WORLD_FULL)
LIMITS = (granser.TOO_MANY_CONNECTIONS, granser.TOO_MANY_KEYS, granser.TOO_MANY_BOATS, granser.TOO_MANY_OWNED,
          "för många anslutningar")
STATE_HELP = ("tjänstens fil på servern behöver installeras om för hand (docs/SERVER.md § 5): utläggningen byter bara koden, "
              "och utan StateDirectory i /etc/systemd/system/k114.service sparas inget")


class Failed(Exception):
    """Det som inte gick, som det ska stå i Actions."""


class OtherVersion(Exception):
    """Servern och klienten har olika protokoll: ett fel, eller en varning medan den nya servern väntar."""


class Skipped(Exception):
    """Boten kom inte in, men servern gör som den ska."""


def base_url(server: str) -> str:
    """Websocketens adress ur värden eller en hel adress, som klienten (`web/client/src/adress.ts`)."""
    url = server if re.match(r"wss?://", server) else f"wss://{server}"
    url = url.rstrip("/")
    return url if url.endswith("/k114") else url + "/k114"


def http_url(ws: str) -> str:
    return re.sub(r"^ws", "http", ws)


def get(url: str, timeout: float = 15.0) -> tuple[int, bytes]:
    """(status, innehållet); 0 när ingen svarar."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (OSError, ValueError):
        return 0, b""


def until(check, wait: float, pause: float = 5.0) -> list[str]:
    """Prova tills `check()` (felen) är tom eller tiden är ute; de senaste felen."""
    end = time.monotonic() + wait
    while (wrong := check()) and time.monotonic() < end:
        time.sleep(min(pause, max(0.0, end - time.monotonic())))
    return wrong


# ---------------------------------------------------------------------- sidan
def page(url: str, server: str | None, commit: str | None = None) -> list[str]:
    """Klienten på Pages: felen. commit: den som sidan ska vara byggd ur."""
    url = url.rstrip("/") + "/"
    status, body = get(url)
    if status != 200:
        return [f"sidan svarar {status or 'inte'}"]
    wrong = [] if TITLE in body.decode(errors="replace") else [f"sidan är inte klienten: {TITLE} saknas"]
    for f in FILES:
        status, body = get(url + f)
        if status != 200:
            wrong.append(f"{f} svarar {status or 'inte'} (ska vara 200)")
            continue
        if not body:
            wrong.append(f"{f} är tom")
            continue
        if commit and f in STAMPED and commit.encode() not in body:
            wrong.append(f"{f} är inte byggd ur {commit[:7]}: sidan är en annan version än den som lades ut")
        if f == "app.js" and server and re.sub(r"^wss?://|/k114$", "", server).encode() not in body:
            wrong.append("app.js pekar inte på servern: K114_SERVER saknades eller var en annan när klienten byggdes")
    if (status := get(url + GONE)[0]) != 404:
        wrong.append(f"{GONE} svarar {status or 'inte'} (ska vara 404: den gamla webben)")
    return wrong


# ---------------------------------------------------------------------- hälsan och områdena
def read_json(url: str) -> dict | None:
    status, body = get(url)
    try:
        d = json.loads(body) if status == 200 else None
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def judge_health(h: dict | None, waiting: bool = False) -> tuple[list[str], list[str]]:
    """(fel, varningar) ur `/k114/halsa`."""
    if h is None or "alla_rum" not in h:            # Caddys sista väg svarar 200 på allt
        return ["servern svarar inte på /k114/halsa"], []
    if "tillstand" not in h or "las" not in h:
        text = "hälsan säger inte om servern sparar (tillstand, las): en äldre version av servern går"
        return ([], [text]) if waiting else ([text], [])
    wrong = [] if h["tillstand"] is True else [f"servern har ingen tillståndsmapp att spara i: {STATE_HELP}"]
    if h["tillstand"] is True and h["las"] is not True:
        wrong.append(f"servern håller inte låset i tillståndsmappen (går två servrar mot samma mapp?). Annars: {STATE_HELP}")
    return wrong, []


def judge_protocol(proto) -> str | None:
    """Vad som är fel med serverns protokoll, eller None."""
    if proto == PROTOCOL:
        return None
    return f"servern har protokoll {proto}, klienten {PROTOCOL}: sidan säger \"servern har en annan version\""


def judge_areas(a: dict | None, waiting: bool = False) -> tuple[list[str], list[str]]:
    """(fel, varningar) ur `/k114/omraden`. Den förra servern (waiting) kan sakna ett nytt hav."""
    rows = a.get("omraden") if a is not None else None
    if not isinstance(rows, list):
        return ["servern svarar inte på /k114/omraden"], []
    wrong = [f"{key} saknas i /k114/omraden" for key in WORLD_AREAS if key not in {r.get("nyckel") for r in rows}]
    said: list[str] = []
    if waiting:
        wrong, said = [], wrong
    if isinstance(a.get("max"), int) and a["max"] < MAX_WORLD_BOATS:
        said.append(f"servern släpper in {a['max']} kaptener, inte {MAX_WORLD_BOATS}: tjänstens minne är under 1 GB, så "
                    "tjänstens fil på servern är troligen den gamla (docs/SERVER.md § 5)")
    return wrong, said


def choose(a: dict) -> list[str]:
    """Haven boten kan gå in i, det bästa först: en ledig plats, helst ingen inne, och helst en värld som finns och inte
    börjar om. Aldrig ett hav som står stilla med en frånvarande kaptens båt i (utom ett som börjar om: båten är inte kvar
    i det nya). Är någon inne går havet redan."""
    if isinstance(a.get("max"), int) and a.get("kaptener", 0) >= a["max"]:
        return []
    rows = [r for r in a["omraden"] if r.get("ledig") is True and r.get("nyckel") in WORLD_AREAS
            and (r["kaptener"] > 0 or r.get("vilar") is True or r.get("borjar_om") is not None)]
    return [r["nyckel"] for r in sorted(rows, key=lambda r: (r["kaptener"] > 0, r.get("borjar_om") is not None,
                                                            r.get("ny") is True, r["kaptener"]))]


def sent_to(a: dict) -> list[tuple[str, bool]]:
    """Vägarna in för boten, den bästa först: (havet dit staben skickar den, om den går in som ny). Bara hav som duger (`choose`)."""
    good, staff = choose(a), a.get("staben") or {}
    ways = [(rows[0]["hav"], new) for new, rows in ((True, staff.get("ny")), (False, staff.get("van"))) if rows]
    return sorted((w for w in ways if w[0] in good), key=lambda w: good.index(w[0]))


# ---------------------------------------------------------------------- boten
class Bot:
    """En spelare med en ny nyckel, en anslutning i taget."""

    def __init__(self, url: str) -> None:
        self.url, self.key = url, new_key()
        self.ws = None
        self.n, self.name = None, ""
        self.state: dict = {}
        self.types: set[str] = set()
        self.connections = 0

    async def enter(self, area: str, new: bool = False, again: bool = False) -> dict:
        """In i världen; hälsningen. Staben väljer havet, och `area` är det väntade; again: tillbaka till båten där. Failed, eller Skipped när
        servern säger nej som den ska."""
        from websockets.asyncio.client import connect
        end = time.monotonic() + STEP_S
        while True:
            self.connections += 1
            try:
                self.ws = await connect(self.url, origin=ORIGIN, max_size=None, open_timeout=STEP_S)
                await self.ws.send(json.dumps({"op": "enter", "player": self.key,
                                               **({"area": area, "igen": True} if again else {"area": STAFF, "ny": new})}))
                msg = json.loads(await asyncio.wait_for(self.ws.recv(), 60))
            except Exception as e:                  # aldrig adressen: felet kan ha den i texten
                await self.leave()
                raise Failed(f"boten fick ingen hälsning i {area} ({type(e).__name__})") from None
            if isinstance(msg.get("hello"), dict):
                break
            await self.leave()
            why = str(msg.get("error", "ett okänt svar"))
            if any(why.startswith(t) for t in LIMITS) or not again and any(why.startswith(t) for t in FULL):
                raise Skipped(f"{area}: {why}")
            if not any(why.startswith(t) for t in RETRY) or time.monotonic() > end or self.connections >= MAX_CONNECTIONS:
                raise Failed(f"boten släpptes inte in i {area}: {why}")
            await asyncio.sleep(3)
        h = msg["hello"]
        self.state, self.types = {}, set()
        if (why := judge_protocol(h.get("proto"))) is not None:
            await self.quit()                       # båten är redan botens: platsen ska bli ledig igen
            raise OtherVersion(why)
        return h

    async def order(self, text: str) -> None:
        await self.ws.send(json.dumps({"op": "command", "a": [text]}))

    async def play(self, done, seconds: float) -> bool:
        """Ta emot tills `done()` håller eller tiden är ute; höll det?"""
        end = time.monotonic() + seconds
        while not done():
            if (left := end - time.monotonic()) <= 0:
                return False
            try:
                msg = json.loads(await asyncio.wait_for(self.ws.recv(), left))
            except asyncio.TimeoutError:
                return False
            except Exception as e:
                raise Failed(f"servern stängde botens anslutning ({type(e).__name__})") from None
            if "error" in msg:
                raise Failed(f"servern stängde botens anslutning: {msg['error']}")
            p = msg.get("push") or {}
            self.state = p.get("s") or self.state
            for ev in p.get("ev") or ():
                if str(ev.get("__c", "")).endswith(":ReportDelivered"):
                    self.types.add(str(((ev["f"].get("report") or {}).get("f") or {}).get("type", "")))
        return True

    def seat(self) -> str | None:
        seats = self.state.get("seats") or []
        return seats[self.n][1] if self.n is not None and self.n < len(seats) else None

    async def quit(self) -> bool:
        """Avbryt patrullen, så att platsen blir ledig; gick det? Kastar aldrig: provets eget fel ska synas."""
        try:
            await self.order("avbryt uppdraget")
            await self.play(lambda: "off.confirm_quit" in self.types, STEP_S)
            await self.order("ja")
            return await self.play(lambda: bool(self.state.get("over")), STEP_S)
        except Exception:
            return False

    async def leave(self) -> None:
        ws, self.ws = self.ws, None
        if ws is not None:
            try:
                await asyncio.wait_for(ws.close(), 10)
            except Exception:
                pass


async def bot(url: str, ways: list[tuple[str, bool]], play_s: float) -> tuple[str, list[str]]:
    """En bot i världen (se modulens text): vad den gjorde, och varningarna. Failed eller Skipped annars."""
    b, area, said, h, ended = Bot(url), "", [], {}, False
    try:
        for area, new in ways:
            try:
                h = await b.enter(area, new)
                break
            except Skipped as e:
                said.append(str(e))
                if any(t in str(e) for t in LIMITS) or b.connections >= MAX_CONNECTIONS // 2:
                    break
        if not h:
            raise Skipped("; ".join(said) or "ingen ledig plats i något hav")
        b.n, b.name = int(h["boat"]), str(h["name"])
        area = str(h.get("area"))                       # läget kan ha ändrats sedan menyn: staben avgör
        if area not in WORLD_AREAS or not h.get("new_boat"):
            raise Failed(f"en ny spelare i {area} fick ingen ny båt")
        await b.order("tid 10")                         # först: den lägsta önskan bestämmer havets takt för alla
        await b.order("läget")
        start = time.monotonic()
        if not await b.play(lambda: "off.situation" in b.types and b.seat() == "kapten", STEP_S):
            raise Failed(f"boten i {area} fick ingen lägesrapport på {STEP_S:.0f} s: "
                         + ("havet går inte" if not b.state.get("now") else "ordern besvarades inte"))
        t0 = int(b.state["now"])
        await b.play(lambda: False, max(0.0, play_s - (time.monotonic() - start)))
        if int(b.state["now"]) <= t0:
            raise Failed(f"havet i {area} står stilla med en kapten ombord")
        t1 = int(b.state["now"])
        await b.leave()                                 # utloggningen: starpom tar befälet
        await asyncio.sleep(2)
        back = await b.enter(area, again=True)
        if (int(back["boat"]), str(back["name"])) != (b.n, b.name) or back.get("new_boat"):
            raise Failed(f"boten fick inte tillbaka sin båt i {area} efter en utloggning")
        if not await b.play(lambda: b.types & {"xo.handback", "xo.captain_has"}, STEP_S):
            raise Failed(f"starpom hade inte befälet i {area} medan boten var utloggad")
        if int(b.state["now"]) < t1:
            raise Failed(f"havet i {area} gick bakåt medan boten var utloggad: det sparades inte")
        ended = True
        if not await b.quit():
            said.append(f"botens patrull i {area} gick inte att avbryta: {b.name} ligger kvar tills någon behöver platsen")
        return f"en bot i {area}: {t1} s hav, starpom hade befälet, samma båt tillbaka, patrullen avbruten", said
    finally:
        if h and not ended and b.ws is not None:        # provet föll mitt i: lämna ingen båt efter sig om det går
            await b.quit()
        await b.leave()


# ---------------------------------------------------------------------- hela provet
def run(site: str | None, server: str | None, waiting: bool = False, play_s: float | None = None,
        page_wait: float = PAGE_WAIT_S, server_wait: float = SERVER_WAIT_S,
        commit: str | None = None) -> tuple[list[str], list[str], list[str]]:
    """(det som gick, varningarna, felen)."""
    ok: list[str] = []
    said: list[str] = []
    wrong: list[str] = []
    ws = base_url(server) if server else None
    if site:
        bad = until(lambda: page(site, server, commit), page_wait)
        wrong += bad
        if not bad:
            ok.append(f"sidan: titeln, {len(FILES)} huvudfiler och ingen {GONE}" + (f", byggd ur {commit[:7]}" if commit else ""))
    if ws is None:
        said.append("ingen server att prova (K114_SERVER är tom)")
        return ok, said, wrong
    health: dict = {}

    def alive() -> list[str]:
        health["h"] = read_json(http_url(ws) + "/halsa")
        return judge_health(health["h"], waiting)[0]
    bad = until(alive, server_wait)
    wrong += bad
    said += judge_health(health["h"], waiting)[1]
    if health["h"] is None or "alla_rum" not in health["h"]:
        return ok, said, wrong
    if not bad and health["h"].get("las") is True:
        ok.append("hälsan: servern har sin tillståndsmapp och håller låset")
    areas = read_json(http_url(ws) + "/omraden")
    bad, more = judge_areas(areas, waiting)
    wrong += bad
    said += more
    if bad:
        return ok, said, wrong
    ok.append(f"områdena: {', '.join(r['nyckel'] for r in areas['omraden'])}")
    if "proto" in health["h"] and (why := judge_protocol(health["h"]["proto"])) is not None:
        (said if waiting else wrong).append(why)        # före boten: den ska inte ta en båt den inte kan föra
        return ok, said, wrong
    if waiting and not any("vilar" in r for r in areas["omraden"]):
        said.append("boten gick inte in: den förra versionen av servern går tills rummen stängts")
        return ok, said, wrong
    try:
        ways = sent_to(areas)
        if not ways:
            raise Skipped("världen är full, eller så skickar staben den till ett hav där en frånvarande kaptens båt ligger kvar")
        done, more = asyncio.run(bot(ws, ways, PLAY_S if play_s is None else play_s))
        ok.append(done)
        said += more
    except Skipped as e:
        said.append(f"boten gick inte in: {e}")
    except OtherVersion as e:
        (said if waiting else wrong).append(str(e))
    except Failed as e:
        wrong.append(str(e))
    except Exception as e:                              # ett svar i en annan form än väntat; aldrig adressen i texten
        wrong.append(f"botens prov avbröts ({type(e).__name__})")
    return ok, said, wrong


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Provet efter en utläggning: sidan, servern och en bot i världen")
    p.add_argument("--sida", default=None, help="klientens adress på Pages")
    p.add_argument("--server", default=os.environ.get("K114_SERVER") or None,
                   help="serverns värd, eller ws://127.0.0.1:8802 (standard: miljöns K114_SERVER)")
    p.add_argument("--vantar", action="store_true", help="servern väntar på att rummen ska stängas: den förra kan gå")
    p.add_argument("--commit", default=None, help="commiten som sidan ska vara byggd ur (K114_COMMIT i bygget)")
    args = p.parse_args(argv)
    ok, said, wrong = run(args.sida, args.server, args.vantar, commit=args.commit)
    actions = bool(os.environ.get("GITHUB_ACTIONS"))
    for line in ok:
        print(f"  gick: {line}")
    for line in said:
        print(f"::warning::{line}" if actions else f"varning: {line}")
    for line in wrong:
        print(f"::error::{line}" if actions else f"FEL: {line}")
    print("Provet efter utläggningen: " + (f"{len(wrong)} fel." if wrong else "allt gick."), flush=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
