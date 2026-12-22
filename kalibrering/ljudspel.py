"""Hur ofta ljuden hörs i webbklienten (L1): ja-boten i världens hav, uppspelad genom klientens riktiga ljudbord.

Två steg. Python spelar havet som servern öppnar det (`snabbvarld.epoch_game`) och skriver det klienten får och låter av:
rapporterna, `SoundHeard`, `OwnSoundMade` och läget, med verklig tid i två lägen ur samma spel: tid 1 (speltiden) och tid 10
(tio gånger, men varje larm sänker till tid 1 och kaptenen höjer igen efter 2 min). `web/client/mat_ljud.mjs` packar
sedan `src/ljud/ljudbord.ts` och räknar vad det spelar. Ingen lyssnar: det är siffror, inte en bedömning av hur det låter.

Användning (från repots rot):
  uv run python kalibrering/ljudspel.py [område=karibien,norska,clyde,nord3] [frön=1,2] [timmar=4] [ut=.matning/ljud] [rum=torpedrum]
  node web/client/mat_ljud.mjs .matning/ljud [--klient SÖKVÄG/web/client] [--ping viktiga|alla|av] [--json]

`rum=` ställer kaptenen i en avdelning hela spelet (R1–R6: rummens ljud); han går tillbaka dit om något flyttat honom.
`--klient` pekar på en annan version av klienten (ett arbetsträd av en äldre commit): samma händelser, före och efter.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from kalibrering.snabbvarld import epoch_game
from kalibrering.varld import Captain, parse_seeds
from sim import wire
from sim.events import OwnSoundMade, ReportDelivered, SoundHeard

DEFAULTS = {"område": "karibien,norska,clyde,nord3", "frön": "1,2", "timmar": "4", "ut": ".matning/ljud", "rum": ""}
FAST = 10                  # tidskomprimeringen kaptenen vill ha
RAISE_AFTER_S = 120        # ett larm sänker till tid 1; så länge dröjer det innan kaptenen höjer igen
STATUS_EVERY_S = 10
WALK = {"torpedrum": "torpedrummet", "kojer": "kojerna", "radiohytt": "radiohytten", "maskinrum": "maskinrummet", "torn": "tornet"}


def record(args: tuple) -> str:
    """Ett spel till en fil: rader [verklig tid i tid 1, verklig tid i tid 10, sort, värdet på tråden]."""
    area, seed, hours, out, room = args
    g = epoch_game(area, seed)
    cap = Captain("ja")
    cap.begin(g)
    rows: list = []
    real = [0.0, 0.0]

    def note(kind: str, value) -> None:
        rows.append([round(real[0], 2), round(real[1], 2), kind, wire.encode(value)])

    g.bus.subscribe(ReportDelivered, lambda e: (cap.feed(g, e), note("rapport", e.report)))
    g.bus.subscribe(SoundHeard, lambda e: note("hort", e))
    g.bus.subscribe(OwnSoundMade, lambda e: note("eget", e))
    low = 0
    before = None
    for i in range(int(hours * 3600)):
        if g.over:
            break
        if g.time_scale < FAST:
            low += 1
            if low > RAISE_AFTER_S:
                g.set_time_scale(FAST, "order")
                low = 0
        view = None
        if room:
            if g.rooms().at != room:
                g.command(f"gå {WALK[room]}")
            view = g.rooms()
        if i % STATUS_EVERY_S == 0 or view is not None and view.cues != before:
            note("lage", [g.status(), g.heard_contacts(), view, g.now])
            before = view.cues if view is not None else None
        real[0] += 1.0
        real[1] += 1.0 / max(1, g.time_scale)
        g.tick()
        cap.step(g)
    path = Path(out) / f"{area}-{seed}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump({"omrade": area, "fro": seed, "timmar": round(real[0] / 3600, 2), "slut": str(g.over)[:60],
                   "langd": real, "rader": rows}, f, ensure_ascii=False)
    return f"{path}: {real[0] / 3600:.1f} h speltid, {real[1] / 60:.0f} min i tid {FAST}, {len(rows)} rader"


def main(argv: list[str]) -> None:
    a = dict(DEFAULTS)
    for x in argv:
        k, _, v = x.partition("=")
        if k not in a or not v:
            raise SystemExit(f"okänt argument: {x} (område= frön= timmar= ut= rum=)")
        a[k] = v
    jobs = [(o, s, float(a["timmar"]), a["ut"], a["rum"]) for o in a["område"].split(",") for s in parse_seeds(a["frön"])]
    with ProcessPoolExecutor(max_workers=min(4, len(jobs))) as ex:
        for line in ex.map(record, jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
