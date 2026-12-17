"""Djupprofilen: ubåten sedd från sidan, över tid (kunskap, aldrig sanning).

Motsvarigheten till sjökortet i höjdled. Varje station bidrar med egna
element via `Station.profile_items()`; Game samlar dem i en `ProfileView`.
Den vågräta axeln är simtid (sekunder), den lodräta djup i meter. Allt
bygger på vad besättningen vet: djupmätaren, sonarens språngskikt,
isekolodets lodningar, ekolodets lodningar av botten och ljud sonar hört.
Gränssnittet rastrerar elementen (ui/profile_render.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .reports import Quality


@dataclass(frozen=True)
class Level:
    """Ett vågrätt djup: periskopdjup, språngskikt, provdjup, krossdjup."""
    depth: float
    label: str
    style: str
    char: str = "─"


@dataclass(frozen=True)
class DepthTrace:
    """Egen ubåts djup över tid, enligt djupmätaren: (t, djup)."""
    points: tuple[tuple[int, float], ...]
    style: str = "own"


@dataclass(frozen=True)
class BottomSounding:
    """Ekolodets lodning: botten på detta djup vid tiden t (och beräknad position)."""
    t: int
    depth: float
    x: float | None = None
    y: float | None = None


@dataclass(frozen=True)
class ChartBottom:
    """Sjökortets djup längs besticket över tid: (t, djup)."""
    points: tuple[tuple[int, float], ...]


@dataclass(frozen=True)
class IceSounding:
    """Isekolodets lodning: tjocklek och isens undersida (meter) vid tiden t."""
    t: int
    thickness: float
    draft: float
    open: bool
    usable: bool


@dataclass(frozen=True)
class HeardEvent:
    """Något sonar hörde (eller vi själva gjorde) vid tiden t, med en symbol."""
    t: int
    kind: str
    symbol: str
    style: str
    near: bool = False


# vilket ljud som vinner när två hamnar i samma kolumn (ui/profile_render.py, webbens profilritning.ts via ord.json),
# det senare vid lika; sonar behåller därför bara ett ljud per sekund (`SonarRoom._note`)
EVENT_PRIO = {"explosion": 6, "breakup": 6, "splash": 5, "own_launch": 5, "own_blow": 5, "own_astern": 4,
              "buoy_ping": 4, "own_ping": 4, "own_decoy": 4, "practice": 3, "buoy": 3,
              "uwt": 2, "ping": 1}


@dataclass(frozen=True)
class Cable:
    """Radions flytkabel ute (långvåg): från tornet upp till ytan."""


@dataclass(frozen=True)
class ProfileNote:
    text: str
    quality: Quality | None = None


ProfileItem = Level | DepthTrace | BottomSounding | ChartBottom | IceSounding | HeardEvent | Cable | ProfileNote


@dataclass
class ProfileView:
    clock: str
    now: int                        # simtid, sekunder
    start_clock: int                # klockan vid simtid 0, sekunder efter midnatt
    depth: float                    # djupmätaren
    ordered_depth: float
    speed: float
    course: float
    items: list[ProfileItem] = field(default_factory=list)
    astern: bool = False            # båten går akterut

    def of(self, cls: type) -> list:
        return [i for i in self.items if isinstance(i, cls)]

    @property
    def notes(self) -> list[ProfileNote]:
        return self.of(ProfileNote)

    @property
    def cable(self) -> bool:
        return bool(self.of(Cable))

    @property
    def levels(self) -> list[Level]:
        return sorted(self.of(Level), key=lambda lv: lv.depth)

    @property
    def trace(self) -> list[tuple[int, float]]:
        return [p for tr in self.of(DepthTrace) for p in tr.points]

    @property
    def bottom(self) -> list[BottomSounding]:
        return sorted(self.of(BottomSounding), key=lambda b: b.t)

    @property
    def chart_bottom(self) -> list[tuple[int, float]]:
        return [p for cb in self.of(ChartBottom) for p in cb.points]

    @property
    def ice(self) -> list[IceSounding]:
        return sorted(self.of(IceSounding), key=lambda s: s.t)

    @property
    def events(self) -> list[HeardEvent]:
        return sorted(self.of(HeardEvent), key=lambda e: e.t)

    def latest_bottom(self) -> BottomSounding | None:
        b = self.bottom
        return b[-1] if b else None
