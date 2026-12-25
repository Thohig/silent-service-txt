"""Hamnen som stängde (H2): spelarna som hade sin båt i Kolafjorden, och överfarterna som började där.

Från 7.6 till H2 började varje båt vid kajen i Poljarnyj (`kola`). Nu väljer spelaren hav i menyn, och hamnen är verkstad
(`omrade.HARBOR_ENV`). Ligger en hamn kvar i datamappen när lobbyn startar utan miljövariabeln stängs den en gång:

- en båt som lämnat fjorden men inte mottagits av lobbyn går till `Crossings`, och kommer fram som andra (`overfart.leg`);
- ägarna till båtarna som låg kvar skrivs i `<datamapp>/hamnen.json`: de går in i världen i menyn som alla andra, och
  hälsningen säger en gång varför båten är borta (`epoch_end: "hamnen"`);
- filen och kopiorna läggs i arkivet (`omraden/arkiv/kola-epok<n>-<tid>/`), inget raderas.

Filen har bara nycklarnas SHA-256 (`spelare.owner`), och en ägare stryks när han fått veta det.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import sparande
from .overfarter import Crossings

FILE = "hamnen.json"
WHY = "hamnen"                  # `epoch_end` i hälsningen (`web/client/src/spel.ts`, `epokSlut`)


class ClosedHarbor:
    """Ägarna till hamnens båtar som inte fått veta att den stängt."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.path = self.root / FILE
        self.owed: list[str] = []
        try:
            raw = json.loads(self.path.read_text())
            self.owed = [o for o in raw if isinstance(o, str)] if isinstance(raw, list) else []
        except FileNotFoundError:
            pass
        except sparande.READ_ERRORS as e:
            print(f"{self.path}: {type(e).__name__}: {e}", file=sys.stderr)

    def close(self, crossings: Crossings) -> bool:
        """Stäng en hamn som finns kvar i datamappen; sant om det fanns en. Går något inte att skriva står hamnens fil
        kvar, och nästa start försöker igen."""
        from .omrade import HARBOR, SHAPE_ERRORS, area_path, migrate
        store = sparande.Store(area_path(self.root, HARBOR), HARBOR)
        if not store.files():
            return False
        state = None
        for path in store.candidates():
            try:
                state = migrate(sparande.read(path))
                break
            except (*sparande.READ_ERRORS, *SHAPE_ERRORS) as e:
                print(f"{path}: {type(e).__name__}: {e}", file=sys.stderr)
        try:
            if state is not None:
                if not all([crossings.add(p) for p in state["posts"]]):
                    return False
                on_way = {p["owner"] for p in state["posts"]}
                owners = [s["owner"] for s in state["seats"]] + list(state["former"])
                self.owed += [o for o in dict.fromkeys(owners) if o and o not in on_way and o not in self.owed]
                self._save()
            where = store.end_epoch(state["epoch"] if state is not None else max(store.epochs(), default=0) + 1)
            store.summary_path.unlink(missing_ok=True)
        except OSError as e:
            print(f"hamnen kunde inte stängas: {type(e).__name__}: {e}", file=sys.stderr)
            return False
        print(f"hamnen är stängd: {len(self.owed)} spelare får veta det, arkiverad i {where}", file=sys.stderr)
        return True

    def why(self, owner: str) -> str | None:
        """Skälet i hälsningen till en ägare som inte fått veta det."""
        return WHY if owner in self.owed else None

    def told(self, owner: str) -> None:
        if owner not in self.owed:
            return
        self.owed.remove(owner)
        try:
            self._save()
        except OSError as e:
            print(f"{self.path}: {type(e).__name__}: {e}", file=sys.stderr)

    def _save(self) -> None:
        if not self.owed:
            self.path.unlink(missing_ok=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.owed, f)
        os.replace(tmp, self.path)
