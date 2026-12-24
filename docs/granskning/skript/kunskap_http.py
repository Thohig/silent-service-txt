"""Punkt 4 över nätet: tre kaptener mot en riktig lokal server. Allt de får, /k114/omraden, /k114/halsa och felbeskeden söks igenom efter de andras
nycklar, hasharna i datamappens filer, saltet, havets frö och sanningens id:n.

    cd <main>; K114_KOD=$PWD python <granskning>/skript/kunskap_http.py
"""
import asyncio
import gzip
import json
import re
import urllib.error
import urllib.request

import gemensamt as G


def find(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            yield from find(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from find(v, key)


async def main():
    srv = G.Lokal(lyft=True, fore="")
    texts = {}
    try:
        ks = []
        for i in range(3):
            k = G.Klient(srv, f"10.0.{i}.1")
            k.keep = True
            await k.enter("karibien" if i < 2 else "norska")
            assert k.hello, k.error
            ks.append(k)
        for t in ("tid 10", "periskopdjup", "periskop", "status", "begär omplacering B-130", "ladda tub 7 med x", "fel prov av ett fel"):
            for k in ks:
                await k.order(t)
            await asyncio.sleep(1.5)
        fel = []
        async def wrong(player, area, **more):
            x = G.Klient(srv, "10.0.9.1", player)
            x.keep = True
            await x.enter(area, **more)
            fel.extend(x.msgs)
            await x.close()
        await wrong(ks[0].player, "norska")             # har redan en båt i ett annat hav
        await wrong(None, "atlantis")
        await wrong("x", "karibien")
        await wrong(None, "karibien", player_hash="1")
        await wrong(None, "kola")
        x = G.Klient(srv, "10.0.9.2")
        x.keep = True
        await x.enter("clyde")
        for bad in ('{"op":"command","a":["avfyra s ٣"]}', ):
            await x.ws.send(bad)
        await asyncio.sleep(2)
        print("order med siffran ٣:", x.error, "stängd:", x.task.done())
        fel += x.msgs
        for raw in ("{", "[]", '{"op":"join","code":"AAAA"}', '{"op":"enter","area":5,"player":"a"}', '{"op":"hej"}'):
            from websockets.asyncio.client import connect
            async with connect(srv.url) as ws:
                await ws.send(raw)
                try:
                    fel.append(await asyncio.wait_for(ws.recv(), 5))
                except Exception as e:
                    fel.append(repr(e))
        await asyncio.sleep(20)
        http = {}
        for p in ("omraden", "halsa", "admin", "../salt", "omraden?x=1"):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/k114/{p}") as r:
                    http[p] = r.read().decode()
            except urllib.error.HTTPError as e:
                http[p] = f"{e.code} {e.read().decode()}"
        for i, k in enumerate(ks):
            texts[f"kapten {i}"] = "\n".join(k.msgs)
        texts["fel"] = "\n".join(fel)
        texts["http"] = json.dumps(http, ensure_ascii=False)
        print("halsa:", http["halsa"][:400])
        print("omraden:", http["omraden"][:1500])
        print("övrigt:", {p: h[:60] for p, h in http.items() if p not in ("halsa", "omraden")})
        print("felbesked:", *sorted({m[:200] for m in fel if '"error"' in m or "hello" not in m and "push" not in m}), sep="\n   ")
        for k in ks:
            await k.close()
        await asyncio.sleep(3)
    finally:
        srv.stop()
    secret, ids, seeds = {}, set(), set()
    for p in srv.data.rglob("*"):
        if not p.is_file() or p.name.endswith((".py", ".pyc", ".lock")):
            continue
        d = p.read_bytes()
        d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
        if p.name == "salt":
            secret[d.hex()] = secret[d.decode("latin1").strip()] = "saltet"
        t = d.decode("utf8", "ignore")
        for h in re.findall(r"\b[0-9a-f]{64}\b", t):
            secret[h] = secret[h[:12]] = f"hash i {p.name}"
        for h in re.findall(r'"(?:spelare|adress|mot)": "([0-9a-f]{8,16})"', t):
            secret[h] = f"kort hash i {p.name}"
        if p.name.endswith(".json.gz") and p.parent.name == "omraden":
            s = json.loads(t)
            seeds |= {str(v) for v in find(s, "seed") if isinstance(v, int) and abs(v) > 9999}
            seeds |= {str(v) for v in find(s, "_seed") if isinstance(v, int) and abs(v) > 9999}
            ids |= {v for v in find(s, "id") if isinstance(v, str) and re.fullmatch(r"[A-ZÅÄÖ]+\d*(-\d+)?", v)}
    print("hemligheter att söka:", len(secret), "frön:", len(seeds), "id:n:", len(ids), sorted(ids)[:40])
    for who, t in texts.items():
        got = [f"{v}: {k[:12]}…" for k, v in secret.items() if k and k in t]
        got += [f"frö {s}" for s in seeds if re.search(rf"(?<![\d.]){s}(?!\d)", t)]
        got += [f"id {i}" for i in ids if re.search(rf"(?<![A-Za-z0-9ÅÄÖåäö-]){re.escape(i)}(?![A-Za-z0-9åäö])", t)]
        got += [f"nyckeln till kapten {j}" for j, k in enumerate(ks) if k.player in t and who != f"kapten {j}"]
        print(f"{who}: {len(t)} tecken:", got or "inget")
    print("stderr:", srv.loggen()[-500:])


asyncio.run(main())
