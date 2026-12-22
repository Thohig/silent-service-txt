"""Kommandotornet och luckan som rum (R5, båten som karta): på djupet mörker och kondens, på periskopdjup sjön mot
tornet och en strimma ljus ur periskopet, i ytläge luckan, ljuset och vädret. Ur djupet och det som syns och hörs där
kaptenen står; aldrig vad som finns därute (det är utsikten). Texterna är mallar i `rooms.TEXT`."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .. import rooms
from ..ownship import PERISCOPE_DEPTH

if TYPE_CHECKING:
    from .bridge import BridgeWatch

RUNOFF_S = 30           # vattnet rinner av däck så länge efter att vi brutit ytan
SPRAY_FROM_B = 5        # sjön slår ned genom luckan
SLAP_FROM_B = 3         # sjön hörs mot tornet på periskopdjup
COLD_M = 120.0          # plåten är iskall
SEA_FULL_B = 6          # vinden och sjön låter för fullt

LIGHT = {"dag": "Dagsljuset faller ned längs lejdaren.", "skymning": "Ett grått ljus står i öppningen.",
         "nautisk": "Bara en blek strimma himmel i öppningen.", "natt": "Öppningen är lika svart som tornet."}
SCOPE = {"dag": "Ur periskopet faller en rund fläck dagsljus.", "skymning": "Ur periskopet kommer ett svagt, grått ljus.",
         "nautisk": "I periskopet är det nästan natt.", "natt": "I periskopet är det svart."}

rooms.register({
    "tower.dark": lambda d: "Mörkt så när som på en röd lampa. Ingen har något att göra här på djupet.",
    "tower.damp": lambda d: "Kondensen rinner längs plåten och droppar från luckan."
    + (" Stålet är iskallt." if d["cold"] else ""),
    "tower.shut": lambda d: "Luckan är stängd. " + ("Sjön slår mot tornet." if d["sea"] else "Vattnet kluckar mot tornet."),
    "tower.scope": lambda d: SCOPE[d["phase"]] + (" Det regnar på glaset." if d["weather"] == "rain" else
                                                  " Det är dimma därute." if d["weather"] == "fog" else ""),
    "tower.broach": lambda d: "Tornet bryter ytan. Vattnet forsar längs plåten.",
    "tower.runoff": lambda d: "Vattnet rinner av däck och tornet. Luckan droppar.",
    "tower.manning": lambda d: "Ratten i luckan vrids. Trycket släpper med en suck.",
    "tower.open": lambda d: "Luckan är öppen. " + LIGHT[d["phase"]],
    "tower.air": lambda d: {"rain": "Regnet droppar ned för lejdaren.", "fog": "Dimman ligger rå i öppningen."}.get(
        d["weather"], "Luften är frisk och luktar salt."),
    "tower.spray": lambda d: "Sjön slår över bryggan och ned genom luckan.",
    "tower.clearing": lambda d: "Alla ned! Stövlar på lejdaren, och luckan slår igen över den siste.",
})


def items(st: BridgeWatch) -> list:
    """Raderna och ljudets läge i tornet."""
    own, now, env = st.own, st.now, st.world.env
    s, sea = own.sys, 0 if env.ice is not None else env.sea_state
    sky = {"phase": env.light(now).phase, "weather": env.showers.kind if env.showers is not None else None}
    loud = min(1.0, 0.2 + 0.8 * sea / SEA_FULL_B)
    if not own.surfaced:
        if own.broached(now):
            return [rooms.line("tower.broach", tone="warn"), rooms.Cue("sjo", loud),
                    rooms.Cue("avrinning", 0.6, max(0, st.broach_t))]
        if own.state.depth > PERISCOPE_DEPTH:
            return [rooms.line("tower.dark"), rooms.line("tower.damp", {"cold": own.state.depth >= COLD_M}),
                    rooms.Cue("kondens", 0.6)]
        out = [rooms.line("tower.shut", {"sea": sea >= SLAP_FROM_B}), rooms.Cue("sjo", 0.4 * loud)]
        if s.periscope_until > now:
            out.append(rooms.line("tower.scope", sky))
        return out
    out = [rooms.Cue("sjo", loud)]
    if 0 <= now - st.surfaced_t <= RUNOFF_S:
        out += [rooms.line("tower.runoff"), rooms.Cue("avrinning", 1.0, st.surfaced_t)]
    if s.bridge == "clearing":
        return [*out, rooms.line("tower.clearing", tone="alarm")]
    if s.bridge != "manned":
        return [*out, rooms.line("tower.manning") if s.bridge == "manning" else
                rooms.line("tower.shut", {"sea": sea >= SLAP_FROM_B})]
    out += [rooms.line("tower.open", sky), rooms.line("tower.air", sky), rooms.Cue("vind", loud)]
    if sea >= SPRAY_FROM_B:
        out.append(rooms.line("tower.spray", tone="warn"))
    return out
