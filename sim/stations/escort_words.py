"""Orden om risken i spaningens råd (`RadioStation.escort_word`): radion och vakthavande säger samma sak."""
from __future__ import annotations

from .. import russian as R
from ..fmt import minutes, nm


def escort_sv(d: dict) -> str:
    """Risken i spaningens råd (`RadioStation.escort_word`), med lösningens kvalitet."""
    if not d.get("escort"):
        return ""
    if "escort_lost" in d:
        return f" Obs, plottet tappade {d['escort']} för {minutes(d['escort_lost'])} sedan, och vi vet inte var den är."
    poor, r = d.get("escort_q"), nm(d["escort_range"])
    where = f"{r} sjömil" if poor is None else f"cirka {r} sjömil, lösningen är osäker" if poor else \
        f"kanske {r} sjömil, lösningen är dålig och den kan vara närmare"
    return f" Obs, {d['escort']} på {where}: de kan höra och pejla oss."


def escort_ru(d: dict) -> str:
    if not d.get("escort"):
        return ""
    if "escort_lost" in d:
        return f" Внимание, {R.contact(d['escort'])} потеряли {R.count(d['escort_lost'], R.MINUTE_ACC)} назад."
    poor = d.get("escort_q")
    return f" Внимание, {R.contact(d['escort'])}, дистанция {R.dec(d['escort_range'], R.MILE)}" + (
        "" if poor is None else ", решение ненадёжное" if poor else ", решение плохое, может быть ближе") + "."
