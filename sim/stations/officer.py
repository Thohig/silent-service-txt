"""Vakthavande officer: radar, radarvarnare (ESM) och kamera. Periskopet är en egen
station (periscope.py) som vakthavande också sköter.

Allt här kräver periskopdjup och exponerar ubåten: periskop och radar kan
upptäckas av jagarens radar och utkik, och radarsändning pejlas på långt håll.

Vakthavande håller också vakten när kaptenen är tyst: efter QUIET_S sekunder
utan inmatning och utan att någon annan föreslagit något samlar han
stationernas idle_proposals() och låter den station som har det viktigaste
förslaget säga det. Högst ett sådant förslag per QUIET_S, inget medan ett
annat förslag väntar, och ingen order som redan föreslagits inom REPEAT_S.

Ber kaptenen om förslag ("förslag", "förslag sonar", "annat förslag") svarar
vakthavande direkt ur samma kandidater, utan att vänta eller spärra upprepning.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..advice import ASKED, MASTS_M, Level
from .. import phrases, rooms
from ..crew import ROLE_LABEL, Role
from ..entities import Emission
from ..events import (AirRadarHeard, BearingObserved, Handover, ReportDelivered,
                      ContactDetected, PhotoTaken)
from ..knowledge import AIR_CLOSE
from ..fmt import count, duration, fmt_course, kn, nm
from ..geo import angle_diff, bearing_to, distance, norm360
from ..orders import AskSuggestion, CommandSpec, Order
from ..overview import Line
from ..ownship import PERISCOPE_DEPTH
from ..periscope import MAST_KINDS, MAST_RADAR_NM, SightedObject, above_water
from ..reports import Quality
from .. import russian as R
from ..russian import ru
from ..tma import BearingObs
from .alert import AlertMixin
from .barometer import BarometerMixin
from .base import Proposal, Station
from .escort_words import escort_ru, escort_sv
from .attack_hold import AttackHoldMixin
from .evasion import EvasionMixin
from .freighter import FreighterMixin
from .duel import DuelMixin
from .steps import StepMixin
from .tail import TailMixin
from .sonar_room import SonarRoom
from .sweep import SweepCalls

BIG_SHIP_WORDS = ("stort", "transport", "tank")   # sonarns klassning av stora fartyg (mål)


def is_big_ship(track) -> bool:
    """Ett stort fartyg som inte är civilt: en trolig transport eller tanker (ett mål)."""
    return not track.civil and any(w in track.classification for w in BIG_SHIP_WORDS)


RADAR_S = 10
RADAR_RANGE_NM = 12.0
DOWN_SAME_S = 720          # ned för radarn och ned för flyget, obesvarade: så långt mellan dem när båda redan är sagda
ESM_REPEAT_S = 1800        # radarvarnaren ropar ut samma radar igen först efter så här lång tid,
ESM_MOVED_DEG = 15.0       # eller när styrkan ändrats eller den flyttat sig så här mycket i bäring
AIR_ESM_NM = 40.0          # flygradar hörs så här långt
AIR_STRENGTHS = ("svag", "medel", "stark", "mycket stark")
READY_SHOWN_S = 300        # översikten: beredskapens hot gällde så nyss
QUIET_S = 600              # tystnad från kaptenen innan besättningen tar initiativ
IDLE_RETRY_S = 60          # om ingen station hade något att föreslå
REPEAT_S = 1200            # samma order föreslås inte igen inom denna tid
LOOK_INTERVAL_S = 900      # på periskopdjup utan kontakt: titta så här ofta
CONVOY_LOOK_S = 240        # konvojen känd: en kort titt mot den så här ofta (utkiken ger kursen)
FIRE_LOOK_NM = 3.5         # ett stort fartyg så nära enligt plottet: snart skjutläge
FOG_MEMORY_S = 1800       # sikten periskopet såg gäller så länge för konvojtittarna
FOG_MARGIN_NM = 0.3       # fartyget längre bort än sikten + detta: titten ser inget
FOG_UNKNOWN_NM = 3.0      # ingen lösning: så långt bort antas konvojen
VAIN_LOOKS = 3             # titter mot konvojen, i världen: högst så många i rad som inget visar
CONVOY_GONE_S = 3600       # … och så här länge efter den senaste bäringen är det ingen mening med att leta i den
FIRE_LOOK_S = 90           # ... då en titt före skottet om förra titten på det är så här gammal
CONVOY_STEP_S = 30
PHOTO_TASK_NM = 3.5         # så nära den meddelade ankarplatsen föreslår vakthavande en titt
PHOTO_SAFE_NM = 3.0         # ett örlogsfartyg så nära: inte uppe för bilderna (radions gräns för spaningens rapport, SCOUT_SAFE_NM)
WAITS_AGAIN_S = 1800        # varför titten eller bilderna väntar på djupet sägs högst så ofta
PHOTO_LOOK_S = 180          # och en ny titt så här ofta
PHOTO_AGAIN_S, PHOTO_MOVED_NM = 1200, 0.5      # i världen: samma titt igen så snart bara om vi kommit så mycket närmare
HUSH_SPEED_KN = 6          # tystnad i båten: jagade och högst så här fort (eller smygmotorn)
HUSH_LIFT_S = 60           # tystnaden hävs när det varit lugnt eller fort så här länge
ESCORT_CLOSE_NM = 3.0      # en jagare så nära: föreslå inte att gå upp
ESM_STRONG_S = 300         # mycket stark radar så nyligen: föreslå inte att gå upp
AIR_HOLD_S = 900           # flygradar nära så nyligen: ingen titt på konvojen (krig-kort frö 18: upp, flyget,
                           # ned, och 10 min senare upp igen, fyra gånger på 19 min)
HUNTED_UP_DEPTH = 50       # jagade: ingen föreslår att gå så här grunt (master, flytkabeln, fix)
SMOKE_MUST_VENT = 0.7      # så tät rök: ventilationen går före jakten (maskins larmgräns)


@dataclass(frozen=True)
class RadarSweep(Order):
    pass


@dataclass(frozen=True)
class Situation(Order):
    """`läget`: vakthavande sammanfattar djup, kurs, fart, kontakter och besticket."""


@dataclass(frozen=True)
class Photograph(Order):
    pass


PHOTO_S = 40               # periskopet uppe medan kameran arbetar
# bildens kvalitet efter avstånd (nm) till närmaste fartyg vid ankarplatsen: dag, natt
PHOTO_RANGES = {True: ((1.2, Quality.SAKER), (2.2, Quality.GOD), (3.5, Quality.OSAKER)),
                False: ((0.6, Quality.GOD), (1.2, Quality.OSAKER))}
PHOTO_TARGET_KIND = "moored"


# vad utkiken ser i periskopet: (klassning till plottet, ord i rapporten)
SIGHTED = {"destroyer": ("jagare, amerikansk", "jagare"),
           "merchant": ("handelsfartyg", "handelsfartyg"),
           "patrol": ("patrullbåt, amerikansk", "patrullbåt"),
           "guardship": ("bevakningsfartyg, sovjetiskt", "bevakningsfartyg"),
           "moored": ("fartyg till ankars", "fartyg till ankars"),
           "transport": ("trupptransport, amerikansk", "trupptransport"),
           "tanker": ("tankfartyg, amerikanskt", "tankfartyg"),
           "ssbn": ("Polarisubåt i ytläge, amerikansk", "ubåt i ytläge"),
           "fishing": ("fiskebåt", "fiskebåt"),
           "spytrawler": ("trålare med antenner, sovjetisk", "sovjetisk trålare med antenner"),
           "foxtrot": ("ubåt i ytläge, sovjetisk (Projekt 641)", "sovjetisk ubåt i ytläge"),
           # bara en snorkel: vems den är ser ingen
           "foxtrot_snorkel": ("ubåt på snorkeldjup", "snorkeln från en ubåt"),
           "sub627": ("ubåt i ytläge, sovjetisk (Projekt 627)", "sovjetisk atomubåt i ytläge"),
           "sub627_masts": ("ubåt på periskopdjup", "master från en ubåt på periskopdjup")}


MAST_MAX_KN = 7.0           # fortare än så i undervattensläge vibrerar periskopet och ger svall


def mast_refusal(station, what: str) -> str | None:
    """Varför masten inte kan komma upp nu (eget läge och egna instrument), annars None."""
    own = station.own
    st, sys = own.state, own.sys
    if st.depth > PERISCOPE_DEPTH:
        return f"vi måste upp på periskopdjup för {what}"
    if st.speed > MAST_MAX_KN and not own.surfaced:      # i ytläge ger masten inget svall
        return "farten är för hög, periskopet vibrerar och ger svall"
    if sys.health["periscope"] < 0.3:
        return "periskopet och masterna är skadade"
    if not station.masts_free:
        return "det är is ovanför, masterna kommer inte upp"
    return None


def _view_object(type_: str, d: dict) -> SightedObject | None:
    """Hamnskyddets nät (spawnarnas periscope_view) som föremål i bilden."""
    if type_ == "off.periscope.net":
        return SightedObject("net", "bojrad", d["bearing"], d["range"], Quality.OSAKER,
                             detail="grinden öppen" if d["gate_open"] else "grinden stängd")
    return None


def _minutes_old(s: int) -> str:
    m = round(s / 60)
    return "en minut" if m <= 1 else f"{m} minuter"


def _names(ds: list[str]) -> str:
    return ds[0] if len(ds) == 1 else ", ".join(ds[:-1]) + " och " + ds[-1]


def _briefing(d: dict) -> str:
    """Lägesrapporten när kaptenen tar befälet efter vakten före (kort variant)."""
    return " ".join([f"Kapten, vakthavande. Ni har befälet. Vi har gått i {d['minutes']} minuter, "
                     f"nu djup {d['depth']:.0f} meter, kurs {fmt_course(d['course'])}, "
                     f"fart {kn(d['speed'])} knop."] + situation(d))


def situation(d: dict) -> list[str]:
    """Konvoj, kontakter och besticket ur briefing_data(), mening för mening."""
    out: list[str] = []
    c = d.get("convoy")
    if c:
        line = (f"Plottet har konvojen: {_names(c['members'])}"
                + (f", med eskort {_names(c['escorts'])}" if c["escorts"] else "")
                + f". Mitten i bäring {fmt_course(c['bearing'])}, cirka {nm(c['range'])} sjömil")
        if c["quality"] is not None:
            line += (f", baskurs {fmt_course(c['course'])}, fart {kn(round(c['speed']))} knop, "
                     f"bedömningen {Quality(c['quality']).label}.")
        else:
            line += (f", nuvarande ben kurs cirka {fmt_course(round(c['course'] / 5) * 5)}, "
                     f"fart cirka {kn(round(c['speed']))} knop. Baskursen har vi inte ännu.")
        out.append(line)
    for t in d["contacts"]:
        where = f"bäring {fmt_course(t['bearing'])}"
        if t.get("range") is not None:
            where += f", cirka {nm(t['range'])} sjömil ({Quality(t['quality']).label})"
        out.append(f"{t['designation']}, {t['label']}, {where}.")
    if d["civil"]:
        out.append(f"Dessutom {count(d['civil'], 'civilt fartyg', 'civila fartyg')} i plottet.")
    if not c and not d["contacts"]:
        out.append("Inga kontakter just nu.")
    if d.get("sigma") is not None:
        out.append(f"Bestickets osäkerhet {nm(d['sigma'])} sjömil.")
    return out



# varför titten eller bilderna väntar (`off.mast.waits`): målet, och tecknet (`advice.MastRisk.why`)
MAST_WHAT = {"photo": "Vi är vid ankarplatsen", "freight": "Fraktfartyget är nära"}
MAST_WAITS = {"ping": "någon pingar", "hunted": "de jagade oss nyss", "radar": "en radar var mycket stark nyss", "air": "flyget var nära nyss",
              "ship": "vi har ett örlogsfartyg i närheten"}

PHRASES = {
    "off.hush": lambda d: "Tystnad i båten. Inga verktyg, inga luckor, bara det nödvändiga. "
    "Rapporterna lågt.",
    "off.hush.end": lambda d: "Tystnaden hävd. Normal gång i båten.",
    "off.briefing": _briefing,
    "off.situation": lambda d: " ".join([
        f"Kapten, vakthavande. Djup {d['depth']:.0f} meter, kurs {fmt_course(d['course'])}, "
        f"fart {kn(d['speed'])} knop."] + situation(d)),
    "off.refused": lambda d: f"Kapten, {d['reason']}.",
    "off.salvo_away": lambda d: "Kapten, vakthavande. Salvan är skjuten, torpederna är på väg "
    "och framme inom en minut.",
    "off.no_salvo": lambda d: "Kapten, vakthavande. Salvan blev inte skjuten: "
    + ("ett neutralt fartyg låg i banan när vi hade lösning" if d.get("neutral")
       else "vi fick ingen skjutlösning") + ". Inga torpeder i vattnet.",
    "off.periscope.net": lambda d: f"Periskop: rad av små bojar tvärs farleden, närmast i bäring "
    f"{fmt_course(d['bearing'])}, cirka {nm(d['range'])} sjömil. Ett nät! Grinden i bäring "
    f"{fmt_course(d['gate_bearing'])} är " + ("öppen." if d["gate_open"] else "stängd."),
    "off.photo.start": lambda d: "Periskop upp, kameran klar. Fotograferar.",
    "off.photo.aborted": lambda d: "Kapten, vi kom under periskopdjup. Inga bilder.",
    "off.photo.nothing": lambda d: "Kapten, bilderna visar inget. "
    + ("Dimman skymmer ankarplatsen." if d.get("fog") else
       "Ankarplatsen är för långt bort." if d.get("far") else "Inga fartyg i sikte.")
    + ("" if d["day"] else " Det är för mörkt."),
    "off.photo.done": lambda d: f"Bilder tagna, kapten. {count(d['count'], 'fartyg', 'fartyg').capitalize()} till ankars på cirka "
    f"{nm(d['range'])} sjömil. Bildkvaliteten är {d['quality']}"
    + ("." if d["day"] else ", i mörker.") + " Periskop ner.",
    "off.suggest.photo_up": lambda d: f"Kapten, vakthavande. Enligt besticket är vi cirka "
    f"{nm(d['range'])} sjömil från ankarplatsen. Föreslår periskopdjup för en titt och bilder"
    + ("." if d["day"] else ", men i mörkret måste vi nära."),
    "off.mast.waits": lambda d: f"Kapten, vakthavande. {MAST_WHAT[d['what']]}, men {MAST_WAITS.get(d['why'], 'det är inte tyst än')}. Vi väntar på djupet.",
    "off.suggest.photo_look": lambda d: f"Kapten, vakthavande. Ankarplatsen bör ligga cirka "
    f"{nm(d['range'])} sjömil bort. Föreslår ett periskopsvep.",
    "off.suggest.photo": lambda d: f"Kapten, vakthavande. Ankarplatsen är cirka {nm(d['range'])} "
    f"sjömil bort, nära nog för {d['quality']} bild. Föreslår fotografering.",
    "off.radar.start": lambda d: "Radar sänder. Ett svep.",
    "off.radar.contact": lambda d: f"Radar: {d['designation']} i bäring {fmt_course(d['bearing'])}, "
    f"avstånd {nm(d['range'])} sjömil.",
    "off.radar.none": lambda d: "Radar: inga ekon inom tolv sjömil.",
    "off.esm.same": lambda d: "Radarvarnare: " + ("samma radar som förut." if d["n"] == 1 else
                                                  f"samma {d['n']} radarstationer som förut."),
    "off.esm": lambda d: f"Radarvarnare: radar i bäring {fmt_course(d['bearing'])}, "
    f"signal {d['strength']}." + ((" De kan se våra master!" if d.get("masts", True) else
                                   " Sticker vi upp masterna ser de dem.")
                                  if d['strength'] == "mycket stark" else ""),
    "off.esm.air": lambda d: f"Radarvarnare: flygradar i bäring {fmt_course(d['bearing'])}, "
    f"signal {d['strength']}. Bäringen drar snabbt, det är ett flygplan."
    + (" Det är nära, kapten!" if d['strength'] == "mycket stark" else ""),
    "off.suggest.down": lambda d: f"Kapten, vakthavande. {d['reason']} Föreslår djup "
    f"{d['depth']:.0f}.",
    "off.suggest.none": lambda d: (
        f"Kapten, vakthavande. {d['station']} har inget att föreslå just nu." if d.get("station")
        else "Kapten, vakthavande. Inget annat att föreslå just nu." if d.get("other")
        else "Kapten, vakthavande. Inga förslag just nu" + (", läget är lugnt." if d.get("calm", True) else ".")),
    "off.suggest.look": lambda d: "Kapten, vakthavande. Vi är på periskopdjup och har inte "
    "tittat på en stund. Föreslår ett periskopsvep.",
    "off.suggest.convoy_up": lambda d: "Kapten, vakthavande. Sonar hör stora fartyg, men bara "
    "utkiken ser vart de styr" + (", och staben väntar på kurs och fart på styrkan" if d.get("scout") else "")
    + ". Föreslår periskopdjup för en titt." + escort_sv(d),
    "off.suggest.convoy_look": lambda d: f"Kapten, vakthavande. Föreslår en kort titt mot "
    f"{d['designation']}, så att plottet får kursen ur vinkeln på bogen.",
    "off.suggest.fire_look": lambda d: f"Kapten, vakthavande. {d['designation']} är "
    f"{nm(d['range'])} sjömil bort, snart skjutläge. "
    + (f"Senaste titten på det är {_minutes_old(d['age'])} gammal. " if d["age"] is not None
       else "Vi har inte sett det i periskopet. ")
    + "Föreslår en titt före skottet, så att lösningen är färsk."
    + (f" Obs, jagare {d['escort']} på {nm(d['escort_range'])} sjömil: masten kan synas."
       if d.get("escort") else ""),
}
phrases.register(PHRASES)


def _briefing_ru(d: dict) -> str:
    out = f"{R.CAPTAIN}, вахтенный офицер. Вахту сдал, командование ваше."
    c = d.get("convoy")
    if c:
        out += (f" Конвой: {R.count(len(c['members']), ('судно', 'судна', 'судов'))}"
                f" и {R.count(len(c['escorts']), ('эсминец', 'эсминца', 'эсминцев'))}, "
                f"пеленг {R.course(c['bearing'])}, дистанция {R.dec(c['range'], R.MILE)}.")
    elif d["contacts"]:
        out += f" На планшете {R.count(len(d['contacts']), ('цель', 'цели', 'целей'))}."
    else:
        out += " Контактов нет."
    return out


STRENGTH_RU = {"svag": "слабый", "medel": "средний", "stark": "сильный",
               "mycket stark": "очень сильный"}
LABEL_RU = {q.label: R.QUALITY_RU[int(q)] for q in Quality}
_OFF = f"{R.CAPTAIN}, вахтенный офицер."


def _down_reason_ru(d: dict) -> str:
    why = d.get("why")
    if why == "air":
        return "Авиационный радар близко, могут увидеть наши выдвижные. "
    if why == "esm":
        return "Сигнал радара очень сильный. "
    if why == "aircraft":
        return "Вижу самолёт. "
    if why == "close":
        return f"{R.contact(d.get('designation', '')).capitalize()} близко. "
    return ""


def _none_ru(d: dict) -> str:
    if d.get("station"):
        return f"{_OFF} Других предложений нет."
    if d.get("other"):
        return f"{_OFF} Больше предложений нет."
    return f"{_OFF} Предложений нет" + (", обстановка спокойная." if d.get("calm", True) else ".")


RU_PHRASES = {
    "off.hush": lambda d: "Тишина в отсеках! Доклады вполголоса.",
    "off.hush.end": lambda d: "Режим тишины отменён.",
    "off.refused": lambda d: f"{_OFF} Выполнить не могу.",
    "off.salvo_away": lambda d: f"{_OFF} Залп произведён, торпеды идут к цели.",
    "off.no_salvo": lambda d: f"{_OFF} Залп не произведён"
    + (", в секторе стрельбы нейтральное судно" if d.get("neutral") else ", решения для стрельбы нет")
    + ". Торпед в воде нет.",
    "off.esm.same": lambda d: "Станция предупреждения: те же радары, что и раньше.",
    "off.esm": lambda d: f"Станция предупреждения: радар, пеленг {R.course(d['bearing'])}, "
    f"сигнал {STRENGTH_RU[d['strength']]}."
    + ((" Они могут видеть наши выдвижные!" if d.get("masts", True) else " Поднимем выдвижные — увидят.")
       if d["strength"] == "mycket stark" else ""),
    "off.esm.air": lambda d: f"Станция предупреждения: авиационный радар, пеленг "
    f"{R.course(d['bearing'])}, сигнал {STRENGTH_RU[d['strength']]}. Пеленг быстро меняется, "
    "это самолёт." + (f" Он близко, {R.CAPTAIN.lower()}!" if d["strength"] == "mycket stark" else ""),
    "off.suggest.down": lambda d: f"{_OFF} {_down_reason_ru(d)}Предлагаю погрузиться на "
    f"{R.count(d['depth'], R.METER)}.",
    "off.radar.start": lambda d: "Есть, радар излучает. Один оборот.",
    "off.radar.contact": lambda d: f"Радар: {R.contact(d['designation'])}, пеленг "
    f"{R.course(d['bearing'])}, дистанция {R.dec(d['range'], R.MILE)}.",
    "off.radar.none": lambda d: "Радар: целей в пределах двенадцати миль нет.",
    "off.periscope.net": lambda d: f"Перископ: ряд малых буёв поперёк фарватера, ближайший пеленг "
    f"{R.course(d['bearing'])}, около {R.dec(d['range'], R.MILE, "gen")}. Это сеть! Ворота, пеленг "
    f"{R.course(d['gate_bearing'])}, " + ("открыты." if d["gate_open"] else "закрыты."),
    "off.photo.start": lambda d: "Есть, перископ поднят, фотоаппарат готов. Снимаем.",
    "off.photo.aborted": lambda d: f"{_OFF} Ушли с перископной глубины. Снимков нет.",
    "off.photo.nothing": lambda d: f"{_OFF} На снимках ничего нет. "
    + ("Якорную стоянку закрывает туман." if d.get("fog") else
       "Якорная стоянка слишком далеко." if d.get("far") else "Судов не видно.")
    + ("" if d["day"] else " Слишком темно."),
    "off.photo.done": lambda d: f"Снимки сделаны, {R.CAPTAIN.lower()}. "
    f"{R.count(d['count'], ('судно', 'судна', 'судов'))} на якоре, около "
    f"{R.dec(d['range'], R.MILE, "gen")}. Качество снимков {LABEL_RU[d['quality']]}"
    + ("." if d["day"] else ", в темноте.") + " Перископ опустить.",
    "off.suggest.photo_up": lambda d: f"{_OFF} До якорной стоянки около {R.dec(d['range'], R.MILE, "gen")}. "
    "Предлагаю всплыть под перископ, осмотреться и фотографировать.",
    "off.mast.waits": lambda d: f"{_OFF} Цель близко, но наверх ещё рано. Ждём на глубине.",
    "off.suggest.photo_look": lambda d: f"{_OFF} Якорная стоянка примерно в "
    f"{R.dec(d['range'], R.MILE, "prep")}. Предлагаю осмотреться в перископ.",
    "off.suggest.photo": lambda d: f"{_OFF} До якорной стоянки около {R.dec(d['range'], R.MILE, "gen")}, "
    f"можно снять, качество будет {LABEL_RU[d['quality']]}. Предлагаю фотографировать.",
    "off.suggest.look": lambda d: f"{_OFF} Мы на перископной глубине и давно не смотрели. "
    "Предлагаю осмотреться в перископ.",
    "off.suggest.none": _none_ru,
    "off.briefing": _briefing_ru,
    "off.situation": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Докладываю обстановку.",
    "off.suggest.convoy_up": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Слышим большие суда. "
    + ("Штаб ждёт курс и скорость отряда. " if d.get("scout") else "") +
    "Предлагаю всплыть на перископную глубину и посмотреть." + escort_ru(d),
    "off.suggest.convoy_look": lambda d: f"{R.CAPTAIN}, вахтенный офицер. Предлагаю короткий "
    f"взгляд в перископ на {R.contact(d['designation'], True)}.",
    "off.suggest.fire_look": lambda d: f"{R.CAPTAIN}, вахтенный офицер. "
    f"{R.contact(d['designation']).capitalize()}, дистанция {R.dec(d['range'], R.MILE)}. "
    f"Предлагаю взгляд в перископ перед залпом."
    + (f" Внимание, эсминец {R.contact(d['escort'])} рядом." if d.get("escort") else ""),
}
phrases.register_ru(RU_PHRASES)


# ordern i översikten (Knowledge.order_tasks)
TASK_TEXT = {"patrull": "patrullera", "rapport": "rapportera", "anfall": "anfalla", "foto": "fotografera",
             "ut": "ta oss ut", "station": "nå målet", "övning": "övning", "inspelning": "spela in ljudet",
             "överfart": "gå till ett annat område", "följ": "följa målet", "bevakning": "bevaka posten",
             "frakt": "fotografera fraktfartyget", "första": "ta reda på vad fartyget är", "linjen": "bevaka linjen", "jagad": "undkomma jagarna",
             "fyrar": "ta fix på fyrarna", "avledning": "dra fienden till oss", "råken": "gå upp genom isen", "svansen": "skaka av skuggaren",
             "duell": "söka upp ubåten", "övningsduell": "övningsduell"}


class OfficerStation(StepMixin, AlertMixin, AttackHoldMixin, EvasionMixin, FreighterMixin, TailMixin, DuelMixin, BarometerMixin, Station):
    REACHES_WORLD = True        # radarn, radarvarnaren och kameran (sensorer)
    role = Role.OFFICER
    MAST_ORDERS = (RadarSweep, Photograph)
    # när flygradarn nära och den mycket starka fartygsradarn hördes första gången i omgången (rådens ordning);
    # klassvärden för äldre sparfiler
    _air_since: int = -10**9
    _radar_since: int = -10**9
    _photo_look: tuple[float, float] = (-10**9, 0.0)      # när vakthavande bad om titten mot ankarplatsen, och avståndet dit då
    _vain: tuple[int, int, int] = (-10**9, -10**9, 0)     # konvojens senaste bäring, senaste titten, och titterna som inget visat
    _waits_said: int = -10**9       # vakthavande sade varför vägen upp väntar (klassens värde: äldre sparfiler)
    HELP_GROUP = "spaning"
    COMMANDS = [
        CommandSpec(r"radar|radarsvep", lambda m: RadarSweep(), "radar"),
        CommandSpec(r"läget|laget|hur är läget\??|hur ar laget\??|situationen", lambda m: Situation(),
                    "läget (vakthavande sammanfattar)"),
        CommandSpec(r"foto|fotografera|ta bilder|ta foto|kamera", lambda m: Photograph(), "foto"),
    ]

    def __init__(self, game):
        super().__init__(game)
        self.rng = game.rng_for("officer")
        self.radar_done_t: int | None = None
        self.photo_done_t: int | None = None
        self._esm_last: dict[str, tuple[str, int]] = {}      # radar: styrka, när hörd (flyg: när sagd)
        self._air_close_t = -10**9                             # senast flygradar nära
        self._esm_said: dict[str, tuple[str, int, float]] = {}   # fartygsradar: styrka, när sagd, bäring
        self._next_esm = 0
        self._esm_fresh = True      # första svepet efter att vi kommit upp: sammanfatta de kända
        self._idle_t = -10**9       # senaste initiativ (eller försök) vid tystnad
        self._hunt_seen = -10**9    # senast stridslarmets hot gällde (`alert.py`)
        self.hushed = False         # tystnad i båten: jagade och vi smyger
        self._hush_off_t: int | None = None
        game.queue.filters.append(self._hush_filter)        # inte i `attach`: den körs om vid varje inläsning

    def attach(self, bus) -> None:
        super().attach(bus)
        bus.subscribe(Handover, self._on_handover)
        bus.subscribe(ReportDelivered, self._note_hold)

    def vetoes(self, order: str) -> bool:
        """Har fienden oss föreslår ingen att gå upp: periskop- och antenndjup, ytläge, fix,
        öppningen i isen och ventilation väntar tills jakten är över (nödblåsning och tät rök undantagna)."""
        if super().vetoes(order) or self._below_the_shot(order):
            return True
        if self._radar_sees_masts() and self._goes_to_periscope(order) and not self._nav().fix_first():
            return True     # mycket stark radar nyss: masterna syns (fixen tas mot botten i stället)
        if not self.game.knowledge.hunted(self.now) or self.own.sys.smoke >= SMOKE_MUST_VENT:
            return False
        if self._slow_holds(order):
            return True     # kaptenen saktade medan rådet låg i kön, eller medan det stod
        from ..orders import split_orders
        from .engineering import Ventilate
        from .navigation.common import GoToOpening, SetDepth, TakeFix
        ordered = self.own.state.ordered_depth
        for part in split_orders(order):
            o = self.game.registry.parse(part)
            if isinstance(o, (TakeFix, GoToOpening, Ventilate)):
                return True
            if isinstance(o, SetDepth) and o.depth <= HUNTED_UP_DEPTH and o.depth < ordered:
                return True
        return False

    def _nav(self):
        from .navigation import NavigationStation
        return self.game.station(NavigationStation)

    def _radar_sees_masts(self) -> bool:
        """En radar har varit mycket stark de senaste ESM_STRONG_S: masterna kan ses."""
        return any(strength == "mycket stark" and self.now - t <= ESM_STRONG_S
                   for strength, t in self._esm_last.values())

    def _goes_to_periscope(self, order: str) -> bool:
        """Tar ordern oss upp till periskopdjup (eller är det en fix i periskopet)?"""
        from ..orders import split_orders
        from .navigation.common import SetDepth, TakeFix
        ordered = self.own.state.ordered_depth
        for part in split_orders(order):
            o = self.game.registry.parse(part)
            if isinstance(o, TakeFix):
                return True
            if isinstance(o, SetDepth) and 1 <= o.depth <= PERISCOPE_DEPTH + 1 and o.depth < ordered:
                return True
        return False

    # --- tystnad i båten -----------------------------------------------------------
    def _quiet_wanted(self) -> bool:
        """Jagade och vi smyger (smygmotorn eller låg fart, under ytan): då viskar man."""
        own = self.own
        return self.game.knowledge.hunted(self.now) and not own.surfaced and \
            own.state.depth > 20 and (own.sys.propulsion == "electric" or own.state.speed <= HUSH_SPEED_KN)

    def status_fields(self) -> dict:
        return {"hushed": self.hushed}

    def room_items(self, at: str) -> list:
        return [rooms.sense("hush")] if self.hushed else []

    def _hush_watch(self) -> None:
        if self._quiet_wanted():
            self._hush_off_t = None
            if not self.hushed:
                self.say("off.hush", kind="info")     # sägs innan filtret slår till: lågt men tydligt
                self.hushed = True
        elif self.hushed:
            # hävs när läget hållit i sig en stund, så att en kort fartökning inte väcker båten
            if self._hush_off_t is None:
                self._hush_off_t = self.now
            elif self.now - self._hush_off_t >= HUSH_LIFT_S:
                self.hushed = False
                self._hush_off_t = None
                self.say("off.hush.end", kind="info")

    def _hush_filter(self, r):
        """Rapportfilter: i tystnaden talar besättningen lågt (larm ropas ändå)."""
        if self.hushed and not r.alarm and r.kind != "system" and r.role:
            r.data["hushed"] = True
        return r

    # --- överlämnandet efter vakten före kaptenen ---------------------------------
    def _on_handover(self, e: Handover) -> None:
        self._alert_handover()
        self.say("off.briefing", self.briefing_data(e.warm_s // 60))

    def situation_report(self) -> None:
        self.say("off.situation", self.briefing_data(0))

    def briefing_data(self, minutes: int) -> dict:
        """Läget ur kunskapen och egna instrument: konvoj, kontakter, besticket."""
        k, now, st = self.game.knowledge, self.game.now, self.own.state
        ox, oy = self.game.own_position_estimate()
        d: dict = {"minutes": minutes, "depth": st.depth, "course": st.course,
                   "speed": round(st.speed), "contacts": [], "civil": 0, "convoy": None}
        c = k.convoy
        if c is not None:
            x, y, vx, vy = c.advance(now)
            base = c.base if c.base is not None and c.base.quality >= Quality.OSAKER else None
            d["convoy"] = {
                "members": list(c.members), "escorts": list(c.escorts),
                "bearing": bearing_to(ox, oy, x, y), "range": distance(ox, oy, x, y),
                "course": base.course if base else c.leg_course,
                "speed": base.speed if base else c.leg_speed,
                "quality": int(base.quality) if base else None}
        for tr in sorted(k.tracks.values(), key=lambda t: t.first_t):
            if not tr.held or (c is not None and c.contains(tr.designation)):
                continue
            if tr.civil:
                d["civil"] += 1
                continue
            b = tr.last_bearing
            if b is None:
                continue
            sol = tr.solution
            good = sol is not None and sol.quality >= Quality.OSAKER
            d["contacts"].append({"designation": tr.designation, "label": tr.classification,
                                  "bearing": b, "range": sol.range_nm if good else None,
                                  "quality": int(sol.quality) if good else None})
        try:
            from .navigation import NavigationStation
            d["sigma"] = self.game.station(NavigationStation).uncertainty()
        except KeyError:
            pass
        return d

    def _periscope(self):
        from .periscope import PeriscopeWatch
        return self.game.station(PeriscopeWatch)

    def _sonar(self) -> SonarRoom:
        return self.game.station(SonarRoom)

    def _check_mast(self, what: str) -> str | None:
        return mast_refusal(self, what)

    def on_order(self, order: Order) -> None:
        sys = self.own.sys
        match order:
            case AskSuggestion(role=role, other=other):
                self._answer_request(Role(role) if role else None, other)
            case Situation():
                self.situation_report()
            case Photograph():
                if reason := self._check_mast("periskopet"):
                    self.say("off.refused", {"reason": reason})
                    return
                sys.periscope_until = max(sys.periscope_until, self.now + PHOTO_S)
                self.photo_done_t = self.now + PHOTO_S
                self.say("off.photo.start", kind="ack")
            case RadarSweep():
                if reason := self._check_mast("radarn"):
                    self.say("off.refused", {"reason": reason})
                    return
                o = self.own.state
                sys.radar_until = self.now + RADAR_S
                self.world.emit_em(Emission("radar", o.x, o.y, self.own.id, self.now))
                self.radar_done_t = self.now + RADAR_S
                self.say("off.radar.start", kind="ack")

    # --- initiativ när kaptenen är tyst ------------------------------------------
    def _idle_watch(self) -> None:
        g = self.game
        since = max(g.last_command_t, g.last_suggestion_t, self._idle_t)
        if self.now - since < QUIET_S:
            return
        if g.active_suggestion() is not None or g.queue.has_kind("suggest"):
            return
        for st, p in self._candidates():
            if self.now - g.suggested_at.get(p.order, -10**9) < REPEAT_S:
                continue
            if st.propose(p):
                self._idle_t = self.now
                g.log(f"INITIATIV efter tystnad: {p.key} -> {p.order!r}")
                return
        self._idle_t = self.now - QUIET_S + IDLE_RETRY_S

    def _candidates(self, role: Role | None = None) -> list[tuple[Station, Proposal]]:
        """Alla stationers förslag, viktigast först (nivån, sedan prioriteten i den, sedan stationsordning)."""
        out = [((p.level, p.priority, i), st, p) for i, st in enumerate(self.game.stations)
               if role is None or st.role == role for p in st.idle_proposals()]
        return [(st, p) for _, st, p in sorted(out, key=lambda c: c[0])]

    def _answer_request(self, role: Role | None, other: bool) -> None:
        g = self.game
        active = g.active_suggestion()
        skip = active[0] if (other and active) else None
        for st, p in self._candidates(role):
            if p.order == skip:
                continue
            # kaptenen frågade: ingen väntan och ingen spärr mot upprepning
            if st.suggest(p.key, p.type, p.data, order=p.order, cooldown=0, quality=p.quality,
                          level=p.level, follows=ASKED):
                g.log(f"FÖRSLAG på begäran: {p.key} -> {p.order!r}")
                return
        k = g.knowledge
        self.say("off.suggest.none",
                 {"station": ROLE_LABEL[role] if role else None, "other": other,
                  "calm": not k.hunted(self.now) and not k.threat_held() and not k.torpedo_alarm(self.now)})

    def _convoy_watch(self) -> None:
        """Konvojen känd: utkiken ger plottet kursen, så föreslå periskopdjup och korta tittar.
        Nära skjutläget en titt före skottet, också med en jagare nära (risken sägs)."""
        k = self.game.knowledge
        c = k.convoy
        big = [t for t in k.tracks.values() if t.held and is_big_ship(t)]
        if (c is None and not big) or k.hunted(self.now):
            return
        if self.in_world and self._looked_in_vain([*(c.members if c is not None else ()), *(t.designation for t in big)]):
            return
        escort = self._escort_close()
        held_back = escort is not None or self.now - self._air_close_t <= AIR_HOLD_S or \
            any(strength == "mycket stark" and self.now - t <= ESM_STRONG_S
                for strength, t in self._esm_last.values())
        st = self.own.state
        if self._fog_hides(big):
            return
        if st.depth > PERISCOPE_DEPTH + 1:
            # spaningen: eskorten pingar hela tiden, och väntan på tystnad (`advice.masts_hold`) höll oss nere tills styrkan gått
            # förbi. Titten är uppdraget: vi går upp när plottet inte har ett örlogsfartyg nära, och säger risken
            if self.game.recalled():
                return              # på väg hem: inget att söka upp
            if "foto" in k.order_tasks and self.warship_close(PHOTO_SAFE_NM) is not None:
                return              # samma gräns som för bilderna: transporterna är inte värda mer än uppgiften
            radio = self._radio()
            scout = radio.scouting()
            if not held_back and not (scout and (radio.warship_near() or any(r.why == "ship" for r in self.game.mast_risks()))):
                self.suggest("convoy_up", "off.suggest.convoy_up", {"scout": True, **radio.escort_word()} if scout else None, order="periskopdjup",
                             cooldown=600, level=Level.MISSION, needed=scout,
                             about="styrkan" if scout and not self.game.driven_lately() else "")
            return
        if self._periscope().busy or st.speed > 7:
            return
        if self._fire_look(big, escort):
            return
        if not held_back and self.now - self._periscope().last_look_t >= CONVOY_LOOK_S:
            d = c.members[0] if c is not None and c.members else big[0].designation
            self.suggest("convoy_look", "off.suggest.convoy_look", {"designation": d},
                         order=f"periskop {d}", cooldown=CONVOY_LOOK_S, level=Level.MISSION)

    def _looked_in_vain(self, designations: list[str]) -> bool:
        """Har `VAIN_LOOKS` titter i rad inte visat något av fartygen, och ingen hört dem däremellan, eller är det över `CONVOY_GONE_S` sedan
        någon märkte dem? Då är de inte där vi tror, och samma titt en gång till hjälper inte (det som bara setts i periskopet släpps aldrig av
        sonar, `held`). En ny bäring börjar om räkningen."""
        seen, look = self.game.knowledge.last_seen_t(designations), self._periscope().last_look_t
        if seen is None:
            return False
        t, last, n = self._vain
        if seen != t:
            t, n = seen, 0
        if look != last and look > seen:
            n += 1
        self._vain = (t, look, n)
        return n >= VAIN_LOOKS or self.now - seen > CONVOY_GONE_S

    def _fire_look(self, big, escort: tuple[str, float] | None) -> bool:
        """Det närmaste stora fartyget inom FIRE_LOOK_NM enligt plottet (lösning ≥ osäker):
        föreslå en titt på det om förra titten är äldre än FIRE_LOOK_S. Sant om ett fartyg är
        så nära (då föreslås inga vanliga konvojtittar)."""
        near = [(r, tr) for tr in big
                if (r := self._predicted_range(tr, Quality.OSAKER)) is not None and r <= FIRE_LOOK_NM]
        if not near:
            return False
        r, tr = min(near, key=lambda n: n[0])
        look_t = tr.last_look_t()
        age = self.now - look_t if look_t is not None else None
        if age is None or age >= FIRE_LOOK_S:
            d = tr.designation
            data = {"designation": d, "range": r, "age": age}
            if escort is not None:
                data["escort"], data["escort_range"] = escort
            self.suggest(f"fire_look{d}", "off.suggest.fire_look", data,
                         order=f"periskop {d}", cooldown=FIRE_LOOK_S, level=Level.MISSION)
        return True

    def _fog_hides(self, big) -> bool:
        """Såg periskopet nyss (FOG_MEMORY_S) att sikten är kortare än avståndet till närmaste stora
        fartyg? Då ger en titt inget, och masten syns ändå på radar (konvoj-kort frö 11: dimma, sikt
        0,7 sjömil, konvojen 4 sjömil bort; två titt- och periskopdjupsförslag i följd)."""
        seen = self._periscope().seen_visibility
        if seen is None or self.now - seen[0] > FOG_MEMORY_S:
            return False
        ranges = [r for tr in big if (r := self._predicted_range(tr, Quality.OSAKER)) is not None]
        nearest = min(ranges) if ranges else FOG_UNKNOWN_NM
        return nearest > seen[1] + FOG_MARGIN_NM

    def _predicted_range(self, tr, min_quality: Quality | None = None) -> float | None:
        """Avståndet till kontakten nu enligt plottets lösning, framräknad (kunskap)."""
        sol = tr.solution
        if sol is None or not tr.held or (min_quality is not None and sol.quality < min_quality):
            return None
        ex, ey = self.game.own_position_estimate()
        dt = (self.now - sol.t) / 3600.0
        x, y = sol.x + sol.state[2] * dt, sol.y + sol.state[3] * dt
        return math.hypot(x - ex, y - ey)

    def _escort_close(self) -> tuple[str, float] | None:
        """Närmaste klassade jagare inom ESCORT_CLOSE_NM enligt plottet: (beteckning, avstånd)."""
        close = [(r, tr.designation) for tr in self.game.knowledge.tracks.values()
                 if "jagare" in tr.classification
                 and (r := self._predicted_range(tr)) is not None and r < ESCORT_CLOSE_NM]
        if not close:
            return None
        r, d = min(close)
        return d, r

    def idle_proposals(self) -> list[Proposal]:
        st = self.own.state
        if shake := self._idle_shake():
            return shake
        held = self.game.knowledge.threat_held()
        if st.depth <= PERISCOPE_DEPTH and not held and st.speed <= 7 and \
                not self.own.bridge_open and \
                not self.game.knowledge.ice.under_ice(self.now) and \
                self.now - self._periscope().last_look_t >= LOOK_INTERVAL_S and \
                self._periscope().mode is None:
            return [Proposal(5, "idle_look", "off.suggest.look", "periskop", cooldown=900, level=Level.LEARN)]
        return []

    def _observe(self, v, bearing_sigma: float, range_sigma: float, source: str,
                 label: str, velocity=None, quality: Quality = Quality.OSAKER) -> dict:
        """En observation till plottet. velocity(): periskopets bedömning
        (kurs, σ, fart, σ), dras efter bäring och avstånd. quality: klassningens, för en ny kontakt."""
        world, rng = self.world, self.rng
        sonar = self._sonar().sensor
        desig = sonar.designate(v.id)
        bearing = norm360(world.true_bearing(v, boat=self.own) + rng.gauss(0, bearing_sigma))
        r = world.true_range(v, boat=self.own)
        r_meas = max(0.05, r + rng.gauss(0, range_sigma))
        course = c_sig = speed = s_sig = None
        if velocity is not None:
            course, c_sig, speed, s_sig = velocity()
        tr = self.game.knowledge.tracks.get(desig)
        if tr is None:
            self.game.bus.publish(ContactDetected(self.now, desig, bearing, label, quality))
        ex, ey = self.game.own_position_estimate()
        self.game.bus.publish(BearingObserved(self.now, BearingObs(
            self.now, bearing, bearing_sigma, ex, ey, self.own.state.course,
            designation=desig, range_nm=r_meas, range_sigma=range_sigma, source=source,
            course_obs=course, course_sigma=c_sig or 0.0, speed_obs=speed,
            speed_sigma=s_sig or 0.0)))
        d = {"designation": desig, "bearing": bearing, "range": r_meas}
        if velocity is not None:
            d.update(course=course, speed=speed)
        return d

    def _photo_targets(self):
        world = self.world
        return [v for v in world.contacts if v.kind == PHOTO_TARGET_KIND and not v.sunk]

    def _photo_quality(self, r: float) -> Quality | None:
        """Bildens kvalitet på avståndet r, eller None. Kameran ser inte längre än sikten (dimman)."""
        if r > self.world.env.visibility_nm(self.now):
            return None
        day = self.world.env.daylight(self.now)
        for limit, q in PHOTO_RANGES[day]:
            if r <= limit:
                return q
        return None

    def _photo_done(self) -> None:
        world = self.world
        if self.own.state.depth > PERISCOPE_DEPTH + 1:
            self.say("off.photo.aborted")
            return
        if "frakt" in self.game.knowledge.order_tasks:
            self._freighter_photo()
            return
        if "första" in self.game.knowledge.order_tasks:
            self._first_photo()
            return
        targets = self._photo_targets()
        if not targets:
            self.say("off.photo.nothing", {"day": world.env.daylight(self.now)})
            return
        r = min(world.true_range(v, boat=self.own) for v in targets)
        q = self._photo_quality(r)
        if q is None:
            fog = world.env.fog_vis() is not None and r > world.env.visibility_nm(self.now)
            self.say("off.photo.nothing", {"day": world.env.daylight(self.now), "far": True,
                                           "fog": fog})
            return
        n = sum(1 for v in targets if world.true_range(v, boat=self.own) <= r + 1.0)
        world.mission["best_photo"] = max(world.mission.get("best_photo", -1), int(q))
        # i haven på servern också vems foto det är: en annan båts bild avgör inte vår uppgift (9.2)
        world.mission.setdefault("photos", []).append(
            (self.now, int(q)) if world.epoch is None else (self.now, int(q), self.own.id))
        self.game.bus.publish(PhotoTaken(self.now, q, "ankarplatsen"))
        self.say("off.photo.done", {"range": r * self.rng.uniform(0.9, 1.1), "count": n,
                                    "quality": q.label, "day": world.env.daylight(self.now)},
                 quality=q)

    def _photo_task_watch(self) -> None:
        """Staben vill ha ett foto (`foto` i ordern): nära den meddelade ankarplatsen föreslår
        vakthavande periskopdjup och en titt (bilden föreslås efter svepet, `_suggest_photo`)."""
        k = self.game.knowledge
        if "foto" not in k.order_tasks or k.task_place is None or k.hunted(self.now) or \
                k.photo_t is not None and k.photo_t >= k.order_tasks_t and \
                k.best_photo is not None and k.best_photo >= Quality.OSAKER:
            return
        wp = k.waypoints.get(k.task_place)
        if wp is None:
            return
        ex, ey = self.game.own_position_estimate()
        wx, wy = wp.at(self.now)
        r = distance(ex, ey, wx, wy)
        if r > PHOTO_TASK_NM + wp.sigma(self.now) or self._ship_at_the_anchorage(r):
            return
        st = self.own.state
        d = {"range": r, "day": self.world.env.daylight(self.now)}
        if st.ordered_depth > PERISCOPE_DEPTH:
            self.suggest("photo_up", "off.suggest.photo_up", d, order="periskopdjup", cooldown=600, level=Level.MISSION,
                         needed=True)
            self._say_waits("photo")
        elif st.depth <= PERISCOPE_DEPTH + 0.5 and self._periscope().mode is None and \
                self.now - self._periscope().last_look_t >= PHOTO_LOOK_S and not self._looked_here(r) and \
                not (self.world.epoch is not None and self._too_thick(r)):      # i världen: titten räcker inte fram ännu
            if self.suggest("photo_look", "off.suggest.photo_look", d, order="periskop", cooldown=300, level=Level.MISSION):
                self._photo_look = (self.now, r)

    def _looked_here(self, r: float) -> bool:
        """I världen: bad vi nyss om samma titt, och har avståndet inte ändrats? Samma svep var femte minut visade inget nytt."""
        t, seen = self._photo_look
        return self.in_world and self.now - t < PHOTO_AGAIN_S and abs(r - seen) < PHOTO_MOVED_NM

    def _say_waits(self, what: str, why: str | None = None) -> None:
        """Målet är här, men vägen upp får vänta (rådens ordning e): vakthavande säger varför, en gång. Tystnaden gick inte att förstå."""
        w = self.waits
        why = why or (w.why if w is not None and w.rule == "driven" else None)
        if why is None or self.now - max(self._waits_said, self.game.resumed_t) < WAITS_AGAIN_S:
            return
        self._waits_said = self.now
        self.say("off.mast.waits", {"what": what, "why": why})

    def _ship_at_the_anchorage(self, r: float) -> bool:
        """Är ett örlogsfartyg så nära att vi väntar på djupet med bilderna? Som spaningens rapport: patrullbåten går ofta vid ankarplatsen, så
        risken tas ned till PHOTO_SAFE_NM, men bara där bilderna duger (r sjömil dit). Är vi uppe, eller strax under för sjöns skull, föreslår
        vakthavande vägen ned."""
        from .radio.common import RADIO_SAFE_NM
        ship = self.warship_close(PHOTO_SAFE_NM if r <= PHOTO_TASK_NM else RADIO_SAFE_NM)
        if ship is not None and self.own.state.ordered_depth <= MASTS_M and (depth := self.down_depth(self._radar_depth())) is not None:
            self.note("close")
            self.suggest("photo_down", "off.suggest.down", {"depth": depth, **(
                {"reason": f"{ship} är nära.", "why": "close", "designation": ship} if ship else {"reason": "Radarn var mycket stark nyss.", "why": "esm"})},
                         order=f"djup {depth}", cooldown=300, level=Level.ESCAPE)
        return ship is not None

    def _suggest_photo(self, seen_nm: float) -> None:
        """Efter ett periskopsvep: ankarplatsen nära nog för en bättre bild än vi har. seen_nm: avståndet periskopet mätte,
        det enda kaptenen får höra (vad kameran ser avgörs av det sanna)."""
        world = self.world
        targets = self._photo_targets()
        if not targets:
            return
        r = min(world.true_range(v, boat=self.own) for v in targets)
        q = self._photo_quality(r)
        k = self.game.knowledge
        best = k.best_photo
        if world.epoch is not None and (k.photo_t is None or k.photo_t < k.order_tasks_t):
            best = None                 # en ny uppgift i världen vill ha sina egna bilder (9.3)
        if q is None or (best is not None and q <= best):
            return
        self.suggest("photo", "off.suggest.photo", {"range": seen_nm, "quality": q.label},
                     order="foto", cooldown=300, quality=q, level=Level.MISSION)

    def _esm_air(self) -> None:
        """Flygradar: stark på långt håll, och bäringen drar snabbt."""
        world, rng = self.world, self.rng
        strongest = None
        for v in world.contacts:
            if v.kind != "aircraft" or v.gone or getattr(v, "helo", False):   # helikoptern har ingen radar
                continue
            r = world.true_range(v, boat=self.own)
            if r > AIR_ESM_NM:
                continue
            strength = ("mycket stark" if r < 4 else "stark" if r < 10
                        else "medel" if r < 20 else "svag")
            if strongest is None or AIR_STRENGTHS.index(strength) > AIR_STRENGTHS.index(strongest):
                strongest = strength
            prev = self._esm_last.get(v.id)
            close = strength in AIR_CLOSE
            if prev is None or prev[0] != strength or self.now - prev[1] > 600:
                self._esm_last[v.id] = (strength, self.now)
                b = norm360(world.true_bearing(v, boat=self.own) + rng.gauss(0, 3))
                self.say("off.esm.air", {"bearing": b, "strength": strength}, kind="contact",
                         alarm=close)
            if close:
                if self.now - self._air_close_t > ESM_STRONG_S:
                    self._air_since = self.now
                self._air_close_t = self.now
            if close and (d := self.down_depth(60)) is not None and not self._down_said("down_air", "down_esm"):   # också när vi kommer upp igen
                # obesvarat glesas det ut (flygradarn och fartygsradarn turades om, "djup 60" en gång i
                # minuten medan kaptenen teg); ett annat skäl har egen nyckel och kommer fram
                self.suggest("down_air", "off.suggest.down",
                             {"reason": "Flygradar, nära. De kan se våra master.", "why": "air", "depth": d},
                             order=f"djup {d}", cooldown=120, alarm=True, alarm_backoff=True, level=Level.ESCAPE,
                             follows="nav.suggest.fix" if self._nav().fix_taken() else "")
        self.game.bus.publish(AirRadarHeard(self.now, strongest))

    def _down_said(self, key: str, other: str) -> bool:
        """Har kaptenen tigit om "djup 60" av båda skälen, och hörde det nyss? Två skäl som turas om är samma tjat: ett nytt skäl
        kommer fram en gång, sedan glesas de ut som ett."""
        said = self._suggested.get(key), self._suggested.get(other)
        return None not in said and min(said) >= self.game.last_command_t and self.now - max(said) < DOWN_SAME_S

    def _radar_depth(self) -> int:
        """Ned för radarn: 60 meter, men 40 när sonar har målet staben vill ha inspelat. Där syns inget av oss, och under skiktet
        hörs det för svagt för bandet (Clyde: ned till 60, och åtta sekunder senare upp till 40)."""
        from .recording import LISTEN_DEPTH_M, RECORD_CLASS
        k = self.game.knowledge
        wanted = "inspelning" in k.order_tasks and not k.hunted(self.now) and any(
            t.held and RECORD_CLASS in t.classification and t.designation not in k.recorded for t in k.tracks.values())
        return LISTEN_DEPTH_M if wanted else 60

    def _surface_ships(self):
        return [v for v in above_water(self.world, self.own) if v.side != "own" and v.is_ship and not v.sunk]

    # --- översikten ---------------------------------------------------------------
    def overview_items(self) -> list:
        """Uppdraget: vad ordern kräver (kunskapen), tidsgränsen och om fienden har oss."""
        k = self.game.knowledge
        items: list = []
        tasks = [TASK_TEXT.get(t, t) for t in sorted(k.order_tasks)]
        if tasks:
            items.append(Line("UPPDRAG", "Ordern", ", ".join(tasks), "info"))
        end = self.patrol_end
        if end is not None:
            left = max(0, end - self.now) // 60
            items.append(Line("UPPDRAG", "Tiden ut",
                              f"{self.game.clock_str(end)[:5]}, {duration(left)} kvar",
                              "varning" if left < 30 else "info"))
        if k.hunted(self.now):
            items.append(Line("UPPDRAG", "Läget", "fienden har oss", "fara"))
        elif self.now - self.ready_shown_t() <= READY_SHOWN_S:
            items.append(Line("UPPDRAG", "Läget", "klart till strid", "varning"))
        elif k.threat_held():
            items.append(Line("UPPDRAG", "Läget", "fiende i närheten", "varning"))
        return items

    def _log_shaken(self) -> None:
        """Vakthavandes bedömning att vi är fria från skuggaren (`tail.py`), som staben går efter (9.6). Bara skrivet, inget läst."""
        self.world.mission.setdefault("shaken", []).append({"boat": self.own.id, "t": self.now})

    def update(self) -> None:
        world, st, rng = self.world, self.own.state, self.rng
        self._idle_watch()
        self._battle_watch()
        self._hush_watch()
        self._evasion_watch()
        self._barometer_watch()
        if self.now % CONVOY_STEP_S == 0:
            self._keep_near()
            self._convoy_watch()
            self._photo_task_watch()
            self._freighter_watch()
            self._escape_watch()
            self._task_time_watch()
            self._tail_watch()
            self._duel_watch()
        if self.photo_done_t is not None and self.now >= self.photo_done_t:
            self.photo_done_t = None
            self._photo_done()

        if self.radar_done_t is not None and self.now >= self.radar_done_t:
            self.radar_done_t = None
            hits = [v for v in self._surface_ships() if world.true_range(v, boat=self.own) <= (
                MAST_RADAR_NM if v.kind in MAST_KINDS else RADAR_RANGE_NM)]
            if not hits:
                self.say("off.radar.none")
            calls = SweepCalls(self, "radar")    # många ekon: en rad och en tabell
            for v in hits:
                r = world.true_range(v, boat=self.own)
                # radarn ser att det är ett fartyg, inte vilket: osäker (som sonars "ytfartyg"), och ett svagt eko säger
                # inte ens det: dålig. Ögat och sonar rättar klassningen (ContactTrack.improves)
                label, q = ("svagt eko (radar)", Quality.DALIG) if v.kind in MAST_KINDS else \
                    ("ytfartyg (radar)", Quality.OSAKER)
                d = self._observe(v, 1.0, 0.01 * r + 0.01, "radar", label, quality=q)
                calls.add("off.radar.contact", d, kind="contact", quality=Quality.SAKER)
            calls.flush(force=True)

        # radarvarnare: automatiskt på periskopdjup
        if st.depth > PERISCOPE_DEPTH + 1:
            self._esm_fresh = True              # nästa svep är det första efter att vi kommit upp
        if st.depth <= PERISCOPE_DEPTH + 1 and self.now >= self._next_esm:
            self._next_esm = self.now + 10
            self._esm_air()
            known, near = 0, False
            for v in self._surface_ships():
                if not v.has_radar:
                    continue
                r = world.true_range(v, boat=self.own)
                if r > 30:
                    continue
                strength = ("mycket stark" if r < 4 else "stark" if r < 8
                            else "medel" if r < 15 else "svag")
                true_b = world.true_bearing(v, boat=self.own)
                near = near or strength == "mycket stark"
                if strength == "mycket stark" and not self._radar_sees_masts():
                    self._radar_since = self.now
                self._esm_last[v.id] = (strength, self.now)
                prev = self._esm_said.get(v.id)
                if prev is not None and prev[0] == strength and self.now - prev[1] <= ESM_REPEAT_S \
                        and abs(angle_diff(true_b, prev[2])) <= ESM_MOVED_DEG:
                    known += 1                  # samma radar som förut: ropas inte ut igen
                else:
                    self._esm_said[v.id] = (strength, self.now, true_b)
                    b = norm360(true_b + rng.gauss(0, 3))
                    # masterna uppe, eller tornet över ytan (clyde-in frö 11: "De kan se våra master!"
                    # på 18 meter med allt nere)
                    masts = self.own.masts_up(self.now) or st.depth < PERISCOPE_DEPTH - 4
                    self.say("off.esm", {"bearing": b, "strength": strength, "masts": masts}, kind="contact",
                             alarm=strength == "mycket stark")
                if strength == "mycket stark" and (d := self.down_depth(self._radar_depth())) is not None and \
                        self._suggested.get("down_air", -10**9) < self.now - 5 and not self._down_said("down_esm", "down_air") and \
                        not self._nav().fix_first() and not (self.own.surfaced and self.game.knowledge.followed(self.now)):
                    # (följer de oss i ytläge utan att skjuta är radarn ingen nyhet)
                    # (inte samma sekund som flygradarns förslag om samma djup: ett räcker)
                    self.suggest("down_esm", "off.suggest.down",
                                 {"reason": "Radarn är mycket stark.", "why": "esm", "depth": d},
                                 order=f"djup {d}", cooldown=300, alarm=True, alarm_backoff=True, level=Level.ESCAPE,
                                 follows="nav.suggest.fix" if self._nav().fix_taken() else "")
            self._note_radar(near)
            if self._esm_fresh and known:
                self.say("off.esm.same", {"n": known}, kind="contact")
            self._esm_fresh = False
