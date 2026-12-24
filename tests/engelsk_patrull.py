"""En patrull på engelska, spelad av en bot som säger ja, frågar och går in i hytten: allt spelaren då läser (rapporterna, vyernas
text, telegrammen, slutrapporten) ska vara engelska. `tests/test_engelsk_patrull.py` kör den; för hand, med det som hittats per rad:

    uv run python tests/engelsk_patrull.py karibien kris 6 1        # området (eller ett scenarios nyckel), skedet, timmar, frö
"""
from __future__ import annotations

import dataclasses
import functools
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from engelska_falt import SVENSKA_ORD, SVENSKA_TECKEN, texter  # noqa: E402

from sim import en  # noqa: E402

# egna order, en i taget: allt en kapten frågar och gör någon gång (på engelska, som han skriver dem)
FRAGOR = ("situation", "overview", "position", "engine room", "damage report", "torpedo room", "tubes", "trim report", "radio traffic", "radio", "help",
          "help steering", "help search", "help weapons", "help radio", "help boat", "help cabin", "help russian", "recommendations", "current",
          "sounding", "ice picture", "periscope", "radar", "go active", "S-1", "S-2", "solution S-1", "firing solution S-1", "trail S-1",
          "attack S-1", "report S-1", "send report", "request mission", "request caribbean", "ask for time", "nuclear council",
          "fire at S-1", "launch decoy", "go to the torpedo room", "go to the radio room", "to the control room", "coarse 090", "flubb",
          "starpom has the conn", "go to the cabin", "directive patrol", "directive trail S-1", "directive call always",
          "time to radio schedule", "carry on", "answer the phone", "status report", "I have the conn", "radio moscow", "monitor traffic",
          "take a fix", "star sight", "bottom fix", "creep motor", "turbine", "surface", "depth 100", "speed 5", "antenna depth", "course 200",
          "all stop", "speed 5", "bottom", "depth 60", "load tube 7 with SET-53", "pump the bilges", "repair rudder first", "turn in",
          "wardroom", "end patrol", "no")
# det i vyerna som bara är nycklar (klienten väljer färg, bild eller ord efter dem), och svensk text som klienten får ur sin egen tabell
NYCKELFALT = frozenset({"visible", "phase", "area", "to", "kind"})
# slutrapportens uppgifter: klienten visar namnet utan numret (web/client/src/vyer/remsor.ts)
UTAN_NUMMER = "slutet.war.tasks.name"
LJUDET = "rooms.cues.name"
OK = re.compile(r"\bone meter\b|Ö\d+")                # engelska, och vakens beteckning på kortet
FALT = frozenset({"_typ", "speech"})


_ORD = re.compile(r"[^\W\d_]{3,}")


@functools.cache
def _bara_svenska() -> frozenset[str]:
    """Orden som bara står på ordbokens svenska sida: "vrak" och "klar", men inte "radar" eller "Skye"."""
    sv, eng = ({w.lower() for t in sida for w in _ORD.findall(t)} for sida in (en.ord().keys(), en.ord().values()))
    return frozenset(sv - eng - {w.lower() for typ in en.fraser().values() for t in texter(typ) for w in _ORD.findall(t)})


def svensk(text: str) -> bool:
    text = OK.sub("", text)
    return bool(SVENSKA_TECKEN.search(text) or SVENSKA_ORD.search(text) or any(w.lower() in _bara_svenska() for w in _ORD.findall(text)))


def _strangar(x, vag=""):
    if isinstance(x, str):
        yield vag, x
    elif dataclasses.is_dataclass(x):
        for f in dataclasses.fields(x):
            if f.name not in FALT:
                yield from _strangar(getattr(x, f.name), f"{vag}.{f.name}")
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _strangar(v, f"{vag}.{k}")
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            yield from _strangar(v, vag)


class Lasare:
    """Det en kapten på engelska får se av ett spel (`host`), och det som inte blev engelska: {var: {texten}}."""

    def __init__(self, host) -> None:
        self.host, self.tolk = host, en.Tolk(host)
        self.fel: dict[str, set[str]] = {}
        self.sett: set[tuple[str, str]] = set()
        self.typer: set[str] = set()

    def _fel(self, var: str, text: str) -> None:
        self.fel.setdefault(var, set()).add(text)

    def handelser(self) -> None:
        from sim.events import GameEnded, ReportDelivered
        for e in self.host.drain():
            ny = self.tolk.event(e)
            if isinstance(ny, ReportDelivered):
                r = ny.report
                self.typer.add(r.type)
                for t in (r.text, *_bara(r.table), *_bara(r.table_header)):
                    if svensk(t):
                        self._fel(f"rapport {r.type}", t)
            elif isinstance(ny, GameEnded):
                self.vyn("slutet", ny.summary)
                self.vyn("slutet", ny.outcome)

    def vyerna(self) -> None:
        for namn, v in self.tolk.vyer(self.host.views()).items():
            self.vyn(namn, v)

    def vyn(self, namn: str, v) -> None:
        for vag, t in _strangar(v):
            if (vag, t) in self.sett or not re.search(r"[A-Za-zåäöÅÄÖ]{2}", t):
                continue
            self.sett.add((vag, t))
            if vag.rsplit(".", 1)[-1] in NYCKELFALT and t.replace("_", "").isalnum() and t == t.lower():
                continue
            if f"{namn}{vag}" == LJUDET:                 # ljudets namn i `rumsmix.json`, aldrig ett ord på skärmen
                continue
            if f"{namn}{vag}" == UTAN_NUMMER:
                t = t.rsplit(" ", 1)[0]
            if svensk(ut := en.tr(t)):
                self._fel(f"{namn}{vag}", f"{t}  =>  {ut}" if ut != t else t)


def _bara(x):
    return [t for _, t in _strangar(x or ())]


def oppna(vad: str, fas: str, fro: int, batar: int = 2):
    """(spelen, världen) för ett område i ett skede, eller för ett scenario."""
    from sim.area import AREAS
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.scenario.varld import world_patrol_room
    from sim.sea import Sea
    if vad not in AREAS or fas == "scenario":
        return [Game(build_scenario(vad, random.Random(fro)), seed=fro)]
    from kalibrering.varldsorakel import world_state
    scs = world_patrol_room(random.Random(fro), AREAS[vad], boats=batar, epoch=True, state=world_state(fas))
    sea = Sea(scs[0].world)
    spelen = [Game(sc, seed=fro, sea=sea) for sc in scs]
    for n in range(batar):
        sea.rest(n)
    for n in range(batar):
        sea.wake(n, fresh=True)             # som när kaptenen går in: båten får sin plats och sin order
    return spelen


def spela(vad: str, fas: str = "scenario", timmar: float = 3.0, fro: int = 1, var: int = 120) -> tuple[Lasare, list]:
    """Spela, och läs allt. `var`: sekunder mellan botens egna order."""
    from sim.remote import GameHost
    spelen = oppna(vad, fas, fro)
    g = spelen[0]
    lasare = Lasare(GameHost(g))
    g.registry.engelska = True
    rng = random.Random(fro)
    fragor: list[str] = []
    for t in range(int(timmar * 3600)):
        if g.over:
            break
        for s in spelen:
            s.tick()
        if g.suggestion and t % 20 == 0 and rng.random() < 0.7:
            g.command("no" if "avbryt" in g.suggestion[0] or "avsluta" in g.suggestion[0] else "yes")
        if t % var == var - 1:
            if not fragor:
                fragor = rng.sample(FRAGOR, len(FRAGOR))
            g.command(fragor.pop())
        if t % 30 == 0:
            lasare.handelser()
        if t % var == 1:                     # efter ordern: rummet och vyerna som den ändrat
            lasare.vyerna()
    lasare.handelser()
    if not g.over:
        g.command("end patrol confirmed")
        for _ in range(120):
            if g.over:
                break
            for s in spelen:
                s.tick()
        lasare.handelser()
    lasare.vyerna()
    return lasare, spelen


if __name__ == "__main__":
    a = sys.argv[1:]
    l_, sp = spela(a[0], a[1] if len(a) > 1 else "scenario", float(a[2]) if len(a) > 2 else 3.0, int(a[3]) if len(a) > 3 else 1)
    for k, v in sorted(l_.fel.items()):
        for t in sorted(v):
            print(f"{k}: {t}")
    print(f"-- {len(l_.typer)} rapporttyper, slut: {sp[0].over}", file=sys.stderr)
