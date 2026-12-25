"""Snittet mellan spelet och ett gränssnitt: det `ui/` får läsa och göra.

`Game` uppfyller det i samma process; `RemoteGame` (`sim/remote.py`) uppfyller det genom JSON, som ett
gränssnitt mot en server gör. Allt här är kunskap och egna instrument: inget leder till världen
(`tests/test_protocol.py` vaktar att `ui/` bara använder dessa namn).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Iterator, Protocol, runtime_checkable

if TYPE_CHECKING:
    from .chart import ChartView
    from .events import EventBus
    from .game import StatusSnapshot
    from .knowledge import HeardContact
    from .overview import OverviewView
    from .periscope import PeriscopePicture
    from .profile import ProfileView
    from .reports import Report
    from .rooms import RoomsView
    from .sonar_view import SonarView
    from .systems import SystemsView
    from .telegrammen import Telegram
    from .world_map import WorldMapView

# händelserna gränssnittet lyssnar på (bussen i ett `RemoteGame` får bara dessa)
UI_EVENTS = ("ReportDelivered", "SoundHeard", "OwnSoundMade", "TimeScaleChanged", "GameEnded")


@runtime_checkable
class GameView(Protocol):
    bus: EventBus                     # UI_EVENTS
    secret_order: str
    over: bool
    time_scale: int
    now: int
    warmup_pending: bool

    def command(self, text: str, by: str = "captain") -> None: ...
    def tick(self) -> list[Report]: ...
    def poll(self) -> None: ...       # läs det servern skickat (varje bildruta); lokalt ingenting
    def warm_up(self) -> None: ...
    def warm_up_steps(self, every: int = 60) -> Iterator[int]: ...

    def clock_str(self, sim_t: int | None = None) -> str: ...
    def status(self) -> StatusSnapshot: ...
    def chart(self) -> ChartView: ...
    def profile(self) -> ProfileView: ...
    def sonar(self) -> SonarView: ...
    def systems(self) -> SystemsView: ...
    def overview(self) -> OverviewView: ...
    def rooms(self) -> RoomsView: ...
    def world_map(self) -> WorldMapView | None: ...      # None utanför den gemensamma världen (V3)
    def telegrams(self) -> tuple[Telegram, ...]: ...     # det radion tagit emot (loggen efter en omladdad sida)

    @property
    def bridge_picture(self) -> PeriscopePicture | None: ...
    @property
    def periscope_picture(self) -> PeriscopePicture | None: ...
    @property
    def periscope_blocked(self) -> tuple[int, str] | None: ...
    def heard_contacts(self) -> tuple[HeardContact, ...]: ...


# namnen gränssnittet får använda (testet jämför med det `ui/` läser)
NAMES = frozenset({"bus", "secret_order", "over", "time_scale", "now", "warmup_pending", "command", "tick", "poll",
                   "warm_up", "warm_up_steps", "clock_str", "status", "chart", "profile", "sonar", "systems",
                   "overview", "rooms", "world_map", "telegrams", "bridge_picture", "periscope_picture", "periscope_blocked", "heard_contacts"})
