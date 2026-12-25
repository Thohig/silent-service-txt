"""Händelseloggen på servern (planens A2, mot missbruk): vad som hänt i världens områden och i lobbyn, för den som
sköter servern (`k114-admin logg`, `server/admin.py`).

En fil per område och en för lobbyn, `<datamapp>/logg/<område>.jsonl` och `logg/lobby.jsonl`: en JSON-rad per
händelse, och varje fil har bara en skrivare (områdets process, eller lobbyn). Filen roteras när den är större än
`MAX_BYTES` (`<namn>.1.jsonl` … `<namn>.<KEEP>.jsonl`, den äldsta faller bort), så att loggen aldrig växer utan gräns
och gamla rader försvinner av sig själva (~`MAX_BYTES` · (`KEEP` + 1) per fil). Rader äldre än `KEPT_S` (30 dygn, SP1) gallras
en gång per dygn (`prune`): av den som skriver filen, och av lobbyn för de områden som är stängda (`Server.prune_logs`).

En rad: `{"tid": "2026-12-20T14:03:05Z", "slag": …, "omrade": …, "hav": <havets tid i s>, …}`, och efter slaget:
- i området (`Watch`, `Area` i `server/omrade.py`): `in` och `ut` (kaptenen; `ut` med `skal` (`sparkad`, `overksam`,
  `lamnad`, `stangd`: området stängdes med kaptenen inne) eller `vantan`, och sedan S1 med `patrull`, `utfall` och `dotid`,
  se `Stay`), `slut` (en spelares patrull är slut, `utfall` och `patrull`, `kapten` om han var inne),
  `skott` (en skarp torped ur en båt, `karnladdning`), `sankt` (ett fartyg sänkt av en båts torped, eller av annat),
  `bat_sankt` (en båt sänkt, `av` om en annan båts torped gjorde det), `hemkallad` (av staben, eller `skal`
  `egen_bat`, `fredsbrott`, `skott_i_fred`, `karnladdning`: skytten, planens A3 och 7.8, `RECALLED`), `kris` (ett steg i
  krisens kalender, och när läget blir `kris` eller `krig`; `tippad` är båtarna och spelarna som tippade det), `fel` (en
  kaptens markering: numret, aldrig texten), `lamnad` (båten lämnad för ett annat hav), `overgiven`
  (platsen gick till en annan kapten efter `borta_h` timmar, 7.10), `omplacering` (planens A4, `vad`: `begaran` med
  `nekad` om staben inte prövar den, `rost` med `svar`, `utfall` med `ja` och `nej`, och `skal` när det inte räckte: `roster`
  eller `samma_adress`, `utford` med `till`; `mot` är den utpekade kaptenen) och `epok` (världen började om);
- `fallen` (ST2): havets klocka föll; `fel` är felets sort, `plats` raden där det kastades och `anrop` de sista anropen
  (`server/felplats.py`). Aldrig felets text: den kan bära något ur en order;
- `last` (ST5, `server/last.py`): lasten, en gång i timmen och när havet stänger: `cpu` (medlet över `min` minuter), `mb`, `spar_ms`,
  `spar_kb`, det högsta av varje (`_hogst`), `sparningar` och `langa`; och `sparning_lang` när ett sparande tog över en sekund;
- `medbat` (M10.2, `server/medbatar.py`): en datorstyrd båt under stabens befäl, `vad`: `in`, `hem` (kallad hem), `slut` med
  `utfall`, eller `ut` med `skal` (`plats`: en kapten behövde platsen, `last`: servern hade för mycket att göra); `ute` är
  hur många som är ute sedan. Raderna `skott`, `sankt`, `bat_sankt` och `hemkallad` om en medbåt har `medbat: true`;
- i lobbyn (`server/app.py`): `medbat_tak` (lastens tak för medbåtarna, `medbatar.Governor`), `varld` (V1, `server/varldslaget.py`: världens nummer, `vad`: `lage` med läget, världstiden och
  vilka som tippade det, eller `slut` med skälet och datumet), `sparr` och `sparr_hav` (spärrlistan, `server/sparrar.py`; `auto` när servern själv
  spärrat, planens A3), `nekad` (en spärrad eller en hemkallad som väntar försökte komma in; högst en rad per timme
  och spärr), `sparkad` och `starta_om` (`k114-admin`), och `rum_fel` (ett privat rum kastade: `fel` och `plats`).

Personerna står bara som `spelare` (spelarnyckelns SHA-256, `spelare.owner`, de första `PREFIX` tecknen) och `adress`
(adressens saltade hash, `granser.Guard.address`, de första `PREFIX` tecknen): aldrig nyckeln, adressen, ett namn eller
vad någon skrivit. Båten står som platsen (`bat`) och båtens id i sanningen (`id`): loggen är serverns, inte spelarnas.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Iterable, Iterator

from . import dotid, felplats

# utfallen då skytten kallas hem och får vänta på en ny båt (`Area.recall_own`), och skälet i loggen
RECALLED = {"own_boat_sunk": "egen_bat", "peace_broken": "fredsbrott", "peace_shot": "skott_i_fred",
            "nuclear": "karnladdning"}
MAX_BYTES = 2_000_000
KEEP = 5
KEPT_S = 30 * 86400.0
PRUNE_EVERY_S = 86400.0
PREFIX = 16                     # tecken av hasharna i loggen: nog för att skilja spelare och adresser åt
LOBBY = "lobby"
SUFFIX = ".jsonl"


def log_dir(root: Path) -> Path:
    return Path(root) / "logg"


def short(h: str | None) -> str | None:
    """Hashens början som loggen och verktyget visar den."""
    return h[:PREFIX] if h else None


def stamp(t: float | None = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def _first(path: Path) -> str | None:
    """Tiden i filens första rad som går att läsa: loggen är i tidsordning, så är den ny är allt nytt."""
    return next((str(row.get("tid")) for row in read([path])), None)


def prune(root: Path, name: str, now: float | None = None) -> int:
    """Ta bort raderna äldre än `KEPT_S` ur en logg, också de som inte går att läsa bland dem; hur många. Bara den som skriver
    loggen får anropa den, och lobbyn när områdets process är borta."""
    limit, gone = stamp((time.time() if now is None else now) - KEPT_S), 0
    for p in files(root, name):
        first = _first(p)
        if first is not None and first >= limit:
            continue
        kept, n = [], 0
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    old = str(json.loads(line)["tid"]) < limit
                except (ValueError, KeyError, TypeError):
                    old = not kept                  # en halv rad utan tid: så gammal som raden före
                if old:
                    n += 1
                else:
                    kept.append(line if line.endswith("\n") else line + "\n")
        gone += n
        if not kept:
            p.unlink(missing_ok=True)
        elif n:
            tmp = p.with_name(p.name + ".tmp")
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                f.writelines(kept)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, p)
    return gone


class EventLog:
    """En fil i loggen med en skrivare. Ett fel när den skrivs stoppar aldrig spelet (en rad i stderr)."""

    def __init__(self, root: Path, name: str, max_bytes: int | None = None, keep: int | None = None) -> None:
        self.dir = log_dir(root)
        self.name = name
        self.path = self.dir / f"{name}{SUFFIX}"
        self.max_bytes = MAX_BYTES if max_bytes is None else max_bytes
        self.keep = KEEP if keep is None else keep
        self._warned = False
        self._pruned: float | None = None

    def prune(self) -> None:
        """Gallra loggen, högst en gång per `PRUNE_EVERY_S`."""
        now = time.time()
        if self._pruned is not None and 0 <= now - self._pruned < PRUNE_EVERY_S:
            return
        self._pruned = now
        prune(self.dir.parent, self.name, now)

    def rotated(self, i: int) -> Path:
        return self.dir / f"{self.name}.{i}{SUFFIX}"

    def write(self, slag: str, **fields: Any) -> dict:
        row = {"tid": stamp(), "slag": slag, **{k: v for k, v in fields.items() if v is not None}}
        line = json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.prune()
            try:
                size = self.path.stat().st_size
            except FileNotFoundError:
                size = 0
            if size and size + len(line) > self.max_bytes:
                self._rotate()
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(line)
        except (OSError, ValueError) as e:          # loggen får aldrig fälla havets klocka
            if not self._warned:
                self._warned = True
                print(f"händelseloggen {self.path.name}: {felplats.tell(e)}", file=sys.stderr)
        return row

    def _rotate(self) -> None:
        self.rotated(self.keep).unlink(missing_ok=True)
        for i in range(self.keep - 1, 0, -1):
            if self.rotated(i).exists():
                os.replace(self.rotated(i), self.rotated(i + 1))
        os.replace(self.path, self.rotated(1))


def files(root: Path, name: str | None = None) -> list[Path]:
    """Loggens filer (alla, eller en loggs), äldst först inom varje logg."""
    d = log_dir(root)
    if not d.is_dir():
        return []
    out = []
    names = sorted({p.name.split(".")[0] for p in d.iterdir() if p.name.endswith(SUFFIX)})
    for n in names if name is None else [name]:
        rot = sorted((int(p.name.split(".")[1]), p) for p in d.glob(f"{n}.*{SUFFIX}")
                     if p.name.split(".")[1].isdigit())
        out += [p for _, p in reversed(rot)]
        if (d / f"{n}{SUFFIX}").exists():
            out.append(d / f"{n}{SUFFIX}")
    return out


def read(paths: Iterable[Path]) -> Iterator[dict]:
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:      # en trasig byte (disken full) är en trasig rad
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue                    # en halv rad (disken full): nästa
                    if isinstance(row, dict):
                        yield row
        except OSError:
            continue


def recent(root: Path, n: int = 50, area: str | None = None, slag: str | None = None,
           who: str | None = None) -> list[dict]:
    """De `n` senaste händelserna i tidsordning, i alla filerna eller ett områdes (`area`; lobbyns rader om området
    också), av ett slag, eller om en spelare eller adress (`who`: hashens början, som i loggen)."""
    rows = []
    for row in read(files(root)):
        if area is not None and row.get("omrade") != area:
            continue
        if slag is not None and row.get("slag") != slag:
            continue
        if who is not None and not any(isinstance(row.get(k), str) and (row[k].startswith(who) or who.startswith(row[k]))
                                       for k in ("spelare", "adress", "vem", "mot", "mot_adress")):
            continue
        rows.append(row)
    rows.sort(key=lambda r: str(r.get("tid", "")))           # stabil: inom samma sekund i filens ordning
    return rows[-n:] if n > 0 else rows


# ---------------------------------------------------------------------- vad som hänt i havet
def patrol(game) -> dict:
    """Var i patrullen båten är: `patrull`, spelsekunder sedan den gick in i havet, och `utfall` om den är slut (då räknas
    tiden till slutet)."""
    world, bid = game.world, game.boat.id
    out = world.boat_outcome(bid) if game.over else None
    t = int((out or {}).get("t", world.time)) - int(world.boarded_t(bid))
    return {"patrull": max(0, t), "utfall": game.outcome_key() if out else None}


class Stay:
    """En kaptens besök i ett område, från `in` till `ut` (S1): dötiden (`server/dotid.py`) ur rapporterna till hans båt.
    Bara tider och antal går till loggen, aldrig rapporterna. Lyssnar på båtens buss som sändningen till klienten gör
    (`sim.remote.GameHost`); inget sparas och spelet ändras inte. Är patrullen slut räknas inte tiden efter."""

    def __init__(self, game) -> None:
        self.game = game
        self.d = dotid.follow(game)
        self._end: float | None = None
        self._minute = -1

    def poll(self) -> None:
        """Efter varje steg: är fienden på oss den här minuten, och är patrullen slut?"""
        g = self.game
        if self._end is not None:
            return
        if g.over:
            self._end = g.now - self.d.t0
        elif g.now // 60 != self._minute:
            self._minute = g.now // 60
            if g.knowledge.hunted(g.now):
                self.d.busy(g.now - self.d.t0)

    def close(self) -> dict:
        """Besöket är slut: fälten till raden `ut`."""
        self.poll()
        self.d.close()
        s = self.d.summary(self.game.now - self.d.t0 if self._end is None else self._end)
        del s["boat"]
        whole = {k: [round(x) for x in v] if isinstance(v, list) else round(v) if isinstance(v, float) else v
                 for k, v in s.items()}
        return {**patrol(self.game), "dotid": whole if whole["end"] > 0 else None}


class Watch:
    """Läser sanningen i ett områdes hav efter varje steg och skriver det som hänt sedan förra gången: skarpa skott,
    sänkningar, båtar sänkta, hemkallelser och krisens steg. Serverns sak: inget går till spelarna, och spelet ändras
    inte (ingen dragning, ingen prenumeration på bussen, inget som sparas). Det som redan hänt när området öppnas
    skrivs inte."""

    def __init__(self, area) -> None:
        self.area = area
        self.room = None
        self._reset()

    def _reset(self) -> None:
        self.room = self.area.room
        world = self.room.games[0].world
        m = world.mission
        self._fired = int(m.get("torpedoes_fired", 0))
        self._sunk = len(m.get("sunk", ()))
        self._recalled = len(m.get("recalled_boats", ()))
        self._crisis = len(m.get("crisis", ()))
        self._boats_sunk = {b.id for b in world.all_boats if b.sunk}
        self._over = {g.boat.id for g in self.room.games if g.over}
        self._own = {b for b, o in world.boat_outcomes.items() if self._why(world, b, o)}
        self._ended = world.outcome is not None
        # båtens id → platsen och spelaren när den sköt, och hela ägaren: sedan kan platsen ha en ny båt
        self._shooters: dict[str, dict] = {}
        self._owners: dict[str, str | None] = {}
        saved, self.area.shooters = self.area.shooters, {}          # ur sparfilen: skotten som gick när området stängde
        for bid in self._running(world):
            n = self._seat(bid)
            s = saved.get(bid) or ({"bat": n, "spelare": self.area.owners[n]} if n is not None else None)
            if s is not None and s["spelare"] is not None:
                self._owners[bid] = s["spelare"]
                self._shooters[bid] = {"id": bid, "bat": s["bat"], "spelare": short(s["spelare"])}

    @staticmethod
    def _running(world) -> set[str]:
        """Båtarna (id) som har skarpa torpeder i vattnet."""
        from sim.weapons import Torpedo
        return {t.owner_id for t in world.contacts
                if isinstance(t, Torpedo) and t.owner_id is not None and not t.done and not t.spec.exercise}

    def shooters(self) -> dict[str, dict]:
        """Till områdets sparfil: vems de skarpa torpederna i vattnet är, båtens id → platsen och ägaren. Han kan ha lämnat
        båten när torpeden träffar, och området kan ha stängt emellan. Ett skott som gått klart faller bort av sig självt."""
        if self.room is not self.area.room:                         # världen började om: inget är skjutet än
            return {}
        return {bid: {"bat": self._shooters[bid]["bat"], "spelare": self._owners[bid]}
                for bid in sorted(self._running(self.room.games[0].world)) if self._owners.get(bid)}

    @staticmethod
    def _why(world, boat_id: str, outcome: dict) -> str | None:
        """Skälet om båtens utfall är en hemkallelse med väntan. Den som sänkt en annan spelares båt (7.0) eller skjutit skarpt
        i fred mot stabens order (7.8) slipper den inte genom att lämna båten, sänka en neutral eller gå under innan staben
        hunnit (`goals.OwnBoatSunk` väntar 45 s)."""
        why = RECALLED.get(outcome.get("outcome"))
        shot = world.epoch is not None and boat_id in world.epoch.peace_shots
        return why or ("karnladdning" if boat_id in (world.mission.get("nuclear_by") or {}) and world.epoch is not None else
                       "egen_bat" if Watch._sank_own(world, boat_id) else "skott_i_fred" if shot else None)

    @staticmethod
    def _sank_own(world, boat_id: str) -> bool:
        """Har båten torpederat en annan spelares båt, också när staben inte hunnit kalla hem den?"""
        return any(shooter == boat_id for shooter, _ in world.mission.get("boats_torpedoed", {}).values())

    def _recall(self, boat_id: str, why: str, hav: int) -> None:
        n = self._seat(boat_id)
        who = self._who(n) if n is not None else {k: v for k, v in self._shooters.get(boat_id, {}).items() if k != "id"}
        self.area.events.write("hemkallad", omrade=self.area.key, hav=hav, id=boat_id, skal=why, **who)
        self.area.recall_own(n, self._owners.get(boat_id))

    def left(self, n: int) -> None:
        """Båten på plats n lämnas (`Area.give_up`) eller tas från en frånvarande (`Area._evict`): har den sänkt en annan
        spelares båt (i alla lägen, också krig) eller skjutit skarpt mot stabens order kallas ägaren hem nu, medan han är känd. Skottet kan ha fallit innan området öppnades: då finns han
        inte i `_owners`."""
        world = self.area.room.games[n].world
        bid = self.area.room.games[n].boat.id
        if self.room is not self.area.room or bid in self._own:
            return
        why = "karnladdning" if world.epoch is not None and bid in (world.mission.get("nuclear_by") or {}) else \
            "egen_bat" if self._sank_own(world, bid) else \
            "skott_i_fred" if world.epoch is not None and world.epoch.broke_peace(world, bid) else None
        if why is not None:
            self._own.add(bid)
            self._recall(bid, why, int(world.time))

    def _tipped(self, boat: str | list[str]) -> dict:
        """En båt som tippade läget: vem som sköt, eller i den gemensamma världen (V1) havet och båtens namn, och skytten om det
        var här."""
        from sim.ownship import boat_name
        if isinstance(boat, str):
            return self._shooters.get(boat) or {"id": boat}
        here = next((s for i, s in self._shooters.items() if boat_name(i) == boat[1]), {}) if boat[0] == self.area.key else {}
        return {**here, "hav_dar": boat[0], "namn": boat[1]}

    def _seat(self, boat_id: str | None) -> int | None:
        return next((i for i, g in enumerate(self.room.games) if g.boat.id == boat_id), None)

    def _who(self, n: int | None) -> dict:
        """Platsens ägare och, om kaptenen är inne, hans adress."""
        if n is None:
            return {}
        return {"bat": n, "spelare": short(self.area.owners[n] if n < len(self.area.owners) else None),
                "adress": short(self.area.addr_of(n)), "medbat": True if self.room.seats[n].staffed else None}

    def poll(self) -> None:
        if self.room is not self.area.room or self.area.room.games[0].world is not self.room.games[0].world:
            self._reset()                           # världen började om (en ny epok)
            return
        world = self.room.games[0].world
        m = world.mission
        log = self.area.events
        hav = int(world.time)
        fired = int(m.get("torpedoes_fired", 0))
        if fired > self._fired:
            from sim.weapons import Torpedo
            new = {f"T{i}" for i in range(self._fired + 1, fired + 1)}
            for t in world.contacts:
                if isinstance(t, Torpedo) and t.id in new and t.owner_id is not None and not t.spec.exercise:
                    n = self._seat(t.owner_id)
                    who = self._who(n)
                    self._shooters[t.owner_id] = {"id": t.owner_id, **{k: who[k] for k in ("bat", "spelare")
                                                                       if who.get(k) is not None}}
                    if n is not None and n < len(self.area.owners):
                        self._owners[t.owner_id] = self.area.owners[n]
                    log.write("skott", omrade=self.area.key, hav=hav, id=t.owner_id, torped=t.spec.key,
                              karnladdning=True if t.spec.nuclear else None, **who)
            self._fired = fired
        sunk = m.get("sunk", [])
        if len(sunk) > self._sunk:
            by = m.get("sunk_by", {})
            kinds = {v.id: v for v in world.contacts}
            neutral = {v.id for v in world.neutral_ships}
            for vid in sunk[self._sunk:]:
                v = kinds.get(vid)
                shooter = by.get(vid)
                log.write("sankt", omrade=self.area.key, hav=hav, fartyg=vid, typ=getattr(v, "kind", None),
                          neutralt=True if vid in neutral else None, av=shooter, **self._who(self._seat(shooter)))
        self._sunk = len(sunk)
        for b in world.all_boats:
            if b.sunk and b.id not in self._boats_sunk:
                self._boats_sunk.add(b.id)
                hit = m.get("boats_torpedoed", {}).get(b.id)
                shooter = hit[0] if hit else None
                extra = {}
                if shooter is not None:
                    s = self._who(self._seat(shooter))
                    extra = {"av": shooter, "av_spelare": s.get("spelare"), "av_adress": s.get("adress")}
                log.write("bat_sankt", omrade=self.area.key, hav=hav, id=b.id, **self._who(self._seat(b.id)), **extra)
        recalled = m.get("recalled_boats", [])
        for bid in recalled[self._recalled:]:
            log.write("hemkallad", omrade=self.area.key, hav=hav, id=bid, **self._who(self._seat(bid)))
        self._recalled = len(recalled)
        for bid, o in list(world.boat_outcomes.items()):
            if bid not in self._own and (why := self._why(world, bid, o)):      # skytten kallas hem (7.0, A3, 7.8)
                self._own.add(bid)
                self._recall(bid, why, hav)
        if world.outcome is not None and not self._ended:
            self._ended = True
        for n, g in enumerate(self.room.games):
            if g.over and g.boat.id not in self._over:
                self._over.add(g.boat.id)
                who = self._who(n)
                if who.get("spelare"):                  # en ledig båt har ingen patrull
                    log.write("slut", omrade=self.area.key, hav=hav, id=g.boat.id, **patrol(g),
                              kapten=True if self.room.seats[n].connected else None, **who)
        crisis = m.get("crisis", [])
        for name in crisis[self._crisis:]:
            step = next((s for s in reversed(world.epoch.steps) if s["phase"] == name), None) if world.epoch else None
            who = [self._tipped(b) for b in step["boats"]] if step else []
            log.write("kris", omrade=self.area.key, hav=hav, steg=name, tippad=who or None, orsak=(step or {}).get("why"))
        self._crisis = len(crisis)
