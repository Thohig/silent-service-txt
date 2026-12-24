"""Det gemensamma för granskningens skript: koden som prövas (`K114_KOD`, annars det här trädet) och ett område i den egna processen.

Kör skripten från koden som ska prövas, med dess miljö:
    cd <arbetsträdet med main>; K114_KOD=$PWD uv run python <det här trädet>/docs/granskning/skript/<skript>.py
"""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

KOD = Path(os.environ.get("K114_KOD") or Path(__file__).resolve().parents[3])
sys.path[:0] = [str(KOD), str(KOD / "kalibrering")]

PHASE_W = None


def world_message(phase: str, number: int = 1, rev: int = 1) -> dict:
    """Ordern `varlden` som lobbyn skickar den, i läget `phase`, ur lobbyns egen klass."""
    from sim.epok import AGREEMENT_W, CRISIS_W, END_W
    from varld import PHASE_W as W
    w = AGREEMENT_W + 3600 if phase == "avtal" else W[phase]
    return {"op": "varlden", "nummer": number, "rev": rev, "w": w, "lage": phase, "steg": [], "slut_w": END_W,
            "nyheter": [], "slut_nara": False, "namn": [], "kamrater": [], "bragder": [], "forra": None}


class Hav:
    """Ett område (`server.omrade.Area`) med en klocka som skriptet drar."""

    def __init__(self, key: str, seed: int, phase: str = "fred", root: str | None = None, staff: int = 0, world="ja"):
        from server.omrade import Area
        self.dir = Path(root or tempfile.mkdtemp(prefix="k114-gr-"))
        (self.dir / "omraden").mkdir(exist_ok=True)
        self.path = self.dir / "omraden" / f"{key}.json.gz"
        self.now = time.monotonic()
        self.world = world_message(phase) if world == "ja" else world
        self.area = Area(key, self.path, seed, now=self.now, world=self.world, staff=staff)
        self.out: list = []
        self.key = key

    def enter(self, c: int, player: str | None = None, **kw):
        player = player or f"{random.Random(f'k{c}').getrandbits(128):032x}"
        got = self.area.enter(c, player, f"adr{c}", **kw)
        self.out += got
        return got

    def order(self, c: int, text: str):
        import json
        got = self.area.message(c, json.dumps({"op": "command", "a": [text]}))
        self.out += got
        return got

    def frame(self, dt: float = 1.0):
        self.now += dt
        got = self.area.frame(self.now)
        self.out += got
        return got

    def game(self, c: int):
        seat = self.area.conns.get(c)
        return self.area.room.games[seat.n] if seat is not None else None


# ---------------------------------------------------------------------- en riktig server i en egen process
START = """import asyncio, sys, os
from pathlib import Path
sys.path[:0] = [{kod!r}, {kod!r} + "/kalibrering"]
from server import granser
{fore}
from server.app import run
asyncio.run(run('127.0.0.1', {port}, None, ready=lambda p: print('lyssnar', p, flush=True), data=Path({data!r}), seed={seed}))
"""


class Lokal:
    """En lokal server (`python -m server --alla-origin`) i en egen process. lyft: utan gränserna per adress; fore: kod före starten
    (kortade väntetider, planterade fel); i områdenas processer går koden också om den står i `sitecustomize`."""

    def __init__(self, data=None, lyft: bool = False, fore: str = "", seed: int = 1, omraden: str = "", env: dict | None = None):
        import socket
        import subprocess
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        self.data = Path(data or tempfile.mkdtemp(prefix="k114-srv-"))
        self.log = self.data / "server.log"
        e = {**os.environ, "PYTHONPATH": str(KOD), **(env or {})}
        if omraden:                         # kod som körs i varje områdes process före den startar
            site = self.data / "site"
            site.mkdir(exist_ok=True)
            (site / "sitecustomize.py").write_text("import sys\nif any('server.omrade' in a for a in sys.orig_argv):\n    sys.path.insert(0, "
                                                   + repr(str(KOD)) + ")\n" + "\n".join("    " + r for r in omraden.splitlines()) + "\n")
            e["PYTHONPATH"] = f"{site}:{KOD}"
        code = START.format(kod=str(KOD), fore=("granser.lift()\n" if lyft else "") + fore, port=self.port, data=str(self.data), seed=seed)
        self.proc = subprocess.Popen([sys.executable, "-c", code], cwd=str(KOD), env=e, stdout=subprocess.PIPE,
                                     stderr=open(self.log, "ab"), text=True)
        assert "lyssnar" in self.proc.stdout.readline(), self.log.read_text()[-2000:]

    @property
    def url(self):
        return f"ws://127.0.0.1:{self.port}/k114"

    def http(self, path="omraden"):
        import json
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/k114/{path}", timeout=15) as r:
            return json.loads(r.read())

    def stop(self):
        self.proc.terminate()
        self.proc.wait(60)

    def loggen(self) -> str:
        return self.log.read_text()


class Klient:
    """En kapten över websocket, som sidan: numrerade sändningar, kvittenser och allt den fått i `raw`."""

    def __init__(self, srv: Lokal, addr: str, player: str | None = None):
        import secrets
        self.srv, self.addr, self.player = srv, addr, player or secrets.token_urlsafe(16)
        self.ws, self.hello, self.error, self.nr, self.lop = None, None, None, None, 0
        self.now, self.last, self.gap, self.state, self.raw, self.events, self.msgs = 0, time.monotonic(), 0.0, {}, 0, [], []
        self.keep = False
        self.task = None
        self.late = 0

    async def enter(self, area="karibien", timeout=60, **more):
        import asyncio
        import json
        from websockets.asyncio.client import connect
        self.hello = self.error = None
        self.ws = await connect(self.srv.url, max_size=None, open_timeout=20, additional_headers={"X-Forwarded-For": self.addr})
        await self.ws.send(json.dumps({"op": "enter", "area": area, "player": self.player, "kvitterar": True, **more}))
        self.last = time.monotonic()
        self.task = asyncio.ensure_future(self._read())
        end = time.monotonic() + timeout
        while self.hello is None and self.error is None and time.monotonic() < end and not self.task.done():
            await asyncio.sleep(0.02)
        return self

    async def _read(self):
        import json
        try:
            async for text in self.ws:
                t = time.monotonic()
                if self.hello is not None:
                    self.gap = max(self.gap, t - self.last)
                self.last = t
                self.raw += len(text)
                m = json.loads(text)
                if self.keep:
                    self.msgs.append(text)
                self.nr = m.get("nr", self.nr)
                if "hello" in m:
                    self.hello = m["hello"]
                if "error" in m:
                    self.error = m
                if "overfart" in m:
                    self.events.append(("overfart", m["overfart"]))
                if "push" in m:
                    self.state = m["push"]["s"]
                    self.now = max(self.now, int(self.state.get("now", 0)))
                    self.events += m["push"]["ev"]
        except Exception as e:
            self.closed = repr(e)

    async def order(self, text: str):
        import json
        self.lop += 1
        await self.ws.send(json.dumps({"op": "command", "a": [text], "sedd": self.nr or 0, "lop": self.lop}))

    async def close(self):
        if self.ws is not None:
            await self.ws.close()
        if self.task is not None:
            self.task.cancel()
