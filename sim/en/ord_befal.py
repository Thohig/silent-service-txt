"""Ordboken: starpom, kärnvapenrådet, vakthavande, mässen, avdelningarna, orderna och loggboken (`sim/stations/starpom.py`,
`council.py`, `officer.py`, `mess.py`, `rooms.py`, `engine_room.py`, `tower.py`, `sim/rooms.py`, `durak.py`, `crew.py`,
`orders.py`, `game.py`, `logbook.py`, `overview.py`, `sea.py`, `net.py`)."""
from __future__ import annotations

ORD: dict[str, str] = {
    # --- vem som talar (Report.speaker) ------------------------------------------------
    "Vakthavande ({})": "Officer of the watch ({})",
    "Vakthavande": "Officer of the watch", "Navigatör": "Navigator", "Plottet": "Plot", "Trim": "Trim",
    "Sonar ({})": "Sonar ({})", "Sonar": "Sonar",
    "Navigatör ({})": "Navigator ({})",
    "Plottet ({})": "Plot ({})",
    "Maskin ({})": "Engine room ({})", "Maskin": "Engine room",
    "Torped ({})": "Torpedo room ({})", "Torped": "Torpedo room",
    "Radio ({})": "Radio ({})",
    "Starpom ({})": "Starpom ({})",
    "Trim ({})": "Trim ({})",
    "Zampolit ({})": "Zampolit ({})",
    "Mässen": "Wardroom",

    # --- starpom -----------------------------------------------------------------------
    "{} föreslår {}": "{} recommends {}",
    "nej till {}": "no to {}",
    # uppdragets pågående steg (`stations/steps.py`)
    "vägen till uppgiften": "the way to the task", "fotograferingen": "the photography", "rapporten": "the report",
    "fyrarna": "the lights", "råken": "the lead",
    "klockslaget som tt:mm, t.ex. väck mig 04:30": "the time as hh:mm, e.g. wake me at 04:30",
    # var kaptenen behövs (`off.call_room` och `RoomsView.call`)
    "Komandir, v tsentralnyj. Kapten, vakthavande. Ni behövs i centralen: {} larmar.":
        "Komandir, v tsentralnyj. Captain, officer of the watch. You're needed in the control room: "
        "{} is raising an alarm.",
    "Komandir, v tsentralnyj. Kapten, vakthavande. Ni behövs i centralen: {} har ett förslag.":
        "Komandir, v tsentralnyj. Captain, officer of the watch. You're needed in the control room: "
        "{} has a recommendation.",
    "Komandir, v tsentralnyj. Kapten, vakthavande. Ni behövs i centralen: telegram från staben.":
        "Komandir, v tsentralnyj. Captain, officer of the watch. You're needed in the control room: signal from the staff.",

    # --- kärnvapenrådet ----------------------------------------------------------------
    "ordern": "the order",
    "telegram {n}": "signal {}",
    "ordern förbjuder kärnladdningen": "the order forbids the nuclear warhead",
    "bara på order från Moskva": "only on orders from Moscow",
    "stabens villkor: om vi angrips med skarpa sjunkbomber":
        "the staff's condition: if we are attacked with live depth charges",
    "Moskva har gett tillstånd": "Moscow has given permission",
    "de har kontakt med oss": "they have contact on us",
    "vi angreps nyss": "we were attacked just now",
    "en jagare är nära": "a destroyer is close",
    "nycklar 3/3, skarp {n} min, tub {n}": "keys 3/3, armed {} min, tube {}",
    "rådet samlas, nycklar 1/3": "council gathering, keys 1/3",
    "säkrad, nycklar {n}/3 vid senaste rådet": "safed, keys {}/3 at the last council",
    "säkrad": "safed",

    # --- vakthavande -------------------------------------------------------------------
    # klassningen till plottet och ordet i rapporten (SIGHTED)
    "jagare, amerikansk": "destroyer, American",
    "patrullbåt, amerikansk": "patrol boat, American",
    "bevakningsfartyg, sovjetiskt": "patrol vessel, Soviet",
    "trupptransport, amerikansk": "troop transport, American",
    "tankfartyg, amerikanskt": "tanker, American",
    "Polarisubåt i ytläge, amerikansk": "Polaris submarine on the surface, American",
    "trålare med antenner, sovjetisk": "trawler with antennas, Soviet",
    "sovjetisk trålare med antenner": "Soviet trawler with antennas",
    "ubåt i ytläge, sovjetisk (Projekt {n})": "submarine on the surface, Soviet (Project {})",
    "sovjetisk ubåt i ytläge": "Soviet submarine on the surface",
    "ubåt på snorkeldjup": "submarine at snorkel depth",
    "snorkeln från en ubåt": "a submarine's snorkel",
    "sovjetisk atomubåt i ytläge": "Soviet nuclear submarine on the surface",
    "ubåt på periskopdjup": "submarine at periscope depth",
    "master från en ubåt på periskopdjup": "masts of a submarine at periscope depth",
    "svagt eko (radar)": "weak echo (radar)",
    "ytfartyg (radar)": "surface ship (radar)",
    "bojrad": "line of buoys",
    "grinden öppen": "gate open",
    "grinden stängd": "gate closed",
    "radarn": "the radar",
    # skälen till att masten inte kommer upp
    "vi måste upp på periskopdjup för {}": "we have to come up to periscope depth for {}",
    "farten är för hög, periskopet vibrerar och ger svall":
        "we're going too fast, the periscope vibrates and leaves a wake",
    "periskopet och masterna är skadade": "the periscope and the masts are damaged",
    "det är is ovanför, masterna kommer inte upp": "there's ice overhead, the masts won't come up",
    "Flygradar, nära. De kan se våra master.": "Aircraft radar, close. They can see our masts.",
    "Radarn är mycket stark.": "The radar is very strong.", "Radarn var mycket stark nyss.": "The radar was very strong just now.",
    # uppdraget i översikten
    "patrullera": "patrol", "rapportera": "report", "anfalla": "attack", "fotografera": "photograph",
    "ta oss ut": "get ourselves out", "nå målet": "reach the destination", "spela in ljudet": "record the sound",
    "gå till ett annat område": "go to another area", "följa målet": "trail the target",
    "bevaka posten": "watch the post", "fotografera fraktfartyget": "photograph the freighter",
    "bevaka linjen": "watch the line", "ta reda på vad fartyget är": "find out what the ship is", "ta fix på fyrarna": "take a fix on the lights", "undkomma jagarna": "escape the destroyers",
    "Tiden ut": "Time limit",
    "{n}, {} kvar": "{}, {} left",
    "fienden har oss": "the enemy has us",
    "fiende i närheten": "enemy nearby",

    # --- avdelningarna (sim/rooms.py, engine_room.py, tower.py) -------------------------
    "avdelningarna är 1–{n} och tornet": "the compartments are 1–{} and the tower",
    "Längst förut. Tuberna i två rader, durken fet av olja.":
        "Farthest forward. The tubes in two rows, the deck greasy with oil.",
    "Trångt som ett skåp. Mottagarna från golv till tak, telegrafistens stol fastskruvad.":
        "Cramped as a closet. Receivers from floor to ceiling, the radioman's chair bolted down.",
    "Smala gångar mellan maskinerna, durkplåt och handledare.": "Narrow passages between the machines, deck plates and "
    "handrails.",
    "Trångt runt periskopet, lejdaren upp mot luckan.": "Cramped around the periscope, the ladder up toward the hatch.",
    "Durken lutar förut. Man håller i sig.": "The deck slopes forward. You hold on.",
    "Durken lutar akterut. Man håller i sig.": "The deck slopes aft. You hold on.",
    "Skrovet knakar.": "The hull creaks.",
    "Turbinens muller känns genom skotten.": "The rumble of the turbine comes through the bulkheads.",
    "Turbinen hörs svagt akterifrån.": "The turbine is heard faintly from aft.",
    "Tyst. Bara smygmotorns sus akterifrån.": "Quiet. Only the hum of the creep motor from aft.",
    "Nödbelysningen är tänd, resten är mörkt.": "The emergency lighting is on, the rest is dark.",
    "Dämpad belysning, vi går på batteriet.": "Dimmed lighting, we're running on the battery.",
    "Båten rullar i sjön.": "The boat rolls in the swell.",
    "Sjön suger i båten, durken lever.": "The sea pulls at the boat, the deck is alive.",
    "Tystnad i båten. Alla viskar.": "Silence in the boat. Everyone whispers.",
    "Pingarna hörs genom skrovet.": "The pings are heard through the hull.",
    "Sjunkbomber. Hela båten skakar.": "Depth charges. The whole boat shakes.",
    "Dova detonationer utanför skrovet.": "Dull detonations outside the hull.",
    "Propellrar hörs genom skrovet.": "Propellers are heard through the hull.",
    "En stöt genom båten: vårt eget skott.": "A jolt through the boat: our own shot.",
    # maskinrummet
    "Turbinen går på tomgång. Ångan väser svagt i rören.": "The turbine is idling. Steam hisses faintly in the pipes.",
    "Turbinen går lugnt. Man kan tala i vanlig ton.": "The turbine is running easy. You can talk in a normal voice.",
    "Turbinen dånar. Man får ropa för att höras.": "The turbine is roaring. You have to shout to be heard.",
    "Turbinen tjuter på fullt varv och durken skakar. Order ges med handtecken.":
        "The turbine howls at full revolutions and the deck shakes. Orders are given by hand signals.",
    "Turbinen står. Smygmotorn susar, och man hör sina egna steg.":
        "The turbine is stopped. The creep motor hums, and you hear your own footsteps.",
    "Allt står stilla. Man hör vattnet utanför skrovet.": "Everything is still. You hear the water outside the hull.",
    "Bakom skottet brummar reaktorns pumpar. De går alltid.":
        "Behind the bulkhead the reactor pumps drone. They always run.",
    "Pumparna har tystnat. Ångtrycket faller och rören tickar när de svalnar.":
        "The pumps have gone quiet. The steam pressure is falling and the pipes tick as they cool.",
    "Ångan är på väg tillbaka. Rören knäpper när de blir varma.":
        "Steam is on its way back. The pipes click as they warm up.",
    "Reaktorn är avställd. Turbinen står kall.": "The reactor is shut down. The turbine stands cold.",
    "Hettan står mellan maskinerna. Det luktar varm olja.": "The heat hangs between the machines. It smells of hot oil.",
    "Fläktarna står och värmen sjunker undan.": "The fans are stopped and the heat is fading.",
    "Verktygen ligger på trasor. Ingen går i klackar.": "The tools lie on rags. No one walks in heels.",
    "Ånga sprutar ur en fläns.": "Steam is spraying from a flange.",
    "Det brinner. Slangen är framme.": "There's a fire. The hose is out.",
    "Röken står tät. Man känner sig fram.": "The smoke is thick. You feel your way.",
    "Axellagren är heta. Det luktar bränd olja.": "The shaft bearings are hot. It smells of burnt oil.",
    "Propellern smattrar, det går genom hela axeln.": "The propeller rattles, all the way through the shaft.",
    "Packboxarna gråter. Vattnet rinner längs axeln.": "The packing glands are weeping. Water runs along the shaft.",
    "Vatten sprutar in genom {}. De slår in kilar.": "Water is spraying in through {}. They're driving in wedges.",
    "Det rinner genom {}. Tätningen börjar hålla.": "Water is running in through {}. The seal is starting to hold.",
    "Det sipprar genom {}. Tätare än så blir den inte till sjöss.":
        "Water is seeping through {}. It won't get any tighter than that at sea.",
    "en packbox": "a packing gland", "ett rör": "a pipe", "en svetsfog": "a weld seam", "en spricka": "a crack",
    "Vattnet står över durken.": "The water is over the deck plates.",
    "En avdelning här är utrymd och stängd. Vattnet slår mot skottet.":
        "A compartment here is evacuated and closed. The water beats against the bulkhead.",
    "Länspumpen går tungt.": "The bilge pump is laboring.",
    "Vattnet stiger.": "The water is rising.",
    "De lagar {} för hand, inte ett slag hörs.": "They're repairing {} by hand, not a blow is heard.",
    "De lagar {}. Slagen ekar i plåten.": "They're repairing {}. The blows ring in the plating.",
    "framdrivningen": "the propulsion", "skrovet": "the hull",
    "det trasiga": "what's broken",
    "Slag från reparationen hörs genom skotten.": "Blows from the repair are heard through the bulkheads.",
    # tornet
    "Mörkt så när som på en röd lampa. Ingen har något att göra här på djupet.":
        "Dark but for one red lamp. No one has any business here at depth.",
    "Stålet är iskallt.": "The steel is ice cold.",
    "Luckan är stängd": "The hatch is closed",
    "Luckan är öppen": "The hatch is open",
    "Sjön slår mot tornet.": "The sea beats against the sail.",
    "Vattnet kluckar mot tornet.": "Water laps against the sail.",
    "Dagsljuset faller ned längs lejdaren.": "Daylight falls down along the ladder.",
    "Ett grått ljus står i öppningen.": "A gray light stands in the opening.",
    "Bara en blek strimma himmel i öppningen.": "Only a pale strip of sky in the opening.",
    "Öppningen är lika svart som tornet.": "The opening is as black as the sail.",
    "Ur periskopet kommer ett svagt, grått ljus": "A faint, gray light comes from the periscope",
    "Det regnar på glaset.": "It's raining on the glass.",
    "Det är dimma därute.": "There's fog out there.",
    "Tornet bryter ytan. Vattnet forsar längs plåten.": "The sail breaks the surface. Water rushes down the plating.",
    "Vattnet rinner av däck och tornet. Luckan droppar.": "Water runs off the deck and the sail. The hatch is dripping.",
    "Ratten i luckan vrids. Trycket släpper med en suck.": "The hatch wheel turns. The pressure lets go with a sigh.",
    "Regnet droppar ned för lejdaren.": "Rain drips down the ladder.",
    "Dimman ligger rå i öppningen.": "The fog hangs raw in the opening.",
    "Luften är frisk och luktar salt.": "The air is fresh and smells of salt.",
    "Sjön slår över bryggan och ned genom luckan.": "The sea breaks over the bridge and down through the hatch.",
    "Alla ned! Stövlar på lejdaren, och luckan slår igen över den siste.":
        "All hands below! Boots on the ladder, and the hatch slams shut over the last man.",

    
    

    # --- orderraden --------------------------------------------------------------------
    'förstod inte "{}"': 'I didn\'t understand "{}"',
    'förstod inte "{}", {}': 'I didn\'t understand "{}", {}',
    "tom order": "empty order",
    "vilken station? Sonar, maskin, plott, navigatör, torped, radio, vakthavande eller starpom":
        "which station? Sonar, engine room, plot, navigator, torpedo room, radio, officer of the watch or starpom",
    "tid kan vara 1, 2, 5 eller 10 (30 och 60 när starpom har befälet)":
        "time can be 1, 2, 5 or 10 (30 and 60 when the starpom has the conn)",

    # --- sluttexterna (game.OUTCOME_TEXT) ------------------------------------------------
    "{} har lämnat området och går mot nästa. Starpom har befälet under överfarten.":
        "{} has left the area and is heading for the next one. The starpom has the conn during the passage.",
    "{} är förlorad med hela besättningen.": "{} is lost with all hands.",
    "{} har tvingats till ytan under amerikansk bevakning. Uppdraget har misslyckats, men besättningen lever.":
        "{} has been forced to the surface under American guard. The mission has failed, but the crew is alive.",
    "Den amerikanska jagaren är sänkt. Vad som händer nu avgörs inte längre i Kvadrat 7.":
        "The American destroyer is sunk. What happens now is no longer decided in Square 7.",
    "Patrullen är slut. {} lämnar Kvadrat 7.": "The patrol is over. {} is leaving Square 7.",
    "{} har nått målet.": "{} has reached the destination.",
    "{} har sänkt ett civilt fartyg. Patrullen avbryts; befälhavaren kallas hem för att stå till svars.":
        "{} has sunk a civilian ship. The patrol is broken off; the commanding officer is called home to answer for it.",
    "Kaptenen har avbrutit patrullen. {} lämnar Kvadrat 7 i förtid.":
        "The captain has broken off the patrol. {} is leaving Square 7 early.",
    "{} har sänkt ett amerikanskt fartyg utan order från Moskva. Vad som händer nu avgörs inte längre till sjöss.":
        "{} has sunk an American ship without orders from Moscow. What happens now is no longer decided at sea.",
    "{} har avfyrat en kärnladdning. Eldklotet syntes på många sjömils håll. Vad som händer nu avgörs inte längre till "
    "sjöss: det som skulle förhindras har börjat.":
        "{} has fired a nuclear warhead. The fireball was seen for many miles. What happens now is no longer decided at "
        "sea: what was to be prevented has begun.",
    "Den andra båten är förlorad med hela besättningen. Övningen avbryts.":
        "The other boat is lost with all hands. The exercise is broken off.",
    "Den andra båtens kapten har avbrutit. {} går hem.": "The other boat's captain has broken off. {} is going home.",
    "{} är amerikansk, lampan är för våra egna båtar": "{} is American, the lamp is for our own boats",
    "Staben har kallat hem oss. Direktivet är avslutat, vi håller kursen.":
        "The staff has recalled us. The directive is ended, we're holding course.",
    "{} har sänkt en egen ubåt. Staben har kallat hem {} till Poljarnyj; befälhavaren ska stå till svars.":
        "{} has sunk one of our own submarines. The staff has called {} home to Polyarny; the commanding officer is to "
        "answer for it.",

    # --- loggboken och slutrapporten ---------------------------------------------------
    "Dygn till sjöss": "Days at sea",
    "Tid i befäl": "Time in command",
    "{n}–{n} ({n} h {n} min)": "{}–{} ({} h {} min)",
    "{n} givna, {n} förslag godkända": "{} given, {} recommendations approved",
    "S-{n} ({})": "S-{} ({})", "S-{n} ({}); {}": "S-{} ({}); {}",
    "inga": "none",
    "{n} avfyrade": "{} fired",
    "{n} träff": "{} hit", "{n} träffar": "{} hits", "{n} miss": "{} miss", "{n} missar": "{} misses",
    "Fartyg som hörts sjunka": "Ships heard sinking",
    "Sjunkbomber hörda": "Depth charges heard",
    "{n} signalladdning": "{} signal charge", "{n} signalladdningar": "{} signal charges", "{n} skarpa": "{} live",
    "{n} skaderapport": "{} damage report", "{n} skaderapporter": "{} damage reports",
    "{n} rapport sända": "{} report sent", "{n} rapporter sända": "{} reports sent",
    "{n} meddelande mottagna": "{} signal received", "{n} meddelanden mottagna": "{} signals received",
}
