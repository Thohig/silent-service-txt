"""Hur länge står havet still medan det sparas, och vad i filen är det som växer?

    … spartid.py fil=<omrade.json.gz> [varv=5]      # en sparfil, t.ex. en kopia ur `langt_hav.py` (kopieras först, rörs aldrig)
    … spartid.py fil=<omrade.json.gz> process=120        # områdets egen process, en kapten i `tid 10`: längsta tystnaden mellan två ramar
Läser filen som servern, sparar den några gånger (väggtid och processortid), och räknar JSON-texten per fält.
"""
import gzip
import json
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import gemensamt as G
from server.omrade import Area

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
src = Path(ARG["fil"])
key = src.name.split(".")[0].split("-")[0] if "omrade" not in ARG else ARG["omrade"]
raw = json.loads(gzip.open(src).read())
print(f"{src.name}: {src.stat().st_size // 1024} kB packad, havets tid {raw['sea_s'] / 86400:.2f} dygn, {len(raw['seats'])} platser")


def storlek(x):
    return len(json.dumps(x, separators=(",", ":")))


print("huvudet:", sorted(((storlek(v) // 1024, k) for k, v in raw.items()), reverse=True)[:5], "kB")
per = Counter()


def ga(x, vag):
    if isinstance(x, dict):
        namn = x.get("__class__") or x.get("c") or ""
        for k, v in x.items():
            ga2(v, f"{namn if isinstance(namn, str) else ''}.{k}", vag)
    elif isinstance(x, list):
        for v in x:
            ga(v, vag)


def ga2(v, namn, vag):
    n = storlek(v) if isinstance(v, (list, dict)) else 0
    if n > 40_000:
        per[namn] += n
        ga(v, vag)


ga(raw["sea"], "")
for k, n in per.most_common(int(ARG.get("rader", 30))):
    print(f"{n // 1024:8} kB  {k}")

tmp = Path(tempfile.mkdtemp(prefix="k114-gr-")) / "omraden"
tmp.mkdir()
path = tmp / f"{key}.json.gz"
shutil.copy2(src, path)
del raw
a = Area(key, path, 1, now=time.monotonic(), world=None)


def process(sek):
    """Som lobbyn: processen `server.omrade` med rör. Kaptenen går in, sätter tio gångers takt och väntar."""
    import os
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path[:0]=[{str(G.KOD)!r}]; from server.omrade import main; main({[key, str(path), '1']!r})"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=G.KOD)

    def skicka(**m):
        p.stdin.write((json.dumps(m) + "\n").encode())
        p.stdin.flush()
    os.set_blocking(p.stdout.fileno(), False)
    skicka(op="touch", c=1)
    t0 = None
    luckor, last, in_, senast = [], None, False, 0.0
    start = time.monotonic()
    while t0 is None or time.monotonic() - t0 < sek:
        time.sleep(0.01)
        now = time.monotonic()
        data = p.stdout.read()
        if data:
            if last is not None and now - last > 1.0:
                luckor.append((round(now - t0), round(now - last, 1)))
            last = now
            if not in_:
                in_, t0 = True, now
                skicka(op="enter", c=1, player="5" * 32, addr="adr", kapten="Prov")
        if in_ and now - senast > 5:                # takten kan ha sänkts av ett larm
            senast = now
            skicka(op="msg", c=1, text=json.dumps({"op": "command", "a": ["tid 10"]}))
        if p.poll() is not None or now - start > sek + 60:
            break
    p.stdin.close()
    p.wait(60)
    print("tystnader över en sekund (vid, längd i s):", luckor)


if "process" in ARG:
    del a
    process(float(ARG["process"]))
    sys.exit()
if "gallra" in ARG:                                 # vad rättelsen skulle ge: tappade spår gallras som de andra
    now = a.room.games[0].world.time
    print("gallrade bäringar:", sum(tr.prune(now) for g in a.room.games for tr in g.knowledge.tracks.values()))
for _ in range(int(ARG.get("varv", 5))):
    w, c = time.perf_counter(), time.process_time()
    text = [p.encode() for p in a.state_parts()]
    kod = time.perf_counter() - w
    w2, c2 = time.perf_counter(), time.process_time()
    a.save()
    print(f"kodningen {kod:.2f} s ({sum(map(len, text)) / 1e6:.0f} MB text); hela sparandet {time.perf_counter() - w2:.2f} s vägg, "
          f"{time.process_time() - c2:.2f} s processor")
