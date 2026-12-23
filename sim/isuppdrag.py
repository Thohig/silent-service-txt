"""Barents uppdrag (9.5): genom packisen, upp genom en råk vid platsen i ordern, och en kort rapport därifrån. Sanning.

`uppdrag.TaskingMixin` ärver delen här. Bara i ett hav under packisen (`WorldTheatre.under_ice`), i fred, kris och krig, också som
den första ordern. **Platsen** väljs där isflyget kan ha sett råkar: en råk så stor att skrovet ryms
i den hur båten än ligger, där den är när båten hinner dit (isen driver). Den ligger så långt bort att en rapport därifrån båten är inte räcker, och långt från de andra
båtarna och deras uppdrag. Platsen ligger still och det är den som är målet: vilken råk intill den som helst duger, men inte en
råk någon annanstans.

**Klart** när båten sedan ordern sänt en rapport där den varit uppe i ytläge genom isen (`SentReport.ice`) med ett läge vid platsen
(`dispatch.at_ice_place`, samma villkor som radion räknar ombord). För sent avgör `_moves_on` (`t_done`): missat.
Ombord: `stations/navigation/ice_task.py`."""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING, Any

from .dispatch import ICE_REPORT_NM, at_ice_place
from .entry import neighbours
from .geo import distance
from .radiogram import RadioMessage

if TYPE_CHECKING:
    from .campaign import Assignment
    from .ice import IceField
    from .ownship import OwnShip
    from .theatre import Task
    from .world import World

ICE = "råken"
ICE_NM = (4.0, 6.0)             # platsen så långt från stabens bild av båten
ICE_TOLD_NM = (3.0, 7.0)        # … och så långt från båten när telegrammet når den: annars en ny plats
ICE_MAX_S = 4 * 3600            # så länge gäller ordern från att den skrivs
ICE_LEFT_S = int(2.5 * 3600)    # når ordern båten med mindre tid än så kvar hinner den knappast: staben drar tillbaka den
ICE_GRACE_S = 120               # efter klockslaget i ordern: en rapport som började sändas i tid hinner fram
ICE_SIGMA_NM = 0.1              # platsen i ordern är exakt: det är besticket som är osäkert
ICE_AHEAD_S = 45 * 60           # råkarna räknas dit isen drivit så här långt fram
ICE_SEEN_NM = 0.6               # … så långt från den slumpade punkten söks den stora råken, och där är platsen
ICE_WIDE_NM = 0.08              # öppen så långt åt alla håll: skrovet ryms hur vi än ligger
ICE_THIN_M = 0.8
ICE_TRIES = 300                 # vid områdets kant ligger få platser till; de flesta prövningarna är billiga
RIM = tuple((ICE_WIDE_NM * f * math.sin(math.radians(c)), ICE_WIDE_NM * f * math.cos(math.radians(c)))
            for f in (0.0, 0.5, 1.0) for c in range(0, 360, 45))


def wide_lead(ice: IceField, x: float, y: float, ahead_s: float = 0.0) -> tuple[float, float] | None:
    """Den närmaste stora råken kring punkten, där den är om `ahead_s` sekunder (isen driver)."""
    vx, vy = ice.drift_velocity()
    n = int(ICE_SEEN_NM / 0.05)
    cells = sorted((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= n * n)
    for _, i, j in cells:
        px, py = x + i * 0.05, y + j * 0.05
        if all(ice.thickness_at(px - vx * ahead_s + dx, py - vy * ahead_s + dy) <= ICE_THIN_M for dx, dy in RIM):
            return px, py
    return None


class IceTaskMixin:
    """Del av `uppdrag.TaskingMixin`."""

    def _ice_task(self, world: World, boat: OwnShip, a: Assignment) -> Task | None:
        if not self.under_ice or world.env.ice is None:
            return None
        x, y, _ = self._staff_picture(world, boat, a)
        spot = self._ice_spot(world, boat, x, y)
        return None if spot is None else self._own(world, boat, ICE, [], world.time + ICE_MAX_S + ICE_GRACE_S, spot)

    def _ice_told(self, world: World, boat: OwnShip, t: Task) -> None:
        """Telegrammet når båten nu. Stabens bild kan vara timmar gammal, och platsen kan då ligga under båten eller för långt bort
        för tiden: välj en ny på rätt avstånd. Bara den här båten får platsen, och ingen annan får veta något av det."""
        x, y = boat.state.x, boat.state.y
        if ICE_TOLD_NM[0] <= distance(x, y, *t.at) <= ICE_TOLD_NM[1]:
            return
        t.at = self._ice_spot(world, boat, x, y) or t.at

    def _ice_spot(self, world: World, boat: OwnShip, x: float, y: float) -> tuple[float, float] | None:
        """En plats 4–6 nm från (x, y) med en stor råk, långt från de andra båtarna och deras uppdrag."""
        ice = world.env.ice
        rng = random.Random(f"råken:{boat.id}:{world.time}")
        others = [*(b.state for b in neighbours(world, boat)), *(p.state for p in self.busy_places(world, boat))]
        for _ in range(ICE_TRIES):
            r, b = rng.uniform(*ICE_NM), math.radians(rng.uniform(0.0, 360.0))
            px, py = x + r * math.sin(b), y + r * math.cos(b)
            if not self._inside(px, py, -ICE_REPORT_NM) or any(distance(px, py, s.x, s.y) < self.adef.apart_nm for s in others):
                continue
            spot = wide_lead(ice, px, py, ICE_AHEAD_S)
            if spot is not None and self._inside(*spot, -ICE_REPORT_NM) and distance(x, y, *spot) >= ICE_NM[0] \
                    and all(distance(*spot, s.x, s.y) >= self.adef.apart_nm for s in others):
                return spot
        return None

    def _judge_ice(self, world: World, a: Assignment, sent: list[dict]) -> None:
        """Samma villkor som radion räknar med ombord (`RadioStation._ice_sent`)."""
        last = a.task.t_done - ICE_GRACE_S
        if any(r.get("ice") and r["ice_t"] <= last and at_ice_place(r["pos"], a.task.at) for r in sent):
            self._resolve_for(world, a, "rapporterad")

    def _ice_message(self, world: World, t: Task, head: str, at: Any) -> RadioMessage:
        x, y = t.at
        last = t.t_done - ICE_GRACE_S
        near = f"{ICE_REPORT_NM:.1f}".replace(".", ",")
        fire = "FIENDENS UBÅTAR FÅR ANGRIPAS." if self.at_war else "ANFALL FÅR INTE SKE."
        return RadioMessage(
            head + f"STABEN VILL VETA OM VÅRA UBÅTAR KAN GÅ UPP GENOM ISEN I OMRÅDET. ISFLYGET HAR SETT RÅKAR {at(x, y)}. GÅ DIT UNDER ISEN, "
            f"GÅ UPP I YTLÄGE GENOM EN RÅK HÖGST {near} SJÖMIL FRÅN PLATSEN OCH SÄND DÄRIFRÅN EN KORT RAPPORT OM LÄGET OCH ISEN "
            f"SENAST KL {self._clock(last)}. {fire}",
            {"tasks": ("rapport", ICE), "report_requested": True}, (t.name, x, y, ICE_SIGMA_NM, last))
