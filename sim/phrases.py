"""Frasbok: gör strukturerade rapporter till muntlig svenska.

Varje meddelandetyp har en funktion data -> text. Rendering sker vid
leverans, efter rapportfiltren, så att ändrad data (trötthet, sabotage)
alltid formuleras korrekt. Framtida röster och personligheter kan byta
ut eller variera fraserna här utan att stationerna ändras.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from . import russian
from .fmt import fmt_course, kn, nm
from .geo import angle_diff
from .reports import Quality, Report

Data = dict[str, Any]
Phrase = Callable[[Data], str]


# --- hjälp ------------------------------------------------------------------
def solution_sentence(sol: Data) -> str:
    """Plottlagets lösning i ord. Säger inte mer än datan bär."""
    q = Quality(sol["quality"])
    if q >= Quality.GOD:
        rng = f"avstånd {nm(sol['range_nm'])} sjömil"
    elif sol["range_sigma"] >= sol["range_nm"]:
        # (förut "cirka 24,6 sjömil, någonstans mellan 0,2 och 53,2": siffror datan inte bär)
        rng = "avståndet kan vi inte säga ännu"
    else:
        lo = max(0.2, sol["range_nm"] - 1.5 * sol["range_sigma"])
        hi = sol["range_nm"] + 1.5 * sol["range_sigma"]
        rng = f"avstånd cirka {nm(sol['range_nm'])} sjömil, någonstans mellan {nm(lo)} och {nm(hi)}"
    if sol["course_sigma"] > 40 or sol["speed_sigma"] > 8:
        motion = "kurs och fart kan vi inte säga ännu"
    elif q >= Quality.GOD:
        motion = f"kurs {fmt_course(sol['course'])}, fart {kn(round(sol['speed']))} knop"
    else:
        motion = (f"kurs cirka {fmt_course(round(sol['course'] / 5) * 5)}, "
                  f"fart cirka {kn(round(sol['speed']))} knop")
    return f"bäring {fmt_course(sol['bearing'])}, {rng}, {motion}."


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _basis(sol: Data) -> str:
    return f"({sol['n_obs']} bäringar under {sol['span_s'] // 60} min.)"














# --- plott ----------------------------------------------------------------------
def _improved(d: Data) -> str:
    sol = d["solution"]
    return (f"Kapten, plottet. Lösningen på {d['designation']} är nu "
            f"{Quality(sol['quality']).label}. {_cap(solution_sentence(sol))}")


def _suggest(d: Data) -> str:
    q = Quality(d["quality"]).label
    if d["first"]:
        return (f"Kapten, plottet. Lösningen på {d['designation']} är {q}, på rak kurs "
                f"får vi inget avstånd. Föreslår kursändring till {fmt_course(d['course'])}.")
    return (f"Kapten, plottet. Lösningen på {d['designation']} är fortfarande {q}. "
            f"Ett nytt ben skulle hjälpa. Föreslår kurs {fmt_course(d['course'])}.")


def _solution(d: Data) -> str:
    sol = d["solution"]
    if Quality(sol["quality"]) == Quality.DALIG:
        need = {"turn": " Vi behöver ett kursbyte för att få avstånd.",
                "time": " Vi behöver mer tid på det här benet."}.get(d.get("need"), "")
        return (f"{d['designation']}: lösningen är dålig. Bästa gissning: "
                f"{solution_sentence(sol)}{need} {_basis(sol)}")
    return (f"{d['designation']}: {_cap(solution_sentence(sol))} "
            f"Kvalitet {Quality(sol['quality']).label}. {_basis(sol)}")


def _table_summary(d: Data) -> str:
    sol = d.get("solution")
    if sol is None:
        return f"{d['designation']}: {d['n']} bäringar, ingen lösning ännu."
    return (f"{d['designation']}: {d['n']} bäringar. Uppskattning: {solution_sentence(sol)} "
            f"Kvalitet {Quality(sol['quality']).label}, avvikelse {nm(sol['rms_residual'])}° rms.")


PHRASES: dict[str, Phrase] = {
    # allmänt
    "order.unknown": lambda d: f"Kapten, {d['reason']}." if d.get("reason") else "Kapten?",
    "system.help": lambda d: d["text"],
    "order.executing": lambda d: f"Verkställer: {d['what']}.",
    "order.no_suggestion": lambda d: "Det finns inget förslag att verkställa, kapten.",
    "order.did_you_mean": lambda d: f"Kapten? Menade ni \"{d['order']}\"?",
    "order.declined": lambda d: "Uppfattat, vi avvaktar.",
    "off.confirm_quit": lambda d: "Kapten, ska vi avbryta uppdraget? Svara ja för att bekräfta.",
    "order.suggestion_repeat": lambda d: f"Senaste förslaget: {d['text']}",
    "order.suggestion_dropped": lambda d: f"Förslaget gäller inte längre: {d['what']}.",
    "system.text": lambda d: d["text"],
    # plott
    "plot.improved": _improved,
    "plot.suggest": _suggest,
    "plot.solution": _solution,
    "plot.maneuver": lambda d: f"Kapten, plottet! {d['designation']} har troligen ändrat kurs eller "
    f"fart, bäringarna stämmer inte längre. "
    + ("Lösningen vi nyss gav gäller inte, vi börjar om." if d.get("recall") else "Vi börjar om lösningen."),
    "plot.few_bearings": lambda d: f"För få bäringar på {d['designation']} ännu, kapten.",
    "plot.no_contacts": lambda d: "Vi har inga kontakter, kapten.",
    "plot.which": lambda d: "Vilken kontakt, kapten? " + ", ".join(d["options"]) + ".",
    "plot.unknown_contact": lambda d: f"Ingen kontakt betecknad {d['designation']}, kapten.",
    "plot.no_bearings": lambda d: f"Inga bäringar loggade på {d['designation']}.",
    "plot.table": _table_summary,
}


# --- plott på ryska (tal) ------------------------------------------------------
def ru_solution(sol: Data) -> str:
    """Plottlagets lösning på ryska. Säger lika mycket som den svenska, inte mer."""
    R = russian
    q = Quality(sol["quality"])
    if q >= Quality.GOD:
        rng = f"дистанция {R.dec(sol['range_nm'], R.MILE)}"
    elif sol["range_sigma"] >= sol["range_nm"]:
        rng = "дистанцию пока определить не можем"
    else:
        lo = max(0.2, sol["range_nm"] - 1.5 * sol["range_sigma"])
        hi = sol["range_nm"] + 1.5 * sol["range_sigma"]
        rng = (f"дистанция около {R.dec(sol['range_nm'], R.MILE, "gen")}, "
               f"где-то от {R.dec(lo, R.MILE, "gen")} до {R.dec(hi, R.MILE, "gen")}")
    if sol["course_sigma"] > 40 or sol["speed_sigma"] > 8:
        motion = "курс и скорость пока определить не можем"
    elif q >= Quality.GOD:
        motion = f"курс {R.course(sol['course'])}, скорость {R.count(sol['speed'], R.KNOT)}"
    else:
        motion = (f"курс около {R.course(round(sol['course'] / 5) * 5)}, "
                  f"скорость около {R.count(sol['speed'], R.KNOT, "gen")}")
    return f"пеленг {R.course(sol['bearing'])}, {rng}, {motion}."


def _ru_plot(d: Data) -> str:
    return f"{russian.CAPTAIN}, планшет"


RU_PLOT: dict[str, Phrase] = {
    "plot.improved": lambda d: f"{_ru_plot(d)}. Решение по {russian.contact(d['designation'], True)} "
    f"теперь {russian.QUALITY_RU[d['solution']['quality']]}. {_cap(ru_solution(d['solution']))}",
    "plot.suggest": lambda d: (
        f"{_ru_plot(d)}. Решение по {russian.contact(d['designation'], True)} "
        f"{russian.QUALITY_RU[d['quality']]}, на прямом курсе дистанцию не получим. "
        f"Предлагаю отворот на курс {russian.course(d['course'])}." if d["first"] else
        f"{_ru_plot(d)}. Решение по {russian.contact(d['designation'], True)} всё ещё "
        f"{russian.QUALITY_RU[d['quality']]}. Нужен новый галс. "
        f"Предлагаю курс {russian.course(d['course'])}."),
    "plot.solution": lambda d: f"{_cap(russian.contact(d['designation']))}: "
    f"{ru_solution(d['solution'])} Решение {russian.QUALITY_RU[d['solution']['quality']]}.",
    "plot.maneuver": lambda d: f"{_ru_plot(d)}! {_cap(russian.contact(d['designation']))}, видимо, "
    "изменила курс или скорость, пеленги больше не сходятся. "
    + ("Прежнее решение недействительно, начинаем заново." if d.get("recall") else "Начинаем решение заново."),
    "plot.few_bearings": lambda d: f"Мало пеленгов на {russian.contact(d['designation'])}, "
    "товарищ командир.",
    "plot.no_contacts": lambda d: "Контактов нет, товарищ командир.",
    "order.no_suggestion": lambda d: "Предложений нет, товарищ командир.",
    "order.did_you_mean": lambda d: "Товарищ командир? Не понял приказ.",
    "order.declined": lambda d: "Есть, ждём.",
    "off.confirm_quit": lambda d: "Товарищ командир, прервать задание?",
    "order.unknown": lambda d: "Товарищ командир, не понял." if d.get("reason")
    else "Товарищ командир?",
    "plot.which": lambda d: "Какая цель, товарищ командир? "
    + ", ".join(russian.contact(o) for o in d["options"]) + ".",
    "plot.unknown_contact": lambda d: "Такой цели нет, товарищ командир.",
    "plot.no_bearings": lambda d: f"Пеленгов на {russian.contact(d['designation'])} нет.",
}

# Rapporter som aldrig läses upp (systemrader och tabeller, se ui/audio.py): de behöver ingen
# rysk fras. Allt annat ska ha en (tests/test_russian.py).
NO_SPEECH = frozenset({"system.help", "system.text", "order.executing", "order.suggestion_repeat",
                       "order.suggestion_dropped",
                       "plot.table"})


def register(phrases: dict[str, Phrase]) -> None:
    """Stationer registrerar sina egna fraser."""
    PHRASES.update(phrases)


# Ryskt tal: samma rapport på ryska (kyrilliskt), bara för den ryska rösten.
RU_PHRASES: dict[str, Phrase] = dict(RU_PLOT)


def register_ru(phrases: dict[str, Phrase]) -> None:
    """Stationer registrerar sina ryska talfraser (sim/russian.py har hjälpen)."""
    RU_PHRASES.update(phrases)


def _plot_rows(d: Data, clock: Callable[[int], str]) -> list[list[str]]:
    rows = []
    for r in d["rows"]:
        row = [clock(r["t"]), fmt_course(r["bearing"]), fmt_course(r["own_course"])]
        if r.get("predicted") is not None:
            dev = angle_diff(r["bearing"], r["predicted"])
            row += [fmt_course(r["predicted"]), f"{dev:+.1f}°".replace(".", ",")]
        else:
            row += ["–", "–"]
        rows.append(row)
    return rows


# Talets rang (`Report.rank`): 2 larm och förslag, 1 viktigt, 0 rutin, som bara läses upp med "tal allt".
# Gränssnittet väljer efter talnivån (`ui/audio.py`); rangen följer med rapporten över nätet.
ROUTINE_KINDS = frozenset({"done"})
ROUTINE_TYPES = frozenset({
    "sonar.bearing", "sonar.regained", "sonar.regained.many", "sonar.ambient", "sonar.layer.moved",
    "sonar.ping.slow", "sonar.convoy.count", "sonar.animal", "sonar.animal.classified", "sonar.animal.gone",
    "off.esm.same", "off.hush.end", "trim.done", "trim.auto", "nav.current",
    "nav.fairway.leg", "light.dawn", "light.sunrise", "light.sunrise_soon", "dc.remanned", "dc.bulkheads_open",
    "plot.convoy.turn"})
NOT_ROUTINE_TYPES = frozenset({"bridge.shut", "train.step.done"})     # "done" som ska höras


def speech_rank(r: Report) -> int:
    """Hur viktig repliken är att höra: 2 larm och förslag, 1 viktigt, 0 rutin (ROUTINE_*, eller `data["routine"]`
    när stationen vet att just den här är rutin: plottets bättre lösning som inte är säker, klassningens mellansteg)."""
    if r.alarm or r.kind == "suggest":
        return 2
    if r.data.get("routine"):
        return 0
    if r.type in NOT_ROUTINE_TYPES:
        return 1
    if r.kind in ROUTINE_KINDS or r.type in ROUTINE_TYPES:
        return 0
    return 1


def spoken(r: Report) -> bool:
    """Bara besättningens egna repliker läses upp – inte tabeller och systemrader (en rad med en
    tabell under, som svepet, läses upp när den säger det: `data["spoken"]`)."""
    return bool(r.role) and r.kind != "system" and (r.table is None or bool(r.data.get("spoken"))) \
        and bool(r.text.strip())


# --- ett råd som vänder på ett följt (`sim/advice.py`, regel d): vad som avbryts, och varför ------------------------
# rapporttypens början -> det som avbryts (svenska, ryska: "прекращаем …")
BROKEN = (
    ("nav.suggest.fix", "fixen", "обсервацию"), ("nav.suggest.starfix", "stjärnfixen", "обсервацию"),
    ("nav.suggest.bfix", "bottenfixen", "обсервацию"), ("nav.suggest.attack", "anfallet", "атаку"), ("off.suggest.attack", "anfallet", "атаку"),
    ("nav.suggest.wait", "väntan i smyg", "тихое ожидание"), ("nav.suggest.exit", "vägen ut", "отход"), ("nav.suggest.record", "inspelningen", "запись"),
    ("nav.suggest.wreck", "vägen mot vraket", "переход"), ("nav.suggest.fairway", "farleden", "переход"), ("nav.suggest.task", "vägen mot uppgiften", "переход"),
    ("passage.", "överfarten", "переход"), ("off.suggest.convoy", "titten mot konvojen", "осмотр конвоя"),
    ("off.suggest.freight", "titten mot fraktfartyget", "осмотр судна"),
    ("off.suggest.photo", "fotograferingen", "съёмку"), ("off.suggest.before_weather", "vägen upp", "всплытие"),
    ("radio.suggest.leave", "vägen ned", "погружение"), ("radio.", "sambandet", "сеанс связи"),
    ("sonar.suggest.record", "inspelningen", "запись"), ("sonar.suggest.clear_baffles", "lyssnandet akterut", "прослушивание"),
    ("sonar.suggest.astern_lost", "lyssnandet akterut", "прослушивание"), ("sonar.baffles", "lyssnandet", "прослушивание"),
    ("sonar.suggest.slow", "lyssnandet", "прослушивание"), ("plot.suggest", "plottets ben", "галс"),
    ("off.suggest.shake", "undanmanövern", "манёвр уклонения"), ("off.suggest.evade", "undanmanövern", "манёвр уклонения"),
    ("sonar.suggest.evade", "undanmanövern", "манёвр уклонения"), ("off.suggest.down", "dykningen undan radarn", "уход от радара"),
    ("eng.suggest.creep", "smygandet", "тихий ход"), ("eng.suggest.lift", "undanmanövern", "манёвр уклонения"))
BROKEN_AXIS = {"depth": ("Vi lämnar djupet vi höll.", "Меняем глубину."), "speed": ("Vi ändrar farten vi höll.", "Меняем ход."),
               "course": ("Vi lämnar kursen vi höll.", "Меняем курс."), "motor": ("Vi byter motor.", "Меняем режим хода.")}
WHY = {"task": ("Staben har gett en ny uppgift.", "Есть новая задача штаба."),
       "charges": ("Laddningarna faller igen.", "Снова бомбы."), "echo": ("De har fått ekot igen.", "Нас снова нащупали."),
       "hunted": ("De jagar oss nu.", "Нас преследуют."), "damage": ("Vi har nya skador.", "Есть новые повреждения."),
       "radar": ("Ny radar, nära.", "Радар рядом."), "air": ("Flyg nära.", "Самолёт рядом."),
       "window": ("Sambandstiden är öppen.", "Идёт сеанс связи."),          # rådets eget skäl (`data["news"]`)
       "away": ("Fraktfartyget går ifrån oss.", "Транспорт уходит от нас.")}


# vägen upp till masterna när besättningen minns en fara där (`sim/advice.py`, regel e)
MAST_RISK = {"radar": ("Radarn var mycket stark", "Радар был очень сильным"), "air": ("Flyget var nära", "Самолёт был рядом"),
             "hunted": ("De jagade oss", "Нас преследовали"), "ping": ("Någon pingade nära", "Рядом работал гидролокатор")}


def _mast_risk(d: dict, ru: bool) -> str:
    if d["why"] == "ship":
        return "Рядом боевой корабль, поднимемся ненадолго." if ru else "Plottet har ett örlogsfartyg nära: en kort titt."
    m = max(1, d["minutes"])
    if ru:
        return f"{MAST_RISK[d['why']][1]} {russian.count(m, russian.MINUTE_ACC)} назад, поднимемся ненадолго."
    return f"{MAST_RISK[d['why']][0]} för {m} minut{'er' if m != 1 else ''} sedan: en kort titt."


def _changed(text: str, change: dict, ru: bool) -> str:
    """Skälet och det som avbryts, efter tilltalet ("Kapten, sonar. ") eller sist när repliken saknar ett."""
    what = change["what"]
    word = next((f"Прекращаем {w[2]}." if ru else f"Vi avbryter {w[1]}." for w in BROKEN if what.startswith(w[0])),
                BROKEN_AXIS[change["axis"]][ru]) if what else ""
    why = WHY.get(change["why"] or "", ("", ""))[ru]
    line = " ".join(x for x in (why, word) if x)
    if not line:
        return text
    head = re.match(r"(?:Капитан|Товарищ командир|Командир|Kapten)[^.!?]{0,40}[.!] ", text)
    return f"{text[:head.end()]}{line} {text[head.end():]}" if head else f"{text} {line}"


def render(report: Report, clock: Callable[[int], str], lang: str = "sv") -> Report:
    """Fyll i text (och tabell) från rapportens typ och data. `lang="en"`: en redan levererad rapport på engelska
    (`sim/en/`, för en plats som valt det, `net.Seat`); spelet självt formulerar alltid på svenska."""
    if lang == "en":
        from .en import formulera
        formulera(report)
        return report
    phrase = PHRASES.get(report.type)
    report.text = phrase(report.data) if phrase else f"[{report.type}] {report.data}"
    ru_phrase = RU_PHRASES.get(report.type)
    report.speech = ru_phrase(report.data) if ru_phrase else russian.fallback(report.role, report.kind)
    if (risk := report.data.get("mast_risk")) is not None:
        report.text = f"{report.text} {_mast_risk(risk, False)}"
        report.speech = f"{report.speech} {_mast_risk(risk, True)}"
    if (change := report.data.get("change")) is not None:
        report.text = _changed(report.text, change, False)
        report.speech = _changed(report.speech, change, True)
    if report.data.get("order"):
        report.text += f" [ja: {report.data['order']}]"
    if report.type == "plot.table":
        report.table = _plot_rows(report.data, clock)
        report.table_header = ["Tid", "Bäring", "Egen kurs", "Lösning", "Avvikelse"]
    elif report.data.get("table"):          # färdiga rader (svepet: stations/sweep.py)
        report.table = report.data["table"]
        report.table_header = report.data.get("table_header")
    report.rank, report.spoken = speech_rank(report), spoken(report)
    return report
