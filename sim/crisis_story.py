"""Krisen i oktober 1962 som besättningen känner den (7.6 (f)): det som är sant just då, efter världens datum.

Bara allmänt känd historia, kort och sakligt, aldrig något om läget i havet: starpom säger det i genomgången vid kajen
och när en ny patrull börjar (`stations/harbor_officer.py`). Kriget från den 28 oktober är spelets, inte historiens, och står
i ordern. Ryskan läses av rösten; svenskan står i loggen.
"""
from __future__ import annotations

from dataclasses import dataclass

# de fyra Foxtrot-båtarna (Projekt 641) som gick mot Kuba den 1 oktober 1962
FOXTROTS = ("B-4", "B-36", "B-59", "B-130")


@dataclass(frozen=True)
class Fact:
    from_day: int           # känt ombord från denna dag i oktober (dagen efter, om det hände mitt på dagen)
    sv: str
    ru: str


FACTS = (
    Fact(1, "Sedan i somras för våra fartyg trupper och materiel till Kuba, Operation Anadyr",
         "С лета наши суда доставляют на Кубу войска и технику, операция Анадырь"),
    Fact(22, "Den 22 oktober förklarade USA:s president att robotarna på Kuba är upptäckta och att ön sätts i karantän",
         "Двадцать второго октября президент США объявил карантин Кубы"),
    Fact(25, "Sedan den 24 oktober stoppar amerikanska örlogsfartyg fartyg på väg mot Kuba",
         "С двадцать четвёртого октября американские корабли останавливают суда, идущие на Кубу"),
    Fact(28, "Den 27 oktober sköts ett amerikanskt spaningsplan ned över Kuba",
         "Двадцать седьмого октября над Кубой сбит американский самолёт-разведчик"),
)


def facts_for(day: int | None, most: int = 2) -> list[int]:
    """De senaste händelserna som är kända dagen `day` (nummer i `FACTS`), högst `most`, i tidsordning."""
    known = [i for i, f in enumerate(FACTS) if f.from_day <= (day or 1)]
    return known[-most:]
