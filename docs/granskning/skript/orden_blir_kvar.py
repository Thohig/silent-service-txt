"""Kaptenens egna ord efter en felskriven `kurs mot`: står de kvar i havets fil och i arkivet? (kortare än `kunskap_text.py`)

    … orden_blir_kvar.py [hav=karibien]
"""
import gzip
import json
import sys

import gemensamt as G

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
from server.sparande import without_text  # noqa: E402

h = G.Hav(ARG.get("hav", "karibien"), 1, "kris")
h.enter(1)
for _ in range(5):
    h.frame()
h.order(1, "kurs mott zqxvord")
for _ in range(20):
    h.frame()
h.area.save()


def var(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if "zqxvord" in str(k):
                yield f"{path}/{k}"
            yield from var(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from var(v, f"{path}[{i}]")
    elif isinstance(x, str) and "zqxvord" in x:
        yield f"{path} = {x[:60]}"


ark = without_text(h.path.read_bytes())
ark = gzip.decompress(ark) if ark[:2] == b"\x1f\x8b" else ark
d = json.loads(gzip.open(h.path).read())
print("i havets fil:", list(var(d)))
print("i arkivet (without_text):", list(var(json.loads(ark))))
