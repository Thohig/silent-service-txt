"""Maskin: reaktor, framdrivning, batteri, skrov, läckor, luft och skadekontroll."""
from __future__ import annotations

from dataclasses import dataclass

from ..advice import ANY, HOLD_S, Concern, Level
from .. import acoustics, phrases, rooms
from . import engine_room
from ..crew import Role
from ..damage import CAP_T, COMPONENT_COMPARTMENT, bilge_capacity
from ..events import ChargeHeard, OwnSoundMade
from ..reports import Quality
from ..fmt import fmt_course, kn, nm
from .. import russian as R
from ..russian import ru
from ..orders import CommandSpec, Order, split_orders
from ..ownship import (COMPONENT_LABEL, COMPONENTS, FLOOD_LOSS_T, PERISCOPE_DEPTH, SMOKE_LEVELS,
                       TEST_DEPTH, TRIM_RESERVE_T)
from ..systems import (DANGER, INFO, OFF, OK, SEVERITY, WARN, Compartment, Flooding, Gauge,
                       health_state, health_word)
from .base import Proposal, Station


@dataclass(frozen=True)
class SetPropulsion(Order):
    mode: str            # turbine, electric
    STANDING = True


@dataclass(frozen=True)
class ReactorOrder(Order):
    action: str          # start, stop
    STANDING = True


@dataclass(frozen=True)
class EmergencyBlow(Order):
    pass


@dataclass(frozen=True)
class EngineReport(Order):
    pass


@dataclass(frozen=True)
class Ventilate(Order):
    pass


REACTOR_LABEL = {"online": "i drift", "scram": "snabbstoppad", "off": "avställd",
                 "starting": "under uppstart"}


def _status(d: dict) -> str:
    parts = [f"Reaktorn {REACTOR_LABEL[d['reactor']]}",
             "turbindrift" if d["propulsion"] == "turbine" else "elmotor (smygmotor)",
             f"högsta fart {kn(d['max_speed'])} knop",
             f"batteri {d['battery']:.0%}"]
    if d["steam_leak"]:
        parts.append("läcka i ånggeneratorn")
    parts.append(f"skrov {d['hull']:.0%}")
    if d["flooding"] > 0.5:
        parts.append(f"{d['flooding']:.0f} ton vatten ombord")
    if d.get("fire"):
        parts.append(f"brand i {FIRE_ROOM[d.get('fire_room', 6)]}")
    if d.get("smoke", 0) > 0.05:
        parts.append(f"rök {_smoke_word(d['smoke'])}")
    if d["co2"] > 0.8:
        parts.append(f"koldioxid {nm(d['co2'])} %")
    damaged = [f"{COMPONENT_LABEL[c]} {h:.0%}" for c, h in d["health"].items() if h < 1.0]
    if damaged:
        parts.append("skadat: " + ", ".join(damaged))
    return "Maskinrapport: " + ", ".join(parts) + "."


# Avdelningarna i Projekt 627A, från fören. Komponenterna bor i en avdelning var.
COMPARTMENTS = ((1, "torped"), (2, "batteri"), (3, "central"), (4, "diesel"), (5, "reaktor"),
                (6, "turbin"), (7, "el"), (8, "bostad"), (9, "akter"))
COMPONENT_NAME = {"sonar": "Sonar", "planes": "Roder", "propulsion": "Framdrivning",
                  "tubes": "Torpedtuber", "periscope": "Periskop", "radio": "Radio"}


def _pct(v: float) -> str:
    return f"{round(v * 100)} %"


def _smoke_word(v: float) -> str:
    return ("lätt" if v < 0.3 else "besvärande" if v < 0.5 else "tät" if v < 0.7
            else "mycket tät" if v < 0.85 else "livsfarlig")


ORDINAL = {1: "första", 2: "andra", 3: "tredje", 4: "fjärde", 5: "femte", 6: "sjätte",
           7: "sjunde", 8: "åttonde", 9: "nionde"}
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")
FIRE_ROOM = {2: "batterirummet", 6: "turbinrummet"}
FIRE_ROOM_RU = {2: "во втором отсеке", 6: "в турбинном отсеке"}


def own_turbine_fire(s) -> bool:
    return s.fire and s.fire_room == 6


INSPECT_NOTE = {"BRAND": "brand", "skada": "skador", "lågt": "batteriet lågt", "läcka": "läcka, den tätas",
               "vatten": "vatten i kölsvinet", "utrymd": "halvfull, utrymd och stängd"}
INSPECT_AFTER_S = 60         # avdelningarna rapporterar så här länge efter haverilarmet
INSPECT_SAME_S = 900         # samma anmärkningar som förra inspektionen så nyss: "inget nytt" (jagad frö 3:
                             # samma långa rad sex gånger på 20 min under bomberna)
INSPECT_ALERTS = ("damage", "ice.collision", "bottom.collision", "fire", "collision")
GROAN_SAY_S = 180       # skrovknaket under jakt sägs högst så här ofta
DAMAGE_MERGE_S = 10     # skadorna av sjunkbomber efter den första i en serie: en replik så här långt efter haverilarmet (handprovet
                        # 2026-12-20, jagad: 2–7 skadelarm ur samma mönster, 12 larm på en minut)
DAMAGE_SERIES_S = 60    # serien (samma anfall) varar tills så här länge gått utan en ny skada: först då ropas haverilarmet om
                        # (provköraren 2026-12-28, Clyde krig frö 1: fönstret satt fast i seriens första skada, och fyra
                        # haverilarm på 60 s ur ett anfall)
DAMAGE_MORE_S = 30      # … och "Fler skador" sägs högst så här ofta i serien (en lätt skada väntar alltså högst så här länge;
                        # en svår skada och en läcka väntar bara DAMAGE_MERGE_S: varannan lätt skada har en läcka, och
                        # granskningen 2026-12-28 såg vattnet i sjunde sagt 32 s efter skadan, Clyde krig frö 25)
DAMAGE_MORE_N, DAMAGE_MORE_PER_S = 3, 65    # … men högst tre "Fler skador" i minuten: den fjärde väntar tills den tredje sista är så
                        # här gammal, också med en läcka (provköraren 2026-12-29, Clyde krig frö 1: fyra rader på 51 s, den sista
                        # 10 s efter den tredje; 65 och inte 60 för att raderna sägs 0–2 s olika fort, `CrewMember.report_delay`)


def _ordinals(nos: list[int]) -> str:
    words = [ORDINAL[n] for n in nos]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " och " + words[-1]


def _inspected(d: dict) -> str:
    """Avdelningarna har inspekterats: anmärkningar per avdelning, som i flottan."""
    remarks: dict[str, list[int]] = {}
    for n, note in d["remarks"]:
        remarks.setdefault(note, []).append(n)
    if not remarks:
        txt = "Alla nio avdelningar inspekterade, inga anmärkningar."
    else:
        txt = "Avdelningarna inspekterade."
        clean = [n for n in ORDINAL if all(n not in v for v in remarks.values())]
        if clean:
            txt += f" Inga anmärkningar i {_ordinals(clean)}."
        for note, nos in remarks.items():
            where = "alla avdelningar" if len(nos) == len(ORDINAL) else \
                f"{_ordinals(nos)} avdelningen" if len(nos) == 1 else f"{_ordinals(nos)}"
            txt += f" {where[:1].upper()}{where[1:]}: {INSPECT_NOTE.get(note, note)}."
    if d.get("leak"):
        txt += " Vatteninträngning, länsning pågår."
    return txt


def _damage_more(d: dict) -> str:
    """Skadorna efter den första ur samma serie sjunkbomber, på en rad."""
    comps = ", ".join(COMPONENT_LABEL[c] for c in d["components"])
    nos = d.get("compartments") or []
    txt = f"Fler skador! {d['severity'].capitalize()} skador"
    if nos:
        txt += f" vid {_ordinals(nos)} avdelningen" if len(nos) == 1 else f" vid {_ordinals(nos)}"
    if comps:
        txt += f": {comps}"
    if d.get("leak"):
        txt += ". Vatteninträngning, skotten stängda"
    return txt + "."


def _damage(d: dict) -> str:
    comps = ", ".join(COMPONENT_LABEL[c] for c in d["components"])
    txt = f"{ru('Avarijnaja trevoga')}! {d['severity'].capitalize()} skador"
    if d.get("compartment"):
        txt += f" vid {ORDINAL[d['compartment']]} avdelningen"
    if comps:
        txt += f": {comps}"
    if d.get("leak"):
        txt += ". Vatteninträngning" + (f" i {ORDINAL[d['compartment']]}" if d.get("compartment") else "") \
            + ", skotten stängda"
    return txt + "."


PHRASES = {
    "eng.status": _status,
    "eng.inspected": _inspected,
    "eng.inspected.same": lambda d: "Avdelningarna inspekterade, inget nytt sedan förra inspektionen.",
    "eng.propulsion": lambda d: f"{ru('Jest')}, turbindrift." if d["mode"] == "turbine"
    else f"{ru('Jest')}, smygmotor. Högsta fart 5 knop.",
    "eng.refused": lambda d: f"Kapten, {d['reason']}.",
    "eng.reactor.stopping": lambda d: "Ställer av reaktorn. Vi går på batteri, högsta fart 5 knop.",
    "eng.reactor.starting": lambda d: "Startar reaktorn. Cirka tjugo minuter.",
    "eng.blow": lambda d: "Nödblåsning! Alla tankar blåses!",
    "reactor.scram": lambda d: f"{ru('Tovarisjtj komandir')}, maskin! Reaktorn har snabbstoppat ({d['cause']}). "
    f"Vi går på batteri och elmotor, högsta fart 5 knop.",
    "reactor.online": lambda d: "Reaktorn är i drift igen.",
    "reactor.leak": lambda d: "Kapten, maskin. Läcka i ånggeneratorn, förhöjd strålning i "
    "reaktorrummet. Vi begränsar till 16 knop medan vi tätar.",
    "reactor.leak_fixed": lambda d: "Läckan i ånggeneratorn är tätad. Full effekt tillgänglig.",
    "battery": lambda d: "Batteriet är tomt, kapten!" if d["level"] == 0
    else f"Batteriet nere på {d['level']:.0%}, kapten.",
    "air": lambda d: f"Koldioxidhalten är {nm(d['co2'])} procent och stiger.",
    "surfaced": lambda d: "Vi är i ytläge!",
    "broach": lambda d: "Kapten, centralen! Sjön drog upp oss, tornet bröt ytan!",
    "leak_stopped": lambda d: f"Läckan i {ORDINAL[d['compartment']]} avdelningen är tätad."
    if d.get("compartment") else "Läckan är tätad.",
    "hull.creak": lambda d: f"Skrovet knakar, kapten. {d['depth']:.0f} meter, under provdjup.",
    "hull.clatter": lambda d: f"Lösa föremål far i durken, kapten, vi lutar {abs(d['pitch'])}° "
    + ("förut" if d["pitch"] > 0 else "akterut") + ". Det hörs i vattnet."
    + (" Det är den branta vinkeln: vi kommer undan fort, men de kan höra det." if d.get("steep") else "")
    + (f" Trimmen lutar oss {nm(abs(d['trim']))}° av det, trimmaren kan flytta vatten."
       if abs(d.get("trim") or 0) >= 2 else ""),
    "hull.groan": lambda d: "Skrovet knakar när vi går " + ("ned" if d.get("down") else "upp")
    + ", kapten. Det hörs i vattnet. Långsammare djupändring, i låg fart, knakar inte.",
    "damage": _damage,
    "damage.more": _damage_more,
    "ice.collision": lambda d: f"{ru('Avarijnaja trevoga')}! "
    + ("Vi har backat in i isen! " if d.get("astern") else "Vi har gått in i isen! ")
    + f"{d['severity'].capitalize()} skador"
    + (": " + ", ".join(COMPONENT_LABEL[c] for c in d["components"]) if d["components"] else "")
    + (". Vatteninträngning, länsning pågår." if d.get("leak") else ".")
    + " Maskinen stoppad.",
    "bottom.collision": lambda d: f"{ru('Avarijnaja trevoga')}! "
    + ("Vi har backat på grund! " if d.get("astern") else f"Vi har gått på grund med {d['where']}! ")
    + f"{d['severity'].capitalize()} skador: " + ", ".join(COMPONENT_LABEL[c] for c in d["components"])
    + (". Vatteninträngning, länsning pågår." if d.get("leak") else ".")
    + f" Maskinen stoppad. Går upp till {d['back_to']} meter.",
    "bottom.settled": lambda d: f"Vi ligger stilla på botten på {d['depth']} meter, kapten. "
    + ("Klippbotten, det skrapade i skrovet. " if d["kind"] == "klippa"
       else "Mjuk botten, inga skador. ")
    + "Maskinen stoppad, kylpumparna på lågvarv.",
    "net.caught": lambda d: "Kapten! Vi har gått in i ett nät! Det drar i skrovet och propellern "
    "har trasslat in sig, maskinen stoppad. Bojarna på ytan rör sig, de vet var vi är!",
    "bottom.touch": lambda d: f"Vi tog i botten med {d['where']}, kapten. Låg fart, inga skador. "
    f"Går upp till {d['back_to']} meter.",
    "bottom.pressed": lambda d: f"Kapten, vi står fast med {d['where']} mot botten och kommer "
    + ("inte akterut." if d.get("astern") else "inte framåt. Föreslår en annan kurs, bort från land."),
    "ice.touch": lambda d: "Vi tog i en isköl, kapten. Långsam fart, inga skador. Maskinen stoppad.",
    "ice.bump": lambda d: (("Isen gav inte vika, kapten. " if d.get("pressed") else "Vi stöter i isen ovanför, kapten. ")
                           + ("Den är tunn, men vi har för hög fart för att bryta igenom. "
                              if d.get("thin") and d.get("too_fast")
                              else "Den är för tjock att bryta igenom. " if not d.get("thin")
                              else "")
                           + ("Nödblåsningen är slut, vi vädrar tankarna. " if d.get("blow") else "")
                           + f"Går ned till {d['back_to']} meter."),
    "ice.pressing": lambda d: "Tornet ligger an mot tunn is. Vi trycker på, cirka fyrtio sekunder.",
    "ice.broke_through": lambda d: "Vi har brutit igenom isen!"
    + (" Periskopet fick en smäll." if d.get("damaged") else " Inga skador."),
    "repaired": lambda d: f"Reparationen av {COMPONENT_LABEL[d['component']]} är klar"
    + (", så gott det går till sjöss." if d.get("partly") else "."),
    "shock": lambda d: ("Smällar nära, inga skador. Små laddningar." if d.get("practice")
                        else "Kraftig tryckvåg! Inga skador." if d["strength"] == "kraftig"
                        else "Detonation på avstånd. Inga skador."),
    "fire": lambda d: f"{ru('Avarijnaja trevoga')}! Brand i {d['compartment']}! Avdelningen utrymd och stängd. "
    + ("Saltvatten i batteriet, det har kortslutit. Vi har tappat en del av laddningen. Rökdykare på väg in."
       if d.get("room") == 2 else "Turbinen är stoppad, vi går på elmotor. Rökdykare på väg in."),
    "fire.out": lambda d: f"Branden i {FIRE_ROOM[d.get('room', 6)]} är släckt, kapten. Men det glöder i isoleringen "
    "och röken sprider sig. Vi måste ventilera, och det kräver öppen luft.",
    "smoke": lambda d: f"Kapten, maskin. Röken är {_smoke_word(d['level'])} nu."
    + (" Folk har svårt att andas." if d["level"] >= 0.7 else "")
    + (" Vi har inte länge kvar!" if d["level"] >= 0.85 else ""),
    "vent.stopped": lambda d: "Ventilationen avbruten, masten är under vatten eller is.",
    "vent.done": lambda d: "Luften är ren igen, kapten. Ventilationen stängd.",
    "eng.vent.start": lambda d: "Ventilerar genom masten. Det tar en stund."
    if not d.get("surface") else "Luckorna öppna, ventilerar.",
    "eng.suggest.vent": lambda d: f"Kapten, maskin. Röken är {_smoke_word(d['smoke'])} och vi har "
    "öppen luft ovanför. Föreslår att vi ventilerar.",
    "eng.suggest.vent_vak": lambda d: f"Kapten, maskin. Röken är {_smoke_word(d['smoke'])} och vi måste "
    f"ventilera. Navigatören har öppning {d['no']} i bäring {fmt_course(d['bearing'])}, cirka "
    f"{d['range']} meter. Föreslår att vi går dit.",
    "eng.smoke_no_opening": lambda d: f"Kapten, maskin. Röken är {_smoke_word(d['smoke'])} och vi "
    "måste ventilera, men vi har ingen öppning i isen. Vi måste hitta öppet vatten.",
    "eng.suggest.cavitation": lambda d: f"Kapten, maskin. Propellern kaviterar akterut, den tål "
    f"mindre bakåt, vi hörs långt. Föreslår back {kn(d['speed'])} knop." if d.get("astern") else
    f"Kapten, maskin. Vi kaviterar, vi hörs långt. Föreslår fart {kn(d['speed'])} knop.",
    "eng.cavitating": lambda d: f"Kapten, maskin. Vi kaviterar, vi hörs långt. Det går över på väg ned mot {d['depth']:.0f} meter.",
    "eng.suggest.restart": lambda d: "Kapten, maskin. Föreslår omstart av reaktorn.",
    "eng.suggest.speed_back": lambda d: f"Kapten, maskin. Framdrivningen orkar mer igen, och vi går i {kn(d['now'])} knop sedan skadan. "
    f"Föreslår {'turbin, ' if d['turbine'] else ''}fart {d['speed']}.",
    "eng.suggest.blow": lambda d: f"Kapten, maskin! Vi tar in vatten och sjunker, "
    f"{d['flooding']:.0f} ton ombord. Föreslår nödblåsning!",
    "eng.suggest.lift": lambda d: f"Kapten, maskin! De bombar oss på botten, de har vårt läge. "
    + (f"Reaktorn står, men föreslår att vi lättar ändå: elmotorn, fart {d['speed']} på {d['depth']:.0f} meter, bort härifrån."
       if d.get("electric") else
       f"Föreslår att vi lättar: turbin och fart {d['speed']} på {d['depth']:.0f} meter, bort härifrån."),
    "eng.blow_confirm": lambda d: "Kapten, maskin. Ingen vatteninträngning och djupet är i ordning. "
    "Nödblåsningen tömmer högtrycksluften och tar oss rakt upp till ytan. Svara ja om vi ska blåsa.",
    "eng.suggest.sprint": lambda d: "Kapten, maskin. De har oss redan"
    + (" på aktiv sonar" if d.get("pinged", True) else "") + ", smygandet "
    f"hjälper inte nu. Föreslår turbin och fart {kn(d['speed'])} på {d['depth']:.0f} meter, "
    "där kaviterar vi inte. Djupt och fort bort.",
    "eng.suggest.creep": lambda d: "Kapten, maskin. Med kontakt i närheten föreslår jag "
    "smygmotor, det sänker vårt ljud kraftigt.",
}
phrases.register(PHRASES)


COMPONENT_RU = {"sonar": "гидроакустика", "planes": "рули", "propulsion": "движение",
                "tubes": "торпедные аппараты", "periscope": "перископ", "radio": "радиосвязь"}
SEVERITY_RU = {"lätta": "Лёгкие", "svåra": "Тяжёлые"}
SMOKE_RU = {"lätt": "лёгкое", "besvärande": "заметное", "tät": "сильное",
            "mycket tät": "очень сильное", "livsfarlig": "смертельно опасное"}
ORDINAL_RU = {1: "первый", 2: "второй", 3: "третий", 4: "четвёртый", 5: "пятый", 6: "шестой",
              7: "седьмой", 8: "восьмой", 9: "девятый"}
NOTE_RU = {"läcka": "течь, заделываем", "vatten": "вода в трюме", "utrymd": "затоплен наполовину, личный состав вышел",
           "snabbstopp": "аварийная защита реактора", "startar": "реактор вводится",
           "ångläcka": "течь парогенератора", "BRAND": "пожар", "skada": "повреждения",
           "lågt": "батарея разряжена", "rök": "задымление"}


def _ru_damage_list(d: dict) -> str:
    comps = ", ".join(COMPONENT_RU[c] for c in d["components"])
    return f"{SEVERITY_RU.get(d['severity'], 'Есть')} повреждения" + (f": {comps}" if comps else "")


def _ru_leak(d: dict) -> str:
    return ". Поступление воды, откачиваем." if d.get("leak") else "."


def _ru_inspected(d: dict) -> str:
    remarks: dict[str, list[int]] = {}
    for n, note in d["remarks"]:
        remarks.setdefault(note, []).append(n)
    if not remarks:
        txt = "Отсеки осмотрены, замечаний нет."
    else:
        txt = "Отсеки осмотрены."
        for note, nos in remarks.items():
            where = "во всех отсеках" if len(nos) == len(ORDINAL_RU) else \
                ", ".join(ORDINAL_RU[n] for n in nos) + (" отсек" if len(nos) == 1 else " отсеки")
            txt += f" {where[:1].upper()}{where[1:]}: {NOTE_RU.get(note, 'замечания')}."
    if d.get("leak"):
        txt += " Поступление воды, откачиваем."
    return txt


REACTOR_RU = {"online": "в работе", "scram": "сработала аварийная защита", "off": "выведен",
              "starting": "вводится"}


def _ru_pct(x: float) -> str:
    n = round(x * 100)
    return f"{n} {R.plural(n, ('процент', 'процента', 'процентов'))}"


def _ru_status(d: dict) -> str:
    parts = [f"реактор {REACTOR_RU[d['reactor']]}",
             "турбина" if d["propulsion"] == "turbine" else "электромотор",
             f"максимальный ход {R.count(d['max_speed'], R.KNOT)}",
             f"батарея {_ru_pct(d['battery'])}"]
    if d["steam_leak"]:
        parts.append("течь парогенератора")
    parts.append(f"корпус {_ru_pct(d['hull'])}")
    if d["flooding"] > 0.5:
        parts.append(f"внутри {R.count(d['flooding'], R.TON)} воды")
    if d.get("fire"):
        parts.append(f"пожар {FIRE_ROOM_RU[d.get('fire_room', 6)]}")
    if d.get("smoke", 0) > 0.05:
        parts.append(f"задымление {SMOKE_RU[_smoke_word(d['smoke'])]}")
    if d["co2"] > 0.8:
        parts.append(f"углекислый газ {R.dec(d['co2'], ('процент', 'процента', 'процентов'))}")
    damaged = [f"{COMPONENT_RU[c]} {_ru_pct(h)}" for c, h in d["health"].items() if h < 1.0]
    if damaged:
        parts.append("повреждены: " + ", ".join(damaged))
    return "Доклад пульта: " + ", ".join(parts) + "."


def _ru_bump(d: dict) -> str:
    txt = f"{R.CAPTAIN}, лёд не поддался. " if d.get("pressed") else f"{R.CAPTAIN}, упираемся в лёд над нами. "
    if d.get("thin") and d.get("too_fast"):
        txt += "Лёд тонкий, но ход слишком большой, чтобы проломить. "
    elif not d.get("thin"):
        txt += "Лёд слишком толстый, не проломить. "
    if d.get("blow"):
        txt += "Продувание закончено, вентилируем цистерны. "
    return txt + f"Погружаемся на {R.count(d['back_to'], R.METER)}."


RU_PHRASES = {
    "eng.refused": lambda d: f"{R.CAPTAIN}, пульт. Выполнить не могу.",
    "eng.status": _ru_status,
    "air": lambda d: f"Содержание углекислого газа "
    f"{R.dec(d['co2'], ('процент', 'процента', 'процентов'))} и растёт.",
    "eng.suggest.vent_vak": lambda d: f"{R.CAPTAIN}, пульт. Задымление "
    f"{SMOKE_RU[_smoke_word(d['smoke'])]}, нужно вентилироваться. У штурмана полынья {d['no']}, "
    f"пеленг {R.course(d['bearing'])}, около {R.count(d['range'], R.METER, "gen")}. Предлагаю идти туда.",
    "ice.bump": _ru_bump,
    "ice.pressing": lambda d: "Рубка упёрлась в тонкий лёд. Давим, около сорока секунд.",
    "ice.broke_through": lambda d: "Проломили лёд!"
    + (" Перископ получил удар." if d.get("damaged") else " Повреждений нет."),
    "net.caught": lambda d: f"{R.CAPTAIN}! Мы вошли в сеть! Сеть тянет корпус, винт намотал, "
    "машина остановлена. Буи на поверхности двигаются, они знают, где мы!",
    "eng.propulsion": lambda d: "Есть, турбина." if d["mode"] == "turbine"
    else "Есть, электромотор. Максимальный ход пять узлов.",
    "eng.reactor.stopping": lambda d: "Есть, глушим реактор. Идём на аккумуляторной батарее, "
    "максимальный ход пять узлов.",
    "eng.reactor.starting": lambda d: "Есть, вводим реактор. Около двадцати минут.",
    "eng.blow": lambda d: "Аварийное продувание! Продуть все цистерны!",
    "eng.inspected": _ru_inspected,
    "eng.inspected.same": lambda d: "Отсеки осмотрены, без изменений.",
    "reactor.scram": lambda d: f"{R.CAPTAIN}, пульт! Сработала аварийная защита реактора. "
    "Идём на батарее и электромоторе, максимальный ход пять узлов.",
    "reactor.online": lambda d: "Реактор снова в работе.",
    "reactor.leak": lambda d: f"{R.CAPTAIN}, пульт. Течь парогенератора, повышенная радиация в "
    "реакторном отсеке. Ограничиваем ход шестнадцатью узлами, пока устраняем.",
    "reactor.leak_fixed": lambda d: "Течь парогенератора устранена. Полная мощность.",
    "battery": lambda d: "Батарея разряжена, товарищ командир!" if d["level"] == 0
    else f"Заряд батареи {round(d['level'] * 100)} процентов, товарищ командир.",
    "surfaced": lambda d: "Мы в надводном положении!",
    "broach": lambda d: f"{R.CAPTAIN}, центральный! Волной подняло, рубка показалась!",
    "leak_stopped": lambda d: "Течь заделана.",
    "hull.groan": lambda d: f"{R.CAPTAIN}, корпус трещит. Нас слышно. Глубину менять медленнее.",
    "hull.clatter": lambda d: f"{R.CAPTAIN}, дифферент {R.dec(abs(d['pitch']), R.DEGREE)} "
    + ("на нос" if d["pitch"] > 0 else "на корму") + ". Незакреплённое падает, нас слышно."
    + (" Это большой дифферент при погружении." if d.get("steep") else "")
    + (" Часть дифферента от дифферентовки." if abs(d.get("trim") or 0) >= 2 else ""),
    "hull.creak": lambda d: f"Корпус трещит, товарищ командир. {R.count(d['depth'], R.METER)}, "
    "ниже рабочей глубины.",
    "damage": lambda d: f"Аварийная тревога! {_ru_damage_list(d)}{_ru_leak(d)}",
    "damage.more": lambda d: f"Ещё {SEVERITY_RU.get(d['severity'], 'Есть').lower()} повреждения"
    + (": " + ", ".join(COMPONENT_RU[c] for c in d["components"]) if d["components"] else "") + _ru_leak(d),
    "ice.collision": lambda d: "Аварийная тревога! "
    + ("Ударились кормой о лёд! " if d.get("astern") else "Мы ударились о лёд! ")
    + f"{_ru_damage_list(d)}"
    f"{_ru_leak(d)} Машина остановлена.",
    "bottom.collision": lambda d: "Аварийная тревога! "
    + ("Сели кормой на грунт! " if d.get("astern") else "Мы сели на грунт! ")
    + f"{_ru_damage_list(d)}"
    f"{_ru_leak(d)} Машина остановлена. Всплываем на {R.count(d['back_to'], R.METER)}.",
    "bottom.touch": lambda d: f"Коснулись грунта, товарищ командир. Малый ход, повреждений нет. "
    f"Всплываем на {R.count(d['back_to'], R.METER)}.",
    "bottom.pressed": lambda d: f"{R.CAPTAIN}, упёрлись в грунт, хода нет."
    + ("" if d.get("astern") else " Предлагаю другой курс, от берега."),
    "ice.touch": lambda d: "Коснулись ледового киля, товарищ командир. Малый ход, повреждений нет.",
    "shock": lambda d: ("Взрывы рядом, повреждений нет. Малые заряды." if d.get("practice")
                        else "Сильный гидроудар! Повреждений нет." if d["strength"] == "kraftig"
                        else "Взрыв на удалении. Повреждений нет."),
    "fire": lambda d: f"Аварийная тревога! Пожар {FIRE_ROOM_RU[d.get('room', 6)]}! Отсек покинут и "
    "загерметизирован. " + ("Замыкание аккумуляторной батареи." if d.get("room") == 2
                           else "Турбина остановлена, идём на электромоторе."),
    "fire.out": lambda d: f"{R.CAPTAIN}, пожар {FIRE_ROOM_RU[d.get('room', 6)]} потушен. Но изоляция тлеет, "
    "дым расходится. Нужно вентилироваться, а для этого нужен воздух.",
    "smoke": lambda d: f"{R.CAPTAIN}, пульт. Задымление теперь {SMOKE_RU[_smoke_word(d['level'])]}."
    + (" Людям трудно дышать." if d["level"] >= 0.7 else "")
    + (" Времени у нас мало!" if d["level"] >= 0.85 else ""),
    "vent.stopped": lambda d: "Вентиляция прервана, шахта под водой или подо льдом.",
    "eng.vent.start": lambda d: "Есть, вентилируемся через шахту. Это займёт время."
    if not d.get("surface") else "Есть, люки открыты, вентилируемся.",
    "eng.suggest.vent": lambda d: f"{R.CAPTAIN}, пульт. Задымление {SMOKE_RU[_smoke_word(d['smoke'])]}, "
    "а над нами открытый воздух. Предлагаю провентилироваться.",
    "eng.smoke_no_opening": lambda d: f"{R.CAPTAIN}, пульт. Задымление "
    f"{SMOKE_RU[_smoke_word(d['smoke'])]}, нужно вентилироваться, но полыньи у нас нет. "
    "Надо искать чистую воду.",
    "repaired": lambda d: f"Ремонт закончен: {COMPONENT_RU[d['component']]}.",
    "bottom.settled": lambda d: f"Лежим на грунте, {R.count(d['depth'], R.METER)}, товарищ командир. "
    + ("Скальный грунт, корпус поцарапали. " if d["kind"] == "klippa" else
       "Мягкий грунт, повреждений нет. ")
    + "Машина остановлена, насосы на малых оборотах.",
    "vent.done": lambda d: f"{R.CAPTAIN}, воздух снова чистый. Вентиляция закрыта.",
    "eng.suggest.cavitation": lambda d: f"{R.CAPTAIN}, пульт. Кавитируем, нас слышно далеко. "
    + (f"Предлагаю задний ход {R.count(d['speed'], R.KNOT)}." if d.get("astern") else
       f"Предлагаю ход {R.count(d['speed'], R.KNOT)}."),
    "eng.cavitating": lambda d: f"{R.CAPTAIN}, пульт. Кавитируем, нас слышно далеко. На глубине пройдёт.",
    "eng.suggest.restart": lambda d: f"{R.CAPTAIN}, пульт. Предлагаю ввести реактор.",
    "eng.suggest.speed_back": lambda d: f"{R.CAPTAIN}, механик. Движение восстановлено. Предлагаю {'турбину и ' if d['turbine'] else ''}"
    f"ход {R.count(d['speed'], R.KNOT)}.",
    "eng.suggest.blow": lambda d: f"{R.CAPTAIN}, пульт! Принимаем воду и тонем, "
    f"{round(d['flooding'])} тонн внутри. Предлагаю аварийное продувание!",
    "eng.suggest.lift": lambda d: f"{R.CAPTAIN}, пульт! Бомбят нас на грунте, место наше знают. "
    f"Предлагаю отрываться: {'электромотор' if d.get('electric') else 'турбина'}, "
    f"{R.count(d['speed'], R.KNOT)}, глубина {R.count(d['depth'], R.METER)}.",
    "eng.blow_confirm": lambda d: f"{R.CAPTAIN}, пульт. Поступления воды нет, глубина в норме. "
    "Аварийное продувание выбросит нас на поверхность. Повторите приказ, если продуваем.",
    "eng.suggest.sprint": lambda d: f"{R.CAPTAIN}, пульт. Нас уже держат"
    + (" гидролокатором" if d.get("pinged", True) else "") + ", тишина "
    f"не поможет. Предлагаю турбину и ход {R.count(d['speed'], R.KNOT)} на глубине "
    f"{R.count(d['depth'], R.METER)}, там не кавитируем. Уходим глубоко и быстро.",
    "eng.suggest.creep": lambda d: f"{R.CAPTAIN}, пульт. Рядом контакт, предлагаю электромотор, "
    "это сильно снизит наш шум.",
}
phrases.register_ru(RU_PHRASES)

TORPEDO_SPEED_S = 300      # så länge efter senaste torpedbäringen gäller farten före tystnaden
SPRINT_DEPTH = 220          # upptäckta: så djupt vi vill springa (under skiktet, över provdjup)
SPRINT_MIN_DEPTH = 100
SLIP_MIN_KN = 5             # bombade i grunt vatten: så fort måste det gå för att vara värt det (`slip_away`)
SPRINT_RUNNING_KN = 10      # så fort på turbinen: vi springer redan
SPRINT_DEEPEST = 290        # ett beordrat djup ned hit duger lika bra (sonars undanmanöver går ofta djupare)
STUCK_KN = 4                # långsammare än så i en fart skadorna satt: maskin föreslår den gamla när det går igen (`_speed_back`)
CREEP_AFTER_HUNT_S = 600    # smygmotor föreslås inte förrän jakten varit tyst så här länge
CAVITATION_SLACK_KN = 0.2   # så lite över kavitationsfarten säger maskin inget om på väg någonstans: det går över
STEADY_M = 2.0              # … men ligger vi på det beordrade djupet gör det inte det
CAVITATING_SAY_S = 600      # kaviteringen på väg ned, när rådet om farten väntar: högst så här ofta
SMOKE_SEARCH_AFTER_VAK_S = 300   # röken: "ingen öppning" sägs inte så nyss efter förslaget om en


TILT_FELT_DEG = 8.0         # så brant märks lutningen i avdelningarna
GROAN_FELT_S = 8            # så länge står skrovknaket kvar i rummet
TURBINE_LOUD_KN = 12.0      # turbinen mullrar genom skotten från den här farten


class EngineeringStation(Station):
    role = Role.ENGINEER
    # skadorna av sjunkbomber: när seriens första sades, när "Fler skador" sades senast, och de som kommit efter (sägs
    # tillsammans efter DAMAGE_MERGE_S, sedan var DAMAGE_MORE_S); klassvärden för äldre sparfiler
    damage_series_t = -10**9
    damage_more_t = -10**9
    damage_more_ts: tuple[int, ...] = ()        # de senaste "Fler skador" (högst DAMAGE_MORE_N: den fjärde i minuten väntar)
    damage_last_t = -10**9          # senaste skadan av en sjunkbomb (skadekontrollen säger provdjupet efter serien)
    _damage_batch: tuple[dict, ...] = ()
    _cavitating_said: int = -10**9
    groan_t: int = -10**9           # skrovet knakade senast (hörs i alla avdelningar, också när maskin inget säger)
    COMMANDS = [
        CommandSpec(r"smygmotor|elmotor|smyg", lambda m: SetPropulsion("electric"), "smygmotor"),
        CommandSpec(r"turbin|huvudmaskin|turbindrift", lambda m: SetPropulsion("turbine"), "turbin"),
        CommandSpec(r"starta reaktorn|reaktor start|starta reaktor",
                    lambda m: ReactorOrder("start"), "starta reaktorn"),
        CommandSpec(r"stäng reaktorn|stang reaktorn|ställ av reaktorn|reaktor av",
                    lambda m: ReactorOrder("stop"), "stäng reaktorn"),
        CommandSpec(r"nödblåsning|nodblasning|blås alla tankar|blas alla tankar",
                    lambda m: EmergencyBlow(), "nödblåsning"),
        CommandSpec(r"maskin|maskinrapport|skador|skaderapport|status",
                    lambda m: EngineReport(), "maskin"),
        CommandSpec(r"ventilera|vädra|vadra|ventilation", lambda m: Ventilate(), "ventilera"),
    ]

    def __init__(self, game):
        super().__init__(game)
        self._last_shock = -10**9
        self._last_groan = -10**9
        self._inspect_t: int | None = None     # avdelningarna rapporterar då
        self._inspected_last: tuple | None = None   # förra inspektionens anmärkningar och tid


    # klassvärden för äldre sparfiler
    _was_kn: float | None = None            # den beordrade farten förra sekunden (None: en order har just ändrat den)
    _cut_kn: float | None = None            # farten före skadan eller snabbstoppet som sänkte den, tills kaptenen beordrar en ny

    def _note_cut(self) -> None:
        """Skadorna sänker den beordrade farten till den högsta vi orkar (`OwnShip.update`), och den höjs aldrig av sig själv.
        Ligger vi still, väntar i väntläget eller går mot en råk på kaptenens order är den låga farten hans, inte skadans."""
        from .navigation import NavigationStation
        from .navigation.tasks import Lead, Wait
        own, kn_ = self.own, self.own.state.ordered_speed
        if own.sys.trim.hover or isinstance(self.game.station(NavigationStation).steer, (Lead, Wait)):
            self._cut_kn, self._was_kn = None, kn_
            return
        weak = not own.power or own.turbine_fire or own.sys.health["propulsion"] < 1
        if weak and self._was_kn is not None and kn_ < self._was_kn and abs(kn_ - own.max_speed()) < 0.05:
            self._cut_kn = max(self._cut_kn or 0.0, self._was_kn)
        elif self._cut_kn is not None and kn_ >= self._cut_kn:
            self._cut_kn = None
        self._was_kn = kn_

    def _speed_back(self) -> tuple[str, dict] | None:
        """Farten igen när framdrivningen orkar, om skadan sänkte den och inte kaptenen: båten låg annars kvar i 1,5 knop i timmar. Med ett
        hot i plottet det elmotorn ger, annars turbinen, aldrig så att propellern kaviterar."""
        own, st, k = self.own, self.own.state, self.game.knowledge
        if self._cut_kn is None or st.ordered_speed >= STUCK_KN or st.ordered_astern or own.sys.on_bottom or own.sys.settle or \
                k.hunted(self.now) or not self._hunt_quiet():
            return None
        from .navigation import NavigationStation
        if self.game.station(NavigationStation).vak is not None:
            return None
        turbine = own.power and not own.turbine_fire and not k.threat_held()
        depth = min(st.depth, st.ordered_depth)
        speed = min(int(self._cut_kn), int(own.turbine_max_speed() if turbine else own.max_speed()))
        if not own.surfaced:
            speed = min(speed, int(acoustics.cavitation_speed(depth)))
        if (cap := self._pass_kn()) is not None:
            speed = min(speed, cap)
        if speed < st.ordered_speed + 2:
            return None
        turbine = turbine and own.sys.propulsion != "turbine"
        return ", ".join([*(["turbin"] if turbine else []), f"fart {speed}"]), {"speed": speed, "turbine": turbine, "now": st.ordered_speed}

    def intercept(self, order: Order) -> bool:
        """Nödblåsning utan vatten i båten eller djupfara: fråga en gång (`confirm_once`)."""
        if not isinstance(order, EmergencyBlow) or not self._blow_unneeded():
            return False
        return self.confirm_once("blow", "eng.blow_confirm")

    def _blow_unneeded(self) -> bool:
        s, st = self.own.sys, self.own.state
        danger = s.flooding > 0.5 or s.leak_rate > 0 or s.hull < 0.7 or st.depth > self.own.test_depth() - 20
        return not danger and st.depth > 20

    def will_blow(self) -> bool:
        """Går nödblåsningen om den beordras nu: finns luften, och stannar den inte på frågan i `intercept`? Ändrar ingenting."""
        s = self.own.sys
        return s.hp_air > 0 and not s.blowing and not (
            self.game.orders_are_asked() and self._blow_unneeded() and self.would_ask("blow"))

    def on_order(self, order: Order) -> None:
        own = self.own
        from .navigation.common import SetSpeed
        if isinstance(order, SetPropulsion) or isinstance(order, SetSpeed) and not order.astern:
            self._was_kn = None
            if not (isinstance(order, SetPropulsion) and order.mode == "turbine" or
                    isinstance(order, SetSpeed) and order.speed > own.max_speed()):     # en fart vi inte orkar nekas: den gamla gäller
                self._cut_kn = None
        match order:
            case SetPropulsion(mode="turbine") if own.turbine_fire:
                self.say("eng.refused", {"reason": "det brinner i turbinrummet"})
            case Ventilate():
                st = own.state
                if own.sys.smoke <= 0.0:
                    self.say("eng.refused", {"reason": "luften är ren, ingen ventilation behövs"})
                elif st.depth > PERISCOPE_DEPTH:
                    self.say("eng.refused", {"reason": "vi måste upp på periskopdjup för att ventilera"})
                elif not own.start_ventilation(self.masts_free):
                    self.say("eng.refused", {"reason": "det är is ovanför, masten kommer inte upp"})
                else:
                    self.say("eng.vent.start", {"surface": own.surfaced}, kind="ack")
            case SetPropulsion(mode=mode):
                if not own.set_propulsion(mode):
                    self.say("eng.refused", {"reason": "reaktorn är inte i drift, turbinen kan inte köras"})
                else:
                    self.say("eng.propulsion", {"mode": mode}, kind="ack")
            case ReactorOrder(action="stop"):
                if own.sys.reactor != "online":
                    self.say("eng.refused", {"reason": "reaktorn är redan avställd"})
                else:
                    own.shutdown_reactor()
                    self.say("eng.reactor.stopping", kind="ack")
            case ReactorOrder(action="start"):
                if own.start_reactor(self.now):
                    self.say("eng.reactor.starting", kind="ack")
                else:
                    self.say("eng.refused", {"reason": "reaktorn är redan i drift eller startar"})
            case EmergencyBlow():
                if own.emergency_blow():
                    self.game.bus.publish(OwnSoundMade(self.now, "blow"))
                    self.say("eng.blow", kind="ack", alarm=True)
                else:
                    self.say("eng.refused", {"reason": "högtrycksluften är förbrukad"})
            case EngineReport():
                s = own.sys
                self.say("eng.status", {
                    "reactor": s.reactor, "propulsion": s.propulsion,
                    "max_speed": own.max_speed(), "battery": s.battery,
                    "steam_leak": s.steam_leak, "hull": s.hull, "flooding": s.flooding,
                    "co2": s.co2, "health": dict(s.health), "fire": s.fire, "fire_room": s.fire_room,
                    "smoke": s.smoke})

    # --- avdelningarna ----------------------------------------------------------------
    def room_items(self, at: str) -> list:
        """Maskineriet, lutningen, skrovet och ljuset, så som det märks i rummet."""
        own, s = self.own, self.own.sys
        out: list = []
        if abs(own.pitch) > TILT_FELT_DEG:
            out.append(rooms.sense("tilt.bow" if own.pitch > 0 else "tilt.stern"))
        if self.now - self.groan_t <= GROAN_FELT_S:
            out += [rooms.sense("groan"), rooms.Cue("skrovknak", 0.8)]
        kn_ = own.state.speed
        if at == "maskinrum":           # där syns och hörs maskineriet självt
            out += engine_room.machinery(own, self._hush_now(), self._cavitates())
        elif kn_ >= 1 and s.propulsion == "turbine" and own.power:
            out.append(rooms.sense("turbine", {"fast": kn_ >= TURBINE_LOUD_KN}))
        elif kn_ >= 1 and s.propulsion == "electric":
            out.append(rooms.sense("electric"))
        if not own.power:
            out.append(rooms.sense("dim", {"scram": s.reactor == "scram"}))
        return out

    def _cavitates(self) -> bool:
        st = self.own.state
        return not self.own.surfaced and st.speed > acoustics.cavitation_speed(st.depth, st.prop_astern)

    def _hush_now(self) -> bool:
        from .officer import OfficerStation
        try:
            return self.game.station(OfficerStation).hushed
        except KeyError:
            return False

    # --- systemtavlan ---------------------------------------------------------------
    def system_items(self) -> list:
        own, s = self.own, self.own.sys
        items: list = []
        g = lambda label, text, state=OK, level=None, panel="MASKIN": \
            items.append(Gauge(panel, label, text, state, level))

        reactor_state = {"online": OK, "starting": WARN, "off": OFF, "scram": DANGER}[s.reactor]
        txt = REACTOR_LABEL[s.reactor]
        if s.reactor == "starting":
            txt += f", klar om {max(0, s.reactor_ready_t - self.now) // 60 + 1} min"
        if s.steam_leak:
            txt += ", ångläcka"
            reactor_state = max(reactor_state, WARN, key=SEVERITY.get)
        g("Reaktor", txt, reactor_state)
        prop = "turbin" if s.propulsion == "turbine" else "elmotor (smyg)"
        g("Framdrivning", f"{prop}, högst {kn(own.max_speed())} kn",
          WARN if own.max_speed() <= 0 else INFO)
        g("Batteri", _pct(s.battery), DANGER if s.battery <= 0.1 else
          WARN if s.battery < 0.3 else OK, s.battery)
        g("Tryckluft", "full" if s.hp_air >= 1 else "förbrukad" if s.hp_air <= 0
          else _pct(s.hp_air), WARN if s.hp_air <= 0 else OK, s.hp_air)
        g("Skrov", _pct(s.hull), DANGER if s.hull < 0.5 else WARN if s.hull < 0.9 else OK,
          s.hull)
        if s.flooding > 0.5 or s.leak_rate > 0:
            txt = f"{s.flooding:.0f} ton ombord"
            if s.leak_rate > 0:
                txt += ", läcker"
            g("Vatten", txt, DANGER if s.flooding > TRIM_RESERVE_T else WARN,
              min(1.0, s.flooding / FLOOD_LOSS_T))
        else:
            g("Vatten", "torrt")
        g("Koldioxid", f"{nm(s.co2)} %", DANGER if s.co2 > 3 else WARN if s.co2 > 0.8 else OK)
        if s.fire:
            g("Brand", f"i {FIRE_ROOM[s.fire_room]}", DANGER)
        if s.smoke > 0.0:
            txt = _smoke_word(s.smoke) + (", ventilerar" if s.ventilating else "")
            g("Rök", txt, DANGER if s.smoke >= 0.7 else WARN if s.smoke >= 0.15 else INFO,
              s.smoke)
        if s.blowing:
            g("Nödblåsning", "pågår", WARN)
        dmg = s.dmg
        if dmg.leaks:
            g("Läckor", " · ".join(f"{ROMAN[lk.compartment - 1]} {nm(lk.rate(own.state.depth))}" for lk in dmg.leaks)
              + " t/min", DANGER if s.leak_rate > 1.0 else WARN)
        g("Länspumpar", ("går" if dmg.bilge_on and s.flooding > 0.05 else "på" if dmg.bilge_on else "stoppade")
          + f", {nm(bilge_capacity(own.state.depth))} t/min här", WARN if not dmg.bilge_on and s.flooding > 0.5
          else INFO if dmg.bilge_on and s.flooding > 0.05 else OK)
        if dmg.closed:
            g("Skotten", "stängda" + (", utrymd: " + ", ".join(ORDINAL[n] for n in sorted(dmg.evacuated))
                                      if dmg.evacuated else ""), DANGER if dmg.evacuated else WARN)
        if own.test_depth() < TEST_DEPTH:
            g("Provdjup", f"{own.test_depth():.0f} m (skrovet)", WARN)

        repairing = s.dmg.repair
        for c in COMPONENTS:
            h = s.health[c]
            txt = health_word(h) + ((", lagas tyst" if s.dmg.repair_quiet else ", lagas") if c == repairing else "")
            if s.dmg.cap.get(c, 1.0) < 1.0 and h >= s.dmg.cap[c] - 1e-9:
                txt += ", mer går inte till sjöss"
            elif COMPONENT_COMPARTMENT[c] in s.dmg.evacuated:
                txt += ", under vatten"
            g(COMPONENT_NAME[c], txt, health_state(h), h if h < 1.0 else None, panel="SKADOR")

        for n, name, state, note in self._compartments():
            items.append(Compartment(n, name, state, note, s.dmg.water[n] / CAP_T[n]))
        items.append(Flooding(s.flooding, FLOOD_LOSS_T, s.leak_rate > 0, s.dmg.closed))
        return items

    def _compartments(self) -> list[tuple[int, str, str, str]]:
        """Avdelningarnas läge ur egna instrument: (nummer, namn, tillstånd, anmärkning)."""
        s = self.own.sys
        notes: dict[int, list[tuple[str, str]]] = {n: [] for n, _ in COMPARTMENTS}
        for c in COMPONENTS:
            if s.health[c] < 1.0:
                notes[COMPONENT_COMPARTMENT[c]].append((health_state(s.health[c]), "skada"))
        dmg = s.dmg
        for leak in dmg.leaks:
            notes[leak.compartment].append((WARN, "läcka"))
        for n, w in dmg.water.items():
            if n in dmg.evacuated:
                notes[n].append((DANGER, "utrymd"))
            elif w >= 0.5:
                notes[n].append((DANGER if w > 0.25 * CAP_T[n] else WARN, "vatten"))
        if s.reactor == "scram":
            notes[5].append((DANGER, "snabbstopp"))
        elif s.reactor == "off":
            notes[5].append((OFF, "avställd"))
        elif s.reactor == "starting":
            notes[5].append((WARN, "startar"))
        if s.steam_leak:
            notes[5].append((WARN, "ångläcka"))
        if s.fire:
            notes[s.fire_room].append((DANGER, "BRAND"))
        if not own_turbine_fire(s) and (s.propulsion == "electric" or s.reactor != "online"):
            notes[6].append((OFF, "stoppad"))
        if s.battery < 0.3:
            notes[2].append((WARN, "lågt"))
        if s.smoke >= SMOKE_LEVELS[0]:              # röken sprider sig i hela båten
            for n in notes:
                notes[n].append((DANGER if s.smoke >= 0.7 else WARN, "rök"))
        out = []
        for n, name in COMPARTMENTS:
            state, note = max(notes[n], key=lambda x: SEVERITY[x[0]], default=(OK, ""))
            out.append((n, name, state, note))
        return out

    def idle_proposals(self) -> list[Proposal]:
        s, st = self.own.sys, self.own.state
        out = []
        if s.flooding > TRIM_RESERVE_T and st.depth > 20 and not s.blowing and s.hp_air > 0:
            out.append(Proposal(1, "idle_blow", "eng.suggest.blow", "nödblåsning",
                                {"flooding": s.flooding}, cooldown=120, level=Level.SAVE))
        torpedo = self.game.knowledge.torpedo_alarm(self.now, window=TORPEDO_SPEED_S)
        if (cav := self._cavitation_advice()) is not None and not torpedo:
            order, data = cav
            out.append(Proposal(1, "idle_cavitation", "eng.suggest.cavitation", order, data,
                                cooldown=600, level=self._noise_level()))
        if s.reactor in ("scram", "off") and s.battery < 0.5:
            out.append(Proposal(1, "idle_restart", "eng.suggest.restart", "starta reaktorn",
                                level=Level.SAVE if s.reactor == "scram" else Level.ROUTINE))
        hunted = self.game.knowledge.hunted(self.now)
        if not hunted and s.propulsion == "turbine" and not s.on_bottom and \
                not self.own.surfaced and self.game.knowledge.threat_held() and self._hunt_quiet():
            out.append(Proposal(2, "idle_creep", "eng.suggest.creep", "smygmotor", level=self.precaution()))
        return out

    def _cavitation_advice(self) -> tuple[str, dict] | None:
        """Vi kaviterar under vattnet: order och data för en fart som inte gör det. Inte medan
        maskinen slår om (bromsningen river vattnet, det går över)."""
        st = self.own.state
        if self.own.surfaced or st.reversing:
            return None
        limit = acoustics.cavitation_speed(st.depth, st.astern)
        if st.speed <= limit or st.speed <= limit + CAVITATION_SLACK_KN and not self._cavitates_steadily():
            return None
        if st.astern:
            safe = max(1, int(acoustics.cavitation_speed(st.depth, True)))
            return f"back {safe}", {"speed": safe, "astern": True}
        # på väg upp: farten som inte kaviterar där vi ska vara (sundet: fart 12 på väg till 90 m,
        # där gränsen är 9,6)
        safe = max(3.0, int(acoustics.cavitation_speed(min(st.depth, st.ordered_depth))))
        return f"fart {safe}", {"speed": safe}

    def _cavitates_steadily(self) -> bool:
        """Kaviterar vi på djupet och i farten vi beordrat? Då går det inte över av sig självt, hur lite det än är: 9 knop på 70 m, där gränsen
        är 8,8, smattrade i tolv minuter under bomberna utan ett ord (clyde krig frö 1)."""
        st = self.own.state
        return not st.astern and abs(st.depth - st.ordered_depth) <= STEADY_M and st.ordered_speed > acoustics.cavitation_speed(st.ordered_depth)

    def _cavitation_follows(self) -> str:
        """Farten vi följde räknades för ett annat djup: på det beordrade djupet kaviterar den, så den står inte fast
        (ett grundråd eller kaptenen tog oss uppåt ur jaktens råd)."""
        st = self.own.state
        return ANY if st.ordered_speed > acoustics.cavitation_speed(st.ordered_depth) else ""

    def order_in_force(self, order: Order) -> bool | None:
        """`starta reaktorn` gäller inte längre när reaktorn snabbstoppat igen efter ordern (förlusterna i
        världspatrullen, 2026-12-20: ett andra snabbstopp under uppstarten, och maskin föreslog aldrig omstart igen,
        för ordern stod kvar; båten smög på batteriet i 6 h tills en eskort hittade den)."""
        if isinstance(order, ReactorOrder) and order.action == "start":
            return self.own.sys.reactor in ("starting", "online")
        return None

    def vetoes(self, order: str) -> bool:
        """Smygmotor föreslås inte när de har oss: maskin uppdateras före sonar, och förslaget som
        gjordes samma sekund som jakten började kom efter 'de har troligen kontakt med oss' (jagad
        frö 41: smygmotor, och 8 s senare turbin och sprint). Sonars tysta undanmanöver för en torped
        nära har fler delar och släpps igenom. Turbin föreslås inte när reaktorn inte är i drift."""
        if not self.own.power and any(p.strip().lower() == "turbin" for p in split_orders(order)):
            return True     # reaktorn är inte i drift (snabbstopp efter förslaget: jagad frö 61)
        return order.strip().lower() == "smygmotor" and self.game.knowledge.hunted(self.now)

    def _hunt_quiet(self) -> bool:
        """Har jakten varit tyst länge nog för att smyga igen? (Jakttecknen kommer och går; utan
        väntan föreslog maskin turbin och 36 s senare smygmotor.)"""
        if self.game.knowledge.hunted(self.now):
            self._hunted_t = self.now
        return self.now - getattr(self, "_hunted_t", -10**9) >= CREEP_AFTER_HUNT_S

    def sprint(self, lift: bool = False, depth: float | None = None) -> dict | None:
        """Upptäckta: djupt och så fort det går utan kavitation. None om vi redan gör det.
        lift: vi ligger på botten och de bombar oss där: lätta och gå. depth: djupet är redan valt (sonars), räkna bara
        farten där. Data: farten, djupet, och om vi redan är beordrade till ett som duger (`depth_ok`)."""
        own, s, st = self.own, self.own.sys, self.own.state
        if own.surfaced and self.game.knowledge.followed(self.now):
            return None                 # de följer oss i ytläge utan att skjuta
        if (s.on_bottom or s.settle) and not lift or not own.power and not lift:
            return None
        from .navigation import NavigationStation
        try:
            lim = self.game.station(NavigationStation).depth_limit()
        except KeyError:
            lim = None
        lim = self.hull_depth() if lim is None else min(lim, self.hull_depth())    # skrovets skador
        given = depth is not None
        depth = min(depth if given else SPRINT_DEPTH, lim)
        if depth < SPRINT_MIN_DEPTH:
            return None
        depth_ok = not given and depth - 40 <= st.ordered_depth <= max(min(SPRINT_DEEPEST, lim), depth)
        if depth_ok:
            depth = st.ordered_depth            # djupare duger: farten räknas där vi ska vara
        if not own.power:
            # reaktorn stoppad, på botten och bombade: lätta ändå och smyg bort på elmotorn (krig frö 4:
            # snabbstopp av tryckvågen, och vi låg kvar på botten i 20 min tills de sänkte oss)
            speed = min(int(acoustics.cavitation_speed(depth)) - 1, int(own.max_speed()))
            return {"speed": speed, "depth": depth, "depth_ok": depth_ok, "electric": True} if speed >= 2 else None
        # inte fortare än turbinen orkar med skadorna (krig-kort frö 20: fart 11, högsta 9,8)
        speed = min(int(acoustics.cavitation_speed(depth)) - 1, int(own.turbine_max_speed()))
        cap = self._pass_kn()                   # i ett bevakat pass: under farten som hörs långt
        if cap is not None:
            speed = min(speed, cap)
        if speed <= 6:
            return None
        # redan djupt och fort på turbinen: ett par knop till på ett nytt djup är inget nytt förslag
        # (krig-kort: sprint åtta gånger på 90 min, varje gång sonars undanmanöver bytte djup)
        if s.propulsion == "turbine" and st.ordered_speed >= min(speed - 1, SPRINT_RUNNING_KN) and (depth_ok or given) and \
                (cap is None or st.ordered_speed <= cap):
            return None
        return {"speed": speed, "depth": depth, "depth_ok": depth_ok}

    def slip_away(self, depth: float) -> dict | None:
        """Bombade i smygfart eller stilla där språnget inte går (`sprint`, grunt vatten): från platsen så fort det går utan
        kavitation på djupet. Clyde: båten låg kvar i 3 knop i fem minuter medan laddningarna föll. None om det inte ger något."""
        own, s, st = self.own, self.own.sys, self.own.state
        if s.on_bottom or s.settle or own.surfaced or not own.power or s.dmg.planes_jam:
            return None
        speed = min(int(acoustics.cavitation_speed(depth)) - 1, int(own.turbine_max_speed()))
        if (cap := self._pass_kn()) is not None:
            speed = min(speed, cap)             # i ett bevakat pass: aldrig så fort att det hörs långt (som `sprint`)
        return {"speed": speed, "depth": depth, "depth_ok": True} if speed >= max(SLIP_MIN_KN, st.ordered_speed + 2) else None

    def _pass_kn(self) -> int | None:
        from .passage import PassageStation
        try:
            return self.game.station(PassageStation).run_kn()
        except KeyError:
            return None

    def _lift_order(self) -> tuple[str, dict] | None:
        """Bombade på botten: lätta och gå (det samlade rådet i övrigt är vakthavandes, `stations/evasion.py`)."""
        if (d := self.sprint(lift=True) or self._shallow_lift()) is None:
            return None
        parts = [] if d["depth_ok"] else [f"djup {d['depth']:.0f}"]
        return ", ".join([*parts, *([] if d.get("electric") else ["turbin"]), f"fart {d['speed']}"]), d

    def _shallow_lift(self) -> dict | None:
        """`sprint` från botten när vattnet är för grunt för språnget (Clyde, 100 m): lätta till djupet kortet tillåter, så fort det går utan
        kavitation. Förut teg maskin där, och båten låg kvar under bomberna. Inte där djupet blir så litet att vakthavande säger nej (`HUNTED_UP_DEPTH`)."""
        from .navigation import NavigationStation
        from .officer import HUNTED_UP_DEPTH
        lim = self.game.station(NavigationStation).depth_limit()
        depth = self.hull_depth() if lim is None else min(lim, self.hull_depth())
        if not self.in_world or not HUNTED_UP_DEPTH < depth < SPRINT_MIN_DEPTH or self.own.sys.dmg.planes_jam:
            return None
        speed = min(int(acoustics.cavitation_speed(depth)) - 1, int(self.own.turbine_max_speed() if self.own.power else self.own.max_speed()))
        if self.own.power and (cap := self._pass_kn()) is not None:
            speed = min(speed, cap)
        least = SLIP_MIN_KN if self.own.power else 2
        return {"speed": speed, "depth": depth, "depth_ok": False, **({} if self.own.power else {"electric": True})} if speed >= least else None

    def concerns(self) -> list[Concern]:
        out = super().concerns()
        if self.now - self.damage_last_t <= HOLD_S:
            out.append(Concern(Level.ESCAPE, "damage", self.damage_last_t))
        return out

    def _noise_level(self) -> Level:
        """Kavitationen hörs långt: undkomma när någon kan lyssna, annars bara tystare för oss själva."""
        k = self.game.knowledge
        return Level.ESCAPE if k.hunted(self.now) else self.precaution() if k.threat_held() else Level.LEARN

    def _smoke_advice(self) -> None:
        own, s = self.own, self.own.sys
        if s.smoke < 0.15 or s.fire or s.ventilating:
            return
        alarm = s.smoke >= 0.7
        if own.state.depth <= PERISCOPE_DEPTH and self.masts_free:
            self.suggest("vent", "eng.suggest.vent", {"smoke": s.smoke}, order="ventilera",
                         cooldown=120, alarm=alarm, level=Level.SAVE)
            return
        from .navigation import NavigationStation
        try:
            nav = self.game.station(NavigationStation)
        except KeyError:
            return
        if nav.vak is not None or own.state.ordered_depth <= PERISCOPE_DEPTH:
            return          # redan på väg till en öppning eller upp: ventilera där uppe
        sug = self.game.active_suggestion()
        if sug is not None and any(p in ("ytläge", "periskopdjup") for p in split_orders(sug[0])):
            return          # navigatören har just föreslagit upp genom öppningen vi står under (arktis-kort
                            # frö 3: maskins "gå till öppning 4" skrev över det, och vi letade vidare i röken)
        o = nav.best_opening() if nav.under_ice() else None
        if o is not None:
            self.suggest("vent_vak", "eng.suggest.vent_vak", {"smoke": s.smoke, **nav.opening_data(o)},
                         order="vak", cooldown=600, alarm=alarm, quality=o.quality(self.now), level=Level.SAVE)
        elif nav.under_ice() and self.now - self._suggested.get("vent_vak", -10**9) > SMOKE_SEARCH_AFTER_VAK_S:
            # (inte strax efter att vi föreslog en öppning: den har bara blivit lite osäkrare sedan dess)
            self.suggest("smoke_search", "eng.smoke_no_opening", {"smoke": s.smoke},
                         order="fart 5, djup 60", cooldown=900, alarm=alarm, level=Level.SAVE)

    def _charge_felt(self, type: str, data: dict) -> None:
        """Det maskin känner av sjunkbomberna (KV2): skador eller en kraftig tryckväg är en skarp
        laddning nära, säkert; små smällar nära är signalladdningar (gott omdöme: man hör skillnad på
        ett kilo och hundrafemtio); en avlägsen detonation är skarp men inte nära oss."""
        damage = False
        if type == "damage" and data.get("cause") == "charge":
            felt, damage = (True, Quality.SAKER, True), True
        elif type == "shock":
            if data.get("practice"):
                felt = (False, Quality.GOD, data.get("strength") == "kraftig")
            elif data.get("strength") == "kraftig":
                felt = (True, Quality.SAKER, True)
            else:
                felt = (True, Quality.GOD, False)
        else:
            return
        self.game.bus.publish(ChargeHeard(self.now, *felt, "maskin", damage=damage))

    def _after_alert(self, type: str, data: dict) -> None:
        """Det som följer ett larm, sagt eller samlat: maskin känner laddningen, avdelningarna inspekteras."""
        self._charge_felt(type, data)
        hard = type == "shock" and data.get("strength") == "kraftig" and not data.get("practice")
        if (type in INSPECT_ALERTS or hard) and self._inspect_t is None:
            self._inspect_t = self.now + INSPECT_AFTER_S

    def _say_damage_batch(self) -> None:
        """Skadorna efter seriens första på en rad: den svåraste graden, avdelningarna, komponenterna, läckan."""
        batch, self._damage_batch = self._damage_batch, ()
        self.damage_more_t = self.now
        self.damage_more_ts = (*self.damage_more_ts, self.now)[-DAMAGE_MORE_N:]
        comps: list[str] = []
        for d in batch:
            comps += [c for c in d["components"] if c not in comps]
        nos = sorted({d["compartment"] for d in batch if d.get("compartment")})
        severe = any(d["severity"] == "svåra" for d in batch)
        self.say("damage.more", {"severity": "svåra" if severe else "lätta", "components": comps,
                                 "compartments": nos, "leak": any(d.get("leak") for d in batch),
                                 "count": len(batch)}, kind="info", alarm=True)

    def update(self) -> None:
        own, s = self.own, self.own.sys
        while s.alerts:
            type, data = s.alerts.pop(0)
            if type == "shock":
                if self.now - self._last_shock < 15:
                    continue
                self._last_shock = self.now
            if type == "hull.groan":
                self.groan_t = self.now
                # knaket hörs alltid ombord; maskin säger det bara när någon kan lyssna
                if not self.game.knowledge.hunted(self.now) or \
                        self.now - self._last_groan < GROAN_SAY_S:
                    continue
                self._last_groan = self.now
            if type == "damage" and data.get("cause") == "charge":
                last, self.damage_last_t = self.damage_last_t, self.now
                if self.now - last <= DAMAGE_SERIES_S:
                    self._damage_batch = (*self._damage_batch, data)    # samma serie (anfallet pågår): sägs tillsammans efteråt
                    self._after_alert(type, data)
                    continue
                self.damage_series_t = self.now
            alarm = type in ("reactor.scram", "damage", "collision", "trawl.caught", "surfaced", "broach", "ice.collision", "ice.bump",
                             "bottom.collision", "bottom.touch", "bottom.pressed", "net.caught",
                             "fire") or (type == "smoke" and data["level"] >= 0.7) or \
                (type == "battery" and data["level"] <= 0.1)
            self.say(type, data, kind="info", alarm=alarm)
            if type == "hull.clatter":              # plottets blyerts och sonarvyns marginal
                self.game.bus.publish(OwnSoundMade(self.now, "clatter"))
            if type == "collision":
                self.game.bus.publish(OwnSoundMade(self.now, "collision"))
            self._after_alert(type, data)
        if self._damage_batch and self.now - self.damage_series_t >= DAMAGE_MERGE_S and self.now - self.damage_more_t >= \
                (DAMAGE_MERGE_S if any(d["severity"] == "svåra" or d.get("leak") for d in self._damage_batch) else DAMAGE_MORE_S) and \
                (len(self.damage_more_ts) < DAMAGE_MORE_N or self.now - self.damage_more_ts[0] >= DAMAGE_MORE_PER_S):
            self._say_damage_batch()
        if self._inspect_t is not None and self.now >= self._inspect_t:
            self._inspect_t = None
            remarks = [(n, note) for n, _, state, note in self._compartments()
                       if state in (WARN, DANGER)]
            found = (remarks, s.leak_rate > 0)
            if remarks and self._inspected_last is not None and found == self._inspected_last[0] and \
                    self.now - self._inspected_last[1] <= INSPECT_SAME_S:
                self.say("eng.inspected.same", {})
            else:
                self.say("eng.inspected", {"remarks": remarks, "leak": s.leak_rate > 0})
            self._inspected_last = (found, self.now)

        self._note_cut()
        for m in self.game.crew.values():           # röken påverkar alla ombord
            m.traits["smoke"] = s.smoke
        self._smoke_advice()

        st = own.state
        # i ytläge hörs vi ändå som ett ytfartyg: kavitationen spelar ingen roll; med en torped
        # i vattnet är farten viktigare än ljudet
        torpedo = self.game.knowledge.torpedo_alarm(self.now, window=TORPEDO_SPEED_S)
        if (cav := self._cavitation_advice()) is not None and not torpedo:
            order, data = cav
            if not self.suggest("cavitation", "eng.suggest.cavitation", data, order=order, cooldown=600,
                                level=self._noise_level(), follows=self._cavitation_follows()) and \
                    self.waits is not None and st.ordered_depth > st.depth + 10 and \
                    self.now - self._cavitating_said >= CAVITATING_SAY_S:
                self._cavitating_said = self.now        # rådet väntar, inte varningen
                self.say("eng.cavitating", {"depth": st.ordered_depth})
        if s.reactor in ("scram", "off") and (s.battery < 0.5 or s.reactor == "scram"):
            self.suggest("restart", "eng.suggest.restart", order="starta reaktorn",
                         cooldown=900 if s.reactor == "scram" else 1800,
                         level=Level.SAVE if s.reactor == "scram" else Level.ROUTINE)
        if s.flooding > TRIM_RESERVE_T and st.depth > 20 and not s.blowing and s.hp_air > 0:
            self.suggest("blow", "eng.suggest.blow", {"flooding": s.flooding},
                         order="nödblåsning", cooldown=120, alarm=True, level=Level.SAVE)
        hunted = self.game.knowledge.hunted(self.now)
        if hunted:
            self._hunted_t = self.now
        if self.game.knowledge.torpedo_alarm(self.now) or self.game.knowledge.doors_t >= self.now - 60:
            pass                            # torped i vattnet: sonars undanmanöver gäller
        elif hunted and (s.on_bottom or s.settle and self.in_world) and self.game.knowledge.charged_close(self.now, 120) and \
                (p := self._lift_order()) is not None:
            order, data = p
            self.suggest("lift", "eng.suggest.lift", data, order=order, cooldown=300, alarm=True, level=Level.ESCAPE)
        # i ytläge syns vi ändå: smygmotorn hjälper inte
        elif not hunted and s.propulsion == "turbine" and not s.on_bottom and \
                not own.surfaced and self.game.knowledge.tracks and \
                self.game.knowledge.threat_held() and self._hunt_quiet():
            self.suggest("creep", "eng.suggest.creep", order="smygmotor", cooldown=3600, level=self.precaution())
        elif (p := self._speed_back()) is not None:
            order, data = p
            self.suggest("speed_back", "eng.suggest.speed_back", data, order=order, cooldown=1200, level=Level.MISSION)
