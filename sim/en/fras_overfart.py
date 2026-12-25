"""Överfarten, fraktfartygen, övningen och manöverprovet på engelska (`sim/stations/passage.py`, `freighter.py`,
`training.py`, `maneuver_trial.py`)."""
from __future__ import annotations

from .. import overfart
from ..overfart import DEEP, FAST, leg
from ..stations import maneuver_trial as M
from ..stations.maneuver_trial import _shallow
from ..stations.training import LISTEN_DEPTH, PD_SPEED
from . import tr
from .fras_allmant import cap
from .tal import fmt_course, knots, minutes, nm

OOW = "Captain, officer of the watch."
UWT = "Sonar: the patrol vessel on the underwater telephone."


# --- överfarten -----------------------------------------------------------------------
def _area(key: str) -> str:
    return tr(overfart.AREA_NAMES[key])


def _refused(d: dict) -> str:
    match d["why"]:
        case "order":
            return ("Captain, we have no orders for another area. The staff gives it, or you request it: "
                    "`request norwegian sea`.")
        case "far":
            return (f"Captain, we haven't reached {tr(d['edge'])} yet. It's {nm(d['dist'])} miles off, course "
                    f"{fmt_course(d['course'])}.")
        case "shallow":
            return "Captain, we leave the area submerged. Dive first."
        case "torpedo":
            return "Captain, not with a torpedo in the water."
    return "Captain, they have us. We must shake them off before we go, or they'll follow us."


def _leaving(d: dict) -> str:
    how = {DEEP: " We go through the passage deep and slow.", FAST: " We go through the passage fast."}.get(d["mode"], "")
    if d.get("gate"):
        how = f" I'll call you at {_area(d['gate'])}."
    start = "Captain, starpom. The staff is relocating us." if d.get("moved") else "Understood, Captain."
    return (f"{start} We're leaving the area for {_area(d['to'])}.{how} I'll take the conn, go and get some rest.")


def _pass_in(d: dict) -> str:
    return (f"Captain, starpom. Status report. We've reached {_area(d['area'])}, at 80 meters. "
            + ("We had to wait at the edge until the staff let us in. " if d["waited"] else "")
            + f"We're to go through to {_area(d['to'])}, out at {tr(d['edge'])}, {nm(d['dist'])} miles from here. The enemy may "
            "have hydrophones across the passage about halfway, but the staff isn't certain.")


def _passed(d: dict) -> str:
    parts = [f"Captain, starpom. Status report. We're through {_area(d['gate'])}, and the passage"
             + (f" from {_area(d['from'])}" if d["from"] else "") + " is complete."]
    parts.append(("They hunted us in there, probably because they heard our speed: assume they know we're coming." if d.get("loud") else
                  "They hunted us in there: assume they know we're coming.") if d["heard"] else
                 "We've seen no sign that anyone heard us.")
    if d["renamed"]:
        parts.append(f"The staff has given us a new number: we are {d['boat']}, since there is already a {d['renamed']} here.")
    if d["waited"]:
        parts.append("We had to wait at the edge until the staff let us in.")
    parts.append(f"We're in {_area(d['to'])}, at the edge, at 80 meters."
                 + (f" From there we go on to {_area(d['bound'])}." if d["bound"] else ""))
    return " ".join(parts)


def _arrived(d: dict) -> str:
    parts = [f"Captain, starpom. Status report. The passage from {_area(d['from'])} is complete."]
    if d["mode"] is not None:
        how = "deep and slow" if d["mode"] == DEEP else "fast"
        parts.append(f"We went {how} through {tr(leg(d['from'], d['to']).gate.name)}.")
    if d["heard"]:
        parts.append("Sonar heard pings and a submarine's propeller behind us on the way: assume they know we're coming, "
                     "and that someone is astern of us.")
    else:
        parts.append("We've seen no sign that anyone heard us.")
    if d["armed"]:
        parts.append("The war-shot torpedoes are aboard from the depot ship, and all tubes are loaded.")
    if d["renamed"]:
        parts.append(f"The staff has given us a new number: we are {d['boat']}, as there's already a {d['renamed']} "
        "here.")
    if d["waited"]:
        parts.append("We had to wait at the edge until the staff let us in.")
    parts.append(f"We're in {_area(d['to'])}, at the edge, at 80 meters."
                 + (f" From there we go on toward {_area(d['bound'])}." if d["bound"] else ""))
    return " ".join(parts)


def _rebuilt(d: dict) -> str:
    day = d["day"]
    date = f"{day} October" if day <= 31 else f"{day - 31} November"
    return (f"Captain, starpom. The staff has moved us while you were away. It is {date}."
            + (f" We have a new number: we are {d['boat']}, as there's already a "
            f"{d['renamed']}." if d["renamed"] else ""))


PASSAGE = {
    "passage.refused": _refused,
    "passage.ask": lambda d: "Captain, starpom. The passage is watched. Deep and slow, or fast? Deep, we're harder to hear. "
    "I recommend deep and slow: yes means that, no means fast.",
    "passage.leaving": _leaving,
    "passage.arrived": _arrived,
    "passage.rebuilt": _rebuilt,
    "passage.suggest.course": lambda d: f"Captain, navigator. {'Back on our track. ' if d.get('back') else ''}The way to {_area(d['to'])} goes out at {tr(d['edge'])}, "
    f"{nm(d['dist'])} miles off. Recommend course {fmt_course(d['course'])}"
    + (f", speed {d['speed']} knots." if d["speed"] else "."),
    "passage.suggest.dive": lambda d: f"Captain, navigator. We're at the edge toward {_area(d['to'])} but have to go out "
    f"submerged. Recommend depth {d['depth']} meters.",
    "passage.suggest.go": lambda d: f"Captain, navigator. We've reached {tr(d['edge'])}. Recommend we begin the passage "
    f"to {_area(d['to'])}.",
    # passen (V4) och krisen dag för dag (E3)
    "passage.pass_in": _pass_in,
    "passage.passed": _passed,
    "passage.speed_heard": lambda d: f"Captain, starpom. It was probably our speed they heard: we've been making {d['speed']} knots. "
    + ("Keep the speed down, go deep and change course, and they'll lose us." if d.get("slowed") else
       "Slow down, go deep and change course, and they'll lose us."),
    "passage.suggest.quiet": lambda d: "Captain, starpom. Deep and slow through the passage we're hardest to hear. Recommend "
    f"creep motor, depth {d['depth']} meters, speed {d['speed']} knots.",
    "passage.gap": lambda d: f"Captain, navigator. As we're going now, the merchant {d['contact']} is close to us when we cross "
    f"the position of the hydrophone line, in {d['mins']} minutes. The judgment is {tr(d['quality'])}. If we hold this speed we're "
    "lost in its noise.",
    "passage.suggest.gap": lambda d: f"Captain, navigator. If we make {d['speed']} knots, the merchant {d['contact']} is close to us "
    f"when we cross the position of the hydrophone line, in {d['mins']} minutes: then we're lost in its noise. The judgment is "
    f"{tr(d['quality'])}. Recommend speed {d['speed']} knots.",
    "passage.suggest.on": lambda d: "Captain, navigator. We're past the position of the hydrophone line. "
    f"Recommend speed {d['speed']} knots; that gets us out of the passage sooner.",
    "passage.suggest.ridge": lambda d: f"Captain, navigator. A ridge lies across our track: the chart shows {d['shoal']:.0f} meters "
    f"at the shallowest, {nm(d['dist'])} miles ahead. Recommend depth {d['depth']} meters over the whole ridge.",
    "passage.suggest.deep": lambda d: "Captain, navigator. The chart shows deep water again. "
    f"Recommend depth {d['depth']} meters, where we're hardest to hear.",
    "crisis.relief": lambda d: "Captain, starpom. So there will be no war. The men are singing in the forward compartment, and I'm "
    "letting them. We're going home.",
    "crisis.relief_quiet": lambda d: "Captain, starpom. So there will be no war. But they're still searching for us. I'll pass the "
    "word quietly through the compartments.",
    "crisis.war": lambda d: "Captain, starpom. It's war. I've told the crew, and no one said a word. From now on they shoot to "
    "sink us.",
}


# --- fraktfartygen och jagarna --------------------------------------------------------
FREIGHTER = {
    "off.flag": lambda d: f"Periscope: {d['designation']} is " + (
        "flying the Soviet flag. One of the freighters for Cuba." if d["soviet"] else
        "not flying the Soviet flag. Not the ship we're looking for."),
    "off.photo.ship": lambda d: f"Photographs taken of {d['designation']}, Captain, at about {nm(d['range'])} miles. "
    + ("Soviet freighter" if d["soviet"] else "No Soviet flag") + (f", {d['ship']} on the bow" if d.get("ship") else "")
    + f". Picture quality is {tr(d['quality'])}. Down periscope.",
    "off.photo.first": lambda d: f"Photographs taken of {d['designation']}, Captain, at about {nm(d['range'])} miles. It's a merchant ship. "
    f"Picture quality is {tr(d['quality'])}. Down periscope.",
    "off.photo.ship_nothing": lambda d: "Captain, the pictures show no ship that can be recognized. "
    + ("We have to get closer." if d["day"] else "In the dark we have to be close."),
    "off.freight.gone": lambda d: f"{OOW} The freighter is drawing away from us, about {nm(d['range'])} miles off, bearing "
    f"{fmt_course(d['bearing'])}. We can't catch it.",
    "off.freight.lost": lambda d: f"{OOW} The staff's position for the freighter is too old, and we don't have it on the plot. We no longer know where it is.",
    "off.suggest.freight_slow": lambda d: f"{OOW} We can't catch the freighter. Recommend speed {d['speed']}, so we hear better if another one comes.",
    "off.suggest.freight_course": lambda d: f"{OOW} The freighter "
    + (f"is {d['designation']}," if d.get("designation") else "should be")
    + f" about {nm(d['range'])} miles off, bearing {fmt_course(d['bearing'])}. Recommend course "
    f"{fmt_course(d['course'])}, speed {d['speed']}, to {'catch' if d['speed'] > 9 else 'meet'} it.",
    "off.suggest.freight_up": lambda d: f"{OOW} The freighter should be about {nm(d['range'])} miles off. Recommend "
    "periscope depth for a look.",
    "off.suggest.freight_look": lambda d: f"{OOW} Recommend a look for the freighter"
    + (f", {d['designation']}." if d.get("designation") else "."),
    "off.suggest.freight_photo": lambda d: f"{OOW} {d['designation']} is the Soviet freighter, about {nm(d['range'])} "
    f"miles off, close enough for a {tr(d['quality'])} picture. Recommend photographing it.",
    "off.suggest.evade": lambda d: f"{OOW} The destroyers are expected on bearing {fmt_course(d['bearing'])}, about "
    f"{nm(d['range'])} miles off" + (f", and on bearing {fmt_course(d['bearing2'])}, about {nm(d['range2'])} miles off"
                                     if "bearing2" in d else "")
    + f". Recommend we slip away across their path before they get here: course {fmt_course(d['course'])}"
    + (f", depth {d['depth']}" if d.get("depth") else "") + f", speed {d['speed']}.",
    "off.shaken": lambda d: f"{OOW} " + (f"No signs of attack for {minutes(d['minutes'])}. We've shaken them "
    "off." if d["had"]
                                         else "The destroyers haven't found us. We're clear.") + " The task is complete.",
}


# --- övningen -------------------------------------------------------------------------
def _partner(d: dict) -> str:
    head = f"{UWT} They're on course {fmt_course(d['course'])}, {d['speed']} knots, {nm(d['range'])} miles from us."
    if d.get("designation") is None:
        return head
    ok = d["d_course"] < 20 and d["d_speed"] < 4 and d["d_pos"] < max(0.5, 0.3 * d["range"])
    off = (f"course by {d['d_course']:.0f}°, speed by {knots(d['d_speed'])} and position by {nm(d['d_pos'])} miles.")
    return head + (f" Plot's solution on {d['designation']} fits: off in {off}" if ok else
                   f" Plot's solution on {d['designation']} was wrong: off in {off} More and larger turns give a better "
                   "range.")


def _torpedo_brief(d: dict) -> str:
    n = d["tubes"]
    target = d["designation"] or "the patrol vessel"
    tubes = ("We load" if not n else f"Tube {n[0]} holds" if len(n) == 1 else "Tubes " + " and ".join(str(t) for t in n))
    return (f"{OOW} Next exercise: an exercise torpedo at the patrol vessel. {tubes} "
            + ("hold exercise torpedoes without a warhead; they run" if len(n) > 1 else "an exercise torpedo without a warhead; it runs")
            + " at 12 meters, under the keel. "
            + (f"Plot's solution on {target} is good. " if d["good"] else
               f"Wait until plot's solution on {target} is good. ")
            + f"You give the order yourself: fire tube {n[0] if n else 1} at {target}"
            + (f", or both: salvo {target}." if len(n) > 1 else "."))


def _torpedo_result(d: dict) -> str:
    if not d:
        return "Sonar: the patrol vessel doesn't answer on the underwater telephone about the torpedo."
    if d["hit"]:
        return f"{UWT} The torpedo passed under the keel. A hit!"
    if d["seen"]:
        return f"{UWT} The torpedo passed {d['miss_m']} meters from the hull. A miss."
    return f"{UWT} They never saw the torpedo. A miss."


def _step_done(d: dict) -> str:
    if d["step"] == "torped":
        return "Torpedo exercise complete." if d.get("fired") else \
            "No exercise torpedo fired; we're skipping the torpedo exercise."
    if d["step"] == "lyssna":
        if d.get("designation") is None:
            return "Listening exercise broken off: plot got no good solution on the patrol vessel."
        return (f"Listening exercise complete. Plot has {d['designation']}, the patrol vessel, at {nm(d['range'])} "
        f"miles, course {fmt_course(d['course'])}, speed {knots(d['speed'])}, solution {tr(d['quality'])}.")
    if d["step"] == "provdjup":
        return (f"Test depth, {d['depth']} meters. "
                + ("Leaks, pumping under way!" if d["leak"] else "Compartments report: no leaks."))
    return f"Exercise complete: {tr(d['name'])}." + ("" if d["last"] else " Next one in half a minute.")


TRAINING = {
    "train.suggest.dyk": lambda d: f"{OOW} We're clear of the inlet. First exercise: diving. The bridge is cleared and "
    "the hatch shut, then we go to periscope depth and trim the boat. "
    f"We slow to {PD_SPEED} knots, or the propeller cavitates and the periscope vibrates.",
    "train.suggest.svep": lambda d: f"{OOW} Next exercise: periscope sweep. "
    + (f"Speed {d['slow']} first, then the periscope up" if d.get("slow") else "Periscope up")
    + " and once around the horizon. The picture shows in the periscope view.",
    "train.suggest.fix": lambda d: f"{OOW} Next exercise: a fix through the periscope. The navigator takes bearings on "
    "landmarks on the coast and corrects the DR.",
    "train.suggest.framme": lambda d: f"{OOW} We're in the exercise area. Recommend speed 4, to keep us inside the area "
    "during the exercises.",
    "train.suggest.djup100": lambda d: f"{OOW} Next exercise: depth 100 meters."
    + (f" We pass the layer at about {d['layer']:.0f} meters; below it surface ships hear us less well, and we them."
       if d.get("layer") else ""),
    "train.suggest.provdjup": lambda d: f"{OOW} Next exercise: test depth, {d['depth']} meters. The hull will creak. The "
    "compartments report any leaks.",
    "train.suggest.area": lambda d: f"{OOW} We're outside the exercise area, {nm(d['range'])} miles off. Recommend "
    f"course for {tr(d['name'])} before the next exercise.",
    "train.suggest.deeper": lambda d: f"{OOW} Only {d['depth']:.0f} meters here by the chart, too shallow for test "
    f"depth. {cap(tr(d['name']))} lies {nm(d['range'])} miles off. Recommend course for {tr(d['name'])}.",
    "train.suggest.smyg": lambda d: f"{OOW} Next exercise: the creep motor. The turbine is uncoupled and we go on the "
    "electric motor, 5 knots at most, but much quieter.",
    "train.suggest.pd": lambda d: f"{OOW} Last exercise: surfacing. First up to periscope depth and a look around, so "
    "we don't come up under a ship.",
    "train.suggest.look": lambda d: f"{OOW} Before surfacing: a periscope sweep, to see that the surface is clear.",
    "train.wait_ship": lambda d: f"{OOW} {d['designation']} is only {nm(d['range'])} miles off. We'll wait to surface "
    "until it has passed.",
    "train.suggest.lyssna": lambda d: f"{OOW} Next exercise: listening. The patrol vessel is moving in the area. We go "
    f"up to {LISTEN_DEPTH} meters, above the layer, and listen. Plot works out range, course and speed from the bearings; "
    "for that we have to turn, and plot recommends when.",
    "train.suggest.upp": lambda d: f"{OOW} The surface is clear. Up to the surface: we blow ballast, and the bridge is "
    "manned again.",
    "train.step.done": _step_done,
    "train.partner": _partner,
    "train.torpedo.brief": _torpedo_brief,
    "train.torpedo.result": _torpedo_result,
    "train.partner.none": lambda d: "Sonar: we can't reach the patrol vessel on the underwater telephone.",
    "train.done": lambda d: f"Captain, the {'sea trial' if d.get('trial') else 'exercise program'} is complete in "
    f"{minutes(d['minutes'])}: {', '.join(tr(s) for s in d['steps'])}. I'll report to the staff.",
}


# --- manöverprovet --------------------------------------------------------------------
def _trial_step(d: dict) -> str:
    return f"{tr(M.TOO_SHALLOW if _shallow(d) else M.STEP_TEXT[d['step']])} (Handling trials, {d['n']} of {d['of']}.)"


TRIAL = {
    "trial.offer": lambda d: "Captain, starpom. Shall we run handling trials where we are? One step at a time, for "
    "about ten minutes, while the patrol goes on as usual. Answer yes or no; `handling trials` starts them later as well.",
    "trial.start": lambda d: f"Handling trials, {d['n']} steps. I'll give you the order for each: answer yes, or type it "
    "yourself. `no` skips a step, `end handling trials` ends them.",
    "trial.step": _trial_step,
    "trial.done": lambda d: "Handling trials complete, Captain. The boat answers as she should, and she's yours.",
    "trial.ended": lambda d: "Understood, handling trials ended. Type `handling trials` when you want to run them again.",
    "trial.another_time": lambda d: "We'll run the trials another time, Captain.",
    "trial.none": lambda d: "Captain, no handling trials under way. Type `handling trials` and we'll begin.",
    "trial.refused": lambda d: f"Captain, {tr(M.WHY[d['why']])}.",
}

PHRASES = {**PASSAGE, **FREIGHTER, **TRAINING, **TRIAL}
