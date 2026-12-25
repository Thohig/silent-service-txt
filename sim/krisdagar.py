"""Krisen dag för dag (E3, sanning): de verkliga dagarna 22–28 oktober 1962 i världens epok (`epok.Epoch`).

Epoken har lägena (fred, kris, krig, och `avtal` när krisen löstes); här står dagarna i dem. Varje dag har ett klockslag i
världstid (`Day.w`, UTC), ett kort telegram från staben och fiendens beredskap den dagen (`Day.floor`, golvet i
`area.Readiness`: fler jagare den 27, den svarta lördagen). Dagarna går bara medan läget är kris: har kriget kommit (`epok.tips`,
`utbrottet.py`) är de över. Den 22 (karantänen utlyst) och den 28 (överenskommelsen) är lägesbyten och har sina telegram i `epok.PHASE_TEXT`.

Skådeplatsen lägger telegrammet i kön till båtarna (`campaign.WorldTheatre.crisis_day`), och bara den nyaste dagens står kvar
där: en båt som varit borta en dag får läget, inte en veckas nyheter. Ett hav som öppnas mitt i krisen börjar på dagens
beredskap utan telegram (`catch_up`).

Radio Moskva i världen (`moscow`) följer epoken och inte bara almanackan: i ett krig som började den 25 sänder Moskva det
kriget. Scenarierna har sina sändningar i `broadcasts.py`. Texterna är historiens i korthet; kriget är spelets.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .bevis import broadcast
from .broadcasts import BROADCASTS, Broadcast, broadcasts_for
from .kennedy import MOSCOW_ANSWERS_S
from .utbrottet import BLAME, CAUSE_S, CAUSES, SILENT_S, WARNED_S, WARNING, WARNINGS, WORLD_UTC_S, utc
from .utbrottet import BROADCASTS as OUTBREAK_BROADCASTS

if TYPE_CHECKING:
    from .campaign import WorldTheatre
    from .epok import Epoch
    from .world import World


@dataclass(frozen=True)
class Day:
    day: int
    w: int
    floor: float                    # beredskapens golv från och med nu (karantänens är 1,0, `epok.CRISIS_FLOOR`)
    text: str
    not_in: tuple[str, ...] = ()    # haven där ett annat telegram säger det
    own: tuple[tuple[str, str], ...] = ()   # (havet, dess egen text): under isen och i Clyde finns varken jagare eller flyg

    def words(self, key: str, area: str) -> str | None:
        """Telegrammet i havet `key`, eller None där ett annat säger det."""
        return None if key in self.not_in else dict(self.own).get(key, self.text).format(area=area.upper())


HOLD = "VAPEN FÅR ENDAST ANVÄNDAS I SJÄLVFÖRSVAR."
DAYS = (
    Day(23, utc(23, 12), 1.0,
        "FRÅN HUVUDSTABEN. SOVJETREGERINGEN AVVISAR KARANTÄNEN. FLOTTAN HAR HÖJD BEREDSKAP, OCH ALL PERMISSION ÄR INDRAGEN. "
        f"FORTSÄTT ER UPPGIFT I {{area}}. {HOLD}"),
    Day(24, utc(24, 14), 1.0,
        "FRÅN HUVUDSTABEN. USA:S KARANTÄN MOT KUBA HAR TRÄTT I KRAFT. AMERIKANSKA ÖRLOGSFARTYG STOPPAR FARTYG PÅ VÄG DIT. "
        f"UNDVIK KONTAKT MED DEM. {HOLD}", not_in=("karibien",)),       # där säger linjens telegram det
    Day(25, utc(25, 8), 1.5,
        "FRÅN HUVUDSTABEN. USA:S STRATEGISKA STYRKOR ÄR I HÖGSTA BEREDSKAP. RÄKNA MED FLER JAGARE OCH MER FLYG I {area}. "
        f"FÖRBLI OUPPTÄCKT. {HOLD}", own=(
            ("nord3", "FRÅN HUVUDSTABEN. USA:S STRATEGISKA STYRKOR ÄR I HÖGSTA BEREDSKAP. RÄKNA MED ATT AMERIKANSKA UBÅTAR SÖKER UNDER "
                      f"ISEN I {{area}}. FÖRBLI OUPPTÄCKT. {HOLD}"),
            ("clyde", "FRÅN HUVUDSTABEN. USA:S STRATEGISKA STYRKOR ÄR I HÖGSTA BEREDSKAP. RÄKNA MED FLER PATRULLBÅTAR I {area}. "
                      f"FÖRBLI OUPPTÄCKT. {HOLD}"))),
    Day(26, utc(26, 22), 1.5,
        "FRÅN HUVUDSTABEN. REGERINGARNA FÖRHANDLAR. FIENDENS BEREDSKAP ÄR OFÖRÄNDRAD. GÖR INGET SOM KAN TOLKAS SOM ETT "
        f"ANFALL. {HOLD}"),
    Day(27, utc(27, 15, 20), 3.0,
        "FRÅN HUVUDSTABEN. ETT AMERIKANSKT SPANINGSPLAN HAR SKJUTITS NED ÖVER KUBA. KRIG KAN BRYTA UT NÄR SOM HELST. FIENDEN "
        "SÖKER MED ALLA JAGARE OCH ALLT FLYG I {area}. GÅ DJUPT OCH TYST. SÄND BARA DET NÖDVÄNDIGA. ÖPPNA INTE ELD UTAN ATT "
        "VARA ANGRIPEN MED SKARPA VAPEN.", own=(
            ("nord3", "FRÅN HUVUDSTABEN. ETT AMERIKANSKT SPANINGSPLAN HAR SKJUTITS NED ÖVER KUBA. KRIG KAN BRYTA UT NÄR SOM HELST. FIENDENS "
                      "UBÅTAR SÖKER UNDER ISEN I {area}. GÅ DJUPT OCH TYST. SÄND BARA DET NÖDVÄNDIGA. ÖPPNA INTE ELD UTAN ATT VARA "
                      "ANGRIPEN MED SKARPA VAPEN."),
            ("clyde", "FRÅN HUVUDSTABEN. ETT AMERIKANSKT SPANINGSPLAN HAR SKJUTITS NED ÖVER KUBA. KRIG KAN BRYTA UT NÄR SOM HELST. ALLA "
                      "PATRULLBÅTAR ÄR UTE I {area}. GÅ DJUPT OCH TYST. SÄND BARA DET NÖDVÄNDIGA. ÖPPNA INTE ELD UTAN ATT VARA "
                      "ANGRIPEN MED SKARPA VAPEN."))),
)


def floor_at(w: int) -> float:
    """Beredskapens golv vid världstiden w i krisen."""
    return next((d.floor for d in reversed(DAYS) if d.w <= w), 1.0)


def catch_up(epoch: Epoch, world: World, theatre: WorldTheatre) -> None:
    """Havet börjar, eller läses in, mitt i krisen: dagens beredskap gäller redan, utan telegram."""
    epoch.days_w = epoch.base_s + world.time
    theatre.readiness.raise_floor(world.time, floor_at(epoch.days_w))


def step(epoch: Epoch, world: World, theatre: WorldTheatre) -> None:
    """Från `Epoch.step` medan läget är kris: dagarna som kommit sedan sist. Har flera hunnit komma sägs bara den sista."""
    if epoch.days_w is None:            # ett hav sparat före dagarna
        catch_up(epoch, world, theatre)
        return
    w = epoch.base_s + world.time
    new = [d for d in DAYS if epoch.days_w < d.w <= w]
    epoch.days_w = w
    if new:
        theatre.crisis_day(world, new[-1].floor, new[-1].words(epoch.key, theatre.area_name),
                           drop=() if _warned(epoch, world.time) else (WARNING,))       # en gammal varning säger inget längre


def _warned(epoch: Epoch, now: int) -> bool:
    """Kan den senaste varningen gälla än? Så länge som ett utbrott kan dröja efter den (UT7)."""
    return bool(epoch.warnings) and now - epoch.warnings[-1][1] <= WARNED_S[1]


def warn(epoch: Epoch, world: World, theatre: WorldTheatre, day: int) -> None:
    """Läget hårdnar (UT7): stabens telegram, med ett eget slag i kön: det och dagens telegram tar inte bort varandra. Fiendens
    beredskap rörs inte."""
    epoch.warnings.append((day, world.time))
    if day in WARNINGS:
        theatre.crisis_day(world, None, WARNINGS[day].staff, kind=WARNING)


# --------------------------------------------------------------------------- Radio Moskva
# Dagarna som `broadcasts.BROADCASTS` inte har (scenarierna spelar dem inte), och överenskommelsen
CRISIS_BROADCASTS = {
    23: (Broadcast(23, "Говорит Москва. Советское правительство отвергает блокаду Кубы.",
                   "Här är Moskva. Sovjetregeringen avvisar blockaden mot Kuba."),
         Broadcast(23, "Говорит Москва. Увольнение из Вооружённых Сил приостановлено.",
                   "Här är Moskva. Hemförlovningen ur de väpnade styrkorna är inställd.")),
    25: (Broadcast(25, "Говорит Москва. Советский Союз поддерживает предложение о переговорах в Организации Объединённых Наций.",
                   "Här är Moskva. Sovjetunionen stöder förslaget om förhandlingar i Förenta nationerna."),
         Broadcast(25, "Говорит Москва. Советские суда получили приказ избегать района блокады.",
                   "Här är Moskva. Sovjetiska fartyg har fått order att undvika blockadområdet.")),
    26: (Broadcast(26, "Говорит Москва. Никита Сергеевич Хрущёв направил послание президенту Соединённых Штатов.",
                   "Här är Moskva. Nikita Sergejevitj Chrusjtjov har sänt ett brev till USA:s president."),
         Broadcast(26, "Говорит Москва. Советский Союз за мирное решение кризиса.",
                   "Här är Moskva. Sovjetunionen vill lösa krisen med fredliga medel.")),
}
AGREEMENT_BROADCASTS = (
    Broadcast(28, "Говорит Москва. Послание Хрущёва президенту Кеннеди: ракеты на Кубе будут демонтированы и возвращены домой.",
              "Här är Moskva. Chrusjtjovs brev till president Kennedy: robotarna på Kuba monteras ned och förs hem."),
    Broadcast(28, "Говорит Москва. Соединённые Штаты обязались не нападать на Кубу. Мир сохранён.",
              "Här är Moskva. USA har lovat att inte anfalla Kuba. Freden är bevarad."),
)

# allt hallåmannen säger i radiohytten, scenariernas dagar och krisens: det som spelas in (web/spela_in_radio.py)
SPOKEN = tuple(b for b in (*BROADCASTS, *(b for day in CRISIS_BROADCASTS.values() for b in day), *AGREEMENT_BROADCASTS,
                            *OUTBREAK_BROADCASTS) if b.ru)


def _utc_day(w: int) -> int:
    return (w + WORLD_UTC_S) // 86400


def day_began(epoch: Epoch, now: int) -> int:
    """När krisens dag nu började, i havets tid: den senaste i `DAYS`, eller krisen själv."""
    return max([epoch.phase_t, *(t for d in DAYS if (t := d.w - epoch.base_s) <= now)])


def moscow_waits(epoch: Epoch, now: int) -> bool:
    """Har Kennedy nyss talat? Moskva svarar först dagen därpå (KT1), och nämner inget om krisen dessförinnan."""
    from .epok import CRISIS
    return epoch.phase == CRISIS and now - epoch.phase_t < MOSCOW_ANSWERS_S


def moscow(epoch: Epoch, now: int) -> list[Broadcast]:
    """Sändningarna nu, efter världens läge och dag. I krisen och kriget byter de efter världstiden, i alla haven på en gång."""
    from .epok import AGREEMENT, CRISIS, WAR
    day = epoch.day(now)
    if epoch.phase == AGREEMENT:
        return list(AGREEMENT_BROADCASTS)
    if epoch.phase == WAR:              # krigets egna dagar, räknade från utbrottet: först tiger Moskva
        n, age = max(0, _utc_day(epoch.base_s + now) - _utc_day(epoch.base_s + epoch.phase_t)), now - epoch.phase_t
        if (cause := CAUSES.get(epoch.cause() or "")) is not None:      # ingen spelare tippade det (UT7): sedan säger Moskva varför
            if age < SILENT_S:
                n = 0
            elif n == 0 or age < CAUSE_S:
                return [cause.moscow, BLAME]
        return broadcasts_for(28 + n)
    if moscow_waits(epoch, now):
        return broadcasts_for(21)
    if epoch.phase == CRISIS:
        day = next((d.day for d in reversed(DAYS) if d.w <= epoch.base_s + now), 22)
        today = list(CRISIS_BROADCASTS.get(day) or broadcasts_for(day))
        if (b := broadcast(epoch, day_began(epoch, now))) is not None:       # bilderna och banden kaptenerna sänt (RA4)
            today = [b, *(x for x in today if x != b)]
        if epoch.warnings and (d := epoch.warnings[-1])[0] in WARNINGS and (d[1] >= day_began(epoch, now) or _warned(epoch, now)):
            # läget hårdnar (UT7): dagen ut, och minst så länge varningen kan gälla
            today = [WARNINGS[d[0]].moscow, *today]
        return today
    return broadcasts_for(min(day, 21))
