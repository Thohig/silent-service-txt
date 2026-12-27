"""Det första uppdraget på engelska (`sim/stations/first_mission.py`)."""
from __future__ import annotations

from ..stations.first_mission import ICE_STEPS
from .tal import fmt_course, nm


def _about(d: dict) -> str:
    return d.get("designation") or "the ship"


PART = {
    "fart": lambda d: "First we listen. The slower we go, the less noise we make in our own hydrophones."
    + (" And we go up a little, above the layer: it lies like a lid between us and the ships." if d.get("layer") else "")
    + (" We're already going slowly enough." if d.get("told") else ""),
    "vänta": lambda d: f"Sonar is listening toward {fmt_course(d['bearing'])}, where the staff pointed. It may take a few minutes.",
    "vänd": lambda d: "We can't hear it yet. Astern we're almost deaf, so we point the bow at the place, "
    f"{fmt_course(d['bearing'])}.",
    "fråga": lambda d: f"There it is: {_about(d)}, bearing {fmt_course(d['bearing'])}. The bearing tells us the direction, not the range. "
    + ("Plot has to hear it longer to work that out." if d.get("few") else f"Type {_about(d)} and plot will tell you what we know."),
    "undan": lambda d: f"{_about(d)} is coming right over us. First we go down below its keel; we carry on when it has passed.",
    "ben": lambda d: "Now we turn and listen from a new angle. When the bearing changes, plot can work out the range.",
    "kurs": lambda d: f"Plot guesses that {_about(d)} is about {nm(d['range'])} miles off, but isn't sure. We go where it thinks we'll meet." if d.get("unsure") else
    f"{_about(d)} is about {nm(d['range'])} miles off. " + (
        "We correct our course so that we meet." if d.get("again") else
        "Now we know enough to go and meet it. We aim ahead of it, not at it."),
    "upp": lambda d: "Up to periscope depth again: the antenna has to be above the surface for the staff to hear us." if d.get("send") else
    ("Plot isn't sure of the range yet. We go up and look instead, because the periscope measures it better." if d.get("unsure") else
     "It's still some way off, but we go up and have a look." if d.get("far") else "Close enough. We go up and look.")
    + " Up there others can see us too, so we stay no longer than we must.",
    "titt": lambda d: f"We saw it. One more look at {_about(d)}, and plot can work out the course." if d.get("seen") else
    f"We didn't see it. One more look at {_about(d)}." if d.get("again") else
    f"Up periscope toward {_about(d)}. A short look is enough, and it gives us a surer range than sonar.",
    "foto": lambda d: "We need one more picture, of the right ship and as clear as we can get it." if d.get("again") else
    f"There it is, about {nm(d['range'])} miles off. A picture shows what it is.",
    "sänd": lambda d: "Now we know what the staff asked about. The report is short, because the transmitter can be located.",
    "väg": lambda d: "The place is under the ice. The navigator takes us there and looks for an opening; we just say yes.",
    "råk": lambda d: "The ice sounder measures the ice right above us. A lead is a crack with thin ice, and there we can come up.",
    "upp_is": lambda d: "There's the lead. We stop right under it and rise straight up, slowly.",
    "israpport": lambda d: "We're up. The antenna is clear, so now the staff can learn what the ice is like.",
}
GOOD = {
    "bild": "What went well: the picture is clear, and the staff can see what it was.",
    "ben": "What went well: you took one more leg, and so we knew where the ship was before we went up.",
    "ben_mer": "What went well: you took one more leg, and after it plot knew more about the range than before.",
    "tyst": "What went well: we went slowly all the way, and nobody seems to have heard us.",
    "rapport": "What went well: the staff got the answer it wanted.",
    "sänt": "What went well: you found the ship, and the report is on its way to the staff.",
    "is": "What went well: up through the ice is the hardest thing we do.",
}
BETTER = {
    "kavitation": "For next time: the propeller cavitated for a while, and that carries far. Slower, or deeper.",
    "sändning": "For next time: go down and leave the place as soon as the staff has answered. They can locate the transmitter, and then they come here.",
    "undan": "For next time: keep a mile from the ship, so that it passes us and not over us.",
    "fart": "For next time: go slower while sonar listens, speed 4 is enough.",
    "ben": "For next time: take one more leg before we close in, so that plot knows the range.",
    "bild": "For next time: two miles or closer gives a better picture.",
    "natt": "For next time: in the dark only lights can be seen, so we have to be very close for a picture.",
    "master": "For next time: go down as soon as we've seen what we came for, the masts are visible.",
    "tid": "For next time: meet the ship earlier, and it goes faster.",
    "själv": "For next time: feel free to give the orders before I recommend them. You know how now.",
}
WHY = {
    "quay": "we're alongside the pier. We take the first mission at sea",
    "mission": "the staff only gives the first mission in the world's seas",
    "order": "the staff has already given us another order, and that comes first",
    "pair": "another boat is counting on us in the mission we have. We take it afterward",
    "company": "we're sailing together with another boat, and the staff gives us missions together. That comes first",
    "command": "I have the conn. Take it back first, with `I have the conn`",
    "trouble": "not now, we have other things to do. Ask again when it's quiet",
    "surface": "we begin submerged. Dive first",
    "none": "the staff has no quiet mission here right now. We take the usual order for now, and you can ask again later",
}


def _step(d: dict) -> str:
    part = "upp_is" if d["part"] == "upp" and d["of"] == len(ICE_STEPS) else d["part"]
    return ("Once more. " if d.get("again") and part not in ("kurs", "titt") else "") + PART[part](d) \
        + f" (First mission, {d['n']} of {d['of']}.)"


PHRASES = {
    "first.offer": lambda d: ("Captain, starpom. " if d.get("met") else f"Welcome aboard {d['boat']}, Captain. I'm your starpom. ")
    + "Shall we take a quiet first mission, one step at a time? "
    f"It takes {'an hour or more, because we go under the ice' if d.get('ice') else 'ten to fifteen minutes'}. "
    + ("After that I'll show you the boat. " if d.get("tour") else "") + "Answer yes or no; `first mission` starts it later as well.",
    "first.ack": lambda d: "Good, Captain. I'll ask the staff for it. The order comes by radio.",
    "first.go": lambda d: "Good, Captain. The first step comes shortly.",
    "first.declined": lambda d: "Understood, Captain. Then we'll take an ordinary order from the staff instead.",
    "first.start": lambda d: ("Captain, the staff has given us a quiet mission. I'll go through it with you. " if d.get("unasked") else "Then let's begin. ")
    + ("The staff wants to know what the ice is like: we go there, up through a lead, and report." if d["ice"] else
       "The staff wants to know what kind of ship is out there: we're going to hear it, find it, see it and report.")
    + f" {d['n']} steps. I tell you why and recommend the order: answer yes, or type it yourself."
    + (" We hold our course and speed until you answer. If you'd rather be left alone, type `end first mission`." if d.get("unasked") else ""),
    "first.step": _step,
    "first.done": lambda d: f"It's quiet again, Captain. {BETTER[d['better']]}" if d.get("solved") else ("" if d["reply"] else "The report is sent. The staff will answer at the next radio schedule. ")
    + f"That was your first mission, Captain. {GOOD[d['good']]} {BETTER[d['better']]}",
    "first.solved": lambda d: ("The mission is accomplished, Captain. " if d["reply"] else "The report is sent, Captain; the staff will answer later. ") + f"{GOOD[d['good']]} "
    + ("They've probably located the transmitter, so now we get away from here. " if d["hunted"] else "") + "The rest we take when it's quiet.",
    "first.still": lambda d: "Captain, starpom. The first mission still stands. Answer yes, or type `first mission`, and we'll carry on.",
    "first.ended": lambda d: "Understood, I'll keep quiet. The mission still stands. Type `first mission` and I'll help again.",
    "first.another_time": lambda d: "We'll go through it another time, Captain. Type `first mission` when it's quiet.",
    "first.lost": lambda d: "We didn't make it all the way this time, Captain. It happens to everyone. Type `first mission` and we'll try again.",
    "first.none": lambda d: "Captain, I'm not going through any mission now. Type `first mission` and we'll begin.",
    "first.refused": lambda d: f"Captain, {WHY[d['why']]}.",
}
