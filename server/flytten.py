"""Att flytta båten till en annan webbläsare (SP2, `docs/SERVER.md` § 3): en engångskod från servern, aldrig nyckeln själv.

Den gamla webbläsaren begär en kod (`Codes.issue`), och kaptenen skriver den i den nya, som löser in den med en egen, ny nyckel
(`Moves.move`). Från och med då hör båten till den nya nyckeln, och den gamla gäller aldrig igen.

**Ägaren byts inte.** Allt på servern (områdenas filer, spärrarna, hemkallelserna, överfarterna, kaptensnumren, loggen) känner
spelaren som den första nyckelns SHA-256. Den förblir hans märke (`märket` nedan); det som flyttas är vilken nyckel som ger det.
`<datamapp>/flyttar.json` (0600) har en rad per märke som flyttat: den nyckel som gäller (`nu`), och de som gällt förut (`gamla`),
bara som SHA-256. En spärr följer alltså med båten, en kopia av ett hav går att lägga tillbaka, och hela flytten är en enda
atomär skrivning: dör servern före den gäller den gamla nyckeln, efter den den nya, aldrig båda och aldrig ingen.

**Koderna** finns bara i minnet, och bara som SHA-256: 100 slumpade bitar, giltiga i `CODE_S`, en per spelare (en ny ersätter den
förra) och en gång. En omstart gör dem ogiltiga. De skrivs aldrig i någon logg, fil eller felrad. Gissningarna räknas per adress i
`granser.Guard.code_try`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Callable

from .spelare import owner

FILE = "flyttar.json"
CODE_S = 600.0                  # så länge gäller en kod
CODE_CHARS = 20                 # à 5 bitar: 100 bitar
GROUP = 5                       # K7Q2M-…: så skrivs koden
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"       # Crockfords: utan I, L, O och U, som läses fel
_ALIKE = str.maketrans("OIL", "011")                # … och skriver någon dem ändå är det siffrorna
_HASH = re.compile(r"[0-9a-f]{64}")
OLD_KEPT = 20                   # så många av ett märkes gamla nycklar står kvar (den första är märket självt)

MOVED_AWAY = "servern tog er ur spelet: båten har flyttats till en annan webbläsare"     # början känner äldre sidor igen som slutgiltig
BAD_CODE = "koden gäller inte: den är fel skriven, redan använd eller äldre än tio minuter"
NO_BOAT = "ni har ingen båt att flytta"
SAME_BROWSER = "båten är redan i den här webbläsaren"
NOT_SAVED = "flytten gick inte att spara: försök igen"


class MovedKey(Exception):
    """Nyckeln gällde förut: båten har flyttats från den webbläsaren."""


def clean(code: object) -> str | None:
    """Koden som den skrevs in, utan mellanslag och streck och med stora bokstäver; None om det inte kan vara en."""
    if not isinstance(code, str) or len(code) > 64:
        return None
    text = re.sub(r"[\s-]", "", code).upper().translate(_ALIKE)
    return text if len(text) == CODE_CHARS and all(ch in ALPHABET for ch in text) else None


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


class Codes:
    """Koderna som gäller nu: kodens SHA-256 → (märket, när den går ut)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self._open: dict[str, tuple[str, float]] = {}

    def issue(self, me: str) -> str:
        """En ny kod för spelaren, som den ska läsas; hans förra gäller inte längre."""
        self.tend()
        self.cancel(me)
        code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_CHARS))
        self._open[_hash(code)] = (me, self.clock() + CODE_S)
        return "-".join(code[i:i + GROUP] for i in range(0, CODE_CHARS, GROUP))

    def whose(self, code: object) -> str | None:
        """Märket som koden gäller för, eller None. Slås upp på hashen: tiden det tar säger inget om hur nära en gissning är."""
        text = clean(code)
        found = self._open.get(_hash(text)) if text is not None else None
        return found[0] if found is not None and self.clock() < found[1] else None

    def cancel(self, me: str) -> None:
        for h in [h for h, (m, _) in self._open.items() if m == me]:
            del self._open[h]

    def tend(self) -> None:
        now = self.clock()
        for h in [h for h, (_, end) in self._open.items() if now >= end]:
            del self._open[h]

    def __len__(self) -> int:
        return len(self._open)


class Moves:
    """Vilken nyckel som ger vilket märke. Lobbyn är filens enda skrivare; `k114-admin` läser den (`tool`: rör inget)."""

    def __init__(self, root: Path, clock: Callable[[], float] = time.time, tool: bool = False) -> None:
        self.tool = tool
        self.path = Path(root) / FILE
        self.clock = clock
        self.rows: dict[str, dict] = {}
        self._now: dict[str, str] = {}              # nyckeln som gäller → märket
        self._old: dict[str, str] = {}              # nycklarna som gällt → märket
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            # Utan raderna skulle de gamla nycklarna gälla igen: filen läggs undan, så att nästa flytt inte skriver över den
            print(f"{self.path}: {type(e).__name__}: {e}: inga flyttade båtar", file=sys.stderr, flush=True)
            self._aside()
            return
        rows = raw.get("flyttar") if isinstance(raw, dict) else None
        good = {me: r for me, r in rows.items() if self._ok(me, r)} if isinstance(rows, dict) else {}
        if not isinstance(rows, dict) or len(good) < len(rows):
            print(f"{self.path}: {len(rows) - len(good) if isinstance(rows, dict) else 'alla'} rader har fel form",
                  file=sys.stderr, flush=True)
            self._aside(copy=True)
        self.rows = good
        self._index()

    @staticmethod
    def _ok(me: object, r: object) -> bool:
        return (isinstance(me, str) and _HASH.fullmatch(me) is not None and isinstance(r, dict)
                and all(isinstance(h, str) and _HASH.fullmatch(h) for h in [r.get("nu"), *(r.get("gamla") or [])]))

    def _aside(self, copy: bool = False) -> None:
        if self.tool:
            return
        dst = self.path.with_name(f"flyttar-olasbar-{int(self.clock())}.json")
        try:
            if copy:
                fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(self.path.read_bytes())
            else:
                os.replace(self.path, dst)
        except OSError as e:
            print(f"{dst}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)

    def _index(self) -> None:
        self._now = {r["nu"]: me for me, r in self.rows.items()}
        self._old = {h: me for me, r in self.rows.items() for h in (me, *(r.get("gamla") or ())) if h != r["nu"]}

    def _write(self, rows: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"flyttar": rows}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def me(self, key: str) -> str:
        """Spelarens märke ur hans nyckel (`spelare.owner`, om båten aldrig flyttats). MovedKey: nyckeln gäller inte längre."""
        h = owner(key)
        if (me := self._now.get(h)) is not None:
            return me
        if h in self._old:
            raise MovedKey
        return h

    def current(self, key: str) -> str | None:
        """Som `me`, men None för en nyckel som inte gäller."""
        try:
            return self.me(key)
        except MovedKey:
            return None

    def moved_to(self, key: str) -> str | None:
        """Märket som nyckeln fått genom en flytt, eller None."""
        return self._now.get(owner(key))

    def mark(self, h: str) -> str:
        """Märket för en nyckels SHA-256, också en som inte längre gäller (`k114-admin`, beskeden)."""
        return self._now.get(h) or self._old.get(h) or h

    def known(self, key: str) -> bool:
        h = owner(key)
        return h in self._now or h in self._old

    def move(self, me: str, key: str) -> None:
        """Märket hör från nu till `key` och ingen annan nyckel. Skrivet innan det gäller: OSError ändrar inget."""
        if self.known(key):
            raise ValueError("nyckeln är använd")
        row = self.rows.get(me)
        old = [*row.get("gamla", ()), row["nu"]] if row is not None else []
        rows = {**self.rows, me: {"nu": owner(key), "gamla": old[-OLD_KEPT:], "t": round(self.clock())}}
        self._write(rows)
        self.rows = rows
        self._index()
