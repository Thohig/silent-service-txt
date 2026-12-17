"""Server för ett rum med flera båtar:  uv run server.py [--rum duell-ovning] [--seed N] [--port 8714]

Spelarna ansluter med  uv run main.py --anslut [värd:port] ; varje anslutning får nästa lediga båt.
Bara för samma dator eller ett betrott nät (ingen inloggning, ingen kryptering)."""
import argparse
import asyncio
import random

from sim.net import DEFAULT_PORT, serve
from sim.scenario import ROOMS


def main() -> None:
    p = argparse.ArgumentParser(description="K-114 – server för flera båtar i samma hav")
    p.add_argument("--rum", choices=list(ROOMS), default="duell-ovning", help="rummet: " + ", ".join(ROOMS))
    p.add_argument("--seed", type=int, default=None, help="slumpfrö")
    p.add_argument("--host", default="127.0.0.1", help="adressen att lyssna på (standard bara denna dator)")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = p.parse_args()
    seed = args.seed if args.seed is not None else random.randrange(1_000_000)
    rd = ROOMS[args.rum]

    def ready(port: int) -> None:
        print(f"{rd.title}: {len(rd.build(random.Random(seed)))} båtar, frö {seed}.", flush=True)
        print(f"Anslut med:  uv run main.py --anslut {args.host}:{port}   (Ctrl+C stänger rummet)", flush=True)

    try:
        asyncio.run(serve(args.rum, seed, args.host, args.port, ready=ready))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
