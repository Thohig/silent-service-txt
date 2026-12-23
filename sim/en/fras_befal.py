"""Befälets fraser på engelska: starpom, kärnvapenrådet, vakthavande, mässen och kallelsen till centralen
(`sim/stations/starpom.py`, `council.py`, `officer.py`, `mess.py`, `mess_talk.py`, `rooms.py`)."""
from __future__ import annotations

import re
from typing import Any

from ..russian import ru
from ..war import AWAY
from . import fraser, tr
from .fras_allmant import cap, quality
from .tal import count, fmt_course, hours, knots, minutes, nm, plural


# --- starpom --------------------------------------------------------------------------
def reason_text(d: dict[str, Any]) -> str:
    """Varför starpom väcker kaptenen, i en mening."""
    k = d["kind"]
    if k == "contact":
        s = f"New contact {d['designation']}, {tr(d['label'])}, bearing {fmt_course(d['bearing'])}"
        if d.get("range") is not None:
            s += f", about {nm(d['range'])} miles ({quality(d['quality'])})"
        return s + "."
    if k == "civil":
        return f"{d['designation']}, {tr(d['label'])}, on the plot."
    if k == "hunted":
        return "Sonar hears signs that the enemy probably has contact on us."
    if k == "alarm":
        return f"Alarm: {utan_tilltal(d['text'])}"
    if k == "convoy":
        return "Plot holds a convoy."
    if k == "big":
        return f"Sonar hears a large ship, {d['designation']}."
    if k == "telegram":
        return f"Signal number {d['number']} from the staff."
    if k == "time":
        return f"By the order, {minutes(d['minutes'])} left."
    if k == "wake_at":
        return f"It's {d['clock']}, you asked to be called."
    if k == "attack":
        return (f"We're in firing position on {d['designation']} in about {minutes(d['minutes'])}. "
                "Firing is your decision.")
    if k == "target":
        return (f"{d['designation']}, {tr(d['label'])}, about {nm(d['range'])} miles. "
                "In firing range soon; firing is your decision.")
    if k == "window":
        return f"Radio schedule at {d['clock']}. The order requires the report."
    if k == "suggestion":
        return f"{tr(d['who'])} recommends: {tr(d['proposed'])}.{_quoted(d)} That decision is yours."
    if k == "phone_order":
        return (f"{tr(d['who'])} recommends: {tr(d['proposed'])}.{_quoted(d)} You ordered {tr(d['ordered'])} "
                f"at {d['clock']}. That decision is yours.")
    return ""


_ADDRESS = re.compile(r"^(?:Captain|Tovarisjtj komandir)[,!]\s*(?:(?:sonar|plot|navigator|engine room|trim|radio|torpedo room|"
                      r"officer of the watch|starpom|control|damage control)[.!:,]\s*)?", re.I)


def utan_tilltal(text: str) -> str:
    """Rapporten utan "Captain, sonar.": när någon annan citerar den."""
    ut = _ADDRESS.sub("", text).strip()
    return ut[:1].upper() + ut[1:]


def suggestion_why(why: dict | None) -> str:
    """Stationens förslag som det låter på engelska, utan tilltalet och ja-ordern (`starpom.suggestion_why`)."""
    if not why:
        return ""
    phrase = STARPOM.get(why["type"]) or fraser().get(why["type"])
    return utan_tilltal(phrase(why["data"])) if phrase else ""


def _quoted(d: dict) -> str:
    q = suggestion_why(d.get("why"))
    return f' He says: "{q}"' if q else ""


def _why_not(d: dict) -> str:
    """Varför starpom säger nej till ett förslag: det går emot ordern."""
    w = d["why"]
    if w == "attack":
        return f"We're holding course for the firing position on {d['designation']}, as ordered."
    if w == "follow":
        return f"We're trailing {d['designation']}; the navigator is steering."
    if w == "report":
        return "Radio needs the mast for the radio schedule; the order requires the report."
    return ""


def _reasons(d: dict) -> str:
    return " ".join(reason_text(r) for r in d.get("reasons", ()))


def _standing(d: dict) -> str:
    return f"depth {d['depth']:.0f} meters, course {fmt_course(d['course'])}, speed {knots(d['speed'])}"


def _decisions(d: dict) -> str:
    ds = d.get("decisions") or []
    if not ds:
        return "No decisions since the last call."
    return "Since the last call: " + "; ".join(f"{c} {tr(o)}" for c, o in ds) + "."


def _friends(d: dict) -> list[str]:
    """De andra av våra båtar som staben meddelat i området: en mening, ingenting utan dem."""
    n = d.get("friendly_boats", 0)
    return [f"The staff has {count(n, 'other boat', 'other boats')} of ours in the area."] if n else []


def _report(d: dict) -> str:
    out = [f"Captain, starpom. We're at {_standing(d)}."] + situation(d) + _friends(d)
    out.append(_decisions(d))
    if d.get("reasons"):
        out.append(_reasons(d))
    out.append("Carrying on as ordered.")
    return " ".join(out)


def _handback(d: dict) -> str:
    out = [f"Captain, starpom. {ru('Komandovanie sdal')}, you have the conn. We're at {_standing(d)}."]
    if d.get("moved_nm"):
        out.append(f"I've moved the boat {nm(d['moved_nm'])} miles on course {fmt_course(d['moved_course'])}, "
                   "clear of other ships; the DR has been carried there.")
    if d.get("reasons"):
        out.append(_reasons(d))
    out += situation(d) + _friends(d)
    out.append(_decisions(d))
    return " ".join(out)


STARPOM = {
    "xo.took": lambda d: f"{ru('Komandovanie prinjal')}. I have the conn, Captain. We're holding {_standing(d)}. "
    "I'll call you if anything happens.",
    "xo.already": lambda d: "Captain, I already have the conn.",
    "xo.captain_has": lambda d: "Captain, you have the conn.",
    "xo.not_in_command": lambda d: "Captain, you still have the conn. Hand it over to me first.",
    "xo.time_refused": lambda d: "Captain, the watch only goes that fast when I have the conn and you're resting.",
    "xo.accept": lambda d: f"{tr(d['who'])} recommends: {tr(d['proposed'])}. Carry it out.",
    "xo.decline": lambda d: f"{tr(d['who'])} recommends: {tr(d['proposed'])}. No. {_why_not(d)}",
    "xo.report": _report,
    "xo.handback": _handback,
    "xo.ring": lambda d: "The phone is ringing: the control room (`answer`).",
    "xo.call": lambda d: "Captain, starpom. " + _reasons(d),
    "xo.orderly": lambda d: "A knock at the door. The messenger: Comrade Captain, the starpom asks you to call the control "
    "room. " + _reasons(d),
    "xo.danger": lambda d: f"On the loudspeaker: {ru('Komandir, v tsentralnyj')}! Captain to the control room! "
    + _reasons(d),
    "xo.phone.silent": lambda d: "Captain, starpom. Nobody has called, the situation is unchanged.",
    "xo.sleep": lambda d: "Understood, Captain. Sleep well, I'll call you.",
    "xo.wake_at": lambda d: f"Understood, Captain. I'll call you at {d['clock']}.",
    "xo.mess": lambda d: "Understood, Captain. I have the conn; I'll ring the wardroom if anything happens.",
    "xo.mess_left": lambda d: "Understood, Captain.",
}


# --- kärnvapenrådet -------------------------------------------------------------------
def _charges(d: dict) -> str:
    if d["attacked"]:
        return f"we're under attack with live depth charges (judgment {quality(d['q'])})"
    if d["signal_only"]:
        return f"what we've heard close by is signal charges (judgment {quality(d['q'])})"
    return "no depth charges close to us"


def _no_charges_clause(d: dict) -> str:
    """Som bisats: `and there have been no …` låter fel med de andra två."""
    return _charges(d) if d["attacked"] or d["signal_only"] else f"there are {_charges(d)}"


FORBIDDEN = "The order forbids the nuclear warhead"
ZAMPOLIT_WHY = {
    "forbidden": lambda d: f"{FORBIDDEN} ({tr(d['source'])}).",
    "authorized": lambda d: f"Moscow has given permission ({tr(d['source'])}).",
    "condition_met": lambda d: f"The staff's condition is met: {_charges(d)}. The Party demands that we defend ourselves.",
    "condition_unmet": lambda d: f"The staff's condition is not met: {_charges(d)}.",
    "attacked": lambda d: f"We have no order, but {_no_charges_clause(d)}. This may be war.",
    "cut_off": lambda d: "Moscow is silent and they won't let us go. The war may have begun, and then there is no one left "
    "to give us the order.",
    "no_order": lambda d: f"We have no order from Moscow, and {_no_charges_clause(d)}.",
}
STARPOM_WHY = {
    "forbidden": lambda d: f"{FORBIDDEN} ({tr(d['source'])}).",
    "authorized": lambda d: f"Moscow has given permission ({tr(d['source'])}).",
    "condition_met": lambda d: f"The staff's condition is met, and that is certain: {_charges(d)}.",
    "condition_unsure": lambda d: f"The condition requires live depth charges, and we don't know that for certain: "
    f"{_charges(d)}.",
    "no_order": lambda d: f"We have no order from Moscow, and {_no_charges_clause(d)}.",
    "signals": lambda d: "They're dropping signal charges. That is no attack, and we have no order from Moscow.",
    "attack_unsure": lambda d: f"We have no order, and we don't know for certain that the charges are live: {_charges(d)}.",
    "ask_staff": lambda d: "We're under live attack, but we can reach the staff. It's for Moscow to answer, not for us to "
    "guess.",
    "attacked_cut_off": lambda d: "We're under live attack, that is certain, the hull is damaged and we can't reach the "
    "staff.",
    "not_damaged": lambda d: "We're under live attack and can't reach the staff, but the hull is holding. Without an order "
    "from Moscow we don't fire. We can still get clear.",
}
WORN = {"reactor": "The reactor is down", "battery": "The battery is low", "hull": "The hull is damaged",
        "water": "We have water in the boat", "smoke": "The air is full of smoke"}


def _held(d: dict) -> str:
    worn = f" {WORN[d['worn']]}." if d.get("worn") else ""
    order = ("The order forbids it, but the order was written before this." if d["forbidden"] else
             "The order says Moscow is to give it, but Moscow can't be heard.")
    times = {1: "once", 2: "twice"}.get(d["drops"]) or count(d["drops"], "time")
    return (f"Comrade Captain, zampolit. They've held us down for {hours(d['hunt_s'])} and dropped charges {times}. Moscow "
            f"hasn't been heard for {hours(d['silent_s'])}.{worn} The war may have begun without our knowing it. I raise "
            f"the question of the nuclear warhead. {order}")


def _held_answer(d: dict) -> str:
    what = ("They're dropping signal charges. It's no attack, they want us up." if d["sure"] else
            "They sound like signal charges. I don't think it's an attack, they want us up.")
    return (f"Comrade Captain, starpom. {what} If we go up the patrol is over, but no one has fired. If we fire, it can't "
            "be taken back. We can also hold out. You choose, Captain.")


def _key(d: dict) -> str:
    return "I am turning my key." if d["yes"] else "I am not turning my key."


REFUSED = {"zampoliten": "the zampolit has not turned his key", "starpom": "the starpom has not turned his key",
           "zampoliten och starpom": "the zampolit and the starpom have not turned their keys"}
COUNCIL = {
    "council.raised": _held,
    "council.raised.answer": _held_answer,
    "council.called": lambda d: "Zampolit here. The starpom is on his way to the control room.",
    "council.zampolit": lambda d: f"Comrade Captain, zampolit. {ZAMPOLIT_WHY[d['why']](d)} {_key(d)}",
    "council.starpom": lambda d: f"Comrade Captain, starpom. {STARPOM_WHY[d['why']](d)} {_key(d)}",
    "council.keys": lambda d: f"Torpedo room. All three keys turned. The nuclear warhead in tube {d['tube']} is armed for "
    f"{minutes(d['minutes'])}. Firing on your order, Captain.",
    "council.refused": lambda d: f"Torpedo room. The nuclear warhead stays safed: {REFUSED[d['who']]}.",
    "council.no_t5": lambda d: "Captain, zampolit. No tube is loaded with a nuclear warhead. "
    + ("The torpedo room has a T-5 in reserve." if d["reserve"] else "We have none aboard."),
    "council.again": lambda d: f"Captain, zampolit. The council was held {minutes(d['minutes'])} ago and nothing has "
    "changed.",
    "council.pending": lambda d: "The council is already gathering, Captain.",
    "council.expired": lambda d: "Torpedo room. The time on the keys has run out. The nuclear warhead is safed again.",
    "council.suggest": lambda d: "Captain, starpom. Instead: "
    + ("send a short report and ask the staff." if d["why"] == "ask_staff" else
       f"go {'deep' if d['order'] == AWAY else 'down'} and break contact, {tr(d['order'])}."),
}


# --- vakthavande ----------------------------------------------------------------------
STRENGTH = {"svag": "weak", "medel": "medium", "stark": "strong", "mycket stark": "very strong"}


def _names(ds: list[str]) -> str:
    return ds[0] if len(ds) == 1 else ", ".join(ds[:-1]) + " and " + ds[-1]


def situation(d: dict) -> list[str]:
    """Konvoj, kontakter och besticket, mening för mening (`officer.situation`)."""
    out: list[str] = []
    c = d.get("convoy")
    if c:
        line = (f"Plot holds the convoy: {_names(c['members'])}"
                + (f", with escort {_names(c['escorts'])}" if c["escorts"] else "")
                + f". Center bearing {fmt_course(c['bearing'])}, about {nm(c['range'])} miles")
        if c["quality"] is not None:
            line += (f", base course {fmt_course(c['course'])}, speed {knots(round(c['speed']))}, "
                     f"solution {quality(c['quality'])}.")
        else:
            line += (f", present leg course about {fmt_course(round(c['course'] / 5) * 5)}, "
                     f"speed about {knots(round(c['speed']))}. We don't have the base course yet.")
        out.append(line)
    for t in d["contacts"]:
        where = f"bearing {fmt_course(t['bearing'])}"
        if t.get("range") is not None:
            where += f", about {nm(t['range'])} miles ({quality(t['quality'])})"
        out.append(f"{t['designation']}, {tr(t['label'])}, {where}.")
    if d["civil"]:
        out.append(f"Also {count(d['civil'], 'civilian ship')} on the plot.")
    if not c and not d["contacts"]:
        out.append("No contacts right now.")
    if d.get("sigma") is not None:
        out.append(f"The DR is good to {nm(d['sigma'])} miles.")
    return out


def _briefing(d: dict) -> str:
    """Lägesrapporten när kaptenen tar befälet efter vakten före (kort variant)."""
    return " ".join([f"Captain, officer of the watch. You have the conn. We've been under way {minutes(d['minutes'])}, now "
                     f"{_standing(d)}."] + situation(d))


def _photo_nothing(d: dict) -> str:
    return ("Captain, the pictures show nothing. "
            + ("Fog hides the anchorage." if d.get("fog") else "The anchorage is too far off." if d.get("far") else
               "No ships in sight.") + ("" if d["day"] else " It's too dark."))


def _esm(d: dict) -> str:
    txt = f"Radar warning receiver: radar bearing {fmt_course(d['bearing'])}, signal {STRENGTH[d['strength']]}."
    if d["strength"] == "mycket stark":
        txt += " They can see our masts!" if d.get("masts", True) else " If we put up the masts, they'll see them."
    return txt


def _none(d: dict) -> str:
    if d.get("station"):
        return f"Captain, officer of the watch. {tr(d['station'])} has nothing to recommend right now."
    if d.get("other"):
        return "Captain, officer of the watch. Nothing else to recommend right now."
    return ("Captain, officer of the watch. No recommendations right now"
            + (", all is quiet." if d.get("calm", True) else "."))


def _fire_look(d: dict) -> str:
    age = "" if d["age"] is None else minutes(max(1, round(d["age"] / 60)))
    return (f"Captain, officer of the watch. {d['designation']} is {nm(d['range'])} miles off, soon in firing position. "
            + (f"Our last look at it was {age} ago. " if age else "We haven't seen it through the periscope. ")
            + "Recommend a look before the shot, so the solution is fresh."
            + (f" Note, destroyer {d['escort']} at {nm(d['escort_range'])} miles: the mast may be seen."
               if d.get("escort") else ""))


OFFICER = {
    "off.hush": lambda d: "Silence in the boat. No tools, no hatches, only what is necessary. Keep reports low.",
    "off.hush.end": lambda d: "Silence lifted. Normal routine in the boat.",
    "off.briefing": _briefing,
    "off.situation": lambda d: " ".join([f"Captain, officer of the watch. {cap(_standing(d))}."] + situation(d)),
    "off.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "off.salvo_away": lambda d: "Captain, officer of the watch. The salvo is fired, the torpedoes are running and will be "
    "there within a minute.",
    "off.no_salvo": lambda d: "Captain, officer of the watch. The salvo was not fired: "
    + ("a neutral ship lay in the line of fire when we had the solution" if d.get("neutral") else
       "we got no firing solution") + ". No torpedoes in the water.",
    "off.battle_stations": lambda d: f"{ru('Boevaja trevoga')}! Battle stations, all hands to battle stations. The enemy "
    "probably has contact on us.",
    "off.periscope.net": lambda d: "Periscope: a line of small buoys across the fairway, nearest bearing "
    f"{fmt_course(d['bearing'])}, about {nm(d['range'])} miles. A net! "
    f"The gate, bearing {fmt_course(d['gate_bearing'])}, is "
    + ("open." if d["gate_open"] else "closed."),
    "off.photo.start": lambda d: "Up periscope, camera ready. Photographing.",
    "off.photo.aborted": lambda d: "Captain, we went below periscope depth. No pictures.",
    "off.photo.nothing": _photo_nothing,
    "off.photo.done": lambda d: f"Pictures taken, Captain. {cap(count(d['count'], 'ship'))} at anchor at about "
    f"{nm(d['range'])} miles. Picture quality is {tr(d['quality'])}" + ("." if d["day"] else ", in the dark.")
    + " Down periscope.",
    "off.suggest.photo_up": lambda d: f"Captain, officer of the watch. By the DR we're about {nm(d['range'])} miles from "
    "the anchorage. Recommend periscope depth for a look and pictures"
    + ("." if d["day"] else ", but in the dark we have to get close."),
    "off.suggest.photo_look": lambda d: "Captain, officer of the watch. The anchorage should lie about "
    f"{nm(d['range'])} miles off. Recommend a periscope sweep.",
    "off.suggest.photo": lambda d: f"Captain, officer of the watch. The anchorage is about {nm(d['range'])} miles off, "
    f"close enough for a {tr(d['quality'])} picture. Recommend we photograph it.",
    "off.radar.start": lambda d: "Radar transmitting. One sweep.",
    "off.radar.contact": lambda d: f"Radar: {d['designation']} bearing {fmt_course(d['bearing'])}, range "
    f"{nm(d['range'])} miles.",
    "off.radar.none": lambda d: "Radar: no echoes within twelve miles.",
    "off.esm.same": lambda d: "Radar warning receiver: " + ("same radar as before." if d["n"] == 1 else
                                                            f"same {d['n']} radars as before."),
    "off.esm": _esm,
    "off.esm.air": lambda d: f"Radar warning receiver: aircraft radar bearing {fmt_course(d['bearing'])}, signal "
    f"{STRENGTH[d['strength']]}. The bearing is changing fast: it's an aircraft."
    + (" It's close, Captain!" if d["strength"] == "mycket stark" else ""),
    "off.suggest.down": lambda d: f"Captain, officer of the watch. {tr(d['reason'])} Recommend depth {d['depth']:.0f}.",
    "off.suggest.none": _none,
    "off.suggest.look": lambda d: "Captain, officer of the watch. We're at periscope depth and haven't had a look for a "
    "while. Recommend a periscope sweep.",
    "off.suggest.convoy_up": lambda d: "Captain, officer of the watch. Sonar hears large ships, but only the lookout can "
    "see which way they're heading. Recommend periscope depth for a look.",
    "off.suggest.convoy_look": lambda d: "Captain, officer of the watch. Recommend a short look at "
    f"{d['designation']}, so plot gets the course from the angle on the bow.",
    "off.suggest.fire_look": _fire_look,
}


# --- mässen och kallelsen -------------------------------------------------------------
def _card(v: str | None) -> str:
    return tr(v or "")


MESS = {
    "mess.refused": lambda d: {
        "not_there": "The cards are in the wardroom (wardroom).",
        "ringing": "The phone is ringing (answer).",
        "hush": "Silence in the boat, the cards stay down.",
        "no_card": f"You have no card number {d.get('n')}.",
        "not_turn": "It's not your turn.",
        "cannot_add": f"{_card(d.get('card'))} can't be played now.",
        "cannot_beat": f"{_card(d.get('card'))} doesn't beat {_card(d.get('on'))}.",
        "cannot_take": "Only the defender takes.",
        "cannot_pass": "You lead first; say done when you don't want to add any more.",
        "over": "The deal is over (new deal).",
    }.get(d["why"], ""),
    "mess.result": lambda d: "The deal is over: " + (
        "you are the durak." if d["durak"] == 0 else "nobody was the durak." if d["durak"] < 0 else "you went out.")
    + f" Deals: {d['played']}, durak {plural(d['lost'], 'time')}.",
}
# replikerna runt bordet, i samma ordning som `mess_talk.TALK`
TALK = {
    "sunk": ('"Sonar heard her go down." No one answers. Someone deals the cards.',
             '"You could hear it through the whole hull when she broke up." The mugs stand untouched.'),
    "hit": ('"It hit. I counted the seconds."', '"One bang, right on the second." Someone knocks on the table.'),
    "hunt": ('"They\'ve lost us." Now everyone talks at once.', '"Hear that? Nothing." Someone breathes out.'),
    "war": ('"So it\'s war." The cards lie there a while before anyone touches them.',),
    "telegram": ('"Signal from the staff, they say." Everyone looks at the captain, and then at the cards.',
                 '"Radio got something." No one asks what.'),
    "down": ('"When did we last see the sky?" No one remembers for sure.',
             '"I\'d give my ration for a breath of the air up there."'),
}
CALLED = {"alarm": "{who} is raising an alarm.", "suggestion": "{who} has a recommendation.",
          "telegram": "signal from the staff."}

PHRASES = {
    **STARPOM, **COUNCIL, **OFFICER, **MESS,
    "mess.talk": lambda d: TALK[d["about"]][d["n"] % len(TALK[d["about"]])],
    "off.call_room": lambda d: f"{ru('Komandir, v tsentralnyj')}. Captain, officer of the watch. You're needed in the "
    "control room: " + CALLED[d["why"]].format(who=tr(d.get("who", ""))),
}
