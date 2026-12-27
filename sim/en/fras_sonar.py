"""Sonars fraser på engelska (`sim/stations/sonar_room.py`, `recording.py`, `baffles.py`, `animals.py`)."""
from __future__ import annotations

from typing import Any

from ..reports import Quality
from ..russian import ru
from . import tr
from .fras_allmant import cap
from .tal import fmt_course, minutes, nm

STRENGTH = {"svag": "weak", "tydlig": "clear", "stark": "strong"}
DRIFT = {1: ", bearing drawing right", -1: ", bearing drawing left"}


def _layer_new(d: dict) -> str:
    """Det nya som är skälet till rådet om skiktet, och att vi ligger (ovanför det)."""
    new = d.get("new") or ""
    return "They're pinging close by, and we're" if new == "ping" else "Someone is pinging far off, and we're" if new == "far" else \
        f"{tr(new)} is new, and we're" if new else "We're"


def _src(d: dict[str, Any]) -> str:
    return f" from {d['designation']}" if d.get("designation") else ""


def _far(d: dict[str, Any]) -> str:
    return "a long way off" if d.get("sure") else "probably a long way off"


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _only_pings(d: dict[str, Any]) -> str:
    """Kontakten är tappad på passiv sonar: bara pingarna hörs."""
    return f" We can't hear {d['designation']}'s engines, only the pings." if d.get("lost") else ""


def _explosion(d: dict[str, Any]) -> str:
    if d.get("practice"):
        return (f"Small detonations, bearing {fmt_course(d['bearing'])}. Probably signal charges"
                + (", or live ones a long way off." if d.get("quality", 3) <= Quality.OSAKER else "."))
    return (f"Detonation, bearing {fmt_course(d['bearing'])}" + (", very close!" if d.get("near") else "!")
            + (" Live charges." if d.get("quality", 0) >= Quality.GOD else ""))


def _animal_other(d: dict[str, Any]) -> str:
    return f" {d['other']} in the same direction is something else, I'm still holding it." if d.get("other") else ""


def _buoy(d: dict[str, Any]) -> str:
    if d.get("high"):
        return (f"Captain, sonar. Heavy splash, bearing {fmt_course(d['bearing'])}, as if dropped from high up, no engine "
                "noise. Probably a sonobuoy from an aircraft on search.")
    return (f"Captain, sonar. Small splashes, bearing {fmt_course(d['bearing'])}, no engine noise. Probably sonobuoys from "
            "an aircraft. They're listening for us.")


def _dip(d: dict[str, Any]) -> str:
    if d.get("again"):
        return (f"The helicopter is dipping again, bearing {fmt_course(d['bearing'])}"
                + (", very strong." if d.get("near") else "."))
    return (f"{ru('Tovarisjtj komandir')}, sonar! Short, high-pitched pings, bearing {fmt_course(d['bearing'])}, from a "
            "fixed point" + (", very strong" if d.get("near") else "")
            + ". No engine noise: dipping sonar from a helicopter. It moves between dips.")


def _layer_moved(d: dict[str, Any]) -> str:
    if d.get("bound"):
        return f"Captain, sonar. The layer has {'sunk' if d['above'] else 'risen'} and lies " \
            f"{'deeper' if d['above'] else 'shallower'} than {d['layer']:.0f} meters. We're now {'above' if d['above'] else 'below'} it."
    return f"Captain, sonar. The layer has {'sunk' if d['above'] else 'risen'} to {d['layer']:.0f} meters, and we're now " \
        + ("above it." if d["above"] else "below it.")


def _layer_refused(d: dict[str, Any]) -> str:
    why = d["why"]
    if why == "none":
        txt = "There's no layer here to go below."
    elif why == "bottom":
        txt = "We're on our way down to the bottom." if d.get("down") else "We're lying on the bottom."
    elif why == "shallow":
        txt = f"It's too shallow here to go below the layer; it lies at {d['layer']:.0f} meters."
    else:
        txt = f"The hull won't stand going below the layer; it lies at {d['layer']:.0f} meters."
    return f"Captain, sonar. {txt}"


def _record_close(d: dict[str, Any]) -> str:
    where = ("is astern, where the hull and the screw mask it from the recorder. Last bearing" if d.get("astern") else
             "is at the limit for the recorder, the sound comes and goes, bearing" if d.get("marginal") else
             "is too weak for the recorder, bearing")
    txt = (f"Captain, sonar. {d['designation']} {where} {fmt_course(d['bearing'])}. Recommend course "
           f"{fmt_course(d.get('course', d['bearing']))} and speed {d['speed']} ")
    if not d.get("lead"):
        return txt + "toward it."
    return (txt + ("to meet it on its track" if d.get("meet") else "to cut it off")
            + f"; plot has it on course {fmt_course(d['target_course'])} at {d['target_speed']} knots.")


PHRASES = {
    "sonar.rain": lambda d: (f"Captain, sonar. Rain on the surface, it's rattling in the headphones: sea noise is up about "
                             f"{abs(d['db']):.0f} dB. We hear less well; contacts won't carry as far.") if d["on"] else
    "Captain, sonar. The rain has stopped, we can hear farther again.",
    "sonar.trawling": lambda d: f"Captain, sonar. {d['designation']} is trawling, we can hear the winches and the wires. "
    "The trawl hangs a few hundred meters astern of it, some way down: keep clear astern of it.",
    "sonar.foghorn": lambda d: f"Captain, sonar. Foghorn, bearing {fmt_course(d['bearing'])}"
    + (f", from {d['designation']}" if d.get("designation") else "") + ". A ship in the fog up there.",
    "sonar.ambient": lambda d: f"Captain, sonar. Sea noise is {'up' if d['db'] > 0 else 'down'} about "
    f"{abs(d['db']):.0f} dB. " + ("We hear less well; contacts won't carry as far." if d["db"] > 0 else
                                  "We can hear farther now."),
    "sonar.new_contact": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! New contact, bearing {fmt_course(d['bearing'])}. "
    f"Designated {d['designation']}. {cap(tr(d['classification']))}.",
    "sonar.classified": lambda d: f"{d['designation']} classified as {tr(d['classification'])}.",
    "sonar.classified.many": lambda d: "Captain, sonar. Classified. " + "; ".join(
        f"{_and(g['designations'])}: {tr(g['classification'])}" for g in d["groups"]) + ".",
    "sonar.bearing": lambda d: f"{d['designation']}, bearing {fmt_course(d['bearing'])}, {STRENGTH[d['strength']]} signal"
    + DRIFT.get(d.get("drift", 0), "") + ".",
    "sonar.lost": lambda d: f"Captain, sonar. Lost contact on {d['designation']}"
    + (f", last bearing {fmt_course(d['last_bearing'])}" if d.get("last_bearing") is not None else "") + ".",
    "sonar.lost.many": lambda d: "Captain, sonar. Lost contact on "
    + _and([c["designation"] + (f" ({fmt_course(c['last_bearing'])})" if c.get("last_bearing") is not None else "")
            for c in d["contacts"]]) + ".",
    "sonar.regained": lambda d: f"Regained {d['designation']}, bearing {fmt_course(d['bearing'])}.",
    "sonar.convoy.lost": lambda d: "Captain, sonar. Lost contact on the convoy"
    + (f", last bearing {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "") + ".",
    "sonar.convoy.regained": lambda d: "Captain, sonar. Regained the convoy"
    + (f", bearing {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "")
    + (f", {d['held']} of {d['total']} ships." if d["total"] > 1 else "."),
    "sonar.convoy.count": lambda d: f"Captain, sonar. The convoy is coming in {'weaker' if d['lost'] else 'better'}: "
    f"we hear {d['held']} of {d['total']} ships.",
    "sonar.regained.many": lambda d: "Captain, sonar. Regained "
    + _and([f"{c['designation']} ({fmt_course(c['bearing'])})" for c in d["contacts"]]) + ".",
    "sonar.ping.first": lambda d: f"Captain, sonar! Active sonar, bearing {fmt_course(d['bearing'])}{_src(d)}. "
    "Someone is searching." + (f" Weak pings, {_far(d)}." if d.get("far") else ""),
    "sonar.ping.fast": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! The ping rate{_src(d)} has gone up sharply. "
    "They probably have contact on us!" + _only_pings(d),
    "sonar.ping.fast_far": lambda d: f"Captain, sonar. The ping rate{_src(d)} has gone up, but the pings are weak. "
    f"They're hunting something else, {_far(d)}." + _only_pings(d),
    "sonar.ping.slow": lambda d: f"The ping rate{_src(d)} has gone down again." + _only_pings(d),
    "sonar.ping.summary": lambda d: "Captain, sonar. Since we came in I've been hearing active sonar on "
    f"{'bearing' if len(d['bearings']) == 1 else 'bearings'} {_and([fmt_course(b) for b in d['bearings']])}. "
    f"Weak pings, {_far(d)}: they're searching, probably not for us.",
    "sonar.ping.stronger": lambda d: (
        f"{ru('Tovarisjtj komandir')}, sonar! The pings on bearing {fmt_course(d['bearing'])}{_src(d)} are strong now. "
        "He's close." if d.get("near") else
        f"Captain, sonar. The pings on bearing {fmt_course(d['bearing'])}{_src(d)} are stronger now, but still weak, "
        f"{_far(d)}."),
    "sonar.collision_course": lambda d: f"{ru('Tovarisjtj komandir')}, sonar! The screws of {d['designation']} on bearing "
    f"{fmt_course(d['bearing'])} are getting louder and the bearing is steady: he's coming right over us!"
    + (f" Recommend depth {d['depth']}, below his keel!" if d.get("depth") else ""),
    "sonar.ping.close": lambda d: f"The pings{_src(d)} are very strong now, Captain. I can hear them through the hull."
    + _only_pings(d),
    "sonar.splash": lambda d: f"Captain, sonar! Splashes, bearing {fmt_course(d['bearing'])}"
    + (", close!" if d.get("near") else ".") + " Depth charges!",
    "sonar.explosion": _explosion,
    "sonar.nuclear": lambda d: f"Captain! Enormous detonation, bearing {fmt_course(d['bearing'])}. The whole hydrophone "
    "array is saturated.",
    "sonar.uwt": lambda d: f"Underwater telephone, bearing {fmt_course(d['bearing'])}. "
    + ("They're still sending, the same summons." if d.get("again") else
       "Morse, repeated. I think they're telling us to surface."),
    "sonar.breakup": lambda d: f"Breaking-up noises, bearing {fmt_course(d['bearing'])}{_src(d)}. Bulkheads going. "
    "A ship is sinking, Captain.",
    "sonar.buoy": _buoy,
    "sonar.buoy.ring": lambda d: f"Captain, sonar! Light splash, bearing {fmt_course(d['bearing'])}, dropped low. The "
    "aircraft is laying sonobuoys around a position: they think they have a submarine here.",
    "sonar.buoy.field": lambda d: "Captain, sonar. More splashes, " + ("bearings " if len(d["bearings"]) > 1 else "bearing ")
    + _and([fmt_course(b) for b in d["bearings"]]) + ". The aircraft is laying sonobuoys in a pattern"
    + ("." if d.get("hunted") else ": they're searching for a submarine here. If a buoy hears us they'll call in the "
       "destroyers."),
    "sonar.dip": _dip,
    "sonar.buoy_ping": lambda d: f"Captain, sonar! Short, high-pitched pings, bearing {fmt_course(d['bearing'])}, from a "
    "fixed point. Active sonobuoy.",
    "sonar.suggest.quiet": lambda d: "Captain, sonar. Recommend the creep motor, so the buoys hear us less well.",
    "sonar.ice": lambda d: f"Cracking ice, bearing {fmt_course(d['bearing'])}"
    + (", loud. The ice is ridging close by." if d.get("near") else ". The ice is ridging."),
    "sonar.animal": lambda d: f"Captain, sonar. Faint sound, bearing {fmt_course(d['bearing'])}, no propellers and no machinery. "
    "Probably animals, I'm listening." + _animal_other(d),
    "sonar.animal.classified": lambda d: f"Captain, sonar. The sound on bearing {fmt_course(d['bearing'])} is "
    + ("whales. Not a ship, I'm letting it go." if d["kind"] == "whale" else
       "shrimp snapping their claws, a whole colony of them. Not a ship, I'm letting it go.") + _animal_other(d),
    "sonar.animal.gone": lambda d: f"Captain, sonar. The sound on bearing {fmt_course(d['bearing'])} has stopped. "
    "No propellers, probably animals." + _animal_other(d),
    "sonar.active.none": lambda d: "Active sonar: no echoes.",
    "sonar.active.echo": lambda d: f"Active sonar: echo {d['designation']}, bearing {fmt_course(d['bearing'])}, range "
    f"{nm(d['range'])} miles.",
    "sonar.active.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "sonar.suggest.layer": lambda d: f"Captain, sonar. {_layer_new(d)} above the layer, which lies at {d['layer']:.0f} meters. "
    f"Recommend depth {d['depth']:.0f}; below the layer we're harder to hear.",
    "sonar.layer.moved": _layer_moved,
    "sonar.suggest.layer_moved": lambda d: _layer_moved(d) + (
        f" Recommend depth {d['depth']:.0f}, that puts us back below it." if d["above"] else
        f" We hear the ships less well. Recommend depth {d['depth']:.0f}, that puts us back above it."),
    "sonar.layer.go": lambda d: f"The layer lies at {d['layer']:.0f} meters. {d['depth']:.0f} meters takes us below it.",
    "sonar.layer.already": lambda d: f"The layer lies at {d['layer']:.0f} meters. "
    + (f"We're already on our way down to {d['depth']:.0f}, below it." if d["down"] else
       f"We're already below it, ordered depth {d['depth']:.0f}."),
    "sonar.layer.refused": _layer_refused,
    "sonar.suggest.depth_change": lambda d: f"Captain, sonar. Recommend changing depth to {d['depth']:.0f} meters, "
    + ("so the charges are set for the wrong depth!" if d.get("cause") == "charges" else "so they lose the echo!"),
    "sonar.suggest.slow": lambda d: f"Captain, sonar. We're hearing poorly at {d['speed']:.0f} knots. Recommend speed 4.",
    # bandet (recording.py)
    "sonar.record.start": lambda d: f"Captain, sonar. The tape recorder is running on {d['designation']}, the Polaris "
    f"boat. We need {d['minutes']} minutes of good sound.",
    "sonar.record.half": lambda d: f"Half the recording of {d['designation']} is on tape, {minutes(d['left'])} to go.",
    "sonar.record.weak": lambda d: f"Captain, sonar. {d['designation']} is too weak for the recorder. "
    f"{cap(minutes(d['minutes']))} of {d['need']} on tape. We have to get closer, or let it come to us.",
    "sonar.suggest.record_up": lambda d: f"Captain, sonar. Below the layer {d['designation']} is too weak for the "
    f"recorder. Recommend depth {d['depth']}, above the layer.",
    "sonar.suggest.record_close": _record_close,
    "sonar.record.outrun": lambda d: f"Captain, sonar. {d['designation']} is too weak for the recorder, and plot has it on "
    f"course {fmt_course(d['target_course'])} at {d['target_speed']} knots, away from us: we can't catch it without "
    "cavitating. The recording will have to wait until it turns or comes back.",
    "sonar.record.done": lambda d: f"Captain, sonar! The recording of {d['designation']} is complete: "
    f"{minutes(d['minutes'])} of good sound, the screw and the machinery are clear.",
    # akterut (baffles.py)
    "sonar.suggest.clear_baffles": lambda d: f"Captain, sonar. We've held a steady course for {d['minutes']} minutes and "
    "hear nothing astern, where our own hull and screw mask the sound. Recommend course "
    f"{fmt_course(d['course'])} and speed {d['speed']} for a while, to listen in our wake.",
    "sonar.baffles.clear": lambda d: "Captain, sonar. Baffles clear, nothing in our wake."
    + (f" Recommend course {fmt_course(d['course'])}{' again' if d.get('calm') else ''} and speed {d['speed']}{'' if d.get('calm') else ' again'}." if d.get("course") is not None else
       f" Recommend speed {d['speed']}{'' if d.get('calm') else ' again'}." if d.get("speed") is not None else ""),
    "sonar.baffles.speed": lambda d: "Captain, sonar. We've finished listening astern. Recommend "
    f"speed {d['speed']}{'' if d.get('calm') else ' again'}.",
    "sonar.suggest.astern_lost": lambda d: f"Captain, sonar. {d['designation']} is in the baffles now, "
    f"{'by the plot on' if d.get('solution') else 'last bearing'} {fmt_course(d['bearing'])}, where the hull and the screw "
    f"mask it. Recommend course {fmt_course(d['course'])}, and we'll hear it again.",
}
