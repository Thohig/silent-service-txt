"""Servern för flera båtar.

    uv run python -m server [--port 8802] [--host 127.0.0.1] [--alla-origin] [--data MAPP]
        lobbyn över websocket (`server/app.py`), som på den gemensamma servern: rum med kod, vägen /k114, och
        världens områden (`server/omrade.py`), en process per område, sparade i MAPP/omraden
        (standard `$STATE_DIRECTORY` på servern, annars ~/.local/state/k114)
    uv run python -m server --tcp [--rum duell-ovning] [--seed N] [--port 8714]
        ett rum över TCP på samma dator (`sim/net.py`), för utvecklingen: uv run main.py --anslut

`--valj-hav` låter klienten välja hav (`"area": "karibien"`), för proven och mätningarna: på den riktiga servern väljer alltid staben
(UT9), och med `STATE_DIRECTORY` (tjänsten där) startar servern inte med den.

Bara `https://thohig.github.io` får öppna en websocket; `--alla-origin` släpper in alla (bara på den egna datorn).
"""
import argparse
import asyncio
import os
import random
from pathlib import Path

from sim.net import DEFAULT_PORT, serve as serve_tcp
from sim.scenario import ROOMS

from .app import ORIGINS, PREFIX, run
from .felplats import quiet


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m server", description="K-114 – servern för flera båtar")
    p.add_argument("--tcp", action="store_true", help="ett rum över TCP på samma dator (utveckling)")
    p.add_argument("--rum", choices=list(ROOMS), default="duell-ovning", help="--tcp: rummet")
    p.add_argument("--seed", type=int, default=None, help="slumpfrö: rummet med --tcp, annars världens nya hav (e2e-provet)")
    p.add_argument("--host", default="127.0.0.1", help="adressen att lyssna på (standard bara denna dator)")
    p.add_argument("--port", type=int, default=None, help=f"standard 8802, med --tcp {DEFAULT_PORT}")
    p.add_argument("--data", type=Path, default=None, help="mappen där världens områden sparas")
    p.add_argument("--alla-origin", action="store_true", help="websocket från vilken sida som helst (utveckling)")
    p.add_argument("--valj-hav", action="store_true", help="klienten får välja hav (utveckling, proven): aldrig på den riktiga servern")
    args = p.parse_args()
    if args.valj_hav and os.environ.get("STATE_DIRECTORY"):
        p.error("--valj-hav går inte på den riktiga servern: där väljer staben havet")
    try:
        if args.tcp:
            seed = args.seed if args.seed is not None else random.randrange(1_000_000)
            port = args.port or DEFAULT_PORT

            def ready(port: int) -> None:
                print(f"{ROOMS[args.rum].title}: frö {seed}.", flush=True)
                print(f"Anslut med:  uv run main.py --anslut {args.host}:{port}   (Ctrl+C stänger)", flush=True)
            asyncio.run(serve_tcp(args.rum, seed, args.host, port, ready=ready))
        else:
            port = args.port or 8802

            def ready(port: int) -> None:
                print(f"Lobbyn lyssnar: ws://{args.host}:{port}{PREFIX}, hälsan http://{args.host}:{port}{PREFIX}/halsa",
                      flush=True)
            quiet()                                  # bara platsen i koden i loggen, aldrig felets text (ST2)
            asyncio.run(run(args.host, port, None if args.alla_origin else ORIGINS, ready=ready, data=args.data,
                            seed=args.seed, choose_sea=args.valj_hav))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
