"""Sjökortets tryckta text i webbklienten (`web/kortnamn.json`, SK1–SK4): namnen, lederna, vägarna, noterna och bottens slag.
På ett kort står namnen utan artikel ("Norwegian Sea"), i besättningens tal med ("the Norwegian Sea", `ord_platser.py`):
därför har namn som finns på båda ställena sammanhanget `|kort` (klientens `kortord`)."""
from __future__ import annotations

ORD: dict[str, str] = {
    "Norska havet|kort": "Norwegian Sea", "Barents hav|kort": "Barents Sea", "Karibiska havet|kort": "Caribbean Sea",
    "Archangelsk": "Arkhangelsk", "Arrandjupet": "Arran Deep", "Atlanten": "Atlantic Ocean", "Bill Baileybanken": "Bill Bailey Bank",
    "Björnöbanken": "Bear Island Bank", "Björnön": "Bear Island", "Bristolkanalen": "Bristol Channel",
    "Caicospassagen": "Caicos Passage", "Caicosöarna": "Caicos Islands", "Doggerbank": "Dogger Bank",
    "Dominikanska republiken": "Dominican Republic", "Fiskarhalvön": "Rybachy Peninsula", "Framsundet": "Fram Strait",
    "Färöarna": "Faroe Islands", "Färöbanken": "Faroe Bank", "Färö–Islandsryggen": "Iceland–Faroe Ridge",
    "Färö–Shetlandsrännan": "Faroe–Shetland Channel", "Gamla Bahamakanalen": "Old Bahama Channel", "Grönland": "Greenland",
    "Grönlandshavet": "Greenland Sea", "Haltenbanken": "Halten Bank", "Irland": "Ireland", "Irländska sjön": "Irish Sea",
    "Island": "Iceland", "Jan Mayenryggen": "Jan Mayen Ridge", "Jermakplatån": "Yermak Plateau", "Kandalaksja": "Kandalaksha",
    "Kap Engaño": "Cape Engaño", "Kap Maisí": "Cape Maisí", "Kap Morris Jesup": "Cape Morris Jesup", "Kap Samaná": "Cape Samaná",
    "Keltiska sjön": "Celtic Sea", "Kolahalvön": "Kola Peninsula", "Kuba": "Cuba", "Largsrännan": "Largs Channel",
    "Lousybanken": "Lousy Bank", "Mittgrundet": "Middle Bank", "Monapassagen": "Mona Passage",
    "Mouchoirbanken": "Mouchoir Bank", "Nansenbäckenet": "Nansen Basin", "Navidadbanken": "Navidad Bank",
    "Nordirland": "Northern Ireland", "Nordkanalen": "North Channel", "Nordkap": "North Cape", "Nordkapbanken": "North Cape Bank",
    "Nordpolen": "North Pole", "Nordsjön": "North Sea", "Nordöstra banken": "Northeast Bank", "Norge": "Norway",
    "Norra ishavet": "Arctic Ocean", "Orkneyöarna": "Orkney Islands", "Petjenga": "Pechenga", "Rännan": "The Channel",
    "S:t Kilda": "St Kilda", "Sankt Georgskanalen": "St George's Channel", "Seydisfjördur": "Seydisfjordur",
    "Shetlandsöarna": "Shetland Islands", "Silverbanken": "Silver Bank", "Sjuöarna": "Seven Islands", "Skottland": "Scotland",
    "Sovjetunionen": "Soviet Union", "Spetsbergenbanken": "Spitsbergen Bank", "Spetsbergen": "Spitsbergen",
    "Stantonbanken": "Stanton Bank", "Sverige": "Sweden", "Svjatoj Nos": "Svyatoy Nos", "Sydkap": "South Cape",
    "Torshamn": "Tórshavn", "Turksöarna": "Turks Islands", "Vita havet": "White Sea", "Västmannaöarna": "Westman Islands",
    "Västra banken": "West Bank", "Vöringplatån": "Vøring Plateau", "Windwardpassagen": "Windward Passage",
    "ej sjömätt": "unsurveyed",
    # lederna och vägarna till grannhaven
    "kustleden": "coastal route", "leden Liverpool–Nordamerika": "Liverpool–North America route",
    "leden New York–Panama": "New York–Panama route", "leden Reykjavik–Bergen": "Reykjavik–Bergen route",
    "leden genom Monapassagen": "route through the Mona Passage", "leden till Clyde": "route to the Clyde",
    "leden till Murmansk": "route to Murmansk",
    "till Barents hav": "to the Barents Sea", "till Barents hav genom Björnöpassagen": "to the Barents Sea by the Bear Island passage",
    "till Firth of Clyde": "to the Firth of Clyde",
    "till Firth of Clyde genom Färö-Islandspassagen": "to the Firth of Clyde by the Faroe–Iceland passage",
    "till Karibien": "to the Caribbean", "till Norska havet": "to the Norwegian Sea",
    "till Norska havet genom Björnöpassagen": "to the Norwegian Sea by the Bear Island passage",
    "till Norska havet genom Färö-Islandspassagen": "to the Norwegian Sea by the Faroe–Iceland passage",
    # noterna och kanten
    "Dimma och storm är vanliga.": "Fog and gales are common.", "Drivis kan finnas norr om Björnön.": "Drift ice may be met north of Bear Island.",
    "Efter brittiskt kort. Fyrarna efter fyrlistan 1962.": "From a British chart. Lights from the 1962 list of lights.",
    "Farleden är utprickad till Poljarnyj.": "The channel is buoyed to Polyarny.", "Få lodningar på djupt vatten.": "Few soundings in deep water.",
    "Packis året om. Kompassen är osäker så här nära polen.": "Pack ice all year. The compass is unreliable this near the pole.",
    "Streckat vatten är inte sjömätt. Båten går på grund där.": "Hatched water is unsurveyed. The boat runs aground there.",
    "Äldre mätningar. Djupen är osäkra.": "Old surveys. Depths are uncertain.",
    "Djup i meter.": "Depths in meters.", "Djup i meter, grova utanför ramen.": "Depths in meters, approximate outside the frame.",
    "Missvisning {}° väst (1962).": "Variation {}° W (1962).", "Missvisning {}° öst (1962).": "Variation {}° E (1962).",
    "över {n}": "over {}", "Ö|grad": "E", "V|grad": "W",
    "+ tillbaka till sjökortet · Esc tillbaka": "+ back to the chart · Esc back",
}

# Namn som skrivs likadant på båda språken (testet kräver att varje namn på kortet står här eller ovan)
LIKA: frozenset[str] = frozenset("""Aberdeen;Acklins;Ailsa Craig;Akureyri;Alta;Anglesey;Ardrossan;Arran;Ayr;Ayrshire;Baracoa;Barra;Belfast;Bodø;Brodick;Bute
Campbeltown;Cap-Haïtien;Cape Wrath;Cardiff;Cat Island;Cowal;Crooked Island;Dublin;Dunoon;Edinburgh;England;Fair Isle;Finland;Firth of Forth
Firth of Lorne;Frøya;Glasgow;Gourock;Great Cumbrae;Great Inagua;Guantánamo;Haiti;Hammerfest;Hitra;Holy Loch;Hopen;Höfn;Islay;Isle of Man
Jan Mayen;Jura;Kilbrannan Sound;Kildin;Kirkenes;Kristiansund;Kvitøya;Lamlash;Langanes;Largs;Lerwick;Lewis;Liverpool;Loch Fyne;Lofoten;Londonderry
Long Island;Magerøya;Malin Head;Mayaguana;Mo i Rana;Mona;Moray Firth;Mull;Mull of Kintyre;Murmansk;Namsos;Narvik;Nordostlandet;North Rona;Oban
Pentland Firth;Port-au-Prince;Puerto Plata;Puerto Rico;Rockall;Rothesay;Rum Cay;Røst;Samana Cay;San Juan;San Salvador;Santiago de Cuba
Santo Domingo;Senja;Skye;Smøla;Solway Firth;Storegga;Stornoway;Stranraer;Svalbard;Sørøya;The Minch;Tiree;Tortuga;Tromsø;Tromsøflaket;Trondheim
Troon;Træna;Vardø;Vega;Vesterålen;Vestfjorden;Wales;Wemyss Bay""".replace("\n", ";").split(";"))
