"""Kennedys tal till nationen den 22 oktober 1962 klockan 19 i Washington (23.00 UTC, `epok.CRISIS_W`): utdraget som hörs ombord (KT1).

Rösten är Kennedys egen, ur originalinspelningen (`web/tal/`, källan i `web/README.md`), aldrig en konstgjord. Här står
översättningen som radiomannen skriver i loggen; på engelska är det originalets ord (`en/ord_radio.py`, `KENNEDY`), stycke för
stycke. Ändras klippet ändras båda. När det hörs, och för vem: `stations/radio/president.py`.
"""
from __future__ import annotations

CLIP = "kennedy"            # klippets namn hos klienten (`radio/kennedy`)
CLIP_S = 62                 # så länge hörs det i högtalaren (ungefär: ljudet går i verklig tid hos klienten)
SPEECH_S = 18 * 60          # så länge talade han: den som får upp antennen under tiden hör honom direkt
NEWS_S = 24 * 3600          # … och så länge efteråt är det en nyhet som radiomannen berättar av sig själv
MOSCOW_ANSWERS_S = 3600     # Moskva har inte sagt något om karantänen förrän dagen därpå (23 oktober 00.00 UTC)

PARTS = (
    "Under den gångna veckan har otvetydiga bevis fastslagit att en rad baser för offensiva robotar nu är under uppförande "
    "på denna fängslade ö. Syftet med dessa baser kan inte vara något annat än att skapa förmåga till kärnvapenanfall mot "
    "västra halvklotet.",
    "För det första: För att hejda denna offensiva uppbyggnad införs en sträng karantän för all offensiv militär utrustning "
    "under transport till Kuba. Alla fartyg av varje slag, på väg till Kuba från vilken nation eller hamn det vara må, "
    "kommer att tvingas vända om de befinns föra laster av offensiva vapen.",
    "För det tredje: Det skall vara denna nations politik att betrakta varje kärnvapenrobot som avskjuts från Kuba mot "
    "någon nation på västra halvklotet som ett angrepp av Sovjetunionen på Förenta staterna, vilket kräver en fullständig "
    "vedergällning mot Sovjetunionen.",
)
TEXT = "\n".join(PARTS)
