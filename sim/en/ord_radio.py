"""Ordboken: radion, huvudstabens svar, rapporten till staben, Radio Moskva och radiohytten (`sim/stations/radio/`,
`sim/headquarters.py`, `dispatch.py`, `radiogram.py`, `broadcasts.py`, `crisis_story.py`)."""
from __future__ import annotations

from ..kennedy import PARTS, TEXT
from .ord_order import SIGNALORD

# Kennedys egna ord i klippet (KT1), stycke för stycke som `kennedy.PARTS`
KENNEDY = (
    "Within the past week, unmistakable evidence has established the fact that a series of offensive missile sites is now "
    "in preparation on that imprisoned island. The purpose of these bases can be none other than to provide a nuclear "
    "strike capability against the Western Hemisphere.",
    "First: To halt this offensive buildup, a strict quarantine on all offensive military equipment under shipment to Cuba "
    "is being initiated. All ships of any kind bound for Cuba from whatever nation or port will, if found to contain "
    "cargoes of offensive weapons, be turned back.",
    "Third: It shall be the policy of this Nation to regard any nuclear missile launched from Cuba against any nation in "
    "the Western Hemisphere as an attack by the Soviet Union on the United States, requiring a full retaliatory response "
    "upon the Soviet Union.",
)

# --- skälen till nej (radio.refused) ---------------------------------------------------
ORD: dict[str, str] = {
    "det där är vi själva": "that's us",
    "staben prövar en omplacering bara när minst tre av våra kaptener är i området":
        "the staff only considers a relocation when at least three of our captains are in the area",
    "staben har ingen {} med sin kapten ombord här": "the staff has no {} with her captain aboard here",
    "vi måste ha varit i området i en kvart innan staben hör på det":
        "we must have been in the area for a quarter of an hour before the staff will listen to that",
    "vi har redan begärt en omplacering den senaste timmen": "we've already requested a relocation in the last hour",
    "staben prövar samma båt högst en gång i timmen": "the staff considers the same boat at most once an hour",
    "vi är själva nyss omplacerade, staben tar inte emot en sådan begäran från oss än":
        "we've just been relocated ourselves, the staff won't accept such a request from us yet",
    "staben omplacerar bara båtar i världens hav, när flera kaptener är där":
        "the staff only relocates boats in the seas of the world, when there are several captains there",
    "jag behöver båtens namn, till exempel begär omplacering B-130":
        "I need the boat's name, for example request relocation B-130",
    "begäran om {} väntar redan på nästa sambandstid":
        "the request about {} is already waiting for the next radio schedule",
    "staben svarar inte på det nu": "the staff isn't answering that now",
    "staben väntar inte på något svar från oss": "the staff isn't waiting for any answer from us",
    "vi måste upp på periskopdjup för att sända": "we have to come up to periscope depth to transmit",
    "det är is ovanför, antennen kommer inte upp": "there's ice overhead, the antenna won't come up",
    "plottet har ingen lösning på {} att rapportera": "plot has no solution on {} to report",
    "vi måste upp på antenndjup för att höra Moskva": "we have to come up to antenna depth to hear Moscow",
    "vi måste upp på antenndjup för att avlyssna": "we have to come up to antenna depth to intercept",
    "vi har ett uppdrag här, staben ger inget annat område":
        "we have a mission here, the staff won't give us another area",
    "staben ger oss nästa område när provturen är anmäld":
        "the staff gives us the next area when the sea trial is reported",
    "jag känner inte igen området": "I don't recognize that area",
    "Staben har {}, {} och {}": "The staff has {}, {} and {}",
    "vi är redan i {}": "we're already in {}",
    "vi har redan order till {}": "we already have orders to {}",
    "vi har order till {}": "we have orders to {}",
    "staben ger bara uppdrag på begäran i världens hav":
        "the staff only gives missions on request in the seas of the world",
    "jag känner inte igen uppdraget": "I don't recognize that mission",
    "Staben har spaning, foto, bevakning och anfall": "The staff has reconnaissance, photo, surveillance and attack",
    "vi väntar redan på stabens svar": "we're already waiting for the staff's answer",
    "kontakten": "the contact",
    "spaning": "reconnaissance", "bevakning": "surveillance", "anfall": "attack",

    # --- översikten, tavlan och profilen -----------------------------------------------
    "Bekräfta": "Confirm", "{}, rapportera läge, kurs och fart senast {}": "{}, report position, course and speed by {}",
    "Staben frågar": "Staff asks",
    "omplacera {}? svara staben ja eller staben nej": "relocate {}? answer staff yes or staff no",
    "Begäran": "Request",
    "omplacering av {}, sänds vid sambandstiden": "relocation of {}, goes out at the radio schedule",
    "Samband": "Schedule",
    "öppet nu, till {}": "open now, until {}",
    "nästa {}, om {}": "next {}, in {}",
    "lägesrapport {}": "position report {}",
    "Sändning": "Transmission",
    "pågår, {n} s kvar": "in progress, {} s left",
    "öppet nu, {}": "open now, {}",
    "lyssnar på masten": "listening on the mast",
    "långvåg, kabeln ute, {n} min kvar": "VLF, wire out, {} min left",
    "antenndjup ≤ {n} m": "antenna depth ≤ {} m",
    "kabeln: ≤ {n} m och ≤ {n} kn": "wire: ≤ {} m and ≤ {} kn",
    "Nästa samband": "Next schedule",
    "inget planerat": "none planned",
    "Mottaget": "Received", "{n} st": "{}",
    "{n} meddelanden": "{} signals",
    "flytkabel": "floating wire",

    # --- huvudstaben -------------------------------------------------------------------
    "STABEN HAR FÅTT BEGÄRAN OM ATT OMPLACERA {}": "THE STAFF HAS RECEIVED A REQUEST TO RELOCATE {}",
    "INSTÄMMER NI": "DO YOU CONCUR",
    "SVARA STABEN JA ELLER STABEN NEJ": "ANSWER STAFF YES OR STAFF NO",
    "RAPPORT SAKNAS": "REPORT MISSING",
    "RAPPORTERA LÄGE VID NÄSTA SAMBANDSTILLFÄLLE": "REPORT POSITION AT NEXT RADIO SCHEDULE",
    "RAPPORTERA LÄGE VID NÄSTA SAMBANDSTID": "REPORT POSITION AT NEXT RADIO SCHEDULE",
    "INGEN RAPPORT MOTTAGEN": "NO REPORT RECEIVED",
    "BEKRÄFTA ATT NI ÄR OSKADDA": "CONFIRM THAT YOU ARE UNDAMAGED",
    "RAPPORTERA OMEDELBART": "REPORT AT ONCE",
    "ER RAPPORT NR {n} MOTTAGEN": "YOUR REPORT NO. {} RECEIVED",
    "FÖLJ KONVOJEN": "TRAIL THE CONVOY",
    "RAPPORTERA KURS OCH FART VID NÄSTA SAMBANDSTILLFÄLLE": "REPORT COURSE AND SPEED AT NEXT RADIO SCHEDULE",
    "FRAKTFARTYGET {} UPPFATTAT": "FREIGHTER {} NOTED",
    "DET LIGGER STILLA": "SHE IS LYING STILL",
    "DET GÅR VIDARE MOT KUBA": "SHE IS PROCEEDING TOWARD CUBA",
    "DET HAR VÄNT": "SHE HAS TURNED BACK",
    "{} UPPFATTAD": "{} NOTED",
    "UNDVIK UPPTÄCKT": "AVOID DETECTION",
    "ANGRIP EJ UTAN ORDER": "DO NOT ATTACK WITHOUT ORDERS",
    "BRYT KONTAKTEN MED FÖRFÖLJARNA": "BREAK CONTACT WITH YOUR PURSUERS",
    "RAPPORTERA NÄR NI ÄR FRIA": "REPORT WHEN YOU ARE CLEAR",
    "LÄGESRAPPORTEN KL {} SAKNAS": "POSITION REPORT AT {} MISSING",
    "INGEN LÄGESRAPPORT SEDAN KL {}": "NO POSITION REPORT SINCE {}",
    "INGEN LÄGESRAPPORT FRÅN ER": "NO POSITION REPORT FROM YOU",

    "{}, andra": "{}, second",

    # --- vår rapport -------------------------------------------------------------------
    "TILL HUVUDSTABEN": "TO THE MAIN STAFF",
    "EGET LÄGE {n} Ö {n} N I KVADRATEN, ± {n} NM": "OWN POSITION {} E {} N IN THE SQUARE, ± {} NM",
    "{} {} I {n} Ö {n} N, KURS {n}, {n} KNOP ({})": "{} {} AT {} E {} N, COURSE {}, {} KNOTS ({})",
    "KONVOJ {n} FARTYG, {n} ESKORT, I {n} Ö {n} N, BASKURS {n}, {n} KNOP ({})":
        "CONVOY {} SHIPS, {} ESCORT, AT {} E {} N, BASE COURSE {}, {} KNOTS ({})",
    "SPANINGSFOTO TAGET": "RECONNAISSANCE PHOTO TAKEN",
    "FARTYG SÄNKT, BRYTNINGSLJUD HÖRT": "SHIP SUNK, BREAKING-UP NOISES HEARD",
    "VI HAR VARIT JAGADE": "WE HAVE BEEN HUNTED",
    "BEGÄR NYTT OMRÅDE": "REQUEST NEW AREA",
    # ------------------------------------------------------------------ signalerna till en annan båt (KM3)
    "det finns ingen annan av våra kaptener här att signalera till": "there is no other captain of ours here to signal to",
    "staben har inte nämnt någon {} här": "the staff has not mentioned any {} here",
    "vi signalerade till {} för {n} minuter sedan, högst en signal var tionde minut":
        "we signaled to {} {} minutes ago, one signal every ten minutes at most",
    "vi signalerade till {} för 1 minuter sedan, högst en signal var tionde minut":
        "we signaled to {} 1 minute ago, one signal every ten minutes at most",
    **{f"staben väntar på två svar. Säg staben {sv} om uppdraget, det med {{}}, eller staben {sv} om omplaceringen, den av {{}}":
       f"the staff is waiting for two answers. Say staff {en} on the mission, the one with {{}}, or staff {en} on the relocation, the one of {{}}"
       for sv, en in (("ja", "yes"), ("nej", "no"))},
    "Avstängda": "Muted", "signalerna från {}": "the signals from {}", "signalerna från {} och {}": "the signals from {} and {}",
    "TILL {}: {}": "TO {}: {}",
    **{sv.upper(): en.upper() for sv, en in SIGNALORD.items() if sv not in ("av", "på", "jag anfaller")}, "JAG ANFALLER": "I AM ATTACKING",
    "BEGÄR OMPLACERING AV {}": "REQUEST RELOCATION OF {}",
    "BEGÄR UPPDRAG": "REQUEST MISSION",
    "INGET ATT RAPPORTERA": "NOTHING TO REPORT",

    # --- Radio Moskva ------------------------------------------------------------------
    "Lantbrukarna avslutar skörden": "The farm workers are finishing the harvest",
    "Önskekonsert för sjömännen i Norra flottan": "A request concert for the sailors of the Northern Fleet",
    "USA:s regering har utlyst sjöblockad mot Kuba": "The United States government has declared a naval blockade of Cuba",
    "TASS förklarar: blockaden är sjöröveri": "TASS states: the blockade is piracy",
    "Sovjetfolket kräver: händerna bort från Kuba!": "The Soviet people demand: hands off Cuba!",
    "Bara bärvåg": "Only the carrier",
    "Moskva sänder ingenting": "Moscow is sending nothing",
    "Sovjetregeringen förklarar: angreppet på Kuba ska mötas med beslutsamt motstånd":
        "The Soviet government states: the aggression against Cuba will meet with determined resistance",
    "De sovjetiska fartygen återvänder till sina hemmahamnar": "The Soviet ships are returning to their home ports",
    "Arbetare i hela världen protesterar mot kriget i Karibiska havet":
        "Workers all over the world are protesting against the war in the Caribbean Sea",
    "Vi sänder musik": "We bring you music",

    # --- Kennedys tal (KT1): originalets ord ---------------------------------------------
    TEXT: "\n".join(KENNEDY), **dict(zip(PARTS, KENNEDY, strict=True)),
    "Ur högtalaren Kennedys röst, genom bruset. Radiomannen skriver med.":
        "Kennedy's voice from the loudspeaker, through the static. The radio operator is writing it down.",
    "Bandet med Kennedys tal ligger bredvid mottagaren.": "The tape of Kennedy's speech lies beside the receiver.",
    "fienden har oss, högtalaren är av": "the enemy has us, the loudspeaker is off",
    "vi sänder": "we're transmitting", "vi har inget sådant band": "we have no such tape",

    # --- krisen på tavlan och i genomgången --------------------------------------------
    "Sedan i somras för våra fartyg trupper och materiel till Kuba, Operation Anadyr":
        "Since the summer our ships have been carrying troops and equipment to Cuba, Operation Anadyr",
    "Den 22 oktober förklarade USA:s president att robotarna på Kuba är upptäckta och att ön sätts i karantän":
        "On 22 October the President of the United States announced that the missiles in Cuba have been discovered and "
        "that the island is being placed under quarantine",
    "Sedan den 24 oktober stoppar amerikanska örlogsfartyg fartyg på väg mot Kuba":
        "Since 24 October American warships have been stopping ships bound for Cuba",
    "Den 27 oktober sköts ett amerikanskt spaningsplan ned över Kuba":
        "On 27 October an American reconnaissance plane was shot down over Cuba",

    # --- radiohytten (rooms.register i cabin.py) ---------------------------------------
    "Morse i hörlurarna: {}. Pennan följer med.": "Morse in the headphones: {}. The pencil keeps up.",
    "Sambandstillfället är öppet. Tonen söks upp i bruset.":
        "The radio schedule is open. The operator is searching for the tone in the static.",
    "Grupperna går till alla båtar i havet. Om något är till oss syns först när de är uppslagna.":
        "The groups go to every boat at sea. Whether anything is for us shows only once they've been looked up.",
    "Flytkabeln är ute. Långvågen är långsam, varje grupp kommer för sig.":
        "The floating wire is out. VLF is slow, the groups come one by one.",
    "Mottagningen är över. Grupperna slås upp i kodboken, en rad i taget.":
        "Reception is over. The groups are being looked up in the codebook, one line at a time.",
    "Telegrammet ligger utskrivet på bordet. Bläcket är inte torrt.":
        "The signal lies written out on the table. The ink isn't dry.",
    "Sambandstillfället är öppet, men antennen når inte upp. Hörlurarna är tysta.":
        "The radio schedule is open, but the antenna doesn't reach the surface. The headphones are silent.",
    "Nästa sambandstid är skriven med krita: {}": "The next radio schedule is written in chalk: {}",
    "Vår rapport går ut i etern, grupp {n} av {n}.": "Our report is going out on the air, group {} of {}.",
    "Sändaren är på. Anropet går ut.": "The transmitter is on. The call sign is going out.",
    "Alla ser på klockan. Nu kan de pejla oss.": "Everyone is watching the clock. Now they can DF us.",
    "För länge i luften. Deras pejlstationer har haft tid på sig.":
        "Too long on the air. Their DF stations have had time enough.",
    "Ratten vrids genom bruset, efter Moskva.": "The dial turns through the static, searching for Moscow.",
    "Amerikanska röster i bruset. Det som går att uppfatta skrivs ned.":
        "American voices in the static. What can be made out is written down.",
    "Ur högtalaren: »{}«": 'From the loudspeaker: "{}"',
    "Ur högtalaren, genom bruset, musik: Suliko.": "From the loudspeaker, through the static, music: Suliko.",
    "Ur högtalaren bara bärvågen. Moskva sänder ingenting.":
        "Only the carrier from the loudspeaker. Moscow is sending nothing.",
    "Så här djupt når inga stationer. Bara brus.": "No stations reach this deep. Only static.",
    "Antennen kommer inte upp genom isen. Bara brus.": "The antenna can't get up through the ice. Only static.",
    "Mottagaren är död. Kåpan är av och rören ligger på bordet.":
        "The receiver is dead. The cover is off and the tubes lie on the table.",
    "På tavlan: {}.": "On the board: {}.",
    "Överst på tavlan, understruket: krig.": "At the top of the board, underlined: war.",
}
