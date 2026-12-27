"""Patrullen dag för dag åt den vars båt slutade medan han var borta (LB4, `sim/berattelse.py`): bredvid beskedet (`overgivna.py`), tills han läst det.

Havets process bygger den när båten slutat (`pack`), på båda språken, för vilket han väljer nästa gång vet ingen, och bara det som
slutrapporten visar: aldrig rapporternas `data`, och därför varken något han skrivit eller något besättningen inte sagt. Den går med beskedet
(`Area._end_post`, fältet `dagar`) genom havets fil till lobbyn, som lägger den i en egen fil, `<datamapp>/berattelse-<beskedets nummer>.xz`
(0600). `overgivna.json` skrivs om vid varje besked, och hade annars blivit 10 MB med 500 som väntar. Filen ligger i datamappens rot, för
kopian före ett byte av version tar bara den och `omraden/` (`deploy/k114-gemensamt`).
"""
from __future__ import annotations

import base64
import json
import lzma
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from sim.en import Tolk
from sim.events import ReportDelivered
from sim.net import days_of

from . import felplats

NAME = "berattelse-{}.xz"
LANGUAGES = ("sv", "en")
MOST = 200_000                  # tecken: tio gånger en full logg; en större följer inte med
_ID = re.compile(r"[A-Za-z0-9]{1,40}")
# fönstret 1 MB: båda språken ryms (~200 kB), och packningen tar inte de 90 MB minne som standarden gör
_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 6, "dict_size": 1 << 20}]


def ended_at(g) -> int:
    """När båtens patrull slutade: havet kan ha gått vidare sedan dess, och slutrapporten har bara klockslaget."""
    h, m, s = (int(x) for x in g.ending["clock"].split(":"))
    return g.now - (g.start_clock + g.now - (h * 3600 + m * 60 + s)) % 86400


def pack(g) -> str | None:
    """Dagarna på båda språken, packade, eller None: utan logg (en sparfil från före den), och vid ett fel, för beskedet ska fram ändå."""
    try:
        end = ended_at(g)
        tolk = Tolk(SimpleNamespace(game=g, citerbara=[r for _, r in g.patrol_log()]))
        days = {"sv": days_of(g, end), "en": days_of(g, end, lambda t, r: tolk.event(ReportDelivered(t, r)).report)}
        if not days["sv"]:
            return None
        text = json.dumps(days, ensure_ascii=False, separators=(",", ":"))
        packed = base64.b64encode(lzma.compress(text.encode(), filters=_FILTERS)).decode("ascii")
        return packed if len(packed) <= MOST else None
    except Exception as e:
        print(f"berättelsen: {felplats.tell(e)}", file=sys.stderr, flush=True)
        return None


class Stories:
    """Lobbyns filer, en per besked. Inget av dem hålls i minnet."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def path(self, id: str) -> Path | None:
        return self.root / NAME.format(id) if isinstance(id, str) and _ID.fullmatch(id) else None

    def keep(self, id: str, packed: Any) -> None:
        """Innan beskedet kvitteras. Går det inte får han beskedet utan berättelsen."""
        if (path := self.path(id)) is None or not isinstance(packed, str) or len(packed) > MOST:
            return
        tmp = path.with_name(path.name + ".tmp")
        try:
            raw = base64.b64decode(packed, validate=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except (OSError, ValueError) as e:
            print(f"{path}: {felplats.tell(e)}", file=sys.stderr, flush=True)

    def read(self, id: str, sprak: str) -> list[dict[str, Any]] | None:
        """Dagarna på spelarens språk, eller None: ett besked utan berättelse, eller en fil som inte går att läsa."""
        if (path := self.path(id)) is None:
            return None
        try:
            days = json.loads(lzma.decompress(path.read_bytes()))[sprak if sprak in LANGUAGES else "sv"]
            return days if isinstance(days, list) and days else None
        except FileNotFoundError:
            return None
        except (OSError, EOFError, lzma.LZMAError, ValueError, KeyError, TypeError) as e:
            print(f"{path}: {felplats.tell(e)}", file=sys.stderr, flush=True)
            return None

    def drop(self, id: str) -> None:
        if (path := self.path(id)) is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError as e:
                print(f"{path}: {felplats.tell(e)}", file=sys.stderr, flush=True)

    def sweep(self, ids: set[str]) -> None:
        """När lobbyn startar: filerna vars besked inte finns kvar."""
        kept = {NAME.format(i) for i in ids}
        for p in self.root.glob(NAME.format("*") + "*"):
            if p.name not in kept:
                try:
                    p.unlink(missing_ok=True)
                except OSError as e:
                    print(f"{p}: {felplats.tell(e)}", file=sys.stderr, flush=True)
