"""Utkikens fraser på engelska: periskopet, kikaren, bryggan, svepen, ljuset och barometern
(`sim/stations/periscope.py`, `bridge.py`, `sweep.py`, `daylight.py`, `barometer.py`)."""
from __future__ import annotations

from ..signaler import SIGNALS
from . import tr
from .tal import count, fmt_course, kn, knots, minutes, nm, plural

LAMP_WHY = {"dived": "has dived", "far": "is too far off for the lamp"}
SEA_WORDS = ((0, "Flat calm"), (2, "Calm sea"), (4, "Moderate sea"), (6, "Rough sea"), (99, "Heavy sea"))


def sea_words(beaufort: int) -> str:
    """Vakthavandes ord om sjögången, med vindstyrkan (`bridge.sea_words`)."""
    word = next(w for top, w in SEA_WORDS if beaufort <= top)
    return word if beaufort == 0 else f"{word}, wind force {beaufort}"


def _at(d: dict) -> str:
    return f"bearing {fmt_course(d['bearing'])}, about {nm(d['range'])} miles"


def _depth_charges(d: dict) -> str:
    return "Signal charges." if d["practice"] else "Depth charges!"


def _burst(d: dict) -> str:
    return "A fireball, Captain!" if d["nuclear"] else "Fire and smoke."


# --- periskopet och kikaren -----------------------------------------------------------
def _contact(d: dict) -> str:
    how = "by stadimeter" if d.get("power") == "hög" else "about"
    out = f"{d['designation']}, {tr(d['label'])}, bearing {fmt_course(d['bearing'])}, range {how} {nm(d['range'])} miles."
    if d.get("course") is None:             # till ankars
        return out + " Lying still."
    return out + (f" Angle on the bow gives course roughly {fmt_course(d['course'])}, "
                  f"speed about {knots(d['speed'])}.")


def _lights_contact(d: dict) -> str:
    if d.get("course") is None:             # ankarljus: ligger still
        return f"{d['designation']}: anchor lights {_range(d)}. Lying still."
    return f"{d['designation']}: running lights {_range(d)}. Course roughly {fmt_course(d['course'])}."


def _range(d: dict) -> str:
    return f"bearing {fmt_course(d['bearing'])}, range about {nm(d['range'])} miles"


def _periscope_contact(d: dict) -> str:
    return ("Periscope, high power: " if d.get("power") == "hög" else "Periscope: ") \
        + (_lights_contact(d) if d.get("lights") else _contact(d))


def _nothing(d: dict) -> str:
    return ("nothing in sight" + (f" on bearing {fmt_course(d['sector'])}" if d.get("sector") is not None else "")
            + f". {'Daylight' if d['day'] else 'Dark'}, visibility about {kn(d['visibility'])} miles.")


PERISCOPE = {
    "off.periscope.up": lambda d: ("Up periscope." if d.get("bearing") is None else
                                   f"Up periscope, short look on bearing {fmt_course(d['bearing'])}.")
    + (f" Fog, visibility about {kn(d['fog'])} miles." if d.get("fog") is not None else ""),
    "off.periscope.hold": lambda d: "Up periscope. It stays up until you lower it, Captain.",
    "off.periscope.down": lambda d: "Down periscope.",
    "off.periscope.is_down": lambda d: "Captain, the periscope is down.",
    "off.periscope.lowered": lambda d: f"Down periscope, {tr(d['reason'])}.",
    "off.periscope.contact": _periscope_contact,
    "off.periscope.power": lambda d: "High power." if d["power"] == "hög" else "Low power.",
    "off.binoculars.power": lambda d: "The binoculars have only one power, Captain.",
    "off.periscope.again": lambda d: f"Periscope: {d['designation']} as before, {_at(d)}.",
    "off.suggest.mast_down": lambda d: "Captain, officer of the watch. The periscope has been up for "
    f"{plural(d['seconds'] // 60, 'minute')} and plot holds {d['designation']}. The mast may show on their radar. "
    "Recommend down periscope.",
    "off.periscope.none": lambda d: f"Periscope: {_nothing(d)} Down periscope.",
    "off.periscope.station": lambda d: f"Periscope: lights on the ice {_range(d)}. Huts and radio masts. It must be "
    "North-7! No movement, no light in the windows.",
    "off.suggest.surface_station": lambda d: "Captain, officer of the watch. We have open water overhead and North-7 at "
    f"{nm(d['range'])} miles, close enough to cross the ice. Recommend we surface.",
    "off.binoculars.up": lambda d: "Binoculars, sweeping the horizon." if d.get("bearing") is None else
    f"Binoculars on bearing {fmt_course(d['bearing'])}.",
    "off.binoculars.hold": lambda d: "I'll keep the binoculars up, Captain.",
    "off.binoculars.down": lambda d: "Binoculars down.",
    "off.binoculars.none": lambda d: f"Binoculars: {_nothing(d)}",
    "off.periscope.land": lambda d: f"Periscope: land in sight, nearest {_at(d)}.",
    "off.periscope.column": lambda d: f"Periscope: water column {_at(d)}. {_depth_charges(d)}",
    "off.periscope.hit": lambda d: f"Periscope: explosion {_at(d)}! {_burst(d)}",
    "off.periscope.sea": lambda d: f"Periscope: the sea has {'got up' if d['up'] else 'eased'} since the last look. "
    f"{sea_words(d['sea'])}.",
    "off.periscope.washed": lambda d: "The sea is washing over the periscope, Captain. The picture comes and goes.",
    "off.periscope.aircraft": lambda d: f"Periscope: aircraft {_at(d)}, "
    + ("low over the water" if d["low"] else "high up")
    + (". Helicopter, hovering." if d.get("helo") else ". Twin-engine patrol plane."),
}

# --- bryggan --------------------------------------------------------------------------
PART = {"helt": "", "överbyggnad": ", hull below the horizon", "mastoppar": ", only the mastheads showing"}
LIGHT = {"topp": "the masthead lights", "grön": "the green sidelight", "röd": "the red sidelight",
         "akter": "the stern light"}


def _lights_text(ls: tuple[str, ...]) -> str:
    words = [LIGHT[x] for x in ls if x in LIGHT]
    return " and ".join(words) if words else "lights"


def _bridge_contact(d: dict) -> str:
    if d["lights"] and d.get("course") is None:
        return f"Bridge: {d['designation']}, anchor lights {_at(d)}. Lying still."
    if d["lights"]:
        return f"Bridge: {d['designation']}, running lights {_at(d)}. We can see {_lights_text(tuple(d['lights']))}."
    out = f"Bridge: {d['designation']}, {tr(d['label'])}, {_at(d)}{PART[d['visible']]}."
    if d.get("course") is None:
        out += " Lying still."
    elif d["visible"] != "mastoppar":
        out += f" Heading roughly {fmt_course(round(d['course'] / 5) * 5)}, speed about {knots(d['speed'])}."
    return out


BRIDGE = {
    "bridge.lamp.call": lambda d: f"Bridge: we're calling {d['designation']} with the signal lamp.",
    "bridge.lamp.called": lambda d: f"Bridge: {d['designation']} is calling us with the signal lamp. It's {d['name']}, one of ours. We're answering.",
    "bridge.lamp.answer": lambda d: f"Bridge: {d['designation']} is answering. It's {d['name']}.",
    "bridge.lamp.silent": lambda d: f"Bridge: {d['designation']} is not answering the lamp.",
    "bridge.lamp.sent": lambda d: f"Bridge: signaled to {d['name']}: {tr(SIGNALS[d['what']].said)}.",
    "bridge.lamp.signal": lambda d: f"Bridge: {d['name']} is signaling: {tr(SIGNALS[d['what']].said)}.",
    "bridge.lamp.over": lambda d: f"Bridge: {d['name']} {LAMP_WHY[d['why']]}. The lamp is out." if d["why"] != "own"
    else f"The lamp to {d['name']} is out.",
    "bridge.lamp.refused": lambda d: f"Can't signal with the lamp, Captain: {tr(d['reason'])}.",
    "bridge.suggest.lamp": lambda d: f"Captain, officer of the watch. {d['designation']} "
    + (f"shows only running lights but may be {d['name']}: the staff's position for her is close by. " if d.get("name")
       else "is a Soviet nuclear submarine on the surface, like us. ") + "Recommend we call her with the signal lamp.",
    "bridge.manned": lambda d: "Hatch open, lookouts on the bridge."
    + (f" {sea_words(d['sea'])}." if "sea" in d else "")
    + (f" Thick fog, visibility about {kn(d['fog'])} miles." if d.get("fog") is not None else
       " Rain." if d.get("rain") else ""),
    "bridge.fog": lambda d: f"Bridge: fog coming in, visibility about {kn(d['fog'])} miles."
    if d.get("fog") is not None else "Bridge: the fog is lifting, visibility is good again.",
    "bridge.sea": lambda d: f"Bridge: the sea is {'getting up' if d['up'] else 'easing'}. {sea_words(d['sea'])}.",
    "bridge.clearing": lambda d: f"Clear the bridge! All hands below, hatch closing. About {d['seconds']} seconds.",
    "bridge.shut": lambda d: "Bridge cleared, sail hatch shut. Clear to dive.",
    "bridge.contact": _bridge_contact,
    "bridge.aircraft": lambda d: f"Bridge: aircraft {_at(d)}, " + ("low over the water!" if d["low"] else "high up."),
    "bridge.station": lambda d: f"Bridge: lights on the ice {_at(d)}. It's the station!",
    "bridge.closing": lambda d: f"Bridge: {d['designation']} is heading straight for us, {_at(d)}, speed about "
    f"{knots(d['speed'])}!",
    "bridge.shells": lambda d: f"Bridge: {d['designation']} is{' still' if d['again'] else ''} firing on us, {_at(d)}! "
    + (f"Fall of shot about {d['off']} meters from us." if d["off"] is not None else "We're hit!"),
    "bridge.lamp": lambda d: f"Bridge: {d['designation']} is following us, about {nm(d['range'])} miles, bearing "
    f"{fmt_course(d['bearing'])}, and signaling by lamp. It isn't firing.",
    "bridge.suggest.dive": lambda d: f"Captain, bridge. {tr(d['reason'])} Recommend we dive, depth {d['depth']:.0f}.",
    "bridge.land": lambda d: f"Bridge: land in sight, nearest {_at(d)}.",
    "bridge.column": lambda d: f"Bridge: water column {_at(d)}. {_depth_charges(d)}",
    "bridge.hit": lambda d: f"Bridge: explosion {_at(d)}! {_burst(d)}",
}

# --- svepen: en rad och en tabell -----------------------------------------------------
WHO = {"periscope": "Periscope", "bridge": "Bridge", "active": "Active sonar", "radar": "Radar"}


def _summary(d: dict) -> str:
    near = d["nearest"]
    seen = d["who"] in ("periscope", "bridge")
    out = f"{WHO[d['who']]}: " + (f"{count(d['n'], 'ship')} in sight." if seen else f"{count(d['n'], 'echo', 'echoes')}.")
    label = f", {tr(near['label'])}" if near.get("label") else ""
    out += f" Nearest {near['designation']}{label}, {_at(near)}."
    if d.get("warships"):
        out += " Warships: " + ", ".join(d["warships"]) + "."
    return out


# --- ljuset och barometern ------------------------------------------------------------
LIGHTS = {
    "light.sunset_soon": lambda d: f"Captain, officer of the watch. Sunset in {minutes(d['minutes'])}.",
    "light.sunrise_soon": lambda d: f"Captain, officer of the watch. Sunrise in {minutes(d['minutes'])}.",
    "light.sunset": lambda d: "The sun is down. For another half hour ships will show as silhouettes, visible farthest against "
    f"the bright sky toward {fmt_course(d['sun'])}.",
    "light.dark": lambda d: f"It's dark. Only running lights show now. {tr(d['moon'])}",
    "light.dawn": lambda d: f"Dawn is breaking toward {fmt_course(d['sun'])}. Ships in that direction will soon show as "
    "silhouettes against the bright sky.",
    "light.sunrise": lambda d: "The sun is up.",
    "light.moonrise": lambda d: f"The moon is rising, bearing {fmt_course(d['bearing'])}, {d['frac']:.0f} percent lit. The sea "
    "is getting lighter in that direction.",
    "light.suggest.wait_dark": lambda d: f"Captain, officer of the watch. Sunset in {minutes(d['minutes'])}, and we have a "
    "threat on the plot. In daylight they see us on the surface at ten miles, in the dark at six. Recommend we go down to "
    f"{d['depth']} meters and wait for dark.",
}


def _errand(d: dict) -> str:
    return " and ".join([*(["send the position report"] if d.get("report") else []),
                         *(["take a fix"] if d.get("fix") else [])])


def _barometer(d: dict) -> str:
    return ("Captain, officer of the watch. "
            + ("Weather report on VLF: the pressure is falling" if d.get("radio") else "The barometer is falling")
            + f", {nm(d['fall'])} millimeters in {plural(d['hours'], 'hour')}. The sea will get rougher, and periscope "
            f"depth will be difficult {'tonight' if d.get('night') else 'in a few hours'}.")


def _before_weather(d: dict) -> str:
    return (f"Captain, officer of the watch. The weather is turning {'tonight' if d.get('night') else 'soon'}. " + (
        f"Recommend periscope depth now, so we can {_errand(d)} before the sea gets too rough." if d.get("up") else
        f"Recommend we {'send the position report' if d.get('report') else 'take a fix'} now, "
        "before the sea gets too rough."))


PHRASES = {
    **PERISCOPE, **BRIDGE, **LIGHTS,
    "off.periscope.sweep": _summary, "bridge.sweep": _summary, "sonar.active.sweep": _summary, "off.radar.sweep": _summary,
    "off.barometer": _barometer, "off.suggest.before_weather": _before_weather,
}
