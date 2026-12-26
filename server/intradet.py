"""Staben väljer havet (IN1, `docs/historik/uppdrag/intradet.md`; UT9, `docs/historik/uppdrag/utl13.md`): den enda vägen in med en ny båt.

Reglerna och deras konstanter står bara här. Menyn visar ordningen (`offer`, i `/k114/omraden` under `staben`), och lobbyn
väljer ur samma ordning när spelaren går in (`app.Server._staff_sends`). Det klienten ber om (`area`, `forslag`) väljer aldrig
havet: blir det ett annat än menyn visade får han veta varför (`changed`). I ordning:

1. Aldrig ett hav som är fullt, håller på att sluta, spelar klart en gammal värld eller är stängt för spelaren.
2. Den som aldrig haft en båt börjar i `FIRST`, annars i ett av `FIRST_ELSE`; aldrig under isen. En frånvarande kaptens plats
   tas (`omrade.Area._reclaim`) bara när inget av haven som kan komma i fråga har en ledig, också av en ny.
3. Helst där det redan finns kaptener, men högst `COMPANY_MAX`. Medbåtarna är inga kaptener.
4. Inte samma hav som sist, om två är lika bra.
5. Annars där staben har flest uppdrag att ge (`TASKS`), i tur och ordning (`Turns`): ett hav med dubbelt så många uppdrag får
   dubbelt så många båtar, så att alla haven kommer i fråga.

Skälet säger bara det som menyn redan visar öppet: havet och hur många kaptener som är där. Aldrig vem eller var.
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Collection
from pathlib import Path
from typing import Any

from sim.overfart import AREA_NAMES

from . import felplats

STAFF = "staben"                # `area` i klientens `enter`: staben väljer
FIRST = "karibien"              # den som är ny börjar här …
FIRST_ELSE = ("norska", "clyde")    # … eller, om det inte går, här (aldrig i Barents hav, under isen)
COMPANY_MAX = 3                 # så många kaptener är gott sällskap; med fler är havet trångt
# så många slags uppdrag kan staben ge i havet (`sim/uppdrag.py`, uppläggen i `sim/scenario/varldsupplagg.py`), i fred, kris och krig
TASKS = {"karibien": (3, 5, 6), "norska": (4, 4, 5), "clyde": (2, 2, 2), "nord3": (1, 1, 1)}      # efter överenskommelsen (avtal) som i fred
PHASES = ("fred", "kris", "krig")
FILE = "turordning.json"        # `Turns`: ett tal per hav, inget om spelarna
NUMBERS = ("Ingen", "En", "Två", "Tre", "Fyra", "Fem", "Sex", "Sju", "Åtta")


def closed(row: dict[str, Any], now: float | None = None) -> str | None:
    """Varför havet inte tar emot en ny båt nu (regel 1), eller None."""
    now = time.time() if now is None else now
    if row.get("gammal_varld"):
        return "spelar klart den förra världen"
    if row.get("borjar_om") == "havet" and row["kaptener"]:
        return "håller på att sluta"
    if row["kaptener"] >= row["platser"] or not row.get("borjar_om") and (row.get("plats_kl") or 0) > now:
        return "är fullt"
    return None


TAKES = 3                       # gruppen där den som går in tar en frånvarande kaptens plats


def _group(row: dict[str, Any]) -> int:
    """Hur bra havet är (regel 3), lägst först. Sist det där den som går in tar en frånvarande kaptens plats."""
    n = row["kaptener"]
    if row.get("ledig") is False and not row.get("borjar_om"):
        return TAKES
    return 0 if 1 <= n <= COMPANY_MAX else 1 if n == 0 else 2


def _tasks(sea: str, phase: str | None) -> int:
    return TASKS.get(sea, (0, 0, 0))[PHASES.index(phase) if phase in PHASES else 0]


def _why(row: dict[str, Any], new: bool) -> str:
    sea, n = AREA_NAMES[row["nyckel"]], row["kaptener"]
    there = f"{NUMBERS[n] if n < len(NUMBERS) else n} {'kapten' if n < 2 else 'kaptener'} är där" + (" nu." if n == 0 else ".")
    if new and row["nyckel"] == FIRST:
        return f"I {sea} börjar nya kaptener. {there}"
    if n == 0:
        return f"Staben har uppdrag i {sea}. {there}"
    return f"Staben behöver er i {sea}. {there}"


class Turns:
    """Turordningen mellan lika bra hav (regel 5): varje ny båt ger alla haven så många poäng som de har uppdrag, och havet hon
    skickas till betalar summan. Havet med flest poäng står på tur. Poängen är högst summan åt vardera hållet, så ett hav som
    varit fullt länge får inte alla båtar sedan. Lobbyn är filens enda skrivare; en omstart ändrar inte turen."""

    def __init__(self, root: Path | None = None) -> None:
        self.path = Path(root) / FILE if root is not None else None
        self.points: dict[str, int] = {}
        try:
            raw = json.loads(self.path.read_text()) if self.path is not None else {}
            self.points = {k: v for k, v in raw.items() if k in TASKS and type(v) is int} if isinstance(raw, dict) else {}
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"{self.path}: {felplats.tell(e)}: turordningen börjar om", file=sys.stderr)

    def of(self, sea: str, phase: str | None = None) -> int:
        return self.points.get(sea, 0) + _tasks(sea, phase)

    def sent(self, sea: str, phase: str | None = None) -> None:
        """Staben skickade en ny båt till havet."""
        total = sum(_tasks(k, phase) for k in TASKS)
        self.points = {k: max(-total, min(total, self.of(k, phase) - (total if k == sea else 0))) for k in TASKS}
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self.points))
            os.replace(tmp, self.path)
        except OSError as e:                        # turen gäller ändå medan lobbyn går
            print(f"{self.path}: {felplats.tell(e)}", file=sys.stderr)


def ranked(rows: list[dict[str, Any]], phase: str | None = None, new: bool = False, now: float | None = None,
           turns: Turns | None = None) -> list[dict[str, Any]]:
    """Haven som tar emot, det bästa först: `{hav, grupp, skal}`. Två i samma `grupp` är lika bra (regel 4, `choose`)."""
    turns = turns or Turns()
    seas = [r for r in rows if r["nyckel"] in TASKS and closed(r, now) is None]
    if new:
        seas = [r for r in seas if r["nyckel"] in (FIRST, *FIRST_ELSE)]

    def group(r: dict[str, Any]) -> int:
        g = _group(r)
        return -1 if new and r["nyckel"] == FIRST and g != TAKES else g
    seas.sort(key=lambda r: (group(r), -turns.of(r["nyckel"], phase), -_tasks(r["nyckel"], phase)))      # stabil: annars menyns ordning
    return [{"hav": r["nyckel"], "grupp": group(r), "skal": _why(r, new)} for r in seas]


def choose(order: list[dict[str, Any]], last: str | None = None, shut: Collection[str] = ()) -> dict[str, Any] | None:
    """Havet åt spelaren: `last` var han sist, `shut` är stängda för honom. Klienten gör detsamma (`meny.ts`, `stabensVal`)."""
    seas = [o for o in order if o["hav"] not in shut]
    if not seas:
        return None
    return next((o for o in seas if o["grupp"] == seas[0]["grupp"] and o["hav"] != last), seas[0])


def phase_of(status: dict[str, Any]) -> str | None:
    world = status.get("varlden") or {}
    return world.get("skede") or world.get("lage")             # `lage` är för sidor från före överenskommelsen (E3)


def offer(status: dict[str, Any], turns: Turns | None = None) -> dict[str, Any]:
    """Det menyn behöver (`Areas.status`): ordningen åt den som är ny och åt de andra. Tomma när världen är full."""
    if status["kaptener"] >= status["max"]:
        return {"ny": [], "van": []}
    phase = phase_of(status)
    return {"ny": ranked(status["omraden"], phase, True, turns=turns), "van": ranked(status["omraden"], phase, turns=turns)}


def taken_last(order: list[dict[str, Any]], crowded: Collection[str]) -> list[dict[str, Any]]:
    """Ordningen när haven i `crowded` visat sig bara ha frånvarandes platser, fast läget sade att de hade en ledig: de går sist."""
    rows = [{**o, "grupp": TAKES} if o["hav"] in crowded else o for o in order]
    return sorted(rows, key=lambda o: o["grupp"] == TAKES)


def changed(proposed: str, why: str | None, sea: str) -> str:
    """Beskedet när han kom till ett annat hav än menyn visade eller klienten bad om. why: varför det inte gick, None: det gick,
    men staben behövde honom mer här."""
    if why is None:
        return f"Staben väljer havet, och behöver er mer i {AREA_NAMES[sea]} än i {AREA_NAMES[proposed]} just nu."
    return f"{AREA_NAMES[proposed]} {why}: staben skickar er till {AREA_NAMES[sea]} i stället."


def has_boat(sea: str) -> str:
    """Beskedet när klienten bad om ett annat hav än det där hans båt är."""
    return f"Er båt är i {AREA_NAMES[sea]}, och en kapten har en båt åt gången."


def invited(boat: str, sea: str) -> str:
    """Skälet i ordern när en kamrat bjudit in honom (BK1, `inbjudan.py`)."""
    return f"Kaptenen på {boat} har bjudit in er till {AREA_NAMES[sea]}. Ni ska segla ihop."


def uninvited(boat: str) -> str:
    """Beskedet när inbjudan inte gäller längre och kamraten går in ändå (BK1): aldrig varför."""
    return f"{boat} seglar inte ihop med er. Staben valde havet åt er i stället."
