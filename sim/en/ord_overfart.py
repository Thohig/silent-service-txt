"""Överfarten, fraktfartygen, övningen, manöverprovet och det första uppdraget: kanterna, passen, raderna i hytten, momenten och skälen."""
ORD: dict[str, str] = {
    # vägen mellan områdena
    "Björnöpassagen": "the Bear Island passage",
    "passet mellan Grönland, Island och Storbritannien": "the gap between Greenland, Iceland and Britain",
    "södra kanten": "the southern edge", "norra kanten": "the northern edge", "nordöstra kanten": "the northeastern edge",
    "UPPDRAG": "MISSION", "vi är vid {}": "we're at {}", "{n} nm till {}": "{} nm to {}",
    # hytten medan båten är på väg
    "{} går från {} till {}": "{} is on passage from {} to {}",
    "djupt och långsamt genom {}": "deep and slow through {}", "fort genom {}": "fast through {}",
    "Staben har omplacerat {} från {}": "The staff has relocated {} from {}",
    "Alla platser i {} är tagna: båten väntar vid kanten, och vi går in så snart en blir ledig":
        "Every place in {} is taken: the boat waits at the edge, and we go in as soon as one is free",
    "Vill ni inte vänta kan ni lämna båten i menyn, så ger staben er en ny i ett annat hav":
        "If you don't want to wait you can leave the boat in the menu, and the staff gives you a new one in another sea",
    "Världen är full just nu: båten väntar vid kanten, och vi går in så snart en kapten går i land":
        "The world is full just now: the boat waits at the edge, and we go in as soon as a captain goes ashore",
    # stabens telegram om resan
    "{} OMPLACERAS TILL {} OMEDELBART": "{} IS RELOCATED TO {} IMMEDIATELY",
    "STARPOM FÖR BÅTEN DIT": "STARPOM WILL TAKE THE BOAT THERE", "PATRULLEN FORTSÄTTER DÄR": "THE PATROL CONTINUES THERE",
    "FRÅN STABEN, NORRA FLOTTAN, GENOM SKR-112": "FROM THE STAFF, NORTHERN FLEET, VIA SKR-112",
    "PROVTUREN GODKÄND": "SEA TRIAL APPROVED",
    "{} GÅR TILL {} OCH VIDARE MOT KARIBIEN": "{} WILL PROCEED TO {} AND ON TOWARD THE CARIBBEAN",
    "LÄMNA BARENTS HAV VID {} I UNDERVATTENSLÄGE": "LEAVE THE BARENTS SEA AT {} SUBMERGED",
    "STRIDSTORPEDER TAS OMBORD FRÅN BASFARTYGET PÅ VÄGEN":
        "WAR-SHOT TORPEDOES WILL BE TAKEN ABOARD FROM THE DEPOT SHIP ON THE WAY",
    # fraktfartygen
    "handelsfartyg, sovjetiskt": "merchant, Soviet",
    # övningens steg
    "dykning": "diving", "periskopsvep": "periscope sweep", "fix i periskopet": "fix through the periscope",
    "framme i övningsområdet": "arrival in the exercise area", "smygmotorn": "the creep motor", "lyssning": "listening",
    "uppstigning": "surfacing",
    # det första uppdraget (stations/first_mission.py): stegens namn i översikten
    "Första uppdraget": "First mission", "Genomgång": "Walkthrough", "lyssna": "listen", "första kontakten": "first contact", "ett ben till": "one more leg", "närma oss": "close in",
    "bilden": "the picture", "vägen dit": "the way there", "leta råk": "look for a lead", "upp genom isen": "up through the ice",
    # manöverprovet: momentens namn i översikten, orden om varje moment, och varför det får vänta
    "farten": "speed", "gir": "turn", "back i maskin": "engine astern", "nytt djup": "new depth",
    "tyst gång": "quiet running", "isekolodet": "the ice sounder", "tillbaka": "back to where we were",
    "Farten. `fart` och knopen: maskin säger när vi är där.":
        "Speed. `speed` and the knots: the engine room says when we're there.",
    "En gir. `kurs` och tre siffror; navigatören lägger rodret och säger när vi ligger på kursen.":
        "A turn. `course` and three figures; the navigator puts the rudder over and says when we're steady on course.",
    "Stopp i maskin. Båten glider en stund innan den ligger still, och trimmaren håller djupet.":
        "All stop. The boat glides for a while before she lies still, and the trim operator holds the depth.",
    "Back. `back` och knopen: båten svarar trögt akterut.":
        "Astern. `astern` and the knots: the boat answers sluggishly going astern.",
    "Framåt igen, och ett nytt djup. Två order på samma rad går bra, med komma emellan.":
        "Ahead again, and a new depth. Two orders on the same line are fine, with a comma between them.",
    "Tyst gång. Smygmotorn hörs minst men orkar bara några knop: så lyssnar vi bäst.":
        "Quiet running. The creep motor makes the least noise but only manages a few knots: that's how we listen best.",
    "Upp till periskopdjup. Bara när sonar är lugn: däruppe syns masterna.":
        "Up to periscope depth. Only when sonar is quiet: up there the masts can be seen.",
    "En fix i periskopet. Navigatören rättar vår plats på sjökortet, och ringen runt den krymper.":
        "A fix through the periscope. The navigator corrects our position on the chart, and the ring around it shrinks.",
    "Isekolodet. Under packisen går vi inte till periskopdjup: navigatören mäter isen ovanför och säger till om en "
    "öppning. "
    "Då heter ordern `vak`.":
        "The ice sounder. Under the pack ice we don't go to periscope depth: the navigator measures the ice overhead and "
        "speaks up about any opening. Then the order is `polynya`.",
    "Sista momentet: tillbaka till farten, kursen och djupet vi hade.":
        "Last step: back to the speed, course and depth we had.",
    "Framåt igen. Här är det för grunt för ett nytt djup, så vi håller det vi har.":
        "Ahead again. It's too shallow here for a new depth, so we keep the one we have.",
    "vi ligger vid kajen. Manöverprovet tar vi till sjöss": "we're alongside the pier. We run the handling trials at sea",
    "manöverprovet tar vi på patrull i världens hav, inte under det här uppdraget":
        "we run the handling trials on patrol in the world's seas, not on this mission",
    "jag har befälet. Ta tillbaka det först, med `jag har befälet`":
        "I have the conn. Take it back first, with `I have the conn`",
    "inte nu, vi har annat att göra. Vi tar manöverprovet när det är lugnt":
        "not now, we have other things to do. We'll run the handling trials when it's quiet",
    "manöverprovet börjar vi i undervattensläge. Dyk först": "we begin the handling trials submerged. Dive first",
}
