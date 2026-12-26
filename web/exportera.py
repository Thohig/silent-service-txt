"""Det webbklienten tar ur Python i stället för att skriva av: orden den hanterar själv, talets konstanter, de
ryska formlerna och provvärden för formateringen.

    uv run python web/exportera.py            # skriver web/client/src/ord.json
    uv run python web/exportera.py --kolla    # säger till (kod 1) om filen inte stämmer

Klientens eget färgval (`COLOUR_WORDS`) står här, eftersom terminalen inte har det. Källorna: vyregistret (`ui/views.py`), sjökortets teckenförklaring (`ui/chart.py`), centralens instrument (`ui/central_*.py`, `ui/instruments.py`), sonarens (`ui/sonar.py`,
`ui/sonar_render.py`, `sim/sonar_view.py`), ljud- och talorden (`ui/app.py`), talnivåerna och talets takt
(`ui/audio.py`), ordlistan (`sim/russian.py`) och kvaliteten (`sim/reports.py`). Formateringens provvärden
räknas med `sim/fmt.py`, så att klientens `format.ts` provas mot samma avrundning.
Huvudmenyn (6.3) tar sina texter, tider och uppdrag ur `ui/menu*.py`.
`tests/test_klientkontrakt.py` vaktar att filen är aktuell och att inget klientord är en order.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "client" / "src" / "ord.json"
ORD_EN = OUT.with_name("ord.en.json")                       # bara för den som spelar på engelska (sim/en/, src/sprak.ts)
ORD_EN_PROV = ROOT / "web" / "client" / "test" / "ord.en.prov.json"

# Texter som prövar reglerna i ordboken (hela, mönster, delar, versaler, dokument, det som saknas), i Python och TypeScript
PROVTEXTER = (
    "", "6,2", "djup 60 m", "Djup 60 m", "DÅLIG", "dålig", "djup 60 m, fart 6,5 kn", " kurs 045 ", "dålig · säker",
    "kurs 090\nfart 5 kn", "Ett ord som saknas helt", "djup kvaxi m", "god och säker", "djup 60 m.", "Kurs 045, okändord",
    "kurs mot S-1", "eld S-1 (torpedrummet väljer tub)", "ШИФРОГРАММА · Вх. № 417/с", "vrak 2", "Nord-7 ±0,6 nm",
    "ORDER 7\n\n1. Gå på kurs 045 och håll djup 60 m\n   med fart 5 kn.\n2. kurs 090",
)

# Klientens färgval (docs/historik/PLAN_VARLDEN_D3.md beslut 9): bara webbklienten har det, terminalen har sina egna färger.
COLOUR_WORDS = {"färger": "byt", "färger ljusa": "ljusa", "färger mörka": "morka"}
# Sjökortets färger för sig (2026-12-20): ljust eller mörkt kort oberoende av resten; byt: det andra.
CHART_COLOUR_WORDS = {"sjökort färger": "byt", "sjökort ljust": "ljusa", "sjökort mörkt": "morka"}

# Mobilvyn (MV1, web/client/src/mobil/): telefonens egna texter. De finns bara i klienten, men står här med de andra, så
# att allt spelaren läser går att översätta på ett ställe.
SKRIVBORD = {
    "direktiven": "Direktiven:", "direktiv": "{uppgift} · {fart} · starpom ringer: {ring}", "tiden": "Tiden går:",
    "vantar": "Tiden står på 1×: starpom väntar på ert svar. Svara, och låt sedan tiden gå vidare (fortsätt).",
    "beslut": "Tiden står på 1×: starpom väntar på ert ja eller nej. Fortsätt låter den gå vidare {vart}.",
    "star": "Tiden står på 1×. Fortsätt låter den gå vidare {vart}.",
    "andra": "Tiden går i {takt}×: en annan kapten i havet behöver lägre takt.",
    "frammest": "Tiden går i {takt}×: ni ligger främst i världen.",
    "grupper": {"tiden": "Tiden till", "uppgiften": "Uppgiften", "farten": "Farten", "ring": "Ring mig vid", "staben": "Till staben"},
    "fortsatt": "Fortsätt", "samband": "Sambandet", "malet": "Målet", "kontakt": "Nästa kontakt",
    "posten": "Till posten", "patrullera": "Patrullera här", "folj": "Följ", "undan": "Håll undan", "inget": "Håll kursen",
    "tyst": "Tyst", "normal": "Normal", "snabb": "Snabb",
    "ring_alltid": "Varje kontakt", "ring_orlog": "Örlogsfartyg", "ring_fara": "Bara fara",
    "uppdrag": "Begär uppdrag",
    "haven": [["karibien", "Till Karibien", "karibien"], ["clyde", "Till Clyde", "clyde"], ["norska", "Till Norska havet", "norska havet"],
              ["nord3", "Till Barents", "barents"]],
    "telegram": "Telegrammen", "logg": "Loggboken", "sjokort": "Sjökortet", "varldskarta": "Världskartan",
}

MOBIL = {
    "flikar": {"laget": "Läget", "centralen": "Centralen", "styr": "Styr", "karta": "Karta", "kontakter": "Kontakter", "hytten": "Hytten"},
    "topp": {"kurs": "Kurs", "fart": "Fart", "djup": "Djup", "befal": "Befäl", "ni": "Ni", "starpom": "Starpom"},
    "flikarna": "Flikarna",
    "skriv": "Skriv en order", "ge_skriven": "Ge",
    "ny_order": "Ny order:", "ge_order": "Ge order", "angra": "Ångra",
    "forslag": "Förslag:", "fraga": "Fråga:", "ja": "Ja", "ja_upprepa": "Ja, upprepa", "nej": "Nej",
    "nere": "Ingen förbindelse. Båten är kvar: starpom tar befälet om ni dröjer, och ni får tillbaka det när ni är här igen.",
    "borta": "Förbindelsen är borta: {skal}.",
    "utan_forbindelse": "ingen förbindelse just nu",
    "visa_ordern": "Visa hela ordern", "ta_befalet": "Ta befälet",
    "fot_klar": "Ordern är dechiffrerad.",
    "rundtur": "Starpom visar runt i båten.", "vidare": "Vidare", "rundtur_slut": "Avsluta rundturen",
    "slut": "Uppdraget är slut. Slutrapporten står under Läget.", "till_menyn": "Till menyn",
    "hjalp": "Skriv hjälp för en lista över order. Besättningens frågor står under alla flikar, med Ja och Nej.",
    "vyer": "Flikarna längst ned: Läget (loggen och skrivna order), Centralen (stationerna: sonar, periskop, ubåten, avdelningarna), "
            "Styr (mätarna och knapparna), Karta, Kontakter och Hytten. Eld, salva, kärnladdning och nödblåsning skrivs alltid.",
    "logg": "Loggen står under Läget: dra i den för att läsa bakåt.",
    "styr": {"dra": "Dra visaren och släpp. Ordern går när ni trycker Ge order.", "fart": "Fart",
             "stopp": "Stopp", "sakta": "Sakta {n}", "halv": "Halv {n}", "full": "Full {n}"},
    "karta": {"narmare": "Närmare", "langre": "Längre ut", "egen": "Egen båt", "tecken": "Tecken"},
    "varning": {"aktiv sonar": "Pingen hörs långt och avslöjar oss."},
    "centralen": {"ni_ar": "ni är i {rum}", "uppe": "periskopet är uppe", "om": "Tryck på en station för att öppna den. Tryck på Centralen längst ned för att komma tillbaka hit.",
                  "stationer": {"utsikt": ["Periskop och brygga", "det utkiken ser"], "styr": ["Rodret", "kurs, fart och djup"],
                                "sonar": ["Sonar", "vattenfallet"], "karta": ["Kartbordet", "sjökortet"],
                                "ubat": ["Ubåten", "djupprofilen och systemen"], "rummen": ["Avdelningarna", "gå i båten"],
                                "varldskarta": ["Världskartan", "haven och våra båtar"], "telegram": ["Telegrammen", "loggboken"]}},
    "rummen": {"hemma": "Ni är i centralen. Tryck på ett rum för att gå dit.", "ga": "Gå till", "hytten": "Hytten"},
    "ubat": {"profil": "Djupprofil", "tavla": "Systemen", "auto": "Automatiskt", "grundare": "Djup +", "djupare": "Djup −", "langre": "Längre tid"},
    "telegram": {"bara": "Bara telegrammen visas.", "allt": "Visa hela loggen"},
    "utsikt": {"dra": "Dra i bilden för att vrida blicken.", "namn": "Periskopet", "upp": "Periskop upp", "ned": "Periskop ned", "svep": "Svep runt", "hog": "Hög förstoring",
               "lag": "Låg förstoring", "forut": "Förut", "foto": "Foto", "periskopdjup": "Periskopdjup",
               "nere": "periskopet är nere", "hall": "förstoringen byts när periskopet hålls uppe",
               "framme": "djupet räcker redan", "forra": "◂ Förra", "nasta": "Nästa ▸", "kikare": "Kikaren", "ogat": "Ögat",
               "okular": "Okularet", "panoramat": "Panoramat"},
    "sonar": {"minuter": "{n} min", "relativ": "Relativ", "vrid": "Vrid 90°", "losning": "Lösning", "aktiv": "Aktiv sonar …",
              "dra": "Dra i sidled eller tryck i vattenfallet för att ställa bäringen.", "baring": "Bäring {b}: {vad}",
              "inget": "inget spår", "tappad": "tappad"},
    "kontakter": {"inga": "Inga kontakter.", "baring": "Bäring", "avstand": "Avstånd", "losning": "Lösning", "klassning": "Klassning",
                  "eld": "Eld ges alltid som skriven order."},
    "hytten": {"ni": "Ni har befälet. Lämna över innan ni lägger undan telefonen.",
               "starpom": "Starpom har befälet. Ni kan lägga undan telefonen.",
               "lamna": "Lämna befälet", "ta": "Ta befälet", "rapport": "Lägesrapport", "svara": "Svara i telefonen",
               "centralen": "Till centralen", "ringer": "Snabbtelefonen från centralen ringer.",
               "lampan": "Lampan på snabbtelefonen lyser: starpom har något att säga.", "beslut": "Ert beslut",
               "rummet": "Avdelningarna", "kartan": "Världskartan",
               "almanackan": "Almanackan: {datum}.", "overfart": "Överfarten", "pavag": "{bat} är på väg", "tak": "Högst {tak}×: ni ligger främst i världen.",
               "vantar": "{bat} väntar vid kanten"},
    "meny": {"ombord": "Gå ombord", "starta": "Starta", "oppna": "Öppna", "lamna": "Lämna båten", "byt": "Byt", "tillbaka": "Tillbaka till menyn",
             "farger": "Spelets vyer i ljusa eller mörka färger. Orden färger, sjökort ljust och sjökort mörkt gör samma "
                       "sak i spelet."},
}

# Världskartan (V3): vyns och menysidans texter (`web/client/src/varldskarta.ts`)
VARLDSKARTA = {
    "namn": "världskarta", "ord": ["världskarta", "världskartan", "världen"],
    "rubrik": "VÄRLDSKARTAN", "skala": "ej i skala",
    "utanfor": "Världskartan finns bara i världen.",
    "fot": "← → visar ett hav · Esc tillbaka", "fot_meny": "← → visar ett hav · Esc tillbaka",
    "i_menyn": "Haven, vägarna mellan dem och våra båtar, som staben ser dem nu.", "meny": "Världskartan",
    "i_menyn_enter": "Enter öppnar kartan.",
    "lage": "{datum} 1962 · {lage}", "fragar": "Frågar servern om läget …",
    "nere": "Servern svarar inte just nu: båtarna syns när den gör det.",
    "lage_nar": "Läget är {lage} enligt staben {nar}.", "lage_okant": "Staben har inte sagt något om läget än.",
    "har_bat": "Er båt, {bat}, är här.", "egen_vag": "{bat} är på väg hit från {fran}.",
    "egen_bort": "{bat} är på väg härifrån till {till}.",
    "bat": "{bat}: enligt staben {nar}.", "bat_nu": "{bat}.", "bat_borta": "Kaptenen är borta: {bat}.",
    "bat_hit": "{bat} är på väg hit från {fran}", "bat_bort": "{bat} är på väg till {till}",
    "egen_pass": "Er båt, {bat}, är i {passet}.", "bat_pass": "{bat} går genom {passet}",
    "enligt": "enligt staben {nar}", "borta": "kaptenen är borta",
    "ingen": "Staben har inte sagt något om någon annan båt här.", "ingen_nu": "Ingen båt här nu.",
    "antal": ["1 båt", "{n} båtar"], "gar_till": "Härifrån går vägen till {haven}.", "genom": "{hav} genom {passet}",
    "beskrivning": "Karta över världens fyra hav. Pilarna går mellan haven, och texten under kartan säger vad som finns där.",
}

# Bäringsdriftens provvärden (sim/sonar_view.py drift_words), grader per minut; None: okänd.
DRIFT_VALUES = (None, 0.0, 0.29, 0.3, -0.3, 0.05, 1.25, -1.25, 2.35, 9.94, 9.95, 9.96, -9.99, 10.0, 10.5, 11.5, -12.3, 45.0)

FORMAT_VALUES = (0.0, 0.04, 0.05, 0.06, 0.15, 0.25, 0.35, 0.45, 1.25, 2.5, 3.95, 4.05, 5.249999999999999, 6.2,
                 9.96, 12.75, -0.25, 359.4, 359.5, 359.6, 0.5, 1.5, 2.5001, 180.5, 44.5, 45.5, 720.3, -1.0)


def runs(text) -> list[list[str]]:
    """Rich-text som [text, stil] i följd, stilen som rich skriver den ("bold #d8c8a0 on #5a1410"; tom: ingen)."""
    import io
    from rich.console import Console
    console = Console(file=io.StringIO(), width=10_000, color_system="truecolor")
    out: list[list[str]] = []
    for seg in text.render(console, end=""):
        style = "" if seg.style is None or not str(seg.style) or str(seg.style) == "none" else str(seg.style)
        if out and out[-1][1] == style:
            out[-1][0] += seg.text
        elif seg.text:
            out.append([seg.text, style])
    return out


def world_map() -> dict:
    """Världskartan (V3): haven, vägarna och passen ur `sim/overfart.py`, i vägarnas ordning, med texterna."""
    from sim import overfart
    gates = {overfart.BJORNO: "bjorno", overfart.GIUK: "giuk"}
    ways = [{"mellan": [a, b], "pass": gates[leg.gate] if leg.gate is not None else None}
            for (a, b), leg in overfart.LEGS.items() if (b, a) not in list(overfart.LEGS)[:list(overfart.LEGS).index((a, b))]]
    seas = list(dict.fromkeys(k for w in ways for k in w["mellan"]))
    return {**VARLDSKARTA, "hav": [{"nyckel": k, "namn": overfart.AREA_NAMES[k]} for k in seas], "vagar": ways,
            "pass": [{"nyckel": k, "namn": g.name} for g, k in gates.items()]}


def menu() -> dict:
    """Huvudmenyn (ui/menu.py, ui/menutext.py, ui/menu_scene.py): färgerna, sidhuvudet, beredskapen, fjärrskrivaren och
    Radio Moskva med sina tider, uppdragen i avdelningar med beskrivningen som Textual skriver den, rummen och bilden."""
    from ui import menu as m, menu_audio as ma, menu_scene as sc, menutext as mt
    from sim.scenario import ROOMS
    from server.omrade import AREA_MENU, HARBOR, PASS_MENU, WORLD_AREAS
    stamps = {mt.STAMP_TRAINING: "tjanst", mt.STAMP_SECRET: "hemligt", mt.STAMP_TOP_SECRET: "strangt",
              mt.STAMP_SPECIAL: "sarskild"}
    groups = []
    for g in m.mission_groups():
        groups.append({
            "nyckel": g.key, "rubrik": g.heading, "datum": g.date, "avdelning": g.section,
            "varianter": [{
                "nyckel": sd.key, "titel": sd.title,
                "etikett": m.split_title(sd.title)[1] or "hela uppdraget",
                "langd": f"~{sd.minutes} min" if sd.minutes else "lång",
                "stampel": stamps[mt.stamp_for(sd.key, sd.title)],
                "beskrivning": runs(m.brief(sd, g)),
            } for sd in g.variants],
        })
    return {
        "farger": {"bg": mt.BG, "ink": mt.INK, "dim": mt.DIM, "rod": mt.RED, "rod_mork": mt.RED_DARK, "banderoll": mt.BANNER,
                   "highlight_bg": mt.HIGHLIGHT_BG, "highlight_fg": mt.HIGHLIGHT_FG, "rule": mt.RULE,
                   "ticker_bg": mt.TICKER_BG},
        "sidhuvud": {"ru": list(mt.HEADER_RU), "sv": list(mt.HEADER_SV), "bat": list(mt.BOAT)},
        "inledning": {"rubrik": mt.PROLOGUE_TITLE, "stycken": list(mt.PROLOGUE), "i_menyn": mt.PROLOGUE_MENU,
                      "tangenter_rad": mt.PROLOGUE_KEYS},
        "beredskap": {"ru": mt.READINESS_RU, "sv": mt.READINESS_SV,
                      "nivaer": [[r.ru, r.sv, r.blink] for r in mt.READINESS]},
        "fjarrskrivare": {"skylt": mt.TELETYPE[0], "avsandare": mt.TELETYPE[1], "cps": mt.TICKER_CPS,
                          "hall_s": mt.TICKER_HOLD_S, "varv_s": mt.TICKER_CYCLE_S,
                          "meddelanden": [[d.stamp, d.level, d.text, mt.dispatch_duration(i)]
                                          for i, d in enumerate(mt.DISPATCHES)]},
        "radio": {"skylt": mt.RADIO[0], "avsandare": mt.RADIO[1], "ratten": mt.RADIO[2], "forsta_s": mt.RADIO_FIRST_S,
                  "var_s": mt.RADIO_EVERY_S, "ratt_s": mt.RADIO_TUNE_S,
                  "sandningar": [[b.ru, b.sv, mt.radio_show_s(b)] for b in mt.BULLETINS],
                  # inspelningen per sändning (`web/ljud.py` radio/<namn>); null: ingen, bara brus
                  "inspelningar": [ma.recording_path(b.ru).stem if ma.recording_path(b.ru).is_file() else None
                                   for b in mt.BULLETINS]},
        "avdelningar": [list(x) for x in m.SECTIONS],
        "uppdrag": groups,
        "rum": [{"nyckel": r.key, "titel": r.title, "om": r.summary, "minuter": r.minutes} for r in ROOMS.values()],
        # världens områden (planens 5.6, server/omrade.py): läget (epoken, havets datum) frågar menyn servern om
        "omraden": [{"nyckel": k, "etikett": AREA_MENU[k][0], "titel": AREA_MENU[k][1], "om": AREA_MENU[k][2]}
                    for k in WORLD_AREAS],
        # passen mellan haven (V4): aldrig att välja, bara raden "Fortsätt i …" när spelarens båt är där
        "passen": [{"nyckel": k, "etikett": v[0], "titel": v[1], "om": v[2]} for k, v in PASS_MENU.items()],
        # hamnen är verkstad (H2): raden finns bara i utvecklingsläget mot en server som har den öppen
        "verkstad": [{"nyckel": k, "etikett": AREA_MENU[k][0], "titel": AREA_MENU[k][1], "om": AREA_MENU[k][2]}
                     for k in (HARBOR,)],
        "lista_bredd": m.LIST_WIDTH, "etikett_bredd": m.LABEL_WIDTH, "ruta_s": m.FRAME_S, "blink_s": m.BLINK_S,
        "bild": {"rader": m.SCENE_ROWS, "min_hojd": m.SCENE_MIN_HEIGHT, "min_kol": sc.MIN_COLS, "min_rader": sc.MIN_ROWS,
                 "text": sc.CAPTION, "farger": {"star": sc.STAR, "hill": sc.HILL, "sea": sc.SEA, "hull": sc.HULL,
                                                "hull_top": sc.HULL_TOP, "pier": sc.PIER, "snow": sc.SNOW,
                                                "lamp": sc.LAMP}},
    }


def sound() -> dict:
    """Ljudets tabeller (ui/audio.py, ui/ambience.py, ui/menu_audio.py) för klientens mixer (6.2–6.3); ljuden själva
    förrenderas av `web/ljud.py`. Bakgrundsljudets regler (`ambient_targets`) är kod i klienten, provad mot
    fixturen `ljudmal.json` (`web/fixturer.py`)."""
    from sim import rooms
    from sim.krisdagar import SPOKEN
    from sim.stations.torpedo_room import RELOAD_CLANK_S, RELOAD_QUIET_S, RELOAD_S
    from ui import ambience, audio, menu_audio
    from sim.krisdagar import OUTBREAK_BROADCASTS
    from sim.stations.radio.cabin import may_have_music
    from web import suliko
    return {
        "mixervolym": ambience.MIX_VOLUME,
        "glid_s": ambience.SMOOTH_S,
        "ljudvolym": audio.SOUND_VOLUME,
        "max_ljud": audio.MixPlayer.MAX_SOUNDS,
        "larm_per_typ": audio.CUE_BY_TYPE,
        "langa_larm": list(audio.LONG_CUES),
        "hydrofon": {k: list(v) for k, v in audio.TRANSIENT_SOUND.items()},
        "karnladdning_se": audio.NUCLEAR_SE,
        "egna": audio.OWN_SOUND,
        "omladdning_mellan_s": [RELOAD_S - RELOAD_CLANK_S, RELOAD_QUIET_S - RELOAD_CLANK_S],   # mellan slammren (torpedrummet)
        "minsta_volym": audio.MIN_VOLUME,
        "samma_ljud_s": audio.SAME_SOUND_S,
        "klocka_volym": audio.BELL_VOLUME,
        "meny": {"volym": menu_audio.GAIN, "under_radio": menu_audio.MUSIC_UNDER_RADIO,
                 "telegraf": menu_audio.TELEGRAPH_GAIN, "ratt": menu_audio.TUNING_GAIN, "rost": menu_audio.RADIO_GAIN,
                 "efter_s": menu_audio.OFF_AIR_S},
        # Radio Moskva ombord (ljud/moskva.ts): radiohyttens rad före och efter texten, och de sändningar som är inspelade
        "moskva": {"rad": rooms.text("radio.moscow", {"text": "|"}).split("|"), "musik": suliko.NAME,
                   "inslag": [[b.sv, menu_audio.recording_path(b.ru).stem] for b in SPOKEN
                              if menu_audio.recording_path(b.ru).is_file()],
                   # Suliko svagt under en och annan nyhet (SU2), samma dagar som musiken mellan dem
                   "matta": {"fil": suliko.BED, "styrka": suliko.BED_LEVEL, "andel": suliko.BED_CHANCE,
                             "under": [b.sv for b in SPOKEN if may_have_music(b) and b not in OUTBREAK_BROADCASTS]}},
    }


def manual() -> dict:
    """Order och ordlista (ui/manual.py): orderna per roll ur stationernas `COMMANDS`, vyernas och ljudets ord,
    tangenterna (ljudet med ctrl+l, `ui.keys.CLIENT_SOUND_KEY`) och besättningens ryska ord. Talets språk väljs bara i
    verkstaden: i klienten läses de ryska orden inte upp."""
    from sim.russian import WORDS
    from ui import app, manual as m, menu
    from ui.keys import CLIENT_SOUND_KEY
    return {
        "rubrik": m.TITLE, "tangenter_rad": m.KEYS_LINE, "i_menyn": menu.MANUAL_BRIEF,
        "order_rubrik": m.ORDERS, "order_inledning": m.ORDERS_INTRO,
        "order": [[h, helps] for h, helps in m.order_sections()],
        "vyer_rubrik": m.VIEWS_SOUND, "vyer": [m.VIEWS, m.VIEW_WORDS], "ljud": [m.SOUND, [w for w in m.SOUND_WORDS if w not in app.SPEECH_WORDS] + [f"tal {CALM}"]],
        "tangenter": [list(k) for k in m.keys(CLIENT_SOUND_KEY)],
        "ord_rubrik": m.WORDS_HEADING, "ord_inledning": CLIENT_WORDS_INTRO,
        "ord": [[w.latin, w.cyrillic, w.meaning] for w in WORDS.values()],
    }


# Klientens besättning talar spelarens språk (2026-12-23); verkstadens texter om ryskt tal gäller inte där.
CLIENT_WORDS_INTRO = "Fraserna står i besättningens rapporter i loggen. De läses inte upp: besättningen talar svenska."
CLIENT_SETTINGS_BRIEF = "Ljud, uppläsning och slumpfrö."


# Klientens egen talnivå (kaptenen 2026-12-24: tystare som standard): larm, förslag och svaren på kaptenens order.
# Verkstaden (ui/audio.py) är fryst och har kvar sina fyra.
CALM = "lugnt"
CALM_TEXT = "larm, förslag och svar på era order"
CALM_CYCLE = (CALM, "viktigt", "allt", "larm", "av")
CALM_HELP = ("{level}. Lugnt: larm, förslag och svaren på det ni beordrar eller frågar. Viktigt: också kontakter, lösningar och annat "
             "besättningen rapporterar. Allt: varje replik; annars är kvittenserna bara \"Uppfattat\". Larm: bara larm och förslag. Loggen har alltid allt. "
             "Under spelet: tal lugnt, tal viktigt, tal allt, tal larm, tal av.")


def speech_levels() -> dict:
    from ui import audio
    return {"talnivaer": [audio.ALL, audio.IMPORTANT, CALM, audio.ALARMS, audio.SILENT],
            "talniva_rang": audio.LEVEL_RANK | {CALM: 2}, "talniva_standard": CALM,
            "talniva_text": audio.LEVEL_TEXT | {CALM: CALM_TEXT}}


def settings() -> dict:
    """Inställningarna (ui/settings.py): raderna, värdena, hjälptexterna (platshållarna `{key}` … fyller klienten i)
    och uppläsningens ordning i menyn. Valet av talets språk finns bara i verkstaden."""
    from ui import audio, settings as st
    from ui.keys import CLIENT_SOUND_KEY
    return {
        "rubrik": st.TITLE, "i_menyn": CLIENT_SETTINGS_BRIEF,
        "namn": {k: v for k, v in st.NAMES.items() if k != st.SPEECH}, "tillbaka": st.BACK_LABEL, "tangenter_rad": st.KEYS_LINE,
        "pa": st.ON, "av": st.OFF, "slumpat": st.RANDOM,
        "hjalp": {st.SOUND: st.SOUND_HELP.format(key=CLIENT_SOUND_KEY),
                  st.LEVEL: CALM_HELP,
                  st.SEED: st.SEED_HELP, st.BACK: st.BACK_HELP},
        "senaste_fro": st.SEED_LAST, "fro_plats": st.SEED_PLACEHOLDER, "fro_fel": st.SEED_BAD,
        "uppl_ordning": list(CALM_CYCLE), "uppl_text": audio.LEVEL_TEXT | {CALM: CALM_TEXT},
    }


def mark_word() -> dict:
    """Felsökningens ord (sim/net.py `MARK_WORD`, planens V3): det går till servern som en order, och rummet svarar
    med `noted` i sändningen; klienten skriver svaret."""
    from sim import net
    return {"ord": net.MARK_WORD, "svar": net.MARK_REPLY}


def seat_words() -> dict:
    """Platsraden (sim/net.py `Seat.who`): orden som klienten skriver ut i stället för platsens namn."""
    from sim import net
    return dict(net.SEAT_WORDS)


def command_taken() -> dict:
    """Fjärrskrivarens fot och raderna när kaptenen tar befälet (ui/app.py _show_footer, _start), med vakthavandes
    utrop i högtalaren per scenario och rum (ui/telegram.py crew_announcement), på svenska. Platshållarna är
    Pythons (`{course}` …): klienten fyller i dem."""
    from sim.scenario import ROOMS, SCENARIOS
    from ui import app, telegram
    titles = {**{k: d.title for k, d in SCENARIOS.items()}, **{k: d.title for k, d in ROOMS.items()}}
    return {
        "fot_klar": app.FOOTER_READY, "fot_vanta": app.FOOTER_WAIT, "inledning": app.COMMAND_TAKEN,
        "hjalp": app.HELP_LINE, "vyer": app.VIEWS_LINE, "rum": app.ROOM_LINE,
        "loggbok": app.LOGBOOK_LINE, "utrop": app.ANNOUNCE_LINE, "slut": app.OVER_PLACEHOLDER,
        "utrop_text": {k: telegram.crew_announcement(k, t)[1] for k, t in sorted(titles.items())},
    }


def data() -> dict:
    from sim import fmt, overview, profile, rooms, systems
    from sim.en.order import KLIENTORD
    from sim.damage import DRY_T
    from sim.ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH, TEST_DEPTH, TURBINE_KN
    from sim.stations.officer import MAST_MAX_KN
    from sim.stations.sonar_room import LAYER_CLEAR_M
    from sim.reports import Quality
    from sim.russian import WORDS
    from sim import sonar_view
    from ui import app, audio, boat_render, overview_render, central_instruments, central_render, chart, instruments, placards, profile_render, sonar, sonar_render, systems_render, views
    from ui import bridge_render, periscope as periscope_pane, periscope_render as pr, silhouettes
    from sim import ice, periscope
    from sim.scenario import ROOMS, SCENARIOS
    from ui import logdrawer, menutext, strips, telegram, teletype
    from ui import cabin, cabin_render

    vyer = []
    for v in views.REGISTRY:
        vyer.append({
            "ord": sorted(v.words),
            "namn": v.name,
            "skarm": v.screen.__name__ if v.screen else None,
            "atgard": v.word_action,
            "tab": None if v.tab is None else ("starpom" if v.screen and v.screen.__name__ == "CabinScreen" else "alltid"),
        })
    stamps = {menutext.STAMP_TRAINING: "tjanst", menutext.STAMP_SECRET: "hemligt",
              menutext.STAMP_TOP_SECRET: "strangt", menutext.STAMP_SPECIAL: "sarskild"}
    titles = {**{k: d.title for k, d in SCENARIOS.items()}, **{k: d.title for k, d in ROOMS.items()}}
    return {
        "meny": menu(),
        "befal": command_taken(),
        "platser": seat_words(),
        "fel": mark_word(),
        "handbok": manual(),
        "installningar": settings(),
        "ljud": sound(),
        "vyer": vyer,
        "ljudord": sorted(app.SOUND_WORDS),
        "talord": sorted(app.SPEECH_WORDS),          # inga order: klienten svarar att besättningen talar svenska
        "engelska_ord": dict(sorted(KLIENTORD.items())),    # samma ord på engelska (sim/en/order.py)
        "fargord": COLOUR_WORDS,
        "kortord": CHART_COLOUR_WORDS,
        "mobil": MOBIL,
        "varldskarta": world_map(),
        **speech_levels(),
        "upprepa_s": audio.REPEAT_S,
        "komprimerad_takt": audio.COMPRESSED_SCALE,
        "snabb_takt": audio.FAST_SCALE,
        "kortkvittens": audio.SHORT_ACK,
        "max_ko": audio.MAX_QUEUE,
        "gammal_s": audio.STALE_S,
        # rösten där kaptenen är (audio.speech_effect): telefonen och tystnaden som volym; det dämpade hörs inte
        "tal_effekt": audio.EFFECT_GAIN,
        "fjarr_roller": list(audio.REMOTE_ROLES),
        "roll_takt": audio.ROLE_RATE,
        "standard_takt": audio.DEFAULT_RATE,
        "ryska": {w.latin: w.cyrillic for w in WORDS.values()},
        "kvalitet": [q.label for q in sorted(Quality)],
        # tillstånden (sim/systems.py) som klassnamn i klienten, och lägespanelernas ordning
        "tillstand": {"ok": systems.OK, "info": systems.INFO, "av": systems.OFF, "varning": systems.WARN,
                      "fara": systems.DANGER},
        "lagespaneler": list(overview.PANELS),
        "oversikt": {"paneler_ru": overview_render.PANEL_RU,
                     "kort_min_nm": overview_render.CHART_MIN_NM,
                     "sonar_fonster_s": overview_render.SONAR_WINDOW_S},
        # sjökortets teckenförklaring (ui/chart.py LEGEND): tecknet, stilen och ordet
        "teckenforklaring": [list(x) for x in chart.LEGEND],
        "format": [[x, fmt.nm(x), fmt.kn(x), fmt.fmt_course(x)] for x in FORMAT_VALUES],
        # sonarens vattenfall (ui/sonar.py, ui/sonar_render.py): tangenternas steg, hur spåren binds och ritas,
        # teckenförklaringen, och bäringsdriften i ord (sim/sonar_view.py drift_words) med provvärden
        "sonar": {
            "fonster_s": list(sonar.WINDOWS_S),
            "standard_fonster": sonar.DEFAULT_WINDOW,
            "vrid_grader": sonar.PAN_DEG,
            "binda_s": sonar_render.JOIN_GAP_S,
            "binda_grader": sonar_render.JOIN_MAX_DEG,
            "medel_se": sonar_render.MEDIUM_SE,
            "stark_se": sonar_render.STRONG_SE,
            "baringssteg": list(sonar_render.BEARING_STEPS),
            "tidssteg_s": list(sonar_render.TIME_STEPS_S),
            "rader_andel": sonar_render.LINES_SHARE,
            "neutrala": list(sonar_render.NEUTRAL_KINDS),
            "tysta_marken": sorted(sonar_render.QUIET_MARKS),
            "forklaring": [list(x) for x in sonar.LEGEND],
            "forklaring_delning": sonar.LEGEND_SPLIT,
            "drift_stilla": sonar_view.STEADY_DEG_PER_MIN,
            "drift": [[r, sonar_view.drift_words(r)] for r in DRIFT_VALUES],
        },
        # vyn Ubåten (ui/boat.py, ui/boat_render.py, ui/profile_render.py, ui/systems_render.py): skylten, profilens
        # skalor och steg, ljudens företräde, teckenförklaringen (null: ny rad), tavlans paneler och tillstånd
        "ubat": {
            "rubrik": boat_render.TITLE,
            "rubrik_ru": placards.VIEW_RU[boat_render.TITLE],
            "djupskalor": list(profile_render.DEPTH_ZOOM),
            "tidsskalor": list(profile_render.TIME_ZOOM),
            "botten_giltig_s": profile_render.BOTTOM_VALID_S,
            "band_rader": profile_render.BAND_ROWS,
            "provdjup": TEST_DEPTH,
            "tidssteg_min": list(profile_render.TICK_MINUTES),
            "djupsteg": list(profile_render.DEPTH_TICKS),
            "streckade": profile_render.DOTTED_LEVELS,
            "ljudprio": profile.EVENT_PRIO,
            "forklaring": [None if x is None else list(x) for x in profile_render.LEGEND],
            "tillstand_forklaring": [[systems_render.STATE_MARK[s], s, w] for s, w in boat_render.STATE_LEGEND],
            "paneler": list(systems.PANELS),
            "paneler_ru": placards.PANEL_RU,
            "fallordning": list(systems_render.FOLD_ORDER),
            "lugnt": systems_render.CALM_TEXT,
            "allvar": systems.SEVERITY,
            "marken": systems_render.STATE_MARK,
            "varst": {s: w for s, (w, _) in systems_render.WORST_TEXT.items()},
            "romerska": list(systems_render.ROMAN),
        },
        # centralen (ui/central.py, ui/central_render.py, ui/central_instruments.py, ui/instruments.py): skalornas
        # gränser, visarnas tröghet, telegrafens steg, julgranen, snabbtelefonen, skyltarna och radernas ordning
        "central": {
            "max_djup": instruments.MAX_DEPTH_M,
            "max_fart": instruments.MAX_SPEED_KN,
            "tau_s": central_instruments.NEEDLE_TAU_S,
            "djuprod_bar": central_instruments.PLANE_HOLD_DEG,
            "telegraf": [[n, v] for n, v in instruments.TELEGRAPH],
            "telegraf_vinklar": list(instruments.TELEGRAPH_ANGLES),
            "telegraf_back": instruments.TELEGRAPH_ASTERN_ANGLE,
            "lutning_max": instruments.PITCH_MAX_DEG,
            "libell_span": instruments.PITCH_SPAN_DEG,
            "lans_max": instruments.BILGE_MAX_T,
            "julgran": list(central_instruments.JULGRAN),
            "telefon": [list(x) for x in central_render.PHONE],
            "tala_s": central_render.SPEAK_S,
            "skylt": central_render.central_plate().strip(),
            "starpom": central_render.STARPOM_SIGN,
            "rader": [list(v) for v in central_instruments.READOUT_WALLS],
            # orderna med ett klick (klientens vyer/instrumentorder.ts och knappar.ts): gränserna ur egen båt
            "order": {"provdjup": TEST_DEPTH, "turbin_kn": TURBINE_KN,
                      "periskop_m": PERISCOPE_DEPTH, "periskopdjup_m": PERISCOPE_DEPTH - 1, "master_kn": MAST_MAX_KN,
                      "skikt_fritt_m": LAYER_CLEAR_M,
                      # knapparna i avdelningarna (rumsknappar.ts): radion och länspumparna
                      "antenn_m": ANTENNA_DEPTH, "torr_t": DRY_T},
        },
        # hytten (ui/cabin.py, ui/cabin_render.py): skylten, rubriken, raderna om telefonen och beslutet
        "hytt": {
            "skylt": f"{cabin_render.CABIN_RU} · kaptenens hytt",
            "rubrik": cabin.CABIN_TITLE, "order": cabin.CABIN_HINT,
            "ringer": cabin_render.CALL_RING, "lampan": cabin_render.CALL_LAMP, "beslut": cabin_render.DECISION_WAITS,
        },
        # skrivbordet i hytten (H3, vyer/skrivbord.ts): knapparna för tiden, direktiven till starpom, staben och papperen
        "skrivbord": SKRIVBORD,
        # avdelningarna på båtremsan (sim/rooms.py), förut till akterut och tornet sist
        "avdelningar": [{"rum": k, "nummer": n, "namn": namn, "ru": ru, "kort": kort, "ga": ga, "text": rooms.text(k) if k in rooms.TEXT else ""}
                        for k, (n, namn, ru, kort, ga) in rooms.NAMES.items()],
        # loggboken som lager (ui/logdrawer.py), remsorna (ui/strips.py), ordern på fjärrskrivaren och slutrapportens
        # донесение (ui/telegram.py, ui/teletype.py): stämpeln per scenario och rum (ui/menutext.py stamp_for)
        "loggbok": {
            "rubrik": "LOGGBOKEN",
            "rubrik_ru": placards.VIEW_RU["LOGGBOKEN"],
            "tomt": logdrawer.NO_TELEGRAMS,
            "andel": logdrawer.SHARE,
            "max_rader": logdrawer.MAX_LINES,
            "remsa_bredd": strips.MAX_W,
            "cps": teletype.CPS,
            "staber": [[k, ru, sv] for k, (ru, sv) in telegram.STAFFS],
            "standard_stab": list(telegram.DEFAULT_STAFF),
            "stamplar": {n: [st.ru, st.sv] for st, n in stamps.items()},
            "stampel": {k: stamps[menutext.stamp_for(k, titles.get(k, ""))] for k in sorted({*titles, *menutext.SEAS})},
        },
        # utsikten (ui/lookout.py, ui/periscope*.py, ui/bridge*.py, ui/silhouettes.py, sim/periscope.py): synfälten,
        # stegen, ögonhöjderna, horisonten, sjögången, isen, händelserna, fartygens höjder och profiler (silhuetterna)
        "utsikt": {
            "fov": pr.POWER_FOV,
            "forstoring_text": pr.POWER_TEXT,
            "lage_text": pr.MODE_TEXT,
            "gammal_s": pr.STALE_S,
            "vrid_steg": periscope_pane.TURN_STEP_DEG,
            "sektor_halv": periscope.SECTOR_HALF_DEG,
            "oga_m": {"periskop": periscope.EYE_PERISCOPE_M, "brygga": periscope.EYE_BRIDGE_M},
            "horisont_k": periscope.HORIZON_K,
            "vagor_m": list(periscope.WAVE_M),
            "sjo_period": list(pr.SEA_PERIOD_F),
            "sjo_langd": list(pr.SEA_LENGTH_F),
            "gass_fran": pr.WHITECAPS_FROM,
            "is_nm": ice.ICE_LOOK_NM,
            "handelser": list(periscope.EVENT_KINDS),
            "inte_fartyg": sorted(pr.NOT_SHIPS),
            "handelse_s": periscope.EVENT_S,
            "pelare": {"m": silhouettes.COLUMN_M, "stiger_s": silhouettes.COLUMN_RISE_S, "s": silhouettes.COLUMN_S},
            "brygga": {"fov": bridge_render.FOV_DEG, "vrid_steg": bridge_render.TURN_STEP_DEG,
                       "fokus": bridge_render.FOCUS_DEG, "fjarran_nm": bridge_render.FAR_NM,
                       "gung_fran": bridge_render.SWELL_FROM, "gung_period_s": bridge_render.SWELL_PERIOD_S,
                       "rubrik_ru": placards.VIEW_RU["BRYGGAN"]},
            "siluett": {"min_mast": silhouettes.MIN_MAST_DOTS, "min_mast_hog": silhouettes.MIN_MAST_DOTS_HIGH,
                        "bogvag_m_per_kn": silhouettes.BOW_WAVE_M_PER_KN, "rokiga": sorted(silhouettes.SMOKY)},
            "hojder": {k: list(v) for k, v in periscope.HEIGHTS.items()},
            "standard_hojder": list(periscope.DEFAULT_HEIGHTS),
            "profiler": {k: {"langd": p.length_m, "bredd": p.beam_m, "sprang": p.sheer,
                             "delar": [[d.kind, d.u0, d.u1, d.z0, d.z1, d.w] for d in p.parts]}
                         for k, p in silhouettes.PROFILES.items()},
        },
    }


def render() -> str:
    return json.dumps(data(), ensure_ascii=False, indent=1) + "\n"


def client_words() -> list[str]:
    d = data()
    return list(d["engelska_ord"]) + [w for v in d["vyer"] for w in v["ord"]] + d["varldskarta"]["ord"] + d["ljudord"] + d["talord"] + \
        [f"tal {lv}" for lv in d["talnivaer"]] + list(d["fargord"]) + list(d["kortord"])


def engelska() -> dict[Path, str]:
    """Den engelska ordboken till klienten (sim/en/), och provvärdena som håller klientens regler (src/sprak.ts) lika."""
    from sim import en
    prov = {t: [en.tr(t), not en.saknas(t)] for t in PROVTEXTER}
    return {ORD_EN: json.dumps(dict(sorted(en.ord().items())), ensure_ascii=False, indent=0) + "\n",
            ORD_EN_PROV: json.dumps(prov, ensure_ascii=False, indent=1) + "\n"}


def main() -> int:
    for ut, text in {OUT: render(), **engelska()}.items():
        if "--kolla" in sys.argv:
            if not ut.exists() or ut.read_text(encoding="utf-8") != text:
                print(f"{ut.relative_to(ROOT)} stämmer inte: kör `uv run python web/exportera.py`")
                return 1
            continue
        ut.write_text(text, encoding="utf-8")
        print(ut.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
