"""Kaptenens hytt: skrivbordet, tiden och direktiven (`sim/stations/cabin.py`, `directives.py`, `web/client/src/vyer/skrivbord.ts`),
starpoms telefon, rådens skäl, det nya i centralen, navigatörens råk och telefonens knappar."""
from .ord_scenarier import med_punkt

ORD: dict[str, str] = med_punkt({
    # ------------------------------------------------------------------ orderna, som de visas
    "tid till samband": "time to radio schedule", "tid till målet": "time to destination", "tid till kontakt": "time to contact",
    "tid till {n}": "time to {}", "tid till 04:30 eller tid till samband": "time to 04:30 or time to radio schedule", "fortsätt": "carry on",
    "tid till samband (målet, kontakt, 04:30; i hytten)": "time to radio schedule (destination, contact, 04:30; in the cabin)",
    "direktiv posten": "directive post", "direktiv patrullera": "directive patrol", "direktiv följ {}": "directive trail {}",
    "direktiv håll undan": "directive keep clear", "direktiv inget": "directive none", "direktiv tyst": "directive silent",
    "direktiv normal": "directive normal", "direktiv snabb": "directive fast", "direktiv ring alltid": "directive call always",
    "direktiv ring örlog": "directive call warships", "direktiv ring fara": "directive call danger",
    "direktiv posten (patrullera, följ S-1, håll undan, inget)": "directive post (patrol, trail S-1, keep clear, none)",
    "direktiv tyst (normal, snabb)": "directive silent (normal, fast)",
    "direktiv ring alltid (örlog, fara)": "directive call always (warships, danger)",
    "gå hytten": "go to the cabin", "sök råk": "search for a lead",
    "gå 1 (torpedrummet, 2 hytten, 4 radiohytten, 5 maskin)": "go to 1 (torpedo room, 2 cabin, 4 radio room, 5 engine room)",
    "klockslaget som tt:mm, t.ex. tid till 04:30": "the time as hh:mm, e.g. time to 04:30",
    "sömnen är borta. I hytten (gå hytten) låter ni tiden gå i stället: {}":
        "sleep is gone. In the cabin (go to the cabin) you let the time run instead: {}",
    "mässen och kortspelet är borta. Avdelning 2 är er hytt (gå hytten), och därifrån går tiden fort: tid till 04:30":
        "the wardroom and the card game are gone. Compartment 2 is your cabin (go to the cabin), and from there time runs fast: "
        "time to 04:30",
    "hjälp {}": "help {}", "hjälp styrning": "help steering", "hjälp spaning": "help search", "hjälp vapen": "help weapons",
    "hjälp radion": "help radio", "hjälp båten": "help boat", "hjälp hytten": "help cabin", "hjälp ryska": "help russian",
    "Order, spaning": "Orders, search", "Order, radion": "Orders, radio", "Order, båten": "Orders, boat", "Order, hytten": "Orders, cabin",
    "Order, styrning": "Orders, steering",
    "hjälp finns om styrning, spaning, vapen, radion, båten, hytten och ryska":
        "there is help on steering, search, weapons, radio, boat, cabin and russian",
    "Vanligast": "Most used", "Fler order": "More orders",
    # ------------------------------------------------------------------ tiden i hytten
    "till sambandet {n}": "until the radio schedule at {}", "till {n}": "until {}", "till målet ({})": "until the destination ({})",
    "till nästa kontakt": "until the next contact", "farledens slut": "the end of the fairway", "skjutläget mot {}": "the firing position on {}",
    # ------------------------------------------------------------------ direktiven
    "till posten": "to the post", "patrullera här": "patrol here", "håll undan": "keep clear", "håll kursen": "hold the course",
    "följ": "trail", "normal": "normal", "farten som den är": "speed as it is", "varje kontakt": "every contact", "örlogsfartyg": "warships",
    "bara fara": "danger only", "starpom ringer": "starpom calls for", "{} · {} · starpom ringer: {}": "{} · {} · starpom calls for: {}",
    "Uppgiften är avslutad: ni gav en ny kurs": "The task is over: you gave a new course",
    "Vi har tappat {} och håller kursen": "We've lost {} and are holding the course",
    "Ordern har ingen post längre, vi håller kursen": "The order no longer has a post; we're holding the course",
    "Vi är framme vid posten ({}) och patrullerar där": "We've reached the post ({}) and are patrolling there",
    # ------------------------------------------------------------------ skrivbordet
    "Kaptenens hytt: ett skrivbord, snabbtelefonen och almanackan på skottet":
        "The captain's cabin: a desk, the telephone and the calendar on the bulkhead",
    "ett skrivbord, snabbtelefonen och almanackan på skottet": "a desk, the telephone and the calendar on the bulkhead",
    "hytten": "the cabin", "Tiden går": "Time is running",
    "Tiden står på 1×": "Time is held at 1×", "Tiden står på 1×: starpom väntar på ert svar": "Time is held at 1×: the starpom is waiting for your answer",
    "Svara, och låt sedan tiden gå vidare (fortsätt)": "Answer, then let the time run on (carry on)",
    "Tiden står på 1×: starpom väntar på ert ja eller nej": "Time is held at 1×: the starpom is waiting for your yes or no",
    "Fortsätt låter den gå vidare {}": "Carry on lets it run on {}",
    "Tiden går i {n}×: en annan kapten i havet behöver lägre takt": "Time is running at {}×: another captain in the sea needs a lower rate",
    "Tiden går i {n}×: ni ligger främst i världen": "Time is running at {}×: you are furthest ahead in the world",
    "Tiden till": "Time to", "Uppgiften": "The task", "Ring mig vid": "Call me for", "Till staben": "To the staff", "Fortsätt": "Carry on",
    "Sambandet": "Radio schedule", "Nästa kontakt": "Next contact", "Till posten": "To the post", "Patrullera här": "Patrol here",
    "Vi ligger still, som ni beordrade": "We are lying still, as you ordered",
    "För att hålla undan behöver jag fart: ge en fart eller direktiv tyst": "To keep clear I need speed: give a speed, or directive silent",
    "Vi kommer inte närmare posten ({}) i den här farten och håller kursen": "We can't get any closer to the post ({}) at this speed, and we're holding course",
    "Vi hinner inte fram till {} i den här farten: som närmast {} sjömil, om cirka {} minuter":
        "We won't reach {} at this speed: {} nautical miles at the closest, in about {} minutes",
    "Vi når inte {} inom {} timmar i den här farten": "We won't reach {} within {} hours at this speed",
    "Så länge vi skakar av oss skuggaren går vi tyst: farten i direktivet väntar":
        "While we are shaking off the shadow we run silent: the speed in the directive waits",
    "Håll undan": "Keep clear", "Håll kursen": "Hold the course", "Varje kontakt": "Every contact", "Örlogsfartyg": "Warships",
    "Bara fara": "Danger only", "Till Karibien": "To the Caribbean", "Till Clyde": "To the Clyde", "Till Norska havet": "To the Norwegian Sea",
    "Till Barents": "To the Barents Sea",
    "Det här är mitt jobb: jag håller befälet medan ni är i hytten": "This is my job: I have the conn while you're in the cabin",
    "Direktiven": "Directives",
    "`lägesrapport` ger er läget i telefonen": "`status report` gives you the situation over the phone",
    # ------------------------------------------------------------------ uppgifterna i översikten
    "gå upp genom isen": "surface through the ice", "skaka av skuggaren": "shake off the shadow", "söka upp ubåten": "find the submarine",
    "klart till strid": "ready for action", "ringer när vi är framme": "will call when we get there",
    "Starpom har befälet och ringer när vi är framme": "The starpom has the conn and will call when we get there",
    "Han ringer när båten är framme": "He calls when the boat gets there",
    "båten förlorad": "boat lost", "isen runt om cirka {n} meter": "the ice around it about {} meters", "Projekt 627": "Project 627",
    "skuggaren": "the shadow", "fyrplatsen": "the lighthouse position", "fyrplatsen {n}": "lighthouse position {}", "mötesplatsen {n}": "rendezvous {}", "skuggaren {n}": "shadow {}", "passagen {n}": "passage {}", "jaktrutan {n}": "search square {}", "passagen": "the passage", "jaktrutan": "the search square",
    # ------------------------------------------------------------------ centralen, telefonen och orden i vyerna
    "Fraserna står i besättningens rapporter i loggen": "The phrases are in the crew's reports in the log",
    "De läses inte upp: besättningen talar svenska": "They are not read aloud: the crew speaks English",
    "Ljud, uppläsning och slumpfrö": "Sound, speech and random seed",
    'larm, förslag, kontakter och svar; kvittenserna bara "Uppfattat" och samma sak om samma kontakt högst var 3:e minut':
        'alarms, recommendations, contacts and answers; acknowledgments only as "Understood" and the same thing about the same contact '
        "at most every 3 minutes",
    "Ur högtalaren": "From the loudspeaker",
    "Flikarna längst ned: Läget (loggen och skrivna order), Centralen (stationerna: sonar, periskop, ubåten, avdelningarna), Styr "
    "(mätarna och knapparna), Karta, Kontakter och Hytten":
        "The tabs at the bottom: Situation (the log and typed orders), Control room (the stations: sonar, periscope, boat, compartments), "
        "Steer (the gauges and buttons), Map, Contacts and Cabin",
    "Pingen hörs långt och avslöjar oss": "The ping carries far and gives us away", "ni är i {}": "you are in {}",
    "periskopet är uppe": "the periscope is up", "periskopet är nere": "the periscope is down",
    "Tryck på en station för att öppna den": "Tap a station to open it",
    "Tryck på Centralen längst ned för att komma tillbaka hit": "Tap Control at the bottom to come back here",
    "Tryck på ett rum för att gå dit": "Tap a compartment to go there", "det utkiken ser": "what the lookout sees", "Rodret": "The helm",
    "Kartbordet": "The chart table", "sjökortet": "the chart", "djupprofilen och systemen": "the depth profile and the systems",
    "Telegrammen": "The signals", "Gå till": "Go to", "Djupprofil": "Depth profile", "Systemen": "Systems", "Automatiskt": "Automatic",
    "Djup +": "Depth +", "Djup −": "Depth −", "Längre tid": "Longer time", "Bara telegrammen visas": "Only the signals are shown",
    "Visa hela loggen": "Show the whole log", "Dra i bilden för att vrida blicken": "Drag the picture to turn your view",
    "Svep runt": "Sweep around", "förstoringen byts när periskopet hålls uppe": "the power changes when the periscope is kept up",
    "djupet räcker redan": "the depth is already enough", "◂ Förra": "◂ Previous", "Nästa ▸": "Next ▸", "Okularet": "The eyepiece",
    "Panoramat": "The panorama", "Relativ": "Relative", "Vrid 90°": "Turn 90°",
    "Dra i sidled eller tryck i vattenfallet för att ställa bäringen": "Drag sideways or tap in the waterfall to set the bearing",
    "inget spår": "no track", "förstoring {n}": "power {}",
    "främst": "farthest ahead", "världen": "the world",
    "central (översikten)": "control (the overview)", "utsikt (tornet)": "lookout (the tower)", "avdelningarna (hytt)": "compartments (cabin)",
    "logg (loggboken)": "log (the logbook)",
    # ------------------------------------------------------------------ rösten: det som sägs i stället för de ryska formlerna
    "uppfattat": "understood", "kamrat befälhavare": "comrade commander", "god dag": "good day",
    "befälet övertaget": "conn taken over", "befälet överlämnat": "conn handed over",
})
