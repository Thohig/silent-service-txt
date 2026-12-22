"""Maskinrummet som rum (R3, båten som karta), och skadorna så som de syns i rummet de sitter i.

Farten och tystnaden märks tydligast här: turbinen i tre lägen, smygmotorn, pumparna bakom skottet och värmen. Ur egna
instrument (`own.sys`), utan siffror och utan reaktorpanel. Läckorna, länspumpen, reparationens slag och packboxarna
(`damage_items`) kommer ur skadekontrollen och syns i den avdelning där de är. Texterna är mallar i `rooms.TEXT`."""
from __future__ import annotations

from .. import rooms
from ..damage import BEARING_WARN_S, COMPONENT_COMPARTMENT, DEEP_WARN_S, DRY_T, pumping
from ..ownship import OwnShip

TURBINE_HALF_KN = 8.0       # turbinen dånar från den här farten …
TURBINE_FULL_KN = 18.0      # … och tjuter
MOVING_KN = 0.5
WATER_SEEN_T = 2.0          # så mycket vatten i en avdelning står över durken
SMOKE_THICK = 0.3           # röken i andningsluften: tät
LEAK_LOUD = 0.5             # ton i minuten som låter för fullt

LEAK_WORD = {"packbox": "en packbox", "rör": "ett rör", "svetsfog": "en svetsfog", "spricka": "en spricka"}
REPAIR_WORD = {"propulsion": "framdrivningen", "planes": "rodren", "sonar": "sonaren", "tubes": "tuberna",
               "periscope": "periskopet", "radio": "radion"}

rooms.register({
    # maskineriet efter farten
    "eng.turbine.idle": lambda d: "Turbinen går på tomgång. Ångan väser svagt i rören.",
    "eng.turbine.low": lambda d: "Turbinen går lugnt. Man kan tala i vanlig ton.",
    "eng.turbine.half": lambda d: "Turbinen dånar. Man får ropa för att höras.",
    "eng.turbine.full": lambda d: "Turbinen tjuter på fullt varv och durken skakar. Order ges med handtecken.",
    "eng.electric": lambda d: "Turbinen står. Smygmotorn susar, och man hör sina egna steg." if d["moving"]
    else "Allt står stilla. Man hör vattnet utanför skrovet.",
    "eng.pumps": lambda d: "Bakom skottet brummar reaktorns pumpar. De går alltid.",
    "eng.no_steam": lambda d: {
        "scram": "Pumparna har tystnat. Ångtrycket faller och rören tickar när de svalnar.",
        "starting": "Ångan är på väg tillbaka. Rören knäpper när de blir varma.",
    }.get(d["reactor"], "Reaktorn är avställd. Turbinen står kall."),
    "eng.heat": lambda d: "Hettan står mellan maskinerna. Det luktar varm olja." if d["hot"]
    else "Fläktarna står och värmen sjunker undan.",
    "eng.hush": lambda d: "Verktygen ligger på trasor. Ingen går i klackar.",
    # det som går sönder
    "eng.steam": lambda d: "Ånga sprutar ur en fläns.",
    "dmg.fire": lambda d: "Det brinner. Slangen är framme.",
    "dmg.smoke": lambda d: "Röken står tät. Man känner sig fram.",
    "eng.bearings": lambda d: "Axellagren är heta. Det luktar bränd olja.",
    "eng.cavitation": lambda d: "Propellern smattrar, det går genom hela axeln.",
    "eng.packing": lambda d: "Packboxarna gråter. Vattnet rinner längs axeln.",
    # skadekontrollen, i rummet där skadan sitter
    "dmg.leak": lambda d: f"Vatten sprutar in genom {LEAK_WORD.get(d['kind'], 'skrovet')}. De slår in kilar." if d["progress"] < 0.5
    else f"Det rinner genom {LEAK_WORD.get(d['kind'], 'skrovet')}. Tätningen börjar hålla.",
    "dmg.held": lambda d: f"Det sipprar genom {LEAK_WORD.get(d['kind'], 'skrovet')}. Tätare än så blir den inte till sjöss.",
    "dmg.water": lambda d: "Vattnet står över durken." if not d["evacuated"] else "En avdelning här är utrymd och stängd. Vattnet slår mot skottet.",
    "dmg.pumps": lambda d: "Länspumpen går tungt." if d["on"] else {
        "hush": "Länspumpen står för tystnadens skull.", "hold": "Länspumpen står på er order.",
        "power": "Länspumpen står utan kraft."}[d["why"]] + (" Vattnet stiger." if d["rising"] else ""),
    "dmg.repair": lambda d: f"De lagar {REPAIR_WORD.get(d['component'], 'det trasiga')}" + (
        " för hand, inte ett slag hörs." if d["quiet"] else ". Slagen ekar i plåten."),
    "repair": lambda d: "Slag från reparationen hörs genom skotten.",
})


TURBINE_CUE = {"idle": "turbin_lag", "low": "turbin_lag", "half": "turbin_halv", "full": "turbin_full"}


def machinery(own: OwnShip, hushed: bool, cavitating: bool) -> list:
    """Maskinrummet: farten, pumparna, värmen och det som håller på att gå sönder."""
    s, kn = own.sys, own.state.speed
    out: list = []
    # det som är fel först
    if s.steam_leak:
        out += [rooms.line("eng.steam", tone="alarm"), rooms.Cue("anga", 1.0)]
    if s.dmg.bearing_heat_s >= BEARING_WARN_S:
        out.append(rooms.line("eng.bearings", tone="warn"))
    if s.dmg.deep_s >= DEEP_WARN_S:
        out.append(rooms.line("eng.packing", tone="warn"))
    # maskineriet
    if own.power:
        if s.propulsion == "turbine":
            step = "idle" if kn < MOVING_KN else "low" if kn < TURBINE_HALF_KN else "half" if kn < TURBINE_FULL_KN else "full"
            out += [rooms.line(f"eng.turbine.{step}"), rooms.Cue(TURBINE_CUE[step], 0.3 if step == "idle" else 1.0)]
        out += [rooms.line("eng.pumps"), rooms.Cue("reaktorpumpar", 0.5)]
    else:
        out.append(rooms.line("eng.no_steam", {"reactor": s.reactor}, "warn"))
    if s.propulsion == "electric":
        moving = kn >= MOVING_KN
        out.append(rooms.line("eng.electric", {"moving": moving}))
        if moving:
            out.append(rooms.Cue("smygmotor", 0.6))
    if cavitating:
        out.append(rooms.line("eng.cavitation", tone="warn"))
    out.append(rooms.line("eng.heat", {"hot": own.power}))
    if hushed:
        out.append(rooms.line("eng.hush"))
    return out


def damage_items(own: OwnShip, at: str, held: bool = False) -> list:
    """Läckorna, vattnet, länspumpen och reparationen i rummet `at`, och slagen genom skotten i de andra. held: kaptenen har
    beordrat `läns stopp`."""
    s, dmg = own.sys, own.sys.dmg
    here = lambda n: rooms.compartment_room(n) == at      # noqa: E731
    out: list = []
    if s.fire and here(s.fire_room):
        out.append(rooms.line("dmg.fire", tone="alarm"))
    if s.smoke >= SMOKE_THICK:
        out.append(rooms.line("dmg.smoke", tone="warn"))
    for k in dmg.leaks:
        if here(k.compartment) and k.compartment not in dmg.evacuated:
            out.append(rooms.line("dmg.held", {"kind": k.kind}, "warn") if k.held else
                       rooms.line("dmg.leak", {"kind": k.kind, "progress": k.progress}, "alarm"))
    leaking = [k.rate(own.state.depth) for k in dmg.leaks if here(k.compartment)]
    if leaking:
        out.append(rooms.Cue("lacka", min(1.0, max(0.2, sum(leaking) / LEAK_LOUD))))
    wet = [n for n, w in dmg.water.items() if here(n) and w >= WATER_SEEN_T]
    if wet:
        out.append(rooms.line("dmg.water", {"evacuated": any(n in dmg.evacuated for n in wet)}, "warn"))
    if at == "maskinrum" and s.flooding > DRY_T:
        on = pumping(own)
        out.append(rooms.line("dmg.pumps", {
            "on": on, "why": "power" if dmg.bilge_on else "hold" if held else "hush", "rising": s.leak_rate > 0}))
        if on:
            out.append(rooms.Cue("lanspump", 0.8))
    if dmg.repair is not None:
        near = here(COMPONENT_COMPARTMENT[dmg.repair])
        if near:
            out.append(rooms.line("dmg.repair", {"component": dmg.repair, "quiet": dmg.repair_quiet}))
        elif not dmg.repair_quiet:
            out.append(rooms.sense("repair"))
        if near or not dmg.repair_quiet:
            out.append(rooms.Cue("reparation_tyst" if dmg.repair_quiet else "reparation", 1.0 if near else 0.3))
    return out
