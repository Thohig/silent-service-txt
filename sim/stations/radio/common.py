"""Radions konstanter, order och den stympade långvågen."""
from __future__ import annotations

from dataclasses import dataclass

from ...orders import Order


RECEIVE_S = 60
GARBLED_KEPT = 50            # så många stympade telegram minns radion hela, för engelskan i båtens logg (högst ett per sambandstid)
TELEGRAM_GLOW_S = 120        # punkten på båtremsan så länge efter ett telegram (`sim/rooms.py`)
RISK_LONG_S = 45             # så lång sändning: pejlas med god noggrannhet
RISK_MID_S = 25
RISK_NEAR_NM = 8.0           # en hotkontakt så nära i plottet: hör sändningen
RISK_MID_NM = 15.0
PREWARN_S = 600
LEAVE_WAIT_S = 900           # ur en råk: så länge efter djupförslaget gäller rådet om farten därifrån
ICE_STAY_S = 900              # uppe i en råk med så här kort tid till sambandstiden: kvar i den, inte ned och upp igen
ICE_LEAVE_S = 7200           # så länge kommer rådet att gå ned ur råken efter väntan, om en fara dröjer
LEAVE_DEPTH = 100            # efter en sändning i världen: radiomannen föreslår att lämna platsen, hit om botten tillåter …
LEAVE_KN = 8                 # … i den här farten på turbinen (4 på smygmotorn), aldrig så att propellern kaviterar
LOOK_WAIT_S = 120            # rundblicken före lägesrapporten (3.10): så länge väntar sändningsförslaget på den
ANSWER_S = 3600             # flyget eller jagarna inom så här lång tid efter en sändning: radiomannen minns det
LIGHTS_NEED = 2              # så många fyrar vill staben ha i rapporten (9.4)
CLOSING_WARN_S = 300        # fönstret stänger om så här länge utan rapport: radion säger det (högst halva fönstret)
CLOSING_RETRY_LEFT_S = 60   # stängningsförslaget nekat: försök igen så länge mer än så här är kvar, sedan säg det
CLEAR_REPEAT_S = 120        # "föreslår periskopdjup" (radio.clear) obesvarat så länge: en gång till
LOST_RECENT_S = 900         # ett örlogsfartyg som plottet tappat så nyss: vänta på djupet med att gå upp
POOR_NEAR_F = 0.3           # örlogsfartyg med dålig lösning: räknas närmare med högst så stor del av avståndet
RADIO_SAFE_NM = 5.0          # en hotkontakt närmare än så enligt plottet: vänta med att gå upp
SCOUT_SAFE_NM = 3.0          # spaningens rapport: styrkan har alltid eskort, så risken tas ned till så här nära (vakthavandes gräns för titten)
SCOUT_NEAR_S = 300           # … och så länge gäller det närmaste vi haft ett örlogsfartyg på, när lösningen börjat om eller det tappats: det nya avståndet är en gissning
SCOUT_KEPT_S = 3600          # … och en så gammal lösning på styrkan är ännu en rapport: kursen och farten ändras sällan
REPORT_SUGGEST_S = 180       # förslaget att sända upprepas högst så här ofta
ICE_SUGGEST_S = 600          # rapporten uppifrån isen (9.5): ett nej får stå en stund
AIR_QUIET_S = 120            # så länge efter flygradar nära innan radion föreslår att gå upp igen
WAIT_SOON_S = 180           # släpper rådet inom så här kort tid säger radion inte att sambandet får vänta
UP_RECEIVE_S = 30           # uppe: så länge tar det att få telegrammen, eller att sända den korta rapporten
HURRY_KN = 10.0              # … och så fort kan vi gå upp när ordern kräver rapporten
AIR_LEFT_S = 150             # minst så mycket kvar av fönstret: upp från djupet och trettio sekunder sändning
INTERCEPT_S = 60             # radiospaning: så länge radiomannen avlyssnar trafiken
INTERCEPT_AIR_NM = 150       # flygradion hörs så långt (VHF/UHF från höjd)
INTERCEPT_SHIP_NM = 60       # fartygens radiotelefoni
INTERCEPT_AGAIN_S = 1800     # radiomannen föreslår en ny avlyssning högst så här ofta
INTERCEPT_HUNT_S = 600       # jagarna har haft kontakt så nyss: deras trafik är livlig
NEWS_UP_S = 60               # så länge har antennen varit uppe innan radiomannen hör dagens nyhet (E3)
SPEECH_UP_S = 20             # … och innan han hör eller berättar om Kennedys tal (KT1): före stabens telegram (`RECEIVE_S`)
LISTEN_S = 20                # så länge radiomannen letar upp Moskva på kortvåg
OPEN_NOW_S = 300              # så ofta säger radion att vi går under en öppning
RADIO_VAK_MAX_M = 2500        # öppningar längre bort hinner vi inte till
VLF_DEPTH = 50.0             # flytkabeln: djupare än så räcker den inte till ytan
VLF_SPEED = 5.0              # fortare än så dras kabeln under
VLF_UP_DEPTH = 40            # radiomannen föreslår det här djupet för långvågen
VLF_SLOW_KN = 3              # och den här farten
VLF_RECEIVE_S = 300          # långvågen är långsam: så länge tar mottagningen
LINE_NEAR_NM = 12.0          # linjens jagare så nära stabens läge (9.3; staben räknar 15, `uppdrag.LINE_NEAR_NM`) …
LINE_KEPT_S = 60 * 60        # … och med en så färsk lösning: då kan den rapporteras
POST_NEAR_NM = 3.5           # så nära posten är vi framme (9.2); staben räknar inte själv (`uppdrag.post_done`)
POST_STEP_S = 10             # så ofta räknas tiden på posten
REPLY_S = 60                 # stabens svar på en begäran om ett uppdrag, så länge antennen är uppe (9.2)
GARBLE_P = 0.45              # stympad: så stor del av grupperna går förlorade


@dataclass(frozen=True)
class SendReport(Order):
    kind: str = "full"              # full, short (läge och det som hänt), contact (en kontakt)
    target: str | None = None


@dataclass(frozen=True)
class RequestArea(Order):
    """Kaptenen begär ett nytt område av staben (7.7): områdets nyckel, None om orden inte är ett område."""
    area: str | None = None


@dataclass(frozen=True)
class RequestTask(Order):
    """Kaptenen begär ett uppdrag av staben (9.2): slaget (`dispatch.TASK_WORDS`), "" vilket som helst, None om orden inte är
    ett slag."""
    want: str | None = ""


@dataclass(frozen=True)
class RequestMove(Order):
    """Kaptenen begär att staben omplacerar en annan spelares båt (A4): båtens namn, None om orden inte är ett."""
    boat: str | None = None


@dataclass(frozen=True)
class StaffAnswer(Order):
    """Svaret på stabens fråga (A4, KM2). Egna ord, så att ett `ja` till besättningen aldrig blir en röst. Utan namn på frågan gäller det den
    enda som väntar (`MovesMixin.resolve`); väntar båda frågar radion vilken."""
    yes: bool


@dataclass(frozen=True)
class CoopAnswer(StaffAnswer):
    """Svaret om det gemensamma uppdraget. En egen order: en röst avgör aldrig förslaget om uppdraget (`Game.suggestion_redundant`)."""


@dataclass(frozen=True)
class MoveAnswer(StaffAnswer):
    """Rösten om en omplacering."""


ANSWERS = {None: StaffAnswer, "uppdraget": CoopAnswer, "omplaceringen": MoveAnswer}      # stabens frågor, som svaret namnger dem


@dataclass(frozen=True)
class RadioStatus(Order):
    pass


@dataclass(frozen=True)
class ListenBroadcast(Order):
    pass


@dataclass(frozen=True)
class PlaySpeech(Order):
    """Bandet med Kennedys tal (KT1)."""


@dataclass(frozen=True)
class Intercept(Order):
    """Radiospaning: avlyssna amerikansk trafik på antenndjup."""

def garble(text: str, rng) -> str:
    """Stympad mottagning: en del av grupperna oläsbara (samma längd, ░)."""
    words = text.split(" ")
    idx = [i for i, w in enumerate(words) if sum(ch.isalnum() for ch in w) >= 2]
    if not idx:
        return text
    lost = {i for i in idx if rng.random() < GARBLE_P} or {rng.choice(idx)}
    return " ".join("░" * len(w) if i in lost else w for i, w in enumerate(words))
