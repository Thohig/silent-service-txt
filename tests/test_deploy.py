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
    for name in ("installera.sh", "k114-deploy", "k114-byt", "k114-admin"):
        subprocess.run(["sh", "-n", str(DEPLOY / name)], check=True)


def test_the_admin_tool_runs_as_the_services_user_in_its_state_directory():
    """k114-admin (planens A2) får tjänstens dynamiska användare (tjänsten heter k114 och har ingen egen User=) och
    samma StateDirectory, så att det når lobbyns admin.sock och loggen; installera.sh lägger det i /usr/local/bin."""
    service = (DEPLOY / "k114.service").read_text()
    tool = (DEPLOY / "k114-admin").read_text()
    assert "DynamicUser=yes" in service and "StateDirectory=k114" in service and "\nUser=" not in service
    for prop in ("DynamicUser=yes", "User=k114", "StateDirectory=k114", "UMask=0077"):
        assert f"-p {prop}" in tool
    assert "-m server.admin" in tool and "systemd-run" in tool and "id -u" in tool
    assert "install -m 755 k114-admin /usr/local/bin/k114-admin" in (DEPLOY / "installera.sh").read_text()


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
    byt.write_text(f"#!/bin/sh\necho \"väntar: $(cut -d' ' -f1 {d}/utlagg/nasta), låtsat\" > {d}/lage\n")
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
    assert "mottagen" in r.stdout and "väntar:" in r.stdout
    vid, nr = (d / "utlagg" / "nasta").read_text().split()
    assert nr.isdigit()
    assert len(vid) == 12 and (d / "utlagg" / "versioner" / vid / "server" / "app.py").exists()
    os.symlink(d / "utlagg" / "versioner" / vid, d / "aktuell")     # som om bytet gjorts
    r = _deploy(e, pkg)
    assert "oförändrad" in r.stdout
    assert not [p for p in d.iterdir() if p.name not in ("utlagg", "aktuell", "lage")]   # inget utanför utlagg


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
    assert not (d / "utlagg" / "nasta").exists() and not list(d.glob("utlagg/versioner/*"))
    assert not list(d.glob("utlagg/inkommande*"))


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
    sysctl.write_text(f"#!/bin/sh\ncase \"$(readlink {d}/aktuell)\" in */{NY}) {up} ;; "
                      f"*) echo '{{\"alla_rum\": 0}}' > {halsa} ;; esac\n")
    sysctl.chmod(0o755)
    e = dict(os.environ, K114_DIR=str(d), K114_HALSA=f"file://{halsa}", K114_SYSTEMCTL=str(sysctl))
    return subprocess.run(["sh", str(DEPLOY / "k114-byt")], env=e, capture_output=True, text=True)


OLD, NY = "0123456789ab", "abcdef012345"


@pytest.fixture
def versions(tmp_path):
    d = tmp_path / "opt"
    for v in (OLD, NY):
        py = d / "utlagg" / "versioner" / v / ".venv" / "bin" / "python"
        py.parent.mkdir(parents=True)
        py.write_text("")
        py.chmod(0o755)
    os.symlink(d / "utlagg" / "versioner" / OLD, d / "aktuell")
    (d / "utlagg" / "nasta").write_text(NY + " 1\n")
    return d


def _points(d, name):
    return Path(os.readlink(d / name)).name


def test_byt_waits_while_any_room_is_left(tmp_path, versions):
    r = _byt(tmp_path, versions, '{"rum": 0, "spelare": 0, "alla_rum": 1}', True)
    assert r.returncode == 0 and "väntar" in r.stdout
    assert _points(versions, "aktuell") == OLD


def test_byt_switches_when_no_room_is_left(tmp_path, versions):
    r = _byt(tmp_path, versions, '{"rum": 0, "spelare": 0, "alla_rum": 0}', True)
    assert r.returncode == 0 and f"utlagd: {NY}" in r.stdout
    assert _points(versions, "aktuell") == NY and _points(versions, "forra") == OLD
    assert _byt(tmp_path, versions, '{"alla_rum": 0}', True).stdout == ""      # redan utlagd: inget händer


@pytest.mark.slow
def test_byt_puts_the_old_version_back_when_the_new_does_not_answer(tmp_path, versions):
    r = _byt(tmp_path, versions, None, False)                  # tjänsten svarar inte: byt direkt
    assert r.returncode == 1 and f"{OLD} är tillbaka" in r.stdout
    assert _points(versions, "aktuell") == OLD and not (versions / "forra").exists()
    assert _byt(tmp_path, versions, '{"alla_rum": 0}', False).stdout == ""     # prövas inte igen varje minut
    (versions / "utlagg" / "nasta").write_text(NY + " 2\n")                    # en ny utläggning prövar igen
    r = _byt(tmp_path, versions, '{"alla_rum": 0}', True)
    assert f"utlagd: {NY}" in r.stdout and _points(versions, "aktuell") == NY


def test_a_version_taken_back_by_hand_stays(tmp_path, versions):
    """Stegen i docs/SERVER.md, Att backa en utläggning: utan `misslyckad` byter timern fram igen inom en minut."""
    os.symlink(os.readlink(versions / "aktuell"), versions / "forra")
    os.symlink(versions / "utlagg" / "versioner" / NY, tmp_path / "l")
    os.replace(tmp_path / "l", versions / "aktuell")
    subprocess.run(["sh", "-ec", 'ln -sfn "$(readlink forra)" aktuell; head -n 1 utlagg/nasta > misslyckad'], cwd=versions, check=True)
    assert _byt(tmp_path, versions, '{"alla_rum": 0}', True).stdout == "" and _points(versions, "aktuell") == OLD
    (versions / "misslyckad").unlink()
    _byt(tmp_path, versions, '{"alla_rum": 0}', True)
    assert _points(versions, "aktuell") == NY


@pytest.mark.parametrize("nasta", ["../../etc 1\n", "abcdef01234 1\n", "ABCDEF012345 1\n", "0123456789abX 1",
                                   "abcdef012345\n", "abcdef012345 x\n", "abcdef012345 1 2\n"])
def test_byt_takes_only_an_id_from_the_deploy_user(tmp_path, versions, nasta):
    (versions / "utlagg" / "nasta").write_text(nasta)
    r = _byt(tmp_path, versions, '{"alla_rum": 0}', True)
    assert r.returncode == 1 and "inget id" in r.stdout and _points(versions, "aktuell") == OLD


def test_byt_follows_no_link_and_writes_nothing_under_utlagg(tmp_path, versions):
    target = tmp_path / "hemlig"
    target.write_text("abcdef012345 1\n")
    (versions / "utlagg" / "nasta").unlink()
    os.symlink(target, versions / "utlagg" / "nasta")
    assert _byt(tmp_path, versions, '{"alla_rum": 0}', True).stdout == ""         # en länk läses inte
    (versions / "utlagg" / "nasta").unlink()
    (versions / "utlagg" / "nasta").write_text(NY + " 1\n")
    os.symlink(target, versions / "lage")                                         # läget skrivs inte genom en länk
    _byt(tmp_path, versions, '{"rum": 0, "alla_rum": 2, "x": "a\\nb"}', True)
    assert target.read_text() == "abcdef012345 1\n" and not (versions / "lage").is_symlink()
    assert "\n" not in (versions / "lage").read_text().rstrip("\n")


def test_the_steps_with_a_pipe_fail_when_the_server_does():
    """`ssh … | tee` utan pipefail gav tees 0: ett fel i k114-deploy blev grönt och sidan publicerades."""
    text = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    server = text.split("\n  server:\n", 1)[1].split("\n  deploy:\n", 1)[0]
    steps = server.split("\n      - ")[1:]
    piped = [st for st in steps if "| tee" in st or "| grep" in st]
    assert piped
    for st in piped:
        assert "\n        shell: bash" in st, st.splitlines()[0]


@pytest.fixture
def chain(tmp_path, env):
    """k114-deploy med den riktiga k114-byt bakom: låtsad hälsa (en fil) och systemctl som kommer upp med
    versionen, utom de som står i `trasiga`."""
    e, d = env
    halsa = tmp_path / "halsa.json"
    trasiga = tmp_path / "trasiga"
    trasiga.write_text("")
    sysctl = tmp_path / "systemctl"
    sysctl.write_text(f"""#!/bin/sh
v=$(basename "$(readlink {d}/aktuell)")
if [ -n "$v" ] && ! grep -qx "$v" {trasiga}; then echo '{{"rum": 0, "spelare": 0, "alla_rum": 0}}' > {halsa}
else rm -f {halsa}; fi
""")
    sysctl.chmod(0o755)
    byt = f"sh {DEPLOY / 'k114-byt'}"
    e = dict(e, K114_BYT=byt, K114_HALSA=f"file://{halsa}", K114_SYSTEMCTL=str(sysctl))
    return e, d, trasiga, halsa


def _pkg(tmp_path, n):
    """Paket n, byggt en gång (gzip har tiden i huvudet: ett nytt bygge vore ett nytt id)."""
    path = tmp_path / f"p{n}.tgz"
    return path if path.exists() else _tgz(path, {**GOOD, "server/app.py": f"# {n}\n".encode()})


@pytest.mark.slow
def test_deploy_and_byt_together(tmp_path, chain):
    e, d, trasiga, halsa = chain
    r = _deploy(e, _pkg(tmp_path, 1))                                  # första: ingen aktuell, tjänsten nere
    assert r.returncode == 0 and "utlagd" in r.stdout, r.stderr
    first = _points(d, "aktuell")
    halsa.write_text('{"rum": 1, "spelare": 2, "alla_rum": 1}')        # ett rum: nästa väntar
    r = _deploy(e, _pkg(tmp_path, 2))
    second = (d / "utlagg" / "nasta").read_text().split()[0]
    assert r.returncode == 0 and f"väntar: {second}" in r.stdout and _points(d, "aktuell") == first
    halsa.write_text('{"rum": 0, "spelare": 0, "alla_rum": 0}')
    trasiga.write_text(second + "\n")                                 # den nya startar inte
    r = _deploy(e, _pkg(tmp_path, 2))
    assert r.returncode == 1 and f"fel: {second}" in r.stderr and _points(d, "aktuell") == first
    trasiga.write_text("")                                             # samma paket igen, nu går det
    r = _deploy(e, _pkg(tmp_path, 2))
    assert r.returncode == 0 and f"utlagd: {second}" in r.stdout and _points(d, "forra") == first
    for n in (3, 4):
        assert _deploy(e, _pkg(tmp_path, n)).returncode == 0
    kept = {p.name for p in (d / "utlagg" / "versioner").iterdir()}
    # den som går och den förra finns; rensningen (före bytet) har sparat högst en till, och ingen .ny är kvar
    assert {_points(d, "aktuell"), _points(d, "forra")} <= kept and len(kept) <= 3
    assert not any(k.endswith(".ny") for k in kept)
    assert {p.name for p in d.iterdir()} <= {"utlagg", "aktuell", "forra", "lage", "misslyckad", "lage.tmp"}
