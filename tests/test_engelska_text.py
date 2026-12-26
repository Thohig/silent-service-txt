"""Hela raderna på engelska, så som spelet och servern skriver dem sedan världen kom: slutets facit, stabens telegram om krisen och
kamraterna, passens order, lobbyns besked och skrivbordets lappar. Ordbokens nycklar prövas i test_engelska.py; här deras sammansättning."""
import itertools
import random

import pytest

import engelska_falt  # noqa: F401  (sys.path)
from engelska_falt import svenska
from sim import en, facit, kamrater, krisdagar, world_map
from sim.fmt import count
from sim.overfart import AREA_NAMES


def _hel(*texter: str) -> None:
    fel = {t: (en.tr(t), en.saknas(t)) for t in texter if en.saknas(t) or svenska(en.tr(t).replace("one meter", ""))}
    assert fel == {}


STATE = {"djup": 60, "fart": 5.5, "kav": True, "mast": True, "yta": False}
YTA = {"djup": 0, "fart": 5.0, "kav": False, "mast": False, "yta": True}


def _rader():
    for slag in facit.WORDS:
        for how in facit.FOUND:
            yield {"vad": "funnen", "hur": how, "slag": slag, "sid": "x", "nm": 3.2, "narmast": 0.4, "t": 0, "sist": 90, "s": 22,
                   **({"namn": "K-57 (under stabens befäl)"} if slag == "own" else {}), **STATE}
        for how in ("torped", "sjunkbomb", "kanoner"):
            for nm in ({"nm": 0.3}, {}):
                yield {"vad": "skott", "hur": how, "slag": slag, "sid": "x", "t": 0, "sist": 0, "namn": "Omsk", **nm, **STATE}
        for how in ("kollision", "torped", "kanoner"):
            yield {"vad": "träff", "hur": how, "slag": slag, "sid": "x", "t": 0, "sist": 0, **STATE,
                   **({"namn": "K-57"} if slag == "own" else {})}
    for how in ("nät", "hydrofon", "sändning"):
        yield {"vad": "funnen", "hur": how, "t": 0, "sist": 0, "s": 8, **YTA}
    for n in range(1, 15):
        yield {"vad": "träff", "hur": "sjunkbomb", "m": n, "skador": n, "slag": "destroyer", "sid": "x", **STATE}
        yield {"vad": "eget", "hur": "torped", "n": n, **STATE}
    yield {"vad": "eget", "hur": "kärnladdning", "n": 1, **YTA}
    yield {"vad": "djup", "hur": "", "prov": 300, **STATE}
    yield {"vad": "grund", "hur": "", "kn": 4.5, **STATE}
    yield {"vad": "sänkte", "hur": "torped", "slag": "tanker", "sid": "y", "nm": 1.0, **STATE}


def test_the_reckoning_at_the_end():
    texter = [facit._text(dict(r), "K-114", known) for r in _rader() for known in (set(), {"destroyer", "submarine", "merchant"}, {"x", "y"})]
    _hel(*texter)
    ombord = [{"som": "S-3", "klass": "jagare", "nm": nm, "kval": k, "tappad": t} for nm, k, t in
              ((3.0, "god", False), (None, None, True), (None, None, False))]
    tro = [facit._belief({"sid": "x", "ombord": b, **nm}, set(), heard) for b in [{"som": None}, *ombord] for nm in ({"nm": 2.3}, {})
           for heard in (set(), {"x"})]
    _hel(*filter(None, tro))
    _hel(*(facit.HEAD.get(k, "Patrullen är slut").format(boat="K-114") for k in (*facit.HEAD, "x")), *facit.WHY.values(), *facit.STRUCK.values(),
         *facit.SINKS, *(t for t, _ in facit.LINES), "Fienden fann er aldrig.", "Ingen fiende hade med förlusten att göra.")
    delar = ["mitten", *(f"{a}{b}ra delen" for a, b in itertools.product(("nord", "syd"), ("öst", "väst"))),
             "norra delen", "södra delen", "östra delen", "västra delen"]
    _hel(*(f"{o[0].upper()}{o[1:]}, {d}" for o in AREA_NAMES.values() for d in delar))
    assert en.tr("En jagare fick eko på K-114 med sin sonar, på 3,2 sjömil och som närmast mindre än en halv sjömil. Båten gick på 60 "
                 "meter, 5,5 knop, och propellern kaviterade.") \
        == "A destroyer got an echo off K-114 on active sonar, at 3.2 miles and less than half a mile at the closest. The boat was at 60 " \
           "meters, making 5.5 knots, and the propeller was cavitating."


def _bragder(rng: random.Random) -> list[kamrater.Deed]:
    return [kamrater.Deed(rng.choice(("K-57", "B-130", "K-19")), rng.choice([a for a in AREA_NAMES]), rng.choice((kamrater.SUNK, kamrater.TASK,
                          kamrater.SILENT)), rng.choice(sorted(set(kamrater.SHIP_WORDS.values()))), 0) for _ in range(rng.randint(1, 9))]


def test_the_staffs_news_of_the_other_boats():
    rng = random.Random(1)
    _hel(*(kamrater.news_text(_bragder(rng)) for _ in range(300)))
    slag = ("örlogsfartyg", "konvojfartyg", "ubåt")
    for n in range(1, 14):
        sanka = kamrater._and([kamrater._count(n, s) for s in slag])
        antal = kamrater.NUMBERS[n] if n < len(kamrater.NUMBERS) else n
        _hel(kamrater._and([f"sänkte {sanka}", f"löste {antal} uppdrag", "kom inte hem"]), f"löste {antal} uppdrag", "patrullerade",
             count(n, "torped", "torpeder", neuter=False))
    assert en.tr("FRÅN HUVUDSTABEN. K-57 HAR SÄNKT ETT ÖRLOGSFARTYG OCH TVÅ UBÅTAR I KARIBIEN. B-130 OCH K-19 HAR LÖST SINA UPPDRAG I NORSKA "
                 "HAVET.") == "FROM NAVAL MAIN STAFF. K-57 HAS SUNK ONE WARSHIP AND TWO SUBMARINES IN THE CARIBBEAN. B-130 AND K-19 HAVE COMPLETED " \
                              "THEIR MISSIONS IN THE NORWEGIAN SEA."


def test_the_crisis_day_by_day():
    texter = [t for d in krisdagar.DAYS for a in AREA_NAMES if (t := d.words(a, AREA_NAMES[a].upper())) is not None]
    assert len(texter) > 10
    _hel(*texter)
    _hel(*(s.sv for s in (*itertools.chain(*krisdagar.CRISIS_BROADCASTS.values()), *krisdagar.AGREEMENT_BROADCASTS)))


def test_our_boats_as_the_staff_sees_them():
    from sim.world_map import FleetBoat
    rng = random.Random(2)
    haven = list(AREA_NAMES)
    for _ in range(200):
        namn = rng.sample(["K-57", "B-130", "K-19", "K-3", "B-4"], rng.randint(1, 5))
        batar = tuple(FleetBoat(n, rng.choice(haven), rng.choice([None, None, *haven])) for n in namn)
        told = {n: [rng.choice(haven), rng.choice([None, *haven])] for n in namn if rng.random() < 0.5}
        _hel(world_map.fleet_text(batar, tuple(rng.sample(["K-8", "K-9", "K-10"], rng.randint(0, 3))), told))
    _hel(*(world_map.when(21, 0, t * 3600 * 7) for t in range(80)))


def test_the_lobbys_words():
    from server import intradet
    from server.app import ClosedAfterEnd
    from server.omrade import NOT_HERE
    for hav in intradet.TASKS:
        for n in range(9):
            for ny in (True, False):
                _hel(intradet._why({"nyckel": hav, "kaptener": n}, ny))
        for varfor in ("är fullt", "håller på att sluta", "spelar klart den förra världen", "hann bli fullt", "svarar inte",
                       "har ingen ledig plats", "tar inte emot er just nu", "är stängt för er en stund, för er förra båt slutade där"):
            _hel(intradet.changed(hav, varfor, "karibien"))
        _hel(str(ClosedAfterEnd(hav, 1.8e9)))
        for hur in ("gick förlorad", "är hemkallad"):
            for borta in ("", " medan ni var borta"):
                _hel(f"K-57 {hur} i {AREA_NAMES[hav]}{borta}", f"{hur} i {AREA_NAMES[hav]}{borta}. Starpom hade befälet.")
    _hel(NOT_HERE.format(AREA_NAMES["giuk"]))


@pytest.mark.parametrize("skal", [{"kind": "contact", "designation": "S-3", "label": "jagare", "bearing": 45, "range": 3.0, "quality": 2},
                                  {"kind": "hunted"}, {"kind": "time", "minutes": 20}])
def test_the_notes_on_the_desk_come_from_their_reasons(skal):
    from types import SimpleNamespace

    from sim.stations.starpom import reason_text
    text = reason_text(skal)
    st = SimpleNamespace(notes=(("04:10", text), ("04:20", "Uppgiften är avslutad: ni gav en ny kurs.")), decision_why=None)
    status = SimpleNamespace(**vars(st))
    tolk = en.Tolk(SimpleNamespace(game=SimpleNamespace(stations=[SimpleNamespace(note_data=((text, skal),))]), citerbara=[]))
    ut = [tolk._lapp(t, {text: skal}.get(t)) for _, t in status.notes]
    assert ut[1] == "The task is over: you gave a new course." and ut[0] and not svenska(ut[0])


def test_an_alarm_on_the_desk_is_quoted_in_english():
    from types import SimpleNamespace
    tolk = en.Tolk(SimpleNamespace(citerbara=[]))
    assert tolk._lapp("Larm: något som inte finns kvar.", {"kind": "alarm", "type": "x", "text": "något som inte finns kvar."}) == "Alarm: See the log."
    assert tolk._lapp("en gammal lapp", None) == "See the log."


def test_the_combat_readiness_in_the_menu():
    """Menyns beredskap växlar med tiden: varje steg har sitt ord."""
    from ui.menutext import READINESS, READINESS_SV
    for r in READINESS:
        _hel(r.sv, f"{READINESS_SV}: {r.sv}")


def test_the_staffs_tasks_with_their_numbers():
    """Uppdragens namn i översikten och på kortet: "passagen 2 ±0,2 nm"."""
    from sim.theatre import TASK_NAME
    from sim.campaign import NAME
    _hel(*(t for n in {*NAME.values(), *TASK_NAME.values()} for t in (n, f"{n} 2", f"{n} 12 ±0,2 nm")))


def test_the_joint_missions_and_the_signals():
    """De gemensamma uppdragen (KM2), signalerna och lampan (KM3), hela telegram och rader, också med en medbåt."""
    from sim.samarbete import WAR_ASK
    from sim.signaler import SIGNALS, WORDS_SV
    at = "CIRKA 5 SJÖMIL NORR OM ER"
    for m in ("B-59", "B-59 UNDER STABENS BEFÄL"):
        _hel(*(f"FRÅN HUVUDSTABEN. KAN NI TA ETT UPPDRAG TILLSAMMANS MED {m}? {w}. SVARA STABEN JA ELLER STABEN NEJ INOM 10 MINUTER." for w in WAR_ASK.values()),
             f"UPPGIFT 2. {m} BEVAKAR DEN ANDRA DELEN AV SPÄRREN, CIRKA 12 SJÖMIL NORDVÄST OM ER POST.",
             f"UPPGIFT 2. {m} DRAR FIENDEN TILL SIG CIRKA 9 SJÖMIL VÄSTER OM MÅLET OCH SÄNDER DÄRIFRÅN.",
             f"UPPGIFT 2. {m} SPANAR OCH RAPPORTERAR KONVOJEN. LÄGG ER I DESS VÄG.",
             f"{m} ÄR INTE LÄNGRE MED I DET GEMENSAMMA UPPDRAGET. UPPGIFT 3 GÄLLER, NI HAR DEN ENSAM.",
             f"UPPGIFT 4. DRA FIENDEN TILL ER MEDAN {m} NÄRMAR SIG SITT MÅL. GÅ TILL EN PLATS {at} OCH SÄND EN FULL RAPPORT DÄRIFRÅN SENAST KL 18.40. "
             "FIENDEN SKA PEJLA DEN. GÅ SEDAN DJUPT OCH LÄMNA PLATSEN.",
             f"UPPGIFT 4. KONVOJ UNDER ESKORT KL 14.00 {at}, KURS CIRKA 010, FART 12 KNOP. SÖK UPP DEN UTAN ATT UPPTÄCKAS OCH RAPPORTERA DESS LÄGE, "
             f"KURS OCH FART. {m} LIGGER I DESS VÄG OCH ANFALLER PÅ ER RAPPORT. ANFALL INTE SJÄLV FÖRRÄN RAPPORTEN ÄR SÄND.",
             f"vakten med {m}? staben ja eller staben nej, senast 14:20")
        # frasen ombord bär också namnet (BK3: "B-164 UNDER STABENS BEFÄL" stod kvar på svenska)
        for typ in ("radio.suggest.coop", "radio.coop.answer", "radio.coop.late", "radio.suggest.company", "radio.company.answer", "radio.company.waits",
                    "radio.company.late"):
            text = en.fraser()[typ]({"mate": m, "task": "avledningen", "clock": "14:20", "yes": True})
            assert m.split()[0] in text and "STABENS" not in text and not svenska(text), text
    for s in SIGNALS.values():
        _hel(f"FRÅN HUVUDSTABEN. SIGNAL FRÅN B-59 KL 14.05: {s.text}. DESS LÄGE VAR DÅ {at}.", f"TILL B-59: {s.word.upper()}.", s.said,
             f"signal B-59 {s.word}", f"signalera S-3 {s.word}")
    _hel("B-59 GÅR UNDER STABENS BEFÄL OCH SVARAR INTE PÅ SIGNALER. ER SIGNAL ÄR INTE FRAMFÖRD.", "B-59 NÅS INTE AV STABEN.",
         "DET BLIR INGET GEMENSAMT UPPDRAG. FORTSÄTT PATRULLERA.", "UPPGIFT 2. KONVOJEN GÅR INTE NU. B-59 BEVAKAR DEN ANDRA DELEN AV SPÄRREN, "
         "CIRKA 12 SJÖMIL NORDVÄST OM ER POST.", "staben väntar på två svar. Säg staben ja om uppdraget, det med B-59, eller staben ja om omplaceringen, den av B-4",
         "staben nej om omplaceringen", f"jag behöver signalen. Vi har {WORDS_SV}", "signalerna från B-59 och B-4",
         "vi signalerade till B-59 för 1 minuter sedan, högst en signal var tionde minut", "ingen övningstorped når S-3",
         "övningstorpederna laddas, klara om 1 minut", "övningstorpederna laddas, klara om 5 minuter", "ubåt, sovjetisk (Projekt 627), B-59")


def test_the_words_to_two_who_sail_together():
    """Paret (BK2, `sim/paret.py`): stabens ord, frågan efteråt och slutrapportens rad."""
    m, head = "B-130", "FRÅN HUVUDSTABEN. "
    nu = f"{head}NI OCH {m} OPERERAR TILLSAMMANS TILLS VIDARE. {m} PATRULLERAR CIRKA 11 SJÖMIL NORDVÄST OM ER. SKJUT EJ PÅ OIDENTIFIERADE UBÅTAR."
    _hel(nu, f"{nu} UPPGIFT 2 GÄLLER FÖRST. {m} HAR EN EGEN UPPGIFT FÖRST. ORDERN KOMMER NÄR NI BÅDA ÄR KLARA.",
         nu.replace("OM ER.", "OM ERT LÄGE KL 13.40."),
         f"{nu} {m} GÖR SIG KLAR, SENAST KL 14.25. ORDERN KOMMER NÄR NI BÅDA ÄR KLARA.",
         f"{head}UPPGIFT 2 INSTÄLLD. NI OCH {m} FÅR ETT GEMENSAMT UPPDRAG.",
         f"{head}ER DEL AV DET GEMENSAMMA UPPDRAGET ÄR AVSLUTAD. {m} HAR SIN DEL KVAR. FORTSÄTT PATRULLERA.",
         f"{head}DET FINNS INGET GEMENSAMT UPPDRAG FÖR ER OCH {m} NU. STABEN FÖRSÖKER IGEN VID NÄSTA SAMBANDSTILLFÄLLE.",
         *(f"{head}DET GEMENSAMMA UPPDRAGET ÄR {w}. VILL NI FORTSÄTTA TILLSAMMANS MED {m}? SVARA STABEN JA ELLER STABEN NEJ SENAST KL 14.20. "
           "UTAN SVAR FORTSÄTTER NI TILLSAMMANS." for w in ("LÖST", "AVSLUTAT")),
         f"{head}NI OCH {m} OPERERAR INTE LÄNGRE TILLSAMMANS.", f"{head}NI OCH {m} OPERERAR INTE LÄNGRE TILLSAMMANS. UPPGIFT 3 GÄLLER.",
         f"fortsätta tillsammans med {m}? staben ja eller staben nej, senast 14:20",
         f"{head}DET GEMENSAMMA UPPDRAGET ÄR LÖST. UPPGIFT 2 GÄLLER INTE LÄNGRE. VILL NI FORTSÄTTA TILLSAMMANS MED {m}? SVARA STABEN JA ELLER STABEN NEJ "
         "SENAST KL 14.20. UTAN SVAR OPERERAR NI INTE LÄNGRE TILLSAMMANS.",
         f"{head}NI OCH {m} OPERERAR INTE LÄNGRE TILLSAMMANS. UPPGIFT 3 GÄLLER, NI HAR DEN ENSAM.",
         *(f"{head}UPPGIFT 2: ANFALLET PÅ KONVOJEN {w}. ER RAPPORT BEHÖVS INTE LÄNGRE. FORTSÄTT PATRULLERA." for w in ("ÄR GENOMFÖRT", "LYCKADES INTE")),
         *(f"Vi seglade tillsammans med {m} i {h}{w}." for h in ("en timme", "två timmar", "en och en halv timme", "fem och en halv timme", "14 timmar")
           for w in ("", " och löste ett gemensamt uppdrag", " och löste 3 gemensamma uppdrag")))
    assert en.tr(f"Vi seglade tillsammans med {m} i två timmar och löste 3 gemensamma uppdrag.") \
        == f"We sailed together with {m} for two hours and accomplished 3 joint missions."


def test_the_signals_are_understood_in_english():
    """Varje ord handboken visar, och de andra i `order.SIGNAL`, med namnet och med kontakten."""
    from sim.en.ord_order import SIGNALORD
    from sim.en.order import SIGNAL
    from sim.signaler import SIGNALS, signal_word
    assert {*SIGNALS, "av", "på"} == set(SIGNALORD)
    assert {w: signal_word(w) for w in SIGNAL} == SIGNAL
    assert signal_word("banana") == "?"
