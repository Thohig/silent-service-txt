"""Ordboken: svensk text som inte är en rapport (vyernas ord, orderna, scenariernas text, skälen i `data`) på engelska.

Spelet formulerar allt på svenska, som förut; översättningen görs när texten ska visas för en engelsk spelare. Nyckeln
är den svenska texten så som den står i källan, med `{}` där värdet står i f-strängen (`{n}`: bara ett tal, `{b}`: en beteckning som S-3, `{k}`: ett rums kod), och den
engelska har `{}` i samma ordning eller `{0}`, `{1}` … när ordningen byts:

    "djup {} m": "depth {} m"

`tr` prövar i tur och ordning hela texten, mönstren (som har orden för allt i hålen), båda utan slutpunkten, och delarna
(rader, " · ", meningar, komman); ett fångat värde översätts
på samma sätt, och decimalkomma blir punkt. Klienten har samma ordbok och samma regler (`web/client/src/sprak.ts`,
`ord.en.json` ur `web/exportera.py`); `tests/test_engelska.py` prövar båda och listar det som saknas.
"""
from __future__ import annotations

import re
import textwrap
from functools import lru_cache

HAL = re.compile(r"\{([a-z]?)\}")
PLATS = re.compile(r"\{(\d?)\}")
TYP = {"n": r"(-?\d(?:[\d.,:]| (?=\d{3}(?!\d)))*)", "b": r"([A-ZÅÄÖ]{1,3}-?\d+)", "k": r"([A-Z0-9]{2,8})"}   # ett tal, en beteckning, ett rums kod
TUSENTAL = re.compile(r"[~▶↓↑]? ?[1-9]\d{0,2}(?: \d{3})+")
KOMMA = re.compile(r"(?<=\d),(?=\d)")
BOKSTAV = re.compile(r"[^\W\d_]")
# Lika på båda språken: beteckningarna (S-1, K-114, SET-53) och ryskan
KOD = re.compile(r"(?=.*\d)[A-ZА-Я0-9.\-]+")
ROMERSK = re.compile(r"[IVX]+")                 # avdelningarnas nummer, inte "i" och "vi"
RYSKA = re.compile(r"(?=.*[А-Яа-яЁё])[^A-Za-zÅÄÖåäö]+")
# Delarna när hela texten inte finns: i den här ordningen
DELARE = ("\n", "   ", " · ", "; ", ". ", "! ", "? ", ": ", " – ", ", ", " och ")
ENGELSK_DELARE = {" och ": " and "}
# en rad i en maskinskriven order som börjar ett nytt stycke: "2. …", "FRÅN: …"
STYCKE = re.compile(r"\n(?=\s*\n|\d+\. |[A-ZÅÄÖ][A-ZÅÄÖ ]{2,24}[:,] |SLUT\b)")


def tal(s: str) -> str:
    """Decimalkomma till punkt ("6,2" → "6.2"), och ett tusentals mellanslag till komma ("9 000" → "9,000")."""
    if TUSENTAL.fullmatch(s):
        return re.sub(r"(?<=\d) (?=\d)", ",", s)
    return KOMMA.sub(".", s)


class Ordbok:
    def __init__(self, ord: dict[str, str]) -> None:
        self.hela: dict[str, str] = {}
        monster: list[tuple[int, int, str, str, re.Pattern, str, tuple[bool, ...]]] = []
        for sv, en in ord.items():
            if not HAL.search(sv):
                self.hela[sv] = en
                continue
            bitar = HAL.split(sv)                       # text, typ, text, typ, text …
            rx = "".join(re.escape(b) if i % 2 == 0 else TYP.get(b, r"(.+?)")
                         for i, b in enumerate(bitar))
            # mest egen text först, sedan färst hål
            monster.append((-sum(len(b) for b in bitar[::2]), len(bitar) // 2, sv, max(bitar[::2], key=len),
                            re.compile(rx, re.DOTALL), en, tuple(b == "k" for b in bitar[1::2])))
        monster.sort(key=lambda m: m[:3])
        self.monster = [m[3:] for m in monster]
        self.tr = lru_cache(maxsize=8192)(self._tr)

    def __call__(self, text: str) -> str:
        return self.tr(text)[0]

    def saknas(self, text: str) -> tuple[str, ...]:
        """Delarna av texten som inte finns i ordboken (och har bokstäver)."""
        return self.tr(text)[1]

    def _tr(self, text: str) -> tuple[str, tuple[str, ...]]:
        if not BOKSTAV.search(text):
            return tal(text), ()
        if KOD.fullmatch(text) or ROMERSK.fullmatch(text) or RYSKA.fullmatch(text):
            return text, ()
        kort = text.strip()
        if kort != text:
            i = text.index(kort)
            ut, brist = self.tr(kort)
            return text[:i] + ut + text[i + len(kort):], brist
        if (hit := self._hel(text)) is not None:
            return hit
        if text[-1] in ".!?:…," and (hit := self._hel(text[:-1]) if len(text) > 1 else None) is not None:
            return hit[0] + text[-1], ()                # före mönstren: "{} ges alltid …" tar inte en hel text med punkt
        for fore, efter in (("· ", ""), ("", " ·")):    # en bit av en rad med punkter: " · fart 5 kn"
            if text.startswith(fore) and text.endswith(efter):
                ut, brist = self.tr(text[len(fore):len(text) - len(efter)])
                return fore + ut + efter, brist
        if len(text) == 1:                              # ett tecken på kortet eller i loggen: "P", "Ö"
            return text, ()
        if "\n" in text:
            return self._dokument(text)
        halv = self._monster(text)                      # ett mönster som har allt; annars delarna först
        if halv is not None and not halv[1]:
            return halv
        if text[-1] in ".!?:…," and len(text) > 1:      # "Fienden är döv, eller borta." med nyckeln utan punkt
            hel = self._hel(text[:-1]) or self._monster(text[:-1])
            if hel is not None and not hel[1]:
                return hel[0] + text[-1], ()
        delad = self._delar(text)
        if delad is not None and not delad[1]:
            return delad
        return halv or delad or (tal(text), (text,))

    def _delar(self, text: str) -> tuple[str, tuple[str, ...]] | None:
        for d in DELARE:
            if d not in text:
                continue
            bitar = [self.tr(b) for b in text.split(d)]
            if any(not b[1] for b in bitar) or d in (" · ", ". "):
                return ENGELSK_DELARE.get(d, d).join(b[0] for b in bitar), tuple(x for b in bitar for x in b[1])
        if text[-1] in ".!?:…," and len(text) > 1:
            ut, brist = self.tr(text[:-1])
            if not brist:
                return ut + text[-1], ()
        return None

    def _hel(self, text: str) -> tuple[str, tuple[str, ...]] | None:
        if (en := self.hela.get(text)) is not None:
            return en, ()
        if text[0].isupper():
            if (en := self.hela.get(text[0].lower() + text[1:])) is not None:
                return en[:1].upper() + en[1:], ()
            if text.isupper() and (en := self.hela.get(text.lower())) is not None:
                return en.upper(), ()
        return None

    def _monster(self, text: str) -> tuple[str, tuple[str, ...]] | None:
        lagt = text[0].lower() + text[1:]
        basta = None
        for ankare, rx, en, som_den_ar in self.monster:
            if ankare in text and (m := rx.fullmatch(text)):
                stor = False
            elif lagt != text and ankare in lagt and (m := rx.fullmatch(lagt)):
                stor = True
            else:
                continue
            varden = [(g, ()) if k else self.tr(g) for g, k in zip(m.groups(), som_den_ar)]
            brist = tuple(x for v in varden for x in v[1])
            nasta = iter(range(len(varden)))
            ut = PLATS.sub(lambda h: varden[int(h[1]) if h[1] else next(nasta)][0], en)
            if stor:
                ut = ut[:1].upper() + ut[1:]
            if not brist:
                return ut, ()
            basta = basta or (ut, brist)
        return basta

    def _dokument(self, text: str) -> tuple[str, tuple[str, ...]]:
        """En order eller ett telegram i maskinskrift: styckena var för sig, utan radbrytningarna, brutna om till
        samma bredd."""
        rader = [self.tr(r) for r in text.split("\n")]
        if not any(b for _, b in rader):                # var rad för sig: en lista, inte brutna meningar
            return "\n".join(r for r, _ in rader), ()
        bredd = max(40, max(len(r) for r in text.split("\n")))
        ut, brist = [], []
        for stycke in STYCKE.split(text):
            rader = stycke.split("\n")
            hel = " ".join(r.strip() for r in rader if r.strip())
            if not hel:
                ut.append("")
                continue
            m = re.match(r"\d+\. ", hel)
            nr = m[0] if m else ""
            en, b = self.tr(hel[len(nr):])
            brist += b
            fore = "\n" if not rader[0].strip() else ""
            ut.append(fore + "\n".join(textwrap.wrap(
                " ".join((nr + en).split()), bredd, subsequent_indent=" " * len(nr), break_on_hyphens=False,
                break_long_words=False)))
        slut = "\n" if text.endswith("\n") else ""
        return "\n".join(ut) + slut, tuple(brist)
