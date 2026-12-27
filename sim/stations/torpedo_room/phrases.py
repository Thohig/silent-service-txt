"""Torpedrummets fraser, svenska och ryska."""
from __future__ import annotations


from ... import phrases
from ...fmt import count, fmt_course, minutes, nm
from ... import russian as R
from ...russian import ru
from ...reports import Quality
from ...weapons import WIRE_MAX_SPEED, WIRE_MAX_TURN

_WIRE_SPEED, _WIRE_TURN = round(WIRE_MAX_SPEED), round(WIRE_MAX_TURN)


def _mmss(s: float) -> str:
    s = int(round(s))
    return f"{s // 60} min {s % 60:02d} s"


def _tubes(d: dict) -> str:
    parts = []
    for t in d["tubes"]:
        if t["loading"]:
            parts.append(f"{t['n']}: laddas {t['loading']}")
        else:
            parts.append(f"{t['n']}: {t['load'] or 'tom'}")
    inv = ", ".join(f"{k} {v}" for k, v in d["inventory"].items())
    return "Tuber – " + ", ".join(parts) + f". I förråd: {inv}. Skenmål: {d['decoys']}."


def _in_water(d: dict) -> str:
    if not d["running"]:
        return "Inga torpeder i vattnet."
    rows = []
    for r in d["running"]:
        aim = f" mot {r['designation']}" if r["designation"] else f", kurs {fmt_course(r['course'])}"
        s = f"tub {r['tube']} ({r['type']}{aim}): gått {_mmss(r['elapsed'])}"
        if r.get("to_hit") is not None:
            s += (f", beräknad träff om {_mmss(r['to_hit'])}" if r["to_hit"] > 0
                  else ", beräknad träfftid passerad")
        s += f", räckvidden slut om {_mmss(r['to_end'])}"
        if r["bearing"] is None:
            s += ", sonar hör den inte"
        elif r["lost"]:
            s += f", sonar har tappat den (sista bäring {fmt_course(r['bearing'])})"
        else:
            s += f", hörs i bäring {fmt_course(r['bearing'])}"
        if r.get("wired"):
            s += ", går på tråd"
        elif r.get("guided"):
            s += ", tråden av, målsökaren söker"
        if r["turned"] and not r.get("wired"):
            s += ", har svängt, troligen målsökt"
        rows.append(s)
    return "Torpeder i vattnet – " + "; ".join(rows) + "."


def _solution(d: dict) -> str:
    rows = []
    for r in d["rows"]:
        if r.get("blocked"):
            rows.append(f"{r['type']}: {r['blocked']}")
        elif r.get("course") is None:
            rows.append(f"{r['type']}: utom räckhåll")
        else:
            rows.append(f"{r['type']}: kurs {fmt_course(r['course'])}, gångtid {_mmss(r['run_s'])}")
    return (f"Skjutlösning {d['designation']} (lösning {Quality(d['quality']).label}): "
            + "; ".join(rows) + "." + _aspect(d.get("aspect")))


def _aspect_deg(a: dict) -> str:
    deg = a["deg"]
    return (f"{round(deg / 5) * 5:.0f}° från stäven" if deg <= 90
            else f"{round((180 - deg) / 5) * 5:.0f}° från aktern")


def _aspect(a: dict | None) -> str:
    if not a:
        return ""
    return (f" Den raka torpeden kommer in {_aspect_deg(a)}, {a['side']}"
            + (": målet är smalt härifrån och en salva hjälper inte, bättre läge från sidan."
               if a["narrow"] else "."))


DECOY_RU = ("имитатор", "имитатора", "имитаторов")


def _and(items: list) -> str:
    items = [str(x) for x in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " och " + items[-1]

PHRASES = {
    "torp.refused": lambda d: f"Kapten, {d['reason']}.",
    "torp.wait_level": lambda d: f"{ru('Jest')}. Båten lutar {d['pitch']} grader, kapten. Vi skjuter när den är rak.",
    "torp.nuclear_confirm": lambda d: f"Kapten, torped. Tub {d['tube']} har kärnladdning, nycklarna "
    f"är vridna. Upprepa ordern om vi ska skjuta " + (f"mot {d['designation']}." if d.get("designation")
                                                     else f"på kurs {fmt_course(d['course'])}."),
    "torp.confirm": lambda d: (
        f"Kapten, {d['designation']} är klassad som {d['classification']}. "
        if d["civil"] else
        f"Kapten, {d['designation']} är inte säkert klassad som örlogsfartyg, "
        f"bara {d['classification']}. ") + "Svara ja om vi ska skjuta.",
    "torp.neutral": lambda d: "Kapten, torpedrummet. Varning: "
    + ", ".join(f"{n['designation']} ({n['classification']}, bäring {fmt_course(n['bearing'])}"
                + (f", {nm(n['range'])} sjömil" if n.get("range") is not None else
                   f", tappad för {n['lost_min']} min sedan" if n.get("lost_min") else ", avståndet okänt")
                + ")" for n in d["ships"])
    + ((f" ligger nära {d.get('target') or 'målpunkten'} när den målsökande torpeden är framme" if all(
        n.get("from_target") is not None for n in d["ships"]) else
        (f" ligger nära {d['target']} eller" if d.get("target") else " ligger") + " längs den målsökande torpedens bana")
       + ". Målsökaren tar det den hör bäst och söker vidare om den missar, den kan ta fel fartyg."
       if d.get("homing") else
       " ligger nära torpedernas bana. En rak torped som missar går vidare och kan träffa.")
    + ("" if not d.get("target_class") else
       f" Och {d['target']} själv är klassad som {d['target_class']}." if d.get("target_civil") else
       f" Och {d['target']} själv är inte säkert klassad som örlogsfartyg, bara {d['target_class']}.")
    + ("" if d.get("preview") else " Svara ja om vi ska skjuta."),
    "torp.fired": lambda d: f"{ru('Torpeda vysjla')}! Tub {d['tube']} avfyrad, {d['type']}, kurs {fmt_course(d['course'])}"
    + (f", beräknad gångtid {_mmss(d['run_s'])}" if d.get("run_s") else "")
    + (". Lösningen var dålig, risk för miss." if d.get("quality") == Quality.DALIG else ".")
    + (f" Den går på tråd: vi styr den mot plottets lösning. Håll farten under "
       f"{_WIRE_SPEED} knop och gira inte mer än {_WIRE_TURN} grader." if d.get("wired") else ""),
    "torp.wire.guide": lambda d: f"Tub {d['tube']}: plottet har flyttat {d['designation']}, "
    f"vi styr torpeden till kurs {fmt_course(d['course'])}.",
    "torp.wire.seeker": lambda d: f"Tub {d['tube']}: torpeden är nära {d['designation']} enligt "
    "plottet. Tråden kapad, målsökaren söker.",
    "torp.wire.no_solution": lambda d: f"Tub {d['tube']}: plottet har ingen lösning på "
    f"{d['designation']} längre. Torpeden går vidare på sin kurs tills vi har en.",
    "torp.wire.strain": lambda d: f"Kapten, torpedrummet! Tråden till tub {d['tube']}: "
    + (f"vi går över {round(d['limit'])} knop, den slits av om vi inte saktar."
       if d["why"] == "fart" else
       f"vi har girat för långt, över {round(d['limit'])} grader går den i propellern."),
    "torp.wire.broken": lambda d: f"Tub {d['tube']}: tråden har gått av"
    + {"fart": " – farten slet av den", "gir": " – giren tog den", "längd": ", den är utspelad",
       "": ""}[d["why"]]
    + f". Torpeden går vidare på kurs {fmt_course(d['course'])}, målsökaren är till.",
    "torp.wire.cut": lambda d: "Tråden kapad"
    + (f" till tub {d['tubes'][0]}" if len(d["tubes"]) == 1
       else " till tuberna " + ", ".join(str(t) for t in d["tubes"]))
    + ". Målsökaren tar över, vi är fria att manövrera.",
    "torp.suggest.cut_wire": lambda d: "Kapten, torped. Vi har en torped på tråd. Föreslår att vi "
    "kapar tråden, så att vi kan gå undan fritt.",
    "torp.salvo": lambda d: f"Salva mot {d['designation']}: {count(d['n'], 'torped', 'torpeder', neuter=False)} i solfjäder, "
    f"{nm(d['step'])} grader isär.",
    "torp.salvo_single": lambda d: f"Ingen salva mot {d['designation']}: bara tub {d['tube']} hade "
    "en rak torped, den gick ensam.",
    "torp.weapons_hold": lambda d: "Kapten, torpedrummet. Ordern tillåter inte vapen nu: det är inte "
    "krig och vi angrips inte med skarpa vapen. Ett skott kan starta kriget. Svara ja om vi "
    "ska skjuta.",
    "torp.own_boat": lambda d: f"Kapten, torpedrummet. Staben har {d['name']} i området, nära "
    f"{d['designation']}. Ska vi skjuta ändå? Svara ja om vi ska skjuta.",
    "torp.own_class": lambda d: f"Kapten, torpedrummet. {d['designation']} är klassad som en av våra: "
    f"{d['classification']}. Ska vi skjuta ändå? Svara ja om vi ska skjuta.",
    "torp.drill": lambda d: "Kapten, torpedrummet. Vi övar mot en egen båt: vi sätter övningsspetsar på raka torpeder. "
    + (f"Tub {_and(d['tubes'])} klar{'a' if len(d['tubes']) > 1 else ''} om {d['minutes']} minuter"
       + (f", {d['spare']} i reserv" if d["spare"] else "") + ". De andra tuberna är skarpa och rörs inte." if d["tubes"] else
       "Det finns ingen rak torped att byta spets på, så vi får vinna med rapporten."),
    "torp.drill_end": lambda d: "Kapten, torpedrummet. Övningen är över. Vi sätter tillbaka stridsspetsarna"
    + (f" på torpederna i tub {_and(d['tubes'])}." if d["tubes"] else "."),
    "torp.drill_live": lambda d: f"Kapten, torpedrummet. Det där är en skarp torped ({d['type']}), och vi övar mot en egen båt"
    + (f": {d['designation']} kan vara den. " if d["rival"] else " i närheten. ")
    + "Övningen skjuts med övningstorpeder. Svara ja om vi ska skjuta skarpt.",
    "torp.leg_warning": lambda d: f"Kapten, torpedrummet. Varning: "
    + (f"{d['designation']} jagar och girar hela tiden, och en {d['type']} är framme om "
       f"{_mmss(d['run_s'])}. Den hinner gira." if d.get("kind") == "hunting" else
       f"en {d['type']} är framme vid {d['designation']} om {_mmss(d['run_s'])}. Girar eller ändrar "
       "den fart under tiden går torpeden fel." if d.get("kind") == "long" else
       f"{d['designation']} sicksackar. Benet har gått {minutes(round(d['elapsed_s'] / 60))} av ungefär "
       f"{round(d['leg_s'] / 60)}, och en {d['type']} är framme om {_mmss(d['run_s'])}. "
       + ("Konvojen" if d.get("kind", "convoy") == "convoy" else "Den") + " kan ha girat innan dess.")
    + (" Den målsökande torpeden söker själv efter giren." if d.get("homing")
       else " En målsökande torped har större chans."),
    "torp.long_shot": lambda d: f"Kapten, torpedrummet. Gångtiden till {d['designation']} är "
    f"{_mmss(d['run_s'])} med {d['type']}. På den tiden hinner "
    + {"convoy": "konvojen gira på sitt nästa ben", "hunting": "den gira flera gånger, den jagar",
       "zigzag": "den gira, den sicksackar"}.get(d.get("kind"), "den gira eller ändra fart")
    + ", och då går torpeden fel. Närmare blir gångtiden kort. Svara ja om vi ska skjuta ändå.",
    "torp.suggest.close": lambda d: f"Kapten, torpedrummet. Föreslår anfall mot {d['designation']}: "
    "navigatören tar oss till skjutläge vid sidan av dess väg, där gångtiden blir kort.",
    "torp.time": lambda d: (f"Tid för torpederna från tub {_and(d['tubes'])}" if d.get("tubes")
                            else f"Tid för torpeden från tub {d['tube']}")
    + (f" mot {d['designation']}" if d.get("designation") else "") + "!",
    "torp.too_close": lambda d: f"Kapten, torped! {d['designation']} är för nära, cirka "
    f"{nm(d['range'])} sjömil till träffpunkten. Torpeden armeras först efter en kvarts sjömil och "
    "exploderar inte. Svara ja om vi ändå skjuter.",
    "torp.time.sunk": lambda d: (f"Tid för torpederna från tub {_and(d['tubes'])}" if d.get("tubes")
                                 else f"Tid för torpeden från tub {d['tube']}")
    + f", men {d['designation']} har redan sjunkit. "
    + ("De går vidare tills räckvidden är slut." if d.get("tubes") else "Den går vidare tills räckvidden är slut."),
    "torp.loading": lambda d: f"Laddar tub {d['tube']} med {d['type']}. "
    + ("Vi tar det försiktigt, åtta minuter. Det slamrar ändå när torpeden går in." if d.get("quiet")
       else "Fem minuter."),
    "torp.loaded": lambda d: f"Tub {d['tube']} laddad med {d['type']}.",
    "torp.status": _tubes,
    "torp.solution": _solution,
    "torp.decoy": lambda d: f"Skenmål ute. {d['left']} kvar.",
    "torp.ready": lambda d: f"Kapten, torped. Vi har skjutlösning på {d['designation']}: "
    f"tub {d['tube']} med {d['type']}, gångtid {_mmss(d['run_s'])}. Inväntar order.",
    "torp.ready_unsure": lambda d: f"Kapten, torped. Plottet tror att {d['designation']} är "
    f"{'mindre än en' if d['range'] < 1 else 'ungefär ' + str(round(d['range']))} sjömil bort, men lösningen är osäker och avståndet kan vara "
    f"helt fel. " + (f"Vi ligger för djupt för att skjuta, högst {d['deep']} meter går. Där uppe blir det" if d.get("deep") else "Skjuter vi nu blir det")
    + f" tub {d['tube']} med {d['type']}. Ett mätt avstånd eller ett ben till kan göra lösningen säkrare.",
    "torp.suggest.reload": lambda d: f"Kapten, torped. Tub {d['tube']} är tom. "
    f"Föreslår att vi laddar {d['type']}"
    + (", den trådstyrda: sju sjömil, och vi styr den mot plottets lösning tills målsökaren tar över."
       if d['type'] == "53-62T" else "."),
    "torp.suggest.decoy": lambda d: "Kapten, torped. Föreslår skenmål för att dra deras sonar."
    + (f" Vi har {d['left']} kvar." if d.get("left", 99) <= 2 else ""),
    "torp.in_water": _in_water,
    "torp.run.running": lambda d: f"Tub {d['tube']}: sonar hör torpeden i bäring "
    f"{fmt_course(d['bearing'])}, normal gång.",
    "torp.run.turned": lambda d: f"Tub {d['tube']}: torpeden svänger, nu i bäring "
    f"{fmt_course(d['bearing'])}. Målsökaren har troligen fått något.",
    "torp.run.lost": lambda d: (
        f"Tub {_and(d['tubes'])}: sonar har tappat torpederna"
        + (f", sista bäringar {_and([fmt_course(b) for b in d['bearings']])}"
           if all(b is not None for b in d["bearings"]) else "") + "."
        if d.get("tubes") else
        f"Tub {d['tube']}: sonar har tappat torpeden"
        + (f", sista bäring {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "") + "."),
    "torp.run.hit": lambda d: (
        f"Tub {d['tube']}: kärnladdningen har detonerat i bäring {fmt_course(d['bearing'])}."
        if d.get("nuclear") else
        f"Tub {d['tube']}: detonation i bäring {fmt_course(d['bearing'])}. Det var vår torped!"),
    "torp.run.early": lambda d: f"Tub {d['tube']}: detonation i bäring {fmt_course(d['bearing'])}, "
    f"{_mmss(d['early_s'])} före beräknad tid. Den har inte nått {d['designation']}: "
    "den gick av i förtid eller tog något annat.",
    "torp.run.dud": lambda d: f"Tub {d['tube']}: en smäll mot ett skrov i bäring "
    f"{fmt_course(d['bearing'])}, ingen detonation. Blindgångare, kapten. Målet är kvar.",
    "torp.run.silent": lambda d: f"Tub {d['tube']}: torpeden har tystnat"
    + (f" i bäring {fmt_course(d['bearing'])}" if d.get("bearing") is not None else "")
    + " utan detonation. Miss, kapten.",
    "torp.run.exercise_end": lambda d: f"Tub {d['tube']}: övningstorpeden har gått färdigt "
    "och flyter upp för bärgning.",
    "torp.run.timeout": lambda d: (
        f"Tub {_and(d['tubes'])}: torpedernas räckvidd är slut och vi har inte hört någon detonation. "
        "Troliga missar." if d.get("tubes") else
        f"Tub {d['tube']}: torpedens räckvidd är slut och vi har inte hört någon detonation. Trolig miss."),
}
phrases.register(PHRASES)


def _ru_tube(d: dict) -> str:
    if d.get("tubes"):
        return "Аппараты " + ", ".join(str(t) for t in d["tubes"][:-1]) + f" и {d['tubes'][-1]}"
    return f"Аппарат {d['tube']}"


def _ru_in_water(d: dict) -> str:
    if not d["running"]:
        return "Торпед в воде нет."
    rows = []
    for r in d["running"]:
        s = f"аппарат {r['tube']}, " + (f"по {R.contact(r['designation'], True)}" if r["designation"]
                                        else f"курс {R.course(r['course'])}")
        s += f", в воде {R.mmss(r['elapsed'])}"
        if r.get("to_hit") is not None:
            s += (f", до попадания {R.mmss(r['to_hit'])}" if r["to_hit"] > 0
                  else ", расчётное время попадания прошло")
        if r["bearing"] is None:
            s += ", акустик её не слышит"
        elif r["lost"]:
            s += ", акустик её потерял"
        else:
            s += f", пеленг {R.course(r['bearing'])}"
        if r.get("wired"):
            s += ", идёт по проводу"
        elif r.get("guided"):
            s += ", провод оборван, самонаводится"
        if r["turned"] and not r.get("wired"):
            s += ", повернула, видимо наводится"
        rows.append(s)
    return "Торпеды в воде: " + "; ".join(rows) + "."


def _ru_solution(d: dict) -> str:
    rows = []
    for r in d["rows"]:
        if r.get("blocked"):
            rows.append(f"{R.weapon(r['type'])}: нельзя")
        elif r.get("course") is None:
            rows.append(f"{R.weapon(r['type'])}: не достаёт")
        else:
            rows.append(f"{R.weapon(r['type'])}: курс {R.course(r['course'])}, время хода "
                        f"{R.mmss(r['run_s'])}")
    a = d.get("aspect")
    narrow = (" Цель узкая, залп не поможет, лучше с борта." if a and a["narrow"] else "")
    return (f"Решение по {R.contact(d['designation'], True)}, "
            f"{R.QUALITY_RU[int(d['quality'])]}: " + "; ".join(rows) + "." + narrow)


def _ru_tubes(d: dict) -> str:
    parts = [f"{t['n']} — заряжается" if t["loading"] else
             f"{t['n']} — {R.weapon(t['load'])}" if t["load"] else f"{t['n']} — пуст"
             for t in d["tubes"]]
    inv = ", ".join(f"{R.weapon(k)} — {v}" for k, v in d["inventory"].items())
    return f"Аппараты: {', '.join(parts)}. В запасе: {inv}. Имитаторов: {d['decoys']}."


RU_PHRASES = {
    "torp.refused": lambda d: f"{R.CAPTAIN}, минёр. Выполнить не могу.",
    "torp.wait_level": lambda d: f"Есть. Дифферент {R.dec(d['pitch'], R.DEGREE)}. Выстрел, когда выровняемся.",
    "torp.nuclear_confirm": lambda d: f"{R.CAPTAIN}, минёр. В аппарате {d['tube']} ядерная "
    "торпеда, ключи повёрнуты. Повторите приказ, если стреляем.",
    "torp.confirm": lambda d: f"{R.CAPTAIN}, минёр. "
    + (f"{R.contact(d['designation']).capitalize()}: {R.classification(d['classification'])}. "
       if d["civil"] else
       f"{R.contact(d['designation']).capitalize()} не опознана как военный корабль. ")
    + "Повторите приказ, если стреляем.",
    "torp.in_water": _ru_in_water,
    "torp.solution": _ru_solution,
    "torp.status": _ru_tubes,
    "torp.fired":lambda d: f"Торпеда вышла! {_ru_tube(d)}, {R.weapon(d['type'])}, курс "
    f"{R.course(d['course'])}"
    + (f", расчётное время хода {R.mmss(d['run_s'])}" if d.get("run_s") else "")
    + (". Решение было плохое, возможен промах." if d.get("quality") == Quality.DALIG else ".")
    + (" Идёт по проводу, наводим по решению." if d.get("wired") else ""),
    "torp.wire.guide": lambda d: f"{_ru_tube(d)}: цель сместилась, доворачиваем торпеду на курс "
    f"{R.course(d['course'])}.",
    "torp.wire.seeker": lambda d: f"{_ru_tube(d)}: торпеда рядом с целью. Провод обрезан, "
    "головка самонаведения ищет.",
    "torp.wire.no_solution": lambda d: f"{_ru_tube(d)}: решения по цели больше нет. Торпеда идёт "
    "прежним курсом.",
    "torp.wire.strain": lambda d: f"{R.CAPTAIN}, торпедный отсек! Провод аппарата {d['tube']}: "
    + ("ход слишком большой, оборвём." if d["why"] == "fart" else "слишком большой поворот, "
       "намотаем на винт."),
    "torp.wire.broken": lambda d: f"{_ru_tube(d)}: провод оборван. Торпеда идёт курсом "
    f"{R.course(d['course'])}, самонаведение включено.",
    "torp.wire.cut": lambda d: "Есть, провод обрезан. Головка самонаведения ищет сама.",
    "torp.suggest.cut_wire": lambda d: f"{R.CAPTAIN}, минёр. Торпеда на проводе. Предлагаю "
    "обрезать провод, чтобы маневрировать свободно.",
    "torp.salvo": lambda d: f"Залп по {R.contact(d['designation'], True)}: "
    f"{R.count(d['n'], ('торпеда', 'торпеды', 'торпед'))} веером.",
    "torp.salvo_single": lambda d: f"Залпа нет: прямая торпеда только в аппарате {d['tube']}, "
    "стреляем одной.",
    "torp.weapons_hold": lambda d: f"{R.CAPTAIN}, минёр. Приказ не разрешает оружие: войны нет, "
    "и нас не атакуют боевым оружием. Повторите приказ, если стреляем.",
    "torp.own_boat": lambda d: f"{R.CAPTAIN}, минёр. По данным штаба, рядом с целью наша лодка. "
    "Повторите приказ, если стреляем.",
    "torp.own_class": lambda d: f"{R.CAPTAIN}, минёр. Цель опознана как наша лодка. "
    "Повторите приказ, если стреляем.",
    "torp.drill": lambda d: f"{R.CAPTAIN}, минёр. Учение против своей лодки. "
    + ("Ставим практические головки на прямоидущие торпеды." if d["tubes"] else "Практических торпед нет."),
    "torp.drill_end": lambda d: f"{R.CAPTAIN}, минёр. Учение окончено. Ставим боевые головки обратно.",
    "torp.drill_live": lambda d: f"{R.CAPTAIN}, минёр. Торпеда боевая, а мы проводим учение против своей лодки. "
    "Повторите приказ, если стреляем.",
    "torp.neutral": lambda d: f"{R.CAPTAIN}, торпедный отсек. Внимание: "
    + ("рядом с целью другие суда, головка самонаведения может взять не ту цель." if d.get("homing")
       else ("торговое судно" if len(d["ships"]) == 1 else "торговые суда") + " рядом с курсом торпед.")
    + (" Цель не опознана как военный корабль." if d.get("target_class") else "")
    + ("" if d.get("preview") else " Повторите приказ, если стреляем."),
    "torp.leg_warning": lambda d: f"{R.CAPTAIN}, торпедный отсек. Внимание: "
    + ("цель нас ищет и всё время маневрирует, успеет отвернуть." if d.get("kind") == "hunting" else
       "торпеда идёт долго, цель может отвернуть." if d.get("kind") == "long" else
       "цель идёт зигзагом, "
       + ("конвой" if d.get("kind", "convoy") == "convoy" else "она")
       + " может повернуть раньше, чем дойдёт торпеда."),
    "torp.too_close": lambda d: f"{R.CAPTAIN}, минёр! {R.contact(d['designation']).capitalize()} "
    "слишком близко, торпеда не успеет взвестись. Повторите приказ, если стреляем.",
    "torp.time.sunk": lambda d: f"{_ru_tube(d)}: время торпеды, но цель уже тонет.",
    "torp.long_shot": lambda d: f"{R.CAPTAIN}, торпедный отсек. Торпеда идёт долго, цель успеет "
    "отвернуть. Повторите приказ, если стреляем.",
    "torp.suggest.close": lambda d: f"{R.CAPTAIN}, торпедный отсек. Предлагаю выйти в атаку по "
    f"{R.contact(d['designation'], True)}.",
    "torp.time": lambda d: (f"Время торпед из аппаратов {', '.join(str(t) for t in d['tubes'])}"
                            if d.get("tubes") else f"Время торпеды из аппарата {d['tube']}")
    + (f" по {R.contact(d['designation'], True)}" if d.get("designation") else "") + "!",
    "torp.loading": lambda d: f"Есть, заряжаем аппарат {d['tube']}, {R.weapon(d['type'])}. "
    + ("Тихо, восемь минут." if d.get("quiet") else "Пять минут."),
    "torp.loaded": lambda d: f"{_ru_tube(d)} заряжен, {R.weapon(d['type'])}.",
    "torp.decoy": lambda d: f"Есть, имитатор выпущен. Осталось {d['left']}.",
    "torp.ready": lambda d: f"{R.CAPTAIN}, минёр. Есть решение по {R.contact(d['designation'], True)}: "
    f"аппарат {d['tube']}, {R.weapon(d['type'])}, время хода {R.mmss(d['run_s'])}. Ждём команды.",
    "torp.ready_unsure": lambda d: f"{R.CAPTAIN}, минёр. Решение по {R.contact(d['designation'], True)} ненадёжное, дистанция может быть неверной.",
    "torp.suggest.reload": lambda d: f"{R.CAPTAIN}, минёр. Аппарат {d['tube']} пуст. "
    f"Предлагаю зарядить {R.weapon(d['type'])}"
    + (", телеуправляемую." if d['type'] == "53-62T" else "."),
    "torp.suggest.decoy": lambda d: f"{R.CAPTAIN}, минёр. Предлагаю выпустить имитатор, "
    "чтобы отвлечь их гидролокатор."
    + (f" Осталось {R.count(d['left'], DECOY_RU)}." if d.get("left", 99) <= 2 else ""),
    "torp.run.running": lambda d: f"{_ru_tube(d)}: акустик слышит торпеду, пеленг "
    f"{R.course(d['bearing'])}, идёт нормально.",
    "torp.run.turned": lambda d: f"{_ru_tube(d)}: торпеда поворачивает, пеленг "
    f"{R.course(d['bearing'])}. Головка самонаведения, видимо, что-то захватила.",
    "torp.run.lost": lambda d: f"{_ru_tube(d)}: торпеда потеряна"
    + (f", последний пеленг {R.course(d['bearing'])}" if d.get("bearing") is not None else "") + ".",
    "torp.run.hit": lambda d: (
        f"{_ru_tube(d)}: ядерный заряд взорвался, пеленг {R.course(d['bearing'])}."
        if d.get("nuclear") else
        f"{_ru_tube(d)}: взрыв, пеленг {R.course(d['bearing'])}. Это наша торпеда!"),
    "torp.run.early": lambda d: f"{_ru_tube(d)}: взрыв, пеленг {R.course(d['bearing'])}, на "
    f"{R.mmss(d['early_s'], "acc")} раньше расчётного. До цели не дошла.",
    "torp.run.dud": lambda d: f"{_ru_tube(d)}: удар о корпус, пеленг {R.course(d['bearing'])}, "
    "взрыва нет. Отказ взрывателя, товарищ командир.",
    "torp.run.silent": lambda d: f"{_ru_tube(d)}: торпеда затихла"
    + (f", пеленг {R.course(d['bearing'])}" if d.get("bearing") is not None else "")
    + ", взрыва не было. Промах, товарищ командир.",
    "torp.run.exercise_end": lambda d: f"{_ru_tube(d)}: практическая торпеда прошла дистанцию "
    "и всплыла.",
    "torp.run.timeout": lambda d: f"{_ru_tube(d)}: запас хода торпеды кончился, взрыва не "
    "слышали. Вероятно, промах.",
}
phrases.register_ru(RU_PHRASES)
