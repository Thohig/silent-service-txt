"""Världskartan ombord (V3, `docs/historik/PLAN_EN_VARLD.md`): det båten hört om världens läge och de andra båtarna, med tiden.

Staben säger det i ordern vid inträdet och i telegram (`FleetWord`, skriven i `campaign.WorldTheatre`), radion lägger det på
bussen (`events.TelegramReceived.world`), och kunskapen minns det (`WorldPicture`, `Knowledge.world`). Kartan visar bara det
(`WorldMapView`, `Game.world_map`): en båt som ligger djupt har en gammal karta. Havet är områdets nyckel, aldrig ett läge i
havet, och kartan säger aldrig något om fienden. Menyns läge (`/k114/omraden`) är en annan källa och når aldrig hit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .broadcasts import day_now, day_words
from .overfart import AREA_NAMES, PASS_AREAS

YEAR = 1962


@dataclass(frozen=True)
class FleetBoat:
    """En av våra andra båtar som staben säger den: i havet `area`, eller på väg därifrån till `to`."""
    name: str
    area: str
    to: str | None = None


@dataclass(frozen=True)
class FleetWord:
    """Det en order eller ett telegram säger om världen: läget (fred, kris, krig), båtarna som är nya eller har flyttat, och
    de som staben inte längre vet något om."""
    phase: str | None = None
    boats: tuple[FleetBoat, ...] = ()
    gone: tuple[str, ...] = ()

    @property
    def about_phase(self) -> bool:
        """Beskedet om läget självt (`WorldTheatre._crisis_message`), inte ett om båtarna, som alltid har läget med sig."""
        return self.phase is not None and not self.boats and not self.gone


@dataclass
class WorldPicture:
    """Kunskapens minne av det: läget och när vi fick veta det, och per båt (havet, målet, när). Havet None: vårt eget."""
    phase: str | None = None
    phase_t: int = 0
    boats: dict[str, tuple[str | None, str | None, int]] = field(default_factory=dict)

    def hear(self, t: int, word: FleetWord) -> None:
        if word.phase is not None:
            self.phase, self.phase_t = word.phase, t
        for b in word.boats:
            self.boats[b.name] = (b.area, b.to, t)
        for name in word.gone:
            self.boats.pop(name, None)

    def here(self, t: int, name: str, present: bool) -> None:
        """Staben meddelar en båt i vårt eget hav (`events.FriendlyBoatReported`), eller att den lämnat det."""
        if present:
            self.boats[name] = (None, None, t)
        elif self.boats.get(name, ("",))[0] is None:
            del self.boats[name]


@dataclass(frozen=True)
class MapBoat:
    """En båt på kartan: i havet `area`, eller på väg därifrån till `to`; `told`: när staben sade det ("den 26, kl. 14.00")."""
    name: str
    area: str
    to: str | None
    told: str


@dataclass(frozen=True)
class WorldMapView:
    """Kartan som kaptenen ser den: vårt hav och vår båt, datumet i almanackan, läget och när vi hörde det, båtarna."""
    area: str
    own: str
    date: str
    phase: str | None
    phase_told: str
    boats: tuple[MapBoat, ...]

    @classmethod
    def from_plain(cls, d: dict) -> WorldMapView:
        """Ur sändningen (`net.Seat.push`, `dataclasses.asdict`)."""
        return cls(**{**d, "boats": tuple(MapBoat(**b) for b in d["boats"])})


def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} OCH {names[-1]}"


def fleet_text(boats: tuple[FleetBoat, ...], gone: tuple[str, ...] = (), told: dict[str, list] | None = None) -> str:
    """Stabens ord om båtarna, i versaler: de som ligger lika i en mening. `told`: det mottagaren vet sedan förut
    (namnet → [havet, målet]); en båt som bytt hav har gått dit."""
    told, rows = told or {}, {}
    for b in sorted(boats, key=lambda b: b.name):
        before = told.get(b.name)
        if b.to is not None:
            key = f"ÄR PÅ VÄG FRÅN {AREA_NAMES[b.area]} TILL {AREA_NAMES[b.to]}"
        elif b.area in PASS_AREAS:                  # ett pass (V4) är inget hav att patrullera
            key = f"GÅR GENOM {AREA_NAMES[b.area]}"
        elif before is not None and before[1] == b.area:
            key = f"ÄR FRAMME I {AREA_NAMES[b.area]}"
        elif before is not None and before[0] != b.area:
            key = f"HAR GÅTT TILL {AREA_NAMES[b.area]}"
        else:
            key = f"PATRULLERAR {AREA_NAMES[b.area]}"
        rows.setdefault(key.upper(), []).append(b.name)
    out = [f"{_names(names)} {key}." for key, names in rows.items()]
    if gone:
        out.append(f"STABEN HAR INGEN UPPGIFT LÄNGRE OM {_names(sorted(gone))}.")
    return " ".join(out)


def when(day: int | None, start_clock: int, t: int) -> str:
    """Tiden för en uppgift, i båtens tid: "den 26, kl. 14.00" (dagen i oktober havet började: `day`)."""
    s = (start_clock + t) % 86400
    clock = f"kl. {s // 3600:02d}.{s % 3600 // 60:02d}"
    now = day_now(day, start_clock, t)
    return clock if now is None else f"den {now if now <= 31 else now - 31}, {clock}"


def build(picture: WorldPicture, area: str, own: str, day: int | None, start_clock: int, now: int) -> WorldMapView:
    today = day_now(day, start_clock, now)
    return WorldMapView(
        area, own, f"{day_words(today)} {YEAR}" if today is not None else "", picture.phase,
        when(day, start_clock, picture.phase_t) if picture.phase is not None else "",
        tuple(MapBoat(name, sea or area, to, when(day, start_clock, t))
              for name, (sea, to, t) in sorted(picture.boats.items()) if name != own))
