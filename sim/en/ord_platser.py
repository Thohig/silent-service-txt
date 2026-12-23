"""Platserna på kortet och i orderna. `course for the anchorage` går tillbaka till det svenska namnet (`svenskt`)."""
from __future__ import annotations

from functools import lru_cache

ORD: dict[str, str] = {
    "Ankarplatsen": "the anchorage", "Övningsområdet": "the exercise area", "Nätet": "the net", "nätet": "the net",
    "Väntläget": "the waiting position", "vraket": "the wreck", "vrak {n}": "wreck {}", "vrak": "wreck",
    "konvoj": "convoy", "konvoj {n}": "convoy {}", "styrkan": "the force", "styrkan {n}": "force {}",
    "ankarplatsen": "the anchorage", "ankarplatsen {n}": "anchorage {}", "målet": "the target", "målet {n}": "target {}",
    "posten": "the post", "posten {n}": "post {}", "fraktfartyget": "the freighter", "fraktfartyget {n}": "freighter {}",
    "linjejagaren": "the picket", "linjejagaren {n}": "picket {}", "förföljarna": "the pursuers",
    "förföljarna {n}": "pursuers {}", "jagarna": "the destroyers", "jagarna {n}": "destroyers {}",
    "jaktubåten": "the hunter submarine", "jaktubåten {n}": "hunter submarine {}", "polaris": "Polaris",
    "polaris {n}": "Polaris {}", "blockadlinjen": "the blockade line", "banken": "the bank", "Nord-7": "North-7",
    "drivstationen": "the drift station", "{} vid start": "{} at the start", "Poljarnyj": "Polyarny",
    "Kolafjorden": "the Kola Inlet", "Barents hav": "the Barents Sea", "Norska havet": "the Norwegian Sea",
    "norska havet": "the Norwegian Sea", "Karibien": "the Caribbean", "Karibiska havet": "the Caribbean Sea",
    "kvadrat {n}": "square {}", "område Nord-3": "area North-3", "kvadraterna norr om Kuba": "the squares north of Cuba",
    "inloppet": "the entrance", "området": "the area", "farleden": "the fairway", "drivstationen Nord-7": "drift station North-7",
}


@lru_cache(maxsize=1)
def _bakat():
    from .ordbok import Ordbok
    return Ordbok({en.lower().removeprefix("the ").replace("{}", "{n}" if "{n}" in sv else "{}"):
                   sv.lower().replace("{n}", "{}") for sv, en in ORD.items()})


def svenskt(namn: str) -> str:
    """Det svenska namnet på en plats som kaptenen skrivit på engelska (gemener); ett okänt som det står."""
    n = namn.strip().lower().removeprefix("the ")
    return _bakat()(n)
