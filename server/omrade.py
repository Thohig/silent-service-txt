"""Världens områden på servern: en process per aktivt område (`docs/VARLDEN.md` § 10, planens M5.1).

Ett område utan båtar har ingen process, bara en sparfil (`<datamapp>/omraden/<nyckel>.json`). Lobbyn
(`server/app.py`) startar områdets process när en båt går in (`{"op": "enter", "area": "karibien"}`), och ber den
spara och stänga när den sista går. Processen läser sparfilen om den finns (`Sea.from_state`, `sim/state.py`), annars
bygger den området ur ett frö; ett område där alla båtar slutat (sänkta, hemkallade) börjar om med ett nytt frö,
och den gamla filen står kvar som `<nyckel>.slut.json`.

Delarna:
- `Area`: området i en process, utan nät och utan processer (testerna kör den direkt): rummet (`sim.net.Room`) med
  båtarna, anslutningarna som nummer, klockan (`sim.net.Clock`) och sparandet. Båten hör till spelarens nyckel
  (`server/spelare.py`, M5.2): den sparas med havet som nyckelns SHA-256, så att spelaren får tillbaka sin båt också
  efter att området stängts, och ingen annan nyckel får den. Platsens egen nyckel (`Seat.token`, rummens) går aldrig
  till klienten här.
- `main` (`python -m server.omrade NYCKEL FIL FRÖ`): processen. Order på stdin, en JSON-rad per meddelande
  (`enter` med `player`, `msg`, `leave`, `close`); svaren på stdout som ramar (`frame`): en rubrik `"<anslutning> <sort> <längd>\\n"`
  och sedan texten, sorterna `o` (skicka till anslutningen), `e` (fel: stäng anslutningen) och `x` (sparat, stänger).
  Allt annat som skrivs till stdout går till stderr. Tar stdin slut (lobbyn borta) eller kommer SIGTERM/SIGINT:
  spara och sluta. Området sparas också när en kapten går och var 5:e spelminut (`SAVE_EVERY_GAME_S`), så att en
  process som dödas (minnet, systemd) bara förlorar det senaste. En rad som inte går att läsa hoppas över; faller
  klockan sparas området och processen slutar.
- `AreaProcess` och `Areas`: lobbyns sida, en process per område.

Ingen spelare syns i filen: bara havet, båtarna och ägarnas nycklar som SHA-256 (`docs/FLERSPEL.md` § 4). Fröet går aldrig
till klienten: det bygger havets sanning (kalendern, konvojerna, botten). Hälsningens `seed` är ett eget nummer
(`Area.public`, telegrammets nummer).
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import secrets
import signal
import sys
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from sim.net import Clock, Room, Seat
from sim.sea import Sea

from .spelare import NO_KEY, owner, valid_key

FORMAT = "k114-omrade"
VERSION = 2                     # 2 (M5.2): båten hör till spelarens nyckel (`owner`), inte till platsens
CLOSE_TIMEOUT_S = 20.0          # så länge väntar lobbyn på att ett område sparat och stängt
START_TIMEOUT_S = 30.0
SAVE_EVERY_GAME_S = 300.0       # området sparas under spelet var 5:e spelminut (en process kan dö utan att hinna spara)
SAVE_MIN_REAL_S = 30.0          # … men högst var 30:e verklig sekund (i hög tidskomprimering)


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
        self.owners: list[str | None] = []          # per båt: ägarens nyckel som SHA-256 (`spelare.owner`), eller None
        self.seen: list[float | None] = []          # per båt: när den senast hade sin kapten (verklig tid)
        # hälsningens nummer (telegrammets): aldrig fröet, som bygger hela havet (kalendern, konvojerna, botten)
        self.public = secrets.randbelow(1_000_000)
        self.room = self._open(seed)
        self.clock = Clock(self.room.step, self.conns.values, now=now)
        self._saved_game_t = self.room.games[0].now
        self._saved_real_t = time.monotonic()

    def _open(self, seed: int) -> Room:
        if self.path.exists():
            try:
                state = migrate(json.loads(self.path.read_text()))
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
                    seat.claimed, seat.starpom = s["claimed"], s["starpom"]
                    if seat.starpom:        # vilan räknas från när starpom tog befälet (en äldre fil: nu)
                        seat.starpom_t = s.get("starpom_t", room.games[seat.n].now)
                seats = state["seats"][:len(room.seats)]
                pad = [None] * (len(room.seats) - len(seats))        # fler båtar än filen kände
                self.owners = [s["owner"] for s in seats] + pad
                self.seen = [s["seen"] for s in seats] + pad
                self.public = state.get("public", self.public)
                return room
            os.replace(self.path, self.path.with_suffix(".slut.json"))      # patrullen är slut: ett nytt hav
        return self._build(seed)

    def _build(self, seed: int) -> Room:
        from sim.game import Game
        scenarios = build_area(self.key, random.Random(seed))
        sea = Sea(scenarios[0].world)
        room = Room(self.key, seed, games=[Game(sc, seed=seed, sea=sea) for sc in scenarios])
        self.owners = [None] * len(room.seats)
        self.seen = [None] * len(room.seats)
        return room

    # ------------------------------------------------------------------ anslutningarna
    def enter(self, c: int, player: str | None = None) -> list[tuple[int, str, str]]:
        """En spelare går in med sin nyckel (`spelare.py`), som klienten skapat och sparat innan. Båten som hör till
        nyckeln, annars en båt som ingen äger, som då blir spelarens. Ingen annan nyckel får en båt som har en ägare.
        Utan nyckel (eller en som inte ser ut som en) går ingen in: servern skapar aldrig nyckeln själv, för en båt
        som gavs till en nyckel som aldrig nådde webbläsaren vore borta för gott."""
        key = valid_key(player)
        if key is None:
            return [(c, "e", NO_KEY)]
        h = owner(key)
        n = next((i for i, o in enumerate(self.owners) if o is not None and secrets.compare_digest(o, h)), None)
        if n is None:
            # nyckeln har ingen båt här (ny spelare, eller ett hav som börjat om sedan patrullen slutade)
            n = next((i for i, o in enumerate(self.owners) if o is None), None)
            if n is None:
                return [(c, "e", "området är fullt")]
        seat = self.room.seats[n]
        if seat.connected:
            return [(c, "e", "båten har redan en kapten")]
        self.room.take(token=seat.token)
        new = self.owners[n] is None
        self.owners[n] = h
        self.seen[n] = time.time()
        self.conns[c] = seat
        out = [(c, "o", self._hello(seat, key, new))]
        if first := seat.push():
            out.append((c, "o", first))
        return out

    def _hello(self, seat: Seat, key: str, new: bool) -> str:
        msg = json.loads(seat.hello())
        msg["hello"]["area"] = self.key
        msg["hello"]["seed"] = self.public                  # fröet bygger havets sanning: aldrig till klienten
        msg["hello"]["player"] = key                        # spelarens nyckel, samma som klienten gick in med
        msg["hello"]["token"] = ""                          # platsens nyckel gäller inte: båten hör till spelaren
        msg["hello"]["new_boat"] = new                      # båten blev spelarens nu (klienten skriver ut ordern)
        return json.dumps(msg)

    def message(self, c: int, text: str) -> list[tuple[int, str, str]]:
        seat = self.conns.get(c)
        if seat is None:
            return []
        try:
            seat.handle(text)
        except Exception as e:                              # vad som helst från klienten stänger bara den
            print(f"{self.key}: anslutning {c}: {type(e).__name__}: {e}", file=sys.stderr)
            return [(c, "e", "felaktigt meddelande")]
        out = seat.push()                                   # "Jest …" direkt
        return [(c, "o", out)] if out else []

    def leave(self, c: int) -> None:
        """Kaptenen går (loggar ut = går till hytten, `docs/VARLDEN.md` § 7). Är han den siste i området tar starpom
        befälet genast och havet står still tills någon kommer (lobbyn sparar och stänger); spelar andra väntar havet
        `GRACE_S` på honom, sedan för starpom båten och efter `REST_AFTER_S` vilar den (`sim/net.py`)."""
        seat = self.conns.pop(c, None)
        if seat is not None and seat not in self.conns.values():
            self.room.release(seat)
            self.seen[seat.n] = time.time()
            if self.empty and not seat.starpom:
                seat.hand_over()

    @property
    def empty(self) -> bool:
        return not self.conns

    def frame(self, now: float | None = None) -> list[tuple[int, str, str]]:
        """Ett steg av klockan och sändningarna."""
        by_seat = {id(s): c for c, s in self.conns.items()}
        return [(by_seat[id(seat)], "o", out) for seat, out in self.clock.frame(now) if id(seat) in by_seat]

    def save_due(self, real: float | None = None) -> bool:
        """Dags att spara under spelet: `SAVE_EVERY_GAME_S` spelsekunder och `SAVE_MIN_REAL_S` sekunder sedan sist."""
        real = time.monotonic() if real is None else real
        return (self.room.games[0].now - self._saved_game_t >= SAVE_EVERY_GAME_S
                and real - self._saved_real_t >= SAVE_MIN_REAL_S)

    # ------------------------------------------------------------------ sparfilen
    def to_state(self) -> dict:
        return {"format": FORMAT, "version": VERSION, "key": self.key, "seed": self.room.seed,
                "saved": time.time(), "public": self.public,
                "seats": [{"owner": o, "seen": t, "claimed": s.claimed, "starpom": s.starpom, "starpom_t": s.starpom_t}
                          for s, o, t in zip(self.room.seats, self.owners, self.seen)],
                "sea": self.room.games[0].sea.to_state()}

    def save(self) -> None:
        """Hela området till filen, atomärt (en halv fil blir aldrig kvar)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_state(), separators=(",", ":")))
        os.replace(tmp, self.path)
        self._saved_game_t, self._saved_real_t = self.room.games[0].now, time.monotonic()


def migrate(state: dict) -> dict:
    """En sparfil i en äldre version till den här; ValueError om den inte går (området börjar då om).

    1 ⇒ 2 (M5.2): platsens nyckel (`token`, som klienten fick i hälsningen) blir båtens ägare, så att samma sträng
    som spelarens nyckel tar tillbaka båten; en plats som ingen tagit har ingen ägare."""
    if state.get("format") != FORMAT:
        raise ValueError("sparfilen är inget område")
    if state.get("version") == 1:
        state["seats"] = [{"owner": owner(s["token"]) if s["claimed"] else None, "seen": None,
                           "claimed": s["claimed"], "starpom": s["starpom"]} for s in state["seats"]]
        state["version"] = 2
    if state.get("version") != VERSION:
        raise ValueError("sparfilen är inget område i den här versionen")
    return state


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

    def save() -> None:
        try:
            area.save()
        except Exception as e:                      # en fil som inte gick att skriva: spelet går vidare
            print(f"{area.key}: kunde inte spara: {type(e).__name__}: {e}", file=sys.stderr)

    async def orders() -> None:
        try:
            while line := await reader.readline():
                try:
                    msg = json.loads(line)
                    op = msg.get("op")
                    if op == "enter":
                        emit(area.enter(int(msg["c"]), msg.get("player")))
                    elif op == "msg":
                        emit(area.message(int(msg["c"]), str(msg["text"])))
                    elif op == "leave":
                        area.leave(int(msg["c"]))
                        save()                      # kaptenen gick: det han gjort är sparat
                    elif op == "close":
                        break
                except Exception as e:              # en rad som inte går att läsa: nästa
                    print(f"{area.key}: order {line[:200]!r}: {type(e).__name__}: {e}", file=sys.stderr)
        finally:
            stop.set()                              # stäng, eller lobbyn är borta: alltid sparat

    async def clock() -> None:
        try:
            while True:
                await asyncio.sleep(0.05)
                emit(area.frame())
                if area.save_due():
                    save()
        except asyncio.CancelledError:
            raise
        except Exception as e:                      # klockan föll: spara det som är och stäng
            print(f"{area.key}: klockan: {type(e).__name__}: {e}", file=sys.stderr)
            stop.set()

    tasks = [asyncio.ensure_future(orders()), asyncio.ensure_future(clock())]
    await stop.wait()
    for t in tasks:
        t.cancel()
    save()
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

    def enter(self, c: int, player: str | None) -> None:
        self.conns.add(c)
        self._send({"op": "enter", "c": c, "player": player})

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

    async def enter(self, key: str, c: int, player: str | None) -> AreaProcess:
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
            p.enter(c, player)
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
