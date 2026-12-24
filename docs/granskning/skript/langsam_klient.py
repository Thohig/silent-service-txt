"""En klient som slutar läsa (telefonen i fickan på ett dåligt nät, eller någon som vill störa): vad märker de andra i havet?

    … langsam_klient.py [område=clyde] [lasande=0]
Två ärliga kaptener spelar; en tredje går in med en liten mottagningsbuffert och läser inte. Skriver de ärligas längsta lucka och
havets tid per verklig sekund, före och medan den tysta är inne.
"""
import asyncio
import json
import socket
import sys
import time

import gemensamt as G


async def main(area):
    srv = G.Lokal(seed=3)
    try:
        a, b = G.Klient(srv, "198.51.100.1"), G.Klient(srv, "198.51.100.2")
        await a.enter(area)
        await b.enter(area)
        print("inne:", bool(a.hello), bool(b.hello), a.error, b.error)
        await a.order("tid 5")
        await b.order("tid 5")

        async def measure(name, seconds):
            await asyncio.sleep(0.1)
            a.gap = b.gap = 0.0
            n0, t0 = a.now, time.monotonic()
            worst, last, prev = 0.0, time.monotonic(), a.now
            while time.monotonic() - t0 < seconds:
                await asyncio.sleep(0.05)
                if a.now != prev:
                    worst, last, prev = max(worst, time.monotonic() - last), time.monotonic(), a.now
            worst = max(worst, time.monotonic() - last)
            print(f"{name}: havets tid stod som längst {worst:.1f} s, luckan i sändningarna {a.gap:.1f} / {b.gap:.1f} s, "
                  f"{(a.now - n0) / seconds:.1f} spelsekunder per sekund", flush=True)
        await measure("utan den tysta", 15)

        async def silent(k):
            from websockets.asyncio.client import connect
            import secrets
            s = socket.socket()
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048)
            s.connect(("127.0.0.1", srv.port))
            s.setblocking(False)
            ws = await connect(srv.url, sock=s, max_size=None, max_queue=1, additional_headers={"X-Forwarded-For": f"203.0.113.{k}"},
                               ping_interval=None)
            await ws.send(json.dumps({"op": "enter", "area": area, "player": secrets.token_urlsafe(16), "kvitterar": True}))
            ws.transport.pause_reading()
            return ws
        await silent(1)
        await measure("en tyst går in och läser inte", 45)

        async def again():
            """Samma tysta som kommer tillbaka varje gång servern kopplat bort den (sidan ansluter av sig själv)."""
            while True:
                try:
                    ws = await silent(9)
                    await asyncio.sleep(5)
                    ws.transport.abort()
                except Exception:
                    await asyncio.sleep(0.5)
        t = asyncio.ensure_future(again())
        await measure("en tyst som kommer tillbaka var 5:e s", 45)
        t.cancel()
        ws = [await silent(k) for k in (2, 3, 4)]
        await measure("tre till", 60)
        print(srv.loggen()[-1500:])
    finally:
        srv.stop()

asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "clyde"))
