"""Facit (SF1, `docs/historik/uppdrag/slutet.md`): vad som hände med båten, ur sanningen, när kaptenens spel är slut.

Sanningslagret antecknar för varje båt när någon fann den, hur och på vilket avstånd, vad båten gjorde just då, och vem
som sköt (`note`, i `World.mission["facit"]`, rena JSON-värden som sparas med havet). `Game` skriver bredvid vad
besättningen trodde i samma sekund (`Game._note_beliefs`: beteckningen, och plottets avstånd om lösningen var minst osäker). Vid slutet väljer `build` de
tre–fyra händelserna som ledde dit. Kunskapen, stationerna och råden når aldrig det här: bara `Game._end` läser det
(`tests/test_import_boundaries.py`).

Klarspråk, aldrig sanningens id:n. En annan webbläsare är en annan spelare: facit säger därför vad som hände då, i avstånd,
aldrig bäringar eller lägen, och aldrig var någon är nu. En annan spelares båt nämns med namnet, aldrig kaptenen.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from . import acoustics
from .fmt import count, kn, nm
from .medbatar import is_staff

if TYPE_CHECKING:
    from .entities import Vessel
    from .world import World

SALVO_S = 60                    # våra egna skott så här tätt är en salva
KEPT = 80                       # så många händelser per båt; de äldsta faller bort
MERGE_S = 900                   # samma fynd av samma fartyg inom så lång tid är ett och samma
CHAIN_S = 1800                  # så långt mellan fynden och de hade oss hela tiden
STRUCK_S = 15                   # det som träffade så strax före slutet är orsaken
MOST = 4                        # händelser i facit
DEEP_M = 200.0                  # så djupt vatten för de sista sekunderna
NEAR_CHARGE_M = 150.0           # så nära en sjunkbomb räknas
Row = dict[str, Any]

# slaget: (obestämd, bestämd)
WORDS = {
    "destroyer": ("en jagare", "jagaren"), "patrol": ("en patrullbåt", "patrullbåten"),
    "guardship": ("ett bevakningsfartyg", "bevakningsfartyget"), "submarine": ("en ubåt", "ubåten"),
    "ssbn": ("en Polarisubåt", "Polarisubåten"), "aircraft": ("ett patrullflygplan", "flygplanet"),
    "helicopter": ("en helikopter", "helikoptern"), "merchant": ("ett handelsfartyg", "handelsfartyget"),
    "tanker": ("ett tankfartyg", "tankfartyget"), "transport": ("en trupptransport", "trupptransporten"),
    "fishing": ("en fiskebåt", "fiskebåten"), "spytrawler": ("en sovjetisk spaningstrålare", "spaningstrålaren"),
    "moored": ("ett fartyg till ankars", "fartyget till ankars"), "own": ("en egen båt", "den egna båten"),
}
UNKNOWN = ("ett fartyg", "fartyget")
# det som inte är ett fartyg: vem som fann båten när ingen särskild gjorde det
SOURCES = {"nät": "fiendens pejlstationer", "hydrofon": "hydrofonerna på botten"}
# hur de fann båten: orden efter vem (`{by} …`)
FOUND = {
    "eko": "fick eko på {boat} med sin sonar",
    "hörde": "hörde {boat} med sin sonar",
    "ping": "hörde {boat}s aktiva sonar",
    "skott": "hörde {boat} skjuta",
    "buller": "hörde buller från {boat}",
    "torpedbana": "såg {boat}s torped och sökte sig till platsen den kom från",
    "ytläge": "såg {boat} i ytläge",
    "signallampa": "såg {boat}s signallampa blinka i mörkret",
    "torn": "såg {boat}s torn bryta ytan",
    "mast": "fann {boat}s mast på ytan",
    "radar": "pejlade {boat}s radar",
    "sändning": "pejlade {boat}s sändning",
    "boj": "hörde {boat} med en sonarboj",
    "aktiv boj": "fick eko på {boat} med en aktiv sonarboj",
    "magnet": "kände {boat}s skrov på magnetdetektorn",
    "doppsonar": "fick eko på {boat} med doppsonaren",
    "hydrofon": "hörde {boat}",
    "kollision": "stötte ihop med {boat}",
    "larm": "fick larm om {boat}",
}


# ---------------------------------------------------------------------- anteckningarna (sanningslagret)
def _state(world: World, boat) -> Row:
    st = boat.state
    return {"djup": round(st.depth), "fart": round(st.speed, 1),
            "kav": bool(not boat.surfaced and st.speed > acoustics.cavitation_speed(st.depth, st.prop_astern)),
            "mast": bool(not boat.surfaced and boat.masts_up(world.time)), "yta": bool(boat.surfaced)}


def _who(world: World, by: Vessel | None) -> Row:
    if by is None:
        return {}
    if any(b.id == by.id for b in world.all_boats):
        from .ownship import boat_name
        return {"sid": by.id, "slag": "own", "namn": boat_name(by.id) + (" (under stabens befäl)" if is_staff(world, by.id) else "")}
    from .traffic import soviet_ai, soviet_name
    ai = soviet_ai(world, by) if by.kind == "merchant" else None
    return {"sid": by.id, "slag": by.kind, **({"namn": soviet_name(ai)} if ai is not None else {})}


def note(world: World, boat, what: str, how: str = "", by: Vessel | None = None, **more: Any) -> None:
    """Det här hände båten nu. `what`: "funnen", "skott" (någon sköt), "träff", "djup", "grund", "eget" (vi sköt), "sänkte".
    Ett fynd som upprepas inom `MERGE_S` blir ett, med första och senaste gången och det kortaste avståndet."""
    now, rows = world.time, world.mission.setdefault("facit", {}).setdefault(boat.id, [])
    who = _who(world, by)
    if by is not None:
        more.setdefault("nm", round(math.hypot(by.state.x - boat.state.x, by.state.y - boat.state.y), 2))
    if what in ("funnen", "skott", "djup", "eget"):
        for r in reversed(rows):
            if now - r["sist"] >= (SALVO_S if what == "eget" else MERGE_S):
                break
            if (r["vad"], r["hur"], r.get("sid")) == (what, how, who.get("sid")):
                r["sist"], r["n"] = now, r["n"] + 1
                if "nm" in more and "nm" in r:
                    r["narmast"] = min(r.get("narmast", r["nm"]), more["nm"])
                return
    rows.append({"t": now, "sist": now, "n": 1, "vad": what, "hur": how, **who, **more, **_state(world, boat)})
    del rows[:-KEPT]


def found(world: World, boat, how: str, by: Vessel | None = None, **more: Any) -> None:
    note(world, boat, "funnen", how, by, **more)


def by_id(world: World, sid: str) -> Vessel | None:
    return next((v for v in [*world.contacts, *world.all_boats] if v.id == sid), None)


def rows_of(world: World, boat_id: str) -> list[Row]:
    return world.mission.get("facit", {}).get(boat_id, [])


# ---------------------------------------------------------------------- orsaken
STRUCK = {"torped": "torpederad", "sjunkbomb": "sänkt av sjunkbomber", "kanoner": "sänkt av jagarens kanoner", "kollision": "rammad"}


def lost_cause(world: World, boat, cause: str) -> str:
    """Skrovet brast: av vad, när något träffade i samma ögonblick. Andra orsaker som de är, men rammad är man bara av en fiende."""
    hits = [r for r in rows_of(world, boat.id) if r["vad"] == "träff"]
    if cause == "skrovet brast" and hits and world.time - hits[-1]["t"] <= STRUCK_S:
        cause = STRUCK.get(hits[-1]["hur"], cause)
    if cause == "rammad" and not _rammed(next((r for r in reversed(hits) if r["hur"] == "kollision"), {"slag": "destroyer"})):
        return "kollision"
    return cause


def _rammed(r: Row) -> bool:
    """Var kollisionen en rammning? Bara örlogsfartygen rammar; en trålare eller en annan båt kolliderar man med."""
    return r.get("slag") in ("destroyer", "patrol")


# ---------------------------------------------------------------------- orden
def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _by(r: Row, known: set[str]) -> str:
    """Vem: "en jagare" första gången, sedan "jagaren"; namnet om det har ett."""
    if not r.get("slag"):
        return SOURCES.get(r["hur"], SOURCES["nät"])
    if r["slag"] == "own":
        return str(r["namn"])
    first, then = WORDS.get(r["slag"], UNKNOWN)
    if r.get("namn"):
        return f"{then} «{r['namn']}»"
    if r["sid"] in known:
        return then
    another = r["slag"] in known                # ett annat fartyg av samma slag än det som nyss nämndes
    known |= {r["sid"], r["slag"]}
    return first if not another else first.replace("ett ", "ett annat ", 1) if first.startswith("ett ") else first.replace("en ", "en annan ", 1)


def _doing(r: Row) -> str:
    """Vad båten gjorde just då."""
    if r["yta"]:
        return f"i ytläge, {kn(r['fart'])} knop"
    out = f"på {r['djup']} meter, {kn(r['fart'])} knop"
    if r["kav"]:
        out += ", och propellern kaviterade"
    if r["mast"]:
        out += ", med en mast uppe"
    return out


def _dist(x: float) -> str:
    return "mindre än en halv sjömil" if x < 0.5 else f"{nm(x)} sjömil"


def _belief(r: Row, said_of: set[str], heard: set[str]) -> str:
    """Vad besättningen trodde om samma fartyg i samma sekund, eller tomt när det inte finns något att jämföra."""
    b = r.get("ombord")
    if b is None:
        return ""
    if not b.get("som"):
        if r["sid"] in said_of:
            return ""
        said_of.add(r["sid"])
        return "Hördes aldrig ombord dittills."
    # ett avstånd bara om besättningen hade ett (minst osäker lösning); anteckningar utan kvalitet är från före den regeln
    had = b["nm"] if b.get("nm") is not None and b.get("kval") else None
    plot = f"Plottet sa {nm(had)} sjömil ({b['kval']} lösning)" if had is not None else ""
    if r["sid"] in heard:
        return f"{plot}, sant {nm(r['nm'])}." if plot and "nm" in r else ""
    said_of.add(r["sid"])
    heard.add(r["sid"])
    said = f"Ombord var det {b['som']}, {b['klass']}"
    if not plot:
        return f"{said}. " + ("Kontakten var tappad och avståndet okänt." if b.get("tappad") else "Avståndet var okänt.")
    return f"{said}. {plot}, sant {nm(r['nm'])}." if "nm" in r else f"{said}. {plot}."


def _text(r: Row, boat: str, known: set[str]) -> str:
    what, how = r["vad"], r["hur"]
    if what == "funnen":
        text = f"{_cap(_by(r, known))} {FOUND.get(how, FOUND['larm']).format(boat=boat)}"
        if how == "sändning" and r.get("s"):
            text += f" på {round(r['s'])} sekunder"
        if "nm" in r and r.get("slag"):
            text += f", på {_dist(r['nm'])}"
            if r["sist"] > r["t"] and r.get("narmast", r["nm"]) < r["nm"] - 0.5:
                text += f" och som närmast {_dist(r['narmast'])}"
        return f"{text}. Båten gick {_doing(r)}."
    if what == "skott":
        weapon = {"torped": "sköt en torped mot", "sjunkbomb": "fällde sjunkbomber över", "kanoner": "öppnade eld med kanonerna mot"}[how]
        return f"{_cap(_by(r, known))} {weapon} {boat}" + (f", på {_dist(r['nm'])}." if "nm" in r else ".")
    if what == "träff":
        if how == "kollision":
            return f"{_cap(_by(r, known))} rammade {boat} på {r['djup']} meter." if _rammed(r) \
                else f"{boat} kolliderade med {_by(r, known)} på {r['djup']} meter."
        if how == "sjunkbomb":
            return f"En sjunkbomb gick av {count(max(1, round(r['m'])), 'meter', 'meter')} från skrovet, på {r['djup']} meter."  \
                + (f" {count(r['skador'], 'sjunkbomb', 'sjunkbomber', neuter=False).capitalize()} hade då skadat skrovet." if r.get("skador", 1) > 1 else "")
        if how == "torped":
            return f"En torped från {_by(r, known)} träffade {boat} på {r['djup']} meter."
        return f"En granat från {_by(r, known)} träffade {boat} i ytläge."
    if what == "djup":
        return f"{boat} gick under provdjupet, {r['prov']} meter, i {kn(r['fart'])} knop."
    if what == "grund":
        return f"{boat} gick på grund i {kn(r['kn'])} knop, på {r['djup']} meter."
    if what == "eget":
        n = r["n"]
        return f"{boat} sköt {'kärnladdningen' if how == 'kärnladdning' else count(n, 'torped', 'torpeder', neuter=False)}. Båten gick {_doing(r)}."
    if what == "sänkte":
        return f"{boat}s torped träffade {_by(r, known)}, på {_dist(r['nm'])}."
    return ""


# ---------------------------------------------------------------------- valet
def _finds(rows: list[Row]) -> list[Row]:
    return [r for r in rows if r["vad"] == "funnen"]


def _loss(rows: list[Row], end: int) -> list[Row]:
    """Kedjan som ledde till förlusten: när de fann oss, när den som sköt gjorde det, skottet, träffen, och djupet."""
    out: list[Row] = []
    hits = [r for r in rows if r["vad"] in ("träff", "skott") and end - r["sist"] <= 2 * CHAIN_S and r.get("slag")]
    if hits:
        blow = next((r for r in reversed(hits) if r["vad"] == "träff"), hits[-1])
        chain, t = None, hits[0]["t"]
        for r in sorted(_finds(rows), key=lambda r: r["t"], reverse=True):
            if r["t"] > blow["t"]:
                continue
            if t - r["sist"] > CHAIN_S:
                break
            chain, t = r, min(t, r["t"])
        shot = next((r for r in hits if r["vad"] == "skott"), None)
        his = next((r for r in _finds(rows) if r.get("sid") == blow.get("sid") and chain is not None
                    and chain["t"] <= r["t"] <= blow["t"]), None)
        if blow["hur"] == "sjunkbomb":
            blow = {**blow, "skador": sum(1 for r in rows if r["vad"] == "träff" and r["hur"] == "sjunkbomb")}
        out = [r for r in (chain, his, shot, blow) if r is not None]
    if len(out) < MOST:
        out += [r for r in rows if r["vad"] in ("djup", "grund") and end - r["sist"] <= CHAIN_S][-(MOST - len(out)):]
    if not out:                                 # ingen fiende: det sista de såg av oss hör inte hit
        out = [r for r in rows if r["vad"] == "träff"][-1:]
    return out


def _own(rows: list[Row]) -> list[Row]:
    """Det vi själva gjorde: skotten och det som träffades (sist)."""
    sunk = [r for r in rows if r["vad"] == "sänkte"][-2:]
    shots = [r for r in rows if r["vad"] == "eget"]
    if sunk:
        shots = [r for r in shots if any(r["t"] <= s.get("skjuten", s["t"]) <= r["sist"] for s in sunk)] or shots
    return [*shots[-2:], *sunk]


def _closest(rows: list[Row]) -> list[Row]:
    near = [r for r in _finds(rows) if "nm" in r and r.get("slag")]
    return [min(near, key=lambda r: r.get("narmast", r["nm"]))] if near else _finds(rows)[-1:]


OWN_ENDS = ("neutral_sunk", "peace_broken", "peace_shot", "own_boat_sunk", "nuclear", "sank", "duel_won")
# de goda sluten: bara de säger "Fienden fann er aldrig". `patrol_end` är ett gott slut i världen, men i scenarierna är tiden ute
GOOD_ENDS = ("epoch_over", "patrol_done", "escaped", "shaken", "station_reached", "convoy_attacked", "reported", "recorded",
             "clyde_done", "recon_done", "photo_taken", "training_done", "trial_done")
# de andra: det som avgjorde, i ord
WHY = {
    "report_missed": "Sambandstillfället stängde innan rapporten var sänd.",
    "record_missed": "Polarisbåten gick förbi innan bandet var klart.",
    "convoy_missed": "Konvojen gick förbi utan att ett konvojfartyg sänkts.",
    "dived_in_fjord": "Båten dök i fjorden, mot ordern.",
    "duel_lost": "Den andra båtens övningstorped gick under er.",
    "forced": "Båten låg i ytläge med fienden intill.",
    "patrol_end": "Tiden var ute innan uppdraget var löst.",
}


def _failed(rows: list[Row], key: str) -> list[Row]:
    """Uppdraget misslyckades: grundstötningen, annars det vi själva sköt och när de senast hade oss."""
    if key == "grounded":
        return [r for r in rows if r["vad"] == "grund"][-1:]
    last = max(_finds(rows), key=lambda r: r["sist"], default=None)
    return [*_own(rows)[-(MOST - 1):], *([last] if last is not None else [])]


def _area_part(world: World, boat) -> str:
    """Delen av havet, i ord: nog att minnas, och bara vårt eget läge."""
    n = world.size_nm
    x, y = boat.state.x / n, boat.state.y / n
    ns = "nord" if y > 2 / 3 else "syd" if y < 1 / 3 else ""
    ew = "öst" if x > 2 / 3 else "väst" if x < 1 / 3 else ""
    if ns and ew:
        return f"{ns}{ew}ra delen"
    return {"nord": "norra delen", "syd": "södra delen", "öst": "östra delen", "väst": "västra delen"}.get(ns or ew, "mitten")


HEAD = {
    "lost": "{boat} är förlorad", "neutral_sunk": "{boat} är hemkallad", "peace_broken": "{boat} är hemkallad",
    "peace_shot": "{boat} är hemkallad", "own_boat_sunk": "{boat} är hemkallad", "nuclear": "{boat} är hemkallad",
    "epoch_over": "{boat} går hem", "patrol_end": "Patrulltiden är ute för {boat}",
}


def build(world: World, boat, name: str, key: str, cause: str | None, area: str, clock, done: list[str]) -> dict[str, Any] | None:
    """Slutrapportens facit: beskedet (`rubrik`, `plats`, `tid`, `orsak`), `rader` (klockslag, det som hände, det besättningen trodde),
    och `sista` (de sista sekunderna) när orsaken passar. `clock`: simtid → "04.10". `done`: det båten fått gjort, i ord."""
    if key in ("transferred", "quit", "quit_other") or key.endswith("_other"):
        return None
    rows, now = rows_of(world, boat.id), world.time
    head = HEAD.get(key, "Patrullen är slut").format(boat=name)
    out: dict[str, Any] = {"rubrik": head, "plats": _cap(f"{area}, {_area_part(world, boat)}"), "tid": clock(now), "orsak": cause or "",
                           "forlust": key == "lost", "ledde": [], "rader": [], "sista": []}
    if key == "lost":
        chosen = _loss(rows, now)
        out["sista"] = last_seconds(world, boat, cause or "")
    elif key in OWN_ENDS:
        chosen = _own(rows)
    elif key in GOOD_ENDS or key == "patrol_end" and world.epoch is not None:
        chosen = [*[r for r in rows if r["vad"] == "sänkte"][-2:], *_closest(rows)]
        out["ledde"] = list(done) + ([] if _finds(rows) else ["Fienden fann er aldrig."])
    else:
        chosen = _failed(rows, key)
        out["ledde"] = list(done) + ([WHY[key]] if key in WHY else [])
    known: set[str] = set()
    said_of: set[str] = set()
    heard: set[str] = set()
    seen: list[int] = []
    for r in sorted(chosen, key=lambda r: r["t"]):
        if id(r) in seen:
            continue
        seen.append(id(r))
        out["rader"].append({"kl": clock(r["t"]), "text": _text(r, name, known), "trodde": _belief(r, said_of, heard)})
    out["rader"] = out["rader"][:MOST]
    if key == "lost" and not out["rader"]:
        out["ledde"] = ["Ingen fiende hade med förlusten att göra."]
    return out


# ---------------------------------------------------------------------- de sista sekunderna
SINKS = ("krossad på djupet", "skrovet brast", "vattenfylld", "torpederad", "rammad", "kollision", "sänkt av sjunkbomber", "sänkt av jagarens kanoner")
LINES = (("Sjunde: vattnet är över durken. Vi stänger luckan.", "knak"), ("Femte: vi har ingen kraft. Rodren svarar inte.", "knak"),
         ("Första: vi hör skrovet härifrån.", "knak"), ("Sjunde svarar inte.", ""), ("Femte svarar inte.", "knak"),
         ("Första svarar inte.", "brott"))


def last_seconds(world: World, boat, cause: str) -> list[dict[str, Any]]:
    """Avdelningarna rapporterar och tystnar en efter en medan djupet ökar: (sekunden, djupet, texten, ljudet). Tomt när orsaken
    inte passar (röken) och på grunt vatten, där båten inte sjunker ur räckhåll."""
    st = boat.state
    bottom = world.env.bottom_at(st.x, st.y)
    if cause not in SINKS or bottom < DEEP_M:
        return []
    top, deep = st.depth, min(bottom, max(boat.crush_depth(), st.depth) + 60.0)
    lines = LINES if deep - top > 60.0 else LINES[2:]
    n = len(lines)
    out = [{"s": round(1 + 2.4 * i, 1), "djup": round(top + (deep - top) * i / n), "text": t, "ljud": snd}
           for i, (t, snd) in enumerate(lines)]
    return [*out, {"s": round(1 + 2.4 * n, 1), "djup": round(deep), "text": "", "ljud": ""}]
