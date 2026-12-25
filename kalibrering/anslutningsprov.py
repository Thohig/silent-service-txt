"""Anslutningsprovet (planens V6): botar som går in och ut ur världen på en lokalt startad server, och larm när
rummets regler för kaptenerna bryts.

Som `omraden_last.py` startas servern (`python -m server`) här med en tillfällig datamapp, och 4–8 botar går in i
Karibien över websocketen (`{"op": "enter", "area": "karibien", "player": …}`), ber om tid `tid`, säger `ja` och
girar som en spelare. Efter en plan ur fröet gör de det spelare gör med anslutningen:

  kort          anslutningen bryts (utan stängning) och kommer tillbaka före `GRACE_S`, med samma nyckel (var fjärde
                genast)
  långt         bryts och kommer tillbaka efter `GRACE_S`: starpom har befälet (hälften väntar tills båten vilar,
                `REST_AFTER_S`)
  utloggning    stänger anslutningen (som att stänga sidan) och går in igen med samma nyckel
  ny nyckel     stänger och går in med en ny spelarnyckel (en annan webbläsare): en annan båt
  alla går      alla stänger: området ska sparas och stängas, och öppnas likadant när de går in igen (mitt i och sist)
  slut          en båt som slutat (sänkt, hemkallad): ut och in igen med samma nyckel, en ny båt

Som klienten (`web/client/src/anslutning.ts`) försöker en bot igen när servern säger "båten har redan en kapten"
(den har inte märkt att den gamla anslutningen dött) eller "området stängdes", i upp till 60 s.

Reglerna (larmets typ), prövade på det botarna får (platsraden `seats` i varje sändning, hälsningen, rapporterna),
på serverns hälsa (`/k114/halsa`, `/k114/omraden`), dess logg och processernas minne:
  1 fel_båt              samma nyckel fick en annan båt, eller en "ny", fast den förra inte slutat
    ny_nyckel_fel        en ny nyckel fick en båt som en annan nyckel har, eller ingen ny båt
    avvisad              servern sa nej (också "området är fullt" innan alla båtar har en ägare) eller svarade inte
  2 starpom_för_tidigt   starpom tog befälet före `GRACE_S` efter att kaptenen försvann (utom när han var den siste)
    utan_befäl           en båt utan kapten och utan starpom längre än `GRACE_S` (+10 s), en okänd plats, eller
                         kaptenen kommer tillbaka och starpom har inte befälet ("Kapten, ni har befälet")
    kapten_kvar          platsen står som "kapten" 15 s efter att anslutningen bröts (servern märkte det inte)
  3 vila_för_tidigt      båten vilar före `REST_AFTER_S` spelsekunder med starpom
    vila_sent            eller mer än 60 s efter (`vila_uteblir`: inte alls 120 s efter)
  4 ingen_lägesrapport   kaptenen kom tillbaka till en båt där starpom hade befälet (eller som vilade) och fick
                         ingen lägesrapport (`xo.handback`) inom 180 spelsekunder
  5 stängs_inte          området har en process 35 s efter att den siste gått
    inte_sparad          ingen sparfil efter att området stängts
    öppnas_annorlunda    området öppnades med en annan tid i havet, andra båtar eller en annan epok
  6 serverlogg           en rad i serverns logg (lobbyn och områdenas processer) som inte är känd och ofarlig
    serverfel            servern skickade ett fel till en bot som inte bett om det ("felaktigt meddelande" …)
  7 minne                lobbyn och områdena tillsammans över taket (`minne`, MB; tjänstens `MemoryMax` är 256)
    undantag             ett undantag i provet självt

Loggen i skyttens form (`sok.py anslutning --larm`): `logs/skytt/anslutning/karibien-<frö>.jsonl`, en rad per rapport
och per händelse i rummet (`RUM`: in, ut, platsernas byten, provets steg), sist utfallet och larmen; serverns logg
bredvid (`karibien-<frö>.server.log`).

    uv run python kalibrering/anslutningsprov.py [botar=6] [timmar=2] [tid=10] [frö=1] [paus=0] [minne=256]
                                                 [vägg_min=120] [grace=] [vila=]

`timmar` är speltid i havet (botarnas tid). `paus` är sekunderna mellan avbrotten (×0,5–1,5). Med 0, som är standard
(kaptenen 2026-12-21), spelar alla hela tiden: inga avbrott, havet går i tid 10 och två speltimmar tar ~12 min; båtar som
slutat, stängningen och öppnandet (mitt i och sist) prövas ändå. Ange `paus=60` när det är pauserna, utloggningen, starpom
eller vilan som provas (V6: 2 h 50 min för två speltimmar). Takten i världen mäts med `varld.py takt` (matning_ci.py), inte här. `grace` (verkliga sekunder) och `vila` (spelsekunder) kortar `GRACE_S` och
`REST_AFTER_S` i provets egen server (områdets process startas då genom `omrade` här), för testet
(`tests/test_anslutningsprov.py`); utan dem gäller spelets. Felkod 1 när något larmat.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # repots rot

import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "logs" / "skytt" / "anslutning"
GRACE_ENV = "K114_PROV_GRACE_S"
REST_ENV = "K114_PROV_VILA_S"

RETRY_S = (1, 2, 4, 8, 15, 30)          # som klienten (anslutning.ts FORSOK_S)
RETRY_FOR_S = 60.0                      # … och lika länge (FORSTA_S)
TRANSIENT = ("båten har redan en kapten", "området stängdes", "för många anslutningar")
SCALE_AGAIN_S = 3.0                     # ett larm satte takten till 1: be om den igen efter så många sekunder
JA_S = 20.0
PRESENCE_S = 60.0                       # närvaron när båten slutat (klientens NARVARO_S)
PRESENCE_OP = "narvaro"                 # sim/net.py PRESENCE_OP
TURN_GAME_S = 1800
EARLY_TOL_S = 3.0                       # starpom före GRACE_S − så här: för tidigt
LATE_TOL_S = 10.0                       # utan befäl efter GRACE_S + så här
GHOST_S = 15.0                          # platsen står som kapten så länge efter en bruten anslutning
REST_EARLY_S = 30                       # spelsekunder
REST_LATE_S = 60
REST_NEVER_S = 120
HANDBACK_S = 180                        # spelsekunder
CLOSE_WAIT_S = 35.0                     # CLOSE_TIMEOUT_S (20) och lite till
SAMPLE_S = 15.0
# Rader i serverns logg som hör till ett vanligt lopp: websockets egna (en bruten anslutning) och områdets epok.
BENIGN = (re.compile(r"^\S+: epok \d+ slut \("),)
KINDS = ("kort", "långt", "utloggning", "ny nyckel")
FIRST_PLAN = ("kort", "långt", "utloggning", "ny nyckel", "långt")     # det första provet gör allt en gång


def clock(seconds: float) -> str:
    s = int(seconds) % 86400
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


class Larm:
    """Larmen i världsoraklets form (typ, båt, t, klocka, text, sammanhang), ett per typ, båt och nyckel."""

    def __init__(self, start_clock: int = 0, context: int = 8) -> None:
        self.start_clock = start_clock
        self.items: list[dict] = []
        self._said: set = set()
        self.recent: dict[str | None, deque] = {}
        self.context = context
        self.log = None
        self.now = 0

    def write(self, rec: dict) -> None:
        if self.log is not None:
            print(json.dumps(rec, ensure_ascii=False, default=str), file=self.log, flush=True)

    def note(self, boat: str | None, typ: str, text: str) -> None:
        """En rad i loggen (en rapport eller rummets händelse) och i båtens sammanhang."""
        line = f"{clock(self.start_clock + self.now)} {typ}: {text}"
        self.recent.setdefault(boat, deque(maxlen=self.context)).append(line)
        self.write({"t": self.now, "klocka": clock(self.start_clock + self.now), "typ": typ, "båt": boat,
                    "text": text})

    def flag(self, kind: str, boat: str | None, text: str, key: str | None = None) -> None:
        k = (kind, boat, key if key is not None else text)
        if k in self._said:
            return
        self._said.add(k)
        self.items.append({"typ": kind, "båt": boat, "t": self.now, "klocka": clock(self.start_clock + self.now),
                           "text": text, "sammanhang": list(self.recent.get(boat, ()))})
        self.note(boat, "LARM", f"{kind}: {text}")


class _Entry:
    def __init__(self, name: str, who: str, real: float, game: int) -> None:
        self.name, self.who, self.since_real, self.since_game = name, who, real, game
        self.dropped: float | None = None       # när provets anslutning till båten bröts (verklig tid)
        self.starpom_game: int | None = None    # spelsekunden då starpom tog befälet
        self.exempt = False                     # alla gick (området stängs): starpom tar befälet direkt, med flit


class Watch:
    """Platserna som botarna ser dem (`seats` i sändningarna) och reglerna 2 och 3: när starpom tar befälet, när båten
    vilar, och att ingen båt står utan kapten och utan starpom. Utan nät (`tests/test_anslutningsprov.py`)."""

    WHO = {"kapten", "starpom", "borta", "vila", "ledig", "slut", "staben"}        # staben: en medbåt (M10.2)

    def __init__(self, larm: Larm, grace: float, rest: int) -> None:
        self.larm, self.grace, self.rest = larm, grace, rest
        self.seats: list[_Entry] = []
        self.changes: Counter = Counter()

    def name(self, n: int) -> str | None:
        return self.seats[n].name if n < len(self.seats) else None

    def who(self, n: int) -> str | None:
        return self.seats[n].who if n < len(self.seats) else None

    def see(self, seats: list, game: int, real: float) -> None:
        """Platsraden ur en sändning: [[namn, vem], …]."""
        for n, (name, who) in enumerate(seats):
            if n >= len(self.seats):
                self.seats.append(_Entry(name, who, real, game))
                self._check_who(n, who)
                continue
            e = self.seats[n]
            if name != e.name:                  # en ny båt på platsen (`Room.renew`)
                self.larm.note(name, "RUM", f"plats {n}: {e.name} ⇒ {name} ({who})")
                self.seats[n] = _Entry(name, who, real, game)
                self._check_who(n, who)
                continue
            if who == e.who or (e.who == "vila" and who == "starpom" and game <= e.since_game):
                continue                        # lika, eller en äldre rad genom en långsammare bots anslutning
            self.changes[(e.who, who)] += 1
            self.larm.note(name, "RUM", f"{e.who} ⇒ {who}")
            if who == "starpom":
                if e.dropped is not None and not e.exempt and real - e.dropped < self.grace - EARLY_TOL_S:
                    self.larm.flag("starpom_för_tidigt", name,
                                   f"starpom tog befälet {real - e.dropped:.0f} s efter att kaptenen försvann "
                                   f"(GRACE_S {self.grace:.0f})", key=f"{n}:{e.dropped}")
                e.starpom_game = game
            elif who == "vila" and e.starpom_game is not None:
                d = game - e.starpom_game
                if d < self.rest - REST_EARLY_S:
                    self.larm.flag("vila_för_tidigt", name, f"båten vilar {d} spelsekunder efter att starpom tog "
                                   f"befälet (REST_AFTER_S {self.rest})", key=f"{n}:{e.starpom_game}")
                elif d > self.rest + REST_LATE_S:
                    self.larm.flag("vila_sent", name, f"båten vilar först {d} spelsekunder efter att starpom tog "
                                   f"befälet (REST_AFTER_S {self.rest})", key=f"{n}:{e.starpom_game}")
            elif who == "kapten":
                e.dropped, e.starpom_game, e.exempt = None, None, False
            e.who, e.since_real, e.since_game = who, real, game
            self._check_who(n, who)

    def _check_who(self, n: int, who: str) -> None:
        if who not in self.WHO:
            self.larm.flag("utan_befäl", self.seats[n].name, f"okänd plats {who!r}")

    def dropped(self, n: int, real: float) -> None:
        if n < len(self.seats):
            self.seats[n].dropped = real

    def returned(self, n: int) -> None:
        """Kaptenen är tillbaka (hälsningen): avbrottet kan ha varit för kort för att synas i någon sändning."""
        if n < len(self.seats):
            self.seats[n].dropped = None
            self.seats[n].exempt = False    # efter "alla går": platsen kan ha stått som kapten i provets bild hela tiden

    def exempt_all(self) -> None:
        for e in self.seats:
            e.exempt = True

    def lift(self) -> None:
        """Området är öppnat igen och alla botar tillbaka: undantaget gällde bara överlämnandet då. Platser som ingen
        kommer tillbaka till (en lämnad nyckel, en bot som fick nej) prövas mot reglerna igen."""
        for e in self.seats:
            e.exempt = False

    def tick(self, game: int, real: float, observed: bool) -> None:
        """Det som ska ha hänt: starpom efter `GRACE_S`, vilan efter `REST_AFTER_S`, en bruten anslutning märkt.
        observed: någon bot är ansluten och ser platserna (annars vet provet inget nytt)."""
        if not observed:
            return
        for n, e in enumerate(self.seats):
            if e.exempt:
                continue
            if e.who == "borta" and real - e.since_real > self.grace + LATE_TOL_S:
                self.larm.flag("utan_befäl", e.name, f"utan kapten och utan starpom i {real - e.since_real:.0f} s "
                               f"(GRACE_S {self.grace:.0f})", key=f"{n}:{e.since_real}")
            if e.who == "kapten" and e.dropped is not None and real - e.dropped > GHOST_S:
                self.larm.flag("kapten_kvar", e.name, f"platsen står som kapten {real - e.dropped:.0f} s efter att "
                               "anslutningen bröts", key=f"{n}:{e.dropped}")
            if e.who == "starpom" and e.starpom_game is not None and game - e.starpom_game > self.rest + REST_NEVER_S:
                self.larm.flag("vila_uteblir", e.name, f"starpom har haft befälet {game - e.starpom_game} "
                               f"spelsekunder utan att båten vilar (REST_AFTER_S {self.rest})",
                               key=f"{n}:{e.starpom_game}")


class Refused(Exception):
    pass


class Bot:
    """En spelare: en nyckel, en anslutning i taget, och en båt."""

    def __init__(self, prov: "Prov", i: int) -> None:
        from server.spelare import new_key
        self.prov, self.i = prov, i
        self.key = new_key()
        self.n: int | None = None           # platsen (båten) i området
        self.name: str | None = None
        self.ws = None
        self.reader: asyncio.Task | None = None
        self.now = 0
        self.scale_now = 1
        self.over = False
        self.busy = False                   # mitt i ett av provets steg
        self.handback_by: int | None = None
        self.closing = False                # provet stänger anslutningen själv: inget fel
        self.last_ja = self.last_scale = 0.0
        self.turn_at: int | None = None
        self.renewed_from: int | None = None    # platsen vars båt slutat: nyckeln fick en ny båt vid senaste in

    @property
    def connected(self) -> bool:
        return self.ws is not None

    @property
    def label(self) -> str:
        return self.name or f"bot{self.i}"

    async def send(self, text: str) -> None:
        if self.ws is not None:
            try:
                await self.ws.send(json.dumps({"op": "command", "a": [text]}))
            except Exception:
                pass

    async def presence(self) -> None:
        """Klientens närvaro (planens A3, `sim.net.PRESENCE_OP`): en kapten som ser slutet rör en tangent ibland."""
        if self.ws is not None:
            try:
                await self.ws.send(json.dumps({"op": PRESENCE_OP}))
            except Exception:
                pass

    async def enter(self, expect: str) -> dict:
        """Gå in med nyckeln; som klienten igen vid ett tillfälligt nej. expect: "ny" (första gången, ny nyckel, efter
        slut) eller "samma" (samma båt som förut). Hälsningen prövas mot regel 1."""
        from websockets.asyncio.client import connect
        from kalibrering.server_matning import ORIGIN
        prov = self.prov
        t0 = time.monotonic()
        k = 0
        old_n, old_name = self.n, self.name
        while True:
            ws = await connect(prov.url, origin=ORIGIN, max_size=None, open_timeout=30)
            await ws.send(json.dumps({"op": "enter", "area": "karibien", "player": self.key}))
            try:
                msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except Exception as e:
                await ws.close()
                raise Refused(f"ingen hälsning: {type(e).__name__}") from None
            if "hello" in msg:
                break
            err = str(msg.get("error", msg))
            await ws.close()
            if any(err.startswith(t) for t in TRANSIENT) and time.monotonic() - t0 < RETRY_FOR_S:
                prov.larm.note(self.label, "RUM", f"nej ({err}), igen om {RETRY_S[min(k, 5)]} s")
                await asyncio.sleep(RETRY_S[min(k, 5)])
                k += 1
                continue
            raise Refused(err)
        h = msg["hello"]
        first = json.loads(await asyncio.wait_for(ws.recv(), 30))
        st = (first.get("push") or {}).get("s") or {}
        was_over = self.over
        self.n, self.name = int(h["boat"]), str(h["name"])
        self.now = int(st.get("now", 0))
        prov.larm.now = max(prov.larm.now, self.now)
        prov.larm.start_clock = int(h.get("start_clock", 0))
        self.renewed_from = None
        if expect == "samma" and old_n is not None:
            self._judge_return(h, st, old_n, old_name, was_over)
        else:
            others = {b.n for b in prov.bots if b is not self and b.n is not None} | prov.abandoned
            if self.n in others or not h.get("new_boat"):
                prov.larm.flag("ny_nyckel_fel", self.name, f"en ny nyckel fick {self.name} (plats {self.n}, ny "
                               f"{h.get('new_boat')}); andras platser {sorted(others)}", key=f"{self.n}:{self.key}")
            prov.larm.note(self.name, "RUM", f"in ({'ny båt' if h.get('new_boat') else 'båt'} på plats {self.n})")
        prev = prov.watch.who(self.n) if expect == "samma" else None
        prov.watch.returned(self.n)
        self.handback_by = self.now + HANDBACK_S if prev in ("starpom", "vila") else None
        self.ws, self.over, self.closing = ws, bool(st.get("over")), False
        self.turn_at = None
        self.last_ja = self.last_scale = time.monotonic()
        self._push(first.get("push") or {})
        await self.send(f"tid {prov.scale}")
        self.reader = asyncio.ensure_future(self._read(ws))
        return h

    def _judge_return(self, h: dict, st: dict, old_n: int, old_name: str | None, was_over: bool) -> bool:
        """Samma nyckel igen: samma båt, eller en ny när den gamla slutat. Att den slutat syns i botens egen bild
        (`over`), i provets platser eller i den första sändningen efter hälsningen (platsen slut eller en ny båt på
        den, `Room.renew`): när alla gått ser ingen bot platserna, och provets bild är den från före stängningen."""
        prov = self.prov
        same = self.n == old_n and self.name == old_name and not h.get("new_boat")
        fresh = st.get("seats") if isinstance(st.get("seats"), list) else []
        now_seat = fresh[old_n] if old_n < len(fresh) else None
        ended = (was_over or prov.watch.who(old_n) == "slut" or prov.watch.name(old_n) not in (None, old_name)
                 or now_seat is not None and (now_seat[1] == "slut" or now_seat[0] != old_name))
        if not same and not ended:
            prov.larm.flag("fel_båt", old_name, f"samma nyckel fick {self.name} (plats {self.n}, ny "
                           f"{h.get('new_boat')}) i stället för {old_name} (plats {old_n})", key=f"{(old_n, old_name)}")
        if not same and ended:
            self.renewed_from = old_n
        prov.larm.note(self.name, "RUM", f"in igen ({'samma båt' if same else 'ny båt efter slut'})")
        return same

    async def leave(self, clean: bool) -> None:
        """Anslutningen bort: stängd (utloggning) eller bruten utan stängning (nätet)."""
        ws, self.ws = self.ws, None
        if ws is None:
            return
        self.closing = True
        if self.n is not None:
            self.prov.watch.dropped(self.n, time.monotonic())
        self.prov.larm.note(self.label, "RUM", "loggar ut" if clean else "anslutningen bryts")
        if clean:
            try:
                await asyncio.wait_for(ws.close(), 10)
            except Exception:
                pass
        else:
            ws.transport.abort()
        if self.reader is not None:
            self.reader.cancel()
            try:
                await self.reader
            except (asyncio.CancelledError, Exception):
                pass
            self.reader = None

    def _push(self, p: dict) -> None:
        prov = self.prov
        st = p.get("s")
        if not isinstance(st, dict):
            return
        self.now = int(st.get("now", self.now))
        prov.larm.now = max(prov.larm.now, self.now)
        self.scale_now = int(st.get("time_scale", self.scale_now))
        seats = st.get("seats")
        if isinstance(seats, list):
            prov.watch.see(seats, self.now, time.monotonic())
        for ev in p.get("ev") or ():
            if not isinstance(ev, dict) or not str(ev.get("__c", "")).endswith(":ReportDelivered"):
                continue
            r = ((ev.get("f") or {}).get("report") or {}).get("f") or {}
            typ = str(r.get("type", ""))
            prov.larm.note(self.label, typ, str(r.get("text", ""))[:300])
            if typ == "xo.handback":
                self.handback_by = None
            elif typ == "xo.captain_has" and self.handback_by is not None:
                # "Kapten, ni har befälet": starpom hade inte befälet när kaptenen kom tillbaka, fast platsen sa det
                prov.larm.flag("utan_befäl", self.label, "starpom hade lämnat befälet medan kaptenen var borta "
                               "(xo.captain_has i stället för lägesrapporten)", key=f"{self.handback_by}")
                self.handback_by = None
        if self.handback_by is not None and self.now > self.handback_by and not st.get("over"):
            prov.larm.flag("ingen_lägesrapport", self.label, "kaptenen kom tillbaka efter starpom och fick ingen "
                           f"lägesrapport på {HANDBACK_S} spelsekunder", key=f"{self.handback_by}")
            self.handback_by = None
        if st.get("over") and not self.over:
            self.over = True
            prov.larm.note(self.label, "RUM", "båten har slutat")

    async def _read(self, ws) -> None:
        prov = self.prov
        try:
            async for text in ws:
                msg = json.loads(text)
                if "error" in msg:
                    if not self.closing:
                        err = str(msg["error"])
                        kind = "serverfel" if not err.startswith("området stängdes") else "stängs_inte"
                        prov.larm.flag(kind, self.label, f"servern: {err}")
                    break
                self._push(msg.get("push") or {})
                await self._play()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if not self.closing:
                prov.larm.note(self.label, "RUM", f"anslutningen stängd: {type(e).__name__}")
        if not self.closing and self.ws is ws:     # servern stängde: in igen som klienten
            self.ws = None
            prov.spawn(prov.reenter(self, "samma"))

    async def _play(self) -> None:
        """Som en spelare: tiden, ja var 20:e s och en ny kurs var 30:e spelminut; en båt som slutat bara närvaron
        var `PRESENCE_S` (servern lämnar annars befälet åt starpom efter 20 min, planens A3)."""
        t = time.monotonic()
        if self.over:
            if t - self.last_ja >= PRESENCE_S:
                self.last_ja = t
                await self.presence()
            return
        if self.scale_now != self.prov.scale and t - self.last_scale >= SCALE_AGAIN_S:
            self.last_scale = t
            await self.send(f"tid {self.prov.scale}")
        if t - self.last_ja >= JA_S:
            self.last_ja = t
            await self.send("ja")
        if self.turn_at is None:
            self.turn_at = self.now + TURN_GAME_S
        elif self.now >= self.turn_at:
            self.turn_at = self.now + TURN_GAME_S
            await self.send(f"kurs {(90 * (self.now // TURN_GAME_S) + 45 * self.i) % 360:03d}")


def names_differ(before: list, after: list, renewed: int | None) -> bool:
    """Båtarna efter öppnandet mot dem före stängningen; platsen `renewed` (den förstes båt hade slutat och fick
    en ny båt, `Room.renew`) räknas inte."""
    if len(after) != len(before):
        return True
    return any(a != b for n, (a, b) in enumerate(zip(before, after)) if n != renewed)


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())


class Prov:
    def __init__(self, url: str, http: str, server_pid: int, data: Path, bots: int, hours: float, scale: int,
                 seed: int, pause: float, mem_cap: float, wall_min: float, grace: float, rest: int) -> None:
        self.url, self.http, self.server_pid, self.data = url, http, server_pid, data
        self.scale, self.hours, self.pause, self.mem_cap = scale, hours, pause, mem_cap
        self.grace, self.rest = grace, rest
        self.rng = random.Random(seed)
        self.larm = Larm()
        self.watch = Watch(self.larm, grace, rest)
        self.bots = [Bot(self, i) for i in range(bots)]
        self.abandoned: set[int] = set()       # platserna vars nyckel lämnats (ny nyckel): ingen annan får dem
        self.keys = bots                        # nycklar som fått en båt
        self.tasks: set[asyncio.Task] = set()
        self.done: Counter = Counter()
        self.until = time.monotonic() + wall_min * 60
        self.mem_max = 0.0
        self.mem_last = 0.0
        self.reopened = 0
        self.long_started = 0
        self.plan_i = 0                         # stegen ur FIRST_PLAN som valts (inte slut, alla går eller in igen)

    @property
    def game(self) -> int:
        return max((b.now for b in self.bots), default=0)

    def spawn(self, coro) -> asyncio.Task:
        t = asyncio.ensure_future(self._guard(coro))
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)
        return t

    async def _guard(self, coro) -> None:
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Refused as e:
            self.larm.flag("avvisad", None, f"servern sa nej: {e}")
        except Exception as e:
            tb = traceback.format_exc().splitlines()
            self.larm.items.append({"typ": "undantag", "båt": None, "t": self.larm.now, "klocka": "",
                                    "text": f"{type(e).__name__}: {e}", "sammanhang": tb[-8:]})

    async def reenter(self, bot: Bot, expect: str) -> None:
        bot.busy = True
        try:
            await asyncio.sleep(1)
            await bot.enter(expect)
        finally:
            bot.busy = False

    # ------------------------------------------------------------------ provets steg
    async def action(self, bot: Bot, kind: str) -> None:
        bot.busy = True
        try:
            if kind == "kort":
                # var fjärde genast: servern har kanske inte märkt att den gamla anslutningen dött (`TRANSIENT`)
                away = 0.0 if self.rng.random() < 0.25 else self.rng.uniform(0.2, 0.7) * self.grace
                await bot.leave(clean=False)
                await asyncio.sleep(away)
                await bot.enter("samma")
            elif kind == "långt":
                # den första till vilan, den andra före vilan, sedan hälften var
                to_rest = self.long_started == 0 or self.long_started > 1 and self.rng.random() < 0.5
                self.long_started += 1
                await bot.leave(clean=False)
                limit = time.monotonic() + self.grace + LATE_TOL_S + 5
                while bot.n is not None and self.watch.who(bot.n) not in ("starpom", "vila") and \
                        time.monotonic() < limit:
                    await asyncio.sleep(0.5)
                await asyncio.sleep(self.rng.uniform(0, min(10.0, self.rest / self.scale / 3)))
                if to_rest:                     # tills båten vilar: havet står still medan andra är borta, så
                    limit = time.monotonic() + 6 * self.rest / self.scale + 300     # väggtiden räcker länge
                    while bot.n is not None and self.watch.who(bot.n) != "vila" and time.monotonic() < limit:
                        await asyncio.sleep(2)
                    await asyncio.sleep(self.rng.uniform(0, 15))
                kind = "långt (vila)" if bot.n is not None and self.watch.who(bot.n) == "vila" else "långt (starpom)"
                await bot.enter("samma")
            elif kind == "utloggning":
                await bot.leave(clean=True)
                await asyncio.sleep(self.rng.uniform(0.1, 1.5) * self.grace)
                await bot.enter("samma")
            elif kind == "ny nyckel":
                from server.spelare import new_key
                await bot.leave(clean=True)
                if bot.n is not None:
                    self.abandoned.add(bot.n)
                await asyncio.sleep(self.rng.uniform(3, 10))
                bot.key = new_key()
                bot.n = bot.name = None
                self.keys += 1
                await bot.enter("ny")
            self.done[kind] += 1
        finally:
            bot.busy = False

    def choose(self) -> tuple[Bot, str] | None:
        idle = [b for b in self.bots if b.connected and not b.busy and not b.over]
        connected = sum(b.connected for b in self.bots)
        if connected < 3 or not idle:           # minst två kvar som ser platserna
            return None
        if self.plan_i < len(FIRST_PLAN):
            kind = FIRST_PLAN[self.plan_i]
            self.plan_i += 1
        else:
            kind = self.rng.choices(KINDS, weights=(3, 2, 2, 1))[0]
        if kind == "ny nyckel" and self.keys >= 8:       # alla båtar har en ägare: ingen ny nyckel får en
            kind = "utloggning"
        if kind == "långt" and sum(1 for b in self.bots if not b.connected) >= 2:
            kind = "kort"
        return self.rng.choice(idle), kind

    async def all_leave(self, reopen: bool) -> None:
        """Alla går: området ska sparas och stängas; öppnas likadant när de kommer tillbaka (regel 5)."""
        await self.settle()
        await self.handle_over()                # båtar som slutat får sin nya båt före stängningen
        await self.settle()
        self.larm.note(None, "RUM", "alla går")
        self.watch.exempt_all()
        names = [e.name for e in self.watch.seats]
        for b in self.bots:
            await b.leave(clean=True)
        t0 = time.monotonic()
        while True:
            h = get_json(self.http + "/halsa")
            if h.get("omraden") == 0:
                break
            if time.monotonic() - t0 > CLOSE_WAIT_S:
                self.larm.flag("stängs_inte", None, f"området har en process {CLOSE_WAIT_S:.0f} s efter att den "
                               f"siste gått: {h}")
                return
            await asyncio.sleep(0.5)
        from server.sparande import area_file
        if not area_file(self.data, "karibien").exists():
            self.larm.flag("inte_sparad", None, "ingen sparfil efter att området stängts")
        row = next(r for r in get_json(self.http + "/omraden")["omraden"] if r["nyckel"] == "karibien")
        self.larm.note(None, "RUM", f"stängt efter {time.monotonic() - t0:.1f} s: epok {row.get('epok')}, havet "
                       f"{row.get('havet_s')} s")
        self.done["alla går"] += 1
        if not reopen:
            return
        await asyncio.sleep(2)
        first = True
        try:
            for b in self.bots:
                await b.enter("samma")
                if first:
                    first = False
                    if b.now != row.get("havet_s"):
                        self.larm.flag("öppnas_annorlunda", None, f"havet öppnades i {b.now} s, sparat i "
                                       f"{row.get('havet_s')} s")
                    after = [e.name for e in self.watch.seats]
                    if names_differ(names, after, b.renewed_from):
                        self.larm.flag("öppnas_annorlunda", None, f"båtarna {names} ⇒ {after}")
                    again = next(r for r in get_json(self.http + "/omraden")["omraden"] if r["nyckel"] == "karibien")
                    if again.get("epok") != row.get("epok"):
                        self.larm.flag("öppnas_annorlunda", None, f"epok {row.get('epok')} ⇒ {again.get('epok')}")
        finally:
            self.watch.lift()
        self.reopened += 1

    async def handle_over(self) -> None:
        """Båtar som slutat: ut och in igen, en ny båt (som i loppet)."""
        for b in self.bots:
            if b.over and b.connected and not b.busy:
                b.busy = True
                await b.leave(clean=True)
                self.spawn(self.reenter(b, "ny_efter_slut"))
                self.done["slut"] += 1

    async def settle(self) -> None:
        """Vänta tills stegen som pågår är klara."""
        limit = time.monotonic() + self.grace + 3 * self.rest / self.scale + 240
        while any(not t.done() for t in self.tasks) and time.monotonic() < limit:
            await asyncio.sleep(1)

    async def sample(self) -> None:
        """Minnet (lobbyn och områdenas processer) och reglerna som hänger på tiden."""
        from kalibrering.omraden_last import children
        from kalibrering.server_matning import ps
        while True:
            try:
                total = ps(self.server_pid)[0] + sum(ps(p)[0] for p in children(self.server_pid))
            except (IndexError, ValueError):
                total = 0.0
            self.mem_last = total
            self.mem_max = max(self.mem_max, total)
            if total > self.mem_cap:
                self.larm.flag("minne", None, f"{total:.0f} MB över taket {self.mem_cap:.0f} MB", key="minne")
            self.watch.tick(self.game, time.monotonic(), any(b.connected for b in self.bots))
            await asyncio.sleep(SAMPLE_S if self.grace > 30 else 2.0)

    async def run(self) -> None:
        sampler = asyncio.ensure_future(self.sample())
        try:
            for b in self.bots:
                await b.enter("ny")
                await asyncio.sleep(0.5)
            target = self.hours * 3600
            middle = target / 2
            wall0, said = time.monotonic(), 0.0
            while self.game < target and time.monotonic() < self.until:
                await asyncio.sleep(self.rng.uniform(0.5, 1.5) * self.pause if self.pause else 1.0)
                self.watch.tick(self.game, time.monotonic(), True)
                if middle is not None and self.game >= middle:
                    middle = None
                    await self.all_leave(reopen=True)
                    continue
                await self.handle_over()        # en båt som slutat: ut och in igen, en ny båt
                pick = self.choose() if self.pause else None        # paus=0: inga avbrott, havet i full takt
                if pick is not None:
                    bot, kind = pick
                    self.spawn(self.action(bot, kind))
                if not self.pause and time.monotonic() - said < 30:
                    continue
                said = time.monotonic()
                print(json.dumps({"vägg_s": round(time.monotonic() - wall0), "spel_h": round(self.game / 3600, 2),
                                  "minne_mb": round(self.mem_last), "steg": dict(self.done),
                                  "larm": len(self.larm.items)}, ensure_ascii=False), flush=True)
            if self.game < target:
                self.larm.note(None, "RUM", f"väggtiden slut efter {self.game} spelsekunder")
            await self.all_leave(reopen=True)       # sist: stängt, öppnat likadant, stängt igen
            await self.all_leave(reopen=False)
        finally:
            sampler.cancel()
            for t in list(self.tasks):
                t.cancel()
            for b in self.bots:
                if b.ws is not None:
                    await b.leave(clean=True)


def server_lines(path: Path) -> list[str]:
    """Raderna i serverns logg som inte är kända och ofarliga."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    return [ln for ln in lines if ln.strip() and not any(p.search(ln) for p in BENIGN)]


START = """import asyncio, sys
from pathlib import Path
import server.granser as G
G.lift()                            # alla botar kommer från 127.0.0.1
import server.omrade as O
if {short!r}:
    ROOT = {root!r}
    async def start(self):          # områdets process genom provet: kortare GRACE_S och REST_AFTER_S (miljön)
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "kalibrering.anslutningsprov", "omrade", self.key, str(self.path), str(self.seed),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, cwd=ROOT, limit=1 << 20,
            start_new_session=True)
        self._reader = asyncio.ensure_future(self._read())
    O.AreaProcess.start = start
from server.app import run
asyncio.run(run('127.0.0.1', {port}, ready=lambda p: print('lyssnar', flush=True), data=Path({data!r}), choose_sea=True))
"""


def area_main(argv: list[str]) -> None:
    """Områdets process i provets server: `server.omrade.main` med `GRACE_S` och `REST_AFTER_S` ur miljön."""
    import sim.net as net
    if os.environ.get(GRACE_ENV):
        net.GRACE_S = float(os.environ[GRACE_ENV])
    if os.environ.get(REST_ENV):
        net.REST_AFTER_S = int(os.environ[REST_ENV])
    from server.omrade import main
    main(argv)


def run(bots: int = 6, hours: float = 2.0, scale: int = 10, seed: int = 1, pause: float = 0.0,
        mem_cap: float = 256.0, wall_min: float = 120.0, grace: float | None = None, rest: int | None = None,
        out: Path | None = OUT) -> dict:
    """Provet; utfallet med larmen (`larm`), stegen (`steg`), platsernas byten och minnet."""
    from kalibrering.server_matning import free_port
    import sim.net as net
    g = float(grace) if grace is not None else net.GRACE_S
    r = int(rest) if rest is not None else int(net.REST_AFTER_S)
    port = free_port()
    data = Path(tempfile.mkdtemp(prefix="k114-anslutning-"))
    env = dict(os.environ)
    short = grace is not None or rest is not None
    if grace is not None:
        env[GRACE_ENV] = str(g)
    if rest is not None:
        env[REST_ENV] = str(r)
    env.pop("K114_PROVOMRADEN", None)
    log_path = data / "server.log"
    start = START.format(short=short, root=str(ROOT), port=port, data=str(data))
    t0 = time.monotonic()
    with open(log_path, "w") as err:
        proc = subprocess.Popen([sys.executable, "-c", start], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                stderr=err, text=True)
    prov = Prov(f"ws://127.0.0.1:{port}/k114", f"http://127.0.0.1:{port}/k114", proc.pid, data, bots, hours,
                scale, seed, pause, mem_cap, wall_min, g, r)
    log = None
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        log = open(out / f"karibien-{seed}.jsonl", "w")
        prov.larm.log = log
    try:
        if proc.stdout.readline().strip() != "lyssnar":
            prov.larm.flag("serverlogg", None, "servern startade inte")
        else:
            try:
                asyncio.run(prov.run())
            except Exception as e:
                tb = traceback.format_exc().splitlines()
                prov.larm.items.append({"typ": "undantag", "båt": None, "t": prov.larm.now, "klocka": "",
                                        "text": f"{type(e).__name__}: {e}", "sammanhang": tb[-8:]})
    finally:
        proc.terminate()
        try:
            proc.wait(60)
        except subprocess.TimeoutExpired:
            proc.kill()
    for line in server_lines(log_path)[:20]:
        prov.larm.flag("serverlogg", None, line[:300])
    if out is not None:
        shutil.copy(log_path, out / f"karibien-{seed}.server.log")
    shutil.rmtree(data, ignore_errors=True)
    result = {"frö": seed, "botar": bots, "tid": scale, "grace_s": g, "vila_s": r,
              "spel_h": round(prov.game / 3600, 2), "vägg_min": round((time.monotonic() - t0) / 60, 1),
              "steg": dict(prov.done), "nycklar": prov.keys, "öppnat_igen": prov.reopened,
              "byten": {f"{a} ⇒ {b}": n for (a, b), n in sorted(prov.watch.changes.items())},
              "minne_mb_topp": round(prov.mem_max), "larm": prov.larm.items}
    if log is not None:
        prov.larm.write({"utfall": {k: v for k, v in result.items() if k != "larm"}, "larm": prov.larm.items})
        log.close()
    return result


def summary(r: dict) -> None:
    print(f"\n=== anslutningsprovet, frö {r['frö']}: {r['botar']} botar, tid {r['tid']}, GRACE_S {r['grace_s']:.0f} s, "
          f"REST_AFTER_S {r['vila_s']} s")
    print(f"   {r['spel_h']} h i havet på {r['vägg_min']} min, minnet som högst {r['minne_mb_topp']} MB")
    print(f"   steg: {r['steg']}, nycklar {r['nycklar']}, öppnat igen {r['öppnat_igen']}")
    print(f"   platserna: {r['byten']}")
    by = Counter(a["typ"] for a in r["larm"])
    print("   larm: " + (", ".join(f"{k} {n}" for k, n in by.most_common()) or "inga"))
    for a in r["larm"][:12]:
        print(f"     {a['klocka']} {a['båt'] or '-'} {a['typ']}: {a['text'][:180]}")
        for line in a["sammanhang"][-4:]:
            print(f"        {line[:170]}")


def parse(argv: list[str]) -> dict:
    a: dict = {"botar": "6", "timmar": "2", "tid": "10", "frö": "1", "paus": "0", "minne": "256", "vägg_min": "120",
               "grace": None, "vila": None}
    for x in argv:
        k, _, v = x.partition("=")
        if k not in a:
            raise SystemExit(f"okänt argument {x!r}: {', '.join(a)}")
        a[k] = v
    bots = int(a["botar"])
    if not 4 <= bots <= 8:
        raise SystemExit("botar: 4–8")
    return {"bots": bots, "hours": float(a["timmar"]), "scale": int(a["tid"]), "seed": int(a["frö"]),
            "pause": float(a["paus"]), "mem_cap": float(a["minne"]), "wall_min": float(a["vägg_min"]),
            "grace": float(a["grace"]) if a["grace"] else None, "rest": int(a["vila"]) if a["vila"] else None}


def _interrupt(signum, frame) -> None:
    raise KeyboardInterrupt        # SIGTERM som Ctrl-C: servern stängs (`run`, finally) och blir inte kvar


def main(argv: list[str]) -> int:
    if argv[:1] == ["omrade"]:
        area_main(argv[1:])
        return 0
    import signal
    signal.signal(signal.SIGTERM, _interrupt)
    r = run(**parse(argv))
    summary(r)
    print(f"\nloggen i {OUT}/karibien-{r['frö']}.jsonl (sok.py anslutning --larm)", file=sys.stderr)
    return 1 if r["larm"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
