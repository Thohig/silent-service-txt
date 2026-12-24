"""Plottets konvoj och jagare och strömmen på engelska (`sim/stations/plot.py`, `navigation/current.py`).

Resten av plottets fraser står i `fras_allmant.py`."""
from __future__ import annotations

from typing import Any

from ..reports import Quality
from ..stations.plot import HUNTER_FAST_KN, HUNTER_PING_SPARSE_S, HUNTER_PING_TIGHT_S, HUNTER_SLOW_KN
from .fras_allmant import quality
from .tal import count, fmt_course, minutes, nm


def _leg(s: int | None) -> str:
    return f" Zigzagging, legs of about {minutes(round(s / 60))}." if s else ""


def _base(b: dict[str, Any] | None) -> str:
    if b is None:
        return "We can't give the base course yet, we need to see more legs."
    if Quality(b["quality"]) == Quality.DALIG:
        return f"Base course is doubtful, perhaps {fmt_course(round(b['course'] / 10) * 10)}."
    return (f"Base course {fmt_course(b['course'])}, speed made good {b['speed']:.0f} knots, quality "
            f"{quality(b['quality'])} after {b['legs']} legs.")


def _hunter(d: dict[str, Any]) -> str:
    out = [f"Captain, plot. Destroyer {d['designation']}:"]
    v = d.get("speed")
    if v is not None:
        if v >= HUNTER_FAST_KN:
            out.append(f"he's going fast, about {v} knots. At that speed he hears us poorly.")
        elif v <= HUNTER_SLOW_KN:
            out.append(f"he's going slowly, about {v} knots, and listening. Keep quiet.")
        else:
            out.append(f"he's making about {v} knots.")
    p = d.get("ping_s")
    if p is not None:
        word = "rapidly" if p <= HUNTER_PING_TIGHT_S else "at long intervals" if p >= HUNTER_PING_SPARSE_S else "steadily"
        out.append(f"{'He' if len(out) > 1 else 'he'}'s pinging {word}, every {p} seconds.")
    if d.get("long"):
        out.append(f"{'He' if len(out) > 1 else 'he'} has hunted us for {minutes(d['minutes'])} and isn't giving up.")
    return " ".join(out)


def _and(m: list[str]) -> str:
    return ", ".join(m[:-1]) + " and " + m[-1] if len(m) > 1 else m[0]


def _found(d: dict[str, Any]) -> str:
    escort = f" with {count(d['escorts'], 'destroyer')} as escort" if d["escorts"] else ""
    return (f"Captain, plot! {_and(d['members'])} are moving together, same course and speed. It's a convoy{escort}. "
            f"Right now course {fmt_course(d['course'])}, {d['speed']:.0f} knots.")


def _current(d: dict[str, Any]) -> str:
    if d.get("none"):
        return "No current measured yet, Captain. It takes two fixes some time apart."
    q = quality(d["quality"])
    if d["kn"] < 0.05:
        return f"No noticeable current, Captain ({q})."
    if d["quality"] >= Quality.OSAKER:
        return f"The current sets {fmt_course(d['set'])}, {nm(d['kn'])} knots ({q}). The DR allows for it."
    return f"The current may be setting {fmt_course(d['set'])}, {nm(d['kn'])} knots, but that's too doubtful for the DR."


PHRASES = {
    "plot.hunter": _hunter,
    "plot.maybe_ours": lambda d: f"Captain, plot. {d['designation']} may be {d['name']}: the staff's position for her is close by. "
    "We're not certain.",
    "plot.convoy.found": _found,
    "plot.convoy.turn": lambda d: f"Captain, plot. The convoy is turning, new leg. {_base(d['base'])}"
    f"{_leg(d.get('mean_leg_s'))}",
    "plot.convoy.base": lambda d: f"Captain, plot. {_base(d['base'])}{_leg(d.get('mean_leg_s'))}",
    "nav.current": lambda d: f"Captain, navigator. {_current(d)}",
    "nav.current.report": _current,
}
