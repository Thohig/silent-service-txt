"""Menyn sedan staben väljer havet (`meny.ts`, `server/intradet.py`), det servern sparar (`sparas.ts`),
beskeden om båten som slutade (`minbat.ts`, `server/app.py`) och passen i lobbyn (`server/omrade.py`)."""
from .ord_scenarier import med_punkt

_ANTAL = {"Ingen": "No", "En": "One", "Två": "Two", "Tre": "Three", "Fyra": "Four", "Fem": "Five", "Sex": "Six", "Sju": "Seven",
          "Åtta": "Eight"}
_VANTAR = "väntar på kaptener som är borta"

ORD: dict[str, str] = med_punkt({
    "Alla hav har samma läge: världen börjar i fred den 21 oktober, krisen kommer den 22 och är löst den 28, om den inte "
    "blir krig före det":
        "Every sea is in the same situation: the world begins in peace on 21 October, the crisis comes on the 22nd and is resolved on "
        "the 28th, unless it turns to war before then",
    "Björnöpassagen: mellan Barents hav och Norska havet": "The Bear Island passage: between the Barents Sea and the Norwegian Sea",
    "Björnöpassagen: mellan Barents hav och Norska havet, oktober 1962":
        "The Bear Island passage: between the Barents Sea and the Norwegian Sea, October 1962",
    "Färö-Islandspassagen: mellan Norska havet och Atlanten": "The Faroe-Iceland passage: between the Norwegian Sea and the Atlantic",
    "Färö-Islandspassagen: mellan Norska havet och Atlanten, oktober 1962":
        "The Faroe-Iceland passage: between the Norwegian Sea and the Atlantic, October 1962",
    "Er båt är på väg genom passet": "Your boat is on its way through the passage",
    "Er båt är på väg genom passet mellan Island och Färöarna":
        "Your boat is on its way through the passage between Iceland and the Faroes",
    "Fienden kan ha hydrofoner tvärs det, och bevakningsfartyg och flyg finns där":
        "The enemy may have hydrophones across it, and there are guard ships and aircraft",
    "Fienden kan ha hydrofoner på ryggen tvärs det, och bevakningsfartyg och flyg finns där":
        "The enemy may have hydrophones on the ridge across it, and there are guard ships and aircraft",
    "Djupt och långsamt hörs ni minst": "Deep and slow you are hardest to hear",
    "Loggar ni ut tar starpom befälet, och båten väntar på er": "If you log out the starpom takes the conn, and the boat waits for you",
    "är havet fullt kan er plats gå till en annan kapten när ni varit borta i ett dygn":
        "if the sea is full your place may go to another captain when you have been away for a day",
    # ------------------------------------------------------------------ gå in i världen
    "Gå in i världen": "Enter the world", "Staben väljer havet när ni går in": "The staff chooses the sea when you enter", "fyra hav": "four seas",
    "Staben väljer havet, och behöver er mer i {} än i {} just nu": "The staff chooses the sea, and needs you more in {} than in {} right now",
    "Er båt är i {}, och en kapten har en båt åt gången": "Your boat is in {}, and a captain has one boat at a time",
    "Lämna {}": "Leave {}", "Lämna båten": "Leave the boat", "Vänta på en plats": "Wait for a place", "Enter frågar först": "Enter asks first",
    "{} väntar på en plats i {}": "{} is waiting for a place in {}", "Lämnar ni båten ger staben er en ny i ett annat hav":
        "If you leave the boat the staff gives you a new one in another sea",
    "{} väntar på en plats i {}, och en kapten har en båt åt gången": "{} is waiting for a place in {}, and a captain has one boat at a time",
    "Lämnar ni båten går {} hem med starpom, och staben ger er en ny i ett annat hav":
        "If you leave the boat {} goes home with the starpom, and the staff gives you a new one in another sea",
    "Den är snart slut: staben kallar hem alla båtar": "It is nearly over: the staff is recalling all boats",
    "krisen löstes, och alla båtar kallades hem": "the crisis was resolved, and all boats were recalled",
    **{f"{sv} {ord} är där{p}": f"{en} {word} there{q}" for sv, en in _ANTAL.items()
       for ord, word in ((("kapten", "captain is"),) if sv in ("Ingen", "En") else (("kaptener", "captains are"),))
       for p, q in ((" nu", " now"), ("", ""))},
    "{n} kaptener är där": "{} captains are there",
    "I {} börjar nya kaptener": "New captains begin in {}", "Staben har uppdrag i {}": "The staff has missions in {}",
    "Staben behöver er i {}": "The staff needs you in {}",
    **{f"{sv} {{}}: staben skickar er till {{}} i stället": f"{en} {{}}: the staff is sending you to {{}} instead" for sv, en in (
        ("Karibien", "The Caribbean"), ("Firth of Clyde", "Firth of Clyde"), ("Barents hav", "The Barents Sea"),
        ("Norska havet", "The Norwegian Sea"))},
    "spelar klart den förra världen": "is finishing the previous world", "håller på att sluta": "is coming to an end", "är fullt": "is full",
    "tar inte emot er just nu": "will not take you right now", "har ingen ledig plats": "has no free place", "svarar inte": "is not answering",
    "är stängt för er en stund, för er förra båt slutade där": "is closed to you for a while, because your last boat ended there",
    "hann bli fullt": "filled up in the meantime",
    f"Alla {{n}} platser är tagna: ingen kapten är inne just nu, och båtarna {_VANTAR}":
        "All {} places are taken: no captain is in right now, and the boats are waiting for captains who are away",
    f"Alla {{n}} platser är tagna: en kapten är inne just nu, och de andra båtarna {_VANTAR}":
        "All {} places are taken: one captain is in right now, and the other boats are waiting for captains who are away",
    f"Alla {{n}} platser är tagna: {{n}} kaptener är inne just nu, och de andra båtarna {_VANTAR}":
        "All {} places are taken: {} captains are in right now, and the other boats are waiting for captains who are away",
    "Nästa plats blir ledig tidigast {}": "The next place opens no earlier than {}",
    "Nästa plats blir ledig tidigast {}, i {}": "The next place opens no earlier than {}, in {}",
    "i morgon kl {n}": "tomorrow at {}", "Försök igen om en stund": "Try again in a while",
    "Alla hav är fulla just nu": "All seas are full right now",
    "Haven där en ny kapten börjar är fulla just nu": "The seas where a new captain begins are full right now",
    "En båt under stabens befäl, styrd av datorn": "One boat under staff command, run by the computer",
    "{n} båtar under stabens befäl, styrda av datorn": "{} boats under staff command, run by the computer",
    "Har ni en båt här går ni in som vanligt": "If you have a boat here, enter as usual",
    "Sidan gick inte att hämta": "The page could not be loaded", "Ladda om sidan i webbläsaren och försök igen": "Reload the page in the browser and try again",
    "inget hav har plats för en ny båt åt er just nu": "no sea has a place for a new boat for you right now",
    "det finns inget sådant område att börja i: ni har ingen båt i {}": "there is no such area to begin in: you have no boat in {}",
    "Gå in i världen i menyn": "Enter the world in the menu",
    "Gå in i världen i menyn, så skickar staben er till ett annat hav": "Enter the world in the menu, and the staff sends you to another sea",
    # ------------------------------------------------------------------ båten som slutade
    "{} gick förlorad i {}": "{} was lost in {}", "{} gick förlorad i {} medan ni var borta": "{} was lost in {} while you were away",
    "gick förlorad i {}": "was lost in {}", "gick förlorad i {} medan ni var borta": "was lost in {} while you were away",
    "är hemkallad i {}": "has been recalled in {}", "är hemkallad i {} medan ni var borta": "was recalled in {} while you were away",
    "{} är hemkallad i {}": "{} has been recalled in {}", "{} är hemkallad i {} medan ni var borta": "{} was recalled in {} while you were away",
    "Starpom hade befälet": "The starpom had the conn", "er båts patrull är slut": "your boat's patrol is over", "Ny båt": "New boat",
    **{f"{er} förra båt slutade nyss i {{}}, och havet är för litet för en ny på annat håll. Det öppnar för er kl. {{n}}{utc}; de andra "
       f"haven är öppna": f"{your} last boat ended just now in {{}}, and the sea is too small for a new one elsewhere in it. It opens to you "
       f"at {{}}{utc}; the other seas are open" for er, your in (("Er", "Your"), ("er", "your")) for utc in ("", " (UTC)")},
    "Er förra båt slutade nyss i {}, och havet är för litet för en ny på annat håll. Det öppnar för er kl. {n}, och tills dess skickar staben er till ett annat hav":
        "Your last boat ended just now in {}, and the sea is too small for a new one elsewhere in it. It opens to you at {}, and until then the staff sends you to another sea",
    "Ni har en båt åt gången": "You have one boat at a time",
    **{f"Krisen löstes den 28 oktober, och epoken är slut: världen har börjat om{sv}, och ni har en ny båt":
       f"The crisis was resolved on 28 October, and the epoch is over: the world has begun again{en}, and you have a new boat"
       for sv, en in (("", ""), (" (epok {n})", " (epoch {})"))},
    # ------------------------------------------------------------------ det servern sparar (sparas.ts)
    "Det servern sparar": "What the server saves", "Vad servern sparar om er, och hur länge": "What the server saves about you, and for how long",
    "Inget namn, ingen e-post och ingen nätadress i klartext": "No name, no e-mail and no network address in plain text",
    "Servern känner igen webbläsaren på ett avtryck av en slumpad nyckel och minns båten":
        "The server knows the browser by a fingerprint of a random key, and remembers the boat",
    "Orderna ni skriver sparas så länge de behövs för att räkna om havet efter ett fel: oftast ett halvt dygn, och högst 30 dygn i "
    "ett hav där någon spelar": "The orders you type are kept for as long as they are needed to rerun the sea after a fault: usually half "
                                "a day, and at most 30 days in a sea where someone is playing",
    "Text som inte är en order sparas inte": "Text that is not an order is not saved",
    "Rapporterar ni ett fel i spelet med ordern \"fel\" och en text sparas textens 80 första tecken tills världen tar slut: skriv inget "
    "privat där": "If you report a fault in the game with the order \"bug\" and a text, the first 80 characters are kept until the world ends: write nothing private there",
    "En logg över vem som gick in och vem som sköt har avtryck i stället för både namn och nätadress, och gallras efter 30 dygn":
        "A log of who entered and who fired holds fingerprints in place of both name and network address, and is cleared after 30 days",
    "När en värld är slut sparas havet, men inte det ni skrev": "When a world is over the sea is saved, but not what you typed",
    "Seglar ni ihop med en annan kapten sparas med havet vilka båtar det var, uppdragen ni fick och era svar till staben, ja eller nej":
        "If you sail together with another captain, the sea is saved with which boats it was, the missions you were given and your answers to the staff, yes or no",
    "Den andra får aldrig veta vem som svarade nej": "The other is never told who answered no",
    "Bjuder ni in en kamrat minns servern koden i högst 30 minuter, tills den är använd eller ni drar tillbaka den":
        "If you invite a comrade, the server remembers the code for at most 30 minutes, until it is used or you withdraw it",
    "Den säger inget om er": "It says nothing about you",
    "Den sparas aldrig på disk och står inte i någon logg": "It is never saved to disk and is not in any log",
    "När koden är använd minns servern i högst sex timmar att ni två ska mötas, och glömmer det när ni seglar ihop":
        "When the code is used, the server remembers for at most six hours that you two are to meet, and forgets it when you sail together",
    "Före varje ny version av servern tas en säkerhetskopia av haven, med det ni skrev":
        "Before each new version of the server a backup is made of the seas, with what you typed",
    "Den tas bort efter högst 15 dygn": "It is deleted after 15 days at most",
    "Tab nästa": "Tab next", "Enter trycker på knappen": "Enter presses the button",
})
