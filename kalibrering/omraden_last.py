"""Lasten med flera områden på en lokalt startad server (planens 5.6): båtar i världens områden genom lobbyn.

Som `varld_last.py` (havet i processen, utan nät, M3.6–3.7) men genom servern som den går på riktigt: `python -m server`
startas här med en tillfällig datamapp, och en bot per båt går in i ett område över websocketen
(`{"op": "enter", "area": …, "player": …}`), så att lobbyn startar en process per område (`server/omrade.py`) med
sändningarna, sparandet var 5:e spelminut och ramarna mellan processerna. Flera områden: mätningens kopior av Karibien
(`karibien_prov1` …, `server.omrade.PROV_ENV`, bara i mätningens egen serverprocess), så att två områden med 4 båtar
kan jämföras med ett med 8 (målet i planens 3.6: "ett område med 8 eller två med 4").

Botarna ber om tid `tid` (och igen efter 3 s om ett larm satt ned den, så att havet går i tid 10 nästan hela tiden:
takten är den lägsta bland kaptenerna, och med 8 botar och 10 s gick havet i ~4× när jagarna pingade), säger `ja` var
20:e s och byter kurs var 30:e spelminut, som en spelare. En båt som slutat (sänkt, hemkallad) går in igen med samma nyckel och får en ny båt, så att
området har lika många båtar hela tiden. Gränserna per adress lyfts i mätningens server (alla botar kommer från
127.0.0.1).

Mäter var 30:e s lobbyns och varje områdesprocess minne (RSS) och processortid (`ps`). Rapporten: per område spelade
timmar, minnet vid slutet och som högst, och processorn i andel av en kärna efter de första `varm` spelminuterna; och
allt tillsammans (lobbyn och områdena). Målet från 3.7: 8 båtar i tid 10 ~¼ kärna och ~110 MB här efter 6 h (~½ kärna
på servern).

    uv run python kalibrering/omraden_last.py [båtar per område=8] [timmar=6] [tid=10] [varm=10] [vägg_min=90]
    uv run python kalibrering/omraden_last.py 4,4 6        # två områden med 4 båtar var

Siffrorna gäller den här datorn (Macen); på servern mäts de i steget efter 5.6.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from websockets.asyncio.client import connect

from kalibrering.server_matning import ORIGIN, free_port, ps
from server.omrade import PROV_ENV, PROV_PREFIX
from server.spelare import new_key

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_S = float(os.environ.get("K114_PROV_S") or 30.0)
SCALE_AGAIN_S = 3.0                 # ett larm satte takten till 1: be om den igen efter så många sekunder


def area_keys(n: int) -> list[str]:
    return ["karibien"] + [f"{PROV_PREFIX}{i}" for i in range(1, n)]


class Bot:
    """En kapten i ett område: går in, ber om tiden, säger ja och girar; går in igen när båten slutat."""

    def __init__(self, area: str, n: int, scale: int) -> None:
        self.area, self.n, self.scale = area, n, scale
        self.player = new_key()
        self.now = 0.0
        self.boats = 0                      # båtar den haft (en ny när den förra slutat)
        self.errors: list[str] = []

    async def send(self, ws, text: str) -> None:
        await ws.send(json.dumps({"op": "command", "a": [text]}))

    async def play(self, url: str, until: float) -> None:
        while time.monotonic() < until:
            try:
                await self._boat(url, until)
            except Exception as e:          # ett nej eller en bruten anslutning: försök igen om en stund
                self.errors.append(f"{type(e).__name__}: {e}"[:200])
                await asyncio.sleep(2)

    async def _boat(self, url: str, until: float) -> None:
        async with connect(url, origin=ORIGIN, max_size=None, open_timeout=30) as ws:
            await ws.send(json.dumps({"op": "enter", "area": self.area, "player": self.player}))
            msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
            if "hello" not in msg:
                raise RuntimeError(f"servern sa nej: {msg.get('error', msg)}")
            self.boats += 1
            await self.send(ws, f"tid {self.scale}")
            last_ja = last_scale = time.monotonic()
            turn_at = None
            while time.monotonic() < until:
                try:
                    text = await asyncio.wait_for(ws.recv(), 0.5)
                except asyncio.TimeoutError:
                    continue
                msg = json.loads(text)
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                st = (msg.get("push") or {}).get("s")
                if not isinstance(st, dict):
                    continue
                self.now = max(self.now, float(st.get("now", 0)))
                if st.get("over"):
                    return                          # båten har slutat: in igen, en ny båt
                t = time.monotonic()
                if st.get("time_scale", self.scale) != self.scale and t - last_scale >= SCALE_AGAIN_S:
                    last_scale = t
                    await self.send(ws, f"tid {self.scale}")
                if t - last_ja >= 20:
                    last_ja = t
                    await self.send(ws, "ja")
                g = float(st.get("now", 0))
                if turn_at is None:
                    turn_at = g + 1800
                elif g >= turn_at:
                    turn_at = g + 1800
                    await self.send(ws, f"kurs {(90 * int(g // 1800) + 45 * self.n) % 360:03d}")


def children(pid: int) -> list[int]:
    out = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    return [int(p) for p in out]


def area_of(pid: int) -> str | None:
    """Områdets nyckel ur processens kommandorad (`python -m server.omrade NYCKEL FIL FRÖ`)."""
    out = subprocess.run(["ps", "-o", "args=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    if "server.omrade" in out:
        i = out.index("server.omrade")
        return out[i + 1] if i + 1 < len(out) else None
    return None


async def measure(per_area: list[int], hours: float, scale: int, warm_min: float, wall_min: float,
                  url: str, server_pid: int) -> dict:
    keys = area_keys(len(per_area))
    bots = [Bot(k, i, scale) for k, n in zip(keys, per_area) for i in range(n)]
    until = time.monotonic() + wall_min * 60
    tasks = []
    for b in bots:                              # en i taget: lobbyn startar processen för den första
        tasks.append(asyncio.ensure_future(b.play(url, until)))
        await asyncio.sleep(0.5)
    samples: list[dict] = []
    target = hours * 3600
    warm = warm_min * 60
    t0 = time.monotonic()
    while time.monotonic() < until:
        await asyncio.sleep(SAMPLE_S)
        row = {"vägg_s": round(time.monotonic() - t0), "lobby": ps(server_pid), "områden": {}}
        for pid in children(server_pid):
            key = area_of(pid)
            if key:
                try:
                    row["områden"][key] = ps(pid)
                except (IndexError, ValueError):
                    pass
        row["spel_s"] = {k: max((b.now for b in bots if b.area == k), default=0) for k in keys}
        samples.append(row)
        game = min(row["spel_s"].values())
        print(json.dumps({"vägg_s": row["vägg_s"], "spel_h": round(game / 3600, 2),
                          "rss_mb": {k: round(v[0]) for k, v in row["områden"].items()},
                          "lobby_mb": round(row["lobby"][0])}, ensure_ascii=False), flush=True)
        if game >= target:
            break
    until_now = time.monotonic()
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    return report(per_area, keys, scale, samples, warm, until_now - t0, bots)


def report(per_area, keys, scale, samples, warm, wall, bots) -> dict:
    """Rapporten ur proven: processorn efter `warm` spelsekunder (minsta området), minnet vid slutet och som högst."""
    first = next((s for s in samples if min(s["spel_s"].values()) >= warm), samples[0])
    last = samples[-1]
    span = max(1.0, last["vägg_s"] - first["vägg_s"])
    out = {"båtar": per_area, "tid": scale, "vägg_min": round(wall / 60, 1), "områden": {}}
    cpu_total = (last["lobby"][1] - first["lobby"][1]) / span
    rss_total = last["lobby"][0]
    for k, n in zip(keys, per_area):
        if k not in last["områden"] or k not in first["områden"]:
            out["områden"][k] = {"fel": "processen saknas i proven"}
            continue
        cpu = (last["områden"][k][1] - first["områden"][k][1]) / span
        game_span = last["spel_s"][k] - first["spel_s"][k]
        cpu_total += cpu
        rss_total += last["områden"][k][0]
        out["områden"][k] = {
            "båtar": n, "spel_h": round(last["spel_s"][k] / 3600, 2),
            "verklig_tid": round(game_span / span, 1),            # spelsekunder per väggsekund i mätningen
            "rss_mb_slut": round(last["områden"][k][0]),
            "rss_mb_topp": round(max(s["områden"].get(k, (0, 0))[0] for s in samples)),
            "kärna": round(cpu, 3),
            "ms_per_båt_och_spelsekund": round(1000 * cpu * span / max(1.0, n * game_span), 2),
            "båtar_som_slutat": sum(b.boats - 1 for b in bots if b.area == k and b.boats > 1),
        }
    out["lobby"] = {"rss_mb_slut": round(last["lobby"][0]),
                    "kärna": round((last["lobby"][1] - first["lobby"][1]) / span, 3)}
    out["allt"] = {"rss_mb": round(rss_total), "kärna": round(cpu_total, 3)}
    errs = [e for b in bots for e in b.errors]
    if errs:
        out["fel"] = errs[:10]
    return out


def main() -> int:
    args = sys.argv[1:]
    per_area = [int(x) for x in (args[0] if args else "8").split(",")]
    hours = float(args[1]) if len(args) > 1 else 6.0
    scale = int(args[2]) if len(args) > 2 else 10
    warm = float(args[3]) if len(args) > 3 else 10.0
    wall = float(args[4]) if len(args) > 4 else 90.0
    port = free_port()
    data = tempfile.mkdtemp(prefix="k114-omraden-")
    start = ("import asyncio, server.lobby as L\n"
             "L.MAX_CONNECTIONS_PER_IP = L.MAX_NEW_ROOMS_PER_IP_HOUR = 10 ** 6\n"
             "from pathlib import Path\n"
             "from server.app import run\n"
             f"asyncio.run(run('127.0.0.1', {port}, ready=lambda p: print('lyssnar', flush=True), data=Path({data!r})))\n")
    env = {**os.environ, PROV_ENV: str(len(per_area) - 1)}
    proc = subprocess.Popen([sys.executable, "-c", start], cwd=ROOT, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        proc.stdout.readline()                                   # "lyssnar"
        out = asyncio.run(measure(per_area, hours, scale, warm, wall, f"ws://127.0.0.1:{port}/k114", proc.pid))
    finally:
        proc.terminate()
        try:
            proc.wait(60)                                        # områdena sparas innan lobbyn går
        except subprocess.TimeoutExpired:
            proc.kill()
    shutil.rmtree(data, ignore_errors=True)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
