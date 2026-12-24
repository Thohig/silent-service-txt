"""Den gemensamma testkön (TK2, `tests/ko.py`): riktiga git-repon, och Actions utbytt mot en funktion som vet vad som faller."""
from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import ko  # noqa: E402

pytestmark = pytest.mark.slow       # riktiga repon och trådar: 1–3 s var (tests/valj.py och Actions kör dem)


def git(cwd, *a, ok=True):
    r = subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0 or not ok, r.stderr
    return r.stdout.strip()


class Varld:
    """GitHub som ett tomt repo och Actions som en funktion: en gren `g` lägger filen `g`, och `faller(filer)` säger vad som faller."""

    def __init__(self, tmp: Path, faller):
        self.tmp, self.faller, self.korningar = tmp, faller, []
        self.stoppade, self.borta, self.vid_slag = [], [], None
        git(tmp, "init", "-q", "--bare", "hub.git")
        self.klon("bas")
        (tmp / "bas" / "bas").write_text("rad\n")
        git(tmp / "bas", "add", ".")
        git(tmp / "bas", "commit", "-qm", "bas")
        git(tmp / "bas", "push", "-q", "origin", "HEAD:refs/heads/main")

    def klon(self, namn: str) -> Path:
        git(self.tmp, "clone", "-q", str(self.tmp / "hub.git"), namn)
        return self.tmp / namn

    def gren(self, namn: str, fil: str | None = None, text: str = "1\n") -> str:
        d = self.tmp / "bas"
        git(d, "checkout", "-q", "-B", namn, "origin/main")
        (d / (fil or namn)).write_text(text)
        git(d, "add", ".")
        git(d, "commit", "-qm", namn)
        git(d, "push", "-qf", "origin", f"HEAD:refs/heads/{namn}")
        return git(d, "rev-parse", "HEAD")

    def session(self, namn: str) -> tuple[ko.Ko, ko.Ledare]:
        rot = self.klon(namn)
        k = ko.Ko(rot, namn)

        def kor(sha, gren, flaggor, *, startad, slag, korning=None):
            if korning is None:
                filer = set(git(rot, "ls-tree", "--name-only", sha).split())
                fall = set(self.faller(filer, len(self.korningar)))
                if "fallna" in flaggor:             # bara det som inte var grönt i den körningen
                    fall &= self.korningar[int(flaggor["fallna"]) - 1]["fall"]
                self.korningar.append({"filer": filer - {"bas"}, "fall": fall, "flaggor": flaggor, "vem": namn})
                korning = len(self.korningar)
                git(rot, "push", "-qf", "origin", f"{sha}:refs/heads/{gren}")
            startad(korning)
            slag()
            if self.vid_slag:
                self.vid_slag(korning)
                slag()
            return korning, "failure" if self.korningar[korning - 1]["fall"] else "success"
        led = ko.Ledare(k, ko.Ihop(rot), kor, lambda gren, sha, korning: set(self.korningar[korning - 1]["fall"]), self.stoppade.append,
                        lambda gren, sha: self.borta.append(gren))
        return k, led

    def prova(self, *grenar: str) -> dict[str, dict]:
        k, led = self.session(f"s{len(list(self.tmp.iterdir()))}")
        mina = {g: git(self.tmp / "bas", "ls-remote", "origin", f"refs/heads/{g}").split("\t")[0] for g in grenar}
        ko.stall_i_ko(k, mina)
        svar = ko.vanta(k, led, mina)
        assert set(svar) == set(grenar)
        assert k.las()[1]["ledare"] is None and not k.las()[1]["pagar"]
        return svar


@pytest.fixture(autouse=True)
def fort(monkeypatch):
    monkeypatch.setattr(ko, "SLAG_S", 0)
    monkeypatch.setattr(ko, "VANTA_S", 0.05)
    monkeypatch.setattr(ko.m, "say", lambda text: None)


def test_green_together_in_one_run(tmp_path):
    v = Varld(tmp_path, lambda filer, n: set())
    for g in "abc":
        v.gren(g)
    svar = v.prova("a", "b", "c")
    assert len(v.korningar) == 1 and v.korningar[0]["filer"] == {"a", "b", "c"}
    assert all(s["gron"] for s in svar.values()) and svar["a"]["med"] == ["b", "c"]
    assert "ihop med b, c" in ko.svarstext("a", svar["a"]) and ko.svarstext("a", svar["a"]).startswith("GRÖN")


@pytest.mark.parametrize("skyldig", "abcde")
def test_the_guilty_branch_is_found_and_the_others_are_proved_without_it(tmp_path, skyldig):
    v = Varld(tmp_path, lambda filer, n: {"t::faller"} if skyldig in filer else set())
    for g in "abcde":
        v.gren(g)
    svar = v.prova(*"abcde")
    assert {g for g, s in svar.items() if not s["gron"]} == {skyldig} and svar[skyldig]["fallna"] == ["t::faller"] and svar[skyldig]["bas"] == []
    forsta, sista = v.korningar[0], v.korningar[-1]
    assert forsta["flaggor"] == {} == sista["flaggor"] and sista["filer"] == set("abcde") - {skyldig} and not sista["fall"]
    assert all("fallna" in k["flaggor"] for k in v.korningar[1:-1]) and len(v.korningar) <= 9


def test_two_guilty_and_what_fell_already_at_the_base(tmp_path):
    def faller(filer, n):
        return {"t::a"} & ({"t::a"} if "a" in filer else set()) | ({"t::d"} if "d" in filer else set())
    v = Varld(tmp_path, faller)
    for g in "abcd":
        v.gren(g)
    svar = v.prova(*"abcd")
    assert (svar["a"]["fallna"], svar["d"]["fallna"]) == (["t::a"], ["t::d"]) and svar["b"]["gron"] and svar["c"]["gron"]


def test_a_failure_at_the_base_is_said_and_stays_red(tmp_path):
    v = Varld(tmp_path, lambda filer, n: {"t::basen"})
    v.gren("a")
    svar = v.prova("a")
    assert not svar["a"]["gron"] and svar["a"]["bas"] == ["t::basen"] and "också på basen" in ko.svarstext("a", svar["a"])


def test_only_together(tmp_path):
    v = Varld(tmp_path, lambda filer, n: {"t::ihop"} if {"a", "d"} <= filer else set())
    for g in "abcd":
        v.gren(g)
    svar = v.prova(*"abcd")
    assert not any(s["gron"] for s in svar.values()) and "ingen är ensam skyldig" in ko.svarstext("a", svar["a"])
    assert set(svar["a"]["ihop_med"]) == {"b", "c", "d"}


def test_an_unstable_test_never_turns_green(tmp_path):
    v = Varld(tmp_path, lambda filer, n: {"t::ibland"} if n == 0 else set())
    for g in "ab":
        v.gren(g)
    svar = v.prova("a", "b")
    assert not any(s["gron"] for s in svar.values()) and svar["a"]["ostadiga"] == ["t::ibland"] and "ostadigt" in ko.svarstext("b", svar["b"])


def test_branches_that_clash_run_by_themselves(tmp_path):
    v = Varld(tmp_path, lambda filer, n: set())
    v.gren("a", "samma", "a\n")
    v.gren("b")
    v.gren("c", "samma", "c\n")
    svar = v.prova("a", "b", "c")
    assert [k["filer"] for k in v.korningar] == [{"samma", "b"}, {"samma"}] and all(s["gron"] for s in svar.values())
    assert svar["c"]["krock"] == "a (samma)" and svar["c"]["med"] == [] and svar["a"]["krock"] is None


def test_the_same_branch_again_replaces_the_old_run(tmp_path):
    v = Varld(tmp_path, lambda filer, n: set())
    gammal = v.gren("a")
    v.gren("b")
    annan, _ = v.session("annan")

    def byt(korning):
        v.vid_slag = None
        ko.stall_i_ko(annan, {"a": v.gren("a", "ny")})
    v.vid_slag = byt
    svar = v.prova("a", "b")
    assert v.stoppade == [1] and v.korningar[-1]["filer"] == {"b"} | ({"ny"} if len(v.korningar[-1]["filer"]) > 1 else set())
    assert svar["b"]["gron"] and not svar["a"]["gron"] and svar["a"]["sha"] == gammal and "aldrig provad" in svar["a"]["korning"]
    assert v.session("tredje")[0].las()[1]["svar"]["b"]["gron"]


def test_a_dead_leader_is_followed_by_another_on_the_same_run(tmp_path, monkeypatch):
    """Ledaren dör mitt i sviten: en väntande session tar över samma körning, och bådas grenar får svar."""
    v = Varld(tmp_path, lambda filer, n: {"t::b"} if "b" in filer else set())
    sa, sb = v.gren("a"), v.gren("b")
    ka, la = v.session("dor")
    kb, lb = v.session("lever")
    ko.stall_i_ko(ka, {"a": sa})
    ko.stall_i_ko(kb, {"b": sb})

    class Dod(BaseException):
        pass

    def do(korning):
        v.vid_slag = None
        raise Dod
    v.vid_slag = do
    with pytest.raises(Dod):
        ko.vanta(ka, la, {"a": sa})
    assert kb.las()[1]["ledare"]["vem"] == "dor" and kb.las()[1]["pagar"]["korning"] == 1
    monkeypatch.setattr(ko, "TYST_S", 1000)
    assert not ko.bli_ledare(kb, {})                    # inte förrän talet stått stilla
    monkeypatch.setattr(ko, "TYST_S", 0.3)
    svar = ko.vanta(kb, lb, {"b": sb})
    assert not svar["b"]["gron"] and [k for k in v.korningar if not k["flaggor"]][0]["vem"] == "dor"
    assert sum(k["flaggor"] == {} and k["filer"] == {"a", "b"} for k in v.korningar) == 1         # samma svit, inte en till
    # den dödes gren står kvar i kön för nästa, och en ledare som vaknar igen skriver inget
    assert "a" in kb.las()[1]["poster"]
    with pytest.raises(ko.Avsatt):
        la.slag(tvinga=True)


def test_two_sessions_at_once(tmp_path):
    """Två sessioner som inte vet om varandra: en leder i taget, ingen post tappas, och båda får sina svar."""
    v = Varld(tmp_path, lambda filer, n: {"t::x"} if "c" in filer else set())
    for g in "abcd":
        v.gren(g)
    svar, fel = {}, []

    def session(*grenar):
        try:
            svar.update(v.prova_utan_kontroll(*grenar))
        except BaseException as e:                      # noqa: BLE001 – visas i testet
            fel.append(e)

    def prova_utan_kontroll(*grenar):
        k, led = sessioner[grenar]
        mina = {g: git(tmp_path / "bas", "ls-remote", "origin", f"refs/heads/{g}").split("\t")[0] for g in grenar}
        ko.stall_i_ko(k, mina)
        return ko.vanta(k, led, mina)
    v.prova_utan_kontroll = prova_utan_kontroll
    sessioner = {("a", "b"): v.session("ett"), ("c", "d"): v.session("tva")}
    tr = [threading.Thread(target=session, args=g) for g in sessioner]
    for t in tr:
        t.start()
    for t in tr:
        t.join(60)
    assert not fel and {g: s["gron"] for g, s in svar.items()} == {"a": True, "b": True, "c": False, "d": True}
    lage = sessioner[("a", "b")][0].las()[1]
    assert lage["poster"] == {} and lage["ledare"] is None and lage["pagar"] is None


def test_leaving_the_queue_leaves_the_others(tmp_path):
    v = Varld(tmp_path, lambda filer, n: set())
    sa, sb = v.gren("a"), v.gren("b")
    k, _ = v.session("s")
    ko.stall_i_ko(k, {"a": sa, "b": sb})
    assert ko.bli_ledare(k, {})
    ko.lamna(k, {"a": sa})
    lage = k.las()[1]
    assert set(lage["poster"]) == {"b"} and lage["ledare"] is None


def test_old_posts_are_dropped_and_the_queue_only_moves_forward(tmp_path):
    v = Varld(tmp_path, lambda filer, n: set())
    k, _ = v.session("s")
    k.andra(lambda lage: lage["poster"].update(x={"sha": "0" * 40, "tid": time.time() - ko.GAMMAL_S - 1}), "gammal")
    topp = k.las()[0]
    assert ko.bli_ledare(k, {}) and k.las()[1]["poster"] == {}
    assert git(tmp_path / "s", "merge-base", "--is-ancestor", topp, k.las()[0], ok=False) == ""
    assert git(tmp_path / "hub.git", "rev-list", "--count", ko.KO) == "2"


@pytest.mark.parametrize("fel", [KeyboardInterrupt, ko.Avsatt, ko.Omgjord])
def test_the_runs_of_the_halves_are_stopped_when_the_leader_is_interrupted(tmp_path, monkeypatch, fel):
    """Avbryts sökandet efter den skyldiga stoppas halvornas körningar, trådarna slutar, och ingen ny svit startas."""
    v = Varld(tmp_path, lambda filer, n: set())
    sa, sb = v.gren("a"), v.gren("b")
    k, led = v.session("s")
    led.ihop.hamta([sa, sb])
    igang, startade = threading.Barrier(3), []

    def kor(sha, gren, flaggor, *, startad, slag, korning=None):
        startade.append(gren)
        nr = 100 + len(startade)
        startad(nr)
        igang.wait(10)
        slut = time.monotonic() + 15
        while time.monotonic() < slut:                  # en svit som aldrig blir klar av sig själv
            if nr in v.stoppade:
                return nr, "cancelled"
            slag()
            time.sleep(0.02)
        return nr, "success"
    led._kor = kor

    def slag():
        igang.wait(10)
        raise fel("a")
    t0 = time.monotonic()
    with pytest.raises(fel):
        led._prova([[("a", sa)], [("b", sb)]], 7, slag)
    assert time.monotonic() - t0 < 8 and sorted(v.stoppade) == [101, 102] and len(startade) == 2
