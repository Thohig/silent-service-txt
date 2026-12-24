"""Sonars klassningar, kontakternas ord och sonarvyn (`sim/sonar.py`, `sim/sonar_view.py`, `sim/stations/sonar_room.py`).

En klassning är ord med komma emellan ("ytfartyg, tvåskruv, trolig jagare"): orden står här vart för sig, så att varje
sammansättning går att översätta."""
ORD: dict[str, str] = {
    # det man vet
    "okänd kontakt": "unknown contact", "möjlig undervattenskontakt": "possible submerged contact",
    "undervattenskontakt": "submerged contact", "eko": "echo", "okänd typ": "unknown type",
    "ytfartyg": "surface ship", "litet": "small", "stort": "large", "stort fartyg": "large ship",
    "snabbgående": "fast-moving", "långsamt varvtal": "low revolutions", "tungt lastat": "heavily laden",
    "enskruv": "single-screw", "tvåskruv": "twin-screw", "en axel": "one shaft", "två axlar": "two shafts",
    "tre axlar": "three shafts", "ångturbin": "steam turbine", "ångturbiner": "steam turbines", "diesel": "diesel",
    "dieselgenerator": "diesel generator", "dieselgeneratorer": "diesel generators",
    "diesel-elektrisk": "diesel-electric", "atomdriven": "nuclear-powered",
    "sovjetisk": "Soviet", "sovjetisk (Projekt {n})": "Soviet (Project {})",
    # fartygen
    "jagare": "destroyer", "trolig jagare": "probable destroyer",
    "handelsfartyg": "merchant", "troligt handelsfartyg": "probable merchant",
    "bevakningsfartyg": "patrol vessel", "troligt bevakningsfartyg": "probable patrol vessel",
    "patrullbåt": "patrol boat", "trolig patrullbåt": "probable patrol boat",
    "trupptransport": "troop transport", "trolig trupptransport": "probable troop transport",
    "tankfartyg": "tanker", "fiskebåt": "fishing boat", "trolig fiskebåt": "probable fishing boat",
    "trålare": "trawler", "trolig trålare": "probable trawler",
    "till ankars": "at anchor", "fartyg till ankars": "ship at anchor",
    "troligen fartyg till ankars": "probably a ship at anchor",
    # inte "ubåt" ensamt: det är vyns ord (ord_order.py)
    "ubåt, {}": "submarine, {}", "trolig ubåt": "probable submarine", "ubåt i ytläge": "submarine on the surface",
    "ubåt i undervattensläge": "submerged submarine",
    "trolig Polarisbåt": "probable Polaris boat", "Polarisubåt i ytläge": "Polaris submarine on the surface",
    # det som inte är fartyg
    "svagt maskinbuller": "faint machinery noise", "maskinbuller": "machinery noise", "stillaliggande": "stationary",
    "hjälpmaskiner": "auxiliary machinery", "trolig drivstation": "probable drift station",
    "drivstation på isen": "drift station on the ice", "trolig isstation": "probable ice station",
    "främmande isstation": "foreign ice station", "bredbandigt brus": "broadband noise",
    "ingen tydlig maskin": "no distinct machinery", "ingen maskin": "no machinery", "isljud": "ice noise",
    "trolig isskruvning": "probable ice ridging",
    # sonarvyn, systemtavlan och djupprofilen
    "drift okänd": "drift unknown", "bäringen står": "bearing steady", "drar höger {n}°/min": "drawing right {}°/min",
    "drar vänster {n}°/min": "drawing left {}°/min", "kontakter": "contacts", "bakgrund": "background",
    "isbrus": "ice noise", "{n} dB": "{} dB", "{} (1 hot)": "{} (1 threat)",
    "{} ({n} hot)": "{} ({} threats)", "ur bruk, skadad": "out of action, damaged", "språngskikt": "layer",
    "sonaren är skadad": "the sonar is damaged",
}
