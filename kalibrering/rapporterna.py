"""Vad kaptenens rapporter leder till (RA1, RA2, `sim/svaret.py`): del av `varld.py takt` med medbåtar (`medbatar=0,3`).

Räknar spelarens fulla rapporter och rapporter om en kontakt, hur många som bar något staben bryr sig om, hur många som fick en
följd inom en timme i speltid (`sim/foljder.py`: vilken, och om telegrammet om den nått båten), och hur följderna slutade. Går också i
ett träd utan följderna: då är de noll, och bara stabens gamla begäran om konvojen räknas."""
from __future__ import annotations

from collections import Counter

from sim.events import TelegramReceived

WITHIN_S = 3600
WORDS = ("KONVOJ", "transport", "tank", "jagare", "patrull", "ubåt")


class Answers:
    def __init__(self, g) -> None:
        self.g, self.n, self.rows, self.telegrams = g, 0, [], []
        g.bus.subscribe(TelegramReceived, lambda e: self.telegrams.append((g.now, e.text)))

    def step(self) -> None:
        """Varje sekund: rapporterna som sänts sedan sist."""
        m, me = self.g.world.mission, self.g.boat.id
        reports, by = m.get("reports", []), m.get("report_truth", [])
        for r, truth in zip(reports[self.n:], by[self.n:]):
            if truth.get("boat") == me and r.kind in ("full", "contact"):
                want = r.convoy is not None or any(w in c.classification and "sovjetisk" not in c.classification for c in r.contacts for w in WORDS)
                self.rows.append({"n": r.number, "t": self.g.now, "kind": r.kind, "want": want})
        self.n = min(len(reports), len(by))

    def summary(self) -> dict:
        noted = self.g.world.mission.get("foljder", {}).get(self.g.boat.id, {})
        for r in self.rows:
            r["what"] = noted.get(str(r["n"]))
            told = [t - r["t"] for t, text in self.telegrams if t >= r["t"] and f"RAPPORT NR {r['n']} " in text]
            r["told"] = told[0] if told else None
        th = self.g.scenario.theatre
        ends = [(f.state, f.result, f.receiver == f.boat, bool(f.receiver)) for f in getattr(th, "followups", ()) if f.boat == self.g.boat.id]
        return {"rows": self.rows, "ends": ends, "convoy": sum("FÖLJ KONVOJEN" in x for _, x in self.telegrams)}


def report(rows: list[dict], hours: float) -> None:
    """Raderna i ett läge (fas, bot, antal medbåtar)."""
    all_ = [x for r in rows if "answers" in r for x in r["answers"]["rows"]]
    if not all_:
        return
    want = [x for x in all_ if x["want"]]
    got = [x for x in all_ if x["what"]]
    soon = [x for x in got if x["told"] is not None and x["told"] <= WITHIN_S]
    ends = Counter(f"{e[1] or e[0]}{' (egen)' if e[2] else ''}" for r in rows for e in r["answers"]["ends"])
    print(f"     rapporter {len(all_)} ({len(all_) / hours:.2f} i timmen), med något staben vill veta mer om {len(want)}; följd {len(got)} "
          f"({100 * len(got) / max(1, len(want)):.0f} % av dem), sagd till kaptenen inom en timme {len(soon)}: "
          f"{dict(Counter(x['what'] for x in got))}; slut {dict(ends)}; konvojbegäran {sum(r['answers']['convoy'] for r in rows)}")
