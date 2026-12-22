"""Det som är lika för utkiken på bryggan och i periskopet: vilken typ han kan säga (`ship_type`), om bara
master syns i ljuset (`masts_show`), och händelserna.

Händelserna: plask, vattenpelare och
träffar bland transienterna (sanning, alltså bara för sensorstationerna).

En transient finns i `World.transients` det tick den skapades (hörbar nästa), så den
som tittar varje sekund ser den medan den sker; sedan håller stationen den i bilden
`EVENT_S` sekunder. Synligheten är geometri, ingen slump: dagsljus för plask, blixten på
natten för explosioner, och höjden över horisonten och vågtopparna (`event_visible`).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..events import ClassificationChanged, ContactDetected
from ..geo import bearing_to, distance
from ..periscope import FLASH_NM, MAST_KINDS, UNKNOWN_SHIP, event_visible, wave_height_m
from ..reports import Quality
from .officer import PHOTO_TARGET_KIND, SIGHTED


def masts_show(kind: str, light, bearing: float) -> bool:
    """Bara master (snorkel, periskop) för inga lanternor: de syns bara som siluett."""
    return kind not in MAST_KINDS or light.silhouette(bearing)


def ship_type(knowledge, v, designation: str, silhouette: bool) -> tuple[str, str]:
    """Fartygets slag och ord i bilden och rapporten. Siluetten visar typen, och ankarljusen att det ligger till
    ankars; med bara lanternorna vet utkiken det plottet redan vet (`ContactTrack.known_type`), annars ingenting."""
    if silhouette or v.kind == PHOTO_TARGET_KIND:
        return v.kind, SIGHTED.get(v.kind, ("ytfartyg", "fartyg"))[1]
    tr = knowledge.track(designation)
    return (tr.known_type() if tr is not None else None) or UNKNOWN_SHIP


def plot_type(station, designation: str, bearing: float, label: str, typed: bool, daylight: bool) -> None:
    """Klassningen till plottet, samma för periskopet och bryggan: god i dagsljus, osäker annars (siluetten mot månen,
    eller bara lanternorna). Syns typen (`typed`) ersätter den en sämre klassning och ett ord utan typ, som radarns
    (`ContactTrack.classified_with`), så att plottet säger det rapporten säger; lanternorna ersätter ingen."""
    tr = station.game.knowledge.track(designation)
    q = Quality.GOD if daylight else Quality.OSAKER
    if tr is None:
        station.game.bus.publish(ContactDetected(station.now, designation, bearing, label, q))
    elif typed and (new := tr.classified_with(label, q)) != (tr.classification, tr.class_quality):
        station.game.bus.publish(ClassificationChanged(station.now, designation, *new))


@dataclass(frozen=True)
class SeenEvent:
    kind: str           # splash, column, hit
    x: float
    y: float
    bearing: float      # sann bäring
    range_nm: float     # sant avstånd
    practice: bool
    nuclear: bool


def visible_events(world, boat, eye_m: float, looked=None) -> list[SeenEvent]:
    """Händelserna detta tick som syns från ögat (höjd över vattnet eye_m). looked(bäring)
    begränsar till ett synfält (periskopets okular). boat: båten vi ser från."""
    now = world.time
    light = world.env.light(now)
    day, vis = light.daylight, light.visibility_nm
    wave = wave_height_m(world.env.sea_state)
    torpedoes = {v.id: v for v in world.contacts if v.kind == "torpedo"}
    own = boat.state
    out = []
    for tr in world.transients:
        if tr.kind not in ("splash", "explosion"):
            continue
        r = distance(own.x, own.y, tr.x, tr.y)
        if tr.kind == "splash":
            if not day or r > vis:
                continue
            kind, nuclear = "splash", False
        else:
            if r > (vis if day else max(vis, FLASH_NM)):
                continue
            t = torpedoes.get(tr.source_id)
            kind = "hit" if t is not None else "column"
            nuclear = kind == "hit" and t.spec.nuclear
        if not event_visible(kind, r, eye_m, wave if kind == "splash" or day else 0.0):
            continue
        b = bearing_to(own.x, own.y, tr.x, tr.y)
        if looked is not None and not looked(b):
            continue
        out.append(SeenEvent(kind, tr.x, tr.y, b, r, tr.practice, nuclear))
    return out
