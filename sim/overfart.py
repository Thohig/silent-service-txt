"""Överfarten mellan världens områden (7.7): vägen Barents – Norska havet – Firth of Clyde – Karibien. Vägen ut ur
Kolafjorden (`HARBOR_LEGS`) hör till verkstadens hamn (H2) och till båtar som var på väg därifrån när den stängdes.

Bara tabeller och räkning, ingen värld: staben (`campaign.WorldTheatre`), navigatören och starpom
(`stations/passage.py`), inträdet (`scenario/varld.py`) och servern (`server/overfarter.py`) läser härifrån.

Resan simuleras inte. Vad som händer i passet räknas en gång, när båten lämnar området (`resolve`), ur kaptenens val
(djupt och långsamt, eller fort) och ett frö. Utfallet och båtens tillstånd går med i **packningen** (en dict av rena
JSON-värden) från det ena havet till det andra.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .entry import NORTHEAST, Entry

DAY_H = 24.0
DEEP, FAST = "djupt", "fort"
DETECT_P = {DEEP: 0.15, FAST: 0.60}     # risken att passets hydrofoner och flyg hör oss
DEEP_F = 1.5                            # djupt och långsamt: så mycket längre tid tar resan
EDGE_NM = 1.0                           # så nära kanten (besticket) räknas som framme vid den
AREA, WORLD = "området", "världen"      # vad som är fullt när båten väntar vid kanten (`trip_lines`)
TASK = "överfart"                       # uppgiften i ordern (`Knowledge.order_tasks`)


@dataclass(frozen=True)
class Pass:
    """Ett bevakat pass på vägen: namnet som starpom säger det ("genom Björnöpassagen"), och på ryska (instrumentalis)."""
    name: str
    ru: str


BJORNO = Pass("Björnöpassagen", "Медвежинский проход")
GIUK = Pass("passet mellan Grönland, Island och Storbritannien", "Фареро-Исландский рубеж")


@dataclass(frozen=True)
class Leg:
    """En överfart från ett område till grannen: tiden (dygn, fort eller utan pass), passet, kanten vi går ut vid
    (`sides`, punkten och orden i telegrammet) och platserna vi kommer in på på andra sidan (tomt: områdets
    egna, `AreaDef.entries`; Karibien har inga)."""
    days: float
    gate: Pass | None
    sides: str
    point: tuple[float, float]
    edge: str
    entries: tuple[Entry, ...] = ()


# Inträdet där det inte är områdets eget (7.9): åtta platser i två rader längs Norska havets södra kant (nästan 12 nm
# emellan), och Karibiens nordost som Norska havets, 17 nm emellan
SOUTH = tuple(Entry(x, y, 20.0) for x, y in ((8.0, 4.0), (20.0, 4.0), (32.0, 4.0), (44.0, 4.0),
                                             (14.0, 14.0), (26.0, 14.0), (38.0, 14.0), (50.0, 14.0)))

# områdenas nycklar (`area.AREAS`)
LEGS: dict[tuple[str, str], Leg] = {
    ("nord3", "norska"): Leg(1, BJORNO, "S", (10.0, 0.0), "södra kanten"),
    ("norska", "nord3"): Leg(1, BJORNO, "NE", (56.0, 60.0), "nordöstra kanten"),
    ("norska", "clyde"): Leg(2, GIUK, "S", (18.0, 0.0), "södra kanten"),
    ("clyde", "norska"): Leg(2, GIUK, "S", (17.0, 0.0), "södra kanten", SOUTH),
    ("clyde", "karibien"): Leg(9, None, "S", (17.0, 0.0), "södra kanten", NORTHEAST),
    ("karibien", "clyde"): Leg(9, None, "NE", (56.0, 60.0), "nordöstra kanten"),
}

# verkstadens hamn (`server.omrade.HARBOR_ENV`): ut ur fjorden, ingen väg tillbaka. Spelarnas väg är `LEGS`
HARBOR_LEGS: dict[tuple[str, str], Leg] = {
    ("kola", "norska"): Leg(1, BJORNO, "N", (8.0, 16.0), "norra kanten"),
}

# stabens egen väg när patrulltiden i ett område är ute; Karibien är målet, därifrån kallas båten hem som förut
ONWARD = {"nord3": "norska", "norska": "clyde", "clyde": "karibien"}

# namnen: som mål ("till …"), i telegram (versaler görs där), och på ryska (ackusativ: "в …")
AREA_NAMES = {"kola": "Kolafjorden", "nord3": "Barents hav", "norska": "Norska havet", "clyde": "Firth of Clyde",
              "karibien": "Karibien"}
AREA_RU = {"kola": "Кольский залив", "nord3": "Баренцево море", "norska": "Норвежское море",
           "clyde": "залив Ферт-оф-Клайд", "karibien": "Карибское море"}
# det kaptenen kan skriva i `begär …`
AREA_WORDS = {
    "norska": "norska", "norska havet": "norska", "norge": "norska",
    "clyde": "clyde", "firth of clyde": "clyde", "skottland": "clyde",
    "karibien": "karibien", "karibiska havet": "karibien", "kuba": "karibien",
    "barents": "nord3", "barents hav": "nord3", "barentshav": "nord3", "packisen": "nord3", "nord-3": "nord3",
}


def leg(frm: str, to: str) -> Leg | None:
    """Överfarten från `frm` till `to`: spelarnas väg, eller ut ur verkstadens hamn."""
    return LEGS.get((frm, to)) or HARBOR_LEGS.get((frm, to))


def next_step(a: str, b: str) -> str | None:
    """Grannen på vägen från a till b (None: samma område, eller ingen väg)."""
    if a == b:
        return None
    seen, todo = {a}, [(a, None)]
    while todo:
        k, first = todo.pop(0)
        for (u, v) in (*LEGS, *HARBOR_LEGS):
            if u == k and v not in seen:
                if v == b:
                    return first or v
                seen.add(v)
                todo.append((v, first or v))
    return None


def at_edge(leg: Leg, x: float, y: float, size: float) -> bool:
    """Är (x, y) framme vid (eller utanför) kanten mot målet?"""
    return any({"N": size - y, "S": y, "E": size - x, "W": x}[s] <= EDGE_NM for s in leg.sides)


def hours(leg: Leg, mode: str | None) -> float:
    """Resans längd i timmar: passet djupt och långsamt tar längre tid."""
    return leg.days * DAY_H * (DEEP_F if leg.gate is not None and mode == DEEP else 1.0)


def resolve(frm: str, to: str, mode: str | None, hunted: bool, rng: random.Random) -> dict:
    """Resan som packningen bär den: tiden, valet, och om fienden vet att vi kommer. `hunted`: någon hade oss när vi
    gick ut (sanning); då följde de med. Slumpen dras alltid, så att den inte beror på valet."""
    way, roll = leg(frm, to), rng.random()
    heard = way.gate is not None and roll < DETECT_P[mode or DEEP]
    return {"from": frm, "to": to, "mode": mode if way.gate is not None else None, "hours": hours(way, mode),
            "detected": bool(heard or hunted), "seed": rng.randrange(1 << 31)}


def trip_lines(bag: dict, waiting: str | None = None) -> list[str]:
    """Raderna om resan i hytten medan båten är på väg (servern skickar dem till klienten). Inget om vad som hänt i
    passet: det säger starpom framme. waiting: varför båten väntar vid kanten, `AREA` (alla platser i området är tagna) eller
    `WORLD` (så många kaptener ombord i hela världen som servern bär)."""
    way, to = leg(bag["from"], bag["to"]), AREA_NAMES[bag["to"]]
    out = [f"{bag['name']} går från {AREA_NAMES[bag['from']]} till {to}, {days_text(bag['hours'])}."]
    if way.gate is not None and bag.get("mode"):
        out.append(f"{'Djupt och långsamt' if bag['mode'] == DEEP else 'Fort'} genom {way.gate.name}.")
    if bag.get("moved"):
        out.insert(0, f"Staben har omplacerat {bag['name']} från {AREA_NAMES[bag['from']]}.")
    if waiting == AREA:
        out.append(f"Alla platser i {to} är tagna: båten väntar vid kanten, och vi går in så snart en blir ledig. "
                   "Vill ni inte vänta kan ni lämna båten och välja ett annat hav i menyn.")
    elif waiting == WORLD:
        out.append("Världen är full just nu: båten väntar vid kanten, och vi går in så snart en kapten går i land.")
    else:
        out.append("Starpom har befälet och väcker er när vi är framme.")
    return out


def days_text(h: float) -> str:
    """Timmarna som besättningen säger dem: "ett dygn", "ett och ett halvt dygn", "9 dygn"."""
    half = round(h / 12.0)
    n, rest = divmod(half, 2)
    word = {0: "noll", 1: "ett", 2: "två", 3: "tre", 4: "fyra"}.get(n, str(n))
    if n == 0:
        return "ett halvt dygn" if rest else "några timmar"
    return f"{word} och ett halvt dygn" if rest else f"{word} dygn"
