"""Stabens lägesbild på sjökortet (RA3, kunskap): områdena som staben sagt att flera båtar rapporterat ifrån.

Staben skriver dem (`lagesbilden.PictureMixin`, sanning), radion lägger dem på bussen (`events.SituationReported`), och kunskapen
minns dem (`Knowledge.situations`). På kortet är ett område en ring med ett märke, och det bleknar i steg med tiden (`stage`) tills det
är borta: ett gammalt besked är inget läge."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .chart import LAYER_RING, Mark, Ring
from .fmt import clock

FADE_S = (75 * 60, 150 * 60, 4 * 3600)      # yngre än så: tydligt, blekare, blekast; äldre: borta från kortet
MOST = 3                                    # så många områden åt gången, hos staben och på kortet: de nyaste
STYLES = ("situation", "situation_2", "situation_3")


@dataclass(frozen=True)
class SituationArea:
    """Ett område ur telegrammet. `t`: när den senaste rapporten sändes."""
    n: int
    x: float
    y: float
    radius: float
    what: tuple[str, ...]       # "jagare", "konvoj" …
    boats: int
    t: int


def stage(area: SituationArea, now: int) -> int | None:
    """Hur blekt området är nu (0 är tydligt), eller None: borta."""
    return next((i for i, s in enumerate(FADE_S) if now - area.t < s), None)


def newest(areas: Iterable[SituationArea]) -> list[SituationArea]:
    """De `MOST` nyaste, det äldsta först."""
    return sorted(areas, key=lambda a: a.t)[-MOST:]


def chart_items(areas: Iterable[SituationArea], now: int, start_clock: int) -> list:
    """Områdena på kortet. Bara steget ändras med tiden, så att kortets delar inte skickas om varje sekund."""
    out: list = []
    for a in areas:
        if (i := stage(a, now)) is not None:
            out.append(Ring(a.x, a.y, a.radius, STYLES[i]))
            out.append(Mark(a.x, a.y, "◎", STYLES[i], f"{', '.join(a.what)}, kl. {clock(start_clock + a.t)[:5].replace(':', '.')}",
                            faded=i > 0, layer=LAYER_RING + 0.5))
    return out
