# Uppdrag: granska de gemensamma uppdragen och signalerna (till utläggning 8, kaptenens beslut 2026-12-24)

Du har inte byggt det här och ska leta fel, inte bekräfta. Grenen är `claude/cool-rubin-nsnlc3` (pull request mot `bygg/varlden` när den öppnats; hämta
grenen på nytt innan du avslutar och pröva det som ändrats). Uppdraget den byggde efter: `docs/historik/uppdrag/samarbetet.md`. Utgångsläget att jämföra med:
`bygg/varlden` (utläggning 7).

**Ändra inget i den grenen.** Skript och eventuella testförslag läggs i en egen gren.

## Pröva
1. **Rummet och servern:** en riktig lokal server (`python -m server --alla-origin`) med två till fyra kaptener, och `sim.net.Room` i snabb takt i alla fyra haven, fred,
   kris och krig. Gemensamma uppdrag med ja+ja, ja+nej, ja+tystnad, ja+medbåt; den ena går, tappar förbindelsen, sänks, byter hav eller tar
   hytten mitt i; målet sänks av någon annan; världen byter skede; servern startar om med uppdraget pågående (sparat och läst).
2. **Skott:** en medbåt eller kapten ska aldrig skjuta på kamratens mål utan egen order, aldrig på varandra av misstag, och en skarp torped aldrig mot
   kamraten i övningen. Pröva med lutande båt, salva, `anfall S-x`, sent ja, och övningstorpeder kvar när övningen är slut.
3. **Kunskapen:** kamratens läge är stabens ord. Ingen text, vy, signal eller lampa får avslöja sant läge, sanningens id:n eller en annan spelares nyckel.
4. **Signalerna och lampan:** varje signal i varje rum, felstavade order, tätt upprepade, till en båt som är borta, sänkt eller medbåt. Ett undantag i
   klockan stänger havet för alla: leta särskilt efter det.
5. **Råden:** förlusterna, råden per timme och tiden under jakt mot utgångsläget på nya frön (minst 48 speltimmar per sida, inte byggarens frön), och
   provköraren (`kalibrering/skytt.py haven`).
6. **Klienten:** knapparna i radiohytten och på kontakterna på dator (1440×900) och telefon, i Chromium och om det går Firefox och WebKit. Titta på bilderna.
7. **Sparfilerna:** `kalibrering/sparprov.py` från main, med och utan `--egen`.

## Svaret
En rapport som `docs/granskning/samarbetet.md` i din egen gren, med en pull request mot `bygg/varlden` som inte ska slås ihop: varje fynd med
allvar (stor, liten), vad som händer för spelaren, exakt hur det återskapas (frö, order, klockslag), orsak med fil och rad, och förslag på rättelse. Skriv
också vad som höll och vad som inte är provat. Skriv in stora fynd så fort de är bekräftade och pusha, så att byggaren kan läsa dem.

## Ramar
Läs `CLAUDE.md` först. Pusha bara din egen gren (`matning/*` för mätningar, högst en i taget; hela sviten behöver du inte köra). Aldrig main eller
`bygg/varlden`, inga hopslagningar, inga raderade grenar. Servern hos Hetzner rörs aldrig. Inga frågor till kaptenen.
