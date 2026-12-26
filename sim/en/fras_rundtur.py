"""Rundturen, kajen och genomgången på engelska (`sim/stations/harbor_officer.py`).

Orderna inom `…` är de engelska som går att skriva (`ord_order.py`)."""
from __future__ import annotations

from typing import Any

from ..crisis_story import FOXTROTS
from .. import overfart
from ..russian import ru
from ..stations.harbor_officer import DEPART_ORDER
from . import tr

VIEW = {"översikt": "the control room", "sjökort": "the chart", "sonar": "sonar", "ubåt": "the boat",
        "utsikt": "the lookout", "hytt": "the cabin", "logg": "the logbook"}
STOP = {
    "översikt": "This is the control room. The instruments at the top, the contacts and the situation in the middle, and "
                "at the bottom the log with everything we say. Tab takes you to the next panel.",
    "sjökort": "The chart. Our position is the DR, what the navigator has worked out; the ring around it shows how "
               "doubtful it is.",
    "sonar": "Sonar. The waterfall shows the bearings we hear over time.",
    "ubåt": "The boat: the tanks, the tubes, the compartments and the depth profile.",
    "utsikt": "The lookout: the bridge when we're up, the periscope view when we're down.",
    "hytt": "Your cabin. Say `starpom has the conn` when you want to rest; I'll call if anything happens. "
            "`I have the conn` takes you back.",
    "logg": "The logbook: everything that has been said, and every signal. PageUp and PageDown turn the pages.",
}
_NAV = "Navigator, {name}. I steer by `course`, `speed` and `depth` and work out our position. "
CREW = {
    ("officer", "översikt"): "Officer of the watch, {name}. I keep the watch together and speak up if there's danger. "
                             "`situation` gives you everything in brief.",
    ("engineer", "översikt"): "Engine room, {name}. The reactor, the turbine and the quiet creep motor are mine. "
                              "`engine room` gives you the engineering report.",
    ("navigator", "sjökort"): _NAV + "`fix` corrects it against the landmarks.",
    ("sonar", "sonar"): "Sonar, {name}. I hear them before we see them, but only the bearing. A quiet boat hears best.",
    ("plot", "sonar"): "Plot, {name}. From the bearings we work out range, course and speed. `plot` shows the contacts, "
                       "`S-1` one of them.",
    ("trim", "ubåt"): "Trim, {name}. I hold the boat at the depth you order.",
    ("torpedo", "ubåt"): "Torpedo room, {name}. We carry only exercise torpedoes on the sea trial. `torpedo room` tells "
                         "you what's in the tubes; firing is always your order.",
    ("officer", "utsikt"): "The lookout answers to me. `periscope` gives one sweep around the horizon.",
    ("starpom", "hytt"): "This is my job: I have the conn while you sleep. `status report` gives you the situation over "
                         "the telephone.",
    ("radio", "logg"): "Radio, {name}. The staff's signals end up here. On patrol `radio` tells you when the staff "
                       "transmits next; on the sea trial there's silence.",
}
CREW_SEA = {
    ("navigator", "sjökort", "hav"): _NAV + "`fix` at periscope depth corrects it.",
    ("navigator", "sjökort", "is"): _NAV + "`ice sounding` tells you how thick the ice is above us.",
    ("torpedo", "ubåt", "hav"): "Torpedo room, {name}. `torpedo room` tells you what's in the tubes; firing is always your "
                                "order.",
    ("officer", "utsikt", "hav"): "The lookout answers to me. At periscope depth `periscope` gives one sweep around the "
                                  "horizon.",
    ("officer", "utsikt", "is"): "The lookout answers to me. Here the ice is over us: we use the periscope only in an "
                                 "opening.",
    ("radio", "logg", "hav"): "Radio, {name}. The staff's signals end up here. `radio` tells you when the staff transmits "
                              "next.",
}
TRY = {
    "position": "Try asking where we are.",
    "trim": "Try asking the trim operator.",
    "maskin": "Try asking the engine room.",
    "fix": "Try a fix; from the bridge the navigator takes it on the landmarks.",
    "plott": "Try asking the plot.",
    "djup 30": "Try a depth order. At the pier it is only prepared.",
    "periskop": "Try the periscope.",
    "lägesrapport": "Try asking for the status report.",
    "radio": "Try asking the radio room.",
}
# samma ordning som `crisis_story.FACTS`
FACTS = (
    "Since this summer our ships have been carrying troops and equipment to Cuba, Operation Anadyr",
    "On 22 October the President of the United States declared that the missiles in Cuba have been discovered and that the "
    "island is being placed under quarantine",
    "Since 24 October American warships have been stopping ships bound for Cuba",
    "On 27 October an American reconnaissance aircraft was shot down over Cuba",
)


def _crew(d: dict[str, Any]) -> str:
    sea, key = d.get("sea"), (d["role"], d["view"])
    text = CREW_SEA.get((*key, sea)) or CREW_SEA.get((*key, "hav")) if sea else None
    return (text or CREW[key]).format(name=tr(d["name"]))


def _dated(day: int | None) -> str:
    if not day:
        return "October 1962"
    return f"{day} October" if day <= 31 else f"{day - 31} November"


def _facts(d: dict[str, Any]) -> str:
    return " ".join(FACTS[i] + "." for i in d["facts"])


def _quay(d: dict[str, Any]) -> str:
    ours = "we are one of them" if d["boat"] in FOXTROTS else "we follow them"
    return (f"Captain, starpom. Briefing at the pier, {_dated(d['day'])}. {_facts(d)} Four of the fleet's boats, "
            f"{', '.join(FOXTROTS[:-1])} and {FOXTROTS[-1]}, have been picked to go to Cuba; {ours}. "
            "First a sea trial as ordered: out through the inlet on the surface, a dive outside the mouth, a fix, test "
            "depth and contact with our patrol vessel. After that the Norwegian Sea is waiting, and the passage to the "
            "Caribbean.")


def _patrol(d: dict[str, Any]) -> str:
    war = "The order says war." if d["at_war"] else "The order says peace: weapons only in self-defense."
    to = d.get("onward")
    what = ("The patrol is over: the staff has called us home." if to == "hem" else
            f"The patrol here is over: the staff is sending us on to {tr(overfart.AREA_NAMES[to])}." if to else
            "The staff is trying to reach us on the radio: new orders are coming shortly." if d.get("orders") else
            f"We patrol {tr(d['area'])} until the staff calls us home.")
    return (f"Captain, starpom. Briefing{'' if to else ' before the patrol'}, {_dated(d['day'])}. {_facts(d)} {war} "
            f"{'Nuclear weapons may not be used. ' if d['no_nuclear'] else ''}{what}")


PHRASES = {
    "tour.offer": lambda d: ("Captain, starpom. " if d.get("met") else f"{ru('Zdravija zjelaju')}, Captain. Welcome aboard {d['boat']}. I'm your starpom. ")
    + ("Shall I show you around the boat? If anything happens we'll break off. Answer yes or no; `tour` will start it "
       "later too." if d.get("sea") else
       "We're lying at the pier in Polyarny. Shall I show you around the boat before we put to sea? Answer yes, or no to "
       "go straight to the order."),
    "tour.stop": lambda d: f"{STOP[d['view']]} (The tour, {d['n']} of {d['of']}.)",
    "tour.crew": _crew,
    "tour.try": lambda d: f"{TRY[d['try']]} Say yes, or type the order yourself.",
    "tour.next": lambda d: f"Shall we go on to {VIEW[d['next']]}, Captain? `end tour` breaks it off." if d["next"] else
    "That was everything, Captain. Are you done with the tour?",
    "tour.done": lambda d: "That's the boat, Captain. Type `help` when you want to see all the orders, and `tour` if you "
    "want to go around again.",
    "tour.ended": lambda d: "Understood, we'll break off the tour. Type `tour` if you want to take it later"
    + ("." if d.get("sea") else ", while we're lying here."),
    "tour.interrupted": lambda d: "Captain, we're breaking off the tour. `tour` starts it again when things are quiet.",
    "tour.none": lambda d: "Captain, there's no tour under way. Type `tour` and we'll begin.",
    "tour.not_now": lambda d: "Captain, we're in the middle of the handling trials. We'll take the tour after them; "
    "`end handling trials` ends the trials." if d.get("trial") else
    "Captain, not now, we have other things to do. We'll take the tour when things are quiet.",
    "harbor.prepared": lambda d: f"{ru('Jest')}. Depth {d['depth']} meters is prepared: the planes and the tanks have been "
    "tested. We're lying at the pier, so we'll dive only on a new order outside the inlet.",
    "harbor.at_quay": lambda d: f"Captain, we're moored at the pier. First we cast off: {tr(DEPART_ORDER)}.",
    "harbor.cast_off": lambda d: "All lines off. We're leaving Polyarny.",
    "harbor.suggest.depart": lambda d: "Captain, starpom. The boat is ready for sea. I recommend we cast off and follow "
    "the fairway out at 8 knots.",
    "harbor.suggest.speed": lambda d: "Captain, starpom. The course out is laid, but we're lying still. I recommend 8 "
    "knots, and we'll let go the lines.",
    "brief.quay": _quay,
    "brief.patrol": _patrol,
}
