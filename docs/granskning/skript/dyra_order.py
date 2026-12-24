"""Vad kostar en order att tolka? Mäter `CommandRegistry` på långa, felstavade och sammansatta rader (högst 200 tecken) i ett hav.

    … dyra_order.py      # millisekunder per rad, de dyraste först
"""
import random
import time

import gemensamt as G

h = G.Hav("clyde", 3, "kris")
h.enter(1)
for _ in range(20):
    h.frame(1)
g = h.game(1)
rng = random.Random(1)
ord_ = "kurs fart djup periskop eld tub mot salva anfall ladda skenmål begär omplacering direktiv lägesrapport tid till samband".split()
bok = "abcdefghijklmnoprstuvyåäö "
rader = {
    "vanlig": "kurs 090", "felstavad": "kusr 090", "200 a": "a" * 200, "200 siffror": "1" * 200, "200 blanka": "kurs" + " " * 190 + "x",
    "många delar": "k;" * 100, "många felstavade": "kusr 90;" * 25, "och och": "x och " * 33, "många ord": " ".join(rng.choice(ord_) for _ in range(40))[:200],
    "ord utan mellanrum": ("periskopdjupperiskopdjup" * 9)[:200], "slump": "".join(rng.choice(bok) for _ in range(200)),
    "eld": ("eld tub 1, 2 mot s-" + "1 " * 100)[:200], "tid": ("tid till " + "0" * 191)[:200], "s-": ("s-" * 100), "salva": ("salva " * 33)[:200],
    "nästan rätt": ("begär omplacering " + "k-19 " * 40)[:199] + "!", "kommatal": ("fart 5," * 28)[:200], "lapp": ("lapp: " + "tid till " * 22)[:200]}
ut = []
for namn, t in rader.items():
    bäst = 9e9
    for _ in range(3):
        t0 = time.perf_counter()
        h.order(1, t)
        h.frame(0.05)
        bäst = min(bäst, time.perf_counter() - t0)
    ut.append((bäst * 1000, namn))
for ms, namn in sorted(ut, reverse=True):
    print(f"{ms:8.1f} ms  {namn}")
