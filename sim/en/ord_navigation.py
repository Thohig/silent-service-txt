"""Navigatörens skäl, kortet, isen och botten (`sim/stations/navigation/`, `plot.py`, `seabed.py`, `icemap.py`).

Skälen står mitt i en mening ("Captain, … ."): gemen först, ingen punkt."""
# det vi själva gjort som hördes, i blyerts på kortet: tecknet, ordet och klockslaget, i de former plottet skriver dem
_BLYERTS = {"aktiv ping": ("!", "active ping"), "skenmål": ("≋", "decoy"), "nödblåsning": ("▲", "emergency blow"),
            "rapport": ("R", "report"), "periskop": ("⊙", "periscope"), "omkastning": ("◂", "engine reversed"),
            "omladdning": ("¤", "reloading"), "slammer": ("≡", "clatter"), "reparation": ("h", "repairs"),
            "kollision": ("X", "collision")}

ORD: dict[str, str] = {
    # orderna som inte går
    "kursen måste vara 000–359": "the course must be 000–359",
    "giren kan vara 1–180 grader": "a turn can be 1–180 degrees",
    "djupet räknas nedåt från ytan, 0 är ytläge": "depth is counted down from the surface, 0 is surfaced",
    "farten kan inte vara negativ, för fart akterut: back 3":
        "speed can't be negative; to go astern, say astern 3",
    # botten och fixarna
    "vi vet inte djupet här. Ekolodet först": "we don't know the depth here. A sounding first",
    "botten ligger på cirka {n} meter, under provdjup": "the bottom is at about {} meters, below test depth",
    "vi har inget sjökort med djup här": "we have no chart with depths here",
    "vi lodar redan för en fix": "we're already taking soundings for a fix",
    "vi måste ha minst två knop för att lodningarna ska säga något":
        "we need at least two knots for the soundings to tell us anything",
    "vi ligger på botten": "we're on the bottom",
    "vi måste upp på periskopdjup": "we have to come up to periscope depth",
    "vi måste upp på periskopdjup för en fix": "we have to come up to periscope depth for a fix",
    "inga fyrar syns härifrån, land skymmer eller de är för långt bort":
        "no lights are visible from here; land is in the way or they're too far off",
    "ingen almanacka för området": "no almanac for the area", "molnen täcker himlen": "clouds cover the sky",
    "det är för ljust för stjärnorna, de syns först i skymningen":
        "it's too light for the stars; they won't show until dusk",
    "det är för mörkt, ingen horisont att mäta mot": "it's too dark, no horizon to measure against",
    "farten är för hög för periskopet": "we're going too fast for the periscope",
    "periskopet är skadat": "the periscope is damaged",
    "det är is ovanför, periskopet kommer inte upp": "there's ice overhead, the periscope can't go up",
    "gryning": "dawn", "skymning": "dusk", "stjärnor": "stars", "månen": "the moon",
    "grundare": "shallower", "djupare": "deeper", "runt land": "round the land",
    "lera": "mud", "sand": "sand", "klippa": "rock",
    # isen
    "öppet vatten": "open water", "nyis, cirka {n} meter": "new ice about {} meters thick",
    # vraken
    "okänt vrak": "unknown wreck", "fraktfartyg": "freighter", "eskorthangarfartyg": "escort carrier",
    "sänkt {n}": "sunk in {}",
    # platserna: ibland med gemen i meningen
    "övningsområdet": "the exercise area",
    # fyrarna på kortet
    "Pladda": "Pladda", "Holy Isle": "Holy Isle", "Lady Isle": "Lady Isle", "Little Cumbrae": "Little Cumbrae",
    "Toward Point": "Toward Point", "Cloch Point": "Cloch Point", "Holy Loch": "Holy Loch",
    "blixt var {n}:e sekund": "one flash every {} seconds", "två blixtar var {n}:e sekund": "two flashes every {} seconds",
    "tre blixtar var {n}:e sekund": "three flashes every {} seconds",
    "fyra blixtar var {n}:e sekund": "four flashes every {} seconds",
    # systemtavlan
    "djup": "depth", "kurs": "course", "fart": "speed", "bestick": "DR", "is": "ice", "Master": "Masts",
    "{n} m": "{} m", "{n} m ▸ {n} m": "{} m ▸ {} m", "{n} kn": "{} kn", "{n} kn ▸ {n} kn": "{} kn ▸ {} kn",
    "back {n} kn": "astern {} kn", "back {n} kn ▸ {n} kn": "astern {} kn ▸ {} kn",
    "{n} kn ▸ back {n} kn": "{} kn ▸ astern {} kn", "back {n} kn ▸ back {n} kn": "astern {} kn ▸ astern {} kn",
    "kaviterar": "cavitating", "± {n} nm, fix {n}": "± {} nm, fix {}", "ingen ({})": "none ({})",
    "{n} {n} kn ({})": "{} {} kn ({})", "{n} m lodat": "{} m sounded", "{n} m enligt kortet": "{} m by the chart",
    "okänd": "unknown", "is ovanför": "ice overhead", "på väg mot öppning": "heading for an opening",
    "nere": "down", "antenn": "antenna",
    "periskop uppe": "periscope up", "radar uppe": "radar up", "antenn uppe": "antenna up",
    # sjökortet och djupprofilen
    "besticket osäkert {n} nm, senaste fix {n}": "DR good to {} nm, last fix {}", "{} ±{n} nm": "{} ±{} nm",
    "Ö": "O", "Ö{n}": "O{}",        # isens öppningar: navigatören säger "opening 2"
    "Ö{n} dålig": "O{} poor", "Ö{n} osäker": "O{} fair", "Ö{n} god": "O{} good", "Ö{n} säker": "O{} firm",
    "yta": "surface", "provdjup": "test depth", "krossdjup": "crush depth",
    "{} sjönk {}": "{} sank {}", "{}: {} bäringar sedan {}": "{}: {} bearings since {}",
    "{} handelsfartyg, {n} kn": "{} merchant, {} kn", "{} osäker, {n} kn": "{} fair, {} kn",
    "{} god, {n} kn": "{} good, {} kn", "{} säker, {n} kn": "{} firm, {} kn",
    "S-{n} {n}": "S-{} {}", "S-{n} {n} ({n} min)": "S-{} {} ({} min)",
    "S-{n} {n} handelsfartyg": "S-{} {} merchant", "S-{n} {n} ({n} min) handelsfartyg": "S-{} {} ({} min) merchant",
    "snabb": "fast", "snabb {n}": "fast {}",
    **{k: v for sv, (tecken, en) in _BLYERTS.items() for k, v in {
        f"{tecken} {sv} {{n}}": f"{tecken} {en} {{}}", f"{tecken} {sv}": f"{tecken} {en}", f"{sv} {{n}}": f"{en} {{}}",
        **({} if sv in ("skenmål", "nödblåsning", "periskop") else {sv: en})}.items()},     # de tre står i ord_order
}
