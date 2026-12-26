"""Vad en rapport leder till (RA1–RA5, `docs/historik/uppdrag/rapporterna.md`): högst en följd per rapport, så att radion inte svämmar över.

Sanning (staben). Alla delar som svarar på en sänd rapport frågar `taken` först och skriver `note` när de tagit den. `report_n` är
rapportens nummer ombord (`dispatch.SentReport.number`); `what` är följdens namn, för mätningen och testerna. Lagras i
`world.mission["foljder"]`: båtens id → {numret: följden}, de `KEPT` senaste."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .world import World

KEPT = 100


def taken(world: World, boat_id: str, report_n: int) -> str | None:
    """Följden rapporten redan fått, eller None."""
    return world.mission.get("foljder", {}).get(boat_id, {}).get(str(report_n))


def note(world: World, boat_id: str, report_n: int, what: str) -> None:
    """Rapporten har fått sin följd."""
    mine = world.mission.setdefault("foljder", {}).setdefault(boat_id, {})
    mine[str(report_n)] = what
    for old in list(mine)[:-KEPT]:
        del mine[old]
