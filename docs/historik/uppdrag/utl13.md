# Uppdrag: utläggning 13, småsaker för spelarna, hytten, minnet och havets ljud (UT1–UT4; kaptenen: ja, 2026-12-25)

Byggs efter utläggning 12, ur dess version. Läs `CLAUDE.md` och systemets fil i `docs/system/` före varje del. Eget ja till utläggningen krävs.

## UT1. Småsaker för spelarna
1. **Lokal tid.** Serverns texter till spelaren har klockslag i UTC (`server/app.py`: spärrad till, det öppnar för er, åter tidigast). Skicka tidpunkten och låt
   klienten skriva den i webbläsarens tid, på båda språken; en äldre klient ska få texten som förut. Världens egen tid (oktober 1962) rörs inte.
2. **Takten.** Säger inget kaptenen varför havet går fortare än han bett om (`Room._judge`, `Seat.lifted`: den som ensam hållit havet nere räknas som `HOLD_FLOOR`), säg det
   en gång på platsraden eller i loggen, utan att peka ut någon annan spelare. Är det redan sagt någonstans: skriv var, och gör inget.
3. **`staben ja` och `staben nej` finns redan** i omplaceringen och de gemensamma uppdragen. Inget att bygga: stryk frågan ur `docs/TODO.md`.

## UT2. Kaptenen i hytten är inte borta
`IDLE_LEAVE_S` (20 min, `server/omrade.py` `_idle`) tar också den som gått till hytten och lämnat starpom befälet, och då kan telefonen inte väcka honom.
Undanta den som är i hytten. Den får inte hålla en plats för evigt: med full lobby, eller efter en rimlig längsta tid (föreslå, mät inte), gäller regeln som förut, och
starpom har befälet hela tiden. Han håller inte takten (`IDLE_SCALE_S` gäller). Reglerna om övergivna båtar och omplaceringen prövas med en kapten i hytten.

## UT3. Mindre minne på servern
Listan säger ~400–440 MB i Clyde med åtta kaptener mot ~160 i Karibien, för att sjökortets fasta delar är egna objekt per båt. Siffran är gammal (7.10), och klienten har
sedan dess kortets fasta delar ur en fil (`sim/chartfile.py`): **mät först** i alla sju haven på dagens version, och bygg bara om det fortfarande är så. Då: delade,
oföränderliga delar mellan båtarna i samma hav. Vyerna får inte ändras (fingeravtrycket och fixturerna lika), sparfilerna ska gå att läsa. Servergränserna rörs inte.

## UT4. Havets ljud och skikt
1. **Djurljud:** valar och knäppande räkor vid gryning och skymning nära bankerna: en svag kontakt som sonar lyssnar på och klassar bort. Den är sanning i `World` med ett
   läge, hörs bara genom `sim/sonar.py`, och kvaliteten härleds. Den får aldrig ge stridslarm, anfallsråd eller en rapport till staben, och får inte bli tjat: högst någon
   gång på en patrull. I klienten: ett eget ljud, utan musik.
2. **Skiktet över dygnet:** språngskiktets djup stiger på eftermiddagen och sjunker på natten, långsamt och olika per hav (inget i packisen). Sonar säger när det flyttat
   sig så att vårt djup hamnat på fel sida, och föreslår nytt djup enligt *Rådens ordning*. Högst en ny order, helst ingen.
3. **Stjärnfix i skymningen finns redan** (`navigation/fixes.py`): stryk idén ur `docs/IDEER.md`, bygg inget.

Skiktet ändrar akustiken och kan ändra svårigheten: mät före och efter på samma frön (`kontroll`, provköraren, förluster, tid som jagad). Blir det tydligt svårare eller
lättare: sänk ändringen, eller fråga kaptenen. Inga nya vyer.

## UT5. Arbetslistan
Gå igenom *Beslut som väntar på kaptenen* i `docs/TODO.md` och stryk det som är beslutat, byggt eller inaktuellt, med belägg för varje rad. Kvar står bara riktiga frågor.
Kaptenen har inte beslutat om inloggning, helikopterns torped och provserver: rekommendationen är att vänta, bygg dem inte.

## Klart
Varje del egen commit med tester som faller på koden före, granskad av någon annan. Svenska och engelska, telefonen, sparfiler från utläggning 12, hela sviten grön.

## UT6. Fler anfallsuppdrag i krig (kaptenen: ja, 2026-12-25)
Staben beordrar anfall bara i krig (`sim/uppdrag.py` `_pick`). En liten mätning (ja-boten, 16 krig, 144 speltimmar, 43 uppdrag) gav två: Karibien ett på 36 h, Norska havet
ett på 41 h, Clyde inget på 19 h, Barents inget på 48 h.
- **Mål:** ungefär vart fjärde uppdrag i krig i Karibien och Norska havet ett anfall, för en båt som är framme och har torpeder kvar. Ordern vid inträdet är fortfarande aldrig ett
  anfall, och aldrig två anfall i rad om det går. Clyde och Barents: bara om det finns ett rimligt mål i havet; skapa inget som bryter mot havets regler (packisen, sunden).
- **Oförändrat:** inget anfall i fred eller kris, aldrig samma mål åt två båtar utom i gemensamma uppdrag, medbåtarna tar inte äran, `begär uppdrag anfall`, vapenavfyring föreslås
  aldrig som ja-order, scenarierna utanför världen (fingeravtrycket). Gamla sparfiler läses.
- **Mät** före och efter på samma frön med ja-boten, verktygsboten och starpom i befälet: andelen anfall, utförda, förluster, tid som jagad, luckor. Förlusterna i krig får inte
  stiga tydligt; gör de det, färre anfall eller lättare eskort, och redovisa siffrorna så att kaptenen kan välja.
- **Kalendern (byggt 2026-12-26, utredningens förslag 1):** inget anfall ur kalendern när staben inte vet var båten är på `OWN_KNOWN_NM` när, inget anfall på ett mål ur vår egen
  rapport som redan gått ifrån oss, och en gammal order i kön prövas när den hörs. Strukna inom 10 min från att ordern hördes: 3 av 15 ⇒ 0 av 13 (verktygsboten, frön 1–12, två hav);
  andelen anfall 20 ⇒ 18 %. Kvar: råden som bryter anfallet före skottet och sonarens larm om pingtakten (förslag 2 och 3), och en skjutande bot i Actions.

## UT7. Kriget kan bryta ut av händelser som ingen spelare styr (kaptenen, 2026-12-25)
Kaptenens ord: "krig bör också utlösas av icke-spelarstyrda händelser ofta, spelarna får reda på det via radion". Det ändrar E3 (kriget kom bara av spelarna, `sim/epok.py`,
`sim/krisdagar.py`, `server/varldslaget.py`). Spelarnas egna händelser kan fortfarande tippa läget, tidigare, med samma regel som förut.
- **Hur ofta:** ungefär 60 % av världarna går till krig av sig själva under krisen; resten löses den 28 oktober som i dag. Fördelningen är en konstant på ett ställe, lätt att
  ändra: omkring den 24 (karantänlinjen) 15 %, den 25 10 %, den 26 10 %, den 27 (den svarta lördagen) 25 %. Klockslaget varierar några timmar inom dagen.
- **Vem som avgör:** lobbyn, för alla hav på en gång, lottat ur världens nummer med en egen seedad ström, så att utfallet är bestämt från början och samma efter omstart, backning
  och inläsning. Ett ensamt hav utan lobby (testerna, `snabbvarld.py`) använder samma funktion. Medbåtar och spelare påverkar inte lottningen. Världen som går på servern nu
  ska följa med utan omstart: `EPOCH` höjs inte, sparfiler läses.
- **Händelserna** växer ur krisens dagar, inte ur tomma intet: vid karantänlinjen, i luften över Kuba, mellan flottorna på Atlanten. De är spelets påhitt och sägs så: inga namngivna
  verkliga personer får göra eller säga något de inte gjorde. Ingen spelares båt pekas ut.
- **Radion berättar.** Före: Radio Moskva och staben låter läget hårdna några timmar i förväg i de världar där det blir krig, men också ibland där det inte blir det, så att varningen
  inte avslöjar utfallet. Vid utbrottet: stabens telegram på långvåg (når båten på antenndjup med flytkabeln), sedan Radio Moskva. Besättningen vet inget förrän båten hört det
  (sanning och kunskap isär); den som ligger djupt får veta det nästa sambandstid, och staben sänder om. Telegrammet säger varför, och att vapnen är fria. Menyn visar läget som i dag.
  Nya sändningar har text på ryska, svenska och engelska; rösten spelas in senare på Macen (`web/spela_in_radio.py`), tills dess bara text.
- **Slutrapporten** säger varför kriget kom, också när ingen spelare tippade det. Världens slut (en vecka efter utbrottet) och `avtal` fungerar som förut.
- **Kanter:** utbrottet när ett hav ligger efter eller är stängt, när en båt är på väg mellan två hav, i passen, mitt i övningsduellen, ett gemensamt uppdrag eller vilan, samma
  minut som spelarna tippar läget, och strax före överenskommelsen.
- **Mät** 1 000 världar utan spel (andelen krig och dagen), och ett par genomspelningar över utbrottet i alla fyra haven: vad kaptenen hör, i vilken ordning och hur sent.

## UT8. Tre frågor ur molnets SM4 (kaptenen: ja till alla tre, 2026-12-25)
Var del står för sig. Klarar en del inte sitt krav lämnas den som den är, och siffrorna redovisas för kaptenen.
1. **Radion i råken** (Barents, packisen): radion säger "djup 100" och vill fem minuter senare stoppa i samma råk. Förslaget ska titta på klockan: är det mindre än 15 min till
   nästa sambandstid föreslår radion att vi stannar i öppningen, annars att vi går ned. Faror går före som i dag (rådens ordning). En fast väntan på tio minuter är prövad och
   ska inte in: vändorna 27 ⇒ 11, men missade sambandstider 38 ⇒ 54. **Krav:** färre vändor på samma 72 spel, inte fler missade sambandstider än 38, inte fler förlorade.
2. **Inträdet i Clyde i krig:** gränsen 5 nm (`start_clear_nm`) ska alltid hålla. I hav som gått några timmar med flera båtar blir det i dag ibland mindre (närmast 3,5 nm).
   Finns ingen plats som uppfyller kravet flyttas inträdet eller patrullbåten, aldrig inom synhåll för en annan spelare och aldrig så att någon märker flytten. Gränsen höjs inte.
   **Krav:** 0 inträden under 5 nm av minst 180 i begagnade hav, och de andra haven oförändrade.
3. **Sambandet i duellen:** har plottet snart målet föreslår besättningen att det vanliga sambandet väntar, högst 15 min, och säger varför. Kaptenen kan alltid gå upp ändå. Staben
   ska inte anmärka på ett samband som väntat av det skälet och sedan hållits. **Krav:** fler rapporterade än 40 av 87 när sambandet kommer först, inte fler förlorade; missade
   sambandstider redovisas.
Del 1 och 3 rör radion och råden och byggs när molnets råd är inne i samlingsgrenen. Del 2 kan byggas genast.

## UT9. Staben väljer havet, inte spelaren (kaptenen, 2026-12-25)
Kaptenens ord: "jag tycker inte spelare ska få välja vilket hav de går in i. staben placerar dem i lämpligt hav". Ändrar IN1 (`docs/historik/uppdrag/intradet.md`, `server/intradet.py`).
- **Menyn:** raden "Välj hav själv" och de fyra havsraderna går bort, på dator och mobil, med tangentbord och tryck. Kvar: "Fortsätt i …" för den som har en båt ute,
  annars "Gå in i världen" med havet och skälet, som i dag. Världskartan får en egen rad och är bara till att titta på. Texter som ber spelaren välja hav (efter förlust, stängt hav,
  omplacering, hamnen, fullt) skrivs om: staben ger en ny båt. Engelskan med.
- **Servern avgör:** en ny båt hamnar där staben säger, också om klienten ber om ett visst hav. En äldre klient som ber om ett hav ska komma in dit staben placerar den och få veta
  varför, inte mötas av ett fel. Den som har en båt ute kommer alltid till sin båt. Verktyg och prov (`web/prov`, botarna, e2e, sparprov, provet efter utläggningen) som behöver ett
  bestämt hav får det genom en väg som inte är öppen för spelare på den riktiga servern; hitta alla som gör så, och låt inget av dem sluta fungera vid en utläggning.
- **Lämpligt hav:** reglerna i `server/intradet.py` gäller (aldrig fullt, stängt eller slutande; ny spelare i Karibien; helst där det finns kaptener, högst tre; inte samma som sist).
  Nu är de enda vägen in, så räkna på dem: med en ensam spelare som går in 20 gånger, och med 2, 5 och 12 spelare, ska alla fyra haven komma i fråga över tid (Barents aldrig första
  gången), och ingen ska hamna i samma hav gång på gång när ett annat är lika bra. Justera så lite som behövs, och redovisa fördelningen före och efter.
- **Oförändrat:** överfarterna och passen, omplaceringen, stängda hav efter ett slut, platserna, samma båt efter en omladdning. Ingen ny uppgift om spelaren sparas.
- README på båda språken, `docs/SERVER.md`, `docs/system/varlden.md` och `granssnitt.md` i takt. Nya referensbilder av menyn, granskade.

## UT10. Fyra frågor ur granskningarna (kaptenen: ja till alla fyra, 2026-12-25)
1. **Menyn döljer kriget** för den som har en båt ute, tills båten själv hört om det (radion). Den som inte har en båt ser det genast. Menyn och `/k114/omraden` vet inte vem som frågar:
   klienten avgör på det den redan vet, och säger inget som avslöjar att något döljs. Gäller också den som vilar eller har starpom i befälet, världskartan, skälen till havet och engelskan.
2. **Kriget når båten på djupet:** har någon skjutit skarpt på oss, eller har vi missat sambandstider under krisen, och faran är över, föreslår radion antenndjup för att lyssna, och säger
   varför. Aldrig under jakt, aldrig mot rådens ordning, inget tjat. **Krav:** färre än 4 av 12 båtar okunniga tre timmar efter utbrottet på samma frön, inte fler förlorade.
3. **Rapporten efter jakten** väntar tills det varit lugnt i tio minuter (`SIGN_REPORT_S`, i dag 3 min). Bråttom-rapporter som staben begärt med frist följer fristen. **Krav:** inte fler
   förlorade och mindre tid som jagad; blir tydligt färre rapporter av utan att båten blir säkrare lämnas det som det är, med siffrorna.
4. **Svansen:** närmar sig en jagare medan uppdraget håller båten över skiktet säger sonar eller vakthavande det, en gång per jagare, och vad det kostar att gå ned. Inget nytt råd om vapen.
Bygg 1 när UT7 och UT9 är hopslagna, 2–4 när UT8 del 1 och 3 är klara (samma filer).

## MU. Musiken (kaptenen: ja, 2026-12-25; flyttad hit från utläggning 14)
1. **Suliko (SU1)** på Radio Moskva, i startmenyn och radiohytten: spelets egen instrumentala version, långsam (70 slag i minuten), i D-dur, utan brus, med ordlös manskör. Aldrig under
   jakt, larm, krig eller Kennedys tal. Ingen annans inspelning eller arrangemang.
2. ~~Körstycket i startmenyn (MM1)~~: byggt och avböjt av kaptenen efter lyssning 2026-12-25; dagens menymusik är kvar.
**Kaptenen lyssnar på och godkänner klippet** före utläggningen. Är det inte godkänt i tid går utläggning 13 utan det.

## UT11. Tre små ändringar (kaptenen: ja, alla tre, 2026-12-25)
1. **Menyn när kriget döljs** (UT10 del 1): den som har en båt ute, och vars radio inte berättat om kriget, ser bara datumet på raden om världen. Det gäller också efter
   den 28 oktober och i en värld med avtal: raden får inte genom det den utelämnar eller säger avslöja att det är krig.
2. **Tappat nät i hytten:** har starpom redan befälet när kaptenen i hytten tappar nätet väntar havet inte in honom (120 s) för de andra. Han kommer tillbaka till sin båt som förut.
3. **"Kaptenen borta, vi väntar"** visas också i telefonens vy medan havet väntar in den som försvann, på svenska och engelska.
