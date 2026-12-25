"""Menyn, inledningen, fjärrskrivaren, handboken, inställningarna och det övriga i klientens ord.json (ui/menutext.py,
ui/menu.py, ui/manual.py, ui/settings.py, ui/app.py …, web/exportera.py), och havens beskrivningar (server/omrade.py)."""
ORD: dict[str, str] = {
    # inledningen
    "Strängt hemligt, exemplar nr 2": "Top secret, copy no. 2",
    "Sovjetunionens örlogsflotta, Norra flottan": "Navy of the Soviet Union, Northern Fleet",
    "Projekt 627A": "Project 627A", "4:e eskadern": "4th Squadron", "Oktober 1962": "October 1962",
    "I oktober 1962 stod världen troligen närmare ett kärnvapenkrig än någonsin förr eller senare":
        "In October 1962 the world probably stood closer to nuclear war than ever before or since",
    "Sovjetunionen hade i hemlighet fört kärnvapenrobotar till Kuba, och USA svarade med en flottblockad kring ön, som kallades karantän":
        "The Soviet Union had secretly moved nuclear missiles to Cuba, and the United States answered with a naval blockade of the "
        "island, called a quarantine",
    "Den 1 oktober gick fyra dieselubåtar av den typ som väst kallade Foxtrot":
        "On 1 October four diesel submarines of the type the West called Foxtrot",
    "från Kolahalvön mot Kuba": "left the Kola Peninsula for Cuba",
    "Var och en hade en torped med kärnladdning ombord": "Each carried one torpedo with a nuclear warhead",
    "Amerikanerna, som jagade dem, visste inte det": "The Americans hunting them did not know it",
    "Den 27 oktober tvingades B-59 upp mot ytan": "On 27 October B-59 was being forced toward the surface",
    "Amerikanska jagare fällde signalladdningar omkring båten, som saknade förbindelse med Moskva, och batterierna var nästan slut":
        "American destroyers were dropping signal charges around the boat, which had no contact with Moscow, and her "
        "batteries were nearly flat",
    "Enligt vad besättningsmän berättat långt senare ville befälhavaren göra kärntorpeden klar":
        "According to what crewmen told long afterward, her commander wanted the nuclear torpedo made ready",
    "Vasilij Archipov, stabschef för de fyra båtarna, gav inte sitt samtycke":
        "Vasily Arkhipov, chief of staff of the four boats, did not give his consent",
    "B-59 gick upp till ytan, och torpeden avfyrades aldrig": "B-59 surfaced, and the torpedo was never fired",
    "Er båt och det som händer i spelet är påhittat": "Your boat and the events of the game are invented",
    "Spelet är en historisk simulering av hur det var att föra befäl i en ubåt de dagarna":
        "The game is a historical simulation of what it was like to command a submarine in those days",
    "Det hyllar varken Sovjetunionen eller dagens ryska stat": "It celebrates neither the Soviet Union nor the Russian state of today",
    "Några rader om oktober 1962, de fyra ubåtarna och vad spelet är":
        "A few lines about October 1962, the four submarines and what the game is",
    "Enter eller Esc: till menyn": "Enter or Esc: to the menu",
    # fjärrskrivarens lägen och meddelanden
    "ständig": "constant", "höjd": "raised", "full": "full", "krig": "war", "kris": "crisis", "fred": "peace",
    "69:E UBÅTSBRIGADEN HAR LÄMNAT SAJDA-GUBAN": "69TH SUBMARINE BRIGADE HAS LEFT SAIDA GUBA", "KURS VÄST": "COURSE WEST",
    "TYSTNADSPLIKT GÄLLER ALL PERSONAL": "ALL PERSONNEL BOUND TO SECRECY",
    "K-114 KLAR EFTER VARVSTIDEN": "K-114 READY AFTER YARD PERIOD",
    "ÖVNINGAR I KOLAFJORDEN ENLIGT PLAN": "EXERCISES IN KOLA INLET ACCORDING TO PLAN",
    "AMERIKANSKT SPANINGSPLAN U-2 ÖVER VÄSTRA KUBA": "AMERICAN U-2 RECONNAISSANCE AIRCRAFT OVER WESTERN CUBA",
    "HÖG HÖJD, EJ BEKÄMPAT": "HIGH ALTITUDE, NOT ENGAGED",
    "ÖKAD AMERIKANSK FLYG- OCH FARTYGSRÖRELSE I KARIBISKA HAVET": "INCREASED AMERICAN AIR AND SHIP MOVEMENT IN CARIBBEAN SEA",
    "LANDSTIGNINGSFÖRBAND I FLORIDA": "LANDING FORCES IN FLORIDA",
    "WASHINGTON: PRESIDENTEN HAR TALAT I RADIO": "WASHINGTON: THE PRESIDENT HAS SPOKEN ON THE RADIO",
    "KARANTÄN KRING KUBA": "QUARANTINE AROUND CUBA", "FARTYG SKA STOPPAS OCH VISITERAS": "SHIPS TO BE STOPPED AND SEARCHED",
    "FÖRSVARSMINISTERN: VÄPNADE STYRKOR I HÖJD STRIDSBEREDSKAP": "DEFENSE MINISTER: ARMED FORCES TO INCREASED COMBAT READINESS",
    "PERMISSIONER INDRAGNA": "LEAVE CANCELED", "AVLÖSNINGAR INSTÄLLDA": "RELIEFS SUSPENDED",
    "KARANTÄNEN I KRAFT": "QUARANTINE IN FORCE",
    "AMERIKANSKA JAGARE PÅ LINJEN 500 NM FRÅN KUBA": "AMERICAN DESTROYERS ON THE LINE 500 NM FROM CUBA",
    "VÅRA TRANSPORTER HAR STOPPAT ELLER VÄNT": "OUR TRANSPORTS HAVE STOPPED OR TURNED BACK",
    "FN:S SÄKERHETSRÅD SAMMANTRÄDER": "UN SECURITY COUNCIL IN SESSION",
    "AMERIKANERNA VISAR BILDER AV RAKETBASERNA": "AMERICANS SHOW PICTURES OF THE MISSILE SITES",
    "JAGARE OCH FLYG JAGAR UBÅTAR I SARGASSOHAVET": "DESTROYERS AND AIRCRAFT HUNTING SUBMARINES IN SARGASSO SEA",
    "SJUNKBOMBER FÄLLS SOM SIGNAL ATT GÅ TILL YTAN": "DEPTH CHARGES DROPPED AS SIGNAL TO SURFACE",
    "LUFTVÄRNET PÅ KUBA HAR SKJUTIT NED ETT AMERIKANSKT SPANINGSPLAN":
        "AIR DEFENSES ON CUBA HAVE SHOT DOWN AN AMERICAN RECONNAISSANCE AIRCRAFT",
    "FLYGAREN OMKOMMEN": "PILOT KILLED", "UBÅT I SARGASSOHAVET TVINGAD TILL YTAN": "SUBMARINE IN SARGASSO SEA FORCED TO SURFACE",
    "INGEN FÖRBINDELSE MED FLOTTANS STAB": "NO CONTACT WITH FLEET STAFF",
    "STRATEGISKT FLYG I LUFTEN DYGNET RUNT": "STRATEGIC AIRCRAFT AIRBORNE AROUND THE CLOCK",
    "ALLA FARTYG: VAR BEREDDA PÅ ORDER OM VAPENBRUK": "ALL SHIPS: STAND BY FOR ORDERS ON USE OF WEAPONS",
    "FULL STRIDSBEREDSKAP": "FULL COMBAT READINESS", "OPERATIONSPLAN 2 TRÄDER I KRAFT": "OPERATION PLAN 2 NOW IN FORCE",
    "BEKRÄFTA MOTTAGANDET": "ACKNOWLEDGE RECEIPT",
    # Radio Moskva i menyn
    "… brus, visslingar …": "… static, whistles …", "Här är Moskva": "This is Moscow", "Musik: Suliko": "Music: Suliko",
    "Ett meddelande från TASS: USA:s regering har utlyst sjöblockad mot Kuba":
        "A statement from TASS: the government of the USA has declared a naval blockade of Cuba",
    "Sovjetregeringen förklarar: blockaden är sjöröveri": "The Soviet government declares: the blockade is piracy",
    "Amerikanska örlogsfartyg stoppar fartyg på öppet hav": "American warships are stopping ships on the open sea",
    "Ett amerikanskt spaningsplan har skjutits ned över Kuba": "An American reconnaissance aircraft has been shot down over Cuba",
    "Sovjetunionens väpnade styrkor har satts i full stridsberedskap":
        "The armed forces of the Soviet Union have been placed on full combat readiness",
    "Uppmärksamhet": "Attention",
    "Lyssna på ett viktigt meddelande från regeringen …": "Stand by for an important statement from the government …",
    # havens beskrivningar
    "USA:s flotta norr om Kuba, i fred, kris och krig": "The US fleet north of Cuba, in peace, crisis and war",
    "Styrkor, konvojer och fiendens jakt går efter sin egen tidtabell, och fienden minns det ni gör":
        "Task forces, convoys and the enemy's hunt run to their own timetable, and the enemy remembers what you do",
    "Upp till åtta kaptener, en båt var, och havet går vidare också när ni inte är ombord":
        "Up to eight captains, one boat each, and the sea goes on even when you are not aboard",
    "Loggar ni ut tar starpom befälet, och båten väntar på er; är havet fullt kan er plats gå till en annan kapten när ni varit borta i ett dygn":
        "Log out and the starpom takes command, and the boat waits for you; if the sea is full, your place can go to another captain "
        "once you have been away for a day",
    "Har ingen varit i havet på åtta timmar kan staben ha flyttat er till världens dag":
        "If nobody has been in the sea for eight hours, the staff may have moved you to the world's current day",
    "Patrullen är två dygn från det ni går in": "The patrol is two days from when you go in",
    "Alla hav har samma läge: världen börjar i fred den 21 oktober, krisen kommer den 22 och kriget den 28, eller tidigare om kaptenerna skjuter, i vilket hav det än är":
        "All seas share one situation: the world begins at peace on 21 October, the crisis comes on the 22nd and the war on the 28th, or "
        "earlier if the captains open fire, in whichever sea it may be",
    "Firth of Clyde: Skottlands västkust, oktober 1962": "Firth of Clyde: the west coast of Scotland, October 1962",
    "Polarisbåtarna går ut från Holy Loch och in igen, och patrullbåtarna vaktar firthen":
        "The Polaris boats sail from Holy Loch and return, and the patrol boats guard the firth",
    "Så länge det är fred lyssnar ni och rapporterar, och avfyrar inget": "As long as there is peace you listen and report, and fire nothing",
    "under isen": "under the ice", "kvadraten Nord-3 under packisen, oktober 1962": "square North-3 under the pack ice, October 1962",
    "Isen ligger över er hela tiden": "The ice is over you the whole time",
    "Amerikanska atomubåtar patrullerar, och ni sänder från vakar och råkar":
        "American nuclear submarines are on patrol, and you transmit from polynyas and leads",
    "väster om Nordnorge, oktober 1962": "west of northern Norway, October 1962",
    "NATO:s styrkor går över havet mot Nordnorge, i krig med konvojer, och jaktubåtar följer efter er akterifrån":
        "NATO forces cross the sea toward northern Norway, in war with convoys, and hunter submarines trail you from astern",
    "Hamnen – Poljarnyj (verkstad)": "The harbor – Polyarny (workshop)",
    "Hamnen: kajen i Poljarnyj och Kolafjorden, oktober 1962": "The harbor: the pier at Polyarny and the Kola Inlet, October 1962",
    "Här börjar en ny båt": "A new boat begins here", "Starpom visar er runt vid kajen om ni vill": "The starpom shows you round at the pier if you wish",
    "Sedan går ni ut genom fjorden, dyker, tar en fix, går till provdjup och tar kontakt med ett eget bevakningsfartyg: ungefär två timmar i spelets tid, fortare med tidskomprimering":
        "Then you go out through the inlet, dive, take a fix, go to test depth and gain contact on a friendly patrol vessel: about two "
        "hours of game time, faster with time compression",
    "Bara övningstorpeder ombord, och inga fiender": "Only exercise torpedoes aboard, and no enemies",
    "Upp till åtta kaptener, en båt var vid samma kaj": "Up to eight captains, one boat each at the same pier",
    # när kaptenen tar befälet
    "Tryck Enter för att ta befälet": "Press Enter to take command", "Vakthavande gör klart vakten …": "The officer of the watch is readying the watch …",
    "Du har befälet": "You have the conn", "Ni har befälet": "You have the conn", "Du har befälet, kapten": "You have the conn, Captain",
    "Ubåten går kurs {n}, fart {n} knop, djup {n} meter": "The boat is on course {}, speed {} knots, depth {} meters",
    "Skriv hjälp för en lista över order": "Type help for a list of orders",
    "Besättningens förslag godkänns med ja, avslås med nej": "Accept the crew's recommendations with yes, decline them with no",
    "Besättningen talar ryska, loggen är på svenska": "The crew speaks Russian, the log is in English",
    "tal svenska byter språk": "speech english changes the language",
    "Översikten visar allt vi vet": "The overview shows everything we know", "Tab växlar till centralen": "Tab switches to the control room",
    "sonar (vattenfallet)": "sonar (the waterfall)", "ubåten (djupprofil och systemtavla) och utsikten (periskopet":
        "the boat (depth profile and systems board) and the lookout (the periscope",
    "i ytläge bryggan); Esc tillbaka till översikten": "on the surface the bridge); Esc back to the overview",
    "Flera båtar i samma hav: tiden går när alla kaptener har tagit befälet, och i den lägsta takt någon av er valt":
        "Several boats in the same sea: time runs once every captain has taken command, at the lowest rate any of you has chosen",
    "PageUp fäller ned loggboken i vilken vy som helst och bläddrar bakåt, PageDown framåt, Esc fäller upp den":
        "PageUp brings down the logbook in any view and pages back, PageDown forward, Esc puts it away",
    "Vakthavande i högtalaren: {}": "Officer of the watch on the loudspeaker: {}",
    "Uppdraget är slut – Enter: tillbaka till huvudmenyn": "The mission is over – Enter: back to the main menu",
    "Till besättningen: order från staben har mottagits": "To the crew: orders from the staff have been received",
    "Till besättningen: stridsorder har mottagits": "To the crew: battle orders have been received",
    "Till besättningen: vi går ut på övning": "To the crew: we are going out on exercise",
    "Befälhavaren är i centralen": "The commanding officer is in the control room", "Intag stationerna": "Man your stations",
    "Stridslarm": "Battle stations", "kaptenen": "the captain", "kaptenen ombord": "captain aboard",
    "kaptenen borta, vi väntar": "captain away, we are waiting", "kaptenen borta, båten vilar": "captain away, the boat is resting",
    "patrullen slut": "patrol over", "Antecknat": "Noted",
    # handboken
    "Order och ordlista": "Orders and glossary", "↑ ↓ bläddra": "↑ ↓ page", "Esc tillbaka": "Esc back",
    "Alla order ordnade efter vem som utför dem, vyerna, tangenterna och besättningens ryska ord":
        "All orders by who carries them out, the views, the keys and the crew's Russian words",
    "Order": "Orders", "Flera order på en rad: kurs 090, fart 5; djup 100 (eller \"och\")":
        "Several orders on one line: course 090, speed 5; depth 100 (or \"and\")",
    "Besättningens förslag godkänns med ja (j) och avslås med nej (n)": "Accept the crew's recommendations with yes (y) and decline them with no (n)",
    "Frågar en station om din egen order svarar du ja i stället för att upprepa den":
        "If a station questions your own order, answer yes instead of repeating it",
    "En felstavad order ger \"Menade ni …?\", och ja verkställer det": "A misspelled order gives \"Did you mean …?\", and yes carries it out",
    "Starpom": "Starpom", "starpom": "starpom", "Navigatören": "Navigator", 
    "vakthavande": "officer of the watch", "Zampolit": "Zampolit", "Allmänt": "General", "Vyer": "Views", "nästa vy": "next view",
    "Tab": "Tab", "Esc": "Esc", "tillbaka till huvudvyn": "back to the main view",
    "loggboken över vyn, bläddra bakåt (PageDown framåt, Esc upp)": "the logbook over the view, page back (PageDown forward, Esc away)",
    "Ljud": "Sound", "av": "off", "på": "on", "Ryska ord": "Russian words",
    "Besättningen talar ryska när talet är på ryska": "The crew speaks Russian when speech is set to Russian",
    "Loggen är alltid på svenska": "The log is always in English",
    "Jest": "Jest", "Tovarisjtj komandir": "Tovarisjtj komandir", "Zdravija zjelaju": "Zdravija zjelaju", "Boevaja trevoga": "Boevaja trevoga",
    "Avarijnaja trevoga": "Avarijnaja trevoga", "Torpeda vysjla": "Torpeda vysjla", "Torpeda": "Torpeda",
    "Komandovanie prinjal": "Komandovanie prinjal", "Komandovanie sdal": "Komandovanie sdal", "Malyj nazad": "Malyj nazad",
    "Srednij nazad": "Srednij nazad", "Polnyj nazad": "Polnyj nazad", "Komandir, v tsentralnyj": "Komandir, v tsentralnyj",
    "ska ske, uppfattat (kvittens på order)": "aye, will do (acknowledging an order)",
    "kamrat befälhavare (tilltal till kaptenen)": "comrade commander (addressing the captain)",
    "god dag (hälsning till en överordnad)": "good day (greeting a superior)", "stridslarm": "battle stations", "haverilarm": "emergency alarm",
    "torpeden har lämnat tuben": "torpedo away (has left the tube)", "torped (i vattnet)": "torpedo (in the water)",
    "befälet övertaget (starpom tar vakten)": "I have command (starpom takes the watch)",
    "befälet överlämnat (tillbaka till kaptenen)": "command handed over (back to the captain)",
    "sakta back (maskinen går akterut)": "slow astern (engine going astern)", "kaptenen till centralen": "captain to the control room",
    # inställningarna
    "Inställningar": "Settings", "talets språk och slumpfrö": "speech language and random seed", "Tal": "Speech", "Uppläsning": "Reading aloud",
    "Slumpfrö": "Random seed", "Tillbaka": "Back", "↑ ↓ välj": "↑ ↓ select", "Enter ändra": "Enter change",
    "Tal, larm, hydrofonljud och bakgrundsljud": "Speech, alarms, hydrophone and background sound",
    "Går också att slå av och på under spelet med ctrl+l": "Can also be switched off and on during play with ctrl+l",
    "Besättningen kan tala ryska eller svenska": "The crew can speak Russian or English", "Under spelet": "During play",
    "Lugnt: larm, förslag och svaren på det ni beordrar eller frågar": "Calm: alarms, recommendations and the answers to what you order or ask",
    "Viktigt: också kontakter, lösningar och annat besättningen rapporterar": "Important: also contacts, solutions and whatever else the crew reports",
    "också kontakter, lösningar och annat besättningen rapporterar": "also contacts, solutions and whatever else the crew reports",
    "annars är kvittenserna bara \"Uppfattat\"": "otherwise acknowledgments are only \"Understood\"",
    "larm, förslag och svar på era order": "alarms, recommendations and answers to your orders", "svar på era order": "answers to your orders",
    "Allt: varje replik": "All: every line", "Larm: bara larm": "Alarms: alarms only", "Loggen har alltid allt": "The log always has everything",
    "Samma frö ger samma läge: fiendens start, väder, botten och besättningens slump":
        "The same seed gives the same situation: the enemy's start, weather, bottom and the crew's luck",
    "Tomt ger ett nytt läge varje gång": "Blank gives a new situation every time", "Tillbaka till huvudmenyn": "Back to the main menu",
    "Senaste uppdraget hade frö {}": "The latest mission had seed {}", "frö, tomt = slumpat": "seed, blank = random",
    "bara siffror, tomt = slumpat": "digits only, blank = random", "slumpat": "random", "ryska": "Russian", "svenska": "English",
    "Ryska": "Russian", "Svenska": "English", "allt": "all", "viktigt": "important", "larm": "alarms",
    "allt läses upp": "everything is read aloud", "det viktiga läses upp": "the important lines are read aloud",
    "bara larm": "alarms only", "inget läses upp": "nothing is read aloud",
    # orden som klienten också tar emot
    "lägesbild": "overview", "lägesbilden": "overview", "översikten": "overview", "ubåten": "the submarine",
    "Den 1 oktober gick fyra dieselubåtar av den typ som väst kallade Foxtrot, B-4, B-36, B-59 och B-130, från Kolahalvön mot Kuba.":
        "On 1 October four diesel submarines of the type the West called Foxtrot, B-4, B-36, B-59 and B-130, left the Kola Peninsula for Cuba.",
}
