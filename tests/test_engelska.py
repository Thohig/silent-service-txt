"""Engelskan (sim/en/, docs/ENGELSKA.md): språket är spelarens, inte spelets."""
import json
from pathlib import Path

import pytest

from sim import en
from sim.en.ordbok import Ordbok
from sim.net import Room


def _spela(sprak: tuple[object, object], order=("djup 60", "status", "kurs 090")) -> tuple[Room, list[list[dict]]]:
    """Ett rum med två kaptener, var sitt språk; det som sänts till dem."""
    room = Room("duell-ovning", 3)
    platser = [room.take(), room.take()]
    ut: list[list[dict]] = [[], []]
    for p, s in zip(platser, sprak):
        p.speak(s)
    for o in order:
        for p in platser:
            p.handle(json.dumps({"op": "command", "a": [o]}))
        for _ in range(20):
            room.advance(1.0)
        for i, p in enumerate(platser):
            if (text := p.push()) is not None:
                ut[i].append(json.loads(text)["push"])
    return room, ut


def _rapporter(sant: list[dict]) -> list[dict]:
    return [e["f"]["report"]["f"] for s in sant for e in s["ev"] if "report" in e["f"]]


def test_two_captains_can_play_in_different_languages():
    """Den ena på engelska och den andra på svenska i samma hav: bara texten skiljer, och havet är detsamma."""
    ref, svenska = _spela((None, "sv"))
    room, ut = _spela(("en", None))
    assert _rapporter(ut[1]) == _rapporter(svenska[1])                  # den svenska märker inget
    a, b = _rapporter(ut[0]), _rapporter(svenska[0])
    assert [(r["type"], r["t_due"], r["speech"], r["rank"], r["spoken"]) for r in a] \
        == [(r["type"], r["t_due"], r["speech"], r["rank"], r["spoken"]) for r in b]
    assert a and all(r["text"] for r in a)
    assert json.dumps(room.games[0].to_state()) == json.dumps(ref.games[0].to_state())


@pytest.mark.parametrize("begart", [None, "fr", 7, ["en"], "EN"])
def test_an_unknown_language_is_swedish(begart):
    """En äldre klient säger inget språk och får svenska, som förut."""
    assert en.giltigt(begart) == "sv"


def test_the_dictionary_rules():
    b = Ordbok({"djup {n} m": "depth {} m", "{} i {}": "{1}'s {0}", "god": "good", "djup {} m under {}": "{} m under {}"})
    assert b("djup 6,5 m") == "depth 6.5 m"
    assert b("Djup 60 m · god") == "Depth 60 m · good"
    assert b("GOD") == "GOOD"
    assert b("djup 60 m under isen") == "60 m under isen" and b.saknas("djup 60 m under isen") == ("isen",)
    assert b("god i god") == "good's good"


# ---------------------------------------------------------------------- orderna (E2)
def _register():
    from sim.game import build_registry
    from sim.stations import DEFAULT_STATIONS
    return build_registry(DEFAULT_STATIONS)


# Engelskan ur ordlistan (docs/ENGELSKA_ORDLISTA.md, avsnitt 1) och den svenska ordern den är
ORDERNA = {
    "yes": "ja", "y": "ja", "aye aye": "ja", "no": "nej", "belay that": "nej", "recommendations": "förslag",
    "other recommendation": "annat förslag", "recommendation from sonar": "förslag sonar",
    "engine room recommendation": "förslag maskin", "recommendation from the xo": "förslag starpom", "time 5": "tid 5",
    "abort mission": "avbryt uppdraget", "end patrol confirmed": "avsluta patrullen bekräftat", "help": "hjälp",
    "course 090": "kurs 090", "c 090": "kurs 090", "steer 090": "kurs 090", "port 30": "babord 30",
    "stbd 30": "styrbord 30", "come left 30": "babord 30", "come right 15": "styrbord 15", "speed 5": "fart 5",
    "sp 5.5": "fart 5,5", "make 5 knots": "fart 5", "all stop": "stopp", "stop engines": "stopp", "astern 3": "back 3",
    "slow astern": "sakta back", "half astern": "halv back", "back full": "full back", "depth 100": "djup 100",
    "make depth 100 meters": "djup 100", "periscope depth": "periskopdjup",
    "antenna depth": "antenndjup", "surface": "ytläge", "take her up": "ytläge", "take a fix": "fix",
    "star sight": "stjärnfix", "bottom fix": "bottenfix", "where are we?": "position", "current": "ström",
    "sounding": "ekolod", "ice picture": "isekolod", "go to the polynya": "vak", "opening 2": "vak 2", "O2": "vak 2", "go to O2": "vak 2", "lead 12": "vak 12", "drift station": "drivstationen",
    "go to the drift station": "drivstationen", "attack S-1": "anfall S-1", "attack position s-1": "anfall S-1",
    "waiting position": "väntläget", "go to the waiting position": "väntläget", "fairway": "farleden",
    "pilot out": "farleden", "trail S-1": "följ S-1", "course for the anchorage": "kurs mot ankarplatsen",
    "head for wreck 2": "kurs mot vrak 2", "steer for north-7": "drivstationen", "course for Lady Isle": "kurs mot lady isle",
    "course for K-119 at the start": "kurs mot k-119 vid start", "bottom": "botten", "settle on the bottom": "botten",
    "creep motor": "smygmotor", "creep": "smygmotor", "turbine": "turbin", "start the reactor": "starta reaktorn",
    "shut down the reactor": "stäng reaktorn", "emergency blow": "nödblåsning", "blow all main ballast": "nödblåsning",
    "damage report": "maskin", "engine room": "maskin", "ventilate the boat": "ventilera", "go active": "aktiv sonar",
    "radar sweep": "radar", "situation": "läget", "what's the situation?": "läget", "report": "läget",
    "take pictures": "foto", "periscope": "periskop", "up periscope": "periskop", "look at S-3": "periskop S-3",
    "look 047": "periskop 047", "periscope up": "periskop upp", "down periscope": "periskop ned",
    "high power": "hög förstoring", "train the periscope on S-3": "vrid periskopet mot S-3", "train 047": "vrid periskopet 047",
    "send short report": "sänd kort rapport", "report S-1": "sänd rapport om S-1", "send report on S-1": "sänd rapport om S-1",
    "send report": "sänd rapport", "transmit": "sänd rapport", "radio traffic": "radio", "monitor traffic": "avlyssna",
    "radio moscow": "radio moskva", "solution S-1": "lösning S-1", "fire at S-1": "eld S-1", "fire one at S-1": "eld tub 1 mot S-1",
    "fire tube 1 course 045": "eld tub 1 kurs 045", "fire tubes 1-2 at S-1": "eld tub 1-2 mot S-1", "spread S-1": "salva S-1",
    "load tube 7 with SET-53": "ladda tub 7 SET-53", "torpedo room": "torped", "tubes": "tuber",
    "torpedoes in the water": "torpeder", "firing solution S-1": "skjutlösning S-1", "launch decoy": "skenmål",
    "cut the wire on tube 1": "kapa tråden på tub 1", "cut wire": "kapa tråden", "starpom has the conn": "starpom har befälet",
    "I have the conn": "jag har befälet", "to the control room": "till centralen", "call control": "ring centralen",
    "answer the phone": "svara", "turn in": "sov", "call me at 04:30": "väck mig 04:30", "wake me at 0430": "väck mig 04:30",
    "wardroom": "mässen", "leave the wardroom": "mässen", "play cards": "mässen", "go to the bunks": "gå kojerna",
    "time to radio schedule": "tid till samband", "let time run to the next contact": "tid till kontakt",
    "time to destination": "tid till målet", "time to 04:30": "tid till 04:30", "carry on": "fortsätt",
    "directive post": "direktiv posten", "directive patrol": "direktiv patrullera", "directive trail S-1": "direktiv följ S-1",
    "directive keep clear": "direktiv håll undan", "directive none": "direktiv inget", "directive quiet": "direktiv tyst",
    "directive normal": "direktiv normal", "directive fast": "direktiv snabb", "directive call always": "direktiv ring alltid",
    "directive call me for warships": "direktiv ring örlog", "directive call danger": "direktiv ring fara",
    "go to the cabin": "gå hytten", "search for a lead": "sök råk", "help weapons": "hjälp vapen", "help steering": "hjälp styrning",
    "help radio": "hjälp radion", "help boat": "hjälp båten", "help cabin": "hjälp hytten", "help russian": "hjälp ryska",
    "go to the torpedo room": "gå torpedrummet",
    "go to 4": "gå 4", "go to the radio room": "gå radiohytten", "go to the tower": "gå tornet", "trim the boat": "trimma",
    "trim report": "trim", "stop trimming": "trim stopp", "hover": "ligg still", "nuclear council": "kärnvapenråd",
    "pump the bilges": "länsa", "secure the bilge pumps": "läns stopp", "repair rudder first": "reparera roder först",
    "repair planes": "reparera djuproder", "request mission reconnaissance": "begär uppdrag spaning",
    "request norwegian sea": "begär norska havet", "request relocation B-130": "begär omplacering B-130",
    "staff yes": "staben ja", "handling trials": "manöverprov", "tour": "rundtur", "go on": "vidare",
    "end tour": "rundtur slut", "passage deep": "överfart djupt", "deep and slow": "djupt och långsamt",
    "below the layer": "under skiktet",
}


def test_english_orders_are_the_swedish_ones():
    r = _register()

    def tolkad(order: str):
        o = r.parse(order)
        return getattr(o, "reason", None) or o                          # en order som är borta: samma svar
    fel = {e: (r.parse(e), r.parse(s)) for e, s in ORDERNA.items() if tolkad(e) != tolkad(s)}
    assert fel == {}


@pytest.mark.parametrize("order,svenska", [("status", "maskin"), ("trim", "trimrapport"), ("report", "läget"),
                                           ("s 5", "S-5"), ("f 5", "fart 5"), ("n", "nej")])
def test_the_words_that_both_languages_use(order, svenska):
    """Krockarna: svenskans betydelse står kvar, och `report` ensamt sänder aldrig."""
    r = _register()
    assert r.parse(order) == r.parse(svenska)


def test_no_english_order_takes_a_swedish_one():
    """Allt som går att skriva på svenska tolkas utan engelskan: de svenska mönstren prövas först."""
    from sim.en import order as eo
    from sim.orders import Unknown, normalize
    r = _register()
    for sv in ORDERNA.values():
        borta = getattr(r.parse(sv), "reason", None)                   # sömnen och mässen: svaret säger vad som finns i stället
        assert not isinstance(r.parse(sv), Unknown) or borta, sv
        assert any(s.regex.fullmatch(normalize(sv)) for s in r._specs), sv
    # och engelskan är alltid en order som finns: ingen rad i tabellen leder ut i tomma intet
    for e in ORDERNA:
        sv = eo.svensk_order(normalize(e))
        assert sv is None or any(s.regex.fullmatch(normalize(sv)) for s in r._specs) or " och " in sv, (e, sv)


def test_an_order_that_cannot_be_given_says_why_as_in_swedish():
    r = _register()
    for e, s in {"speed -3": "fart -3", "course 400": "kurs 400", "time 7": "tid 7"}.items():
        assert r.parse(e).reason == r.parse(s).reason != "" and r.parse(e).text == e


def test_several_english_orders_on_a_line():
    from sim.orders import split_orders
    r = _register()
    assert [r.parse(p) for p in split_orders("course 090, speed 5.5; depth 100 and creep motor")] \
        == [r.parse(p) for p in split_orders("kurs 090, fart 5,5; djup 100 och smygmotor")]


def test_a_misspelled_english_order_is_guessed_but_never_a_weapon():
    r = _register()
    r.engelska = True
    for skrivet, order in {"coarse 090": "kurs 090", "periscope dept": "periskopdjup", "creap motor": "smygmotor",
                           "decoi": "skenmål"}.items():
        assert r.guess(skrivet) == order
    for skrivet in ("fier at s-1", "fire tueb 1 at s-1", "salvvo s-1", "nuclear councill", "spred s-1", "shoott s-1", "abotr mission"):
        assert r.guess(skrivet) is None, skrivet
    # felstavad svenska gissas som förut, och den som spelar på svenska får aldrig en gissning på engelska
    r.engelska = False
    for skrivet in ("land", "tanken", "isen", "coarse 090", "decoi"):
        assert r.guess(skrivet) is None, skrivet
    assert r.guess("krus 090") == "kurs 090" and r.guess("djpu 100") == "djup 100"


def test_an_opening_on_the_chart_is_ordered_and_shown_with_its_number():
    r = _register()
    r.engelska = True
    vak = r.parse("vak 2")
    for s in ("O2", "opening O2", "opening no 2", "opening number 2", "head to O2", "set course for O2", "course O2", "take us to O2",
              "back to opening 2", "return to O2", "Ö2", "gå till vaken 2", en.tr("vak 2"), en.tr("öppning 2")):
        assert r.parse(s) == vak, s
    assert r.parse("course 020") == r.parse("kurs 020")
    for s, visas in {"openng 2": "opening 2", "polynia 2": "opening 2", "leed 2": "opening 2", "openng": "opening"}.items():
        assert f'"{visas}"' in en.fraser()["order.did_you_mean"]({"order": r.guess(s)}), s


def test_every_order_shown_in_english_can_be_typed():
    """Förslagen, frågorna och hjälpen visar ordern på engelska: skriver spelaren den så är det samma order."""
    from sim.en import order as eo, ord_order, tr
    from sim.orders import Unknown
    r = _register()
    fel = {}
    for sv in set(ORDERNA.values()) | {k for k in ord_order.ORD if "{" not in k and "(" not in k and "<" not in k}:
        if isinstance(a := r.parse(sv), Unknown) or eo.KLIENTORD.get(tr(sv)) == sv:
            continue
        if r.parse(tr(sv)) != a:
            fel[sv] = tr(sv)
    assert fel == {}


def test_the_help_is_english():
    r = _register()
    assert [h for s in r._specs if (h := s.help) and en.saknas(h)] == []


# ---------------------------------------------------------------------- texterna (E3–E5)
# Det som medvetet väntar på engelska (docs/ENGELSKA.md): rapporttyper. Tom: allt som finns i dag är översatt.
VANTAR: frozenset[str] = frozenset()


def _fraserna():
    import sim.game  # noqa: F401  (stationerna registrerar sina fraser)
    from sim import phrases
    return phrases.PHRASES


def test_every_report_has_english():
    """En ny fras ⇒ en engelsk i sim/en/fras_*.py (eller, medvetet, i VANTAR)."""
    assert sorted(set(_fraserna()) - set(en.fraser()) - VANTAR) == []
    assert sorted(set(en.fraser()) - set(_fraserna())) == []            # inget kvar efter en borttagen eller omdöpt


def test_the_english_reports_say_what_the_swedish_ones_do():
    """Samma fält ur `data` (inget utelämnat, inget avslöjat), och ingen svenska kvar."""
    from engelska_falt import falt, svenska, texter
    for typ, sv in _fraserna().items():
        if typ in VANTAR:
            continue
        e = en.fraser()[typ]
        assert falt(sv) == falt(e), typ
        assert [t for t in texter(e) if svenska(t)] == [], typ


def test_every_text_for_the_player_has_english():
    """Vyernas ord, orderna, scenarierna, telegrammen, serverns besked och klientens texter: allt i ordboken, utom det i
    engelska_undantag.json (nycklar och delar av meningar som ordboken har hela)."""
    from pathlib import Path

    from engelska_kalla import utan_engelska
    undantag = json.loads(Path(__file__).with_name("engelska_undantag.json").read_text(encoding="utf-8"))
    nya = {f: n for f, b in utan_engelska().items() if (n := sorted(set(b) - set(undantag.get(f, ()))))}
    assert nya == {}, "text utan engelska: lägg den i sim/en/ord_*.py och kör web/exportera.py"


def test_a_new_captains_first_minutes_are_english():
    """Ord utan stor bokstav ser provet ovan som nycklar, och skälet i ordern står i versaler: de prövas här (FT4)."""
    import re

    from server.intradet import NUMBERS
    from sim.stations.first_mission import NAMES
    assert [s for s in (*NAMES.values(), "avd") if en.saknas(s)] == []
    for n, antal in enumerate(NUMBERS):
        text = f"{antal} {'kapten' if n < 2 else 'kaptener'} är där{' nu' if n == 0 else ''}."
        for skal in ("I Karibien börjar nya kaptener.", "Staben behöver er i Karibien.", "Staben har uppdrag i Karibien."):
            hel = f"{skal} {text}".upper()
            assert not en.saknas(hel) and not re.search(r"[ÅÄÖ]|KAPTEN", en.tr(hel)), (hel, en.tr(hel))


def test_the_dictionary_is_english_and_each_text_stands_once():
    import importlib

    from engelska_falt import svenska
    sedda: dict[str, str] = {}
    for m in en.ORDMODULER:
        for sv, e in importlib.import_module(f"sim.en.ord_{m}").ORD.items():
            assert sv not in sedda, (sv, m, sedda[sv])
            sedda[sv] = m
            en_ = e.replace('Språk', '').replace('one meter', '')      # språkvalets rad
            assert sv.replace('{n}', '{}') == e or not svenska(en_), (m, sv, e)     # lika: "VI {n}", namn, ryska
            assert sv.count("{") == e.count("{"), (m, sv, e)


# ---------------------------------------------------------------------- texter som citerar andra (Tolk)
def _rapport(typ: str, **data):
    from sim.events import Report
    from sim import phrases
    r = Report(type=typ, data=data, speaker="Starpom", t_due=0.0)
    phrases.render(r, None)
    return r


def _stympa(hel: str, bort: str) -> str:
    """Telegrammet på engelska när bruset tagit ett ord."""
    from types import SimpleNamespace
    g = " ".join("░" * len(w) if w.strip(".,") == bort else w for w in hel.split(" "))
    assert g != hel, bort
    return en._stympat(g, SimpleNamespace(stations=[SimpleNamespace(_garbled_whole={g: hel})]))


@pytest.mark.parametrize("hel, bort, borta, kvar", [
    ("RAPPORTERA LÄGE VID NÄSTA SAMBANDSTID", "LÄGE", "POSITION", "REPORT"),
    ("KURS CIRKA 210, FART 9 KNOP", "210", "210", "9"),
    ("KURS CIRKA 210, FART 9 KNOP", "9", "9", "210"),
    ("GÅ UNDER PACKISEN TILL NORD-7", "NORD-7", "NORTH-7", "PROCEED"),
    ("AMERIKANSK ATOMUBÅT TROLIGEN PÅ VÄG MOT NORD-7", "ATOMUBÅT", "NUCLEAR SUBMARINE", "NORTH-7"),
    ("AMERIKANSK ATOMUBÅT TROLIGEN PÅ VÄG MOT NORD-7", "TROLIGEN", "PROBABLY", "NUCLEAR SUBMARINE"),
])
def test_a_garbled_signal_loses_the_same_word_in_english(hel, bort, borta, kvar):
    text = _stympa(hel, bort)
    assert "░" in text and borta not in text and kvar in text and not en.saknas(hel)


def test_small_words_take_their_own_word():
    """TILL i "till ankars" är AT, inte ABOUT eller OF, och FÖR är FOR, inte FORCE."""
    text = _stympa("FIENTLIGA FARTYG TILL ANKARS KL 14.05 NORR OM ER", "TILL")
    assert text == en.tr("FIENTLIGA FARTYG TILL ANKARS KL 14.05 NORR OM ER").replace("AT ANCHOR", "░░ ANCHOR"), text
    hel = "FRÅN HUVUDSTABEN. HUVUDSTYRKAN FÖR LANDSTIGNINGEN PÅ KUBA HAR LÄMNAT SINA HAMNAR"
    assert _stympa(hel, "FÖR") == en.tr(hel).replace(" FOR ", " ░░░ "), _stympa(hel, "FÖR")


# småorden som ofta inte har något eget ord i den engelska meningen
SMAORD = set("FÖR OM DET DEN VIDARE KL IN HAR TA TILL EFTER MED OCH ER UPP GÅR GÅ PÅ ÄR MOT VID".split())


def test_every_word_of_every_signal_is_known_in_english():
    """Ett ord som saknas i `telegramord.py` skulle stå kvar läsbart på engelska när bruset tagit det på svenska."""
    import re
    saknas = set()
    for sv, eng in en.ord().items():
        mall = re.sub(r"\{.?\}", " ", sv)
        if mall.upper() != mall or len(mall.split()) < 2:
            continue
        ord_ = [t.strip(".,:;()?!").upper() for t in re.sub(r"\{.?\}", " ", eng).split()]
        for w in re.findall(r"[A-ZÅÄÖÁ][A-ZÅÄÖÁ0-9-]+", mall):
            from sim.en.telegramord import engelska
            if w not in SMAORD and engelska(w) != () and not en._samma_ord(w, ord_, 0.5, set()):
                saknas.add((w, sv[:70], eng[:70]))
    assert not saknas, sorted(saknas)


def test_the_radio_keeps_the_whole_signal_until_it_is_delivered():
    """Klockslagen i det staben sänder ändras medan rapporten väntar: engelskan görs ur texten som den var."""
    from types import SimpleNamespace

    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations.radio import RadioStation
    import random
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    radio = g.station(RadioStation)
    hel = "FIENTLIGA FARTYG TILL ANKARS KL 14.20 I KVADRAT 7"
    radio._say_garbled(hel, ["day"])
    (stympad, sparad), = radio._garbled_whole.items()
    assert sparad == hel and "░" in stympad
    text = en._stympat(stympad, g)
    assert "░" in text and any(w in text for w in ("ENEMY", "SHIPS", "ANCHOR", "14.20", "SQUARE"))
    # originalet borta: inget gissas, och ingen svenska slipper igenom
    assert set(en._stympat("RAPPORTERA ░░░░ ANNAT", SimpleNamespace(stations=[]))) == {"░", " "}


def test_a_quoted_report_is_worded_in_english():
    from types import SimpleNamespace

    from sim.en import Tolk
    r = _rapport("order.declined")
    assert Tolk(SimpleNamespace(citerbara=[r]))._citat(r.text) == "Understood, we'll wait."
    assert Tolk(SimpleNamespace(citerbara=[]))._citat("Kaptenen, något som aldrig sagts.") is None
    assert r.text != "Understood, we'll wait."                          # spelets egen rapport är orörd
    # ett citat i ett citat: slutrapportens rad om att starpom ropade, med larmet som skäl
    ring = _rapport("xo.danger", reasons=[{"kind": "alarm", "text": r.text}])
    en_rad = Tolk(SimpleNamespace(citerbara=[r, ring]))._citat(ring.text)
    assert "Understood, we'll wait" in en_rad and r.text not in en_rad


def test_the_room_numbers_are_not_words():
    assert [en.tr(x) for x in ("I", "VI", "vi")] == ["I", "VI", "us"]


def test_a_swedish_seat_guesses_only_in_swedish():
    """`net.Seat.speak` säger till orderna, och en ny kapten i båten har sitt eget språk."""
    from sim.net import Room
    from sim.scenario import ROOMS
    seat = Room(next(iter(ROOMS)), 1).seats[0]
    registry = seat.host.game.registry
    assert not registry.engelska
    seat.speak("en")
    assert registry.engelska
    seat.speak(None)
    assert not registry.engelska


def test_the_journal_replays_the_language_of_the_guesses():
    """En gissning på engelska ändrar spelet: journalen har språket, en rad när det byts (uppspelningen: test_spela_upp.py)."""
    from sim.net import Room
    from sim.scenario import ROOMS
    room = Room(next(iter(ROOMS)), 1)
    room.journal = []
    seat = room.seats[0]
    for sprak in (None, "en", "en", None):
        seat.speak(sprak)
    assert [r[3:] for r in room.journal] == [["sprak", "en"], ["sprak", "sv"]]


def test_the_lines_when_the_world_starts_over():
    for t in ("Kriget har pågått i en vecka och epoken är slut: världen har börjat om (epok 4), och ni har en ny båt.",
              "En kärnladdning avfyrades och epoken är slut: världen har börjat om (epok 4), och ni har en ny båt.",
              "Havets tid är slut: världen har börjat om (epok 4), och er förra båt är hemkallad.",
              "Staben har kallat hem alla båtar: världen har börjat om (epok 4) efter en ändring som inte gick att föra över.",
              "Epok 3 slutade den 29 oktober: kriget hade pågått i en vecka.", "Epok 3 slutade: havets tid var slut.",
              "Förbindelsen bröts (förbindelsen bröts). Försöker igen om 5 s …", "Förbindelsen bröts (stängd (1011)). Försöker igen nu …"):
        assert not en.saknas(t), (t, en.saknas(t))


def test_whole_lines_as_the_game_writes_them():
    """Hela raden ur spelet, inte nyckeln: en nyckel som slutar för tidigt träffar aldrig."""
    from sim.en.fras_allmant import PHRASES
    from sim.knowledge import Hunt
    from sim.patrol_report import _hunt
    from sim.stations.officer import SIGHTED
    from server.app import banned_text
    from server.hemkallade import BAN_REASON
    from types import SimpleNamespace

    from sim import russian
    hjalp = PHRASES["system.help"]({"text": _register().help_text() + " " + russian.glossary()})
    assert hjalp.startswith("Most used: course 090 · speed 5"), hjalp[:40]
    for signals, real in ((0, 0), (2, 0), (1, 3)):
        h = Hunt(0, 720, [[60, False, 3, True]] * signals + [[90, True, 3, True]] * real)
        for n, slut in ((2, "it was the longer of two"), (3, "it was the longest of three hunts")):
            rad = f"klockan 14.05 {_hunt(h, n)}"
            assert not en.saknas(rad) and en.tr(rad).endswith(slut), (rad, en.tr(rad))
    for till in (1.8e9, 1.8e9 + 90 * 86400):
        nej = banned_text(SimpleNamespace(till=till, skal=BAN_REASON))
        assert not en.saknas(nej) and " den " not in en.tr(nej), en.tr(nej)
    for lang, kort in SIGHTED.values():
        forsta, _, rest = lang.partition(", ")
        for t in (lang, kort, rest or forsta, f"S-3 {forsta}", f"Klassning god: {rest or forsta}"):
            assert not en.saknas(t), t


def test_the_smaller_corrections_of_the_review():
    assert en.tr("Eld ges alltid som skriven order.") == "Firing is always a typed order."
    assert en.tr("den 22 oktober kl. 14.00 (UTC)") == "22 October at 14.00 (UTC)"
    assert en.tr("fart back 2,4 kn") == "speed astern 2.4 kn"
    assert en.tr("~2 559") == "~2,559" and en.tr("▶ 2 559") == "▶ 2,559"



@pytest.mark.parametrize("sagt, tonnage", [("9 000", "9,000"), ("999", "999"), ("12 500", "12,500")])
def test_numbers_and_designations(sagt, tonnage):
    assert en.tr(f"3, cirka {sagt} ton") == f"3, about {tonnage} tons"
    assert en.tr("kurs 090 120") != "course 090,120"


def test_values_joined_in_one_text():
    from sim.sonar import _CLASS_STAGES
    for klass in {k for steg in _CLASS_STAGES.values() for k in steg}:
        forsta, _, rest = klass.partition(", ")                             # som klientens tabell och telefonens lista
        for t in (f"S-3 {forsta}", f"Klassning god: {rest or forsta}", f"{klass} · god"):
            assert not en.saknas(t), t


def test_every_refusal_of_the_server_has_english():
    import time as _t
    from server.app import _when, recalled_text
    for m in range(12):
        t = f"spärrad från servern till {_when(_t.mktime((2026, m + 1, 5, 12, 0, 0, 0, 0, 0)))}"
        assert not en.saknas(t), t
    nej = en.tr(recalled_text(1.8e9))
    assert not en.saknas(recalled_text(1.8e9)) and nej.endswith("for a day") and "at the earliest. Twice" in nej


def test_the_phone_order_and_the_same_order_in_english_are_one():
    """Starpom ringer inte om ett förslag som är ordern kaptenen just gav, på vilket språk och hur kort han än skrev den."""
    import random
    from types import SimpleNamespace

    from sim.events import OrderIssued
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations.starpom import FirstOfficer
    g = Game(build_scenario("kuba", random.Random(1)), seed=1, warm_up=False)
    st = g.station(FirstOfficer)
    st.in_command = True
    for skrivet, forslag, samma in (("course 090", "kurs 090", True), ("f 4", "fart 4", True), ("course 090", "kurs 100", False)):
        st._on_issued(OrderIssued(g.now, skrivet, g.registry.parse(skrivet), "captain"))
        assert (st._against_phone_order(SimpleNamespace(alarm=False), forslag) is None) == samma, skrivet


def test_the_orders_in_the_players_guide_work():
    """docs/PLAYING.md: varje order i tabellen är en order (eller klientens ord), och samma som den svenska."""
    import re
    from sim.en.order import KLIENTORD, svensk_order
    text = (Path(__file__).resolve().parents[1] / "docs" / "PLAYING.md").read_text(encoding="utf-8")
    tabell = text[text.index("| Area |"):text.index("`help` lists")]
    lika = {"sonar", "radar", "radio", "fix", "n", "position"}
    fel = [o for o in re.findall(r"`([^`]+)`", tabell) if svensk_order(o.lower()) is None and o.lower() not in lika
           and not re.fullmatch(r"s-\d", o.lower())]
    assert fel == []
    assert all(w in KLIENTORD for w in ("instruments", "chart", "boat", "lookout", "overview", "log", "signals", "world map"))


def test_the_sentences_the_final_review_found_half_in_swedish():
    from sim.overfart import AREA_NAMES
    assert en.tr("B-59: enligt staben den 22, kl. 14.17.") == "B-59: according to the staff on the 22nd at 14.17."
    assert en.tr("B-59 i Karibien och B-12 i Norska havet") == "B-59 in the Caribbean and B-12 in the Norwegian Sea"
    for namn in AREA_NAMES.values():
        for text in (f"B-59 i {namn}", f"B-34 är på väg till {namn}, och en kapten har en båt åt gången", f"B-34 är i {namn}, och en kapten har en båt åt gången"):
            assert not en.saknas(text), text
            assert " i " not in en.tr(text) and " och " not in en.tr(text)


def test_the_repeated_recommendation_is_said_again_in_english():
    """`recommendations` genom ett riktigt spel: förslaget som väntar, på engelska (`GameHost.citerbara`)."""
    room, ut = _spela(("en", None), order=("kurs mott 090", "förslag"))
    for sant, start in zip(ut, ("Latest recommendation: Captain", "Senaste förslaget: Kapten")):
        sagt = [r["text"] for r in _rapporter(sant) if r["type"] == "order.suggestion_repeat"]
        assert len(sagt) == 1 and sagt[0].startswith(start), sagt
