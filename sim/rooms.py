"""Avdelningarna (R1–R6, båten som karta): rummet kaptenen är i, som text och som läge för ljudet.

Båten har fem avdelningar och tornet (`ROOMS`). Kaptenens plats bor i `FirstOfficer.captain_at` och sparas med båten;
hytten (`cabin`) och mässen (`mess`) ligger i avdelning 2 (`room_of`). Varje station lämnar det som märks av den i rummet
(`Station.room_items`), ur sina egna instrument och sin kunskap, aldrig ur sanningen om andra fartyg; `Game` samlar dem i
en `RoomsView`:

- `Glow`: skenet på båtremsan (i alla rum, var kaptenen än är): gult i torpedrummet vid laddning, rött där det läcker,
  en punkt i radiohytten när ett telegram tas emot.
- `RoomLine`: en rad i rummet. Bara rummet kaptenen är i.
- `Sense`: det man märker och hör var man än är ombord: lutningen, skrovet, maskineriet, pingarna. Aldrig bäringar eller
  siffror; de finns i centralen.
- `Cue`: rummets läge för ljudet, med namnen i klientens `AVDELNINGSLJUD` (`web/client/src/ljud/avdelning.ts`). En
  slinga har styrkan `level`; ett engångsljud har också sekunden `t` då det hände.

Texterna är mallar per nyckel (`TEXT`, `register`), som rapporternas: stationen säger nyckeln och datan.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

ROOMS = ("torpedrum", "kojer", "central", "radiohytt", "maskinrum")     # avdelning 1–5, förut till akterut
TOWER = "torn"                                                         # ovanför centralen
WALKS = ("torpedrum", "kojer", "radiohytt", "maskinrum", TOWER)        # rummen utanför centralen
# rummens namn (båtremsan och rummets skylt): numret, namnet, ryskan, förkortningen och ordern dit
NAMES = {
    "torpedrum": ("1", "Torpedrummet", "ТОРПЕДНЫЙ ОТСЕК", "TORP", "gå torpedrummet"),
    "kojer": ("2", "Kojerna och mässen", "ЖИЛОЙ ОТСЕК", "KOJ", "gå kojerna"),
    "central": ("3", "Centralen", "ЦЕНТРАЛЬНЫЙ ПОСТ", "CENTR", "gå centralen"),
    "radiohytt": ("4", "Radiohytten", "РАДИОРУБКА", "RADIO", "gå radiohytten"),
    "maskinrum": ("5", "Maskinrummet", "ТУРБИННЫЙ ОТСЕК", "MASK", "gå maskinrummet"),
    TOWER: ("", "Tornet", "БОЕВАЯ РУБКА", "TORN", "gå tornet"),
}
# tryckskrovets nio avdelningar (`sim/damage.py`) i remsans fem
ROOM_OF_COMPARTMENT = {1: "torpedrum", 2: "kojer", 3: "central", 4: "radiohytt"}


def room_of(captain_at: str) -> str:
    """Rummet på båtremsan: hytten och mässen är avdelning 2."""
    return "kojer" if captain_at in ("cabin", "mess") else captain_at


def compartment_room(n: int) -> str:
    return ROOM_OF_COMPARTMENT.get(n, "maskinrum")


Data = dict[str, Any]
# rummens och sinnenas texter: nyckel -> data -> text
TEXT: dict[str, Callable[[Data], str]] = {
    # rummen som de är
    "torpedrum": lambda d: "Längst förut. Tuberna i två rader, durken fet av olja.",
    "kojer": lambda d: "Kojerna i tre våningar, gardinerna fördragna. Längst in mässen med sitt bord.",
    "radiohytt": lambda d: "Trångt som ett skåp. Mottagarna från golv till tak, telegrafistens stol fastskruvad.",
    "maskinrum": lambda d: "Smala gångar mellan maskinerna, durkplåt och handledare.",
    "torn": lambda d: "Kommandotornet. Lejdaren upp mot luckan.",
    # det man märker
    "tilt.bow": lambda d: "Durken lutar förut. Man håller i sig.",
    "tilt.stern": lambda d: "Durken lutar akterut. Man håller i sig.",
    "groan": lambda d: "Skrovet knakar.",
    "turbine": lambda d: ("Turbinen mullrar i durken." if d["fast"] else "Turbinen går lågt.")
    if d["room"] == "maskinrum" else
    ("Turbinens muller känns genom skotten." if d["fast"] else "Turbinen hörs svagt akterifrån."),
    "electric": lambda d: "Smygmotorn susar." if d["room"] == "maskinrum" else "Tyst. Bara smygmotorns sus akterifrån.",
    "dim": lambda d: "Nödbelysningen är tänd, resten är mörkt." if d["scram"] else "Dämpad belysning, vi går på batteriet.",
    "sea": lambda d: "Båten rullar i sjön." if d["surfaced"] else "Sjögången känns ända hit ned.",
    "hush": lambda d: "Tystnad i båten. Alla viskar.",
    "ping": lambda d: "Pingarna hörs genom skrovet.",
    "charge": lambda d: "Sjunkbomber. Hela båten skakar." if d["near"] else "Dova detonationer utanför skrovet.",
    "screws": lambda d: "Propellrar hörs genom skrovet.",
    "launch": lambda d: "En stöt genom båten: vårt eget skott.",
}


def register(texts: dict[str, Callable[[Data], str]]) -> None:
    """Stationerna registrerar rummens rader i sina egna moduler, som fraserna."""
    TEXT.update(texts)


def text(key: str, data: Data | None = None) -> str:
    return TEXT[key](data or {})


@dataclass(frozen=True)
class Glow:
    """Skenet i ett rum på båtremsan. level: warn, alarm eller dot (en punkt)."""
    room: str
    level: str
    why: str = ""                       # loading, leak, telegram (remsans verktygstips i klienten)


@dataclass(frozen=True)
class RoomLine:
    """En rad i rummet: nyckeln till mallen, texten och tonen ("", dim, warn, alarm)."""
    key: str
    text: str
    tone: str = ""


@dataclass(frozen=True)
class Sense:
    """Det man märker var man än är ombord."""
    key: str
    text: str


@dataclass(frozen=True)
class Cue:
    """Rummets läge för ljudet: namnet i `AVDELNINGSLJUD`, styrkan 0–1, och sekunden för ett engångsljud."""
    name: str
    level: float = 1.0
    t: int | None = None


@dataclass(frozen=True)
class RoomsView:
    at: str                             # rummet på remsan (`room_of`)
    captain_at: str                     # platsen: central, cabin, mess eller ett av `WALKS`
    glows: tuple[Glow, ...] = ()
    lines: tuple[RoomLine, ...] = ()
    senses: tuple[Sense, ...] = ()
    cues: tuple[Cue, ...] = ()
    call: str | None = None             # vakthavandes kallelse till centralen, medan den gäller


@dataclass(frozen=True)
class Call:
    """Vakthavandes kallelse, bland stationernas delar."""
    text: str


def line(key: str, data: Data | None = None, tone: str = "") -> RoomLine:
    return RoomLine(key, text(key, data), tone)


def sense(key: str, data: Data | None = None) -> Sense:
    return Sense(key, text(key, data))


def build(captain_at: str, items: list) -> RoomsView:
    """Vyn ur stationernas delar. Raderna i stationernas ordning; sinnena i mallarnas ordning, så att de inte
    hoppar när ett kommer till."""
    at = room_of(captain_at)
    order = list(TEXT)
    pick = lambda cls: tuple(i for i in items if isinstance(i, cls))  # noqa: E731
    lines = pick(RoomLine)
    if at in WALKS and captain_at != "mess":        # mässen är kortbordet
        lines = (line(at, tone="dim"), *lines)
    call = next((i.text for i in items if isinstance(i, Call)), None)
    return RoomsView(at, captain_at, pick(Glow), lines,
                     tuple(sorted(pick(Sense), key=lambda s: order.index(s.key))), pick(Cue), call)
