"""Ordboken: periskopet, kikaren, bryggan, svepens tabell, ljuset och tiden (`sim/stations/periscope.py`, `bridge.py`,
`sweep.py`, `daylight.py`, `barometer.py`, `lookout.py`, `sim/periscope.py`, `sky.py`, `weather.py`, `fmt.py`)."""
from __future__ import annotations

from .ord_order import SIGNALORD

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
    # ------------------------------------------------------------------ signallampan (KM3b, `sim/stations/lamp.py`)
    "vi är jagade": "we're being hunted", "behöver hjälp": "need help", "kommer till er": "coming to you", "konvoj i sikte": "convoy in sight",
    "jag anfaller": "I'm attacking", "klart": "done", "tack": "thanks",
    f"jag behöver signalen. Vi har {', '.join(k for k in SIGNALORD if k not in ('av', 'på'))}":
        f"I need the signal. We have {', '.join(v for k, v in SIGNALORD.items() if k not in ('av', 'på'))}",
    "vi har redan lampan mot {}": "we already have the lamp on {}",
    "säg båtens namn, till exempel signal B-59 av": "say the boat's name, for example signal B-59 off",
    "vi måste ligga i ytläge med bemannad brygga": "we have to be on the surface with the bridge manned",
    "lampan är upptagen, strax": "the lamp is busy, one moment", "vi väntar på svar från {}": "we're waiting for an answer from {}",
    "vi har ingen {b}": "we have no {}", "utkiken har ingen ubåt i ytläge i {}": "the lookout has no surfaced submarine on {}",
    "utkiken ser inte {}": "the lookout can't see {}",
}
