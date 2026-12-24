"""Gemensam testkö (TK2): flera grenar, en svit i GitHub Actions.

    uv run python tests/ko.py                     # arbetsträdet som det är, i kön under din grens namn
    uv run python tests/ko.py <gren> [<gren> …]   # grenar som redan ligger på origin
    uv run python tests/ko.py visa                # kön och de senaste svaren
    uv run python tests/ko.py bort <gren>         # ta grenen ur kön

Kommandot ställer grenarna i kön, väntar och skriver svaret per gren. Flera sessioner kan göra det samtidigt utan att veta om
varandra. Svarar 0 bara när alla dina grenar är gröna.

**Så går det till.** Kön är filen `ko.json` på grenen `test/ko` på origin. Den ändras bara med en vanlig push (aldrig med våld): hann någon
före nekas pushen, och ändringen görs om på det nya läget. En av de väntande sessionerna leder: den slår ihop de väntande grenarna
(högst `STORST`) på `test/ko-…`, kör en svit och skriver svaren. De andra väntar på sina. När ledaren fått sina egna svar tar nästa över.

- **Grönt:** grenarna är gröna ihop. Svaret säger med vilka; ensam är en gren inte prövad.
- **Rött:** gruppen delas på mitten och bara det som föll körs om för varje halva, tills den skyldiga står ensam. Föll det redan där grenen
  började (basen) står det i svaret, som ändå är rött. De andra grenarna körs om utan den skyldiga innan de blir gröna.
- **Föll bara ihop:** ingen är ensam skyldig, och svaret säger vilka det gäller. **Går det igenom vid omkörning** av samma commit är testet
  ostadigt; svaret blir rött med testets namn, aldrig grönt.
- **Krockar** en gren med en annan i gruppen säger svaret vilken, och den körs för sig i nästa omgång.
- **Samma gren igen** byter ut den gamla: går den just nu avbryts sviten och gruppen görs om med den nya commiten.
- **Utläggningen går först** (`ci.utlaggningar`): kön väntar på den, och avbryter sin egen svit om utläggningens jobb står i kö.
  Slutprovet körs aldrig genom kön: `tests/ci.py alla=1`.

**Om en session dör mitt i.** Ledaren räknar upp ett tal i kön ungefär varannan minut. Har talet stått stilla i `TYST_S` tar någon av de väntande
över och fortsätter på samma svit i Actions, som inte märkt något. Dör en session som bara väntar provas dess gren ändå, och svaret ligger
kvar i kön (`visa`) i två dygn. Dör alla står kön kvar tills någon kör kommandot igen; det som väntat mer än tolv timmar stryks då.
"""
from __future__ import annotations

import json
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci  # noqa: E402

m = ci.m
ROOT = ci.ROOT
KO = "test/ko"
FIL = "ko.json"
STORST = 6                      # grenar i en svit: fler ger fler varv när något faller
SLAG_S = 120                    # så ofta visar ledaren att den lever
TYST_S = 480                    # så länge får talet stå stilla innan en annan tar över
GAMMAL_S = 12 * 3600            # en post som ingen brytt sig om
SVAR_S = 2 * 86400
VANTA_S = 30
GREN = re.compile(r"^(?!-)[A-Za-z0-9._/-]{1,120}$")


class Omgjord(Exception):
    """En gren i gruppen har bytts ut eller tagits bort: sviten provar fel sak."""


class Avbruten(Exception):
    """Ledaren avbröts medan den provade halvorna: tråden ska sluta."""


class Avsatt(Exception):
    """En annan session leder nu (den här stod still för länge)."""


# --- kön på origin ---

class Ko:
    """`ko.json` på `test/ko`: `poster` (gren ⇒ sha, tid, not), `svar` (gren ⇒ svaret), `ledare` (vem, slag) och `pagar` (sviten)."""

    def __init__(self, rot: Path = ROOT, vem: str | None = None):
        self.rot, self.vem = rot, vem or secrets.token_hex(4)
        self._ref = f"refs/k114/ko-{self.vem}"

    def _git(self, *a: str, input: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-c", "user.name=testkon", "-c", "user.email=testkon@users.noreply.github.com", *a], cwd=self.rot,
                              input=input, capture_output=True, text=True)

    def las(self) -> tuple[str | None, dict]:
        tom = {"poster": {}, "svar": {}, "ledare": None, "pagar": None}
        for k in range(6):
            r = self._git("ls-remote", "--exit-code", "origin", f"refs/heads/{KO}")
            if r.returncode == 2:
                return None, tom
            if r.returncode == 0:
                r = self._git("fetch", "--quiet", "--no-tags", "origin", f"+refs/heads/{KO}:{self._ref}")
                if r.returncode == 0:
                    break
            time.sleep(2 ** k)
        else:
            raise SystemExit(f"kön gick inte att läsa: {r.stderr.strip()[:200]}")
        topp = self._git("rev-parse", self._ref).stdout.strip()
        return topp, {**tom, **json.loads(self._git("cat-file", "blob", f"{topp}:{FIL}").stdout)}

    def andra(self, hur, varfor: str, forsok: int = 12) -> dict:
        """Kör `hur(läget)` på det senaste läget och skriver det. Hann någon före görs det om på deras läge."""
        fel = ""
        for k in range(forsok):
            topp, lage = self.las()
            hur(lage)
            nu = time.time()
            lage["svar"] = {g: s for g, s in lage["svar"].items() if nu - s["tid"] < SVAR_S}
            blob = self._git("hash-object", "-w", "--stdin", input=json.dumps(lage, ensure_ascii=False, indent=1) + "\n").stdout.strip()
            trad = self._git("mktree", input=f"100644 blob {blob}\t{FIL}\n").stdout.strip()
            ny = self._git("commit-tree", trad, *(["-p", topp] if topp else []), "-m", f"kön: {varfor} [skip ci]").stdout.strip()
            r = self._git("push", "--quiet", "origin", f"{ny}:refs/heads/{KO}")
            if r.returncode == 0:
                return lage
            fel = r.stderr.strip()[:300]
            time.sleep(0.2 + secrets.randbelow(100) / 100 * min(8, k + 1))
        raise SystemExit(f"kön gick inte att ändra ({varfor}): {fel}")

    def slut(self) -> None:
        self._git("update-ref", "-d", self._ref)


# --- grenarna ihop ---

class Ihop:
    """Sammanslagna commits, utan att röra arbetsträdet (`git merge-tree`)."""

    def __init__(self, rot: Path = ROOT):
        self.rot = rot

    def _git(self, *a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-c", "user.name=testkon", "-c", "user.email=testkon@users.noreply.github.com", *a], cwd=self.rot,
                              capture_output=True, text=True)

    def hamta(self, shas: list[str]) -> None:
        for s in shas:
            if self._git("cat-file", "-e", f"{s}^{{commit}}").returncode and \
                    (r := self._git("fetch", "--quiet", "--no-tags", "origin", s)).returncode:
                raise SystemExit(f"commiten {s[:9]} finns inte på origin: {r.stderr.strip()[:200]}")

    def bas(self, shas: list[str]) -> str | None:
        """Där grenarna skildes. I en grund kopia (molnet) hämtas resten av historiken först om den behövs."""
        for _ in range(2):
            r = self._git("merge-base", "--octopus", *shas)
            if r.returncode == 0:
                return r.stdout.strip()
            if self._git("rev-parse", "--is-shallow-repository").stdout.strip() != "true":
                return None
            self._git("fetch", "--quiet", "--no-tags", "--unshallow", "origin")
        return None

    def tva(self, a: str, b: str) -> tuple[str | None, list[str]]:
        """(commiten, []) eller (None, filerna de krockar i)."""
        if self.bas([a, b]) is None:
            return None, ["(ingen gemensam historik)"]
        r = self._git("merge-tree", "--write-tree", "--name-only", "--no-messages", a, b)
        rader = r.stdout.split("\n")
        if r.returncode == 1:
            return None, sorted({x for x in rader[1:] if x})
        if r.returncode:
            raise SystemExit(f"git merge-tree: {r.stderr.strip()[:300]}")
        return self._git("commit-tree", rader[0], "-p", a, "-p", b, "-m", f"testkön: {a[:9]} och {b[:9]}").stdout.strip(), []

    def alla(self, shas: list[str]) -> str:
        ihop = shas[0]
        for s in shas[1:]:
            ihop, krock = self.tva(ihop, s)
            if ihop is None:
                raise SystemExit(f"grenarna gick ihop nyss men inte nu: {', '.join(krock)}")
        return ihop

    def grupp(self, poster: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], dict[str, str]]:
        """De som går ihop, i ordning, och för de andra med vilka de krockar och var."""
        med, ihop, krockar = [poster[0]], poster[0][1], {}
        for gren, sha in poster[1:]:
            ny, filer = self.tva(ihop, sha)
            if ny is None:
                vilka = [(g, f) for g, s in med if (f := self.tva(s, sha)[1])] or [(" + ".join(g for g, _ in med), filer)]
                krockar[gren] = "; ".join(f"{g} ({', '.join(f[:5])}{' …' if len(f) > 5 else ''})" for g, f in vilka)
            else:
                med.append((gren, sha))
                ihop = ny
        return med, krockar


# --- den skyldiga ---

def halvor(x: list) -> tuple[list, list]:
    return x[:(len(x) + 1) // 2], x[(len(x) + 1) // 2:]


def skyldiga(grupp: list[tuple[str, str]], korning, fallna: set[str], prova, bas) -> tuple[dict[str, dict], list[str]]:
    """Vem som fällde det som föll i `korning`: (gren ⇒ {fallna, bas, ihop_med}, ostadiga tester).

    `prova([grupper], ur)` kör för varje grupp bara det som inte var grönt i körningen `ur` och ger (körningen, fallna) för var och en, samtidigt;
    `bas(grenen, ur)` det som faller redan där grenen började. Allt som föll hamnar hos en gren, hos en grupp eller bland de ostadiga."""
    if len(grupp) == 1:
        gren = grupp[0]
        return {gren[0]: {"fallna": sorted(fallna), "bas": sorted(bas(gren, korning) & fallna), "ihop_med": []}}, []
    a, b = halvor(grupp)
    svar: dict[str, dict] = {}
    ostadiga: list[str] = []
    ra, rb = prova([a, b], korning)
    for halva, (ur, f) in ((a, ra), (b, rb)):
        if f:
            s, o = skyldiga(halva, ur, f, prova, bas)
            svar.update(s)
            ostadiga += o
    kvar = fallna - ra[1] - rb[1]
    if kvar:                                    # inte i någon halva för sig: samspel, eller ett ostadigt test
        (_, igen), = prova([grupp], korning)
        ostadiga += sorted(kvar - igen)
        for gren, _ in grupp if kvar & igen else ():
            s = svar.setdefault(gren, {"fallna": [], "bas": [], "ihop_med": []})
            s["fallna"] = sorted({*s["fallna"], *(kvar & igen)})
            s["ihop_med"] = [g for g, _ in grupp if g != gren]
    return svar, sorted(set(ostadiga))


# --- ledaren ---

class Ledare:
    """Kör omgångar tills `mina` grenar har svar. `kor(sha, gren, flaggor, startad, slag, korning)` ⇒ (körningen, utfallet), och
    `resultat(gren, sha)` ⇒ de fallna (None: okänt); utbytta i testerna."""

    def __init__(self, ko: Ko, ihop: Ihop, kor, resultat, stoppa, ta_bort):
        self.ko, self.ihop, self._kor, self._resultat, self._stoppa, self._ta_bort = ko, ihop, kor, resultat, stoppa, ta_bort
        self._senast = 0.0

    def _min(self, lage: dict) -> dict:
        if (lage["ledare"] or {}).get("vem") != self.ko.vem:
            raise Avsatt
        return lage

    def slag(self, poster: dict[str, str] | None = None, tvinga: bool = False) -> None:
        """Visa att ledaren lever, och se efter att grenarna är desamma."""
        if not tvinga and time.monotonic() - self._senast < SLAG_S:
            return
        self._senast = time.monotonic()

        def hur(lage):
            self._min(lage)["ledare"]["slag"] += 1
        lage = self.ko.andra(hur, "ledaren lever")
        for g, sha in (poster or {}).items():
            if lage["poster"].get(g, {}).get("sha") != sha:
                raise Omgjord(g)

    def _svit(self, grupp: list[tuple[str, str]], sha: str, flaggor: dict, *, slag, startad=lambda k: None, korning=None,
              behall: bool = False) -> tuple[int, set[str]]:
        """En körning av en sammanslagen grupp: de fallna, tom mängd bara när Actions sagt grönt."""
        gren = f"test/ko-{sha[:12]}" + (f"-{flaggor['fallna']}" if "fallna" in flaggor else "")
        for forsok in (1, 2):
            slag()
            korning, utfall = self._kor(sha, gren, flaggor, startad=startad, slag=slag, korning=korning)
            fallna = set() if utfall == "success" else self._resultat(gren, sha, korning)
            if utfall == "success" or fallna or forsok == 2:
                break
            m.say(f"  körningen {korning} slutade utan resultat ({utfall}): en gång till")
            korning = None
        if not behall:
            self._ta_bort(gren, sha)
        return korning, fallna if utfall == "success" else fallna or {f"körningen {korning}: {utfall}"}

    def omgang(self) -> None:
        """En grupp: ihop, sviten, och svaren. En pågående svit från en ledare som dött tas över."""
        lage = self.ko.las()[1]
        self._min(lage)
        pagar = lage["pagar"]
        if pagar and pagar["korning"] and all(lage["poster"].get(g, {}).get("sha") == s for g, s in pagar["grupp"]):
            grupp, sha, korning, krockar = [tuple(x) for x in pagar["grupp"]], pagar["sha"], pagar["korning"], {}
            self.ihop.hamta([sha, *(s for _, s in grupp)])
            m.say(f"  tar över sviten för {', '.join(g for g, _ in grupp)} (körningen {korning})")
        else:
            if pagar and pagar["korning"]:
                self._stoppa(pagar["korning"])
            vantar = sorted(lage["poster"].items(), key=lambda p: (p[1]["tid"], p[0]))
            if vantar[0][1].get("ensam"):       # krockade förra gången: för sig
                vantar = vantar[:1]
            else:
                vantar = [p for p in vantar if not p[1].get("ensam")][:STORST]
            self.ihop.hamta([p["sha"] for _, p in vantar])
            grupp, krockar = self.ihop.grupp([(g, p["sha"]) for g, p in vantar])
            sha, korning = self.ihop.alla([s for _, s in grupp]), None
            for g, vilka in krockar.items():
                m.say(f"  {g} krockar med {vilka}: körs för sig")
        poster = dict(grupp)

        def anteckna(k):
            def hur(lage):
                self._min(lage)["pagar"] = {"grupp": [list(x) for x in grupp], "sha": sha, "korning": k}
                for g, vilka in krockar.items():
                    if g in lage["poster"]:
                        lage["poster"][g].update(ensam=True, krock=vilka)
            self.ko.andra(hur, "sviten går" if k else "gruppen klar")
        if korning is None:
            anteckna(None)
        m.say(f"  sviten för {', '.join(g for g, _ in grupp)}: {sha[:9]}")
        aktuell = {"k": korning}

        def startad(k):
            if k != aktuell["k"]:
                aktuell["k"] = k
                anteckna(k)

        def slag():
            self.slag(poster)
        try:
            korning, fallna = self._svit(grupp, sha, {}, slag=slag, startad=startad, korning=korning, behall=True)
            svar, ostadiga = {}, []
            if fallna:
                m.say(f"  rött: {len(fallna)} föll. Letar efter den skyldiga.")
                svar, ostadiga = skyldiga(grupp, korning, fallna, lambda grupper, ur: self._prova(grupper, ur, slag),
                                          lambda gren, ur: self._bas(gren, ur, slag))
        except Omgjord as e:
            m.say(f"  {e} har bytts ut eller tagits bort: avbryter och gör om gruppen")
            if aktuell["k"]:
                self._stoppa(aktuell["k"])

            def glom(lage):
                self._min(lage)["pagar"] = None
            self.ko.andra(glom, "gruppen görs om")
            return
        self._svara(grupp, sha, korning, fallna, svar, ostadiga)
        self._ta_bort(f"test/ko-{sha[:12]}", sha)

    def _prova(self, grupper: list, ur: int, slag) -> list[tuple[int, set[str]]]:
        """Bara det som inte var grönt i `ur`, för varje grupp samtidigt. Slagen går i den här tråden."""
        shas = [self.ihop.alla([s for _, s in g]) for g in grupper]
        avbrott, igang = threading.Event(), set()

        def kolla():
            if avbrott.is_set():
                raise Avbruten

        def startad(k):
            igang.add(k)                        # före kollen: antingen ser avbrottet körningen, eller så ser den avbrottet
            if avbrott.is_set():
                self._stoppa(k)
                raise Avbruten
        for g in grupper:
            m.say(f"  provar det som föll på {', '.join(x for x, _ in g)}")
        with ThreadPoolExecutor(len(grupper)) as ex:
            jobb = [ex.submit(self._svit, g, s, {"fallna": str(ur)}, slag=kolla, startad=startad) for g, s in zip(grupper, shas)]
            try:
                while not all(j.done() for j in jobb):
                    for j in jobb:
                        if j.done():
                            j.result()          # gick den ena inte att köra är den andra ingen nytta
                    slag()
                    time.sleep(min(1.0, VANTA_S))
                return [j.result() for j in jobb]
            except BaseException:               # Ctrl-C, en utbytt gren, en annan ledare: ingen läser svaren, så lämna platserna
                avbrott.set()
                for k in sorted(igang):
                    self._stoppa(k)
                raise

    def _bas(self, gren: tuple[str, str], ur: int, slag) -> set[str]:
        """Det som faller redan där grenen började: den senaste commiten den delar med main eller en `bygg/`-gren."""
        self.ihop._git("fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:refs/k114/bas/main", "+refs/heads/bygg/*:refs/k114/bas/bygg/*")
        mot = self.ihop._git("for-each-ref", "--format=%(objectname)", "refs/k114/bas").stdout.split()
        baser = sorted({b for x in mot if (b := self.ihop.bas([gren[1], x]))})
        bas = (self.ihop._git("merge-base", "--independent", *baser).stdout.split() or [None])[0] if baser else None
        if not bas or bas == gren[1]:
            return set()
        try:
            return self._prova([[("basen", bas)]], ur, slag)[0][1]
        except SystemExit as e:                 # en bas från före verktygen går inte att prova så
            m.say(f"  basen {bas[:9]} gick inte att prova: {e}")
            return set()

    def _svara(self, grupp, sha, korning, fallna, skyldiga_, ostadiga) -> None:
        namn = [g for g, _ in grupp]
        lank = f"https://github.com/{_repo()}/actions/runs/{korning}"

        def hur(lage):
            self._min(lage)["pagar"] = None
            for g, s in grupp:
                if lage["poster"].get(g, {}).get("sha") != s:
                    continue
                grund = {"sha": s, "tid": time.time(), "ihop": sha, "med": [x for x in namn if x != g], "korning": lank,
                         "krock": lage["poster"][g].get("krock")}
                if not fallna:
                    lage["svar"][g] = {**grund, "gron": True}
                elif g in skyldiga_:
                    lage["svar"][g] = {**grund, "gron": False, **skyldiga_[g], "ostadiga": ostadiga}
                elif not skyldiga_:             # allt gick igenom vid omkörningen: rött för alla, annars blev det aldrig färdigt
                    lage["svar"][g] = {**grund, "gron": False, "fallna": [], "bas": [], "ihop_med": [], "ostadiga": ostadiga or sorted(fallna)}
                else:
                    continue                    # oskyldig: står kvar och körs om utan den skyldiga
                del lage["poster"][g]
        self.ko.andra(hur, "svar till " + ", ".join(namn))


def _repo() -> str:
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return re.sub(r"\.git$", "", "/".join(re.split(r"[/:]", url)[-2:]))


def svarstext(gren: str, s: dict) -> str:
    med = f" ihop med {', '.join(s['med'])}" if s["med"] else ""
    rader = [f"{'GRÖN' if s['gron'] else 'RÖD '} {gren} ({s['sha'][:9]}){med}: {s['korning']}"]
    if s.get("krock"):
        rader.append(f"  krockade med {s['krock']}, och kördes för sig")
    if not s["gron"]:
        if s["ihop_med"]:
            rader.append(f"  något föll bara ihop med {', '.join(s['ihop_med'])}: ingen är ensam skyldig")
        rader += [f"  föll: {t}{' (också på basen, före grenen)' if t in s['bas'] else ''}" for t in s["fallna"]]
        rader += [f"  ostadigt, föll en gång och gick igenom vid omkörning: {t}" for t in s["ostadiga"]]
    return "\n".join(rader)


# --- en session ---

def _resultat(gren: str, sha: str, korning: int) -> set[str]:
    res, urval, fallna = ci.rapport(gren, sha)
    if urval:
        m.say(urval.rstrip())
    if fallna:
        m.say(fallna)
    return set(res["fallna"]) if res else set(m.failed_jobs(korning))


def bli_ledare(ko: Ko, stilla: dict) -> bool:
    """Tar ledningen om ingen leder, eller om ledarens tal stått stilla i `TYST_S` (mätt med den egna klockan, aldrig med andras)."""
    ledare = ko.las()[1]["ledare"]
    if ledare:
        tal = (ledare["vem"], ledare["slag"])
        if stilla.get("tal") != tal:
            stilla.update(tal=tal, sedan=time.monotonic())
        if time.monotonic() - stilla["sedan"] < TYST_S:
            return False
        m.say(f"  ledaren {ledare['vem']} har varit tyst i {TYST_S // 60} min: tar över")
    tog = []

    def hur(lage):
        tog.clear()
        if lage["ledare"] == ledare:            # annars hann någon före
            lage["ledare"] = {"vem": ko.vem, "slag": 0}
            nu = time.time()
            for g in [g for g, p in lage["poster"].items() if nu - p["tid"] > GAMMAL_S]:
                del lage["poster"][g]
            tog.append(True)
    ko.andra(hur, "ny ledare")
    return bool(tog)


def vanta(ko: Ko, ledare: Ledare, mina: dict[str, str]) -> dict[str, dict]:
    """Svaren på `mina` (gren ⇒ sha), som ledare när det behövs."""
    stilla: dict = {}
    leder = False
    while True:
        lage = ko.las()[1]
        svar = {g: lage["svar"][g] for g, s in mina.items() if lage["svar"].get(g, {}).get("sha") == s}
        for g, s in mina.items():
            if g not in svar and lage["poster"].get(g, {}).get("sha") != s:
                svar[g] = {"sha": s, "gron": False, "med": [], "korning": "utbytt mot en nyare commit eller struken ur kön, aldrig provad",
                           "ihop_med": [], "fallna": [], "ostadiga": []}
        if len(svar) == len(mina):
            if leder:
                ko.andra(lambda lage: lage.update(ledare=None) if (lage["ledare"] or {}).get("vem") == ko.vem else None, "ledaren är klar")
            return svar
        leder = leder or bli_ledare(ko, stilla)
        if leder:
            try:
                ledare.omgang()
            except Avsatt:
                m.say("  en annan session leder nu")
                leder = False
        else:
            time.sleep(VANTA_S)


def stall_i_ko(ko: Ko, mina: dict[str, str]) -> None:
    def hur(lage):
        for g, sha in mina.items():
            if lage["poster"].get(g, {}).get("sha") != sha:
                lage["poster"][g] = {"sha": sha, "tid": time.time()}
            lage["svar"].pop(g, None)
    ko.andra(hur, "in: " + ", ".join(mina))


def lamna(ko: Ko, mina: dict[str, str]) -> None:
    """Avbruten: de egna grenarna ur kön och ledningen till någon annan. Andras svit får gå vidare."""
    stoppa = []

    def hur(lage):
        stoppa.clear()
        for g, sha in mina.items():
            if lage["poster"].get(g, {}).get("sha") == sha:
                del lage["poster"][g]
        if (lage["ledare"] or {}).get("vem") == ko.vem:
            lage["ledare"] = None
            if lage["pagar"] and {g for g, _ in lage["pagar"]["grupp"]} <= set(mina):
                stoppa.append(lage["pagar"]["korning"])
                lage["pagar"] = None
    ko.andra(hur, "ut: " + ", ".join(mina))
    for k in stoppa:
        if k:
            m.gh("run", "cancel", str(k), check=False)


def visa(ko: Ko) -> int:
    lage = ko.las()[1]
    print(f"ledare: {(lage['ledare'] or {}).get('vem', 'ingen')}")
    if p := lage["pagar"]:
        print(f"går nu: {', '.join(g for g, _ in p['grupp'])} (körningen {p['korning'] or 'inte startad'})")
    for g, p in sorted(lage["poster"].items(), key=lambda x: x[1]["tid"]):
        print(f"väntar: {g} ({p['sha'][:9]}) sedan {(time.time() - p['tid']) / 60:.0f} min" + (f", krockade med {p['krock']}" if p.get("krock") else ""))
    for g, s in lage["svar"].items():
        print(svarstext(g, s))
    return 0


def main(argv: list[str]) -> int:
    ko = Ko()
    if argv[:1] == ["visa"]:
        return visa(ko)
    if argv[:1] == ["bort"] and len(argv) == 2:
        ko.andra(lambda lage: lage["poster"].pop(argv[1], None), f"ut: {argv[1]}")
        return 0
    if any(not GREN.match(g) or g in ("visa", "bort") for g in argv):
        raise SystemExit(__doc__)
    m.check_gh(ci.WORKFLOW)
    mina: dict[str, str] = {}
    for g in dict.fromkeys(argv):
        rad = m.git("ls-remote", "origin", f"refs/heads/{g}")
        if not rad:
            raise SystemExit(f"{g} finns inte på origin")
        mina[g] = rad.split("\t")[0]
    if not argv:
        g = m.git("branch", "--show-current")
        if not g:
            raise SystemExit("ingen gren: säg vilka grenar som ska provas")
        mina[g] = m.snapshot(None, f"testkön: arbetsträdet på {g}", workflow=ci.WORKFLOW_FILE)
        m.git("push", "--quiet", "--force", "origin", f"{mina[g]}:refs/heads/test/ko-in-{ci.grennamn()}")      # så att den som leder når commiten
    ledare = Ledare(ko, Ihop(), ci.kor, _resultat, ci.stoppa, ci.ta_bort)
    handler = m.FirstInterrupt()
    for sig in m.STOP_SIGNALS:
        signal.signal(sig, handler)
    stall_i_ko(ko, mina)
    m.say(f"i kön: {', '.join(f'{g} ({s[:9]})' for g, s in mina.items())}")
    try:
        svar = vanta(ko, ledare, mina)
    except KeyboardInterrupt:
        lamna(ko, mina)
        m.say("avbruten: grenarna är ute ur kön")
        return 130
    except BaseException:                       # ett fel här: någon annan leder vidare, och grenarna är inte gröna
        lamna(ko, mina)
        raise
    finally:
        if not argv:
            ci.ta_bort(f"test/ko-in-{ci.grennamn()}", mina[g])
        ko.slut()
    for g, s in svar.items():
        print(svarstext(g, s))
    return 0 if all(s["gron"] for s in svar.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
