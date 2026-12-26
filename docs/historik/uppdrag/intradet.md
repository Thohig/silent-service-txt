# Uppdrag: "Gå in i världen", ett enda val på startmenyn (IN1; kaptenen: ja, 2026-12-23), efter spelarnas text och båtflytten (SP1–SP3)

I dag (H2): menyn visar spelarens båt överst om det finns en, sedan de fyra haven (`web/client/src/meny.ts`, `server/omrade.py` `Areas.status`,
`/k114/omraden`); en ny spelare får Karibien markerat men måste själv förstå skillnaden mellan haven.

- **Raderna:** har spelaren en båt ute är "Fortsätt i …" överst, som i dag. Annars "Gå in i världen". Under den "Välj hav själv", som öppnar dagens fyra
  hav och världskartan. Under det första valet står havet och skälet: "Staben behöver er i Karibien. Två kaptener är där."
- **Reglerna, i ordning** (konstanterna är gissningar, samla dem på ett ställe):
  1. aldrig ett hav som är fullt, slutar, spelar klart en gammal värld eller är stängt för spelaren efter ett slut (SF1, `docs/historik/uppdrag/slutet.md`);
  2. den som aldrig haft en båt börjar i Karibien, och aldrig i Barents under isen första gången (är Karibien fullt: Norska havet eller Clyde);
  3. helst där det redan finns kaptener, men högst tre (takten i havet är den lägsta bland kaptenerna); medbåtar räknas inte som kaptener;
  4. inte samma hav som sist, om två är lika bra;
  5. annars havet där staben har flest uppdrag att ge.
- **Servern avgör vid inträdet**, inte menyn: menyn visar ett förslag. Har havet hunnit bli fullt ges det näst bästa, och spelaren får veta varför.
  Regeln om en båt per spelare i hela världen gäller. Är alla hav fulla säger menyn det och när nästa plats blir ledig (SP3).
- **Ordern vid inträdet** säger varför båten är i havet. Skälet får bara bygga på det menyn redan visar öppet: aldrig vem en kapten är eller var någon är.
- Ingen ny uppgift om spelaren: "aldrig haft en båt" och "hav sist" ur det klienten eller nyckelns post redan har.
- Dator och mobil, servern nere, tangentbord och tryck. Tester för varje regel, två som går in samtidigt om sista platsen, nya referensbilder,
  README på båda språken, `docs/system/granssnitt.md`. Texterna på engelska med E6. Klienten utan workern ska rymmas under 1 MB.
