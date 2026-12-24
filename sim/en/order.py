"""Orderna på engelska (docs/ENGELSKA_ORDLISTA.md, avsnitt 1).

Ingen station och inget i spelet känner dem: en rad som inget svenskt mönster tar (`CommandRegistry.parse`) prövas här och
blir den svenska ordern, som tolkas som om kaptenen skrivit den. De svenska orderna prövas alltid först och betyder det de
alltid betytt; båda språken gäller oavsett vad spelaren valt.

Krockarna (samma ord på båda språken) är avgjorda så här, och handboken visar de entydiga formerna:
- `status` är maskinrapporten, som på svenska. Läget är `situation` eller `report`.
- `trim` är trimrapporten, som på svenska. Att trimma är `trim the boat`.
- `report` ensamt är läget och sänder aldrig (en sändning röjer oss): sända är `send report` eller `transmit`.
- `sound` är gränssnittets ljud, som `ljud`. Ekolodet är `sounding`.
- `s 5` är kontakten S-5 (fart har ingen enbokstavsform på engelska) och `f 5` fart 5: `f` är aldrig "fire".
"""
from __future__ import annotations

import re

N = r"(\d+(?:[.,]\d+)?)"
S = r"(s\s*-?\s*\d+)"
KN = r"(?:\s*(?:knots?|kn|kts?))?"
TILL = r"(?:let (?:the )?time run|time) (?:to|till|until)"
DIREKTIV = r"(?:directive|starpom|xo),?"
FIRE = r"(?:fire|shoot)"
RUM = {"torpedo room": "1", "cabin": "2", "captain's cabin": "2", "radio room": "4", "radio shack": "4",
       "engine room": "5", "conning tower": "tornet", "tower": "tornet", "bridge": "tornet"}
STATION = {"sonar": "sonar", "engine room": "maskin", "engineering": "maskin", "engineer": "maskin", "plot": "plott",
           "navigator": "navigatör", "nav": "navigatör", "torpedo room": "torped", "torpedo": "torped", "radio": "radio",
           "officer of the watch": "vakthavande", "oow": "vakthavande", "ood": "vakthavande", "watch officer": "vakthavande",
           "starpom": "starpom", "xo": "starpom"}
SYSTEM = {"rudder": "roder", "planes": "djuproder", "propulsion": "framdrivning", "engine": "maskin", "shaft": "axel",
          "propeller": "propeller", "screw": "propeller", "sonar": "sonar", "hydrophones": "hydrofon", "tubes": "tuber",
          "torpedo tubes": "tuber", "periscope": "periskop", "radio": "radio", "antenna": "antenn"}
UPPDRAG = {"attack": "anfall", "reconnaissance": "spaning", "recon": "spaning", "photo": "foto", "trail": "följ",
           "surveillance": "bevakning", "barrier": "bevakning"}

# signalerna till en annan båt (`sim/signaler.py`); den första för varje är den som handboken visar
SIGNAL = {"hunted": "jagad", "need help": "behöver hjälp", "coming to you": "kommer till er", "convoy in sight": "konvoj i sikte",
          "attacking": "jag anfaller", "keep clear": "håll undan", "done": "klart", "thanks": "tack",
          "we are hunted": "jagad", "being hunted": "jagad", "help": "behöver hjälp", "coming": "kommer till er",
          "convoy": "konvoj i sikte", "i am attacking": "jag anfaller", "i'm attacking": "jag anfaller", "stay clear": "håll undan",
          "thank you": "tack", "off": "av", "on": "på"}


# hjälpens grupper (`orders.HELP_GROUPS`)
HJALP = {"steering": "styrning", "navigation": "styrning", "search": "spaning", "sensors": "spaning", "reconnaissance": "spaning",
         "weapons": "vapen", "radio": "radion", "boat": "båten", "cabin": "hytten", "russian": "ryska"}


def _alt(d: dict[str, str]) -> str:
    return "|".join(sorted(map(re.escape, d), key=len, reverse=True))


# Mönstret, och den svenska ordern: `\1` är det mönstret tog. En funktion när ordet ska översättas.
ORDER: list[tuple[str, object]] = [
    # svar, förslag, tid, avbryt, hjälp
    (r"yes|y|aye aye|carry (?:it )?out|execute|do it", "ja"),
    (r"no|negative|belay that|not now", "nej"),
    (r"(?:any )?(?:recommendations?|suggestions?)\s*\??|what do you recommend\s*\??", "förslag"),
    (r"(?:other|another|next|new) (?:recommendation|suggestion)\s*\??", "annat förslag"),
    (rf"(?:recommendation|suggestion)s? from (?:the )?({_alt(STATION)})\s*\??", lambda m: f"förslag {STATION[m[1]]}"),
    (rf"({_alt(STATION)}) (?:recommendation|suggestion)s?\s*\??", lambda m: f"förslag {STATION[m[1]]}"),
    (r"time(?: compression)? (\d+)\s*x?", r"tid \1"),
    (r"(?:(?:abort|end)(?: the)? (?:mission|patrol|game|exercise)|quit)", "avbryt uppdraget"),
    (r"(?:(?:abort|end)(?: the)? (?:mission|patrol|game|exercise)|quit) confirmed", "avbryt uppdraget bekräftat"),
    (r"help|orders", "hjälp"),
    (rf"(?:help|orders)(?: (?:on|about|with))?(?: the)? ({_alt(HJALP)})", lambda m: f"hjälp {HJALP[m[1]]}"),
    # rundturen, manöverprovet, överfarten
    (r"(?:handling|maneuvering|manoeuvring) trials?", "manöverprov"),
    (r"(?:end|stop)(?: the)? (?:handling|maneuvering|manoeuvring|sea) trials?|(?:handling|maneuvering|manoeuvring|sea) trials? over",
     "manöverprov slut"),
    (r"(?:the |my )?first (?:mission|assignment|task)", "första uppdraget"),
    (r"(?:end|stop)(?: the| my)? first (?:mission|assignment|task)|first (?:mission|assignment|task) over", "första uppdraget slut"),
    (r"(?:passage|transit)", "överfart"),
    (r"(?:(?:passage|transit) )?(?:deep(?: and slow)?)", "överfart djupt"),
    (r"(?:(?:passage|transit) )?(?:fast)", "överfart fort"),
    (r"tour(?: the boat)?|tour of the boat", "rundtur"),
    (r"go on|continue|next", "vidare"),
    (r"(?:end|stop)(?: the)? tour|tour over", "rundtur slut"),
    # navigatören
    (rf"(?:course|c|steer|come to(?: course)?|heading)\s+{N}(?:\s*(?:degrees|°))?", r"kurs \1"),
    (rf"(?:come |turn )?(port|starboard|stbd)\s+{N}(?:\s*(?:degrees|°))?",
     lambda m: f"{'babord' if m[1] == 'port' else 'styrbord'} {m[2]}"),
    (rf"(?:come|turn) (left|right)\s+{N}(?:\s*(?:degrees|°))?",
     lambda m: f"{'babord' if m[1] == 'left' else 'styrbord'} {m[2]}"),
    (rf"(?:speed|sp|make(?: turns for)?|ahead)\s+{N}{KN}", r"fart \1"),
    (rf"{N}\s*(?:knots?|kn|kts?)", r"fart \1"),
    (r"(?:all )?stop(?: engines?)?", "stopp"),
    (rf"(?:astern|back)\s+{N}{KN}", r"back \1"),
    (r"(?:slow )?astern|back slow|slow back", "sakta back"),
    (r"half astern|back half", "halv back"),
    (r"full astern|back full", "full back"),
    (r"(course|speed|astern|depth)\s*-\s*(\d[\d,.]*.*)",
     lambda m: f"{ {'course': 'kurs', 'speed': 'fart', 'astern': 'back', 'depth': 'djup'}[m[1]]} -{m[2]}"),
    (rf"(?:make (?:your )?|go to |come to )?depth\s+{N}(?:\s*(?:m|met(?:er|re)s?))?", r"djup \1"),
    (r"(?:come to |go to |make )?periscope depth", "periskopdjup"),
    (r"(?:come to |go to |make )?antenna depth", "antenndjup"),
    (r"surface(?: the boat)?|take her up|bring her to the surface|to the surface", "ytläge"),
    (r"(?:take|get) a fix", "fix"),
    (r"(?:take a )?star (?:fix|sight)", "stjärnfix"),
    (r"where are we\s*\??", "position"),
    (r"(?:the )?current", "ström"),
    (r"(?:take a )?sounding|fathometer|echo sounder", "ekolod"),
    (r"(?:take an )?ice sounding|ice picture|upward sounder|ice", "isekolod"),
    (r"(?:search|look) for (?:a |the )?lead|search lead", "sök råk"),
    (r"(?:go to |make for )?(?:the )?(?:polynya|lead|opening)", "vak"),
    (r"(?:(?:go|go back|head|steer|make|(?:set )?(?:a )?course|take us|back|return) (?:to|for) |course )?"
     r"(?:(?:the )?(?:polynya|lead|opening) (?:(?:no\.?|number) ?|[oö] ?-? ?)?|[oö] ?-? ?)(\d+)", r"vak \1"),
    (r"(?:go to |course for |make for )?(?:the )?(?:drift station|north-?7)", "drivstationen"),
    (rf"attack(?: position)?(?: (?:on|at))?\s+{S}", r"anfall \1"),
    (r"(?:go to |to )?(?:the )?waiting position", "väntläget"),
    (r"(?:follow |take |go out |out )?(?:through |by )?(?:the )?(?:fairway|channel|fjord)|pilot(?: us)? out", "farleden"),
    (rf"(?:trail|follow|shadow)\s+{S}", r"följ \1"),
    (r"(?:take a )?(?:bottom|depth|sounding) fix", "bottenfix"),
    (r"(?:(?:settle|put (?:us|her)|set (?:us|her)|lie|go down) on )?(?:the )?bottom|bottom (?:us|the boat)", "botten"),
    # maskin
    (r"(?:shift to (?:the )?)?creep(?: motors?)?|electric motors?", "smygmotor"),
    (r"(?:shift to (?:the )?)?turbines?|main engines?", "turbin"),
    (r"(?:re)?start(?: up)? the reactor|start reactor|reactor (?:start|startup|on)", "starta reaktorn"),
    (r"shut ?down (?:the )?reactor|shut (?:the )?reactor down|reactor (?:shutdown|off)", "stäng reaktorn"),
    (r"emergency blow|blow all (?:main ballast|tanks|ballast)", "nödblåsning"),
    (r"engine room(?: report)?|engineering(?: report)?|damage(?: report)?", "maskin"),
    (r"ventilate(?: the boat)?|ventilation", "ventilera"),
    # vakthavande, sonar, periskopet, radarn
    (r"(?:go )?(?:below|under|beneath) (?:the )?layer", "under skiktet"),
    (r"active(?: sonar)?|go active", "aktiv sonar"),
    (r"radar sweep", "radar"),
    (r"situation|what(?:'s| is) the situation\s*\??|report", "läget"),
    (r"photo(?:graph)?s?|take (?:pictures|photographs|photos|a picture|a photograph|a photo)|camera", "foto"),
    (r"periscope|look|periscope (?:look|sweep)|up periscope", "periskop"),
    (rf"(?:periscope|look)(?: (?:at|on|to))?\s+{S}", r"periskop \1"),
    (r"(?:periscope|look)(?: (?:at|to|bearing))?\s+(\d{1,3})", r"periskop \1"),
    (r"periscope up|keep the periscope up", "periskop upp"),
    (r"down periscope|(?:periscope|scope) down|lower the periscope", "periskop ned"),
    (r"(high|low) (?:power|magnification)", lambda m: f"{'hög' if m[1] == 'high' else 'låg'} förstoring"),
    (rf"train(?: the)?(?: periscope)?(?: on| to)?\s+{S}", r"vrid periskopet mot \1"),
    (r"train(?: the)?(?: periscope)?(?: on| to)?(?: bearing)?\s+(\d{1,3})", r"vrid periskopet mot \1"),
    # radion
    (r"(?:send )?(?:a )?short report", "sänd kort rapport"),
    (rf"(?:send (?:a )?)?report (?:on |about )?{S}", r"sänd rapport om \1"),
    (r"send(?: (?:a |the )?report)?|transmit(?: (?:a |the )?report)?", "sänd rapport"),
    (r"request (?:the )?(?:relocation|transfer)(?: of)?(?: [bk]?[- ]?(\d+))?",
     lambda m: "begär omplacering" + (f" {m[1]}" if m[1] else "")),
    (r"(?:main )?staff (yes|no)(?: (?:on|to|about) (?:the )?(?:joint )?(mission|relocation))?",
     lambda m: f"staben {'ja' if m[1] == 'yes' else 'nej'}" + ("" if m[2] is None else " om uppdraget" if m[2] == "mission" else " om omplaceringen")),
    # till en av våra båtar: namnet (radion) eller kontakten (signallampan). "signal b-59 hunted" tar redan det svenska mönstret
    (r"(?:send (?:a )?)?signal (?:to )?([sbk][- ]?\d+)(?:[:,]? (.+))?", lambda m: f"signalera {m[1]}" + (f" {SIGNAL.get(m[2], m[2])}" if m[2] else "")),
    (rf"(?:hail|flash|call up)\s+{S}", r"signalera \1"),
    (rf"request (?:a )?(?:new )?(?:mission|tasking|assignment)(?: ({_alt(UPPDRAG)}))?",
     lambda m: "begär uppdrag" + (f" {UPPDRAG[m[1]]}" if m[1] else "")),
    (r"request(?: (?:a )?(?:new )?area)?(?: (.+))?", lambda m: "begär" + (f" {plats(m[1])}" if m[1] else " område")),
    (r"radio traffic", "radio"),
    (r"(?:monitor|listen to)(?: the)? traffic|radio intercept", "avlyssna"),
    (r"(?:listen to )?(?:the )?(?:radio moscow|moscow)|listen to the radio", "radio moskva"),
    (r"(?:play |listen to )?(?:kennedy(?:'?s)?(?: speech)?|(?:the )?(?:speech|tape))", "kennedys tal"),
    # plottet
    (rf"(?:solution|contact)(?: (?:on|for))?\s+{S}", r"lösning \1"),
    (r"solutions?|the plot", "plott"),
    # torpedrummet
    (rf"{FIRE}(?: (?:at|on))?\s+{S}", r"eld \1"),
    (rf"{FIRE}(?: tube)? (one|two|three|four|five|six|seven|eight|\d)\s+(?:(?:at|on)\s+)?{S}",
     lambda m: f"eld tub {siffra(m[1])} mot {m[2]}"),
    (rf"{FIRE} tube (\d),?\s+(?:on )?course\s+{N}", r"eld tub \1 kurs \2"),
    (rf"{FIRE} tubes? (\d)\s*(?:-|to|and)\s*(\d)\s+(?:(?:at|on)\s+)?{S}", r"eld tub \1-\2 mot \3"),
    (rf"(?:fire (?:a )?)?(?:salvo|spread)(?: (?:at|on))?\s+{S}", r"salva \1"),
    (r"(?:re)?load tube (\d) (?:with (?:a |an )?)?(\S+)", r"ladda tub \1 \2"),
    (r"torpedo room|torpedo", "torpedrummet"),
    (r"(?:torpedo )?tubes", "tuber"),
    (r"torpedoes(?: in the water)?|weapons running", "torpeder"),
    (rf"(?:firing|fire control) solution(?: (?:on|for))?(?:\s+{S})?", lambda m: "skjutlösning" + (f" {m[1]}" if m[1] else "")),
    (r"(?:launch |release |drop )?(?:a )?(?:decoy|countermeasures?)", "skenmål"),
    (r"cut (?:the )?wires?(?: (?:on |to )?tube (\d))?", lambda m: "kapa tråden" + (f" på tub {m[1]}" if m[1] else "")),
    # starpom, hytten, gå i båten
    (r"(?:the )?(?:starpom|xo) (?:has|take|takes) (?:the conn|the con|command|the watch)|(?:hand over|give)(?: the)? (?:command|conn)"
     r"(?: to (?:the )?(?:starpom|xo))?", "starpom har befälet"),
    (r"i (?:have|take) (?:the conn|the con|command)|(?:captain )?(?:go )?to (?:the )?control(?: room)?", "jag har befälet"),
    (r"call (?:the )?(?:control(?: room)?|starpom|xo)|status report", "lägesrapport"),
    (r"answer(?: the (?:phone|telephone))?", "svara"),
    # hytten: tiden till en händelse, och direktiven till starpom
    (rf"{TILL} (?:the )?(?:next )?(?:radio(?: schedule)?|schedule)", "tid till samband"),
    (rf"{TILL} (?:the )?(?:destination|goal|target)|{TILL} (?:we arrive|arrival)", "tid till målet"),
    (rf"{TILL} (?:the )?(?:next )?contact", "tid till kontakt"),
    (rf"{TILL} (\d{{1,2}})[:.](\d{{2}})", r"tid till \1:\2"),
    (r"carry on|let (?:the )?time run on", "fortsätt"),
    (rf"{DIREKTIV} (?:go )?(?:to )?(?:the )?post", "direktiv posten"),
    (rf"{DIREKTIV} patrol(?: here)?", "direktiv patrullera"),
    (rf"{DIREKTIV} (?:trail|follow|shadow)\s+{S}", r"direktiv följ \1"),
    (rf"{DIREKTIV} (?:keep|stay) clear", "direktiv håll undan"),
    (rf"{DIREKTIV} (?:none|no task|hold (?:the )?course)", "direktiv inget"),
    (rf"{DIREKTIV} (?:silent|quiet)", "direktiv tyst"),
    (rf"{DIREKTIV} normal", "direktiv normal"),
    (rf"{DIREKTIV} fast", "direktiv snabb"),
    (rf"{DIREKTIV} call (?:me )?(?:always|(?:at |for )?every contact)", "direktiv ring alltid"),
    (rf"{DIREKTIV} call (?:me )?(?:at |for )?warships?", "direktiv ring örlog"),
    (rf"{DIREKTIV} call (?:me )?(?:only )?(?:for )?danger(?: only)?", "direktiv ring fara"),
    # det som är borta (sömnen, mässen, korten): svaret säger vad som finns i stället
    (r"sleep|turn in|rest", "sov"),
    (r"(?:call|wake) me(?: at)? (\d{1,2})(?:[:.]?(\d{2}))?", lambda m: f"väck mig {m[1]}" + (f":{m[2]}" if m[2] else "")),
    (r"(?:(?:go )?(?:to )?|leave )(?:the )?wardroom|(?:play )?cards", "mässen"),
    (r"(?:go |walk )?to (?:the )?bunks", "gå kojerna"),
    # tiden i havet, med de andra kaptenerna (`taktfragan.tempo_text`)
    (r"ask for (?:faster |more )?time", "be om tid"), (r"time yes", "tid ja"), (r"time no", "tid nej"),
    (r"(?:go|walk) (?:to |up to |up in )?(?:the )?(?:compartment )?(\d)", r"gå till \1"),
    (rf"(?:go|walk) (?:to |up to |up in |up on )?(?:the )?({_alt(RUM)})",
     lambda m: "gå tornet" if RUM[m[1]] == "tornet" else f"gå {RUM[m[1]]}"),
    # trim, skadekontroll, rådet
    (r"trim the boat|catch a trim", "trimma"),
    (r"stop trimming|secure (?:the )?(?:trim )?pumps|no pumps", "trim stopp"),
    (r"trim report", "trim"),
    (r"hover|hold her steady|lie still", "ligg still"),
    (r"(?:convene (?:the )?)?nuclear council|prepare the (?:special weapon|nuclear warhead)|turn the keys", "kärnvapenråd"),
    (r"pump (?:the )?bilges?|start (?:the )?bilge pumps|pump (?:her )?out", "länsa"),
    (r"(?:stop|secure) (?:the )?bilge pumps|stop pumping", "läns stopp"),
    (rf"(?:repair|fix)(?: (?:the )?({_alt(SYSTEM)}))?(?: first)?", lambda m: "reparera" + (f" {SYSTEM[m[1]]}" if m[1] else "")),
    # sist: allt annat man kan gå mot är en plats på kortet
    (r"(?:course|steer|head|make|go) (?:for|to|toward|towards) (?:the )?(.+)", lambda m: f"kurs mot {plats(m[1])}"),
]
_TAL = {w: i for i, w in enumerate(("one", "two", "three", "four", "five", "six", "seven", "eight"), 1)}
_REGEX = [(re.compile(rx), sv) for rx, sv in ORDER]

# Klientens egna ord (vyerna, ljudet, talet, färgerna: web/client/src/orderrad.ts, ur ord.json): når aldrig rummet.
KLIENTORD = {
    "overview": "översikt", "control": "central", "control room": "central", "instruments": "instrument", "gauges": "instrument",
    "chart": "sjökort", "map": "sjökort", "waterfall": "sonar", "hydrophone": "sonar", "boat": "ubåt", "profile": "ubåt",
    "submarine": "ubåt", "lookout": "utsikt", "bridge": "utsikt", "periscope view": "utsikt", "compartments": "hytt",
    "compartment": "hytt", "cabin": "hytt", "log": "logg", "logbook": "logg", "world map": "världskartan", "the world map": "världskartan", "signals": "telegram", "telegrams": "telegram",
    "sound": "ljud", "sound off": "ljud av", "sound on": "ljud på",
    "sound pings all": "ljud ping alla", "sound pings important": "ljud ping viktiga", "sound pings off": "ljud ping av",
    "sound pings": "ljud ping",
    "sound alarms": "ljud larm", "sound hydrophone": "ljud hydrofon", "sound background": "ljud bakgrund",
    "speech russian": "tal ryska", "speech english": "tal svenska", "speech all": "tal allt",
    "speech calm": "tal lugnt", "speech important": "tal viktigt", "speech alarms": "tal larm", "speech off": "tal av",
    "colors": "färger", "colors light": "färger ljusa", "colors dark": "färger mörka",
    "colours": "färger", "colours light": "färger ljusa", "colours dark": "färger mörka",
    "chart light": "sjökort ljust", "chart dark": "sjökort mörkt",
}


def siffra(s: str) -> str:
    return s if s.isdigit() else str(_TAL[s])


def plats(namn: str) -> str:
    """Platsens svenska namn ur det engelska på kortet; ett okänt står kvar (och navigatören säger ifrån)."""
    from .ord_platser import svenskt
    return svenskt(namn)


def svensk_order(text: str) -> str | None:
    """Den svenska ordern för en engelsk (gemener, enkla blanksteg), eller None."""
    for rx, sv in _REGEX:
        if (m := rx.fullmatch(text)) is not None:
            return sv(m) if callable(sv) else m.expand(sv)
    return None


def ordforrad() -> list[str]:
    """Orden i de engelska orderna, för "Menade ni …?" (`CommandRegistry.guess`)."""
    return sorted({w for rx, _ in ORDER for w in re.findall(r"[a-z]{4,}", rx)})
