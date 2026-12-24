## 2026-12-24 – Det första uppdraget

- **I spelet:** efter rundturen och manöverprovet (eller ett nej) frågar starpom en gång om ett lugnt första uppdrag: ett ensamt, okänt fartyg sex till
  åtta sjömil bort som staben vill veta mer om. Han går igenom det ett steg i taget (lyssna, första kontakten, ett ben till, närma oss,
  bilden, rapporten), säger varför och föreslår ordern. Under packisen är uppdraget råken. Till slut svarar staben, och starpom säger en sak
  som gick bra och en att göra bättre. `nej` ger ett vanligt uppdrag, och `första uppdraget` startar det när som helst.
- **På riktigt:** fartyget hörs, ses och går vidare som andra, och jagarna finns. Ett larm, jakten, en torped, vapen eller ett örlogsfartyg nära avslutar
  genomgången genast; uppdraget gäller, och ordet tar upp den igen. Kommer faran efter rapporten väntar slutet på lugnet. Aldrig vapen.
- **Också den som spelat förut** får frågan en gång: klienten minns vad som erbjudits.
- **Var:** `sim/forsta.py` (fartyget, stabens svar), `stations/first_mission.py` (starpom), `PassageStation._first_mission`, `HarborOfficer.OFFERS`,
  `ERBJUDANDEN` i `minbat.ts`, engelskan i `sim/en/fras_forsta.py`. Sparformat 8 (en ny station läggs till i äldre världar).
- **Mätt** (`kalibrering/forsta_uppdraget.py`, fyra hav, fred, kris och krig, 8 frön): uppdraget gavs varje gång och löstes i 185 av 192 spel, på
  17–37 min i `tid 1` i fred (median 22–29), råken på 42–95. Botar kan inte visa om en människa förstår starpom: det återstår att se.
- **Efter granskningen:** navigatören föreslår inte botten under uppdraget (i Clyde tappades kontakten så i en tredjedel av spelen). Den som läser
  långsamt har frågan kvar i fem minuter, och stabens vanliga order väntar så länge; starpom hör med staben innan han frågar, och drar tillbaka frågan när
  ett larm kommer. Nej till råken avslutar genomgången. Går fartyget rakt över oss går vi ned under det och fortsätter. Jagas vi efter rapporten får
  kaptenen veta att uppdraget är löst (`first.solved`), och den som varit borta får frågan om att fortsätta (`first.still`).
- **Känt:** i Clyde pejlar jagarna ofta sändaren när rapporten går, så där kan jakten efteråt bli lång. Kravet på 8 sjömil till patrullbåtarna i stället för
  6 hade tagit bort uppdraget i 3 av 24 spel där, och är inte gjort. Scenarierna är oförändrade (fingeravtrycket).
