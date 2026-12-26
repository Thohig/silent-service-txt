"""Sparfilerna provas före utläggningen av servern (steg U1, `kalibrering/sparprov.py`): en fil i dagens format står i
`tests/data/sparprov/` och ska gå att läsa framöver, provet fäller en fil som inte går att läsa och en värld som börjar
om utan att epoken höjts, och `pages.yml` lägger inte ut servern utan provet."""
import gzip
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

from server import omrade, varldslaget

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests" / "data" / "sparprov"         # byggda 2026-12-21 (områdets version 6, sim.state 4): byts aldrig


@pytest.fixture(scope="module")
def prov():
    spec = importlib.util.spec_from_file_location("sparprov", ROOT / "kalibrering" / "sparprov.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sparprov"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(prov, tmp_path_factory):
    """Ett hav i den gemensamma världen (V1), sparat av koden här: den gamla filen i `tests/data/` är från före den, och en
    lobby arkiverar den."""
    root = tmp_path_factory.mktemp("sparprov")
    prov.build("karibien", root, 21)
    return root


@pytest.fixture
def old(built, tmp_path):
    """Datamappen med den sparade filen, och planen över vad som finns i den."""
    root = tmp_path / "data"
    shutil.copytree(built, root)
    return root, json.loads((root / "karibien.plan.json").read_text())


def test_a_sea_from_before_the_shared_world_is_kept_aside(prov, tmp_path, monkeypatch):
    """Filen från före V1 går att läsa, och en lobby börjar en ny värld av den: med meningen, kopian och arkivet."""
    path = omrade.area_path(tmp_path, "karibien")
    path.parent.mkdir(parents=True)
    shutil.copy(DATA / "karibien.json.gz", path)
    plan = json.loads((DATA / "karibien.plan.json").read_text())
    for m in (importlib.import_module("sim.state"), omrade, varldslaget):      # samma epok i koden: bara den gemensamma världen är ny
        monkeypatch.setattr(m, "EPOCH", plan["kodens_epok"])
    alone = omrade.Area("karibien", path, seed=1, now=0.0)
    alone.save()                                    # läget bredvid: det är där lobbyn läser ägarna
    row = prov.check_area(tmp_path, plan, 0.01)
    assert not row["fel"] and "den första gemensamma världen" in row["varning"][0], row


def _rewrite(root: Path, change) -> None:
    shutil.rmtree(root / "omraden" / "kopior", ignore_errors=True)      # annars läses en äldre kopia i stället
    path = omrade.area_path(root, "karibien")
    path.write_bytes(gzip.compress(change(gzip.decompress(path.read_bytes()).decode()).encode()))


def test_the_saved_area_still_opens_with_its_boats(prov, old):
    root, plan = old
    assert [b["roll"] for b in plan["batar"]] == ["ombord", "ombord", "starpom", "vila"]
    row = prov.check_area(root, plan, 0.01)
    assert not row["fel"] and "4 båtar kvar" in row["text"], row


def test_the_pairs_are_in_the_file_and_must_be_there_afterwards(prov, old):
    """Två som seglar ihop (BK2): ett par med sitt uppdrag och ett som är slut. Förut byggde provet inget, och utläggning 13 "läste" 14:s filer."""
    root, plan = old
    assert [p["skede"] for p in plan["par"]] == ["slut", "uppdrag"] and plan["par"][1]["uppdrag"], plan["par"]
    plan["par"][1]["skede"] = "väntar"
    assert "paren som seglar ihop" in "\n".join(prov.check_area(root, plan, 0.01)["fel"])


def test_a_version_without_pairs_fails_on_them(prov, old):
    root, plan = old
    _rewrite(root, lambda text: text.replace("sim.paret:Company", "sim.paret:Companion"))
    assert "Companion" in "\n".join(prov.check_area(root, plan, 0.01)["fel"])


@pytest.mark.slow
def test_the_saved_area_plays_on(prov, old):
    root, plan = old
    row = prov.check_area(root, plan, 0.5)
    assert not row["fel"], row


def test_a_class_the_code_no_longer_knows_fails_the_check(prov, old):
    root, plan = old
    _rewrite(root, lambda text: text.replace("sim.ownship:OwnShip", "sim.ownship:OldShip"))
    fel = "\n".join(prov.check_area(root, plan, 0.01)["fel"])
    assert "utan att sim.state.EPOCH höjts" in fel and "OldShip" in fel


def test_a_world_that_starts_over_is_only_accepted_with_a_new_epoch(prov, old, monkeypatch):
    root, plan = old
    monkeypatch.setattr(omrade, "BOATS", plan["platser"] + 4)
    fel = "\n".join(prov.check_area(root, plan, 0.01)["fel"])
    assert "börjar" not in fel and f"platserna {plan['platser']} ⇒ {plan['platser'] + 4}" in fel


def test_a_raised_epoch_is_meant(prov, old, monkeypatch):
    from sim import state
    root, plan = old
    monkeypatch.setattr(state, "EPOCH", plan["kodens_epok"] + 1)
    monkeypatch.setattr(omrade, "EPOCH", plan["kodens_epok"] + 1)
    monkeypatch.setattr(varldslaget, "EPOCH", plan["kodens_epok"] + 1)
    row = prov.check_area(root, plan, 0.01)
    assert not row["fel"] and "med meningen" in row["varning"][0], row


def test_a_boat_that_changed_hands_fails_the_check(prov, old):
    root, plan = old
    plan["batar"][0]["spelare"] = "en-annan-spelares-nyckel"
    assert "har inte sin ägare kvar" in prov.check_area(root, plan, 0.01)["fel"][0]


def test_the_old_files_can_be_built_by_another_python(prov, tmp_path):
    """Servern kan gå på en annan Python än utvecklingen (3.15.3 före ST4): `--python-gammal` skriver filerna med den."""
    other = tmp_path / "python"
    other.write_text("#!/bin/sh\necho den andra: $2 $3\n")
    other.chmod(0o755)
    assert prov.run_self(tmp_path / "s.py", tmp_path, "--omraden", python=str(other)) == f"den andra: {tmp_path}/s.py --omraden\n"
    assert prov.parser().parse_args(["--python-gammal", str(other)]).python_gammal == str(other)


def test_the_commit_that_was_deployed_last(prov, monkeypatch):
    """Körningens namn går före `headSha`, och en körning där servern inte skickades räknas inte."""
    a, b, c = "a" * 40, "b" * 40, "c" * 40
    runs = [{"databaseId": 3, "headSha": c, "displayTitle": f"pages {c}"},
            {"databaseId": 2, "headSha": c, "displayTitle": f"pages {b}"},
            {"databaseId": 1, "headSha": a, "displayTitle": "pages"}]
    sent = {3: "skipped", 2: "success", 1: "success"}

    class Done:
        returncode, stderr = 0, ""

        def __init__(self, x):
            self.stdout = json.dumps(x)

    def run(cmd, **kw):
        if cmd[1:3] == ["run", "list"]:
            return Done(runs)
        return Done({"jobs": [{"name": "server", "steps": [{"name": "Skicka", "conclusion": sent[int(cmd[3])]}]}]})
    monkeypatch.setattr(prov.subprocess, "run", run)
    assert prov.deployed() == b
    del runs[:2]
    assert prov.deployed() == a


def test_the_server_is_never_deployed_without_the_check():
    flows = ROOT / ".github" / "workflows"
    text = (flows / "pages.yml").read_text(encoding="utf-8")
    assert "\nrun-name: pages ${{ github.event.workflow_run.head_sha || github.sha }}\n" in text
    jobs = text.split("\njobs:\n", 1)[1]
    assert "uses: ./.github/workflows/sparprov.yml" in jobs.split("\n  sparprov:\n", 1)[1].split("\n  server:\n", 1)[0]
    server = jobs.split("\n  server:\n", 1)[1].split("\n  deploy:\n", 1)[0]
    assert "\n    needs: sparprov\n" in "\n" + server and "always()" not in server and "continue-on-error" not in text
    assert "needs: [build, server]" in jobs and "- name: Skicka\n" in server
    assert "kalibrering/sparprov.py" in (flows / "sparprov.yml").read_text(encoding="utf-8")
    assert "uses: ./.github/workflows/sparprov.yml" in (flows / "tester.yml").read_text(encoding="utf-8")
