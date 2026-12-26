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
- `lage`: hur det står till, utan att skapa något (den öppna sidan frågar igen): `inbjudan` eller `vantar` som ovan, `{"par": båten}` när de seglar ihop, annars `{"slut": true}`.
  I `vantar` står också om kamraten har sin båt i havet (`framme`) och är `inne` just nu, och om den som bjöd in är `ombord`: uppdragen ihop börjar när båda är det.
- `dra`: koden, eller mötet, dras tillbaka: `{"dragen": true}`.
- `visa` (`kod`, och `player` om webbläsaren har en nyckel): `{"kamrat": {"bat", "omrade", "ombord", "lage", "egen"?, "vag"?}}`. `ombord`: är kaptenen
  inne just nu. `lage`: `ny` (han får en båt där), `samma` (hans båt är redan där) eller
  `annat` (hans båt är i ett annat hav: `egen`, och `vag`: haven däremellan). Koden är inte använd.
- `losa` (`kod`, `player`, och `"flytta": true` när läget är `annat`): koden är använd, och svaret är som för `visa` med `till`. En ny kapten har nu sin plats i `HOLD_S` och går in som vanligt
  (`enter` med `staben`); servern vet vart.
Ett nej är `{"error": …, "kod": "inbjudan", "skal": …}`. En kod som inte finns, är för gammal, använd eller dragen tillbaka får samma svar: servern minns inte skillnaden.
Den som löst in en kod får samma svar igen på just den koden (`Meeting.mark`); varje annan kod prövas och räknas som för alla andra.

**Under inlösningen** står koden kvar, märkt med kamraten (`Invite.taker`): drar kaptenen tillbaka den eller ber om en ny medan havet svarar blir det inget möte.

**När de möts** (`Inviting.meet`): så snart båda är inne i samma hav säger lobbyn till havets process (`Area.pair`). Till dess väntar den, högst `MEET_S`: på kamraten
som ska in, på en överfart, eller på den som bjöd in om han loggat ut (kamraten får veta det av staben, `LATE_S`). Vart `LOOK_S` prövas att den som bjöd in finns kvar med
båten i havet. **Blir mötet inte av** (dragen tillbaka, förlorad, i ett annat hav, spärrad, tiden slut, havets nej: `Invitations.end`) släpps platsen, och kamraten får
veta det en gång, aldrig varför: av staben när han är ombord, eller med havet staben väljer åt honom om han inte gått in än.
"""
from __future__ import annotations

import hmac
import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sim.overfart import AREA_NAMES, PASS_AREAS, next_step
from sim.paret import ENDED, LATE, MAY_NOT, NOT_HERE, SAME, STAFFED, TAKEN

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
WORD_S = 10 * 60.0              # … och de sista minuterna av det är till för att kamraten ska få veta att det inte blir av
MEET_EVERY_S = 1.0              # så ofta ser lobbyn efter
LOOK_S = 30.0                   # så ofta prövas att den som bjöd in finns kvar
LATE_S = 20.0                   # så länge är kamraten ensam i havet innan staben säger att den andra inte är inne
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
    taker: str | None = None    # kamraten som löser in den just nu
    sea: str | None = None      # … och havet där en plats hålls åt honom medan havet svarar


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
    mark: bytes = b""           # det saltade avtrycket av koden han löste in (`Invitations.mark`)
    came: bool = False          # `ny`: han har gått in
    over: bool = False          # det blir inget möte: han ska bara få veta det
    late: bool = False          # han har fått veta att den som bjöd in inte är inne
    alone_t: float | None = None        # sedan dess är han ensam i havet (monotonic)
    look_t: float = 0.0         # nästa gång prövas den som bjöd in (monotonic)

    @property
    def till(self) -> float:
        """Så länge gäller inbjudan för de två."""
        return self.until - WORD_S if self.seat_until is None else self.seat_until


def tidy(code: object) -> str:
    """Koden som den skrivs: versaler, utan mellanslag och bindestreck."""
    return "".join(ch for ch in str(code)[:40].upper() if ch.isalnum())


class Invitations:
    """Koderna och mötena. En kod per kapten åt gången, och en kamrat."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self.codes: dict[str, Invite] = {}
        self.meetings: dict[str, Meeting] = {}      # kamratens avtryck → mötet
        self.release: Callable[[str, str], None] = lambda sea, guest: None         # havet släpper platsen (`Areas.release`)
        self._salt = secrets.token_bytes(32)

    def mark(self, code: str) -> bytes:
        return hmac.digest(self._salt, code.encode(), "sha256")

    def tend(self) -> None:
        """Glöm det som är slut. Anropas också före varje fråga: en gammal kod gäller aldrig för att ingen hunnit städa."""
        now = self.clock()
        self.codes = {c: i for c, i in self.codes.items() if i.until > now}
        for m in self.meetings.values():
            if not m.over and m.till <= now:                    # platsen gick ut utan att han kom, eller de möttes aldrig
                self.end(m)
        self.meetings = {g: m for g, m in self.meetings.items() if m.until > now}

    def of(self, host: str) -> tuple[str, Invite] | None:
        self.tend()
        return next(((c, i) for c, i in self.codes.items() if i.host == host), None)

    def awaited(self, host: str) -> Meeting | None:
        self.tend()
        return next((m for m in self.meetings.values() if m.host == host and not m.over), None)

    def create(self, host: str, boat: str) -> tuple[str, Invite]:
        self.withdraw(host)
        while (code := "".join(secrets.choice(CODE_CHARS) for _ in range(CODE_LEN))) in self.codes:
            pass
        self.codes[code] = Invite(host, boat, self.clock() + CODE_S)
        return code, self.codes[code]

    def withdraw(self, host: str) -> bool:
        """Koden dras tillbaka, och kamraten som löst in den väntas inte längre (har han gått in har han kvar sin båt)."""
        had = [c for c, i in self.codes.items() if i.host == host]
        for c in had:                                           # också en som någon löser in just nu
            del self.codes[c]
        met = [m for m in self.meetings.values() if m.host == host and not m.over]
        for m in met:
            self.end(m)
        return bool(had or met)

    def find(self, code: str) -> Invite | None:
        self.tend()
        return self.codes.get(code)

    def meeting(self, guest: str) -> Meeting | None:
        self.tend()
        m = self.meetings.get(guest)
        return None if m is None or m.over else m

    def unsaid(self, guest: str) -> Meeting | None:
        """Mötet som inte blir av, medan den nya kamraten inte gått in än: han får veta det när han gör det."""
        self.tend()
        m = self.meetings.get(guest)
        return m if m is not None and m.over and m.how == "ny" and not m.came else None

    def end(self, m: Meeting) -> None:
        """Det blir inget möte: platsen släpps, och kamraten ska få veta det (`Inviting._meet`)."""
        if m.over:
            return
        m.over = True
        if m.seat_until is not None:
            m.seat_until, m.until = None, min(m.until, self.clock() + WORD_S)
            if not any(i.taker == m.guest and i.sea == m.sea for i in self.codes.values()):     # annars hålls den redan åt hans nästa kod
                self.release(m.sea, m.guest)

    def seats(self, sea: str | None = None) -> dict[str, float]:
        """Platserna som hålls i havet (None: i alla), kamraten → sekunder kvar: de räknas mot taken (`omrade.Areas`)."""
        self.tend()
        now = self.clock()
        return {i.taker: HOLD_S for i in self.codes.values() if i.taker is not None and i.sea is not None and sea in (None, i.sea)} \
            | {g: m.seat_until - now for g, m in self.meetings.items() if m.seat_until is not None and sea in (None, m.sea)}

    def seated(self, m: Meeting) -> None:
        """Kamraten är inne: platsen är hans, och nu väntar de bara på varandra."""
        m.came = True
        if not m.over:
            m.seat_until = None                                 # `until` räknas från att koden löstes in

    def drop(self, m: Meeting) -> None:
        if self.meetings.get(m.guest) is m:
            del self.meetings[m.guest]


class Inviting:
    """Lobbyns del (`app.Server` ärver den)."""
    invites: Invitations
    _met_t = 0.0
    _meeting: set[str]                  # kamraterna vars möte prövas just nu

    async def _invitation(self: Any, ws: ServerConnection, first: dict, addr: str, net: str) -> None:
        """Ett meddelande om en inbjudan (se överst): svaret, och förbindelsen stängs."""
        what, player = first.get("gor"), valid_key(first.get("player"))
        if what not in ("skapa", "lage", "dra", "visa", "losa"):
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
            elif what == "lage":
                out = await self._standing(me)
            elif what == "dra":
                out = {"dragen": self.invites.withdraw(me)}
            elif what == "visa":
                out = {"kamrat": self._redeemed(first, me, net) or (await self._invited(first.get("kod"), me, net))[1]}
            else:
                async with self._chooses(me):
                    out = {"kamrat": self._redeemed(first, me, net) or await self._redeem(first, me, addr, net)}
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
            return await self._awaits(m)
        now = await self.areas.company(sea, me)
        if now["par"] is not None:
            raise NoInvite("par", f"ni seglar redan ihop med {now['par']}")
        if not anyway and (no := self._no_room(sea, None, now["plats"])) is not None:
            raise no
        if (m := self.invites.awaited(me)) is not None:     # koden löstes in medan havet svarade
            return await self._awaits(m)
        got = self.invites.of(me)
        if got is None or got[1].boat != boat:
            got = self.invites.create(me, boat)
        return {"inbjudan": {"kod": got[0], "till": got[1].until, "bat": boat, "omrade": sea}}

    async def _awaits(self: Any, m: Meeting) -> dict:
        there = self.areas.aboard(m.guest) == m.sea
        return {"vantar": {"till": m.till, "omrade": m.sea, "inne": there,
                           "framme": there or m.seat_until is None and await self.areas.boat_of(m.sea, m.guest, self.crossings) is not None, "ombord": self.areas.aboard(m.host) is not None}}

    async def _standing(self: Any, me: str) -> dict:
        """`lage`: som `_invite`, men ingen kod skapas."""
        sea, boat = await self._boat_out(me, NoInvite("ingen_bat", NO_BOAT), UNDER_WAY, OLD_SEA)
        if (m := self.invites.awaited(me)) is not None:
            return await self._awaits(m)
        if (got := self.invites.of(me)) is not None and got[1].boat == boat:
            return {"inbjudan": {"kod": got[0], "till": got[1].until, "bat": boat, "omrade": sea}}
        par = (await self.areas.company(sea, me))["par"]
        return {"par": par} if par is not None else {"slut": True}

    # ------------------------------------------------------------------ kamraten
    def _redeemed(self: Any, first: dict, me: str | None, net: str) -> dict | None:
        """Har han redan löst in just den här koden (en omladdad sida) får han samma svar igen, tills platsen gått ut. Varje annan kod
        prövas och räknas i `_invited`: annars vore ett eget möte en fri väg att gissa andras koder."""
        self.guard.guesses(net)
        self.invites.tend()
        m = self.invites.meetings.get(me) if me is not None else None
        if m is None or not hmac.compare_digest(m.mark, self.invites.mark(tidy(first.get("kod")))):
            return None
        if m.over:
            raise NoInvite("kod", NO_CODE)
        return {"bat": m.boat, "omrade": m.sea, "lage": m.how, "till": m.till, "ombord": self.areas.aboard(m.host) is not None}

    async def _invited(self: Any, code: object, me: str | None, net: str) -> tuple[str, dict]:
        """(koden, det kamraten får veta), eller ett nej. Bara en kod som inte finns räknas som en gissning."""
        self.guard.guesses(net)
        code = tidy(code)
        if (inv := self.invites.find(code)) is None:
            self.guard.guessed(net)
            raise NoInvite("kod", NO_CODE)
        if inv.taker not in (None, me):                     # någon annan löser in den nu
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
        out = {"bat": boat, "omrade": sea, "lage": "ny", "ombord": self.areas.aboard(inv.host) is not None}
        mine = await self._elsewhere(me, intradet.STAFF) if me is not None else []
        if mine:
            b = mine[0].has
            if b["omrade"] == sea:                          # också på väg hit
                return code, out | {"lage": "samma"}
            if b["pavag"] and any(_goal(post["bag"]) == sea for post in self.crossings.of(me)):
                return code, out | {"lage": "samma"}            # på väg hit genom ett annat hav (servern startade om: mötet är glömt)
            if b["pavag"] or b["omrade"] in PASS_AREAS:
                raise NoInvite("pavag", YOURS_UNDER_WAY)
            if self.bans.match("spelare", me, sea) is not None:
                raise NoInvite("stangt", f"{AREA_NAMES[sea]} tar inte emot er just nu")
            return code, out | {"lage": "annat", "egen": {"bat": b["bat"], "omrade": b["omrade"]}, "vag": _between(b["omrade"], sea)}
        if me is not None:
            if (until := self.recalls.wait_until(me)) is not None:
                raise self._recall_word(until)
            if (why := self._shut(me, sea)) is not None:
                raise NoInvite("stangt", f"{AREA_NAMES[sea]} {why}")
        if (no := self._no_room(sea, me, (await self.areas.company(sea, inv.host, me))["plats"])) is not None:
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
        inv = self.invites.codes.get(code)
        if inv is None or inv.taker is not None:
            raise NoInvite("kod", NO_CODE)
        inv.taker, inv.sea = me, sea if how == "ny" else None       # nu: ingen annan får den medan havet svarar
        ok = holds = False
        try:
            if (await self.areas.company(sea, inv.host))["par"] is not None:
                raise NoInvite("par", HOST_TAKEN)
            self._still_his(code, inv)
            if how == "ny":
                holds = True
                if not await self.areas.hold(sea, me, HOLD_S):
                    raise self._no_room(sea, me, False)
                self._still_his(code, inv)
            ok = True
        finally:
            before = self.invites.meetings.get(me)              # en annan kod han löst in förut: den platsen släpps
            kept = before is not None and before.seat_until is not None
            if not ok:
                inv.taker = inv.sea = None                      # koden är inte använd
                if holds and not (kept and before.sea == sea):
                    self.areas.release(sea, me)
            elif kept and not (holds and before.sea == sea):
                self.areas.release(before.sea, me)
        del self.invites.codes[code]
        now = self.invites.clock()
        new = how == "ny" and self.ends.last(me) is None and me not in self.world.captains
        m = self.invites.meetings[me] = Meeting(inv.host, me, sea, out["bat"], new, now + MEET_S, now + HOLD_S if how == "ny" else None, how,
                                                self.world.number, mark=self.invites.mark(code))
        return out | {"till": m.till}

    def _still_his(self: Any, code: str, inv: Invite) -> None:
        """Kaptenen kan ha dragit tillbaka koden, eller bett om en ny, medan havet svarade."""
        if self.invites.find(code) is not inv:
            raise NoInvite("kod", NO_CODE)

    async def _held_seat(self: Any, me: str) -> Meeting | None:
        """Mötet där en plats hålls åt spelaren, om han inte fått en båt på något annat sätt och den som bjöd in finns kvar."""
        m = self.invites.meeting(me)
        if m is None or m.seat_until is None or await self._elsewhere(me, intradet.STAFF):
            return None
        if await self._host_gone(m):
            self.invites.end(m)
        return None if m.over else m

    async def _host_gone(self: Any, m: Meeting) -> bool:
        """Är den som bjöd in spärrad, eller hans båt borta ur havet (förlorad, hemma, i ett annat hav eller på väg dit)? Svarar inte havet är han kvar."""
        if self.bans.match("spelare", m.host) is not None:
            return True
        for _ in range(2):                                      # en båt som just kom fram kan falla mellan havet och överfarterna
            try:
                has = [b.has for b in await self._elsewhere(m.host, intradet.STAFF)]
            except AreaFull:
                return False
            if any(b["bat"] == m.boat and b["omrade"] in (m.sea, self.areas.aboard(m.guest)) for b in has):
                return False
        return True

    # ------------------------------------------------------------------ när de möts
    def meet(self: Any) -> None:
        """Ofta (`Server.life_clock`): de som väntar på varandra, varje möte i en egen uppgift så att varken ett fel eller ett hav som är långsamt
        håller upp klockan eller de andra."""
        now = time.monotonic()
        if now - self._met_t < MEET_EVERY_S:
            return
        self._met_t = now
        self.invites.tend()
        for m in list(self.invites.meetings.values()):
            if m.guest not in self._meeting:
                self._meeting.add(m.guest)
                self._spawn(self._meet_one(m))

    async def _meet_one(self: Any, m: Meeting) -> None:
        try:
            if m.world != self.world.number:                    # deras värld är slut
                self.invites.end(m)
                self.invites.drop(m)
            else:
                await self._meet(m)
        except AreaFull:                                        # ett hav svarade inte: nästa gång
            pass
        except Exception as e:
            self._oops("mötet", e)
        finally:
            self._meeting.discard(m.guest)

    async def _meet(self: Any, m: Meeting) -> None:
        now = time.monotonic()
        if not m.over and now >= m.look_t:
            m.look_t = now + LOOK_S
            if await self._host_gone(m):
                self.invites.end(m)
            elif m.seat_until is None and not (await self._elsewhere(m.guest, intradet.STAFF) or await self._elsewhere(m.guest, intradet.STAFF)):
                self.invites.drop(m)                            # kamraten har ingen båt längre: ingen att säga det till
                return
        sea = self.areas.aboard(m.guest)
        if sea is None or sea in PASS_AREAS or m.seat_until is not None:
            return
        p = self.areas.open[sea]
        if m.over:
            if (m.came or m.how != "ny") and await p.ask("kamrat", spelare=m.guest, ord=ENDED, bat=m.boat, till=m.sea) is not None:
                self.invites.drop(m)
        elif sea == self.areas.aboard(m.host):
            got = await p.ask("ihop", vard=m.host, gast=m.guest, ny=m.new)
            if got is not None and got["svar"] is None:
                self.invites.drop(m)
            elif got is not None and got["svar"] in FINAL:
                self.invites.end(m)
        elif sea != m.sea:
            if m.how == "annat" and not m.asked and (got := await p.ask("begaran", spelare=m.guest, till=m.sea, bat=m.boat)) is not None:
                m.asked = True                                  # en gång: staben svarar, och resan är hans egen
                if got["svar"] == MAY_NOT:                      # hemkallad, eller på väg åt ett annat håll: båda får veta att det inte blir av
                    self.invites.end(m)
        elif not m.late:
            m.alone_t = m.alone_t or now
            if now - m.alone_t >= LATE_S and await p.ask("kamrat", spelare=m.guest, ord=LATE, bat=m.boat, till=m.sea) is not None:
                m.late = True


def _goal(bag: dict) -> str:
    """Havet dit resan går till slut: bortom nästa hav (`bound`), eller bortom passet (`final`)."""
    return bag.get("bound") or bag.get("final") or bag["to"]


def _between(here: str, there: str) -> list[str]:
    """Haven på vägen mellan två."""
    out = []
    while (step := next_step(here, there)) not in (None, there):
        out.append(step)
        here = step
    return out
