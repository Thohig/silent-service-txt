"""Ordboken: periskopet, kikaren, bryggan, svepens tabell, ljuset och tiden (`sim/stations/periscope.py`, `bridge.py`,
`sweep.py`, `daylight.py`, `barometer.py`, `lookout.py`, `sim/periscope.py`, `sky.py`, `weather.py`, `fmt.py`)."""
from __future__ import annotations

ORD: dict[str, str] = {
    # --- periskopet --------------------------------------------------------------------
    "bäringen måste vara 000–359": "the bearing must be 000–359",
    "vi har ingen bäring på {}": "we have no bearing on {}",
    "vi är under periskopdjup": "we're below periscope depth",
    "Kikaren": "Binoculars",
    "svep": "sweep", "titt": "look", "håller": "holding",
    "låg": "low", "hög": "high",
    "{} är nära.": "{} is close.",
    "Flygplan i sikte.": "Aircraft in sight.",
    "okänt fartyg": "unknown ship",
    "drivstation": "drift station",
    "helikopter": "helicopter", "flygplan": "aircraft",
    "plask": "splash", "vattenpelare": "water column", "explosion": "explosion", "torpedspår": "torpedo wake",

    # --- bryggan -----------------------------------------------------------------------
    "Bryggan": "Bridge",
    "bemannad, luckan öppen": "manned, hatch open",
    "luckan öppnas, {n} s": "hatch opening, {} s",
    "utryms, {n} s": "being cleared, {} s",
    "luckan stängd": "hatch closed",
    "{} skjuter mot oss.": "{} is firing on us.",
    "{} är på väg mot oss.": "{} is heading for us.",
    "{} är nära, cirka {n} sjömil.": "{} is close, about {} miles.",
    "Spegelblankt": "Flat calm", "Lugn sjö": "Calm sea", "Måttlig sjö": "Moderate sea", "Grov sjö": "Rough sea",
    "Hård sjö": "Heavy sea",
    "vind {n}": "wind force {}",

    # --- svepens tabell (många kontakter) -----------------------------------------------
    "Kontakt": "Contact", "Bäring": "Bearing", "Avstånd": "Range",
    "Vad": "What", "Kurs och fart": "Course and speed",
    "som förut": "as before",
    "ligger still": "lying still",
    "{n} nm": "{} nm",
    "{n}, {n} kn": "{}, {} kn",

    # --- månen och tiden ---------------------------------------------------------------
    "Månen är nere.": "The moon is down.",
    "Nymåne, inget månljus.": "New moon, no moonlight.",
    "Månen, {n} procent, står i {n}, det lyser på sjön åt det hållet.":
        "The moon, {} percent, bears {}, lighting up the sea in that direction.",
    "Månen, {n} procent, står i {}": "The moon, {} percent, bears {}",
    "{n} h {n} min": "{} h {} min",
    "{n} min": "{} min",
    "en halv timme": "half an hour",
}
