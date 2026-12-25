"""Fuzzprovet (planens A1): en lokalt startad server med de riktiga gränserna, två ärliga kaptener i Karibien och
spelare som medvetet försöker förstöra för dem, och larm när servern, områdets process eller kaptenerna märker något.

Som anslutningsprovet (V6, `anslutningsprov.py`) startas servern (`python -m server`) här med en tillfällig datamapp,
men utan att gränserna lyfts (`server/granser.py`). Alla kommer från 127.0.0.1, där servern tar adressen ur
`X-Forwarded-For` (som bakom Caddy): kaptenerna och angriparna får var sin adress ur dokumentationens nät
(198.51.100.0/24 och 203.0.113.0/24), så att gränserna per adress prövas som på servern.

Kaptenerna går in, ber om tid 10 och ger en order var 5:e sekund. Angriparna, samtidigt:
  skräp       trasiga meddelanden efter inträdet (ingen JSON, inget objekt, okänd op, ingen text, objekt som `wire`
              skulle bygga, för djup JSON, ogiltig UTF-8, för lång order, över 4 KiB): var och en stänger anslutningen
  första      lika trasiga första meddelanden (före inträdet), också från många adresser
  flod        order så fort det går: anslutningen stängs efter hinken
  fel         `fel` om och om igen: högst `MARKS_PER_HOUR` antecknas
  båtar       en tredje båt från samma adress: nej
  nycklar     nya spelarnycklar från samma adress: nej efter `NEW_KEYS_PER_HOUR`
  anslutningar  många på en gång och tysta: högst tre samtidigt, nej efter `CONNECTIONS_PER_MIN`, de tysta stängs
  storm       många nya anslutningar från många adresser som säger något trasigt

Larmen (typ): `kapten_märkte` (en kapten fick ett fel, en lucka i sändningarna över `GAP_S` eller havet stod),
`gräns_saknas` (ett angrepp som borde stoppats gick igenom), `områdets_process` (den bytte pid eller dog),
`server` (servern dog eller hälsan svarar inte), `serverlogg` (en rad som inte är en gräns), `adress_i_klartext` (en
adress i loggen eller i datamappen), `sanning` (ett sant id, `OWN2`, `PD1`, `SSN-1` …, i trafiken till någon klient),
`minne` (lobbyn och områdets process över taket), `undantag`.

    uv run python kalibrering/fuzzprov.py [sekunder=150] [minne=256] [frö=1]

Felkod 1 när något larmat; utfallet som JSON sist och i `logs/skytt/fuzz/fuzz-<frö>.json`.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import asyncio
import gzip
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "logs" / "skytt" / "fuzz"
HONEST = ("198.51.100.1", "198.51.100.2")
GAP_S = 5.0                     # en kapten utan sändning så länge (tid 10: flera i sekunden)
ORDER_EVERY_S = 5.0
STANDS_F = 0.5                  # havet stod: mindre än så många spelsekunder per verklig sekund
SAMPLE_S = 2.0
LOG_OK = re.compile(r"^gräns: [0-9a-f]{12} (anslutningar|spelarnycklar|båtar|fel)$")
ADDR = re.compile(r"(198\.51\.100|203\.0\.113)\.\d+")
TRUTH_ID = re.compile(r"^(OWN\d*(-\d+)?|[A-Z][A-Z0-9]*-?\d+(-\d+)?)$")

START = """import asyncio
from pathlib import Path
from server.app import run
asyncio.run(run('127.0.0.1', {port}, ready=lambda p: print('lyssnar', flush=True), data=Path({data!r}), choose_sea=True))
"""


def _deep(n: int) -> str:
    return "[" * n + "]" * n


def broken_after() -> list[tuple[str, str | bytes]]:
    """Meddelanden efter inträdet som ska stänga anslutningen (namn, meddelande)."""
    return [
        ("ingen_json", "kurs 090"),
        ("tomt", ""),
        ("lista", "[]"),
        ("null", "null"),
        ("okänd_op", '{"op": "tick"}'),
        ("utan_text", '{"op": "command"}'),
        ("tal", '{"op": "command", "a": [5]}'),
        ("wire_objekt", '{"op": "command", "a": [{"__c": "sim.world:World", "f": {}}]}'),
        ("wire_uppräkning", '{"op": "command", "a": [{"__e": "sim.knowledge:Quality", "v": 1}]}'),
        ("djup", '{"op": "command", "a": ' + _deep(1500) + "}"),
        ("djup_rå", _deep(2000)),
        ("utf8", b"\xff\xfe\xfd"),
        ("lång_order", json.dumps({"op": "command", "a": ["kurs " + "9" * 400]})),
        ("över_4kib", json.dumps({"op": "command", "a": ["x" * 5000]})),
    ]


def broken_first(key: str) -> list[tuple[str, str | bytes]]:
    """Trasiga första meddelanden."""
    return [
        ("ingen_json", "hej"),
        ("lista", "[1, 2]"),
        ("djup", _deep(2000)),
        ("okänd_op", '{"op": "delete"}'),
        ("område_tal", json.dumps({"op": "enter", "area": 5, "player": key})),
        ("nyckel_objekt", '{"op": "enter", "area": "karibien", "player": {"a": 1}}'),
        ("nyckel_lång", json.dumps({"op": "enter", "area": "karibien", "player": "A" * 3000})),
        ("rum_objekt", '{"op": "join", "code": {"x": []}}'),
        ("utf8", b"\x80\x81"),
        ("över_4kib", "x" * 9000),
    ]


class Larm:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def flag(self, typ: str, text: str) -> None:
        self.items.append({"typ": typ, "text": text})
        print(f"LARM {typ}: {text}", flush=True)


class Prov:
    def __init__(self, url: str, http: str, server_pid: int, data: Path, seconds: float, mem_cap: float,
                 seed: int) -> None:
        self.url, self.http, self.server_pid, self.data = url, http, server_pid, data
        self.seconds, self.mem_cap = seconds, mem_cap
        self.rng = random.Random(seed)
        self.larm = Larm()
        self.traffic: list[str] = []            # allt som någon klient fått
        self.stop = asyncio.Event()
        self.done: Counter = Counter()          # angreppen som stoppades som de skulle
        self.honest_now = [0, 0]
        self.honest_gap = [0.0, 0.0]
        self.mem_max = 0.0
        self.area_pid: int | None = None

    # ------------------------------------------------------------------ nätet
    async def connect(self, addr: str):
        from websockets.asyncio.client import connect
        from kalibrering.server_matning import ORIGIN
        return await connect(self.url, origin=ORIGIN, max_size=None, open_timeout=10,
                             additional_headers={"X-Forwarded-For": addr}, compression="deflate")

    async def recv(self, ws, timeout: float) -> str | None:
        """Nästa meddelande (sparat i trafiken), eller None: stängd eller tyst."""
        try:
            m = await asyncio.wait_for(ws.recv(), timeout)
        except Exception:
            return None
        text = m if isinstance(m, str) else m.decode(errors="replace")
        self.traffic.append(text)
        return text

    async def answer(self, ws, timeout: float = 15.0) -> tuple[str, str]:
        """Hur servern svarade: ("fel", text), ("stängd", kod) eller ("hello"/"push", "") ; läser tills något
        avgörande kommer."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            text = await self.recv(ws, end - time.monotonic())
            if text is None:
                code = ws.close_code
                return ("stängd", str(code)) if code is not None else ("tyst", "")
            try:
                msg = json.loads(text)
            except ValueError:
                continue
            if "error" in msg:
                return "fel", str(msg["error"])
            if "hello" in msg:
                return "hello", ""
        return "tyst", ""

    async def enter(self, addr: str, key: str):
        """(ws, hello) eller (None, felet)."""
        ws = await self.connect(addr)
        await ws.send(json.dumps({"op": "enter", "area": "karibien", "player": key}))
        text = await self.recv(ws, 60)
        if text is None:
            await ws.close()
            return None, f"stängd {ws.close_code}"
        msg = json.loads(text)
        if "error" in msg:
            await ws.close()
            return None, msg["error"]
        return ws, msg["hello"]

    async def drain(self, ws, seconds: float) -> list[str]:
        out = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            t = await self.recv(ws, max(0.01, end - time.monotonic()))
            if t is None:
                break
            out.append(t)
        return out

    # ------------------------------------------------------------------ kaptenerna
    async def honest(self, i: int) -> None:
        from server.spelare import new_key
        ws, hello = await self.enter(HONEST[i], new_key())
        if ws is None:
            self.larm.flag("kapten_märkte", f"kapten {i} kom inte in: {hello}")
            return
        await ws.send(json.dumps({"op": "command", "a": ["tid 10"]}))
        last = time.monotonic()
        next_order = last + ORDER_EVERY_S
        course = 0
        try:
            while not self.stop.is_set():
                text = await self.recv(ws, 1.0)
                now = time.monotonic()
                if text is None:
                    if ws.close_code is not None:
                        self.larm.flag("kapten_märkte", f"kapten {i}: anslutningen stängdes ({ws.close_code})")
                        return
                else:
                    msg = json.loads(text)
                    if "error" in msg:
                        self.larm.flag("kapten_märkte", f"kapten {i} fick felet {msg['error']!r}")
                        return
                    if "push" in msg:
                        self.honest_gap[i] = max(self.honest_gap[i], now - last)
                        last = now
                        self.honest_now[i] = max(self.honest_now[i], int(msg["push"]["s"].get("now", 0)))
                if now - last > GAP_S:
                    self.honest_gap[i] = max(self.honest_gap[i], now - last)
                if now >= next_order:
                    next_order = now + ORDER_EVERY_S
                    course = (course + 37) % 360
                    await ws.send(json.dumps({"op": "command", "a": [f"kurs {course:03d}"]}))
        finally:
            await ws.close()

    # ------------------------------------------------------------------ angreppen
    def expect(self, ok: bool, what: str, got: str) -> None:
        if ok:
            self.done[what.split(":")[0]] += 1
        else:
            self.larm.flag("gräns_saknas", f"{what}: {got}")

    async def attack_junk(self) -> None:
        """Skräp efter inträdet, från två adresser med en nyckel var (högst 10 anslutningar i minuten per adress)."""
        from server.spelare import new_key
        items = broken_after()
        for part, addr in ((items[:7], "203.0.113.1"), (items[7:], "203.0.113.2")):
            key = new_key()
            for name, payload in part:
                ws, hello = await self.enter(addr, key)
                if ws is None:
                    if hello == "båten har redan en kapten":         # den förra är inte släppt än
                        await asyncio.sleep(1.0)
                        ws, hello = await self.enter(addr, key)
                    if ws is None:
                        self.larm.flag("undantag", f"skräp {name}: kom inte in ({hello})")
                        continue
                await self.drain(ws, 0.3)
                await ws.send(payload)
                kind, text = await self.answer(ws)
                ok = (kind == "fel" and text == "felaktigt meddelande") or (name == "över_4kib" and kind == "stängd")
                self.expect(ok, f"skräp:{name}", f"{kind} {text}")
                await ws.close()

    async def attack_first(self) -> None:
        from server.spelare import new_key
        items = broken_first(new_key())
        for j, (name, payload) in enumerate(items):
            ws = await self.connect(f"203.0.113.{10 + j // 5}")
            await ws.send(payload)
            kind, text = await self.answer(ws)
            self.expect(kind in ("fel", "stängd") and kind != "hello", f"första:{name}", f"{kind} {text}")
            await ws.close()

    async def attack_flood(self) -> None:
        from server.granser import TOO_FAST
        from server.spelare import new_key
        ws, hello = await self.enter("203.0.113.3", new_key())
        if ws is None:
            self.larm.flag("undantag", f"flod: kom inte in ({hello})")
            return
        sent = 0
        try:
            for _ in range(2000):
                await ws.send(json.dumps({"op": "command", "a": ["kurs 090"]}))
                sent += 1
        except Exception:
            pass
        kind, text = await self.answer(ws, 10)
        self.expect(kind == "fel" and text == TOO_FAST, "flod", f"{kind} {text} efter {sent} skickade")
        self.done["flod_skickade"] = sent
        await ws.close()

    async def attack_marks(self) -> None:
        from server.granser import MARKS_PER_HOUR
        from server.spelare import new_key
        ws, hello = await self.enter("203.0.113.4", new_key())
        if ws is None:
            self.larm.flag("undantag", f"fel: kom inte in ({hello})")
            return
        noted = 0
        for k in range(MARKS_PER_HOUR * 3):
            await ws.send(json.dumps({"op": "command", "a": [f"fel prov {k}"]}))
            for t in await self.drain(ws, 0.4):
                noted += json.loads(t).get("push", {}).get("noted", 0)
        for t in await self.drain(ws, 2.0):
            noted += json.loads(t).get("push", {}).get("noted", 0)
        self.expect(0 < noted <= MARKS_PER_HOUR, "fel", f"{noted} antecknade av {MARKS_PER_HOUR * 3}")
        # båtarna: adressen har en; en andra går, en tredje inte
        from server.granser import TOO_MANY_BOATS
        ws2, h2 = await self.enter("203.0.113.4", new_key())
        ws3, h3 = await self.enter("203.0.113.4", new_key())
        self.expect(ws2 is not None and ws3 is None and h3 == TOO_MANY_BOATS, "båtar",
                    f"andra {'in' if ws2 else h2}, tredje {'in' if ws3 else h3}")
        for w in (ws, ws2, ws3):
            if w is not None:
                await w.close()

    async def attack_keys(self) -> None:
        from server.granser import NEW_KEYS_PER_HOUR, TOO_MANY_KEYS
        from server.spelare import new_key
        answers = []
        for _ in range(NEW_KEYS_PER_HOUR + 1):
            ws, h = await self.enter("203.0.113.5", new_key())
            answers.append("in" if ws is not None else h)
            if ws is not None:
                await self.drain(ws, 0.3)
                await ws.close()
                await asyncio.sleep(0.5)
        self.expect(answers[-1] == TOO_MANY_KEYS and TOO_MANY_KEYS not in answers[:-1], "nycklar", str(answers))

    async def attack_connections(self) -> None:
        from server.granser import CONNECTIONS_PER_MIN
        from server.lobby import MAX_CONNECTIONS_PER_IP
        held, refused = [], 0
        for _ in range(CONNECTIONS_PER_MIN + 5):
            try:
                ws = await self.connect("203.0.113.6")
            except Exception:
                refused += 1
                continue
            await asyncio.sleep(0.05)
            if ws.close_code is not None or (await self.recv(ws, 0.2)) is None and ws.close_code is not None:
                refused += 1
                continue
            held.append(ws)
        open_now = [w for w in held if w.close_code is None]
        self.expect(len(open_now) <= MAX_CONNECTIONS_PER_IP and refused >= 5, "anslutningar",
                    f"{len(open_now)} öppna, {refused} nej")
        # de tysta stängs efter HELLO_TIMEOUT_S
        from server.app import HELLO_TIMEOUT_S
        await asyncio.sleep(HELLO_TIMEOUT_S + 3)
        still = [w for w in open_now if w.close_code is None]
        self.expect(not still, "tysta", f"{len(still)} tysta anslutningar öppna efter {HELLO_TIMEOUT_S} s")
        for w in held:
            await w.close()

    async def attack_storm(self) -> None:
        """Många adresser, var och en med några trasiga anslutningar i snabb följd."""
        tasks = []
        for a in range(40):
            tasks.append(self._storm_one(f"203.0.113.{100 + a}"))
        await asyncio.gather(*tasks)

    async def _storm_one(self, addr: str) -> None:
        for _ in range(4):
            try:
                ws = await self.connect(addr)
                await ws.send(self.rng.choice(["{", "[]", '{"op":"join","code":"ZZZZ"}', _deep(1200)]))
                kind, _ = await self.answer(ws, 10)
                self.expect(kind in ("fel", "stängd"), "storm", kind)
                await ws.close()
            except Exception as e:
                self.larm.flag("gräns_saknas", f"storm: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------ vakten
    async def sample(self) -> None:
        from kalibrering.omraden_last import area_of, children
        from kalibrering.server_matning import ps
        while True:
            try:
                kids = children(self.server_pid)
                total = ps(self.server_pid)[0] + sum(ps(p)[0] for p in kids)
                self.mem_max = max(self.mem_max, total)
                if total > self.mem_cap:
                    self.larm.flag("minne", f"{total:.0f} MB över taket {self.mem_cap:.0f} MB")
                area = [p for p in kids if area_of(p) == "karibien"]
                if area and self.area_pid is None:
                    self.area_pid = area[0]
                elif self.area_pid is not None and not self.stop.is_set() and area != [self.area_pid]:
                    self.larm.flag("områdets_process", f"pid {self.area_pid} ⇒ {area}")
                    self.area_pid = area[0] if area else None
                with urllib.request.urlopen(self.http + "/halsa", timeout=5) as r:
                    json.loads(r.read())
            except (IndexError, ValueError):
                pass
            except Exception as e:
                self.larm.flag("server", f"hälsan: {type(e).__name__}: {e}")
            await asyncio.sleep(SAMPLE_S)

    async def run(self) -> None:
        sampler = asyncio.ensure_future(self.sample())
        honest = [asyncio.ensure_future(self.honest(i)) for i in range(2)]
        await asyncio.sleep(8)                      # kaptenerna inne och havet går
        now0, wall0 = list(self.honest_now), time.monotonic()
        # nycklarna sist: varje ny nyckel tar en ledig båt för gott, och de andra angreppen behöver sina
        phases = [[self.attack_junk(), self.attack_first(), self.attack_flood(), self.attack_marks(),
                   self.attack_connections(), self.attack_storm()], [self.attack_keys()]]

        async def guard(coro):
            try:
                await coro
            except Exception as e:
                tb = traceback.format_exc().splitlines()
                self.larm.flag("undantag", f"{type(e).__name__}: {e} | {' / '.join(tb[-4:])}")
        t0 = time.monotonic()
        for attacks in phases:
            await asyncio.gather(*(guard(a) for a in attacks))
        await asyncio.sleep(max(0.0, self.seconds - (time.monotonic() - t0)))
        wall = time.monotonic() - wall0
        for i in range(2):
            # havet ska inte stå: minst halva tid 1 (angriparna inne i området ber inte om tid 10, och takten är den
            # lägsta önskan, `docs/TODO.md`)
            if self.honest_now[i] - now0[i] < STANDS_F * wall:
                self.larm.flag("kapten_märkte", f"kapten {i}: havet gick {self.honest_now[i] - now0[i]} s på "
                               f"{wall:.0f} s")
            if self.honest_gap[i] > GAP_S:
                self.larm.flag("kapten_märkte", f"kapten {i}: {self.honest_gap[i]:.1f} s utan sändning")
        self.stop.set()
        await asyncio.gather(*honest, return_exceptions=True)
        sampler.cancel()


def truth_ids(state) -> set[str]:
    """De sanna id:na i havet (fartyg, båtar): värdena under "id" som ser ut som ett."""
    out: set[str] = set()
    stack = [state]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            i = v.get("id")
            if isinstance(i, str) and TRUTH_ID.match(i):
                out.add(i)
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
    return out


def files_with_addresses(root: Path) -> list[str]:
    bad = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        data = p.read_bytes()
        if p.suffix == ".gz":
            try:
                data = gzip.decompress(data)
            except OSError:
                pass
        if ADDR.search(data.decode(errors="replace")):
            bad.append(str(p.relative_to(root)))
    return bad


def run(seconds: float = 150.0, mem_cap: float = 256.0, seed: int = 1, out: Path | None = OUT) -> dict:
    from kalibrering.server_matning import free_port
    from server.omrade import area_path
    from server import sparande
    port = free_port()
    data = Path(tempfile.mkdtemp(prefix="k114-fuzz-"))
    log_path = data.parent / (data.name + ".server.log")
    env = {k: v for k, v in os.environ.items() if k not in ("K114_PROVOMRADEN", "STATE_DIRECTORY")}
    t0 = time.monotonic()
    with open(log_path, "w") as err:
        proc = subprocess.Popen([sys.executable, "-c", START.format(port=port, data=str(data))], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=err, text=True)
    prov = Prov(f"ws://127.0.0.1:{port}/k114", f"http://127.0.0.1:{port}/k114", proc.pid, data, seconds, mem_cap,
                seed)
    try:
        if proc.stdout.readline().strip() != "lyssnar":
            prov.larm.flag("server", "servern startade inte")
        else:
            asyncio.run(prov.run())
            if proc.poll() is not None:
                prov.larm.flag("server", f"servern dog ({proc.returncode})")
            end = time.monotonic() + 40                    # den siste har gått: området sparas och stängs
            while time.monotonic() < end:
                with urllib.request.urlopen(prov.http + "/halsa", timeout=5) as r:
                    if json.loads(r.read())["omraden"] == 0:
                        break
                time.sleep(1)
    except Exception as e:
        prov.larm.flag("undantag", f"{type(e).__name__}: {e}")
    finally:
        proc.terminate()
        try:
            proc.wait(60)
        except subprocess.TimeoutExpired:
            proc.kill()
    lines = [ln for ln in log_path.read_text(errors="replace").splitlines() if ln.strip()]
    for ln in [ln for ln in lines if not LOG_OK.match(ln)][:20]:
        prov.larm.flag("serverlogg", ln[:300])
    if any(ADDR.search(ln) for ln in lines):
        prov.larm.flag("adress_i_klartext", "en adress i serverns logg")
    for f in files_with_addresses(data):
        prov.larm.flag("adress_i_klartext", f"en adress i {f}")
    if not (data / "salt").exists():
        prov.larm.flag("adress_i_klartext", "inget salt i datamappen")
    ids: set[str] = set()
    try:
        ids = truth_ids(sparande.read(area_path(data, "karibien")))
    except Exception as e:
        prov.larm.flag("undantag", f"sparfilen: {type(e).__name__}: {e}")
    if len(ids) < 3:
        prov.larm.flag("undantag", f"för få sanna id:n i havet att pröva ({sorted(ids)})")
    traffic = "\n".join(prov.traffic)
    leaked = sorted(i for i in ids if re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", traffic))
    if leaked:
        prov.larm.flag("sanning", f"{', '.join(leaked[:10])} i trafiken till klienterna")
    result = {"frö": seed, "sekunder": seconds, "vägg_min": round((time.monotonic() - t0) / 60, 1),
              "stoppade": dict(prov.done), "kaptenernas_hav_s": prov.honest_now,
              "längsta_lucka_s": [round(g, 1) for g in prov.honest_gap], "minne_mb_topp": round(prov.mem_max),
              "sanna_id": len(ids), "trafik_mb": round(len(traffic) / 1e6, 1),
              "gränsrader": sum(1 for ln in lines if LOG_OK.match(ln)), "larm": prov.larm.items}
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        (out / f"fuzz-{seed}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
        shutil.copy(log_path, out / f"fuzz-{seed}.server.log")
    shutil.rmtree(data, ignore_errors=True)
    log_path.unlink(missing_ok=True)
    return result


def parse(argv: list[str]) -> dict:
    a = {"sekunder": "150", "minne": "256", "frö": "1"}
    for x in argv:
        k, _, v = x.partition("=")
        if k not in a:
            raise SystemExit(f"okänt argument {x!r}: {', '.join(a)}")
        a[k] = v
    return {"seconds": float(a["sekunder"]), "mem_cap": float(a["minne"]), "seed": int(a["frö"])}


def main(argv: list[str]) -> int:
    r = run(**parse(argv))
    print(json.dumps({k: v for k, v in r.items() if k != "larm"}, ensure_ascii=False))
    by = Counter(a["typ"] for a in r["larm"])
    print("larm: " + (", ".join(f"{k} {n}" for k, n in by.most_common()) or "inga"))
    return 1 if r["larm"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
