"""Stabens lägesbild på sjökortet och bilderna och banden som rör krisen (RA3, RA4; `sim/lagesbilden.py`, `sim/bevis.py`).
Slagen (JAGARE, KONVOJ …) översätts ett och ett, som i en vidarebefordrad rapport."""
from .ord_scenarier import med_punkt
from .ord_slutet import _antal

_ANTAL = {"TVÅ": "TWO", "TRE": "THREE", "FYRA": "FOUR", "FEM": "FIVE", "SEX": "SIX", "SJU": "SEVEN", "ÅTTA": "EIGHT"}
_SENDA = "ARE BEING FORWARDED TO MOSCOW"

ORD: dict[str, str] = med_punkt({
    "LÄGESBILD": "SITUATION",
    **_ANTAL,
    "{} BÅTAR HAR RAPPORTERAT {} I SAMMA OMRÅDE, SENAST KL {n}": "{} BOATS HAVE REPORTED {} IN THE SAME AREA, LAST AT {}",
    "{} BÅTAR HAR RAPPORTERAT {} OCH {} I SAMMA OMRÅDE, SENAST KL {n}": "{} BOATS HAVE REPORTED {} AND {} IN THE SAME AREA, LAST AT {}",
    "OMRÅDET LIGGER {}": "THE AREA IS {}", "RADIEN ÄR {n} SJÖMIL": "THE RADIUS IS {} MILES",
    "{}, kl. {n}": "{}, {}", "{} m.m., kl. {n}": "{} etc., {}", "transportfartyg": "transports", "ett transportfartyg": "a transport",
    "stabens lägesbild, bleknar med tiden": "the staff's situation picture, fades with time",
    "ERA BILDER ÄR SÄNDA VIDARE TILL MOSKVA": f"YOUR PICTURES {_SENDA}",
    "ERT BAND ÄR SÄNT VIDARE TILL MOSKVA": "YOUR TAPE IS BEING FORWARDED TO MOSCOW",
    "FARTYGEN LIGGER FÖR ANKAR": "THE SHIPS ARE AT ANCHOR", "DE VISAR FREDLIG SJÖFART": "THEY SHOW PEACEFUL SHIPPING",
    "EN POLARISBÅT ÄR TILL SJÖSS": "A POLARIS BOAT IS AT SEA", "DET DÄMPAR ORON": "THIS EASES THE TENSION",
    "DET SKÄRPER LÄGET": "THIS RAISES THE TENSION", "LYSSNA PÅ RADIO MOSKVA": "LISTEN TO RADIO MOSCOW",
    **{f"sände {sv} till staben": f"sent the staff {en}" for sv, en in _antal("bevis", "bevis", "piece of evidence", "pieces of evidence").items()},
})
