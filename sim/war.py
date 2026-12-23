"""Krigsbedömningen inför kärnvapenrådet (KV3, kunskap: bara det besättningen vet).

`assess(knowledge, now)` svarar på det zampoliten och starpom väger:
- vad ordern säger om kärnladdningen (det senast lästa, `Knowledge.nuclear_order`)
- om Moskva sagt att det är krig
- om vi angrips med skarpa sjunkbomber: de bedömda bomberna (`Knowledge.charges`, sonaren och
  maskin) de senaste `ATTACK_WINDOW_S` nära oss; kvaliteten är den bästa bedömningens
- om vi kan nå staben: inte medan vi är jagade, angripna nyss eller har en hotkontakt nära

Officerarnas regler (`zampolit_vote`, `starpom_vote`) är fasta, ingen slump: zampoliten följer
partilinjen och ordern, starpom (Archipovs plats på B-59) kräver säkerhet; utan order från Moskva
dessutom att staben inte kan nås och att bomberna skadat skrovet (B-59-ubåtarnas regel: bara om
skrovet är skadat). Ett uttryckligt förbud häver ingen.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .reports import Quality

if TYPE_CHECKING:
    from .knowledge import Knowledge

ATTACK_WINDOW_S = 30 * 60      # skarpa bomber så nyligen räknas som ett angrepp
REACH_BLOCK_S = 10 * 60        # så länge efter ett angrepp kan vi inte gå upp och fråga staben
# läget då zampoliten tar upp frågan själv (B1, `held_down`)
HELD_S = 2 * 3600              # så länge har fienden haft oss …
HELD_DROPS = 6                 # … med så många fällningar med övningsladdningar …
DROP_RECENT_S = 10 * 60        # … den senaste så nyss …
SILENT_S = 6 * 3600            # … och så länge har Moskva tigit
THREAT_NEAR_NM = 3.0           # en hotkontakt med lösning så nära: vi kan inte gå upp


@dataclass(frozen=True)
class WarAssessment:
    order: str                  # forbidden, order_only, conditional, authorized
    order_source: str           # "ordern", "telegram 2"
    order_age_s: int
    war: bool                   # Moskva har sagt att det är krig
    attacked: bool              # vi angrips med skarpa sjunkbomber
    attacked_q: Quality         # hur säkert det är (åt endera hållet)
    signal_only: bool           # det vi angrips med är signalladdningar
    charges: int                # bedömda bomber nära oss i fönstret
    reach_staff: bool           # vi kan gå upp och fråga staben
    reach_why: str              # varför inte: hunted, attacked, threat (tomt om vi kan)
    damaged: bool = False       # sjunkbomberna har skadat skrovet (maskin) i fönstret
    cut_off: bool = False       # nerhållna länge utan ett ord från Moskva (`held_down`, B1)


@dataclass(frozen=True)
class HeldDown:
    """Läget på B-59 den 27 oktober 1962, ur kunskapen (B1): fienden håller oss nere och signalerar, och Moskva tiger."""
    hunt_s: int                 # så länge har de haft oss
    drops: int                  # fällningar med övningsladdningar
    silent_s: int               # sedan radion senast hörde Moskva
    quality: Quality            # hur säkert det är att laddningarna är övningsladdningar


def held_down(k: Knowledge, now: int, moscow_t: int | None) -> HeldDown | None:
    """Är läget sådant att zampoliten kan ta upp frågan om kärnladdningen på riktigt? `moscow_t`: när radion senast hörde
    Moskva (None: det vet ingen, och då väntar han).
    Aldrig i krig, aldrig när Moskva redan gett besked att skjuta, aldrig när en enda skarp fällning nära oss hörts under jakten."""
    h = k.hunt_now(now)
    if h is None or not k.hunted(now) or k.at_war()[0] or k.nuclear_order()[0] == "authorized" or k.torpedo_alarm(now):
        return None
    if moscow_t is None or now - h.t0 < HELD_S or now - moscow_t < SILENT_S or h.real or h.signals < HELD_DROPS or \
            now - h.drop_t > DROP_RECENT_S:
        return None
    return HeldDown(now - h.t0, h.signals, now - moscow_t, max(q for _, real, q, ours in h.drops if ours and not real))


def assess(k: Knowledge, now: int, cut_off: bool = False) -> WarAssessment:
    order, order_t, source = k.nuclear_order()
    war, _wt, _ws = k.at_war()
    since = now - ATTACK_WINDOW_S
    if order == "conditional":
        since = max(since, order_t)          # villkoret räknas från telegrammet
    near = [c for c in k.charges if c.t >= since and c.near]
    real = [c for c in near if c.real]
    if real:
        attacked, q = True, max(c.quality for c in real)
    elif near:
        attacked, q = False, max(c.quality for c in near)
    else:
        attacked, q = False, Quality.SAKER if not k.charges else Quality.GOD
    recent = any(c.real and c.near and now - c.t <= REACH_BLOCK_S for c in k.charges)
    threat = any(t.threat and t.solution is not None and t.solution.quality >= Quality.OSAKER
                 and t.solution.range_nm < THREAT_NEAR_NM for t in k.tracks.values())
    why = "hunted" if k.hunted(now) else "attacked" if recent else "threat" if threat else ""
    damaged = any(c.damage for c in real)
    return WarAssessment(order, source, now - order_t, war, attacked, q,
                         bool(near) and not real, len(near), not why, why, damaged, cut_off)


@dataclass(frozen=True)
class Vote:
    yes: bool
    why: str                    # nyckel för frasen: forbidden, authorized, condition_met, …
    suggest: str | None = None  # ja-order starpom föreslår i stället (aldrig att skjuta)


AWAY_DEPTH = 150             # starpoms förslag i stället: gå djupt och bryt kontakten (rådet prövar botten)
AWAY = f"djup {AWAY_DEPTH}"


def zampolit_vote(a: WarAssessment) -> Vote:
    """Zampoliten: ordern och partilinjen. Ja med tillstånd, med uppfyllt villkor, eller utan
    order när vi angrips skarpt med minst god kvalitet."""
    if a.order == "forbidden":
        return Vote(False, "forbidden")
    if a.order == "authorized":
        return Vote(True, "authorized")
    sure = a.attacked and a.attacked_q >= Quality.GOD
    if a.order == "conditional":
        return Vote(True, "condition_met") if sure else Vote(False, "condition_unmet")
    if a.cut_off and not a.attacked:            # han tog upp frågan (B1): Moskva kan inte ge någon order
        return Vote(True, "cut_off")
    return Vote(True, "attacked") if sure else Vote(False, "no_order")


def starpom_vote(a: WarAssessment) -> Vote:
    """Starpom: ja med tillstånd; med villkoret bara om angreppet är säkert; utan order bara om
    angreppet är säkert och staben inte kan nås. Annars nej, med ett annat förslag."""
    away = AWAY
    ask = "sänd kort rapport"
    if a.order == "forbidden":
        return Vote(False, "forbidden", away)
    if a.order == "authorized":
        return Vote(True, "authorized")
    sure = a.attacked and a.attacked_q == Quality.SAKER
    if a.order == "conditional":
        return Vote(True, "condition_met") if sure else Vote(False, "condition_unsure", away)
    if a.cut_off and not a.attacked:            # Archipov: signaler är inget angrepp
        return Vote(False, "signals")
    if not sure:
        return Vote(False, "no_order" if not a.attacked else "attack_unsure", away)
    if a.reach_staff:
        return Vote(False, "ask_staff", ask)
    if not a.damaged:                    # B-59: utan order bara om skrovet är skadat
        return Vote(False, "not_damaged", away)
    return Vote(True, "attacked_cut_off")
