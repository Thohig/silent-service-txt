"""Stabens order som botkaptenen förstår den. Ordern läses ur översiktens rad "Ordern" (kunskapen, samma ord som
spelaren ser). Vägen dit är besättningens: navigatören föreslår kursen, vakthavande bilden, radion rapporten.

Ett nytt slags uppdrag (9.2–9.6) är en klass här: `ord` är orden i översikten (`officer.TASK_TEXT`), `handla` det
kaptenen gör själv och `svar` det han tycker om ett förslag (None: `omdome.py` avgör). Lägg den i `UPPDRAG`, det
viktigaste först; en order ingen känner igen blir en patrull. Uppdragen har inget eget tillstånd: det som ska minnas
och sparas står på `Botkapten`."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from .lage import GANGDJUP_M as NED_M
from .omdome import AVVIKER

if TYPE_CHECKING:
    from .kapten import Botkapten, Forslag
    from .lage import Lage

VAGEN_S = 600                   # på väg: kursen mot platsen igen så här ofta (sökben och undanmanövrer drar oss av den)
VAJ_NM = 10.0                   # ett hot på väg mot oss så här nära: ur vägen innan de har oss
VAJ_MAL_NM = 4.0                # ... när vi håller målet, som har sin eskort
MARSCH_NM = 10.0                # längre bort än så: marschfart på turbinen, under kavitationen på 60 m
MARSCH_KN = 8
LUGN_KN = 4
MOTE_MIN, MOTE_NM = 120, 4.0      # mötet med ett mål som rör sig: högst så långt fram, och så nära måste vi komma
TAPPAT_NM = 7.0                 # stabens läge så osäkert: konvojen är förbi, han slutar gå mot den
SKUGGA_NM = 8.0                 # skjuter han inte på ordern håller han sig så långt från konvojen och dess eskort
FIX_SIGMA_NM = 1.5              # på väg: ingen fix för mindre osäkerhet än så
EFTER_SKOTT_S = 20 * 60         # efter ett anfall: bort och tyst
SKOTT_MELLAN_S = 90             # andra torpeden, om den behövs
SKOTT_HOGST = 2                 # torpeder per anfallsorder


def moteskurs(baring: float, nm: float, rorelse: tuple[float, float] | None) -> int | None:
    """Kursen i marschfart till där målet kommer att vara, eller None: det ligger stilla eller går så sakta att "kurs mot" räcker, eller
    vi hinner aldrig fram. Bakifrån hinner vi inget som går fortare än vi: utan den här jagade han konvojen akterifrån (2026-12-25)."""
    if rorelse is None or rorelse[1] <= LUGN_KN:
        return None
    b, c = math.radians(baring), math.radians(rorelse[0])
    x, y, vx, vy = nm * math.sin(b), nm * math.cos(b), rorelse[1] * math.sin(c) / 60.0, rorelse[1] * math.cos(c) / 60.0
    nara = min(range(0, MOTE_MIN + 1, 2), key=lambda m: (max(0.0, math.hypot(x + vx * m, y + vy * m) - MARSCH_KN * m / 60.0), m))
    mx, my = x + vx * nara, y + vy * nara
    if math.hypot(mx, my) - MARSCH_KN * nara / 60.0 > MOTE_NM:
        return None
    return round(math.degrees(math.atan2(mx, my))) % 360


class Uppdrag:
    """Patrullen, och det alla uppdrag delar."""
    ord = "patrullera"
    far_anfalla = False         # får han säga ja till `anfall` och skjuta?
    framme_nm: float | None = None      # uppdraget har en plats (stabens läge): så nära är vi framme
    rorligt = False             # platsen är ett mål som rör sig: läget blir gammalt

    def handla(self, k: Botkapten, lage: Lage) -> str | None:
        """Kaptenens egen order nu, eller None."""
        return k.titt(lage) or k.ned(lage) or self.vagen(k, lage)

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        """Ja, nej eller ingen åsikt om förslaget. På väg till en plats låter vi inte skötseln dra oss därifrån."""
        if not self.pa_vag(k) or lage.jagade or lage.hot_nara or not f.typ.startswith(AVVIKER):
            return None
        return f.typ.startswith("nav.suggest.fix") and (lage.uppe or (f.sigma or 0.0) >= FIX_SIGMA_NM)

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        """Har uppdraget skäl att ligga på periskopdjup?"""
        return False

    def ser_malet(self, lage: Lage) -> bool:
        """Har plottet det vi är ute efter? Då styr besättningens förslag, inte stabens gamla läge."""
        return lage.ser_fartyg

    def vaj_nm(self, k: Botkapten, lage: Lage) -> float:
        """Så nära får ett hot komma innan han väjer."""
        return VAJ_MAL_NM if self.ser_malet(lage) else VAJ_NM

    def pa_vag(self, k: Botkapten) -> bool:
        return self.framme_nm is not None and k.plats is not None and k.plats_nm > self.framme_nm and \
            not (self.rorligt and k.plats_sigma > TAPPAT_NM)

    def vagen(self, k: Botkapten, lage: Lage) -> str | None:
        """Kursen mot stabens plats, räknad av navigatören ur besticket."""
        s = lage.status
        if k.moteskurs is not None and self.pa_vag(k) and not k.vajer(lage) and not self.ser_malet(lage) and not s.on_bottom \
                and not (lage.samband and lage.grunt):
            kurs, k.moteskurs = k.moteskurs, None       # navigatören har nyss sagt var målet är: gå dit det är på väg
            return ", ".join([f"kurs {kurs:03d}", *([f"djup {NED_M}"] if lage.grunt else []),
                              *([] if s.ordered_speed >= MARSCH_KN else ["turbin", f"fart {MARSCH_KN}"])])
        if not self.pa_vag(k) or k.vajer(lage) or self.ser_malet(lage) or lage.now - k.vagen_t < VAGEN_S or \
                s.on_bottom or lage.samband and lage.grunt:
            return None
        k.vagen_t = lage.now
        delar = [f"kurs mot {k.plats}"]
        if k.plats_nm > MARSCH_NM:
            if lage.grunt:
                delar.append(f"djup {NED_M}")           # marschfarten kaviterar där uppe
            if s.ordered_speed < MARSCH_KN:
                delar += ["turbin", f"fart {MARSCH_KN}"]
        elif s.ordered_speed > LUGN_KN:
            delar.append(f"fart {LUGN_KN}")
        return ", ".join(delar)


class Patrull(Uppdrag):
    pass


class Spaning(Uppdrag):
    ord = "rapportera"
    rorligt = True
    framme_nm = 3.0

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return lage.ser_fartyg


class Foto(Uppdrag):
    ord = "fotografera"
    framme_nm = 1.5             # kameran når 3,5 sjömil i dagsljus

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        """Fartygen vi möter på vägen är inte vår sak: inga tittar och inga ben för deras skull."""
        if f.typ.startswith(("off.suggest.convoy", "plot.suggest")) and self.pa_vag(k) and not lage.hot_nara:
            return False
        return super().svar(k, lage, f)

    def ser_malet(self, lage: Lage) -> bool:
        return False                # de ligger till ankars där staben sagt

    def vaj_nm(self, k: Botkapten, lage: Lage) -> float:
        """Ankarplatsen har sin vaktjagare."""
        return VAJ_MAL_NM if k.plats is not None and k.plats_nm <= MARSCH_NM else VAJ_NM

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return k.plats is not None and k.plats_nm < 5.0


class Anfall(Uppdrag):
    """Staben har beordrat ett anfall. Han går dit, men skjuter bara ibland och bara på en god lösning, högst två
    torpeder per order."""
    ord = "anfalla"
    rorligt = True
    far_anfalla = True
    framme_nm = 3.0

    def pa_vag(self, k: Botkapten) -> bool:
        return super().pa_vag(k) and (k.far_skjuta or k.plats_nm > SKUGGA_NM)

    def handla(self, k: Botkapten, lage: Lage) -> str | None:
        if k.far_skjuta and not lage.jagade and k.skott < SKOTT_HOGST and k.forsok < 2 * SKOTT_HOGST and \
                lage.now - max(k.skott_t, k.fraga_sedd_t) >= SKOTT_MELLAN_S:
            mal = lage.mal(k.stil.skott_nm, ej=k.ej_mal)
            order = k.skjut(lage, mal) if mal is not None else None
            if order is not None:
                return order
        return super().handla(k, lage)

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return lage.ser_fartyg


class Frakt(Uppdrag):
    """Ett sovjetiskt fraktfartyg (9.3): vakthavande räknar vägen, periskopet och bilden, radion rapporten."""
    ord = "fotografera fraktfartyget"

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        return True if f.typ.startswith("off.suggest.freight") and not lage.jagade else super().svar(k, lage, f)

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return True


class Linjen(Spaning):
    ord = "bevaka linjen"
    rorligt = False             # jagaren har sin bit av linjen
    framme_nm = 6.0


class Undkom(Uppdrag):
    """Jagarna kommer mot oss (9.3): besättningens väg undan, och tyst."""
    ord = "undkomma jagarna"

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        return True if f.typ == "off.suggest.evade" else super().svar(k, lage, f)


class Inspelning(Uppdrag):
    """Polarisbåten på band (9.4): navigatörens väntläge och sonars råd."""
    ord = "spela in ljudet"

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        if f.typ.startswith(("nav.suggest.record", "sonar.suggest.record")) and not lage.jagade:
            return True
        return False if f.typ.startswith("plot.suggest") else super().svar(k, lage, f)


class Fyrarna(Uppdrag):
    """Fixen på fyrarna (9.4): dit staben sagt, upp, fix och rapport."""
    ord = "ta fix på fyrarna"
    framme_nm = 1.2

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        return True if f.typ in ("nav.suggest.lights", "radio.suggest.lights") and not lage.jagade else super().svar(k, lage, f)

    def ser_malet(self, lage: Lage) -> bool:
        return False

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return k.plats is not None and k.plats_nm <= 2.0


class Avledning(Uppdrag):
    """Platsen att sända ifrån (KM2): dit, upp, den fulla rapporten, och bort."""
    ord = "dra fienden till oss"
    framme_nm = 2.5

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        return True if f.typ == "radio.suggest.decoy" and not lage.jagade else super().svar(k, lage, f)

    def ser_malet(self, lage: Lage) -> bool:
        return False


class Raken(Uppdrag):
    """Upp genom isen (9.5): navigatören letar råken vid platsen, upp i ytläge och rapport."""
    ord = "gå upp genom isen"
    framme_nm = 1.5

    def vagen(self, k: Botkapten, lage: Lage) -> str | None:
        return None                 # `sök råk` tar oss dit och letar: en kursorder skulle avbryta den

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        ja = ("nav.suggest.lead", "nav.suggest.lead_stop", "nav.suggest.up", "nav.vak.next", "radio.suggest.ice")
        return True if f.typ in ja and not lage.jagade else super().svar(k, lage, f)

    def ser_malet(self, lage: Lage) -> bool:
        return False

    def stannar_uppe(self, k: Botkapten, lage: Lage) -> bool:
        return k.plats is not None and k.plats_nm <= 2.0


class Svansen(Uppdrag):
    """Skuggaren akterut (9.6): vakthavandes väg undan, och upp först när vi är fria."""
    ord = "skaka av skuggaren"

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        return True if f.typ.startswith("off.suggest.tail") and not lage.jagade else super().svar(k, lage, f)


class Duell(Uppdrag):
    """Den amerikanska ubåten i sin ruta (9.6): vakthavandes sökben och radions rapport."""
    ord = "söka upp ubåten"
    framme_nm = 3.0

    def svar(self, k: Botkapten, lage: Lage, f: Forslag) -> bool | None:
        if f.typ.startswith(("off.suggest.duel", "radio.suggest.task_report")) and not lage.jagade:
            return True
        return super().svar(k, lage, f)

    def ser_malet(self, lage: Lage) -> bool:
        return False                # fartygen vi möter är inte ubåten


class Ovningsduell(Duell):
    ord = "övningsduell"


class Hem(Uppdrag):
    """Hemkallelsen: ut ur området, och inget annat."""
    ord = "ta oss ut"

    def handla(self, k: Botkapten, lage: Lage) -> str | None:
        return None


class Overfart(Uppdrag):
    """Till nästa område: navigatören tar oss till kanten, `överfart` föreslås där."""
    ord = "gå till ett annat område"

    def handla(self, k: Botkapten, lage: Lage) -> str | None:
        return None


UPPDRAG: tuple[Uppdrag, ...] = (Overfart(), Hem(), Undkom(), Svansen(), Duell(), Ovningsduell(), Inspelning(), Fyrarna(),
                                 Raken(), Avledning(), Anfall(), Frakt(), Foto(), Linjen(), Spaning(), Patrull())


def tolka(order: tuple[str, ...]) -> Uppdrag:
    """Uppdraget som gäller: det första i `UPPDRAG` som ordern nämner, annars patrullen."""
    return next((u for u in UPPDRAG if u.ord in order), UPPDRAG[-1])
