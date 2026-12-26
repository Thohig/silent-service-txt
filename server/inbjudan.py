"""Bjud in en kamrat (BK1, `docs/uppdrag/utl14.md`): koden, platsen som hålls, och när de två börjar segla ihop.

Koden är det enda undantaget från att staben väljer havet (`intradet.py`): kamraten kommer till havet där den som bjöd in har sin båt, och staben
placerar honom bredvid (`sim/entry.py`, `BESIDE_NM`). Därifrån är de ett par (`sim/paret.py`, BK2). Tiderna och gränserna är gissningar och står bara här
(gissningarna av en kod i `granser.py`).

**Allt finns bara i lobbyns minne** (`docs/SERVER.md` § 3): inget skrivs på disk eller i någon logg, varken koden eller vilka två det är. En omstart glömmer det:
koden gäller då inte, och de två bjuder in på nytt.

**Meddelandena** (`Inviting._invitation`): en egen, kort websocket, `{"op": "inbjudan", "gor": …, "player": …}`, ett svar, och servern stänger. Menyn och
spelskärmen gör likadant, så att en klient aldrig skickar något okänt på båtens förbindelse till en äldre server.
- `skapa`: koden åt den som har en båt, den han redan har om den gäller: `{"inbjudan": {"kod", "till", "bat", "omrade"}}`, eller `{"vantar": {"till", "omrade"}}` när
  koden är inlöst och de två inte är ihop än. Är det fullt säger ett nej det (`skal` "fullt"); `"anda": true` ger koden ändå, åt en kamrat som redan har en båt.
- `dra`: koden, eller mötet, dras tillbaka: `{"dragen": true}`.
- `visa` (`kod`, och `player` om webbläsaren har en nyckel): `{"kamrat": {"bat", "omrade", "lage", "egen"?}}`. `lage`: `ny` (han får en båt där), `samma` (hans båt är redan där) eller
  `annat` (hans båt är i ett annat hav: `egen`). Koden är inte använd.
- `losa` (`kod`, `player`, och `"flytta": true` när läget är `annat`): koden är använd, och svaret är som för `visa` med `till`. En ny kapten har nu sin plats i `HOLD_S` och går in som vanligt
  (`enter` med `staben`); servern vet vart.
Ett nej är `{"error": …, "kod": "inbjudan", "skal": …}`. En kod som inte finns, är för gammal, använd eller dragen tillbaka får samma svar: servern minns inte skillnaden.

**När de möts** (`Inviting.meet`): så snart båda är inne i samma hav säger lobbyn till havets process (`Area.pair`). Till dess väntar den, högst `MEET_S`: på kamraten
som ska in, på en överfart, eller på den som bjöd in om han loggat ut.
"""
from __future__ import annotations

import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sim.overfart import AREA_NAMES, PASS_AREAS
from sim.paret import NOT_HERE, SAME, STAFFED, TAKEN

from . import intradet
from .lobby import CODE_CHARS, LobbyError
from .omrade import WORLD_FULL, AreaFull
from .spelare import NO_KEY, owner, valid_key

if TYPE_CHECKING:
    from websockets.asyncio.server import ServerConnection

CODE_LEN = 6                    # 19 tecken: 47 miljoner koder
CODE_S = 30 * 60.0              # så länge gäller koden
HOLD_S = 10 * 60.0              # så länge hålls platsen åt kamraten när han löst in den
MEET_S = 6 * 3600.0             # så länge väntar de två på att mötas (en överfart, en kapten som loggat ut)
MEET_EVERY_S = 1.0              # så ofta ser lobbyn efter
FINAL = (SAME, STAFFED, TAKEN, NOT_HERE)        # havets nej som inte går över: lobbyn slutar fråga

NO_CODE = "koden gäller inte. Den kan vara felskriven, använd, dragen tillbaka eller äldre än 30 minuter. Be kaptenen om en ny"
OWN_CODE = "det är er egen kod. Ge den till den ni vill bjuda in"
GONE = "båten som bjöd in finns inte längre. Be kaptenen om en ny kod"
NO_BOAT = "ni har ingen båt ute. Gå in i världen först, och bjud sedan in"
UNDER_WAY = "er båt är på väg till ett annat hav. Bjud in när ni är framme"
HOST_UNDER_WAY = "kaptenen är på väg till ett annat hav. Koden gäller när båten är framme"
YOURS_UNDER_WAY = "er egen båt är på väg till ett annat hav. Försök igen när ni är framme"
OLD_SEA = "havet börjar snart om. Bjud in när ni har fått en ny båt"
HOST_OLD_SEA = "havet där kaptenen är börjar snart om. Be om en ny kod efter det"
HOST_TAKEN = "kaptenen seglar redan ihop med någon annan"
SEA_FULL, WORLD_IS_FULL = "{hav} har ingen ledig plats just nu", "världen är full just nu"


class NoInvite(LobbyError):
    """Ett nej om en inbjudan. `skal`: vad det gäller, för klienten."""

    def __init__(self, skal: str, text: str) -> None:
        super().__init__(text)
        self.more = {"kod": "inbjudan", "skal": skal}


@dataclass
class Invite:
    host: str                   # avtrycket av nyckeln (`spelare.owner`), aldrig nyckeln
    boat: str
    until: float


@dataclass
class Meeting:
    """Koden är inlöst, och de två är inte ihop än."""
    host: str
    guest: str
    sea: str
    boat: str                   # båten som bjöd in
    new: bool                   # kamraten har aldrig haft en båt
    until: float
    seat_until: float | None = None     # platsen hålls åt honom så länge; None: han har en båt
    how: str = "ny"             # som `lage` i svaret till honom
    world: int = 0              # världens nummer
    asked: bool = False         # `annat`: staben har fått veta att han vill hit


def tidy(code: object) -> str:
    """Koden som den skrivs: versaler, utan mellanslag och bindestreck."""
    return "".join(ch for ch in str(code)[:40].upper() if ch.isalnum())


class Invitations:
    """Koderna och mötena. En kod per kapten åt gången, och en kamrat."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self.codes: dict[str, Invite] = {}
        self.meetings: dict[str, Meeting] = {}      # kamratens avtryck → mötet

    def tend(self) -> None:
        """Glöm det som är slut. Anropas också före varje fråga: en gammal kod gäller aldrig för att ingen hunnit städa."""
        now = self.clock()
        self.codes = {c: i for c, i in self.codes.items() if i.until > now}
        # platsen gick ut utan att han kom: då var det bara den som mötet väntade på
        self.meetings = {g: m for g, m in self.meetings.items() if m.until > now and (m.seat_until is None or m.seat_until > now)}

    def of(self, host: str) -> tuple[str, Invite] | None:
        self.tend()
        return next(((c, i) for c, i in self.codes.items() if i.host == host), None)

    def awaited(self, host: str) -> Meeting | None:
        self.tend()
        return next((m for m in self.meetings.values() if m.host == host), None)

    def create(self, host: str, boat: str) -> tuple[str, Invite]:
        self.withdraw(host)
        while (code := "".join(secrets.choice(CODE_CHARS) for _ in range(CODE_LEN))) in self.codes:
            pass
        self.codes[code] = Invite(host, boat, self.clock() + CODE_S)
        return code, self.codes[code]

    def withdraw(self, host: str) -> bool:
        """Koden dras tillbaka, och kamraten som löst in den väntas inte längre (har han gått in har han kvar sin båt)."""
        had = len(self.codes) + len(self.meetings)
        self.codes = {c: i for c, i in self.codes.items() if i.host != host}
        self.meetings = {g: m for g, m in self.meetings.items() if m.host != host}
        return len(self.codes) + len(self.meetings) < had

    def find(self, code: str) -> Invite | None:
        self.tend()
        return self.codes.get(code)

    def meeting(self, guest: str) -> Meeting | None:
        self.tend()
        return self.meetings.get(guest)

    def seats(self, sea: str | None = None) -> dict[str, float]:
        """Platserna som hålls i havet (None: i alla), kamraten → sekunder kvar: de räknas mot taken (`omrade.Areas`)."""
        self.tend()
        now = self.clock()
        return {g: m.seat_until - now for g, m in self.meetings.items() if m.seat_until is not None and sea in (None, m.sea)}

    def seated(self, m: Meeting) -> None:
        """Kamraten är inne: platsen är hans, och nu väntar de bara på varandra."""
        m.seat_until, m.until = None, self.clock() + MEET_S

    def drop(self, m: Meeting) -> None:
        if self.meetings.get(m.guest) is m:
            del self.meetings[m.guest]


class Inviting:
    """Lobbyns del (`app.Server` ärver den)."""
    invites: Invitations
    _met_t = 0.0
    _meets = False

    async def _invitation(self: Any, ws: ServerConnection, first: dict, addr: str, net: str) -> None:
        """Ett meddelande om en inbjudan (se överst): svaret, och förbindelsen stängs."""
        what, player = first.get("gor"), valid_key(first.get("player"))
        if what not in ("skapa", "dra", "visa", "losa"):
            raise LobbyError("okänt meddelande")
        if player is None and what != "visa":
            raise LobbyError(NO_KEY)
        me = owner(player) if player is not None else None
        if me is not None and (ban := self.bans.match("spelare", me)) is not None:
            self._refused(ban.slag, ban.hash, addr, me)
            raise self._ban_word(ban)
        try:
            if what == "skapa":
                out = await self._invite(me, first.get("anda") is True)
            elif what == "dra":
                out = {"dragen": self.invites.withdraw(me)}
            elif what == "visa":
                out = {"kamrat": self._redeemed(first, me) or (await self._invited(first.get("kod"), me, net))[1]}
            else:
                async with self._chooses(me):
                    out = {"kamrat": self._redeemed(first, me) or await self._redeem(first, me, addr, net)}
        except AreaFull as e:                          # ett hav svarade inte
            raise LobbyError(str(e)) from None
        await self._send(ws, json.dumps(out, ensure_ascii=False))
        await ws.close(1000)

    # ------------------------------------------------------------------ den som bjuder in
    async def _boat_out(self: Any, h: str, no_boat: NoInvite, away: str, old: str) -> tuple[str, str]:
        """(havet, båtens namn) där kaptenen är, eller ett nej: ingen båt, på väg, eller ett hav som håller på att sluta."""
        has = await self._elsewhere(h, intradet.STAFF)
        if not has:
            raise no_boat
        b = has[0].has
        if b["pavag"] or b["omrade"] in PASS_AREAS:
            raise NoInvite("pavag", away)
        row = next(r for r in self.areas.status()["omraden"] if r["nyckel"] == b["omrade"])
        if row.get("gammal_varld") or row.get("borjar_om"):
            raise NoInvite("slut", old)
        return b["omrade"], b["bat"]

    def _no_room(self: Any, sea: str, h: str | None, free: bool) -> NoInvite | None:
        """Nejet när en ny båt inte får plats i havet eller världen, med platserna som hålls (`Areas.full`)."""
        why = self.areas.full(sea, h)
        if why is None and free:
            return None
        return NoInvite("fullt", WORLD_IS_FULL if why == WORLD_FULL else SEA_FULL.format(hav=AREA_NAMES[sea]))

    async def _invite(self: Any, me: str, anyway: bool) -> dict:
        sea, boat = await self._boat_out(me, NoInvite("ingen_bat", NO_BOAT), UNDER_WAY, OLD_SEA)
        if (m := self.invites.awaited(me)) is not None:
            return {"vantar": {"till": m.until if m.seat_until is None else m.seat_until, "omrade": m.sea}}
        now = await self.areas.company(sea, me)
        if now["par"] is not None:
            raise NoInvite("par", f"ni seglar redan ihop med {now['par']}")
        if not anyway and (no := self._no_room(sea, None, now["plats"])) is not None:
            raise no
        got = self.invites.of(me)
        if got is None or got[1].boat != boat:
            got = self.invites.create(me, boat)
        return {"inbjudan": {"kod": got[0], "till": got[1].until, "bat": boat, "omrade": sea}}

    # ------------------------------------------------------------------ kamraten
    def _redeemed(self: Any, first: dict, me: str | None) -> dict | None:
        """Har han redan löst in en kod (en omladdad sida) får han samma svar igen, tills platsen gått ut. En annan kod som gäller går före."""
        m = self.invites.meeting(me) if me is not None else None
        if m is None or self.invites.find(tidy(first.get("kod"))) is not None:
            return None
        return {"bat": m.boat, "omrade": m.sea, "lage": m.how, "till": m.until if m.seat_until is None else m.seat_until}

    async def _invited(self: Any, code: object, me: str | None, net: str) -> tuple[str, dict]:
        """(koden, det kamraten får veta), eller ett nej. Bara en kod som inte finns räknas som en gissning."""
        self.guard.guesses(net)
        code = tidy(code)
        if (inv := self.invites.find(code)) is None:
            self.guard.guessed(net)
            raise NoInvite("kod", NO_CODE)
        if inv.host == me:
            raise NoInvite("egen", OWN_CODE)
        gone = NoInvite("borta", GONE)
        if self.bans.match("spelare", inv.host) is not None:
            self.invites.withdraw(inv.host)
            raise gone
        try:
            sea, boat = await self._boat_out(inv.host, gone, HOST_UNDER_WAY, HOST_OLD_SEA)
        except NoInvite as e:
            if e is gone:
                self.invites.withdraw(inv.host)
            raise
        if boat != inv.boat:                                # en annan båt än den som bjöd in
            self.invites.withdraw(inv.host)
            raise gone
        out = {"bat": boat, "omrade": sea, "lage": "ny"}
        mine = await self._elsewhere(me, intradet.STAFF) if me is not None else []
        if mine:
            b = mine[0].has
            if b["omrade"] == sea:                          # också på väg hit
                return code, out | {"lage": "samma"}
            if b["pavag"] or b["omrade"] in PASS_AREAS:
                raise NoInvite("pavag", YOURS_UNDER_WAY)
            if self.bans.match("spelare", me, sea) is not None:
                raise NoInvite("stangt", f"{AREA_NAMES[sea]} tar inte emot er just nu")
            return code, out | {"lage": "annat", "egen": {"bat": b["bat"], "omrade": b["omrade"]}}
        if me is not None:
            if (until := self.recalls.wait_until(me)) is not None:
                raise self._recall_word(until)
            if (why := self._shut(me, sea)) is not None:
                raise NoInvite("stangt", f"{AREA_NAMES[sea]} {why}")
        if (no := self._no_room(sea, me, (await self.areas.company(sea, inv.host))["plats"])) is not None:
            raise no
        return code, out

    async def _redeem(self: Any, first: dict, me: str, addr: str, net: str) -> dict:
        """Koden är hans (se överst)."""
        code, out = await self._invited(first.get("kod"), me, net)
        sea, how = out["omrade"], out["lage"]
        if how == "annat" and first.get("flytta") is not True:
            raise LobbyError("felaktigt meddelande")
        if how == "ny":
            self.guard.player(addr, me, net)                # annars fick han nejet först när koden var använd
        elif (par := (await self.areas.company(out["egen"]["omrade"] if how == "annat" else sea, me))["par"]) is not None:
            raise NoInvite("par", f"ni seglar redan ihop med {par}")
        inv = self.invites.codes.pop(code, None)            # nu: ingen annan får den medan havet svarar
        if inv is None:
            raise NoInvite("kod", NO_CODE)
        ok = False
        try:
            if (await self.areas.company(sea, inv.host))["par"] is not None:
                raise NoInvite("par", HOST_TAKEN)
            if how == "ny" and not await self.areas.hold(sea, me, HOLD_S):
                raise self._no_room(sea, me, False)
            ok = True
        finally:
            if not ok:
                self.invites.codes[code] = inv              # koden är inte använd
        now = self.invites.clock()
        seat = now + HOLD_S if how == "ny" else None
        new = how == "ny" and self.ends.last(me) is None and me not in self.world.captains
        self.invites.meetings[me] = Meeting(inv.host, me, sea, out["bat"], new, now + MEET_S, seat, how, self.world.number)
        return out | {"till": seat if seat is not None else now + MEET_S}

    async def _held_seat(self: Any, me: str) -> Meeting | None:
        """Mötet där en plats hålls åt spelaren, om han inte fått en båt på något annat sätt."""
        m = self.invites.meeting(me)
        return m if m is not None and m.seat_until is not None and not await self._elsewhere(me, intradet.STAFF) else None

    # ------------------------------------------------------------------ när de möts
    def meet(self: Any) -> None:
        """Ofta (`Server.life_clock`): de som väntar på varandra, i en egen uppgift så att inget hav håller upp klockan."""
        now = time.monotonic()
        if self._meets or now - self._met_t < MEET_EVERY_S:
            return
        self._met_t = now
        self.invites.tend()
        if self.invites.meetings:
            self._meets = True
            self._spawn(self._meet_all())

    async def _meet_all(self: Any) -> None:
        try:
            for m in list(self.invites.meetings.values()):
                if m.world != self.world.number:            # deras värld är slut
                    self.invites.drop(m)
                elif m.seat_until is None:
                    await self._meet(m)
        except Exception as e:
            self._oops("mötet", e)
        finally:
            self._meets = False

    async def _meet(self: Any, m: Meeting) -> None:
        sea = self.areas.aboard(m.guest)
        if sea is None:
            return
        p = self.areas.open[sea]
        if sea == self.areas.aboard(m.host):
            got = await p.ask("ihop", vard=m.host, gast=m.guest, ny=m.new)
            if got is not None and got["svar"] in (None, *FINAL):
                self.invites.drop(m)
        elif m.how == "annat" and not m.asked and sea != m.sea and sea not in PASS_AREAS:
            if await p.ask("begaran", spelare=m.guest, till=m.sea) is not None:
                m.asked = True                              # en gång: staben svarar, och resan är hans egen
