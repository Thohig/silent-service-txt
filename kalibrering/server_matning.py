"""Mätningen före gränserna (docs/SERVER.md § 6): flerspelets server med botar i övningsduellen.

Startar servern (`python -m server`) i en egen process, öppnar `rum` rum med två botar var (en skapar, en går med
på koden), sätter tidskomprimeringen och låter havet gå i `sekunder` på väggklockan. Botarna säger `ja` var 20:e
sekund och byter kurs då och då, som en spelare. Mäter serverns minne (RSS) före, efter och som högst, dess processortid per
rum och spelsekund, och trafiken till varje spelare: okomprimerat och uppskattat med deflate som websocketens
permessage-deflate (ett fönster per anslutning, `Z_SYNC_FLUSH` per meddelande).

    uv run python kalibrering/server_matning.py [rum] [tid] [sekunder]     # standard 4 rum, tid 1, 60 s; tid 1, 2, 5, 10, 30 eller 60

Mot den riktiga servern (adressen bara på kommandoraden, aldrig i repot; gränserna per adress gäller där, så högst
ett rum med två botar av tre anslutningar och sex nya rum i timmen):

    uv run python kalibrering/server_matning.py 1 10 300 --mot wss://<namn>/k114 \
        --stats "ssh hetzner systemctl show k114 -p MemoryCurrent,MemoryPeak,CPUUsageNSec,IPEgressBytes"

Då läses tjänstens minne, processortid och utgående trafik ur systemd före och efter (`--stats`; det är hela
tjänstens, och trafiken går till Caddy över 127.0.0.1, så skriptet säger ifrån om andra har rum på servern), och
botarna mäter fördröjningen: websocketens ping fram och tillbaka var 5:e s, och `order_ms`, tiden från en kursorder
till första sändningen efter den (servern sänder direkt efter en order; en sändning från klockan som råkar komma
emellan gör värdet något för kort, mest i hög tid, så siffran är bäst i tid 1). Besättningens svar ("Jest, kurs …")
kommer genom rapportkön några spelsekunder senare, med flit, och räknas inte här.
"""
from __future__ import annotations

import asyncio
import json
import urllib.request
import resource
import shlex
import socket
import statistics
import subprocess
import sys
import time
import zlib
from pathlib import Path

from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://thohig.github.io"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ps(pid: int) -> tuple[float, float]:
    """(RSS i MB, processortid i s) för processen."""
    out = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    rss, t = int(out[0]) / 1024, out[1]
    parts = [float(p) for p in t.replace("-", ":").split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return rss, sec


class Bot:
    def __init__(self, n: int) -> None:
        self.n = n
        self.raw = 0
        self.packed = 0
        self.msgs = 0
        self.now = 0
        self.z = zlib.compressobj(6, zlib.DEFLATED, -15)
        self.z12 = zlib.compressobj(6, zlib.DEFLATED, -12, 5)   # websockets standard: fönster 12 bitar, memLevel 5
        self.packed12 = 0
        self.ping_ms: list[float] = []
        self.order_ms: list[float] = []
        self.sent_t: float | None = None

    async def send(self, ws, text: str, timed: bool = False) -> None:
        if timed:
            self.sent_t = time.monotonic()
        await ws.send(json.dumps({"op": "command", "a": [text]}))

    def count(self, text: str) -> None:
        data = text.encode()
        self.raw += len(data)
        self.packed += len(self.z.compress(data) + self.z.flush(zlib.Z_SYNC_FLUSH))
        self.packed12 += len(self.z12.compress(data) + self.z12.flush(zlib.Z_SYNC_FLUSH))
        self.msgs += 1

    async def play(self, url: str, first: dict, scale: int, until: float, code: asyncio.Future | None) -> None:
        try:
            await self._play(url, first, scale, until, code)
        except BaseException as e:
            if code is not None and not code.done():
                code.set_exception(e)               # annars väntar den andra botten på koden för alltid
            raise

    async def _play(self, url: str, first: dict, scale: int, until: float, code: asyncio.Future | None) -> None:
        async with connect(url, origin=ORIGIN, max_size=None, open_timeout=15) as ws:
            await ws.send(json.dumps(first))
            msg = json.loads(await asyncio.wait_for(ws.recv(), 15))
            if "hello" not in msg:
                raise RuntimeError(f"servern sa nej: {msg.get('error', msg)}")
            hello = msg["hello"]
            if code is not None:
                code.set_result(hello["code"])
            await self.send(ws, f"tid {scale}")
            last_ja = last_turn = last_scale = time.monotonic()
            turn = 0
            pinger = asyncio.ensure_future(self.pings(ws, until))
            while time.monotonic() < until:
                try:
                    text = await asyncio.wait_for(ws.recv(), 0.5)
                except asyncio.TimeoutError:
                    continue
                self.count(text)
                push = json.loads(text).get("push")
                if push is not None and self.sent_t is not None:
                    ms = 1000 * (time.monotonic() - self.sent_t)
                    if ms < 2000:                   # annars kom inget direkt: ingen mätning
                        self.order_ms.append(ms)
                    self.sent_t = None
                st = push.get("s") if push else None
                if isinstance(st, dict) and "now" in st:
                    self.now = st["now"]
                t = time.monotonic()
                if isinstance(st, dict) and st.get("time_scale", scale) != scale and t - last_scale >= 10:
                    last_scale = t              # ett larm satte takten till 1: be om den igen, som en spelare
                    await self.send(ws, f"tid {scale}")
                if t - last_ja >= 20:
                    last_ja = t
                    await self.send(ws, "ja")
                if t - last_turn >= 30:
                    last_turn, turn = t, turn + 1
                    await self.send(ws, f"kurs {(90 * turn + 45 * self.n) % 360:03d}", timed=True)
            pinger.cancel()

    async def pings(self, ws, until: float) -> None:
        """Websocketens ping fram och tillbaka var 5:e s (pongen besvaras av servern direkt)."""
        while time.monotonic() < until - 5:
            await asyncio.sleep(5)
            t = time.monotonic()
            await (await ws.ping())
            self.ping_ms.append(1000 * (time.monotonic() - t))


async def run(rooms: int, scale: int, seconds: float, url: str) -> list[Bot]:
    bots = []
    tasks = []
    until = time.monotonic() + seconds + 5
    for r in range(rooms):
        a, b = Bot(2 * r), Bot(2 * r + 1)
        bots += [a, b]
        code: asyncio.Future = asyncio.get_running_loop().create_future()
        tasks.append(asyncio.ensure_future(a.play(url, {"op": "create", "room": "duell-ovning"}, scale, until, code)))
        try:
            room_code = await asyncio.wait_for(code, 30)
        except BaseException:
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        tasks.append(asyncio.ensure_future(b.play(url, {"op": "join", "code": room_code}, scale, until, None)))
    await asyncio.gather(*tasks)
    return bots


def systemd_stats(cmd: str) -> dict[str, int]:
    """`systemctl show -p …` (lokalt eller genom ssh) som tal; det som saknas eller är [not set] utelämnas."""
    try:
        res = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print(f"--stats svarade inte inom 60 s: {cmd}", file=sys.stderr)
        return {}
    if res.returncode != 0:
        print(f"--stats misslyckades ({res.returncode}): {res.stderr.strip()[:200]}", file=sys.stderr)
        return {}
    out = res.stdout
    stats = {}
    for line in out.splitlines():
        k, _, v = line.partition("=")
        if v.isdigit():
            stats[k] = int(v)
    return stats


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * len(xs)))], 1)


def latency(bots: list[Bot]) -> dict:
    ping = [x for b in bots for x in b.ping_ms]
    order = [x for b in bots for x in b.order_ms]
    return {"ping_ms_median": round(statistics.median(ping), 1) if ping else None, "ping_ms_p95": pct(ping, 0.95),
            "order_ms_median": round(statistics.median(order), 1) if order else None, "order_ms_p95": pct(order, 0.95),
            "order_n": len(order)}


def traffic(bots: list[Bot], wall: float) -> dict:
    raw = sum(b.raw for b in bots) / len(bots) / wall
    packed = sum(b.packed for b in bots) / len(bots) / wall
    packed12 = sum(b.packed12 for b in bots) / len(bots) / wall
    return {"kB_s_per_spelare": round(raw / 1024, 1), "kB_s_per_spelare_deflate": round(packed / 1024, 2),
            "kB_s_per_spelare_deflate_12": round(packed12 / 1024, 2),
            "MB_h_per_spelare_deflate": round(packed * 3600 / 1024 ** 2, 1),
            "meddelanden_s_per_spelare": round(sum(b.msgs for b in bots) / len(bots) / wall, 1)}


def health(url: str) -> dict | None:
    """`/k114/halsa` bredvid websocketen (wss://namn/k114 → https://namn/k114/halsa)."""
    h = url.replace("wss://", "https://", 1).replace("ws://", "http://", 1).rstrip("/") + "/halsa"
    try:
        with urllib.request.urlopen(h, timeout=10) as resp:
            return json.loads(resp.read())
    except Exception as e:                          # noqa: BLE001 – en mätning, inte en tjänst
        print(f"hälsan svarade inte ({h}): {e}", file=sys.stderr)
        return None


def remote(rooms: int, scale: int, seconds: float, url: str, stats_cmd: str | None) -> int:
    if 2 * rooms > 3:
        print("mot servern högst 1 rum: lobbyn tar 3 anslutningar per adress", file=sys.stderr)
        return 2
    h0 = health(url)
    if h0 and h0.get("alla_rum", 0):
        print(f"andra har rum på servern ({h0}): systemd räknar deras last som botarnas. Försök senare.",
              file=sys.stderr)
        return 2
    s0 = systemd_stats(stats_cmd) if stats_cmd else {}
    t0 = time.monotonic()
    bots = asyncio.run(run(rooms, scale, seconds, url))
    wall = time.monotonic() - t0
    s1 = systemd_stats(stats_cmd) if stats_cmd else {}
    h1 = health(url)
    game_s = sum(b.now for b in bots[::2])
    row = {"rum": rooms, "tid": scale, "vägg_s": round(wall), "spel_s_per_rum": round(game_s / rooms)}
    if "MemoryCurrent" in s0:
        row["minne_mb_före"] = round(s0["MemoryCurrent"] / 2 ** 20)
    if "MemoryCurrent" in s1:
        row["minne_mb_efter"] = round(s1["MemoryCurrent"] / 2 ** 20)
    if "MemoryPeak" in s1:
        row["minne_mb_topp_sedan_start"] = round(s1["MemoryPeak"] / 2 ** 20)
    if "CPUUsageNSec" in s1 and "CPUUsageNSec" in s0:
        cpu = (s1["CPUUsageNSec"] - s0["CPUUsageNSec"]) / 1e9
        row |= {"cpu_procent": round(100 * cpu / wall, 1),
                "ms_per_båt_och_spelsekund": round(1000 * cpu / max(1, 2 * game_s), 2)}
    if "IPEgressBytes" in s1 and "IPEgressBytes" in s0:
        row["ut_kB_s_per_spelare_tjänsten"] = round((s1["IPEgressBytes"] - s0["IPEgressBytes"]) / len(bots) / wall / 1024, 2)
    row |= traffic(bots, wall) | latency(bots)
    if h1 is not None:
        row["rum_efter"] = h1.get("alla_rum")    # botarnas rum står kvar en stund; fler än det: andra spelade under tiden
    print(json.dumps(row, ensure_ascii=False))
    return 0


def main() -> int:
    args = sys.argv[1:]
    url = stats_cmd = None
    if "--mot" in args:
        i = args.index("--mot")
        url = args[i + 1]
        del args[i:i + 2]
    if "--stats" in args:
        i = args.index("--stats")
        stats_cmd = args[i + 1]
        del args[i:i + 2]
    rooms = int(args[0]) if len(args) > 0 else 4
    scale = int(args[1]) if len(args) > 1 else 1
    seconds = float(args[2]) if len(args) > 2 else 60
    if url:
        return remote(rooms, scale, seconds, url, stats_cmd)
    port = free_port()
    # Botarna kommer alla från 127.0.0.1: gränserna per adress lyfts bara i mätningens egen serverprocess.
    start = ("import asyncio, server.lobby as L\n"
             "L.MAX_CONNECTIONS_PER_IP = L.MAX_NEW_ROOMS_PER_IP_HOUR = 10 ** 6\n"
             "from server.app import run\n"
             f"asyncio.run(run('127.0.0.1', {port}, ready=lambda p: print('lyssnar', flush=True)))\n")
    proc = subprocess.Popen([sys.executable, "-c", start], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        proc.stdout.readline()                                   # "lyssnar"
        rss0, cpu0 = ps(proc.pid)
        t0 = time.monotonic()
        bots = asyncio.run(run(rooms, scale, seconds, f"ws://127.0.0.1:{port}/k114"))
        wall = time.monotonic() - t0
        rss1, cpu1 = ps(proc.pid)
    finally:
        proc.terminate()
        proc.wait(5)
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    peak_mb = peak / 1024 ** 2 if sys.platform == "darwin" else peak / 1024       # byte på macOS, kB på Linux
    game_s = sum(b.now for b in bots[::2])                       # spelsekunder, en gång per rum
    cpu = cpu1 - cpu0
    row = {"rum": rooms, "tid": scale, "vägg_s": round(wall), "spel_s_per_rum": round(game_s / rooms),
           "rss_mb_före": round(rss0), "rss_mb_efter": round(rss1), "rss_mb_topp": round(peak_mb),
           "mb_per_rum": round((peak_mb - rss0) / rooms, 1),
           "cpu_procent": round(100 * cpu / wall, 1), "ms_per_båt_och_spelsekund": round(1000 * cpu / max(1, 2 * game_s), 2)}
    row |= traffic(bots, wall) | latency(bots)
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
