"""Hemkallade spelare (planens A3, mot sabotage): den som sänkt en annan spelares båt kallas hem (7.0,
`goals.OwnBoatSunk`), och sedan 7.8 den som skjutit skarpt i fred mot stabens order eller avfyrat kärnladdningen
(`handelser.RECALLED`); han får vänta `WAIT_S` i verklig tid innan han får en ny båt i världen; två hemkallelser på
`WINDOW_S` spärrar spelarnyckeln i `BAN_S` (spärrlistan, `server/sparrar.py`).

Lobbyn (`server/app.py`) är filens enda skrivare: områdets process säger till med en ram (`h`, `Area.recall_own`), och
lobbyn för in det här och prövar det när spelaren går in i ett område. Filen, `<datamapp>/hemkallade.json` (0600),
överlever en omstart. Spelaren står bara som nyckelns SHA-256 (`spelare.owner`), aldrig nyckeln eller adressen, och
en hemkallelse äldre än `WINDOW_S` faller bort nästa gång filen skrivs.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from . import felplats

FILE = "hemkallade.json"
WAIT_S = 30 * 60.0              # väntan på en ny båt efter en hemkallelse
WINDOW_S = 24 * 3600.0          # två hemkallelser inom ett dygn …
BAN_S = 24 * 3600.0             # … spärrar nyckeln ett dygn
TWICE = 2
BAN_REASON = "hemkallad två gånger på ett dygn"


class Recalls:
    def __init__(self, root: Path, clock=time.time) -> None:
        self.path = Path(root) / FILE
        self.clock = clock
        self.times: dict[str, list[float]] = {}
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            print(f"{self.path}: {felplats.tell(e)}: inga hemkallade", file=sys.stderr)
            return
        out: dict[str, list[float]] = {}
        for h, ts in (raw.get("hemkallade", {}) if isinstance(raw, dict) else {}).items():
            if isinstance(h, str) and isinstance(ts, list):
                out[h] = [float(t) for t in ts if isinstance(t, (int, float))]
        self.times = out

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"hemkallade": self.times}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def _prune(self, now: float) -> None:
        self.times = {h: kept for h, ts in self.times.items() if (kept := [t for t in ts if now - t < WINDOW_S])}

    def add(self, h: str) -> int:
        """En hemkallelse för ägaren `h` (SHA-256) nu; hur många han har inom `WINDOW_S`."""
        now = self.clock()
        self._prune(now)
        self.times.setdefault(h, []).append(now)
        try:
            self.save()
        except OSError as e:                        # väntan gäller ändå medan lobbyn går
            print(f"{self.path}: {felplats.tell(e)}", file=sys.stderr)
        return len(self.times[h])

    def wait_until(self, h: str) -> float | None:
        """När ägaren `h` får en ny båt (unix-tid), om han väntar nu; annars None."""
        ts = self.times.get(h)
        if not ts:
            return None
        until = max(ts) + WAIT_S
        return until if self.clock() < until else None
