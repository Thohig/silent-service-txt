"""Vad ett test beror på (TK3, `tests/urval.py`): vilka av repots filer det använde när det kördes. Bara standardbiblioteket.

Ett test får hoppas över bara om allt det berodde på när det var grönt är oförändrat, så listan ska hellre ha för mycket än
för lite. Den har två delar:

- **Koden**, ur källan (`Kod.slutet`): testfilen och allt den importerar i repot, i alla led, också importer inne i funktioner,
  modulnamn och `.py`-filer som står som text (`monkeypatch.setattr("sim.x.y")`, `spec_from_file_location`), och paketens
  `__init__.py`. En import som inte går att läsa ut (`import_module(namn)`) ger hela katalogen och `sim/`.
- **Resten**, medan testet kör (`Lyssnare`, Pythons granskningskrok): varje fil i repot som öppnas, varje katalog som listas (då
  räknas allt under den), och om en process startas. Då syns inte vad den läste: testet är **oklart** och körs alltid. En fil som en
  modul läser en gång och minns (en tabell) räknas till varje test som har modulen i sin kod.

Kod som frågar om en fil finns (`exists`, `is_file` …) lämnar inget spår: de testerna beror också på vilka filer som finns (`NAMN`).
Det som inte är filer (klockan, nätet, löparens version) räknas inte: natten kör alltid allt.
"""
from __future__ import annotations

import ast
import hashlib
import os
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
# det alla tester beror på: miljön, hur testerna körs, och de här verktygen
ALLTID = ("pyproject.toml", "uv.lock", ".python-version", "tests/conftest.py", "tests/tider.py", "tests/beroenden.py",
          "tests/urval.py", ".github/workflows/tester.yml")
NAMN = "namn:"                      # vilka filer som finns (utom docs/, se `Kod.slutet`)
NAMN_ALLA = "namn:alla"
KATALOG = "kat:"                    # allt under en katalog: `kat:web/`

_FINNS = re.compile(r"\.exists\(|\bis_file\(|\bis_dir\(|\.l?stat\(|os\.path\.|\baccess\(|\bwhich\(")
_MINNS = re.compile(r"cache|\bglobal\b|scope\s*=\s*[\"'](session|package)|(?m:^\w[^\n(]*=.*(Popen|Process|Pool)\()")
_MINNS_FILEN = re.compile(r"scope\s*=|\bsetup_(module|class)\b|\bsetUpClass\b")
_MODUL = re.compile(r"^[A-Za-z_]\w*(\.\w+)+(:\S*)?$")


def trad(ref: str = "HEAD", cwd: Path = ROOT) -> dict[str, str]:
    """Commitens filer och deras innehåll (git:s nummer på det)."""
    ut = subprocess.run(["git", "ls-tree", "-r", "-z", ref], cwd=cwd, check=True, capture_output=True).stdout.decode()
    return {rad.split("\t", 1)[1]: rad.split("\t", 1)[0].split()[2] for rad in ut.split("\0") if rad}


# --- koden ---

class Kod:
    """Importerna i repots Pythonfiler. `filer`: de spårade filerna, `las`: källan till en av dem."""

    def __init__(self, filer: Iterable[str], las):
        self.filer = frozenset(filer)
        self.las = las
        self._sist: dict[str, list[str]] = {}           # modulens sista led ⇒ filerna
        self._namn: dict[str, list[str]] = {}           # filnamnet ⇒ .py-filerna
        for f in sorted(self.filer):
            if f.endswith(".py"):
                p = PurePosixPath(f)
                self._sist.setdefault(p.parent.name if p.name == "__init__.py" else p.stem, []).append(f)
                self._namn.setdefault(p.name, []).append(f)
        self._direkt: dict[str, tuple[frozenset[str], bool, bool]] = {}
        self._slutet: dict[str, frozenset[str]] = {}

    def _modul(self, namn: str) -> set[str]:
        """Filerna som kan vara modulen, i vilken katalog som helst (testerna lägger flera i `sys.path`)."""
        led = namn.split(".")
        ut = set()
        for f in self._sist.get(led[-1], ()):
            p = PurePosixPath(f)
            delar = p.parent.parts if p.name == "__init__.py" else (*p.parent.parts, p.stem)
            if list(delar[-len(led):]) == led:
                ut.add(f)
        return ut

    def _import(self, namn: str) -> set[str]:
        led = namn.split(".")
        return set().union(*(self._modul(".".join(led[:k])) for k in range(1, len(led) + 1)))

    def direkt(self, fil: str) -> tuple[frozenset[str], bool, bool]:
        """Filerna `fil` nämner, om den frågar vilka filer som finns, och om den nämner docs."""
        if fil in self._direkt:
            return self._direkt[fil]
        text = self.las(fil)
        ut: set[str] = set()
        rot = fil.split("/")[0] + "/" if "/" in fil else ""
        try:
            noder = list(ast.walk(ast.parse(text)))
        except SyntaxError:                             # går inte att läsa: allt i Python
            noder, ut = [], {f for f in self.filer if f.endswith(".py")}
        # en sökväg till docs i koden (utan mellanslag), inte en hänvisning i en kommentar, en beskrivning eller ett felmeddelande
        docs = any(isinstance(n, ast.Constant) and isinstance(n.value, str) and "docs" in n.value and not re.search(r"\s", n.value) for n in noder)
        for n in noder:
            if isinstance(n, ast.Import):
                for a in n.names:
                    ut |= self._import(a.name)
            elif isinstance(n, ast.ImportFrom):
                bas = n.module or ""
                if n.level:
                    paket = PurePosixPath(fil).parent.parts
                    paket = paket[:len(paket) - n.level + 1]
                    bas = ".".join([*paket, *([bas] if bas else [])])
                if bas:
                    ut |= self._import(bas)
                for a in n.names:
                    ut |= self._import(f"{bas}.{a.name}" if bas else a.name)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 200:
                s = n.value
                if s.endswith(".py"):
                    ut |= set(self._namn.get(PurePosixPath(s).name, ()))
                elif _MODUL.match(s):
                    ut |= {f for f in self._import(s.split(":")[0]) if f.startswith(s.split(".")[0] + "/")}
            elif isinstance(n, ast.Call):
                f = n.func
                kallad = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
                if kallad in ("import_module", "__import__", "run_path", "run_module", "exec", "walk_packages"):
                    if n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                        ut |= self._import(n.args[0].value)
                    else:
                        ut |= {f for f in self.filer if f.endswith(".py") and f.startswith((rot or "sim/", "sim/"))}
        for f in list(ut):
            for d in PurePosixPath(f).parents:
                init = f"{d}/__init__.py"
                if init in self.filer:
                    ut.add(init)
        ut.discard(fil)
        self._direkt[fil] = frozenset(ut), bool(_FINNS.search(text)), docs
        return self._direkt[fil]

    def kan_dela(self, fil: str, egen: bool = False) -> bool:
        """Kan en process som `fil` startat nå andra tester än det som startade den (som alltid är oklart självt)? En testfil
        startar en ny åt varje test, om den inte minns något mellan dem: för testerna i samma fil (`egen`) räcker en fixtur
        per modul eller klass, för dem i andra filer en per session. Allt annat än testfiler: ja."""
        if not fil.startswith("tests/test_") or fil not in self.filer:
            return True
        text = self.las(fil)
        return bool(_MINNS.search(text) or egen and _MINNS_FILEN.search(text))

    def slutet(self, fil: str) -> frozenset[str]:
        """Allt `fil` når, med sig själv; `NAMN` när något av det frågar vilka filer som finns."""
        if fil not in self._slutet:
            sedda, kvar, finns, docs = {fil}, [fil], False, False
            while kvar:
                till, f, d = self.direkt(kvar.pop())
                finns, docs = finns or f, docs or d
                kvar += till - sedda
                sedda |= till
            self._slutet[fil] = frozenset(sedda | ({NAMN_ALLA if docs else NAMN} if finns else set()))
        return self._slutet[fil]


# --- avtrycket ---

class Avtryck:
    """Innehållet i det ett test beror på, som ett tal: samma tal ⇒ inget av det har ändrats."""

    def __init__(self, filer: dict[str, str]):
        self.filer = filer
        self._ord: dict[str, str] = {}

    def _varde(self, vad: str) -> str:
        if not vad.startswith((NAMN, KATALOG)):
            return self.filer.get(vad, "saknas")
        if vad not in self._ord:
            if vad.startswith(KATALOG):
                rader = [f"{f} {s}" for f, s in self.filer.items() if f.startswith(vad[len(KATALOG):])]
            else:
                rader = [f for f in self.filer if vad == NAMN_ALLA or not f.startswith("docs/")]
            self._ord[vad] = hashlib.sha1("\n".join(sorted(rader)).encode()).hexdigest()
        return self._ord[vad]

    def av(self, beror: Iterable[str]) -> str:
        return hashlib.sha1("\n".join(f"{v} {self._varde(v)}" for v in sorted({*beror, *ALLTID})).encode()).hexdigest()


# --- medan testerna kör ---

_UTANFOR = (".git/", ".venv/", ".pytest_cache/", "node_modules/", "web/client/node_modules/")
_PROCESS = {"subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec", "os.system", "os.spawn", "pty.spawn"}
_LISTA = {"os.listdir", "os.scandir", "glob.glob"}


class Lyssnare:
    """Kroken i arbetaren. `borja` och `sluta` kring varje test; `sluta` ger det som testet rörde."""

    def __init__(self, rot: Path = ROOT):
        self.rot = str(rot) + os.sep
        self.test: str | None = None
        self.egna: set[str] = set()
        self.process = False
        self.lasare: set[tuple[str, str]] = set()       # (filen som läste, det lästa), sedan förra testet
        self._inne = False
        self._av = False

    def starta(self) -> None:
        sys.addaudithook(self._krok)
        import _posixsubprocess                         # multiprocessing går förbi granskningskroken
        gammal = _posixsubprocess.fork_exec

        def fork_exec(*a, **k):
            self._startad()
            return gammal(*a, **k)
        _posixsubprocess.fork_exec = fork_exec

    def stang(self) -> None:
        self._av = True

    def _startad(self) -> None:
        """Testet som går är oklart, och de andra i dess testfil om de kan dela processen (`Kod.kan_dela`). Hjälpfiler i `tests/` som
        startar den också: där kan den vara delad mellan flera testfiler. Spelets egna moduler märks bara utanför testerna:
        annars blev varje test som når `server/omrade.py` oklart för att ett enda test startar ett område."""
        self.process = True
        ramar = self._ramar()[0]
        tester = {f for f in ramar if f.startswith("tests/")}
        if self.test is not None:
            tester.add(self.test.split("::")[0])
        self.lasare.update((f, "process") for f in tester or ramar[:1])

    def _inom(self, vag) -> str | None:
        """Vägen från roten, eller None utanför repot (och i det som inte är spelets)."""
        if isinstance(vag, int) or vag is None:
            return None
        try:
            p = os.path.abspath(os.fsdecode(vag)) if vag else os.getcwd()
        except (TypeError, ValueError, OSError):
            return None
        if p + os.sep == self.rot:
            return ""
        if not p.startswith(self.rot):
            return None
        r = p[len(self.rot):].replace(os.sep, "/")
        return None if f"{r}/".startswith(_UTANFOR) else r

    def _ramar(self) -> tuple[list[str], bool]:
        """Repots filer i anropen, innerst först, och om det är en import som läser."""
        ut, importerar = [], False
        f = sys._getframe(2)
        while f is not None:
            n = f.f_code.co_filename
            if n.startswith("<frozen importlib"):
                importerar = importerar or not ut
            elif n.startswith(self.rot) and n != __file__:
                r = n[len(self.rot):].replace(os.sep, "/")
                if not r.startswith(_UTANFOR):
                    ut.append(r)
            f = f.f_back
        return ut, importerar

    def _krok(self, handelse: str, arg: tuple) -> None:
        if self._av or self._inne or (handelse != "open" and handelse not in _LISTA and handelse not in _PROCESS):
            return
        self._inne = True
        try:
            if handelse in _PROCESS:
                self._startad()
                return
            r = self._inom(arg[0] if arg else None)
            if r is None:
                return
            ramar, importerar = self._ramar()
            if handelse in _LISTA:
                if importerar:
                    return                              # importen letar: det den hittar öppnas sedan
                r = KATALOG + (f"{r}/" if r else "")
            elif "/__pycache__/" in f"/{r}":
                p = PurePosixPath(r)
                r = f"{p.parent.parent}/{p.name.split('.')[0]}.py".removeprefix("./")
            if self.test is None and (not ramar or ramar[0] == "tests/conftest.py"):
                return                                  # pytest och conftest läser testfilerna när de samlas in
            if self.test is not None:
                self.egna.add(r)
            if ramar:
                self.lasare.add((ramar[0], r))
        finally:
            self._inne = False

    def borja(self, test: str) -> None:
        self.test, self.egna, self.process = test, set(), False

    def sluta(self) -> dict:
        ut = {"o": sorted(self.egna), "p": self.process, "m": sorted(self.lasare)}
        self.test, self.egna, self.process, self.lasare = None, set(), False, set()
        return ut


def beror(kod: Kod, testfil: str, egna: Iterable[str], lasare: dict[str, Iterable[str]]) -> frozenset[str] | None:
    """Allt ett test beror på, None när det är oklart. `lasare`: fil ⇒ det den läst i något test i körningen."""
    ut, nya = set(), {*kod.slutet(testfil), *egna, *lasare.get("tests/conftest.py", ())}   # conftests fixturer är allas
    while nya:
        ut |= nya
        fler: set[str] = set()
        for f in nya:
            fler |= {v for v in lasare.get(f, ()) if v != "process" or kod.kan_dela(f, egen=f == testfil)}
            if f.endswith(".py") and f in kod.filer:
                fler |= kod.slutet(f)
        nya = fler - ut
    return None if "process" in ut else frozenset(ut)
