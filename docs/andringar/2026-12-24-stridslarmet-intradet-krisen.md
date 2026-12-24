## 2026-12-24 – Stridslarmet, inträdet och krisen: rättelser inför utläggning 7

- **Minuterna är ett spann:** "Jagare S-4 på väg mot oss, 6 till 13 minuter (god lösning)", ur osäkerheten i avstånd, fart och kurs. På en osäker lösning
  sägs inga minuter: "kanske här inom några minuter (osäker lösning)". Larmen kommer lika tidigt.
- **Ubåtar:** "fientlig" heter bara en säkert klassad, utländsk ubåt i krig. Annars "okänd ubåt", och "Den kan vara en av våra" när staben meddelat en
  egen båt. Övningsduellen larmar inte för båten ni övar mot. En säkert fientlig ubåt som hållits i tre minuter ger beredskap också på en dålig lösning.
- **Revun:** får de kontakt eller skjuter blåses den också efter ett larm ur plottet eller i skjutläget, om det inte är mindre än fem minuter sedan. Aldrig
  på ett gammalt tecken, och aldrig mot vårt eget fartyg i övningen. Flygets och vårt eget anfalls beredskap tystar inte jagarens. Är ni i en
  annan avdelning kallar vakthavande er också för beredskapen.
- **Gå in i världen:** en ny kapten tar aldrig en frånvarandes båt medan ett annat av haven har en ledig plats, och svarar ett hav inte i tid får ni
  aldrig en båt till i ett annat. På telefonen heter knappen "Visa haven" och "Dölj haven".
- **Slutet:** startade servern om medan ni läste slutet får ni beskedet när ni går in, inte tyst en ny båt. Har ni läst det klart kommer det inte igen,
  också om förbindelsen dog. Var ni ombord står det inte "medan ni var borta". Facit säger bara ett avstånd som översikten visade.
- **Var:** `stations/alert.py`, `knowledge.foreign_submarine`, `Scenario.drill`, `PlotTeam.shown`, `server/intradet.py` (`TAKES`), `Area._boat_for`, `NoAnswer`,
  `Area._end_aboard`, `Areas.unread`.
- **Mätt:** nya frön, 260 h: 0,48 ⇒ 0,57 stridslarm/h (målet högst 0,7), 0 av 75 sjunkbomber utan larm före, det första larmet kom
  högst 2 s senare. Beredskap före 10 av 16 torpeder i `duell-kort` (förut 0). Sanningen låg inom minuternas spann i 14 av 23. `kalibrering/README.md`.
