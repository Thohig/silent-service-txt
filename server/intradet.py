"""Staben väljer havet (IN1, `docs/uppdrag/intradet.md`): menyns enda val "Gå in i världen".

Reglerna och deras konstanter står bara här. Menyn visar ordningen (`offer`, i `/k114/omraden` under `staben`), och lobbyn
väljer ur samma ordning när spelaren går in (`app.Server._staff_sends`): menyns förslag gäller om havet fortfarande tar emot
honom, annars det näst bästa, och då får han veta varför. I ordning:

1. Aldrig ett hav som är fullt, håller på att sluta, spelar klart en gammal värld eller är stängt för spelaren.
2. Den som aldrig haft en båt börjar i `FIRST`, annars i ett av `FIRST_ELSE`; aldrig under isen. En frånvarande kaptens plats
   tas (`omrade.Area._reclaim`) bara när inget av haven som kan komma i fråga har en ledig, också av en ny.
3. Helst där det redan finns kaptener, men högst `COMPANY_MAX`. Medbåtarna är inga kaptener.
4. Inte samma hav som sist, om två är lika bra.
5. Annars där staben har flest uppdrag att ge (`TASKS`).

Skälet säger bara det som menyn redan visar öppet: havet och hur många kaptener som är där. Aldrig vem eller var.
"""
from __future__ import annotations

import time
from collections.abc import Collection
from typing import Any

from sim.overfart import AREA_NAMES

STAFF = "staben"                # `area` i klientens `enter`: staben väljer
FIRST = "karibien"              # den som är ny börjar här …
FIRST_ELSE = ("norska", "clyde")    # … eller, om det inte går, här (aldrig i Barents hav, under isen)
COMPANY_MAX = 3                 # så många kaptener är gott sällskap; med fler är havet trångt
# så många slags uppdrag kan staben ge i havet (`sim/uppdrag.py`, uppläggen i `sim/scenario/varldsupplagg.py`), i fred, kris och krig
TASKS = {"karibien": (3, 5, 6), "norska": (4, 4, 5), "clyde": (2, 2, 2), "nord3": (1, 1, 1)}      # efter överenskommelsen (avtal) som i fred
PHASES = ("fred", "kris", "krig")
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


def _tasks(row: dict[str, Any], phase: str | None) -> int:
    return TASKS.get(row["nyckel"], (0, 0, 0))[PHASES.index(phase) if phase in PHASES else 0]


def _why(row: dict[str, Any], new: bool) -> str:
    sea, n = AREA_NAMES[row["nyckel"]], row["kaptener"]
    there = f"{NUMBERS[n] if n < len(NUMBERS) else n} {'kapten' if n < 2 else 'kaptener'} är där" + (" nu." if n == 0 else ".")
    if new and row["nyckel"] == FIRST:
        return f"I {sea} börjar nya kaptener. {there}"
    if n == 0:
        return f"Staben har uppdrag i {sea}. {there}"
    return f"Staben behöver er i {sea}. {there}"


def ranked(rows: list[dict[str, Any]], phase: str | None = None, new: bool = False, now: float | None = None) -> list[dict[str, Any]]:
    """Haven som tar emot, det bästa först: `{hav, grupp, skal}`. Två i samma `grupp` är lika bra (regel 4, `choose`)."""
    seas = [r for r in rows if r["nyckel"] in TASKS and closed(r, now) is None]
    if new:
        seas = [r for r in seas if r["nyckel"] in (FIRST, *FIRST_ELSE)]

    def group(r: dict[str, Any]) -> int:
        g = _group(r)
        return -1 if new and r["nyckel"] == FIRST and g != TAKES else g
    seas.sort(key=lambda r: (group(r), -_tasks(r, phase)))          # stabil: annars menyns ordning
    return [{"hav": r["nyckel"], "grupp": group(r), "skal": _why(r, new)} for r in seas]


def pick(order: list[dict[str, Any]], shown: Any, last: str | None = None, shut: Collection[str] = ()) -> dict[str, Any] | None:
    """Menyns förslag `shown` om havet fortfarande tar emot honom, annars stabens val nu. Har det blivit fullt av frånvarande sedan
    menyn läste läget gäller det bara om inget annat hav har en ledig plats."""
    best = choose(order, last, shut)
    mine = next((o for o in order if o["hav"] == shown and o["hav"] not in shut), None)
    return best if mine is None or best is not None and mine["grupp"] == TAKES != best["grupp"] else mine


def choose(order: list[dict[str, Any]], last: str | None = None, shut: Collection[str] = ()) -> dict[str, Any] | None:
    """Havet åt spelaren: `last` var han sist, `shut` är stängda för honom. Klienten gör detsamma (`meny.ts`, `stabensVal`)."""
    seas = [o for o in order if o["hav"] not in shut]
    if not seas:
        return None
    return next((o for o in seas if o["grupp"] == seas[0]["grupp"] and o["hav"] != last), seas[0])


def offer(status: dict[str, Any]) -> dict[str, Any]:
    """Det menyn behöver (`Areas.status`): ordningen åt den som är ny och åt de andra. Tomma när världen är full."""
    if status["kaptener"] >= status["max"]:
        return {"ny": [], "van": []}
    world = status.get("varlden") or {}
    phase = world.get("skede") or world.get("lage")             # `lage` är för sidor från före överenskommelsen (E3)
    return {"ny": ranked(status["omraden"], phase, True), "van": ranked(status["omraden"], phase)}


def taken_last(order: list[dict[str, Any]], crowded: Collection[str]) -> list[dict[str, Any]]:
    """Ordningen när haven i `crowded` visat sig bara ha frånvarandes platser, fast läget sade att de hade en ledig: de går sist."""
    rows = [{**o, "grupp": TAKES} if o["hav"] in crowded else o for o in order]
    return sorted(rows, key=lambda o: o["grupp"] == TAKES)


def changed(proposed: str, why: str, sea: str) -> str:
    """Beskedet när havet i menyn inte längre gick: varför han är någon annanstans."""
    return f"{AREA_NAMES[proposed]} {why}: staben skickar er till {AREA_NAMES[sea]} i stället."
