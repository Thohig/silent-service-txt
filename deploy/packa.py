"""Packar serverns filer till ett paket för `k114-deploy`: `sim/`, `server/`, `pyproject.toml`, `uv.lock` och
`.python-version` (3.12, som utvecklingen), som git har dem (inga cachar). Samma källor ger samma paket (sorterat, fast tid, ägare och rättigheter), så att
en utläggning där servern inte ändrats blir "oförändrad" på servern.

    python3 deploy/packa.py k114.tgz      # från repots rot; bara standardbiblioteket
"""
from __future__ import annotations

import gzip
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ("sim", "server", "pyproject.toml", "uv.lock", ".python-version")
MTIME = 946684800                       # 2000-01-01


def files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", *SOURCES], cwd=ROOT, check=True, capture_output=True).stdout
    return sorted(p for p in out.decode().split("\0") if p and (ROOT / p).is_file())


def pack(out: Path) -> tuple[int, int]:
    buf = io.BytesIO()
    names = files()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name in names:
            data = (ROOT / name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), MTIME, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    with open(out, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", compresslevel=9, mtime=0, filename="") as z:
        z.write(buf.getvalue())
    return len(names), out.stat().st_size


if __name__ == "__main__":
    n, size = pack(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("k114.tgz"))
    print(f"{n} filer, {size} byte")
