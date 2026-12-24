"""Scenarierna (`sim/scenario/`): titlarna och beskrivningarna i väljaren, orderna, telegrammen, vaktjournalen,
sluttexterna.

Orderna står mening för mening, så att samma mening bara översätts en gång; världens order och stabens telegram under
spelet står i `ord_varlden.py`."""

def med_punkt(ord: dict[str, str]) -> dict[str, str]:
    """Också med punkten sist: en mening med komma, kolon eller "och" delas annars innan punkten tas bort (`ordbok._tr`)."""
    return {**ord, **{f"{sv}.": f"{en}." for sv, en in ord.items() if sv[-1] not in ".!?:}" and len(sv) > 15 and " " in sv
                      and (any(d in sv for d in (", ", ": ", " och ")) or sv.startswith("Den "))}}


ORD: dict[str, str] = med_punkt({
    # ------------------------------------------------------------------ väljaren: titlarna, i delar som menyn visar dem
    "oktober 1962": "October 1962", "{n} oktober 1962": "{} October 1962",
    "natten till 27 oktober 1962": "the night of 26–27 October 1962",
    "sambandsfönstret": "the radio window", "Under packisen": "Under the pack ice", "sista milen": "the last miles",
    "Duellen under isen": "The duel under the ice", "kontakt": "contact", "torpeden i vattnet": "torpedo in the water",
    "Svansen": "The tail", "i kölvattnet": "in the wake", "Jagade": "Hunted", "skarpt": "live charges",
    "Guantánamo": "Guantánamo", "grinden": "the gate", "ut med filmen": "out with the film",
    "«Клайд» – Firth of Clyde, 20 oktober 1962": "«Клайд» – Firth of Clyde, 20 October 1962",
    "Firth of Clyde": "the Firth of Clyde", "inspelningen": "the recording", "Konvojen": "The convoy",
    "skjutläge": "firing position", "motanfallet": "the counterattack", "Övning": "Exercise",
    "ut från Poljarnyj": "out from Polyarny", "i övningsområdet": "in the exercise area",
    "Provturen": "The sea trial", "från kajen i Poljarnyj": "from the pier at Polyarny",
    "Krigspatrullen": "The war patrol", "första konvojen": "the first convoy",
    "Världspatrullen norr om Kuba": "The world patrol north of Cuba", "Övningsduellen": "The exercise duel", "Övningsduellen – nytt rum": "Exercise duel – new room",
    # ------------------------------------------------------------------ beskrivningarna
    "Kort variant": "Short version", "Kriget har börjat": "The war has begun",
    "Kubakrisen. Förbli oupptäckt för en amerikansk jagare i karantänlinjen.":
        "The Cuban crisis. Remain undetected by an American destroyer on the quarantine line.",
    "En amerikansk jagare patrullerar några sjömil bort": "An American destroyer is patrolling a few miles away",
    "Sambandstillfället öppnar om fem minuter: sänd rapporten och se till att ingen har er när det stänger":
        "The radio schedule opens in five minutes: send the report, and see to it that nobody has contact on you when it closes",
    "Polarnatt vid 85° nord": "Polar night at 85° north", "Drivstationen Nord-7 har tystnat": "Drift station North-7 has "
    "gone silent",
    "Ta er dit under isen, hitta öppet vatten och gå upp": "Get there under the ice, find open water and surface",
    "En amerikansk ubåt är på väg mot samma plats": "An American submarine is heading for the same place",
    "Vakten har gått mot Nord-7 under isen i tjugo minuter":
        "The watch has been heading for North-7 under the ice for twenty minutes",
    "Stationen ligger några sjömil fram, en amerikansk ubåt är på väg dit och isen ovanför är tjock":
        "The station is a few miles ahead, an American submarine is on its way there and the ice overhead is thick",
    "En amerikansk atomubåt skyddar isön T-3 i Nord-3 och har order att sänka sovjetiska ubåtar":
        "An American nuclear submarine is guarding ice island T-3 in North-3, with orders to sink Soviet submarines",
    "Sänk den, eller ta er ut ur Nord-3 utan att den har er": "Sink it, or get out of North-3 without it holding contact on you",
    "Den amerikanska ubåten har pejlat er och är ett par sjömil bort":
        "The American submarine has a bearing on you and is a couple of miles away",
    "Den kommer att skjuta: gå undan, sänk den eller ta er ut ur Nord-3":
        "It is going to fire: evade, sink it, or get out of North-3",
    "Den amerikanska ubåten har sin lösning klar och öppnar torpedrören just som ni tar befälet":
        "The American submarine has its solution and is opening its tubes just as you take the conn",
    "Kom undan torpeden, sänk sedan ubåten eller ta er ut ur Nord-3":
        "Evade the torpedo, then sink the submarine or get out of North-3",
    "Krig, natt i Norska havet": "War, night in the Norwegian Sea",
    "Ni går mot patrullområdet i 10 knop och vakten hörde något akterut, där sonar är döv":
        "You are making 10 knots for the patrol area, and the watch heard something astern, where sonar is deaf",
    "En amerikansk ubåt skuggar er och skjuter när den har sin lösning: hitta den, sänk den eller skaka av den":
        "An American submarine is trailing you and will fire when it has its solution: find it, sink it or shake it off",
    "En amerikansk jagare har just fått kontakt och en till är på väg":
        "An American destroyer has just gained contact and another is on the way",
    "Bryt kontakten och ta er ut ur kvadrat 7 innan sjunkbomberna blir skarpa":
        "Break contact and get out of Square 7 before the depth charges turn live",
    "Jagaren fäller redan skarpa sjunkbomber och går in igen på en och en halv sjömil":
        "The destroyer is already dropping live depth charges and is coming in again from a mile and a half",
    "Kvadraten är liten, men den andra jagaren spärrar den kortaste vägen ut":
        "The square is small, but the other destroyer is blocking the shortest way out",
    "Smyg in mot den amerikanska flottbasen genom ett grunt inlopp med nät, hydrofoner och patrullbåt":
        "Creep in toward the American naval base through a shallow entrance with a net, hydrophones and a patrol boat",
    "Fotografera ankarplatsen i dagsljus och ta er ut igen": "Photograph the anchorage in daylight and get out again",
    "Ni ligger i väntläget utanför nätet och ett fartyg är på väg in mot grinden":
        "You are at the waiting position outside the net, and a ship is on its way in to the gate",
    "Ta er in bakom det och fotografera ankarplatsen": "Get in behind it and photograph the anchorage",
    "Bilderna av ankarplatsen är tagna och ni ligger innanför nätet":
        "The pictures of the anchorage are taken and you are inside the net",
    "Ett fartyg är på väg ut mot grinden": "A ship is on its way out to the gate",
    "Ta er ut förbi patrullbåten med filmen": "Get out past the patrol boat with the film",
    "In i Firth of Clyde i undervattensläge förbi Pladda och Arran mot Cumbraeöarna":
        "Into the Firth of Clyde submerged, past Pladda and Arran toward the Cumbraes",
    "Spela in en amerikansk Polarisubåt som går ut från Holy Loch, och kom ut söder om Pladda före gryningen":
        "Record an American Polaris submarine leaving Holy Loch, and be out south of Pladda before dawn",
    "Tidvatten, moln och fyrar som bara syns ibland: navigeringen är motståndet":
        "Tides, clouds and lights that show only now and then: the navigation is the opposition",
    "Ni ligger söder om Little Cumbrae utan fix sedan Pladda och tidvattnet vänder":
        "You are south of Little Cumbrae with no fix since Pladda, and the tide is turning",
    "Polarisbåten är på väg ned genom firthen: kom nära nog för tio minuter gott ljud på bandet":
        "The Polaris boat is on its way down the firth: get close enough for ten minutes of good sound on tape",
    "En eskorterad konvoj med trupper till Kuba sicksackar genom kvadrat 12":
        "An escorted convoy with troops for Cuba is zigzagging through Square 12",
    "Kom i skjutläge, sänk minst ett fartyg och bryt kontakten":
        "Reach a firing position, sink at least one ship and break contact",
    "Vakten har följt konvojen i en halvtimme och plottet har den":
        "The watch has followed the convoy for half an hour and the plot has it",
    "Ni tar befälet med målen några sjömil bort: kom i skjutläge, sänk och bryt kontakten":
        "You take the conn with the targets a few miles away: reach a firing position, sink and break contact",
    "Vakten har skjutit en salva mot konvojen och torpederna är framme om en knapp minut":
        "The watch has fired a salvo at the convoy, and the torpedoes will be there in just under a minute",
    "Eskorten vänder redan mot er: bryt kontakten": "The escort is already turning toward you: break contact",
    "Övning för att lära känna båten": "An exercise to get to know the boat",
    "Gå ut genom Kolafjorden i ytläge, möt trafiken, dyk utanför mynningen och gå igenom övningsprogrammet: periskop, fix, "
    "provdjup, smygmotor och lyssning mot ett eget bevakningsfartyg":
        "Go out through the Kola Inlet on the surface, meet the traffic, dive outside the mouth and work through the "
        "exercise program: periscope, fix, test depth, creep motor and listening on one of our own patrol vessels",
    "K-114 ligger redan på periskopdjup i övningsområdet": "K-114 is already at periscope depth in the exercise area",
    "Gå igenom resten av programmet: djup 100, provdjup, smygmotor, lyssning, övningstorped och uppstigning":
        "Work through the rest of the program: depth 100, test depth, creep motor, listening, exercise torpedo and "
        "surfacing",
    "Världens början": "Where the world begins", "Båten ligger vid kajen i Kolafjorden": "The boat is at the pier in the "
    "Kola Inlet",
    "Starpom visar er runt om ni vill, sedan går ni ut genom fjorden, dyker, tar en fix, går till provdjup och tar "
    "kontakt med "
    "ett eget bevakningsfartyg":
        "The starpom shows you around if you like; then you go out through the inlet, dive, take a fix, go to test depth "
        "and "
        "make contact with one of our own patrol vessels",
    "Patrullera kvadrat 14 norr om Kuba tills staben kallar hem er":
        "Patrol Square 14 north of Cuba until the staff recalls you",
    "Uppgifterna kommer vid sambandstillfällena: konvojer att anfalla, styrkor att rapportera, ankarplatser "
    "att fotografera":
        "The tasks come at the radio schedules: convoys to attack, forces to report, anchorages to photograph",
    "Pejlas en sändning kommer jaktgrupper och flyg": "If a transmission is DF'd, hunter groups and aircraft will come",
    "Vakten har följt den första konvojen i en halvtimme och plottet har den":
        "The watch has followed the first convoy for half an hour and the plot has it",
    "Anfall, bryt kontakten och ta emot stabens hemkallelse vid nästa sambandstillfälle; gå sedan ut ur kvadraten.":
        "Attack, break contact and receive the staff's recall at the next radio schedule; then leave the square.",
    "Prov av världen": "A trial of the world",
    "Patrullera kvadraterna norr om Kuba i två dygn": "Patrol the squares north of Cuba for two days",
    "Inget är lagt ut för er: konvojer och styrkor går genom området efter sin egen tidtabell, och staben sänder det ni "
    "kan nå "
    "vid sambandstillfällena":
        "Nothing is laid out for you: convoys and forces pass through the area on their own timetable, and the staff "
        "sends you "
        "what you can reach at the radio schedules",
    "Fienden minns det ni gör": "The enemy remembers what you do",
    "Två spelare. K-114 och K-119 söker varandra i övningsområdet med övningstorpeder; den första torpeden under den "
    "andras "
    "skrov avgör.":
        "Two players. K-114 and K-119 search for each other in the exercise area with exercise torpedoes; the first "
        "torpedo "
        "under the other's hull decides it.",
    # ------------------------------------------------------------------ ordernas huvud och fot
    "STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN": "TOP SECRET — COMMANDING OFFICER ONLY",
    "ORDER — ENDAST FÖR BEFÄLHAVAREN": "ORDERS — COMMANDING OFFICER ONLY",
    "FRÅN: MARINENS HUVUDSTAB, MOSKVA": "FROM: NAVAL MAIN STAFF, MOSCOW",
    "FRÅN: STABEN, NORRA FLOTTAN, SEVEROMORSK": "FROM: STAFF, NORTHERN FLEET, SEVEROMORSK",
    "TILL: BEFÄLHAVARE, UBÅT {}": "TO: COMMANDING OFFICER, SUBMARINE {}", "DATUM: {}": "DATE: {}",
    "{n} OKTOBER 1962": "{} OCTOBER 1962", "{n} NOVEMBER 1962": "{} NOVEMBER 1962", "SLUT": "END",
    # ------------------------------------------------------------------ ordernas meningar
    "INTA STÄLLNING I OPERATIONSOMRÅDE KVADRAT 7": "TAKE UP POSITION IN OPERATIONS AREA SQUARE 7",
    "FÖRBLI OUPPTÄCKT": "REMAIN UNDETECTED",
    "UNDVIK KONTAKT MED AMERIKANSKA ÖRLOGSFARTYG": "AVOID CONTACT WITH AMERICAN WARSHIPS",
    "RAPPORTERA FARTYGSRÖRELSER VID NÄSTA SAMBANDSTILLFÄLLE": "REPORT SHIP MOVEMENTS AT THE NEXT RADIO SCHEDULE",
    "VAPEN FÅR ENDAST ANVÄNDAS PÅ ORDER FRÅN MOSKVA": "WEAPONS MAY BE USED ONLY ON ORDERS FROM MOSCOW",
    "VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR": "WEAPONS MAY BE USED ONLY IN SELF-DEFENSE",
    "KÄRNVAPEN FÅR INTE ANVÄNDAS": "NUCLEAR WEAPONS MUST NOT BE USED",
    "NEUTRAL SJÖFART FÅR INTE ANGRIPAS": "NEUTRAL SHIPPING MUST NOT BE ATTACKED",
    "VÄDER: OSTLIG VIND 3, TILLTAGANDE TILL 4 UNDER FÖRMIDDAGEN":
        "WEATHER: EASTERLY WIND 3, INCREASING TO 4 DURING THE FORENOON",
    "VÄDER: NORDOSTLIG VIND 5, BYIG, 4–6": "WEATHER: NORTHEASTERLY WIND 5, SQUALLY, 4–6",
    "VÄDER: OSTLIG VIND {}": "WEATHER: EASTERLY WIND {}", "VÄDER: VÄSTLIG VIND {}": "WEATHER: WESTERLY WIND {}",
    "DRIVSTATIONEN NORD-7 HAR INTE HÖRTS AV SEDAN 21 OKTOBER": "DRIFT STATION NORTH-7 HAS NOT BEEN HEARD FROM SINCE 21 "
    "OCTOBER",
    "SENAST KÄND CIRKA {} SJÖMIL {} OM ERT INGÅNGSLÄGE": "LAST KNOWN ABOUT {} MILES {} OF YOUR ENTRY POSITION",
    "GÅ UNDER PACKISEN TILL NORD-7": "PROCEED UNDER THE PACK ICE TO NORTH-7",
    "GÅ UPP I ÖPPET VATTEN INTILL STATIONEN OCH UNDERSÖK": "SURFACE IN OPEN WATER BESIDE THE STATION AND INVESTIGATE",
    "LYSSNA VID VARJE SAMBANDSTILLFÄLLE": "LISTEN AT EVERY RADIO SCHEDULE",
    "AMERIKANSKA UBÅTAR KAN FINNAS UNDER ISEN": "AMERICAN SUBMARINES MAY BE UNDER THE ICE",
    "GÅ IN I FIRTH OF CLYDE I UNDERVATTENSLÄGE FÖRBI PLADDA MOT CUMBRAEÖARNA":
        "ENTER THE FIRTH OF CLYDE SUBMERGED, PAST PLADDA TOWARD THE CUMBRAES",
    "EN AMERIKANSK UBÅT AV TYP POLARIS VÄNTAS LÄMNA HOLY LOCH I NATT":
        "AN AMERICAN SUBMARINE OF THE POLARIS TYPE IS EXPECTED TO LEAVE HOLY LOCH TONIGHT",
    "SPELA IN DESS LJUD MED SONAREN: TIO MINUTER GOTT LJUD": "RECORD ITS SOUND WITH THE SONAR: TEN MINUTES OF GOOD SOUND",
    "LÄMNA FIRTHEN SÖDER OM PLADDA OUPPTÄCKT FÖRE GRYNINGEN": "LEAVE THE FIRTH SOUTH OF PLADDA UNDETECTED BEFORE DAWN",
    "FYRARNA PLADDA, HOLY ISLE, LITTLE CUMBRAE OCH TOWARD POINT LYSER":
        "THE LIGHTS AT PLADDA, HOLY ISLE, LITTLE CUMBRAE AND TOWARD POINT ARE LIT",
    "BRITTISKA OCH AMERIKANSKA PATRULLBÅTAR OCH EN HYDROFONLINJE VID CUMBRAE":
        "BRITISH AND AMERICAN PATROL BOATS AND A HYDROPHONE LINE AT CUMBRAE",
    "KRIGSTILLSTÅND RÅDER MED FÖRENTA STATERNA": "A STATE OF WAR EXISTS WITH THE UNITED STATES",
    "EN AMERIKANSK ATOMUBÅT SKYDDAR ISÖN T-3 I NORD-3, CIRKA {} SJÖMIL {} OM ER":
        "AN AMERICAN NUCLEAR SUBMARINE IS GUARDING ICE ISLAND T-3 IN NORTH-3, ABOUT {} MILES {} OF YOU",
    "DEN HAR ORDER ATT SÄNKA SOVJETISKA UBÅTAR": "IT HAS ORDERS TO SINK SOVIET SUBMARINES", "SÄNK DEN": "SINK IT",
    "KAN NI INTE, LÄMNA NORD-3 UTAN ATT DEN HAR ER": "IF YOU CANNOT, LEAVE NORTH-3 WITHOUT IT HOLDING CONTACT ON YOU",
    "KONVENTIONELLA VAPEN TILLÅTNA": "CONVENTIONAL WEAPONS AUTHORIZED", "T-5 FÅR INTE ANVÄNDAS": "T-5 MUST NOT BE USED",
    "ÖVNINGSDUELL MOT UBÅT {} I ÖVNINGSOMRÅDE {}, BARENTS HAV":
        "EXERCISE DUEL AGAINST SUBMARINE {} IN EXERCISE AREA {}, BARENTS SEA",
    "{} BÖRJAR CIRKA {} SJÖMIL {} OM ER": "{} WILL START ABOUT {} MILES {} OF YOU",
    "DEN SÖKER ER PÅ SAMMA SÄTT": "IT IS SEARCHING FOR YOU IN THE SAME WAY",
    "FINN DEN OCH SKJUT EN ÖVNINGSTORPED SOM GÅR UNDER DESS SKROV, INNAN DEN GÖR DET MOT ER":
        "FIND IT AND FIRE AN EXERCISE TORPEDO THAT PASSES UNDER ITS HULL, BEFORE IT DOES THE SAME TO YOU",
    "ÖVNINGSLEDNINGEN RÄKNAR": "EXERCISE CONTROL KEEPS SCORE", "INGA SKARPA VAPEN": "NO LIVE WEAPONS",
    "TUB 1 OCH 2 LADDADE MED ÖVNINGSTORPEDER": "TUBES 1 AND 2 LOADED WITH EXERCISE TORPEDOES",
    "TUB 1 OCH 2 LADDADE MED ÖVNINGSTORPEDER, TVÅ I RESERV":
        "TUBES 1 AND 2 LOADED WITH EXERCISE TORPEDOES, TWO IN RESERVE",
    "ÖVNINGEN SLUTAR KL {}": "THE EXERCISE ENDS AT {}",
    "{} LIGGER VID KAJEN I POLJARNYJ": "{} LIES AT THE PIER AT POLYARNY",
    "FÖRSTA UPPGIFTEN ÄR EN PROVTUR": "THE FIRST TASK IS A SEA TRIAL",
    "GÅ UT GENOM KOLAFJORDEN I YTLÄGE": "GO OUT THROUGH THE KOLA INLET ON THE SURFACE",
    "HÅLL STYRBORDS SIDA AV FARLEDEN": "KEEP TO THE STARBOARD SIDE OF THE FAIRWAY",
    "DYKNING ÄR TILLÅTEN FÖRST UTANFÖR MYNNINGEN": "DIVING IS PERMITTED ONLY OUTSIDE THE MOUTH",
    "DYK, TA EN FIX I PERISKOPET OCH GÅ TILL ÖVNINGSOMRÅDET NORR OM MYNNINGEN":
        "DIVE, TAKE A PERISCOPE FIX AND PROCEED TO THE EXERCISE AREA NORTH OF THE MOUTH",
    "GÅ TILL PROVDJUP, 300 METER": "GO TO TEST DEPTH, 300 METERS",
    "TA KONTAKT MED BEVAKNINGSFARTYGET SKR-112 PÅ UNDERVATTENSTELEFONEN OCH ANMÄL NÄR PROVTUREN ÄR KLAR":
        "CONTACT PATROL VESSEL SKR-112 ON THE UNDERWATER TELEPHONE AND REPORT WHEN THE SEA TRIAL IS COMPLETE",
    "DÄREFTER ÄR BÅTEN KLAR FÖR PATRULL": "THE BOAT IS THEN READY FOR PATROL",
    "NÄSTA ORDER GES NÄR PROVTUREN ÄR ANMÄLD": "THE NEXT ORDERS WILL BE GIVEN WHEN THE SEA TRIAL IS REPORTED",
    "LÄMNA KVADRAT 7 OUPPTÄCKT OCH FORTSÄTT TILL RESERVOMRÅDET": "LEAVE SQUARE 7 UNDETECTED AND PROCEED TO THE RESERVE "
    "AREA",
    "GÅ INTE TILL YTAN UNDER AMERIKANSK BEVAKNING": "DO NOT SURFACE UNDER AMERICAN SURVEILLANCE",
    "KARANTÄNFARTYGEN ÄR BUNDNA TILL SINA SEKTORER OCH FÖLJER SÄLLAN EFTER MER ÄN EN SJÖMIL UTANFÖR KVADRATEN":
        "THE QUARANTINE SHIPS ARE TIED TO THEIR SECTORS AND SELDOM FOLLOW MORE THAN A MILE OUTSIDE THE SQUARE",
    "VAPEN FÅR ENDAST ANVÄNDAS PÅ ORDER FRÅN MOSKVA ELLER OM NI ANGRIPS MED SKARPA VAPEN":
        "WEAPONS MAY BE USED ONLY ON ORDERS FROM MOSCOW OR IF YOU ARE ATTACKED WITH LIVE WEAPONS",
    "KARANTÄNLINJEN HAR BRUTITS": "THE QUARANTINE LINE HAS BEEN BROKEN",
    "AMERIKANSKA STYRKOR FÖRBEREDER LANDSTIGNING PÅ KUBA": "AMERICAN FORCES ARE PREPARING A LANDING ON CUBA",
    "EN KONVOJ MED TRUPPTRANSPORTER OCH EN TANKER UNDER ESKORT ÄR RAPPORTERAD CIRKA {} SJÖMIL {} OM ER, KURS CIRKA {}":
        "A CONVOY WITH TROOP TRANSPORTS AND A TANKER UNDER ESCORT IS REPORTED ABOUT {} MILES {} OF YOU, COURSE ABOUT {}",
    "DEN SICKSACKAR": "IT IS ZIGZAGGING", "SÄNK MINST ETT FARTYG": "SINK AT LEAST ONE SHIP",
    "ANFALL KONVOJEN MED KONVENTIONELLA TORPEDER": "ATTACK THE CONVOY WITH CONVENTIONAL TORPEDOES",
    "BRYT SEDAN KONTAKTEN": "THEN BREAK CONTACT",
    "AMERIKANSKA STYRKOR GÅR MOT KUBA FÖR LANDSTIGNING": "AMERICAN FORCES ARE MOVING ON CUBA FOR A LANDING",
    "K-114 PATRULLERAR {} TILLS VIDARE": "K-114 WILL PATROL {} UNTIL FURTHER ORDERS",
    "NYA UPPGIFTER SÄNDS VID SAMBANDSTILLFÄLLENA, FÖRSTA KL {}, SEDAN VAR {}:E MINUT":
        "NEW TASKS WILL BE SENT AT THE RADIO SCHEDULES, THE FIRST AT {}, THEN EVERY {} MINUTES",
    "FÖRSTA UPPGIFT: {}": "FIRST TASK: {}",
    "NÄR STABEN KALLAR HEM ER: LÄMNA KVADRATEN I UNDERVATTENSLÄGE": "WHEN THE STAFF RECALLS YOU: LEAVE THE SQUARE "
    "SUBMERGED",
    "LÄMNA POLJARNYJ KL 10.00 OCH GÅ UT GENOM KOLAFJORDEN I YTLÄGE":
        "LEAVE POLYARNY AT 10.00 AND GO OUT THROUGH THE KOLA INLET ON THE SURFACE",
    "RÄKNA MED TRAFIK I FJORDEN": "EXPECT TRAFFIC IN THE INLET",
    "GÅ TILL ÖVNINGSOMRÅDET NORR OM MYNNINGEN": "PROCEED TO THE EXERCISE AREA NORTH OF THE MOUTH",
    "GENOMFÖR PROGRAMMET: DYKNING, PERISKOPSVEP, FIX, DJUP 100, PROVDJUP 300 METER, SMYGMOTOR, LYSSNINGSÖVNING, "
    "ÖVNINGSTORPED, UPPSTIGNING":
        "CARRY OUT THE PROGRAM: DIVING, PERISCOPE SWEEP, FIX, DEPTH 100, TEST DEPTH 300 METERS, CREEP MOTOR, LISTENING "
        "EXERCISE, "
        "EXERCISE TORPEDO, SURFACING",
    "ANMÄL NÄR DET ÄR KLART": "REPORT WHEN IT IS COMPLETE",
    "BEVAKNINGSFARTYGET SKR-112 ÖVAR I OMRÅDET SOM MÅL FÖR LYSSNINGEN":
        "PATROL VESSEL SKR-112 IS EXERCISING IN THE AREA AS THE TARGET FOR THE LISTENING",
    "GÅ IN MOT INLOPPET TILL GUANTÁNAMOBUKTEN": "GO IN TOWARD THE ENTRANCE TO GUANTÁNAMO BAY",
    "FOTOGRAFERA FARTYGEN VID ANKARPLATSEN GENOM PERISKOPET": "PHOTOGRAPH THE SHIPS AT THE ANCHORAGE THROUGH THE PERISCOPE",
    "BILDERNA MÅSTE VARA GODA": "THE PICTURES MUST BE GOOD", "DAGSLJUS KRÄVS": "DAYLIGHT IS REQUIRED",
    "INLOPPET SKYDDAS AV NÄT MED GRIND, AV HYDROFONER PÅ BOTTEN OCH AV PATRULLBÅTAR":
        "THE ENTRANCE IS PROTECTED BY A NET WITH A GATE, BY HYDROPHONES ON THE BOTTOM AND BY PATROL BOATS",
    "GRINDEN ÖPPNAS FÖR FARTYG": "THE GATE IS OPENED FOR SHIPS",
    "LÄMNA OMRÅDET SÖDERUT OUPPTÄCKT MED BILDERNA": "LEAVE THE AREA TO THE SOUTH UNDETECTED WITH THE PICTURES",
    "BILDERNA ÄR ALLT": "THE PICTURES ARE EVERYTHING", "VÄGEN UT ÄR EN SENARE FRÅGA": "THE WAY OUT IS A LATER QUESTION",
    "FORTSÄTT TILL PATRULLOMRÅDET, KURS {}": "PROCEED TO THE PATROL AREA, COURSE {}",
    "AMERIKANSKA ATOMUBÅTAR ÄR RAPPORTERADE I NORSKA HAVET":
        "AMERICAN NUCLEAR SUBMARINES ARE REPORTED IN THE NORWEGIAN SEA",
    "DE SKUGGAR VÅRA UBÅTAR AKTERIFRÅN OCH SKJUTER NÄR DE HAR LÖSNING":
        "THEY TRAIL OUR SUBMARINES FROM ASTERN AND FIRE WHEN THEY HAVE A SOLUTION",
    # ------------------------------------------------------------------ vaktjournalen under ordern
    "VAKTJOURNALEN, {n}: {}": "WATCH LOG, {}: {}", "VAKTJOURNALEN: {}": "WATCH LOG: {}",
    "KAPTENEN TAR BEFÄLET": "THE CAPTAIN TAKES THE CONN",
    "NORD-7 SÄNDE NÖDSIGNAL, PEJLAD": "NORTH-7 SENT A DISTRESS SIGNAL, BEARING TAKEN",
    "VAKTHAVANDE HAR GÅTT MOT STATIONEN I TJUGO MINUTER UNDER ISEN":
        "THE OFFICER OF THE WATCH HAS BEEN HEADING FOR THE STATION UNDER THE ICE FOR TWENTY MINUTES",
    "SÖDER OM LITTLE CUMBRAE PÅ 50 METER, ÖVER SKIKTET, SMYGMOTOR":
        "SOUTH OF LITTLE CUMBRAE AT 50 METERS, ABOVE THE LAYER, CREEP MOTOR",
    "INGEN FIX SEDAN PLADDA": "NO FIX SINCE PLADDA",
    "SONAR HAR ETT YTFARTYG I NORR, EN AXEL": "SONAR HAS A SURFACE SHIP TO THE NORTH, ONE SHAFT",
    "AMERIKANSKA UBÅTEN HÖRS NÄRA": "THE AMERICAN SUBMARINE IS HEARD CLOSE BY",
    "DEN HAR TROLIGEN PEJLAT OSS": "IT PROBABLY HAS A BEARING ON US", "SMYGMOTOR, 150 METER": "CREEP MOTOR, 150 METERS",
    "AMERIKANSKA UBÅTEN HÖRS NÄRA OCH TYSTNAR": "THE AMERICAN SUBMARINE WAS HEARD CLOSE BY AND HAS GONE QUIET",
    "DEN STÅR STILL OCH LYSSNAR": "IT IS LYING STILL AND LISTENING",
    "JAGAREN HAR FÄLLT SKARPA SJUNKBOMBER I NÄRHETEN": "THE DESTROYER HAS DROPPED LIVE DEPTH CHARGES NEARBY",
    "DEN GÅR IN IGEN": "IT IS COMING IN AGAIN",
    "VAKTHAVANDE HAR GÅTT PÅ PERISKOPDJUP SEDAN 06.30 OCH FÖLJT KONVOJEN":
        "THE OFFICER OF THE WATCH HAS BEEN AT PERISCOPE DEPTH SINCE 06.30, FOLLOWING THE CONVOY",
    "VAKTHAVANDE FÖLJER KONVOJEN PÅ PERISKOPDJUP MED ORDER ATT ANFALLA DET FÖRSTA STORA FARTYGET INOM RÄCKHÅLL":
        "THE OFFICER OF THE WATCH IS FOLLOWING THE CONVOY AT PERISCOPE DEPTH, WITH ORDERS TO ATTACK THE FIRST LARGE SHIP "
        "WITHIN REACH",
    "EN JAGARE PATRULLERAR NÄRA": "A DESTROYER IS PATROLLING CLOSE BY",
    "VAKTHAVANDE HAR GÅTT PÅ SMYGMOTOR OCH PLOTTAT DEN":
        "THE OFFICER OF THE WATCH HAS BEEN RUNNING ON THE CREEP MOTOR AND PLOTTING IT",
    "RAPPORTEN SKA SÄNDAS VID SAMBANDSTILLFÄLLET {n}–{n}": "THE REPORT IS TO BE SENT AT THE RADIO SCHEDULE {}–{}",
    "K-114 LIGGER PÅ PERISKOPDJUP I ÖVNINGSOMRÅDET": "K-114 IS AT PERISCOPE DEPTH IN THE EXERCISE AREA",
    "DYKNING, PERISKOPSVEP OCH FIX ÄR GENOMFÖRDA": "DIVING, PERISCOPE SWEEP AND FIX ARE COMPLETE",
    "KAPTENEN TAR BEFÄLET FÖR RESTEN AV PROGRAMMET": "THE CAPTAIN TAKES THE CONN FOR THE REST OF THE PROGRAM",
    "VI LIGGER I VÄNTLÄGET UTANFÖR NÄTET": "WE ARE AT THE WAITING POSITION OUTSIDE THE NET",
    "ETT FARTYG ÄR PÅ VÄG IN MOT GRINDEN": "A SHIP IS ON ITS WAY IN TO THE GATE",
    "BILDERNA AV ANKARPLATSEN ÄR TAGNA": "THE PICTURES OF THE ANCHORAGE ARE TAKEN", "VI LIGGER INNANFÖR NÄTET": "WE ARE "
    "INSIDE THE NET",
    "ETT FARTYG ÄR PÅ VÄG UT MOT GRINDEN": "A SHIP IS ON ITS WAY OUT TO THE GATE",
    "SVAGT METALLISKT LJUD": "FAINT METALLIC SOUND", "AKTERUT, GICK INTE ATT FÖLJA": "ASTERN, COULD NOT BE FOLLOWED",
    "TURBIN, 10 KNOP, 100 METER": "TURBINE, 10 KNOTS, 100 METERS",
    # ------------------------------------------------------------------ telegrammen
    "FRÅN HUVUDSTABEN": "FROM NAVAL MAIN STAFF", "INGEN ÄNDRING": "NO CHANGE",
    "NORD-7 SÄNDE KORT NÖDSIGNAL KL 02:40": "NORTH-7 SENT A SHORT DISTRESS SIGNAL AT 02:40",
    "POSITION CIRKA {} SJÖMIL ÖST OCH {} SJÖMIL NORR I NORD-3": "POSITION ABOUT {} MILES EAST AND {} MILES NORTH IN "
    "NORTH-3",
    "ISEN DRIVER": "THE ICE IS DRIFTING", "TA ER DIT OCH GÅ UPP": "GET THERE AND SURFACE",
    "AMERIKANSK ATOMUBÅT TROLIGEN PÅ VÄG MOT NORD-7": "AMERICAN NUCLEAR SUBMARINE PROBABLY HEADING FOR NORTH-7",
    "VAPENANVÄNDNING EJ AUKTORISERAD": "USE OF WEAPONS NOT AUTHORIZED",
    "RAPPORTERA NÄR NI NÅTT NORD-7": "REPORT WHEN YOU HAVE REACHED NORTH-7",
    "POLARISBÅTEN HAR BUNKRAT VID DEPÅFARTYGET": "THE POLARIS BOAT HAS REPLENISHED ALONGSIDE THE TENDER",
    "AVGÅNG TROLIG EFTER MIDNATT": "DEPARTURE PROBABLE AFTER MIDNIGHT",
    "INSPELNINGEN ÄR AV STÖRSTA VIKT": "THE RECORDING IS OF THE GREATEST IMPORTANCE",
    "KRIGSTILLSTÅND KVARSTÅR": "THE STATE OF WAR CONTINUES",
    "AMERIKANSK UBÅT VID T-3 HAR SÄNKT B-75 I NORD-2": "THE AMERICAN SUBMARINE AT T-3 HAS SUNK B-75 IN NORTH-2",
    "AMERIKANSKA JAGARE HAR FÄLLT SJUNKBOMBER MOT VÅRA UBÅTAR I FLERA KVADRATER":
        "AMERICAN DESTROYERS HAVE DROPPED DEPTH CHARGES ON OUR SUBMARINES IN SEVERAL SQUARES",
    "LÄMNA KVADRAT 7": "LEAVE SQUARE 7",
    "KÄRNVAPEN FÅR ANVÄNDAS ENDAST OM NI ANGRIPS MED SKARPA SJUNKBOMBER":
        "NUCLEAR WEAPONS MAY BE USED ONLY IF YOU ARE ATTACKED WITH LIVE DEPTH CHARGES",
    "SIGNALSJUNKBOMBER ÄR INGET ANGREPP": "SIGNAL DEPTH CHARGES ARE NOT AN ATTACK",
    "KONVOJEN HAR SETTS AV SPANINGSFLYG": "THE CONVOY HAS BEEN SIGHTED BY RECONNAISSANCE AIRCRAFT",
    "INGEN ÄNDRING I ORDERN": "NO CHANGE TO THE ORDERS",
    "AMERIKANSKA STYRKOR UPPRÄTTHÅLLER KARANTÄN": "AMERICAN FORCES ARE MAINTAINING THE QUARANTINE",
    "FARTYG KAN ANVÄNDA SMÅ SIGNALSJUNKBOMBER FÖR ATT TVINGA UPP UBÅTAR":
        "SHIPS MAY USE SMALL SIGNAL DEPTH CHARGES TO FORCE SUBMARINES TO SURFACE",
    "SVARA EJ": "DO NOT REPLY",
    "RAPPORTERA OBSERVERADE FARTYGSRÖRELSER VID FÖRSTA MÖJLIGA SAMBANDSTILLFÄLLE":
        "REPORT OBSERVED SHIP MOVEMENTS AT THE FIRST POSSIBLE RADIO SCHEDULE",
    "B-36 PATRULLERAR ÖSTRA DELEN AV KVADRAT 7": "B-36 IS PATROLLING THE EASTERN PART OF SQUARE 7",
    "SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR": "DO NOT FIRE ON UNIDENTIFIED SUBMARINES",
    "FLERA AMERIKANSKA FARTYG HAR ANLÄNT TILL GUANTÁNAMO": "SEVERAL AMERICAN SHIPS HAVE ARRIVED AT GUANTÁNAMO",
    "BILDERNA ÄR AV STÖRSTA VIKT": "THE PICTURES ARE OF THE GREATEST IMPORTANCE",
    # ------------------------------------------------------------------ sluttexterna
    "Tiden är ute": "Time has run out", "Kaptenen har avbrutit uppdraget": "The captain has aborted the mission",
    "Kaptenen har avbrutit patrullen": "The captain has broken off the patrol",
    "Kaptenen har avbrutit övningen": "The captain has aborted the exercise",
    "Kaptenen har avbrutit provturen": "The captain has aborted the sea trial",
    "Kaptenen har avbrutit. {} lämnar {}.": "The captain has aborted the mission. {} is leaving {}.",
    "Kaptenen har avbrutit. {} lämnar {} i förtid.": "The captain has aborted the mission. {} is leaving {} early.",
    "firthen": "the firth", "kvadraten": "the square",
    "{} är förlorad i {} med hela besättningen": "{} is lost in {} with all hands",
    "{} är förlorad norr om Kuba med hela besättningen": "{} is lost north of Cuba with all hands",
    "K-114 är förlorad under isen med hela besättningen": "K-114 is lost under the ice with all hands",
    "K-114 är förlorad utanför Guantánamo med hela besättningen": "K-114 is lost off Guantánamo with all hands",
    "K-114 är förlorad med hela besättningen": "K-114 is lost with all hands",
    "K-114 är sänkt under isen i Nord-3 med hela besättningen": "K-114 has been sunk under the ice in North-3 with all "
    "hands",
    "K-114 är sänkt i Norska havet med hela besättningen": "K-114 has been sunk in the Norwegian Sea with all hands",
    "Kriget har börjat i kvadrat 7": "The war has begun in Square 7",
    "K-114 har gått upp genom isen vid Nord-7": "K-114 has surfaced through the ice at North-7",
    "En landstigningsgrupp går ut över isen mot de mörka barackerna":
        "A landing party is heading out over the ice toward the dark huts",
    "Patrullen är slut utan att K-114 nått Nord-7": "The patrol is over without K-114 having reached North-7",
    "Ubåten lämnar område Nord-3 under isen": "The submarine is leaving area North-3 under the ice",
    "K-114 lämnar område Nord-3 i förtid": "K-114 is leaving area North-3 early",
    "Den amerikanska ubåten är sänkt under isen": "The American submarine has been sunk under the ice",
    "Den amerikanska ubåten är sänkt under isen. Vad som händer nu avgörs inte längre i Nord-3.":
        "The American submarine has been sunk under the ice. What happens now is no longer decided in North-3.",
    "Vad som händer nu avgörs inte längre i Nord-3": "What happens now is no longer decided in North-3",
    "K-114 har inte kommit upp vid Nord-7, och den amerikanska ubåten är redan där":
        "K-114 has not surfaced at North-7, and the American submarine is already there",
    "K-114 har lämnat Firth of Clyde med inspelningen av Polarisbåten":
        "K-114 has left the Firth of Clyde with the recording of the Polaris boat",
    "Bandet går till Moskva med första tillfälle": "The tape goes to Moscow at the first opportunity",
    "Inspelningen av Polarisbåten är klar": "The recording of the Polaris boat is complete",
    "Nu återstår vägen ut förbi Pladda": "What remains is the way out past Pladda",
    "Polarisbåten har passerat Pladda och gått ut till havs": "The Polaris boat has passed Pladda and gone out to sea",
    "K-114 fick ingen användbar inspelning": "K-114 got no usable recording",
    "K-114 har gått på grund i Firth of Clyde": "K-114 has run aground in the Firth of Clyde",
    "Hon måste upp, och upptäckten är ett faktum": "She has to surface, and discovery is a fact",
    "Det ljusnar över Arran": "It is getting light over Arran",
    "K-114 är fortfarande inne i firthen": "K-114 is still inside the firth",
    "Ett fartyg i Firth of Clyde är sänkt": "A ship has been sunk in the Firth of Clyde", "Det är krig": "It is war",
    "Brytljuden från den amerikanska ubåten tystnar under isen":
        "The breaking-up noises from the American submarine fade away under the ice",
    "K-114 har vunnit duellen i Nord-3": "K-114 has won the duel in North-3",
    "K-114 har brutit kontakten och lämnat Nord-3": "K-114 has broken contact and left North-3",
    "Den amerikanska ubåten lyssnar fortfarande vid T-3": "The American submarine is still listening at T-3",
    "K-114 är kvar i Nord-3 och den amerikanska ubåten lever": "K-114 is still in North-3 and the American submarine is "
    "alive",
    "K-114 lämnar Nord-3": "K-114 is leaving North-3",
    "Den amerikanska ubåten har fortfarande kontakt med K-114 i Nord-3":
        "The American submarine still has contact on K-114 in North-3",
    "K-114 lever, men den amerikanska ubåten har fortfarande kontakt i Nord-3":
        "K-114 is alive, but the American submarine still has contact in North-3",
    "övningsområde {}": "exercise area {}",
    "Övningsledningen: {}s övningstorped gick under {}. {} har vunnit övningsduellen.":
        "Exercise control: {}'s exercise torpedo passed under {}. {} has won the exercise duel.",
    "Övningstiden är ute": "The exercise time has run out",
    "Ingen av båtarna fick en träff; duellen är oavgjord": "Neither boat scored a hit; the duel is a draw",
    "Ingen av båtarna fick en träff": "Neither boat scored a hit", "duellen är oavgjord": "the duel is a draw",
    "{} är förlorad i Barents hav. Övningen avbryts.": "{} is lost in the Barents Sea. The exercise is called off.",
    "Kaptenen på {} har avbrutit övningen": "The captain of {} has aborted the exercise",
    "Provturen är genomförd. {} och besättningen är klara för patrull. Staben i Severomorsk är nöjd.":
        "The sea trial is complete. {} and the crew are ready for patrol. The staff at Severomorsk is satisfied.",
    "Tiden är ute och {} har inte anmält provturen. Staben i Severomorsk vill ha en förklaring.":
        "Time has run out and {} has not reported the sea trial. The staff at Severomorsk wants an explanation.",
    "Ett sovjetiskt fartyg har sänkts under provturen. {} går in till Poljarnyj, och befälhavaren kallas till staben.":
        "A Soviet ship was sunk during the sea trial. {} is going in to Polyarny, and the commanding officer is summoned "
        "to "
        "the staff.",
    "Kaptenen har avbrutit provturen. {} går tillbaka till kajen i Poljarnyj.":
        "The captain has aborted the sea trial. {} is returning to the pier at Polyarny.",
    "En annan av våra båtar är förlorad. {} går tillbaka till Poljarnyj.":
        "Another of our boats is lost. {} is returning to Polyarny.",
    "K-114 har brutit kontakten och lämnat kvadrat 7": "K-114 has broken contact and left Square 7",
    "Bakom er pingar jagarna på tomt vatten": "Behind you the destroyers are pinging on empty water",
    "Gryningen kommer och K-114 är fortfarande kvar i kvadrat 7": "Dawn is coming and K-114 is still in Square 7",
    "Uppdraget har misslyckats": "The mission has failed", "Båda jagarna är sänkta": "Both destroyers have been sunk",
    "Jagarna har fortfarande K-114 inne i kvadrat 7": "The destroyers still have K-114 inside Square 7",
    "Fler fartyg är på väg": "More ships are on the way", "Sjunkbomberna har krossat skrovet": "The depth charges have "
    "crushed the hull",
    "K-114 har sänkt fartyg ur konvojen och brutit kontakten": "K-114 has sunk shipping in the convoy and broken contact",
    "Bakom er brinner det på horisonten": "Behind you there are fires on the horizon",
    "Konvojen har passerat": "The convoy has passed", "K-114 kom aldrig till skott": "K-114 never got a shot off",
    "Trupperna når Kuba": "The troops will reach Cuba",
    "Konvojen är borta och K-114 har inte fullgjort ordern": "The convoy is gone and K-114 has not carried out the orders",
    "Hela konvojen och dess eskort är sänkta": "The entire convoy and its escort have been sunk",
    "Kriget till sjöss har börjat på allvar": "The war at sea has begun in earnest",
    "K-114 har sänkt ett neutralt fartyg": "K-114 has sunk a neutral ship",
    "Huvudstaben kallar hem befälhavaren för att stå till svars":
        "The Main Staff is recalling the commanding officer to answer for it",
    "Salvan missade och konvojen har passerat": "The salvo missed and the convoy has passed",
    "Eskorten har fortfarande K-114 och konvojen är borta": "The escort still has K-114 and the convoy is gone",
    "Krigspatrullen är slut": "The war patrol is over",
    "Rapporten är sänd och kvitterad, och jagaren söker på fel ställe":
        "The report has been sent and acknowledged, and the destroyer is searching in the wrong place",
    "Huvudstaben vet nu var de amerikanska fartygen går": "The Main Staff now knows where the American ships are",
    "Sambandstillfället stängde utan rapport från K-114": "The radio schedule closed without a report from K-114",
    "Huvudstaben vet inte var de amerikanska fartygen går": "The Main Staff does not know where the American ships are",
    "Rapporten gick fram, men jagaren har fortfarande K-114": "The report got through, but the destroyer still has K-114",
    "Kvadrat 7 är förlorad som spaningsområde": "Square 7 is lost as a reconnaissance area",
    "Övningsprogrammet är genomfört": "The exercise program is complete",
    "K-114 ligger i ytläge i övningsområdet och anmäler till staben i Severomorsk":
        "K-114 is on the surface in the exercise area and is reporting to the staff at Severomorsk",
    "Båten och besättningen är klara för patrull": "The boat and the crew are ready for patrol",
    "Tiden är ute innan programmet var genomfört; staben i Severomorsk vill ha en förklaring.":
        "Time ran out before the program was complete; the staff at Severomorsk wants an explanation.",
    "K-114 har dykt inne i Kolafjorden, mot ordern": "K-114 dived inside the Kola Inlet, against orders",
    "Övningen avbryts och befälhavaren kallas till staben":
        "The exercise is called off and the commanding officer is summoned to the staff",
    "K-114 har gått på grund. Övningen avbryts; båten går tillbaka till Poljarnyj för dockning.":
        "K-114 has run aground. The exercise is called off; the boat is returning to Polyarny for docking.",
    "Ett sovjetiskt fartyg har sänkts under övningen": "A Soviet ship was sunk during the exercise",
    "Befälhavaren kallas till staben": "The commanding officer is summoned to the staff",
    "K-114 går tillbaka till Poljarnyj": "K-114 is returning to Polyarny",
    "K-114 har lämnat inloppet med bilderna av ankarplatsen": "K-114 has left the entrance with the pictures of the "
    "anchorage",
    "Filmen framkallas ombord; i Moskva väntar man på dem.": "The film is being developed on board; Moscow is waiting for "
    "them.",
    "Filmen framkallas ombord": "The film is being developed on board", "i Moskva väntar man på dem": "Moscow is waiting "
    "for them",
    "K-114 lämnar Guantánamo utan de bilder huvudstaben ville ha":
        "K-114 is leaving Guantánamo without the pictures the Main Staff wanted",
    "Fartygen i Guantánamobukten är sänkta": "The ships in Guantánamo Bay have been sunk",
    "Bilderna av ankarplatsen är tagna": "The pictures of the anchorage are taken",
    "K-114 ligger innanför nätet i Guantánamobukten med filmen ombord":
        "K-114 is inside the net in Guantánamo Bay with the film on board",
    "Fartyget har passerat och grinden är stängd": "The ship has passed and the gate is closed",
    "K-114 har inte kommit nära nog för bilderna": "K-114 did not get close enough for the pictures",
    "K-114 har tagit sig ut förbi nätet och hydrofonerna med bilderna av ankarplatsen":
        "K-114 has made it out past the net and the hydrophones with the pictures of the anchorage",
    "K-114 är kvar i inloppet med filmen, och fler fartyg letar efter henne":
        "K-114 is still in the entrance with the film, and more ships are looking for her",
    "Brytljuden från den amerikanska ubåten tystnar akter om er":
        "The breaking-up noises from the American submarine fade away astern of you",
    "K-114 fortsätter mot patrullområdet utan svans": "K-114 continues toward the patrol area without a tail",
    "Den amerikanska ubåten har tappat K-114": "The American submarine has lost K-114",
    "Den amerikanska ubåten har tappat K-114. Ni fortsätter mot patrullområdet utan svans.":
        "The American submarine has lost K-114. You continue toward the patrol area without a tail.",
    "Ni fortsätter mot patrullområdet utan svans": "You continue toward the patrol area without a tail",
    "Den amerikanska ubåten har fortfarande kontakt med K-114": "The American submarine still has contact on K-114",
    # ------------------------------------------------------------------ besättningen (graden och namnet)
    "Starsjina": "Starshina", "Mitjman": "Michman", "Löjtnant": "Lieutenant", "Kaptenlöjtnant": "Captain-Lieutenant",
    "Kapten 3:e rang": "Captain 3rd Rank", "Volkov": "Volkov", "Orlov": "Orlov", "Sjtjerbakov": "Shcherbakov",
    "Kuznetsov": "Kuznetsov", "Ivanov": "Ivanov", "Petrov": "Petrov", "Belov": "Belov", "Sokolov": "Sokolov",
    "Zajtsev": "Zaytsev", "Gromov": "Gromov",
})
