# Uppdrag: en tydligare översikt (GR1; kaptenen: "Ja, bygg så", 2026-12-24, efter en skiss)

Bara webbklienten på datorn. Telefonens vy, `ui/`, ordern, kunskapen och instrumentens utseende ändras inte. Till utläggning 10.

**Mål:** kontakterna är spelets viktigaste tabell. Med fem kontakter på 1600 × 1000 ska alla fem synas (i dag tre, den tredje avklippt).

1. **Mitten i tre spalter:** sjökortet, kontakterna (ungefär dubbelt så breda som i dag), djupprofilen. Tabellen har bäring, drift, avstånd, kurs och fart, lösning; en rad per
   kontakt när det ryms, antalet i rubriken. Knapparna på en vald kontakt finns kvar.
2. **Under kontakterna:** uppdraget (med tid och samband), sedan systemens varningar. Finns inget att varna för tar de ingen plats. Inget av det systemspalten säger i dag får försvinna.
3. **Bort från översikten:** den stora kompassen och djuplistan till höger. Kurs och djup står kvar i huvudraden, instrumenten och djupprofilen. Det bara de visade (till exempel bäringarna till
   kontakterna på kompassen, periskopdjup och krossdjup) ska finnas på ett ställe till: säg i pull requesten eller svaret var.
4. **Lilla sjökortet:** bara kontaktens namn ("S-3"); kvalitet och fart står i tabellen. Etiketter får inte ligga på varandra.
5. **Stora sjökortet:** ett vrak har ett namn, inte två. Teckenförklaringen är dold och visas med en tangent eller ett klick, med en kort rad som säger hur; valet minns webbläsaren.
6. **Natten:** de svagaste texterna i rött ljus får kontrast minst 4,5:1 mot sin bakgrund (mät), utan att det slutar vara rött.
7. **Kvar som det är:** båtremsan, instrumenten med knapparna, vattenfallet, loggen, de ryska orden, dagens färger.

**Smala och låga fönster:** prova 900, 1100, 1280, 1400, 1600 och 1920 breda och 700–1200 höga, båda språken. Inget får klippas mitt i en rad eller ge vågrät rullning.
**Klart:** `npm run check`, berörda e2e i Chromium, bildjämförelsen förnyad efter att bilderna granskats en och en (darwin och linux), engelska för nya ord, `docs/system/vyer.md`, loggpost, skärmbilden i README.
