"""Nyheterna om kamraterna (KM1): det viktiga som de andra spelarnas båtar gjort, i stabens telegram, i alla hav.
Medbåtarna (`medbatar.py`) är ingens kamrater: de är aldrig en nyhet och står inte i slutrapporten.

Tre sorters bragder (`Deed`): ett sänkt fiendefartyg, ett löst uppdrag, och en båt som inte hörs av. Staben vet bara det den kan veta:
en sänkning och ett löst uppdrag när båten själv har rapporterat efteråt, och en förlorad båt först när den varit tyst i
`SILENT_S`. Två undantag, med avsikt: signalerar man till en sänkt båt (`signaler.py`) säger staben genast att den inte nås, så att kaptenen inte väntar
på ett svar som aldrig kommer, och den som har ett gemensamt uppdrag med den (`samarbete.py`) får efter en kvart veta att den inte är med längre. Lobbyn för bragderna vidare till de andra haven (`server/varldslaget.py`, händelsen `kamrat`), där de bara är namnet,
havet och vad det gällde: aldrig ett läge, aldrig vem kaptenen är. Telegrammet samlar allt nytt, högst ett per tillfälle
(`GAP_S`) och `PER_DAY` per dygn. I slutrapporten för epoken står vad varje båt bidrog med (`contributions`).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .bevis import EVIDENCE
from .medbatar import is_staff
from .overfart import AREA_NAMES
from .ownship import boat_name
from .radiogram import RadioMessage
from .world_map import FleetWord, _names

if TYPE_CHECKING:
    from .campaign import Assignment
    from .world import World

SUNK, TASK, SILENT = "sänkt", "uppdrag", "tyst"
SILENT_S = 4 * 3600         # så länge måste en förlorad båt ha varit tyst innan staben säger det
GAP_S = 1800                # högst ett telegram per tillfälle (de ligger minst 90 min isär) …
PER_DAY = 3                 # … och så här många per dygn
OLD_S = 24 * 3600           # en äldre nyhet sägs inte
MOST = 4                    # så många meningar: det viktigaste först
SOLVED = ("sänkt", "rapporterad", "fotograferad", "inspelad", "undkom", "genomförd", "vunnen")   # uppdragens goda slut
SHIP_WORDS = {"destroyer": "örlogsfartyg", "patrol": "örlogsfartyg", "moored": "örlogsfartyg", "submarine": "ubåt", "ssbn": "ubåt", "spytrawler": "örlogsfartyg",
              "transport": "konvojfartyg", "tanker": "konvojfartyg", "merchant": "konvojfartyg"}
NUMBERS = ("", "ett", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv")


@dataclass(frozen=True)
class Deed:
    """En bragd: båtens namn, havets nyckel, slaget, fartygets ord (`SHIP_WORDS`) och tiden i vårt hav. `id`: lobbyns, tomt för havets egna."""
    boat: str
    area: str
    what: str
    ship: str = ""
    t: int = 0
    id: str = ""
    boat_id: str = ""       # vilken av båtarna med namnet: havets egna id, eller `hav:id` för de andra havens (en ny båt ärver namnet)


def _count(n: int, ship: str) -> str:
    if ship == "ubåt":
        return "en ubåt" if n == 1 else f"{NUMBERS[n] if n < len(NUMBERS) else n} ubåtar"
    return f"{NUMBERS[n] if n < len(NUMBERS) else n} {ship}"


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " och " + items[-1]


def _ships(deeds: list[Deed]) -> str:
    n: dict[str, int] = {}
    for d in deeds:
        n[d.ship] = n.get(d.ship, 0) + 1
    return _and([_count(k, s) for s, k in sorted(n.items(), key=lambda x: (x[0] != "örlogsfartyg", x[0]))])


def news_text(deeds: list[Deed]) -> str:
    """Stabens telegram, i versaler: de tysta först, sedan sänkningarna och uppdragen, en mening per båt och sak."""
    silent: dict[str, list[str]] = {}
    sunk: dict[tuple[str, str], list[Deed]] = {}
    tasks: dict[str, list[str]] = {}
    for d in deeds:
        if d.what == SILENT:
            silent.setdefault(d.area, []).append(d.boat)
        elif d.what == SUNK:
            sunk.setdefault((d.boat, d.area), []).append(d)
        elif d.boat not in tasks.setdefault(d.area, []):
            tasks[d.area].append(d.boat)
    out = [f"STABEN HÖR INTE LÄNGRE AV {_names(sorted(set(b)))} I {AREA_NAMES[a]}." for a, b in silent.items()]
    out += [f"{b} HAR SÄNKT {_ships(ds)} I {AREA_NAMES[a]}." for (b, a), ds in sunk.items()]
    out += [f"{_names(sorted(b))} HAR LÖST {'SITT' if len(b) == 1 else 'SINA'} UPPDRAG I {AREA_NAMES[a]}." for a, b in tasks.items()]
    return "FRÅN HUVUDSTABEN. " + " ".join(out[:MOST]).upper()


class ComradesMixin:
    """Det `campaign.WorldTheatre` ärver: bragderna i havet och telegrammen om dem."""

    # ------------------------------------------------------------------ det som händer
    def _deed(self, d: Deed) -> None:
        """Bragderna blir bara fler (`Area._collect` och `Assignment.deeds_n` räknar dem); taket är långt över vad en värld ger."""
        self.deeds.append(d)

    def _note_deeds(self, world: World) -> None:
        """Var 10:e s: sänkningarna, rapporterna om dem, och båtarna som tystnat."""
        if world.epoch is None:
            return
        for vid, bid in world.mission.get("sunk_by", {}).items():
            if vid in self.deed_ships:
                continue
            self.deed_ships.append(vid)
            v = next((c for c in world.contacts if c.id == vid), None)
            if v is not None and v.side == "enemy" and v.kind in SHIP_WORDS and bid in self.entered and not is_staff(world, bid):
                self.unreported.append([bid, SHIP_WORDS[v.kind], world.time])
        reports, by = world.mission.get("reports", []), world.mission.get("report_truth", [])
        n = min(len(reports), len(by))
        for r, truth in zip(reports[self._deeds_read:n], by[self._deeds_read:n]):
            if "hit" in r.events:
                for x in [x for x in self.unreported if x[0] == truth.get("boat") and x[2] <= world.time]:
                    self.unreported.remove(x)
                    self._deed(Deed(boat_name(x[0]), self.adef.key, SUNK, x[1], world.time, boat_id=x[0]))
            for x in [x for x in self.unsaid if x[0] == truth.get("boat") and x[1] <= truth["t"]]:
                self.unsaid.remove(x)
                self._deed(Deed(boat_name(x[0]), self.adef.key, TASK, t=world.time, boat_id=x[0]))
        self._deeds_read = n
        for bid, o in world.boat_outcomes.items():
            if o["outcome"] == "lost" and bid in self.entered and bid not in self.silent and not is_staff(world, bid) and world.time - o["t"] >= SILENT_S:
                self.silent.append(bid)
                self._deed(Deed(boat_name(bid), self.adef.key, SILENT, t=world.time, boat_id=bid))

    def _solved(self, world: World, boat_id: str, result: str, since: int | None = None) -> None:
        """Uppdraget är löst (sanning). En nyhet blir det först när båten rapporterat efter det som löste det (`since`, annars nu):
        "rapporterad" är själv en rapport, det andra väntar i `unsaid`."""
        if world.epoch is None or result not in SOLVED or is_staff(world, boat_id):
            return
        since = world.time if since is None else since
        if result == "rapporterad" or any(r.get("boat") == boat_id and r["t"] >= since for r in world.mission.get("report_truth", [])):
            self._deed(Deed(boat_name(boat_id), self.adef.key, TASK, t=world.time, boat_id=boat_id))
        else:
            self.unsaid.append([boat_id, since])

    def _alive(self, world: World) -> set[str]:
        """Namnen som en båt till sjöss har, så vitt staben vet: här, och i de andra haven. En ny båt ärver den förlorades namn."""
        return {boat_name(b) for b in self._friend_boats(world)} | {b[0] for b in self.comrades}

    def _staff_after(self, world: World, d: Deed) -> bool:
        """Fick en medbåt den förlorade båtens namn sedan? Då säger staben inget om den: det lät som om medbåten tystnat."""
        since = self.entered.index(d.boat_id) if d.boat_id in self.entered else len(self.entered)
        return any(is_staff(world, b) and boat_name(b) == d.boat for b in self.entered[since:])

    def unheard_boats(self, world: World) -> list[str]:
        """Båtarna (id) som är förlorade utan att staben märkt det än: den säger inget om dem, inte heller att de lämnat havet."""
        if world.epoch is None:
            return []
        return [b for b, o in world.boat_outcomes.items() if o["outcome"] == "lost" and b in self.entered and b not in self.silent
                and not is_staff(world, b)]

    def hear_deeds(self, world: World, rows: list[dict[str, Any]], own: bool = False) -> bool:
        """Bragderna i de andra haven, ur världens läge (`world_state`). Sant om någon var ny. `own`: också det egna havets (ett hav
        som byggs om, V2)."""
        known, new = {d.id for d in self.deeds if d.id}, False
        for r in rows:
            if r["id"] not in known and (own or r["hav"] != self.adef.key):
                nr = r.get("nr", "")
                self._deed(Deed(r["bat"], r["hav"], r["vad"], r.get("fartyg", ""), world.time, r["id"], f"{r['hav']}:{nr}" if nr else ""))
                new = True
                if r["vad"] == EVIDENCE and not own and world.time:     # bilder och bevis ur ett annat hav (RA4), inte det gamla
                    self.weigh(world, r.get("fartyg", ""), here=False)
        return new

    # ------------------------------------------------------------------ telegrammet
    def _deeds_message(self, world: World, boat, a: Assignment) -> RadioMessage | None:
        """Det nya om kamraterna sedan båten senast hörde något, eller None (inget nytt, eller nyss eller nog i dag). En båt i ett
        annat hav som staben redan sagt att den inte vet något om nämns inte igen, och en förlorad båt inte alls medan en annan båt
        bär dess namn: den båten hörs av."""
        if world.epoch is None:
            return None
        day = [t for t in a.deeds_t if world.time - t < OLD_S]
        if len(day) >= PER_DAY or day and world.time - day[-1] < GAP_S:
            return None
        told, alive = a.comrades or {}, self._alive(world)
        fresh = [d for d in self.deeds[a.deeds_n:] if d.boat_id != boat.id and d.boat != boat_name(boat.id)
                 and world.time - d.t < OLD_S and d.what != EVIDENCE
                 and (d.what != SILENT or d.boat not in alive and not self._staff_after(world, d) and (d.area == self.adef.key or d.boat in told))]
        if not fresh:
            return None
        gone = tuple(sorted({d.boat for d in fresh if d.what == SILENT}))
        here = next((d.boat for d in fresh if d.what == SILENT and d.area == self.adef.key), None)
        return RadioMessage(news_text(fresh), friend=(here, False) if here is not None else None,
                            world=FleetWord(gone=gone) if gone else None)

    def _deeds_told(self, world: World, a: Assignment, m: RadioMessage) -> None:
        a.deeds_n = len(self.deeds)
        a.deeds_t = [*[t for t in a.deeds_t if world.time - t < OLD_S], world.time]
        if m.world is not None:
            self._note_comrades(a, m.world)

    # ------------------------------------------------------------------ slutrapporten
    def contributions(self, world: World) -> list[dict[str, str]]:
        """Vad varje båt bidrog med i epoken: [{båten, havet, orden}], de som gjort mest först. I det egna havet också det som aldrig
        rapporterades. Varje båt för sig, också när en ny båt har den förlorades namn."""
        here = self.adef.key
        rows: dict[tuple[str, str, str], list[Deed]] = {(boat_name(b), here, b): [] for b in self.entered if not is_staff(world, b)}
        for d in [*self.deeds, *(Deed(boat_name(b), here, SUNK, s, t, boat_id=b) for b, s, t in self.unreported),
                  *(Deed(boat_name(b), here, TASK, t=t, boat_id=b) for b, t in self.unsaid),
                  *(Deed(boat_name(b), here, SILENT, boat_id=b) for b in self.unheard_boats(world))]:
            rows.setdefault((d.boat, d.area, d.boat_id), []).append(d)
        lost = {k for k, ds in rows.items() if any(d.what == SILENT for d in ds)}
        # det båten gjorde innan havet byggdes om (V2) hör till samma båt, som går kvar här med sitt namn
        for k in [k for k in rows if k[1] == here and k[2] not in self.entered and k not in lost]:
            if (now := next((e for e in rows if e[:2] == k[:2] and e[2] in self.entered and e not in lost), None)) is not None:
                rows[now] = [*rows.pop(k), *rows[now]]
        for name, area, _ in self.comrades:
            if not any(k[0] == name and k not in lost for k in rows):
                rows[name, area, ""] = []
        out = []
        for (name, area, _), ds in rows.items():
            sunk, tasks = [d for d in ds if d.what == SUNK], sum(d.what == TASK for d in ds)
            words = [f"sänkte {_ships(sunk)}"] if sunk else []
            if tasks:
                words.append(f"löste {NUMBERS[tasks] if tasks < len(NUMBERS) else tasks} uppdrag")
            if proofs := sum(d.what == EVIDENCE for d in ds):
                words.append(f"sände {'ett' if proofs == 1 else NUMBERS[proofs] if proofs < len(NUMBERS) else proofs} bevis till staben")
            if any(d.what == SILENT for d in ds):
                words.append("kom inte hem")
            out.append((-len(sunk) * 2 - tasks, name, {"boat": name, "area": AREA_NAMES[area], "text": _and(words or ["patrullerade"])}))
        return [r for *_, r in sorted(out, key=lambda x: x[:2])]
