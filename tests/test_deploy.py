"""Utläggningen av flerspelets server (`deploy/`, docs/SERVER.md § 5): paketet, kontrollerna i k114-deploy och
bytet i k114-byt, med uv och systemctl utbytta mot låtsade (inget nät, ingen server)."""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
sys.path.insert(0, str(DEPLOY))
import packa  # noqa: E402


def test_the_scripts_are_valid_sh():
    for name in ("installera.sh", "k114-deploy", "k114-byt"):
        subprocess.run(["sh", "-n", str(DEPLOY / name)], check=True)


def test_the_package_is_the_server_only_and_the_same_every_time(tmp_path):
    a, b = tmp_path / "a.tgz", tmp_path / "b.tgz"
    packa.pack(a)
    packa.pack(b)
    assert a.read_bytes() == b.read_bytes()
    with tarfile.open(a) as t:
        names = t.getnames()
        assert all(m.isfile() and m.uid == 0 and m.mtime == packa.MTIME for m in t.getmembers())
    assert {"pyproject.toml", "uv.lock", ".python-version", "server/__main__.py", "sim/net.py"} <= set(names)
    assert all(n in ("pyproject.toml", "uv.lock", ".python-version") or n.split("/")[0] in ("sim", "server")
               for n in names)
    assert not any("__pycache__" in n for n in names)


def _tgz(path: Path, files: dict[str, bytes], link: str | None = None) -> Path:
    with tarfile.open(path, "w:gz") as t:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
        if link:
            info = tarfile.TarInfo(link)
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            t.addfile(info)
    return path


GOOD = {"pyproject.toml": b"", "uv.lock": b"", ".python-version": b"3.12\n", "server/__main__.py": b"",
        "server/app.py": b"", "server/__init__.py": b"", "sim/__init__.py": b"", "sim/net.py": b""}


@pytest.fixture
def env(tmp_path):
    """k114-deploy med låtsat uv (skapar .venv/bin/python som kör den här Pythonen) och låtsat byte."""
    d = tmp_path / "opt"
    d.mkdir()
    uv = tmp_path / "uv"
    uv.write_text(f"#!/bin/sh\nmkdir -p .venv/bin\nprintf '#!/bin/sh\\nexec {sys.executable} \"$@\"\\n' > .venv/bin/python\n"
                  "chmod 755 .venv/bin/python\n")
    uv.chmod(0o755)
    byt = tmp_path / "byt"
    byt.write_text(f"#!/bin/sh\necho bytt > {d}/lage\n")
    byt.chmod(0o755)
    return dict(os.environ, K114_DIR=str(d), K114_UV=str(uv), K114_BYT=str(byt)), d


def _deploy(env, pkg: Path):
    return subprocess.run(["sh", str(DEPLOY / "k114-deploy")], stdin=pkg.open("rb"), env=env,
                          capture_output=True, text=True)


def test_deploy_takes_a_good_package_and_says_when_it_is_unchanged(env, tmp_path):
    e, d = env
    pkg = _tgz(tmp_path / "ok.tgz", GOOD)
    r = _deploy(e, pkg)
    assert r.returncode == 0, r.stderr
    assert "mottagen" in r.stdout and "bytt" in r.stdout
    nxt = os.readlink(d / "nasta")
    assert (d / nxt / "server" / "app.py").exists()
    (d / "nasta").rename(d / "aktuell")                        # som om bytet gjorts
    r = _deploy(e, pkg)
    assert "oförändrad" in r.stdout and not (d / "nasta").exists()


@pytest.mark.parametrize("files,link,why", [
    ({**GOOD, "evil": b"x"}, None, "otillåten fil"),
    ({**GOOD, "sim/../../etc/x": b"x"}, None, "otillåten väg"),
    (GOOD, "sim/x", "länkar"),
    ({k: v for k, v in GOOD.items() if k != "uv.lock"}, None, "uv.lock saknas"),
])
def test_deploy_refuses_what_is_not_the_server(env, tmp_path, files, link, why):
    e, d = env
    r = _deploy(e, _tgz(tmp_path / "bad.tgz", files, link))
    assert r.returncode == 1 and why in r.stderr
    assert not (d / "nasta").exists() and not list(d.glob("versioner/*"))


def test_deploy_refuses_garbage_and_nothing(env, tmp_path):
    e, _ = env
    (tmp_path / "skrap").write_bytes(b"inte ett paket")
    (tmp_path / "tomt").write_bytes(b"")
    assert "inget tar.gz" in _deploy(e, tmp_path / "skrap").stderr
    assert "tomt" in _deploy(e, tmp_path / "tomt").stderr


def _byt(tmp_path, d, health: str | None, comes_up: bool):
    """k114-byt med låtsad hälsa (en fil som curl läser) och låtsad systemctl."""
    halsa = tmp_path / "halsa.json"
    if health is not None:
        halsa.write_text(health)
    sysctl = tmp_path / "systemctl"
    up = f"echo '{{\"rum\": 0, \"spelare\": 0, \"alla_rum\": 0}}' > {halsa}" if comes_up else f"rm -f {halsa}"
    # den nya versionen kommer upp eller inte; den förra kommer alltid upp
    sysctl.write_text(f"#!/bin/sh\ncase \"$(readlink {d}/aktuell)\" in versioner/ny) {up} ;; "
                      f"*) echo '{{\"alla_rum\": 0}}' > {halsa} ;; esac\n")
    sysctl.chmod(0o755)
    e = dict(os.environ, K114_DIR=str(d), K114_HALSA=f"file://{halsa}", K114_SYSTEMCTL=str(sysctl),
             PATH=os.environ["PATH"])
    return subprocess.run(["sh", str(DEPLOY / "k114-byt")], env=e, capture_output=True, text=True)


@pytest.fixture
def versions(tmp_path):
    d = tmp_path / "opt"
    (d / "versioner" / "gammal").mkdir(parents=True)
    (d / "versioner" / "ny").mkdir()
    os.symlink("versioner/gammal", d / "aktuell")
    os.symlink("versioner/ny", d / "nasta")
    return d


def test_byt_waits_while_any_room_is_left(tmp_path, versions):
    r = _byt(tmp_path, versions, '{"rum": 0, "spelare": 0, "alla_rum": 1}', True)
    assert r.returncode == 0 and "väntar" in r.stdout
    assert os.readlink(versions / "aktuell") == "versioner/gammal" and (versions / "nasta").is_symlink()


def test_byt_switches_when_no_room_is_left(tmp_path, versions):
    r = _byt(tmp_path, versions, '{"rum": 0, "spelare": 0, "alla_rum": 0}', True)
    assert r.returncode == 0 and "utlagd: ny" in r.stdout
    assert os.readlink(versions / "aktuell") == "versioner/ny" and os.readlink(versions / "forra") == "versioner/gammal"
    assert not (versions / "nasta").exists()


@pytest.mark.slow
def test_byt_puts_the_old_version_back_when_the_new_does_not_answer(tmp_path, versions):
    r = _byt(tmp_path, versions, None, False)                  # tjänsten svarar inte: byt direkt
    assert r.returncode == 1 and "gammal är tillbaka" in r.stdout
    assert os.readlink(versions / "aktuell") == "versioner/gammal" and not (versions / "forra").exists()
