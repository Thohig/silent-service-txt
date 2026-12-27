"""Områdets sparfil på servern (planens M5.5): packad, atomär, med säkerhetskopior och epoker.

Ett område (`server/omrade.py`) sparas var 5:e spelminut, när en kapten går och när processen stänger. Här bor hur:

- **Filen** är `<datamapp>/omraden/<nyckel>.json.gz`: JSON packad med gzip (~5 gånger mindre: 8 båtar efter en timme
  3,6 ⇒ 0,7 MB, 0,03 s), skriven till en tillfällig fil och flyttad på plats (`os.replace`), så att en halv fil
  aldrig blir kvar. En opackad `<nyckel>.json` från 5.1–5.4 läses också (`read` känner igen gzip på de första byten).
- **Säkerhetskopiorna** står i `omraden/kopior/<nyckel>-<tid>.json.gz` (tiden i UTC). En när området öppnas, om den
  senaste är äldre än `BACKUP_OPEN_GAP_S` (filen som lästes, som hård länk: den kostar inget förrän filen skrivs om),
  och sedan högst en per `BACKUP_EVERY_S` när det sparas, som en riktig kopia: en hård länk till filen som nyss skrevs
  vore samma fil på disken, och en skada på huvudfilen skadade då också den nyaste kopian. De `BACKUPS` senaste
  behålls. Går huvudfilen inte att läsa (en trasig disk, en bugg i det som skrev den) läser området den senaste kopia
  som går (`candidates`).
- **Epoken** (`docs/historik/VARLDEN.md` § 6 och § 9): när världen börjar om flyttas filen och kopiorna till
  `omraden/arkiv/<nyckel>-epok<n>-<tid>/` (`end_epoch`), och de `ARCHIVED_EPOCHS` senaste epokerna behålls. Varför
  världen börjar om avgör området: havets tid är slut, eller en driftsättning som inte går att migrera.

  Arkivet har inte kaptenernas text (SP1): ordertexten i journalen och `fel`-texten stryks när filen läggs där
  (`without_text`). En fil som inte går att läsa går inte att stryka i: den ligger som den är.
- **Åldern** (SP1): en kopia äldre än `TEXT_KEPT_S` tas bort när en ny tas (av säkerhetskopiorna står de `BACKUPS_KEPT`
  nyaste kvar ändå). Redan efter halva tiden (`COPY_TEXT_S`) stryks kaptenernas text ur den, och journalen håller orderna bara så
  långt bak som den äldsta kopian med text (`oldest_start`): ingen order blir äldre än `TEXT_KEPT_S`. Åldern är havets, också när
  en gammal fil kopieras på nytt (`_age`).

- **Markeringarna** (planens V3): när en kapten skriver `fel` sparas området genast och en kopia läggs i
  `omraden/fel/<nyckel>-<tid>.json.gz` (`mark_copy`): läget när det skrevs, som `kalibrering/spela_upp.py` kan börja
  från. De `MARK_COPIES` senaste behålls, och de följer med epoken till arkivet.
- **Läget** (planens 5.6) står bredvid i `omraden/<nyckel>.lage.json`, några rader opackad JSON: epoken, havets tid och
  om havet är slut (`Store.write_summary`). Lobbyn läser den när menyn frågar (`/k114/omraden`) utan att öppna området.

Att lägga tillbaka en kopia: `k114-admin starta-om <nyckel> [kopia]` (`server/admin.py`, `omrade.Areas.restart`; för hand med
servern stoppad: kopiera den till `omraden/<nyckel>.json.gz`).
"""
from __future__ import annotations

import calendar
import fcntl
import gzip
import json
import os
import re
import shutil
import sys
import time
import zlib
from pathlib import Path
from typing import Any, Callable, Iterable

from sim import own_words

from . import felplats

SUFFIX = ".json.gz"
LEVEL = 6                           # gzip: nivå 1 ger 7 % större fil, 9 dubbla tiden; skillnaderna är små
BACKUPS = 12                        # säkerhetskopior per område
BACKUP_EVERY_S = 3600.0             # verklig tid mellan två kopior när området sparas
BACKUP_OPEN_GAP_S = 600.0           # en kopia när området öppnas, om den senaste är äldre än så
MARK_COPIES = 20                    # kopior vid markeringarna (`fel`) per område
BACKUPS_KEPT = 3                    # … så många står kvar hur gamla de än är
TEXT_KEPT_S = 30 * 86400.0          # verklig tid: äldre kopior tas bort, och händelseloggens rader (`handelser.KEPT_S`)
COPY_TEXT_S = TEXT_KEPT_S / 2        # äldre kopior har ingen text: huvudfilens order går högst så långt bak, och kopian av den blir högst så gammal
REBUILT_KEPT = 3                    # filerna från före de senaste ombyggnaderna (V2) per område
ARCHIVED_EPOCHS = 3                 # avslutade epoker per område som står kvar i arkivet

_GZIP = b"\x1f\x8b"
_STAMP = "%Y%m%d-%H%M%S"
_BACKUP = re.compile(r"(?P<key>[a-z0-9_]+)-(?P<t>\d{8}-\d{6})-(?P<ms>\d{3})\.json\.gz")
_EPOCH = re.compile(r"(?P<key>[a-z0-9_]+)-epok(?P<n>\d+)-(?P<t>\d{8}-\d{6}-\d{3})")

# det som kan gå fel när en fil läses: den saknas, är trasig, är ingen gzip eller ingen JSON
READ_ERRORS = (OSError, EOFError, zlib.error, UnicodeDecodeError, ValueError)


_SEA = b',"sea":'                    # havet står sist i filen (`Area.state_parts`), efter områdets eget


def _strip(state: dict) -> int:
    """Stryk texten; hur många texter det var."""
    n = 0
    for row in state.get("journal") or ():
        if row[3] in ("order", "fel"):
            n += row[4] is not None
            row[4] = None
    for m in state.get("marks") or ():
        n += bool(m.get("text"))
        m["text"] = ""
    return n


def without_text(data: bytes) -> bytes:
    """Områdets fil (byten, packad eller inte) utan kaptenernas text: för arkivet (SP1). Havet läses inte in,
    en hel fil är hundratals MB som objekt: orden där (filer från före utläggning 8) stryks i JSON-texten (`sim/own_words.py`).
    ValueError (eller `READ_ERRORS`) om filen inte går att läsa."""
    return _stripped(data)[0]


def _stripped(data: bytes) -> tuple[bytes, int]:
    """`without_text`, och hur många texter som ströks."""
    packed = data[:2] == _GZIP
    raw = gzip.decompress(data) if packed else data
    at = raw.find(_SEA)
    head = None
    if at > 0:
        try:
            head = json.loads(raw[:at] + b"}")
        except ValueError:                          # en annan ordning i filen (en äldre version): läs den hel
            pass
    try:
        if isinstance(head, dict) and "journal" in head:
            n = _strip(head)
            raw = json.dumps(head, separators=(",", ":")).encode()[:-1] + raw[at:]
        else:
            state = json.loads(raw)
            n = _strip(state)
            raw = json.dumps(state, separators=(",", ":")).encode()
        text, more = own_words.strip(raw.decode())
        if more:
            raw, n = text.encode(), n + more
    except (TypeError, AttributeError, KeyError, IndexError) as e:
        raise ValueError(f"filen har fel form ({type(e).__name__}: {e})") from None
    return (gzip.compress(raw, compresslevel=LEVEL, mtime=0) if packed else raw), n


def archive_file(src: Path, dst: Path) -> None:
    """`src` till arkivet utan kaptenernas text, med filens tid. `src` står kvar."""
    try:
        data = without_text(src.read_bytes())
    except (*READ_ERRORS, RecursionError) as e:
        print(f"{src}: arkiveras som den är ({felplats.tell(e)})", file=sys.stderr)
        shutil.copy2(src, dst)
        return
    _replace(dst, data, src)


def _replace(dst: Path, data: bytes, src: Path) -> None:
    """Skriv `dst` helt eller inte alls, med tiden och rättigheterna från `src`. En ny fil: en hårdlänk till den gamla behåller sitt."""
    tmp = dst.with_name(dst.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        shutil.copystat(src, tmp)
        os.replace(tmp, dst)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def clean_archives(root: Path, do: bool) -> tuple[list[tuple[Path, int]], list[Path]]:
    """Arkiven från före SP1 utan kaptenernas text (`k114-admin rensa-arkiv`): `omraden/arkiv/`, och haven från före den
    gemensamma världen (`fore-varlden*/omraden`, med sina egna arkiv och kopior). do False: bara vad som skulle göras. Svaret:
    filerna med text (och hur många texter), och de som inte går att läsa, som ligger orörda. Haven som spelas (`omraden/` utanför
    arkivet) rörs aldrig: `fore-varlden` kan ha hårda länkar dit, och filen byts därför mot en ny. Inget raderas."""
    root = Path(root)
    found, unread = [], []
    for d in (root / "omraden" / "arkiv", *sorted(root.glob("fore-varlden*/omraden"))):
        for p in sorted(d.rglob("*.json*")):
            if p.is_symlink() or any(x.endswith(".tmp") for x in p.relative_to(root).parts):    # lobbyn arkiverar just nu
                continue
            try:
                data, n = _stripped(p.read_bytes())
            except FileNotFoundError:               # en äldre epok föll bort medan vi läste
                continue
            except (*READ_ERRORS, RecursionError):
                unread.append(p)
                continue
            if n:
                if do:
                    try:
                        _replace(p, data, p)
                    except FileNotFoundError:
                        continue
                found.append((p, n))
    return found, unread


def area_file(root: Path, key: str) -> Path:
    return Path(root) / "omraden" / f"{key}{SUFFIX}"


def read(path: Path) -> Any:
    """Filens JSON, packad eller inte; `READ_ERRORS` om den inte går att läsa."""
    data = Path(path).read_bytes()
    if data[:2] == _GZIP:
        data = gzip.decompress(data)
    return json.loads(data)


def write(path: Path, state: Any) -> int:
    """Skriv packat och atomärt; filens storlek."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(json.dumps(state, separators=(",", ":")).encode(), compresslevel=LEVEL, mtime=0)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return len(data)


def write_parts(path: Path, parts: Iterable[str]) -> int:
    """Som `write`, med JSON-texten i bitar (`Sea.state_text`): packad medan den skrivs, så att hela havet aldrig står
    i minnet som dict eller som text (8 båtar efter 6 h: ~240 ⇒ ~120 MB i områdets process); filens storlek."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=LEVEL, mtime=0) as z:
                for part in parts:
                    z.write(part.encode())
            f.flush()
            os.fsync(f.fileno())
            n = f.tell()
    except BaseException:       # havet gick inte att koda halvvägs (StateError): ingen halv .tmp kvar bredvid filen
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, path)
    return n


def _now() -> float:
    return time.time()


def _stamp(t: float) -> str:
    return time.strftime(_STAMP, time.gmtime(t)) + f"-{int(t * 1000) % 1000:03d}"


def _when(name: str) -> float | None:
    m = _BACKUP.fullmatch(name)
    if m is None:
        return None
    return calendar.timegm(time.strptime(m["t"], _STAMP)) + int(m["ms"]) / 1000


class Store:
    """Ett områdes fil, kopior och arkiv. `clock`: verklig tid (annars `_now`, som testerna byter)."""

    def __init__(self, path: Path, key: str, clock: Callable[[], float] | None = None) -> None:
        self.path, self.key, self.clock = Path(path), key, clock
        self.dir = self.path.parent
        self.copies = self.dir / "kopior"
        self.archive = self.dir / "arkiv"
        self.marked_dir = self.dir / "fel"
        self._cleaned: set[Path] = set()            # kopiorna som redan strukits (eller inte går att läsa)

    def now(self) -> float:
        return self.clock() if self.clock is not None else _now()

    @property
    def legacy(self) -> Path:
        """Den opackade filen från 5.1–5.4."""
        return self.dir / f"{self.key}.json"

    def files(self) -> list[Path]:
        """Huvudfilen (och en opackad från före 5.5) som finns."""
        return [p for p in (self.path, self.legacy) if p.exists()]

    def backups(self) -> list[Path]:
        """Kopiorna, nyast först."""
        if not self.copies.is_dir():
            return []
        found = [(t, p) for p in self.copies.iterdir()
                 if (m := _BACKUP.fullmatch(p.name)) and m["key"] == self.key and (t := _when(p.name)) is not None]
        return [p for _, p in sorted(found, reverse=True)]

    def marked(self) -> list[Path]:
        """Kopiorna vid markeringarna (`mark_copy`), nyast först."""
        if not self.marked_dir.is_dir():
            return []
        found = [(t, p) for p in self.marked_dir.iterdir()
                 if (m := _BACKUP.fullmatch(p.name)) and m["key"] == self.key and (t := _when(p.name)) is not None]
        return [p for _, p in sorted(found, reverse=True)]

    def mark_copy(self) -> Path | None:
        """En kopia av huvudfilen som den är nu (en kapten skrev `fel` och området sparades nyss); de `MARK_COPIES`
        senaste behålls. En riktig kopia: huvudfilen skrivs om."""
        src = next(iter(self.files()), None)
        if src is None or src.suffix == ".json":
            return None
        self.marked_dir.mkdir(parents=True, exist_ok=True)
        dst = self.marked_dir / f"{self.key}-{_stamp(self.now())}{SUFFIX}"
        if dst.exists():
            return None
        shutil.copy2(src, dst)
        self._age_out()
        return dst

    def _age(self, p: Path) -> float:
        """Så gammalt är havet i kopian: tiden i namnet, eller filens egen om den är äldre (en kopia av en fil som legat)."""
        t = _when(p.name) or 0.0
        try:
            t = min(t, p.stat().st_mtime)
        except OSError:
            pass
        return self.now() - t

    def _too_old(self, copies: list[Path], age_s: float = TEXT_KEPT_S) -> list[Path]:
        return [p for p in copies if self._age(p) >= age_s]

    def _age_out(self) -> None:
        """Kopiorna som är för många eller för gamla tas bort, och de som är äldre än `COPY_TEXT_S` men står kvar mister texten."""
        for p in self.backups()[BACKUPS:] + self._too_old(self.backups()[BACKUPS_KEPT:]) \
                + self.marked()[MARK_COPIES:] + self._too_old(self.marked()):
            p.unlink(missing_ok=True)
        for p in self._too_old(self.backups() + self.marked(), COPY_TEXT_S):
            if p in self._cleaned:
                continue
            try:
                data, n = _stripped(p.read_bytes())
                if n:
                    _replace(p, data, p)            # en ny fil: huvudfilen kan vara samma fil på disken
            except (*READ_ERRORS, RecursionError) as e:
                print(f"{p}: texten går inte att stryka ({type(e).__name__})", file=sys.stderr, flush=True)
            self._cleaned.add(p)

    def oldest_start(self) -> float | None:
        """Tiden för den äldsta kopian som en uppspelning kan börja ur (`kalibrering/spela_upp.py`), av dem som inte är äldre
        än `COPY_TEXT_S`; None: ingen kopia."""
        copies = self.backups() + self.marked()
        old = self._too_old(copies, COPY_TEXT_S)
        return min((_when(p.name) or 0.0 for p in copies if p not in old), default=self.now() - COPY_TEXT_S if old else None)

    @property
    def summary_path(self) -> Path:
        """Läget som menyn visar (epoken, havets tid), bredvid filen."""
        return self.dir / f"{self.key}.lage.json"

    def write_summary(self, summary: dict) -> None:
        """Läget, atomärt (utan fsync: det skrivs om varje gång området sparas, och lobbyn klarar sig utan det)."""
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.summary_path.with_name(self.summary_path.name + ".tmp")
        tmp.write_text(json.dumps(summary, separators=(",", ":")))
        os.replace(tmp, self.summary_path)

    def read_summary(self) -> dict | None:
        """Läget, eller None om det inte finns eller inte går att läsa."""
        try:
            s = json.loads(self.summary_path.read_text())
        except READ_ERRORS:
            return None
        return s if isinstance(s, dict) else None

    def posts(self) -> list:
        """Båtarna som lämnat området och inte kvitterats (`Area.posts`), ur filen själv: för ett läge utan dem."""
        for path in self.candidates():
            try:
                raw = read(path)
            except READ_ERRORS:
                continue
            return list(raw["posts"]) if isinstance(raw, dict) and isinstance(raw.get("posts"), list) else []
        return []

    def older_backup(self) -> Path | None:
        """Den nyaste kopian som inte är huvudfilen som den står (`k114-admin starta-om` utan kopia): att spara tar en
        kopia om den senaste är äldre än `BACKUP_EVERY_S`, och den nyaste kopian är då ofta samma hav som huvudfilen.
        Utan huvudfil (eller om den inte går att läsa) den nyaste kopian."""
        main = next(iter(self.files()), None)
        try:
            now = main.read_bytes() if main is not None else None
        except OSError:
            now = None
        for p in self.backups():
            try:
                if now is None or p.read_bytes() != now:
                    return p
            except OSError:
                continue
        return None

    @property
    def fall_path(self) -> Path:
        """Minnet av att klockan föll (`Area.fell`), bredvid filen. Det städas när havet gått vidare."""
        return self.dir / f"{self.key}.fall.json"

    def read_fall(self) -> dict | None:
        """{hav: spelsekunden då klockan föll, i_rad: hur många gånger i rad, fore: bara kopior från före den verkliga tiden duger,
        hangt, hangt_fore: detsamma för gångerna havet hängde medan det lästes in, provar: kopian (när den togs) som läses in just nu,
        eller None}."""
        try:
            f = json.loads(self.fall_path.read_text())
            trying = f.get("provar")
            return {"hav": int(f["hav"]), "i_rad": int(f["i_rad"]), "fore": float(f["fore"]),
                    "hangt": int(f.get("hangt") or 0), "hangt_fore": float(f.get("hangt_fore") or f["fore"]),
                    "provar": None if trying is None else float(trying)}
        except (*READ_ERRORS, TypeError, KeyError, AttributeError):
            return None

    def write_fall(self, fall: dict | None) -> None:
        if fall is None:
            self.fall_path.unlink(missing_ok=True)
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.fall_path.with_name(self.fall_path.name + ".tmp")
        tmp.write_text(json.dumps(fall))
        os.replace(tmp, self.fall_path)

    def backups_before(self, t: float) -> list[Path]:
        """Kopiorna från före den verkliga tiden `t`, nyast först."""
        return [p for p in self.backups() if (_when(p.name) or 0.0) < t]

    def taken_at(self, copy: Path) -> float:
        """När kopian togs (verklig tid, ur namnet)."""
        return _when(copy.name) or 0.0

    def keep_fallen(self) -> Path | None:
        """Huvudfilen som fäller klockan till arkivet (`<nyckel>-fallen-<tid>`): ingen av dem tas bort. Filen står kvar och gäller tills
        havet ur kopian är skrivet."""
        return self._keep("fallen")

    def candidates(self) -> list[Path]:
        """Det området kan öppnas ur, i ordning: huvudfilen och sedan kopiorna, nyast först."""
        return self.files() + self.backups()

    def save(self, state: Any) -> int:
        """Spara, och ta en kopia om den senaste är äldre än `BACKUP_EVERY_S`; filens storlek. `state` är en dict, eller
        JSON-texten i bitar (`write_parts`)."""
        n = write(self.path, state) if isinstance(state, dict) else write_parts(self.path, state)
        now = self.now()
        os.utime(self.path, (now, now))             # filens ålder på samma klocka som kopiornas (`_age`)
        if self.legacy.exists():
            self.legacy.unlink()                    # den packade har tagit över
        self.backup(BACKUP_EVERY_S, link=False)
        return n

    def backup(self, gap_s: float, link: bool = True) -> Path | None:
        """En kopia av huvudfilen om den senaste är äldre än `gap_s`; de `BACKUPS` senaste behålls. `link`: en hård
        länk (filen skrivs alltid om med en ny, så kopian står kvar som den var), annars en riktig kopia (efter att
        filen skrivits: annars vore den nyaste kopian samma fil på disken som huvudfilen)."""
        src = next(iter(self.files()), None)
        if src is None:
            return None
        now = self.now()
        old = self.backups()
        if old and now - (_when(old[0].name) or 0.0) < gap_s:
            return None
        self.copies.mkdir(parents=True, exist_ok=True)
        dst = self.copies / f"{self.key}-{_stamp(now)}{SUFFIX}"
        if dst.exists():
            return None
        if src.suffix == ".json":                   # en opackad fil från före 5.5: packad i kopian
            write(dst, read(src))
        elif not link:
            shutil.copy2(src, dst)
        else:
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        self._age_out()
        return dst

    def set_aside(self, path: Path, why: str) -> Path:
        """En fil som inte gick att läsa (`olasbar`), eller som en kopia ersätter (`ersatt`), flyttad till arkivet; vart."""
        self.archive.mkdir(parents=True, exist_ok=True)
        dst = self.archive / f"{self.key}-{why}-{_stamp(self.now())}{''.join(path.suffixes)}"
        archive_file(path, dst)
        path.unlink()
        return dst

    def keep_rebuilt(self) -> Path | None:
        """Huvudfilen från före en ombyggnad (V2, `omrade.Area._rebuild`) till arkivet (`<nyckel>-ombyggd-<tid>`), de
        `REBUILT_KEPT` senaste. Filen står kvar och gäller tills det nya havet är skrivet."""
        if (dst := self._keep("ombyggd")) is None:
            return None
        for p in sorted(self.archive.glob(f"{self.key}-ombyggd-*"))[:-REBUILT_KEPT]:
            p.unlink(missing_ok=True)
        return dst

    def _keep(self, why: str) -> Path | None:
        """En kopia av huvudfilen i arkivet; vart. Filen står kvar."""
        src = next(iter(self.files()), None)
        if src is None:
            return None
        self.archive.mkdir(parents=True, exist_ok=True)
        dst = self.archive / f"{self.key}-{why}-{_stamp(self.now())}{''.join(src.suffixes)}"
        archive_file(src, dst)
        return dst

    def epochs(self) -> list[int]:
        """De avslutade epokernas nummer i arkivet."""
        if not self.archive.is_dir():
            return []
        return sorted(int(m["n"]) for p in self.archive.iterdir()
                      if p.is_dir() and (m := _EPOCH.fullmatch(p.name)) and m["key"] == self.key)

    def end_epoch(self, epoch: int, keep: bool = False) -> Path | None:
        """Epoken `epoch` är slut: filen och kopiorna till arkivet (`<nyckel>-epok<n>-<tid>/`), utan kaptenernas text; de
        `ARCHIVED_EPOCHS` senaste epokerna står kvar. Var de står, eller None om det inte fanns något. Arkivet är helt innan
        något tas bort, och huvudfilen går sist: dör processen mitt i slutar samma epok igen nästa gång området öppnas.
        keep: huvudfilen står kvar tills det nya havet sparas över den."""
        moving, marked = self.files() + self.backups(), self.marked()       # markeringarnas kopior hör till epoken
        if not moving:
            return None
        dst = self.archive / f"{self.key}-epok{epoch}-{_stamp(self.now())}"
        for left in self.archive.glob(f"{self.key}-epok*.tmp"):
            shutil.rmtree(left, ignore_errors=True)
        tmp = dst.with_name(dst.name + ".tmp")
        tmp.mkdir(parents=True)
        if marked:
            (tmp / "fel").mkdir()
        for p in moving + marked:
            archive_file(p, (tmp / "fel" if p in marked else tmp) / p.name)
        os.replace(tmp, dst)
        for p in reversed(moving + marked):
            if not keep or p not in (self.path, self.legacy):
                p.unlink()
        for d in (self.copies, self.marked_dir):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        dirs = sorted((int(m["n"]), p.name, p) for p in self.archive.iterdir()
                      if p.is_dir() and (m := _EPOCH.fullmatch(p.name)) and m["key"] == self.key)
        for _, _, p in dirs[:-ARCHIVED_EPOCHS]:
            shutil.rmtree(p, ignore_errors=True)
        return dst


# ---------------------------------------------------------------------- lobbyns lås
LOCK = "lobby.lock"


def hold_lobby_lock(root: Path):
    """Lobbyn håller ett lås (`flock`) i datamappen så länge den går, med eller utan `admin.sock`: `k114-admin` ändrar
    aldrig filerna (spärrarna, huvudfilen) under en lobby som går. Filen som håller låset (stängs när lobbyn går,
    också om processen dör); None om det inte gick (lobbyn går ändå)."""
    try:
        Path(root).mkdir(parents=True, exist_ok=True)
        f = open(Path(root) / LOCK, "a+")
    except OSError:
        return None
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    f.seek(0)
    f.truncate()
    f.write(f"{os.getpid()}\n")
    f.flush()
    return f


def lobby_running(root: Path) -> bool:
    """Går en lobby i datamappen (håller den låset)?"""
    try:
        f = open(Path(root) / LOCK)
    except OSError:
        return False
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
    except OSError:
        return True
    finally:
        f.close()
    return False
