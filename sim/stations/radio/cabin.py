"""Radiohytten som rum (R4, båten som karta): morsen vid sambandstillfället, dechiffreringen, rapporten som sänds, Radio
Moskva och nyheterna på tavlan. Ur radions station och kunskapen, aldrig ur staben eller världen: vad telegrammet säger
står här först när det är läst (`radio.message`), och grupperna i hörlurarna går till alla båtar, så de säger inget om
att något är till oss. Texterna är mallar i `rooms.TEXT`; `Cue` är läget för ljudet.

Inget här ändrar spelet: grupperna på pappret räknas fram ur sekunden de kom, och Moskva i högtalaren räknas ur
dagen och klockan (ordern `radio moskva` går för sig och står som remsa i loggen)."""
from __future__ import annotations

from hashlib import sha256
from typing import TYPE_CHECKING

from ... import rooms
from ...broadcasts import broadcasts_for, day_now, first_day, order_day
from ...crisis_story import FACTS, facts_for
from ...dispatch import BASE_S, GROUP_S
from ...epok import PEACE
from ...krisdagar import AGREEMENT_BROADCASTS, moscow
from ...ownship import ANTENNA_DEPTH
from .common import LISTEN_S, RECEIVE_S, TELEGRAM_GLOW_S, VLF_RECEIVE_S

if TYPE_CHECKING:
    from .station import RadioStation

DECODE_F = 0.7          # så stor del av mottagningen är morse; resten slås grupperna upp i kodboken
GROUP_EVERY_S = 4       # en femsiffergrupp på kortvåg; långvågen är långsammare
VLF_GROUP_EVERY_S = 20
GROUPS_SHOWN = 6        # de senaste grupperna på pappret
WORRY_S = 10            # från så lång sändning kan pejlnätet ta oss (`DF_MIN_S` i enemy.py) …
CAUGHT_S = 25           # … och från så lång gör det det säkert
MOSCOW_EVERY_S = 180    # Moskva byter inslag i högtalaren
MUSIC_FROM_S = 90       # … och efter så lång tid i varje inslag musik, till nästa nyhet (SU1)
MUSIC_TO_DAY = 27       # från den 27 oktober ingen musik: då väntar Moskva på det värsta, och sedan är det krig

rooms.register({
    "radio.morse": lambda d: "Morse i hörlurarna: " + " ".join(d["groups"]) + ". Pennan följer med."
    if d["groups"] else "Sambandstillfället är öppet. Tonen söks upp i bruset.",
    "radio.to_all": lambda d: "Grupperna går till alla båtar i havet. Om något är till oss syns först när de är uppslagna.",
    "radio.vlf": lambda d: "Flytkabeln är ute. Långvågen är långsam, varje grupp kommer för sig.",
    "radio.decode": lambda d: "Mottagningen är över. Grupperna slås upp i kodboken, en rad i taget.",
    "radio.fresh": lambda d: "Telegrammet ligger utskrivet på bordet. Bläcket är inte torrt.",
    "radio.window": lambda d: "Sambandstillfället är öppet, men antennen når inte upp. Hörlurarna är tysta.",
    "radio.next": lambda d: f"Nästa sambandstid är skriven med krita: {d['clock']}.",
    "radio.tx": lambda d: f"Vår rapport går ut i etern, grupp {d['n']} av {d['of']}.",
    "radio.tx.head": lambda d: "Sändaren är på. Anropet går ut.",
    "radio.tx.worry": lambda d: "Alla ser på klockan. Nu kan de pejla oss.",
    "radio.tx.caught": lambda d: "För länge i luften. Deras pejlstationer har haft tid på sig.",
    "radio.dial": lambda d: "Ratten vrids genom bruset, efter Moskva.",
    "radio.intercept": lambda d: "Amerikanska röster i bruset. Det som går att uppfatta skrivs ned.",
    "radio.moscow": lambda d: f"Ur högtalaren: »{d['text']}«",
    "radio.music": lambda d: "Ur högtalaren, musik: Suliko.",
    "radio.kennedy": lambda d: "Ur högtalaren Kennedys röst, genom bruset. Radiomannen skriver med.",
    "radio.kennedy.tape": lambda d: "Bandet med Kennedys tal ligger bredvid mottagaren.",
    "radio.moscow.silent": lambda d: "Ur högtalaren bara bärvågen. Moskva sänder ingenting.",
    "radio.deaf": lambda d: "Så här djupt når inga stationer. Bara brus.",
    "radio.ice": lambda d: "Antennen kommer inte upp genom isen. Bara brus.",
    "radio.broken": lambda d: "Mottagaren är död. Kåpan är av och rören ligger på bordet.",
    "radio.board": lambda d: "På tavlan: " + ". ".join(d["facts"]) + ".",
    "radio.war": lambda d: "Överst på tavlan, understruket: krig.",
})


def groups(window: int, elapsed: int, every: int) -> list[str]:
    """De senaste femsiffergrupperna på pappret: samma sekund ger samma grupper, och ingen ström i spelet rörs."""
    n = elapsed // every
    numbers = (int(sha256(f"grupp:{window}:{i}".encode()).hexdigest(), 16) for i in range(max(0, n - GROUPS_SHOWN), n))
    return [f"{x % 100_000:05d}" for x in numbers]


def _receiving(st: RadioStation) -> list | None:
    """Sambandstillfället: morsen på masten eller kabeln, och dechiffreringen i slutet av mottagningen."""
    i = st.window_pending()
    if i is None or st.windows[i] > st.now:
        return None
    up = st.own.state.depth <= ANTENNA_DEPTH and st.masts_free
    if up:
        done, total, every = st._listen, RECEIVE_S, GROUP_EVERY_S
    elif st.cable:
        done, total, every = st._vlf, VLF_RECEIVE_S, VLF_GROUP_EVERY_S
    else:
        return [rooms.line("radio.window", tone="warn")]
    if done >= DECODE_F * total:
        return [rooms.line("radio.decode", tone="warn")]
    out = [rooms.line("radio.morse", {"groups": groups(st.windows[i], done, every)}, "warn")]
    out.append(rooms.line("radio.to_all" if up else "radio.vlf"))
    return [*out, rooms.Cue("morse", 1.0)]


def _sending(st: RadioStation) -> list:
    """Vår egen sändning, och oron när den går över det som pejlnätet behöver."""
    e, r = st.now - st._tx_start, st._tx
    out = [rooms.line("radio.tx.head", tone="warn") if e < BASE_S or r is None else
           rooms.line("radio.tx", {"n": min(r.groups, (e - BASE_S) // GROUP_S + 1), "of": r.groups}, "warn")]
    if e >= CAUGHT_S:
        out.append(rooms.line("radio.tx.caught", tone="alarm"))
    elif e >= WORRY_S:
        out.append(rooms.line("radio.tx.worry", tone="warn"))
    return [*out, rooms.Cue("sandare", 1.0)]


def _set(st: RadioStation) -> list:
    """Mottagaren när inget annat pågår: Moskva på antenndjup, brus längre ned. Bruset ligger på raden också under musiken: klienten
    tystar det medan klippet går (`musikenGar`), så att det är kvar när ett larm bryter musiken och när den är slut."""
    if st.own.state.depth > ANTENNA_DEPTH:
        return [rooms.line("radio.deaf"), rooms.Cue("kortvagsbrus", 0.2)]
    if not st.masts_free:
        return [rooms.line("radio.ice"), rooms.Cue("kortvagsbrus", 0.2)]
    b = _on_air(st)
    if _music(st, b):
        return [rooms.line("radio.music"), rooms.Cue("kortvagsbrus", 0.4)]
    return [rooms.line("radio.moscow", {"text": b.sv}) if b.ru else rooms.line("radio.moscow.silent"), rooms.Cue("kortvagsbrus", 0.4)]


def _on_air(st: RadioStation):
    """Inslaget i högtalaren just nu (utan tal: bara bärvågen)."""
    epoch = st.world.epoch
    on = moscow(epoch, st.now) if epoch is not None else broadcasts_for(day_now(_first(st), st.game.start_clock, st.now))
    return on[st.now // MOSCOW_EVERY_S % len(on)]


def may_have_music(b) -> bool:
    """Musik mellan nyheterna, och svagt under dem: inte från den 27 oktober, men igen efter en överenskommelse."""
    return b.from_day < MUSIC_TO_DAY or b in AGREEMENT_BROADCASTS


def _music(st: RadioStation, b) -> bool:
    """Spelar Moskva musik just nu, mellan nyheterna? Aldrig i krig, jagade eller vid torpedlarm, och inte medan Kennedy talar.
    Klippet är `web/suliko.py`; nyheten är densamma som förut, så inget i spelet rörs."""
    k = st.game.knowledge
    return bool(b.ru) and st.now % MOSCOW_EVERY_S >= MUSIC_FROM_S and may_have_music(b) \
        and not (k.at_war()[0] or k.hunted(st.now) or k.torpedo_alarm(st.now) or st._speech_waits())


def hears_moscow(st: RadioStation) -> bool:
    """Sitter kaptenen i hytten och hör Moskva tala i högtalaren? Då tiger Moskva inte (`moscow_t`, zampolitens fråga)."""
    from ..starpom import FirstOfficer
    if st.game.station(FirstOfficer).captain_at != "radiohytt" or st.tx_done_t is not None:
        return False
    return bool(_on_air(st).ru)


def _first(st: RadioStation) -> int | None:
    sc = st.game.scenario
    return first_day(sc) if sc else None


def _board(st: RadioStation) -> list:
    """Nyheterna om krisen så som de är kända ombord: till den dag ordern skrevs eller vi senast hörde något, på
    antennen eller i ett telegram. Det som står på tavlan stryks inte när båten går ned."""
    first = _first(st)
    if first is None:
        return []
    k = st.game.knowledge
    heard = max([st.air_t or 0, *(t.t for t in k.telegrams)])
    # den som gick in senare i ett världshav har en order med dagens datum, långt efter havets första dag
    day = max(day_now(first, st.game.start_clock, heard), order_day(st.game.scenario.secret_order or "") or first)
    # världens hav (E3): karantänen står på tavlan först när staben eller talet sagt den, vilken dag det än är
    if k.fleet.phase == PEACE and st.speech is None:
        day = min(day, 21)
    facts = [FACTS[i].sv for i in facts_for(day)]
    out = [rooms.line("radio.war", tone="warn")] if k.at_war()[0] else []
    return out + ([rooms.line("radio.board", {"facts": facts}, "dim")] if facts else [])


def items(st: RadioStation) -> list:
    """Raderna och ljudets läge i radiohytten."""
    out: list = []
    receiving = _receiving(st)
    if st.own.sys.health["radio"] < 0.3:
        out.append(rooms.line("radio.broken", tone="warn"))
    elif st.tx_done_t is not None:
        out += _sending(st)
    elif receiving is not None:
        out += receiving
    elif st._listen_until is not None:
        out += [rooms.line("radio.dial"), rooms.Cue("ratten", 1.0, st._listen_until - LISTEN_S)]
    elif st._intercept_until is not None:
        out += [rooms.line("radio.intercept", tone="warn"), rooms.Cue("kortvagsbrus", 0.8)]
    elif st.speech_playing():
        out += [rooms.line("radio.kennedy", tone="warn"), rooms.Cue("kortvagsbrus", 0.4)]
    else:
        out += _set(st)
    if any(t.kind == "telegram" and st.now - t.t <= TELEGRAM_GLOW_S for t in st.game.knowledge.telegrams[-3:]):
        out.append(rooms.line("radio.fresh", tone="warn"))
    if st.speech is not None:                   # klientens knapp följer raden
        out.append(rooms.line("radio.kennedy.tape", tone="dim"))
    nxt = next((w for w in st.windows if w > st.now), None)
    if nxt is not None and receiving is None:
        out.append(rooms.line("radio.next", {"clock": st.game.clock_str(nxt)[:5]}))
    return out + _board(st)
