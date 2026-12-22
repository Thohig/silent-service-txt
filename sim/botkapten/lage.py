"""Läget så som botkaptenen ser det: statusraden och översikten, det en spelare har på skärmen. Allt är besättningens
bedömningar med sin kvalitet; han har ingen egen bild av havet."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..reports import Quality

if TYPE_CHECKING:
    from ..overview import ContactRow
    from ..protocol import GameView

PERISKOPDJUP_M = 18.5           # masterna når upp (status.periscope_depth gäller djupet nu)
FIENDE = ("threat", "contact")  # översiktens slag (`sonar_view.KINDS`): inte civila, ofarliga och egna
NARA_NM = 5.0                   # ett hot så här nära: då är vi inte på väg någonstans

BORT_GRADER = 80                # kursen så nära bäringen från oss: han går bort


@dataclass(frozen=True)
class Lage:
    """Statusraden (`StatusSnapshot`) och översiktens rader vid en tanke. Byggs om varje gång, sparas aldrig."""
    now: int
    status: object
    order: tuple[str, ...]              # det ordern kräver, med översiktens ord ("rapportera", "fotografera" …)
    kontakter: tuple[ContactRow, ...]
    samband: bool = False               # sambandstillfället är öppet

    @property
    def jagade(self) -> bool:
        return self.status.hunted

    @property
    def uppe(self) -> bool:
        """På periskopdjup och beordrade att stanna där."""
        s = self.status
        return s.periscope_depth and not s.surfaced and s.ordered_depth <= PERISKOPDJUP_M and not s.under_ice

    def hotet(self, inom_nm: float) -> ContactRow | None:
        """Närmaste hållna hotet inom avståndet som inte drar bort från oss (kursen räknas när lösningen duger)."""
        hot = [k for k in self.kontakter
               if k.kind == "threat" and k.held and k.range_nm is not None and k.range_nm <= inom_nm
               and not (k.range_nm > NARA_NM and k.quality is not None and k.quality >= Quality.OSAKER
                        and k.course is not None and abs((k.course - k.bearing + 180) % 360 - 180) < BORT_GRADER)]
        return min(hot, key=lambda k: k.range_nm, default=None)

    @property
    def hot_nara(self) -> bool:
        """Ett hållet hot inom `NARA_NM` enligt plottet."""
        return any(k.kind == "threat" and k.held and k.range_nm is not None and k.range_nm < NARA_NM
                   for k in self.kontakter)

    @property
    def ser_fartyg(self) -> bool:
        """Sonar håller ett stort fartyg som kan vara fiendens."""
        return any(k.held and k.kind in FIENDE and stort(k.classification) for k in self.kontakter)

    def mal(self, inom_nm: float, farsk_s: int = 60) -> ContactRow | None:
        """Närmaste målet för ett skott: hållet, klassat transport- eller tankfartyg, minst god lösning."""
        bra = [k for k in self.kontakter
               if k.held and k.kind in FIENDE and stort(k.classification)
               and k.class_quality >= Quality.GOD and k.quality is not None and k.quality >= Quality.GOD
               and k.range_nm is not None and k.range_nm <= inom_nm and k.bearing_age_s <= farsk_s]
        return min(bra, key=lambda k: k.range_nm, default=None)


def stort(klassning: str) -> bool:
    return "transport" in klassning or "tank" in klassning


def las(game: GameView) -> Lage:
    """Läget nu ur snittet."""
    vy = game.overview()
    rader = {rad.label: rad.text for rad in vy.lines if rad.panel == "UPPDRAG"}
    order = tuple(rader["Ordern"].split(", ")) if "Ordern" in rader else ()
    return Lage(game.now, game.status(), order, tuple(vy.contacts), rader.get("Samband", "").startswith("öppet nu"))
