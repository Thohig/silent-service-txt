"""Ändringsloggen ur småfiler (VK3): en post per fil i `docs/andringar/`, byggda in överst i `docs/ANDRINGAR.md`.

    python3 docs/andringar/bygg.py            # bygg in posterna (på bygggrenen efter en hopslagning, inför en utläggning)
    python3 docs/andringar/bygg.py --prova    # säg vilka poster som väntar och om något är fel, skriv inget

En post är `ÅÅÅÅ-MM-DD-namn.md` och börjar med rubriken `## ÅÅÅÅ-MM-DD – Vad det gäller`, samma datum. Nyast först, samma dag i
filnamnens ordning. Filens namn är postens: rubriken och texten får rättas efteråt, bygg då om. En gren lägger till sin fil och rör aldrig `ANDRINGAR.md`: därför kan två grenar inte krocka. Den som slår
ihop dem bygger. Krockar loggen ändå har någon byggt på sin gren: ta ena sidan hel (`git checkout --ours docs/ANDRINGAR.md`) och
bygg om. Allt under märket `SLUT` skrevs för hand till och med 2026-12-23 och rörs aldrig.

`tests/test_andringar.py` vaktar. Bara standardbiblioteket.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]
START = "<!-- posterna ur docs/andringar/, byggda av docs/andringar/bygg.py: ändra i filerna, inte här -->"
SLUT = "<!-- slut på de byggda posterna; härunder orört -->"
NAME = re.compile(r"^(\d{4}-\d\d-\d\d)-[a-z0-9][a-z0-9-]*\.md$")
TAG = re.compile(r"^<!-- (\d{4}-\d\d-\d\d-[a-z0-9-]+\.md) -->$")
HEAD = re.compile(r"^## (\d{4}-\d\d-\d\d) – \S")


class Fel(Exception):
    """Något i loggen eller en post är fel, med vad som ska göras."""


def posts(docs: Path = DOCS) -> dict[str, str]:
    """Filnamnet → posten, nyast först."""
    out = {}
    for f in (docs / "andringar").glob("*.md"):
        m = NAME.match(f.name)
        if m is None:
            raise Fel(f"{f.name}: namnet ska vara ÅÅÅÅ-MM-DD-namn.md, med små bokstäver a–z, siffror och bindestreck")
        text = f.read_text(encoding="utf-8").strip()
        head = HEAD.match(text)
        if head is None or head[1] != m[1]:
            raise Fel(f"{f.name}: första raden ska vara \"## {m[1]} – vad det gäller\"")
        if len(re.findall(r"^#{1,2} ", text, re.M)) != 1 or START in text or SLUT in text:
            raise Fel(f"{f.name}: en rubrik per fil (en post till: en fil till)")
        out[f.name] = text
    names = sorted(out)
    names.sort(key=lambda n: n[:10], reverse=True)              # datumet fallande, samma dag i namnens ordning
    return {n: out[n] for n in names}


def parts(text: str) -> tuple[str, str, str]:
    """Loggen: det före de byggda posterna, de byggda, och det under dem (med märkena)."""
    if text.count(START) != 1 or text.count(SLUT) != 1 or text.index(START) > text.index(SLUT):
        raise Fel("docs/ANDRINGAR.md: märkena kring de byggda posterna saknas eller står dubbelt (git checkout filen, bygg om)")
    a, b = text.index(START) + len(START), text.index(SLUT)
    return text[:a], text[a:b].strip(), text[b:]


def body(ps: dict[str, str]) -> str:
    """Posterna under varandra, var och en med sitt filnamn i en kommentar över rubriken: så hittas en post vars rubrik rättats."""
    return "\n\n".join(f"<!-- {n} -->\n{t}" for n, t in ps.items())


def tags(built: str) -> tuple[list[str], list[str]]:
    """Det byggda: filnamnen i kommentarerna, och rubrikerna som ingen kommentar står över (skrivna för hand)."""
    lines = built.splitlines()
    names = [m[1] for x in lines if (m := TAG.match(x))]
    return names, [x for i, x in enumerate(lines) if x.startswith("## ") and not (i and TAG.match(lines[i - 1]))]


def waiting(docs: Path = DOCS) -> list[str]:
    """Posterna som inte är inbyggda än. Fel om det byggda inte är precis vad skriptet skriver ur de andra."""
    ps = posts(docs)
    built = parts((docs / "ANDRINGAR.md").read_text(encoding="utf-8"))[1]
    inside = set(tags(built)[0])
    if built != body({n: t for n, t in ps.items() if n in inside}):
        raise Fel("docs/ANDRINGAR.md: det byggda stämmer inte med filerna i docs/andringar/ (en post skriven för hand, eller en "
                  "ändrad fil): lägg texten i en fil och kör python3 docs/andringar/bygg.py")
    return [n for n in ps if n not in inside]


def build(docs: Path = DOCS) -> bool:
    """Skriver loggen; svarar om den ändrades. En post som bara står i det byggda och inte i en fil kastas aldrig."""
    ps, log = posts(docs), docs / "ANDRINGAR.md"
    text = log.read_text(encoding="utf-8")
    before, built, after = parts(text)
    names, by_hand = tags(built)
    lost = by_hand + [n for n in names if n not in ps]
    if lost:
        raise Fel(f"docs/ANDRINGAR.md: {lost[0]!r} har ingen fil i docs/andringar/: lägg posten i en fil först")
    new = before + "\n\n" + (body(ps) + "\n\n" if ps else "") + after
    if new == text:
        return False
    log.write_text(new, encoding="utf-8")
    return True


def main(argv: list[str]) -> int:
    if argv not in ([], ["--prova"]):
        raise SystemExit(__doc__)
    try:
        if argv:
            names = waiting()
            print("\n".join([f"{len(names)} poster väntar på att byggas in:", *names]) if names else "ändringsloggen är i takt")
        else:
            print("docs/ANDRINGAR.md byggd" if build() else "docs/ANDRINGAR.md var i takt")
    except Fel as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
