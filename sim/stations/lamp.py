"""Signallampan (KM3b): bryggan anropar en av våra båtar i ytläge, och de färdiga signalerna går med ljus.

Båda ska ligga i ytläge med bemannad brygga och inom lampans räckvidd (`signaler.lamp_nm`, ur sikten). Ingen radio och ingen pejlrisk, men på
natten kan en fiende se blinket (`enemy.DestroyerAI._emissions`). Den anropade båtens utkik svarar själv. Båda får då den andras namn, som
plottet behåller (`ClassificationChanged.name`). Dyker en av dem, eller kommer de för långt isär, är det slut.

Bryggan är en sensor och läser världen: `World.mission["lamp"]` är det som blinkats de senaste sekunderna. Rapporterna säger bara
beteckningen och namnet som lampan gett, aldrig sanningens id."""
from __future__ import annotations

import math

from ..advice import Level
from ..entities import Emission
from ..events import ClassificationChanged
from ..geo import distance
from ..norska import EXERCISE
from ..periscope import UNKNOWN_SHIP
from ..ownship import boat_name
from ..reports import Quality
from ..signaler import LAMP_EVERY_S, SIGNALS, UNKNOWN, WORDS_SV, OFF, ON, SendSignal, lamp_nm
from .. import phrases
from .. import russian as R
from .sonar_room import SonarRoom

CALL, ANSWER = "anrop", "svar"
LAMP_S = 5                      # så lång tid tar ett anrop, ett svar eller en signal
WAIT_S = 30                     # inget svar på så länge: de ser oss inte, eller så är det ingen av våra
SEEN_S = 10                     # utkiken ska ha kontakten i sikte nu
NEAR_NM = 4.0                   # lanternor så nära stabens läge för en av våra (och lägets σ) kan vara hon
MEETING_S = 30 * 60             # ur sikte så länge: nästa gång är ett nytt möte
NAMED = "ubåt, sovjetisk (Projekt 627), {name}"
BRIDGE_WORDS = {"dived": "har dykt", "far": "är för långt bort för lampan", "own": "Bryggan utryms"}

phrases.register({
    "bridge.lamp.call": lambda d: f"Bryggan: vi anropar {d['designation']} med signallampan.",
    "bridge.lamp.called": lambda d: f"Bryggan: {d['designation']} anropar oss med signallampan. Det är {d['name']}, en av våra. Vi svarar.",
    "bridge.lamp.answer": lambda d: f"Bryggan: {d['designation']} svarar. Det är {d['name']}.",
    "bridge.lamp.silent": lambda d: f"Bryggan: {d['designation']} svarar inte på lampan.",
    "bridge.lamp.sent": lambda d: f"Bryggan: signalerat till {d['name']}: {SIGNALS[d['what']].said}.",
    "bridge.lamp.signal": lambda d: f"Bryggan: {d['name']} signalerar: {SIGNALS[d['what']].said}.",
    "bridge.lamp.over": lambda d: f"Bryggan: {d['name']} {BRIDGE_WORDS[d['why']]}. Lampan är släckt." if d["why"] != "own"
    else f"Lampan mot {d['name']} är släckt.",
    "bridge.lamp.refused": lambda d: f"Kan inte signalera med lampan, kapten: {d['reason']}.",
    "bridge.suggest.lamp": lambda d: f"Kapten, vakthavande. {d['designation']} "
    + (f"visar bara lanternor men kan vara {d['name']}: stabens läge för henne ligger nära. " if d.get("name")
       else "är en sovjetisk atomubåt i ytläge, som vi. ") + "Föreslår att vi anropar henne med signallampan.",
})
_RU = {"jagad": "нас преследуют", "behöver hjälp": "нужна помощь", "kommer till er": "иду к вам", "konvoj i sikte": "вижу конвой",
       "jag anfaller": "атакую", "håll undan": "держитесь в стороне", "klart": "готово", "tack": "благодарю"}
phrases.register_ru({
    "bridge.lamp.call": lambda d: f"Мостик: вызываем {R.contact(d['designation'])} прожектором.",
    "bridge.lamp.called": lambda d: f"Мостик: {R.contact(d['designation'])} вызывает нас прожектором. Это наша лодка. Отвечаем.",
    "bridge.lamp.answer": lambda d: f"Мостик: {R.contact(d['designation'])} отвечает. Это наша лодка.",
    "bridge.lamp.silent": lambda d: f"Мостик: {R.contact(d['designation'])} не отвечает.",
    "bridge.lamp.sent": lambda d: f"Мостик: передано: {_RU[d['what']]}.",
    "bridge.lamp.signal": lambda d: f"Мостик: наша лодка передаёт: {_RU[d['what']]}.",
    "bridge.lamp.over": lambda d: "Мостик: связь прожектором окончена.",
    "bridge.lamp.refused": lambda d: "Прожектором передать не могу.",
    "bridge.suggest.lamp": lambda d: f"{R.CAPTAIN}, вахтенный офицер. {R.contact(d['designation'])}, "
    + ("возможно, наша лодка. " if d.get("name") else "наша лодка в надводном положении. ") + "Предлагаю вызвать её прожектором.",
})


class LampMixin:
    """Lampan, som BridgeWatch ärver. Klassvärdena: äldre sparfiler."""
    REACHES_WORLD = True                # lampan är utkikens: ljuset syns, och båten bakom det (sensor)
    _talks: tuple = ()                  # de vi har lampan mot: (sanningens id, beteckningen, namnet)
    _call: tuple | None = None          # anropet som väntar på svar: (beteckningen, id eller None, när, signalen efteråt)
    _lamp_t: int = -10**9               # senaste signalen vi sänt
    _sights: tuple = ()                 # ubåtarna, och de okända lanternorna, i sikte: (beteckningen, när, om anropet är föreslaget eller gjort)

    # --- det andra stationer frågar --------------------------------------------------
    def lamp_open(self, name: str) -> bool:
        return any(t[2] == name for t in self._talks)

    # --- ordern ----------------------------------------------------------------------
    def _signal_order(self, o: SendSignal) -> None:
        if o.boat is not None and (not self.lamp_open(o.boat) or o.what in (OFF, ON)):
            return                                      # radion (`radio/signals.py`)
        talk = next((t for t in self._talks if t[2] == o.boat or t[1] == o.contact), None)
        if (why := self._no_lamp(o, talk)) is not None:
            self.say("bridge.lamp.refused", {"reason": why})
        elif talk is not None:
            self._blink(talk[0], o.what)
            self._lamp_t = self.now
            self.say("bridge.lamp.sent", {"name": talk[2], "what": o.what}, kind="ack")
        else:
            other = self._boat_of(o.contact)
            self._call = (o.contact, other.id if other is not None else None, self.now, o.what)
            self._blink(other.id if other is not None else "", CALL)
            self.say("bridge.lamp.call", {"designation": o.contact}, kind="ack")

    def _no_lamp(self, o: SendSignal, talk: tuple | None) -> str | None:
        if o.what == UNKNOWN or talk is not None and o.what is None:
            return f"jag behöver signalen. Vi har {WORDS_SV}" if o.what == UNKNOWN else f"vi har redan lampan mot {talk[2]}"
        if o.what in (OFF, ON):
            return "säg båtens namn, till exempel signal B-59 av"
        if self.own.sys.bridge != "manned":
            return "vi måste ligga i ytläge med bemannad brygga"
        if talk is not None:
            return "lampan är upptagen, strax" if self.now - self._lamp_t < LAMP_EVERY_S else None
        if self._call is not None:
            return f"vi väntar på svar från {self._call[0]}"
        tr = self.game.knowledge.track(o.contact)
        if tr is None:
            return f"vi har ingen {o.contact}"
        if "amerikansk" in tr.classification:
            return f"{o.contact} är amerikansk, lampan är för våra egna båtar"
        if not self._in_sight(o.contact):               # i mörker räcker lanternorna: svarar de är det en av våra
            return f"utkiken har ingen ubåt i ytläge i {o.contact}" if "ubåt" not in tr.classification else f"utkiken ser inte {o.contact}"
        return None

    # --- ljuset ------------------------------------------------------------------------
    def _sensor(self):
        return self.game.station(SonarRoom).sensor

    def _boat_of(self, designation: str):
        """Båten bakom beteckningen, om den är en av de andra spelarnas (sanning: bara för lampan)."""
        return next((b for b in self.world.boats if b is not self.own and self._sensor().designation_of(b.id) == designation), None)

    def _in_sight(self, designation: str) -> bool:
        return any(x[0] == designation and self.now - x[1] <= SEEN_S for x in self._sights)

    def _reads(self, other) -> str | None:
        """Kan vi läsa varandras lampor? None: ja, annars varför inte (`BRIDGE_WORDS`)."""
        if self.own.sys.bridge != "manned":
            return "own"
        if other is None or other.sunk or not other.surfaced or other.sys.bridge != "manned":
            return "dived"
        a, b, env = self.own.state, other.state, self.world.env
        far = distance(a.x, a.y, b.x, b.y) > lamp_nm(env.light(self.now), env.fog_vis()) or \
            not self.world.in_sight(b.x, b.y, boat=self.own)
        return "far" if far else None

    def _blink(self, to: str, what: str) -> None:
        s, m = self.own.state, self.world.mission
        self.world.emit_em(Emission("lamp", s.x, s.y, self.own.id, self.now, target=to))
        m["lamp"] = [e for e in m.get("lamp", []) if self.now - e["t"] <= 2 * LAMP_S] + \
            [{"from": self.own.id, "to": to, "what": what, "t": self.now}]

    def _lamp_watch(self) -> None:
        """Varje sekund: det som blinkats till oss, anropet som inte fått svar, och de vi inte längre når."""
        boats = {b.id: b for b in self.world.boats}
        for e in self.world.mission.get("lamp", []):
            if e["to"] == self.own.id and e["t"] + LAMP_S == self.now and self._reads(boats.get(e["from"])) is None:
                self._lamp_read(e["from"], e["what"])
        if self._call is not None and self.now - self._call[2] >= WAIT_S:
            self.say("bridge.lamp.silent", {"designation": self._call[0]})
            self._call = None
        for t in self._talks:
            if (why := self._reads(boats.get(t[0]))) is not None:
                self._talks = tuple(x for x in self._talks if x is not t)
                self.say("bridge.lamp.over", {"name": t[2], "why": why})

    def _lamp_read(self, other: str, what: str) -> None:
        name, d = boat_name(other), self._sensor().designate(other)
        if what == CALL:
            self._name(other, d, name)
            self.say("bridge.lamp.called", {"designation": d, "name": name}, kind="contact", quality=Quality.SAKER)
            self._blink(other, ANSWER)
        elif what == ANSWER and self._call is not None and self._call[1] == other:
            after, self._call = self._call[3], None
            self._name(other, d, name)
            self.say("bridge.lamp.answer", {"designation": d, "name": name}, kind="contact", quality=Quality.SAKER)
            if after is not None:
                self._signal_order(SendSignal(boat=name, what=after))
        elif what in SIGNALS and not self._muted(name):
            self.say("bridge.lamp.signal", {"designation": d, "name": name, "what": what}, kind="contact", alarm=True)

    def _muted(self, name: str) -> bool:
        from .radio import RadioStation
        return self.game.station(RadioStation).muted(name)

    def _name(self, other: str, designation: str, name: str) -> None:
        """Lampan har gett namnet: plottet minns det, också när båten dykt."""
        self._talks = tuple(t for t in self._talks if t[0] != other) + ((other, designation, name),)
        self.game.bus.publish(ClassificationChanged(self.now, designation, NAMED.format(name=name), Quality.SAKER, name=name))

    # --- rådet ---------------------------------------------------------------------------
    def _lamp_sighted(self, designation: str, kind: str, bearing: float, range_nm: float) -> None:
        """Utkiken har en ubåt, eller bara lanternorna av ett okänt fartyg, i sikte: minns när, och föreslå anropet en gång per möte
        om utkiken ser en atomubåt som vår, eller om stabens läge för en av våra ligger vid lanternorna. `kind`: det utkiken ser."""
        if self.world.epoch is None or kind not in ("sub627", "foxtrot", UNKNOWN_SHIP[0]):
            return
        old = next((x for x in self._sights if x[0] == designation), None)
        asked = old is not None and self.now - old[1] <= MEETING_S and old[2]
        env, k, name = self.world.env, self.game.knowledge, None
        if any(t[1] == designation for t in self._talks) or self._call is not None and self._call[0] == designation:
            asked = True
        elif not asked and (kind == "sub627" or (name := self._near_ours(kind, bearing, range_nm)) is not None) \
                and not k.order_tasks & {EXERCISE} and not k.hunted(self.now) and range_nm <= lamp_nm(env.light(self.now), env.fog_vis()):
            asked = self.suggest(f"lamp{designation}", "bridge.suggest.lamp", {"designation": designation, "name": name},
                                 order=f"signalera {designation}", cooldown=MEETING_S, level=Level.LEARN)
        self._sights = tuple(x for x in self._sights if x[0] != designation) + ((designation, self.now, asked),)

    def _near_ours(self, kind: str, bearing: float, range_nm: float) -> str | None:
        """Den av våra som stabens läge lägger vid lanternorna, ur utkikens bäring och avstånd. Annars None."""
        if kind != UNKNOWN_SHIP[0]:
            return None
        x, y = self.game.own_position_estimate()
        b = math.radians(bearing)
        return self.game.knowledge.friendly_boat_near(self.now, NEAR_NM, point=(x + range_nm * math.sin(b), y + range_nm * math.cos(b)))
