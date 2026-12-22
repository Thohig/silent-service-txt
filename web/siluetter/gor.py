"""Gör om fartygens siluetter: modellerna i Blender → konturerna i web/client/siluetter.json (README.md).

    python3 web/siluetter/gor.py            # BLENDER=… om programmet ligger någon annanstans

Blender går i en egen bakgrundsprocess med fabriksinställningar och rör aldrig ett öppet Blender. Behövs bara när
modellerna ändras: filen är med i repot, och bygget, testerna och CI läser bara den.
"""
import gzip
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HAR = Path(__file__).resolve().parent
UT = HAR.parent / "client" / "siluetter.json"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        tri = f"{tmp}/trianglar.json"
        r = subprocess.run([BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                            str(HAR / "fartyg.py"), "--", tri], capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stdout[-3000:] + r.stderr[-3000:])
        subprocess.run(["uv", "run", "--no-project", "--with", "shapely", "python", str(HAR / "kontur.py"), tri, str(UT)],
                       check=True)
    b = UT.read_bytes()
    print(f"{UT}: {len(b) / 1000:.0f} kB, {len(gzip.compress(b, 9)) / 1000:.0f} kB komprimerad")
