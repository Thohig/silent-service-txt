"""Allmänna rapporter och plottet på engelska (`sim/phrases.py`, `sim/stations/plot.py`)."""
from __future__ import annotations

from typing import Any

from ..reports import Quality
from . import tr
from .tal import fmt_course, knots, minutes, nm

QUALITY = {Quality.DALIG: "poor", Quality.OSAKER: "fair", Quality.GOD: "good", Quality.SAKER: "firm"}


def quality(q: int) -> str:
    return QUALITY[Quality(q)]


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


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
    bara = order.rstrip().removeprefix("Order: ")
    return "Orders: " + tr(order.rstrip().removeprefix("Order: ")) + (" Russian: " + " · ".join(ord_) + "." if skilje else "")


PHRASES = {
    "order.unknown": lambda d: f"Captain, {tr(d['reason'])}." if d.get("reason") else "Captain?",
    "system.help": _help,
    "system.text": lambda d: tr(d["text"]),
    "order.executing": lambda d: f"Carrying out: {tr(d['what'])}.",
    "order.no_suggestion": lambda d: "No recommendation to carry out, Captain.",
    "order.did_you_mean": lambda d: f"Captain? Did you mean \"{tr(d['order'])}\"?",
    "order.declined": lambda d: "Understood, we'll wait.",
    "off.confirm_quit": lambda d: "Captain, shall we abort the mission? Answer yes to confirm.",
    "order.suggestion_repeat": lambda d: f"Latest recommendation: {tr(d['text'])}",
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
