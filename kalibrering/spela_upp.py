"""Spela upp en spelares värld: ett områdes sparfil från servern, huvudlöst, som servern spelade den (planens V3).

Servern (`server/omrade.py`) sparar området med rummets journal (`sim.net.Room.journal`): kaptenernas order, kaptenen in
och ut, starpom, vilan, nya båtar och havets takt, med världens tid och ett löpnummer. Skriver en kapten `fel <text>`
antecknas tiden, båten och texten (`Room.note`, markeringen), området sparas genast och en kopia läggs i
`omraden/fel/`. Det här verktyget öppnar en sparfil (huvudfilen, en säkerhetskopia i `kopior/` eller en kopia i `fel/`),
bygger rummet som servern gör när området öppnas och spelar upp journalen sekund för sekund: rapporterna per båt,
sanningsloggen och världsoraklet (`varldsorakel.py`) om man vill. Utan kaptener i havet står det still, som på servern.

Ingång:
  FIL                  ett områdes fil (`omraden/<nyckel>.json.gz`, en kopia, eller en opackad .json)
  --lista              skriv vad filen har: havets tid, båtarna, journalen och markeringarna (numrerade), och sluta
  --fel N              börja vid markering N (`--lista`; -1 den senaste): från den nyaste fil bredvid (huvudfilen,
                       kopiorna, `fel/`) som sparats senast `--fore` före markeringen; journalen ur den nyaste filen
  --fore 10m           så långt före markeringen (standard 0: från kopian när den skrevs)
  --efter 10m          så långt efter markeringen (standard: till journalens slut)
  (utan --fel)         från filens tid till journalens slut (det som hänt sedan filen sparades, ur en nyare fil bredvid)
  --kor 30m            så länge, räknat från början; efter journalens slut går havet vidare utan kaptener (som
                       lägesbyggaren), också med båtar som stod still på servern
Utskrift:
  --bara B1,B2 / --tyst      rapporterna bara från de båtarna / inga
  --sanning [FIL]            sanningsloggen (standard logs/truth-spela_upp.log)
  --orakel                   världsoraklets regler efter varje sekund, larmen i slutet (`varldsorakel.py`)
  --plott B1 / --oversikt B1 plottet mot sanningen / översikten i slutet (som `lage.py`; `alla`)
  --spara FIL                läget efteråt (ett område, som servern kan läsa)

Vid varje markering under uppspelningen skrivs den ut med båtens läge mot det som antecknades: "följer sparfilen" eller
hur långt ifrån (uppspelningen har gått isär från servern: ett fel i journalen eller i spelets determinism). Börjar
uppspelningen i markeringens egen kopia (`--fel N` utan `--fore`) prövas markeringen mot startfilens läge genast.

Hämta filen från servern (agenterna når aldrig servern; kommandot står i `kalibrering/README.md`, Spela upp).

Journalen har orderna så långt bak som den äldsta kopian (SP1, docs/SERVER.md § 3): text som inte var en order står som "…",
och en fil ur arkivet har ingen text och går inte att spela upp.

Exempel:
    uv run python kalibrering/spela_upp.py ~/.local/state/k114/omraden/karibien.json.gz --lista
    uv run python kalibrering/spela_upp.py karibien.json.gz --fel -1 --fore 10m --efter 5m --orakel --sanning
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[1]
_sys.path.insert(0, str(ROOT))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))

import argparse
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lage import Lage, LageError, _boats_arg, parse_time


class UppError(ValueError):
    """En fil eller ett argument som inte går att använda."""


# ---------------------------------------------------------------------- filerna
@dataclass
class AreaFile:
    path: Path
    state: dict                      # området (migrerat)

    @property
    def sea_s(self) -> int:
        s = self.state.get("sea_s")
        return int(s) if isinstance(s, int) else int(self.state["sea"]["world"]["time"])

    @property
    def seq(self) -> int:
        return int(self.state["journal_seq"])


def read_area(path: Path) -> AreaFile:
    from server import sparande
    from server.omrade import SHAPE_ERRORS, migrate
    try:
        raw = sparande.read(path)
    except sparande.READ_ERRORS as e:
        raise UppError(f"{path}: går inte att läsa ({type(e).__name__}: {e})") from None
    try:
        return AreaFile(Path(path), migrate(raw))
    except SHAPE_ERRORS as e:
        raise UppError(f"{path}: inget område i den här versionen ({e})") from None


def siblings(path: Path, key: str) -> list[Path]:
    """Filerna för samma område bredvid: huvudfilen, `kopior/` och `fel/` (också när `path` är en kopia)."""
    from server import sparande
    path = Path(path).resolve()
    base = path.parent.parent if path.parent.name in ("kopior", "fel") else path.parent
    store = sparande.Store(base / f"{key}{sparande.SUFFIX}", key)
    return sorted({path} | {p.resolve() for p in store.files() + store.backups() + store.marked()})


def same_world(a: AreaFile, b: AreaFile) -> bool:
    return a.state["seed"] == b.state["seed"] and a.state["epoch"] == b.state["epoch"]


# ---------------------------------------------------------------------- rummet
def open_room(f: AreaFile):
    """Rummet som `Area._resume` bygger det, och kaptenerna som var ombord när filen sparades (ur journalen)."""
    from server.omrade import SHARED_SCALE_CAP
    from sim.net import Room, languages
    from sim.sea import Sea
    st = f.state
    sea = Sea.from_state(st["sea"])
    room = Room(st["key"], st["seed"], games=sea.games, shared_cap=SHARED_SCALE_CAP)
    for seat, s in zip(room.seats, st["seats"]):
        seat.claimed, seat.starpom = s["claimed"], s["starpom"]
        if seat.starpom:
            seat.starpom_t = s.get("starpom_t", room.games[seat.n].now)
    aboard: dict[int, bool] = {}
    for _, _, n, kind, _ in st["journal"]:
        if kind in ("in", "ut"):
            aboard[n] = kind == "in"
    for n, sprak in languages(st["journal"]).items():           # gissningarna på engelska, åt den som valt det
        if n < len(room.games):
            room.games[n].registry.engelska = sprak == "en"
    for n, on in aboard.items():
        if on and n < len(room.seats):
            room.seats[n].connected = True          # kaptenen var ombord (filen sparad under spelet)
    return room


def scale_at(journal: list, seq: int) -> int:
    """Havets takt efter rad `seq` (den senaste `takt` till och med den), annars 1."""
    scale = 1
    for s, _, _, kind, value in journal:
        if s > seq:
            break
        if kind == "takt":
            scale = int(value)
    return scale


@dataclass
class Replay:
    room: Any
    journal: list                    # raderna efter startfilens (löpnummer > dess)
    marks: list                      # markeringarna (ur journalens fil)
    scale: int = 1
    out: Any = print
    only: set[int] | None = None
    quiet: bool = False
    orakel: Any = None
    reports: list = field(default_factory=list)       # (plats, tid, rapport, båtens id)
    drift: list = field(default_factory=list)         # (markering, avstånd nm): uppspelningen mot det antecknade
    _listeners: list = field(default_factory=list)

    @property
    def world(self):
        return self.room.games[0].world

    def prefix(self, n: int, t: int | None = None) -> str:
        g = self.room.games[n]
        return f"B{n + 1} {g.clock_str(t)}"

    def listen(self) -> None:
        from sim.events import ReportDelivered
        for n, g in enumerate(self.room.games):
            if n < len(self._listeners) and self._listeners[n][0] is g:
                continue
            lst = _Listener(self, n, g)
            g.bus.subscribe(ReportDelivered, lst)
            if n < len(self._listeners):
                self._listeners[n] = (g, lst)
            else:
                self._listeners.append((g, lst))

    def unlisten(self) -> None:
        from sim.events import ReportDelivered
        for g, lst in self._listeners:
            g.bus.unsubscribe(ReportDelivered, lst)
        self._listeners = []

    def apply(self, row: list) -> None:
        """En rad ur journalen, som servern gjorde den."""
        from sim.net import Seat
        _, t, n, kind, value = row
        room = self.room
        if kind == "takt":
            self.scale = int(value)
            return
        if kind == "lyft":                  # planens A3: kaptenen höll havet för länge (takten står i nästa `takt`)
            if not self.quiet and (self.only is None or n in self.only):
                self.out(f"{self.prefix(n)} RUM lyft till tid {value}")
            return
        if kind in ("varlden", "varldsslut"):       # V1: världens läge ur lobbyn, och dess slut
            room.world_state(value) if kind == "varlden" else room.end_world()
            if not self.quiet:
                self.out(f"{self.prefix(0)} RUM {kind}" + (f" {value['lage']}" if kind == "varlden" else ""))
            return
        if kind == "medbat_plats":          # M10.2: en plats till, åt en medbåt
            from server.omrade import staff_place
            if (got := staff_place(room)) != n:
                raise UppError(f"platsen {n} i rad {row[0]} blev {got}")
            self._new_game(n, room.games[n])
            return
        seat: Seat = room.seats[n]
        game = room.games[n]
        if kind == "order":
            if value is None:
                raise UppError(f"ordern i rad {row[0]} är struken: texten sparas inte så länge (docs/SERVER.md § 3)")
            game.command(value)
        elif kind == "sprak":               # den som spelar på engelska får också gissningar på engelska
            game.registry.engelska = value == "en"
        elif kind == "in":
            seat.connect()
        elif kind == "kapten":              # 7.8: vem som är samma kapten (världens epok)
            room.captain(n, value)
        elif kind == "ut":
            room.release(seat)
        elif kind == "starpom":
            seat.hand_over()
        elif kind == "vila":
            game.sea.rest(n)
            game.log("VILA: båten tas ur havet tills kaptenen kommer tillbaka")
        elif kind == "undvik":              # SF1: en ny båt långt från den förra
            room.avoid(n, value)
        elif kind == "bredvid":             # BK1: kamraten går in bredvid den som bjöd in, de två seglar ihop, eller han begär dennes hav
            room.beside(n, value)
        elif kind == "par":
            if (why := room.pair(value[0], n, value[1])) is not None:
                raise UppError(f"paret i rad {row[0]} gick inte: {why}")
        elif kind == "begaran":
            room.ask_area(n, value)
        elif kind == "kamrat":
            room.comrade_word(n, *value)
        elif kind == "lamnad":              # H2: kaptenen lämnade båten för ett annat hav
            room.give_up(n)
        elif kind == "medbat":              # M10.2: en medbåt går ut, kallas hem, eller tas ur havet
            room.staff_in(n, value)
        elif kind == "medbat_hem":
            room.staff_recall(n)
        elif kind == "medbat_ut":
            room.staff_out(n)
        elif kind == "erbjud":              # H2: rundturen och manöverprovet har inte erbjudits kaptenen förut
            room.offer(n, value)
        elif kind == "staben":              # IN1: staben valde havet, och skälet står i ordern
            room.sent_here(n, value)
        elif kind == "omplacering":         # A4: serverns besked om kaptenens begäran, stabens fråga, och ordern ut
            room.move_rule(n, value)
        elif kind == "fraga":
            room.staff_question(n, value)
        elif kind == "stabspost":
            room.staff_inbox(n)
        elif kind == "omplacerad":
            room.move_out(n, *value)
        elif kind == "ny":
            from server.omrade import renew_boat
            self._new_game(n, renew_boat(room, n, value))
        elif kind == "fel":
            self.mark(n, t, value)
        else:
            raise UppError(f"okänd rad i journalen: {row}")
        if kind != "fel" and not self.quiet and kind not in ("order",) and (self.only is None or n in self.only):
            self.out(f"{self.prefix(n)} RUM {kind}")
        elif kind == "order" and not self.quiet and (self.only is None or n in self.only):
            self.out(f"{self.prefix(n)} KAPTEN {value}")

    def _new_game(self, n: int, game) -> None:
        game.truth_log = self.room.games[0].sea.truth_log
        self.listen()
        if self.orakel is not None:
            self.orakel.attach(n)

    def mark(self, n: int, t: int, text: str) -> None:
        b = self.room.games[n].boat.state
        m = next((m for m in self.marks if m["t"] == t and m["boat"] == n and (m["text"] or None) == (text or None)), None)
        if m is None:
            note = "(markeringen finns inte kvar i filen)"
        else:
            d = math.hypot(b.x - m["pos"][0], b.y - m["pos"][1])
            self.drift.append((m, d))
            note = "följer sparfilen" if d < 1e-4 and abs(b.depth - m["pos"][2]) < 0.05 else \
                f"AVVIKER: {d:.3f} nm och {b.depth - m['pos'][2]:+.1f} m från det antecknade"
        self.out(f"{self.prefix(n)} FEL «{text or ''}» — {note}")

    def tick(self, free: bool = False) -> bool:
        """En sekund i havet, som `Room.advance`; falskt om havet stod still (ingen kapten, `free` utan journal)."""
        room = self.room
        if room.over or not (room.manned or free):
            return False
        moved = False
        for s, g in zip(room.seats, room.games):
            if not g.over and not s.resting:
                g.tick()
                moved = True
        room.step_bots()
        if moved and self.orakel is not None:
            self.orakel.after_step()
        return moved

    def run(self, end_t: int, free_until: int | None = None) -> str:
        """Spela upp journalen till `end_t` (världens tid), sedan fritt (utan journal och utan kaptener) till
        `free_until`. Varför det slutade."""
        rows = list(self.journal)
        i = 0
        self.listen()
        try:
            while True:
                t = self.world.time
                while i < len(rows) and rows[i][1] <= t:
                    if rows[i][1] < t:
                        self.out(f"(journalens rad {rows[i][0]} gällde t={rows[i][1]}, havet är redan vid {t}: "
                                 f"uppspelningen har gått isär)")
                    self.apply(rows[i])
                    i += 1
                if t >= end_t:
                    if free_until is not None and t < free_until:
                        if self.tick(free=True):
                            continue
                        return "alla båtar är slut eller vilar"
                    return "framme"
                if not self.tick():
                    if i < len(rows):
                        return f"havet stod still vid t={t} men journalen fortsätter vid t={rows[i][1]}"
                    return f"havet står still vid t={t}: ingen kapten ombord"
        finally:
            self.unlisten()

    def compare(self, f: AreaFile) -> list[str]:
        """Båtarna nu mot en sparfil från samma tid: tomt om de ligger där filen säger."""
        other = open_room(f)
        diff = []
        for n, (a, b) in enumerate(zip(self.room.games, other.games)):
            sa, sb = a.boat.state, b.boat.state
            d = math.hypot(sa.x - sb.x, sa.y - sb.y)
            if a.boat.id != b.boat.id or d > 1e-6 or abs(sa.depth - sb.depth) > 1e-6 or a.over != b.over:
                diff.append(f"B{n + 1} {a.boat.id}/{b.boat.id}: {d:.4f} nm, djup {sa.depth:.1f}/{sb.depth:.1f}, "
                            f"slut {a.over}/{b.over}")
        return diff


class _Listener:
    """Rapporterna från en båt (en klass: spelet ska gå att spara efteråt)."""

    def __init__(self, rp: Replay, n: int, game) -> None:
        self.rp, self.n, self.g = rp, n, game

    def __call__(self, e) -> None:
        rp = self.rp
        g = self.g
        rp.reports.append((self.n, g.now, e.report, g.boat.id))
        if rp.quiet or (rp.only is not None and self.n not in rp.only):
            return
        r = e.report
        rp.out(f"{rp.prefix(self.n)} {r.speaker + ': ' if r.speaker else ''}{r.text}")
        if r.table:
            if r.table_header:
                rp.out("      " + " | ".join(r.table_header))
            for row in r.table:
                rp.out("      " + " | ".join(row))


# ---------------------------------------------------------------------- att välja start
def plan(path: Path, mark: int | None = None, before_s: int = 0) -> tuple[AreaFile, AreaFile, dict | None]:
    """(filen att börja ur, filen med journalen, markeringen)."""
    given = read_area(path)
    files = [given]
    for p in siblings(path, given.state["key"]):
        if p == Path(path).resolve():
            continue
        try:
            f = read_area(p)
        except UppError as e:
            print(f"hoppar över {e}", file=sys.stderr)
            continue
        if same_world(f, given):
            files.append(f)
    newest = max(files, key=lambda f: f.seq)
    if mark is None:
        return given, newest, None
    if mark == 0:
        raise UppError("markeringarna räknas från 1 (-1 den senaste)")
    marks = newest.state["marks"]
    if not marks:
        raise UppError("filen har inga markeringar (`--lista`)")
    try:
        m = marks[mark] if mark < 0 else marks[mark - 1]
    except IndexError:
        raise UppError(f"ingen markering {mark}: filen har {len(marks)}") from None
    target = m["t"] - before_s
    first = newest.state["journal"][0][0] if newest.state["journal"] else newest.seq + 1
    first = max([first] + [r[0] + 1 for r in newest.state["journal"] if r[3] == "order" and r[4] is None])     # strukna
    usable = [f for f in files if f.sea_s <= target and f.seq >= first - 1]
    if not usable:
        raise UppError(f"ingen fil bredvid är sparad före t={target} med journalen kvar efter sig (äldsta: "
                       f"{min(f.sea_s for f in files)} s, journalen från rad {first})")
    start = max(usable, key=lambda f: (f.sea_s, f.seq))
    return start, newest, m


def describe(f: AreaFile, out=print) -> None:
    from sim.fmt import clock
    room = open_room(f)
    g0 = room.games[0]
    st = f.state
    out(f"{f.path}: {st['key']}, epok {st['epoch']}, havet t={g0.world.time} s ({g0.clock_str()}), "
        f"journalen {len(st['journal'])} rader (till rad {st['journal_seq']})")
    for n, (s, g) in enumerate(zip(room.seats, room.games)):
        end = (g.world.boat_outcome(g.boat.id) or {}).get("outcome") if g.over else None
        out(f"  B{n + 1} {g.boat.id}: {s.who}" + (f" ({end})" if end else ""))
    if st["journal"]:
        a, b = st["journal"][0], st["journal"][-1]
        out(f"  journalen: t={a[1]}–{b[1]} ({clock(g0.start_clock + a[1])}–{clock(g0.start_clock + b[1])})")
    for i, m in enumerate(st["marks"], 1):
        out(f"  fel {i}: B{m['boat'] + 1} {m['clock']} (t={m['t']}): «{m['text']}»")
    if not st["marks"]:
        out("  inga markeringar")


# ---------------------------------------------------------------------- raden
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="spela_upp.py", description="Spela upp ett områdes sparfil (se filens början).")
    p.add_argument("fil")
    p.add_argument("--lista", action="store_true")
    p.add_argument("--fel", type=int)
    p.add_argument("--fore", default="0")
    p.add_argument("--efter")
    p.add_argument("--kor")
    p.add_argument("--bara")
    p.add_argument("--tyst", action="store_true")
    p.add_argument("--sanning", nargs="?", const="logs/truth-spela_upp.log")
    p.add_argument("--orakel", action="store_true")
    p.add_argument("--plott")
    p.add_argument("--oversikt")
    p.add_argument("--spara")
    return p


def main(argv: list[str] | None = None, out=print) -> Replay | None:
    a = parser().parse_args(sys.argv[1:] if argv is None else argv)
    path = Path(a.fil).expanduser()
    if a.lista:
        start, newest, _ = plan(path)
        describe(newest if newest.seq > start.seq else start, out=out)
        return None
    start, newest, m = plan(path, a.fel, parse_time(a.fore))
    room = open_room(start)
    journal = [r for r in newest.state["journal"] if r[0] > start.seq]
    lage = Lage(room.games, area_state=start.state, seed=start.state["seed"])
    rp = Replay(room, journal, newest.state["marks"], scale=scale_at(newest.state["journal"], start.seq), out=out,
                only=set(_boats_arg(lage, a.bara)) or None, quiet=a.tyst)
    w = rp.world
    out(f"spelar upp {start.path.name} ({start.state['key']}, epok {start.state['epoch']}) från t={w.time} "
        f"({room.games[0].clock_str()}), {len(journal)} rader ur {newest.path.name}"
        + (f"; markeringen B{m['boat'] + 1} {m['clock']} «{m['text']}»" if m else ""))
    if a.sanning:
        from sim.truthlog import TruthLog
        log = TruthLog(a.sanning)
        room.games[0].sea.truth_log = log
        for g in room.games:
            g.truth_log = log
        out(f"sanningsloggen: {a.sanning}")
    if a.orakel:
        from varldsorakel import WorldOrakel
        rp.orakel = WorldOrakel(room)
    if m is not None and not any(r[3] == "fel" and r[1] == m["t"] and r[2] == m["boat"] and r[4] == m["text"]
                                 for r in journal):
        rp.mark(m["boat"], m["t"], m["text"])   # markeringen står redan i startfilen (dess kopia): båten mot den nu
    t0 = w.time
    end = newest.sea_s                  # journalens fil sparades där
    if m is not None and a.efter:
        end = min(end, m["t"] + parse_time(a.efter))
    free = t0 + parse_time(a.kor) if a.kor else None
    if free is not None:
        end = min(end, free)
    why = rp.run(end, free)
    out(f"slut vid t={w.time} ({room.games[0].clock_str()}, +{(w.time - t0) // 60} min): {why}")
    if w.time == newest.sea_s and newest is not start:
        diff = rp.compare(newest)
        out("båtarna ligger där " + newest.path.name + " säger: uppspelningen följer servern" if not diff else
            "AVVIKER från " + newest.path.name + ": " + "; ".join(diff))
    for n, g in enumerate(room.games):
        if g.over:
            out(f"B{n + 1}: slut ({(g.world.boat_outcome(g.boat.id) or {}).get('outcome') or g.world.outcome})")
    if rp.orakel is not None:
        rp.orakel.boat_larm()
        larm = rp.orakel.larm
        out(f"oraklet: {len(larm)} larm")
        for x in larm:
            out(f"  {x['typ']} {x['båt'] or ''} {x['klocka']}: {x['text']}")
    for k in _boats_arg(lage, a.plott):
        out(f"plottet B{k + 1}:")
        for ln in lage.plot_lines(k):
            out("  " + ln)
    for k in _boats_arg(lage, a.oversikt):
        out(f"B{k + 1}:")
        for ln in lage.overview_lines(k):
            out(ln)
    sea = room.games[0].sea
    if sea.truth_log is not None:
        sea.truth_log.close()
        sea.truth_log = None
        for g in room.games:
            g.truth_log = None
    if a.spara:
        lage.save(Path(a.spara))
        out(f"sparat: {a.spara}")
    return rp


if __name__ == "__main__":
    try:
        main()
    except (UppError, LageError) as e:
        print(f"spela_upp.py: {e}", file=sys.stderr)
        sys.exit(2)
