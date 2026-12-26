# Uppdrag: "Första kontakten", ett första uppdrag för nya kaptener (FU1–FU2)

Kaptenen, 2026-12-24: "lägg första uppdraget i kön. molnsession behövs inte". Byggs lokalt, efter utläggning 9.

Rundturen och manöverprovet visar båten och hur man styr. Det här lär ut spelet: höra, förstå, närma sig, rapportera.

## FU1. Uppdraget och stegen
- Staben ger en ny kapten ett verkligt men lugnt uppdrag när rundturen och manöverprovet är klara eller avböjda: ett ensamt handelsfartyg
  ungefär 6–8 sjömil bort, "ta reda på vad det är och rapportera". `nej` ger ett vanligt uppdrag.
- Sex steg, omkring 20–25 min i `tid 1`: lyssna (sakta in), första kontakten (bäringen säger riktning, inte avstånd), ett ben till
  (lösningen blir bättre), närma oss, periskopdjup och bild, rapporten till staben.
- I varje steg säger starpom en mening om varför och föreslår ordern (`suggest`, `Level.LEARN`). Stegen bockas av ur egna instrument och
  kunskapen, aldrig ur sanningen. Mönstret: `stations/maneuver_trial.py`. Uppdraget: `följ` och `frakt` i `sim/uppdrag.py`.
- Under Barents is: råken (`råken`, 9.5) i stället för ett handelsfartyg.
- Slutet: staben svarar, starpom säger en rad om vad som gick bra och en om vad som gick att göra bättre, ur det som hänt.

## FU2. Reglerna runt
- Allt är på riktigt: fartyget hörs och räknas ut som vanligt. Går det fel får kaptenen försöka igen.
- Fara går före: larm, jakt eller torped avslutar undervisningen genast (som `trouble` i manöverprovet).
- Aldrig vapen. Inga nya vyer. Ett nytt ord: `första uppdraget`, som startar det igen.
- En gång per spelare: klienten minns, som `erbjud` i dag. Medbåtarna får det aldrig.
- Fungerar i alla hav, lägen (också krig) och med en andra kapten i havet; målet delas inte med någon annans uppdrag (`busy_places`).
- Första radiogrammet kommer tidigast `ORDERS_S` efter inträdet.
- Båda språken, dator och telefon.

## Klart
Tester över flera frön och alla hav, en bot som klarar uppdraget och en som bara svarar ja, tiden mätt, `docs/system/scenarier.md`, README på båda
språken, loggpost som fil. Skriv vad botarna inte kan visa: om en människa förstår.
