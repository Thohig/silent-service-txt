"""Bilder och bevis (RA4, `docs/uppdrag/rapporterna.md`, sanning): det kaptenerna fotograferat och spelat in rör krisen lite.

`campaign.WorldTheatre` ärver delen. Bara i haven med en epok, i fred och kris; i kriget och efter avtalet betyder de inget.

- **Beviset** är ett spaningsfoto av en ankarplats, ett foto av ett sovjetiskt fraktfartyg eller ett band med en Polarisbåt. Staben får
  det med båtens nästa rapport, och det är den rapportens enda följd (`foljder.py`). Högst ett per båt och `EVERY_S`, varje fartyg
  räknas en gång (förbrukat först då: någon annans bild som aldrig räknades hindrar ingen), och aldrig från en medbåt.
- **Fartyg för ankar och fredlig sjöfart lugnar, en Polarisbåt till sjöss skärper** (`KINDS`). Ett lugnande bevis sänker fiendens beredskap
  i det havet lite (`Readiness.ease`), ett skärpande höjer den lite, som skott i ett annat hav men mindre, och aldrig till patrullerna som
  pingar (`area.FAR_CAP`).
- **Kriget tippas fortfarande bara av skotten** (`epok.tips`). Ett bevis är aldrig en händelse. `PAIR` lugnande bevis i
  krisen stryker den äldsta lätta händelsen, högst en per dygn (`strikes`), och ett ensamt gör inget. Blir den tung efteråt räknas den igen
  (`counts`). Bilderna kan alltså skjuta upp kriget, aldrig orsaka eller tidigarelägga det: utan dem räknas alltid minst samma händelser.
  I freden stryker de inget. Då hade krisen kunnat komma efter kalendern i stället för av skotten, utan dygnsspärren (`epok.tips`), och
  kriget tidigare.
- **Radio Moskva** nämner det när minst `MENTION` bevis den dagen pekar åt samma håll: ett av inslagen som redan är inspelade läses först
  (`broadcast`, från `krisdagar.moscow`).
- **De andra haven** får det genom lobbyn, som kamraternas bragder (`kamrater.Deed` med slaget `EVIDENCE`): bara att det lugnade eller
  skärpte. Lobbyn stryker händelserna med samma regel (`server/varldslaget.py`), ett ensamt hav gör det själv.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable

from . import foljder
from .broadcasts import Broadcast
from .medbatar import is_staff
from .ownship import boat_name
from .reports import Quality

if TYPE_CHECKING:
    from .epok import Epoch
    from .world import World

FOLLOW_UP = "bevis"
EVIDENCE = "bevis"                  # slaget i `kamrater.Deed` och hos lobbyn
CALM, SHARP = "lugnar", "skärper"   # … och det står där fartygets ord annars står
EVERY_S = 6 * 3600                  # ett bevis per båt och så lång tid
PAIR = 2                            # så många lugnande bevis stryker en händelse …
STRIKE_GAP_S = 24 * 3600            # … och högst en per dygn i hela världen, hur många bilder som än kommer
STRIKE_AGE_S = 3600                 # en yngre händelse kan växa än (fler skott, en träff) och stryks inte
MENTION = 2                         # så många åt samma håll en dag nämner Moskva
HEAD = "FRÅN HUVUDSTABEN. "
KINDS = {                           # slaget → vad det gör, och stabens svar till båten
    "ankarplatsen": (CALM, HEAD + "ERA BILDER ÄR SÄNDA VIDARE TILL MOSKVA. FARTYGEN LIGGER FÖR ANKAR. DET DÄMPAR ORON."),
    "fraktfartyget": (CALM, HEAD + "ERA BILDER ÄR SÄNDA VIDARE TILL MOSKVA. DE VISAR FREDLIG SJÖFART. DET DÄMPAR ORON."),
    "bandet": (SHARP, HEAD + "ERT BAND ÄR SÄNT VIDARE TILL MOSKVA. EN POLARISBÅT ÄR TILL SJÖSS. DET SKÄRPER LÄGET."),
}
RADIO = " LYSSNA PÅ RADIO MOSKVA."


@dataclass
class Evidence:
    """Det staben läst och det som väntar på båtens nästa rapport."""
    waiting: list[list] = field(default_factory=list)       # [båten, slaget, när det togs, fartyget eller ""]
    last: dict[str, int] = field(default_factory=dict)      # båtens id → när dess senaste bevis räknades
    ships: list[str] = field(default_factory=list)          # fartygen som redan räknats (sanningens id)
    read: dict[str, int] = field(default_factory=dict)      # så många av varje lista i `World.mission` är lästa


def strikes(calm_n: int, now: int, struck_t: int | None) -> bool:
    """Får `calm_n` lugnande bevis sedan den senaste strykningen (vid `struck_t`) stryka en händelse nu? Lobbyns och havets gemensamma regel."""
    return calm_n >= PAIR and (struck_t is None or now - struck_t >= STRIKE_GAP_S)


def struck(events: Iterable[tuple[Any, int, int, int]], now: int) -> Any | None:
    """Händelsen att stryka: den äldsta lätta som slutat växa. `events`: (händelsen, när den började, när den senast växte, vikten)."""
    old = [(t, i, e) for i, (e, t, last, weight) in enumerate(events) if weight <= 1 and now - last >= STRIKE_AGE_S]
    return min(old, key=lambda x: x[:2])[2] if old else None


def counts(struck_t: int | None, weight: int) -> bool:
    """Räknas händelsen mot läget? Inte om bevis strök den, utom om den blivit tung sedan dess (en kärnladdning i samma följd)."""
    return struck_t is None or weight > 1


def balance(epoch: Epoch, day_t: int) -> int:
    """Bevisen sedan `day_t` (havets tid) i världen: lugnande minus skärpande."""
    return sum(1 if calm else -1 for t, calm in epoch.evidence if t >= day_t)


def broadcast(epoch: Epoch, day_t: int) -> Broadcast | None:
    """Inslaget som nämner bevisen den dagen, bland dem som är inspelade, eller None."""
    from .broadcasts import BROADCASTS
    from .krisdagar import CRISIS_BROADCASTS
    n = balance(epoch, day_t)
    if abs(n) < MENTION:
        return None
    return CRISIS_BROADCASTS[26][1] if n > 0 else next(b for b in BROADCASTS if "TASS" in b.sv)


class EvidenceMixin:
    """Del av `campaign.WorldTheatre` (fältet `evidence`)."""

    def _new(self, world: World, name: str) -> list:
        rows, n = world.mission.get(name, []), self.evidence.read.get(name, 0)
        self.evidence.read[name] = len(rows)
        return rows[n:]

    def _evidence_step(self, world: World) -> None:
        """Var 10:e s, efter staben: det nya på film och band, och rapporterna som för det med sig."""
        ep, ev = world.epoch, self.evidence
        if ep is None:
            return
        if not ev.read:                 # ett nytt hav, eller ett sparat innan bevisen fanns: det gamla räknas inte i efterhand
            ev.read = {k: len(world.mission.get(k, [])) for k in ("photos", "ship_photos", "recordings", "reports")}
        for t, q, *boat in self._new(world, "photos"):
            if boat and q >= int(Quality.OSAKER):
                ev.waiting.append([boat[0], "ankarplatsen", t, ""])
        for name, kind in (("ship_photos", "fraktfartyget"), ("recordings", "bandet")):
            for row in self._new(world, name):
                v = next((v for v in world.contacts if v.id == row["id"]), None)
                if kind == "bandet" and (v is None or v.kind != "ssbn"):
                    continue
                ev.waiting.append([row["boat"], kind, row["t"], row["id"]])
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        n = min(len(reports), len(by))
        for r, truth in zip(reports[ev.read.get("reports", 0):n], by[ev.read.get("reports", 0):n]):
            self._evidence_sent(world, truth.get("boat"), truth["t"], r.number)
        ev.read["reports"] = n

    def _evidence_sent(self, world: World, boat_id: str | None, t: int, number: int) -> None:
        """Rapporten når staben: högst ett av båtens bevis räknas, det första, och de andra den hade är sagda med det."""
        ep, ev = world.epoch, self.evidence
        mine = [w for w in ev.waiting if w[0] == boat_id and w[2] <= t]
        if not mine or foljder.taken(world, boat_id, number) is not None:
            return
        ev.waiting = [w for w in ev.waiting if w not in mine]
        new = next((w for w in mine if w[3] not in ev.ships), None)     # fartyget kan ha räknats från en annan båt
        if new is None or ep.phase not in ("fred", "kris") or is_staff(world, boat_id) or t - ev.last.get(boat_id, -EVERY_S) < EVERY_S:
            return
        from .kamrater import Deed
        what, text = KINDS[new[1]]
        if new[3]:
            ev.ships.append(new[3])
        ev.last[boat_id] = t
        foljder.note(world, boat_id, number, FOLLOW_UP)
        self._deed(Deed(boat_name(boat_id), self.adef.key, EVIDENCE, what, world.time, boat_id=boat_id))
        self.weigh(world, what)
        if (a := self.assignments.get(boat_id)) is not None:
            from .krisdagar import day_began
            from .uppdrag import TaskReply
            heard = ep.phase == "kris" and broadcast(ep, day_began(ep, world.time)) is not None
            a.queue.append(TaskReply(text + (RADIO if heard else "")))

    def weigh(self, world: World, what: str, here: bool = True) -> None:
        """Ett bevis i världen: beredskapen, bara i havet där det togs (`here`), och i ett hav som avgör läget själv strykningen."""
        ep, calm = world.epoch, what == CALM
        if ep is None or ep.phase not in ("fred", "kris"):
            return
        ep.evidence.append((world.time, calm))
        if here and calm:
            self.readiness.ease(world.time)
        elif here:
            self.readiness.hear(world.time, SHARP)
        if ep.led or not calm or ep.phase != "kris":
            return
        last = max((i.struck for i in ep.incidents if i.struck is not None and i.struck >= ep.phase_t), default=None)
        since = sum(1 for t, c in ep.evidence if c and t >= ep.phase_t and (last is None or t > last))
        if strikes(since, world.time, last) and (i := struck(((i, i.t, i.last_t, i.weight) for i in ep.counting() if i.struck is None), world.time)) is not None:
            i.struck = world.time
