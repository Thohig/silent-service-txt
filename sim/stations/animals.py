"""Djurljuden: sonar lyssnar på en svag källa utan maskin och klassar bort den (`sim/wildlife.py`, docs/system/hav.md).

Del av SonarRoom. Djuren blir aldrig en kontakt i plottet (`Knowledge.tracks`): därför kan de inte ge stridslarm, ett råd eller
en rad i lägesrapporten. Sonar säger två saker om en flock: att något låter, och vad det är när han lyssnat nog (kvaliteten är
hans samlade lyssning, som för en kontakt, `SonarStation._animal`), eller att det tystnat innan han visste. Högst `PER_PATROL` flockar på en patrull, och ingen medan
en fara pågår. Rapporten går utan fördröjning: den drar inget ur sonars ström och skjuter inte på ett råd i kön.
"""
from __future__ import annotations

from .. import phrases
from .. import russian as R
from ..events import SoundHeard
from ..fmt import fmt_course
from ..geo import angle_diff
from ..reports import Quality, Report
from ..sonar import AnimalHeard

PER_PATROL = 2              # så många flockar nämns på en patrull …
APART_S = 8 * 3600          # … med minst så långt emellan
SILENT_S = 180              # inget läte på så länge: ljudet är borta (valarna låter var 25–50:e s)
SAME_DEG = 10.0             # en hållen kontakt så nära i bäring nämns, så att "inget fartyg" inte tas för den


def _other(d: dict) -> str:
    return f" {d['other']} åt samma håll är något annat, den håller jag." if d.get("other") else ""


def _ru_other(d: dict) -> str:
    return f" {R.contact(d['other']).capitalize()} рядом по пеленгу, это другой шум." if d.get("other") else ""


PHRASES = {
    "sonar.animal": lambda d: f"Kapten, sonar. Svagt ljud i bäring {fmt_course(d['bearing'])}, inga propellrar och ingen maskin. "
    "Troligen djur, jag lyssnar." + _other(d),
    "sonar.animal.classified": lambda d: f"Kapten, sonar. Ljudet i bäring {fmt_course(d['bearing'])} är "
    + ("valar. Inget fartyg, jag släpper det." if d["kind"] == "whale" else
       "räkor som knäpper med klorna, ett helt stim. Inget fartyg, jag släpper det.") + _other(d),
    "sonar.animal.gone": lambda d: f"Kapten, sonar. Ljudet i bäring {fmt_course(d['bearing'])} har tystnat. "
    "Inga propellrar, troligen djur." + _other(d),
}
phrases.register(PHRASES)

RU_PHRASES = {
    "sonar.animal": lambda d: f"{R.CAPTAIN}, акустик. Слабый звук, пеленг {R.course(d['bearing'])}, шума винтов нет. "
    "Видимо, животные, слушаю." + _ru_other(d),
    "sonar.animal.classified": lambda d: f"{R.CAPTAIN}, акустик. Звук, пеленг {R.course(d['bearing'])}: "
    + ("киты. Не судно." if d["kind"] == "whale" else "креветки. Не судно.") + _ru_other(d),
    "sonar.animal.gone": lambda d: f"{R.CAPTAIN}, акустик. Звук, пеленг {R.course(d['bearing'])}, стих. "
    "Видимо, животные." + _ru_other(d),
}
phrases.register_ru(RU_PHRASES)


class AnimalsMixin:
    # klassvärden: äldre sparfiler saknar fälten
    animals_told: int = 0           # flockar vi nämnt i det här havet
    _animal: int | None = None      # flocken han lyssnar på nu (`AnimalHeard.no`)
    _animal_t: int = -10**9         # när den senaste nämndes
    _animal_last: int = 0           # den senaste som nämnts
    _animal_heard: tuple[int, float, Quality] | None = None     # senaste lätet från den han lyssnar på: (tid, bäring, kvalitet)

    def animals_on_patrol(self) -> int:
        """Flockarna på hela patrullen, också i haven före det här (`inpassering.condition`)."""
        return ((self.game.scenario.arrival or {}).get("animals", 0) if self.game.scenario is not None else 0) + self.animals_told

    def _animals_watch(self) -> None:
        """Lätena har upphört innan han visste vad det var: han säger det och släpper det, efter faran om en pågår."""
        if self._animal is None or self._animal_heard is None or self.now - self._animal_heard[0] < SILENT_S \
                or self.game.knowledge.hunted(self.now) or self.game.danger_now() is not None:
            return
        _, bearing, quality = self._animal_heard
        self._animal = None
        self._say_animal("sonar.animal.gone", {"bearing": bearing}, quality)

    def _on_animal(self, ev: AnimalHeard) -> None:
        if ev.no == self._animal:               # också under en fara
            self._animal_heard = self.now, ev.bearing, ev.quality
        if self.game.knowledge.hunted(self.now) or self.game.danger_now() is not None:
            return
        if ev.no != self._animal:
            if ev.no <= self._animal_last or ev.quality < Quality.OSAKER or self.now - self._animal_t < APART_S \
                    or self.animals_on_patrol() >= PER_PATROL:
                return
            self._animal = self._animal_last = ev.no
            self._animal_t = self.now
            self._animal_heard = self.now, ev.bearing, ev.quality
            self.animals_told += 1
            if ev.quality < Quality.GOD:
                self._say_animal("sonar.animal", {"bearing": ev.bearing}, ev.quality)
        if ev.quality >= Quality.GOD:           # också genast, när han hört dem under en fara och vet vad det är
            self._animal = None
            self._say_animal("sonar.animal.classified", {"bearing": ev.bearing, "kind": ev.kind}, ev.quality)
        self.game.bus.publish(SoundHeard(self.now, ev.kind, ev.bearing, None, se=ev.se))

    def _contact_near(self, bearing: float) -> str | None:
        """Kontakten sonar håller närmast i bäring, om den ligger åt samma håll som djuren."""
        near = [(abs(angle_diff(tr.last_bearing, bearing)), d) for d in self.held_designations()
                if (tr := self.game.knowledge.track(d)) is not None and tr.last_bearing is not None]
        off, d = min(near, default=(360.0, None))
        return d if off <= SAME_DEG else None

    def _say_animal(self, type: str, data: dict, quality: Quality) -> None:
        if (other := self._contact_near(data["bearing"])) is not None:
            data["other"] = other
        self.game.queue.submit(Report(t_due=self.now, speaker=self.member.callsign, type=type, data=data,
                                      role=self.role.value, quality=quality))
