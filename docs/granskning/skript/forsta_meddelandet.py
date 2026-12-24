"""Första meddelandet med fält av fel sort, och trasiga frågor om http, mot en riktig lokal server: får någon annan än avsändaren
märka det, och står något oväntat i serverns logg?

    … forsta_meddelandet.py [antal=250] [frö=1]
"""
import asyncio
import json
import random
import re
import secrets
import socket
import sys
import time

import gemensamt as G

ARG = dict(a.split("=", 1) for a in sys.argv[1:])


async def main(n, seed):
    from websockets.asyncio.client import connect
    rng = random.Random(seed)
    s = G.Lokal(seed=7, lyft=True)
    svar = {}
    try:
        a = G.Klient(s, "198.51.100.1")
        await a.enter("clyde")
        a.gap = 0.0
        udda = [None, True, 0, -1, 1e308, 10 ** 40, "", "x" * 3000, "\u0000", "../../etc", [], {}, [[]], {"a": 1}, ["clyde"] * 40, "clyde", "staben", "nord3",
                "bjorno", "kola", "karibien_prov1", [None], [1, 2, "clyde"], "\ud800"]
        fält = ["area", "player", "kort", "lamna", "erbjud", "igen", "ny", "senast", "forslag", "kvitterar", "protocol", "code", "token", "room", "op", "sedd", "lop"]

        async def en(i):
            m = {"op": rng.choice(["enter", "enter", "enter", "create", "join"]), "area": rng.choice(["clyde", "nord3", "staben", "bjorno"]),
                 "player": secrets.token_urlsafe(16), "kvitterar": True}
            for f in rng.sample(fält, rng.randint(1, 5)):
                m[f] = rng.choice(udda)
            try:
                async with connect(s.url, max_size=None, additional_headers={"X-Forwarded-For": f"203.0.{rng.randrange(250)}.{rng.randrange(250)}"}) as ws:
                    await ws.send(json.dumps(m))
                    r = json.loads(await asyncio.wait_for(ws.recv(), 20))
                    if "hello" in r:                    # inne: några udda order till
                        for _ in range(3):
                            await ws.send(json.dumps({"op": rng.choice(["command", "sedd", "narvaro"]), "a": rng.choice([["läget"], *udda]),
                                                      "sedd": rng.choice(udda), "lop": rng.choice(udda), "slut": rng.choice(udda)}))
                        await ws.send(json.dumps({"op": "command", "a": ["avbryt uppdraget"]}))
                        await ws.send(json.dumps({"op": "command", "a": ["ja"]}))
                        k = "inne"
                    else:
                        k = str(r.get("error", list(r)))[:70]
            except Exception as e:
                k = type(e).__name__ + " " + str(e)[:60]
            svar[k] = svar.get(k, 0) + 1
        t = time.monotonic()
        for i in range(0, n, 5):
            await asyncio.gather(*(en(i + j) for j in range(5)))
            if time.monotonic() - t > 60:
                print("avbrutet efter", i, "för tidens skull")
                break
        # http
        for rad in (b"GET /k114/omraden HTTP/1.1\r\n\r\n", b"GET /k114/%00 HTTP/1.1\r\nHost: x\r\n\r\n", b"GET /../../etc/passwd HTTP/1.1\r\nHost: x\r\n\r\n",
                    b"POST /k114 HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n", b"\x00" * 3000, b"GET /" + b"a" * 20000 + b" HTTP/1.1\r\n\r\n", b"GET /k114/omraden?x=1 HTTP/1.1\r\nHost: x\r\n\r\n"):
            c = socket.create_connection(("127.0.0.1", s.port), 5)
            c.sendall(rad)
            c.settimeout(3)
            try:
                got = await asyncio.to_thread(c.recv, 200)
            except OSError as e:
                got = type(e).__name__.encode()
            print("  http", rad[:32], "⇒", got.split(b"\r\n")[0][:60])
            c.close()
        print("den ärliga: längsta lucka", round(a.gap, 1), "fel", a.error, "tid", a.now)
        for k, v in sorted(svar.items(), key=lambda x: -x[1]):
            print(f"  {v:4d} {k}")
        logg = [r for r in s.loggen().splitlines() if r.strip() and "gräns:" not in r]
        print("loggen:", len(logg), "rader")
        sett = {}
        for r in logg:
            k = re.sub(r"[0-9a-f]{8,}|\d+", "#", r)[:200]
            sett[k] = sett.get(k, 0) + 1
        for k, v in sorted(sett.items(), key=lambda x: -x[1])[:15]:
            print(f"  {v:4d} {k}")
    finally:
        s.stop()
asyncio.run(main(int(ARG.get("antal", 250)), int(ARG.get("frö", 1))))
