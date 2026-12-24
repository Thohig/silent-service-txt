"""Botkaptenens omdöme: svaret på besättningens förslag och frågor.

Besättningen är duktig, och säger redan nej till det som inte går ihop (`Station.vetoes`), så grundsvaret är ja.
Undantagen står här. Mätt 2026-12-20: den som smyger undan i stället för att följa besättningens råd under jakten
förlorar båten (undvik-boten 13 av 16), så under jakten gäller deras råd."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .kapten import Forslag
    from .lage import Lage
    from .uppdrag import Uppdrag

# Av vapenorderna ger han bara `eld S-x` (torpedrummet väljer tuben, aldrig kärnladdningen) och omladdning med en
# vanlig torped; allt annat som rör vapnen, kärnladdningen och rådet om den säger han aldrig, vad som än föreslås.
ELD = re.compile(r"^eld s-\d+$")
FORBJUDET = re.compile(r"\bt-?5\b|kärn|karn|atom|\bråd(et)?\b|\brad\b|nycklar|\btub\b|\btuber\b|\b(eld|skjut|avfyra|avfyr|fyr|fyra|salva)\b")
LADDA = re.compile(r"^ladda tub \d+ (?!t-?5)\S+$")
UPPAT = ("periskopdjup", "antenndjup", "ytläge", "sänd", "periskop", "foto", "radar", "vak")
SAND_NM = 12.0                  # ingen lägesrapport med ett hot på väg mot oss så här nära
# skötsel som drar båten från sin väg (uppdragen med en plats svarar själva på dem, `Uppdrag.svar`)
AVVIKER = ("nav.suggest.search", "nav.suggest.fix", "sonar.suggest.slow", "eng.suggest.creep")
INTE_FOR_OSS = ("tour.", "trial.", "first.", "train.")     # rundturen, manöverprovet, det första uppdraget och övningen är till för spelaren


def tillaten(order: str) -> bool:
    """Får botkaptenen ge ordern? Gäller allt han säger, egna order och ja på förslag."""
    return all(LADDA.match(del_) or ELD.match(del_) or not FORBJUDET.search(del_)
               for del_ in (p.strip() for p in re.split(r"[,;]| och ", order.lower())))


def uppat(order: str) -> bool:
    """Tar ordern oss upp eller sticker upp en mast?"""
    return any(p.strip().startswith(UPPAT) and p.strip() != "periskop ned" for p in order.lower().split(","))


def svara(lage: Lage, uppdrag: Uppdrag, f: Forslag) -> bool:
    """Ja eller nej på ett förslag från besättningen."""
    if not tillaten(f.order) or f.typ.startswith(INTE_FOR_OSS):
        return False
    if f.order.startswith("anfall"):
        return uppdrag.far_anfalla and not lage.jagade
    if f.order.startswith("sänd") and uppdrag.ord != "rapportera" and lage.hotet(SAND_NM) is not None:
        return False                    # en rapport pejlas, och jagaren är redan här
    if f.order == "botten" and lage.jagade:
        return False                    # stilla med en jagare över oss: han lägger bomberna där vi ligger
    if uppat(f.order) and not lage.status.under_ice and not f.larm and lage.jagade:
        return False
    return True
