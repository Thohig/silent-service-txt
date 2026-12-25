"""Händelsebuss mellan simulering, besättning och gränssnitt.

Allt som händer ombord publiceras här. Stationer, kunskapslagret,
gränssnittet och framtida lager (talsyntes, berättelse, politisk officer)
prenumererar på det de bryr sig om utan att känna till varandra.

Prenumeranter anropas synkront i den ordning de registrerades. Game
registrerar kunskapslagret före stationerna, så att en stations
hanterare alltid ser uppdaterad kunskap.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, TypeVar

from .reports import Quality, Report

if TYPE_CHECKING:
    from .world_map import FleetWord
    from .icemap import IceSoundingObs
    from .periscope import PeriscopePicture
    from .zigzag import ConvoyEstimate
    from .tma import BearingObs


@dataclass(frozen=True)
class Event:
    t: int


@dataclass(frozen=True)
class Tick(Event):
    pass


# --- order och rapporter ------------------------------------------------------
@dataclass(frozen=True)
class OrderIssued(Event):
    text: str
    order: Any
    by: str = "captain"           # vem som gav ordern: captain, starpom eller rummet (BY_ROOM)


BY_ROOM = "rummet"      # rummet ger ordern när kaptenen loggat ut (`sim/net.py`, `Seat.hand_over`): ingen kvittens


@dataclass(frozen=True)
class ReportDelivered(Event):
    report: Report


@dataclass(frozen=True)
class Handover(Event):
    """Uppvärmningen är slut: kaptenen tar befälet efter warm_s sekunders vakt."""
    warm_s: int


@dataclass(frozen=True)
class Relocated(Event):
    """Båten kom tillbaka ur vilan på en annan plats (`Sea.wake`): starpom har fört den `dx`, `dy` sjömil undan
    medan kaptenen var borta. Egna instrument (logg och gyro) vet det: besticket följer med, osäkrare. `why`: undan från
    andra fartyg ("ships") eller till djupare vatten ("shoal"). `lifted`: båten låg på botten, och har lättat."""
    dx: float
    dy: float
    why: str = "ships"
    lifted: bool = False


@dataclass(frozen=True)
class Boarded(Event):
    """En båt som ingen haft går in i havet (`Sea.wake` med `fresh`, M5.4): området har gått utan den, och dess
    patrull börjar nu. Det som hänt före (sambandstider, besticket sedan avgången) gäller inte båten."""


@dataclass(frozen=True)
class TimeScaleChanged(Event):
    scale: int
    reason: str = ""


# --- sensorer (det sonaroperatören uppfattar) --------------------------------
@dataclass(frozen=True)
class ContactDetected(Event):
    designation: str
    bearing: float = 0.0
    classification: str = ""
    quality: Quality = Quality.DALIG


@dataclass(frozen=True)
class AirRadarHeard(Event):
    """Radarvarnarens svep på periskopdjup: starkaste flygradarn ("svag" … "mycket stark"),
    eller None när ingen flygradar hörs. Bara när radarvarnaren är uppe."""
    strength: str | None


@dataclass(frozen=True)
class RecordingMade(Event):
    """Sonar har en färdig inspelning av kontakten på band (Clyde)."""
    designation: str


@dataclass(frozen=True)
class PhotoTaken(Event):
    """Periskopfoto av ett spaningsmål, med bildens kvalitet. `target`: "ankarplatsen", eller plottets beteckning på ett
    fartyg (9.3), då med namnet i fören (`ship`) om det gick att läsa."""
    quality: Quality
    target: str
    ship: str = ""


@dataclass(frozen=True)
class PeriscopeSighted(Event):
    """Utkikens bild i periskopet (se sim/periscope.py). Medan masten är uppe kommer en
    bild varannan sekund (live); live=False när svepet eller titten är klar."""
    picture: PeriscopePicture
    live: bool = False


@dataclass(frozen=True)
class EventSighted(Event):
    """Utkiken (bryggan eller periskopet) såg ett plask, en vattenpelare eller en träff:
    bäring och avstånd som de bedömdes. Plottet skriver ett blyertsmärke."""
    kind: str           # splash, column, hit
    bearing: float
    range_nm: float
    practice: bool = False
    source: str = "brygga"


@dataclass(frozen=True)
class BridgeSighted(Event):
    """Utkikens bild från bryggan (eye "brygga"), varannan sekund medan bryggan är
    bemannad; None när bryggan utryms."""
    picture: PeriscopePicture | None


@dataclass(frozen=True)
class ConvoyAssessed(Event):
    """Plottlagets bild av en konvoj: medlemmar, ben och baskurs (se sim/zigzag.py).
    None: konvojen är inte längre en grupp i plottet."""
    estimate: ConvoyEstimate | None


@dataclass(frozen=True)
class PeriscopeBlocked(Event):
    """Periskopet kom inte upp, t.ex. för att det är is ovanför."""
    reason: str


@dataclass(frozen=True)
class TorpedoInWater(Event):
    """Sonar hör en fientlig torped: no (torped 1, 2 …), kind new/bearing/regained/lost/astern, bäringen.
    astern: tappad i döda sektorn akterut, troligen kvar; until är när den senast kan ha gått ut."""
    no: int
    kind: str
    bearing: float | None
    until: int | None = None


@dataclass(frozen=True)
class HuntSigns(Event):
    """Sonar tolkar ljuden som att fienden har kontakt med oss (snabb pingtakt, sjunkbomber)."""
    reason: str


@dataclass(frozen=True)
class LampSeen(Event):
    """Bryggan ser signallampan från ett örlogsfartyg som följer oss i ytläge utan att skjuta."""
    designation: str


@dataclass(frozen=True)
class BearingObserved(Event):
    obs: BearingObs


@dataclass(frozen=True)
class ClassificationChanged(Event):
    designation: str
    classification: str
    quality: Quality
    name: str = ""              # en av våra båtar, med namnet signallampan gett (KM3b)


@dataclass(frozen=True)
class ContactLost(Event):
    designation: str


@dataclass(frozen=True)
class ContactSunk(Event):
    """Sonar hörde brytningsljud från en känd kontakt: den sjunker."""
    designation: str


@dataclass(frozen=True)
class SoundHeard(Event):
    """Sonaren hörde en transient: ping, plask, detonation, undervattenstelefon …"""
    kind: str
    bearing: float
    designation: str | None = None
    practice: bool = False
    detail: str = ""        # t.ex. "fast" för tät pingtakt
    se: float = 0.0         # signalöverskott i dB: hur starkt det hördes


@dataclass(frozen=True)
class ChargeHeard(Event):
    """En sjunkbomb (eller annan detonation) som sonaren hörde eller maskin kände, som besättningen
    bedömde den: skarp eller signalladdning, med kvalitet, och om den var nära oss."""
    real: bool
    quality: Quality
    near: bool
    source: str             # "sonar" eller "maskin"
    bearing: float | None = None
    damage: bool = False    # maskin: bomben gav skador (skrovet skadat)


@dataclass(frozen=True)
class CouncilHeld(Event):
    """Kärnvapenrådet har hållits: vad zampoliten och starpom sa och på vilken bedömning."""
    zampolit: bool
    starpom: bool
    z_why: str
    s_why: str
    order: str
    attacked: bool
    attacked_q: Quality


@dataclass(frozen=True)
class OwnSoundMade(Event):
    """Egen båt gav ifrån sig ett ljud som hela besättningen hör: ping, launch, blow."""
    kind: str


@dataclass(frozen=True)
class OwnActionLogged(Event):
    """En egen handling som kan ha röjt oss och som plottet skriver upp: report, periscope."""
    kind: str


@dataclass(frozen=True)
class OwnTorpedoHeard(Event):
    """Sonaren hör en egen torped. no = ordningsnummer i avfyrningsordning.

    kind: running, turned, lost, detonated, silent (se sim/sonar.py OwnTorpedo).
    """
    no: int
    kind: str
    bearing: float | None = None
    quality: Quality = Quality.OSAKER
    se: float = 0.0               # signalöverskottet (vattenfallets prickar)


@dataclass(frozen=True)
class IceSounded(Event):
    """Isekolodet (uppåtriktat) har lodat isen ovanför."""
    obs: IceSoundingObs


@dataclass(frozen=True)
class OpeningNotFound(Event):
    """Navigatören sökte en loggad öppning men fann tjock is: den har drivit iväg."""
    no: int


@dataclass(frozen=True)
class ListeningExercise(Event):
    """Lyssningsövningen mot det egna bevakningsfartyget pågår (eller är slut)."""
    active: bool


@dataclass(frozen=True)
class TorpedoExercise(Event):
    """Torpedövningen mot det egna bevakningsfartyget pågår (eller är slut)."""
    active: bool


@dataclass(frozen=True)
class TelegramReceived(Event):
    """Radion har tagit emot något: ett telegram från staben eller en rundradiosändning."""
    text: str               # svensk text, som loggen och telegramvyn visar den
    kind: str = "telegram"  # telegram (staben), broadcast (Radio Moskva)
    number: int = 0         # mottagningsnummer ombord
    world: FleetWord | None = None      # det om världen och de andra båtarna (V3); slaget "order": ordern vid inträdet


@dataclass(frozen=True)
class NuclearOrderRead(Event):
    """Vad ordern eller ett telegram säger om kärnladdningen och om kriget (kunskap: det besättningen
    läst). nuclear: forbidden (uttryckligt förbud), order_only (bara på order från Moskva),
    conditional (om vi angrips med skarpa sjunkbomber), authorized; None = säger inget om det."""
    nuclear: str | None
    war: bool | None
    source: str             # "ordern" eller "telegram N"


@dataclass(frozen=True)
class InterceptHeard(Event):
    """Radiospaning: vad radiomannen hörde av den amerikanska trafiken."""
    air: int                # flygplan vars radio hördes
    ships: int              # örlogsfartyg vars radiotelefoni hördes
    hunting: bool           # jagarna rapporterade kontakt till varandra
    quality: Quality


@dataclass(frozen=True)
class ReportTransmitted(Event):
    """Radion har sänt en rapport till staben (`dispatch.SentReport`). complete = falskt om
    sändningen avbröts: staben fick den inte, men den kan ha pejlats."""
    report: Any
    complete: bool = True


@dataclass(frozen=True)
class PositionReported(Event):
    """En position på något vi söker (t.ex. drivstationen), i beräknade koordinater."""
    name: str
    x: float
    y: float
    sigma: float            # nm vid tidpunkten t_pos
    t_pos: int
    source: str = "radio"   # radio, periskop
    # (kurs, fart i knop) om det som meddelas rör sig (en konvoj), annars None
    motion: tuple[float, float] | None = None
    task: bool = False      # positionen hör till en ny uppgift i ordern (navigatören föreslår kurs dit)


@dataclass(frozen=True)
class SituationReported(Event):
    """Stabens lägesbild (RA3, `lagesomrade.SituationArea`): ett område som flera båtar rapporterat ifrån."""
    area: Any


@dataclass(frozen=True)
class FriendlyBoatReported(Event):
    """Staben meddelar en annan av våra båtar i området (7.0, `campaign.WorldTheatre`): `present` när den gått in,
    annars att den lämnat området. Läget kommer som en vanlig position (`PositionReported`) med båtens namn."""
    name: str
    present: bool = True
    staff: bool = False         # en medbåt, under stabens befäl (M10.2): ingen kapten, och inte på världskartan


@dataclass(frozen=True)
class TasksOrdered(Event):
    """Ett telegram byter det ordern kräver (`Knowledge.order_tasks`): krigspatrullens uppgifter."""
    tasks: tuple[str, ...]
    source: str = "telegram"
    until: int | None = None        # ordern gäller så länge (9.6)


@dataclass(frozen=True)
class DeadlineMoved(Event):
    """Båten har vilat: staben håller uppgiften öppen lika mycket längre (`Knowledge.order_until`)."""
    until: int


@dataclass(frozen=True)
class TransferOrdered(Event):
    """Staben skickar båten till ett annat område (7.7, `sim/overfart.py`): områdets nyckel."""
    area: str


@dataclass(frozen=True)
class GameEnded(Event):
    outcome: str
    summary: dict


E = TypeVar("E", bound=Event)
Handler = Callable[[Any], None]


# prenumeranter som inte hör till spelet och inte sparas med det (`sim/state.py`): fjärrspelets värd
# kopplar på sig själv igen; gränssnittets och provskriptens funktioner sparas aldrig
UNSAVED_MODULES = ("sim.remote", "sim.net")


def _saved_handler(h: Handler) -> bool:
    """Hör prenumerationen till spelet (en metod på ett objekt i `sim/`)? Bara sådana sparas."""
    owner = getattr(h, "__self__", None)
    mod = type(owner).__module__ if owner is not None else getattr(h, "__module__", "") or ""
    # en funktion eller lambda i sim/ sparas också, så att sparandet säger till (den går inte att spara)
    return mod.startswith("sim.") and mod not in UNSAVED_MODULES


class EventBus:
    def _save_state(self) -> dict:
        """Spelets egna prenumerationer, i sin ordning; gränssnittets prenumererar igen efter inläsningen."""
        return {"handlers": {t: [h for h in hs if _saved_handler(h)] for t, hs in self._handlers.items()},
                "published": self.published}

    def _load_state(self, state: dict) -> None:
        self._handlers = defaultdict(list, state["handlers"])
        self.published = state["published"]

    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)
        self.published = 0              # händelser hittills (Game: vyerna byggs om när det ändras)

    def subscribe(self, event_type: type[E], handler: Callable[[E], None]) -> None:
        self._handlers[event_type].append(handler)

    def listeners(self) -> list[Any]:
        """Objekten vars metoder prenumererar, vart och ett en gång."""
        return list({id(o): o for hs in self._handlers.values() for h in hs
                     if (o := getattr(h, "__self__", None)) is not None}.values())

    def add_missing(self, want: EventBus) -> None:
        """Prenumerationerna på `want` som saknas här läggs sist, i sin ordning. Samma metod på samma objekt räknas som
        densamma också när klassen fått en egen version av den sedan sparfilen skrevs: då gäller dagens, på samma plats."""
        for event, handlers in want._handlers.items():
            mine = self._handlers[event]
            for h in handlers:
                if h in mine:
                    continue
                same = next((i for i, old in enumerate(mine) if getattr(old, "__self__", None) is h.__self__
                             and old.__name__ == h.__name__), None)
                if same is None:
                    mine.append(h)
                else:
                    mine[same] = h

    def unsubscribe(self, event_type: type[E], handler: Callable[[E], None]) -> None:
        if handler in self._handlers.get(event_type, []):
            self._handlers[event_type].remove(handler)

    def publish(self, event: Event) -> None:
        self.published += 1
        for cls in type(event).__mro__:
            for h in list(self._handlers.get(cls, ())):
                h(event)
