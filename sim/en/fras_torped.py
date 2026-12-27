"""Torpedrummets fraser och sonars om fiendens torpeder, på engelska (`sim/stations/torpedo_room/phrases.py`,
`sim/stations/incoming.py`)."""
from __future__ import annotations

from ..reports import Quality
from ..russian import ru
from ..weapons import WIRE_MAX_SPEED, WIRE_MAX_TURN
from . import tr
from .fras_allmant import quality
from .tal import count, fmt_course, kn, minutes, nm, plural

SIDE = {"styrbord": "starboard side", "babord": "port side"}


def _type(t: str, art: bool = False) -> str:
    """Torpeden i en mening; `art` med artikel ("a SET-53", "an exercise torpedo")."""
    name = "exercise torpedo" if t == "övning" else t
    return name if not art else f"an {name}" if t == "övning" else f"a {name}"


def _mmss(s: float) -> str:
    s = int(round(s))
    return f"{s // 60} min {s % 60:02d} s"


def _and(items: list) -> str:
    items = [str(x) for x in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _tubes(d: dict) -> str:
    parts = [f"{t['n']}: loading {_type(t['loading'])}" if t["loading"] else
             f"{t['n']}: {_type(t['load']) if t['load'] else 'empty'}" for t in d["tubes"]]
    inv = ", ".join(f"{v} × {_type(k)}" for k, v in d["inventory"].items())
    return "Tubes – " + ", ".join(parts) + f". In reserve: {inv}. Decoys: {d['decoys']}."


def _in_water(d: dict) -> str:
    if not d["running"]:
        return "No torpedoes in the water."
    rows = []
    for r in d["running"]:
        aim = f" at {r['designation']}" if r["designation"] else f", course {fmt_course(r['course'])}"
        s = f"tube {r['tube']} ({_type(r['type'])}{aim}): has run {_mmss(r['elapsed'])}"
        if r.get("to_hit") is not None:
            s += (f", estimated hit in {_mmss(r['to_hit'])}" if r["to_hit"] > 0 else ", estimated time of hit passed")
        s += f", end of run in {_mmss(r['to_end'])}"
        if r["bearing"] is None:
            s += ", sonar doesn't hear it"
        elif r["lost"]:
            s += f", sonar has lost it (last bearing {fmt_course(r['bearing'])})"
        else:
            s += f", heard bearing {fmt_course(r['bearing'])}"
        if r.get("wired"):
            s += ", on the wire"
        elif r.get("guided"):
            s += ", wire gone, homing head searching"
        if r["turned"] and not r.get("wired"):
            s += ", has turned, probably homing"
        rows.append(s)
    return "Torpedoes in the water – " + "; ".join(rows) + "."


def _aspect(a: dict | None) -> str:
    if not a:
        return ""
    deg = a["deg"]
    off = f"{round(deg / 5) * 5:.0f}° off the bow" if deg <= 90 else f"{round((180 - deg) / 5) * 5:.0f}° off the stern"
    return (f" The straight-running torpedo comes in {off}, {SIDE[a['side']]}"
            + (": the target is narrow from here and a salvo won't help, better to shoot from the side." if a["narrow"]
               else "."))


def _solution(d: dict) -> str:
    rows = []
    for r in d["rows"]:
        if r.get("blocked"):
            rows.append(f"{_type(r['type'])}: {tr(r['blocked'])}")
        elif r.get("course") is None:
            rows.append(f"{_type(r['type'])}: out of range")
        else:
            rows.append(f"{_type(r['type'])}: course {fmt_course(r['course'])}, run time {_mmss(r['run_s'])}")
    return (f"Firing solution on {d['designation']} (solution {quality(d['quality'])}): " + "; ".join(rows) + "."
            + _aspect(d.get("aspect")))


def _confirm(d: dict) -> str:
    c = tr(d["classification"])
    return ("Captain, " + (f"{d['designation']} is classified as {c}. " if d["civil"] else
                           f"{d['designation']} is not firmly classified as a warship, only as: {c}. ")
            + "Answer yes if we are to fire.")


def _neutral_ship(n: dict) -> str:
    return (f"{n['designation']} ({tr(n['classification'])}, bearing {fmt_course(n['bearing'])}"
            + (f", {nm(n['range'])} miles" if n.get("range") is not None else
               f", lost {n['lost_min']} min ago" if n.get("lost_min") else ", range unknown") + ")")


def _neutral(d: dict) -> str:
    many = len(d["ships"]) > 1
    txt = "Captain, torpedo room. Warning: " + ", ".join(_neutral_ship(n) for n in d["ships"])
    txt += " are" if many else " is"
    if d.get("homing"):
        txt += (f" close to {d['target']} when the homing torpedo gets there" if
                all(n.get("from_target") is not None for n in d["ships"]) else
                f" close to {d['target']} or along the homing torpedo's track")
        txt += (". The homing head takes what it hears best and goes on searching if it misses; it may take the wrong "
                "ship.")
    else:
        txt += " close to the torpedoes' track. A straight-running torpedo that misses goes on and may hit."
    if d.get("target_class"):
        c = tr(d["target_class"])
        txt += (f" And {d['target']} itself is classified as {c}." if d.get("target_civil") else
                f" And {d['target']} itself is not firmly classified as a warship, only as: {c}.")
    return txt + ("" if d.get("preview") else " Answer yes if we are to fire.")


def _fired(d: dict) -> str:
    return (f"{ru('Torpeda vysjla')}! Tube {d['tube']} fired, {_type(d['type'])}, course {fmt_course(d['course'])}"
            + (f", estimated run time {_mmss(d['run_s'])}" if d.get("run_s") else "")
            + (". The solution was poor, it may well miss." if d.get("quality") == Quality.DALIG else ".")
            + (" It's on the wire: we steer it by the plot's solution. Keep the speed under "
               f"{round(WIRE_MAX_SPEED)} knots and don't turn more than {round(WIRE_MAX_TURN)} degrees."
               if d.get("wired") else ""))


def _wire_broken(d: dict) -> str:
    why = {"fart": " – our speed tore it off", "gir": " – the turn took it", "längd": ", it has run out",
           "": ""}[d["why"]]
    return (f"Tube {d['tube']}: the wire has parted{why}. The torpedo runs on, course {fmt_course(d['course'])}, homing "
            "head on.")


def _leg_warning(d: dict) -> str:
    kind, run, a = d.get("kind", "convoy"), _mmss(d["run_s"]), _type(d["type"], art=True)
    if kind == "hunting":
        txt = f"{d['designation']} is hunting and turning all the time, and {a} gets there in {run}. It has time to turn."
    elif kind == "long":
        txt = (f"{a} gets to {d['designation']} in {run}. If it turns or changes speed in that time, the torpedo "
               "misses.")
    else:
        txt = (f"{d['designation']} is zigzagging. It has been on this leg {minutes(round(d['elapsed_s'] / 60))} of "
        f"about {round(d['leg_s'] / 60)}, and {a} gets there in {run}. "
               + ("The convoy" if kind == "convoy" else "It") + " may have turned by then.")
    return ("Captain, torpedo room. Warning: " + txt
            + (" The homing torpedo will search for it after the turn." if d.get("homing") else
               " A homing torpedo has a better chance."))


def _long_shot(d: dict) -> str:
    turn = {"convoy": "the convoy can turn onto its next leg", "hunting": "it can turn several times, it's hunting",
            "zigzag": "it can turn, it's zigzagging"}.get(d.get("kind"), "it can turn or change speed")
    return (f"Captain, torpedo room. The run time to {d['designation']} is {_mmss(d['run_s'])} with "
            f"{_type(d['type'], art=True)}. In that time {turn}, and then the torpedo misses. Closer in, the run time "
            "gets short. Answer yes if we are to fire all the same.")


def _from_tubes(d: dict) -> str:
    return f"torpedoes from tubes {_and(d['tubes'])}" if d.get("tubes") else f"torpedo from tube {d['tube']}"


def _run_lost(d: dict) -> str:
    if d.get("tubes"):
        return (f"Tubes {_and(d['tubes'])}: sonar has lost the torpedoes"
                + (f", last bearings {_and([fmt_course(b) for b in d['bearings']])}"
                   if all(b is not None for b in d["bearings"]) else "") + ".")
    return (f"Tube {d['tube']}: sonar has lost the torpedo"
            + (f", last bearing {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "") + ".")


TORPEDO_ROOM = {
    "torp.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "torp.drill": lambda d: "Captain, torpedo room. We're exercising against a boat of our own: we're fitting exercise heads to straight-running "
    "torpedoes. " + (f"{'Tubes' if len(d['tubes']) > 1 else 'Tube'} {_and(d['tubes'])} ready in {d['minutes']} minutes"
                     + (f", {d['spare']} in reserve" if d["spare"] else "") + ". The other tubes are live and won't be touched." if d["tubes"] else
                     "There's no straight-running torpedo to change the head on, so we'll have to win with the report."),
    "torp.drill_end": lambda d: "Captain, torpedo room. The exercise is over. We're putting the warheads back"
    + (f" on the torpedoes in {'tubes' if len(d['tubes']) > 1 else 'tube'} {_and(d['tubes'])}." if d["tubes"] else "."),
    "torp.drill_live": lambda d: f"Captain, torpedo room. That's a live torpedo ({_type(d['type'])}), and we're exercising against a boat of our own"
    + (f": {d['designation']} may be her. " if d["rival"] else " nearby. ")
    + "The exercise is fired with exercise torpedoes. Answer yes if we're to fire live.",
    "torp.wait_level": lambda d: f"{ru('Jest')}. The boat has {d['pitch']} degrees of angle on her, Captain. We'll fire "
    "when she's level.",
    "torp.nuclear_confirm": lambda d: f"Captain, torpedo room. Tube {d['tube']} holds the nuclear warhead, the keys are "
    "turned. Repeat the order if we are to fire " + (f"at {d['designation']}." if d.get("designation") else
                                                     f"on course {fmt_course(d['course'])}."),
    "torp.confirm": _confirm,
    "torp.neutral": _neutral,
    "torp.fired": _fired,
    "torp.wire.guide": lambda d: f"Tube {d['tube']}: plot has moved {d['designation']}, steering the torpedo to course "
    f"{fmt_course(d['course'])}.",
    "torp.wire.seeker": lambda d: f"Tube {d['tube']}: by the plot the torpedo is close to {d['designation']}. Wire cut, "
    "homing head searching.",
    "torp.wire.no_solution": lambda d: f"Tube {d['tube']}: plot no longer has a solution on {d['designation']}. The "
    "torpedo runs on its course until we have one.",
    "torp.wire.strain": lambda d: f"Captain, torpedo room! The wire to tube {d['tube']}: "
    + (f"we're doing more than {round(d['limit'])} knots, it will be torn off if we don't slow "
    "down." if d["why"] == "fart" else
       f"we've turned too far, past {round(d['limit'])} degrees it goes into the propeller."),
    "torp.wire.broken": _wire_broken,
    "torp.wire.cut": lambda d: "Wire cut"
    + (f" to tube {d['tubes'][0]}" if len(d["tubes"]) == 1 else " to tubes " + ", ".join(str(t) for t in d["tubes"]))
    + ". The homing head takes over, we're free to maneuver.",
    "torp.suggest.cut_wire": lambda d: "Captain, torpedo room. We have a torpedo on the wire. Recommend we cut the "
    "wire, so we can evade freely.",
    "torp.salvo": lambda d: f"Salvo at {d['designation']}: {count(d['n'], 'torpedo', 'torpedoes')} in a spread, "
    f"{nm(d['step'])} degrees apart.",
    "torp.salvo_single": lambda d: f"No salvo at {d['designation']}: only tube {d['tube']} had a straight-running "
    "torpedo, it went alone.",
    "torp.weapons_hold": lambda d: "Captain, torpedo room. The order doesn't permit weapons now: we are not at war and "
    "we are not under attack with live weapons. One shot may start the war. Answer yes if we are to fire.",
    "torp.own_boat": lambda d: f"Captain, torpedo room. The staff has {tr(d['name'])} in the area, close to "
    f"{d['designation']}. Shall we fire all the same? Answer yes if we are to fire.",
    "torp.own_class": lambda d: f"Captain, torpedo room. {d['designation']} is classified as one of ours: "
    f"{tr(d['classification'])}. Shall we fire all the same? Answer yes if we are to fire.",
    "torp.leg_warning": _leg_warning,
    "torp.long_shot": _long_shot,
    "torp.suggest.close": lambda d: f"Captain, torpedo room. Recommend an attack on {d['designation']}: the navigator "
    "takes us to a firing position beside its track, where the run time is short.",
    "torp.time": lambda d: f"Run time is up for the {_from_tubes(d)}" + (f" at {d['designation']}" if d.get("designation") else "")
    + "!",
    "torp.too_close": lambda d: f"Captain, torpedo room! {d['designation']} is too close, about {nm(d['range'])} miles "
    "to the point of impact. The torpedo doesn't arm until it has run a quarter of a mile and won't explode. Answer yes "
    "if we are to fire all the same.",
    "torp.time.sunk": lambda d: f"Run time is up for the {_from_tubes(d)}, but {d['designation']} has already gone down. "
    + ("They run on to the end of their range." if d.get("tubes") else "It runs on to the end of its range."),
    "torp.loading": lambda d: f"Loading tube {d['tube']} with {_type(d['type'], art=True)}. "
    + ("We'll take it carefully, eight minutes. There's still a clank when the torpedo goes in." if d.get("quiet") else
       "Five minutes."),
    "torp.loaded": lambda d: f"Tube {d['tube']} loaded with {_type(d['type'], art=True)}.",
    "torp.status": _tubes,
    "torp.solution": _solution,
    "torp.decoy": lambda d: f"Decoy away. {d['left']} left.",
    "torp.ready": lambda d: f"Captain, torpedo room. We have a firing solution on {d['designation']}: tube {d['tube']} "
    f"with {_type(d['type'], art=True)}, run time {_mmss(d['run_s'])}. Awaiting orders.",
    "torp.ready_unsure": lambda d: f"Captain, torpedo room. The plot puts {d['designation']} "
    f"{'less than a mile' if d['range'] < 1 else 'about ' + plural(round(d['range']), 'mile')} away, but the solution is uncertain and the "
    "range may be far off. " + (f"We are too deep to fire, {d['deep']} meters at most. Up there it will be" if d.get("deep") else "If we fire now it will be")
    + f" tube {d['tube']} with {_type(d['type'], art=True)}. A measured range or one more "
    "leg could make the solution surer.",
    "torp.suggest.reload": lambda d: f"Captain, torpedo room. Tube {d['tube']} is empty. Recommend we load "
    f"{_type(d['type'], art=True)}" + (", the wire-guided one: seven miles, and we steer it by the plot's solution "
    "until the homing head takes over." if d["type"] == "53-62T" else "."),
    "torp.suggest.decoy": lambda d: "Captain, torpedo room. Recommend a decoy to draw their sonar."
    + (f" We have {d['left']} left." if d.get("left", 99) <= 2 else ""),
    "torp.in_water": _in_water,
    "torp.run.running": lambda d: f"Tube {d['tube']}: sonar hears the torpedo, bearing {fmt_course(d['bearing'])}, "
    "running normally.",
    "torp.run.turned": lambda d: f"Tube {d['tube']}: the torpedo is turning, now bearing {fmt_course(d['bearing'])}. "
    "The homing head has probably picked something up.",
    "torp.run.lost": _run_lost,
    "torp.run.hit": lambda d: f"Tube {d['tube']}: the nuclear warhead has detonated, bearing {fmt_course(d['bearing'])}."
    if d.get("nuclear") else
    f"Tube {d['tube']}: detonation, bearing {fmt_course(d['bearing'])}. That was our torpedo!",
    "torp.run.early": lambda d: f"Tube {d['tube']}: detonation, bearing {fmt_course(d['bearing'])}, "
    f"{_mmss(d['early_s'])} before the estimated time. It hasn't reached {d['designation']}: it went off prematurely or "
    "hit something else.",
    "torp.run.dud": lambda d: f"Tube {d['tube']}: a thud against a hull, bearing {fmt_course(d['bearing'])}, no "
    "detonation. A dud, Captain. The target is still there.",
    "torp.run.silent": lambda d: f"Tube {d['tube']}: the torpedo has gone silent"
    + (f", bearing {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "") + ", no detonation. A miss, "
    "Captain.",
    "torp.run.exercise_end": lambda d: f"Tube {d['tube']}: the exercise torpedo has finished its run and is floating up "
    "for recovery.",
    "torp.run.timeout": lambda d: f"Tubes {_and(d['tubes'])}: the torpedoes are at the end of their range and we've "
    "heard no detonation. Probable misses." if d.get("tubes") else
    f"Tube {d['tube']}: the torpedo is at the end of its range and we've heard no detonation. Probable miss.",
}


# --- fiendens torpeder (sonar) --------------------------------------------------------
def _eta_text(d: dict) -> str:
    if d.get("eta") is None:
        return ""
    s = d["eta"]
    if s < 60:
        return f" It gets here in about {s} seconds."
    m, r = divmod(s, 60)
    return f" It gets here in about {plural(m, 'minute')}" + (f" {r} seconds." if r else ".")


def _drift_text(d: dict) -> str:
    if d.get("steady"):
        return "The bearing is steady, it's coming at us!"
    if d.get("drift") is None:
        return ""
    return f"The bearing is drawing {'right' if d['drift'] > 0 else 'left'}, {abs(d['drift']):.0f} degrees a minute."


def _left(d: dict) -> str:
    return "perhaps another " + ("minute" if d["minutes"] == 1 else f"{d['minutes']} minutes") + ". Keep our speed up."


INCOMING = {
    "sonar.torpedo": lambda d: f"{ru('Torpeda')}! Torpedo in the water, bearing {fmt_course(d['bearing'])}!"
    + (" High revolutions, homing." if d.get("close") else ""),
    "sonar.torpedo.bearing": lambda d: ("Torpedo heard again, " if d.get("again") else "Torpedo ")
    + f"bearing {fmt_course(d['bearing'])}. "
    + ("The bearing is steady, but it isn't coming closer: it's probably searching around the "
    "decoy." if d.get("holding") else
       _drift_text(d) + _eta_text(d)),
    "sonar.torpedo.lost": lambda d: "Torpedo no longer heard"
    + (f", last bearing {fmt_course(d['bearing'])}." if d.get("bearing") is not None else ".")
    + (f" It's in the baffles astern and probably still running, {_left(d)}" if d.get("astern") else
       f" It hasn't finished its run, it's probably still running, {_left(d)}" if d.get("running") else ""),
    "sonar.doors": lambda d: f"Captain, sonar! Mechanical noise, bearing {fmt_course(d['bearing'])}, doors and water "
    "flooding in. They're opening their torpedo tubes!",
    "sonar.suggest.spoil": lambda d: f"Captain! Recommend course {fmt_course(d['course'])} and depth {d['depth']:.0f}, "
    "so their solution is off when they fire.",
    "sonar.suggest.evade_quiet": lambda d: "Captain! It's close. Recommend decoy, creep motor and course "
    f"{fmt_course(d['course'])}, across its path" + (f", depth {d['depth']:.0f}" if d.get("depth") is not None else "")
    + ". Let it take the decoy!",
    "sonar.suggest.evade": lambda d: f"Captain! Recommend decoy, course {fmt_course(d['course'])} away from the "
    f"torpedo, speed {kn(d['speed'])}" + (f" and depth {d['depth']:.0f}" if d.get("depth") is not None else "") + "!",
}

PHRASES = {**TORPEDO_ROOM, **INCOMING}
