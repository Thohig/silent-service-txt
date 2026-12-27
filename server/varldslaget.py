"""Världens läge (V1, `docs/historik/PLAN_EN_VARLD.md`): lobbyn äger det som är gemensamt för de fyra haven.

Filen är `<datamapp>/varldslaget.json` (0600, atomärt med fsync, som `server/overfarter.py`), och bara lobbyn skriver den.
Haven talar aldrig med varandra: de rapporterar hit (ramen `v`, `omrade.Area.world_frame`) och lyder (`varlden`,
`message`; `omrade.Area.world_state`).

- **Världstiden W** är sekunder sedan världens start (`sim/epok.py`: den 21 oktober 1962 klockan 19.00 UTC). Världens datum är
  det hav i den här världen som kommit längst (`w`): det går aldrig bakåt och står still när ingen spelar.
- **Läget** (fred, kris, krig, avtal) byts i alla haven på en gång: krisen och överenskommelsen efter kalendern (`CRISIS_W`,
  `AGREEMENT_W`), krisen tidigare och kriget av spelarna, med samma regel som ett ensamt hav har (`epok.tips`), och kriget också av en händelse
  som ingen spelare styr (UT7, `sim/utbrottet.py`: ödet är draget ur världens nummer och ett hemligt tal, så filen bär bara `secret` och `fate_w`: det som ligger före den tiden kommer inte. En värld
  som gick före UT7 får sitt öde från den dag den är på). Tiden för en händelse är W när den kom hit: annars
  hade ett hav som ligger efter aldrig kunnat räknas ihop med ett som ligger före. Tar läget ett steg är händelserna förbrukade.
- **Kaptensnumren:** samma spelare i två hav är en kapten, och det är också två nycklar från samma nät (`Guard.same`).
  Numret (`captain`) följer med `enter`; adressen står aldrig i filen.
- **Händelserna** har ett slumpat id och ett revisionsnummer. Havet sparar dem innan de skickas och skickar dem tills de är
  kvitterade; här räknas var och en en gång. En båt som går upp på signalerna (B1) stryker sitt eget havs händelser.
- **Världens slut** är ett dygn efter överenskommelsen, eller en vecka efter ett krigsutbrott (`epok.end_at`). `ENDING_S` före säger `message` att slutet är nära, och haven kallar hem
  sina båtar. Vid slutet börjar en ny värld (`nummer` räknas upp); stängda hav hör då till den gamla och börjar om när de
  öppnas. Ägarna till båtarna i dem får veta varför var de än går in (`former`, `why`, `told`).
- **Datumet** (V2): ett hav som legat stilla byggs om på världens dag när det öppnas (`omrade.Area._behind`: minst
  `REBUILD_BEHIND_S` efter, och ingen kapten där på `REBUILD_AWAY_S`). **Takten** (`pace`): det hav som ligger främst går högst
  `LEAD_CAP`× när en annan spelare har en levande båt och varit inne det senaste dygnet, så att de andra hinner med.
- **Namnen** (V2): varje hav har tolv egna (`ownship.home_names`), och `message` bär de som är upptagna i de andra haven och på
  väg. Båtarna i haven (`boats`) kommer med ramen `v` och ur havens lägen, och sparas inte.
- **Numret** är områdenas `epoch`. Den första gemensamma världen är ett högre än det högsta i något havs läge eller arkiv.

Första gången, utan fil, kopieras `omraden/` och `overfarter.json` till `fore-varlden/`, för vägen tillbaka till förra
versionen (`docs/SERVER.md`). Är filen borta eller trasig senare tas läget ur havens `lage.json`: högsta numret, längsta W och
skarpaste läget. Världen börjar aldrig om av det.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from sim.epok import (AGREEMENT, AGREEMENT_W, CRISIS, CRISIS_W, ENDING_S, HEAVY_WEIGHT, LAGEN, PEACE, WAR, WORLD_DAY,
                      WORLD_UTC_S, end_at, tips)
from sim import utbrottet
from sim.bevis import CALM, EVIDENCE, strikes, struck
from sim.state import EPOCH

from . import felplats, sparande
from .overfarter import Crossings

FILE = "varldslaget.json"
VERSION = 1
BEFORE = "fore-varlden"             # kopian av haven från före den gemensamma världen
REBUILD_BEHIND_S = 12 * 3600        # världstid: ett hav så här långt efter världens datum byggs om på dess dag när det öppnas …
REBUILD_AWAY_S = 8 * 3600.0         # … om ingen kapten varit där så här länge (verklig tid)
LEAD_S = 3600                       # världstid: havet ligger främst när det är mindre än så efter världens datum …
LEAD_OFF_S = 2 * 3600               # … tills det är mer än så efter
LEAD_CAP = 10                       # så fort får det främsta havet gå när en annan spelare är med
LEAD_RECENT_S = 24 * 3600.0         # verklig tid: en spelare räknas så länge efter att den senast var inne
W_SAVE_S = 60.0                     # verklig tid: har bara världstiden ändrats sparas filen högst så ofta (haven har den också)
SEEN_KEPT = 2000                    # så många mottagna händelsers id minns lobbyn
RECOVERED_CAPTAINS = 1000           # återskapad ur haven: numren börjar här, så att ingen får ett som redan finns i ett hav
DEEDS_KEPT = 200                     # båtarnas bragder i världen (KM1): så många som epokens slutrapport kan behöva …
PROOFS_KEPT = 50                     # … och bilder och bevis (RA4) för sig, så att de aldrig tränger ut en sänkning eller ett uppdrag
ABOARD_S = 60.0                      # verklig tid: så länge efter sitt senaste livstecken räknas kaptenen som ombord (V3)
GONE_HIDDEN_S = 24 * 3600.0          # … och så länge står hans båt kvar på menyns världskarta
WAR_END, PEACE_END, DEPLOYED = "krigsslut", "avtal", "driftsattning"


@dataclass(frozen=True)
class Shot:
    """En händelse som `epok.tips` läser den."""
    t: int
    who: str
    weight: int
    row: dict


def date_words(w: float) -> str:
    """Världens datum (UTC) vid världstiden w: "28 oktober"."""
    day = (WORLD_DAY * 86400 + WORLD_UTC_S + int(w)) // 86400
    return f"{day} oktober" if day <= 31 else f"{day - 31} november"


def new_secret() -> str:
    """Världens hemliga tal, som ödet dras ur (`utbrottet.plan`)."""
    return secrets.token_hex(16)


class WorldState:
    def __init__(self, root: Path, areas: Iterable[str], clock: Callable[[], float] = time.time,
                 log: Callable[..., None] | None = None, crossings: Crossings | None = None) -> None:
        """areas: världens hav (`omrade.WORLD_AREAS`, och mätningens kopior). log: händelseloggen (`EventLog.write`).
        crossings: båtarna på väg mellan haven (None: inga, i testerna)."""
        self.crossings = crossings
        self.log = log or (lambda *_, **__: None)
        self.root, self.areas, self.clock = Path(root), tuple(areas), clock
        self.path = self.root / FILE
        self.number = 1
        self.rev = 1
        self.w = 0
        self.secret = new_secret()                  # blandas in i ödet (UT7): aldrig i `status`, loggen eller till en klient
        self.fate_w = 0                             # ödet (`utbrottet.plan`) gäller efter den här världstiden (UT7)
        self.warned: list[list[int]] = []           # dagarna läget hårdnat: [dagen, världstiden]
        self.phase = PEACE
        self.steps: list[dict[str, Any]] = []       # {lage, w, batar: [[hav, namn]], skott, sankt}, och `orsak` (UT7)
        self.events: list[dict[str, Any]] = []      # de som räknas nu: {id, hav, bat, kapten, vikt, skott, sankt, t, sist (när den senast växte)}
        self.seen: dict[str, int] = {}              # händelsens id → senaste revisionen
        self.news: dict[str, str] = {}              # havet → id:t på dess senaste skarpa händelse
        self.captains: dict[str, str] = {}          # ägaren (SHA-256) → kaptenens nummer i den här världen
        self._captain_n = 0
        self.seas: dict[str, int] = {}              # havet → dess senaste världstid
        self.last: dict[str, Any] | None = None     # hur den förra världen slutade: {epok, skal, datum}
        self.boats: dict[str, dict[str, list]] = {}     # havet → ägaren (SHA-256) → [båtens namn, när den senast hade sin kapten]
        self.deeds: list[dict[str, str]] = []       # båtarnas bragder (KM1): {id, hav, bat, vad, fartyg, nr} (nr: vilken av båtarna med namnet)
        self.quiet: dict[str, list[str]] = {}       # havet → namnen på de förlorade båtarna som staben ännu tror är där (`Area.quiet`)
        self.calm = 0                               # lugnande bevis sedan läget ändrades eller en händelse ströks (RA4, `sim/bevis.py`)
        self.struck_w: int | None = None            # när den senast ströks, i världstid
        self.struck: list[dict[str, Any]] = []      # de strukna sedan läget ändrades, som `events`: växer en räknas den igen
        self._leads: set[str] = set()               # haven som ligger främst (`pace`)
        self.ending_told = False                    # har haven fått veta att slutet är nära (sparat: `_advance`)
        self._unsaved = False                       # den senaste sparningen misslyckades: inget kvitteras förrän en gått
        self.former: dict[str, str] = {}            # ägarna (SHA-256) som inte fått veta att deras värld slutat → skälet
        self._saved_real = -1e9
        self._load()

    # ------------------------------------------------------------------ filen
    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text())
            self._read(raw)
        except FileNotFoundError:
            self._first()
            self._catch_up()
            return
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"{self.path}: {felplats.tell(e)}: läget tas ur haven", file=sys.stderr, flush=True)
            aside = self.path.with_name(f"{self.path.name}.olasbar-{int(self.clock())}")
            try:
                os.replace(self.path, aside)
            except OSError:
                pass
            self.__dict__.update(self._blank())
            self._first()
            self._catch_up()
            return
        if raw["kod"] < EPOCH:                      # en ändring som inte går att migrera: staben kallar hem alla båtar
            self._new_world(DEPLOYED)
            self._saved()
        else:
            self._catch_up()
            if "odets_tal" not in raw:              # en fil från före UT7: talet ska stå där innan något hav får det
                self._saved()

    @staticmethod
    def _blank() -> dict[str, Any]:
        return {"number": 1, "rev": 1, "w": 0, "phase": PEACE, "steps": [], "events": [], "seen": {}, "news": {},
                "captains": {}, "_captain_n": 0, "seas": {}, "last": None, "former": {}, "boats": {}, "_leads": set(),
                "ending_told": False, "deeds": [], "quiet": {}, "calm": 0, "struck_w": None, "struck": [],
                "fate_w": 0, "warned": [], "secret": new_secret()}

    def _read(self, raw: Any) -> None:
        if not isinstance(raw, dict) or raw.get("version") != VERSION or raw["lage"] not in LAGEN:
            raise ValueError("filen är inget världsläge i den här versionen")
        self.number, self.rev, self.w = int(raw["nummer"]), int(raw["rev"]), int(raw["w"])
        self.phase = raw["lage"]
        self.steps = [{"lage": str(s["lage"]), "w": int(s["w"]), "batar": [[str(a), str(b)] for a, b in s["batar"]],
                       "skott": int(s["skott"]), "sankt": int(s["sankt"]), **({"orsak": str(s["orsak"])} if s.get("orsak") else {})}
                      for s in raw["steg"]]
        self.fate_w = int(raw.get("odet_fran", self.w))
        self.secret = str(raw.get("odets_tal") or self.secret)
        self.warned = [[int(d), int(w)] for d, w in raw.get("varningar", ())]
        self.events, self.struck = ([{"id": str(e["id"]), "hav": str(e["hav"]), "bat": str(e["bat"]), "kapten": str(e["kapten"]),
                                      **{k: int(e[k]) for k in ("vikt", "skott", "sankt", "t")}, "sist": int(e.get("sist", e["t"]))}
                                     for e in rows] for rows in (raw["handelser"], raw.get("strukna", ())))
        self.seen = {str(k): int(v) for k, v in raw["mottagna"].items()}
        self.news = {str(k): str(v) for k, v in raw["nyheter"].items()}
        self.captains, self._captain_n = {str(k): str(v) for k, v in raw["kaptener"].items()}, int(raw["kapten_n"])
        self.seas = {str(k): int(v) for k, v in raw["haven"].items()}
        self.last = raw["forra"]
        if self.last is not None:
            self.last = {"epok": int(self.last["epok"]), "skal": str(self.last["skal"]), "datum": self.last["datum"]}
        self.former = {str(k): str(v) for k, v in raw["former"].items()}
        self.ending_told = bool(raw.get("slut_sagt"))
        self.deeds = [{**{k: str(d[k]) for k in ("id", "hav", "bat", "vad", "fartyg")}, "nr": str(d.get("nr", ""))} for d in raw.get("bragder", ())]
        self.calm = int(raw.get("lugna", 0))
        self.struck_w = None if raw.get("struken") is None else int(raw["struken"])
        int(raw["kod"])

    def _state(self) -> dict[str, Any]:
        return {"version": VERSION, "nummer": self.number, "kod": EPOCH, "rev": self.rev, "w": self.w, "lage": self.phase,
                "steg": self.steps, "handelser": self.events, "mottagna": self.seen, "nyheter": self.news,
                "kaptener": self.captains, "kapten_n": self._captain_n, "haven": self.seas, "forra": self.last,
                "former": self.former, "slut_sagt": self.ending_told, "bragder": self.deeds, "lugna": self.calm, "struken": self.struck_w,
                "strukna": self.struck, "odet_fran": self.fate_w, "odets_tal": self.secret,
                "varningar": self.warned}

    def save(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(self._state(), f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        self._saved_real = time.monotonic()

    def _saved(self) -> bool:
        try:
            self.save()
            self._unsaved = False
            return True
        except OSError as e:
            self._unsaved = True
            print(f"{self.path}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            return False

    def _store(self, key: str) -> sparande.Store:
        return sparande.Store(sparande.area_file(self.root, key), key)

    def _first(self) -> None:
        """Ingen fil som går att läsa: den första gemensamma världen, eller en vars fil försvunnit (haven säger det)."""
        summaries = {k: s for k in self.areas if (s := self._store(k).read_summary()) is not None}
        shared = {k: s for k, s in summaries.items() if _world_of(s) is not None and s.get("code_epoch") == EPOCH}
        highest = max([s["epoch"] for s in summaries.values() if isinstance(s.get("epoch"), int)]
                      + [n for k in self.areas for n in self._store(k).epochs()], default=0)
        if shared and max(s["epoch"] for s in shared.values()) >= highest:
            self._recover(highest, {k: s for k, s in shared.items() if s["epoch"] == highest})
            self._recover_former(highest, summaries)
        else:
            if summaries or any(self._store(k).candidates() for k in self.areas):
                self._keep_before()
                self._former(DEPLOYED, summaries, self._collect_posts())
                self.last = {"epok": max(1, highest), "skal": DEPLOYED, "datum": None}
                highest = max(1, highest)
            self.number = highest + 1
        self._saved()

    def _recover(self, number: int, seas: dict[str, dict]) -> None:
        self.number = number
        self._captain_n = RECOVERED_CAPTAINS
        worlds = {k: _world_of(s) for k, s in seas.items()}
        self.seas = {k: v["w"] for k, v in worlds.items()}
        best = max(worlds.values(), key=lambda v: (LAGEN.index(v["lage"]), len(v["steg"]), v["w"]))
        self.phase, self.steps = best["lage"], best["steg"]
        self.rev = 1 + max(v["rev"] for v in worlds.values())
        self.w = self.fate_w = max(self.seas.values())
        if (fate := next((v for v in worlds.values() if isinstance(v.get("odet_fran"), int) and isinstance(v.get("odets_tal"), str)), None)) is not None:
            self.fate_w, self.secret = fate["odet_fran"], fate["odets_tal"]        # samma öde, också det ett hav hann förbi
        print(f"{self.path}: återskapad ur {', '.join(sorted(seas))}: värld {number}, {self.phase}", file=sys.stderr, flush=True)
        self._advance()

    def _recover_former(self, number: int, summaries: dict[str, dict]) -> None:
        """Haven som inte öppnats i den här världen än hör till en som är slut: deras kaptener får beskedet, också de som
        kanske redan fått det (det går inte att veta), men inte den som har en båt i den här världen."""
        mine = [s for s in summaries.values() if s["epoch"] == number]
        last = next((s["forra"] for s in mine if _last_ok(s.get("forra"))), None)
        if self.number == number:                   # annars slutade också den världen nu (`_recover`), och `last` är den
            self.last = last
        old = {k: s for k, s in summaries.items() if s["epoch"] != number}
        if not old:
            return
        here = {h for s in mine for h in owners_of(s)} | self._collect_posts()
        why = last["skal"] if last is not None else WAR_END if all(
            s.get("code_epoch") == EPOCH for s in old.values()) else DEPLOYED
        self._former(why, old, here)

    def _catch_up(self) -> None:
        """Vid starten: världstiden ur haven (filen sparas inte varje gång den ändras)."""
        for k in self.areas:
            self.read_sea(k, self._store(k).read_summary())

    def read_sea(self, key: str, summary: dict | None) -> None:
        """Läget bredvid ett stängt havs fil (`Area.summary`): dess båtar och världstid, om det hör till den här världen."""
        world = _world_of(summary) if summary is not None else None
        if world is None or summary["epoch"] != self.number:
            return
        owners, seen = summary.get("owners"), summary.get("sedda")
        if isinstance(owners, dict):
            seen = seen if isinstance(seen, dict) else {}
            self.boats[key] = {str(h): [str(name), seen.get(h) if isinstance(seen.get(h), (int, float)) else 0.0]
                               for h, name in owners.items()}
        self.quiet[key] = _strings(summary.get("tysta"))
        if LAGEN.index(world["lage"]) > LAGEN.index(self.phase):
            # havet har fått ett läge som inte står i filen (en sparning som misslyckades): världen går aldrig tillbaka. Kalendern
            # ger det inte alltid igen: krisen kom 19.00 före 2026-12-24 och kommer 23.00 nu
            self.phase, self.steps, self.events = world["lage"], world["steg"], []
            self.rev = max(self.rev, world["rev"]) + 1
        if world["w"] != self.seas.get(key):
            self._reached(key, world["w"])
            self._advance()

    def _keep_before(self) -> None:
        """Haven som de var före den gemensamma världen, en gång: till `fore-varlden/`. Hårda länkar där det går: filerna i
        `omraden/` skrivs alltid om med en ny."""
        dst = self.root / BEFORE
        if (dst / "omraden").is_dir():
            return
        if dst.exists():                            # en halv kopia, eller en tom mapp: undan, så att en hel får plats
            os.replace(dst, dst.with_name(f"{BEFORE}.ofullstandig-{int(self.clock())}"))
        tmp = self.root / (BEFORE + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            tmp.mkdir(parents=True)
            if (src := self.root / "omraden").is_dir():
                shutil.copytree(src, tmp / "omraden", copy_function=_link)
            if (src := self.root / "overfarter.json").exists():
                shutil.copy2(src, tmp / src.name)
            os.replace(tmp, dst)
        except OSError as e:                        # hellre ingen värld än ingen väg tillbaka
            raise RuntimeError(f"haven gick inte att kopiera till {dst}: {e}") from e

    # ------------------------------------------------------------------ tiden och läget
    @property
    def end_w(self) -> int:
        """Världens slut som läget är nu (`epok.end_at`): ett dygn efter överenskommelsen, eller krigets vecka."""
        return end_at(self.phase, next((s["w"] for s in self.steps if s["lage"] == self.phase), None))

    @property
    def ending(self) -> bool:
        return self.w >= self.end_w - ENDING_S

    def _reached(self, key: str, w: int) -> None:
        """Havets tid följer havet, också bakåt (en säkerhetskopia): bara världens datum är det längsta."""
        self.seas[key] = w
        self.w = max(self.w, w)

    def forget(self, key: str) -> None:
        """Havets fil har bytts mot en kopia (`Areas.restart`): dess tid är okänd tills det öppnats."""
        if self.seas.pop(key, None) is not None:
            self._leads.discard(key)
            self._saved()

    def pace(self, key: str) -> int | None:
        """Taket för takten i havet, eller None: `LEAD_CAP` när det ligger främst och minst två spelare är med i världen (en
        levande båt i något hav eller på väg, och inne det senaste dygnet; samma kapten räknas en gång). Den som är ensam, och
        de som ligger efter, går så fort de vill."""
        behind = self.w - self.seas.get(key, 0)
        if behind < LEAD_S:
            self._leads.add(key)
        elif behind > LEAD_OFF_S:
            self._leads.discard(key)
        if key not in self._leads:
            return None
        now = self.clock()
        active = {self.captains.get(h, h) for boats in self.boats.values() for h, (_, seen) in boats.items()
                  if now - seen < LEAD_RECENT_S}
        active |= {self.captains.get(h, h) for h, _, left in self.crossing() if now - left < LEAD_RECENT_S}
        return LEAD_CAP if len(active) > 1 else None

    def note_gap(self, vad: str, key: str) -> None:
        """Hur långt haven ligger efter världens datum, i händelseloggen (timmar): när ett hav öppnas och stängs."""
        self.log("varld", vad=vad, omrade=key, nummer=self.number, varldstid=self.w,
                 efter_h={k: round((self.w - w) / 3600, 1) for k, w in sorted(self.seas.items())})

    def _advance(self) -> bool:
        """Läget efter kalendern och händelserna, och världens slut. Sant om det som haven ska veta ändrades."""
        rev = self.rev
        if self.w >= CRISIS_W and self.phase == PEACE:
            self._step(CRISIS, CRISIS_W, [])
        if self.phase == CRISIS:                    # kriget som ingen spelare styr (UT7): före det spelarna tippar nu, och före den 28
            fate = utbrottet.plan(self.number, self.secret)
            for day, at in fate.warnings:
                if self.fate_w < at <= self.w and all(d != day for d, _ in self.warned):
                    self.warned.append([day, at])
                    self.rev += 1
                    self.log("varld", vad="varning", nummer=self.number, varldstid=at, dag=day)
            if fate.war_w is not None and self.fate_w < fate.war_w <= self.w:
                self._step(WAR, fate.war_w, [], fate.cause)
        if self.w >= AGREEMENT_W and self.phase == CRISIS:
            self._step(AGREEMENT, AGREEMENT_W, [])
        if self.phase in (PEACE, CRISIS):
            tipped = max((s["w"] for s in self.steps if s["batar"]), default=None)
            by = tips((Shot(e["t"], e["kapten"], e["vikt"], e) for e in self.events), self.w, tipped)
            if by:
                self._step(CRISIS if self.phase == PEACE else WAR, self.w, [e.row for e in by])
        if self.w >= self.end_w:
            self._new_world(WAR_END if self.phase == WAR else PEACE_END)
        if self.ending != self.ending_told:         # mot det som sagts, inte mot nyss: `w` har redan höjts
            self.ending_told = self.ending
            self.rev += 1
        return self.rev != rev

    def _step(self, phase: str, w: int, by: list[dict], cause: str | None = None) -> None:
        boats = []
        for e in by:
            if [e["hav"], e["bat"]] not in boats:
                boats.append([e["hav"], e["bat"]])
        self.phase = phase
        self.steps = [*self.steps, {"lage": phase, "w": w, "batar": boats, "skott": sum(e["skott"] for e in by),
                                    "sankt": sum(e["sankt"] for e in by), **({"orsak": cause} if cause else {})}]
        self.events, self.struck, self.calm, self.struck_w = [], [], 0, None
        self.rev += 1
        self.log("varld", vad="lage", nummer=self.number, lage=phase, varldstid=w, tippad=boats or None, orsak=cause)

    def _new_world(self, why: str) -> None:
        """Världen är slut och en ny börjar. Haven som är stängda hör till den gamla (`omrade.Areas._old`)."""
        summaries = {k: s for k in self.areas if (s := self._store(k).read_summary()) is not None}
        # ett hav från en ännu äldre värld: dess kaptener står redan i `former`, eller har fått veta det
        self._former(why, {k: s for k, s in summaries.items() if s.get("epoch") == self.number}, self._collect_posts())
        last = {"epok": self.number, "skal": why, "datum": date_words(min(self.w, self.end_w))}
        number, rev, former = self.number + 1, self.rev + 1, self.former
        self.__dict__.update(self._blank())
        self.number, self.rev, self.former, self.last = number, rev, former, last
        self.log("varld", vad="slut", nummer=last["epok"], skal=why, datum=last["datum"])

    def _former(self, why: str, summaries: dict[str, dict], sailing: Iterable[str] = ()) -> None:
        """Ägarna i haven får veta att deras värld slutat, utom de vars båt är på väg (`sailing`): den finns kvar."""
        for s in summaries.values():
            for h in owners_of(s):
                if h not in sailing:
                    self.former[h] = why

    def _collect_posts(self) -> set[str]:
        """Båtarna som lämnat ett hav och som lobbyn inte kvitterat (`Area.posts`) till överfarterna nu, när havet hör till en
        värld som är slut: annars syns de inte för `Areas.boat_of` förrän någon öppnar det, och kaptenen får två båtar.
        Numret känns igen när havet skickar dem själv. Svaret är ägarna till alla överfarter som gäller."""
        for k in self.areas:
            posts = (self._store(k).read_summary() or {}).get("pa_vag")
            if posts is None:                       # ett läge från före fältet: ur filen själv, en gång
                posts = self._store(k).posts()
            for p in posts if isinstance(posts, list) else ():
                if self.crossings is not None:
                    self.crossings.add(p)
        return {h for h, _, _ in self.crossing()}

    # ------------------------------------------------------------------ från haven
    def heard(self, key: str, msg: dict) -> tuple[list[list], bool]:
        """Ramen `v` ur ett öppet hav: {nummer, w, handelser, batar}. Svaret är kvittenserna ([id, revision]), när de står i filen,
        och om haven ska få ett nytt läge. Ett hav ur en gammal värld räknas inte."""
        if msg.get("nummer") != self.number or key not in self.areas:
            return [], False
        w, rev, names = self.w, self.rev, self._names(key)
        self._reached(key, int(msg["w"]))
        if isinstance(msg.get("batar"), dict):
            self.boats[key] = {str(h): [str(name), float(seen)] for h, (name, seen) in msg["batar"].items()}
            self.quiet[key] = _strings(msg.get("tysta"))
        acks, new = [], False
        for e in msg.get("handelser") or ():
            id, n = str(e["id"]), int(e["rev"])
            acks.append([id, n])
            if self.seen.get(id, 0) >= n:
                continue
            known, new = id in self.seen, True
            self.seen.pop(id, None)
            self.seen[id] = n
            if e["slag"] == "kamrat":               # en bragd, till de andra haven: inget som ändrar läget
                self.deeds.append({"id": id, "hav": key, **{k: str(e[k]) for k in ("bat", "vad", "fartyg")}, "nr": str(e.get("nr", ""))})
                proof = e["vad"] == EVIDENCE
                same = [d for d in self.deeds if (d["vad"] == EVIDENCE) == proof]
                if len(same) > (PROOFS_KEPT if proof else DEEDS_KEPT):      # den äldsta av samma slag går bort
                    self.deeds.remove(same[0])
                self.rev += 1
                if proof:                           # bilder och bevis (RA4): de kan bara skjuta upp ett skifte
                    self._evidence(str(e["fartyg"]))
                continue
            if e["slag"] == "lugn":
                self.events, self.struck = ([x for x in rows if x["hav"] != key] for rows in (self.events, self.struck))
                continue
            if known:                               # samma händelse har vuxit: fler skott, eller en träff
                row = next((x for x in self.events if x["id"] == id), None)
                if row is None and (row := next((x for x in self.struck if x["id"] == id), None)) is not None:
                    self.struck.remove(row)         # struken medan båten sköt vidare (havet ligger efter `w`): den räknas igen
                    self.events.append(row)
                if row is not None:
                    row.update({**{k: int(e[k]) for k in ("vikt", "skott", "sankt")}, "sist": self.w})
                continue
            if self.phase in (PEACE, CRISIS):
                self.events.append({"id": id, "hav": key, "bat": str(e["bat"]), "kapten": str(e["kapten"]),
                                    "vikt": max(1, min(HEAVY_WEIGHT, int(e["vikt"]))), "skott": int(e["skott"]),
                                    "sankt": int(e["sankt"]), "t": self.w, "sist": self.w})
            self.news[key] = id
            self.rev += 1
        for old in list(self.seen)[:-SEEN_KEPT]:
            del self.seen[old]
        self._advance()
        if new or self._unsaved or self.rev != rev or self.w != w and time.monotonic() - self._saved_real >= W_SAVE_S:
            if not self._saved():
                acks = []
        return acks, self.rev != rev or self._names(key) != names

    def _evidence(self, what: str) -> None:
        """Två lugnande bevis stryker i krisen den äldsta lätta händelsen, i vilket hav den än hände, högst en per dygn
        (`bevis.strikes`). Aldrig i fred: då kunde kriget komma tidigare (`sim/bevis.py`)."""
        if what != CALM or self.phase != CRISIS:
            return
        self.calm += 1
        if strikes(self.calm, self.w, self.struck_w) and (row := struck(((e, e["sist"], e["vikt"]) for e in self.events), self.w)) is not None:
            self.events.remove(row)
            self.struck.append(row)
            self.calm, self.struck_w = 0, self.w
            self.log("varld", vad="bevis", nummer=self.number, varldstid=self.w, struken=row["id"])

    def crossing(self) -> list[tuple[str, str, float]]:
        """Båtarna på väg mellan haven: (ägaren, namnet, när den gick)."""
        return [(p["owner"], p["bag"]["name"], p["left"]) for p in self.crossings.posts.values()] if self.crossings else []

    def _names(self, key: str) -> list[str]:
        return sorted(name for name, _ in self.boats.get(key, {}).values())

    def names_away(self, key: str) -> list[str]:
        """Båtnamnen som är upptagna i de andra haven och på väg mellan dem."""
        return sorted({n for k in self.boats if k != key for n in self._names(k)} | {name for _, name, _ in self.crossing()})

    def comrades(self, key: str) -> list[list]:
        """Båtarna i de andra haven och på väg mellan dem, till havet `key` (V3, världskartan): [namnet, havet, målet eller
        None]. En båt på väg räknas bara där. En förlorad båt står kvar tills staben märkt att den är tyst (`Area.quiet`), om
        ingen ny har namnet. Aldrig ägaren, läget i havet eller varför båten går."""
        sailing = {p["owner"]: [p["bag"]["name"], p["bag"]["from"], p["bag"]["to"]] for p in self._posts()}
        out = [*sailing.values(), *([name, k, None] for k, boats in self.boats.items() if k != key
                                    for h, (name, _) in boats.items() if h not in sailing)]
        out += [[n, k, None] for k, names in self.quiet.items() if k != key for n in names if not any(b[0] == n for b in out)]
        return sorted(out, key=lambda b: b[0])

    def _posts(self) -> list[dict]:
        return list(self.crossings.posts.values()) if self.crossings else []

    def map_boats(self) -> tuple[dict[str, list[dict]], list[dict]]:
        """Båtarna som menyn visar dem (V3): per hav, och de på väg. `borta`: kaptenen är inte ombord (dämpad på kartan); efter
        `GONE_HIDDEN_S` står båten inte alls. Bara namnen och haven: `/k114/omraden` läser den som vill."""
        now, posts = self.clock(), self._posts()
        sailing = {p["owner"] for p in posts}

        def row(name: str, seen: float) -> dict[str, Any]:
            return {"namn": name, "slag": "spelare", **({"borta": True} if now - seen > ABOARD_S else {})}
        seas = {k: sorted((row(name, seen) for h, (name, seen) in self.boats.get(k, {}).items()
                           if h not in sailing and now - seen <= GONE_HIDDEN_S), key=lambda r: r["namn"]) for k in self.areas}
        for k, rows in seas.items():            # förlorade utan att staben märkt det: som en båt vars kapten är borta
            rows += [row(n, 0.0) for n in self.quiet.get(k, ()) if not any(r["namn"] == n for r in rows)]
            rows.sort(key=lambda r: r["namn"])
        return seas, sorted(({**row(p["bag"]["name"], p["due"]), "fran": p["bag"]["from"], "till": p["bag"]["to"]}
                             for p in posts if now - p["due"] <= GONE_HIDDEN_S), key=lambda r: r["namn"])

    def captain(self, h: str, same: Iterable[str] = ()) -> str:
        """Kaptenens nummer i världen: spelarens (SHA-256), annars det som en annan nyckel från samma nät har, annars ett nytt."""
        who = self.captains.get(h) or next((self.captains[o] for o in same if o in self.captains), None)
        if who is None:
            self._captain_n += 1
            who = f"K{self._captain_n}"
        if self.captains.get(h) != who:
            self.captains[h] = who
            self._saved()
        return who

    # ------------------------------------------------------------------ till haven och spelarna
    def message(self, key: str = "") -> dict[str, Any]:
        """Ordern `varlden` till havet `key`: hela läget, aldrig en ändring. `w` är världens datum när den skrevs; att bara den
        ändrats ger ingen ny `rev` och ingen ny order. `namn` (V2) kan ändras utan en ny `rev`."""
        return {"op": "varlden", "rev": self.rev, "nummer": self.number, "w": self.w, "lage": self.phase, "steg": self.steps,
                "nyheter": [{"id": i, "hav": k} for k, i in self.news.items()], "slut_w": self.end_w,
                "slut_nara": self.ending, "forra": self.last, "namn": self.names_away(key), "kamrater": self.comrades(key),
                "bragder": self.deeds, "varningar": self.warned,
                "odet_fran": self.fate_w, "odets_tal": self.secret}     # till havets läge på servern (`Area.summary`), för `_recover`

    def why(self, h: str) -> str | None:
        """Varför spelarens förra värld slutade, om han hade en båt i den och inte fått veta det."""
        return self.former.get(h)

    def told(self, h: str) -> None:
        if self.former.pop(h, None) is not None:
            self._saved()

    def lost(self, h: str) -> None:
        """Spelarens båt gick in i ett hav ur världen som just slutat (`app.Server._arrived`): han får veta det sedan."""
        if self.last is not None and h not in self.former:
            self.former[h] = self.last["skal"]
            self._saved()

    def status(self) -> dict[str, Any]:
        """Världen i menyn (`/k114/omraden`): inga spelare och inga händelser. `skede` är läget; `lage` är vad en sida öppnad före
        E3 känner till (den kraschar på `avtal`)."""
        return {"nummer": self.number, "datum": date_words(self.w), "lage": CRISIS if self.phase == AGREEMENT else self.phase,
                "skede": self.phase, "slut_nara": self.ending, "forra": self.last}


def owners_of(summary: dict) -> list[str]:
    """Ägarna i ett havs läge: de som har en båt där, och de vars båt slutade med världen medan de var borta (VS1)."""
    owners = summary.get("owners")
    return [*(str(h) for h in (owners if isinstance(owners, dict) else ())), *_strings(summary.get("slut_med_varlden"))]


def _strings(v: Any) -> list[str]:
    return [str(x) for x in v] if isinstance(v, list) else []


def _last_ok(last: Any) -> bool:
    return isinstance(last, dict) and isinstance(last.get("epok"), int) and isinstance(last.get("skal"), str) and "datum" in last


def _world_of(summary: dict) -> dict | None:
    """Världens läge i ett havs läge (`Area.summary`, `varld`), eller None: ett hav från före V1, eller fel form."""
    v = summary.get("varld")
    if not isinstance(v, dict) or not isinstance(summary.get("epoch"), int) or v.get("lage") not in LAGEN or \
            not all(isinstance(v.get(k), int) for k in ("w", "rev")) or not isinstance(v.get("steg"), list):
        return None
    return v


def _link(src: str, dst: str) -> str:
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return dst
