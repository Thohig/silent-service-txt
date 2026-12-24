"""Slutets facit (`sim/facit.py`, `web/client/src/vyer/slutet.ts`), kamraternas bidrag i epoken (`sim/kamrater.py`) och
världskartan (`web/client/src/varldskarta.ts`)."""
from .ord_scenarier import med_punkt

_TAL = ("en", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv")
_NUM = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def _antal(ett: str, manga: str, one: str, many: str, neutrum: bool = True) -> dict[str, str]:
    """`fmt.count`: "ett örlogsfartyg", "två örlogsfartyg" … "13 örlogsfartyg"."""
    return {f"{'ett' if neutrum else 'en'} {ett}": f"one {one}",
            **{f"{sv} {manga}": f"{en} {many}" for sv, en in zip(_TAL[1:], _NUM[1:])}, f"{{n}} {manga}": f"{{}} {many}"}


# fartygen: (första gången, sedan, ett annat av samma slag)
_FARTYG = {
    ("en jagare", "jagaren"): "destroyer", ("en patrullbåt", "patrullbåten"): "patrol boat",
    ("ett bevakningsfartyg", "bevakningsfartyget"): "guard ship", ("en ubåt", "ubåten"): "submarine",
    ("en Polarisubåt", "Polarisubåten"): "Polaris submarine", ("ett patrullflygplan", "flygplanet"): "patrol aircraft",
    ("en helikopter", "helikoptern"): "helicopter", ("ett handelsfartyg", "handelsfartyget"): "merchant ship",
    ("ett tankfartyg", "tankfartyget"): "tanker", ("en trupptransport", "trupptransporten"): "troop transport",
    ("en fiskebåt", "fiskebåten"): "fishing boat", ("en sovjetisk spaningstrålare", "spaningstrålaren"): "Soviet intelligence trawler",
    ("ett fartyg till ankars", "fartyget till ankars"): "ship at anchor", ("en egen båt", "den egna båten"): "boat of our own",
    ("ett fartyg", "fartyget"): "ship",
}
_VEM: dict[str, str] = {}
for (_en, _sedan), _namn in _FARTYG.items():
    _VEM |= {_en: f"{'an' if _namn[0] in 'aeiou' else 'a'} {_namn}", _sedan: f"the {_namn}",
             _en.replace("en ", "en annan ", 1) if _en.startswith("en ") else _en.replace("ett ", "ett annat ", 1): f"another {_namn}"}
_VEM["den egna båten"] = "our own boat"

# så fann de oss (`facit.FOUND`); efter dem avståndet
_FANN = {
    "{} fick eko på {b} med sin sonar": "{} got an echo off {} on active sonar",
    "{} hörde {b} med sin sonar": "{} heard {} on passive sonar",
    "{} hörde {b}s aktiva sonar": "{} heard {}'s active sonar", "{} hörde {b} skjuta": "{} heard {} fire",
    "{} hörde buller från {b}": "{} heard noise from {}",
    "{} såg {b}s torped och sökte sig till platsen den kom från": "{} saw {}'s torpedo and made for where it came from",
    "{} såg {b}s signallampa blinka i mörkret": "{} saw {}'s signal lamp blinking in the dark",
    "{} såg {b} i ytläge": "{} sighted {} on the surface", "{} såg {b}s torn bryta ytan": "{} saw {}'s sail break the surface",
    "{} fann {b}s mast på ytan": "{} found {}'s mast on the surface", "{} pejlade {b}s radar": "{} got a bearing on {}'s radar",
    "{} pejlade {b}s sändning": "{} DF'd {}'s transmission", "{} hörde {b} med en sonarboj": "{} heard {} with a sonobuoy",
    "{} pejlade {b}s sändning på {n} sekunder": "{} DF'd {}'s transmission of {} seconds",
    "{} fick eko på {b} med en aktiv sonarboj": "{} got an echo off {} with an active sonobuoy",
    "{} kände {b}s skrov på magnetdetektorn": "{} detected {}'s hull on its magnetic detector",
    "{} fick eko på {b} med doppsonaren": "{} got an echo off {} with its dipping sonar", "{} hörde {b}": "{} heard {}",
    "{} stötte ihop med {b}": "{} ran into {}", "{} fick larm om {b}": "{} was alerted to {}",
    "{} sköt en torped mot {b}": "{} fired a torpedo at {}", "{} fällde sjunkbomber över {b}": "{} dropped depth charges on {}",
    "{} öppnade eld med kanonerna mot {b}": "{} opened fire on {} with its guns",
    "{b}s torped träffade {}": "{}'s torpedo hit {}",
}
_GJORDE = {"i ytläge, {n} knop": "on the surface, making {} knots", "på {n} meter, {n} knop": "at {} meters, making {} knots"}
_OCKSA = {"": "", ", och propellern kaviterade": ", and the propeller was cavitating", ", med en mast uppe": ", with a mast up",
          ", och propellern kaviterade, med en mast uppe": ", and the propeller was cavitating, with a mast up"}
_MER = {f"{sv}{mer}": f"{en}{more}" for sv, en in _GJORDE.items() for mer, more in _OCKSA.items() if sv[0] == "p" or not mer}

_VAG = {**{f"den {n}, kl. {{n}}": f"on the {n}{'st' if n in (1, 21, 31) else 'nd' if n in (2, 22) else 'rd' if n in (3, 23) else 'th'} at {{}}"
           for n in range(1, 32)}, "kl. {n}": "at {}"}
# datumets komma delade meningen om en båt på väg: "according to the staff on 21, kl. 19.08"
_VAG |= {f"{{}}, enligt staben {sv}": f"{{}}, according to the staff {en}" for sv, en in list(_VAG.items())}

ORD: dict[str, str] = med_punkt({
    **{k: v for k, v in _VEM.items() if k != "ubåten"}, '{} «{}»': '{} "{}"',
    "fiendens pejlstationer": "the enemy's DF stations", "hydrofonerna på botten": "the hydrophones on the bottom",
    "{} (under stabens befäl)": "{} (under staff command)",
    # ------------------------------------------------------------------ beskedet
    "{} är förlorad": "{} is lost", "{} går hem": "{} is going home", "Patrulltiden är ute för {}": "The patrol time is up for {}",
    "Patrullen är slut": "The patrol is over", "Slutrapporten": "The final report", "Vad som avgjorde": "What decided it",
    "Vad som ledde dit": "What led to it", "Hoppa över": "Skip", "{n} meter": "{} meters",
    **{f"{sv} delen": f"the {en} part" for sv, en in {
        "norra": "northern", "södra": "southern", "östra": "eastern", "västra": "western", "nordöstra": "northeastern",
        "nordvästra": "northwestern", "sydöstra": "southeastern", "sydvästra": "southwestern"}.items()}, "mitten": "the middle",
    # ------------------------------------------------------------------ det som hände
    **_FANN, **{f"{sv}, på {{}}": f"{en}, at {{}}" for sv, en in _FANN.items()},
    **{f"{sv}, på {{}} och som närmast {{}}": f"{en}, at {{}} and {{}} at the closest" for sv, en in _FANN.items()},
    **{f"{sv}, på {{}} och som närmast {{}}. Båten gick {{}}": f"{en}, at {{}} and {{}} at the closest. The boat was {{}}"
       for sv, en in _FANN.items()},
    "mindre än en halv sjömil": "less than half a mile", "1,0 sjömil": "1.0 mile",
    **{f"Båten gick {sv}": f"The boat was {en}" for sv, en in _MER.items()},
    **_MER,
    "{} rammade {b} på {n} meter": "{} rammed {} at {} meters", "{b} kolliderade med {} på {n} meter": "{} collided with {} at {} meters",
    "En sjunkbomb gick av {} från skrovet, på {n} meter": "A depth charge went off {} from the hull, at {} meters",
    "{} hade då skadat skrovet": "{} had damaged the hull by then",
    **_antal("meter", "meter", "meter", "meters"), "en meter": "one meter",
    **{k: v for k, v in _antal("sjunkbomb", "sjunkbomber", "depth charge", "depth charges", False).items()},
    "En torped från {} träffade {b} på {n} meter": "A torpedo from {} hit {} at {} meters",
    "En granat från {} träffade {b} i ytläge": "A shell from {} hit {} on the surface",
    "{b} gick under provdjupet, {n} meter, i {n} knop": "{} went below test depth, {} meters, making {} knots",
    "{b} gick på grund i {n} knop, på {n} meter": "{} ran aground at {} knots, at {} meters",
    "{b} sköt {}": "{} fired {}", "kärnladdningen": "the nuclear warhead",
    # ------------------------------------------------------------------ det besättningen trodde
    "Hördes aldrig ombord dittills": "Never heard aboard up to then", "Ombord var det {}, {}": "Aboard it was {}, {}",
    "Kontakten var tappad och avståndet okänt": "The contact was lost and the range unknown", "Avståndet var okänt": "The range was unknown",
    "Plottet sa {n} sjömil ({} lösning)": "Plot had {} miles ({} solution)",
    "Plottet sa {n} sjömil ({} lösning), sant {n}": "Plot had {} miles ({} solution); it was {}",
    # ------------------------------------------------------------------ varför uppdraget misslyckades
    "Fienden fann er aldrig": "The enemy never found you", "Ingen fiende hade med förlusten att göra": "No enemy had a part in the loss",
    "Sambandstillfället stängde innan rapporten var sänd": "The radio schedule closed before the report was sent",
    "Polarisbåten gick förbi innan bandet var klart": "The Polaris boat passed before the tape was done",
    "Konvojen gick förbi utan att ett konvojfartyg sänkts": "The convoy passed without a ship in it being sunk",
    "Båten dök i fjorden, mot ordern": "The boat dived in the fjord, against the order",
    "Den andra båtens övningstorped gick under er": "The other boat's exercise torpedo passed under you",
    "Båten låg i ytläge med fienden intill": "The boat was on the surface with the enemy alongside",
    "Tiden var ute innan uppdraget var löst": "Time ran out before the mission was accomplished",
    "sänkt av sjunkbomber": "sunk by depth charges",
    # ------------------------------------------------------------------ de sista sekunderna
    "Sjunde: vattnet är över durken. Vi stänger luckan": "Seven: the water is over the deck plates. We're shutting the hatch",
    "Femte: vi har ingen kraft. Rodren svarar inte": "Five: we have no power. The rudder and planes don't answer",
    "Första: vi hör skrovet härifrån": "One: we can hear the hull from here",
    "Sjunde svarar inte": "Seven does not answer", "Femte svarar inte": "Five does not answer",
    "Första svarar inte": "One does not answer",
    # ------------------------------------------------------------------ kamraterna i epoken (också i telegrammen, i versaler)
    **_antal("örlogsfartyg", "örlogsfartyg", "warship", "warships"),
    **_antal("konvojfartyg", "konvojfartyg", "convoy ship", "convoy ships"),
    **{k: v for k, v in _antal("ubåt", "ubåtar", "submarine", "submarines", False).items() if k != "en ubåt"},
    **{k: v for k, v in _antal("uppdrag", "uppdrag", "mission", "missions").items()},
    "sänkte {}": "sank {}", "löste {}": "completed {}", "kom inte hem": "did not come home", "patrullerade": "patrolled",
    "Båtarna i epoken": "The boats of the epoch", "Krisen löstes": "The crisis was resolved",
    # ------------------------------------------------------------------ världskartan
    **_VAG, "Världskartan": "The world map", "världskartan": "world map", "världskarta": "world map", "VÄRLDSKARTAN": "THE WORLD MAP", "ej i skala": "not to scale",
    "Världskartan finns bara i världen": "The world map exists only in the world", "världskartan (i världen)": "world map (in the world)",
    "← → väljer hav": "← → select sea", "← → välj hav": "← → select sea", "Enter till havet i listan": "Enter to the sea in the list",
    "Haven, vägarna mellan dem och våra båtar, som staben ser dem nu": "The seas, the routes between them and our boats, as the staff sees them now",
    "Enter öppnar kartan": "Enter opens the map",
    "Servern svarar inte just nu: båtarna syns när den gör det": "The server isn't answering right now: the boats will show when it does",
    "Läget är {} enligt staben {}": "The situation is {} according to the staff {}",
    "Staben har inte sagt något om läget än": "The staff has said nothing about the situation yet",
    "Er båt, {}, är här": "Your boat, {}, is here", "Er båt, {}, är i {}": "Your boat, {}, is in {}",
    "{} är på väg hit från {}": "{} is on its way here from {}", "{} är på väg härifrån till {}": "{} is on its way from here to {}",
    "enligt staben {}": "according to the staff {}", "Kaptenen är borta": "The captain is away", "kaptenen är borta": "the captain is away",
    "{} går genom {}": "{} is passing through {}", "{} genom {}": "{} through {}", "båt": "boat", "båtar": "boats",
    "Staben har inte sagt något om någon annan båt här": "The staff has said nothing about any other boat here",
    "Ingen båt här nu": "No boat here now", "Härifrån går vägen till {}": "From here the way leads to {}", "{} och till {}": "{} and to {}",
    "{}, {} och till {}": "{}, {} and to {}",
    "Karta över världens fyra hav": "Map of the world's four seas",
    "Pilarna väljer hav, och texten under kartan säger vad som finns där": "The arrows select a sea, and the text below the map says what is there",
    "haven och våra båtar": "the seas and our boats",
    "I världen öppnar världskartan kartan över haven och våra andra båtar":
        "In the world, world map opens the map of the seas and our other boats",
})
