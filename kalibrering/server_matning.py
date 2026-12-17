"""Mätningen före gränserna (docs/SERVER.md § 6): flerspelets server med botar i övningsduellen.

Startar servern (`python -m server`) i en egen process, öppnar `rum` rum med två botar var (en skapar, en går med
på koden), sätter tidskomprimeringen och låter havet gå i `sekunder` på väggklockan. Botarna säger `ja` var 20:e
sekund och byter kurs då och då, som en spelare. Mäter serverns minne (RSS) före, efter och som högst, dess processortid per
rum och spelsekund, och trafiken till varje spelare: okomprimerat och uppskattat med deflate som websocketens
permessage-deflate (ett fönster per anslutning, `Z_SYNC_FLUSH` per meddelande).

    uv run python kalibrering/server_matning.py [rum] [tid] [sekunder]     # standard 4 rum, tid 1, 60 s; tid 1, 2, 5, 10, 30 eller 60
"""
from __future__ import annotations

import asyncio
import json
import resource
import socket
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

    def count(self, text: str) -> None:
        data = text.encode()
        self.raw += len(data)
        self.packed += len(self.z.compress(data) + self.z.flush(zlib.Z_SYNC_FLUSH))
        self.msgs += 1

    async def play(self, url: str, first: dict, scale: int, until: float, code: asyncio.Future | None) -> None:
        async with connect(url, origin=ORIGIN, max_size=None) as ws:
            await ws.send(json.dumps(first))
            hello = json.loads(await ws.recv())["hello"]
            if code is not None:
                code.set_result(hello["code"])
            await ws.send(json.dumps({"op": "command", "a": [f"tid {scale}"]}))
            last_ja = last_turn = last_scale = time.monotonic()
            turn = 0
            while time.monotonic() < until:
                try:
                    text = await asyncio.wait_for(ws.recv(), 0.5)
                except asyncio.TimeoutError:
                    continue
                self.count(text)
                push = json.loads(text).get("push")
                st = push.get("s") if push else None
                if isinstance(st, dict) and "now" in st:
                    self.now = st["now"]
                t = time.monotonic()
                if isinstance(st, dict) and st.get("time_scale", scale) != scale and t - last_scale >= 10:
                    last_scale = t              # ett larm satte takten till 1: be om den igen, som en spelare
                    await ws.send(json.dumps({"op": "command", "a": [f"tid {scale}"]}))
                if t - last_ja >= 20:
                    last_ja = t
                    await ws.send(json.dumps({"op": "command", "a": ["ja"]}))
                if t - last_turn >= 90:
                    last_turn, turn = t, turn + 1
                    await ws.send(json.dumps({"op": "command", "a": [f"kurs {(90 * turn + 45 * self.n) % 360:03d}"]}))


async def run(rooms: int, scale: int, seconds: float, url: str) -> list[Bot]:
    bots = []
    tasks = []
    until = time.monotonic() + seconds + 5
    for r in range(rooms):
        a, b = Bot(2 * r), Bot(2 * r + 1)
        bots += [a, b]
        code: asyncio.Future = asyncio.get_running_loop().create_future()
        tasks.append(asyncio.ensure_future(a.play(url, {"op": "create", "room": "duell-ovning"}, scale, until, code)))
        tasks.append(asyncio.ensure_future(b.play(url, {"op": "join", "code": await code}, scale, until, None)))
    await asyncio.gather(*tasks)
    return bots


def main() -> int:
    rooms = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    scale = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 60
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
    raw = sum(b.raw for b in bots) / len(bots) / wall
    packed = sum(b.packed for b in bots) / len(bots) / wall
    row = {"rum": rooms, "tid": scale, "vägg_s": round(wall), "spel_s_per_rum": round(game_s / rooms),
           "rss_mb_före": round(rss0), "rss_mb_efter": round(rss1), "rss_mb_topp": round(peak_mb),
           "mb_per_rum": round((peak_mb - rss0) / rooms, 1),
           "cpu_procent": round(100 * cpu / wall, 1), "ms_per_båt_och_spelsekund": round(1000 * cpu / max(1, 2 * game_s), 2),
           "kB_s_per_spelare": round(raw / 1024, 1), "kB_s_per_spelare_deflate": round(packed / 1024, 2),
           "MB_h_per_spelare_deflate": round(packed * 3600 / 1024 ** 2, 1),
           "meddelanden_s_per_spelare": round(sum(b.msgs for b in bots) / len(bots) / wall, 1)}
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
