"""Maskins, skadekontrollens och trimmarens fraser på engelska (`sim/stations/engineering.py`, `damage_control.py`,
`trim.py`)."""
from __future__ import annotations

from ..russian import ru
from ..stations import damage_control as D
from ..stations import engineering as E
from . import tr
from .fras_allmant import cap, quality
from .tal import fmt_course, kn, knots, minutes, nm, plural

COMPONENT = {"sonar": "sonar", "planes": "planes", "propulsion": "propulsion", "tubes": "torpedo tubes",
             "periscope": "periscope", "radio": "radio"}
THE = {"sonar": "the sonar", "planes": "the planes", "propulsion": "the propulsion gear", "tubes": "the torpedo tubes",
       "periscope": "the periscope", "radio": "the radio"}
PLURAL = ("planes", "tubes")


# --- maskin -----------------------------------------------------------------------
def _smoke(v: float) -> str:
    return tr(E._smoke_word(v))


def _ordinals(nos: list[int]) -> str:
    words = [tr(E.ORDINAL[n]) for n in nos]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _compartments(nos: list[int]) -> str:
    return f"the {_ordinals(nos)} compartment" + ("s" if len(nos) > 1 else "")


def _comps(d: dict) -> str:
    return ", ".join(COMPONENT[c] for c in d["components"])


def _tons(w: float) -> str:
    return f"{nm(abs(w))} tons" if nm(abs(w)) != "1.0" else "1 ton"


def _status(d: dict) -> str:
    parts = [f"reactor {tr(E.REACTOR_LABEL[d['reactor']])}",
             "on the turbine" if d["propulsion"] == "turbine" else "on the electric motor (creep motor)",
             f"top speed {knots(d['max_speed'])}",
             f"battery {d['battery']:.0%}"]
    if d["steam_leak"]:
        parts.append("leak in the steam generator")
    parts.append(f"hull {d['hull']:.0%}")
    if d["flooding"] > 0.5:
        parts.append(f"{plural(round(d['flooding']), 'ton')} of water aboard")
    if d.get("fire"):
        parts.append(f"fire in {tr(E.FIRE_ROOM[d.get('fire_room', 6)])}")
    if d.get("smoke", 0) > 0.05:
        parts.append(f"{_smoke(d['smoke'])} smoke")
    if d["co2"] > 0.8:
        parts.append(f"carbon dioxide {nm(d['co2'])}%")
    damaged = [f"{COMPONENT[c]} {h:.0%}" for c, h in d["health"].items() if h < 1.0]
    if damaged:
        parts.append("damaged: " + ", ".join(damaged))
    return "Engineering report: " + ", ".join(parts) + "."


def _inspected(d: dict) -> str:
    remarks: dict[str, list[int]] = {}
    for n, note in d["remarks"]:
        remarks.setdefault(note, []).append(n)
    if not remarks:
        txt = "All nine compartments inspected, nothing to report."
    else:
        txt = "Compartments inspected."
        clean = [n for n in E.ORDINAL if all(n not in v for v in remarks.values())]
        if clean:
            txt += f" Nothing to report in {_compartments(clean)}."
        for note, nos in remarks.items():
            where = "All compartments" if len(nos) == len(E.ORDINAL) else \
                f"{cap(_ordinals(nos))} compartment" + ("s" if len(nos) > 1 else "")
            txt += f" {where}: {tr(E.INSPECT_NOTE.get(note, note))}."
    if d.get("leak"):
        txt += " Taking on water, pumping under way."
    return txt


def _damage(d: dict) -> str:
    txt = f"{ru('Avarijnaja trevoga')}! {cap(tr(d['severity']))} damage"
    if d.get("compartment"):
        txt += f" in {_compartments([d['compartment']])}"
    if d["components"]:
        txt += f": {_comps(d)}"
    if d.get("leak"):
        txt += ". Taking on water" + (f" in the {tr(E.ORDINAL[d['compartment']])}" if d.get("compartment") else "") \
            + ", bulkheads shut"
    return txt + "."


def _damage_more(d: dict) -> str:
    nos = d.get("compartments") or []
    txt = f"More damage! {cap(tr(d['severity']))} damage"
    if nos:
        txt += f" in {_compartments(nos)}"
    if d["components"]:
        txt += f": {_comps(d)}"
    if d.get("leak"):
        txt += ". Taking on water, bulkheads shut"
    return txt + "."


def _clatter(d: dict) -> str:
    txt = (f"Loose gear is sliding across the deck plates, Captain, we have {abs(d['pitch'])}° of "
           + ("down" if d["pitch"] > 0 else "up") + " angle. It can be heard in the water.")
    if d.get("steep"):
        txt += " That's the steep angle: it gets us away fast, but they may hear it."
    if abs(d.get("trim") or 0) >= 2:
        txt += f" The trim accounts for {nm(abs(d['trim']))}° of it; the trim operator can shift water."
    return txt


def _ice_bump(d: dict) -> str:
    txt = "The ice didn't give way, Captain. " if d.get("pressed") else "We're bumping the ice above us, Captain. "
    if not d.get("thin"):
        txt += "It's too thick to break through. "
    elif d.get("too_fast"):
        txt += "It's thin, but we're going too fast to break through. "
    if d.get("blow"):
        txt += "The emergency blow is spent, we're venting the tanks. "
    return txt + f"Going down to {d['back_to']} meters."


def _lift(d: dict) -> str:
    txt = "Captain, engine room! They're bombing us on the bottom, they have our position. "
    if d.get("electric"):
        return txt + ("The reactor is down, but recommend we lift off all the same: electric motor, "
                      f"speed {d['speed']} at {d['depth']:.0f} meters, away from here.")
    return txt + (f"Recommend we lift off: turbine and speed {d['speed']} at {d['depth']:.0f} meters, "
                  "away from here.")


ENGINEERING = {
    "eng.cavitating": lambda d: "Captain, engine room. We're cavitating, they can hear us a long way off. It stops on the way down "
    f"toward {d['depth']:.0f} meters.",
    "eng.status": _status,
    "eng.inspected": _inspected,
    "eng.inspected.same": lambda d: "Compartments inspected, nothing new since the last inspection.",
    "eng.propulsion": lambda d: f"{ru('Jest')}, on the turbine." if d["mode"] == "turbine" else
    f"{ru('Jest')}, creep motor. Top speed 5 knots.",
    "eng.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "eng.reactor.stopping": lambda d: "Shutting down the reactor. We're on the battery, top speed 5 knots.",
    "eng.reactor.starting": lambda d: "Starting the reactor. About twenty minutes.",
    "eng.blow": lambda d: "Emergency blow! Blowing all tanks!",
    "reactor.scram": lambda d: f"{ru('Tovarisjtj komandir')}, engine room! Reactor scram ({tr(d['cause'])}). "
    "We're on the battery and the electric motor, top speed 5 knots.",
    "reactor.online": lambda d: "Reactor is back on line.",
    "reactor.leak": lambda d: "Captain, engine room. Leak in the steam generator, radiation is up in the reactor "
    "compartment. Holding us to 16 knots while we seal it.",
    "reactor.leak_fixed": lambda d: "The leak in the steam generator is sealed. Full power available.",
    "battery": lambda d: "The battery is flat, Captain!" if d["level"] == 0 else
    f"Battery down to {d['level']:.0%}, Captain.",
    "air": lambda d: f"Carbon dioxide is at {nm(d['co2'])} percent and rising.",
    "surfaced": lambda d: "We're on the surface!",
    "broach": lambda d: "Captain, control! The sea pulled us up, the sail broke the surface!",
    "leak_stopped": lambda d: f"The leak in {_compartments([d['compartment']])} is sealed." if d.get("compartment") else
    "The leak is sealed.",
    "hull.creak": lambda d: f"The hull is creaking, Captain. {d['depth']:.0f} meters, below test depth.",
    "hull.clatter": _clatter,
    "hull.groan": lambda d: f"The hull pops as we go {'down' if d.get('down') else 'up'}, Captain. It can be heard in "
    "the water. A slower depth change, at low speed, makes no noise.",
    "damage": _damage,
    "damage.more": _damage_more,
    "ice.collision": lambda d: f"{ru('Avarijnaja trevoga')}! "
    + ("We've backed into the ice! " if d.get("astern") else "We've run into the ice! ")
    + f"{cap(tr(d['severity']))} damage" + (f": {_comps(d)}" if d["components"] else "")
    + (". Taking on water, pumping under way." if d.get("leak") else ".") + " Engine stopped.",
    "bottom.collision": lambda d: f"{ru('Avarijnaja trevoga')}! "
    + ("We've backed aground! " if d.get("astern") else f"We've run aground with {tr(d['where'])}! ")
    + f"{cap(tr(d['severity']))} damage: {_comps(d)}"
    + (". Taking on water, pumping under way." if d.get("leak") else ".")
    + f" Engine stopped. Going up to {d['back_to']} meters.",
    "bottom.settled": lambda d: f"We're lying still on the bottom at {d['depth']} meters, Captain. "
    + ("Rock bottom, it scraped the hull. " if d["kind"] == "klippa" else "Soft bottom, no damage. ")
    + "Engine stopped, cooling pumps at low speed.",
    "net.caught": lambda d: "Captain! We've run into a net! It's dragging at the hull and the propeller is fouled, "
    "engine stopped. The buoys on the surface are moving, they know where we are!",
    "bottom.touch": lambda d: f"We touched bottom with {tr(d['where'])}, Captain. Low speed, no damage. "
    f"Going up to {d['back_to']} meters.",
    "bottom.pressed": lambda d: f"Captain, we're stuck with {tr(d['where'])} against the bottom and can't move "
    + ("astern." if d.get("astern") else "ahead. Recommend another course, away from land."),
    "ice.touch": lambda d: "We touched an ice keel, Captain. Slow speed, no damage. Engine stopped.",
    "ice.bump": _ice_bump,
    "ice.pressing": lambda d: "The sail is up against thin ice. We're pressing, about forty seconds.",
    "ice.broke_through": lambda d: "We've broken through the ice!"
    + (" The periscope took a knock." if d.get("damaged") else " No damage."),
    "repaired": lambda d: f"Repairs to {THE[d['component']]} are complete"
    + (", as far as they can be done at sea." if d.get("partly") else "."),
    "shock": lambda d: "Explosions close by, no damage. Signal charges." if d.get("practice") else
    "Heavy shock wave! No damage." if d["strength"] == "kraftig" else "Distant detonation. No damage.",
    "fire": lambda d: f"{ru('Avarijnaja trevoga')}! Fire in {tr(d['compartment'])}! Compartment evacuated and shut. "
    + ("Salt water in the battery, it has shorted. We've lost part of the charge. Fire party on the way in."
       if d.get("room") == 2 else "The turbine is stopped, we're on the electric motor. Fire party on the way in."),
    "fire.out": lambda d: f"The fire in {tr(E.FIRE_ROOM[d.get('room', 6)])} is out, Captain. But the insulation is still "
    "smoldering and the smoke is spreading. We have to ventilate, and that takes open air.",
    "smoke": lambda d: f"Captain, engine room. The smoke is {_smoke(d['level'])} now."
    + (" The men are having trouble breathing." if d["level"] >= 0.7 else "")
    + (" We don't have long!" if d["level"] >= 0.85 else ""),
    "vent.stopped": lambda d: "Ventilation broken off, the mast is under water or ice.",
    "vent.done": lambda d: "The air is clean again, Captain. Ventilation secured.",
    "eng.vent.start": lambda d: "Hatches open, ventilating." if d.get("surface") else
    "Ventilating through the mast. It will take a while.",
    "eng.suggest.vent": lambda d: f"Captain, engine room. The smoke is {_smoke(d['smoke'])} and we have open air above "
    "us. Recommend we ventilate.",
    "eng.suggest.vent_vak": lambda d: f"Captain, engine room. The smoke is {_smoke(d['smoke'])} and we have to "
    f"ventilate. The navigator has opening {d['no']} bearing {fmt_course(d['bearing'])}, about {d['range']} meters. "
    "Recommend we go there.",
    "eng.smoke_no_opening": lambda d: f"Captain, engine room. The smoke is {_smoke(d['smoke'])} and we have to "
    "ventilate, but we have no opening in the ice. We must find open water.",
    "eng.suggest.cavitation": lambda d: "Captain, engine room. The propeller is cavitating; it cavitates sooner going "
    f"astern, and we can be heard a long way off. Recommend astern {knots(d['speed'])}." if d.get("astern") else
    f"Captain, engine room. We're cavitating, we can be heard a long way off. Recommend speed {knots(d['speed'])}.",
    "eng.suggest.restart": lambda d: "Captain, engine room. Recommend restarting the reactor.",
    "eng.suggest.speed_back": lambda d: f"Captain, engine room. The propulsion can take more again, and we've been making {knots(d['now'])} since the "
    f"damage. Recommend {'turbine, ' if d['turbine'] else ''}speed {d['speed']}.",
    "eng.suggest.blow": lambda d: "Captain, engine room! We're taking on water and sinking, "
    f"{plural(round(d['flooding']), 'ton')} aboard. Recommend emergency blow!",
    "eng.suggest.lift": _lift,
    "eng.blow_confirm": lambda d: "Captain, engine room. We're not taking on water and the depth is in order. An "
    "emergency blow empties the high-pressure air and takes us straight up to the surface. Answer yes if we are to blow.",
    "eng.suggest.sprint": lambda d: "Captain, engine room. They already have us"
    + (" on active sonar" if d.get("pinged", True) else "") + ", creeping won't help now. Recommend turbine and speed "
    f"{kn(d['speed'])} at {d['depth']:.0f} meters; there we don't cavitate. Deep and fast, away from here.",
    "eng.suggest.creep": lambda d: "Captain, engine room. With a contact in the vicinity I recommend the creep motor, it "
    "cuts our noise sharply.",
}


# --- skadekontrollen ----------------------------------------------------------------
def _repair_start(d: dict) -> str:
    return (f"Captain, engine room. We're repairing {THE[d['component']]}"
            + (" quietly, for the sake of silence: it takes twice as long" if d.get("quiet") else ", it can be heard")
            + f", about {minutes(d['minutes'])}." + (f" Then {tr(d['next'])}." if d.get("next") else ""))


def _repair_ack(d: dict) -> str:
    if d.get("component"):
        return f"{ru('Jest')}, {THE[d['component']]} first."
    if not d.get("plan"):
        return "Captain, nothing to repair."
    return "Captain, we're repairing " + ", then ".join(tr(c) for c in d["plan"]) + "."


def _repair_cannot(d: dict) -> str:
    c = d["component"]
    many = c in PLURAL
    be = "are" if many else "is"
    return f"Captain, {THE[c]} {be} " + (
        f"under water, no one can get at {'them' if many else 'it'}." if d.get("flooded") else
        "repaired as far as can be done at sea." if d.get("as_good") else "intact.")


def _collision(d: dict) -> str:
    sail = d["where"] == "sail"
    txt = f"{ru('Avarijnaja trevoga')}! " + (
        "A ship has passed over us and struck the sail! Periscope and antennas "
        "damaged" if sail and d.get("from_above") else
        "We've been rammed! A ship ran straight into us" if d.get("rammed") else
        "Collision! A ship has run into us" if d.get("surface") else
        "Collision under water! We've run into another submarine")
    if not sail:
        txt += f" in {_compartments([d['compartment']])}" + (f": {_comps(d)}" if d["components"] else "")
    if d.get("leak"):
        txt += f". Taking on water in the {tr(E.ORDINAL[3 if sail else d['compartment']])}, bulkheads shut"
    return txt + "."


DAMAGE_CONTROL = {
    "dc.planes_jammed": lambda d: f"{ru('Avarijnaja trevoga')}! The planes have jammed on "
    + ("dive, the way on her is taking us down!" if d["down"] else "rise, the way on her is taking us up!")
    + " Shifting to hand control, a minute and a half.",
    "dc.planes_manual": lambda d: "Planes in hand control, Captain. They'll bite less until they're repaired.",
    "dc.suggest.jam": lambda d: "Captain, engine room! The planes are stuck on dive and we're going astern, now they're "
    "pulling us up: recommend all stop." if d.get("astern") else
    "Captain, engine room! The planes are stuck on dive: recommend "
    f"astern {d['speed']}; that brakes us and stops us sinking." if d["down"] else
    "Captain, engine room! The planes are stuck on rise: recommend all stop; without way on they won't pull us up.",
    "dc.test_depth": lambda d: f"Captain, engine room. The hull is damaged: count on a test depth of {d['depth']} "
    "meters.",
    "dc.evacuated": lambda d: f"{ru('Tovarisjtj komandir')}! {cap(_compartments([d['compartment']]))} is half full. The "
    "men have come out and shut the bulkhead behind them; the leak in there is no longer being sealed.",
    "dc.remanned": lambda d: f"The water in {_compartments([d['compartment']])} is down, Captain. The men are back "
    "inside.",
    "dc.leak_held": lambda d: f"{cap(tr(D.KIND_SV[d['kind']]))} in {_compartments([d['compartment']])} is wedged and "
    "shored, Captain. It still leaks, less the shallower we go.",
    "dc.bulkheads_open": lambda d: "The leaks are sealed and the boat is pumped dry, Captain. Opening the bulkheads.",
    "dc.bilge.on": lambda d: f"{ru('Jest')}, pumping. The pumps can be heard." if d["water"] > 0.05 else
    f"{ru('Jest')}. The boat is dry, the pumps are standing by.",
    "dc.bilge.off": lambda d: f"{ru('Jest')}, bilge pumps secured. I'll start them only if the water gets dangerous.",
    "dc.bilge.hushed": lambda d: "Captain, engine room. Bilge pumps stopped for the sake of silence, "
    f"{_tons(d['water'])} in the bilge.",
    "dc.bilge.danger": lambda d: f"Captain, engine room! {_tons(d['water'])} of water, the bilge pumps are running all "
    "the same.",
    "dc.bilge.done": lambda d: "The boat is pumped dry, Captain. Pumps stopped.",
    "dc.suggest.bilge": lambda d: f"Captain, engine room. {_tons(d['water'])} of water in the bilge and rising. Request "
    "permission to pump; the pumps can be heard.",
    "dc.repair.start": _repair_start,
    "dc.repair.ack": _repair_ack,
    "dc.repair.cannot": _repair_cannot,
    "dc.suggest.repair_planes": lambda d: "Captain, engine room. We're sinking and the planes won't hold her: recommend "
    "we repair the planes first.",
    "wear.bearings_warm": lambda d: f"Captain, engine room. We've run at full speed for {minutes(d['minutes'])}, the "
    "shaft bearings are hot. If we keep on they'll seize.",
    "wear.bearings_ran": lambda d: f"{ru('Avarijnaja trevoga')}! The shaft bearing has seized, Captain. The shaft is "
    "knocking and can be heard, and it won't be the same again at sea.",
    "wear.cavitation": lambda d: f"Captain, engine room. The propeller has cavitated for {minutes(d['minutes'])} in "
    "all. The bubbles are eating the metal.",
    "wear.eroded": lambda d: "Captain, engine room. The propeller is pitted by the cavitation. It's louder now, and it "
    "can't be repaired at sea.",
    "wear.deep": lambda d: f"Captain, engine room. The packing glands are weeping at {d['depth']} meters. If we stay "
    "this deep, one of them will give.",
    "wear.packing": lambda d: f"{ru('Avarijnaja trevoga')}! The packing gland on the after shaft has given way, water in "
    f"{_compartments([d['compartment']])}. Bulkheads shut.",
    "dc.suggest.bearings": lambda d: f"Captain, engine room. Recommend speed {d['speed']}, to let the bearings cool.",
    "dc.suggest.deep": lambda d: f"Captain, engine room. Recommend depth {d['depth']}, where the packing glands will "
    "hold.",
    "collision": _collision,
    "trawl.caught": lambda d: f"{ru('Avarijnaja trevoga')}! We've run into a trawl, Captain! The wire is dragging at "
    "the hull and the propeller has picked something up. The fisherman up there can feel it, he's surely calling on the "
    "radio. Some time with way on ahead will part the wire.",
    "trawl.free": lambda d: "The trawl wire has parted, Captain. We're clear.",
    "dc.suggest.leak_up": lambda d: f"Captain, engine room. The leak is letting in {_tons(d['rate'])} a minute at "
    f"{d['depth']} meters, more than the pumps can take. Recommend depth {d['target']}: "
    + ("there the pumps can handle it." if d.get("enough") else "there it leaks less."),
}


# --- trimmaren ------------------------------------------------------------------------
def _heavy(w: float) -> str:
    return "heavy" if w > 0 else "light"


def _pump_text(d: dict) -> str:
    parts = []
    if abs(d["ballast"]) >= 0.1:
        parts.append(f"pumping {'out' if d['ballast'] < 0 else 'in'} {_tons(d['ballast'])}")
    if abs(d["fore"]) >= 0.1:
        parts.append(f"shifting {_tons(d['fore'])} {'forward' if d['fore'] > 0 else 'aft'}")
    return " and ".join(parts) or "pumping"


def _state(d: dict) -> str:
    w, p = d["weight"], d["pitch"]
    txt = "The boat is in trim" if abs(w) < 0.3 else f"The boat is about {_tons(w)} {_heavy(w)}"
    txt += f" (estimate {quality(d['quality'])})"
    if abs(p) >= 0.5:
        txt += f", {nm(abs(p))} degrees down by the {'bow' if p > 0 else 'stern'}"
    return txt


def _heave(d: dict) -> str:
    return ("Captain, trim. The sea is sucking us toward the surface; at periscope depth we're heaving "
            f"{nm(d['amp'])} meters. The sail may break the surface. "
            + (f"We can't get deeper here. Recommend speed {d['speed']}, it helps the planes a "
            "little." if d.get("partly") else
               f"Recommend speed {d['speed']}, so the planes will bite." if d.get("speed") else
               f"Recommend depth {d['depth']}, where the suction is less."))


TRIM = {
    "trim.report": lambda d: f"Trim report: the {_state(d)[4:]}. " + ("Pumps running." if d["pumping"] else "Pumps stopped.")
    + (" The captain has stopped the trimming." if d.get("hold") else ""),
    "trim.ack": lambda d: f"{ru('Jest')}, trimming. {cap(_pump_text(d))}.",
    "trim.nothing": lambda d: f"The boat is in trim, Captain (estimate {quality(d['quality'])}). Nothing to pump.",
    "trim.auto": lambda d: f"Captain, trim. {_state(d)}. {cap(_pump_text(d))}.",
    "trim.danger": lambda d: f"Captain, trim! The boat is about {_tons(d['weight'])} {_heavy(d['weight'])}; the planes "
    f"can't carry it at this speed. {cap(_pump_text(d))}, the pumps can be heard.",
    "trim.suggest": lambda d: f"Captain, trim. {_state(d)}. Request permission to trim; the pumps can be heard.",
    "trim.suggest.speed": lambda d: f"Captain, trim! We're {'sinking' if d['weight'] > 0 else 'rising'} while the pumps "
    f"work. Recommend speed {d['speed']}, so the planes can carry the {_tons(d['weight'])}.",
    "trim.hold": lambda d: f"{ru('Jest')}, pumps stopped. I'll pump only if the boat gets into danger.",
    "trim.hover": lambda d: f"{ru('Jest')}, hovering at {d['depth']:.0f} meters. Trimming as needed, the pumps will run "
    "now and then.",
    "trim.hover.refused": lambda d: f"Captain, trim. {_state(d)}. We can't hover until the boat is trimmed. Request "
    "permission to trim first.",
    "trim.hover.end": lambda d: "No longer hovering, the planes are holding the depth.",
    "trim.done": lambda d: "The boat is trimmed, pumps stopped.",
    "trim.limit": lambda d: f"Captain, trim. {_state(d)}. The compensating tank is "
    f"{'empty' if d['weight'] > 0 else 'full'}, no more can be pumped. Speed and planes will have to carry it.",
    "trim.rough": lambda d: "Captain, trim. The sea is sucking us toward the surface, and the sail may break it. We're holding periscope depth for a short look.",
    "trim.heave": _heave,
}

PHRASES = {**ENGINEERING, **DAMAGE_CONTROL, **TRIM}
