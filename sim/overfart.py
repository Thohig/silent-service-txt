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
MEND_H = 24.0                           # besättningen lagar ett helt förstört system på så lång tid under en överfart
EDGE_NM = 1.0                           # så nära kanten (besticket) räknas som framme vid den
AREA, WORLD = "området", "världen"      # vad som är fullt när båten väntar vid kanten (`trip_lines`)
TASK = "överfart"                       # uppgiften i ordern (`Knowledge.order_tasks`)


@dataclass(frozen=True)
class Pass:
    """Ett bevakat pass på vägen: namnet som starpom säger det ("genom Björnöpassagen"), på ryska (instrumentalis), och
    området där det spelas (`area.AREAS`, V4; None: resan genom det räknas bara ut, `resolve`)."""
    name: str
    ru: str
    area: str | None = None


BJORNO = Pass("Björnöpassagen", "Медвежинский проход", "bjorno")
GIUK = Pass("passet mellan Grönland, Island och Storbritannien", "Фареро-Исландский рубеж", "giuk")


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

# ett spelat pass delar resan i två halvor (V4): in i passet vid kanten man kom från, och ut vid den andra. Passen är
# mellansteg och aldrig mål: `next_step`, `ONWARD` och `begär` känner dem inte. Halvorna är lika långa. Inträdena ligger
# i rännan, söder om banken: plats för fyra båtar, drygt 4 nm emellan
_EAST = tuple(Entry(x, y, 270.0, 0.3) for x, y in ((22.6, 2.0), (22.6, 6.3), (22.6, 10.6), (22.6, 14.9)))
_WEST = tuple(Entry(x, y, 90.0, 0.3) for x, y in ((1.4, 2.0), (1.4, 6.3), (1.4, 10.6), (1.4, 14.9)))
# … och i passet söderut (`giuk`) längs den norra och den södra kanten, mitt för rännan genom ryggen
_NORTH = tuple(Entry(x, y, 180.0, 0.3) for x, y in ((5.6, 22.6), (9.9, 22.6), (14.2, 22.6), (18.5, 22.6)))
_SOUTH = tuple(Entry(x, y, 0.0, 0.3) for x, y in ((5.6, 1.4), (9.9, 1.4), (14.2, 1.4), (18.5, 1.4)))
PASS_LEGS: dict[tuple[str, str], Leg] = {
    ("nord3", "bjorno"): Leg(0.5, None, "S", (10.0, 0.0), "södra kanten", _EAST),
    ("bjorno", "norska"): Leg(0.5, None, "W", (0.0, 9.0), "västra kanten"),
    ("norska", "bjorno"): Leg(0.5, None, "NE", (56.0, 60.0), "nordöstra kanten", _WEST),
    ("bjorno", "nord3"): Leg(0.5, None, "E", (24.0, 9.0), "östra kanten"),
    ("norska", "giuk"): Leg(1, None, "S", (18.0, 0.0), "södra kanten", _NORTH),
    ("giuk", "clyde"): Leg(1, None, "S", (12.0, 0.0), "södra kanten"),
    ("clyde", "giuk"): Leg(1, None, "S", (17.0, 0.0), "södra kanten", _SOUTH),
    ("giuk", "norska"): Leg(1, None, "N", (12.0, 24.0), "norra kanten", SOUTH),
}
LINE_MARK = "hydrofonlinjen"            # på kortet, som ordern in i passet säger den (osäker)
PASS_AREAS = ("bjorno", "giuk")                # områdena som är pass (`area.AREAS`, `passteatern.PassTheatre`)

# verkstadens hamn (`server.omrade.HARBOR_ENV`): ut ur fjorden, ingen väg tillbaka. Spelarnas väg är `LEGS`
HARBOR_LEGS: dict[tuple[str, str], Leg] = {
    ("kola", "norska"): Leg(1, BJORNO, "N", (8.0, 16.0), "norra kanten"),
}

# stabens egen väg när patrulltiden i ett område är ute; Karibien är målet, därifrån kallas båten hem som förut
ONWARD = {"nord3": "norska", "norska": "clyde", "clyde": "karibien"}

# namnen: som mål ("till …"), i telegram (versaler görs där), och på ryska (ackusativ: "в …")
AREA_NAMES = {"kola": "Kolafjorden", "nord3": "Barents hav", "norska": "Norska havet", "clyde": "Firth of Clyde",
              "karibien": "Karibien", "bjorno": "Björnöpassagen", "giuk": "Färö-Islandspassagen"}
AREA_RU = {"kola": "Кольский залив", "nord3": "Баренцево море", "norska": "Норвежское море",
           "clyde": "залив Ферт-оф-Клайд", "karibien": "Карибское море", "bjorno": "Медвежинский проход", "giuk": "Фареро-Исландский проход"}
# det kaptenen kan skriva i `begär …`
AREA_WORDS = {
    "norska": "norska", "norska havet": "norska", "norge": "norska",
    "clyde": "clyde", "firth of clyde": "clyde", "skottland": "clyde",
    "karibien": "karibien", "karibiska havet": "karibien", "kuba": "karibien",
    "barents": "nord3", "barents hav": "nord3", "barentshav": "nord3", "packisen": "nord3", "nord-3": "nord3",
}


def leg(frm: str, to: str) -> Leg | None:
    """Överfarten från `frm` till `to`: spelarnas väg, halva vägen till eller från ett pass (V4), eller ut ur verkstadens
    hamn."""
    return LEGS.get((frm, to)) or PASS_LEGS.get((frm, to)) or HARBOR_LEGS.get((frm, to))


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


def pass_between(frm: str, to: str) -> str | None:
    """Passet som går att spela på vägen från `frm` till `to` (V4), dess område; None: inget, eller det räknas ut."""
    way = leg(frm, to)
    area = way.gate.area if way is not None and way.gate is not None else None
    return area if (frm, area) in PASS_LEGS and (area, to) in PASS_LEGS else None


def into(here: str, to: str, hunted: bool, rng: random.Random) -> dict:
    """Resan till passet på vägen till `to`, som kaptenen ska spela sig igenom (V4). `final`: dit båten är på väg."""
    area = pass_between(here, to)
    return {"from": here, "to": area, "final": to, "mode": None, "hours": hours(leg(here, area), None),
            "detected": hunted, "seed": rng.randrange(1 << 31)}


def past(bag: dict) -> dict:
    """Packningen åt en båt på väg till ett pass som den inte kan spela sig igenom (fullt, eller minnet räcker inte): dagens
    uträknade pass, djupt och långsamt, hela vägen fram. Samma packning ger samma resa."""
    trip = resolve(bag["from"], bag["final"], DEEP, bag["detected"], random.Random(f"pass:{bag['seed']}"))
    rest = trip["hours"] - bag["hours"]
    return {**{k: v for k, v in bag.items() if k != "final"}, **trip, "health": mend(bag["health"], bag["cap"], rest)}


def mend(health: dict[str, float], cap: dict[str, float], h: float | None) -> dict[str, float]:
    """Systemen efter `h` timmars arbete till sjöss (None: så länge det behövs), så långt de går att laga (`cap`). Hela
    skadan tar `MEND_H`, så att två halvor av en resa lagar lika mycket som hela."""
    done = 1.0 if h is None else h / MEND_H
    return {c: round(max(v, min(cap.get(c, 1.0), v + done)), 4) for c, v in health.items()}


def through(here: str, to: str, bag: dict, detected: bool, noticed: bool, rng: random.Random,
            loud: bool = False) -> dict:
    """Resan ut ur passet `here` som båten spelat sig igenom (V4), på väg dit den skulle (`bag`: packningen den kom med).
    `detected`: fienden vet att vi kommer (sanning). `noticed`: besättningen har märkt det, och då säger starpom det framme. `loud`: det var troligen farten de
    hörde."""
    return {"from": here, "to": to, "mode": None, "hours": hours(leg(here, to), None), "detected": detected,
            "noticed": noticed, "loud": loud, "origin": bag.get("from"), "seed": rng.randrange(1 << 31)}


def trip_lines(bag: dict, waiting: str | None = None) -> list[str]:
    """Raderna om resan i hytten medan båten är på väg (servern skickar dem till klienten). Inget om hur
    många dygn den tar (haven har samma datum, och båten kommer fram på världens dag, V2), och inget om vad som hänt i passet: det säger starpom framme. waiting: varför båten väntar vid kanten, `AREA` (alla platser i området är tagna) eller
    `WORLD` (så många kaptener ombord i hela världen som servern bär)."""
    way, to = leg(bag["from"], bag["to"]), AREA_NAMES[bag["to"]]
    out = [f"{bag['name']} går från {AREA_NAMES[bag['from']]} till {to}."]
    if way.gate is not None and bag.get("mode"):
        out.append(f"{'Djupt och långsamt' if bag['mode'] == DEEP else 'Fort'} genom {way.gate.name}.")
    if bag.get("moved"):
        out.insert(0, f"Staben har omplacerat {bag['name']} från {AREA_NAMES[bag['from']]}.")
    if waiting == AREA:
        out.append(f"Alla platser i {to} är tagna: båten väntar vid kanten, och vi går in så snart en blir ledig. "
                   "Vill ni inte vänta kan ni lämna båten i menyn, så ger staben er en ny i ett annat hav.")
    elif waiting == WORLD:
        out.append("Världen är full just nu: båten väntar vid kanten, och vi går in så snart en kapten går i land.")
    else:
        out.append("Starpom har befälet och ringer när vi är framme.")
    return out
