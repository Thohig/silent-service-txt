"""Navigatörens fraser på engelska (`sim/stations/navigation/phrases.py`)."""
from __future__ import annotations

from ..icemap import OPEN_M
from ..moteskurs import AREA, AWAY, LATE, NEAR
from ..orders import UNREADABLE
from ..russian import ru
from ..stations.navigation.common import WAIT_SIDE_NM
from . import tr
from .fras_allmant import cap
from .tal import fmt_course, kn, knots, nm, plural

BOTTOM = {"lera": "mud", "sand": "sand", "klippa": "rock"}
_LEVEL = {"sakta": ("Malyj nazad", "slow astern"), "halv": ("Srednij nazad", "half astern"),
          "full": ("Polnyj nazad", "full astern")}


def _minutes(m: float) -> str:
    return plural(max(1, round(m)), "minute")


def _way(d: dict) -> str:
    at = f"At {knots(d['speed'])} we "
    edge = "" if not d.get("edge") else f" inside {tr(d['area'])}" if d["edge"] == AREA else " before the patrol ends"
    if d["way"] == LATE:
        return at + "get closer, but it takes more than twelve hours."
    if d["way"] == AWAY:
        return at + (f"can't reach it{edge}, and get no closer than now." if edge else "can't catch it: the target is drawing away from us.")
    if d["way"] == NEAR:
        return at + f"won't get there{edge}, but pass {nm(d['nearest'])} miles from it at the closest, in {_minutes(d['minutes'])}."
    return at + f"meet it in {_minutes(d['minutes'])}."


def _side(d: dict) -> str:
    return "starboard" if d["side"] > 0 else "port"


def _what(d: dict) -> str:
    return "the convoy" if d["what"] == "konvojen" else d["designation"]


def _path(d: dict) -> str:
    whose = "the convoy's" if d["what"] == "konvojen" else "its"
    c = fmt_course(d["target_course"])
    if d["basis"] == "base":
        return f"{whose} base course {c}"
    if d["basis"] == "leg":
        return f"{whose} present leg {c} (base course not known)"
    return f"{whose} course {c}"


def _waits(d: dict) -> str:
    """Besättningens råd för skottet får vänta: på vad."""
    if not d.get("waits"):
        return ""
    why = {"hunted": "they're hunting us", "torpedo": "we have a torpedo in the water", "doors": "they're making ready to fire"}.get(
        d["waits"], "we're holding to the evasive maneuver")
    return f" For the shot we need {tr(d['advice'])}, but that has to wait: {why}."


_FIX_WHY = {"shoal": "We're closing shoal water and have to know where we are. ", "blind": "We've run a long time without a fix. "}


def _speed_ack(d: dict) -> str:
    loud = " Reversing the engine carries a long way." if d.get("loud") else ""
    if d.get("astern"):
        if d.get("level"):
            word, en = _LEVEL[d["level"]]
            txt = f"{ru('Jest')}, {ru(word)}, {en}, {knots(d['speed'])}."
        else:
            txt = f"{ru('Jest')}, engine astern, {knots(d['speed'])}."
        if d.get("from_ahead"):
            txt += f" Engine reversing, braking from {knots(d['from_ahead'])} ahead."
        return txt + loud
    if d["speed"] == 0:
        return f"{ru('Jest')}, all stop."
    txt = f"{ru('Jest')}, speed {knots(d['speed'])}."
    if d.get("from_astern"):
        txt += " Engine reversing to ahead."
    return txt + loud


def _limit(d: dict) -> str:
    match d["what"]:
        case "speed":
            return f"Captain, best speed right now is {knots(d['limit'])}."
        case "astern" if d["limit"] <= 0:
            return "Captain, the engine can't go astern now, we have no power."
        case "astern":
            return f"Captain, best speed astern right now is {knots(d['limit'])}."
        case "astern_zero":
            return "Captain, astern at zero knots is all stop. Say astern and the speed, or all stop."
    return f"Captain, maximum depth is {d['limit']:.0f} meters."


def _lights(names: list[str]) -> str:
    names = [tr(n) for n in names]
    if len(names) == 1:
        return (f"Only {names[0]} in sight. Bearing, and range from the dip of the horizon; "
                "not as good as a cross bearing. Under a minute.")
    return f"Taking a fix on the lights {', '.join(names[:-1])} and {names[-1]}, under a minute."


def _where(d: dict) -> str:
    dist = d.get("shoal_nm") or 0.0
    return "here" if dist < 0.2 else f"{nm(dist)} miles ahead"


def _name(s: str) -> str:
    return s.upper() if s.lower().startswith("s-") else tr(s)


def _bottom(d: dict) -> str:
    return "land" if d["shoal"] <= 0 else f"{d['shoal']:.0f} meters"


def _shoal(d: dict, ahead: str = "ahead") -> str:
    """Land eller grunt vatten enligt kortet, och var."""
    return (("Land" if d["shoal"] <= 0 else f"Only {d['shoal']:.0f} meters of water")
            + (" here by the chart" if d["dist"] < 0.15 else f" within {nm(d['dist'])} miles {ahead}"))


def _opening(d: dict) -> str:
    return (f"Opening {d['no']} bears {fmt_course(d['bearing'])}, about {d['range']} meters, "
            f"{d['length']} meters long, {tr(d['kind'])}.")


def _depth_ack(d: dict) -> str:
    txt = f"{ru('Jest')}, up to the surface." if d["depth"] == 0 else f"{ru('Jest')}, depth {d['depth']:.0f} meters."
    if d.get("steep"):
        txt += " Steep angle."
    if d.get("below_test"):
        txt += " That is below test depth, Captain."
    if d.get("ice_ceiling"):
        txt += f" There's ice overhead, Captain; we won't get above about {d['ice_ceiling']:.0f} meters."
    elif d.get("ice_masts"):
        txt += " There's ice overhead, Captain; the masts can't go up here."
    if d.get("lead_slow"):
        txt += f" Slowing to {knots(d['lead_slow'])}, because of the ice keels."
    if "shoal" in d:
        txt += (f" The chart shows land {_where(d)}, Captain." if d["shoal"] <= 0 else
                f" The chart shows bottom at about {d['shoal']:.0f} meters {_where(d)}, Captain.")
    return txt


def _attack_slow(d: dict) -> str:
    slow = d.get("slow", True)
    txt = "Captain, navigator. Recommend " + ("speed 3, quiet while they come on" if slow else "")
    if d.get("fire_depth"):
        txt += (", and " if slow else "") + (f"depth {d['fire_depth']}: the torpedoes won't leave the tubes deeper than "
                                             f"{d['max_depth']} meters")
    txt += "."
    if d.get("hunted") and d.get("fire_depth"):
        txt += " They have us, so up at firing depth we are easier to hear and closer to their charges."
    return txt


def _exit(d: dict) -> str:
    txt = f"Captain, navigator. Shortest way out of {tr(d['area'])} "
    txt += (f"goes round the land, {nm(d['dist'])} miles. First leg, course {fmt_course(d['course'])}" if d.get("via") else
            f"is course {fmt_course(d['course'])}, {nm(d['dist'])} miles")
    txt += ", away from the contacts." if d.get("clear") else "."
    txt += f" Recommend course {fmt_course(d['course'])}"
    if d.get("speed"):
        txt += f", on the turbine at {d['speed']} knots." if d["speed"] > 4 else f", at {d['speed']} knots."
    else:
        txt += "."
    return txt + (f" Depth {d['depth']}, below the keels of the ice." if d.get("depth") else "")


def _fix_start(d: dict) -> str:
    if d.get("lights"):
        return _lights(d["lights"])
    if d.get("bridge"):
        return ("Taking bearings on landmarks from the bridge, half a minute." if d.get("day") else
                "Taking bearings on the lights from the bridge, under a minute.")
    if d.get("coast"):
        return ("Taking a fix on landmarks, half a minute." if d.get("day") else
                "Taking a fix on the lights, under a minute.")
    return "Taking a fix through the periscope, about two minutes."


def _ice_report(d: dict) -> str:
    if not d.get("sounded"):
        return "Ice sounder: no ice overhead."
    if d["thickness"] < OPEN_M:
        txt = "Ice sounder: open water overhead."
    else:
        ice = "new" if d["thickness"] <= 1.0 else "thick"
        txt = (f"Ice sounder: {ice} ice, about {nm(d['thickness'])} meters, overhead, underside at about "
               f"{nm(d['draft'])} meters.")
    if d.get("keel"):
        txt += f" Deepest ice keel in the last ten minutes about {d['keel']:.0f} meters."
    return txt + (f" {_opening(d['opening'])}" if d.get("opening") else " No usable opening logged.")


def _lying(d: dict) -> str:
    return " We're on the bottom, Captain, and staying there until we get speed or a new depth." if d.get("bottom") else ""


PHRASES = {
    "nav.course.ack": lambda d: f"{ru('Jest')}, course {fmt_course(d['course'])}."
    + (" We're on it." if d.get("already") and not d.get("bottom") else "") + _lying(d),
    "nav.speed.ack": _speed_ack,
    "nav.depth.ack": _depth_ack,
    "nav.settle.ack": lambda d: f"{ru('Jest')}, settling on the bottom. "
    + (f"The echo sounder gave {d['depth']:.0f} meters" if d.get("sounded") else
       f"The chart shows about {d['depth']:.0f} meters")
    + (f", {BOTTOM[d['kind']]} bottom by the chart" if d.get("kind") else "") + ". Slowing to one knot and going down.",
    "nav.settle.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "nav.settle.already": lambda d: "We're already on the bottom, Captain.",
    "nav.settle.lift": lambda d: "Lifting off the bottom" + (f", up to {d['depth']} meters." if "depth" in d else "."),
    "nav.settle.aborted": lambda d: "Breaking off the descent to the bottom"
    + (f", holding {d['depth']} meters." if "depth" in d else "."),
    "nav.settle.shoal_stop": lambda d: f"Captain, navigator! {_shoal(d, 'astern' if d['astern'] else 'ahead')}. "
    f"Stopping, and staying at {d['depth']} meters.",
    "nav.settle.not_reached": lambda d: f"Captain, we're at {d['depth']:.0f} meters and haven't found the bottom. "
    "The chart is wrong here. Recommend a sounding.",
    "nav.suggest.record_wait": lambda d: f"Captain, navigator. The Polaris boat is expected in {_minutes(d['minutes'])}. Recommend we "
    f"wait {nm(d['side'])} miles off its track at {d['depth']} meters and let it come to us. "
    f"{nm(d['range'])} miles to go, " + ("we'll make it on the creep motor." if d["quiet"] else "on the turbine, to make it in time."),
    "nav.record.arrived": lambda d: "Captain, we're at the waiting position by the Polaris boat's track, holding position at low speed. "
    + (f"It's expected in {_minutes(d['minutes'])}. " if d["minutes"] > 0 else "It's expected any minute. ")
    + f"The DR is good to {nm(d['sigma'])} miles.",
    "nav.suggest.record_ready": lambda d: "Captain, navigator. The Polaris boat will be here soon. Recommend "
    + " and ".join((["the creep motor"] if d["creep"] else []) + ([f"depth {d['depth']}"] if d["depth"] else []))
    + "; that's how sonar hears it best.",
    "nav.record.gone": lambda d: f"Captain, navigator. The Polaris boat was expected at {d['clock']} and must have gone by. "
    "We'll patrol until the staff gives a new order.",
    "nav.suggest.lights": lambda d: "Captain, navigator. We're at the place where the staff wants to know which lights are lit. Recommend "
    + ("periscope depth." if d["up"] else "a fix on them through the periscope."),
    "nav.suggest.settle": lambda d: "Captain, navigator. We're over shallow water; the chart shows "
    f"{BOTTOM[d['kind']]} at about {d['depth']:.0f} meters. Lying still on the bottom, our echo drowns in the bottom "
    "echo. Recommend settling on the bottom.",
    "nav.bfix.start": lambda d: f"{ru('Jest')}, bottom fix. {d['n']} soundings over {d['minutes']} minutes. "
    "Hold course and speed; the echo sounder can be heard.",
    "nav.bfix.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "nav.bfix.aborted": lambda d: "Bottom fix broken off, we've almost stopped.",
    "nav.bfix.done": lambda d: f"Bottom fix complete. The soundings fit the chart best {nm(d['error'])} miles toward "
    f"{fmt_course(d['bearing'])}. DR corrected, good to {nm(d['sigma'])} miles.",
    "nav.bfix.line": lambda d: "Bottom fix gives a line of position: position is held along "
    f"{fmt_course(d['bearing'])}–{fmt_course((d['bearing'] + 180) % 360)} to {nm(d['minor'])} miles, but not along the "
    f"depth contours. DR corrected {nm(d['error'])} miles toward {fmt_course(d['bearing_corr'])}, good to "
    f"{nm(d['sigma'])} miles. A fix where the bottom varies in more than one direction, at a seamount or a trench, "
    "gives position both ways.",
    "nav.bfix.mismatch": lambda d: "Bottom fix: the soundings don't match the chart here; the bottom is "
    f"{tr(d['how'])} than charted. Something is missing from the chart. DR unchanged.",
    "nav.bfix.flat": lambda d: "Bottom fix: the bottom is too flat here; the soundings say nothing about where we are. "
    "DR unchanged.",
    "nav.bfix.chart": lambda d: "Bottom fix: the soundings fit the chart, but the chart is no better than "
    f"{nm(d['accuracy'])} miles. The DR is just as good. Unchanged.",
    "nav.suggest.bfix": lambda d: f"Captain, navigator. The DR is good to {nm(d['sigma'])} miles and we can't take a fix "
    "through the periscope. The chart shows a steep bottom here. Recommend a bottom fix, nine soundings.",
    "nav.suggest.shoal": lambda d: "Captain, navigator. "
    + (f"The echo sounder showed bottom at {d['shoal']:.0f} meters here" if d.get("sounded") else
       f"The chart shows {_bottom(d)} " + ("here" if d["dist"] < 0.15 else
                                                      f"within {nm(d['dist'])} miles {'astern' if d.get('astern') else 'ahead'}"))
    + f". Recommend depth {d['depth']:.0f}.",
    "nav.follow": lambda d: f"Trailing {d['designation']} in its wake, course {fmt_course(d['course'])}"
    + (f", speed {d['speed']} knots" if d.get("speed") else ", holding our speed until the plot has a solution") + "." + _lying(d),
    "nav.follow.none": lambda d: f"Captain, we have no bearing on {d['designation']}.",
    "nav.follow.lost": lambda d: f"Captain, we've lost {d['designation']}. Breaking off the trail.",
    "nav.suggest.wait": lambda d: "Captain, navigator. The gate in the net opens only for ships. Recommend we wait "
    f"{nm(d['out'])} miles out from the net, to one side of the fairway and inside the patrol boat's screen, and listen "
    f"for a ship heading in. {nm(d['range'])} miles there, on the creep motor.",
    "nav.wait": lambda d: f"{ru('Jest')}, to the waiting position, course {fmt_course(d['course'])}, "
    f"{nm(d['range'])} miles.",
    "nav.wait.arrived": lambda d: "Captain, we're at the waiting position, holding station at low speed. The DR is good to "
    f"{nm(d['sigma'])} miles" + (", so the fairway may lie closer or farther off than we think"
                                 if d["sigma"] > WAIT_SIDE_NM else "") + ". Sonar is listening for ships heading in.",
    "nav.wait.none": lambda d: "Captain, we don't know where the net and the anchorage are, so I can't lay out a waiting "
    "position.",
    "nav.attack": lambda d: f"Attack on {_what(d)}. Firing position {nm(d['offset'])} miles to {_side(d)} of {_path(d)}. "
    f"Course {fmt_course(d['course'])}, there in {_minutes(d['minutes'])} at {knots(d['speed'])}." + _lying(d),
    "nav.attack.speed": lambda d: f"Attack on {_what(d)}. At {knots(d['speed'])} we won't make it. At {d['need']} knots "
    f"we're in firing position in {_minutes(d['minutes'])}, course {fmt_course(d['course'])}."
    + (" That takes the turbine." if d.get("turbine") else "") + _lying(d),
    "nav.suggest.attack_speed": lambda d: f"Captain, navigator. Recommend speed {d['need']} to make the firing position.",
    "nav.attack.cannot": lambda d: f"Captain, we can't make a firing position ahead of {_what(d)}; it's going "
    f"{d['target_speed']:.0f} knots away from us.",
    "nav.attack.none": lambda d: f"Captain, we have no {d['designation']} on the plot." if d.get("why") == "unknown" else
    f"Captain, plot has no solution on {d['designation']} to attack on.",
    "nav.attack.lost": lambda d: {
        "lost": f"Captain, we've lost {d['designation']} and the solution is too old to steer by. ",
        "poor": f"Captain, the solution on {d['designation']} has become too doubtful to steer by. ",
    }.get(d.get("why"), f"Captain, the solution on {d['designation']} is too old. ")
    + "No longer steering for the firing position.",
    "nav.attack.arrived": lambda d: f"Captain, we're in firing position. {cap(_what(d))} is abeam "
    f"{'now' if d.get('abeam') else 'in about ' + _minutes(d['passage_min'])}; we lie {nm(d['dist'])} miles to {_side(d)} of {_path(d)}." + _waits(d),
    "nav.attack.passed": lambda d: f"Captain, {_what(d)} has already passed us. No longer steering for the firing "
    "position.",
    "nav.suggest.attack_slow": _attack_slow,
    "nav.suggest.attack_depth": lambda d: f"Captain, navigator. We're in firing position, and {_what(d)} is abeam in about "
    f"{_minutes(d['minutes'])}. Recommend depth {d['fire_depth']}: the torpedoes won't leave the tubes deeper than "
    f"{d['max_depth']} meters.",
    "nav.suggest.attack": lambda d: f"Captain, navigator. Plot holds {'the convoy' if d.get('convoy') else d['designation']} "
    f"on course {fmt_course(d['course'])}, and we're ahead of it. Recommend we move to a firing position beside its track. "
    f"Target {d['designation']}" + (f": {tr(d['classification'])}" if d.get("classification") else "") + ".",
    "nav.steer": lambda d: f"Course {fmt_course(d['course'])} for {tr(d['name'])}, "
    + (f"{nm(d['range'])} miles, ± {nm(d['sigma'])}." if "way" not in d else
       f"now bearing {fmt_course(d['bearing'])}, {nm(d['range'])} miles, ± {nm(d['sigma'])}. "
       + ("We're stopped. " if d.get("still") else "") + _way(d)) + _lying(d),
    "nav.steer.speed": lambda d: f"Captain, navigator. Holding course {fmt_course(d['course'])}, but we don't meet {tr(d['name'])}. {_way(d)}"
    if d.get("held") else f"Captain, navigator. New course {fmt_course(d['course'])} for {tr(d['name'])}. {_way(d)}",
    "nav.suggest.task": lambda d: f"Captain, navigator. According to the staff, {tr(d['name'])} lies {nm(d['range'])} miles "
    f"off {'bearing' if 'way' in d else 'on course'} {fmt_course(d.get('bearing', d['course']))}, ± {nm(d['sigma'])}. "
    + (f"{_way({**d, 'speed': d['kn']})} " if "way" in d else "") + f"Recommend course for {tr(d['name'])}"
    + (f", on the turbine at {d['speed']} knots; that puts us there in "
       f"{round(d['range'] / d['speed'] * 60 / 10) * 10} minutes." if d.get("speed") else
       (f", {d['slow']} knots" if d.get("slow") else "") + (", so that we fall no farther behind than we must." if d.get("way") == AWAY else ".")),
    "nav.suggest.task_dive": lambda d: f"Captain, navigator. According to the staff, {tr(d['name'])} lies {nm(d['range'])} "
    f"miles off on course {fmt_course(d['course'])}. Recommend depth {d['depth']} first, below the ice keels; then we go there.",
    "nav.steer.none": lambda d: f"Captain, we have no position for {'that place' if d['name'] == UNREADABLE else _name(d['name'])}."
    + (f" We know of: {', '.join(tr(k) for k in d['known'])}." if d["known"] else ""),
    "nav.steer.bank": lambda d: f"Course {fmt_course(d['course'])} for the bank, {nm(d['range'])} miles to "
    f"{d['depth']:.0f} meters by the chart, ± {nm(d['sigma'])}." + _lying(d),
    "nav.steer.bank_here": lambda d: "Captain, we're already over the bank. The chart shows about "
    f"{d['depth']:.0f} meters here.",
    "nav.suggest.shoal_turn": lambda d: f"Captain, navigator. The chart shows {_bottom(d)} "
    + ("here" if d["dist"] < 0.15 else f"within {nm(d['dist'])} miles ahead")
    + f"; there we'd have to come up to {d['depth']:.0f} meters. Recommend course {fmt_course(d['course'])}, where it's "
    "deep enough.",
    "nav.suggest.land": lambda d: f"Captain, navigator! {_shoal(d)}. Recommend course {fmt_course(d['course'])}.",
    "nav.suggest.land_astern": lambda d: f"Captain, navigator! {_shoal(d, 'astern of us')}, and we're going astern. "
    "Recommend all stop.",
    "nav.suggest.unstick": lambda d: f"Captain, navigator. The {'stern' if d['stern'] else 'bow'} is resting "
    + ("against the ice" if d["ice"] else "against the bottom") + ". Recommend " + (f"speed {knots(d['speed'])} ahead" if d["stern"] else f"slow astern, {knots(d['speed'])}")
    + " to work us free.",
    "nav.suggest.unstuck": lambda d: "Captain, navigator. We've backed clear, the bow is free. Recommend course "
    f"{fmt_course(d['course'])}, speed {knots(d['speed'])}, away from the shoal.",
    "nav.suggest.chart_land": lambda d: "Captain, navigator! The chart shows land where the DR puts us, but we're afloat: "
    "the chart is off here, and the shore is close. Nearest charted water is on course "
    f"{fmt_course(d['course'])}, {nm(d['dist'])} miles. Recommend course {fmt_course(d['course'])}.",
    "nav.course.done": lambda d: f"Captain, steady on course {fmt_course(d['course'])}.",
    "nav.speed.done": lambda d: f"Astern {knots(d['speed'])}, Captain, we have sternway." if d.get("astern") else
    f"Making {knots(d['speed'])}.",
    "nav.speed.stopped": lambda d: "The boat is stopped, Captain. Now going astern." if d["astern"] else
    "The boat is stopped, Captain. Now going ahead.",
    "nav.depth.done": lambda d: "We're on the surface, Captain." if d["depth"] < 1 else
    f"Depth {d['depth']:.0f} meters, Captain.",
    "nav.limit": _limit,
    "nav.depth.blowing": lambda d: "Captain, the emergency blow is under way, we're going straight to the surface. New depth "
    "once we're up.",
    "nav.fairway": lambda d: f"{ru('Jest')}, following the fairway out, course {fmt_course(d['course'])}. "
    f"{plural(d['legs'], 'leg')}, {nm(d['dist'])} miles. Keeping to the starboard side." + _lying(d),
    "nav.fairway.leg": lambda d: f"Turning point in the fairway, new course {fmt_course(d['course'])}."
    + (" Last leg out." if d["legs"] == 1 else ""),
    "nav.fairway.done": lambda d: "Captain, we're clear of the fairway"
    + (f", {d['depth']:.0f} meters of water by the chart" if d.get("depth") else "")
    + (". Clear to dive here." if d.get("surfaced") else ".") + (f" {cap(tr(d['to']))} lies ahead." if d.get("to") else ""),
    "nav.fjord_dive": lambda d: "Captain, navigator! We're inside the inlet. The order forbids diving inside the mouth! "
    "Answer yes if we are to dive all the same.",
    "nav.surface_confirm": lambda d: f"Captain, navigator! Plot holds {d['designation']}, {tr(d['classification'])}"
    + (f", about {nm(d['range'])} miles off" if d.get("range") is not None else ", range unknown")
    + ". On the surface they'll see us. Answer yes if we are to go up.",
    "nav.fairway.none": lambda d: "Captain, we've already followed the fairway out." if d["done"] else
    "Captain, there's no fairway ahead of us on the chart.",
    "nav.suggest.fairway": lambda d: "Captain, navigator. I recommend we follow the fairway out"
    + (f" toward {tr(d['to'].lower())}" if d.get("to") else "")
    + ", on the starboard side. I'll take fixes from the bridge on the way.",
    "nav.suggest.fairway_to": lambda d: f"Captain, {tr(d['name'].lower())} bears {fmt_course(d['course'])}, "
    f"{nm(d['range'])} miles. Recommend course for {tr(d['name'].lower())}.",
    "nav.fix.start": _fix_start,
    "nav.fix.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "nav.fix.aborted": lambda d: "Fix broken off, " + ("the bridge is being cleared." if d.get("bridge") else
                                                       "we left periscope depth."),
    "nav.starfix.start": lambda d: ("Sextant up on the bridge" if d.get("bridge") else "Periscope sextant")
    + (", taking altitudes of the stars above the horizon, about four minutes." if d["method"] == "stjärnor" else
       ", taking altitudes of the moon and a few stars above the moonlit horizon, about four minutes."),
    "nav.starfix.refused": lambda d: f"No star fix now: {tr(d['reason'])}.",
    "nav.starfix.aborted": lambda d: "Star fix broken off, " + ("the bridge is being cleared." if d.get("bridge") else
                                                                "we went below periscope depth."),
    "nav.starfix.done": lambda d: f"Star fix complete, good to {nm(d['sigma'])} miles. DR corrected {nm(d['error'])} miles "
    f"toward {fmt_course(d['bearing'])}.",
    "nav.suggest.starfix": lambda d: f"Captain, navigator. {cap(tr(d['when']))}: horizon and stars are visible at the same "
    f"time. The DR is good to {nm(d['sigma'])} miles. Recommend a star fix.",
    "nav.fix.done": lambda d: f"Fix taken. DR corrected {nm(d['error'])} miles toward {fmt_course(d['bearing'])}.",
    "nav.position": lambda d: f"Estimated position {nm(d['x'])} miles east and {nm(d['y'])} north in the square, good to "
    f"{nm(d['sigma'])} miles. Last fix {tr(d['last_fix'])}.",
    "nav.echo": lambda d: f"Echo sounder: {d['under_keel']:.0f} meters under the keel.",
    "nav.wreck": lambda d: f"Echo sounder: an object on the bottom at {d['depth']:.0f} meters, standing about "
    f"{d['height']} meters high. A wreck. "
    + (f"The chart has a wreck here ({tr(d['what'])}): fix, good to {nm(d['sigma'])} miles." if d["charted"] else
       "It isn't on the chart."),
    "nav.suggest.wreck": lambda d: f"Captain, navigator. The chart has a wreck {nm(d['range'])} miles off on "
    f"{fmt_course(d['course'])}, at about {d['depth']:.0f} meters. Lying on the bottom beside it, our echo blends into the "
    "wreck's.",
    "nav.suggest.wreck_settle": lambda d: "Captain, navigator. We're at the wreck. Recommend settling on the bottom "
    "beside it.",
    "nav.suggest.way": lambda d: f"Captain, navigator. {'We' if d.get('halted') else "We've lifted off the bottom but"} have no way on. Recommend "
    + (f"course {fmt_course(d['course'])} and " if d.get("course") is not None else "") + f"speed {kn(d['speed'])}.",
    "nav.suggest.fix": lambda d: f"Captain, navigator. {_FIX_WHY.get(d.get('must'), '')}The DR is good to {nm(d['sigma'])} miles. Recommend a fix at "
    "periscope depth.",
    "nav.suggest.fix_now": lambda d: f"Captain, we're at periscope depth. The DR is good to {nm(d['sigma'])} miles. "
    "Recommend taking a fix now.",
    "nav.suggest.search": lambda d: "Captain, navigator. No contacts for a long time. Recommend a new search leg, course "
    f"{fmt_course(d['course'])}.",
    "nav.suggest.area": lambda d: f"Captain, we're on our way out of {tr(d.get('area', 'kvadrat 7'))}. Recommend course "
    f"{fmt_course(d['course'])}.",
    "nav.suggest.exit": _exit,
    "nav.exit.out": lambda d: f"Captain, by the DR we're clear of {tr(d['area'])}.",
    "nav.suggest.test_depth": lambda d: f"Captain, we're at {d['depth']:.0f} meters, below test depth. Recommend depth "
    f"{d.get('to', 280)}.",
    "nav.ice.report": _ice_report,
    "nav.ice.passed": lambda d: f"Ice sounder: we passed {tr(d['kind'])}, about {d['length']} meters across. Logged as opening "
    f"{d['no']}.",
    "nav.suggest.keel": lambda d: f"Captain, navigator. We're running shallow under the ice at {knots(d['speed'])}. "
    f"The ice keels can reach 40–45 meters. Recommend depth {d['depth']}.",
    "nav.suggest.ice_closing": lambda d: "Captain! The ice sounder shows thick ice overhead, the ice is drifting in over us. "
    f"Recommend depth {d['depth']}.",
    "nav.suggest.fix_vak": lambda d: f"Captain, navigator. The DR is good to {nm(d['sigma'])} miles and there's ice overhead. "
    f"{_opening(d)} Recommend going there for a fix.",
    # råken i ordern (9.5)
    "nav.suggest.lead": lambda d: "Captain, navigator. " + (
        "We're up, but too far from the position in the order for the staff's report. Recommend we go down and search for a "
        "lead closer to it" if d.get("outside") else
        "The staff wants a report from the surface, up through a lead"
        + (", and we're at the position. Recommend we search for one with the ice sounder" if d["here"] else
           f" {nm(d['range'])} miles off, course {fmt_course(d['course'])}. Recommend I take us there and search for one with "
           "the ice sounder"))
    + (f", at {d['depth']} meters." if d.get("depth") else "."),
    "nav.lead.ack": lambda d: "Understood, " + (
        "we're at the position. Searching for a lead in a widening spiral." if d["here"] else
        f"course {fmt_course(d['course'])} for the position in the order, {nm(d['range'])} miles. We search for a lead there.")
    + (" But we have to get below the ice first; I'll steer there once we're on our way down." if d.get("first") else
       f" At {d['at']:.0f} meters I'll make only {knots(d['slow'])}, because of the ice keels." if d.get("slow") else ""),
    "nav.lead.search": lambda d: "Captain, we're at the position in the order. Running a widening spiral around it, searching "
    "for a lead with the ice sounder.",
    "nav.lead.none": lambda d: "Captain, we have no orders to surface through the ice at any position. With `polynya` we go to "
    "the nearest opening we know of.",
    "nav.lead.resume": lambda d: "Captain, navigator. " + ("That lead was no good. " if d.get("tried", True) else "")
    + ("Searching on around the position." if d["here"] else "Carrying on toward the position in the order."),
    "nav.lead.late": lambda d: f"Captain, navigator. It's past {d['clock']}; the time in the order for the lead has run out. "
    "We're waiting for the next order.",
    "nav.lead.short": lambda d: "Captain, navigator. We won't reach the position in the order in time. It's "
    f"{nm(d['range'])} miles off; at {knots(d['speed'])} we need at least {d['need']} minutes, and there are {d['left']} left."
    + (f" At {d['faster']} knots we have the time." if d.get("faster") else ""),
    "nav.suggest.lead_dive": lambda d: f"Captain, navigator. Recommend depth {d['depth']}, "
    + ("so we get below the ice and can make way." if d.get("first") else "below the deepest keels. We can go faster there."),
    "nav.suggest.lead_stop": lambda d: f"Captain, navigator. {cap(tr(d['kind']))} overhead, at the position in the order. "
    "Recommend we stop here.",
    "nav.suggest.ice_stop": lambda d: f"Captain, navigator! The ice stopped us. Recommend depth {d['depth']}, so we get below "
    "the keels." + (" Then we carry on." if d.get("goes_on") else ""),
    "nav.suggest.still": lambda d: "Captain, navigator. We're lying still under the ice. Recommend "
    + (f"course for {tr(d['name'])}, {nm(d['range'])} miles on {fmt_course(d['course'])}, " if d.get("name") else "")
    + f"speed {d['speed']}.",
    "nav.ice.on": lambda d: "We're below the keels, Captain. Carrying on "
    + ("to the opening." if d["opening"] else "and searching for a lead."),
    "nav.ice.dropped": lambda d: "Captain, navigator. " + ("The ice stopped us again. " if d.get("again") else "")
    + ("We're giving up the opening." if d["what"] == "opening" else "We're leaving the search for the lead for now."),
    "nav.vak.none": lambda d: "Captain, we have no opening in the ice logged that we can find again. We'll have to search: "
    "the ice sounder will tell us when we pass one.",
    "nav.vak.unknown": lambda d: f"Captain, we have no opening {d['no']} on the chart.",
    "nav.vak.ack": lambda d: f"Going to opening {d['no']}, bearing {fmt_course(d['bearing'])}, about {d['range']} meters. "
    f"Speed {knots(d['speed'])}" + (f", depth {d['depth']}" if d.get("depth") else "") + ".",
    "nav.vak.here": lambda d: f"We're under the opening now, {tr(d['kind'])}. Stopping.",
    "nav.vak.measure": lambda d: f"We're under the opening now, {tr(d['kind'])}. Slowing to {knots(d['speed'])} to measure "
    "it, then astern to the middle. Going astern now stops us sooner, but reversing the engine can be heard.",
    "nav.vak.too_short": lambda d: f"Ice sounder: the opening ends here, only about {d['length']} meters of new ice, too short "
    "to break through." + (f" Going to opening {d['next']} instead." if d["next"] else
                           " No other opening logged; searching on at 3 knots."),
    "nav.vak.back_ordered": lambda d: f"Navigator. I'll say stop in the middle of the opening, about {d['range']} meters "
    "astern." if d["end"] else "Navigator. The opening continues ahead; I'll say stop when we're lying still.",
    "nav.vak.measured": lambda d: f"Ice sounder: the opening ends here, about {d['length']} meters long. Astern "
    f"{knots(d['speed'])} to the middle, about {d['range']} meters.",
    "nav.suggest.up": lambda d: f"Captain, we're stopped under the opening, {tr(d['kind'])} overhead. "
    + ("We're at the position in the order. Recommend surfacing." if d.get("place") and d.get("station") else
       "We're at North-7. Recommend surfacing." if d.get("station") else "Recommend periscope depth." if d["open"] else
       "Recommend surfacing; we'll break through the new ice."),
    "nav.vak.missed": lambda d: "Captain, the ice sounder shows thick ice here. The opening has drifted off, or we missed "
    "it.",
    "nav.vak.next": lambda d: f"Captain, navigator. {_opening(d)} Recommend going there.",
    "nav.vak.too_narrow": lambda d: (
        "Captain, we're stopped under the new ice, but bow and stern have thick ice over them; the lead is about "
        f"{d['length']} meters and we can't get lined up in it." if d.get("cramped") else
        f"Captain, we're stopped under the new ice, but the lead is only about {d['length']} meters. Too narrow to break "
        "through with the whole hull.") + f" Recommend searching on, speed 5 at {d['depth']} meters.",
    "nav.suggest.resume": lambda d: "Captain, navigator. We're lying stopped under thick ice. Recommend searching on for open "
    f"water, speed 5 at {d['depth']} meters.",
    "nav.station.wp": lambda d: f"Course {fmt_course(d['course'])} for {tr(d['name'])}, about {nm(d['range'])} miles by the "
    f"Main Staff's position, good to {nm(d['sigma'])} miles.",
    "nav.station.sonar": lambda d: f"Steering on the sonar bearing to {tr(d['name'])} ({d['designation']}), course "
    f"{fmt_course(d['course'])}.",
    "nav.station.none": lambda d: "Captain, we have no position for the drift station yet. The Main Staff can give us one at "
    "the radio schedule.",
    "nav.station.arrived": lambda d: f"Captain, we're at the Main Staff's position for {tr(d['name'])}. It may have drifted; "
    f"the position is good to {nm(d['sigma'])} miles. Recommend speed 3 and the creep motor, so sonar can listen for the "
    "generator.",
    "nav.suggest.station_stop": lambda d: f"Captain, navigator. {cap(tr(d['kind']))} overhead, and we should be close to "
    f"{tr(d['name'])}. Recommend stopping here.",
    "nav.suggest.station_go": lambda d: f"Captain, navigator. We have a position for {tr(d['name'])}, course "
    f"{fmt_course(d['course'])}, about {nm(d['range'])} miles. Recommend going there.",
    "nav.suggest.station_continue": lambda d: "Captain, navigator. The DR is corrected. Recommend carrying on toward "
    f"{tr(d['name'])}, speed 5 at {d['depth']} meters.",
    "nav.station.circle": lambda d: f"Captain, the generator on {tr(d['name'])} is very loud, we're almost under the station. "
    f"Going round it in a widening spiral, from about {d['radius']} meters, looking for open water with the ice sounder.",
    "nav.suggest.bumped": lambda d: f"Captain, we're scraping the ice at speed! Recommend depth {d['depth']} at once.",
    "nav.vak.narrow_station": lambda d: "Captain, open water overhead, but " + (
        f"bow or stern has thick ice over it; the lead is about {d['length']} meters and we can't get lined up in it."
        if d.get("cramped") else f"the lead is only about {d['length']} meters, too narrow to surface in.") + f" Recommend searching on around {tr(d['name'])}, speed 4 at {d['depth']} meters.",
    "nav.vak.overshot": lambda d: "We slid past the opening as we stopped. Turning back.",
    "nav.vak.reposition": lambda d: "The sail is at the edge of the opening, bow or stern has ice overhead. Putting us in the "
    "middle of it first.",
    "nav.vak.search": lambda d: "Captain, navigator. No other opening logged. Recommend searching on, "
    f"speed {d.get('speed', 5)} at {d['depth']} meters.",
    "nav.suggest.stop_here": lambda d: f"Captain, navigator. {cap(tr(d['kind']))} overhead now. The DR is good to "
    f"{nm(d['sigma'])} miles. Recommend stopping here for a fix.",
    "nav.vak.timeout": lambda d: "Captain, we can't find our way back to the opening. Breaking off.",
}
