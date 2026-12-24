"""Orderregister: varje station registrerar sina egna order.

En order tolkas i två steg:
1. Registret hittar den CommandSpec vars mönster matchar texten och bygger
   ett Order-objekt (ren syntax, ingen kunskap om ubåtens tillstånd).
2. Ordern publiceras på händelsebussen och den station som äger den
   hanterar den, inklusive att säga ifrån om ordern inte går att utföra.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, ClassVar, Iterable

from .en.order import ordforrad, svensk_order

TIME_SCALES = (1, 2, 5, 10, 30, 60)
REST_SCALE = 10             # snabbare än så bara när starpom har befälet

NUM = r"(\d+(?:[.,]\d+)?)"
DESIG = r"(s\s*-?\s*\d+)"


@dataclass(frozen=True)
class Order:
    """Basklass för alla order.

    STANDING: ordern sätter ett bestående läge (kurs, fart, djup, framdrivning,
    reaktor). Ett förslag om exakt samma order som redan gäller är då meningslöst.
    Engångsåtgärder (fix, skenmål, sänd …) kan däremot behöva upprepas.

    INSTRUMENT: kaptenens hand på ett instrument (vrida periskopet), inte en order
    till besättningen; räknas inte i loggbokens order.
    """
    STANDING: ClassVar[bool] = False
    INSTRUMENT: ClassVar[bool] = False
    WEAPON: ClassVar[bool] = False      # vapen (eld, salva, kärnvapenrådet): föreslås aldrig, inte heller som "menade ni"

    def remembered(self) -> Order:
        """Ordern som spelet minns att den getts (`Game._ordered`, sparfilen): utan kaptenens egna ord (SP1)."""
        return self


@dataclass(frozen=True)
class Unknown(Order):
    text: str
    reason: str = ""


@dataclass(frozen=True)
class Help(Order):
    """`hjälp`: de vanligaste orderna och grupperna; `hjälp vapen`: gruppens order."""
    group: str = ""


@dataclass(frozen=True)
class AskContact(Order):
    """Kaptenen säger bara beteckningen (S-1): plottet ger lösningen och markerar solfjädern,
    torpedrummet skjutlösningen om tuberna är laddade."""
    designation: str


@dataclass(frozen=True)
class SetTimeScale(Order):
    scale: int


@dataclass(frozen=True)
class Quit(Order):
    """Kaptenen avslutar spelet. Utan bekräftelse frågar vakthavande först."""
    confirmed: bool = False


@dataclass(frozen=True)
class AcceptSuggestion(Order):
    pass


@dataclass(frozen=True)
class DeclineSuggestion(Order):
    pass


@dataclass(frozen=True)
class AskSuggestion(Order):
    """Kaptenen ber om förslag.

    role: besättningsroll (Role-värde) om kaptenen frågar en viss station.
    other: "annat förslag", dvs. något annat än det som väntar på svar.
    Utan role och other upprepas ett väntande förslag; annars svarar
    vakthavande med stationernas bästa förslag just nu.
    """
    role: str | None = None
    other: bool = False


# station i "förslag sonar" -> Role-värde (sim.crew.Role)
STATION_WORDS = {
    "sonar": "sonar", "sonaren": "sonar",
    "maskin": "engineer", "maskinen": "engineer",
    "plott": "plot", "plot": "plot", "plottet": "plot", "plotten": "plot",
    "navigatör": "navigator", "navigatören": "navigator", "navigator": "navigator",
    "navigatoren": "navigator", "nav": "navigator",
    "torped": "torpedo", "torpedrum": "torpedo", "torpedrummet": "torpedo",
    "radio": "radio", "radion": "radio",
    "vakthavande": "officer", "officer": "officer", "officeren": "officer",
    "starpom": "starpom", "starpomen": "starpom",
}


def _ask_station(m: re.Match) -> Order:
    role = STATION_WORDS.get(m[1])
    if role is None:
        return Unknown("", f"vilken station? Sonar, maskin, plott, navigatör, torped, "
                           f"radio, vakthavande eller starpom")
    return AskSuggestion(role)


def num(s: str) -> float:
    return float(s.replace(",", "."))


def desig(s: str | None) -> str | None:
    if not s:
        return None
    return f"S-{int(re.sub(r'[^0-9]', '', s))}"


# Flera order på en rad: "kurs 090, fart 5; djup 100" eller "kurs 090 och fart 5".
# "and" som "och": båda språken gäller alltid (sim/en/order.py).
# Komma följt av en siffra är decimalkomma ("fart 5,5") och delar inte.
_ORDER_SEP = re.compile(r"\s*;\s*|\s*,(?!\d)\s*|\s+(?:och|and)\s+", re.IGNORECASE)


# det journalen har i stället för text som inte är en order (`CommandRegistry.readable`): går själv inte att tolka
UNREADABLE = "…"


def split_orders(text: str) -> list[str]:
    return [p for p in (part.strip() for part in _ORDER_SEP.split(text)) if p]


def normalize(text: str) -> str:
    """Gemener och enkla blanksteg; telefonens krumma apostrof (kennedy’s) blir den raka."""
    return " ".join(text.replace("\u2019", "'").strip().lower().split())


@dataclass(frozen=True)
class CommandSpec:
    pattern: str
    build: Callable[[re.Match], Order]
    help: str = ""
    now: str | None = None          # ett äldre ord som ännu förstås: ordern "Menade ni …?" föreslår i stället ("": ingen)
    regex: re.Pattern = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        # ASCII: `\d` är 0–9 och inget annat alfabets siffror ("eld s-٣" gick igenom, och `int` kastade); dem förstår besättningen inte
        object.__setattr__(self, "regex", re.compile(self.pattern, re.ASCII))


# "Menade ni …?" letar bara på rader som kan vara en felstavad order: `difflib` tar ~1 ms per ord, och servern svarar alla i
# havet ur samma process. Orderna i hjälpen är högst ett halvdussin ord.
GUESS_MAX_WORDS, GUESS_MAX_CHARS, GUESS_MAX_PARTS = 9, 80, 8


class CommandRegistry:
    def __init__(self, specs: Iterable[CommandSpec] = ()):
        self._specs: list[CommandSpec] = []
        self._helps: list[tuple[str, str]] = []         # (gruppen i hjälpen, ordern som den skrivs)
        self._vocab: list[str] | None = None
        self.engelska = False           # kaptenen spelar på engelska (`net.Seat.speak`): felstavade engelska ord gissas
        self.register(*specs)

    def register(self, *specs: CommandSpec, group: str = "") -> None:
        self._specs.extend(specs)
        self._helps += [(group, s.help) for s in specs if s.help]
        self._vocab = None

    def parse(self, text: str) -> Order:
        t = normalize(text)
        if not t:
            return Unknown(text, "tom order")
        for spec in self._specs:
            if m := spec.regex.fullmatch(t):
                order = spec.build(m)
                if isinstance(order, Unknown) and not order.text:
                    order = Unknown(text, order.reason)
                return order
        if (sv := svensk_order(t)) is not None and sv != t:     # en engelsk order (sim/en/order.py): blir den svenska
            order = self.parse(sv)
            return Unknown(text, order.reason) if isinstance(order, Unknown) else order
        return Unknown(text)

    def guess(self, text: str) -> str | None:
        """Menade kaptenen något annat? En felstavad order med ett ord bytt mot det närmaste ordet i
        ordförrådet (`difflib`), eller två ord ihopskrivna, som då går att tolka. Aldrig vapen eller
        avbryt uppdraget (det föreslås inte som ja-order), och aldrig svar på förslag (ja, nej)."""
        t = normalize(text)
        words = t.split()
        if not words or len(words) > GUESS_MAX_WORDS or len(t) > GUESS_MAX_CHARS:
            return None
        if self._vocab is None:
            self._vocab = self._words(s for s in self._specs if s.now is None)
        if (cand := self._guess(words, self._vocab)) is not None:
            return cand
        if self.engelska and (cand := self._guess(words, ordforrad())) is not None:   # ett engelskt ord felskrivet: den svenska
            return svensk_order(cand) or cand       # ordern. En svensk spelare får aldrig en gissning på engelska
        old = [s for s in self._specs if s.now]
        return next((s.now for ws in self._near(words, self._words(old)) for s in old if s.regex.fullmatch(" ".join(ws))), None)

    def _guess(self, words: list[str], vocab: list[str]) -> str | None:
        for ws in self._near(words, vocab):
            cand = " ".join(ws)
            if any(s.now is not None and s.regex.fullmatch(cand) for s in self._specs):
                continue                    # ett äldre ord föreslås aldrig, bara det som finns i stället (`guess`)
            order = self.parse(cand)
            # ja/nej/vad föreslås gissas aldrig: frågan "Menade ni …?" skulle ersätta förslaget den gällde
            if not isinstance(order, (Unknown, Quit, AcceptSuggestion, DeclineSuggestion, AskSuggestion)) \
                    and not order.WEAPON and ws != words:
                return cand
        return None

    @staticmethod
    def _words(specs: Iterable[CommandSpec]) -> list[str]:
        return sorted({w for s in specs for w in re.findall(r"[a-zåäö]{3,}", s.pattern + " " + s.help)})

    @staticmethod
    def _near(words: list[str], vocab: list[str]) -> list[list[str]]:
        """Raden med ett ord bytt mot ett nära, eller med två ord ihopskrivna."""
        import difflib
        tries: list[list[str]] = []
        for i, w in enumerate(words):
            if len(w) >= 3 and w.isalpha():
                for c in difflib.get_close_matches(w, vocab, n=3, cutoff=0.75):
                    tries.append(words[:i] + [c] + words[i + 1:])
        for i in range(len(words) - 1):
            tries.append(words[:i] + [words[i] + words[i + 1]] + words[i + 2:])
        return tries

    def readable(self, text: str) -> str:
        """Raden som rummets journal sparar den (SP1): varje del som varken är en order eller nära en ("Menade ni …?") blir
        `UNREADABLE`. Den svaras lika ("Kapten?"), så uppspelningen (`kalibrering/spela_upp.py`) går som på servern; bara
        citatet i svaret på en rad med flera order är borta. Fria ord efter en order ("begär …", "förslag …", "ladda tub 7 …")
        som den inte känner blir också `UNREADABLE`: svaret är detsamma utan dem."""
        parts = split_orders(text)
        if len(parts) <= 1:
            return self._readable(text)
        kept = [self._readable(p, guess=len(parts) <= GUESS_MAX_PARTS) for p in parts]
        return text if kept == parts else "; ".join(kept)

    def _readable(self, text: str, guess: bool = True) -> str:
        order = self.parse(text)
        if not isinstance(order, Unknown) or order.reason:
            return self._without_words(text)
        if not guess or (meant := self.guess(text)) is None:
            return UNREADABLE
        if self._without_words(meant) == meant:
            return text
        # "begärr <fria ord>": nära en order, men orden säger inget ("Menade ni …?" frågar likadant utan dem)
        words = normalize(text).split()
        for n in range(1, len(words)):
            cut = " ".join([*words[:n], UNREADABLE])
            if (g := self.guess(cut)) is not None and self.parse(g) == self.parse(meant):
                return cut
        return UNREADABLE

    def _without_words(self, text: str) -> str:
        """Ordern utan de fria ord som den inte känner: står det något annat där blir den ändå densamma."""
        t = normalize(text)
        found = next(((s, m) for s in self._specs if (m := s.regex.fullmatch(t))), None)
        if found is None:
            # en engelsk order: den svenska den blir, om det finns fria ord att ta bort (sim/en/order.py)
            if (sv := svensk_order(t)) is None or sv == t:
                return text
            return text if (kept := self._without_words(sv)) == sv else kept
        spec, m = found
        for i in range(1, spec.regex.groups + 1):
            if m[i] and m[i] != UNREADABLE:
                cut = t[:m.start(i)] + UNREADABLE + t[m.end(i):]
                if (c := spec.regex.fullmatch(cut)) and spec.build(c) == spec.build(m):
                    return cut
        return text

    def own_words(self, text: str, place: Callable[[str], str]) -> str:
        """Ordern (också flera på en rad) som spelet får minnas den (SP1): utan de ord kaptenen skrivit fritt. En plats blir
        `place(namnet)`: namnet i kunskapen, eller `UNREADABLE`. En order utan egna ord är oförändrad."""
        parts = split_orders(text)
        kept = [self._own_words(p, place) for p in parts]
        return text if kept == parts else ", ".join(kept)

    def _own_words(self, text: str, place: Callable[[str], str]) -> str:
        t, order = normalize(text), self.parse(text)
        if isinstance(order, Unknown) and not order.reason:
            return UNREADABLE
        if order.remembered() == order:
            return self._without_words(text)
        if (m := next((m for s in self._specs if (m := s.regex.fullmatch(t))), None)) is None:
            # en engelsk order ("course for cuba"): spelet minns den svenska den blir (sim/en/order.py)
            return self._own_words(sv, place) if (sv := svensk_order(t)) is not None and sv != t else UNREADABLE
        name = place(m[1])
        return text if name == m[1] else t[:m.start(1)] + name + t[m.end(1):]

    def help_text(self, group: str = "") -> str:
        """De vanligaste orderna och vad mer det finns hjälp om, eller en grupps alla order."""
        if group:
            return f"Order, {group}: " + " · ".join(h for g, h in self._helps if g == group) + "."
        general = [h for g, h in self._helps if not g]
        return ("Vanligast: " + " · ".join([*COMMON_ORDERS, *general]) + ". Flera order på en rad: kurs 090, fart 5; djup 100 "
                "(eller \"och\"). Fler order: " + " · ".join(f"hjälp {g}" for g in HELP_GROUPS) + ".")


def _time_scale(m: re.Match) -> Order:
    n = int(m[1])
    if n not in TIME_SCALES:
        return Unknown("", "tid kan vara 1, 2, 5 eller 10 (30 och 60 när starpom har befälet)")
    return SetTimeScale(n)


TIME_COMMAND = CommandSpec(r"(?:tid|tidskomprimering)\s+(\d+)\s*x?", _time_scale, "tid 1|2|5|10|30|60")
QUIT_COMMAND = CommandSpec(
    r"(?:avsluta(?: spelet| patrullen| uppdraget| övningen| ovningen)?|"
    r"avbryt (?:patrullen|uppdraget|uppdrag|övningen|ovningen)|sluta spela)"
    r"(?P<confirmed> bekräftat| bekraftat)?",
    lambda m: Quit(confirmed=bool(m.group("confirmed"))), "avbryt uppdraget")
HELP_GROUPS = ("styrning", "spaning", "vapen", "radion", "båten", "hytten", "ryska")     # `Station.HELP_GROUP`, och ordlistan
COMMON_ORDERS = ("kurs 090", "fart 5", "djup 100", "läget", "periskop", "S-1", "eld S-1", "sänd rapport",
                 "starpom har befälet")


def _help(m: re.Match) -> Order:
    word = m[1] or ""
    if not word:
        return Help()
    plain = str.maketrans("åäö", "aao")
    group = next((g for g in HELP_GROUPS if word in (g, g.translate(plain)) or (g == "radion" and word == "radio")), None)
    return Help(group) if group else Unknown("", "hjälp finns om " + ", ".join(HELP_GROUPS[:-1]) + f" och {HELP_GROUPS[-1]}")


HELP_COMMAND = CommandSpec(r"(?:hjälp|hjalp|\?|order)(?:\s+(?:om\s+)?([a-zåäö]+|…))?", _help, "hjälp")

SUGGESTION_COMMANDS = [
    CommandSpec(r"ja|j|verkställ|verkstall|gör så|gor sa|utför|utfor|aye|jest|есть",
                lambda m: AcceptSuggestion(), "ja"),
    CommandSpec(r"nej|n|avslå|avsla|avvakta", lambda m: DeclineSuggestion(), "nej (j och n räcker)"),
    CommandSpec(r"(?:förslag|forslag|några förslag|nagra forslag|vad föreslår ni|"
                r"vad foreslar ni)\s*\??", lambda m: AskSuggestion(), "förslag"),
    CommandSpec(r"(?:annat|nytt|nästa|nasta|fler)\s+(?:förslag|forslag)\s*\??",
                lambda m: AskSuggestion(other=True), "annat förslag"),
    CommandSpec(r"(?:förslag|forslag)\s+(?:från\s+|fran\s+)?(\S+?)\s*\??",
                _ask_station),
]
