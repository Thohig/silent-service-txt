# Uppdrag: vad rapporterna leder till (RA1–RA5)

Kaptenen, 2026-12-24: "rapporter: köa 1, 2, 3, 4 och 6 lokalt". Byggs lokalt efter första uppdraget (FU1–FU2). Anseendet (förslagets nummer 5)
valdes inte: bygg det inte.

Målet: en bra rapport ska märkas inom en timme i spelet. Staben vet bara det som sänts. Är rapporten fel blir följden också fel.

- **RA1. En annan båt skickas.** Konvoj eller viktigt fartyg med kurs och fart: staben ger en ledig kamrat eller medbåt uppgiften att följa
  eller anfalla, och den som rapporterade får veta det, och hur det gick. Bygger på de gemensamma uppdragen (KM2, `uppdrag/samarbetet.md`).
- **RA2. Följdfrågan.** Något ovanligt men osäkert: staben ber om bekräftelse av en kontakt, och svaret styr nästa uppgift.
- **RA3. Lägesbilden.** Flera båtars rapporter om samma område blir en sammanfattning, på allas sjökort, som bleknar med tiden.
- **RA4. Krisen påverkas.** Bilder och bevis lugnar eller skärper läget lite, och Radio Moskva kan nämna det. Aldrig ett skifte av läget på en
  enda rapport, och kriget tippas fortfarande bara av det spelarna gör (`tips`). Radio Moskva är inspelad: nya sändningar kräver
  `web/spela_in_radio.py` på Macen; välj helst bland dem som finns.
- **RA5. Fienden reagerar** (förslagets nummer 6). Långa eller täta sändningar från samma plats: jagarna söker där, tydligare och längre än i dag.
  Besättningen varnar före och säger efteråt varför de kom. Den som sänder kort och flyttar sig ska märka litet.

## Regler
- Högst en följd per rapport, så att radion inte svämmar över. Ingen kapten tas från ett uppdrag han har.
- Staben säger aldrig mer om fienden än någon har rapporterat. Inga id:n, inget om var en kamrat är utöver det KM1 tillåter.
- Fungerar för en ensam kapten (medbåtarna), med flera, och mellan kaptener som kommer och går. Inga nya vyer, högst en ny order.
- Scenarierna är oförändrade (fingeravtrycket).

## Mätning
RA4 och RA5 ändrar balansen: `varld.py takt`, krisens tid till krig, och förlusterna, före och efter, flera frön i alla hav. Tippar kriget
oftare eller stiger förlusterna tydligt: dämpa innan det slås ihop, och skriv siffrorna i `kalibrering/README.md`.

## Klart
En commit per steg med tester, båda språken, dator och telefon, `docs/system/besattning.md` och `scenarier.md`, loggpost som fil, och granskning av någon
som inte byggt det.
