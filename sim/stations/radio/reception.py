"""Mottagningen: sambandstillfällena på kortvåg och långvåg, stympade telegram, leveransen."""
from __future__ import annotations


from ...advice import ANY, Level
from ...broadcasts import broadcasts_for, day_now, first_day
from ...headquarters import MAX_PER_WINDOW
from ...krisdagar import moscow, moscow_waits
from ...epok import PEACE
from ...events import (FriendlyBoatReported, NuclearOrderRead, PositionReported, SituationReported, TasksOrdered, TransferOrdered,
                      TelegramReceived)
from ...ownship import ANTENNA_DEPTH
from ...world_map import FleetWord
from .common import (GARBLED_KEPT,     LISTEN_S, NEWS_UP_S, RECEIVE_S, VLF_DEPTH, VLF_RECEIVE_S, VLF_SLOW_KN, VLF_SPEED, VLF_UP_DEPTH, garble,
)


class ReceptionMixin:
    """Mottagningen, som RadioStation ärver."""

    def _broadcast(self) -> None:
        """Radiomannen har hittat Moskva (eller bara bärvågen)."""
        self._listen_until = None
        sc = self.game.scenario
        day = day_now(first_day(sc) if sc else None, self.game.start_clock, self.now)
        epoch = self.world.epoch
        if epoch is not None:                                   # världens läge och dag (E3)
            if (now := moscow(epoch, self.now)) != self.broadcasts:
                self.broadcasts, self._broadcast_n = now, 0
        elif day is not None and day != self._broadcast_day:      # en ny dag: dagens sändningar (3.13)
            self._broadcast_day = day
            self.broadcasts = broadcasts_for(day)
        if not self.broadcasts:
            return
        self.moscow_t = self.now
        self.news_heard = self.broadcasts[0].sv
        b = self.broadcasts[self._broadcast_n % len(self.broadcasts)]
        self._broadcast_n += 1
        self.received += 1
        self.game.bus.publish(TelegramReceived(self.now, b.sv, "broadcast", self.received))
        strip = {"text": b.sv, "telegram": self.received, "telegram_kind": "broadcast"}
        if b.ru:
            self.say("radio.moscow", {**strip, "ru": b.ru, "read_aloud": b.sv}, kind="info")
        else:
            self.say("radio.moscow.silent", strip, kind="info")

    def _moscow_news(self) -> None:
        """Krisens nyheter (E3): har antennen varit uppe en stund hör radiomannen dagens första inslag av sig själv, en gång per
        dag och läge. Inte i fred, inte medan vi sänder, lyssnar efter staben eller är jagade."""
        epoch = self.world.epoch
        if epoch is None or epoch.phase == PEACE or not self._antenna_up() or self.own.sys.health["radio"] < 0.3:
            self.news_wait = None
            return
        if self.news_wait is None:
            self.news_wait = self.now
        i = self.window_pending()
        if self.now - self.news_wait < NEWS_UP_S or self.tx_done_t is not None or self._listen_until is not None \
                or i is not None and self.windows[i] <= self.now + LISTEN_S or self.game.knowledge.hunted(self.now) \
                or self.game.knowledge.torpedo_alarm(self.now):
            return
        if self._speech_waits() or self.speech_playing() or moscow_waits(epoch, self.now):
            return                              # Kennedy först: Moskva svarar dagen därpå (KT1)
        if moscow(epoch, self.now)[0].sv != self.news_heard:
            self._broadcast()

    def _receive(self, i: int) -> None:
        """Sambandstillfället är öppet: masten på antenndjup, annars flytkabeln på långvåg. Kaptenen som just gått in läser först sin
        order (`PassageStation.reading`): stänger tiden under det sänder staben om det vid nästa, och ingen säger att vi missade den."""
        from ..passage import PassageStation
        if (until := next((st.reading() for st in self.game.stations if isinstance(st, PassageStation)), None)) is not None:
            if self.windows[i] + self.window_len <= until:
                self._handled.add(i)
            return
        st = self.own.state
        working = self.own.sys.health["radio"] >= 0.3
        if st.depth <= VLF_DEPTH and not self.masts_free:
            self.cable = False
            if i not in self._ice_warned:
                self._ice_warned.add(i)
                self.say("radio.ice")
        elif st.depth <= ANTENNA_DEPTH and working:
            self.cable = False
            self._listen += 1
            if self._listen >= RECEIVE_S:
                self._handled.add(i)
                self._deliver(upto=i)
        elif st.depth <= VLF_DEPTH and working and st.speed > VLF_SPEED + 0.1 and not ANTENNA_DEPTH < st.ordered_depth <= VLF_DEPTH:
            self.cable = False          # vi passerar bara kabelns djup, till masten eller ned: ingen fart 3 för den
        elif st.depth <= VLF_DEPTH and working:
            if not self.cable:
                self.cable = True
                if i not in self._cable_said:
                    self._cable_said.add(i)
                    self.say("radio.cable.out", {"minutes": VLF_RECEIVE_S // 60})
            if st.speed > VLF_SPEED + 0.1:
                if i not in self._cable_fast and self.suggest(
                        f"cable_fast{i}", "radio.cable.fast", {"news": "window"}, order=f"fart {VLF_SLOW_KN}", cooldown=120,
                        level=Level.MISSION, follows="radio.", deadline=self.windows[i] + self.window_len):
                    self._cable_fast.add(i)
                return
            self._vlf += 1
            if self._vlf >= VLF_RECEIVE_S:
                why = self._vlf_quality()
                pending = self._pending_texts(upto=i)
                if not why or not pending:
                    self._handled.add(i)
                    self.cable = False
                    self._deliver(upto=i, via="vlf")
                else:
                    self._vlf = 0               # stympat: lyssna på omsändningen
                    if i not in self._garbled:
                        self._garbled.add(i)
                        self._say_garbled(pending[0], why)
        else:
            self.cable = False

    def _vlf_quality(self) -> list[str]:
        """Varför långvågen kommer in stympad (tom: hel). Mörkret, låg fart (kabeln flyter
        i ytan) och litet djup (kabeln räcker) ger var sitt plus; två räcker."""
        st = self.own.state
        night = not self.world.env.is_day(self.now)
        ok = {"day": night, "speed": st.speed <= VLF_SLOW_KN + 0.1,
              "depth": st.depth <= VLF_UP_DEPTH + 0.5}
        if sum(ok.values()) >= 2:
            return []
        return [k for k, v in ok.items() if not v]

    def _pending_texts(self, upto: int) -> list[str]:
        """Det staben sänder vid detta tillfälle: scenariots radiogram och stabens svar."""
        out = [m.text for m in self.messages[self._next_msg:upto + 1]]
        if self.theatre is not None:
            out += [m.text for m in self.theatre.pending(self.world, self.own)]
        return out + self.hq.queue[:MAX_PER_WINDOW]

    def _say_garbled(self, text: str, why: list[str]) -> None:
        self.moscow_t = self.now
        st = self.own.state
        parts = ([f"djup {VLF_UP_DEPTH}"] if "depth" in why and st.ordered_depth > VLF_UP_DEPTH else []) \
            + ([f"fart {VLF_SLOW_KN}"] if "speed" in why and st.ordered_speed > VLF_SLOW_KN else [])
        what = " och ".join(parts) or None
        d = {"why": why, "what": what, "telegram": "?", "telegram_kind": "telegram",
             "text": garble(text, self.game.rng_for("radio"))}
        self.keep_whole({d["text"]: text})
        if what and self._garbled_yields(what):
            d["what"] = what = None         # beskedet sägs ändå: bara råden väntar, och omsändningen kommer
        if what:
            self.suggest("garbled", "radio.garbled", d, order=what, cooldown=300, level=Level.MISSION, follows=ANY)
        else:
            self.say("radio.garbled", d)

    def _garbled_yields(self, what: str) -> bool:
        """Ska rådet om djup och fart utebli? Det är nästa steg i lyssnandet och levereras alltid när det väl getts (`ANY`), men
        först prövas det som andra råd (`sim/advice.py` a, c, g): radion föreslog djup 40 och fart 3 en halv minut efter
        vakthavandes djup 130 mot pingarna (Karibien, kris, frö 1). Också utan en fara registrerad just den sekunden: i vart
        tionde följt jaktråd är den borta tolv sekunder senare, och rådet som följdes står ändå fast. Rådet kan inte vänta
        (en gång per fönster), så det stryks."""
        return self.game.advice_wait(what, Level.MISSION, mark="radio.garbled") is not None

    def keep_whole(self, garbled: dict[str, str]) -> None:
        """Stympad text ⇒ hel, för engelskan: så länge raden kan stå i båtens logg (`sim/patrullogg.py`), och med båten till ett annat hav."""
        self._garbled_whole = dict([*self._garbled_whole.items(), *garbled.items()][-GARBLED_KEPT:])

    def _deliver(self, upto: int, via: str = "mast") -> None:
        self.moscow_t = self.now            # också när staben inte har något till oss
        msgs = []
        while self._next_msg <= upto and self._next_msg < len(self.messages):
            msgs.append(self.messages[self._next_msg])
            self._next_msg += 1
        if self.theatre is not None:            # krigsskådeplatsens uppgifter (theatre.py)
            msgs += self.theatre.deliver(self.world, self.own)
        # staben skriver sina svar med det nya i telegrammen för ögonen (krig, ny uppgift,
        # hemkallelse), och svaren på det vi sänt kommer före de nya orderna
        for msg in msgs:
            self.hq.read_order(msg.flags)
        replies = self.hq.outgoing()             # stabens svar på det vi sänt (eller inte sänt)
        for text in replies:
            self._telegram(text, via)
        for msg in msgs:
            self._radiogram(msg, via)
        if not msgs and not replies:
            self.say("radio.nothing")

    def _radiogram(self, msg, via: str) -> None:
        """Ett radiogram från staben (`radiogram.RadioMessage`): texten och det flaggorna säger."""
        if msg.signal is not None and self.muted(msg.signal[0]):
            return                          # kaptenen har stängt av signalerna från den båten (KM3)
        self._telegram(msg.text, via, world=msg.world)
        if msg.flags.get("war") and msg.world is not None:      # också vid en sambandstid (UT7): starpom säger vad det betyder
            from ..passage import PassageStation
            for st in self.game.stations:
                if isinstance(st, PassageStation):
                    st.turned = (msg.world.phase, self.received)
        if "nuclear" in msg.flags or "war" in msg.flags:
            self.game.bus.publish(NuclearOrderRead(self.now, msg.flags.get("nuclear"),
                                                   msg.flags.get("war"),
                                                   f"telegram {self.received}"))
        self.world.mission.update(msg.flags)
        if "tasks" in msg.flags:
            self._again = msg.again
            self.game.bus.publish(TasksOrdered(self.now, tuple(msg.flags["tasks"]),
                                               f"telegram {self.received}", msg.flags.get("task_until")))
        if msg.flags.get("transfer"):       # till ett annat område (7.7)
            self.game.bus.publish(TransferOrdered(self.now, msg.flags["transfer"]))
        if msg.flags.get("report_requested"):
            self.hq.request_report()
        elif "tasks" in msg.flags:          # en ny uppgift utan rapport: staben väntar inte på någon
            self.hq.cancel_report_request()
        if msg.friend is not None:         # en annan av våra båtar (7.0): före läget, som då hör till den
            self.game.bus.publish(FriendlyBoatReported(self.now, *msg.friend))
        for name, present, at in msg.staff:     # medbåtarna (M10.2)
            self.game.bus.publish(FriendlyBoatReported(self.now, name, present, staff=True))
            if at is not None:
                self.game.bus.publish(PositionReported(self.now, name, *at))
        if msg.confirm_over:
            self._confirm = None
        if msg.confirm is not None:
            self._confirm_question(msg.confirm)
        if msg.ask_over:
            self._coop = None
        if msg.ask is not None:
            self._coop_asked(msg.ask)
        if msg.also is not None:
            self.game.bus.publish(PositionReported(self.now, *msg.also[0], motion=msg.also[1]))
        if msg.area is not None:            # lägesbilden (RA3)
            self.game.bus.publish(SituationReported(self.now, msg.area))
        if msg.waypoint is not None:
            name, x, y, sigma, t_pos = msg.waypoint
            self.game.bus.publish(PositionReported(self.now, name, x, y, sigma, t_pos,
                                                   motion=msg.motion, task="tasks" in msg.flags))

    def relayed(self, msg, via: str = "mast") -> None:
        """Ett telegram som ett eget fartyg lämnat vidare (bevakningsfartyget efter provturen, 7.7), utan sambandstid; eller
        på långvåg i ett pass (`via` "vlf", V4)."""
        self.hq.read_order(msg.flags)
        self._radiogram(msg, via)

    def _telegram(self, text: str, via: str = "mast", world: FleetWord | None = None, **more) -> None:
        self.delivered.append(text)
        self.received += 1
        self.game.bus.publish(TelegramReceived(self.now, text, "telegram", self.received, world))
        self.say("radio.message", {"text": text, "telegram": self.received, "via": via,
                                   "telegram_kind": "telegram", "read_aloud": text, **more},
                 kind="info", alarm=True)
