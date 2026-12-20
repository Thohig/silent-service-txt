"""Världens områden på servern: en process per aktivt område (`docs/VARLDEN.md` § 10, planens M5.1).

Ett område utan båtar har ingen process, bara en sparfil (`<datamapp>/omraden/<nyckel>.json`). Lobbyn
(`server/app.py`) startar områdets process när en båt går in (`{"op": "enter", "area": "karibien"}`), och ber den
spara och stänga när den sista går. Processen läser sparfilen om den finns (`Sea.from_state`, `sim/state.py`), annars
bygger den området ur ett frö; ett område där alla båtar slutat (sänkta, hemkallade) börjar om med ett nytt frö,
och den gamla filen står kvar som `<nyckel>.slut.json`.

Delarna:
- `Area`: området i en process, utan nät och utan processer (testerna kör den direkt): rummet (`sim.net.Room`) med
  båtarna, anslutningarna som nummer, klockan (`sim.net.Clock`) och sparandet. Platsernas nycklar sparas med havet,
  så att en kapten med nyckeln får tillbaka sin båt också efter att området stängts.
- `main` (`python -m server.omrade NYCKEL FIL FRÖ`): processen. Order på stdin, en JSON-rad per meddelande
  (`enter`, `msg`, `leave`, `close`); svaren på stdout som ramar (`frame`): en rubrik `"<anslutning> <sort> <längd>\\n"`
  och sedan texten, sorterna `o` (skicka till anslutningen), `e` (fel: stäng anslutningen) och `x` (sparat, stänger).
  Allt annat som skrivs till stdout går till stderr. Tar stdin slut (lobbyn borta) eller kommer SIGTERM/SIGINT:
  spara och sluta.
- `AreaProcess` och `Areas`: lobbyns sida, en process per område.

Ingen spelare syns i filen: bara havet, båtarna och platsernas nycklar (`docs/FLERSPEL.md` § 4).
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import signal
import sys
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from sim.net import Clock, Room, Seat
from sim.sea import Sea

FORMAT = "k114-omrade"
VERSION = 1
CLOSE_TIMEOUT_S = 20.0          # så länge väntar lobbyn på att ett område sparat och stängt
START_TIMEOUT_S = 30.0


# ---------------------------------------------------------------------- områdena
# Världens områden (`sim.area.AREAS`) som går att gå in i. En båt per område tills två båtar delar området (M5.4).
WORLD_AREAS = ("karibien",)
BOATS = 1


def build_area(key: str, rng: random.Random) -> list:
    """Områdets scenarier, ett per båt i samma värld: världspatrullen (`sim/scenario/varld.py`)."""
    from sim.area import AREAS
    from sim.scenario.varld import world_patrol_room
    return world_patrol_room(rng, AREAS[key], boats=BOATS)


def data_dir() -> Path:
    """Var områdena sparas: systemd:s `STATE_DIRECTORY` på servern, annars `~/.local/state/k114`."""
    if state := os.environ.get("STATE_DIRECTORY"):
        return Path(state.split(":")[0])
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "k114"


def area_path(root: Path, key: str) -> Path:
    return root / "omraden" / f"{key}.json"


# ---------------------------------------------------------------------- området i en process
class Area:
    """Ett område: rummet med båtarna, anslutningarna (nummer från lobbyn) och sparfilen."""

    def __init__(self, key: str, path: Path, seed: int, now: float | None = None) -> None:
        if key not in WORLD_AREAS:
            raise KeyError(f"okänt område {key!r}")
        self.key, self.path = key, Path(path)
        self.conns: dict[int, Seat] = {}
        self.room = self._open(seed)
        self.clock = Clock(self.room.step, self.conns.values, now=now)

    def _open(self, seed: int) -> Room:
        if self.path.exists():
            try:
                state = json.loads(self.path.read_text())
                if state.get("format") != FORMAT or state.get("version") != VERSION:
                    raise ValueError("sparfilen är inget område i den här versionen")
                sea = Sea.from_state(state["sea"])
            except (ValueError, KeyError, TypeError) as e:
                # en fil som inte går att läsa (en driftsättning som inte gick att migrera, M5.5): ett nytt hav,
                # och den gamla står kvar bredvid
                print(f"{self.path}: {type(e).__name__}: {e}; området börjar om", file=sys.stderr)
                os.replace(self.path, self.path.with_suffix(".olasbar.json"))
                return self._build(seed)
            if not all(g.over for g in sea.games):
                room = Room(self.key, state["seed"], games=sea.games)
                for seat, s in zip(room.seats, state["seats"]):
                    seat.token, seat.claimed, seat.starpom = s["token"], s["claimed"], s["starpom"]
                return room
            os.replace(self.path, self.path.with_suffix(".slut.json"))      # patrullen är slut: ett nytt hav
        return self._build(seed)

    def _build(self, seed: int) -> Room:
        from sim.game import Game
        scenarios = build_area(self.key, random.Random(seed))
        sea = Sea(scenarios[0].world)
        return Room(self.key, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scenarios])

    # ------------------------------------------------------------------ anslutningarna
    def enter(self, c: int, token: str | None = None) -> list[tuple[int, str, str]]:
        """En anslutning går in: båten med nyckeln, annars en båt utan kapten (vem som äger en båt avgörs i M5.2)."""
        if token and not any(s.token == token for s in self.room.seats):
            token = None                                    # en nyckel till ett hav som börjat om
        seat = self.room.take(token=token) if token else self.room.take(any_free=True)
        if seat is None:
            return [(c, "e", "båten har redan en kapten" if token else "området är fullt")]
        self.conns[c] = seat
        out = [(c, "o", self._hello(seat))]
        if first := seat.push():
            out.append((c, "o", first))
        return out

    def _hello(self, seat: Seat) -> str:
        msg = json.loads(seat.hello())
        msg["hello"]["area"] = self.key
        return json.dumps(msg)

    def message(self, c: int, text: str) -> list[tuple[int, str, str]]:
        seat = self.conns.get(c)
        if seat is None:
            return []
        try:
            seat.handle(text)
        except (ValueError, KeyError, IndexError, TypeError):
            return [(c, "e", "felaktigt meddelande")]
        out = seat.push()                                   # "Jest …" direkt
        return [(c, "o", out)] if out else []

    def leave(self, c: int) -> None:
        seat = self.conns.pop(c, None)
        if seat is not None and seat not in self.conns.values():
            self.room.release(seat)

    @property
    def empty(self) -> bool:
        return not self.conns

    def frame(self, now: float | None = None) -> list[tuple[int, str, str]]:
        """Ett steg av klockan och sändningarna."""
        by_seat = {id(s): c for c, s in self.conns.items()}
        return [(by_seat[id(seat)], "o", out) for seat, out in self.clock.frame(now) if id(seat) in by_seat]

    # ------------------------------------------------------------------ sparfilen
    def to_state(self) -> dict:
        return {"format": FORMAT, "version": VERSION, "key": self.key, "seed": self.room.seed,
                "saved": time.time(),
                "seats": [{"token": s.token, "claimed": s.claimed, "starpom": s.starpom} for s in self.room.seats],
                "sea": self.room.games[0].sea.to_state()}

    def save(self) -> None:
        """Hela området till filen, atomärt (en halv fil blir aldrig kvar)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_state(), separators=(",", ":")))
        os.replace(tmp, self.path)


# ---------------------------------------------------------------------- ramarna mellan processerna
def frame(c: int, kind: str, text: str) -> bytes:
    data = text.encode()
    return f"{c} {kind} {len(data)}\n".encode() + data


async def read_frame(reader: asyncio.StreamReader) -> tuple[int, str, str] | None:
    """Nästa ram, eller None när processen stängt."""
    head = await reader.readline()
    if not head:
        return None
    c, kind, n = head.decode().split()
    data = await reader.readexactly(int(n))
    return int(c), kind, data.decode()


# ---------------------------------------------------------------------- processen
async def _serve(area: Area, out) -> None:
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    def emit(items) -> None:
        try:
            for c, kind, text in items:
                out.write(frame(c, kind, text))
            if items:
                out.flush()
        except (BrokenPipeError, ConnectionResetError):
            stop.set()                              # lobbyn är borta: spara och sluta

    reader = asyncio.StreamReader(limit=1 << 20)
    await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), sys.stdin)

    async def orders() -> None:
        while line := await reader.readline():
            msg = json.loads(line)
            op = msg.get("op")
            if op == "enter":
                emit(area.enter(int(msg["c"]), msg.get("token")))
            elif op == "msg":
                emit(area.message(int(msg["c"]), str(msg["text"])))
            elif op == "leave":
                area.leave(int(msg["c"]))
            elif op == "close":
                break
        stop.set()                                  # stäng, eller lobbyn är borta

    async def clock() -> None:
        while True:
            await asyncio.sleep(0.05)
            emit(area.frame())

    tasks = [asyncio.ensure_future(orders()), asyncio.ensure_future(clock())]
    await stop.wait()
    for t in tasks:
        t.cancel()
    area.save()
    emit([(-1, "x", "")])


def main(argv: list[str] | None = None) -> None:
    key, path, seed = (argv or sys.argv[1:])[:3]
    out = os.fdopen(os.dup(1), "wb")                # ramarna; print och annat i sim/ går till stderr
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    area = Area(key, Path(path), int(seed))
    asyncio.run(_serve(area, out))


# ---------------------------------------------------------------------- lobbyns sida
Send = Callable[[int, str, str], Awaitable[None]]


class AreaProcess:
    """Ett områdes process sedd från lobbyn: order in, ramar ut till `deliver(anslutning, sort, text)`."""

    def __init__(self, key: str, path: Path, seed: int, deliver: Send) -> None:
        self.key, self.path, self.seed, self.deliver = key, path, seed, deliver
        self.conns: set[int] = set()
        self.proc: asyncio.subprocess.Process | None = None
        self.closing = False
        self.done = asyncio.Event()
        self._reader: asyncio.Task | None = None

    async def start(self) -> None:
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "server.omrade", self.key, str(self.path), str(self.seed),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            cwd=str(Path(__file__).resolve().parents[1]), limit=1 << 20, start_new_session=True)
        self._reader = asyncio.ensure_future(self._read())

    async def _read(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        try:
            while (f := await read_frame(self.proc.stdout)) is not None:
                c, kind, text = f
                if c >= 0 and c in self.conns:
                    await self.deliver(c, kind, text)
        except (asyncio.IncompleteReadError, ValueError):
            pass
        finally:
            await self.proc.wait()
            for c in list(self.conns):              # processen dog: anslutningarna får veta det
                await self.deliver(c, "e", "området stängdes")
            self.conns.clear()
            self.done.set()

    def _send(self, msg: dict) -> None:
        if self.proc is None or self.proc.stdin is None or self.proc.stdin.is_closing():
            return
        try:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        except (BrokenPipeError, ConnectionResetError):
            pass

    def enter(self, c: int, token: str | None) -> None:
        self.conns.add(c)
        self._send({"op": "enter", "c": c, "token": token})

    def message(self, c: int, text: str) -> None:
        self._send({"op": "msg", "c": c, "text": text})

    def leave(self, c: int) -> bool:
        """Anslutningen är borta; True om den var den sista (lobbyn stänger då området)."""
        if c not in self.conns:
            return False
        self.conns.discard(c)
        self._send({"op": "leave", "c": c})
        return not self.conns

    async def close(self) -> None:
        """Spara och stäng; vänta tills processen är borta (döda den om den inte svarar)."""
        self.closing = True
        self._send({"op": "close"})
        if self.proc is not None and self.proc.stdin is not None:
            try:
                self.proc.stdin.close()
            except (BrokenPipeError, ConnectionResetError):
                pass
        try:
            await asyncio.wait_for(self.done.wait(), CLOSE_TIMEOUT_S)
        except asyncio.TimeoutError:
            if self.proc is not None and self.proc.returncode is None:
                self.proc.kill()
            await self.done.wait()


class Areas:
    """Lobbyns områden: högst en process per område, startad när en båt går in och stängd när den sista gått."""

    def __init__(self, root: Path, deliver: Send, rng: random.Random | None = None) -> None:
        self.root = Path(root)
        self.deliver = deliver
        self.rng = rng or random.Random()
        self.open: dict[str, AreaProcess] = {}
        self._lock = asyncio.Lock()

    async def enter(self, key: str, c: int, token: str | None) -> AreaProcess:
        if key not in WORLD_AREAS:
            raise KeyError(key)
        async with self._lock:
            p = self.open.get(key)
            if p is not None and (p.closing or p.done.is_set()):
                await p.close()                     # ett område som håller på att stänga sparas färdigt först
                p = None
            if p is None:
                p = AreaProcess(key, area_path(self.root, key), self.rng.randrange(1_000_000), self.deliver)
                await p.start()
                self.open[key] = p
            p.enter(c, token)
            return p

    async def leave(self, p: AreaProcess, c: int) -> None:
        if p.leave(c):
            async with self._lock:
                if not p.conns and not p.closing:
                    await p.close()
                    if self.open.get(p.key) is p:
                        del self.open[p.key]

    async def close_all(self) -> None:
        for p in list(self.open.values()):
            await p.close()
        self.open.clear()

    def health(self) -> dict[str, Any]:
        live = [p for p in self.open.values() if not p.done.is_set()]
        return {"omraden": len(live), "i_omraden": sum(len(p.conns) for p in live)}


if __name__ == "__main__":
    main()
