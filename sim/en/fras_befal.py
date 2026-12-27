"""Befälets fraser på engelska: starpom, kärnvapenrådet, vakthavande, hytten och kallelsen till centralen
(`sim/stations/starpom.py`, `council.py`, `officer.py`, `cabin.py`, `directives.py`, `alert.py`, `evasion.py`, `tail.py`,
`duel.py`, `rooms.py`)."""
from __future__ import annotations

import re
from typing import Any

from ..duellen import EXERCISE, TAIL
from ..reports import Quality
from ..russian import ru
from ..war import AWAY
from . import fraser, tr
from .fras_allmant import cap, escort, quality
from .tal import count, fmt_course, hours, knots, minutes, nm, plural


# --- starpom --------------------------------------------------------------------------
# vägen upp för en rapport (`starpom.REPORT_UP_WORDS`)
REPORT_UP_WORDS = {"ask": "I'm staying deep until you say yes: sending is your decision.",
                   "away": "I didn't go up for it while you were away: sending is your decision."}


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
    if k == "attack":
        return (f"We're in firing position on {d['designation']} in about {minutes(d['minutes'])}. "
                "Firing is your decision.")
    if k == "target":
        return (f"{d['designation']}, {tr(d['label'])}, about {nm(d['range'])} miles. "
                "In firing range soon; firing is your decision.")
    if k == "window":
        return f"Radio schedule at {d['clock']}. The order requires the report."
    if k == "suggestion" and (r := d.get("report")) is not None:
        return f"{tr(d['who'])} recommends: {tr(d['proposed'])}.{_quoted(d)} " + REPORT_UP_WORDS[r]
    if k == "suggestion":
        return f"{tr(d['who'])} recommends: {tr(d['proposed'])}.{_quoted(d)}" + \
            (f" That means leaving {STEPS.get(d['step']) or tr(d['step'])}." if d.get("step") else "") + " That decision is yours."
    if k == "unanswered":
        return f"The question about the report went unanswered for {minutes(d['minutes'])}, and I went down to {d['depth']} meters. The report has not been sent."
    if k == "kept_off":
        return f"Since {d['clock']} I've tried to keep about {d['nm']:.0f} miles from the escort: the attack is yours. I haven't left the mission."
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


def _named(d: dict) -> str:
    """Målet kaptenen valt: "drivstationen Nord-7", "Lady Isle"."""
    return tr(d["name"]) if d.get("name") else ""


def _why_not(d: dict) -> str:
    """Varför starpom säger nej till ett förslag: det går emot ordern."""
    w = d["why"]
    if w == "attack":
        return f"We're holding course for the firing position on {d['designation']}, as ordered."
    if w == "follow":
        return f"We're trailing {d['designation']}; the navigator is steering."
    if w == "goal":
        return f"We're heading for the destination you chose, {_named(d)}."
    if w == "directive":
        return {"post": "We're going to the post, by your directive.", "evade": "We're keeping clear, by your directive.",
                "follow": f"We're trailing {d['designation']}, by your directive."}[d["task"]]
    if w == "step":
        return f"The mission comes first: {STEPS.get(d['name']) or tr(d['name'])}."
    if w == "escort" and d.get("course"):
        return f"That course takes us closer to the escort than {d['nm']:.0f} miles."
    if w == "escort":
        return f"We're keeping about {d['nm']:.0f} miles from the escort while the captain is away."
    if w == "report":
        return "Radio needs the mast for the radio schedule; the order requires the report."
    return ""


LEAVES = {"torpedo": "torpedo in the water", "doors": "someone is opening torpedo doors", "charges": "depth charges are falling",
          "echo": "they have an echo on us", "hunted": "they're hunting us", "damage": "we have damage", "radar": "strong radar close by",
          "air": "aircraft close by", "ship": "a warship is too close", "close": "a warship is too close"}


def _leaves(d: dict) -> str:
    x = d.get("leaves")
    return f" {STEP_LEAVES.get(x['name'], 'Leaving the mission for now')}: {LEAVES.get(x['why'], 'it is too dangerous')}." if x else ""


STEPS = {"fraktfartyget": "the freighter", "fotograferingen": "the pictures", "rapporten": "the report", "fyrarna": "the lights", "posten": "the post",
         "väntläget": "the waiting position", "råken": "the lead", "vägen till uppgiften": "the course for the place in the orders"}
STEP_LEAVES = {"fraktfartyget": "We're leaving the freighter for now", "fotograferingen": "The pictures will have to wait",
               "rapporten": "The report will have to wait", "fyrarna": "We're leaving the lights for now", "posten": "We're leaving the post for now",
               "väntläget": "We're leaving the waiting position for now", "råken": "We're leaving the lead for now",
               "vägen till uppgiften": "We're breaking off the course for the place in the orders"}
STEP_RESUMES = {"fraktfartyget": "We're going after the freighter again.", "fotograferingen": "We're carrying on with the pictures.",
                "rapporten": "We're taking up the report again.", "fyrarna": "We're heading back to the lights.",
                "posten": "We're heading back to the post.", "väntläget": "We're heading back to the waiting position.",
                "råken": "We're making for the lead again.", "vägen till uppgiften": "We're heading for the place in the orders again."}


def _resumes(d: dict) -> str:
    if d.get("gone"):
        return "The danger is past, but the freighter has drawn away from us. We can't catch it."
    up = f" Up to mast depth in {minutes(d['minutes'])} at the earliest." if d.get("minutes") else ""
    return f"The danger is past. {STEP_RESUMES.get(d['name'], 'We are taking up the mission again.')}{up}"


MAST_WHAT = {"photo": "We're at the anchorage", "freight": "The freighter is close"}
MAST_WAITS = {"ping": "someone is pinging", "hunted": "they were hunting us just now", "radar": "a radar was very strong just now",
              "air": "aircraft were close just now", "ship": "we have a warship nearby"}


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


def _task(d: dict) -> list[str]:
    """Uppdraget när båten har vilat (L8)."""
    w = d.get("task")
    if w is None:
        return []
    if "gone" in w:
        why = {"target": "the target is gone", "time": "the time has run out", "ice": "the ice has closed at the position"}[w["gone"]]
        return [f"Task {w['n']} no longer stands: {why}." + (" A new order from the staff is on its way." if w["new"] else "")]
    if w["kind"] == "inspelning":
        return [f"Task {w['n']} still stands. The Polaris boat is expected as the staff said."]
    return [f"Task {w['n']} still stands" + (", and the clock has been stopped. The new deadline is" if w["place"] else ", until")
            + f" {w['due']}."]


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
        out.append(f"I've {'lifted off the bottom and ' if d.get('moved_lifted') else ''}moved the boat {nm(d['moved_nm'])} miles "
                   f"on course {fmt_course(d['moved_course'])}, "
                   f"{'into deeper water' if d.get('moved_why') == 'shoal' else 'clear of other ships'}; the DR has been carried there.")
    out += _task(d)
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
    "xo.time_refused": lambda d: "Captain, the watch only goes that fast when I have the conn.",
    "xo.accept": lambda d: f"{tr(d['who'])} recommends: {tr(d['proposed'])}. Carry it out.{_leaves(d)}",
    "xo.unanswered": lambda d: f"Captain, starpom. No answer about the report for {minutes(d['minutes'])}. We're going down to {d['depth']} meters. "
    "We'll come up for it again when you say so.",
    "xo.resume": _resumes,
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
    "off.mast.waits": lambda d: f"Captain, officer of the watch. {MAST_WHAT[d['what']]}, but {MAST_WAITS.get(d['why'], 'it is not quiet yet')}. We're waiting deep.",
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
    "see which way they're heading" + (", and the staff is waiting for course and speed on the force" if d.get("scout") else "")
    + ". Recommend periscope depth for a look." + escort(d),
    "off.suggest.convoy_look": lambda d: "Captain, officer of the watch. Recommend a short look at "
    f"{d['designation']}, so plot gets the course from the angle on the bow.",
    "off.suggest.fire_look": _fire_look,
}


# --- hytten och direktiven (`stations/cabin.py`, `directives.py`) -----------------------
CABIN_REFUSED = {
    "not_here": "You choose that in the cabin (`go to the cabin`).",
    "ringing": "The phone is ringing (`answer`).",
    "danger": "Not now, Captain. We have the enemy on top of us.",
    "no_window": "The order has no more radio schedules.",
    "no_goal": "The navigator has no destination to steer for.",
    "too_fast": "The target is drawing away from us at the speed we're making. We won't get there.",
    "still": "We're lying still, so we won't get to the destination.",
    "nothing": "You haven't chosen anything to let the time run to.",
}
DIRECTIVE_REFUSED = {
    "post": "The order has no post to go to.",
    "follow": "We don't hold {designation}.",
    "not_xo": "The directives apply when I have the conn (`go to the cabin`).",
}
CABIN = {
    "cabin.spool": lambda d: f"Understood, Captain. I'll leave you in peace {tr(d['until'])}.",
    "cabin.refused": lambda d: f"Captain, starpom. {CABIN_REFUSED[d['why']]}",
    "cabin.reached": lambda d: "Captain, starpom. " + {
        "window": f"It's nearly time for the radio schedule, {d.get('clock')}.",
        "clock": f"It's nearly {d.get('clock')}.",
        "goal": f"We're nearly at {_named(d)}.",
        "goal_off": f"We're no longer heading for {_named(d)}.",
        "goal_missed": f"We get no closer to {_named(d)} on this course.",
        "contact": f"We have a new contact, {d.get('name')}.",
        "window_passed": f"The {d.get('clock')} radio schedule has passed.",
        "clock_passed": f"It's past {d.get('clock')}.",
    }[d["what"]],
    "xo.directive": lambda d: "Understood, Captain. " + {
        "task": {"post": "We're going to the post.", "area": "We're patrolling here.", "evade": "We're keeping clear of ships.",
                 "follow": f"We're trailing {d.get('designation')}.", None: "We're holding the course we have."},
        "care": {"quiet": "We're going quietly.", "normal": "We're going at normal speed.",
                 "fast": "We're going deep and fast, as long as the propeller doesn't cavitate."},
        "ring": {"contacts": "I'll call at every contact.", "warships": "I'll call when we get a warship on the plot.",
                 "danger": "I'll call only for danger and when a time in the order runs out. The rest goes on your desk."},
    }[d["axis"]][d["value"]],
    "xo.directive.refused": lambda d: "Captain, starpom. " + DIRECTIVE_REFUSED[d["why"]].format(**d),
}


# --- beredskapen och stridslarmet (`stations/alert.py`) ---------------------------------
def _ends(m: Any) -> tuple:
    return (m, m) if isinstance(m, int) else tuple(m)


def _when(d: dict) -> str:
    """Minuterna som spann ur lösningens osäkerhet, med dess kvalitet; annars att det är osäkert."""
    if "minutes" in d:
        first, last = _ends(d["minutes"])
        text = (f"in {minutes(first)} at the earliest" if last is None else f"in {minutes(first)}" if last == first else
                f"in {first} to {minutes(last)}")
        return f", here {text}" + (f" ({quality(d['sol'])} solution)" if "sol" in d else "")
    return ", perhaps here within a few minutes (fair solution)" if "sol" in d else ""


def _near(d: dict) -> str:
    """Hur säkert ubåten är nära."""
    q = Quality(d.get("sol", Quality.OSAKER))
    return " within 4 miles" if q >= Quality.GOD else ", probably within 4 miles (fair solution)" if q == Quality.OSAKER else \
        " may be close, the range is uncertain"


def _alert(d: dict) -> str:
    s = f" {d['designation']}" if d.get("designation") else ""
    match d.get("why"):
        case "destroyer":
            return f"Destroyer{s} heading for us{_when(d)}."
        case "patrol":
            if d.get("coming") or "minutes" in d:
                return f"Patrol boat{s} heading for us{_when(d)}."
            return f"Patrol boat{s} " + ("probably close to us (fair solution)." if d.get("sol", Quality.GOD) < Quality.GOD else
                                         "close to us.")
        case "sub":
            return f"{'Hostile' if d.get('hostile') else 'Unknown'} submarine{s}{_near(d)}." + (
                " It may be one of ours." if d.get("ours") else "")
        case "air":
            return "The aircraft is close."
        case "attack":
            return "We're going in to attack."
        case "position":
            return "We're in firing position."
        case "torpedo":
            return "Torpedo in the water."
        case "charges":
            return "Live depth charges close to us."
        case "splash":
            return "Charges in the water."
        case "guns":
            return "They're firing on us."
        case "doors":
            return "They're opening their torpedo tubes."
    return "The enemy probably has contact on us."


ALERT = {
    "off.ready": lambda d: f"Captain, officer of the watch. {_alert(d)} Cleared for action.",
    "off.battle_stations": lambda d: f"{ru('Boevaja trevoga')}! Battle stations, all hands to battle stations. {_alert(d)}",
}


# --- undanmanövern, svansen och duellen (`stations/evasion.py`, `tail.py`, `duel.py`) -----
def _shake(d: dict) -> str:
    parts = (["a decoy"] if d.get("decoy") else []) + ([f"depth {d['depth']:.0f}"] if d.get("depth") is not None else []) + \
        ([f"course {fmt_course(d['course'])}"] if d.get("course") is not None else []) + (["turbine", f"speed {d['speed']}"] if d.get("speed") else [])
    what = " and ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x)
    if d.get("cause") == "charges":
        return f"Captain, officer of the watch. Charges in the water! Recommend {what}, so they're set for the wrong depth."
    if d.get("fired"):
        return f"Captain, officer of the watch. Torpedoes are away, and they can hear where the shots came from. Recommend {what}, away from here."
    has = "They have us on active sonar" if d.get("pinged", True) else "They have us"
    both = "Sonar and engine room agree: recommend" if d.get("depth") is not None and d.get("speed") else "Recommend"
    return f"Captain, officer of the watch. {has}. {both} {what}, so they lose us."


def _attack_target(d: dict) -> str:
    if d.get("sol") is None:
        near = f"the staff puts the convoy within {d['within']} miles"
        return f"we hear {d['designation']}, and {near}" if d.get("designation") else near
    return f"{d['designation']} is {nm(d['range'])} miles off ({quality(d['sol'])} solution)"


def _attack_hold(d: dict) -> str:
    parts = ([f"depth {d['depth']}"] if d.get("depth") else []) + (["turbine"] if d.get("turbine") else []) + ([f"speed {d['speed']}"] if d.get("speed") else []) + \
        ([f"course {fmt_course(d['course'])}"] if d.get("course") is not None else [])
    what = " and ".join(x for x in (", ".join(parts[:-1]), parts[-1]) if x)
    target = _attack_target(d)
    if d.get("hunted"):
        return f"Captain, officer of the watch. They probably have us, but {target}. If we evade now we lose the shot. Recommend {what}. " \
            "Shoot first, then evade."
    return f"Captain, officer of the watch. {target[0].upper()}{target[1:]}, and we can't fire from here. Recommend {what}."


HUNTERS = {
    "off.suggest.shake": _shake,
    "off.suggest.attack_hold": _attack_hold,
    "off.attack.hold": lambda d: f"Captain, officer of the watch. They probably have us, but {_attack_target(d)}. We can fire at this depth and "
    "speed, and we're staying quiet. Shoot first, then evade. If the destroyer comes for us I'll tell you.",
    "off.suggest.attack_ping": lambda d: f"Captain, officer of the watch. They already have us on active sonar, and {_attack_target(d)}. "
    "A ping of our own gives away little more, and it gives the plot the range. Recommend active sonar.",
    "off.suggest.tail_sneak": lambda d: "Captain, officer of the watch. "
    + ("The submarine astern is following the sound of our turbine. " if d["turbine"] else
       "We have to go quieter to get rid of the submarine astern. ")
    + "Recommend we turn out of our own wake and creep: "
    + (f"course {fmt_course(d['course'])}, " if d.get("course") is not None else "") + "creep motor, "
    + (f"depth {d['depth']}, " if d.get("depth") else "") + f"speed {d['speed']}. Then sonar hears whatever comes after us.",
    "off.suggest.tail_turn": lambda d: "Captain, officer of the watch. " + (
        f"It's {d['minutes']} minutes since we heard the submarine, and we're on the same course." if d.get("heard") else
        f"{d['minutes']} minutes on this course, and no submarine heard.") + f" It may be astern of us again. Recommend course {fmt_course(d['course'])}, so we listen there too.",
    "off.suggest.tail_away": lambda d: f"Captain, officer of the watch. {d['designation']}, bearing {fmt_course(d['bearing'])}, may "
    f"be our shadow. Recommend course {fmt_course(d['course'])}, away from it, and quiet.",
    "off.tail_free": lambda d: "Captain, officer of the watch. " + (
        f"We haven't heard our shadow for {d['minutes']} minutes." if d["heard"] else
        f"We've been creeping for {d['minutes']} minutes and listening astern without hearing anyone.")
    + " In my judgment we're clear. The task is done.",
    "off.tail_destroyer": lambda d: f"Captain, officer of the watch. Destroyer {d['designation']} "
    + (f"is pinging hard, probably within {d['within']} miles" if d.get("range") is None else
       f"is heading for us, about {nm(d['range'])} miles off ({quality(d['sol'])} solution)")
    + (f". We're staying above the layer for the sake of the task: at {d['now']} meters the submarine astern hears us worst, but the "
       "destroyer's sonar reaches us here. " if d["sneak"] else ". We're above the layer, where the destroyer's sonar reaches us. ") +
    f"Depth {d['depth']} is below the layer. There the destroyer has a harder time reaching us, but the "
    "submarine hears us better, and we may find it harder to shake off.",
    "off.suggest.duel_go": lambda d: f"Captain, officer of the watch. The {'rendezvous' if d['exercise'] else 'square'} in the order "
    f"lies {nm(d['range'])} miles off on {fmt_course(d['course'])}. Recommend we go there and leave the rest be"
    + (f", {d['speed']} knots on the turbine." if d.get("speed") else "."),
    "off.suggest.duel_search": lambda d: "Captain, officer of the watch. "
    + ("We're at the rendezvous. " if d["exercise"] else "We're in the square where the submarine patrols. ") * d["first"]
    + f"Recommend the next search leg: course {fmt_course(d['course'])}"
    + (f", creep motor, speed {d['speed']}" if d.get("speed") else "") + (f", depth {d['depth']}" if d.get("depth") else "")
    + (". Slow and below the layer, sonar hears farthest." if d.get("speed") or d.get("depth") else "."),
    "off.suggest.duel_chase": lambda d: f"Captain, officer of the watch. We've lost {d['designation']}, which may be "
    + ("the boat we're exercising against" if d["exercise"] else "the submarine we're after") + ". "
    + ("By the plot it should bear" if d["solution"] else "The last bearing was")
    + f" {fmt_course(d['course'])}. Recommend we go there.",
    "off.task_time_out": lambda d: "Captain, officer of the watch. The time in the order has run out. "
    + {EXERCISE: "The exercise is over.", "bevakning": "We didn't get our hour of watch at the post, and the staff no longer counts on us there.",
       TAIL: "We're no longer looking for our shadow."}.get(
        d["task"], "We're breaking off the search for the submarine.")
    + " We patrol until the staff calls at the next radio schedule.",
}
CALLED = {"alarm": "{who} is raising an alarm.", "suggestion": "{who} has a recommendation.",
          "telegram": "signal from the staff.", "ready": "cleared for action."}

PHRASES = {
    **STARPOM, **COUNCIL, **OFFICER, **CABIN, **ALERT, **HUNTERS,
    "off.call_room": lambda d: f"{ru('Komandir, v tsentralnyj')}. Captain, officer of the watch. You're needed in the "
    "control room: " + CALLED[d["why"]].format(who=tr(d.get("who", ""))),
}
