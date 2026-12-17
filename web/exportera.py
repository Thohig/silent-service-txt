"""Det webbklienten tar ur Python i stället för att skriva av: orden den hanterar själv, talets konstanter, de
ryska formlerna och provvärden för formateringen.

    uv run python web/exportera.py            # skriver web/client/src/ord.json
    uv run python web/exportera.py --kolla    # säger till (kod 1) om filen inte stämmer

Klientens eget färgval (`COLOUR_WORDS`) står här, eftersom terminalen inte har det. Källorna: vyregistret (`ui/views.py`), sjökortets teckenförklaring (`ui/chart.py`), ljud- och talorden (`ui/app.py`), talnivåerna och talets takt
(`ui/audio.py`), ordlistan (`sim/russian.py`) och kvaliteten (`sim/reports.py`). Formateringens provvärden
räknas med `sim/fmt.py`, så att klientens `format.ts` provas mot samma avrundning.
`tests/test_klientkontrakt.py` vaktar att filen är aktuell och att inget klientord är en order.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "client" / "src" / "ord.json"

# Klientens färgval (docs/PLAN_VARLDEN_D3.md beslut 9): bara webbklienten har det, terminalen har sina egna färger.
COLOUR_WORDS = {"färger": "byt", "färger ljusa": "ljusa", "färger mörka": "morka"}

FORMAT_VALUES = (0.0, 0.04, 0.05, 0.06, 0.15, 0.25, 0.35, 0.45, 1.25, 2.5, 3.95, 4.05, 5.249999999999999, 6.2,
                 9.96, 12.75, -0.25, 359.4, 359.5, 359.6, 0.5, 1.5, 2.5001, 180.5, 44.5, 45.5, 720.3, -1.0)


def data() -> dict:
    from sim import fmt, overview, systems
    from sim.reports import Quality
    from sim.russian import WORDS
    from ui import app, audio, chart, views

    vyer = []
    for v in views.REGISTRY:
        vyer.append({
            "ord": sorted(v.words),
            "namn": v.name,
            "skarm": v.screen.__name__ if v.screen else None,
            "atgard": v.word_action,
            "tab": None if v.tab is None else ("starpom" if v.screen and v.screen.__name__ == "CabinScreen" else "alltid"),
        })
    return {
        "vyer": vyer,
        "ljudord": sorted(app.SOUND_WORDS),
        "talord": dict(sorted(app.SPEECH_WORDS.items())),
        "fargord": COLOUR_WORDS,
        "talnivaer": list(audio.LEVELS),
        "talniva_rang": audio.LEVEL_RANK,
        "talniva_standard": audio.DEFAULT_LEVEL,
        "talniva_text": audio.LEVEL_TEXT,
        "upprepa_s": audio.REPEAT_S,
        "komprimerad_takt": audio.COMPRESSED_SCALE,
        "snabb_takt": audio.FAST_SCALE,
        "kortkvittens": {"sv": audio.SHORT_ACK, "ru": audio.SHORT_ACK_RU},
        "max_ko": audio.MAX_QUEUE,
        "gammal_s": audio.STALE_S,
        "roll_takt": audio.ROLE_RATE,
        "standard_takt": audio.DEFAULT_RATE,
        "ryska": {w.latin: w.cyrillic for w in WORDS.values()},
        "kvalitet": [q.label for q in sorted(Quality)],
        # tillstånden (sim/systems.py) som klassnamn i klienten, och lägespanelernas ordning
        "tillstand": {"ok": systems.OK, "info": systems.INFO, "av": systems.OFF, "varning": systems.WARN,
                      "fara": systems.DANGER},
        "lagespaneler": list(overview.PANELS),
        # sjökortets teckenförklaring (ui/chart.py LEGEND): tecknet, stilen och ordet
        "teckenforklaring": [list(x) for x in chart.LEGEND],
        "format": [[x, fmt.nm(x), fmt.kn(x), fmt.fmt_course(x)] for x in FORMAT_VALUES],
    }


def render() -> str:
    return json.dumps(data(), ensure_ascii=False, indent=1) + "\n"


def client_words() -> list[str]:
    d = data()
    return [w for v in d["vyer"] for w in v["ord"]] + d["ljudord"] + list(d["talord"]) + \
        [f"tal {lv}" for lv in d["talnivaer"]] + list(d["fargord"])


def main() -> int:
    text = render()
    if "--kolla" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print(f"{OUT.relative_to(ROOT)} stämmer inte: kör `uv run python web/exportera.py`")
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
