"""Torpedrummet som rum (R2, båten som karta): tuberna, omladdningen steg för steg, skottet och trådens trumma, så
som de syns och hörs för den som står där. Ur stationens egna tuber och torpeder (`TorpedoRoom`), aldrig ur världen:
var torpeden är därute vet ingen i rummet. Texterna är mallar i `rooms.TEXT`; `Cue` är läget för ljudet."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ... import rooms
from .common import RELOAD_CLANK_S, RELOAD_QUIET_S, RELOAD_S

if TYPE_CHECKING:
    from .station import TorpedoRoom

LOAD_IN_F = 0.5         # så stor del av laddningen är torpeden på väg in i röret (från första slammern)
LOAD_SET_F = 0.85       # … och sedan kablarna och gyrot; resten är kontrollen före bakluckan
CHAIN_EVERY_S = 10      # kättingen rasslar så ofta medan torpeden lyfts
DONE_S = 15             # bakluckan har slagit igen så nyss
SHOT_S = 8              # stöten, tryckluften och vattnet
DRAIN_S = 60            # röret töms och durken är våt
WIRE_CUT_S = 60         # trumman har stannat så nyss


def _type(t: str, n: int = 1) -> str:
    return {"T-5": "T-5 (kärnladdning)", "övning": "övningstorped" + ("er" if n > 1 else "")}.get(t, t)


def _tube_word(tubes: list[int]) -> str:
    names = [str(n) for n in tubes]
    return ("tub " if len(names) == 1 else "tuberna ") + (", ".join(names[:-1]) + " och " if names[1:] else "") + names[-1]


def _tube(n: int, load: str | None, loading: str | None) -> str:
    return f"{n} " + (f"laddas med {_type(loading)}" if loading else _type(load) if load else "tom")


def _tubes(d: dict) -> str:
    return "Tuberna: " + ", ".join(_tube(*t) for t in d["tubes"]) + "."


def _racks(d: dict) -> str:
    left = [f"{n} {_type(t, n)}" for t, n in d["stock"] if n > 0]
    return "I ställen ligger " + ", ".join(left) + "." if left else "Ställen är tomma."


rooms.register({
    "torp.tubes": _tubes,
    "torp.racks": _racks,
    "torp.load.lift": lambda d: f"Tub {d['tube']}: bakluckan står öppen. " + (
        "Kättingen är lindad i trasor, torpeden lyfts en länk i taget och ingen talar." if d["quiet"]
        else "Torpeden lyfts ur stället, kättingen rasslar."),
    "torp.load.in": lambda d: f"Tub {d['tube']}: torpeden förs in i röret" + (
        ", långsamt, med händerna mot stålet." if d["quiet"] else ", rulle för rulle."),
    "torp.load.set": lambda d: f"Tub {d['tube']}: kablarna ansluts och gyrot ställs in"
    + (", i viskningar." if d["quiet"] else "."),
    "torp.load.check": lambda d: f"Tub {d['tube']}: allt kontrolleras en gång till innan bakluckan stängs.",
    "torp.load.done": lambda d: f"Bakluckan till tub {d['tube']} " + (
        "trycks igen, nästan utan ljud." if d["quiet"] else "slår igen.") + " Tuben är laddad.",
    "torp.shot": lambda d: "En stöt genom durken. Tryckluften väser tillbaka in i rummet, det slår lock för öronen och vattnet dånar i "
    + _tube_word(d["tubes"]) + ".",
    "torp.drain": lambda d: f"Vattnet rinner ur {_tube_word(d['tubes'])}. Durken är våt.",
    "torp.wire": lambda d: f"Trumman vid tub {d['tube']} snurrar, tråden löper ut genom röret.",
    "torp.wire_off": lambda d: f"Trumman vid tub {d['tube']} har stannat. Tråden är av.",
    "torp.level": lambda d: "Allt är klart för skott. De väntar på att durken ska bli rak.",
})


def _loading(t, now: int) -> tuple[list, list]:
    """Steget i omladdningen och ljudet: lyftet till första slammern, sedan in i röret, kablarna och kontrollen."""
    total = RELOAD_QUIET_S if t.quiet else RELOAD_S
    start = t.ready_t - total
    e, level = now - start, 0.4 if t.quiet else 1.0
    d = {"tube": t.n, "quiet": t.quiet}
    if e < RELOAD_CLANK_S:
        step = "torp.load.lift"
        cues = [rooms.Cue("katting", level, start + e // CHAIN_EVERY_S * CHAIN_EVERY_S)]
    else:
        f = e / total
        step = "torp.load.in" if f < LOAD_IN_F else "torp.load.set" if f < LOAD_SET_F else "torp.load.check"
        cues = []
    return [rooms.line(step, d, "warn")], cues


def items(st: TorpedoRoom) -> list:
    """Raderna och ljudets läge i torpedrummet."""
    now = st.now
    out: list = [rooms.Cue("torpedrum", 0.5)]
    runs = st.finished + st.in_water
    fresh = [r for r in runs if 0 <= now - r.launch_t <= DRAIN_S]
    if shot := [r for r in fresh if now - r.launch_t <= SHOT_S]:
        out += [rooms.line("torp.shot", {"tubes": sorted({r.tube for r in shot})}, "alarm"),
                rooms.Cue("skott_inne", 1.0, max(r.launch_t for r in shot))]
    elif fresh:
        out.append(rooms.line("torp.drain", {"tubes": sorted({r.tube for r in fresh})}))
    if st._await_level is not None:
        out.append(rooms.line("torp.level", tone="warn"))
    for r in st.in_water:
        if r.wired:
            out.append(rooms.line("torp.wire", {"tube": r.tube}))
    if any(r.wired for r in st.in_water):
        out.append(rooms.Cue("tradtrumma", 0.6))
    for r in runs:
        if not r.wired and r.wire_end_t is not None and 0 <= now - r.wire_end_t <= WIRE_CUT_S:
            out.append(rooms.line("torp.wire_off", {"tube": r.tube}))
    for t in st.tubes:
        if t.loading:
            lines, cues = _loading(t, now)
            out += lines + cues
        elif t.load and 0 < t.ready_t <= now <= t.ready_t + DONE_S:
            out += [rooms.line("torp.load.done", {"tube": t.n, "quiet": t.quiet}),
                    rooms.Cue("baklucka", 0.4 if t.quiet else 1.0, t.ready_t)]
    out.append(rooms.line("torp.tubes", {"tubes": [(t.n, t.load, t.loading) for t in st.tubes]}))
    out.append(rooms.line("torp.racks", {"stock": list(st.inventory.items())}))
    return out
