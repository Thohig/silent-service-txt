"""Starta ubåtssimulatorn:  uv run main.py [--seed N] [--scenario NAMN] [--tyst] [--anslut VÄRD:PORT]"""
import argparse

from sim.scenario import SCENARIOS
from ui.app import SubApp


def main() -> None:
    p = argparse.ArgumentParser(description="K-114 – textbaserad ubåtssimulator, 1962")
    p.add_argument("--seed", type=int, default=None, help="slumpfrö för reproducerbart scenario")
    p.add_argument("--scenario", choices=list(SCENARIOS), default=None,
                   help="hoppa över scenarioväljaren: " + ", ".join(SCENARIOS))
    p.add_argument("--tyst", action="store_true", help="inget ljud (tal och larm)")
    p.add_argument("--anslut", metavar="VÄRD:PORT", nargs="?", const="127.0.0.1",
                   help="spela en båt i ett rum på en server (uv run python -m server --tcp)")
    args = p.parse_args()
    if args.anslut is not None:
        from sim.net import connect
        try:
            game = connect(args.anslut)
        except (OSError, ConnectionError) as e:
            raise SystemExit(f"Kunde inte ansluta till {args.anslut}: {e}")
        SubApp(remote=game, sound=not args.tyst).run()
        return
    SubApp(seed=args.seed, scenario=args.scenario, sound=not args.tyst).run()


if __name__ == "__main__":
    main()
