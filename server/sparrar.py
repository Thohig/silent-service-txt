"""Spärrlistan (planens A2, mot missbruk): spelare eller adresser som inte får komma in på servern, var och en till en
viss tid. Den står i serverns tillstånd, `<datamapp>/sparrar.json` (rättigheterna 0600), och överlever en omstart.

En spärr gäller en spelarnyckel (`slag` "spelare": nyckelns SHA-256, `spelare.owner`) eller en adress ("adress": den
saltade hashen, `granser.Guard.address`, IPv4-adressen eller IPv6-nätet /64), och står som hashens början (minst
`MIN_PREFIX` tecken, som i händelseloggen, `server/handelser.py`): aldrig nyckeln eller adressen själv. Den gäller tills
`till` (unix-tid); en spärr som gått ut tas bort nästa gång listan ändras. Spärren sätts och hävs med `k114-admin`
(`server/admin.py`), som ber lobbyn (`server/app.py`) om det: lobbyn är filens enda skrivare medan servern går.

En spärr kan gälla ett enda område (`omrade`): den sätter lobbyn själv när staben omplacerat en kapten (planens A4,
`server/omplacering.py`).

En adress som spärras är en hash med saltet i `<datamapp>/salt`: byts saltet gäller adressernas spärrar inte längre.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import felplats

FILE = "sparrar.json"
KINDS = ("spelare", "adress")
MIN_PREFIX = 12
MAX_REASON = 200
_HEX = re.compile(r"[0-9a-f]+")


class BanError(ValueError):
    """Ett nej till administratören (på svenska)."""


def normalize(h: str) -> str:
    """Hashens början i gemener; BanError om det inte är en (minst `MIN_PREFIX` hexsiffror)."""
    h = str(h).strip().lower()
    if not _HEX.fullmatch(h) or len(h) < MIN_PREFIX:
        raise BanError(f"ingen hash: ange minst {MIN_PREFIX} hexadecimala tecken som i loggen")
    return h


@dataclass
class Ban:
    slag: str           # "spelare" eller "adress"
    hash: str           # hashens början
    till: float         # unix-tid
    satt: float
    skal: str = ""
    omrade: str = ""    # bara det här området (en omplacerad kapten, planens A4); tomt: hela servern

    def matches(self, slag: str, full: str | None, now: float, area: str = "") -> bool:
        return (full is not None and self.slag == slag and self.omrade == area and now < self.till
                and (full.startswith(self.hash) or self.hash.startswith(full)))


class Bans:
    def __init__(self, root: Path, clock=time.time) -> None:
        self.path = Path(root) / FILE
        self.clock = clock
        self.bans: list[Ban] = []
        self.load()

    def load(self, keep: bool = False) -> None:
        """Listan ur filen; en fil som inte går att läsa ger en tom lista (och en rad i stderr). `keep`: före en ändring
        (filen kan ha ändrats av `k114-admin` utan lobby): en fil som inte går att läsa behåller listan i minnet."""
        try:
            raw = json.loads(self.path.read_text())
        except FileNotFoundError:
            if not keep:
                self.bans = []
            return
        except (OSError, ValueError) as e:
            if not keep:
                print(f"{self.path}: {felplats.tell(e)}: inga spärrar", file=sys.stderr)
                self.bans = []
            return
        out = []
        for r in raw.get("sparrar", []) if isinstance(raw, dict) else []:
            try:
                b = Ban(str(r["slag"]), normalize(r["hash"]), float(r["till"]), float(r.get("satt", 0.0)),
                        str(r.get("skal", ""))[:MAX_REASON], str(r.get("omrade", "")))
            except (KeyError, TypeError, ValueError):
                continue
            if b.slag in KINDS:
                out.append(b)
        self.bans = out

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"sparrar": [asdict(b) for b in self.bans]}, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def active(self) -> list[Ban]:
        now = self.clock()
        return [b for b in self.bans if now < b.till]

    def add(self, slag: str, h: str, seconds: float, reason: str = "", area: str = "") -> Ban:
        """En spärr (eller en ny tid för en som finns, för samma hash och område)."""
        if slag not in KINDS:
            raise BanError("spärra en spelare eller en adress")
        if not seconds > 0:
            raise BanError("spärrens tid måste vara längre än noll")
        h = normalize(h)
        self.load(keep=True)                        # det som står i filen nu: skriv aldrig över en annans spärr
        now = self.clock()
        self.bans = [b for b in self.bans if now < b.till and not (b.slag == slag and b.hash == h and b.omrade == area)]
        ban = Ban(slag, h, now + float(seconds), now, str(reason)[:MAX_REASON], area)
        self.bans.append(ban)
        self.save()
        return ban

    def lift(self, h: str, slag: str | None = None) -> list[Ban]:
        """Häv spärrarna vars hash börjar som `h` (eller som `h` börjar som); de som hävdes."""
        h = normalize(h)
        self.load(keep=True)
        now = self.clock()
        gone = [b for b in self.bans if (slag is None or b.slag == slag) and (b.hash.startswith(h) or h.startswith(b.hash))]
        self.bans = [b for b in self.bans if b not in gone and now < b.till]
        self.save()
        return [b for b in gone if now < b.till]

    def match(self, slag: str, full: str | None, area: str = "") -> Ban | None:
        """Spärren från servern som gäller hashen (hela, som lobbyn har den), eller None; `area`: spärren från det området."""
        now = self.clock()
        return next((b for b in self.bans if b.matches(slag, full, now, area)), None)

    def moved_until(self, full: str) -> float | None:
        """När spelarens sista spärr från ett område går ut (en omplacerad kapten, planens A4), eller None."""
        now = self.clock()
        return max((b.till for b in self.bans if b.omrade and b.matches("spelare", full, now, b.omrade)), default=None)


def parse_duration(text: str) -> float:
    """"30m", "12h", "7d", "2w" eller sekunder; BanError annars."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([smhdw]?)\s*", str(text).lower())
    if m is None:
        raise BanError(f"okänd tid {text!r}: skriv t.ex. 30m, 12h, 7d eller 2w")
    n = float(m[1].replace(",", "."))
    return n * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400, "w": 7 * 86400}[m[2]]
