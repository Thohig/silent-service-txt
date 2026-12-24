"""Torpedrummet: varför ett skott nekas, torpederna och tuberna i vyerna, och raderna i torpedrummet som rum."""
ORD: dict[str, str] = {
    # varför ett skott, en laddning eller en order nekas
    "okänd torpedtyp, välj 53-61, SET-53, 53-62T eller T-5": "unknown torpedo type; choose 53-61, SET-53, 53-62T or T-5",
    "kärnladdningen skjuts inte i salva": "the nuclear warhead is not fired in a salvo",
    "kärnladdningen kräver kärnvapenråd, nycklarna är inte vridna":
        "the nuclear warhead takes a nuclear council, the keys are not turned",
    "inga laddade raka tuber för en salva": "no tubes loaded with straight-running torpedoes for a salvo",
    "det finns ingen tub {n}": "there is no tube {}", "tub {n} laddas fortfarande": "tube {} is still being loaded",
    "tub {n} är tom": "tube {} is empty", "tub {n} är skadad": "tube {} is damaged",
    "tub {n} är inte tom": "tube {} is not empty", "vi har inga {} kvar": "we have no {} left",
    "vi har inga övning kvar": "we have no exercise torpedoes left", "skenmålen är slut": "we're out of decoys",
    "vi är för djupt för avfyring, högst {n} meter": "we're too deep to fire, {} meters at most",
    "farten är för hög för avfyring, högst {n} knop": "we're going too fast to fire, {} knots at most",
    "båten lutar {n} grader, högst {n} vid avfyring; vänta tills djupet är nått":
        "the boat has {} degrees of angle on her, {} at most for firing; wait until she's at depth",
    "båten blev inte rak, skottet är inte avlossat": "the boat never leveled off, the shot was not fired",
    "vi har ingen kontakt {}": "we have no contact {}", "plottet har ingen lösning på {}": "plot has no solution on {}",
    "{} är utom räckhåll för {}": "{} is out of range for {}", "ingen laddad tub når {}": "no loaded tube reaches {}",
    "ingen tub är laddad": "no tube is loaded",
    "vi har ingen kontakt med skjutlösning": "we have no contact with a firing solution",
    "vi har ingen lösning på {}": "we have no solution on {}",
    "ingen trådstyrd torped i vattnet": "no wire-guided torpedo in the water",
    "torpeden från tub {n} går inte på tråd": "the torpedo from tube {} is not on the wire",
    # torpederna
    "övning": "exercise", "övning {n}": "exercise {}", "SET-53 {n}": "SET-53 {}", "53-62T {n}": "53-62T {}",
    "T-5 {n}": "T-5 {}", "53-61 (rak)": "53-61 (straight-running)", "SET-53 (målsökande)": "SET-53 (homing)",
    "53-61 övningstorped (utan stridsspets)": "53-61 exercise torpedo (no warhead)",
    "T-5 (kärnladdning)": "T-5 (nuclear warhead)", "53-62T (trådstyrd, försök)": "53-62T (wire-guided, experimental)",
    "Mk 37 (målsökande)": "Mk 37 (homing)",
    # systemtavlan, sjökortet och vattenfallet
    "vapen": "weapons", "reserv": "reserve", "slut": "none left", "{n} kvar": "{} left", "i vattnet": "in the water",
    "tub {n}": "tube {}", "{} (tråd)": "{} (wire)", "tub {n} mot {}": "tube {} at {}", "torped {n}": "torpedo {}",
    "hörd": "heard",
    # torpedrummet som rum (rooms.register i compartment.py)
    "tuberna": "tubes", "tuberna {}": "tubes {}", "{n} tom": "{} empty", "{n} laddas med {}": "{} loading {}",
    "{n} SET-53": "{} SET-53", "{n} 53-62T": "{} 53-62T", "{n} T-5 (kärnladdning)": "{} T-5 (nuclear warhead)",
    "övningstorped": "exercise torpedo", "{n} övningstorped": "{} exercise torpedo",
    "{n} övningstorpeder": "{} exercise torpedoes",
    "I ställen ligger {}": "In the racks: {}", "Ställen är tomma": "The racks are empty",
    "Tub {n}: bakluckan står öppen": "Tube {}: the breech door is open",
    "Kättingen är lindad i trasor, torpeden lyfts en länk i taget och ingen talar":
        "The chain is wrapped in rags, the torpedo is hoisted a link at a time and no one speaks",
    "Torpeden lyfts ur stället, kättingen rasslar": "The torpedo is hoisted out of the rack, the chain rattles",
    "Tub {n}: torpeden förs in i röret, långsamt, med händerna mot stålet.":
        "Tube {}: the torpedo is eased into the tube, slowly, with hands against the steel.",
    "Tub {n}: torpeden förs in i röret, rulle för rulle.": "Tube {}: the torpedo is run into the tube, roller by roller.",
    "Tub {n}: kablarna ansluts och gyrot ställs in.": "Tube {}: the cables are connected and the gyro is set.",
    "Tub {n}: kablarna ansluts och gyrot ställs in, i viskningar.":
        "Tube {}: the cables are connected and the gyro is set, in whispers.",
    "Tub {n}: allt kontrolleras en gång till innan bakluckan stängs.":
        "Tube {}: everything is checked once more before the breech door is shut.",
    "Bakluckan till tub {n} trycks igen, nästan utan ljud": "The breech door of tube {} is pressed shut, almost without "
    "a sound",
    "Bakluckan till tub {n} slår igen": "The breech door of tube {} slams shut", "Tuben är laddad": "The tube is loaded",
    "En stöt genom durken": "A jolt through the deck plates",
    "Tryckluften väser tillbaka in i rummet, det slår lock för öronen och vattnet dånar i {}":
        "The compressed air hisses back into the compartment, ears pop and the water thunders into {}",
    "Vattnet rinner ur {}": "The water drains out of {}", "Durken är våt": "The deck is wet",
    "Trumman vid tub {n} snurrar, tråden löper ut genom röret": "The drum at tube {} is spinning, the wire runs out "
    "through the tube",
    "Trumman vid tub {n} har stannat": "The drum at tube {} has stopped", "Tråden är av": "The wire has parted",
    # ------------------------------------------------------------------ övningstorpederna i övningsduellen (ÖT)
    "ingen övningstorped når {}": "no exercise torpedo will reach {}", "ingen övningstorped är laddad": "no exercise torpedo is loaded",
    "övningstorpederna laddas, klara om {n} minuter": "the exercise torpedoes are being loaded, ready in {} minutes",
    "övningstorpederna laddas, klara om 1 minut": "the exercise torpedoes are being loaded, ready in 1 minute",
    "vi har inga övningstorpeder kvar; den som rapporterar den andra först vinner också":
        "we have no exercise torpedoes left; the first to report the other also wins",
    "tub {n} har en övningstorped utan stridsspets, den gör ingen nytta mot {}":
        "tube {} has an exercise torpedo without a warhead, it's no use against {}",
    "Allt är klart för skott": "All is ready to fire",
    "De väntar på att durken ska bli rak": "They're waiting for the deck to come level",
}
