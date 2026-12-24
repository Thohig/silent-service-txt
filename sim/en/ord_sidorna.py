"""Menyn sedan staben väljer havet (`meny.ts`, `server/intradet.py`), flytten av båten till en annan webbläsare (`flytten.ts`,
`server/flytten.py`), beskeden om båten som slutade (`minbat.ts`, `server/app.py`) och passen i lobbyn (`server/omrade.py`)."""
from .ord_scenarier import med_punkt

_ANTAL = {"Ingen": "No", "En": "One", "Två": "Two", "Tre": "Three", "Fyra": "Four", "Fem": "Five", "Sex": "Six", "Sju": "Seven",
          "Åtta": "Eight"}
_VANTAR = "väntar på kaptener som är borta"

ORD: dict[str, str] = med_punkt({
    "Alla hav har samma läge: världen börjar i fred den 21 oktober, krisen kommer den 22 och är löst den 28, om inte kaptenerna "
    "skjuter den till krig, i vilket hav det än är":
        "Every sea is in the same situation: the world begins in peace on 21 October, the crisis comes on the 22nd and is resolved on "
        "the 28th, unless the captains shoot it into war, in whichever sea that may be",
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
    "Gå in i världen": "Enter the world", "Välj hav själv": "Choose a sea yourself", "Välj ett av haven": "Choose one of the seas",
    "De fyra haven, vilka som är där, och världskartan": "The four seas, who is there, and the world map",
    "Enter döljer haven": "Enter hides the seas", "Enter visar haven": "Enter shows the seas", "dölj": "hide", "visa": "show", "fyra hav": "four seas",
    "Visa haven": "Show the seas", "Dölj haven": "Hide the seas",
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
    "Annars: välj ett annat hav så länge": "Otherwise: choose another sea for now",
    "Sidan gick inte att hämta": "The page could not be loaded", "Ladda om sidan i webbläsaren och försök igen": "Reload the page in the browser and try again",
    "inget hav har plats för en ny båt åt er just nu": "no sea has a place for a new boat for you right now",
    "det finns inget sådant område att börja i: ni har ingen båt i {}": "there is no such area to begin in: you have no boat in {}",
    "Välj ett hav i menyn": "Choose a sea in the menu",
    # ------------------------------------------------------------------ båten som slutade
    "{} gick förlorad i {}": "{} was lost in {}", "{} gick förlorad i {} medan ni var borta": "{} was lost in {} while you were away",
    "gick förlorad i {}": "was lost in {}", "gick förlorad i {} medan ni var borta": "was lost in {} while you were away",
    "är hemkallad i {}": "has been recalled in {}", "är hemkallad i {} medan ni var borta": "was recalled in {} while you were away",
    "{} är hemkallad i {}": "{} has been recalled in {}", "{} är hemkallad i {} medan ni var borta": "{} was recalled in {} while you were away",
    "Starpom hade befälet": "The starpom had the conn", "er båts patrull är slut": "your boat's patrol is over", "Ny båt": "New boat",
    **{f"{er} förra båt slutade nyss i {{}}, och havet är för litet för en ny på annat håll. Det öppnar för er kl. {{n}}{utc}; de andra "
       f"haven är öppna": f"{your} last boat ended just now in {{}}, and the sea is too small for a new one elsewhere in it. It opens to you "
       f"at {{}}{utc}; the other seas are open" for er, your in (("Er", "Your"), ("er", "your")) for utc in ("", " (UTC)")},
    **{f"Krisen löstes den 28 oktober, och epoken är slut: världen har börjat om{sv}, och ni har en ny båt":
       f"The crisis was resolved on 28 October, and the epoch is over: the world has begun again{en}, and you have a new boat"
       for sv, en in (("", ""), (" (epok {n})", " (epoch {})"))},
    # ------------------------------------------------------------------ flytten till en annan webbläsare
    "Er båt och det som sparas": "Your boat and what is saved", "Härifrån": "From here", "Hit": "To here", "Det servern sparar": "What the server saves",
    "Flytta båten till en annan dator eller telefon med en kod, eller hit":
        "Move the boat to another computer or phone with a code, or to this one",
    "Och det servern sparar om er": "And what the server saves about you",
    "Båten hör till den här webbläsaren": "The boat belongs to this browser",
    "Vill ni fortsätta med den på en annan dator eller telefon flyttar ni den dit med en kod":
        "To carry on with it on another computer or phone, move it there with a code",
    "Koden gäller en gång, i tio minuter": "The code is good once, for ten minutes",
    "Visa koden här och skriv in den på den andra enheten, på samma sida i menyn":
        "Show the code here and type it in on the other device, on the same page in the menu",
    "Då följer båten den, och den här webbläsaren har den inte längre": "The boat then goes with it, and this browser no longer has it",
    "Visa en kod": "Show a code", "Frågar servern …": "Asking the server …", "Koden gäller inte längre": "The code is no longer good",
    "Gäller i {n} minuter till, en gång": "Good for {} more minutes, once", "Gäller i {n} sekunder till, en gång": "Good for {} more seconds, once",
    "Den som har koden får {}: ge den aldrig till någon annan": "Whoever has the code gets {}: never give it to anyone else",
    "Har ni en kod från en annan webbläsare skriver ni den här": "If you have a code from another browser, type it here",
    "Koden från den andra webbläsaren": "The code from the other browser", "Flytta hit båten": "Move the boat here",
    "Koden har tjugo tecken": "The code has twenty characters", "Flyttar båten …": "Moving the boat …",
    "Båten ni flyttade hit väntar på er": "The boat you moved here is waiting for you",
    "Den här webbläsaren har redan en båt: {} på väg till {}": "This browser already has a boat: {} on its way to {}",
    "Den här webbläsaren har redan en båt: {} i {}": "This browser already has a boat: {} in {}",
    "En kapten har en båt åt gången": "A captain has one boat at a time",
    "Flyttar ni hit den andra går {} hem med starpom, och det går inte att ångra":
        "If you move the other one here, {} goes home with the starpom, and that can't be undone",
    "Lämna {} och flytta hit den andra": "Leave {} and move the other one here",
    "Flytten är klar, men båten finns inte längre": "The move is done, but the boat no longer exists",
    "Välj hav, så får ni en ny": "Choose a sea and you will get a new one",
    "{} hör till den här webbläsaren nu": "{} belongs to this browser now",
    "Er båt har flyttats till en annan webbläsare och hör till den nu": "Your boat has been moved to another browser and belongs to it now",
    "Väljer ni ett hav här får ni en ny båt": "If you choose a sea here you will get a new boat",
    "båten har flyttats till en annan webbläsare": "the boat has been moved to another browser",
    "koden gäller inte: den är fel skriven, redan använd eller äldre än tio minuter":
        "the code is not good: it is mistyped, already used or more than ten minutes old",
    "ni har ingen båt att flytta": "you have no boat to move", "båten är redan i den här webbläsaren": "the boat is already in this browser",
    "flytten gick inte att spara: försök igen": "the move could not be saved: try again", "servern svarar inte": "the server is not answering",
    "för många försök med flyttkoder från samma adress: vänta tio minuter": "too many tries at move codes from the same address: wait ten minutes",
    "för många flyttkoder från samma adress, försök om en stund": "too many move codes from the same address, try again in a while",
    "webbläsaren sparar inget (privat läge?): båten går inte att flytta hit":
        "the browser saves nothing (private mode?): the boat can't be moved here",
    "webbläsaren sparar inget: försök igen med samma kod": "the browser saves nothing: try again with the same code",
    "Inget namn, ingen e-post och ingen nätadress i klartext": "No name, no e-mail and no network address in plain text",
    "Servern känner igen webbläsaren på ett avtryck av en slumpad nyckel och minns båten":
        "The server knows the browser by a fingerprint of a random key, and remembers the boat",
    "Orderna ni skriver sparas så länge de behövs för att räkna om havet efter ett fel: oftast ett halvt dygn, och högst 30 dygn i "
    "ett hav där någon spelar": "The orders you type are kept for as long as they are needed to rerun the sea after a fault: usually half "
                                "a day, and at most 30 days in a sea where someone is playing",
    "Text som inte är en order sparas inte": "Text that is not an order is not saved",
    "Skriver ni fel och en text sparas de 80 första tecknen tills världen tar slut: skriv inget privat där":
        "If you type `bug` and a text, the first 80 characters are kept until the world ends: write nothing private there",
    "En logg över vem som gick in och vem som sköt har avtryck i stället för både namn och nätadress, och gallras efter 30 dygn":
        "A log of who entered and who fired holds fingerprints in place of both name and network address, and is cleared after 30 days",
    "När en värld är slut sparas havet, men inte det ni skrev": "When a world is over the sea is saved, but not what you typed",
    "Tab nästa": "Tab next", "Enter trycker på knappen": "Enter presses the button",
})
