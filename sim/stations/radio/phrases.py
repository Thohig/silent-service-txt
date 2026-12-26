"""Radions fraser, svenska och ryska."""
from __future__ import annotations


from ... import phrases
from ... import russian as R
from ...fmt import fmt_course, minutes, nm
from ...ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH
from ..escort_words import escort_ru, escort_sv
from .common import VLF_DEPTH, VLF_RECEIVE_S, VLF_SLOW_KN, VLF_SPEED, VLF_UP_DEPTH


KIND_SV = {"full": "rapporten", "short": "kort rapport", "contact": "rapport om kontakten",
           "area": "begäran om ett nytt område", "move": "begäran om omplacering",
           "task": "begäran om ett uppdrag", "signal": "signalen"}
KIND_RU = {"full": "донесение", "short": "короткое донесение", "contact": "донесение о цели",
           "area": "запрос о новом районе", "move": "запрос о переводе лодки",
           "task": "запрос о задании", "signal": "сигнал"}
# det staben vill ha i uppdraget (`radio.suggest.task_report`, 9.2); utan nyckeln styrkans kurs och fart
TASK_SV = {"följ": "kurs och fart på fartyget vi följer", "bevakning": "fartygen vid vår post",
           "frakt": "rapporten om fraktfartyget vi fotograferat", "linjen": "läget på jagarna vid linjen",
           "första": "vad fartyget är och vart det går",
           "duell": "läget på den amerikanska ubåten", "övningsduell": "läget på båten vi övar mot"}
TASK_RU = {"följ": "курс и скорость цели, за которой следим", "bevakning": "донесение с нашего поста",
           "frakt": "донесение о транспорте, который мы сняли", "linjen": "донесение об эсминцах на линии",
           "första": "донесение об обнаруженном судне",
           "duell": "место американской лодки", "övningsduell": "место лодки, с которой идёт учение"}
RISK_RU = {"liten": "малый", "måttlig": "умеренный", "stor": "большой"}


def _age_sv(d: dict) -> str:
    return f", {minutes(d['age'])} gammal" if d.get("age") else ""


def _age_ru(d: dict) -> str:
    return f", давность {R.count(d['age'], R.MINUTE)}" if d.get("age") else ""


def _sent_here_sv(s: dict) -> str:
    """Hur ofta och när vi sänt härifrån (RA5, `spot.py`)."""
    return f"Vi sände härifrån för {minutes(s['min'])} sedan" if s["n"] == 1 else \
        f"Vi har sänt härifrån {s['n']} gånger, senast för {minutes(s['min'])} sedan"


def spot_sv(d: dict) -> str:
    """Varningen i radions sändningsförslag när platsen blir tydlig för dem."""
    if not (s := d.get("spot")):
        return ""
    return f" {_sent_here_sv(s)}: sänder vi igen från samma plats söker de här länge." if s["n"] else \
        " Så lång sändning pejlar de säkert, och då söker de här länge."


def _next_time_sv(d: dict) -> str:
    """Vad vi gör annorlunda nästa gång: det som gick att göra annorlunda."""
    move = f"går vi minst {d['move']} sjömil innan vi sänder igen" if d["move"] else ""
    if d.get("short", True):
        return " Nästa gång sänder vi kort" + (f", och {move.replace('går vi', 'går')}" if move else "") + "."
    return f" Nästa gång {move}." if move else ""


def whole_sv(d: dict) -> str:
    """Bara en kontakt i rapporten (RA5), och varför."""
    return f"Föreslår att vi sänder rapporten om {d['designation']} nu, utan de andra: den tar cirka {d['seconds']} sekunder, hela tar " \
        f"{d['whole']} och pejlas säkert. Risken att de pejlar oss är {d['risk']}."


def spot_ru(d: dict) -> str:
    if not (s := d.get("spot")):
        return ""
    return " Отсюда уже передавали, искать здесь будут долго." if s["n"] else " Передача длинная, искать здесь будут долго."


def _groups(n: int) -> str:
    return f"{n} grupp" if n == 1 else f"{n} grupper"


def _contacts_sv(n: int) -> str:
    return "en kontakt" if n == 1 else f"{n} kontakter"


def _intercept_sv(d: dict) -> str:
    parts = []
    if d["air"]:
        parts.append("amerikansk flygradio, " + ("ett plan" if d["air"] == 1 else
                                                 f"{d['air']} plan") + " i luften i området")
    if d["ships"]:
        parts.append("radiotelefoni från " + ("ett örlogsfartyg" if d["ships"] == 1 else
                                              f"{d['ships']} örlogsfartyg"))
    if d["hunting"]:
        parts.append("jagarna rapporterar kontakt till varandra, de söker något")
    if not parts:
        return "Kapten, radio. Avlyssning: bara avlägsen rutintrafik, inget som rör oss."
    return "Kapten, radio. Avlyssning: " + "; ".join(parts) + "."


def _intercept_ru(d: dict) -> str:
    parts = []
    if d["air"]:
        parts.append(f"американская авиационная связь, самолётов в районе: {d['air']}")
    if d["ships"]:
        parts.append(f"радиотелефон военных кораблей: {d['ships']}")
    if d["hunting"]:
        parts.append("эсминцы докладывают друг другу о контакте, они кого-то ищут")
    if not parts:
        return f"{R.CAPTAIN}, радист. Радиоперехват: только дальний обычный трафик."
    return f"{R.CAPTAIN}, радист. Радиоперехват: " + "; ".join(parts) + "."


WHY_GARBLED = {"day": "dagsljus", "speed": f"farten över {VLF_SLOW_KN} knop",
               "depth": f"djupare än {VLF_UP_DEPTH} meter"}


def _closing_why(d: dict) -> str:
    why = d["why"]
    if why == "hunted":
        return "Jag föreslår ingen sändning medan de har oss, den pejlas och leder dem till oss."
    if why == "threat":
        return (f"Plottet har {d['designation']} på {nm(d['range'])} sjömil, för nära för att sända: "
                "den pejlas.")
    if why == "poor":
        return (f"Plottet har {d['designation']} på kanske {nm(d['range'])} sjömil, men lösningen är dålig. Tiden går "
                "ut: " + ("vi hinner inte upp innan dess." if d.get("late") else f"vi behöver {d['what']} och sedan sänd rapport." if d.get("held")
                          else f"föreslår {d['what']} och sedan sänd rapport." if d.get("what")
                          else "vi är uppe, sänd rapport, så går den."))
    if why == "attack":
        return "Vi anfaller: jag föreslår ingen sändning förrän skottet gått, den pejlas."
    if why == "air":
        return "Flyget är nära, de ser antennen."
    if why == "depth":
        return f"Vi behöver periskopdjup, {round(PERISCOPE_DEPTH)} meter eller grundare, och sedan sänd rapport."
    if why == "ice" and d.get("thin"):
        return "Det är nyis ovanför, och antennen kommer inte upp genom den. Navigatören säger om vi kan bryta igenom."
    if why == "ice":
        return "Det är is ovanför och antennen kommer inte upp: vi behöver öppet vatten."
    return "Vi är på periskopdjup: sänd rapport, så går den."


def _closing_why_ru(d: dict) -> str:
    why = d["why"]
    if why == "hunted":
        return "Пока нас преследуют, передавать не предлагаю: запеленгуют."
    if why == "threat":
        return f"{R.contact(d['designation']).capitalize()} в {R.dec(d['range'], R.MILE, "prep")}, слишком близко."
    if why == "poor":
        return (f"{R.contact(d['designation']).capitalize()}, возможно, в {R.dec(d['range'], R.MILE, "prep")}, решение "
                "плохое. Время выходит: " + ("всплыть уже не успеем." if d.get("late") else "нужно подвсплыть и передать." if d.get("held")
                                         else "предлагаю подвсплыть и передать." if d.get("what")
                                         else "можно передавать."))
    if why == "attack":
        return "Идём в атаку: до залпа передавать не предлагаю, запеленгуют."
    if why == "air":
        return "Самолёт рядом, увидят антенну."
    if why == "depth":
        return "Нужна перископная глубина."
    if why == "ice" and d.get("thin"):
        return "Над нами молодой лёд, антенну не поднять. Штурман скажет, можно ли проломить."
    if why == "ice":
        return "Над нами лёд, антенну не поднять: нужна чистая вода."
    return "Мы на перископной глубине, можно передавать."


def _after_sv(d: dict) -> str:
    """Vad som kom efter förra sändningen (förvarningen vid sambandstiden, 3.10)."""
    if d.get("after") == "air":
        return f" Efter förra sändningen hördes flygradar nära efter {minutes(d['after_min'])}."
    if d.get("after") == "hunt":
        return f" Efter förra sändningen hade jagarna oss efter {minutes(d['after_min'])}."
    return ""


def _after_ru(d: dict) -> str:
    if d.get("after") == "air":
        return f" После прошлой передачи через {R.count(d['after_min'], R.MINUTE_ACC)} рядом был самолёт."
    if d.get("after") == "hunt":
        return f" После прошлой передачи через {R.count(d['after_min'], R.MINUTE_ACC)} нас обнаружили эсминцы."
    return ""


def _why_garbled(why: list[str]) -> str:
    words = [WHY_GARBLED[w] for w in why]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " och " + words[-1]



# varför sambandet får vänta (`sim/advice.py`)
WAIT_WHY = {"hunted": "Sambandet får vänta, de jagar oss.", "radar": "Sambandet får vänta, en radar är mycket nära.",
            "air": "Sambandet får vänta, det finns flyg nära.", "torpedo": "Sambandet får vänta, vi har en torped i vattnet.",
            "doors": "Sambandet får vänta, de gör klart att skjuta.",
            "steady": "Sambandet får vänta, vi står fast vid djupet vi nyss tog."}

PHRASES = {
    "radio.prewarn": lambda d: (
        f"Kapten, radio. Sambandstid kl {d['clock']}: staben väntar vår lägesrapport. Vi behöver periskopdjup, "
        f"{PERISCOPE_DEPTH:.0f} meter eller grundare, och en kort rapport, bara läget." + _after_sv(d)
        if d.get("report") else
        f"Kapten, radio. Sambandstillfälle kl {d['clock']}. " + (
            f"Rapporten ska sändas, så vi behöver periskopdjup, {PERISCOPE_DEPTH:.0f} meter eller grundare."
            if d.get("send") else f"Vi behöver antenndjup, {ANTENNA_DEPTH:.0f} meter eller grundare.")),
    "radio.prewarn_vlf": lambda d: f"Kapten, radio. Sambandstillfälle kl {d['clock']}. Vi kan ta emot "
    f"på långvåg med flytkabeln, högst {VLF_DEPTH:.0f} meter och högst {VLF_SPEED:.0f} knop; det tar "
    f"cirka {VLF_RECEIVE_S // 60} minuter." + (
        " I den här farten dras kabeln under, så föreslår antenndjup: masten tar emot på en minut."
        if d.get("mast") else f" Föreslår {d['what']}." if d.get("what") else ""),
    "radio.window_open": lambda d: "Sambandstillfället har börjat. Vi lyssnar.",
    "radio.cable.out": lambda d: f"Flytkabeln ute, vi tar emot på långvåg, cirka {d['minutes']} minuter.",
    "radio.cable.fast": lambda d: "Kapten, radio. Flytkabeln dras under i den här farten, vi tappar "
    f"långvågen. Föreslår fart {VLF_SLOW_KN}.",
    "radio.garbled": lambda d: "Kapten, radio. Långvågen kom in stympad, " + _why_garbled(d["why"])
    + ". Vi lyssnar vidare på omsändningen." + (f" Föreslår {d['what']}." if d.get("what") else ""),
    "radio.message": lambda d: f"Kapten, radio. Radiogram nummer {d['telegram']} från huvudstaben"
    + (", på långvåg." if d.get("via") == "vlf" else ".")
    + (f" Staben frågar om {d['ask']} ska omplaceras. Instämmer ni? Svara: staben ja, eller staben nej."
       if d.get("ask") else ""),
    "radio.move.queued": lambda d: f"Uppfattat. Begäran om omplacering av {d['boat']} sänds vid "
    + (f"sambandstiden kl {d['clock']}" if d.get("clock") else "nästa sambandstid")
    + ", med vårt läge. Vi behöver periskopdjup då. Staben frågar de andra; blir det inget hör vi inget mer.",
    "radio.move.up": lambda d: f"Kapten, radio. Sambandstiden är öppen och begäran om {d['boat']} är inte sänd. "
    "Föreslår periskopdjup.",
    "radio.vote": lambda d: f"Uppfattat, kapten. Jag svarar staben {'ja' if d['yes'] else 'nej'} om {d['boat']}.",
    "radio.suggest.coop": lambda d: f"Kapten, radio. Staben frågar om vi tar {d['task']} tillsammans med {d['mate']}. "
    f"Föreslår att vi svarar ja. Svaret ska vara framme före kl {d['clock']}.",
    "radio.coop.answer": lambda d: f"Uppfattat, kapten. Jag svarar staben {'ja' if d['yes'] else 'nej'} om uppdraget med {d['mate']}."
    + (" Ordern kommer på långvåg." if d["yes"] else ""),
    "radio.signal.mute": lambda d: f"Uppfattat, kapten. Signalerna från {d['boat']} " + ("lämnas inte vidare till er." if d["off"] else "lämnas till er igen."),
    "radio.coop.late": lambda d: f"Kapten, radio. Tiden för svaret om uppdraget med {d['mate']} är ute. Staben ger oss ett eget.",
    "radio.suggest.company": lambda d: f"Kapten, radio. Staben frågar om vi fortsätter tillsammans med {d['mate']}. Föreslår att vi svarar ja.",
    "radio.company.answer": lambda d: f"Uppfattat, kapten. Jag svarar staben {'ja, vi fortsätter' if d['yes'] else 'nej, vi fortsätter inte'} tillsammans "
    f"med {d['mate']}.",
    "radio.company.waits": lambda d: f"Kapten, radio. Staben väntar på svar om {d['mate']} senast kl {d['clock']}: staben ja eller staben nej. Utan svar skiljs vi åt.",
    "radio.company.late": lambda d: f"Kapten, radio. Tiden för svaret till staben om {d['mate']} är ute.",
    "radio.suggest.confirm": lambda d: f"Kapten, radio. Staben vill ha {d['name'] or d['what']} bekräftad senast kl {d['clock']}, och plottet "
    "har en lösning. " + (f"Föreslår rapporten nu, {d['seconds']} sekunder. Risken att de pejlar oss är {d['risk']}." if d["now"]
                          else "Föreslår periskopdjup för att sända den."),
    "radio.confirm.late": lambda d: f"Kapten, radio. Tiden för att bekräfta {d['name'] or d['what']} är ute. Staben räknar inte med den längre.",
    "radio.suggest.decoy": lambda d: "Kapten, radio. Vi är på platsen, och staben vill att fienden pejlar oss här. Föreslår "
    + (f"den fulla rapporten nu, {d['seconds']} sekunder. Sedan djupt och bort." if d["now"] else "periskopdjup för att sända den fulla rapporten."),
    "radio.nothing": lambda d: "Sambandstillfälle: inga nya meddelanden till oss.",
    "radio.missed": lambda d: "Kapten, vi missade sambandstillfället. " + (
        f"Staben sänder om radiogrammen vid nästa, kl {d['next']}." if d.get("next") else
        "Det finns inget fler inplanerat, så det staben sänt når oss inte."),
    "radio.refused": lambda d: f"Kapten, {d['reason']}.",
    "radio.post_done": lambda d: "Kapten, radio. " + (
        "Rapporten från posten är sänd, bevakningen är gjord." if d["sent"] else
        "Vi har bevakat posten i en timme, som staben ville.")
    + (f" Nästa order väntas vid sambandstillfället kl {d['clock']}." if d.get("clock") else ""),
    "radio.task_done": lambda d: "Kapten, radio. " + (
        "Staben har fått rapporten om fraktfartyget." if d["task"] == "frakt" else
        "Bandet med Polarisbåten är det staben ville ha." if d["task"] == "inspelning" else
        "Staben har fått vårt läge och vet vilka fyrar som lyser." if d["task"] == "fyrar" else
        "Staben har fått rapporten om isen." if d["task"] == "råken" else
        "Rapporten är sänd från platsen, och fienden har något att leta efter. Nu bort härifrån." if d["task"] == "avledning" else
        "Staben har fått rapporten om jagarna vid linjen.") + " Uppgiften är löst."
    + (f" Nästa order väntas vid sambandstillfället kl {d['clock']}." if d.get("clock") else ""),
    "radio.suggest.lights": lambda d: f"Kapten, radio. Navigatören har {d['n']} fyrar, och staben väntar på rapporten. Föreslår "
    + (f"kort rapport nu, {d['seconds']} sekunder. Risken att de pejlar oss är {d['risk']}." if d["now"]
       else "periskopdjup för att sända den.") + spot_sv(d),
    "radio.suggest.ice": lambda d: "Kapten, radio. Vi är uppe genom isen vid platsen i ordern, och staben väntar på rapporten. "
    f"Föreslår kort rapport nu, {d['seconds']} sekunder. Risken att de pejlar oss är {d['risk']}." + spot_sv(d),
    "radio.spot_confirm": lambda d: "Kapten, radio. " + (
        f"{_sent_here_sv(d['spot'])}. Sänder vi igen från samma plats lägger de ihop pejlingarna och söker här länge. "
        + (f"Vi borde gå minst {d['spot']['move']} sjömil först." if d["spot"]["move"] else "Platsen står i ordern, så vi får sända så kort vi kan.") if d["spot"]["n"] else
        f"Rapporten tar cirka {d['seconds']} sekunder. Så lång sändning pejlar de säkert, och då söker de här länge. En kort "
        "rapport är säkrare.") + " Svara ja om vi ska sända ändå.",
    "radio.spot_came": lambda d: "Kapten, radio. " + (
        f"De fick tag i oss {minutes(d['minutes'])} efter " if d["why"] != "heard" else
        f"{d['designation']} hördes första gången {minutes(d['minutes'])} efter ")
    + (f"att vi sänt {d['n']} gånger från samma plats. " if d["n"] > 1 else f"vår långa sändning, {d['seconds']} sekunder. ")
    + ("Troligen pejlade de oss då, och sökte där." if d["why"] == "hunted" else
       "Kanske pejlade de oss då, men ett fartyg vi redan hade kan också ha hittat oss." if d["why"] == "hunted_maybe" else
       "Kanske pejlade de oss då, och söker där.") + _next_time_sv(d),
    "radio.sending": lambda d: f"Sänder {KIND_SV[d['kind']]} på kortvåg, {_groups(d['groups'])}, "
    f"cirka {d['seconds']} sekunder. Risken att de pejlar oss är {d['risk']}.",
    "radio.sent": lambda d: ("Rapport" if d["reply"] == "rapport" else "Begäran")
    + " sänd och kvitterad. Staben svarar om en minut, om antennen är uppe." if d.get("reply") else
    "Rapport sänd och kvitterad"
    + (f", {_contacts_sv(d['contacts'])} rapporterade." if d["contacts"] else "."),
    "radio.aborted": lambda d: "Sändningen avbröts, antennen kom under ytan.",
    "radio.prewarn_ice": lambda d: f"Kapten, radio. Sambandstillfälle kl {d['clock']}. Det är is "
    "ovanför oss. " + (f"Navigatören har öppning {d['no']} i bäring {fmt_course(d['bearing'])}, cirka "
                       f"{d['range']} meter. Föreslår att vi går dit." if d.get("no")
                       else "Vi har ingen öppning loggad, vi behöver hitta öppet vatten."),
    "radio.opening_now": lambda d: f"Kapten, radio. Navigatören har {d['kind']} ovanför oss nu, och "
    f"sambandstillfället kl {d['clock']} är inte avklarat. Föreslår att vi stoppar här.",
    "radio.stay": lambda d: "Kapten, radio. " + ("Vi har lyssnat, staben har inte sagt något nytt om läget än, och " if d.get("listened") else "Rapporten är sänd, och ") + (
        f"nästa sambandstid är kl {d['clock']}, om {minutes(d['minutes'])}" if d["minutes"] else "sambandstiden är öppen")
    + ". Vi ligger kvar i öppningen tills vi tagit emot, och jag säger till när vi kan gå ned."
    + (f" Vill ni ned nu: djup {d['depth']}." if d.get("depth") else ""),
    "radio.suggest.air_clear": lambda d: f"Kapten, radio. Flygradarn hördes nära för "
    f"{minutes(d['minutes'])} sedan, och sambandstillfället stänger kl {d['close']}. Föreslår "
    "periskopdjup: radarvarnaren säger om flyget gått, och då sänder vi.",
    "radio.suggest.listen": lambda d: "Kapten, radio. " + (
        "De har skjutit skarpt på oss, och staben har inte sagt att det är krig: läget kan ha ändrats utan att vi hört det."
        if d["why"] == "shot" else
        f"Vi missade sambandstiden kl {d['clock']}, och läget i krisen kan ha ändrats sedan dess.")
    + " Nu är det lugnt. Föreslår antenndjup, så hör vi om staben sänder.",
    "radio.listened": lambda d: "Kapten, radio. Vi har lyssnat, och staben har inte sagt något nytt om läget än."
    + (f" Nästa sambandstid är kl {d['clock']}" + (", så vi ligger kvar på antenndjup till dess." if d.get("stay") else ".") if d.get("clock") else "")
    + (f" Föreslår djup {d['depth']} igen." if d.get("depth") else ""),
    "radio.suggest.listen_down": lambda d: f"Kapten, radio. Sambandstiden är avklarad. Föreslår djup {d['depth']} igen.",
    "radio.intercept.start": lambda d: "Avlyssnar amerikansk trafik, en minut.",
    "radio.intercept.lost": lambda d: "Avlyssningen avbröts, antennen kom under ytan.",
    "radio.intercept": _intercept_sv,
    "radio.suggest.intercept": lambda d: "Kapten, radio. Vi har antennen uppe. Föreslår att vi "
    "avlyssnar den amerikanska trafiken en minut, så vet vi om flyget och jagarna är i närheten.",
    "radio.ice": lambda d: "Kapten, radio. Antennen och flytkabeln kommer inte upp genom isen, vi får "
    "ingen mottagning. "
    "Vi behöver öppet vatten ovanför.",
    "radio.suggest.report": lambda d: (
        f"Kapten, radio. Sambandstiden är öppen och staben väntar vår lägesrapport. Föreslår en kort rapport, "
        f"bara läget, cirka {d['short_s']} sekunder; risken att de pejlar oss är {d['risk']}."
        if d.get("position") and d["now"] else
        "Kapten, radio. Sambandstillfället är öppet och huvudstaben väntar på vår rapport. " + (
            (f"Hela rapporten tar cirka {d['seconds']} sekunder och risken att de pejlar oss är "
             f"{d['risk']}. Föreslår en kort rapport, cirka {d['short_s']} sekunder."
             if d.get("short") else
             f"Föreslår att vi sänder nu. Det tar cirka {d['seconds']} sekunder, och risken att de "
             f"pejlar oss är {d['risk']}.") if d["now"] else
            "Vi måste upp på periskopdjup för att sända. Föreslår periskopdjup.")) + spot_sv(d),
    "radio.suggest.look": lambda d: "Kapten, radio. Vi är på periskopdjup för lägesrapporten. Föreslår en "
    "rundblick i periskopet innan vi sänder: flyg eller fartyg nära ser vi först.",
    "radio.suggest.leave": lambda d: "Kapten, radio. Rapporten är sänd. Pejlade de oss söker flyget och jagarna "
    + (f"här först, och vi är under kölarna. Föreslår att vi lämnar platsen: fart {d['speed']}." if d.get("deep") else
       f"här först. Föreslår djup {d['depth']}, under isens kölar, innan vi går härifrån." if d.get("ice") else
       f"här först. Djupet är redan beordrat. Föreslår att vi lämnar platsen fortare: fart {d['speed']}."
       if d.get("ordered") else
       f"här först. Föreslår att vi lämnar platsen{'' if d.get('no_layer') else ' under skiktet'}: djup {d['depth']}, "
       f"fart {d['speed']}." if not d.get("shallow") else
       "här först. Vi kommer inte djupare än periskopdjup här. Föreslår att vi lämnar platsen ändå: "
       f"fart {d['speed']}." if d["depth"] is None else
       f"här först. Föreslår att vi lämnar platsen så djupt vi kan här: djup {d['depth']}, fart {d['speed']}."),
    "radio.suggest.task_report": lambda d: f"Kapten, radio. Staben vill ha "
    f"{TASK_SV.get(d.get('task'), 'kurs och fart på styrkan')}, och plottet har en lösning på {d['designation']}{_age_sv(d)}. " + (
        whole_sv(d) if d.get("whole") else
        f"Föreslår att vi sänder rapporten nu. Det tar cirka {d['seconds']} sekunder, och risken "
        f"att de pejlar oss är {d['risk']}." if d["now"] else
        "Vi måste upp på periskopdjup för att sända. Föreslår periskopdjup.")
    + escort_sv(d) + spot_sv(d),
    "radio.closing": lambda d: f"Kapten, radio. Sambandstillfället stänger kl {d['clock']}, om "
    f"{minutes(d['minutes'])}, och rapporten är inte sänd. " + _closing_why(d),
    "radio.wait": lambda d: f"Kapten, radio. Sambandstillfälle kl {d['clock']}, men plottet har "
    f"{d['designation']} på " + (f"kanske {nm(d['range'])} sjömil, lösningen är dålig och den kan vara närmare"
                                  if d.get("poor") else f"{nm(d['range'])} sjömil")
    + ". Där uppe ligger vi över skiktet och hörs. "
    "Föreslår att vi väntar på djupet tills den gått längre bort.",
    "radio.wait_attack": lambda d: f"Kapten, radio. Sambandstillfälle kl {d['clock']}, men vi anfaller. "
    "Där uppe hörs vi, och sändningen pejlas. Jag väntar på djupet tills skottet gått.",
    "radio.wait_lost": lambda d: f"Kapten, radio. Sambandstillfälle kl {d['clock']}, men plottet tappade "
    f"{d['designation']} för {minutes(d['minutes'])} sedan, och vi vet inte var den är. Där uppe ligger vi över "
    "skiktet och hörs. Föreslår att vi väntar på djupet en stund.",
    "radio.wait_advice": lambda d: f"Kapten, radio. {WAIT_WHY.get(d['why'], WAIT_WHY['steady'])} Sambandstiden stänger "
    f"kl {d['close']}, och jag säger till när vi kan gå upp.",
    "radio.wait_over": lambda d: "Kapten, radio. Sambandstiden stängde innan vi kunde gå upp." + (
        f" Nästa är kl {d['next']}." if d.get("next") else ""),
    "radio.clear": lambda d: "Kapten, radio. " + (
        "Anfallet är över" if d.get("attack_over") else
        f"Inget hört av {d['designation']} på {minutes(d['quiet'])}" if d.get("quiet") else
        "Plottet har inga hot nära längre" if d.get("none") else
        f"Plottet har nu {d['designation']} på {nm(d['range'])} sjömil")
    + (f", och sambandstillfället stänger kl {d['close']}" if d.get("close") else "")
    + f". {'Jag föreslår igen' if d.get('again') else 'Föreslår'} {d.get('what', 'antenndjup')}.",
    "radio.listen": lambda d: "Lyssnar på kortvåg efter Moskva.",
    "radio.listen.lost": lambda d: "Tappade Moskva, antennen kom under ytan.",
    "radio.moscow": lambda d: f"Kapten, radio. Radio Moskva hörs, remsa nummer {d['telegram']}.",
    "radio.moscow.silent": lambda d: "Kapten, radio. Moskva tiger, bara bärvågen.",
    "radio.kennedy": lambda d: "Kapten, radio. USA:s president Kennedy talar till nationen, på alla deras stationer. Jag lägger honom i "
    "högtalaren. Översättningen står i loggen.",
    "radio.kennedy.short": lambda d: f"Kapten, radio. USA:s president Kennedy har talat till nationen{f", kl {d['clock']}" if d.get('clock') else ''}. "
    "Robotarna på Kuba är upptäckta, USA inför karantän mot ön, och en kärnvapenrobot därifrån räknas som ett sovjetiskt angrepp. "
    "Vi har talet på band i radiohytten.",
    "radio.kennedy.again": lambda d: "Bandet med Kennedys tal, i högtalaren.",
    "radio.status": lambda d: (
        f"Sambandstillfället pågår, från {d['open']} till {d['until']}. " if d.get("open")
        else f"Nästa sambandstillfälle kl {d['next']}. " if d.get("next")
        else "Inga fler sambandstillfällen inplanerade. ")
    + ("Inga meddelanden mottagna." if d["received"] == 0
       else "1 meddelande mottaget." if d["received"] == 1
       else f"{d['received']} meddelanden mottagna.")
    + (f" Senaste: {d['last']}" if d.get("last") else ""),
}
phrases.register(PHRASES)


def _ru_leave(d: dict) -> str:
    """Lämna platsen efter en sändning: djupet och farten."""
    speed = R.count(d["speed"], R.KNOT)
    if d.get("ordered"):
        return f"будут здесь. Глубина уже задана. Предлагаю уйти с места быстрее: ход {speed}."
    if d["depth"] is None:
        return f"будут здесь. Глубже перископной здесь нельзя. Предлагаю всё равно уйти с места: ход {speed}."
    if d.get("deep"):
        return f"будут здесь, а мы уже ниже килей. Предлагаю уйти с места: ход {speed}."
    depth = R.count(d["depth"], R.METER)
    if d.get("ice"):
        return f"будут здесь. Предлагаю сначала глубину {depth}, ниже килей."
    if d.get("shallow"):
        return f"будут здесь. Предлагаю уйти с места, глубже здесь нельзя: глубина {depth}, ход {speed}."
    return f"будут здесь. Предлагаю уйти с места{'' if d.get('no_layer') else ' под слой скачка'}: глубина {depth}, ход {speed}."


RU_PHRASES = {
    "radio.refused": lambda d: f"{R.CAPTAIN}, радист. Выполнить не могу.",
    "radio.post_done": lambda d: f"{R.CAPTAIN}, радист. " + (
        "Донесение с поста передано, задание выполнено." if d["sent"] else
        "Час на посту прошёл, задание выполнено.") + " Ждём нового приказа.",
    "radio.task_done": lambda d: f"{R.CAPTAIN}, радист. " + (
        "Штаб получил донесение о транспорте." if d["task"] == "frakt" else
        "Запись ракетоносца готова." if d["task"] == "inspelning" else
        "Штаб получил донесение о маяках." if d["task"] == "fyrar" else
        "Штаб получил донесение о льде." if d["task"] == "råken" else
        "Донесение передано с заданного места, противник пойдёт сюда." if d["task"] == "avledning" else
        "Штаб получил донесение об эсминцах на линии.") + " Задание выполнено.",
    "radio.suggest.lights": lambda d: f"{R.CAPTAIN}, радист. Штаб ждёт донесение о маяках. Предлагаю "
    + ("передать короткое донесение." if d["now"] else "всплыть под перископ для передачи."),
    "radio.suggest.ice": lambda d: f"{R.CAPTAIN}, радист. Мы всплыли во льдах на заданном месте, штаб ждёт донесения. "
    "Предлагаю передать короткое донесение.",
    "radio.intercept.start": lambda d: "Есть, слушаем американский трафик, одну минуту.",
    "radio.intercept.lost": lambda d: "Перехват прерван, антенна ушла под воду.",
    "radio.intercept": _intercept_ru,
    "radio.suggest.intercept": lambda d: f"{R.CAPTAIN}, радист. Антенна поднята. Предлагаю минуту "
    "послушать американский трафик, узнаем, нет ли рядом самолётов и эсминцев.",
    "radio.suggest.listen": lambda d: f"{R.CAPTAIN}, радист. " + (
        "По нам применили боевое оружие. " if d["why"] == "shot" else f"Мы пропустили сеанс связи в {d['clock']}. ")
    + "Обстановка могла измениться. Предлагаю подвсплыть и послушать штаб.",
    "radio.listened": lambda d: f"{R.CAPTAIN}, радист. Прослушали, штаб пока ничего нового не сообщил."
    + (f" Сеанс связи в {d['clock']}, остаёмся на антенной глубине." if d.get("stay") else "")
    + (f" Предлагаю глубину {R.count(d['depth'], R.METER)}." if d.get("depth") else ""),
    "radio.suggest.listen_down": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи окончен. Предлагаю глубину {R.count(d['depth'], R.METER)}.",
    "radio.suggest.air_clear": lambda d: f"{R.CAPTAIN}, радист. Самолёт слышали рядом "
    f"{R.count(d['minutes'], R.MINUTE_ACC)} назад, сеанс связи кончается в {d['close']}. Предлагаю "
    "перископную глубину: станция предупреждения покажет, ушёл ли самолёт, и тогда передадим.",
    "radio.prewarn_ice": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}. Над нами лёд. "
    + (f"У штурмана полынья {d['no']}, пеленг {R.course(d['bearing'])}, около "
       f"{R.count(d['range'], R.METER, "gen")}. Предлагаю идти туда." if d.get("no")
       else "Полыней не отмечено, нужно искать чистую воду."),
    "radio.opening_now": lambda d: f"{R.CAPTAIN}, радист. Над нами {R.ice_kind(d['kind'])}, а сеанс связи в "
    f"{d['clock']} ещё не прошёл. Предлагаю остановиться здесь.",
    "radio.stay": lambda d: f"{R.CAPTAIN}, радист. " + ("Прослушали, штаб пока ничего нового не сообщил, " if d.get("listened") else "Донесение передано, ") + (f"сеанс связи в {d['clock']}" if d["minutes"] else "идёт сеанс связи")
    + ". Остаёмся в полынье, пока не примем. Доложу, когда можно погружаться.",
    "radio.ice": lambda d: f"{R.CAPTAIN}, радист. Антенны подо льдом, приёма нет. "
    "Нужна чистая вода над нами.",
    "radio.status": lambda d: (
        f"Идёт сеанс связи, с {d['open']} до {d['until']}. " if d.get("open")
        else f"Следующий сеанс связи в {d['next']}. " if d.get("next")
        else "Сеансов связи больше не запланировано. ")
    + f"Принято радиограмм: {d['received']}.",
    "radio.prewarn": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}. " + (
        "Штаб ждёт донесения о месте. Нужна перископная глубина и короткое донесение." + _after_ru(d)
        if d.get("report") else
        f"Донесение передаём, нужна перископная глубина, {R.count(PERISCOPE_DEPTH, R.METER)} или меньше."
        if d.get("send") else f"Нужна глубина под антенну, {R.count(ANTENNA_DEPTH, R.METER)} или меньше."),
    "radio.prewarn_vlf": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}. Примем на "
    "сверхдлинных волнах на плавающую антенну." + (
        " Предлагаю " + " и ".join(w for w, on in (("подвсплыть", d.get("up")), ("сбавить ход", d.get("slow")))
                                   if on) + "." if d.get("what") else ""),
    "radio.window_open": lambda d: "Сеанс связи начался. Слушаем.",
    "radio.cable.out": lambda d: "Плавающая антенна выпущена, принимаем на сверхдлинных волнах.",
    "radio.cable.fast": lambda d: f"{R.CAPTAIN}, радист. На этом ходу антенну притапливает. "
    "Предлагаю сбавить ход.",
    "radio.garbled": lambda d: f"{R.CAPTAIN}, радист. Приём на сверхдлинных волнах искажён, "
    "ждём повтора." + (" Предлагаю " + " и ".join(
        w for w, on in (("подвсплыть", "depth" in d["why"]), ("сбавить ход", "speed" in d["why"])) if on)
        + "." if d.get("what") else ""),
    "radio.message": lambda d: f"{R.CAPTAIN}, радист. Радиограмма из Главного штаба"
    + (" на сверхдлинных волнах." if d.get("via") == "vlf" else ".")
    + (" Штаб спрашивает, согласны ли вы на перевод другой лодки." if d.get("ask") else ""),
    "radio.move.queued": lambda d: "Есть. Запрос о переводе лодки передадим в ближайший сеанс связи.",
    "radio.move.up": lambda d: f"{R.CAPTAIN}, радист. Идёт сеанс связи, запрос о переводе лодки не передан. "
    "Предлагаю перископную глубину.",
    "radio.vote": lambda d: f"Есть. Отвечаем штабу: {'согласны' if d['yes'] else 'не согласны'}.",
    "radio.suggest.coop": lambda d: f"{R.CAPTAIN}, радист. Штаб спрашивает, берём ли мы задание вместе с другой нашей лодкой. Предлагаю "
    "ответить согласием.",
    "radio.coop.answer": lambda d: f"Есть. Отвечаем штабу: {'согласны' if d['yes'] else 'не согласны'}.",
    "radio.signal.mute": lambda d: "Есть. " + ("Сигналы от этой лодки не докладывать." if d["off"] else "Сигналы от этой лодки снова докладывать."),
    "radio.coop.late": lambda d: f"{R.CAPTAIN}, радист. Время ответа штабу истекло. Получим своё задание.",
    "radio.suggest.company": lambda d: f"{R.CAPTAIN}, радист. Штаб спрашивает, продолжаем ли мы вместе с другой нашей лодкой. Предлагаю "
    "ответить согласием.",
    "radio.company.answer": lambda d: f"Есть. Отвечаем штабу: {'согласны' if d['yes'] else 'не согласны'}.",
    "radio.company.waits": lambda d: f"{R.CAPTAIN}, радист. Штаб ждёт ответа, продолжаем ли мы вместе с другой нашей лодкой.",
    "radio.company.late": lambda d: f"{R.CAPTAIN}, радист. Время ответа штабу истекло.",
    "radio.suggest.confirm": lambda d: f"{R.CAPTAIN}, радист. Штаб просит подтвердить "
    + (f"{R.contact(d['name'])}" if d["name"] else "конвой") + ". Есть решение. " + (
        f"Предлагаю передать сейчас, около {R.count(d['seconds'], R.SECOND, "gen")}. Риск пеленгации {RISK_RU[d['risk']]}." if d["now"] else
        "Предлагаю всплыть под перископ для передачи."),
    "radio.confirm.late": lambda d: f"{R.CAPTAIN}, радист. Время ответа штабу истекло. Подтверждения не было.",
    "radio.suggest.decoy": lambda d: f"{R.CAPTAIN}, радист. Мы на заданном месте, противник должен нас запеленговать. Предлагаю "
    + ("передать полное донесение." if d["now"] else "всплыть под перископ для передачи."),
    "radio.nothing": lambda d: "Сеанс связи: новых радиограмм для нас нет.",
    "radio.missed": lambda d: f"{R.CAPTAIN}, мы пропустили сеанс связи. " + (
        f"Штаб повторит радиограммы в {d['next']}." if d.get("next") else
        "Сеансов больше нет, радиограммы до нас не дойдут."),
    "radio.listen": lambda d: "Есть, слушаем Москву на коротких волнах.",
    "radio.listen.lost": lambda d: "Москву потеряли, антенна ушла под воду.",
    "radio.moscow": lambda d: d["ru"],
    "radio.kennedy": lambda d: f"{R.CAPTAIN}, радист. Президент США Кеннеди обращается к нации. Включаю громкоговоритель.",
    "radio.kennedy.short": lambda d: f"{R.CAPTAIN}, радист. Президент США Кеннеди выступил по радио и объявил карантин Кубы. Запись есть в "
    "радиорубке.",
    "radio.kennedy.again": lambda d: "Есть, запись речи Кеннеди.",
    "radio.moscow.silent": lambda d: f"{R.CAPTAIN}, радист. Только несущая. Москва молчит.",
    "radio.sending": lambda d: f"Есть, передаём {KIND_RU[d['kind']]} на коротких волнах, "
    f"{R.count(d['groups'], ('группа', 'группы', 'групп'))}, около {R.count(d['seconds'], R.SECOND, "gen")}. "
    f"Риск пеленгации {RISK_RU[d['risk']]}.",
    "radio.sent": lambda d: ("Донесение передано" if d["reply"] == "rapport" else "Запрос передан")
    + ". Ждём ответа штаба, антенну не опускать." if d.get("reply") else
    "Донесение передано, квитанция получена.",
    "radio.aborted": lambda d: "Передача прервана, антенна ушла под воду.",
    "radio.closing": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи закончится через "
    f"{R.count(d['minutes'], R.MINUTE_ACC)}, донесение не передано. " + _closing_why_ru(d),
    "radio.wait": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}, но "
    f"{R.contact(d['designation'])} в {R.dec(d['range'], R.MILE, "prep")}. Предлагаю ждать на глубине.",
    "radio.wait_attack": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}, но мы в атаке. "
    "Ждём на глубине до залпа.",
    "radio.wait_lost": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи в {d['clock']}, но "
    f"{R.contact(d['designation'])} потеряли {R.count(d['minutes'], R.MINUTE_ACC)} назад. Предлагаю ждать на глубине.",
    "radio.wait_advice": lambda d: f"{R.CAPTAIN}, радист. Связь подождёт, наверх пока нельзя. Сеанс до {d['close']}.",
    "radio.wait_over": lambda d: f"{R.CAPTAIN}, радист. Сеанс закончился, подвсплыть не успели."
    + (f" Следующий в {d['next']}." if d.get("next") else ""),
    "radio.clear": lambda d: f"{R.CAPTAIN}, радист. " + (
        "Атака окончена. " if d.get("attack_over") else
        f"{R.contact(d['designation']).capitalize()} не слышно {R.count(d['quiet'], R.MINUTE_ACC)}. "
        if d.get("quiet") else "Угрозы рядом больше нет. " if d.get("none") else
        f"{R.contact(d['designation']).capitalize()} теперь в {R.dec(d['range'], R.MILE, "prep")}. ")
    + ("Ещё раз предлагаю подвсплыть." if d.get("again") else "Предлагаю подвсплыть."),
    "radio.suggest.look": lambda d: f"{R.CAPTAIN}, радист. Мы на перископной глубине для донесения. Предлагаю "
    "осмотреться в перископ перед передачей.",
    "radio.suggest.leave": lambda d: f"{R.CAPTAIN}, радист. Донесение передано. Если нас запеленговали, искать "
    + _ru_leave(d),
    "radio.suggest.task_report": lambda d: f"{R.CAPTAIN}, радист. Штаб ждёт "
    f"{TASK_RU.get(d.get('task'), 'курс и скорость отряда')}. Есть решение: {R.contact(d['designation'])}{_age_ru(d)}. " + (
        f"Предлагаю передать {'только о ней' if d.get('whole') else 'сейчас'}, около {R.count(d['seconds'], R.SECOND, "gen")}. Риск пеленгации "
        f"{RISK_RU[d['risk']]}." if d["now"] else
        "Для передачи нужна перископная глубина. Предлагаю всплыть под перископ.")
    + escort_ru(d) + spot_ru(d),
    "radio.suggest.report": lambda d: f"{R.CAPTAIN}, радист. Сеанс связи идёт, штаб ждёт донесения. " + (
        f"Предлагаю короткое донесение о месте, около {R.count(d['short_s'], R.SECOND, "gen")}. Риск пеленгации "
        f"{RISK_RU[d['risk']]}." if d.get("position") and d["now"] else
        (f"Полное донесение около {R.count(d['seconds'], R.SECOND, "gen")}, риск пеленгации "
         f"{RISK_RU[d['risk']]}. Предлагаю короткое донесение, около "
         f"{R.count(d['short_s'], R.SECOND, "gen")}." if d.get("short") else
         f"Предлагаю передать сейчас, около {R.count(d['seconds'], R.SECOND, "gen")}. Риск пеленгации "
         f"{RISK_RU[d['risk']]}.") if d["now"] else
        "Для передачи нужна перископная глубина. Предлагаю всплыть под перископ.") + spot_ru(d),
    "radio.spot_confirm": lambda d: f"{R.CAPTAIN}, радист. " + (
        "Отсюда уже передавали. Если передать снова, искать здесь будут долго. " + ("Лучше сначала отойти." if d["spot"]["move"] else "Место указано в приказе, передавать надо коротко.") if d["spot"]["n"] else
        "Донесение длинное, нас запеленгуют, искать здесь будут долго. Короткое донесение безопаснее.")
    + " Ответьте да, если всё-таки передаём.",
    "radio.spot_came": lambda d: f"{R.CAPTAIN}, радист. " + (
        "Нас обнаружили" if d["why"] != "heard" else f"{R.contact(d['designation']).capitalize()} впервые услышали")
    + f" через {R.count(d['minutes'], R.MINUTE_ACC)} после наших передач. "
    + ("Вероятно, нас тогда запеленговали." if d["why"] == "hunted" else "Возможно, нас тогда запеленговали.")
    + (" Впредь передаём коротко и меняем место." if d.get("short", True) and d["move"] else
       " Впредь передаём коротко." if d.get("short", True) else " Впредь меняем место." if d["move"] else ""),
}
phrases.register_ru(RU_PHRASES)
