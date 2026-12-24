"""Hela epoken genom en riktig lokal lobby med alla fyra haven, kaptener som kommer och går, medbåtar, överfarter, omplacering,
vila, omstart mitt i (snällt och med SIGKILL) och en ny värld efteråt.

    … epoken.py [vag=avtal|krig] [kaptener=6] [minuter=60] [gånger=40] [frö=1] [start=0] [slut=99]

`start` och `slut` är världens dygn: världen börjar på det dygnet (lobbyns fil skrivs med dess egen klass), så att hela epoken kan
spelas i delar.

Spelets kod är oförändrad; proven kortar bara verklig tid: takten i haven är `gånger` × den kaptenerna valt, väntetiderna
(GRACE_S, resan, slutrapportens kvart, omröstningens regler) är korta, och kriget varar ett dygn. `krig`: två kaptener skjuter en
torped var i tomma vattnet, två dygn i rad, som tippar läget två gånger.
Skriver var 20:e s: världens tid och läge, varje processes minne och processor, filernas storlek; och larm: ett hav som stängts av
ett undantag, en rad i serverns logg som inte är väntad, en kapten som inte kommer in, sanningens id:n i det han får, haven som
är oense om läget.
"""
import asyncio
import json
import random
import re
import os
import signal
import sys
import time
from collections import Counter

import gemensamt as G

ARG = dict(a.split("=", 1) for a in sys.argv[1:])
VAG, N, MIN = ARG.get("vag", "avtal"), int(ARG.get("kaptener", 6)), float(ARG.get("minuter", 60))
X, SEED = int(ARG.get("gånger", 40)), int(ARG.get("frö", 1))
START, SLUT = float(ARG.get("start", 0)), float(ARG.get("slut", 99))
AREAS = ("karibien", "clyde", "nord3", "norska")
KRIG = "import sim.epok as E\nE.WAR_LASTS_S = 86400\n"
OMRADEN = KRIG + f"""import sim.net as N
N.GRACE_S = 4.0
_scale = N.Room.scale
N.Room.scale = lambda self: _scale(self) if self.real_s < 3 else _scale(self) * {X}
import server.omrade as O
O.RESTART_AFTER_S = 30.0
O.OLD_WORLD_S = 60.0
O.ABANDONED_S = 120.0
import server.omplacering as M
M.VOTE_S, M.HOUR_S, M.NEW_S = 15.0, 60.0, 5.0
"""
FORE = KRIG + f"""import server.varldslaget as V, server.overfarter as F, server.omrade as O
V.LEAD_CAP = 10
F.TRIP_BASE_S, F.TRIP_PER_DAY_S, F.TRIP_MAX_S, F.EDGE_RETRY_S = 3.0, 0.1, 5.0, 2.0
O.RESTART_AFTER_S, O.OLD_WORLD_S, O.ABANDONED_S = 30.0, 60.0, 120.0
"""
TRUTH = re.compile(r"\b(OWN\d+|PD\d+|DD\d+|SSN-\d+|SS\d+|B36-\d+|TR\d+|CV\d+)\b")
KANDA = re.compile(r"medbåtarna: högst|gräns:|epok \d+ slut|connection|ConnectionClosed|handshake|EOFError|k114-admin")
larm, sagda = [], Counter()
ORDER = ["ja", "ja", "ja", "läget", "position", "djup 60", "djup 90", "fart 5", "fart 8", "kurs 090", "kurs 200", "periskopdjup", "periskop",
         "lägesrapport", "sänd rapport", "begär uppdrag", "gå hytten", "gå centralen", "tid till samband", "starpom har befälet",
         "jag har befälet", "stjärnfix", "botten", "ladda tub 1 53-62T", "trimma", "fel något var konstigt", "rundtur", "nej"]


def slå(text):
    if sagda[text] == 0:
        print("LARM", time.strftime("%H:%M:%S"), text, flush=True)
        larm.append(text)
    sagda[text] += 1


class Kapten:
    def __init__(self, i):
        self.i, self.rng = i, random.Random(f"{SEED}:{i}")
        self.k = None
        self.area = AREAS[i % 4]
        self.why, self.inne, self.nycklar, self.overfarter = Counter(), 0, 0, 0
        self.sköt = 0
        self.sett = False
        self.ny()

    def ny(self):
        self.key = None
        self.nycklar += 1

    async def lev(self, srv, stop, läge):
        rng = self.rng
        while not stop.is_set():
            k = self.k = G.Klient(srv[0], f"198.51.100.{self.i + 1}", self.key)
            self.key = k.player
            try:
                await k.enter(self.area, timeout=40, erbjud=["rundtur"] if rng.random() < .3 else [], **({"sett": True} if self.sett else {}))
                self.sett = False
            except Exception as e:
                self.why[type(e).__name__] += 1
                await asyncio.sleep(1.5)
                continue
            if k.hello is None:
                if k.events and k.events[-1][0] == "overfart":      # på väg: vänta i hytten
                    self.overfarter += 1
                    self.area = k.events[-1][1]["till"]
                    for _ in range(80):
                        if k.hello is not None or k.error or k.task.done():
                            break
                        await asyncio.sleep(0.5)
                if k.hello is None:
                    e = str((k.error or {}).get("error"))
                    self.why[e[:90]] += 1
                    m = k.error or {}
                    if "borta" in m or "gick förlorad" in e or "hemkallad" in e:       # beskedet är läst, som sidan säger till
                        self.sett = True
                    if isinstance(m.get("har"), dict):                                  # båten är i ett annat hav: dit
                        self.area = m["har"]["omrade"]
                    if "spärr" in e or "hemkalla" in e.lower() or "kallat hem" in e:
                        self.ny()
                    elif "inget sådant" in e or "full" in e or "Välj" in e or "slut" in e:
                        self.area = rng.choice(AREAS)
                    await k.close()
                    await asyncio.sleep(rng.uniform(1, 3))
                    continue
            self.inne += 1
            until, nästa = time.monotonic() + rng.uniform(20, 120), 0
            while not stop.is_set() and time.monotonic() < until and not k.task.done() and not k.error:
                try:
                    s = json.dumps(k.events[-400:], ensure_ascii=False)
                    if m := TRUTH.search(s):
                        slå(f"sanningens id i en sändning: {m[0]}: {s[max(0, m.start() - 120):m.end() + 80]}")
                    del k.events[:]
                    if läge["skjut"] > self.sköt and self.i < 2:
                        self.sköt = läge["skjut"]
                        for o in ("djup 60", "fart 4", "eld tub 1 kurs 045", "eld tub 1 kurs 045"):
                            await k.order(o)
                            await asyncio.sleep(.3)
                    elif rng.random() < .02 and self.i > 1:
                        await k.order(rng.choice(["begär överfart", "begär karibien", "begär norska", "begär clyde", "begär barents", "överfart"]))
                    elif rng.random() < .01:
                        andra = [o.k.hello.get("name") for o in kaptener if o is not self and o.k and o.k.hello and o.area == self.area]
                        namn = [n for n in andra if n]
                        await k.order(f"begär omplacering {rng.choice(namn)}" if namn else "läget")
                    else:
                        await k.order(rng.choice(ORDER))
                    await k.order("tid 10")
                except Exception as e:
                    self.why["sändning " + type(e).__name__] += 1
                    break
                await asyncio.sleep(.6)
            if k.error:
                self.why[str(k.error.get("error"))[:90]] += 1
            if any(isinstance(e, tuple) or "transferred" in str(e)[:4000] for e in k.events[-5:]):
                self.overfarter += 1
            try:
                await k.close()
            except Exception:
                pass
            await asyncio.sleep(rng.choice([.5, 2, 8, 25]))


kaptener = []


def procs(pid):
    out = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                st = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
                if int(st[1]) == pid or int(p) == pid:
                    cmd = open(f"/proc/{p}/cmdline").read().split("\0")
                    rss = next(int(r.split()[1]) // 1024 for r in open(f"/proc/{p}/status") if r.startswith("VmRSS"))
                    name = next((c for c in cmd if c in (*AREAS, "bjorno", "giuk")), "lobbyn")
                    out.append((name, rss, (int(st[11]) + int(st[12])) / 100))
            except (OSError, StopIteration):
                pass
    return sorted(out)


def börja():
    """Lobbyns fil för en värld som kommit till dygnet START."""
    import tempfile
    from pathlib import Path
    from server.varldslaget import WorldState
    root = Path(tempfile.mkdtemp(prefix="k114-epok-"))
    v = WorldState(root, AREAS)
    v.w = int(START * 86400)
    v._advance()
    v.save()
    return root


def starta(data=None):
    s = G.Lokal(data=data, lyft=True, fore=FORE, seed=SEED, omraden=OMRADEN)
    return s


async def main():
    srv = [starta(börja() if START else None)]
    stop, läge = asyncio.Event(), {"skjut": 0}
    kaptener.extend(Kapten(i) for i in range(N))
    print("data:", srv[0].data, flush=True)
    tasks = [asyncio.ensure_future(k.lev(srv, stop, läge)) for k in kaptener]
    t0, cpu, läst, sista, omstarter, världar = time.monotonic(), {}, 0, 0, 0, set()
    w, fas, steg = 0, None, 0
    try:
        while (min_ := (time.monotonic() - t0) / 60) < MIN:
            await asyncio.sleep(20)
            try:
                v = await asyncio.to_thread(srv[0].http, "omraden")
            except Exception as e:
                slå(f"menyn svarar inte: {type(e).__name__}")
                continue
            f = json.loads((srv[0].data / "varldslaget.json").read_text())
            världen = v.get("varlden") or v.get("varld") or {}
            w = max(f["haven"].values(), default=0) if f["haven"] else f["w"]
            if (f["nummer"], f["lage"]) not in världar:
                världar.add((f["nummer"], f["lage"]))
                print("LÄGE", f["nummer"], f["lage"], f["steg"], f["forra"], flush=True)
            ps = procs(srv[0].proc.pid)
            last = {n: round((c - cpu.get(n, c)) / 20, 2) for n, _, c in ps}
            cpu = {n: c for n, _, c in ps}
            storlek = {p.name.split(".")[0]: p.stat().st_size // 1024 for p in (srv[0].data / "omraden").glob("*.json.gz")}
            print(f"{min_:5.1f} min värld {f['nummer']} {f['lage']} w {f['w'] / 86400:.2f} d {världen.get('datum')} | " +
                  " ".join(f"{n} {r} MB {last[n]}" for n, r, _ in ps) + f" | filer kB {storlek} | hav {({k: round(x / 86400, 2) for k, x in f['haven'].items()})}", flush=True)
            logg = srv[0].loggen()
            for r in logg[läst:].splitlines():
                if r.strip() and not KANDA.search(r):
                    slå("logg: " + re.sub(r"\d{3,}", "#", r)[:260])
            läst = len(logg)
            if VAG == "krig" and f["nummer"] == 1 and steg < 2 and f["w"] > (0.1 + steg * 1.15) * 86400:
                läge["skjut"] = steg = steg + 1
            if min_ > MIN * (.25 + .25 * omstarter) and omstarter < 2:
                hårt = omstarter == 1
                omstarter += 1
                före = f["w"]
                if hårt:
                    for p in [srv[0].proc.pid]:
                        os.kill(p, signal.SIGKILL)
                    srv[0].proc.wait()
                    await asyncio.sleep(3)
                else:
                    await asyncio.to_thread(srv[0].stop)
                srv[0] = await asyncio.to_thread(starta, srv[0].data)
                cpu = {}
                f2 = json.loads((srv[0].data / "varldslaget.json").read_text())
                print("OMSTART", "SIGKILL" if hårt else "SIGTERM", f"w {före} ⇒ {f2['w']}", f"värld {f['nummer']} ⇒ {f2['nummer']}", flush=True)
            if f["nummer"] >= 3 or f["nummer"] == 1 and f["w"] > SLUT * 86400 or f["nummer"] == 2 and START and f["w"] > 0.3 * 86400:
                break
    finally:
        stop.set()
        await asyncio.wait(tasks, timeout=15)
        srv[0].stop()
        for k in kaptener:
            print(f"kapten {k.i}: inne {k.inne} gånger, {k.nycklar} nycklar, {k.overfarter} överfarter, nej: {dict(k.why)}")
        print("larm:", len(larm), *(f"\n  {sagda[x]}× {x}" for x in larm))
asyncio.run(main())
