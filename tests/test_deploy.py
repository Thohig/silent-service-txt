"""Utläggningen av flerspelets server (`deploy/`, docs/SERVER.md § 5): paketet, kontrollerna i k114-deploy och
bytet i k114-byt, med uv och systemctl utbytta mot låtsade (inget nät, ingen server)."""
from __future__ import annotations

import io
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
sys.path.insert(0, str(DEPLOY))
import packa  # noqa: E402


def test_the_scripts_are_valid_sh():
    for name in ("installera.sh", "k114-deploy", "k114-byt", "k114-gemensamt", "k114-backa", "k114-admin", "prova.sh"):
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
    assert "lagg 755 k114-admin /usr/local/bin/k114-admin" in (DEPLOY / "installera.sh").read_text()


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


GOOD = {"pyproject.toml": b"", "uv.lock": b"", ".python-version": b"%d.%d\n" % sys.version_info[:2], "server/__main__.py": b"",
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


def test_deploy_asks_for_the_packages_python_and_takes_no_other(env, tmp_path):
    """`UV_NO_CONFIG` gör att uv inte läser `.python-version`: utan `--python` togs den nyaste (3.15 i stället för 3.12, Linuxprovet av ST4)."""
    e, d = env
    uv = Path(e["K114_UV"])
    uv.write_text(uv.read_text() + f'echo "$@" > {tmp_path}/uv-anrop\n')
    here = f"{sys.version_info[0]}.{sys.version_info[1]}"
    r = _deploy(e, _tgz(tmp_path / "ok.tgz", {**GOOD, ".python-version": f"{here}\n".encode()}))
    assert r.returncode == 0 and f"--python {here}" in (tmp_path / "uv-anrop").read_text(), r.stderr
    for wrong, why in ((b"3.99\n", "fel Python, inte 3.99"), (b"--help\n", "ingen Pythonversion"), (b"", "ingen Pythonversion")):
        r = _deploy(e, _tgz(tmp_path / "fel.tgz", {**GOOD, ".python-version": wrong}))
        assert r.returncode == 1 and why in r.stderr
        assert len(list(d.glob("utlagg/versioner/*"))) == 1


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
    sysctl.write_text(f"#!/bin/sh\n[ $1 = restart ] || {{ [ $1 = stop ] && rm -f {halsa}; exit 0; }}\ncase \"$(readlink {d}/aktuell)\" in */{NY}) {up} ;; "
                      f"*) echo '{{\"alla_rum\": 0}}' > {halsa} ;; esac\n")
    sysctl.chmod(0o755)
    e = dict(os.environ, K114_DIR=str(d), K114_DATA=str(tmp_path / "data"), K114_HALSA=f"file://{halsa}", K114_SYSTEMCTL=str(sysctl))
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
[ $1 = restart ] || {{ [ $1 = stop ] && rm -f {halsa}; exit 0; }}
v=$(basename "$(readlink {d}/aktuell)")
if [ -n "$v" ] && ! grep -qx "$v" {trasiga}; then echo '{{"rum": 0, "spelare": 0, "alla_rum": 0}}' > {halsa}
else rm -f {halsa}; fi
""")
    sysctl.chmod(0o755)
    byt = f"sh {DEPLOY / 'k114-byt'}"
    e = dict(e, K114_BYT=byt, K114_DATA=str(tmp_path / "data"), K114_HALSA=f"file://{halsa}", K114_SYSTEMCTL=str(sysctl))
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
    assert {p.name for p in d.iterdir()} <= {"utlagg", "aktuell", "forra", "lage", "misslyckad", "las"}


# ---------------------------------------------------------------------- kopian av världen och backningen (ST4)
WORLD = {"omraden/barents.json.gz": "gammalt hav", "omraden/barents.lage.json": "{}", "overfarter.json": "båtar på väg",
         "varldslaget.json": "dag 3", "hemkallade.json": "[]"}
STAYS = {"logg/lobby.jsonl": "logg", "salt": "salt", "sparrar.json": "spärrar", "lobby.lock": "",
         "omraden/kopior/barents-20261224-120000-000.json.gz": "kopia", "omraden/arkiv/x.json.gz": "arkiv",
         "omraden/fel/f.json.gz": "fel", "fore-varlden/omraden/a.json.gz": "före"}


def _write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


def _world(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}


class Server:
    """Servern efter versions: en datamapp, en systemctl som skriver vad den gjort och en tjänst som går eller inte."""

    def __init__(self, tmp: Path, d: Path):
        self.tmp, self.d, self.data = tmp, d, tmp / "data"
        self.health, self.calls, self.broken = tmp / "halsa.json", tmp / "anrop", tmp / "trasiga"
        self.bin = tmp / "egna"
        self.bin.mkdir()
        self.broken.write_text("")
        self.calls.write_text("")
        _write(self.data, WORLD | STAYS)
        self.up()
        ctl = tmp / "systemctl"
        ctl.write_text(f"""#!/bin/sh
echo "$1" >> {self.calls}
case "$1" in
  stop) [ ! -e {tmp}/stoppar-inte ] || exit 1; rm -f {self.health} ;;
  restart) [ ! -e {d}/flyttar ] || exit 0                                       # ConditionPathExists i k114.service
    v=$(basename "$(readlink {d}/aktuell)")
    if [ -e {tmp}/skriver ] && [ "$v" = {NY} ]; then echo "nytt format" > {self.data}/varldslaget.json; fi
    if grep -qx "$v" {self.broken}; then rm -f {self.health}; else echo '{{"alla_rum": 0}}' > {self.health}; fi ;;
esac
""")
        ctl.chmod(0o755)
        self.env = dict(os.environ, K114_DIR=str(d), K114_DATA=str(self.data), K114_HALSA=f"file://{self.health}",
                        K114_SYSTEMCTL=str(ctl), COPYFILE_DISABLE="1", PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}")

    def up(self) -> None:
        self.health.write_text('{"alla_rum": 0}')

    def fake(self, name: str, body: str) -> None:
        """Ett eget `name` före det riktiga ($RIKTIG) i PATH."""
        (self.bin / name).write_text(f"#!/bin/sh\nRIKTIG={shutil.which(name)}\n{body}\n")
        (self.bin / name).chmod(0o755)

    def run(self, script: str, *args: str):
        return subprocess.run(["sh", str(DEPLOY / script), *args], env=self.env, capture_output=True, text=True)

    def copies(self) -> list[str]:
        return sorted(p.name for p in (self.d / "kopior").iterdir()) if (self.d / "kopior").exists() else []

    def assert_old_runs(self, why: str, files: dict[str, str] | None = None) -> None:
        assert why in (self.d / "lage").read_text()
        assert self.health.exists() and _points(self.d, "aktuell") == OLD
        assert not (self.d / "byter").exists() and not any(c.startswith(".") for c in self.copies())
        assert _world(self.data) == (files if files is not None else WORLD | STAYS)


@pytest.fixture
def server(tmp_path, versions):
    return Server(tmp_path, versions)


def _members(path: Path) -> dict[str, str]:
    with tarfile.open(path) as t:
        return {m.name.removeprefix("./"): t.extractfile(m).read().decode() for m in t.getmembers()}


def test_the_switch_copies_the_world_while_the_service_is_stopped(server):
    server.fake("tar", f'echo "tar" >> {server.calls}\nexec "$RIKTIG" "$@"')
    os.symlink("/etc/passwd", server.data / "omraden" / "lank.json")               # tjänstens mapp: länkar följs inte
    r = server.run("k114-byt")
    assert r.returncode == 0, r.stderr
    (name,) = server.copies()
    assert re.fullmatch(rf"\d{{8}}-\d{{6}}-{OLD}\.tar", name) and f"utlagd: {NY} (kopia av världen: {name})" in r.stdout
    assert server.calls.read_text().split() == ["stop", "tar", "tar", "reset-failed", "restart"]
    assert _members(server.d / "kopior" / name) == WORLD                          # inte loggen, saltet eller äldre text
    assert (server.d / "kopior").stat().st_mode & 0o777 == 0o700
    assert (server.d / "kopior" / name).stat().st_mode & 0o777 == 0o600
    assert not (server.d / "byter").exists() and not (server.d / "misslyckad").exists()


@pytest.mark.slow
@pytest.mark.parametrize("tar,why", [
    ("echo halv > {d}/kopior/.ny.tar; exit 2", "packningen misslyckades (full disk?)"),
    ('case "$*" in *-cf*) "$RIKTIG" "$@"; head -c 700 {d}/kopior/.ny.tar > {d}/x; mv {d}/x {d}/kopior/.ny.tar ;; '
     '*) exec "$RIKTIG" "$@" ;; esac', "läsa tillbaka"),
    ("exec sleep 60", "tog mer än 45 s"),
])
def test_a_copy_that_fails_leaves_the_old_version_running(server, tar, why, tmp_path):
    """Full disk, en halv kopia och en packning som hänger: tjänsten går, skälet i läget, den gamla kopian orörd."""
    old = server.d / "kopior" / f"20261224-120000-{OLD}.tar"
    _write(server.d, {f"kopior/{old.name}": "hel"})
    server.fake("tar", tar.replace("{d}", str(server.d)))
    if "sleep" in tar:                                                            # gränsen 45 s är för lång för ett prov
        server.fake("timeout", 'case "$*" in *" 45 tar "*) shift 4; set -- 1 "$@" ;; esac; exec "$RIKTIG" "$@"')
    r = server.run("k114-byt")
    assert r.returncode == 1 and why in r.stdout and f"{OLD} är tillbaka" in r.stdout
    server.assert_old_runs(f"fel: {NY} byttes inte, kopian av världen")
    assert server.copies() == [old.name] and old.read_text() == "hel"
    server.calls.write_text("")
    assert server.run("k114-byt").stdout == "" and server.calls.read_text() == ""  # tjänsten stoppas inte varje minut
    (server.bin / "tar").unlink()
    (server.d / "utlagg" / "nasta").write_text(NY + " 2\n")                       # nästa utläggning prövar igen
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout


@pytest.mark.slow
def test_nothing_is_stopped_when_the_way_back_cannot_be_written(server):
    server.d.chmod(0o555)
    try:
        r = server.run("k114-byt")
        if os.geteuid() == 0:
            pytest.skip("root skriver ändå")
        assert r.returncode != 0 and "stop" not in server.calls.read_text() and server.health.exists()
    finally:
        server.d.chmod(0o755)


@pytest.mark.slow
def test_a_service_that_cannot_be_stopped_is_not_switched(server, tmp_path):
    (tmp_path / "stoppar-inte").write_text("")
    assert "gick inte att stoppa" in server.run("k114-byt").stdout
    server.assert_old_runs("byttes inte")
    assert server.copies() == []


@pytest.mark.slow
@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGKILL])
def test_a_switch_that_is_killed_ends_with_a_running_service(server, sig, tmp_path):
    """SIGTERM är systemds tidsgräns: skriptet startar den förra själv. Efter SIGKILL (eller strömavbrott) gör nästa minut det."""
    server.fake("tar", f"touch {tmp_path}/packar; exec sleep 30")
    p = subprocess.Popen(["sh", str(DEPLOY / "k114-byt")], env=server.env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(200):
        if (tmp_path / "packar").exists():
            break
        time.sleep(0.05)
    os.killpg(p.pid, sig)
    p.wait(20)
    if sig == signal.SIGKILL:
        assert not server.health.exists()
        assert server.run("k114-byt").returncode == 1
    server.assert_old_runs("avbröts mitt i bytet")


@pytest.mark.slow
def test_a_killed_switch_does_not_touch_a_service_that_runs(server):
    """Efter en omstart av datorn kan den nya versionen redan gå, med kaptener inne: den får vara."""
    v = server.d / "utlagg" / "versioner"
    _write(server.d, {"byter": f"{NY} 1\n{v / OLD}\n\n", "misslyckad": f"{NY} 1\n"})
    os.symlink(v / NY, server.tmp / "l")
    os.replace(server.tmp / "l", server.d / "aktuell")
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout
    assert server.calls.read_text() == "" and not (server.d / "byter").exists() and _points(server.d, "aktuell") == NY


@pytest.mark.slow
def test_an_old_version_that_does_not_come_back_is_said(server):
    server.broken.write_text(f"{NY}\n{OLD}\n")
    assert f"{OLD} är tillbaka men svarar inte" in server.run("k114-byt").stdout
    assert len(server.copies()) == 1                                              # den nya kan ha skrivit: kopian står kvar


@pytest.mark.slow
def test_three_copies_one_per_version_and_none_older_than_the_players_text_may_be(server):
    ids = [c * 12 for c in "1234"]
    names = [f"2026122{n}-120000-{v}.tar" for n, v in enumerate([ids[0], ids[1], ids[2], ids[2]])]
    _write(server.d, {f"kopior/{n}": "x" for n in names} | {f"kopior/20261225-000000-{ids[3]}.tar": "x"})
    old = server.d / "kopior" / f"20261225-000000-{ids[3]}.tar"
    for days, there in ((14.5, True), (15.5, False)):
        os.utime(old, (time.time() - days * 86400,) * 2)
        if sys.platform == "darwin" and there:                                     # find rundar uppåt där: ett dygn tidigare
            continue
        (server.d / "misslyckad").write_text(NY + " 1\n")                         # inget byte: gallringen går ändå varje minut
        server.run("k114-byt")
        assert old.exists() is there
    (server.d / "misslyckad").unlink()
    server.run("k114-byt")
    left = server.copies()
    assert left[:2] == [names[1], names[3]] and len(left) == 3 and left[2].endswith(f"{OLD}.tar")


def _play_on(server) -> dict[str, str]:
    """Bytet gjort, och den nya versionen har skrivit i världen."""
    assert server.run("k114-byt").returncode == 0
    new = {"omraden/barents.json.gz": "nytt format", "overfarter.json": "tomt", "omraden/kara.json.gz": "nytt hav",
           "logg/lobby.jsonl": "logg och mer", "sparrar.json": "en ny spärr",
           "omraden/kopior/barents-20261225-120000-000.json.gz": "ny kopia"}
    _write(server.data, new)
    later = time.time() + 5
    for f in ("barents", "kara"):
        os.utime(server.data / "omraden" / f"{f}.json.gz", (later, later))
    return _world(server.data)


@pytest.mark.slow
def test_backa_shows_what_is_lost_and_does_nothing_without_ja(server):
    now = _play_on(server)
    server.calls.write_text("")
    r = server.run("k114-backa")
    assert r.returncode == 2 and "Inget är gjort" in r.stdout and "--ja" in r.stdout
    assert f"Går nu:      {NY}" in r.stdout and f"Backar till: {OLD}, med världen från 20" in r.stdout
    assert "Försvinner" in r.stdout and "sparats sedan dess: barents kara" in r.stdout
    assert server.calls.read_text() == "" and _world(server.data) == now and _points(server.d, "aktuell") == NY
    assert server.run("k114-backa", "ja").returncode == 1 and server.run("k114-backa", "--ja", "x").returncode == 1


def test_backa_puts_the_version_and_its_world_back(server):
    now = _play_on(server)
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 0, r.stdout + r.stderr
    kept = {k: v for k, v in now.items() if k.startswith(("logg/", "omraden/kopior/")) or k == "sparrar.json"}
    assert _world(server.data) == WORLD | STAYS | kept                            # havet som tillkom är borta, loggen står kvar
    assert _points(server.d, "aktuell") == OLD and server.health.exists() and f"backad: {OLD}" in r.stdout
    assert not (server.d / "backar").exists() and not (server.d / "backning").exists()
    mine = next(c for c in server.copies() if NY in c)                            # det som gick finns som en egen kopia
    assert _members(server.d / "kopior" / mine)["omraden/barents.json.gz"] == "nytt format"
    assert server.run("k114-byt").stdout == "" and _points(server.d, "aktuell") == OLD     # timern byter inte fram igen
    assert "ingen förra version" in server.run("k114-backa", "--ja").stderr
    (server.d / "utlagg" / "nasta").write_text(NY + " 2\n")
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout


@pytest.mark.slow
def test_a_sea_opened_first_after_the_copy_does_not_come_back_from_its_own_copies(server):
    """Servern öppnar ett hav utan fil ur dess säkerhetskopior (`sparande.Store.candidates`): båten där hade också funnits i havet
    den kom från."""
    now = _play_on(server)
    kopior = server.data / "omraden" / "kopior"
    _write(kopior, {"kara-20261225-120000-000.json.gz": "ny", "kara-20261225-130000-000.json.gz": "ny",
                    "norska-20261220-120000-000.json.gz": "gammal, utan fil", "kara.txt": "något annat"})
    os.utime(kopior / "norska-20261220-120000-000.json.gz", (time.time() - 5 * 86400,) * 2)
    for f in ("kara-20261225-120000-000.json.gz", "kara-20261225-130000-000.json.gz", "kara.txt",
              "barents-20261225-120000-000.json.gz"):
        os.utime(kopior / f, (time.time() + 5,) * 2)
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "omraden/kara.json.gz" in now and not (server.data / "omraden" / "kara.json.gz").exists()
    assert sorted(p.name for p in kopior.iterdir()) == ["barents-20261224-120000-000.json.gz", "barents-20261225-120000-000.json.gz",
                                                        "kara.txt", "norska-20261220-120000-000.json.gz"]


@pytest.mark.slow
@pytest.mark.parametrize("name,body,why", [
    ("tar", 'case "$*" in *-xpf*) "$RIKTIG" "$@"; exit 2 ;; esac; exec "$RIKTIG" "$@"', "packa upp"),
    ("tar", 'case "$*" in *-cf*) exit 2 ;; esac; exec "$RIKTIG" "$@"', "kunde inte packas"),
    ("rm", 'case "$*" in *data/*overfarter*) [ -e {d}/en ] || { touch {d}/en; exit 1; } ;; esac; exec "$RIKTIG" "$@"', "flytta"),
    ("mv", 'case "$*" in *backning/ny/*varldslaget*) [ -e {d}/en ] || { touch {d}/en; exit 1; } ;; esac; exec "$RIKTIG" "$@"', "flytta"),
    ("mv", 'case "$*" in *aktuell.ny*) [ -e {d}/en ] || { touch {d}/en; exit 1; } ;; esac; exec "$RIKTIG" "$@"', None),
])
def test_a_rollback_that_fails_puts_everything_back(server, name, body, why):
    now = _play_on(server)
    server.fake(name, body.replace("{d}", str(server.tmp)))
    r = server.run("k114-backa", "--ja")
    if why is None:                                                               # flaggan för det andra systemet tog vid
        assert r.returncode == (0 if sys.platform == "darwin" else 1)
        if r.returncode == 0:
            return
        why = "byta"
    assert r.returncode == 1 and why in r.stdout and f"{NY} går som förut" in r.stdout, r.stdout + r.stderr
    assert _world(server.data) == now and _points(server.d, "aktuell") == NY and server.health.exists()
    assert not (server.d / "backar").exists() and not (server.d / "backning").exists()
    assert not (server.d / "misslyckad").exists() and len([c for c in server.copies() if OLD in c]) == 1


@pytest.mark.slow
def test_a_rollback_to_a_version_that_does_not_start_puts_everything_back(server):
    now = _play_on(server)
    server.broken.write_text(OLD + "\n")
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and f"{OLD} svarade inte; {NY} går som förut" in r.stdout
    assert _world(server.data) == now and _points(server.d, "aktuell") == NY and not (server.d / "backning").exists()


@pytest.mark.slow
@pytest.mark.parametrize("cmd,at", [("rm", "*data/*overfarter*"), ("mv", "*backning/ny/*overfarter*")])
def test_a_rollback_that_is_killed_is_put_back_by_the_timer(server, cmd, at):
    now = _play_on(server)
    server.fake(cmd, f'"$RIKTIG" "$@" || exit; case "$*" in {at}) kill -9 0 ;; esac')
    p = subprocess.Popen(["sh", str(DEPLOY / "k114-backa"), "--ja"], env=server.env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert p.wait(30) == -signal.SIGKILL and not server.health.exists() and _world(server.data) != now
    assert (server.d / "flyttar").exists()                                        # datorn startar om: systemd startar inte tjänsten
    (server.bin / cmd).unlink()
    assert "avbröts" in server.run("k114-backa", "--ja").stderr                   # inte en gång till ovanpå
    assert "backningen avbröts" in server.run("k114-byt").stdout
    assert _world(server.data) == now and _points(server.d, "aktuell") == NY and server.health.exists()
    assert not any((server.d / f).exists() for f in ("backar", "backning", "flyttar"))


@pytest.mark.slow
def test_the_rollback_follows_nothing_planted_in_the_services_folder(server, tmp_path):
    """Datamappen är tjänstens och kan ha fått vad som helst; skripten går som root, utanför tjänstens lås."""
    now = _play_on(server)
    etc = tmp_path / "etc"
    _write(etc, {"passwd": "root", "ssh/key": "nyckel"})
    before = _world(etc)
    os.symlink(etc, server.data / ".backa-efter")                                 # en länk med ett namn som skripten använt
    os.symlink(etc, server.data / "omraden" / "u")                                # en undermapp som är en länk
    _write(server.data, {".backa-ny/overfarter.json": "URGAMMAL", "omraden/a\n--checkpoint-action=exec=x": "flagga"})
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 0, r.stdout + r.stderr
    assert _world(etc) == before and _points(server.d, "aktuell") == OLD
    assert (server.data / "overfarter.json").read_text() == WORLD["overfarter.json"]
    mine = next(c for c in server.copies() if NY in c)
    assert set(_members(server.d / "kopior" / mine)) == {k for k in now if k.count("/") == k.startswith("omraden/") and k not in STAYS}


@pytest.mark.slow
@pytest.mark.parametrize("name", ["overfarter.json", "omraden/barents.json.gz"])
def test_a_link_where_a_file_goes_is_removed_and_not_followed(server, name, tmp_path):
    """mv till en länk till en mapp hade lagt filen i mappen den pekar på. Länken hindrar inte heller backningen."""
    _play_on(server)
    _write(tmp_path / "etc", {"passwd": "root"})
    (server.data / name).unlink()
    os.symlink(tmp_path / "etc", server.data / name)
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 0, r.stdout + r.stderr
    assert _world(tmp_path / "etc") == {"passwd": "root"}
    assert not (server.data / name).is_symlink() and (server.data / name).read_text() == WORLD[name]


def test_a_linked_folder_of_seas_is_neither_switched_nor_rolled_back(server, tmp_path):
    os.rename(server.data / "omraden", tmp_path / "annan")
    os.symlink(tmp_path / "annan", server.data / "omraden")
    r = server.run("k114-byt")
    assert r.returncode == 1 and "inte som den ska" in r.stdout and _points(server.d, "aktuell") == OLD and server.health.exists()


@pytest.mark.slow
@pytest.mark.parametrize("before", [True, False])
def test_a_rollback_killed_at_the_end_stays_done(server, before):
    """Den förra versionen svarar och går: nästa minut städar bara, och startar inte den nya på den gamla världen."""
    _play_on(server)
    mark = server.d / "backar"
    die = "kill -9 0" if before else '"$RIKTIG" "$@"; kill -9 0'                  # just före eller efter att backar tas bort
    server.fake("rm", f'case "$*" in *{mark}) {die} ;; esac; exec "$RIKTIG" "$@"')
    p = subprocess.Popen(["sh", str(DEPLOY / "k114-backa"), "--ja"], env=server.env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert p.wait(30) == -signal.SIGKILL and mark.exists() is before
    (server.bin / "rm").unlink()
    server.calls.write_text("")
    r = server.run("k114-byt")
    assert r.returncode == 0 and f"backad: {OLD}" in (server.d / "lage").read_text() and server.calls.read_text() == ""
    assert _points(server.d, "aktuell") == OLD and _world(server.data)["omraden/barents.json.gz"] == "gammalt hav"
    assert not mark.exists() and not (server.d / "backning").exists()


@pytest.mark.slow
def test_a_world_that_cannot_be_put_back_keeps_the_service_down_until_it_can(server):
    now = _play_on(server)
    server.fake("mv", 'case "$*" in *backning/ny/*) exit 1 ;; esac; exec "$RIKTIG" "$@"')
    server.calls.write_text("")
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and "är inte tillbaka: filerna gick inte att flytta" in r.stdout and "som förut" not in r.stdout
    assert server.run("k114-byt").returncode == 1
    assert "restart" not in server.calls.read_text() and not server.health.exists()
    assert (server.d / "flyttar").exists()
    (server.bin / "mv").unlink()
    assert f"{NY} går som förut" in server.run("k114-byt").stdout
    assert _world(server.data) == now and server.health.exists() and not (server.d / "backar").exists()


@pytest.mark.slow
def test_a_new_version_that_did_not_answer_leaves_nothing_in_the_world(server):
    """Den nya hann skriva i världen innan den föll: den förra får sin egen värld, och nästa bytes kopia är lika ren."""
    server.broken.write_text(NY + "\n")
    (server.tmp / "skriver").write_text("")
    r = server.run("k114-byt")
    assert r.returncode == 1 and f"{NY} svarade inte; {OLD} är tillbaka, med världen från före bytet" in r.stdout
    server.assert_old_runs("svarade inte")
    server.broken.write_text("")
    (server.d / "utlagg" / "nasta").write_text(NY + " 2\n")
    assert server.run("k114-byt").returncode == 0 and "nytt format" in (server.data / "varldslaget.json").read_text()
    assert server.run("k114-backa", "--ja").returncode == 0 and _world(server.data) == WORLD | STAYS


@pytest.mark.slow
def test_a_failed_switch_whose_world_cannot_be_put_back_tries_again(server):
    server.broken.write_text(NY + "\n")
    (server.tmp / "skriver").write_text("")
    server.fake("mv", 'case "$*" in *backning/ny/*) exit 1 ;; esac; exec "$RIKTIG" "$@"')
    r = server.run("k114-byt")
    assert r.returncode == 1 and "världen från före bytet är inte tillbaka" in r.stdout
    assert not server.health.exists() and (server.d / "flyttar").exists() and (server.d / "byter").exists()
    (server.bin / "mv").unlink()
    server.run("k114-byt")
    server.assert_old_runs(f"{OLD} är tillbaka, med världen från före bytet")
    assert not (server.d / "flyttar").exists()


@pytest.mark.slow
@pytest.mark.parametrize("name", ["backar", "byter"])
@pytest.mark.parametrize("text", ["", "abc"])
def test_an_unreadable_note_after_a_power_cut_leaves_the_service_alone(server, name, text):
    (server.d / name).write_text(text)
    (server.d / "misslyckad").write_text(NY + " 1\n")
    assert "tjänsten rörs inte" in server.run("k114-byt").stdout
    assert server.calls.read_text() == "" and server.health.exists() and _points(server.d, "aktuell") == OLD
    assert not (server.d / name).exists() and server.run("k114-byt").stdout == ""


@pytest.mark.slow
@pytest.mark.parametrize("moved", [True, False])
def test_a_rollback_cut_by_a_reboot_keeps_what_was_played_since(server, moved):
    """Datorn startade om, och systemd startade tjänsten på en hel värld: den rörs inte, vilken version det än är."""
    _play_on(server)
    v = server.d / "utlagg" / "versioner"
    (copy,) = server.copies()
    _write(server.d, {"backar": f"{v / NY}\n\n{copy if moved else ''}\n", "misslyckad": f"{NY} 1\n"})
    if moved:
        os.symlink(v / OLD, server.tmp / "l")
        os.replace(server.tmp / "l", server.d / "aktuell")
    _write(server.data, {"overfarter.json": "spelat efter omstarten"})
    now = _world(server.data)
    server.calls.write_text("")
    out = server.run("k114-byt").stdout
    assert (f"backad: {OLD}" if moved else f"{NY} går som förut") in out
    assert server.calls.read_text() == "" and _world(server.data) == now and not (server.d / "backar").exists()


@pytest.mark.slow
def test_no_file_is_moved_while_the_service_cannot_be_stopped(server, tmp_path):
    """Ett avbrutet ångrande med tjänsten hängd: inget flyttas, backar står kvar, och nästa minut försöker igen."""
    now = _play_on(server)
    server.fake("mv", '"$RIKTIG" "$@" || exit; case "$*" in *backning/ny/*overfarter*) kill -9 0 ;; esac')
    subprocess.Popen(["sh", str(DEPLOY / "k114-backa"), "--ja"], env=server.env, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait(30)
    (server.bin / "mv").unlink()
    (tmp_path / "stoppar-inte").write_text("")
    half = _world(server.data)
    r = server.run("k114-byt")
    assert r.returncode == 1 and "tjänsten gick inte att stoppa" in r.stdout and _world(server.data) == half
    assert (server.d / "backar").exists()
    (tmp_path / "stoppar-inte").unlink()
    server.run("k114-byt")
    assert _world(server.data) == now and server.health.exists() and _points(server.d, "aktuell") == NY


@pytest.mark.slow
def test_a_rollback_with_nothing_to_save_is_refused(server):
    """Utan en kopia av det som gick finns inget att ångra till."""
    _play_on(server)
    for name in [n for n in _world(server.data) if n not in STAYS and "/kopior/" not in n]:
        (server.data / name).unlink()
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and "ingen värld att spara" in r.stdout and _points(server.d, "aktuell") == NY


@pytest.mark.slow
def test_a_huge_world_or_a_nearly_full_disk_is_not_packed(server):
    with open(server.data / "omraden" / "jatte.json", "wb") as f:                  # gles: tar hade skrivit ut hela
        f.truncate(600_000_000)
    assert "mer än 500000" in server.run("k114-byt").stdout and server.copies() == [] and server.health.exists()
    (server.data / "omraden" / "jatte.json").unlink()
    server.fake("df", "echo rubrik; echo 'disk 100 99 1 99% /'")
    (server.d / "utlagg" / "nasta").write_text(NY + " 2\n")
    assert "för lite ledigt" in server.run("k114-byt").stdout
    server.assert_old_runs("för lite ledigt")


@pytest.mark.slow
def test_backa_prints_no_names_and_no_lines_the_service_or_deploy_chose(server):
    _play_on(server)
    _write(server.data, {"omraden/x\x1b[2K\x07.json.gz": "x"})
    later = time.time() + 5
    for p in (server.data / "omraden").glob("*.gz"):
        os.utime(p, (later, later))
    (server.d / "utlagg" / "nasta").write_text("root:hemligt:1\n")
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 0 and "sedan dess: barents kara" in r.stdout and "\x1b" not in r.stdout and "\x07" not in r.stdout
    assert "hemligt" not in r.stdout + (server.d / "lage").read_text()
    assert not (server.d / "misslyckad").exists()


@pytest.mark.slow
def test_a_switch_killed_between_the_pointers_still_rolls_back_one_step(server):
    v = server.d / "utlagg" / "versioner"
    older = "9" * 12
    os.symlink(v / older, server.d / "forra")
    _write(server.d, {"byter": f"{NY} 1\n{v / OLD}\n{v / older}\n", "misslyckad": f"{NY} 1\n"})
    os.symlink(v / NY, server.tmp / "l")
    os.replace(server.tmp / "l", server.d / "aktuell")
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout and _points(server.d, "forra") == OLD


@pytest.mark.slow
def test_the_rollback_says_which_newer_version_it_stops(server):
    _play_on(server)
    assert "Väntar också" not in server.run("k114-backa").stdout
    (server.d / "utlagg" / "nasta").write_text("9" * 12 + " 5\n")
    assert f"Väntar också: {'9' * 12}" in server.run("k114-backa").stdout
    server.run("k114-backa", "--ja")
    assert f"{'9' * 12} väntade också" in (server.d / "lage").read_text()


@pytest.mark.slow
def test_backa_refuses_without_a_copy_of_that_version(server):
    _play_on(server)
    for c in (server.d / "kopior").iterdir():
        c.unlink()
    server.calls.write_text("")
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and "ingen kopia av världen" in r.stderr and server.calls.read_text() == ""


@pytest.mark.slow
def test_half_a_world_without_a_note_is_never_switched_or_packed(server):
    """Anteckningen gick inte att läsa efter ett strömavbrott medan filerna flyttades: nästa körning bytte på den halva världen."""
    _write(server.d, {"byter": "", "flyttar": ""})
    (server.data / "overfarter.json").unlink()
    server.health.unlink()
    now = _world(server.data)
    server.run("k114-byt")
    for _ in range(2):
        r = server.run("k114-byt")
        assert r.returncode == 1 and "världen är halv" in r.stdout
    assert server.calls.read_text() == "" and server.copies() == [] and _world(server.data) == now
    assert (server.d / "flyttar").exists() and _points(server.d, "aktuell") == OLD


@pytest.mark.slow
def test_backa_never_goes_from_half_a_world(server):
    now = _play_on(server)
    (server.d / "flyttar").write_text("")
    before, _ = server.copies(), server.calls.write_text("")
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and "Världen är halv" in r.stderr and server.calls.read_text() == ""
    assert server.copies() == before and _world(server.data) == now


@pytest.mark.slow
def test_the_seas_own_copies_that_cannot_come_back_are_kept_and_said(server):
    _play_on(server)
    kopior = server.data / "omraden" / "kopior"
    (kopior / "kara-20261225-120000-000.json.gz").write_text("reserv")
    os.utime(kopior / "kara-20261225-120000-000.json.gz", (time.time() + 5,) * 2)
    server.broken.write_text(OLD + "\n")
    server.fake("cp", 'for m; do :; done; printf halv > "$m"; exit 1')
    server.run("k114-backa", "--ja")
    server.run("k114-byt")
    assert "ligger kvar i" in (server.d / "lage").read_text() and server.health.exists()
    assert (server.d / "losa" / "kara-20261225-120000-000.json.gz").read_text() == "reserv"
    assert not list(kopior.glob(".*")) and not (server.d / "backar").exists()


@pytest.mark.slow
def test_a_sea_only_the_old_version_opened_is_gone_when_the_rollback_is_undone(server):
    _play_on(server)
    now = _world(server.data)
    server.broken.write_text(OLD + "\n")
    ny = server.data / "omraden" / "kopior" / "laptev-20261225-120000-000.json.gz"
    ctl = server.tmp / "systemctl"
    ctl.write_text(ctl.read_text().replace("  restart)", f"  restart) [ -e {server.tmp}/en ] || {{ touch {server.tmp}/en; echo x > {ny}; touch -d '+9 sec' {ny}; }};"))
    r = server.run("k114-backa", "--ja")
    assert r.returncode == 1 and f"{OLD} svarade inte" in r.stdout and (server.tmp / "en").exists(), r.stdout + r.stderr
    assert _world(server.data) == now


@pytest.mark.slow
def test_a_rollback_whose_version_is_gone_waits_for_it(server):
    """Ångrandet föll, och versionen världen hör till är borttagen: tjänsten står still tills den lagts ut igen."""
    now = _play_on(server)
    server.fake("mv", 'case "$*" in *backning/ny/*) exit 1 ;; esac; exec "$RIKTIG" "$@"')
    assert server.run("k114-backa", "--ja").returncode == 1 and (server.d / "flyttar").exists()
    (server.bin / "mv").unlink()
    v = server.d / "utlagg" / "versioner" / NY
    v.rename(server.tmp / "undan")
    (server.d / "utlagg" / "nasta").write_text(OLD + " 9\n")
    r = server.run("k114-byt")
    assert r.returncode == 1 and f"{NY} finns inte kvar" in r.stdout and not server.health.exists() and (server.d / "backar").exists()
    (server.tmp / "undan").rename(v)
    assert f"{NY} går som förut" in server.run("k114-byt").stdout and _world(server.data) == now


def test_deploy_keeps_the_versions_an_interrupted_switch_goes_back_to(env, tmp_path):
    e, d = env
    v = d / "utlagg" / "versioner"
    for n in ("a" * 12, "b" * 12, "c" * 12, "d" * 12):
        (v / n).mkdir(parents=True)
    _write(d, {"backar": f"{v / ('a' * 12)}\n\n20261225-120000-{'a' * 12}.tar\n",
               "byter": f"{'b' * 12} 3\n{v / ('c' * 12)}\n\n\n"})
    r = _deploy(e, _tgz(tmp_path / "p.tgz", GOOD))
    assert "mottagen" in r.stdout, r.stdout + r.stderr
    assert {"a" * 12, "b" * 12, "c" * 12} < {p.name for p in v.iterdir()} and not (v / ("d" * 12)).exists()


@pytest.mark.slow
@pytest.mark.parametrize("starts", [True, False])
def test_the_copy_just_taken_is_never_the_one_removed(server, starts):
    """Klockan har gått bakåt: en äldre kopia av samma version har en senare tid i namnet."""
    late = f"20991225-120000-{OLD}.tar"
    _write(server.d, {f"kopior/{late}": "fel värld", **{f"kopior/2099122{n}-120000-{c * 12}.tar": "x" for n, c in ((6, "3"), (7, "4"), (8, "5"))}})
    if not starts:
        server.broken.write_text(NY + "\n")
        (server.tmp / "skriver").write_text("")
    r = server.run("k114-byt")
    if starts:
        assert r.returncode == 0
        (mine,) = [c for c in server.copies() if OLD in c]
        assert mine != late and mine in (server.d / "lage").read_text() and _members(server.d / "kopior" / mine) == WORLD
        assert len(server.copies()) == 3
    else:
        server.assert_old_runs("med världen från före bytet")


@pytest.mark.slow
@pytest.mark.parametrize("killed", [False, True])
def test_a_rollback_undone_gives_the_seas_their_own_copies_back(server, killed):
    _play_on(server)
    kopia = server.data / "omraden" / "kopior" / "kara-20261225-120000-000.json.gz"
    kopia.write_text("reserv")
    os.utime(kopia, (time.time() + 5,) * 2)
    now = _world(server.data)
    server.broken.write_text(OLD + "\n")
    if killed:
        server.fake("mv", '"$RIKTIG" "$@" || exit; case "$*" in */losa/kara*) kill -9 0 ;; esac')
        p = subprocess.Popen(["sh", str(DEPLOY / "k114-backa"), "--ja"], env=server.env, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert p.wait(30) == -signal.SIGKILL and not kopia.exists()
        (server.bin / "mv").unlink()
        server.run("k114-byt")
    else:
        assert server.run("k114-backa", "--ja").returncode == 1
    assert _world(server.data) == now and not (server.d / "losa").exists()


@pytest.mark.slow
def test_someone_who_goes_in_while_the_disk_is_written_is_not_thrown_out(server):
    server.fake("sync", f"""echo '{{"alla_rum": 1}}' > {server.health}; exec "$RIKTIG" "$@\"""")
    r = server.run("k114-byt")
    assert r.returncode == 0 and "det finns rum" in r.stdout and server.calls.read_text() == ""
    assert not (server.d / "byter").exists() and not (server.d / "misslyckad").exists()
    (server.bin / "sync").unlink()
    server.up()
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout


@pytest.mark.slow
def test_one_missed_answer_does_not_undo_a_rollback_that_went_through(server):
    _play_on(server)
    v = server.d / "utlagg" / "versioner"
    (copy,) = server.copies()
    _write(server.d, {"backar": f"{v / NY}\n\n{copy}\n"})
    os.symlink(v / OLD, server.tmp / "l")
    os.replace(server.tmp / "l", server.d / "aktuell")
    server.fake("curl", f'[ -e {server.tmp}/en ] || {{ touch {server.tmp}/en; exit 28; }}; exec "$RIKTIG" "$@"')
    server.calls.write_text("")
    assert f"backad: {OLD}" in server.run("k114-byt").stdout and server.calls.read_text() == ""


@pytest.mark.slow
def test_a_mark_that_cannot_be_written_is_said_and_not_the_end_of_the_script(server):
    """`: > fil` avslutar hela skriptet i dash om filen inte går att skapa."""
    server.broken.write_text(NY + "\n")
    (server.d / "flyttar").mkdir()
    server.fake("rm", 'case "$*" in *flyttar*) exit 0 ;; esac; exec "$RIKTIG" "$@"')
    (server.d / "byter").write_text(f"{NY} 1\n{server.d}/utlagg/versioner/{OLD}\n\n20261225-120000-{OLD}.tar\n")
    server.health.unlink()
    (server.d / "kopior").mkdir()
    subprocess.run(["tar", "-C", str(server.data), "-cf", str(server.d / "kopior" / f"20261225-120000-{OLD}.tar"), "./overfarter.json"], check=True)
    r = server.run("k114-byt")
    assert "filerna gick inte att flytta" in (server.d / "lage").read_text(), r.stdout + r.stderr


def test_the_copies_follow_the_rule_for_the_players_text():
    """docs/SERVER.md § 3: filernas order är högst COPY_TEXT_S gamla, kopian blir högst så gammal till, och summan TEXT_KEPT_S."""
    from server import sparande
    common = (DEPLOY / "k114-gemensamt").read_text()
    days = int(re.search(r"^KOPIA_DYGN=(\d+)", common, re.M)[1])
    assert days * 86400 + sparande.COPY_TEXT_S <= sparande.TEXT_KEPT_S
    assert re.search(r"^KOPIOR_KVAR=3\b", common, re.M)


def test_the_installer_and_the_unit_know_the_new_scripts():
    text = (DEPLOY / "installera.sh").read_text()
    assert text.index("lagg 644 k114-gemensamt /usr/local/bin/") < text.index("lagg 755 k114-byt /usr/local/bin/")
    # timern kan köra det nya bytet mitt i installationen: då ska enheten med dess skrivrätt redan gälla
    assert text.index("k114-byt.service /etc/systemd/system/") < text.index("systemctl daemon-reload") < text.index("lagg 755 k114-byt /usr/local/bin/")
    assert "lagg 755 k114-backa /usr/local/bin/k114-backa" in text
    assert "ConditionPathExists=!/opt/k114/flyttar\n" in (DEPLOY / "k114.service").read_text()
    unit = (DEPLOY / "k114-byt.service").read_text()
    assert "ReadWritePaths=/opt/k114 -/var/lib/private/k114" in unit and "TimeoutStartSec=5min" in unit


@pytest.mark.slow
def test_the_scripts_own_trial_passes_here_and_touches_nothing_else(tmp_path):
    """`prova.sh`: bytet, kopian, en trasig version och backningen med datorns egna verktyg (serverns är inte de här)."""
    (tmp_path / "tmp").mkdir()
    r = subprocess.run(["sh", str(DEPLOY / "prova.sh")], env=dict(os.environ, TMPDIR=str(tmp_path / "tmp")), capture_output=True, text=True)
    assert r.returncode == 0 and "Skripten provade" in r.stdout, r.stderr
    assert not list((tmp_path / "tmp").iterdir())


@pytest.mark.slow
def test_the_scripts_own_trial_fails_when_a_tool_does_not_do_its_job(tmp_path):
    (tmp_path / "tar").write_text("#!/bin/sh\nexit 0\n")
    (tmp_path / "tar").chmod(0o755)
    r = subprocess.run(["sh", str(DEPLOY / "prova.sh")], capture_output=True, text=True,
                       env=dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}"))
    assert r.returncode == 1 and "Inget är ändrat" in r.stderr and "kopian" in r.stderr


# ---------------------------------------------------------------------- installationen på en server som redan går
class Installed:
    """installera.sh med serverns mappar flyttade till `root`, och de kommandon som kräver root utbytta mot låtsade. Servern går redan med
    en version, en värld, de gamla skripten och en annan version som väntar."""
    KEY = "ssh-ed25519 AAAAprov k114"
    OWN = ("/usr/local/bin/", "/etc/systemd/system/", "/etc/sudoers.d/", "/home/k114-deploy", "/opt/k114")

    def __init__(self, tmp: Path, trial: str = "exit 0"):
        self.root, self.src, self.log, bin_ = tmp / "rot", tmp / "deploy", tmp / "systemctl.log", tmp / "bin"
        shutil.copytree(DEPLOY, self.src, ignore=shutil.ignore_patterns("__pycache__"))
        (self.src / "prova.sh").write_text(f"#!/bin/sh\n{trial}\n")
        text = (self.src / "installera.sh").read_text()
        for path in self.OWN:                       # bara det skriptet skriver; det tvingade kommandot och sudoers pekar också dit
            text = text.replace(path, f"{self.root}{path}")
        (self.src / "installera.sh").write_text(text)
        bin_.mkdir()
        for name, body in {
                "id": '[ "$1" != -u ] || echo 0', "passwd": "", "useradd": "", "chown": "", "visudo": "", "flock": "",
                "uname": "echo x86_64", "systemctl": f'echo "$*" >> {self.log}', "curl": "exit 22",
                "install": 'a=; while [ $# -gt 0 ]; do case "$1" in -o|-g) shift 2 ;; *) a="$a $1"; shift ;; esac; done; exec /usr/bin/install $a',
        }.items():
            (bin_ / name).write_text(f"#!/bin/sh\n{body}\n")
            (bin_ / name).chmod(0o755)
        self.env = dict(os.environ, PATH=f"{bin_}{os.pathsep}{os.environ['PATH']}")
        self.log.write_text("")
        opt = self.root / "opt/k114"
        _write(self.root, {"usr/local/bin/k114-byt": "gammalt byt\n", "usr/local/bin/k114-deploy": "gammal deploy\n",
                           "etc/systemd/system/k114.service": "gammal enhet\n", "etc/sudoers.d/k114-deploy": "gammal rad\n",
                           "home/k114-deploy/.ssh/authorized_keys": f'restrict,command="/usr/local/bin/k114-deploy" {self.KEY}\n',
                           "opt/k114/bin/uv": "#!/bin/sh\necho uv 0.13.15\n", "opt/k114/lage": "utlagd\n",
                           "opt/k114/misslyckad": "x 1\n", "opt/k114/utlagg/nasta": f"{NY} 1\n",
                           **{f"var/lib/private/k114/{k}": v for k, v in (WORLD | STAYS).items()}})
        (opt / "bin/uv").chmod(0o755)
        for name, v in (("aktuell", OLD), ("forra", NY)):
            (opt / "utlagg/versioner" / v).mkdir(parents=True)
            os.symlink(opt / "utlagg/versioner" / v, opt / name)

    def run(self, key: str | None = None):
        return subprocess.run(["sh", str(self.src / "installera.sh"), self.KEY if key is None else key], env=self.env, capture_output=True, text=True)

    def state(self) -> dict[str, str]:
        """Allt som inte är skripten och enheterna: världen, pekarna, läget och det som väntar."""
        links = {n: os.readlink(self.root / "opt/k114" / n) for n in ("aktuell", "forra")}
        return _world(self.root / "opt/k114") | _world(self.root / "var") | links


def test_installing_on_a_running_server_changes_only_the_scripts(tmp_path):
    s = Installed(tmp_path)
    before = s.state()
    bin_ = s.root / "usr/local/bin"
    with open(bin_ / "k114-byt") as running:                            # ett byte som redan kör läser klart sin gamla fil
        for _ in range(2):                                              # och går att köra igen
            r = s.run()
            assert r.returncode == 0 and "inte omstartad" in r.stdout, r.stderr
        assert running.read() == "gammalt byt\n"
    assert s.state() == before
    for name in ("k114-byt", "k114-gemensamt", "k114-backa", "k114-deploy", "k114-admin"):
        assert (bin_ / name).read_bytes() == (DEPLOY / name).read_bytes()
        assert (bin_ / name).stat().st_mode & 0o777 == (0o644 if name == "k114-gemensamt" else 0o755)
    for name in ("k114.service", "k114-byt.service", "k114-byt.timer"):
        assert (s.root / "etc/systemd/system" / name).read_bytes() == (DEPLOY / name).read_bytes()
    calls = set(s.log.read_text().splitlines())
    assert calls == {"daemon-reload", "enable k114", "enable --now k114-byt.timer"}       # tjänsten varken stoppas, startas eller startas om
    keys = (s.root / "home/k114-deploy/.ssh/authorized_keys").read_text()
    assert keys == f'restrict,command="{s.root}/usr/local/bin/k114-deploy" {s.KEY}\n'
    assert "systemctl start k114-byt.service" in (s.root / "etc/sudoers.d/k114-deploy").read_text()
    assert not [p for p in s.root.rglob("*") if p.name.endswith((".ny", ".tmp"))]


@pytest.mark.parametrize("trial,key,why", [
    ("echo provet föll >&2; exit 1", None, "provet föll"),
    ("exit 0", "", "publika nyckeln"),
    ("exit 0", "ssh-ed25519 AAAA ett\nssh-ed25519 BBBB två", "Bara en nyckel"),
])
def test_an_installation_that_is_refused_has_changed_nothing(tmp_path, trial, key, why):
    s = Installed(tmp_path, trial)
    before = _world(s.root)
    r = s.run(key)
    assert r.returncode == 1 and why in r.stderr
    assert _world(s.root) == before and s.log.read_text() == ""


def test_the_limits_are_the_ones_the_captain_decided():
    """1,5 GB och 150 % (2026-12-22 och 23): höjs de här höjs de på servern vid nästa installation, genast, utan omstart."""
    unit = (DEPLOY / "k114.service").read_text()
    assert re.findall(r"^(?:Memory|CPU|Tasks|IO)\w+=.*", unit, re.M) == ["MemoryMax=1536M", "CPUQuota=150%"]


# ---------------------------------------------------------------------- checklistan i docs/SERVER.md, kommando för kommando
def _checklist(after: str) -> str:
    """Kodblocket som följer på texten `after` i § 5."""
    return (ROOT / "docs" / "SERVER.md").read_text().split(after, 1)[1].split("```bash\n", 1)[1].split("```", 1)[0]


class Checklist(Installed):
    """Installationen med de riktiga gamla skripten på plats, och checklistans egna kommandon med sökvägarna flyttade till `root`."""
    FORE = "root/k114-skript-fore.tar"

    def __init__(self, tmp: Path):
        super().__init__(tmp)
        self.old = (ROOT / "tests/data/deploy/k114-byt-20261217").read_text()
        _write(self.root, {"usr/local/bin/k114-byt": self.old, "usr/local/bin/k114-admin": "gammal admin\n", "root/x": "",
                           "etc/systemd/system/k114-byt.service": "gammal enhet\n", "etc/systemd/system/k114-byt.timer": "gammal timer\n"})
        self.bin = tmp / "bin"
        (self.bin / "sudo").write_text('#!/bin/sh\nexec "$@"\n')
        (self.bin / "sudo").chmod(0o755)
        py = self.root / "opt/k114/utlagg/versioner" / NY / ".venv/bin/python"
        _write(py.parent, {"python": ""})
        py.chmod(0o755)
        (tmp / "halsa").write_text('{"alla_rum": 0}')

    def follow(self, after: str):
        text = _checklist(after).replace("~/k114-skript", str(self.src)).replace("-C / ", f"-C {self.root} ")
        for path in (*self.OWN, "/root/"):
            text = re.sub(rf"(?<![\w.]){re.escape(path)}", f"{self.root}{path}", text)
        return subprocess.run(["bash", "-c", text], env=dict(self.env, COPYFILE_DISABLE="1"), capture_output=True, text=True)

    def switch(self):
        """Nästa utläggnings byte, med det skript som ligger på servern."""
        ctl = self.bin / "ctl"
        ctl.write_text("#!/bin/sh\n")
        ctl.chmod(0o755)
        env = dict(os.environ, K114_DIR=str(self.root / "opt/k114"), K114_DATA=str(self.root / "var/lib/private/k114"),
                   K114_HALSA=f"file://{self.bin.parent}/halsa", K114_SYSTEMCTL=str(ctl))
        return subprocess.run(["sh", str(self.root / "usr/local/bin/k114-byt")], env=env, capture_output=True, text=True)


INSTALL, BACK = "**2. Installera**", "**Återgång till de gamla skripten**"


@pytest.mark.parametrize("times", [1, 2])
def test_the_checklists_way_back_works_also_when_the_installation_was_run_twice(tmp_path, times):
    """Andra gången skrevs kopian över med de nya skripten: återgången tog då bort k114-gemensamt under det nya k114-byt."""
    s = Checklist(tmp_path)
    before = s.state()
    for _ in range(times):
        r = s.follow(INSTALL)
        assert r.returncode == 0 and "inte omstartad" in r.stdout, r.stdout + r.stderr
    bin_ = s.root / "usr/local/bin"
    assert (bin_ / "k114-byt").read_bytes() == (DEPLOY / "k114-byt").read_bytes()
    r = s.follow(BACK)
    assert r.returncode == 0 and "De gamla skripten är tillbaka" in r.stdout, r.stdout + r.stderr
    assert (bin_ / "k114-byt").read_text() == s.old and (bin_ / "k114-deploy").read_text() == "gammal deploy\n"
    assert not (bin_ / "k114-gemensamt").exists() and not (bin_ / "k114-backa").exists()
    assert (s.root / "etc/systemd/system/k114.service").read_text() == "gammal enhet\n" and s.state() == before
    r = s.switch()
    assert r.returncode == 0 and f"utlagd: {NY}" in r.stdout, r.stdout + r.stderr


def test_an_installation_cut_halfway_is_run_again_from_the_same_step(tmp_path):
    s = Checklist(tmp_path)
    visudo = s.bin / "visudo"
    visudo.write_text("#!/bin/sh\nexit 1\n")
    assert s.follow(INSTALL).returncode != 0 and "k114-gemensamt" in (s.root / "usr/local/bin/k114-byt").read_text()
    visudo.write_text("#!/bin/sh\n")
    (s.root / "etc/sudoers.d/k114-deploy.tmp").unlink()                 # 0440: root skriver över den, det gör inte provet
    assert s.follow(INSTALL).returncode == 0 and s.follow(BACK).returncode == 0
    assert (s.root / "usr/local/bin/k114-byt").read_text() == s.old


@pytest.mark.parametrize("damage", ["borta", "trasig", "de nya", "byter"])
def test_a_way_back_that_cannot_be_taken_leaves_the_new_scripts_whole(tmp_path, damage):
    s = Checklist(tmp_path)
    assert s.follow(INSTALL).returncode == 0
    fore = s.root / s.FORE
    if damage == "borta":
        fore.unlink()
    elif damage == "trasig":
        fore.write_bytes(b"skrap" * 300)
    elif damage == "de nya":
        subprocess.run(["tar", "-C", str(s.root), "-cf", str(fore), "usr/local/bin/k114-byt"], check=True)
    else:
        (s.root / "opt/k114/byter").write_text("")
    s.log.write_text("")
    r = s.follow(BACK)
    assert "är tillbaka" not in r.stdout and s.log.read_text().splitlines()[-1] == "start k114-byt.timer"        # bytet står inte still
    (s.root / "opt/k114/byter").unlink(missing_ok=True)
    r = s.switch()
    assert r.returncode == 0 and f"utlagd: {NY} (kopia av världen" in r.stdout, r.stdout + r.stderr


@pytest.mark.slow
@pytest.mark.parametrize("rollback", [False, True])
def test_a_copy_that_is_the_only_whole_world_is_not_removed_for_its_age(server, rollback):
    """Tjänsten står still tills kopian lagts tillbaka: är den då äldre än 15 dygn (eller har klockan hoppat) är den ändå hela världen."""
    now = _play_on(server) if rollback else WORLD | STAYS
    if not rollback:
        server.broken.write_text(NY + "\n")
    server.fake("mv", 'case "$*" in *backning/ny/*) exit 1 ;; esac; exec "$RIKTIG" "$@"')
    server.run(*(("k114-backa", "--ja") if rollback else ("k114-byt",)))
    assert (server.d / "flyttar").exists()
    for name in server.copies():
        os.utime(server.d / "kopior" / name, (time.time() - 17 * 86400,) * 2)
    copies = server.copies()
    server.run("k114-byt")
    assert server.copies() == copies
    (server.bin / "mv").unlink()
    server.run("k114-byt")
    assert _world(server.data) == now and server.health.exists() and not (server.d / "flyttar").exists()
    server.run("k114-byt")
    assert not set(copies) & set(server.copies())                                 # världen är hel: nu gäller åldern igen


@pytest.mark.slow
def test_the_old_version_starts_even_when_no_link_can_be_made(server):
    """Inoderna tar slut efter stoppet: pekaren står redan på den gamla versionen, och då behövs ingen ny."""
    server.fake("ln", "exit 1")
    assert server.run("k114-byt").returncode == 1
    server.assert_old_runs(f"{OLD} är tillbaka")


@pytest.mark.slow
def test_a_server_that_is_slow_to_answer_is_not_taken_for_one_that_is_down(server):
    """curl ger 28 när tiden går ut: kaptener kan vara inne. Svarar den aldrig byts den ut ändå, vid femte försöket i rad."""
    server.fake("curl", f'[ ! -e {server.tmp}/trog ] || exit 28; exec "$RIKTIG" "$@"')
    (server.tmp / "trog").write_text("")
    for n in (1, 2, 3):
        r = server.run("k114-byt")
        assert r.returncode == 0 and f"väntar: {NY}, servern hinner inte svara (försök {n} av 5)" in r.stdout
    (server.tmp / "trog").unlink()
    server.health.write_text('{"alla_rum": 2}')                                   # den svarade: räkningen börjar om
    assert "det finns rum" in server.run("k114-byt").stdout and not (server.d / "trog").exists()
    (server.tmp / "trog").write_text("")
    for n in (1, 2, 3, 4):
        assert f"försök {n} av 5" in server.run("k114-byt").stdout
    assert server.calls.read_text() == "" and _points(server.d, "aktuell") == OLD
    ctl = server.tmp / "systemctl"                                                # hängd: den svarar igen först när den startats om
    ctl.write_text(ctl.read_text().replace("restart)", f"restart) rm -f {server.tmp}/trog;", 1))
    assert f"utlagd: {NY}" in server.run("k114-byt").stdout
    assert not (server.d / "trog").exists() and not (server.d / "byter").exists()
