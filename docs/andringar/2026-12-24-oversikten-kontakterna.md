## 2026-12-24 – Översikten: kontakterna får bredden, och natten går att läsa

- **I spel** (webbklienten på datorn): mitten har tre spalter, sjökortet, kontakterna och djupprofilen. Kontakterna är ungefär dubbelt så
  breda och har en rad var; med sju kontakter i `konvoj-kort` syns alla i 1600×1000, förut tre. Antalet står i rubriken. Ryms inte alla
  klipps listan mellan två rader, också när den rullas, och rubriken säger hur många som är kvar. Under kontakterna står uppdraget med tiden och sambandet, och
  bredvid systemens varningar, som inte tar någon plats när allt är normalt. Vid många skador står all fara först i en lista, före
  kontakt fyra och fem, med antalet som inte syns i rubriken. Ett fönster lägre än 930 bildpunkter har två spalter; ett förslag från
  besättningen byter aldrig layouten.
- **Borta:** den stora kompassen och djuplistan bredvid loggen. Bäringarna till kontakterna står i tabellen och över vattenfallet,
  periskopdjupet, isen och ekolodet i en rad under djupprofilen, prov- och krossdjupet i profilen eller i raden.
- **Sjökorten:** det lilla skriver bara kontaktens namn, och namnen ligger inte på varandra. I det stora har ett vrak ett namn, och
  teckenförklaringen är dold tills kaptenen trycker `?` eller klickar på raden under kortet; valet minns webbläsaren.
- **Natten:** de svagaste texterna i rött ljus var 2,6–4,3:1 mot sin bakgrund och är nu minst 4,5:1, fortfarande röda. Telefonen är som förut.
- **Var:** `web/client/src/vyer/oversikt.ts` (`anpassa`, `sambandet`), `helarader.ts` (`fordela`, `Rullista`), `systemtavla.ts`, `djup.ts` (`Djuprad`), `kortritning.ts`, `sjokort.ts`,
  `stil.css`. Prövat i 900–1920 × 700–1200 på båda språken: ingen vågrät rullning och ingen rad klippt.
