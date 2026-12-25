"""Lasten per hav (ST5): processorn, eftersläpningen, minnet och sparandet, i siffror och inget om spelarna.

- **Pulsen** (`omrade.BEAT_S`, ramen `p`) har det senaste (`Load.beat`), och under `topp` det högsta sedan den förra timraden. Lobbyn
  behåller den senaste pulsen per hav och svarar `k114-admin last` med den (`Areas.load`).
- **Timraden:** varje öppet hav skriver raden `last` i sin egen händelselogg en gång i timmen, och när det stänger. Dygnets högsta i
  `k114-admin last` är timradernas och pulsens (`day`), så det överlever att havet stänger och att servern startas om.
- **Sparandet** mäts i `Area.save`: hur länge havets klocka stod still, och hur stor filen blev. Över `SLOW_SAVE_S` skrivs en
  varning, raden `sparning_lang`, högst en gång i timmen medan havet är öppet; timraden räknar dem alla (`langa`).
- **Minnet** är processens RSS ur `/proc/self/statm`, som `ps` visar det. Går det inte att läsa (Mac) är fältet tomt.

Talen: `cpu` i kärnor, `sen` andelen av tiden som havets klocka låg efter, `mb`, `spar_ms`, `spar_kb`."""
from __future__ import annotations

import os
import time
from collections.abc import Iterable
from pathlib import Path

from .medbatar import Meter

HOUR_S = 3600.0
SLOW_SAVE_S = 1.0               # så länge märks det: havet står still för alla ombord medan det sparas
SHORT_S = 60.0                  # ett hav som varit öppet kortare får ingen rad när det stänger
DAY_S = 24 * 3600.0
KEYS = ("cpu", "sen", "mb", "spar_ms", "spar_kb")
STATM = Path("/proc/self/statm")


def memory_mb(statm: Path = STATM) -> float | None:
    """Processens minne nu (RSS) i MB, eller None där det inte går att läsa."""
    try:
        with open(statm, "rb") as f:
            return round(int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / (1 << 20), 1)
    except (OSError, ValueError, IndexError):
        return None


class Load:
    """Lasten i ett områdes process (`omrade.Area`). Inget sparas i filen, och inget läses ur havet."""

    def __init__(self) -> None:
        self.meter = Meter()
        self.last: dict[str, float] = {}            # det senaste värdet av varje slag
        self._warned: float | None = None
        self._new_hour()

    def _new_hour(self) -> None:
        self._t, self._cpu = time.monotonic(), time.process_time()
        self.top: dict[str, float] = {}
        self.saves = self.slow = 0

    def start(self) -> None:
        """Klockan börjar: det som gått åt till att läsa in havet räknas inte."""
        self.meter = Meter()
        self._t, self._cpu = time.monotonic(), time.process_time()

    def _note(self, **values: float | None) -> None:
        for k, v in values.items():
            if v is not None:
                self.last[k] = v
                self.top[k] = max(v, self.top.get(k, v))

    def saved(self, s: float, size: int) -> bool:
        """Havet sparat på `s` sekunder, filen `size` byte; sant om det ska varnas för."""
        self.saves += 1
        self._note(spar_ms=round(s * 1000), spar_kb=round(size / 1024))
        if s <= SLOW_SAVE_S:
            return False
        self.slow += 1
        now = time.monotonic()
        if self._warned is not None and now - self._warned < HOUR_S:
            return False
        self._warned = now
        return True

    def beat(self) -> dict:
        """Till pulsen: det senaste, och `topp`, det högsta sedan förra timraden."""
        self._note(**self.meter.read(), mb=memory_mb())
        return {**{k: self.last[k] for k in KEYS if k in self.last}, **self.since()}

    def since(self) -> dict:
        """Sedan den förra timraden."""
        return {"topp": dict(self.top), "sparningar": self.saves, "langa": self.slow}

    def due(self) -> bool:
        return time.monotonic() - self._t >= HOUR_S

    def hour(self, least_s: float = 0.0) -> dict | None:
        """Fälten till raden `last`, och en ny timme börjar: `cpu` är medlet över tiden (`min` minuter), `<slag>_hogst` det högsta.
        None om det gått kortare än `least_s`, utom när ett sparande var långsamt."""
        dt, cpu = time.monotonic() - self._t, time.process_time() - self._cpu
        if dt < 1e-3 or dt < least_s and not self.slow:
            return None
        self._note(mb=memory_mb())
        self.top["cpu"] = max(self.top.get("cpu", 0.0), round(cpu / dt, 3))         # tiden sedan den senaste pulsen är med i medlet
        row = {"min": round(dt / 60), "cpu": round(cpu / dt, 3), **{k: self.last[k] for k in KEYS[2:] if k in self.last},
               **{f"{k}_hogst": v for k in KEYS if (v := self.top.get(k)) is not None}, "sparningar": self.saves,
               "langa": self.slow or None}
        self._new_hour()
        return row


def day(rows: Iterable[dict], live: dict[str, dict | None]) -> dict[str, dict]:
    """Per hav det högsta: ur timraderna (`last`, redan bara dygnets) och pulsen från haven som är öppna nu (`live`)."""
    out: dict[str, dict] = {}

    def add(key: str, tops: dict, slow: int, saves: int) -> None:
        d = out.setdefault(key, {"sparningar": 0, "langa": 0})
        for k in KEYS:
            if isinstance(v := tops.get(k), (int, float)):
                d[k] = max(v, d.get(k, v))
        d["langa"] += slow
        d["sparningar"] += saves
    for r in rows:
        if r.get("slag") == "last" and r.get("omrade"):
            add(r["omrade"], {k: r.get(f"{k}_hogst") for k in KEYS}, r.get("langa") or 0, r.get("sparningar") or 0)
    for key, b in live.items():
        if b:
            add(key, b.get("topp") or {}, b.get("langa") or 0, b.get("sparningar") or 0)
    return out


# ---------------------------------------------------------------------- utskriften
def _n(v: float | None, what: str) -> str:
    if v is None:
        return "–"
    if what == "cpu":
        return f"{v:.2f}".replace(".", ",")
    return f"{100 * v:.0f} %" if what == "sen" else f"{v:.0f}"


HEAD = ("processor", "eftersläpning", "minne MB", "sparandet ms", "filen kB")


def text(now: dict[str, dict | None], tops: dict[str, dict], lobby_mb: float | None, keys: Iterable[str]) -> str:
    """Tabellen: det senaste och, inom parentes, dygnets högsta."""
    out = ["Det senaste, och inom parentes det högsta på ett dygn. Processorn i kärnor.",
           f"{'':<10}" + "".join(f"{h:>19}" for h in HEAD) + "  sparningar"]
    for key in keys:
        d = tops.get(key)
        if key not in now and d is None:
            continue
        b = now.get(key) or {}
        cells = "".join(f"{_n(b.get(k), k) + ' (' + _n((d or {}).get(k), k) + ')':>19}" for k in KEYS)
        n = (d or {}).get("langa") or 0
        out.append(f"{key:<10}{cells}  {(d or {}).get('sparningar', 0)}" + (f", {n} över {SLOW_SAVE_S:.0f} s" if n else "")
                   + ("" if key in now else "  stängt") + ("" if b or key not in now else "  ingen puls än"))
    if len(out) == 2:
        return "Ingen last mätt: inget hav har varit öppet på ett dygn."
    if lobby_mb is not None:
        out.append(f"lobbyn: {lobby_mb:.0f} MB")
    return "\n".join(out)
