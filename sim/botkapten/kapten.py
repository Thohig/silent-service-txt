"""Botkaptenen: lyssnar på rapporterna, tänker var femte sekund och ger vanliga order (se paketets text)."""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..events import PositionReported, ReportDelivered, TasksOrdered
from ..profile import ChartBottom
from . import omdome, stil
from .lage import Lage, las
from .uppdrag import (EFTER_SKOTT_S, MARSCH_NM, NED_M, SKOTT_HOGST, SKOTT_MELLAN_S, VAGEN_S, VAJ_MAL_NM, Uppdrag, moteskurs,
                      tolka)

if TYPE_CHECKING:
    from ..overview import ContactRow
    from ..protocol import GameView

TANKE_S = 5                     # så ofta han tänker
LANGE_SEDAN = -10 ** 9
SKOTTFRAGA_S = 60               # en fråga från torpedrummet gäller hans skott så här länge
FRAGA_VANTA_S = 20              # frågan ställd men inte sagd än: vänta så här länge, sedan nej
TORPFRAGOR = ("confirm", "neutral", "weapons_hold", "own_boat", "own_class", "drill_live", "long_shot", "too_close", "nuclear_confirm")
EJ_PA_DET = ("neutral", "own_boat", "own_class", "drill_live")       # ett annat fartyg i banan, eller en av våra: inte det målet mer
SKOTT_DJUP_M, SKOTT_KN = 100, 12        # torpederna går inte ut djupare eller fortare
SKJUTLAGE = "djup 90, fart 4"
MARGINAL_M = 30                 # så långt över kortets botten beordrar han
FORSLAG_MARGINAL_M = 10         # ... och så långt i besättningens förslag, som räknat själv (radion räknar ibland fel)
KORTET_S = 5 * 60               # besticket kan ligga fel i en sluttning: det grundaste kortet visat så här länge gäller
KANT_M = 20                     # och över provdjupet
GRUNDAST_M = 25                 # grundare än så går han inte ned: då ser flyget båten ändå
STILLA_S = 30 * 60              # stillaliggande utan skäl så här länge: gå igen
GANGFART_KN = 4
ANFALL_S = 30 * 60              # så länge får navigatörens anfall styra
BORT_M, BORT_KN = 120, 10        # efter skottet: under skiktet, under kavitationen
VAJ_S = 15 * 60                 # en väjning gäller så länge
PING_S = 60                     # en stark ping gäller så länge
VAJ_GRADER = 110                # från hotets bäring: ur hans väg, och hellre bort
VAJ_SAMMA_S = 60 * 60           # samma hot väjer han för igen först efter så lång tid (vaktjagaren cirklar)
UPPE_S = 15 * 60                # så länge ligger vi på periskopdjup utan skäl
YTAN_S = 5 * 60                 # ... och i ytläge, när ingen är nära
YTAN_IGEN_S = 5 * 60            # kom båten inte ned: samma order igen


@dataclass
class Forslag:
    """Ett förslag från besättningen, som det sades."""
    t: int
    typ: str
    order: str
    larm: bool = False
    sigma: float | None = None          # bestickets osäkerhet, när förslaget gäller en fix


@dataclass
class Botkapten:
    boat: str
    stil: stil.Stil
    rng: random.Random = field(compare=False)
    vapen: bool = True                  # False: han skjuter aldrig, också på en anfallsorder (den som sätter ut båten)
    nasta_t: int = 0                    # nästa tanke
    forslag: Forslag | None = None      # det senaste förslaget, tills han svarat
    fraga: tuple[int, str, bool] | None = None      # torpedrummets fråga: (t, typ, gäller en civil)
    fraga_t: int | None = None          # en fråga står och han har inte hört den än, sedan dess
    order: tuple[str, ...] = ()         # ordern han handlar efter (översiktens ord)
    plats: str | None = None            # platsen i stabens uppgift, som navigatören kallar den
    plats_nm: float = 0.0               # avståndet när navigatören senast sade det
    plats_sigma: float = 0.0            # och hur säkert läget var då
    plats_rorelse: tuple[float, float] | None = None       # (kurs, fart) i stabens telegram, om målet rör sig
    moteskurs: int | None = None        # kursen dit målet är på väg, sedan navigatören sagt var det är nu
    vagen_t: int = LANGE_SEDAN
    vaj_t: int = LANGE_SEDAN            # senaste väjningen för ett hot som inte har oss
    ping: tuple[int, float] | None = None   # "pingarna är mycket starka": när och i vilken bäring
    mot_botten: bool = False            # han har sagt ja till att lägga båten på botten, och inget djup har beordrats sedan
    vaj_hot: str = ""                   # ... och för vilket
    uppe_t: int | None = None           # på periskopdjup utan skäl sedan dess
    ytan_t: int | None = None           # i ytläge utan skäl sedan dess
    dyk_t: int = LANGE_SEDAN            # senaste egna ordern att dyka från ytan
    skjuter: bool = False               # skjuter han på den här anfallsordern, eller skuggar han?
    skott: int = 0                      # avfyrade torpeder på ordern
    forsok: int = 0                     # skottorder på ordern
    fraga_sedd_t: int = LANGE_SEDAN     # torpedrummets senaste fråga, eller hans nej: samma order inom en minut är ett ja
    ej_mal: list[str] = field(default_factory=list)     # målen han inte skjuter på mer på den här ordern
    lage_t: int = LANGE_SEDAN           # senast på väg till skjutläget
    skott_t: int = LANGE_SEDAN
    titt_t: int = LANGE_SEDAN
    undan: str = ""                     # efter ett skott: "skjutit" (bort härnäst), "bort" (på väg), "" (inget)
    bort_kurs: int = 0                  # dit vi går då: från målet
    stilla_t: int | None = None         # båten har legat still sedan dess
    svar: dict[str, int] = field(default_factory=lambda: {"ja": 0, "nej": 0, "egna": 0})      # för mätningen

    @classmethod
    def ny(cls, seed: int | str, boat: str = "B1") -> Botkapten:
        """En ny kapten för båten: stilen och slumpen ur fröet och båtens namn, aldrig ur spelets egna strömmar."""
        rng = random.Random(f"botkapten:{seed}:{boat}")
        return cls(boat, stil.dra(rng), rng, nasta_t=rng.randrange(TANKE_S))

    # --- befälet ------------------------------------------------------------------
    def ta_befal(self, game: GameView) -> None:
        """Han tar befälet i ett spel. Tiderna är havets: i ett nytt hav börjar de om."""
        self.nasta_t = game.now + self.nasta_t % TANKE_S
        self.fraga_sedd_t = self.skott_t = self.vagen_t = self.vaj_t = self.lage_t = self.titt_t = self.dyk_t = LANGE_SEDAN
        self.forslag = self.fraga = self.fraga_t = self.uppe_t = self.ytan_t = self.stilla_t = None
        self.undan, self.ping, self.mot_botten = "", None, False
        for typ, hor in self._lyssnar():
            game.bus.subscribe(typ, hor)

    def lamna(self, game: GameView) -> None:
        for typ, hor in self._lyssnar():
            game.bus.unsubscribe(typ, hor)

    def _lyssnar(self) -> tuple:
        return (ReportDelivered, self.hor), (TasksOrdered, self.ny_uppgift), (PositionReported, self.ny_plats)

    def ny_uppgift(self, e: TasksOrdered) -> None:
        """Ett telegram med en uppgift, också en likadan som förut: nytt beslut, och den gamla platsen gäller inte."""
        self.order, self.plats, self.plats_rorelse, self.moteskurs = (), None, None, None

    def ny_plats(self, e: PositionReported) -> None:
        """Uppgiftens läge ur telegrammet, med namnet det har på kortet. Navigatören säger sedan avståndet."""
        if e.task:
            self.plats, self.plats_nm, self.plats_sigma = e.name, MARSCH_NM, 0.0
            self.plats_rorelse, self.moteskurs = e.motion, None
            self.vagen_t = e.t - VAGEN_S + 60       # navigatören hinner föreslå kursen själv

    def hor(self, e: ReportDelivered) -> None:
        """En rapport är sagd: minns förslaget eller torpedrummets fråga."""
        r = e.report
        if r.kind == "suggest" and r.data.get("order"):
            self.forslag = Forslag(e.t, r.type, r.data["order"], r.alarm, r.data.get("sigma"))
            if r.type == "nav.suggest.task":
                self.plats, self.plats_nm = r.data["name"], r.data["range"]
            elif r.type == "nav.suggest.lead" and self.plats is not None:
                self.plats_nm = r.data["range"]     # råken i ordern (9.5): navigatören säger avståndet när han vill dit
        elif r.type == "nav.steer" and r.data["name"] == self.plats:
            self.plats_nm, self.plats_sigma = r.data["range"], r.data["sigma"]
            self.moteskurs = moteskurs(r.data["course"], r.data["range"], self.plats_rorelse) if self.plats_rorelse else None
        elif r.type == "sonar.ping.close":
            self.ping = (e.t, r.data["bearing"])
        elif r.type == "torp.fired":
            self.skott += 1
            self.skott_t, self.undan = e.t, "skjutit"
        elif r.type.startswith("torp.") and r.type[5:] in TORPFRAGOR and not r.data.get("preview"):
            self.fraga = (e.t, r.type, bool(r.data.get("civil")))
            self.fraga_sedd_t = e.t
            mal = r.data.get("target") or r.data.get("designation")
            if r.type[5:] in EJ_PA_DET and mal and mal not in self.ej_mal:
                self.ej_mal.append(mal)

    @property
    def far_skjuta(self) -> bool:
        """Skjuter han på ordern, och får han det nu? `skjuter` avgörs när ordern kommer; `vapen` ändras under anfallet
        (en medbåts mål går till en spelare, `sim/medbatar.py`) och prövas därför vid varje skott."""
        return self.skjuter and self.vapen

    # --- tanken -------------------------------------------------------------------
    def step(self, game: GameView) -> None:
        """Efter varje tick (eller mer sällan). Tänker högst var `TANKE_S` sekund."""
        now = game.now
        if now < self.nasta_t or game.over:
            return
        self.nasta_t = now + TANKE_S
        lage = las(game)
        if lage.status.command != "captain":
            return                      # starpom har befälet
        uppdrag = self._ordern(lage)
        order = self._svara(lage, uppdrag)
        if order is None:
            order = self._sjalv(lage, uppdrag)
            if order is not None:
                self.svar["egna"] += 1
        if order == "ja" and not lage.status.question:
            forslag = lage.status.suggestion
            eget = self._over_botten(game, lage, forslag, FORSLAG_MARGINAL_M)
            if eget != forslag:         # kortet är grundare än förslaget: samma sak på ett djup som går
                game.command("nej")
                order = eget
        order = order and self._over_botten(game, lage, order)
        order = order and self._fran_botten(game, lage, order)
        if order and omdome.tillaten(order):
            game.command(order)

    def _fran_botten(self, game: GameView, lage: Lage, order: str) -> str:
        """En fartorder avbryter nedläggningen på botten. Han ger sitt eget djup med; är det för grunt för det går han på
        ordern som den är (också ett förslag om undanmanöver), och navigatören tar oss till ett säkert djup
        (`NavigationStation._lift`). Han säger aldrig nej utan att ge något i stället: då låg båten kvar för torpeden."""
        forslag = lage.status.suggestion if order == "ja" and not lage.status.question else None
        gors = forslag or order
        if gors == "botten":
            self.mot_botten = True
        elif "djup" in gors:            # också periskopdjup
            self.mot_botten = False
        elif self.mot_botten and "fart" in gors:
            self.mot_botten = False
            eget = self._over_botten(game, lage, f"{gors}, djup {BORT_M}")
            if "djup" in eget:
                if forslag:
                    game.command("nej")
                return eget
        return order

    def _over_botten(self, game: GameView, lage: Lage, order: str, marginal: int = MARGINAL_M) -> str:
        """Hans djuporder: aldrig närmare kortets botten än marginalen eller skrovets gräns. Går det inte att
        komma ned under periskopdjup får djupet vara som det är."""
        m = re.search(r"djup (\d+)", order)
        if m is None:
            return order
        botten = [min(d for t, d in i.points if t >= min(lage.now - KORTET_S, i.points[-1][0]))
                  for i in game.profile().items if isinstance(i, ChartBottom) and i.points]
        djup = min(int(m[1]), int(lage.status.test_depth - KANT_M), *(int(b - marginal) for b in botten))
        if djup >= int(m[1]):
            return order
        if botten and djup >= GRUNDAST_M:
            return order[:m.start(1)] + str(djup) + order[m.end(1):]
        return ", ".join(d for d in order.split(", ") if not d.startswith("djup "))

    def _ordern(self, lage: Lage) -> Uppdrag:
        """Stabens order nu. En ny order: nytt beslut om han skjuter."""
        uppdrag = tolka(lage.order)
        if lage.order != self.order:
            self.order = lage.order
            self.skott = self.forsok = 0
            self.ej_mal = []
            if uppdrag.framme_nm is None:
                self.plats = None
            self.skjuter = uppdrag.far_anfalla and self.vapen and self.rng.random() < self.stil.anfaller
        return uppdrag

    def _svara(self, lage: Lage, uppdrag: Uppdrag) -> str | None:
        s = lage.status
        if s.suggestion is None:
            return None
        if s.question:
            return self._fragan(lage)
        self.fraga_t = None
        f = self.forslag
        if f is None or f.order != s.suggestion:        # ett förslag han inte hörde (befälet togs nyss)
            f = self.forslag = Forslag(lage.now, "", s.suggestion)
        if lage.now - f.t < (self.stil.larm_s if f.larm else self.stil.svar_s):
            return None
        self.forslag = None
        ja = uppdrag.svar(self, lage, f)
        if ja is None:
            ja = omdome.svara(lage, uppdrag, f)
        ja = ja and omdome.tillaten(f.order)
        if f.order.startswith("anfall") and not self.vapen:
            ja = False                              # målet är en annan båts: vi går inte till skjutläget
        if ja and f.order.startswith("anfall"):
            self.vagen_t = lage.now + ANFALL_S      # navigatören styr mot skjutläget: ingen annan kurs under tiden
        return self._ja(ja)

    def _ja(self, ja: bool) -> str:
        ord_ = "ja" if ja else "nej"
        self.svar[ord_] += 1
        return ord_

    def _fragan(self, lage: Lage) -> str | None:
        """En station frågar om hans egen order. Bara "är ni säker?" om målet han just valt får ja: aldrig en civil,
        en annan båt, fred, ett fartyg i banan eller ett skott som är för nära eller för långt."""
        f, self.fraga = self.fraga, None
        if f is None or f[0] < self.skott_t:            # inte sagd än: rapporten står i kön
            self.fraga_t = self.fraga_t if self.fraga_t is not None else lage.now
            if lage.now - self.fraga_t < FRAGA_VANTA_S:
                return None
            f = None
        self.fraga_t = None
        if f is not None and f[1] == "torp.weapons_hold":
            self.skjuter = False                        # fred: inte på den här ordern
        ja = f is not None and f[1] == "torp.confirm" and not f[2] and self.vapen and not lage.jagade \
            and lage.now - self.skott_t < SKOTTFRAGA_S
        if not ja:
            self.fraga_sedd_t = lage.now
        return self._ja(ja)

    # --- det han gör själv ----------------------------------------------------------
    def _sjalv(self, lage: Lage, uppdrag: Uppdrag) -> str | None:
        dyk = self._fran_ytan(lage)     # också när de har oss: följer de oss i ytläge föreslår besättningen inget
        if dyk is not None:
            return dyk
        if lage.jagade:
            self.stilla_t = None
            return None                 # besättningens råd gäller
        if self.undan == "bort":
            if lage.now - self.skott_t < EFTER_SKOTT_S:
                return None
            self.undan = ""
            return f"smygmotor, fart {GANGFART_KN}"
        if self.undan and (self.skott >= SKOTT_HOGST or lage.now - self.skott_t >= 2 * SKOTT_MELLAN_S):
            self.undan = "bort"
            return f"kurs {self.bort_kurs:03d}, djup {BORT_M}, turbin, fart {BORT_KN}"
        return self._vaj(lage, uppdrag) or self._stilla(lage) or uppdrag.handla(self, lage)

    def _fran_ytan(self, lage: Lage) -> str | None:
        """Vi ligger i ytläge: ned igen, genast när de har oss eller ett hot är nära, annars efter en stund. Skälen att
        stanna är vatten, eld eller rök i båten, reaktorn, och sambandet när ingen är nära."""
        s = lage.status
        brattom = lage.jagade or lage.hot_nara
        if not lage.i_ytlage or s.blowing or s.flooding >= 1 or s.fire or s.smoke > 0 or s.ventilating or \
                s.reactor != "online" or lage.samband and not brattom:
            self.ytan_t = None
            return None
        if self.ytan_t is None:
            self.ytan_t = lage.now
        if not brattom and lage.now - self.ytan_t < YTAN_S or lage.now - self.dyk_t < YTAN_IGEN_S:
            return None
        self.dyk_t = lage.now
        return f"djup {BORT_M if brattom else NED_M}"

    def _vaj(self, lage: Lage, uppdrag: Uppdrag) -> str | None:
        """En jagare på väg mot oss som inte har oss än: ur vägen, djupt och tyst. När han har oss är det för sent."""
        s = lage.status
        if s.under_ice or s.on_bottom or lage.samband and lage.uppe or lage.now - self.vaj_t < VAJ_S:
            return None
        hot = lage.hotet(uppdrag.vaj_nm(self, lage))
        if hot is not None and (hot.designation != self.vaj_hot or lage.now - self.vaj_t >= VAJ_SAMMA_S):
            self.vaj_hot, baring = hot.designation, hot.bearing
        elif self.ping is not None and lage.now - self.ping[0] < PING_S:
            baring = self.ping[1]       # någon plottet inte har avståndet till, men han är nära
        else:
            return None
        self.vaj_t = self.vagen_t = lage.now
        sidor = [round(baring + g) % 360 for g in (VAJ_GRADER, -VAJ_GRADER)]
        kurs = min(sidor, key=lambda c: abs((c - s.course + 180) % 360 - 180))
        ned = f"djup {BORT_M}, " if s.ordered_depth < BORT_M else ""
        return f"kurs {kurs:03d}, {ned}smygmotor, fart {GANGFART_KN}"

    def vajer(self, lage: Lage) -> bool:
        """Ett hot för nära för att gå mot platsen, eller en väjning som gäller."""
        return lage.now - self.vaj_t < VAJ_S or lage.hotet(VAJ_MAL_NM) is not None

    def _stilla(self, lage: Lage) -> str | None:
        """Har båten blivit liggande utan skäl (efter ett haveri, ett avbrutet anfall): gå igen."""
        s = lage.status
        if s.ordered_speed >= 1 or s.ordered_astern or s.under_ice or s.reactor != "online" or s.on_bottom:
            self.stilla_t = None
        elif self.stilla_t is None:
            self.stilla_t = lage.now
        elif lage.now - self.stilla_t >= STILLA_S:
            self.stilla_t = None
            return f"fart {GANGFART_KN}"
        return None

    def ned(self, lage: Lage) -> str | None:
        """Vi har legat på periskop- eller antenndjup utan skäl: ned igen. Skälen är sambandet, en mast uppe och uppdragets."""
        if not lage.grunt or lage.samband or lage.status.masts_up or tolka(lage.order).stannar_uppe(self, lage):
            self.uppe_t = None
        elif self.uppe_t is None:
            self.uppe_t = lage.now
        elif lage.now - self.uppe_t >= UPPE_S:
            self.uppe_t = None
            return f"djup {NED_M}"
        return None

    def titt(self, lage: Lage) -> str | None:
        """Är vi ändå på periskopdjup: en rundblick då och då (flyget och fartygen ser vi först)."""
        s = lage.status
        if not lage.uppe or s.masts_up or s.speed > 6 or lage.now - self.titt_t < self.stil.titt_s:
            return None
        self.titt_t = lage.now
        return "periskop"

    def skjut(self, lage: Lage, mal: ContactRow) -> str | None:
        """En torped på kontakten; torpedrummet väljer tuben (aldrig kärnladdningen). Är vi för djupt eller för fort
        går han först till skjutläget. Skottet räknas när torpeden gått."""
        s = lage.status
        if s.depth > SKOTT_DJUP_M or s.speed > SKOTT_KN:
            if lage.now - self.lage_t < SKOTT_MELLAN_S:
                return None
            self.lage_t = lage.now
            return SKJUTLAGE
        self.forsok += 1
        self.skott_t, self.fraga = lage.now, None
        self.bort_kurs = round(mal.bearing + 180) % 360
        return f"eld {mal.designation}"


def botkapten_i(game: GameView) -> Botkapten | None:
    """Botkaptenen som har befälet i spelet (också efter en inläsning), eller None: han är den som lyssnar."""
    return next((k for h in game.bus._handlers.get(ReportDelivered, ())
                 if isinstance(k := getattr(h, "__self__", None), Botkapten)), None)
