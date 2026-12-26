"""Världsoraklet: botar i världen med flera båtar (karibien) och larm mot sanningen (2026-12-20).

Kör 2–8 båtar i samma hav genom rummet (`sim/net.py`, `Room`), som servern gör: varje båt har en bot som kapten
(återanvända ur `varld.py`: passiv, ja, verktyg, undvik; och skjut, som skyttens: eld på varje säker lösning). Med
`vila=1` (standard) loggar kaptenerna ut och in efter en plan dragen ur fröet: starpom tar befälet efter `GRACE_S`,
båten vilar efter `REST_AFTER_S` (`Sea.rest`) och vaknar när kaptenen kommer tillbaka (`Sea.wake`). En båt som slutat
ersätts efter en stund av en ny (`varld.renewed_boat`, `Sea.renew`, `Room.renew`), som servern gör (`server/omrade.py`).

Reglerna (larmets typ), prövade efter varje sekund i havet:
  1 sänkt_utan_utfall     en båt med `sunk` utan utfall i `World.boat_outcomes`, eller vars spel inte är över (5 s)
    utfall_utan_slut      en båt med utfall vars spel inte är över (5 s)
  2 rapport_efter_slut    en rapport (`ReportDelivered`) från en båt vars spel är över eller som är sänkt
  3 vilande_rör_sig       en vilande båt (`Sea.resting`) som flyttats, girat eller bytt djup
    vilande_hörs          ett ljud eller en utsändning (`World.transients`, `emissions`) från en vilande båt
    vilande_pejlad        en annan båts sonar får bäringar på en vilande båt
    vilande_skadad        en vilande båt som sänks eller får skrovskador
    vilande_mål           en torped som låst på en vilande båt
    vilande_i_havet       en båt både i `Sea.resting` och `World.boats` (eller ingetdera)
  4 utan_befäl            en båt i havet (inte slut, inte vilande) utan kapten och utan starpom medan havet går
    tid_ute               en båt i havet vars tid gått ut (`World.boat_patrol_end`) men som inte slutat (5 s)
    slutad_i_havet        en båt vars spel är över men som ligger kvar i `World.boats`
  5 havet_slut            havets tid är ute (`World.sea_end`) men världen, eller något spel, har inte slutat
  6 sanningsid            en rapport (text eller data) med sanningens id (`OWN2`, `SSN-1`, `B36-1`, `DD1`, `T3` …)
    hör_sig_själv         en båts sonar har en beteckning på båten själv
  7 orakel.py per båt     grund_utan_varning, skjutläge_för_djupt, tjatar, låg_fart_kvar, säker_men_fel,
                          neutral_utan_varning (bara den egna torpedens), text
    undantag              ett undantag i spelet

Loggarna i samma form som skyttens (sök med `sok.py varld-<bot>`): `logs/skytt/varld-<bot>/karibien<N>b-<frö>.jsonl`,
en rad per rapport (med `båt`), botens order som `KAPTEN`, rummets händelser som `RUM` (ut, in, vila, ny båt); sist
utfallen per båt och larmen.

Användning (från repots rot):
    PYTHONHASHSEED=0 uv run python kalibrering/varldsorakel.py [båtar=4] [timmar=12] [frön=1-4] [bot=ja] [vila=1] [hav=clyde] [skede=krig]
bot: passiv, ja, verktyg, undvik, skjut, eller blandat (båt k får botarna i tur och ordning). Fröna som i varld.py
(`4` är 1–4, `3,7`, `1-8`). hav: ett av världens hav som servern öppnar det (med epoken, 9.4); utan: Karibien utan epok. NPROC=n processer. Felkod 1 när något larmat.
"""
import sys as _sys
from pathlib import Path as _Path
ROOT = _Path(__file__).resolve().parents[1]
_sys.path.insert(0, str(ROOT))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import json
import os
import random
import sys
import time
import traceback
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor

from sim.area import AREAS
from sim.events import Boarded, ReportDelivered
from sim.game import Game
from sim.net import Room
from sim.ownship import BOAT_NAMES
from sim.reports import Quality
from sim.scenario.varld import renewed_boat, world_patrol_room
from sim.sea import Sea
from sim.stations.sonar_room import SonarRoom
from sim.weapons import Torpedo

from orakel import HavsOrakel, truth_ids
from varld import END_W, PHASE_W, Captain, parse_seeds

OUT = ROOT / "logs" / "skytt"
BOTS = ("passiv", "ja", "verktyg", "undvik", "skjut")
GRACE = 5                   # sekunder en båt får på sig att sluta (regel 1, 4)
ONLINE_S = (60 * 60, 4 * 3600)       # kaptenen spelar så här länge (speltid) …
OFFLINE_S = (20 * 60, 3 * 3600)      # … och är borta så här länge
RENEW_AFTER_S = 20 * 60              # en båt som slutat ersätts efter så här lång tid
SHOT_GAP_S = 240


# ---------------------------------------------------------------------- botarna
class Shooter(Captain):
    """Skjut-boten (som skyttens `skjut`): ja-boten som också skjuter (`eld`, upprepad en gång förbi frågorna) på
    varje säker lösning som inte är civil eller vän, går själv till skjutdjup och skjutfart."""

    def __init__(self):
        super().__init__("ja")
        self.last_shot: dict[str, int] = {}
        self.limit_t = -10**9
        self.shots = 0

    def step(self, g: Game) -> None:
        super().step(g)
        if g.now % 10:
            return
        o = g.boat.state
        for tr in list(g.knowledge.tracks.values()):
            sol = tr.solution
            if sol is None or not tr.held or tr.sunk or tr.civil or tr.friendly or sol.quality != Quality.SAKER:
                continue
            if g.now - self.last_shot.get(tr.designation, -10**9) < SHOT_GAP_S:
                continue
            if o.depth > 95 or o.speed > 12:
                if g.now - self.limit_t > 60:
                    self.limit_t = g.now
                    g.command(", ".join((["djup 60"] if o.depth > 95 else []) + (["fart 8"] if o.speed > 12 else [])))
                continue
            self.last_shot[tr.designation] = g.now
            mine = lambda: sum(1 for c in g.world.contacts if isinstance(c, Torpedo) and c.owner_id == g.boat.id)
            n0 = mine()
            for _ in range(2):
                g.command(f"eld {tr.designation}")
                if mine() > n0:
                    self.shots += 1
                    break
            break


def make_bot(bot: str, k: int):
    name = BOTS[k % len(BOTS)] if bot == "blandat" else bot
    return (Shooter() if name == "skjut" else Captain(name)), name


# ---------------------------------------------------------------------- oraklet per båt (regel 7)
class BoatOrakel(HavsOrakel):
    """`orakel.py` (havens regler, VK1) för en båt bland flera: grundstötningen är båtens egen, och bara det neutrala fartyg båtens egen
    torped sänkt räknas (världens `grounded_t` och sänkta gäller alla båtar)."""

    def _grounded(self) -> bool:
        hs = self.g.boat.sys.hull_stop
        return hs is not None and hs[2] == "bottom"

    def _mine(self, v) -> bool:
        return self.g.world.mission.get("sunk_by", {}).get(v.id) == self.g.boat.id


# ---------------------------------------------------------------------- världsoraklet
class WorldOrakel:
    """Följer rummet (havet, båtarnas spel och platser) och larmar när en regel bryts (modulens text).

    `attach(n)` för varje spel (också nya båtar efter `renew`); `after_step()` efter varje sekund havet gått;
    `larm` är listan (dict: typ, båt, t, klocka, text, sammanhang)."""

    def __init__(self, room: Room, log=None, context: int = 8):
        self.room = room
        self.yes: set[int] = set()              # platserna vars kapten säger ja till allt; starpom följer alltid råden
        self.log = log
        self.context = context
        self.larm: list[dict] = []
        self._said: set = set()
        self.recent: dict[str, deque] = {}
        self.orakel: dict[str, BoatOrakel] = {}
        self.sunk_t: dict[str, int] = {}
        self.outcome_t: dict[str, int] = {}
        self.rest: dict[str, tuple] = {}         # vilande båt → (vilan började, läget, skrovet)
        self.ids: set[str] = set()
        for n in range(len(room.games)):
            self.attach(n, new=self.world.time == 0)

    @property
    def world(self):
        return self.room.games[0].world

    def write(self, rec: dict) -> None:
        if self.log is not None:
            print(json.dumps(rec, ensure_ascii=False, default=str), file=self.log)

    def flag(self, kind: str, boat: str | None, text: str, key: str | None = None) -> None:
        k = (kind, boat, key if key is not None else text)
        if k in self._said:
            return
        self._said.add(k)
        g = self.room.games[0]
        ctx = list(self.recent.get(boat, ())) if boat else []
        self.larm.append({"typ": kind, "båt": boat, "t": self.world.time, "klocka": g.clock_str(), "text": text,
                          "sammanhang": ctx})

    def attach(self, n: int, new: bool = True) -> None:
        """Lyssna på båten på plats n. `new`: den går in i havet nu (`fiende_vid_inträdet`); i ett hav som redan gått har båtarna det bakom sig."""
        g = self.room.games[n]
        bid = g.boat.id
        self.recent[bid] = deque(maxlen=self.context)
        self.orakel[bid] = BoatOrakel(g, context=self.context, says_yes=False, ids_too=False)
        if not new:
            self.orakel[bid].entered_t = -10**9
        g.bus.subscribe(Boarded, _OnBoarded(self, n))
        g.bus.subscribe(ReportDelivered, _OnReport(self, g))
        self._learn_ids()

    def entered(self, n: int) -> None:
        """Båten på plats n gick in i havet nu."""
        g = self.room.games[n]
        self.orakel[g.boat.id].entered_t = g.now

    def _learn_ids(self) -> None:
        w = self.world
        self.ids |= {v.id for v in w.contacts} | {b.id for b in w.all_boats}

    # --- rapporterna (regel 2 och 6) --------------------------------------------------
    def on_report(self, g: Game, r) -> None:
        bid = g.boat.id
        txt = r.text or ""
        o = g.boat.state
        self.recent[bid].append(f"{g.clock_str()} {r.type}: {txt[:140]}")
        self.write({"t": g.now, "klocka": g.clock_str(), "båt": bid, "typ": r.type, "roll": r.role, "slag": r.kind,
                    "data": r.data, "text": r.text,
                    "egen": [round(o.x, 4), round(o.y, 4), round(o.depth), round(o.course), round(o.speed, 1)]})
        if g.over:
            self.flag("rapport_efter_slut", bid, f"{r.type} efter spelets slut: {txt[:120]}", key="over")
        elif bid in self.sunk_t and g.now - self.sunk_t[bid] > 1:
            self.flag("rapport_efter_slut", bid, f"{r.type} {g.now - self.sunk_t[bid]} s efter att båten sänkts: "
                      f"{txt[:120]}", key="sunk")
        bad = truth_ids(txt, self.ids) | truth_ids(r.data, self.ids)
        if bad:
            self.flag("sanningsid", bid, f"{', '.join(sorted(bad))} i {r.type}: {txt[:140]}", key=r.type)

    # --- varje sekund ---------------------------------------------------------------
    def after_step(self) -> None:
        room, w = self.room, self.world
        t = w.time
        if t % 60 == 0:
            self._learn_ids()
        sea = room.games[0].sea
        for n, (seat, g) in enumerate(zip(room.seats, room.games)):
            b, bid = g.boat, g.boat.id
            resting = n in sea.resting
            # regel 1
            if b.sunk:
                self.sunk_t.setdefault(bid, t)
                if t - self.sunk_t[bid] >= GRACE and (w.boat_outcome(bid) is None or not g.over):
                    self.flag("sänkt_utan_utfall", bid, f"{bid} sänkt {self.sunk_t[bid]} s, utfall "
                              f"{(w.boat_outcome(bid) or {}).get('outcome')}, spelet {'över' if g.over else 'går'}",
                              key="")
            out = w.boat_outcome(bid)
            if out is not None:
                self.outcome_t.setdefault(bid, t)
                if not g.over and t - self.outcome_t[bid] >= GRACE:
                    self.flag("utfall_utan_slut", bid, f"utfall {out.get('outcome')} men spelet går", key="")
            # regel 3
            in_boats = b in w.boats
            if resting == in_boats:
                self.flag("vilande_i_havet", bid, f"vilar {resting}, i havet {in_boats}", key=str(resting))
            if resting:
                pose = (b.state.x, b.state.y, b.state.course, b.state.depth)
                r0 = self.rest.setdefault(bid, (t, pose, b.sys.hull, b.sunk))
                if pose != r0[1]:
                    self.flag("vilande_rör_sig", bid, f"{_pose(r0[1])} ⇒ {_pose(pose)} i vilan", key=str(r0[0]))
                if b.sys.hull < r0[2] or (b.sunk and not r0[3]):
                    self.flag("vilande_skadad", bid, f"skrovet {r0[2]:.2f} ⇒ {b.sys.hull:.2f}, sänkt {b.sunk}",
                              key=str(r0[0]))
                # det som hördes sekunden innan vilan (båten sänkt eller slutad i samma steg) räknas inte
                for tr in w.transients:
                    if tr.source_id == bid and tr.t >= r0[0]:
                        self.flag("vilande_hörs", bid, f"ljudet {tr.kind} från den vilande båten", key=tr.kind)
                for em in w.emissions:
                    if em.source_id == bid and em.t >= r0[0]:
                        self.flag("vilande_hörs", bid, f"utsändningen {em.kind} från den vilande båten", key=em.kind)
                for c in w.contacts:
                    if isinstance(c, Torpedo) and not c.done and c.locked == bid:
                        self.flag("vilande_mål", bid, f"torpeden {c.id} har låst på den vilande båten", key=c.id)
                if t % 10 == 0:
                    self._heard_resting(n, r0[0])
            elif (r0 := self.rest.pop(bid, None)) is not None:
                o = self.orakel[bid]
                if o.slow_since is not None:            # tiden i vilan är ingen gång i låg fart (`låg_fart_kvar`)
                    o.slow_rest += t - r0[0]
                o.still_t = None                        # och ingen tid stilla: besättningen kunde inget säga (`stilla`)
            # regel 4
            if in_boats and not g.over and not resting and seat.who not in ("kapten", "starpom"):
                self.flag("utan_befäl", bid, f"i havet med '{seat.who}'", key=seat.who)
            end = w.boat_patrol_end(bid)
            if in_boats and end is not None and t >= end + GRACE and not g.over:
                self.flag("tid_ute", bid, f"tiden ute {end} s, utfall {(out or {}).get('outcome')}", key="")
            if g.over and in_boats and w.outcome is None:
                self.flag("slutad_i_havet", bid, f"spelet över ({(out or {}).get('outcome')}) men båten i havet",
                          key="")
            # regel 6: sonar hör båten själv
            if t % 60 == 0 and not g.over:
                sensor = g.station(SonarRoom).sensor
                if sensor.designation_of(bid) is not None:
                    self.flag("hör_sig_själv", bid, f"sonar har {sensor.designation_of(bid)} på båten själv", key="")
            # regel 7
            if not g.over and not resting:
                self.orakel[bid].says_yes = seat.who == "starpom" or n in self.yes
                if seat.who == "starpom" and self.orakel[bid].waits_for_captain():
                    self.orakel[bid].still_t = None     # ytläget och vägen upp för en sändning är kaptenens beslut: starpom väntar rätt (`stilla`)
                self.orakel[bid].tick()
        # regel 5
        if w.sea_end is not None and t >= w.sea_end + GRACE and \
                (w.outcome is None or not all(g.over for g in room.games)):
            self.flag("havet_slut", None, f"havets tid ute ({w.sea_end} s), världens utfall "
                      f"{(w.outcome or {}).get('outcome')}, spel som går: "
                      f"{[g.boat.id for g in room.games if not g.over]}", key="")

    def _heard_resting(self, n: int, since: int) -> None:
        """Regel 3: en annan båts sonar (och kunskap) har bäringar på den vilande båten efter att vilan började."""
        bid = self.room.games[n].boat.id
        for k, g in enumerate(self.room.games):
            if k == n or g.over:
                continue
            d = g.station(SonarRoom).sensor.designation_of(bid)
            tr = g.knowledge.track(d) if d else None
            if tr is not None and tr.observations and tr.observations[-1].t > since + 1:
                self.flag("vilande_pejlad", bid, f"{g.boat.id} har bäring på {d} (den vilande båten) "
                          f"{g.now - since} s in i vilan", key=g.boat.id)

    def boat_larm(self) -> None:
        """Regel 7: larmen ur `orakel.py` per båt, in i listan."""
        for bid, o in self.orakel.items():
            for kind, klocka, text, ctx in o.larm:
                self.larm.append({"typ": kind, "båt": bid, "t": None, "klocka": klocka, "text": text,
                                  "sammanhang": ctx})
            o.larm = []


class _OnBoarded:
    """En ledig båt som får sin kapten går in då, inte när oraklet började lyssna."""

    def __init__(self, orakel: WorldOrakel, n: int):
        self.o, self.n = orakel, n

    def __call__(self, e) -> None:
        self.o.entered(self.n)


class _OnReport:
    """Prenumerationen på en båts rapporter (en klass, inte en lambda)."""

    def __init__(self, orakel: WorldOrakel, game: Game):
        self.o, self.g = orakel, game

    def __call__(self, e) -> None:
        self.o.on_report(self.g, e.report)


class _Feed:
    """Boten hör rapporterna medan den är kapten (utan `Captain.feed` svarar ja-boten aldrig ja på ett förslag)."""

    def __init__(self, bot: Captain, seat, game: Game):
        self.bot, self.seat, self.g = bot, seat, game

    def __call__(self, e) -> None:
        if self.seat.connected:
            self.bot.feed(self.g, e)


def _pose(p) -> str:
    return f"({p[0]:.3f}, {p[1]:.3f}, {p[2]:.0f}°, {p[3]:.0f} m)"


# ---------------------------------------------------------------------- körningen
class _Maker:
    def __init__(self, scenario, seed, sea):
        self.scenario, self.seed, self.sea = scenario, seed, sea

    def __call__(self):
        return Game(self.scenario, seed=self.seed, sea=self.sea)


def world_state(phase: str) -> dict | None:
    """Lobbyns läge åt ett hav som öppnas i `phase` (fred: havet börjar när världen gör det)."""
    w = PHASE_W[phase]
    return {"w": w, "lage": phase, "steg": [], "slut_w": END_W, "nyheter": [], "namn": [], "slut_nara": False} if w else None


def build_room(seed: int, boats: int, area: str = "", phase: str = "fred") -> Room:
    """Karibien utan epok, eller med `area` havet som på servern: epoken i läget `phase`, och varje båt går in med en order."""
    scs = world_patrol_room(random.Random(seed), AREAS[area], boats=boats, epoch=True, state=world_state(phase)) if area \
        else world_patrol_room(random.Random(seed), boats=boats)
    sea = Sea(scs[0].world)
    games = [Game(sc, seed=seed, sea=sea) for sc in scs]
    if area:
        for n in range(boats):
            sea.rest(n)
        if AREAS[area].key in ("bjorno", "giuk"):       # passen (V4): båtarna är på genomresa, med sin packning
            from passet import WAYS, bag_of
            ways = list(WAYS[area].values())
            for n in range(boats):
                boat, sc = renewed_boat(scs[0], random.Random(f"in:{seed}:{n}"), n, old=games[n].boat,
                                        arrival={**bag_of(area, *ways[(seed + n) % 2]), "name": BOAT_NAMES[n]})
                games[n] = sea.renew(n, boat, _Maker(sc, seed, sea), idle=True)
        for n in range(boats):
            sea.wake(n, fresh=True)
    return Room(area or "karibien", seed, games=games)


def run(args) -> dict:
    boats, hours, seed, bot, sessions, write, *rest = args
    area = rest[0] if rest else ""
    phase = rest[1] if len(rest) > 1 else "fred"
    mode = f"varld-{bot}"
    log = None
    if write:
        (OUT / mode).mkdir(parents=True, exist_ok=True)
        log = open(OUT / mode / f"{area or 'karibien'}{boats}b-{seed}.jsonl", "w")
    room = build_room(seed, boats, area, phase)
    plan = random.Random(f"plan:{seed}")
    orakel = WorldOrakel(room, log)
    w = room.games[0].world
    bots = [make_bot(bot, k) for k in range(boats)]
    switch = [plan.randint(*ONLINE_S) for _ in range(boats)]    # nästa byte (världens tid)
    ended_t: dict[int, int] = {}
    events = Counter()
    rested: set[int] = set()
    now = 0.0

    def rum(n, what):
        events[what] += 1
        orakel.write({"t": w.time, "klocka": room.games[0].clock_str(), "båt": room.games[n].boat.id, "typ": "RUM",
                      "text": what})

    def captain(n):
        g = room.games[n]
        orig = g.command

        def command(text, *a, **kw):
            orakel.write({"t": g.now, "klocka": g.clock_str(), "båt": g.boat.id, "typ": "KAPTEN", "text": text})
            events["svar"] += text in ("ja", "nej")
            return orig(text, *a, **kw)
        g.command = command          # botens order i loggen (bara här, sparas aldrig)
        g.bus.subscribe(ReportDelivered, _Feed(bots[n][0], room.seats[n], g))

    for n, seat in enumerate(room.seats):
        room.take(token=seat.token)
        bots[n][0].begin(room.games[n])
        captain(n)
    end_t = int(hours * 3600)
    try:
        for _ in range(end_t * 4):
            if w.time >= end_t or room.over:
                break
            # kaptenerna går och kommer (världens tid)
            for n, seat in enumerate(room.seats):
                g = room.games[n]
                if g.over:
                    if seat.connected:
                        room.release(seat, now=now)
                        ended_t[n] = w.time
                        rum(n, f"slut: {(w.boat_outcome(g.boat.id) or {}).get('outcome')}")
                    elif n in g.sea.resting and w.time - ended_t.setdefault(n, w.time) >= RENEW_AFTER_S \
                            and w.outcome is None:
                        old = g.boat.id
                        boat, sc = renewed_boat(g.scenario, random.Random(f"{seed}:{n}:{w.time}"), n)
                        game = g.sea.renew(n, boat, _Maker(sc, plan.randrange(1 << 31), g.sea))
                        room.renew(n, game)
                        orakel.attach(n)
                        bots[n] = make_bot(bot, n + boats)
                        room.take(token=room.seats[n].token)
                        bots[n][0].begin(game)
                        captain(n)
                        ended_t.pop(n, None)
                        switch[n] = w.time + plan.randint(*ONLINE_S)
                        rum(n, f"ny båt {boat.id} efter {old}")
                    continue
                if not sessions or w.time < switch[n]:
                    continue
                if seat.connected:
                    if room.connected > 1:
                        room.release(seat, now=now)
                        switch[n] = w.time + plan.randint(*OFFLINE_S)
                        rum(n, "ut")
                    else:
                        switch[n] = w.time + 600
                else:
                    was = seat.who
                    room.take(token=seat.token)
                    bots[n][0].begin(g)
                    switch[n] = w.time + plan.randint(*ONLINE_S)
                    rum(n, f"in ({was})")
            if room.connected == 0:              # ingen kvar som kan spela: den som slutat längst sedan går in
                live = [n for n, g in enumerate(room.games) if not g.over]
                if not live:
                    break
                n = min(live, key=lambda k: switch[k])
                room.take(token=room.seats[n].token)
                bots[n][0].begin(room.games[n])
                switch[n] = w.time + plan.randint(*ONLINE_S)
                rum(n, "in (ensam)")
            t0 = w.time
            room.tend(now)
            for s in room.seats:
                if s.who == "vila" and s.n not in rested:
                    rested.add(s.n)
                    rum(s.n, "vila")
                elif s.who != "vila":
                    rested.discard(s.n)
            scale = max(1, room.scale())
            now += 1.0 / scale
            room.advance(1.0 / scale)
            if w.time == t0:
                continue
            orakel.yes = {n for n, (_, name) in enumerate(bots) if name == "ja"}
            orakel.after_step()
            for n, seat in enumerate(room.seats):
                g = room.games[n]
                if seat.connected and not g.over:
                    bots[n][0].step(g)
    except Exception:
        tb = traceback.format_exc().splitlines()
        orakel.larm.append({"typ": "undantag", "båt": None, "t": w.time, "klocka": room.games[0].clock_str(),
                            "text": tb[-1], "sammanhang": tb[-12:]})
    orakel.boat_larm()
    outs = {g.boat.id: (w.boat_outcome(g.boat.id) or {}).get("outcome") or "pågår" for g in room.games}
    outs.update({k: v.get("outcome") for k, v in w.boat_outcomes.items()})
    answers = events.pop("svar", 0)
    shots = sum(b.shots for b, _ in bots if isinstance(b, Shooter))
    larm = orakel.larm
    if log is not None:
        orakel.write({"utfall": outs, "minuter": w.time // 60, "skott": shots, "svar": answers, "rum": dict(events), "larm": larm})
        log.close()
    return {"seed": seed, "boats": boats, "mins": w.time // 60, "outs": outs, "events": dict(events),
            "shots": shots, "answers": answers, "larm": larm}


def summary(rows: list[dict], bot: str) -> None:
    print(f"\n=== världsoraklet, {bot}: {len(rows)} frön, {rows[0]['boats'] if rows else 0} båtar")
    for r in rows:
        print(f"\nfrö {r['seed']}: {r['mins']} min, rummet {r['events']}, svar på förslag {r['answers']}, skott {r['shots']}")
        print("   utfall: " + ", ".join(f"{k} {v}" for k, v in sorted(r["outs"].items())))
        by = Counter(a["typ"] for a in r["larm"])
        print("   larm: " + (", ".join(f"{k} {n}" for k, n in by.most_common()) or "inga"))
    by_kind = defaultdict(list)
    for r in rows:
        for a in r["larm"]:
            by_kind[a["typ"]].append((r["seed"], a))
    print("\n## larm per regel")
    if not by_kind:
        print("inga larm")
    for kind, items in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        print(f"\n# {kind}: {len(items)} i frö {sorted({s for s, _ in items})}")
        for t, n in Counter(a["text"] for _, a in items).most_common(4):
            print(f"   {n}× {t[:200]}")
        s, a = items[0]
        print(f"   först: frö {s} {a['klocka']} {a['båt']}")
        for line in a["sammanhang"][-5:]:
            print(f"     {line[:190]}")


def parse(argv: list[str]) -> dict:
    a = {"båtar": 4, "timmar": 12.0, "frön": "1-4", "bot": "ja", "vila": 1, "hav": "", "skede": "fred"}
    for x in argv:
        k, _, v = x.partition("=")
        if k not in a:
            raise SystemExit(f"okänt argument {x!r}: {', '.join(a)}")
        a[k] = v
    bot = a["bot"]
    if bot not in (*BOTS, "blandat"):
        raise SystemExit(f"okänd bot {bot!r}: {', '.join((*BOTS, 'blandat'))}")
    return {"boats": int(a["båtar"]), "hours": float(a["timmar"]), "seeds": parse_seeds(str(a["frön"])),
            "bot": bot, "sessions": bool(int(a["vila"])), "area": a["hav"], "phase": a["skede"]}


def main(argv: list[str]) -> int:
    p = parse(argv)
    t0 = time.time()
    jobs = [(p["boats"], p["hours"], s, p["bot"], p["sessions"], True, p["area"], p["phase"]) for s in p["seeds"]]
    with ProcessPoolExecutor(int(os.environ.get("NPROC", os.cpu_count() or 4))) as ex:
        rows = list(ex.map(run, jobs, chunksize=1))
    summary(rows, p["bot"])
    print(f"\n{time.time() - t0:.0f} s; loggarna i {OUT / ('varld-' + p['bot'])}/", file=sys.stderr)
    return 1 if any(r["larm"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
