"""Mässens repliker (R6, båten som karta): det som sägs runt bordet medan kaptenen sitter där.

Bara det besättningen redan vet, och aldrig mer än loggboken säger: torpeden vi hörde träffa och fartyget sonar hörde
sjunka, jakten som är över, telegrammet, kriget när ordern i ett telegram sagt det, och att det är länge sedan vi var uppe.
Varje händelse sägs en gång, medan den är färsk. Ingen säger vem som talar, och inget följer av det: det är stämning,
ingen moral. Högst en replik var `TALK_REAL_S` i verklig tid (tiden går 60× i mässen, så spelets klocka räcker inte), aldrig
under jakt, i tystnad eller när telefonen ringer. Repliken är rutin i talet (`phrases.ROUTINE_TYPES`).
"""
from __future__ import annotations

from .. import phrases
from ..ownship import PERISCOPE_DEPTH
from ..reports import Report

TALK_REAL_S = 300           # högst en replik så ofta, i verklig tid
SEATED_REAL_S = 10          # kaptenen har satt sig: inte det första som händer
FRESH_S = 3 * 3600          # en händelse talas om så länge efter
DOWN_S = 12 * 3600          # så länge sedan vi var uppe: då sägs det, och igen efter lika lång tid
SPEAKER, ROLE = "Mässen", "mess"

# (svenska, ryska) per händelse; repliken väljs i tur och ordning
TALK: dict[str, tuple[tuple[str, str], ...]] = {
    "sunk": (("»Sonar hörde den gå ned.« Ingen svarar. Någon delar korten.", "Акустик слышал, как он тонул. Сдавай карты."),
             ("»Det hördes genom hela skrovet när den bröts.« Muggarna står orörda.", "Было слышно, как его ломает.")),
    "hit": (("»Den träffade. Jag räknade sekunderna.«", "Попали. Я считал секунды."),
            ("»En smäll, på sekunden.« Någon knackar i bordet.", "Один взрыв, точно в срок.")),
    "hunt": (("»De har tappat oss.« Nu talar alla på en gång.", "Они нас потеряли."),
             ("»Hör ni? Ingenting.« Någon andas ut.", "Слышите? Тишина.")),
    "war": (("»Krig, alltså.« Korten ligger kvar en stund innan någon rör dem.", "Значит, война."),),
    "telegram": (("»Telegram från staben, säger de.« Alla ser på kaptenen och sedan på korten.", "Говорят, пришла радиограмма из штаба."),
                 ("»Radion har fått något.« Ingen frågar vad.", "Радисты что-то приняли.")),
    "down": (("»När såg vi himlen sist?« Ingen minns säkert.", "Когда мы в последний раз видели небо?"),
             ("»Jag skulle ge min portion för en nypa luft där uppe.«", "Отдал бы свою порцию за глоток воздуха наверху.")),
}

phrases.register({"mess.talk": lambda d: TALK[d["about"]][d["n"] % len(TALK[d["about"]])][0]})
phrases.register_ru({"mess.talk": lambda d: TALK[d["about"]][d["n"] % len(TALK[d["about"]])][1]})


def _war_came(orders: list) -> int | None:
    """När ett telegram gjorde fred till krig, om det är krig nu. Ett telegram som bara upprepar kriget är ingen nyhet."""
    came, war = None, False
    for t, _nuclear, now, source in orders:
        if now is None:
            continue
        if not now:
            came = None
        elif not war:
            came = t if source != "ordern" else None
        war = now
    return came


class TalkMixin:
    """Replikerna i `FirstOfficer`. Fälten är klassens standardvärden: en sparfil från före dem läses utan migrering."""
    talk_wait_s: float = SEATED_REAL_S      # verkliga sekunder kvar till nästa replik får komma
    talk_seat_s: float = 0.0                # verkliga sekunder kaptenen suttit vid bordet
    talk_said: dict | None = None           # händelsen -> när den hände (det som redan sagts)
    talk_count: dict | None = None          # repliker per händelse
    up_t: int | None = None                 # när vi senast var på periskopdjup eller uppe

    def _talk_update(self) -> None:
        if self.up_t is None or self.own.state.depth <= PERISCOPE_DEPTH:
            self.up_t = self.now
        real = 1.0 / max(1, self.game.real_scale())
        self.talk_wait_s = max(0.0, self.talk_wait_s - real)
        if self.captain_at != "mess":
            self.talk_seat_s = 0.0
            return
        self.talk_seat_s += real
        if self.talk_wait_s > 0 or self.talk_seat_s < SEATED_REAL_S or self.ring_t is not None or self._hushed() or \
                self.game.knowledge.hunted(self.now):
            return
        said = self.talk_said or {}
        for about, t in self._topics():
            if said.get(about) != t:
                self._talk(about, t)
                return

    def _topics(self) -> list[tuple[str, int]]:
        """Det som går att tala om nu, det tyngsta först: händelsen och när den hände."""
        from .torpedo_room import TorpedoRoom
        k, now = self.game.knowledge, self.now
        out: list[tuple[str, int]] = []
        try:
            hits = [r for r in self.game.station(TorpedoRoom).finished if r.end == "hit" and r.type != "övning"]
        except KeyError:
            hits = []
        sunk = [t.sunk_t for t in k.tracks.values() if t.sunk_t is not None and not t.civil]
        if hits and sunk and max(sunk) >= min(r.end_t for r in hits):
            out.append(("sunk", max(sunk)))
        if hits:
            out.append(("hit", max(r.end_t for r in hits)))
        if k.hunt_t > 0:
            out.append(("hunt", k.hunt_t))
        if (t := _war_came(k.nuclear_orders)) is not None:
            out.append(("war", t))
        if telegrams := [e.t for e in k.telegrams if e.kind == "telegram"]:
            out.append(("telegram", telegrams[-1]))
        out = [(a, t) for a, t in out if now - t <= FRESH_S]
        if now - self.up_t >= DOWN_S:
            out.append(("down", self.up_t + (now - self.up_t) // DOWN_S * DOWN_S))
        return out

    def _talk(self, about: str, t: int) -> None:
        n = (self.talk_count or {}).get(about, 0)
        self.talk_count = {**(self.talk_count or {}), about: n + 1}
        self.talk_said = {**(self.talk_said or {}), about: t}
        if about == "sunk":         # samma händelse sägs inte en gång till som träffen
            self.talk_said["hit"] = dict(self._topics()).get("hit", t)
        elif about == "war":        # … och kriget kom i ett telegram
            self.talk_said["telegram"] = dict(self._topics()).get("telegram", t)
        self.talk_wait_s = TALK_REAL_S
        self.game.queue.submit(Report(t_due=self.now, speaker=SPEAKER, type="mess.talk", data={"about": about, "n": n},
                                      role=ROLE, kind="info"))
