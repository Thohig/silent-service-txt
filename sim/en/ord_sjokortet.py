"""Det tryckta på webbklientens sjökort (SK1–SK4): namnen, lederna, noterna och kanterna (web/kortnamn.json, web/sjokortsfiler.py).

Namnen som heter lika på båda språken står här ändå, så att testet ser att ingen glömts (tests/test_sjokortsfiler.py)."""
_LIKA = (
    # Karibien
    "Haiti", "Puerto Rico", "Great Inagua", "Mayaguana", "Acklins", "Crooked Island", "Long Island", "San Salvador", "Rum Cay", "Cat Island",
    "Tortuga", "Samana Cay", "Mona", "Santiago de Cuba", "Baracoa", "Cap-Haïtien", "Port-au-Prince", "Puerto Plata",
    "Santo Domingo", "San Juan",
    # Clyde
    "The Minch", "Pentland Firth", "Firth of Lorne", "Moray Firth", "Firth of Forth", "Solway Firth", "England", "Wales", "Isle of Man", "Islay",
    "Jura", "Mull", "Skye", "Lewis", "Barra", "Tiree", "Rockall", "Anglesey", "Ailsa Craig", "Glasgow", "Belfast", "Liverpool", "Dublin",
    "Londonderry", "Edinburgh", "Aberdeen", "Stornoway", "Oban", "Campbeltown", "Stranraer", "Cardiff", "Malin Head", "Mull of Kintyre",
    "Cape Wrath", "Arran", "Great Cumbrae", "Bute", "Cowal", "Ayrshire", "Dunoon", "Rothesay", "Largs", "Wemyss Bay", "Gourock",
    "Brodick", "Lamlash", "Ardrossan", "Troon", "Ayr", "Kilbrannan Sound", "Loch Fyne",
    # Norska havet, isen och passen
    "Vestfjorden", "Jan Mayen", "Lofoten", "Vesterålen", "Røst", "Træna", "Vega", "Frøya", "Hitra", "Smøla", "Trondheim", "Bodø",
    "Kristiansund", "Namsos", "Mo i Rana", "Storegga", "Svalbard", "Kvitøya", "Finland", "Spetsbergen", "Hopen", "Senja", "Sørøya", "Magerøya",
    "Tromsø", "Hammerfest", "Vardø", "Kirkenes", "Narvik", "Murmansk", "Alta", "Tromsøflaket", "North Rona", "Fair Isle", "Höfn", "Akureyri",
    "Lerwick", "Langanes", "Kildin",
)
ORD: dict[str, str] = {
    **{n: n for n in _LIKA},
    # haven och sunden
    "Atlanten": "Atlantic Ocean", "Windwardpassagen": "Windward Passage", "Monapassagen": "Mona Passage", "Caicospassagen": "Caicos Passage",
    "Gamla Bahamakanalen": "Old Bahama Channel", "Irländska sjön": "Irish Sea", "Nordsjön": "North Sea", "Keltiska sjön": "Celtic Sea",
    "Nordkanalen": "North Channel", "Sankt Georgskanalen": "St George's Channel", "Bristolkanalen": "Bristol Channel",
    "Arrandjupet": "Arran Deep", "Largsrännan": "Largs Channel", "Norra ishavet": "Arctic Ocean", "Nansenbäckenet": "Nansen Basin",
    "Framsundet": "Fram Strait", "Grönlandshavet": "Greenland Sea", "Rännan": "Deep Channel", "Vita havet": "White Sea",
    "Färö–Shetlandsrännan": "Faroe–Shetland Channel",
    # länderna, öarna och uddarna
    "Kuba": "Cuba", "Dominikanska republiken": "Dominican Republic", "Caicosöarna": "Caicos Islands", "Turksöarna": "Turks Islands",
    "Kap Maisí": "Cape Maisí", "Kap Samaná": "Cape Samaná", "Kap Engaño": "Cape Engaño",
    "Skottland": "Scotland", "Nordirland": "Northern Ireland", "Irland": "Ireland", "Orkneyöarna": "Orkney Islands",
    "Shetlandsöarna": "Shetland Islands", "S:t Kilda": "St Kilda", "Norge": "Norway", "Sverige": "Sweden", "Sovjetunionen": "Soviet Union",
    "Island": "Iceland", "Grönland": "Greenland", "Nordostlandet": "Nordaustlandet", "Sjuöarna": "Seven Islands", "Nordpolen": "North Pole",
    "Kap Morris Jesup": "Cape Morris Jesup", "Björnön": "Bear Island", "Nordkap": "North Cape", "Sydkap": "South Cape", "Färöarna": "Faroe Islands",
    "Västmannaöarna": "Westman Islands", "Seydisfjördur": "Seydisfjord", "Torshamn": "Tórshavn", "Kolahalvön": "Kola Peninsula",
    "Fiskarhalvön": "Rybachy Peninsula", "Petjenga": "Pechenga", "Kandalaksja": "Kandalaksha", "Archangelsk": "Arkhangelsk",
    "Svjatoj Nos": "Svyatoy Nos",
    # bankarna
    "Mouchoirbanken": "Mouchoir Bank", "Silverbanken": "Silver Bank", "Navidadbanken": "Navidad Bank", "Västra banken": "Western Bank",
    "Mittgrundet": "Middle Ground", "Nordöstra banken": "Northeastern Bank", "Doggerbank": "Dogger Bank", "Stantonbanken": "Stanton Banks",
    "Haltenbanken": "Halten Bank", "Vöringplatån": "Vøring Plateau", "Jan Mayenryggen": "Jan Mayen Ridge", "Jermakplatån": "Yermak Plateau",
    "Spetsbergenbanken": "Spitsbergen Bank", "Nordkapbanken": "North Cape Bank", "Björnöbanken": "Bear Island Bank", "Färöbanken": "Faroe Bank",
    "Bill Baileybanken": "Bill Bailey's Bank", "Lousybanken": "Lousy Bank", "Färö–Islandsryggen": "Iceland–Faroe Ridge",
    # lederna
    "leden New York–Panama": "New York–Panama route", "leden genom Monapassagen": "Mona Passage route",
    "leden Liverpool–Nordamerika": "Liverpool–North America route", "leden till Clyde": "route to the Clyde", "kustleden": "coastal route",
    "leden till Murmansk": "route to Murmansk", "leden Reykjavik–Bergen": "Reykjavik–Bergen route",
    # vägarna till grannhaven ("… genom Björnöpassagen" har ordboken redan)
    "till Karibien": "to the Caribbean", "till Firth of Clyde": "to the Firth of Clyde", "till Barents hav": "to the Barents Sea",
    "till Norska havet": "to the Norwegian Sea",
    # noterna och kanterna
    "Äldre mätningar. Djupen är osäkra": "Older surveys. The depths are doubtful",
    "Efter brittiskt kort. Fyrarna efter fyrlistan 1962": "From a British chart. Lights from the 1962 light list",
    "Streckat vatten är inte sjömätt. Båten går på grund där": "Hatched water is unsurveyed. The boat runs aground there",
    "ej sjömätt": "unsurveyed",
    "Få lodningar på djupt vatten": "Few soundings in deep water",
    "Packis året om. Kompassen är osäker så här nära polen": "Pack ice all year. The compass is unreliable this near the pole",
    "Drivis kan finnas norr om Björnön": "Drift ice possible north of Bear Island",
    "Dimma och storm är vanliga": "Fog and gales are common",
    "Farleden är utprickad till Poljarnyj": "The fairway is buoyed to Polyarny",
    "Djup i meter": "Depths in meters", "Djup i meter, grova utanför ramen": "Depths in meters, approximate outside the frame",
    "Missvisning {n}° väst (1962)": "Variation {}° W (1962)", "Missvisning {n}° öst (1962)": "Variation {}° E (1962)",
    "1 sjömil": "1 mile", "hydrofonlinjen": "hydrophone line", "hydrofonlinjen ±{n} nm": "hydrophone line ±{} nm",
    "över {n}": "over {}", "+ tillbaka till sjökortet": "+ back to the chart",
    "{n}° N": "{}° N", "{n}° S": "{}° S", "{n}° Ö": "{}° E", "{n}° V": "{}° W",
    "{n}° {n}′ N": "{}° {}′ N", "{n}° {n}′ S": "{}° {}′ S", "{n}° {n}′ Ö": "{}° {}′ E", "{n}° {n}′ V": "{}° {}′ W",
}
