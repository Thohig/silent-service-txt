"""En ny båt efter slutet (SF1, `docs/uppdrag/slutet.md`): slutrapportens facit säger vad som hände, så den som nyss förlorat
en båt får inte sin nya där den låg.

- **Samma hav:** minst `CLEAR_NM` från platsen där båten slutade, bland inträdesplatserna (`sim/entry.py`, `place`).
- **Går det inte** (Clyde, packisen: haven är för små) är havet stängt för spelaren i `CLOSED_S` verklig tid. Menyn säger
  varför och till när, och de andra haven är öppna.
- **Ingen utelåst:** är inget annat hav öppet eller ledigt får han gå in ändå, så långt bort som havet tillåter.

Lobbyn är filens enda skrivare: områdets process säger till med en ram (`n`) när en båts patrull är slut. Filen,
`<datamapp>/slut.json` (0600), överlever en omstart och glömmer allt efter `KEPT_S`. Spelaren står bara som nyckelns SHA-256
(`spelare.owner`); havet, platsen och tiden är de enda uppgifterna. En annan webbläsare är en annan spelare: därför säger
facit aldrig var någon är nu.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

from sim.entry import AVOID_NM as CLEAR_NM      # så långt från slutet går den nya båten in i samma hav

FILE = "slut.json"
CLOSED_S = 2 * 3600.0           # annars är havet stängt så länge
KEPT_S = 24 * 3600.0


def can_avoid(key: str, x: float, y: float, clear_nm: float = CLEAR_NM) -> bool:
    """Har havet en inträdesplats (eller, utan sådana, ett hörn) så långt från (x, y)? Räknat med hela rutan kring platsen."""
    from sim.area import AREAS
    from sim.entry import MARGIN_SHARED_NM, entries_for

    from .omrade import area_def_key
    adef = AREAS[area_def_key(key)]
    m, n = MARGIN_SHARED_NM, adef.size_nm
    places = [(e.x, e.y, e.half_nm) for e in entries_for(adef)] or [(a, b, 0.0) for a in (m, n - m) for b in (m, n - m)]
    return any(math.hypot(a - x, b - y) - half >= clear_nm for a, b, half in places)


class Ends:
    def __init__(self, root: Path, clock=time.time) -> None:
        self.path = Path(root) / FILE
        self.clock = clock
        self.posts: dict[str, dict] = {}            # ägaren → {omrade, x, y, tid, bat}: det senaste slutet
        try:
            raw = json.loads(self.path.read_text())
            self.posts = {h: p for h, p in (raw.get("slut", {}) if isinstance(raw, dict) else {}).items() if self._valid(p)}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            print(f"{self.path}: {type(e).__name__}: {e}: inga slut", file=sys.stderr)

    @staticmethod
    def _valid(p) -> bool:
        return isinstance(p, dict) and isinstance(p.get("omrade"), str) and isinstance(p.get("bat"), str) and \
            all(isinstance(p.get(k), (int, float)) and math.isfinite(p[k]) for k in ("x", "y", "tid"))

    def add(self, h: str, area: str, x: float, y: float, boat: str) -> None:
        """Ägaren `h`:s båt (`boat`, sanningens id) slutade här nu. Samma båt en gång till ändrar inget."""
        now = self.clock()
        self.posts = {k: p for k, p in self.posts.items() if now - p["tid"] < KEPT_S}
        old = self.posts.get(h)
        if old is not None and (old["omrade"], old["bat"]) == (area, boat):
            return
        self.posts[h] = {"omrade": area, "x": round(float(x), 2), "y": round(float(y), 2), "tid": now, "bat": boat}
        self._save()

    def _of(self, h: str, area: str) -> dict | None:
        p = self.posts.get(h)
        return p if p is not None and p["omrade"] == area and self.clock() - p["tid"] < KEPT_S else None

    def avoid(self, h: str, area: str) -> list[float] | None:
        """Platsen den nya båten ska ligga långt från i havet: [x, y], eller None."""
        p = self._of(h, area)
        return [p["x"], p["y"]] if p is not None else None

    def closed_until(self, h: str, area: str) -> float | None:
        """Till när havet är stängt för ägaren (unix-tid), eller None. Bara de hav där det inte går att komma långt nog bort."""
        p = self._of(h, area)
        if p is None or can_avoid(area, p["x"], p["y"]):
            return None
        until = p["tid"] + CLOSED_S
        return until if self.clock() < until else None

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump({"slut": self.posts}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError as e:                        # regeln gäller ändå medan lobbyn går
            print(f"{self.path}: {type(e).__name__}: {e}", file=sys.stderr)
