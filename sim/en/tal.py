"""Tal och tider i den engelska texten, som `sim/fmt.py` på svenska: decimalpunkt, siffror i ord till tolv."""
from __future__ import annotations

from ..fmt import clock, fmt_course  # noqa: F401  (återexport: lika på båda språken)


def nm(v: float) -> str:
    """En decimal: 6.2"""
    return f"{v:.1f}"


def kn(v: float) -> str:
    """Fart: heltal om möjligt, annars en decimal."""
    return f"{v:.0f}" if abs(v - round(v)) < 0.05 else nm(v)


def knots(v: float) -> str:
    """Fart med enhet: "1 knot", "2.5 knots"."""
    return f"{kn(v)} knot" + ("" if kn(v) == "1" else "s")


def kn_dir(v: float, astern: bool) -> str:
    """Fart med riktning: "astern 3" när båten går (eller ska gå) akterut, annars "3"."""
    return f"astern {kn(v)}" if astern and v > 0 else kn(v)


_NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def count(n: int, one: str, many: str | None = None) -> str:
    """Antal med ord (till tolv): "one destroyer", "three destroyers"."""
    return f"{_NUMBERS[n] if 0 <= n < len(_NUMBERS) else n} {one if n == 1 else many or one + 's'}"


def plural(n: float, one: str, many: str | None = None) -> str:
    """Antal med siffror: "1 minute", "5 minutes"."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def minutes(n: int) -> str:
    return "one minute" if n == 1 else f"{n} minutes"


def hours(seconds: int) -> str:
    """Så länge i hela och halva timmar, minst en: "two hours", "two and a half hours"."""
    whole, half = divmod(max(2, round(seconds / 1800)), 2)
    return f"{_NUMBERS[whole] if whole < len(_NUMBERS) else whole} and a half hours" if half else count(whole, "hour")
