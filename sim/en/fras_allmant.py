"""Allmänna rapporter och plottet på engelska (`sim/phrases.py`, `sim/stations/plot.py`)."""
from __future__ import annotations

import re
from typing import Any

from ..reports import Quality
from . import tr
from .tal import fmt_course, knots, minutes, nm

QUALITY = {Quality.DALIG: "poor", Quality.OSAKER: "fair", Quality.GOD: "good", Quality.SAKER: "firm"}


def quality(q: int) -> str:
    return QUALITY[Quality(q)]


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def escort(d: dict[str, Any]) -> str:
    """Risken i spaningens råd, med lösningens kvalitet (`stations/escort_words.py`)."""
    if not d.get("escort"):
        return ""
    if "escort_lost" in d:
        return f" Note, plot lost {d['escort']} {minutes(d['escort_lost'])} ago, and we don't know where it is."
    poor, r = d.get("escort_q"), nm(d["escort_range"])
    where = f"at {r} miles" if poor is None else f"at about {r} miles, the solution is fair" if poor else \
        f"at perhaps {r} miles, the solution is poor and it may be closer"
    return f" Note, {d['escort']} {where}: they can hear us and DF us."


def solution_sentence(sol: dict[str, Any]) -> str:
    """Plottlagets lösning i ord, lika mycket som den svenska och inte mer."""
    q = Quality(sol["quality"])
    if q >= Quality.GOD:
        rng = f"range {nm(sol['range_nm'])} miles"
    elif sol["range_sigma"] >= sol["range_nm"]:
        rng = "no range yet"
    else:
        lo = max(0.2, sol["range_nm"] - 1.5 * sol["range_sigma"])
        hi = sol["range_nm"] + 1.5 * sol["range_sigma"]
        rng = f"range about {nm(sol['range_nm'])} miles, somewhere between {nm(lo)} and {nm(hi)}"
    if sol["course_sigma"] > 40 or sol["speed_sigma"] > 8:
        motion = "course and speed not yet known"
    elif q >= Quality.GOD:
        motion = f"course {fmt_course(sol['course'])}, speed {knots(round(sol['speed']))}"
    else:
        motion = (f"course about {fmt_course(round(sol['course'] / 5) * 5)}, "
                  f"speed about {knots(round(sol['speed']))}")
    return f"bearing {fmt_course(sol['bearing'])}, {rng}, {motion}."


def basis(sol: dict[str, Any]) -> str:
    return f"({sol['n_obs']} bearings over {minutes(sol['span_s'] // 60)}.)"


def _suggest(d: dict[str, Any]) -> str:
    q = quality(d["quality"])
    if d["first"]:
        return (f"Captain, plot. Solution on {d['designation']} is {q}; on a steady course we get no range. "
                f"Recommend coming to course {fmt_course(d['course'])}.")
    return (f"Captain, plot. Solution on {d['designation']} is still {q}. A new leg would help. "
            f"Recommend course {fmt_course(d['course'])}.")


def _solution(d: dict[str, Any]) -> str:
    sol = d["solution"]
    if Quality(sol["quality"]) == Quality.DALIG:
        need = {"turn": " We need a course change to get the range.",
                "time": " We need more time on this leg."}.get(d.get("need"), "")
        return f"{d['designation']}: solution is poor. Best estimate: {solution_sentence(sol)}{need} {basis(sol)}"
    return f"{d['designation']}: {cap(solution_sentence(sol))} Solution is {quality(sol['quality'])}. {basis(sol)}"


def _table(d: dict[str, Any]) -> str:
    sol = d.get("solution")
    if sol is None:
        return f"{d['designation']}: {d['n']} bearings, no solution yet."
    return (f"{d['designation']}: {d['n']} bearings. Estimate: {solution_sentence(sol)} "
            f"Solution is {quality(sol['quality'])}, residual {nm(sol['rms_residual'])}° rms.")


def _help(d: dict[str, Any]) -> str:
    """Hjälpen byggs som svensk text av registret: orderna mellan punkterna, sist de ryska orden."""
    order, skilje, ryska = d["text"].partition("Ryska: ")
    ord_ = [" = ".join((ru, tr(sv))) for ru, _, sv in (o.partition(" = ") for o in ryska.rstrip(".").split(" · ")) if sv]
    return tr(order.rstrip()) + (" Russian: " + " · ".join(ord_) + "." if skilje else "")


PHRASES = {
    "order.unknown": lambda d: f"Captain, {tr(d['reason'])}." if d.get("reason") else "Captain?",
    "system.help": _help,
    "system.text": lambda d: tr(d["text"]),
    "order.executing": lambda d: f"Carrying out: {tr(d['what'])}.",
    "order.no_suggestion": lambda d: "No recommendation to carry out, Captain.",
    "order.did_you_mean": lambda d: f"Captain? Did you mean \"{tr(d['order'])}\"?",
    "order.declined": lambda d: "Understood, we'll wait.",
    "off.confirm_quit": lambda d: "Captain, shall we abort the mission? Answer yes to confirm.",
    "order.suggestion_repeat": lambda d: f"Latest recommendation: {d['text']}",
    "order.suggestion_dropped": lambda d: f"Recommendation no longer stands: {tr(d['what'])}.",
    "plot.improved": lambda d: f"Captain, plot. Solution on {d['designation']} is now "
    f"{quality(d['solution']['quality'])}. {cap(solution_sentence(d['solution']))}",
    "plot.suggest": _suggest,
    "plot.solution": _solution,
    "plot.maneuver": lambda d: f"Captain, plot! {d['designation']} has probably changed course or speed; "
    "the bearings no longer fit. " + ("Disregard the solution we just gave. Starting over." if d.get("recall") else
                                      "Starting the solution over."),
    "plot.few_bearings": lambda d: f"Too few bearings on {d['designation']} yet, Captain.",
    "plot.no_contacts": lambda d: "We hold no contacts, Captain.",
    "plot.which": lambda d: "Which contact, Captain? " + ", ".join(d["options"]) + ".",
    "plot.unknown_contact": lambda d: f"No contact designated {d['designation']}, Captain.",
    "plot.no_bearings": lambda d: f"No bearings logged on {d['designation']}.",
    "plot.table": _table,
}


# --- ett råd som vänder på ett följt, och vägen upp när besättningen minns en fara (`phrases._changed`, `_mast_risk`) -----
# rapporttypens början -> det som avbryts; samma ordning som `phrases.BROKEN` (tests/test_engelska.py)
BROKEN = (
    ("nav.suggest.fix", "the fix"), ("nav.suggest.starfix", "the star fix"), ("nav.suggest.bfix", "the bottom fix"),
    ("nav.suggest.attack", "the attack"), ("off.suggest.attack", "the attack"), ("nav.suggest.wait", "the quiet wait"), ("nav.suggest.exit", "the way out"),
    ("nav.suggest.record", "the recording"), ("nav.suggest.wreck", "the run to the wreck"), ("nav.suggest.fairway", "the fairway"),
    ("nav.suggest.task", "the run to the task"), ("passage.", "the passage"), ("off.suggest.convoy", "the look at the convoy"),
    ("off.suggest.freight", "the look at the freighter"), ("off.suggest.photo", "the photographs"),
    ("off.suggest.before_weather", "the way up"), ("radio.suggest.leave", "the way down"), ("radio.", "the radio schedule"),
    ("sonar.suggest.record", "the recording"), ("sonar.suggest.clear_baffles", "listening astern"),
    ("sonar.suggest.astern_lost", "listening astern"), ("sonar.baffles", "listening"), ("sonar.suggest.slow", "listening"),
    ("plot.suggest", "the plot's leg"), ("off.suggest.shake", "the evasive maneuver"), ("off.suggest.evade", "the evasive maneuver"),
    ("sonar.suggest.evade", "the evasive maneuver"), ("off.suggest.down", "the dive away from the radar"),
    ("eng.suggest.creep", "creeping"), ("eng.suggest.lift", "the evasive maneuver"))
BROKEN_AXIS = {"depth": "We're leaving the depth we held.", "speed": "We're changing the speed we held.",
               "course": "We're leaving the course we held.", "motor": "We're changing motors."}
WHY = {"task": "The staff has given us a new task.", "charges": "The charges are falling again.",
       "echo": "They have us on active sonar again.", "hunted": "They're hunting us now.", "damage": "We have new damage.",
       "radar": "New radar, close.", "air": "Aircraft close by.", "window": "The radio window is open.",
       "away": "The freighter is drawing away from us."}
MAST_RISK = {"radar": "The radar was very strong", "air": "The aircraft was close", "hunted": "They were hunting us",
             "ping": "Someone was pinging close by"}


def mast_risk(d: dict[str, Any]) -> str:
    if d["why"] == "ship":
        return "Plot has a warship close by: a short look."
    return f"{MAST_RISK[d['why']]} {minutes(max(1, d['minutes']))} ago: a short look."


def changed(text: str, change: dict[str, Any]) -> str:
    """Skälet och det som avbryts, efter tilltalet ("Captain, sonar. ") eller sist när repliken saknar ett."""
    what = change["what"]
    word = next((f"We're breaking off {w}." for start, w in BROKEN if what.startswith(start)), BROKEN_AXIS[change["axis"]]) if what else ""
    line = " ".join(x for x in (WHY.get(change["why"] or "", ""), word) if x)
    if not line:
        return text
    head = re.match(r"Captain[^.!?]{0,40}[.!] ", text)
    return f"{text[:head.end()]}{line} {text[head.end():]}" if head else f"{text} {line}"
