"""Patrullrapporten (B1): starpoms korta berättelse om patrullen, först i slutrapporten.

Tre till fem meningar ur det besättningen vet: loggboken (`Logbook`, det rapporterade och kaptenens order) och kunskapen
(`Knowledge`: kontakterna, jakterna). Aldrig sanningen, aldrig dess id:n. Byggs när patrullen slutar och sparas inte.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from .fmt import count, hours
from .knowledge import HUNT_JOIN_S, Hunt
from .reports import Quality

if TYPE_CHECKING:
    from .knowledge import Knowledge
    from .logbook import Logbook

HUNT_MIN_S = 10 * 60        # en kortare jakt är ingen mening värd
MOST = 2                    # så många händelser mellan kontakterna och slutet

JUST_ASKED_S = 10 * 60      # slutade patrullen så nära efter frågan har den inget svar
CHOICE = {"up": "vi gick upp", "fired": "vi sköt"}
# hur det slutade, efter tiden först i meningen: {area}, {depth}
ENDINGS = {
    "transferred": "lämnade vi {area} på väg till nästa område",
    "patrol_done": "lämnade vi {area} på stabens order",
    # bara i äldre sparfiler
    "forced": "låg vi i ytläge med fienden omkring oss, och patrullen var slut",
    "quit": "avbröt kaptenen patrullen",
    "nuclear": "hade vi avfyrat kärnladdningen, och patrullen var slut",
    "lost": "slutar loggboken, {depth}",
    **dict.fromkeys(("peace_shot", "neutral_sunk", "own_boat_sunk", "nuclear_other", "epoch_over"),
                    "kallade staben hem oss"),
    **dict.fromkeys(("reported", "recon_done", "photo_taken", "recorded", "clyde_done", "trial_done"),
                    "var uppgiften löst"),
}
ENDED = "var patrullen slut"


class _When:
    """Tiden först i en mening: datumet när dagen är ny i berättelsen, annars bara klockan."""

    def __init__(self, day: Callable[[int], int | None], clock: Callable[[int], str]):
        self.day, self.clock = day, clock
        self.last: int | None = None

    def __call__(self, t: int) -> str:
        day, clock = self.day(t), self.clock(t)[:5].replace(":", ".")
        new, self.last = day != self.last, day
        if day is None or not new:
            return f"klockan {clock}"
        return f"den {day} oktober klockan {clock}" if day <= 31 else f"den {day - 31} november klockan {clock}"


def _sentence(text: str) -> str:
    return text[0].upper() + text[1:] + "."


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " och " + items[-1]


def _contacts(k: Knowledge) -> str:
    if not k.tracks:
        return "vi hörde inga andra fartyg"
    n = len(k.tracks)
    sure = [tr for tr in k.tracks.values() if tr.class_quality >= Quality.GOD]
    hunters = sum("jagare" in tr.classification or "patrullbåt" in tr.classification for tr in sure)
    subs = sum("ubåt" in tr.classification and not tr.friendly for tr in sure)
    among = [text for text in ("en konvoj" if k.convoy is not None else "",
                               count(hunters, "jagare eller patrullbåt", "jagare eller patrullbåtar", neuter=False)
                               if hunters else "",
                               count(subs, "främmande ubåt", "främmande ubåtar", neuter=False) if subs else "") if text]
    link = ": " if k.convoy is None and hunters + subs == n else ", bland dem "
    return f"plottet hade {count(n, 'kontakt', 'kontakter', neuter=False)}" + (link + _and(among) if among else "")


def _hunt(h: Hunt, n: int) -> str:
    drops = [f"{count(m, 'fällning', 'fällningar', neuter=False)} {what}"
             for m, what in ((h.signals, "med övningsladdningar"), (h.real, "med skarpa sjunkbomber")) if m]
    return f"fick fienden kontakt med oss och jagade oss i {_length(h)}" \
        + (f", med {_and(drops)}" if drops else "") + (f"; det var den längsta av {count(n, '', 'jakter')}" if n > 1 else "")


def _length(h: Hunt) -> str:
    s = h.last - h.t0
    return hours(s) if s >= 5400 else count(round(s / 60), "minut", "minuter", neuter=False)


def _asked(log: Logbook, k: Knowledge, t: int, now: int) -> str:
    """Zampolitens fråga och vad vi gjorde, medan den jakten pågick."""
    text = "tog zampoliten upp frågan om kärnladdningen"
    over = max([h.last for h in k.hunts if h.t0 <= t] or [t]) + HUNT_JOIN_S
    if log.choice is not None and log.choice[1] <= over:
        return f"{text}, och {CHOICE[log.choice[0]]}"
    return text if now - t < JUST_ASKED_S else f"{text}, och vi höll ut"


def patrol_report(log: Logbook, k: Knowledge, *, boat: str, area: str, now: int, outcome: str, depth: float,
                  day: Callable[[int], int | None]) -> list[str]:
    """Meningarna, i tidsordning. `day`: dagen räknad från oktober (None: ordern har inget datum)."""
    when, c = _When(day, log.clock), log.counts
    out = [_sentence(f"{when(log.start_t)} började {boat} patrullen i {area}"), _sentence(_contacts(k))]
    events: list[tuple[int, int, str]] = []         # (vikt, tid, det som hände)
    if c["council.raised"] and (t := log.first("council.raised")) is not None:
        events.append((0, t, _asked(log, k, t, now)))
    if c["torp.fired"] and (t := log.first("torp.fired")) is not None:
        n = c["torp.run.hit"]
        heard = f"; torpedrummet räknade till {count(n, 'träff', 'träffar', neuter=False)}" if n else ""
        shots = count(c["torp.fired"], "torped", "torpeder", neuter=False)
        events.append((1, t, (f"sköt vi {shots}" if c["torp.fired"] == 1 else f"sköt vi den första av {shots}") + heard))
    # en jakt som började före patrullen (vakten före kaptenen) räknas från dess början
    hunts = [Hunt(max(h.t0, log.start_t), h.last, [d for d in h.drops if d[0] >= log.start_t]) for h in k.hunts]
    hunts = [h for h in hunts if h.last - h.t0 >= HUNT_MIN_S]
    if hunts:
        h = max(hunts, key=lambda h: h.last - h.t0)
        events.append((2, h.t0, _hunt(h, len(hunts))))
    if c["radio.sent"] and (t := log.last("radio.sent")) is not None:
        n = c["radio.sent"]
        events.append((3, t, "sände vi en rapport till staben" if n == 1 else
                       f"sände vi den senaste av {count(n, 'rapport', 'rapporter', neuter=False)} till staben"))
    for _, t, text in sorted(sorted(events)[:MOST], key=lambda e: e[1]):
        out.append(_sentence(f"{when(t)} {text}"))
    out.append(_sentence(f"{when(now)} " + ENDINGS.get(outcome, ENDED).format(
        area=area, depth="i ytläge" if depth < 8 else f"på {round(depth)} meters djup")))
    return out
