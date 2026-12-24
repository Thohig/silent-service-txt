"""Riktiga sändningar till webbklientens tester: ett rum i samma process, inspelat som servern skickar det.

    uv run python web/fixturer.py            # skriver web/client/test/fixturer/*.json
    uv run python web/fixturer.py --kolla    # säger till (kod 1) om filerna inte stämmer med spelet

Varje fil är `{"hello": rå text, "pushes": [rå text, …], "expected": {vy: wire-kodad vy}}`: hälsningen och sändningarna
till båt 0 som servern skickar dem (`Seat.push`), och vyerna som `Game` själv ger efter den sista. Klientens
tester (`web/client/test/`) packar upp sändningarna med sina egna tabeller och kräver samma vyer, så att
klienten och `PushGame` aldrig går isär. Nyckeln i hälsningen är fast och skriptet kör med `PYTHONHASHSEED=0`
(mängdernas ordning), så filerna blir desamma varje gång. `tests/test_klientkontrakt.py` vaktar att de är aktuella; `tests/valj.py` gör om dem
när `sim/` ändrats.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "client" / "test" / "fixturer"
TOKEN = "fixturens-nyckel"

# (filnamn, rum, frö, sekunder, var n:e sekund en sändning, order per sekund; "slut" avbryter uppdraget sist)
CASES = (
    ("duell", "duell-ovning", 3, 240, 12, {1: "kurs 090", 20: "fart 10", 60: "djup 80", 90: "ja", 150: "tid 2"}),
    ("duell-slut", "duell-ovning", 5, 60, 20, {5: "kurs 200", 40: "avbryt uppdraget bekräftat"}),
    # hytten (H1–H3): kaptenen lämnar över, ringer centralen, ger ett direktiv och låter tiden gå
    ("hytt", "duell-ovning", 2, 120, 10, {5: "starpom har befälet", 30: "lägesrapport", 60: "direktiv tyst", 65: "tid till samband"}),
)

# Sjökort med mer på (M4.3): ett vanligt scenario, kaptenen säger ja till besättningen och markerar S-1 (solfjädern);
# (filnamn, scenario, frö, sekunder). Filen är `{"chart": wire-kodad ChartView, "packets": de sista sekundernas paket ur
# en ny `ChartItems` (det första helt, besticket på 40 punkter i block)}`: ritningen prövas mot riktiga kurvor,
# kontakter, blyerts och solfjäder, och tabellen packar upp paketen till samma kort.
CHARTS = (
    ("sjokort-konvoj", "konvoj-kort", 1, 180),
)

# Sonarens vattenfall (M4.4–4.5), samma spel som sjökortet: bäringsspår, plottets lösningar, girar, pingar.
# Filen är `{"sonar": wire-kodad SonarView, "packets": de sista sekundernas paket ur en ny `SonarItems` (det första
# helt, sedan bort, kapa och nya), "kurs_vid": [t, SonarView.heading_at(t)], "rader": kontaktraderna i ord}`.
SONARS = (
    ("sonar-konvoj", "konvoj-kort", 1, 180),
)
SONAR_PACKETS = 4

# Ubåten (M4.6–4.7): djupprofilen och systemtavlan efter sjunkbomber, med en passiv kapten (ja-boten kommer undan och
# får inga skador). (filnamn, scenario, frö, sekunder). Filen är `{"profile", "systems"}` wire-kodade, och vad
# terminalen räknar ur dem: `tid` [kolumner, auto_time_zoom], `djup` [t0, auto_depth_zoom], `paneler` [höjd, öppna
# paneler i ordning, fällda, de som bara visar larmen, klippt med "…"] ur render_compact_panels i 120 tecken, och `ror_rader`, torpedrörens rader där.
BOATS = (
    ("ubat-jagad", "jagad-kort", 2, 1710),
)
PANEL_W = 120

# Centralen (M4.8–4.9): kaptenens egna instrument i ett spel på natten där de jagar oss, med djupbyten (brant
# lutning, rodret som bär vikten), periskopet, en gir och back. (filnamn, scenario, frö, sekunder, order per sekund,
# sekunderna att spela in). Filen är `{"tider", "status": [wire-kodad StatusSnapshot], "matare": [mätarna som
# build_dials ger dem med visarna utan tröghet (shown_now), stilarna som klientens klassnamn], "oppningar": julgranen}`.
CENTRALS = (
    ("central-kuba", "kuba-kort", 1, 720, {5: "djup 15", 200: "periskop", 260: "kurs 300", 420: "djup 120",
                                           600: "back 3", 660: "stopp"},
     sorted({*range(20, 721, 40), *range(200, 216, 3), 425, 445, 605, 615, 625})),
)

# Utsikten (M4.10–4.13): utkikens bilder i dagsljus med sjögång 5 (periskopet efter ett svep, i hålläge med hög
# förstoring, och nere med en gammal bild), bryggan i ytläge med land, natten med lanternor och en kort titt, och sundet
# med dåliga avstånd, nätet och land. (filnamn, [(namn, scenario, frö, order per sekund, sekunderna att spela in)]).
# Filen är `{"bilder": [{"namn", "t", "status", "pictures" wire-kodade, "rubrik" som terminalen skriver den, "fas",
# "ordning" (föremålen från vänster), "standard", "rader" (dataraden per föremål), "i_okularet", "fokus" (bryggan rakt
# förut), "siluetter": [typ, vinkel på bogen, avstånd, prickar per grad, ögat, minsta mast, bredd, topp]}],
# "utan_bild": [[luckan, djup, text]], "inget_svep": text}`.
LOOKOUTS = (
    ("utsikt", (
        ("konvoj", "konvoj-kort", 1, {5: "djup 15", 120: "periskop", 200: "periskop upp", 230: "förstoring hög",
                                       260: "vrid periskop 009", 330: "periskop ned"}, (180, 300, 420)),
        ("ovning", "ovning-kort", 1, {5: "ytläge"}, (300,)),
        ("jagad", "jagad-kort", 1, {5: "djup 15", 120: "periskop", 200: "periskop upp"}, (180, 240)),
        ("sundet", "sundet-in", 1, {5: "djup 15", 120: "periskop"}, (180,)),
    )),
)
# Loggboken (M4.14): remsorna (stabens telegram, vår rapport, Radio Moskva) ur riktiga spel med ja-boten, ordern på
# fjärrskrivaren och slutrapportens донесение. (filnamn, [(scenario, frö, sekunder, order per sekund)], ordrarna [(nyckel,
# frö, båt)]). Filen är `{"remsor": [{"event" wire-kodad ReportDelivered, "klocka", "rubrik" och "text" som terminalens
# strip_lines skriver dem}], "ordrar": [{"nyckel", "order", "fro", "huvud", "signatur", "donesenie", "remsa"}],
# "slut": [{"summary" wire-kodad, "rader" (ui/widgets.py ending_rows)}]}`.
LOGBOOKS = (
    ("loggbok", (("kuba-kort", 1, 860, {}), ("ovning-kort", 1, 80, {1: "radio moskva", 40: "radio moskva"})),
     (("duell-ovning", 3, 0), ("duell-ovning", 3, 1), ("ovning-kort", 1, 0), ("kuba-kort", 2, 0), ("sundet-in", 1, 0),
      ("krig-kort", 1, 0), ("arktis", 1, 0))),
)
SIL_DPD = (6.0, 24.0, 60.0)     # prickar per grad: bryggan, låg och hög förstoring ungefär


def _played(key: str, seed: int, seconds: int, each=None, yes: bool = True):
    """Ett spel där kaptenen säger ja till besättningen och markerar S-1 (`yes`; annars gör han ingenting);
    `each(g, t)` efter varje sekund."""
    import random

    from sim.events import ReportDelivered
    from sim.game import Game
    from sim.scenario import build_scenario
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    heard: list = []
    g.bus.subscribe(ReportDelivered, heard.append)
    for t in range(1, seconds + 1):
        if yes and heard and heard[-1].report.kind == "suggest":
            g.command("ja")
            heard.clear()
        if yes and t == 30:
            g.command("plott S-1")
        g.tick()
        if each is not None:
            each(g, t)
    return g


def record_chart(key: str, seed: int, seconds: int) -> dict:
    from sim import wire
    from sim.remote import ChartItems
    items, packets = ChartItems(), []

    def pack(g, t):
        if t > seconds - SONAR_PACKETS:
            packets.append(wire.encode(items.pack(g.chart())))
    return {"chart": wire.encode(_played(key, seed, seconds, pack).chart()), "packets": packets}


def record_sonar(key: str, seed: int, seconds: int) -> dict:
    from sim import wire
    from sim.fmt import fmt_course
    from sim.remote import SonarItems
    from sim.sonar_view import drift_words
    items, packets = SonarItems(), []

    def pack(g, t):
        if t > seconds - SONAR_PACKETS:
            packets.append(wire.encode(items.pack(g.sonar())))
    v = _played(key, seed, seconds, pack).sonar()
    times = [v.now - 4000, v.now - 3600, v.now - 1234.5, v.now - 600, v.now - 7, v.now, v.now + 10]
    times += [t for t, _ in v.heading[::40]]
    times += [(a[0] + b[0]) / 2 for a, b in zip(v.heading, v.heading[1:]) if a[1] != b[1]][:12]    # i girarna
    rows = [[c.designation, fmt_course(c.bearing), drift_words(c.drift) if c.held else "tappad",
             c.solution_quality.label if c.solution_quality is not None else "ingen", c.classification,
             c.class_quality.label] for c in v.lines]
    return {"sonar": wire.encode(v), "packets": packets, "kurs_vid": [[t, v.heading_at(t)] for t in times],
            "rader": rows}


def record_boat(key: str, seed: int, seconds: int) -> dict:
    from sim import wire
    from ui import profile_render as pr
    from sim.systems import TubeRack
    from ui.systems_render import CALM_TEXT, _tubes, render_compact_panels
    g = _played(key, seed, seconds, yes=False)
    pv, sv = g.profile(), g.systems()
    tid = [[cols, pr.auto_time_zoom(pv, cols + pr.MARGIN + pr.RIGHT)] for cols in (10, 40, 80, 120, 200, 400, 1000)]
    djup = [[t0, pr.auto_depth_zoom(pv, t0)] for t0 in (pv.now - 60, pv.now - 600, pv.now - 1800, 0)]
    rack = sv.first(TubeRack)
    tube_rows = len(_tubes(rack, PANEL_W)) if rack is not None else 0
    full = {n: 1 + len(sv.gauges(n)) + (tube_rows if n == "VAPEN" else 0) for n in sv.panels()}
    paneler = []
    for h in range(1, sum(full.values()) + 3):
        rows = [r.plain for r in render_compact_panels(sv, PANEL_W, h)]
        calm_at = next((i for i, r in enumerate(rows) if CALM_TEXT in r), len(rows))
        heads = [(i, r[2:].split(" ")[0]) for i, r in enumerate(rows[:calm_at]) if r.startswith("─ ")]
        ends = [i for i, _ in heads[1:]] + [calm_at if calm_at < len(rows) else
                                            next((i for i, r in enumerate(rows) if r.strip() == "…"), len(rows))]
        calm = " ".join(rows[calm_at:]).split(":", 1)[-1]
        paneler.append([h, [n for _, n in heads], [n for n in sv.panels() if n in calm.replace("·", " ").split()],
                        [n for (i, n), e in zip(heads, ends) if e - i < full[n]], rows[-1].strip() == "…"])
    return {"profile": wire.encode(pv), "systems": wire.encode(sv), "tid": tid, "djup": djup, "paneler": paneler,
            "ror_rader": tube_rows}


def _central_style(style: str, p: dict) -> str:
    """Terminalens stil som klientens klassnamn (stil.css): standard, det beordrade, telegrafens svar, back, hot."""
    from ui import instruments as ins
    return {"bold": "", p["needle"]: "", p["label"]: "etikett", ins.MARKER: "order", ins.ANSWER: "svar",
            ins.ASTERN_LAMP: "back", ins.CAVITATION: "hot", "bold #ffaf00": "varn", "bold #5fafff": "vatten",
            ins.YELLOW: "gul", ins.REDZONE: "rod"}[style]


def record_central(key: str, seed: int, seconds: int, orders: dict[int, str], times: list[int]) -> dict:
    import random

    from sim import wire
    from sim.game import Game
    from sim.scenario import build_scenario
    from ui import central_instruments as ci
    from ui.central_render import PALETTES
    g = Game(build_scenario(key, random.Random(seed)), seed=seed)
    p = PALETTES["normal"]
    st = lambda x: _central_style(x, p)          # noqa: E731
    status, matare, oppningar = [], [], []
    for t in range(1, seconds + 1):
        if t in orders:
            g.command(orders[t])
        g.tick()
        if t in times:
            s = g.status()
            dials = ci.build_dials(s, ci.shown_now(s), p)
            status.append(wire.encode(s))
            matare.append({k: {"form": d.kind, "a0": d.a0, "a1": d.a1, "streck": [list(x) for x in d.ticks],
                               "tal": [list(x) for x in d.labels], "zoner": [[a, b, st(c)] for a, b, c in d.zones],
                               "markeringar": [[a, ch, st(c)] for a, ch, c in d.markers],
                               "visare": [[a, n, st(c), sv] for a, n, c, sv in d.needles], "namn": d.title,
                               "avlasning": [[x, st(c)] for x, c in d.readout]} for k, d in dials.items()})
            lampa = {ci.RED: "oppen", ci.GREEN: "stangd", ci.AMBER: "blaser"}
            oppningar.append([[n, lampa[c]] for n, c in ci.openings(s)])
    return {"tider": times, "status": status, "matare": matare, "oppningar": oppningar}


def _lookout_case(name: str, g, t: int) -> dict:
    """En bild som terminalens utsikt visar den (ui/lookout.py, ui/periscope.py, ui/bridge.py utan gränssnittet)."""
    from sim import wire
    from sim.periscope import EVENT_KINDS, EYE_BRIDGE_M, EYE_PERISCOPE_M
    from ui import bridge_render as br, periscope_render as pr, silhouettes as sil
    st = g.status()
    bridge, peri, blocked = g.bridge_picture, g.periscope_picture, g.periscope_blocked
    mode = "bridge" if st.bridge != "shut" and st.periscope is None else "periscope"
    if mode == "bridge":
        pic = bridge
        head = br.header(pic, g.clock_str(), 0.0, False).plain
        focus = br.focus_object(pic, 0.0) if pic is not None else None
        aim, sel = None, None
    else:
        pic = peri
        aim = st.periscope_train if st.periscope is not None else None
        age = 0 if pic is None else g.now - pic.t
        power = None if st.periscope_optic == "kikare" else (st.periscope_power if aim is not None else None)
        note = None
        if blocked is not None and (pic is None or blocked[0] > pic.t):
            note = f"Is ovanför kl {g.clock_str(blocked[0])[:5]}, masten kom inte upp."
        up = None if aim is None else (st.periscope, st.periscope_up_s, aim)
        kikare = aim is not None and st.periscope_optic == "kikare"
        head = pr.header(pic, g.clock_str(pic.t) if pic else "", age, note, up,
                         "KIKARE, bryggan" if kikare else "PERISKOP", power).plain
        focus = None
        sel = pr.in_eyepiece(pic, aim, pr.fov_of(power or pic.power)) if pic is not None and aim is not None else None
    objs = pr.ordered_objects(pic) if pic is not None else []
    sils = []
    for o in objs:
        if o.kind in EVENT_KINDS or o.visible == "ljus":
            continue
        eye = EYE_BRIDGE_M if pic.eye == "brygga" else EYE_PERISCOPE_M
        for dpd in SIL_DPD:
            for least in (sil.MIN_MAST_DOTS, sil.MIN_MAST_DOTS_HIGH, 60):
                s = sil.silhouette(o.kind, o.aob, o.range_nm, dpd, eye, min_mast_dots=least)
                if s is not None:
                    sils.append([o.kind, o.aob, o.range_nm, dpd, eye, least, s.width, s.top()])
    return {
        "namn": f"{name}-{t}", "t": t, "lage": mode, "status": wire.encode(st),
        "pictures": wire.encode((bridge, peri, blocked)), "rubrik": head,
        "fas": pr.phase_text(pic) if pic is not None else None,
        "ordning": [pr.object_key(o) for o in objs],
        "standard": pr.default_index(pic) if pic is not None else None,
        "rader": {pr.object_key(o): pr.data_line(o).plain for o in objs},
        "i_okularet": pr.object_key(sel) if sel is not None else None,
        "fokus": pr.object_key(focus) if focus is not None else None,
        "siluetter": sils,
    }


def record_lookout(cases: tuple) -> dict:
    import random

    from sim.game import Game
    from sim.scenario import build_scenario
    from ui import bridge_render as br, periscope_render as pr
    out = []
    for name, key, seed, orders, times in cases:
        g = Game(build_scenario(key, random.Random(seed)), seed=seed)
        for t in range(1, max(times) + 1):
            if t in orders:
                g.command(orders[t])
            g.tick()
            if t in times:
                out.append(_lookout_case(name, g, t))
    utan = [[b, d, br.no_picture(b, d)[1].plain.strip()] for b, d in
            (("shut", 30.0), ("manning", 0.0), ("clearing", 0.0), ("shut", 0.0))]
    return {"bilder": out, "utan_bild": utan, "inget_svep": pr.render_periscope(None, 80, 20, None, 0)[0].plain.strip()}


def _strip(number, kind: str, clock: str, text: str, note: str = "") -> tuple[str, str]:
    """Remsans rubrik och text som terminalen skriver dem (bred nog för MAX_W)."""
    from ui.strips import MAX_W, strip_lines
    rows = [r.plain for r in strip_lines(number, kind, clock, text, MAX_W + 2, note)]
    return rows[0].strip(), " ".join(r.strip() for r in rows[1:])


# slutrapporter med det som inte händer i ett kort spel: kärnladdningen, sambandets fel, rådet och krigspatrullen
_ENDINGS = (
    {"nuclear": True, "own_sunk": 1, "hull": 0.347, "radio": {"windows": 3, "windows_reported": 2, "reports": 2, "own_err_nm": 1.26,
                                               "contact_pos_err_nm": 0.94, "contact_course_err": 22.4,
                                               "contacts_reported": 3},
     "council": [{"zampolit": 1, "starpom": 0, "believed_attacked": True, "quality": "god", "real_near": 2,
                  "signal_near": 5, "clock": "03:12"}, {"zampolit": 0, "starpom": 1, "believed_attacked": False,
                                                        "quality": "osäker", "real_near": 0, "signal_near": 1}],
     "war": {"tasks": [{"n": 1, "name": "Anfall konvoj", "result": "missad", "sunk": 2, "given": "04:10"},
                       {"n": 2, "name": "Foto Narvik", "result": "inställd", "sunk": 0, "given": None},
                       {"n": 3, "name": "Spaning Lofoten", "result": "rapporterad", "sunk": 0, "given": "07:45"}],
             "tons": 23500, "sunk": 3, "df": 2},
     "calms": [{"day": 27, "clock": "14.05", "boat": "B-59"}, {"day": 32, "clock": "03.10", "boat": "K-114"}]},
    {"hull": 0.005, "radio": {"windows": 2, "windows_reported": 0, "reports": 0, "own_err_nm": None,
                              "contact_pos_err_nm": None, "contact_course_err": None, "contacts_reported": 0},
     "war": {"tasks": [], "tons": 0, "sunk": 0, "df": 0}},
)


def record_logbook(games: tuple, orders: tuple) -> dict:
    import random

    from sim import wire
    from sim.events import GameEnded, ReportDelivered
    from sim.game import Game
    from sim.net import Room
    from sim.scenario import ROOMS, SCENARIOS, build_scenario
    from ui.menutext import stamp_for
    from ui.telegram import order_header, order_signature, report_header, telegram_number
    from ui.widgets import ending_rows
    strips, endings = [], []
    for key, seed, seconds, said in games:
        g = Game(build_scenario(key, random.Random(seed)), seed=seed)
        heard: list = []
        g.bus.subscribe(ReportDelivered, heard.append)
        g.bus.subscribe(GameEnded, endings.append)
        seen = 0
        for t in range(1, seconds + 1):
            if t in said:
                g.command(said[t])
            if len(heard) > seen and heard[-1].report.kind == "suggest":
                g.command("ja")
            seen = len(heard)
            g.tick()
            for e in heard[seen:]:
                d = e.report.data
                if d.get("telegram") is None:
                    continue
                clock = g.clock_str(e.t)[:5]
                head, body = _strip(d["telegram"], d.get("telegram_kind", "telegram"), clock, d.get("text", ""))
                strips.append({"event": wire.encode(e), "klocka": clock, "rubrik": head, "text": body})
        g.command("avbryt uppdraget bekräftat")
        g.tick()
    slut = [{"summary": wire.encode(e.summary), "rader": [list(r) for r in ending_rows(e.summary)]} for e in endings]
    base = endings[0].summary
    for extra in _ENDINGS:
        s = {**base, **extra}
        slut.append({"summary": wire.encode(s), "rader": [list(r) for r in ending_rows(s)]})
    ordrar = []
    for key, seed, boat in orders:
        if key in ROOMS:
            order, title = Room(key, seed, code="TEST").games[boat].secret_order, ROOMS[key].title
        else:
            order = Game(build_scenario(key, random.Random(seed)), seed=seed, warm_up=False).secret_order
            title = SCENARIOS[key].title
        ordrar.append({
            "nyckel": key, "fro": seed, "order": order,
            "huvud": order_header(key, title, order, seed).plain,
            "signatur": order_signature(order).plain,
            "donesenie": [t.plain for t in report_header(key, title, order)],
            "remsa": _strip(telegram_number(seed), "order", "09:00", order, stamp_for(key, title).sv),
        })
    return {"remsor": strips, "ordrar": ordrar, "slut": slut}


# Huvudmenyn (6.3): fjärrskrivaren och Radio Moskva vid tider i menyn, och bilden av К-114 vid kaj (`render_scene`) i
# några storlekar och tider. Filen är `{"remsa": [[t, meddelandet, tecken, skriver, tom]], "radio": [[t, sändningen
# eller null, sekunder sedan den började]], "bild": [{"kol", "rader", "t", "rutor": [[tecknen, [[stil, antal] …]] per rad]}]}`.
MENUS = (("meny",),)
MENU_SCENES = ((60, 10, 0.0), (60, 10, 7.3), (44, 8, 123.45), (90, 12, 1000.1))


def record_menu() -> dict:
    from ui.menu_scene import render_scene
    from ui.menutext import TICKER_CYCLE_S, radio_at, ticker_at
    remsa = []
    for i in range(400):
        t = round(i * 0.73, 2)
        s = ticker_at(t)
        remsa.append([t, s.index, s.chars, s.typing, s.blank])
    remsa.append([round(TICKER_CYCLE_S + 3.1, 2), *list(vars(ticker_at(TICKER_CYCLE_S + 3.1)).values())])
    radio = []
    for i in range(300):
        t = round(i * 1.37, 2)
        r = radio_at(t)
        radio.append([t, None if r is None else r.number, None if r is None else round(r.since, 6)])
    bild = []
    for cols, rows, t in MENU_SCENES:
        rutor = []
        for line in render_scene(cols, rows, t):
            styles: list[list] = []
            for span in line.spans:
                n = span.end - span.start
                st = str(span.style)
                if styles and styles[-1][0] == st:
                    styles[-1][1] += n
                else:
                    styles.append([st, n])
            rutor.append([line.plain, styles])
        bild.append({"kol": cols, "rader": rows, "t": t, "rutor": rutor})
    return {"remsa": remsa, "radio": radio, "bild": bild}


# Bakgrundsljudet (M6.2): `ui.ambience.ambient_targets` för en rad lägen, så att klientens `ljud/mal.ts` prövas mot
# samma mål. Filen är `{"fall": [{"status": fälten som läses, "heard": kontaktspåren, "mal": {nyckel: [ljud, styrka,
# pan, takt]}}]}`.
SOUNDS = (("ljudmal",),)
SOUND_BASE = {"speed": 6.0, "depth": 80.0, "reactor": "online", "propulsion": "turbine", "cavitating": False,
              "changing": [], "hull": 1.0, "leak_rate": 0.0, "flooding": 0.0, "pumps": None, "repairing": None,
              "under_ice": False, "sea_noise": 55.0, "fire": False, "smoke": 0.0, "ventilating": False,
              "hunted": False, "hushed": False, "over": False, "course": 90.0, "command": "captain",
              "captain_at": "central"}
SOUND_CASES = (
    {}, {"speed": 0.0, "depth": 0.5}, {"speed": 24.0, "cavitating": True}, {"propulsion": "electric", "speed": 3.0},
    {"reactor": "starting", "propulsion": "electric", "speed": 0.2}, {"reactor": "off", "speed": 0.0},
    {"depth": 290.0, "changing": ["depth"]}, {"depth": 320.0, "hull": 0.6}, {"leak_rate": 0.8, "flooding": 4.0},
    {"flooding": 12.0, "pumps": "bilge"}, {"pumps": "trim", "repairing": "loud"}, {"repairing": "quiet", "hushed": True},
    {"under_ice": True, "sea_noise": 66.0}, {"fire": True, "smoke": 0.6}, {"smoke": 0.5, "ventilating": True},
    {"hunted": True, "speed": 4.0}, {"over": True}, {"command": "starpom", "captain_at": "cabin", "speed": 12.0},
    {"command": "starpom", "captain_at": "central"},
)
SOUND_HEARD = (
    (),
    (("S-1", "jagare, tvåskruv", 135.0, 12.0, True), ("S-2", "handelsfartyg", 300.0, 35.0, False),
     ("S-3", "ubåt i undervattensläge", 10.0, 5.0, True), ("S-4", "okänd", 200.0, 3.0, False),
     ("S-5", "isljud", 0.0, 20.0, False), ("S-6", "dieselgenerator", 45.0, 0.0, False)),
    (("S-7", "maskinbuller", 270.0, 8.0, False), ("S-8", "tankfartyg", 90.0, 8.0, False)),
)


# Omladdningen (KN3): minörens eget val (`TorpedoRoom._reload_offer`) för en rad förråd och tuber, så att klientens knapp
# "ladda" i torpedrummet (`vyer/rumsknappar.ts`) väljer detsamma ur systemtavlan. Filen är `{"fall": [{"systems":
# torpedrummets del av SystemsView wire-kodad, "ladda": [tuben, typen] eller null}]}`. (tuberna, förrådet): en tub är tom
# (""), laddad ("53-61") eller laddas ("+53-61").
RELOADS = (("omladdning",),)
RELOAD_CASES = (
    (("53-61", "SET-53", "", ""), {"53-61": 6, "SET-53": 4, "53-62T": 2, "T-5": 2}),
    (("53-61", "53-62T", "", ""), {"53-61": 6, "SET-53": 4, "53-62T": 1, "T-5": 2}),
    (("", "+53-62T", "", ""), {"53-61": 3, "SET-53": 4, "53-62T": 1, "T-5": 2}),
    (("", "53-61", "", ""), {"53-61": 3, "SET-53": 3, "53-62T": 0, "T-5": 2}),
    (("53-61", "53-61", "", ""), {"53-61": 0, "SET-53": 1, "53-62T": 0, "T-5": 2}),
    (("53-61", "", "53-61", ""), {"53-61": 0, "SET-53": 0, "53-62T": 0, "T-5": 2}),
    (("", "", "", ""), {}),
    (("53-61", "53-61", "SET-53", "+SET-53"), {"53-61": 6, "SET-53": 4, "53-62T": 2, "T-5": 2}),
)


def record_reloads() -> dict:
    import random

    from sim import wire
    from sim.game import Game
    from sim.scenario import build_scenario
    from sim.stations.torpedo_room import TorpedoRoom
    from sim.systems import SystemsView
    g = Game(build_scenario("ovning", random.Random(1)), seed=1)
    room = next(s for s in g.stations if isinstance(s, TorpedoRoom))
    fall = []
    for tubes, stock in RELOAD_CASES:
        for tube, what in zip(room.tubes, (*tubes, *["53-61"] * len(room.tubes))):
            tube.load = what if what and not what.startswith("+") else None
            tube.loading = what[1:] if what.startswith("+") else None
            tube.ready_t = 100
        room.inventory = dict(stock)
        fall.append({"systems": wire.encode(SystemsView("", room.system_items())), "ladda": room._reload_offer()})
    return {"fall": fall}


def record_sound_targets() -> dict:
    from types import SimpleNamespace
    from ui.ambience import ambient_targets
    fall = []
    for i, change in enumerate(SOUND_CASES):
        status = {**SOUND_BASE, **change}
        heard = [dict(zip(("designation", "classification", "bearing", "se", "warship"), h))
                 for h in SOUND_HEARD[i % len(SOUND_HEARD)]]
        st = SimpleNamespace(**status)
        st.changing = set(status["changing"])
        targets = ambient_targets(st, [SimpleNamespace(**h) for h in heard])
        fall.append({"status": status, "heard": heard,
                     "mal": {k: [t.sample, t.gain, t.pan, t.rate] for k, t in sorted(targets.items())}})
    return {"fall": fall}


def record(room_key: str, seed: int, seconds: int, every: int, orders: dict[int, str]) -> dict:
    from sim import wire
    from sim.net import Room
    room = Room(room_key, seed, code="TEST")
    for s in room.seats:
        s.token = TOKEN
    seat, _ = room.take(), room.take()
    hello = seat.hello()
    pushes = [seat.push()]
    for t in range(1, seconds + 1):
        if t in orders:
            seat.handle(json.dumps({"op": "command", "a": [orders[t]]}))
        room.advance(1.0)
        if t % every == 0 or t == seconds:
            p = seat.push()
            if p is not None:
                pushes.append(p)
    views = seat.host.views()
    expected = {k: wire.encode(views[k]) for k in ("status", "chart", "sonar", "overview", "profile", "systems", "rooms", "heard")}
    return {"hello": hello, "pushes": [p for p in pushes if p is not None], "expected": expected}


def render(case: tuple) -> str:
    if case in MENUS:
        data = record_menu()
    elif case in RELOADS:
        data = record_reloads()
    elif case in SOUNDS:
        data = record_sound_targets()
    elif case in SONARS:
        name, key, seed, seconds = case
        data = record_sonar(key, seed, seconds)
    elif case in CENTRALS:
        name, key, seed, seconds, orders, times = case
        data = record_central(key, seed, seconds, orders, times)
    elif case in LOOKOUTS:
        name, cases = case
        data = record_lookout(cases)
    elif case in LOGBOOKS:
        name, games, orders = case
        data = record_logbook(games, orders)
    elif case in BOATS:
        name, key, seed, seconds = case
        data = record_boat(key, seed, seconds)
    elif len(case) == 4:
        name, key, seed, seconds = case
        data = record_chart(key, seed, seconds)
    else:
        name, key, seed, seconds, every, orders = case
        data = record(key, seed, seconds, every, orders)
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"


def _same(a, b) -> bool:
    """Lika som data, med flyttal på 1e-9 när: fixturerna görs på macOS och prövas också i CI på Linux, där libm
    och numpy kan skilja i sista biten."""
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _shape(x):
    """Formen på data utan värdena: nycklarna, typerna och vilka slags poster en lista har."""
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return type(x).__name__
    if isinstance(x, (int, float)):
        return "tal"
    if isinstance(x, dict):
        return tuple((k, _shape(v)) for k, v in sorted(x.items()))
    return ("lista", tuple(sorted({repr(_shape(v)) for v in x})))


def same_fixture(old: str, new: str) -> bool:
    """Två fixturfiler med samma innehåll (hälsningen och sändningarna är text med JSON i).

    Sjökorten (`CHARTS`), sonaren, ubåten, centralen och utsikten görs ur ett scenario med uppvärmning: många minuter plott i flyttal, där en skillnad i
    sista biten mellan macOS och Linux växer och kan vända ett beslut (M4.3 föll så i CI). De prövas exakt på macOS,
    där de görs, och annars bara till formen: att det klienten ritar har samma nycklar och slags poster som i dag."""
    if old == new:
        return True
    a, b = json.loads(old), json.loads(new)
    if any(k in d for k in ("chart", "sonar", "profile", "matare", "bilder", "remsor", "bild") for d in (a, b)):
        return _same(a, b) if sys.platform == "darwin" else _shape(a) == _shape(b)
    for d in (a, b):
        d["hello"] = json.loads(d["hello"])
        d["pushes"] = [json.loads(x) for x in d["pushes"]]
    return _same(a, b)


def main() -> int:
    if os.environ.get("PYTHONHASHSEED") != "0":    # mängdernas ordning på tråden (`changing`) följer strängarnas hash
        env = {**os.environ, "PYTHONHASHSEED": "0"}
        return subprocess.run([sys.executable, __file__, *sys.argv[1:]], env=env).returncode
    check = "--kolla" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for case in (*CASES, *CHARTS, *SONARS, *BOATS, *CENTRALS, *LOOKOUTS, *LOGBOOKS, *MENUS, *SOUNDS, *RELOADS):
        path = OUT / f"{case[0]}.json"
        text = render(case)
        if check:
            if not path.exists() or not same_fixture(path.read_text(encoding="utf-8"), text):
                stale.append(path.relative_to(ROOT))
        else:
            path.write_text(text, encoding="utf-8")
            print(f"{path.relative_to(ROOT)}  {len(text) // 1024} kB")
    if stale:
        print("inte aktuella: " + ", ".join(map(str, stale)) + " (kör `uv run python web/fixturer.py`)")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
