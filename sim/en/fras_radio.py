"""Radions fraser på engelska (`sim/stations/radio/phrases.py`)."""
from __future__ import annotations

from ..ownship import ANTENNA_DEPTH, PERISCOPE_DEPTH
from ..stations.radio.common import VLF_DEPTH, VLF_RECEIVE_S, VLF_SLOW_KN, VLF_SPEED, VLF_UP_DEPTH
from . import tr
from .fras_allmant import escort
from .tal import fmt_course, minutes, nm, plural

KIND = {"full": "the report", "short": "the short report", "contact": "the contact report",
        "area": "the request for a new area", "move": "the request for relocation", "task": "the request for a mission",
        "signal": "the signal"}
TASK = {"följ": "course and speed on the ship we're trailing", "bevakning": "the ships at our post",
        "frakt": "the report on the freighter we photographed", "linjen": "the position of the destroyers at the line", "första": "the ship the staff asked about",
        "duell": "the position of the American submarine", "övningsduell": "the position of the boat we're exercising against"}
WAIT_WHY = {"hunted": "The radio schedule has to wait, they're hunting us.",
            "radar": "The radio schedule has to wait, a radar is very close.",
            "air": "The radio schedule has to wait, there are aircraft close by.",
            "torpedo": "The radio schedule has to wait, we have a torpedo in the water.",
            "doors": "The radio schedule has to wait, they're making ready to fire.",
            "steady": "The radio schedule has to wait, we're holding the depth we just took."}
RISK = {"stor": "high", "måttlig": "moderate", "liten": "low"}
WHY_GARBLED = {"day": "daylight", "speed": f"speed over {VLF_SLOW_KN} knots", "depth": f"deeper than {VLF_UP_DEPTH} meters"}
PD = f"{PERISCOPE_DEPTH:.0f} meters or shallower"


def _risk(d: dict) -> str:
    return RISK.get(d["risk"], d["risk"])


def _contacts(n: int) -> str:
    return "one contact" if n == 1 else f"{n} contacts"


def _sent_here(s: dict) -> str:
    return f"We transmitted from here {minutes(s['min'])} ago" if s["n"] == 1 else \
        f"We have transmitted from here {s['n']} times, last {minutes(s['min'])} ago"


def _spot(d: dict) -> str:
    """Pejlplatsen (RA5)."""
    if not (s := d.get("spot")):
        return ""
    return f" {_sent_here(s)}: if we transmit again from the same spot, they'll search here for a long time." if s["n"] else \
        " They're sure to DF a transmission that long, and then they'll search here for a long time."


def _spot_confirm(d: dict) -> str:
    s = d["spot"]
    return "Captain, radio. " + (
        f"{_sent_here(s)}. If we transmit again from the same spot, they put the DF bearings together and search here "
        "for a long time. " + (f"We should move at least {s['move']} miles first." if s["move"] else "The order ties us to this spot, so we should transmit as briefly as we can.") if s["n"] else
        f"The report takes about {d['seconds']} seconds. They're sure to DF a transmission that long, and then they'll search here "
        "for a long time. A short report is safer.") + " Answer yes if we are to transmit anyway."


def _spot_came(d: dict) -> str:
    hunted = d["why"] != "heard"
    move = f"move at least {d['move']} miles before we transmit again" if d["move"] else ""
    then = [*(["transmit briefly"] if d.get("short", True) else []), *([move] if move else [])]
    return ("Captain, radio. " + (f"They found us {minutes(d['minutes'])} after " if hunted else
                                  f"{d['designation']} was first heard {minutes(d['minutes'])} after ")
            + (f"we had transmitted {d['n']} times from the same spot. " if d["n"] > 1 else
               f"our long transmission, {d['seconds']} seconds. ")
            + ("They probably got a DF on us then, and searched there." if d["why"] == "hunted" else
               "They may have got a DF on us then, but a ship we already had may also have found us." if hunted else
               "They may have got a DF on us then, and be searching there.")
            + (f" Next time we {', and '.join(then)}." if then else ""))


def _whole(d: dict) -> str:
    return f"Recommend we send only the report on {d['designation']} now: it takes about {d['seconds']} seconds, the whole one takes " \
        f"{d['whole']} and they're sure to DF it. The risk that they DF us is {_risk(d)}."


def _intercept(d: dict) -> str:
    parts = []
    if d["air"]:
        planes = "one plane" if d["air"] == 1 else f"{d['air']} planes"
        parts.append(f"American aircraft radio, {planes} up in the area")
    if d["ships"]:
        parts.append(f"radiotelephone from {'one warship' if d['ships'] == 1 else str(d['ships']) + ' warships'}")
    if d["hunting"]:
        parts.append("the destroyers are reporting contact to each other, they're after something")
    if not parts:
        return "Captain, radio. Intercept: only distant routine traffic, nothing that concerns us."
    return "Captain, radio. Intercept: " + "; ".join(parts) + "."


def _closing_why(d: dict) -> str:
    why = d["why"]
    if why == "hunted":
        return "I recommend no transmission while they have us; they'd DF it and it would lead them to us."
    if why == "threat":
        return f"Plot holds {d['designation']} at {nm(d['range'])} miles, too close to transmit: they'd DF it."
    if why == "poor":
        return (f"Plot holds {d['designation']} at perhaps {nm(d['range'])} miles, but the solution is poor. Time is "
                "running out: " + ("we can't get up before then." if d.get("late") else f"we need {tr(d['what'])}; then order `send report`." if d.get("held")
                                   else f"recommend {tr(d['what'])}; then order `send report`." if d.get("what")
                                   else "we're up; order `send report` and it goes."))
    if why == "attack":
        return "We're attacking: I recommend no transmission until the shot is away; they'd DF it."
    if why == "air":
        return "Aircraft are close, they'd see the antenna."
    if why == "depth":
        return f"We need periscope depth, {PD}; then order `send report`."
    if why == "ice" and d.get("thin"):
        return "There's new ice overhead, and the antenna won't go through it. Navigator will say if we can break through."
    if why == "ice":
        return "There's ice overhead and the antenna won't come up: we need open water."
    return "We're at periscope depth: order `send report` and it goes."


def _after(d: dict) -> str:
    """Vad som kom efter förra sändningen (förvarningen vid sambandstiden, 3.10)."""
    if d.get("after") == "air":
        return f" After our last transmission we heard aircraft radar close by, {minutes(d['after_min'])} later."
    if d.get("after") == "hunt":
        return f" After our last transmission the destroyers had us, {minutes(d['after_min'])} later."
    return ""


def _why_garbled(why: list[str]) -> str:
    words = [WHY_GARBLED[w] for w in why]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _next_order(d: dict) -> str:
    return f" Next orders expected at the {d['clock']} radio schedule." if d.get("clock") else ""


def _prewarn(d: dict) -> str:
    if d.get("report"):
        return (f"Captain, radio. Radio schedule at {d['clock']}: the staff expects our position report. We need periscope "
                f"depth, {PD}, and a short report, position only." + _after(d))
    return f"Captain, radio. Radio schedule at {d['clock']}. " + (
        f"The report is to be sent, so we need periscope depth, {PD}." if d.get("send") else
        f"We need antenna depth, {ANTENNA_DEPTH:.0f} meters or shallower.")


def _report(d: dict) -> str:
    if d.get("position") and d["now"]:
        return ("Captain, radio. The radio schedule is open and the staff is waiting for our position report. Recommend a "
                f"short report, position only, about {d['short_s']} seconds; the risk that they DF us is {_risk(d)}.")
    txt = "Captain, radio. The radio schedule is open and the Main Staff is waiting for our report. "
    if not d["now"]:
        return txt + "We have to be at periscope depth to transmit. Recommend periscope depth."
    if d.get("short"):
        return txt + (f"The full report takes about {d['seconds']} seconds, and the risk that they DF us is {_risk(d)}. "
                      f"Recommend a short report, about {d['short_s']} seconds.")
    return txt + (f"Recommend we transmit now. It takes about {d['seconds']} seconds, and the risk that they DF us is "
                  f"{_risk(d)}.")


def _leave(d: dict) -> str:
    txt = ("Captain, radio. The report is sent. If they got a DF bearing, the aircraft and destroyers will search here "
           "first. ")
    if d.get("deep"):
        return txt + f"We're below the keels. Recommend we clear the spot: speed {d['speed']}."
    if d.get("ice"):
        return txt + f"Recommend depth {d['depth']}, below the ice keels, before we leave here."
    if d.get("ordered"):
        return txt + f"The depth is already ordered. Recommend we clear the spot faster: speed {d['speed']}."
    if not d.get("shallow"):
        return txt + (f"Recommend we clear the spot{'' if d.get('no_layer') else ' below the layer'}: depth {d['depth']}, "
                      f"speed {d['speed']}.")
    if d["depth"] is None:
        return txt + ("We can't get deeper than periscope depth here. Recommend we clear the spot all the same: "
                      f"speed {d['speed']}.")
    return txt + f"Recommend we clear the spot as deep as we can here: depth {d['depth']}, speed {d['speed']}."


def _clear(d: dict) -> str:
    what = ("The attack is over" if d.get("attack_over") else
            f"Nothing heard of {d['designation']} for {minutes(d['quiet'])}" if d.get("quiet") else
            "Plot no longer holds any threats close by" if d.get("none") else
            f"Plot now holds {tr(d['designation'])} at {nm(d['range'])} miles")
    return (f"Captain, radio. {what}" + (f", and the radio schedule closes at {d['close']}" if d.get("close") else "")
            + f". {'Again, I recommend' if d.get('again') else 'Recommend'} {tr(d.get('what', 'antenndjup'))}.")


def _status(d: dict) -> str:
    txt = (f"The radio schedule is open, from {d['open']} to {d['until']}. " if d.get("open") else
           f"Next radio schedule at {d['next']}. " if d.get("next") else "No more radio schedules planned. ")
    txt += "No signals received." if d["received"] == 0 else f"{plural(d['received'], 'signal')} received."
    return txt + (f" Latest: {tr(d['last'])}" if d.get("last") else "")


PHRASES = {
    "radio.prewarn": _prewarn,
    "radio.prewarn_vlf": lambda d: f"Captain, radio. Radio schedule at {d['clock']}. We can receive on VLF with the "
    f"floating wire, no deeper than {VLF_DEPTH:.0f} meters and no faster than {VLF_SPEED:.0f} knots; it takes about "
    f"{VLF_RECEIVE_S // 60} minutes." + (
        " At this speed the wire is dragged under, so I recommend antenna depth: the mast receives in one minute."
        if d.get("mast") else f" Recommend {tr(d['what'])}." if d.get("what") else ""),
    "radio.window_open": lambda d: "The radio schedule is open. We're listening.",
    "radio.cable.out": lambda d: f"Floating wire out, receiving on VLF, about {d['minutes']} minutes.",
    "radio.cable.fast": lambda d: "Captain, radio. The floating wire is dragged under at this speed, we're losing the VLF. "
    f"Recommend speed {VLF_SLOW_KN}.",
    "radio.garbled": lambda d: "Captain, radio. The VLF came in garbled, " + _why_garbled(d["why"])
    + ". We're listening on for the repeat." + (f" Recommend {tr(d['what'])}." if d.get("what") else ""),
    "radio.message": lambda d: f"Captain, radio. Signal number {d['telegram']} from the Main Staff"
    + (", on VLF." if d.get("via") == "vlf" else ".")
    + (f" The staff asks whether {d['ask']} should be relocated. Do you concur? Answer: staff yes, or staff no."
       if d.get("ask") else ""),
    "radio.move.queued": lambda d: f"Understood. The request to relocate {d['boat']} goes out at "
    + (f"the {d['clock']} radio schedule" if d.get("clock") else "the next radio schedule")
    + ", with our position. We need periscope depth then. The staff asks the others; if nothing comes of it, we hear "
    "nothing more.",
    "radio.move.up": lambda d: f"Captain, radio. The radio schedule is open and the request about {d['boat']} is not sent. "
    "Recommend periscope depth.",
    "radio.vote": lambda d: f"Understood, Captain. I'm answering the staff {'yes' if d['yes'] else 'no'} on {d['boat']}.",
    "radio.suggest.coop": lambda d: f"Captain, radio. The staff asks whether we'll take on {tr(d['task'])} together with {tr(d['mate'])}. "
    f"Recommend we answer yes. The answer has to be in before {d['clock']}.",
    "radio.coop.answer": lambda d: f"Understood, Captain. I'm answering the staff {'yes' if d['yes'] else 'no'} on the mission with {tr(d['mate'])}."
    + (" The order will come by long wave." if d["yes"] else ""),
    "radio.coop.late": lambda d: f"Captain, radio. The time to answer on the mission with {tr(d['mate'])} is up. The staff will give us one of our own.",
    "radio.suggest.company": lambda d: f"Captain, radio. The staff asks whether we'll continue together with {tr(d['mate'])}. Recommend we answer yes.",
    "radio.company.answer": lambda d: f"Understood, Captain. I'm answering the staff {'yes, we continue' if d['yes'] else 'no, we do not continue'} together "
    f"with {tr(d['mate'])}.",
    "radio.company.waits": lambda d: f"Captain, radio. The staff is waiting for an answer about {tr(d['mate'])}, at the latest {d['clock']}: staff yes or staff no. "
    "Without an answer we part.",
    "radio.company.late": lambda d: f"Captain, radio. The time to answer the staff about {tr(d['mate'])} is up.",
    "radio.signal.mute": lambda d: f"Understood, Captain. Signals from {d['boat']} "
    + ("will not be passed on to you." if d["off"] else "will be passed on to you again."),
    "radio.suggest.confirm": lambda d: f"Captain, radio. The staff wants {d['name'] or tr(d['what'])} confirmed by {d['clock']}, and plot "
    "has a solution. " + (f"Recommend we send the report now, {d['seconds']} seconds. The risk that they DF us is {_risk(d)}." if d["now"]
                          else "Recommend periscope depth to send it."),
    "radio.confirm.late": lambda d: f"Captain, radio. The time to confirm {d['name'] or tr(d['what'])} is up. The staff no longer counts on it.",
    "radio.suggest.decoy": lambda d: "Captain, radio. We're at the position, and the staff wants the enemy to DF us here. Recommend "
    + (f"the full report now, {d['seconds']} seconds. Then deep and away." if d["now"] else "periscope depth to send the full report."),
    "radio.nothing": lambda d: "Radio schedule: no new signals for us.",
    "radio.missed": lambda d: "Captain, we missed the radio schedule. " + (
        f"The staff repeats the signals at the next one, at {d['next']}." if d.get("next") else
        "There are no more planned, so whatever the staff sent won't reach us."),
    "radio.refused": lambda d: f"Captain, {tr(d['reason'])}.",
    "radio.post_done": lambda d: "Captain, radio. " + (
        "The report from the post is sent, the watch there is done." if d["sent"] else
        "We've kept watch at the post for an hour, as the staff wanted.") + _next_order(d),
    "radio.task_done": lambda d: "Captain, radio. " + (
        "The staff has the report on the freighter." if d["task"] == "frakt" else
        "The tape of the Polaris boat is what the staff wanted." if d["task"] == "inspelning" else
        "The staff has our position and knows which lights are lit." if d["task"] == "fyrar" else
        "The staff has the report on the ice." if d["task"] == "råken" else
        "The report has gone out from the position, and the enemy has something to look for. Now away from here." if d["task"] == "avledning" else
        "The staff has the report on the destroyers at the line.") + " That task is done." + _next_order(d),
    "radio.suggest.lights": lambda d: f"Captain, radio. The navigator has {plural(d['n'], 'light')}, and the staff is waiting for the "
    "report. Recommend " + (f"a short report now, {d['seconds']} seconds. The risk that they DF us is {_risk(d)}." if d["now"]
                            else "periscope depth to send it.") + _spot(d),
    "radio.sending": lambda d: f"Sending {KIND[d['kind']]} on HF, {plural(d['groups'], 'group')}, about {d['seconds']} "
    f"seconds. The risk that they DF us is {_risk(d)}.",
    "radio.sent": lambda d: ("Report" if d["reply"] == "rapport" else "Request")
    + " sent and acknowledged. The staff answers in a minute, if the antenna is up."
    if d.get("reply") else "Report sent and acknowledged"
    + (f", {_contacts(d['contacts'])} reported." if d["contacts"] else "."),
    "radio.aborted": lambda d: "Transmission broken off, the antenna went under.",
    "radio.prewarn_ice": lambda d: f"Captain, radio. Radio schedule at {d['clock']}. There's ice overhead. " + (
        f"The navigator has opening {d['no']}, bearing {fmt_course(d['bearing'])}, about {d['range']} meters. Recommend we "
        "go there." if d.get("no") else "We have no opening logged; we need to find open water."),
    "radio.opening_now": lambda d: f"Captain, radio. The navigator has {tr(d['kind'])} overhead now, and the {d['clock']} "
    "radio schedule isn't done. Recommend we stop here.",
    "radio.stay": lambda d: "Captain, radio. " + ("We've listened, the staff hasn't said anything new about the situation yet, and " if d.get("listened") else "The report is sent, and ") + (
        f"the next radio schedule is at {d['clock']}, in {minutes(d['minutes'])}" if d["minutes"] else "the radio schedule is open")
    + ". We're staying in the opening until we've received, and I'll report when we can go down."
    + (f" If you want to go down now: depth {d['depth']}." if d.get("depth") else ""),
    "radio.suggest.air_clear": lambda d: f"Captain, radio. Aircraft radar was heard close by {minutes(d['minutes'])} ago, "
    f"and the radio schedule closes at {d['close']}. Recommend periscope depth: the radar warning receiver tells us if the "
    "aircraft are gone, and then we transmit.",
    "radio.suggest.listen": lambda d: "Captain, radio. " + (
        "They have fired live weapons at us, and the staff hasn't said it's war: things may have changed without our hearing of it."
        if d["why"] == "shot" else
        f"We missed the radio schedule at {d['clock']}, and the crisis may have moved on since then.")
    + " It's quiet now. Recommend antenna depth, so we hear if the staff is transmitting.",
    "radio.listened": lambda d: "Captain, radio. We've listened, and the staff hasn't said anything new about the situation yet."
    + (f" The next radio schedule is at {d['clock']}" + (", so we're staying at antenna depth until then." if d.get("stay") else ".") if d.get("clock") else "")
    + (f" Recommend depth {d['depth']} again." if d.get("depth") else ""),
    "radio.suggest.listen_down": lambda d: f"Captain, radio. The radio schedule is done. Recommend depth {d['depth']} again.",
    "radio.intercept.start": lambda d: "Monitoring American traffic, one minute.",
    "radio.intercept.lost": lambda d: "Intercept broken off, the antenna went under.",
    "radio.intercept": _intercept,
    "radio.suggest.intercept": lambda d: "Captain, radio. The antenna is up. Recommend we monitor the American traffic for "
    "a minute; then we know if aircraft and destroyers are nearby.",
    "radio.ice": lambda d: "Captain, radio. The antenna and the floating wire can't get up through the ice, we have no "
    "reception. We need open water overhead.",
    "radio.suggest.report": lambda d: _report(d) + _spot(d),
    "radio.suggest.look": lambda d: "Captain, radio. We're at periscope depth for the position report. Recommend a look "
    "all around through the periscope before we transmit: that way we see any aircraft or ship close by first.",
    "radio.suggest.leave": _leave,
    "radio.suggest.task_report": lambda d: "Captain, radio. The staff wants "
    f"{TASK.get(d.get('task'), 'course and speed on the force')}, and plot has a solution on {d['designation']}"
    + (f", {minutes(d['age'])} old. " if d.get("age") else ". ") + (
        _whole(d) if d.get("whole") else f"Recommend we send the report now. It takes about {d['seconds']} seconds, and the risk that they DF us is "
        f"{_risk(d)}." if d["now"] else "We have to be at periscope depth to transmit. Recommend periscope depth.")
    + escort(d) + _spot(d),
    "radio.spot_confirm": _spot_confirm,
    "radio.spot_came": _spot_came,
    "radio.suggest.ice": lambda d: "Captain, radio. We're up through the ice at the position in the order, and the staff is waiting "
    f"for the report. Recommend a short report now, {d['seconds']} seconds. The risk that they DF us is {_risk(d)}." + _spot(d),
    "radio.wait_advice": lambda d: f"Captain, radio. {WAIT_WHY.get(d['why'], WAIT_WHY['steady'])} It closes at {d['close']}, and "
    "I'll tell you when we can go up.",
    "radio.wait_over": lambda d: "Captain, radio. The radio schedule closed before we could go up." + (
        f" Next one at {d['next']}." if d.get("next") else ""),
    "radio.closing": lambda d: f"Captain, radio. The radio schedule closes at {d['clock']}, in {minutes(d['minutes'])}, "
    "and the report is not sent. " + _closing_why(d),
    "radio.wait": lambda d: f"Captain, radio. Radio schedule at {d['clock']}, but plot holds {d['designation']} at "
    + (f"perhaps {nm(d['range'])} miles; the solution is poor and it may be closer" if d.get("poor") else
       f"{nm(d['range'])} miles")
    + ". Up there we're above the layer and can be heard. Recommend we wait at depth until it has moved off.",
    "radio.wait_attack": lambda d: f"Captain, radio. Radio schedule at {d['clock']}, but we're attacking. Up there we can "
    "be heard, and they'd DF the transmission. I'm waiting at depth until the shot is away.",
    "radio.wait_lost": lambda d: f"Captain, radio. Radio schedule at {d['clock']}, but plot lost {d['designation']} "
    f"{minutes(d['minutes'])} ago, and we don't know where it is. Up there we're above the layer and can be heard. "
    "Recommend we wait at depth for a while.",
    "radio.clear": _clear,
    "radio.listen": lambda d: "Searching HF for Moscow.",
    "radio.listen.lost": lambda d: "Lost Moscow, the antenna went under.",
    "radio.moscow": lambda d: f"Captain, radio. Radio Moscow coming in, broadcast number {d['telegram']}.",
    "radio.kennedy": lambda d: "Captain, radio. President Kennedy is addressing the nation, on all their stations. I'm putting him on the "
    "loudspeaker. The text is in the log.",
    "radio.kennedy.short": lambda d: f"Captain, radio. President Kennedy addressed the nation{f" at {d['clock']}" if d.get('clock') else ''}. "
    "The missiles in Cuba have been discovered, the United States is imposing a quarantine on the island, and a nuclear missile launched "
    "from there will be regarded as a Soviet attack. We have the speech on tape in the radio room.",
    "radio.kennedy.again": lambda d: "The tape of Kennedy's speech, on the loudspeaker.",
    "radio.moscow.silent": lambda d: "Captain, radio. Moscow is silent, only the carrier.",
    "radio.status": _status,
}
