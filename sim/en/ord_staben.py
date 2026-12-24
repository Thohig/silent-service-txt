"""Stabens telegram och order sedan världen fick krisen dag för dag, kamraterna, medbåtarna, passen och havens egna uppdrag
(`sim/krisdagar.py`, `kamrater.py`, `medbatar.py`, `campaign.py`, `norska.py`, `isuppdrag.py`, `epok.py`, `scenario/passen.py`,
`world_map.py`, `dispatch.py`), Radio Moskva i krisen, och svaren om tiden i havet (`taktfragan.py`)."""
from .ord_scenarier import med_punkt

ORD: dict[str, str] = med_punkt({
    "FÄRÖ-ISLANDSPASSAGEN": "THE FAROE-ICELAND PASSAGE", "BJÖRNÖPASSAGEN": "THE BEAR ISLAND PASSAGE",
    "Färö-Islandspassagen": "the Faroe-Iceland passage",
    "{b} OCH {b}": "{} AND {}", "{}, {b} OCH {b}": "{}, {} AND {}",
    # ------------------------------------------------------------------ krisen dag för dag
    "SOVJETREGERINGEN AVVISAR KARANTÄNEN": "THE SOVIET GOVERNMENT REJECTS THE QUARANTINE",
    "FLOTTAN HAR HÖJD BEREDSKAP, OCH ALL PERMISSION ÄR INDRAGEN": "THE FLEET IS AT INCREASED READINESS, AND ALL LEAVE IS CANCELED",
    "AMERIKANSKA ÖRLOGSFARTYG STOPPAR FARTYG PÅ VÄG DIT": "AMERICAN WARSHIPS ARE STOPPING SHIPS BOUND THERE",
    "UNDVIK KONTAKT MED DEM": "AVOID CONTACT WITH THEM",
    "USA:S STRATEGISKA STYRKOR ÄR I HÖGSTA BEREDSKAP": "UNITED STATES STRATEGIC FORCES ARE AT MAXIMUM READINESS",
    "RÄKNA MED FLER JAGARE OCH MER FLYG I {}": "EXPECT MORE DESTROYERS AND MORE AIRCRAFT IN {}",
    "RÄKNA MED ATT AMERIKANSKA UBÅTAR SÖKER UNDER ISEN I {}": "EXPECT AMERICAN SUBMARINES SEARCHING UNDER THE ICE IN {}",
    "RÄKNA MED FLER PATRULLBÅTAR I {}": "EXPECT MORE PATROL BOATS IN {}",
    "REGERINGARNA FÖRHANDLAR": "THE GOVERNMENTS ARE NEGOTIATING", "FIENDENS BEREDSKAP ÄR OFÖRÄNDRAD": "ENEMY READINESS IS UNCHANGED",
    "NY ORDER VID NÄSTA SAMBANDSTILLFÄLLE": "NEW ORDERS AT THE NEXT RADIO SCHEDULE",
    "GÖR INGET SOM KAN TOLKAS SOM ETT ANFALL": "DO NOTHING THAT COULD BE TAKEN FOR AN ATTACK",
    "ETT AMERIKANSKT SPANINGSPLAN HAR SKJUTITS NED ÖVER KUBA": "AN AMERICAN RECONNAISSANCE AIRCRAFT HAS BEEN SHOT DOWN OVER CUBA",
    "KRIG KAN BRYTA UT NÄR SOM HELST": "WAR MAY BREAK OUT AT ANY TIME",
    "FIENDEN SÖKER MED ALLA JAGARE OCH ALLT FLYG I {}": "THE ENEMY IS SEARCHING WITH ALL DESTROYERS AND ALL AIRCRAFT IN {}",
    "FIENDENS UBÅTAR SÖKER UNDER ISEN I {}": "ENEMY SUBMARINES ARE SEARCHING UNDER THE ICE IN {}",
    "ALLA PATRULLBÅTAR ÄR UTE I {}": "ALL PATROL BOATS ARE OUT IN {}", "GÅ DJUPT OCH TYST": "RUN DEEP AND QUIET",
    "ÖPPNA INTE ELD UTAN ATT VARA ANGRIPEN MED SKARPA VAPEN": "DO NOT OPEN FIRE UNLESS ATTACKED WITH LIVE WEAPONS",
    "FRÅN HUVUDSTABEN TILL ALLA BÅTAR": "FROM NAVAL MAIN STAFF TO ALL BOATS",
    "SOVJETUNIONEN OCH USA HAR KOMMIT ÖVERENS": "THE SOVIET UNION AND THE UNITED STATES HAVE REACHED AGREEMENT",
    "ROBOTARNA PÅ KUBA FÖRS HEM, OCH USA HAR LOVAT ATT INTE ANFALLA KUBA":
        "THE MISSILES IN CUBA ARE BEING BROUGHT HOME, AND THE UNITED STATES HAS PROMISED NOT TO ATTACK CUBA",
    "KRISEN ÄR ÖVER": "THE CRISIS IS OVER", "KRISEN ÄR LÖST": "THE CRISIS IS RESOLVED", "BÅTARNA KALLAS HEM": "THE BOATS ARE RECALLED",
    "Krisen är löst och freden bevarad": "The crisis is resolved and the peace preserved",
    "Staben har kallat hem alla båtar i alla hav, {} i {} med dem": "The staff has recalled every boat in every sea, {} in {} among them",
    # Radio Moskva
    "Sovjetregeringen avvisar blockaden mot Kuba": "The Soviet government rejects the blockade of Cuba",
    "Hemförlovningen ur de väpnade styrkorna är inställd": "Discharges from the armed forces have been suspended",
    "Sovjetunionen stöder förslaget om förhandlingar i Förenta nationerna":
        "The Soviet Union supports the proposal for negotiations at the United Nations",
    "Sovjetiska fartyg har fått order att undvika blockadområdet": "Soviet ships have been ordered to avoid the blockade area",
    "Nikita Sergejevitj Chrusjtjov har sänt ett brev till USA:s president":
        "Nikita Sergeyevich Khrushchev has sent a letter to the president of the United States",
    "Sovjetunionen vill lösa krisen med fredliga medel": "The Soviet Union wants to resolve the crisis by peaceful means",
    "Chrusjtjovs brev till president Kennedy: robotarna på Kuba monteras ned och förs hem":
        "Khrushchev's letter to President Kennedy: the missiles in Cuba will be dismantled and brought home",
    "USA har lovat att inte anfalla Kuba": "The United States has promised not to attack Cuba", "Freden är bevarad": "Peace is preserved",
    # ------------------------------------------------------------------ kamraterna och medbåtarna
    "STABEN HÖR INTE LÄNGRE AV {} I {}": "THE STAFF NO LONGER HEARS FROM {} IN {}", "{} HAR SÄNKT {} I {}": "{} HAS SUNK {} IN {}",
    "{} HAR SÄNKT {} OCH {} I {}": "{} HAS SUNK {} AND {} IN {}", "{} HAR SÄNKT {}, {} OCH {} I {}": "{} HAS SUNK {}, {} AND {} IN {}",
    "{} HAR LÖST SITT UPPDRAG I {}": "{} HAS COMPLETED ITS MISSION IN {}",
    "{} HAR LÖST SINA UPPDRAG I {}": "{} HAVE COMPLETED THEIR MISSIONS IN {}",
    "UNDER STABENS BEFÄL PATRULLERAR I {}": "UNDER STAFF COMMAND, ON PATROL IN {}", "{} UNDER STABENS BEFÄL": "{} UNDER STAFF COMMAND",
    "{b} CIRKA {n} SJÖMIL {}": "{} ABOUT {} MILES {}", "{b} CIRKA 1 SJÖMIL {}": "{} ABOUT 1 MILE {}",
    "NY POST UNDER STABENS BEFÄL": "NEW POST UNDER STAFF COMMAND",
    "{b} UNDER STABENS BEFÄL HAR LÄMNAT {}": "{} UNDER STAFF COMMAND HAS LEFT {}",
    "{} UNDER STABENS BEFÄL HAR LÄMNAT {}": "{} UNDER STAFF COMMAND HAVE LEFT {}",
    "{b} UNDER STABENS BEFÄL HAR INTE SVARAT VID TVÅ SAMBANDSTILLFÄLLEN":
        "{} UNDER STAFF COMMAND HAS NOT ANSWERED AT TWO RADIO SCHEDULES",
    "{} UNDER STABENS BEFÄL HAR INTE SVARAT VID TVÅ SAMBANDSTILLFÄLLEN":
        "{} UNDER STAFF COMMAND HAVE NOT ANSWERED AT TWO RADIO SCHEDULES",
    "VÅRA ANDRA BÅTAR": "OUR OTHER BOATS", "VARFÖR HIT": "WHY HERE",
    **{f"{{b}} {sv}": f"{{}} {en}" for sv, en in {
        "ÄR PÅ VÄG FRÅN {} TILL {}": "IS UNDERWAY FROM {} TO {}", "GÅR GENOM {}": "IS PASSING THROUGH {}", "ÄR FRAMME I {}": "HAS ARRIVED IN {}",
        "HAR GÅTT TILL {}": "HAS GONE TO {}", "PATRULLERAR {}": "IS PATROLLING {}"}.items()},
    **{f"{{}} OCH {{b}} {sv}": f"{{}} AND {{}} {en}" for sv, en in {
        "ÄR PÅ VÄG FRÅN {} TILL {}": "ARE UNDERWAY FROM {} TO {}", "GÅR GENOM {}": "ARE PASSING THROUGH {}",
        "ÄR FRAMME I {}": "HAVE ARRIVED IN {}", "HAR GÅTT TILL {}": "HAVE GONE TO {}", "PATRULLERAR {}": "ARE PATROLLING {}"}.items()},
    "STABEN HAR INGEN UPPGIFT LÄNGRE OM {}": "THE STAFF NO LONGER HAS ANY WORD OF {}",
    # ------------------------------------------------------------------ havens egna uppdrag
    "RÅKPLATSEN": "THE LEAD POSITION", "råkplatsen": "the lead position", "råkplatsen {n}": "lead position {}", "mötesplatsen": "the rendezvous",
    "STABEN VILL VETA OM VÅRA UBÅTAR KAN GÅ UPP GENOM ISEN I OMRÅDET":
        "THE STAFF WISHES TO KNOW WHETHER OUR SUBMARINES CAN SURFACE THROUGH THE ICE IN THE AREA",
    "ISFLYGET HAR SETT RÅKAR {}": "ICE RECONNAISSANCE AIRCRAFT HAVE SIGHTED LEADS {}",
    "GÅ DIT UNDER ISEN, GÅ UPP I YTLÄGE GENOM EN RÅK HÖGST {} SJÖMIL FRÅN PLATSEN OCH SÄND DÄRIFRÅN EN KORT RAPPORT OM LÄGET OCH ISEN "
    "SENAST KL {}": "PROCEED THERE UNDER THE ICE, SURFACE THROUGH A LEAD NOT MORE THAN {} MILES FROM THE POSITION AND SEND FROM THERE A "
                    "SHORT REPORT ON THE POSITION AND THE ICE NO LATER THAN {}",
    "FIENDENS UBÅTAR FÅR ANGRIPAS": "ENEMY SUBMARINES MAY BE ATTACKED",
    "UPPE I YTLÄGE GENOM ISEN: {}": "ON THE SURFACE THROUGH THE ICE: {}",
    "EN AMERIKANSK ATOMUBÅT SKUGGAR ER TROLIGEN AKTERIFRÅN, I ERT EGET KÖLVATTEN":
        "AN AMERICAN NUCLEAR SUBMARINE IS PROBABLY TRAILING YOU FROM ASTERN, IN YOUR OWN WAKE",
    "LYSSNA AKTERUT, SKAKA AV DEN OCH SÄND INTE FÖRRÄN NI ÄR FRIA": "LISTEN ASTERN, SHAKE IT OFF AND DO NOT TRANSMIT UNTIL YOU ARE CLEAR",
    "UPPGIFTEN GÄLLER TILL KL {}": "THE TASK IS IN FORCE UNTIL {}",
    "DEN FÅR ANGRIPAS, OCH DEN KAN ANFALLA": "IT MAY BE ATTACKED, AND IT MAY ATTACK", "DEN FÅR ANGRIPAS": "IT MAY BE ATTACKED",
    "EN AMERIKANSK ATOMUBÅT PATRULLERAR EN RUTA {}": "AN AMERICAN NUCLEAR SUBMARINE IS PATROLLING A SQUARE {}",
    "SÖK UPP DEN UTAN ATT UPPTÄCKAS OCH RAPPORTERA DESS LÄGE, KURS OCH FART SENAST KL {}":
        "FIND IT WITHOUT BEING DETECTED AND REPORT ITS POSITION, COURSE AND SPEED NO LATER THAN {}",
    "RAPPORTEN OM DEN AMERIKANSKA UBÅTEN ÄR MOTTAGEN": "THE REPORT ON THE AMERICAN SUBMARINE HAS BEEN RECEIVED",
    # det första uppdraget (FU1)
    "ETT ENSAMT, OKÄNT FARTYG LÅG KL {n} {}": "A LONE, UNKNOWN SHIP WAS AT {} {}",
    "TA REDA PÅ VAD DET ÄR UTAN ATT UPPTÄCKAS OCH RAPPORTERA LÄGE, KURS OCH FART":
        "FIND OUT WHAT IT IS WITHOUT BEING DETECTED AND REPORT POSITION, COURSE AND SPEED",
    "RAPPORTEN MOTTAGEN, MEN DET ÄR INTE FARTYGET VI SÖKER": "REPORT RECEIVED, BUT IT IS NOT THE SHIP WE ARE LOOKING FOR",
    "UPPGIFTEN GÄLLER": "THE TASK STANDS",
    "RAPPORTEN OM FARTYGET MOTTAGEN": "REPORT ON THE SHIP RECEIVED",
    "ETT HANDELSFARTYG": "A MERCHANT SHIP", "LÄGET OCH KURSEN RÄCKER": "THE POSITION AND COURSE ARE ENOUGH",
    "RAPPORTEN OM ISEN MOTTAGEN": "REPORT ON THE ICE RECEIVED", "BRA ARBETE": "GOOD WORK",
    "UPPGIFT {n} LÖST": "TASK {} ACCOMPLISHED",
    "UPPGIFT {n} ÄR LÖST": "TASK {} IS ACCOMPLISHED",
    "UBÅTEN I ER RAPPORT GODTAS INTE SOM {}": "THE SUBMARINE IN YOUR REPORT IS NOT ACCEPTED AS {}",
    "DEN AMERIKANSKA UBÅTEN VI SÖKER": "THE AMERICAN SUBMARINE WE ARE LOOKING FOR",
    "ÖVNING MOT {}, SOM NU LIGGER {} OCH HAR SAMMA ORDER": "EXERCISE AGAINST {}, WHICH IS NOW {} AND HAS THE SAME ORDERS",
    "GÅ I UNDERVATTENSLÄGE TILL MÖTESPLATSEN {}": "PROCEED SUBMERGED TO THE RENDEZVOUS {}",
    "DEN SOM FÖRST RAPPORTERAR DEN ANDRES LÄGE, KURS OCH FART HAR VUNNIT":
        "THE FIRST TO REPORT THE OTHER'S POSITION, COURSE AND SPEED HAS WON",
    "INGA VAPEN FÅR ANVÄNDAS": "NO WEAPONS MAY BE USED",
    "ÖVNINGEN ÄR INSTÄLLD, {}": "THE EXERCISE IS CANCELED, {}", "ÖVNINGEN ÄR INSTÄLLD": "THE EXERCISE IS CANCELED",
    "KRIGET HAR BÖRJAT": "THE WAR HAS BEGUN", "{} HAR LÄMNAT DEN": "{} HAS LEFT IT", "NI FANN {} FÖRST": "YOU FOUND {} FIRST",
    "ÖVNINGEN ÄR VUNNEN": "THE EXERCISE IS WON", "{} RAPPORTERADE ERT LÄGE KL {}": "{} REPORTED YOUR POSITION AT {}",
    "ÖVNINGEN ÄR FÖRLORAD": "THE EXERCISE IS LOST", "INGEN FANN DEN ANDRA I TID": "NEITHER FOUND THE OTHER IN TIME",
    "ÖVNINGEN SLUTADE OAVGJORD": "THE EXERCISE ENDED IN A DRAW",
    "UPPGIFT {n} INSTÄLLD": "TASK {} CANCELED", "EN ANNAN BÅT HAR DEN": "ANOTHER BOAT HAS IT",
    "inställd": "canceled", "vunnen": "won", "förlorad": "lost", "oavgjord": "drawn", "övningsduell": "exercise duel", "undkom": "escaped",
    "DEN SOM FÖRST RAPPORTERAR DEN ANDRES LÄGE, KURS OCH FART, ELLER SKJUTER EN ÖVNINGSTORPED SOM GÅR UNDER DESS SKROV, HAR VUNNIT":
        "THE FIRST TO REPORT THE OTHER'S POSITION, COURSE AND SPEED, OR TO FIRE AN EXERCISE TORPEDO THAT PASSES UNDER ITS HULL, HAS WON",
    "INGA SKARPA VAPEN FÅR ANVÄNDAS": "NO LIVE WEAPONS MAY BE USED",
    "ER ÖVNINGSTORPED GICK UNDER {} KL {}": "YOUR EXERCISE TORPEDO PASSED UNDER {} AT {}",
    "EN ÖVNINGSTORPED FRÅN {} GICK UNDER ER KL {}": "AN EXERCISE TORPEDO FROM {} PASSED UNDER YOU AT {}",
    # ------------------------------------------------------------------ de gemensamma uppdragen (KM2, `sim/samarbete.py`)
    "konvojen": "the convoy", "konvojen {n}": "convoy {}", "avledningen": "the diversion", "vakten": "the picket",
    "avledningsplatsen": "the diversion position", "avledningsplatsen {n}": "diversion position {}", "dra fienden till oss": "draw the enemy to us",
    "{} med {}? staben ja eller staben nej, senast {}": "{} with {}? staff yes or staff no, by {}",
    "KAN NI TA ETT UPPDRAG TILLSAMMANS MED {}": "CAN YOU TAKE ON A MISSION TOGETHER WITH {}",
    "KONVOJEN: EN BÅT SPANAR OCH RAPPORTERAR DEN, DEN ANDRA LIGGER I DESS VÄG OCH ANFALLER":
        "THE CONVOY: ONE BOAT SCOUTS AND REPORTS IT, THE OTHER LIES IN ITS PATH AND ATTACKS",
    "AVLEDNINGEN: EN BÅT SÄNDER OCH DRAR FIENDEN TILL SIG, DEN ANDRA NÄRMAR SIG MÅLET":
        "THE DIVERSION: ONE BOAT TRANSMITS AND DRAWS THE ENEMY TO ITSELF, THE OTHER CLOSES THE TARGET",
    "VAKTEN: TVÅ POSTER, TVÅ DELAR AV SAMMA SPÄRR": "THE PICKET: TWO POSTS, TWO PARTS OF THE SAME BARRIER",
    "SVARA STABEN JA ELLER STABEN NEJ INOM {n} MINUTER": "ANSWER STAFF YES OR STAFF NO WITHIN {} MINUTES",
    "{} GÅR INTE NU": "{} IS NOT POSSIBLE NOW", "EN ANNAN BÅT": "ANOTHER BOAT", "DET BLIR INGET GEMENSAMT UPPDRAG": "THERE WILL BE NO JOINT MISSION", "FORTSÄTT PATRULLERA": "CONTINUE THE PATROL",
    "AVLEDNINGEN BEHÖVS INTE LÄNGRE": "THE DIVERSION IS NO LONGER NEEDED",
    "{} ÄR INTE LÄNGRE MED I DET GEMENSAMMA UPPDRAGET": "{} IS NO LONGER PART OF THE JOINT MISSION",
    "UPPGIFT {n} GÄLLER, NI HAR DEN ENSAM": "TASK {} REMAINS IN FORCE, AND YOU HAVE IT ALONE",
    "{} SPANAR OCH RAPPORTERAR KONVOJEN": "{} IS SCOUTING AND WILL REPORT THE CONVOY", "LÄGG ER I DESS VÄG": "TAKE POSITION IN ITS PATH",
    "{} BEVAKAR DEN ANDRA DELEN AV SPÄRREN, {} OM ER POST": "{} IS WATCHING THE OTHER PART OF THE BARRIER, {} OF YOUR POST",
    "{} DRAR FIENDEN TILL SIG {} OM MÅLET OCH SÄNDER DÄRIFRÅN": "{} IS DRAWING THE ENEMY TO ITSELF {} OF THE TARGET AND WILL TRANSMIT FROM THERE",
    "DRA FIENDEN TILL ER MEDAN {} NÄRMAR SIG SITT MÅL": "DRAW THE ENEMY TO YOU WHILE {} CLOSES ITS TARGET",
    "GÅ TILL EN PLATS {} OCH SÄND EN FULL RAPPORT DÄRIFRÅN SENAST KL {}": "PROCEED TO A POSITION {} AND SEND A FULL REPORT FROM THERE NO LATER THAN {}",
    "FIENDEN SKA PEJLA DEN": "THE ENEMY IS TO TAKE A BEARING ON IT", "GÅ SEDAN DJUPT OCH LÄMNA PLATSEN": "THEN GO DEEP AND LEAVE THE POSITION",
    "KONVOJ UNDER ESKORT KL {} {}, KURS CIRKA {n}, FART {n} KNOP": "CONVOY UNDER ESCORT AT {} {}, COURSE ABOUT {}, SPEED {} KNOTS",
    "SÖK UPP DEN UTAN ATT UPPTÄCKAS OCH RAPPORTERA DESS LÄGE, KURS OCH FART": "FIND IT WITHOUT BEING DETECTED AND REPORT ITS POSITION, COURSE AND SPEED",
    "{} LIGGER I DESS VÄG OCH ANFALLER PÅ ER RAPPORT": "{} IS LYING IN ITS PATH AND WILL ATTACK ON YOUR REPORT",
    "ANFALL INTE SJÄLV FÖRRÄN RAPPORTEN ÄR SÄND": "DO NOT ATTACK YOURSELF UNTIL THE REPORT HAS BEEN SENT",
    # ------------------------------------------------------------------ signalerna (KM3, `sim/signaler.py`)
    "SIGNAL FRÅN {} KL {}: {}": "SIGNAL FROM {} AT {}: {}", "DESS LÄGE VAR DÅ {}": "ITS POSITION WAS THEN {}",
    "VI ÄR JAGADE": "WE ARE BEING HUNTED",
    "{} GÅR UNDER STABENS BEFÄL OCH SVARAR INTE PÅ SIGNALER": "{} IS UNDER STAFF COMMAND AND DOES NOT ANSWER SIGNALS",
    "{} NÅS INTE AV STABEN": "{} CANNOT BE REACHED BY THE STAFF", "ER SIGNAL ÄR INTE FRAMFÖRD": "YOUR SIGNAL HAS NOT BEEN PASSED ON",
    # ------------------------------------------------------------------ rapporten vi sänt
    "{} I {n} Ö {n} N FÖR {n} MINUTER SEDAN, KURS {n}, {n} KNOP ({})": "{} AT {} E {} N {} MINUTES AGO, COURSE {}, {} KNOTS ({})",
    # ------------------------------------------------------------------ passen
    "USA HAR SATT KUBA I KARANTÄN": "THE UNITED STATES HAS PLACED CUBA UNDER QUARANTINE",
    "{} GÅR GENOM {} TILL {}, I UNDERVATTENSLÄGE OCH OUPPTÄCKT": "{} WILL PASS THROUGH {} TO {}, SUBMERGED AND UNDETECTED",
    "LÄMNA PASSET VID {}": "LEAVE THE PASSAGE AT {}", "NÄSTA HAV": "THE NEXT SEA", "ANDRA KANTEN": "THE FAR EDGE",
    "VÄSTRA KANTEN": "THE WESTERN EDGE", "ÖSTRA KANTEN": "THE EASTERN EDGE", "västra kanten": "the western edge", "östra kanten": "the eastern edge",
    "FIENDEN KAN HA HYDROFONER PÅ BOTTEN TVÄRS PASSET, UNGEFÄR MITT I DET":
        "THE ENEMY MAY HAVE HYDROPHONES ON THE BOTTOM ACROSS THE PASSAGE, ABOUT HALFWAY",
    "UPPGIFTEN ÄR OSÄKER": "THE INFORMATION IS UNCERTAIN", "BEVAKNINGSFARTYG OCH SPANINGSFLYG FINNS I OMRÅDET":
        "GUARD SHIPS AND RECONNAISSANCE AIRCRAFT ARE IN THE AREA", "RADIOTYSTNAD": "RADIO SILENCE",
    "VIKTIGA ORDER KOMMER PÅ LÅNGVÅG, UTAN ATT NI BEHÖVER GÅ UPP": "IMPORTANT ORDERS WILL COME BY LONG WAVE, WITHOUT YOUR HAVING TO COME UP",
    "staben omplacerar ingen båt som är på väg genom ett pass": "the staff does not relocate a boat that is passing through a passage",
    # ------------------------------------------------------------------ tiden i havet
    "be om tid": "ask for time", "tid ja": "time yes", "tid nej": "time no",
    "Be om fortare tid": "Ask for faster time", "{} är jagad": "{} is being hunted", "{} är jagade": "{} are being hunted",
    "Tiden går i {n}×": "Time runs at {}×", "Tiden går högst i {n}×": "Time runs at {}× at most",
    "{} går i {n}×": "{} is running at {}×", "Då gör havet det också": "So the sea does too",
    "Ni är flera i havet": "There are several of you in the sea", "Ni ligger främst i världen": "You are furthest ahead in the world",
    "{} ber om tid {n}×": "{} asks for time {}×", "Går det bra?": "Is that all right?",
    "Ni har bett om fortare tid": "You have asked for faster time", "Väntar på {}": "Waiting for {}", "De andra säger ja": "The others say yes",
    "{} säger nej": "{} says no", "Tiden går som förut": "Time runs as before", "{} svarade inte": "{} did not answer",
})
