# K-114 – en ubåtssimulator i realtid, 1962

Du är kapten på en sovjetisk atomubåt. Du för befäl med skrivna order, med sjökort,
sonar och periskop, och besättningen rapporterar. Fienden syns aldrig direkt, bara genom sonaroperatörens bäringar
och plottlagets målrörelseanalys.

Vad som ändrats och när: `docs/ANDRINGAR.md`. Orderraden förstår också engelska (`course 090`); guiden på engelska är `docs/PLAYING.md`.

## Spela

**https://thohig.github.io/silent-service-txt/**

Spelet körs direkt i webbläsaren, utan installation, på en dator (Chrome, Edge, Safari eller Firefox, på macOS, Windows eller
Linux) eller på en telefon. Sidan med menyn är mindre än 1 MB. Världen går på spelets server. Ett av de äldre
uppdragen hämtar ungefär 9 MB till (Python och numpy, som räknar i webbläsaren), sedan ligger det i webbläsarens cache.

- **Ljud:** på från början: musik, bakgrundsljud och besättningens tal. Webbläsaren släpper fram ljudet
  först efter en tangent eller ett klick. Ordern `ljud` (eller Inställningar i huvudmenyn) slår av och på. Besättningen talar svenska
  med webbläsarens röst. Allt läses inte upp: `tal lugnt` (standard: larm, förslag och svar på era order),
  `tal viktigt`, `tal allt`, `tal larm` och `tal av` väljer hur mycket; loggboken har alltid allt.
- **Tangenter:** `Tab` förstorar nästa panel, `Esc` går till centralen, pilarna går i båten när orderraden är tom, och `ctrl+l` slår av och på ljudet. Under ett uppdrag frågar
  sidan innan fliken stängs.
- **Skärm:** texten följer webbläsarens förstoring (`ctrl` eller `cmd` med `+`/`-`/`0`).
- **På telefonen:** samma sida och samma spel, i en egen vy med flikar längst ned: Läget (loggen och skrivna order), Centralen (sonarn, periskopet, ubåten, avdelningarna och världskartan), Styr,
  Karta, Kontakter och Hytten. Kurs, fart, djup och befäl står alltid överst, och besättningens frågor med Ja och Nej syns
  under alla flikar. Dra visaren på gyrot eller djupmätaren och tryck Ge order. Sjökortet dras med ett finger och förstoras med
  två. Eld, salva, kärnladdning och nödblåsning skrivs alltid. Släcks skärmen eller byter ni app tar starpom befälet i havet på
  servern; när ni kommer tillbaka är ni ombord igen, och `jag har befälet` tar tillbaka det. I utsikten vrider ni periskopet genom att dra i bilden, och
  i sonarn drar ni en bäring och får veta vem som hörs där. Fliken Hytten är kaptenens skrivbord.
- **Direkt till ett scenario:** lägg till `?scenario=kuba-kort` i adressen, och `&seed=4` för ett
  reproducerbart frö. Scenarierna: kuba, kuba-kort, jagad, jagad-kort, sundet, sundet-in, sundet-ut,
  clyde, clyde-in, konvoj, konvoj-kort, konvoj-mot, arktis, arktis-kort, duell, duell-kort, duell-torped,
  svansen-kort, krig, krig-kort, ovning, ovning-kort, provtur, karibien. Utan `scenario` börjar spelet i huvudmenyn.

Första gången visar spelet en kort inledning om oktober 1962. Huvudmenyn börjar sedan med **Gå in i världen**; har du
en båt ute står den överst i stället (`Fortsätt i …`). Sist står inställningar (ljud och volymer, tal, uppläsning, slumpfrö), en lista över alla order och ryska
ord, inledningen igen och färgerna (ljusa eller mörka). Med ljudet på spelar
menyn egen musik, hamnen i Poljarnyj och ibland Radio Moskva; fjärrskrivaren längst ned skriver flottans meddelanden
fram mot den 28 oktober.

### Världen

Allt spel sker på spelets server. Välj **Gå in i världen** i menyn, så är du ombord direkt i en ny båt. Staben väljer alltid havet: helst där
det redan finns några kaptener, första gången i Karibien, och annars i tur och ordning, så att du får se alla fyra. Menyn säger vilket hav och
varför, och skälet står i ordern. Hinner havet bli fullt får du det näst bästa och får veta det. **Världskartan** i menyn visar haven och
våra båtar, bara till att titta på:

- **Karibien**: kvadraterna norr om Kuba. Amerikanska flottan, karantänen, sedan blockaden, konvojer och jakten.
- **Firth of Clyde**: Skottlands västkust. Polarisbåtarna går ut, och du lyssnar och rapporterar.
- **Barents hav – under isen**: Nord-3 under packisen, med amerikanska atomubåtar.
- **Norska havet**: NATO:s styrkor mot Nordnorge, konvojer när kriget kommer, och jaktubåtar akterut.

**Segla ihop med en kamrat:** har du en båt ute väljer du **Bjud in en kamrat**, i menyn eller ombord, och får en kod på sex tecken och en länk. Den gäller en
person i 30 minuter och går att dra tillbaka. Din kamrat öppnar länken eller väljer **Jag har en kod**, får en båt ungefär 8–15 sjömil från din, och staben ger er
uppdrag ihop. Den som redan har en båt behåller den: är den i ett annat hav ger staben order om överfart. Ombord talar ni med de färdiga signalerna. Tiden i
havet är gemensam, som för alla kaptener där.

Haven hör ihop: samma läge i alla fyra. Världen börjar den 21 oktober 1962 i fred. Karantänen kommer den 22, och sedan
följer krisen de verkliga dagarna. Den börjar med Kennedys tal, i hans egen röst om antennen är uppe. Varje dag därefter har ett
telegram från staben och en nyhet på Radio Moskva, och den 27 söker fienden med allt.
Den 28 är krisen löst och alla kallas hem, om det inte har blivit krig före dess. I ungefär sex världar av tio bryter kriget ut av en händelse
som ingen kapten styr, vid karantänlinjen, på Atlanten eller över Kuba. Ni får veta det på radion: den som har antennen eller flytkabeln uppe
genast, den som ligger djupt vid nästa sambandstid. Läget hårdnar i radion några timmar före, men ibland också när det inte blir krig.
Har du en båt ute säger menyn inget om kriget förrän båten har hört om det och du har varit ombord.
Kaptenerna kan också skjuta världen in i krig. Det räcker aldrig med ett enda
skott, men det spelar ingen roll i vilket hav de faller. Den som skjuter i fred utan att vara angripen, eller avfyrar en kärnladdning, kallas
hem och får vänta på en ny båt. Ett krig pågår i en vecka. När världen är slut börjar en ny, och menyn säger hur den förra slutade.

**Rapporterna betyder något.** Har flera båtar rapporterat ur samma område ritar staben en lägesbild på allas sjökort, och den bleknar med tiden.
Bilder och bandinspelningar går vidare till Moskva: de kan lugna läget eller skärpa det lite, och ibland hörs det på Radio Moskva.

**När båten är slut** säger ett besked var och när, och sedan vad som ledde dit ur facit: vem som fann er, hur, på vilket avstånd och vad båten
gjorde, bredvid vad besättningen trodde. Sedan slutrapporten, med patrullen dag för dag ur er egen logg, och en ny båt. I samma hav börjar den minst 30 sjömil från platsen. Firth of Clyde
och Barents hav är för små för det: de är stängda för dig i två timmar, och menyn säger till när. Är inget annat hav ledigt får du gå in ändå.
Slutade patrullen medan du var borta väntar beskedet i menyn.

Havet går vidare också när du inte är ombord. Upp till åtta kaptener, en båt var, i samma hav, och tolv i alla haven; konvojer, styrkor och
fiendens jakt går efter sin egen tidtabell, och staben ger order ur läget. Patrullen är två dygn från det du går in. Menyn
visar världens datum och läge, hur många kaptener som är inne, om havet eller världen är full, och när ett hav fullt av frånvarande kaptener tidigast får en ledig plats. Ingen inloggning:
webbläsaren minns din båt (en slumpad nyckel, inga personuppgifter), och kommer du tillbaka ligger båten där du lämnade
den. Loggar du ut tar starpom befälet en stund, sedan väntar båten utanför havet. Är havet fullt kan platsen gå till en
annan kapten när du varit borta i mer än ett dygn; menyn säger det, och du får en ny båt. Staben berättar vad
de andra båtarna gjort, aldrig vem kaptenen är. Med andra kaptener i havet går tiden
högst i tid 10; ensam går den från hytten upp till 60 gånger fortare. Ligger ditt hav främst i världen och någon annan är med går det också högst i tid 10,
så att de andra hinner ikapp. Går det långsammare än du valt säger en rad varför och för vem, och du kan be de andra om fortare tid med
en knapp; de svarar ja eller nej, och den som är jagad frågas inte. Har ingen varit i havet på åtta timmar kan staben ha flyttat er till världens dag: båten är som du
lämnade den, men plotten och uppgiften börjar om. Starpom säger det när du kommer ombord.

**Båtar under stabens befäl.** Är ni få kaptener i havet skickar staben ut några av sina egna båtar, så att det inte är tomt: tre när
du är ensam (en i Clyde), ingen när ni är fyra. De styrs av datorn, och det står överallt: i telegrammen ("under stabens befäl") och i menyn, som räknar dem för sig.
De tar aldrig din plats, din uppgift eller ditt mål. Skjut inte på dem: de är våra, precis som de andra kaptenernas.

**Det servern sparar.** Inget namn, ingen e-post och ingen nätadress i klartext. Servern känner igen din webbläsare på ett avtryck av nyckeln och
minns båten. Orderna du skriver sparas så länge de behövs för att räkna om havet efter ett fel, oftast ett halvt dygn, och högst 30 dygn
i ett hav där någon spelar. Skriver du något som inte är en order sparas det inte.
Loggen med det besättningen sagt sparas med båten och finns kvar när du kommer tillbaka; det du själv skrev står inte där.
Slutar båten medan du är borta sparas patrullen dag för dag, ur den loggen, tills du har läst den. Skriver du `fel …` för att anmäla ett fel sparas de 80
första tecknen tills världen tar slut: skriv inget privat där. Servern för också en logg över vem som gick in och sköt, med avtryck i
stället för både namn och nätadress; den gallras efter 30 dygn. När en värld är slut sparas havet, men inte det du skrev.
Seglar två kaptener ihop sparas med havet vilka båtar det var, deras uppdrag och deras ja eller nej till staben.
Koden när du bjuder in en kamrat sparas aldrig på disk: servern minns den i högst 30 minuter, och att ni två ska mötas i högst sex timmar.
Den som har koden ser din båts namn, havet och om du är ombord, tills den är slut eller tillbakadragen, och den som använt den tills ni seglar ihop. Blir det inget
möte glöms det när kamraten fått veta det. Fel koder räknas per nät i en timme, aldrig vilka de var.
Före varje ny version av servern tas en säkerhetskopia av haven, med det du skrev; den tas bort efter högst 15 dygn.

**En båt åt gången.** Har du en båt ute kommer du alltid till den. Vill du till ett annat hav går du dit med den (Överfarten). Är havet
fullt när ni kommer fram väntar båten vid kanten: då kan du lämna den i menyn, och staben ger dig en ny i ett annat hav. Den som sänkts eller
gått hem får en ny båt av staben, i havet där den behövs.

**Första gången ombord** håller starpom en kort genomgång och erbjuder sedan ett lugnt **första uppdrag**: ett ensamt, okänt
fartyg några sjömil bort (under isen en råk, och där kommer frågan sist). Det är på riktigt, och
starpom säger i varje steg varför och föreslår ordern: lyssna, första kontakten, ett ben till, närma oss, bilden och rapporten
till staben. Det tar tio till femton minuter (under isen en timme eller mer). Svarar du inte på en minut ger staben dig uppdraget
ändå (inte under isen), men båten ändrar varken kurs, fart eller djup utan ditt ja. Händer något farligt slutar genomgången genast, och `första
uppdraget` tar upp den igen. Efter uppdraget, eller ett nej, erbjuder han en **rundtur**: han visar vyerna en i taget,
stationerna presenterar sig, och du provar en fråga hos dem (`vidare` eller `Esc` går till nästa, `rundtur slut`
avbryter). Sist frågar han en gång om ett **manöverprov**: fart, gir, stopp och back, nytt djup, tyst
gång, periskopdjup och en fix (under isen isekolodet), ett moment i taget, ungefär tio minuter medan patrullen går som
vanligt. `ja` ger momentets order, `nej` hoppar över det, `manöverprov slut` avslutar. Händer något avbryter han. Säger du nej till
allt får du ett vanligt uppdrag. Orden `rundtur`, `manöverprov` och `första uppdraget` går att skriva när som helst.

**Överfarten:** vägen går från Barents hav till Norska havet, Firth of Clyde och Karibien. När patrullen i ett hav är slut
får du order till nästa, och med `begär norska havet` (clyde, karibien, barents hav) ber du själv staben om ett.
Navigatören föreslår kursen mot kanten, och där `överfart`. Medan båten går är du i hytten, en till två minuter, och starpom
ringer med en lägesrapport när ni är framme. Har du själv begärt resan för du båten genom de bevakade passen på vägen,
**Björnöpassagen** och **Färö-Islandspassagen**: ungefär 21 sjömil förbi hydrofoner, bevakningsfartyg och flyg, oftast
25–30 minuter i tid 10. Djupt och långsamt hörs ni minst. Skickar staben er vidare tar starpom båten igenom och frågar bara en
gång: djupt och långsamt, eller fort. Hördes ni i passet är fienden beredd. Är havet fullt väntar båten vid kanten.

**Världskartan:** `världskartan` visar de fyra haven, vägarna och var våra andra båtar är. Den ligger också på skrivbordet i hytten
och överst under VÄRLDEN i menyn. Ombord vet kartan bara det staben hunnit säga er i order och telegram, och den skriver när.

**Uppdragen:** du får en order när du går in, och staben ger en ny när den är klar: spana, fotografera, följ ett fartyg eller bevaka
en post, och i krig också anfall. Är du ensam i havet kan du be om en själv: `begär uppdrag`, eller `begär uppdrag spaning`.

**Tillsammans:** är ni två i havet kan staben fråga om ni tar ett uppdrag ihop. Konvojen (i krig): den ena spanar och den andra
ligger i dess väg. Avledningen: den ena sänder och drar fienden till sig medan den andra närmar sig målet. Vakten: två delar av en
spärr. Svara `staben ja` eller `staben nej` inom tio minuter (frågar staben om två saker på en gång: `staben ja om uppdraget`); ett nej ger var och en ett vanligt uppdrag. Saknas spelare tar en
medbåt den andra rollen, och går den andra kaptenen får du veta det och kan göra klart ensam. I Norska havet kan ni också öva mot
varandra: torpedrummet laddar övningstorpeder, och en som går under den andras skrov avgör övningen utan att skada.

**Vad rapporten leder till:** ser ni en konvoj eller ett viktigt fartyg och rapporterar det med kurs och fart kan staben skicka en annan
båt dit, en kamrat eller en medbåt. Ni får veta vem, och sedan hur det gick, eller att ingen båt kan gå dit. Är lösningen osäker kan staben be er bekräfta den inom en timme:
rapportera kontakten igen (`sänd rapport om S-3`, radion säger till när lösningen räcker). Svaret avgör vad som händer: stämmer det kan
målet bli er nästa uppgift.

**Sändningarna:** en kort rapport och sedan bort märks litet. Sänder ni igen från samma plats, eller länge, söker fienden där tätare
och längre. Radiomannen varnar innan, och säger efteråt om det troligen var därför de kom.

**Signaler:** en annan kapten i samma hav når du med färdiga signaler, aldrig med fri text: `signal B-59 behöver hjälp` (jagad, kommer
till er, konvoj i sikte, jag anfaller, håll undan, klart, tack). Med radio är det en vanlig sändning, som fienden kan pejla, och staben
för den vidare till den andras nästa sambandstid; högst en var tionde minut till samma båt. Möts ni i ytläge går signallampan:
`signalera S-3` ger er varandras namn, och sedan är signalerna framme på några sekunder. På natten kan en fiende se blinket. Vill du inte
ha en båts signaler: `signal B-59 av`. Knapparna finns i radiohytten och på kontakten. Kan ett mål vara en av våra säger plottet det, och
torpedrummet frågar före skottet.

**Förstör någon för er andra?** Är ni minst tre kaptener i havet kan en av er skriva `begär omplacering B-130`. Radion sänder
det vid nästa sambandstid, och staben frågar de andra, som svarar `staben ja` eller `staben nej` inom tio minuter. Får det
stöd går båten till ett annat hav, och dess kapten får vänta en timme innan han kommer tillbaka.

### Utvecklingsläget

Med `?utveckling=1` i adressen visar menyn också de äldre uppdragen (ÖVNING, KRISEN och KRIGET), som går i webbläsaren utan
server, och övningsduellen. De är parkerade: världen är spelet.

Övningsduellen: två kaptener möts, var och en i sin båt och i sin egen webbläsare. Den ena väljer "Övningsduellen –
nytt rum" och ger koden till den andra, som skriver in den under "Gå med i ett rum". Klockan går så snart du har tagit
båten: starpom för den andra tills dess kapten kommer och tar befälet. Ordern skrivs som vanligt, och förslagen har
knapparna ja och nej. Om sidan laddas om eller nätet tappas kommer du tillbaka till samma båt ("Fortsätt i rum …"), och
under tiden har starpom befälet.

Världen och övningsduellen behöver spelets server. Svarar den inte säger menyn det och försöker igen av sig själv.

## Order

Besättningen föreslår själv åtgärder. Ett förslag med en färdig order visas
som `[ja: …]` och på statusraden. Svara `ja` (eller bara `j`) för att verkställa eller `nej`
(`n`) för att avslå. Frågar en station om din egen order ("Svara ja om vi ska skjuta") verkställer `ja`
den, som att upprepa ordern; `nej` släpper den. Förstår besättningen inte en order men känner igen
en felstavning frågar navigatören "Menade ni …?", och `ja` verkställer det (aldrig vapen). Du kan också be om förslag: `förslag` upprepar det som
väntar eller ger besättningens viktigaste förslag just nu, `förslag sonar`
frågar en viss station och `annat förslag` ger nästa i tur.
Avfyring föreslås aldrig som en ja-order.

Besättningen talar som i den sovjetiska flottan, med några fasta ryska fraser:
*Jest* (ska ske), *Tovarisjtj komandir* (kamrat befälhavare), *Boevaja trevoga*
(stridslarm), *Avarijnaja trevoga* (haverilarm) och *Torpeda vysjla* (torpeden har
lämnat tuben). Betydelsen framgår alltid av den svenska texten bredvid, och `hjälp ryska`
är ordlistan. Siffror och bedömningar är alltid på svenska. `jest` fungerar som `ja`.
Efter ett haverilarm rapporterar avdelningarna inom en minut vad de har inspekterat.

Med ljudet på talar besättningen svenska. De ryska fraserna står i loggen men läses inte upp, och det som bara
står i loggen (hjälpen, plottabellen) läses inte heller. Radio Moskva sänder på ryska, i huvudmenyn och i radiohytten
(där bara om webbläsaren har en rysk röst, annars läses översättningen). Allt läses inte upp: `tal lugnt` (standard) läser larm, förslag och svaren på era order. `tal viktigt` läser också kontakter,
lösningar och svar, men kvittenserna bara som "Uppfattat", inte rutinen (sonarens bäringar, "djupet nått") och inte
samma sak om samma kontakt mer än var tredje minut. `tal allt` läser varje replik, `tal larm` bara larm och
förslag och `tal av` inget. Vid tidskomprimering tystnar rutinen. Loggen har alltid allt.
Ger du själv en order om samma sak (till exempel `fart 6` när besättningen
föreslagit `fart 4`) släpps förslaget, och besättningen föreslår aldrig en
kurs, fart, framdrivning eller ett djup som redan är beordrat. Ett larmförslag (till exempel
"flygradar nära, djup 60") står kvar i 30 sekunder mot vanliga förslag; ett vanligt förslag som
kommer under tiden väntar och kommer när larmet är besvarat, om det fortfarande gäller. Sändning,
periskop, radar och foto föreslås inte när du beordrat djupare än periskopdjup, och de första två minuterna
efter att du beordrat oss ned föreslår ingen att gå upp till masterna. Samma order kommer bara en gång även
om två stationer (eller samma station av två skäl) vill den, och ett förslag om att bara gå ned släpps när
ett obesvarat förslag redan tar oss djupare. När fienden har oss föreslås inte smygmotor och inte lägre fart
för att lyssna. Plottet föreslår inget nytt ben medan navigatören styr ett anfall, följer ett fartyg eller
går till en öppning i isen.

Råden har en ordning. Först det som räddar båten (grund, is, torped, läcka), sedan att undkomma (jakt, radar,
flyg), sedan uppdraget och sambandet, sedan att veta mer (fix, ett ben för plottet) och sist rutinen. Medan fienden
jagar oss väntar de lägre råden och kommer när faran är över; varningar och rapporter kommer alltid. Under jakten ger
vakthavande ett samlat råd om djup, fart och motor. Ett råd du följt står fast i tio minuter om inget viktigt händer, och
vänder besättningen ändå säger den vad som avbryts: "Vi avbryter fixen. Flygradar, nära … Föreslår djup 60." Får en
sambandstid vänta säger radion det. Det du själv beordrar gäller som förut.

Är kaptenen tyst i tio minuter (simtid) och ingen annan har föreslagit något,
tar vakthavande initiativ och låter den station som har det viktigaste
förslaget säga det: omstart av reaktorn, gå under skiktet, smygmotor, nytt
ben för plottet, påminnelse om sambandstillfälle, lägre fart för att lyssna,
fix, ladda tom tub, periskopsvep eller nytt sökben. Samma order föreslås
inte igen inom tjugo minuter. Svarar kaptenen inte på ett förslag glesas upprepningarna
ut: väntetiden fördubblas för varje obesvarad gång (larm undantagna).

De gamla ordformerna (`läge S-1`, `plot S-1`, `skjutlösning S-1`, `stjärnfix`, `bottenfix`, `periskop upp`/`ned`,
`förstoring hög`, `sakta`/`halv`/`full back`, `tuber`, `torpeder`, `eld tub 1 mot S-1`, `eld tub 1-3 mot S-1`,
`sänd rapport S-3`, `förslag sonar`, `lyssna radio`) fungerar fortfarande men står inte i hjälpen. `hjälp` visar de vanligaste orderna; resten står i grupper: `hjälp styrning`,
`hjälp spaning`, `hjälp vapen`, `hjälp radion`, `hjälp båten` och `hjälp hytten`.

| Område | Order |
|---|---|
| Manöver | `kurs 090` · `styrbord 30` · `babord 30` (gir från beordrad kurs; `sb`, `bb`) · `fart 5` · `stopp` · `back 3` · `djup 100` · `under skiktet` (sonar väljer djupet: under språngskiktet och över botten) · `periskopdjup` · `antenndjup` · `ytläge` |
| Klicka | Mätarna tar order, i översikten och i den stora instrumentvyn (`instrument`): gyrot kursen i steg om 5°, djupmätaren djupet i steg om 10 m ned till provdjupet, fartmätaren hela knop, telegrafen back, stopp, sakta, halv och full. En streckad visare visar ordern innan ni klickar. Åtta knappar ger de vanligaste orderna: Periskopdjup, Under skiktet, Smygmotor eller Turbin, Ligg still, Periskop, Fix, Läget och Sänd rapport. En nedtonad knapp säger varför när ni pekar på den. I översikten kräver mätarna ett fönster från cirka 1400 bildpunkters bredd och 930 i höjd, och knapparna från 900, annars finns de i den stora vyn (i ett mycket litet fönster bara siffror). Klicka på en kontakts rad i översikten så fälls fyra knappar ut under den: Lösning, Periskop, Följ och Skjutläge (båten går till skjutläge, inget skjuts). I avdelningarna står knappar för det ni kan göra i rummet: ladda en tom tub eller släpp skenmål i torpedrummet, sänd och lyssna i radiohytten, byt drift, länsa och reparera i maskinrummet, och i hytten allt på skrivbordet. Ett klick är samma sak som att skriva ordern. Eld ges alltid skrivet |
| Förslag | `ja` (`j`) · `nej` (`n`) · `förslag` · `annat förslag` |
| Tid | `tid 1` `tid 2` `tid 5` `tid 10` (faller till 1× vid larm); `tid 30` `tid 60` bara när starpom har befälet |
| Starpom | `starpom har befälet` (kaptenen går till hytten) · `jag har befälet` (till centralen, befälet direkt) · `lägesrapport` (ring centralen; har kaptenen befälet svarar vakthavande) · `svara` (eller Enter i hytten när det ringer). Order per telefon verkställs och starpom behåller befälet |
| Hytten | `gå hytten` (`gå 2`): starpom har befälet och du leder patrullen från skrivbordet. Tiden: `tid till samband`, `tid till målet`, `tid till kontakt`, `tid till 04:30` går i högst 60× och saktar in före händelsen; på väg till målet säger starpom nej till sökben och andra omvägar, och hinner vi inte ifatt det säger han det genast; en fråga ringer i 1×, `fortsätt` tar upp valet igen, och vid fara är du i centralen direkt. Direktiven: `direktiv posten`, `direktiv patrullera`, `direktiv följ S-1`, `direktiv håll undan`, `direktiv inget`; `direktiv tyst`, `normal` eller `snabb`; `direktiv ring alltid`, `ring örlog` eller `ring fara`. Att rädda båten går alltid före ett direktiv. På skrivbordet ligger ordern och lapparna om det som hänt, med knappar för rapporten, uppdrag, att byta hav, telegrammen, loggboken, sjökortet och världskartan |
| Gå i båten | Med tom orderrad: ← → en avdelning förut eller akterut, ↑ till tornet (utsikten), ↓ eller `Esc` till centralen. Också ett klick på båten överst, `gå radiohytten` eller `gå 4` (1 torpedrummet, 2 kaptenens hytt, 3 centralen, 4 radiohytten, 5 maskinrummet, `gå tornet`). Båten överst visar var ni är och var något händer: gult när en tub laddas, rött där det läcker, en punkt när ett telegram kommer. Ni behåller befälet utom i hytten (går ni bara igenom den har ni det kvar) och kan ge order överallt, men instrumenten finns i centralen. Är det lugnt går tiden fortare medan ni är borta, och vakthavande kallar vid larm, förslag och telegram. Varje rum har sitt, i text och ljud: tuberna och laddningen steg för steg, turbinen och skadorna, morsen och Radio Moskva, luckan och vädret. ↑ ↓ hämtar tidigare order när raden har text (ett mellanslag räcker) |
| Sonar | `aktiv sonar` (ger avstånd men avslöjar oss) |
| Plott | `S-1` (bara beteckningen: plottets lösning, solfjädern på sjökortet och, med laddade tuber, torpedrummets skjutlösning) |
| Navigation | `position` · `ström` · `fix` (navigatören väljer: på periskopdjup periskopet, med landmärken om land syns; djupt nere fix mot botten om kortet har djup och botten är brant, annars ber han oss gå upp; stjärnfixen föreslår han själv i skymningen) · `kurs mot <plats>` (mot ett mål som går, som stabens konvoj, räknar han kursen till mötet i vår fart och säger när vi möts, hur nära vi kommer eller att det går ifrån oss, och räknar om den när ni ändrar farten; också `kurs mot banken`: närmaste botten grundare än provdjupet enligt kortet) · `följ S-1` (i kontaktens kölvatten) · `anfall S-1` (till skjutläge 1,2 nm från målets väg, efter konvojens baskurs om plottet har den) · `ekolod` · `isekolod` · `vak` (gå till och stoppa under en loggad öppning i isen; en öppning vi nyss passerat går han tillbaka till, och en där ytläget misslyckats föreslår han inte igen; under en råk i fart saktar han in, mäter upp den och backar till mitten, och `back` under tiden stoppar fortare men hörs) · `drivstationen` (styr mot Nord-7) · `botten` (lägg oss stilla på botten; `djup` eller `fart` lättar) |
| Trim | `trimma` · `trim stopp` (inga pumpar utom i fara) · `trim` (hur tung båten är, med kvalitet) · `ligg still` (fart 0, djupet hålls bara med trimmen) |
| Skadekontroll | `länsa` (länspumparna går också i tystnad, tills båten är länsad) · `läns stopp` (står utom i fara) · `reparera roder` (det först; också framdrivning, sonar, tuber, periskop, radio) · `reparera` (vad som lagas och i vilken ordning) |
| Maskin | `smygmotor` · `turbin` · `stäng reaktorn` · `starta reaktorn` · `nödblåsning` · `maskin` · `ventilera` (periskopdjup i öppen luft) |
| Vakthavande | `läget` (djup, kurs, fart, kontakter och besticket) · `periskop` (svep runt i låg förstoring, 15 s) · `periskop S-3` eller `periskop 047` (kort titt: söker ±16° i låg och mäter i hög förstoring med stadimetern); att hissa, fälla, vrida och byta förstoring görs med tangenterna i periskopbilden · i ytläge med folk på bryggan tittar vakthavande med kikaren i stället, utan mast och fartgräns · `radar` (periskopdjup; radarvarnaren är automatisk) · `foto` (periskopfoto av ankarplatsen) |
| Radio | `sänd rapport` (allt besättningen vet; periskopdjup, kan pejlas) · `sänd kort rapport` (eget läge och det som hänt, kortast) · `avlyssna` (amerikansk trafik en minut, antenndjup) · `radio moskva` · `kennedys tal` (bandet, i krisen) · `radio` |
| Torped | `torped` (tuberna och torpederna i vattnet) · `eld S-1` (torpedrummet väljer tub: målsökande före raka, aldrig kärnladdningen) · `salva S-1` (raka torpeder i solfjäder efter lösningens osäkerhet) · `eld tub 1 kurs 045` · `ladda tub 7 SET-53` · `kapa tråden` (trådstyrd torped: målsökaren tar över) · `skenmål` · `kärnvapenråd` |
| Ljud | `ljud` (av och på; också `ctrl+l`), `ljud larm 50`, `ljud hydrofon 50`, `ljud bakgrund 50` (volymen i procent, också i inställningarna; larmen lägst 50): besättningen talar med webbläsarens röster, larmen går det sonaren hör spelas i stereo (babord till vänster) och båten låter: reaktor, turbin, skrov, is, brand och kontakternas propellrar |
| Vyer | Huvudskärmen är översikten med loggremsan under. `PageUp` fäller ned hela loggboken över den vy som är öppen (PageUp bläddrar bakåt, PageDown framåt och upp igen, `Esc` upp; order går att ge under tiden), och `logg` gör detsamma. `Tab` förstorar panelerna i tur och ordning (instrumenten → sjökortet → sonar → ubåten → översikten); utsikten är tornet (periskopbilden under ytan och bryggans panorama när folk står på bryggan); `Esc` eller `översikt` går till centralen, översikten (allt kaptenen vet på en skärm: sjökortet, vattenfallet, djupprofilen, kontakterna med plottets lösningar och bäringsdriften, uppdraget med nästa samband och systemtavlan). I vattenfallet syns också bruset bakom spåren, havets eller isens och vårt eget: sakta in, så mörknar det och svaga kontakter syns bättre. Orden `central` (centralen på hela skärmen: gyro, roder, telegraf, djup, fart, klocka och på en hög skärm lutning, trim, batteri och läns), `sjökort`, `sonar` (eller `vattenfall`), `ubåt` (eller `profil`, `system`), `utsikt` (eller `periskopbild`, `brygga`) öppnar en vy direkt; `telegram` fäller ned loggboken med bara telegrammen (ordern, stabens radiogram och Radio Moskva, som också står som remsor i loggen), och `logg` växlar till hela loggen. Order kan ges i alla vyer: varje vy har en orderrad, som också visar ett väntande förslag (`ja`/`nej`). Vyns tangenter (pilar, `+`/`-`, mellanslag, `Esc`) styr vyn när orderraden är tom; har den text redigerar de texten och `Esc` tömmer den. I utsikten under ytan hissar ↑ periskopet och ↓ fäller det; medan det är uppe vrider ← → okularet 5°, mellanslag vänder det förut och `+`/`-` byter förstoring när det hålls uppe, när det är nere byter ← → föremål i okularet, och med bryggan bemannad visar utsikten bryggans panorama: ← → vrider blicken 15°, mellanslag tittar rakt förut igen, `+` visar kikaren (7×, 7°) och `-` ögat, ↓ byter till kikarens okular mot det panoramat tittar på (← → byter föremål, ↑ tillbaka); i sonarvyn (vattenfallet: bäring mot tid, bara det sonarrummet hört) vrider ← → 30°, `+`/`-` byter tidsfönster (10, 30, 60 min), ↓ växlar sann och relativ bäring, ↑ döljer eller visar plottets lösning (på från början) och mellanslag sätter norr (eller fören) i mitten; neutrala kontakter (handelsfartyg, isljud) är nedtonade men syns; i ubåtsvyn byter `+`/`-` djupskala och ← → tidsskala, som annars väljs så att historiken fyller profilen, och mellanslag går tillbaka till automatiskt |
| Centralen | Huvudvyn i stora fönster: instrumenten på väggarna (gyro, sidroder, telegraf, djup, fart, klocka, djuproder). Plottets kontakter står som nummer på gyrots ring (bäringsrepeatern, hot i rött). Julgranen under högra pulpeten visar lucka, periskop, radar, antenn och ventil (rött öppet) och blåsning (gult). När periskopet är uppe vrids okularet dit det ser, och bäringen och förstoringen står under det |
| Sjökort | Navigatörens sjökort i helskärm; `+`/`-` zoomar, pilarna flyttar, mellanslag centrerar, `?` visar och döljer teckenförklaringen. Ramen är havet vi får gå i; utanför den syns kusterna 300 sjömil åt varje håll, och längst ut världskartan |
| Ubåten | Djupprofilen och systemtavlan i en vy: genomskärningen överst, profilen till vänster och panelerna till höger (i smala fönster under profilen). Panelerna med varning och fara står först; lugna paneler samlas på en rad när det är trångt. Tavlan: ubåtens system: genomskärning av de nio avdelningarna (brand, rök, skador, reaktorns läge, vatten i kölsvinet), maskin (reaktor, framdrivning, batteri, tryckluft, skrov, vatten, koldioxid, rök), skador och reparationer per komponent, navigation, torpedtuberna med laddning, sonar och samband. Allt ur besättningens egna instrument; ▲ varning, ■ fara |
| ↳ djupprofilen | Visar ubåten från sidan över tid: vårt djup, beordrat djup, ytan, periskopdjup, språngskiktet, prov- och krossdjup, isen ovanför, botten där ekolodet lodat och det sonar hört; `+`/`-` djupskala, pilarna tidsskala, mellanslag automatisk skala. I översikten står periskopdjupet, isen och ekolodet i en rad under profilen |
| Övrigt | `hjälp` (`hjälp vapen` …) · `avbryt uppdraget` (vakthavande frågar, `ja` avbryter med slutrapport) |

Flera order kan ges på en rad, åtskilda med komma, semikolon eller "och":
`kurs 090, fart 5; djup 100`. De verkställs i tur och ordning. Ett komma
följt av en siffra är decimalkomma (`fart 5,5`). Förstår besättningen inte
en del säger de vilken, och resten verkställs ändå. Ett värde utanför det som går (`kurs 400`,
`fart -3`, `djup -5`) får en förklaring av vad som gäller.

## System ombord

| System | Spelmässig betydelse |
|---|---|
| Reaktor, turbin, smygmotor, batteri | Fart mot ljud. Kylpumparna brusar alltid; att stänga reaktorn ger tystnad men tömmer batteriet. Snabbstopp kan inträffa. |
| Kavitation | Över en viss fart (högre på djupet) hörs ubåten långt. Akterut kaviterar propellern vid halva farten. |
| Back i maskin | `back 3` eller `sakta`/`halv`/`full back`. Maskinen slår om via stopp och bromsar tre gånger så hårt som `stopp`; omkastningen i hög fart hörs långt och kan ge jagaren ett datum. Backfarten är högst 8 kn på turbinen och 3 på smygmotorn, rodret tar dåligt akterut och djuprodren bär lite. Står vi fast mot en isvägg eller mot land föreslår navigatören att backa loss. |
| Språngskikt (60 m, Kuba) | Skyddar mot jagarens sonar, men vi hör också sämre genom det. |
| Döda sektorn akterut | Rakt akterut (±30°) skymmer skrovet och skruven sonaren, mer ju fortare vi går. Har vi gått rakt i tio minuter i minst 6 knop föreslår sonar en gir och låg fart för att lyssna i kölvattnet; var lyssningen tom väntar sonar dubbelt så länge till nästa (20, sedan 40 minuter) tills en ny kontakt hörs. Inte medan navigatören styr eller vi håller en kurs mot en plats (`kurs mot …`). Ligger en kontakt vi nyss tappat akterut föreslår sonar en gir som lägger den tvärs. |
| Roder, barlast, skrov | Djupändring kräver fart. Under provdjup (300 m) knakar skrovet; 450 m krossar det. |
| Sjögång och väder | Sjögången (Beaufort) är dålig för båda sidor. Havsbruset ökar med vinden, så sonar hör kortare; jagarens ping blir sämre i hård vind; flygets och jagarens radar och utkikar ser masterna mycket sämre bland vågtopparna; sikten minskar i sjörök; vågorna döljer små båtar och plask, och utkikens avstånd och kurs blir osäkrare (kvaliteten säger det). Nära ytan suger sjön båten uppåt: i låg fart på periskopdjup i hård vind kan tornet bryta ytan och synas. Trimmaren ser djupmätaren slå och föreslår mer fart eller djupare i tid. Vädret ändras långsamt under uppdraget mot prognosen i ordern (`VÄDER:`); utkiken, periskopet och sonaren (havsbruset) säger till när det slagit om. I världen faller barometern några timmar före grövre sjö: vakthavande säger det och föreslår att sända lägesrapporten eller ta en fix innan, om det behövs. |
| Språngskiktet | Under det hör jagarna er sämre, och ni hör fartygen sämre. I världens hav stiger det på eftermiddagen och sjunker på natten, mest i Karibien. Sonar vet djupet från när ni senast gick genom det, och säger till och föreslår ett nytt djup när det gått förbi er |
| Livet runt omkring | Regnskurar (sonar hör smattret, kortare hörbarhet) och dimbankar (periskopet och bryggan ser nästan inget; handelsfartygen tutar i mistluren). Vrak på botten: står de på kortet ger ekolodet en fix över dem, och jagade kan vi gömma oss bredvid ett. Trålare på bankerna, vars trål kan fånga propellern (fiskaren ropar på radion); fiskelamporna syns på natten. I gryningen och skymningen kan sonar höra valar eller räkor vid bankerna, och klassar bort dem. Vid Kuba en sovjetisk spaningstrålare som jagaren skuggar, en helikopter med doppingsonar som pingar från en fast punkt och flyttar sig, och B-36, en sovjetisk dieselubåt som snorklar ibland: sonar vet först inte om den är vår eller deras. |
| Trim och flytkraft | Djupet, språngskiktet, isens smältvatten, torpederna och läckor gör båten tung eller lätt. I fart bär djuprodret det; i smygfart driver en otrimmad båt mot ytan eller djupet. Trimmaren trimmar själv på turbinen men ber först på smygmotorn, eftersom pumparna hörs. Ubåtsvyn visar tankarna och panelen TRIM; i centralen står djuprodret ute med lasten och libellen visar lutningen. Båten lutar också när den byter djup (cirka 13° i 12 knop); när det brådskar (jagade, torped i vattnet) väljer navigatören brant vinkel, som går fortare men får lösa föremål att slamra över 15° så att det hörs i vattnet. Torpedrummet skjuter inte med mer än 7° lutning: en skottorder medan båten lutar verkställs när den är rak (högst 2 minuter). |
| Skadekontroll | Skadan sitter där laddningen small: akter om oss rodren och nionde avdelningen, förut sonaren och tuberna. En läcka har en plats och en sort (packbox, rörgenomföring, svetsfog, spricka) och ger mer vatten ju djupare vi är. Avdelningens folk tätar den; en spricka läcker kvar. Besättningen stänger skotten, vattnet ligger i sin avdelning och lutar båten, och en avdelning som blir halvfull lämnas: där tätas och lagas inget. Länspumparna tar mindre på djupet, hörs och står i tystnad tills vattnet blir farligt. Maskin lagar en sak i taget, hörbart med slag eller tyst i halva takten; svåra skador och saltvatten går inte att laga helt till sjöss. Ett skadat skrov sänker provdjupet. Djuprodret kan fastna i dykläge (back hjälper). Ett fartyg som går över oss på periskopdjup slår i tornet (periskopet och radion), och en jagare med skarpa order rammar en ubåt den ser i ytläge; sonar ropar när ett fartyg kommer rakt på med stående bäring. Full fart länge värmer lagren, kavitation gröper propellern och djupkörning nära provdjupet får packboxarna att släppa; maskin varnar först. |
| Skador, läckor, nödblåsning | Sjunkbomber ger skador och vatteninträngning; reparationer tar tid. |
| Tystnad i båten, skrovknak | Jagade och på smygmotor (eller högst 6 knop) säger vakthavande "Tystnad i båten": rapporterna står kursivt och talas lågt, larm ropas ändå. En snabb djupändring under 80 meter (rodren i ungefär 6 knop och uppåt) får skrovet att knaka, och det hörs i vattnet; maskin säger till under jakt. Långsam djupändring knakar inte. |
| Torped i vattnet | Sonar ropar bäringen och föreslår undanmanöver. Står bäringen still räknar sonar ned tiden tills torpeden är framme, ur hur fort ljudet växer, med kvalitet; under en och en halv minut var tionde sekund. Står bäringen still men ljudet växer inte, kommer torpeden inte närmare (den söker troligen kring skenmålet): sonar säger det, utan larm. Springer vi ifrån torpeden hamnar den i döda sektorn akterut och tystnar; då säger sonar att den troligen går kvar och hur länge, och besättningen föreslår inget som saktar in eller girar förrän dess. |
| Jagarna | Jagarkaptenerna jagar olika: metodiskt, envist (saktare och längre) eller ivrigt (fort, hör sämre, ger upp tidigare). Efter tio minuters jakt säger plottet hur tätt jagaren pingar, och efter 25 minuter att han inte ger upp. |
| Passiv och aktiv sonar | Passiv ger bäringar; aktiv ger avstånd men avslöjar oss. |
| Beredskap och stridslarm | Vakthavande följer plottet och hörseln. Är en jagare eller patrullbåt på väg mot oss, en fientlig ubåt eller flyget nära, eller har du beordrat `anfall`, säger han skälet och minuterna lugnt: "Klart till strid." Stridslarmet (*Boevaja trevoga*) går när de är högst fem minuter bort, när de har oss eller skjuter, och i skjutläge. Samma steg kommer igen först efter en halvtimmes lugn. Har starpom befälet ringer telefonen för beredskap, och stridslarmet kallar dig till centralen. |
| Jagarens pingar | Pingarna hörs mycket längre än jagaren får eko från oss. Sonar bedömer avståndet på styrkan: tät pingtakt med starka pingar betyder att jagaren troligen har oss (stridslarm, förslag om nytt djup); tät takt med svaga pingar betyder att den jagar något långt bort, och då blir det inget larm. |
| Periskop, radar, radarvarnare | Avstånd och kurs på periskopdjup, med risk att synas. Ser periskopet, radarn, bryggan eller den aktiva sonarn fyra fartyg eller fler i samma svep blir det en rad (hur många, det närmaste och örlogsfartygen), som läses upp, och en tabell med alla under den i loggen. Radarvarnaren ropar ut en radar igen bara när styrkan ändrats, den flyttat sig eller efter en halvtimme; känner den igen alla när vi kommer upp säger den det med en rad. Periskopet ser också kusten i de riktningar det tittat, och vakthavande ropar ut land i sikte. Plask, vattenpelare från sjunkbomber och explosioner syns i okularet om de når över horisonten (ögat sitter bara 1,5 m över vattnet: ett plask syns några sjömil, en pelare ett tiotal); vakthavande ropar ut pelare och träffar, och plottet skriver ett blyertsmärke där det syntes. Fartygen ritas som siluetter efter sin verkliga vinkelstorlek (men aldrig mindre än att de syns), vända efter vinkeln på bogen och skurna av horisonten och vågorna; bogvågen visar farten och ångarna ryker. I grov sjö sköljs periskopet över en del av tiden. |
| Bryggan | I ytläge öppnas tornluckan och utkikarna går upp (20 s). De ropar ut fartyg, flyg och ljus med bäring och ett grovt avstånd bedömt med ögat, och plottet får en observation per fartyg och minut. Före dykning måste bryggan utrymmas och luckan stängas, cirka 20 sekunder. Från bryggan syns också land, plask och vattenpelare från sjunkbomber, explosioner och spåret efter en ångtorped. Utkiken säger till när sjön ökar eller mojnar. Vyn `brygga` visar utsikten. |
| Navigering | Besticket driver med ström och loggfel; fix kräver periskopet. Moln stänger stjärnfixen; där det finns fyrlista (Clyde) ger natten fix bara på fyrar som syns. Ur skillnaden mellan besticket och fixarna räknar navigatören ut strömmen och lägger in den i besticket (`ström`). |
| Lotsen | Andra fartyg går inte på land: jagare, patrullbåtar och handelsfartyg girar undan grunt vatten och stränder. Vår egen båt styrs av besättningen och kan gå på grund. |
| Havsbotten | Botten varierar: vid Kuba en bank på 120–200 m längs ena sidan, ett undervattensberg och en ränna i djuphavet; i Arktis en rygg vars krön når cirka 1 000 m. Sjökortet har djupkurvor från ett gammalt kort, förskjutna och utjämnade, och ibland saknas berget. Ekolodet (`ekolod`) ger det verkliga djupet men hörs. Går vi in i botten i mer än 2 knop går vi på grund: skador på skrov, sonar eller roder och läckor i högre fart. Navigatören varnar när kortet eller en färsk lodning visar grundare vatten framåt, och osäkrare ju äldre besticket är. Grundare än provdjup kan vi lägga oss stilla på botten (`botten`): maskinen stoppas, kylpumparna går på lågvarv och jagarens eko drunknar i bottenekot. Sand och lera är mjuka; klippbotten (berg, ryggar, branta sluttningar) skrapar skrovet. Bottentypen står på sjökortet, som kan ha fel. Navigatören föreslår det när vi är jagade över grunt, mjukt vatten. Fix mot botten (`bottenfix`) går utan periskop, även under isen: nio lodningar i minst två knop matchas mot kortet. Längs en rak sluttning ger det bara en lägeslinje, vid ett berg eller en ränna läget i båda led, och aldrig bättre än kortet (0,5 nm vid Kuba, 0,8 i Arktis). Saknar kortet något säger navigatören det och låter besticket vara. Lodningarna hörs. Kortets stränder kan ligga fel: står besticket på kortets land fast vi flyter säger navigatören det och föreslår kursen mot närmaste vatten på kortet, och plottets kursförslag prövas mot kortet. Tar båten i land i låg fart kommer den loss när den styr bort; trycker den mot land står den still (besticket glider inte) och maskin säger till. |
| Radio | `sänd rapport` (allt besättningen vet; periskopdjup, kan pejlas) · `sänd kort rapport` (eget läge och det som hänt, kortast) · `avlyssna` (amerikansk trafik en minut, antenndjup) · `radio moskva` · `kennedys tal` (bandet, i krisen) · `radio` |
| Starpom och hytten | Förste officeren (старпом) har befälet när kaptenen är i hytten. Han beslutar om besättningens förslag inom ett fast mandat: kurs, fart, djup, smygmotor, periskop, fix, ventilera, skenmål och omladdning. Ordern kan vidga det: är uppdraget ett anfall går han själv mot skjutläget (`anfall S-x`). Han väger förslagen mot ordern och säger nej till det som skulle bryta anfallet eller följandet (t.ex. plottets TMA-gir) eller ta oss under antenndjup när ordern kräver en rapport; larm och jakt går alltid före. En order kaptenen gett per telefon de senaste tio minuterna ändrar han inte själv på ett förslag; då ringer han. Avfyring, radiosändning, ytläge och att avbryta uppdraget är alltid kaptenens; då ringer han. Före skjutläget, och när ett stort fartyg är inom 3,5 sjömil med en anfallsorder, ropar han kaptenen till centralen i tid. Han hör av sig på tre sätt: en lapp på skrivbordet (civil kontakt), telefonen ringer (ny hotkontakt, konvoj, telegram, förslag utanför mandatet, tidsgränsen nära; svarar ingen inom 20 s knackar ordonnansen) och vid fara ropar högtalaren kaptenen till centralen (sjunkbomber, torped, skada, jakttecken). I hytten (avdelning 2) finns skrivbordet, almanackan, repeatrarna för kurs och djup och telefonen; ringer den svarar Enter, och när starpom ber om ett beslut visar ett kort mitt i hytten vem som föreslår vad och med vilka skäl, tills ni skrivit ja eller nej; starpom läser upp skälen i telefonen; centralens rapporter står i loggboken men hörs inte där, och båten låter dämpad genom skottet. |
| Kvadrat 7, kort (`kuba-kort`) | Vakthavande har gått på smygmotor i en kvart och plottat en jagare som patrullerar 3–4 sjömil bort. Sambandstillfället öppnar fem minuter efter att ni tagit befälet och står öppet en kvart. Ordern kräver att rapporten sänds (`sänd rapport` eller `sänd kort rapport` på periskopdjup; ju längre sändning, desto lättare pejlas den). Radiooperatören föreslår att vi väntar på djupet så länge plottet har jagaren närmare än fem sjömil, och föreslår antenndjup och sedan sändningen när den gått längre bort och ingen har oss. När fönstret stänger får jagaren inte ha kontakt med er (en pejling av sändningen räknas inte). Flyget kommer efter 5–10 minuter; har det drivit ned er föreslår radiomannen periskopdjup igen när det varit tyst i två minuter. Omkring 25 minuters spel. |
| Jagade (`jagad`) | Spelet börjar mitt i jakten, kl 00:40: en jagare har just fått kontakt på 2–3 sjömil och en till kommer söderifrån. Jagarna delar sina fix över radio. Efter tre anfall med signalsjunkbomber går de över till skarpa. Smyga hjälper inte när de redan har oss: djupt och fort, och sväng när de går in för anfall, för skrovsonaren ser inte rakt ned och efter detonationerna är den döv en minut. Målet är att lämna kvadrat 7 (en sjömil utanför kanten, längre följer jagarna inte efter) utan att någon jagare eller något plan har kontakt. Navigatören föreslår kortaste vägen ut som inte leder mot en hotkontakt, och banken på ena sidan ger möjlighet att lägga sig på botten. Flyget kommer efter 25–45 minuter. Stabens andra telegram tillåter T-5 bara om ni angrips med skarpa sjunkbomber (signalbomber räknas inte); då frågar torpedrummet en gång och skjuter på upprepad order, aldrig i salva. |
| Jagade, kort (`jagad-kort`) | Samma natt, men jagaren fäller redan skarpa sjunkbomber och går in för nästa anfall på en och en halv sjömil. Kvadraten är liten (7 sjömil) och vi ligger 2–2,5 sjömil från djupvattensidans kant, men den andra jagaren kommer in från just det hållet. Plottet ber inte om kursändringar för sin plottning medan vi är jagade. Tiden är ute efter 30 minuter. Omkring 25 minuters spel. |
| Sundet (`sundet`) | Guantánamo, 04:20, gryning 06:10. In mot inloppet från havet: en patrullbåt håller en skärm på djupt vatten 1,5–2,5 sjömil ut, hydrofoner ligger på botten en halv sjömil ut och ett nät spärrar farleden. Grinden i nätet öppnas när ett fartyg ska igenom; periskopet ser bojarna och om grinden är öppen. Patrullbåten eskorterar fartyg på väg in fram till grinden. Den som följer tätt efter ett fartyg (`följ S-3`: navigatören styr på kontaktens bäring och håller plottets fart) göms i dess brus och kölvatten och kommer in genom grinden; ut kommer man på samma sätt. Fotografera ankarplatsen (`foto`, dagsljus, ju närmare desto bättre bild; god bild krävs) och ta er ut. `kurs mot ankarplatsen` / `kurs mot nätet` styr mot kända platser. Navigatören föreslår ett väntläge utanför nätet, vid sidan av farleden (`väntläget` går dit och håller läget); vad som händer när ett fartyg kommer är kaptenens sak. Tidvattnet sätter in och ut i farleden; navigatören räknar med tabellen, som har fel. Nära land tar navigatören fix på landmärken på en halv minut. På grunt vatten dränks aktiv sonar av efterklang. |
| Sundet, grinden (`sundet-in`) | 06:30, efter gryningen. Vakthavande har legat i väntläget utanför nätet på smygmotor i tio minuter, och ett fartyg på väg in passerar om några minuter. Målet är bara en god bild av ankarplatsen; vägen ut ingår inte. Vad som görs när fartyget kommer är kaptenens sak. Tiden är ute efter 35 minuter. Omkring 25 minuters spel. |
| Clyde (`clyde`) | Firth of Clyde, 20 oktober 1962, 21:30. In i undervattensläge förbi Pladda och Arran mot Cumbraeöarna. En amerikansk Polarisubåt lämnar Holy Loch efter midnatt och går i ytläge ned genom firthen: spela in den med sonaren (tio minuter gott ljud; över språngskiktet och inom ett par sjömil) och kom ut söder om Pladda före gryningen 07:30. Sonar säger när bandspelaren går och föreslår att gå upp över skiktet eller mot kontakten. Navigeringen är motståndet: tidvattnet sätter 1–2 knop i sunden och vänder var sjätte timme, molnen stänger stjärnfixen utom i uppklarningarna och på natten ger bara fyrar som syns fix (två fyrar god, en sämre, ingen ingen). Fyrarna står på sjökortet. En hydrofonlinje och en patrullbåt bevakar västra rännan förbi Cumbrae; Largs-rännan öster om ön är obevakad men smal och grund. Fiskebåtar, handelsfartyg till Greenock och på kvällen färjan till Rothesay. |
| Clyde, inspelningen (`clyde-in`) | 01:20. Vakthavande har gått norrut på smygmotor söder om Little Cumbrae, över skiktet men vid sidan av farleden, utan fix sedan Pladda. Polarisbåten är tre–fyra sjömil bort på väg ned och tidvattnet vänder. Målet är bara tio minuter gott ljud på bandet. Tiden är ute efter 40 minuter. |
| Sundet, ut med filmen (`sundet-ut`) | 07:00. Vakthavande har tagit bilderna av ankarplatsen och ligger innanför nätet, vid sidan av farleden på 20 meter. Ett fartyg på väg ut passerar om några minuter och grinden öppnas för det. Ute räknas en sjömil söder om nätet, förbi hydrofonerna, när ingen har er. Hur ni tar er ut är kaptenens sak. Tiden är ute efter 30 minuter. Omkring 20 minuters spel. |
| Konvojen (`konvoj`) | 28 oktober, kriget har börjat. 06:30, just efter gryningen. En konvoj med två trupptransporter och ett tankfartyg kommer från nordost med två eskortjagare i skärm 2,5 sjömil framför. Den sicksackar kring en baskurs. Ordern ger ungefär läge och kurs. Plottet grupperar kontakterna till en konvoj och räknar ut baskursen ur benen; det går mycket bättre med periskoptittar, för utkiken bedömer kursen ur vinkeln på bogen. Ett fartyg som sicksackar kan ha girat för en minut sedan utan att bäringarna visar det än, så plottet kallar lösningen säker bara strax efter en titt; annars som bäst god. `anfall S-x` tar oss till skjutläge vid sidan av konvojens väg; `salva S-x` skjuter raka torpeder i solfjäder. Besättningen föreslår periskopdjup och korta tittar när sonar hör stora fartyg, och navigatören föreslår anfallet när vi ligger framför; när och vad som skjuts bestämmer kaptenen. Eskortjagarna fäller skarpt direkt men släpper jakten när konvojen gått vidare; bara en i taget jagar. Det blåser hårt (Beaufort 5, byigt 4–6): eskorterna hör och ser sämre, men periskopdjupet kräver fart. Målet är att sänka minst ett fartyg och sedan bryta kontakten. Neutral trafik finns kvar. |
| Konvojen, kort (`konvoj-kort`) | Samma läge, men vakthavande har redan gått på periskopdjup i 35 minuter och tittat var fjärde minut. Ni tar befälet 07:05 med konvojen 5–9 sjömil bort, plottet har grupperat den och eskorten har inte hittat er. Vakthavande ger en lägesrapport när ni tar över. Tiden är ute 45 minuter senare. Omkring en halvtimmes spel. |
| Konvojen, motanfallet (`konvoj-mot`) | Vakthavande har gått på periskopdjup när konvojen var nästan tvärs, tittat varje minut och skjutit en salva. Ni tar befälet när torpederna är framme om ungefär en minut, och en eskort har redan sett torpedbanorna och vänder mot er. Eskorterna följer en anfallen konvoj längre än vanligt (6 sjömil). Målet är att bryta kontakten: ingen eskort får ha er tio minuter efter sänkningen. Missar salvan har uppdraget misslyckats. Tiden är ute 30 minuter efter överlämnandet. Omkring 20 minuters spel. |
| Krigspatrullen (`krig`) | 28 oktober, kriget har börjat. 06:30 i kvadrat 14 norr om Kuba, utan fast plan. Ordern ger den första uppgiften, en konvoj; sedan sänder staben en uppgift i taget vid sambandstillfällena (07.30, sedan var 90:e minut): fartyg till ankars att fotografera genom periskopet, en landstigningsstyrka att söka upp och rapportera kurs och fart om, en ny konvoj att anfalla. Telegrammet ger ungefär läge, kurs och fart, och navigatören föreslår kurs dit (till en ankarplats långt bort på turbinen). Missar ni ett sambandstillfälle sänds uppgiften igen vid nästa, med nytt läge. Det ni gör får följder: pejlar fiendens nät en sändning kommer flyget och en jaktgrupp med två jagare dit, och efter en sänkning söker flyget där det hände. Efter tre uppgifter, när torpederna nästan är slut, när skrovet är svårt skadat eller senast 16.30 kallar staben hem er: lämna kvadraten i undervattensläge. Tiden är ute 20.30. Slutrapporten tar upp varje uppgift (sänkt, rapporterad, fotograferad, missad, inställd) och det sänkta tonnaget. |
| Krigspatrullen, kort (`krig-kort`) | Bara den första konvojen: vakthavande har följt den på periskopdjup i 35 minuter och ni tar befälet 07:05 med plottet på konvojen. Kvadraten är mindre och ni ligger nära nordkanten. När konvojen är avgjord kallar staben hem er vid nästa sambandstillfälle (var 30:e minut, senast 08.05); gå sedan ut ur kvadraten. Tiden är ute 09.25. Omkring en och en halv timmes spel. |
| Arktis: Nord-7 | Drivstationen driver med isen. Huvudstaben ger en ungefärlig position; generatorn hörs på några sjömil och ljuset syns i periskopet. Målet är ytläge inom 1,5 sjömil. En amerikansk atomubåt hör oss före vi hör den och skuggar oss, men skjuter inte. Brinner det och röken tätnar räcker en öppning med öppet vatten för masterna: navigatören föreslår periskopdjup och ventilation före ytläget, också i en råk för smal för hela skrovet. |
| Arktis, kort (`arktis-kort`) | Vakthavande har gått mot Nord-7 under isen i tjugo minuter på 60 meter, och iskartan har några öppningar bakom er. Stationen ligger ett par sjömil fram, en amerikansk ubåt är på väg dit, och branden i turbinrummet kommer inom en kvart. Målet är detsamma: ytläge inom en och en halv sjömil från stationen. Tiden är ute efter 35 minuter. Omkring 25 minuters spel. |
| Duellen, torpeden i vattnet (`duell-torped`) | 28 oktober, kriget har börjat, under isen i Nord-3. Vakthavande har gått på smygmotor i två minuter med den amerikanska ubåten 3–3,5 sjömil bort. Den har redan sin lösning: några sekunder efter att ni tagit befälet ropar sonar att den öppnar torpedrören, och en halv minut senare är en Mk 37 i vattnet. Sonar föreslår undanmanövern och ropar bäringen; står den still kommer torpeden mot er. Kom undan, och sänk sedan ubåten eller ta er ut ur Nord-3 utan att den har er. Den skjuter igen efter omladdningen. Tiden är ute efter 20 minuter. Omkring en kvarts spel. |
| Svansen (`svansen-kort`) | 28 oktober, kriget har börjat. Natt i Norska havet; ni går på turbinen i 10 knop under språngskiktet mot patrullområdet, och vakten hörde något akterut som inte gick att följa. Rakt akterut är sonar nästan döv: skrovet skymmer och skruven bullrar, mer ju fortare ni går (bara i det här scenariot). En amerikansk ubåt ligger där och skuggar er; den skjuter när den har sin lösning. Sonar föreslår en gir och fart 4 för att lyssna i kölvattnet, och säger till om det är tomt. Hittar ni den: sänk den, eller skaka av den så att den inte haft er på tio minuter. Den vaknar om ni pingar, skjuter eller går nära. Tiden är ute efter 25 minuter. Omkring 20 minuters spel. |
| Brand och rök (arktis) | En brand i turbinrummet stoppar turbinen. Röken stiger tills vi ventilerar i öppen luft och sänker besättningens förmåga; för tät rök kväver besättningen. |
| Isljud (arktis) | Bakgrundsbruset beror på isen. Skruvis knakar och kan först tas för en kontakt. |
| Packis (arktis) | Masterna kräver öppet vatten. Isekolodet lodar isen ovanför och navigatören loggar öppningar; deras läge blir osäkrare när isen driver. Kölar når 45 m: gå djupt i fart. Tunn is (≤ 1 m) kan brytas igenom i låg fart om råken är minst 120 m. Isekolodet lodar också för och akter: ytläge föreslås bara när hela skrovet har öppet vatten eller tunn is ovanför; står tornet i kanten av öppningen lägger navigatören om mot mitten först. Arktiskt hav saknar språngskikt; djupt gående hör och hörs längre. |
| Civil trafik (Kuba) | Handelsfartyg går genom kvadraten i tre leder; sovjetiska fraktfartyg mot Kuba stoppar när jagaren kommer nära och vänder hem. De hörs som okända kontakter tills sonar klassat dem. Deras brus kan dölja oss: under ett handelsfartyg (inom ett par kabellängder, grundare än 100 m) drunknar vårt eko i dess kölvatten. Att sänka ett civilt fartyg avslutar patrullen, och torpedrummet frågar en gång innan det skjuter mot något som inte är säkert klassat som örlogsfartyg. |
| Ubåtsjaktflyg (Kuba) | Ett patrullflygplan kommer efter 40–80 minuter och stannar en dryg timme, sedan nästa. Det hörs inte under vattnet. Radarvarnaren hör flygradarn och periskopet ser planet i dagsljus. Flyget ser master och ubåt i ytläge på radarn, fäller sonobojar (sonar hör plasken, och en aktiv boj pingar från en fast punkt) och flyger lågt med magnetisk spaning: djupare än cirka 190 meter går det rakt över oss utan utslag. Det flyget hittar får jagaren, och flyget går dit jagaren tror att vi är. I grov sjö drunknar masterna i radarekot från vågorna. I världen fäller flyget bojar också medan det söker: plasken är ett tecken på att fienden letar innan jagarna kommer. |
| Torpeder | 53-61 (rak, snabb), SET-53 (målsökande), 53-62T (trådstyrd försökstorped, två i förråd: 35 kn, 7 nm, 5,5 nm tråd; eldledningen styr den var 20:e s mot plottets lösning och släpper målsökaren 0,6 nm från målet; tråden går av om vi går över 12 kn eller girar mer än 90° från kursen vid skottet, och torpedrummet varnar först), T-5 (kärnladdning: skjuts bara med kärnvapenrådets tre nycklar, se Kärnvapenrådet). Avfyring från högst 100 m djup och i högst 12 knop. Ligger ett känt handelsfartyg nära en rak torpeds bana (inom 0,5 nm enligt plottet, eller bäringen inom 10° utan lösning) varnar torpedrummet före skottet och i `skjutlösning`; upprepad order inom en minut skjuter. En målsökande torped tar det den hör bäst: ligger ett annat känt fartyg inom 0,6 nm från målet när den är framme (eller utan lösning i bäring nära kursen) varnar torpedrummet på samma sätt. Skjutlösningen säger varifrån den raka torpeden kommer in mot målet (grader från stäven eller aktern, sidan) när plottet vet kursen, och varnar när skottet går nästan rakt för- eller akterifrån: där är målet smalt och en salva hjälper inte. Är gångtiden för en rak torped längre än fem minuter frågar torpedrummet först (målet hinner gira eller ändra fart) och föreslår `anfall S-x`, så att navigatören tar oss närmare; upprepad order skjuter ändå. Ligger träffpunkten innanför armeringssträckan (cirka 0,4 sjömil) säger torpedrummet att torpeden inte exploderar och frågar en gång, också före en salva; en salva med bara en rak tub laddad blir ett vanligt skott. I fredstid (ordern säger inte krig och vi angrips inte med skarpa vapen) frågar torpedrummet en gång före varje skarpt skott, och det första sänkta amerikanska fartyget avslutar uppdraget. Minören föreslår att ladda om en tom tub en minut efter skottet (inte medan de har oss), och genast när kaptenen vill skjuta men ingen tub kan; har ingen tub en trådstyrd 53-62T föreslår han den först, annars det vi har mest av (53-61 när det gäller en salva). Omladdningen slamrar två gånger och kan höras av en jagare i närheten; på smygmotorn eller under jakt laddar minören försiktigt (åtta minuter i stället för fem, tystare). |
| Kärnvapenrådet | Kärnladdningen kräver tre nycklar: kaptenens, zampolitens och starpoms (som på B-59 den 27 oktober 1962). `kärnvapenråd` kallar zampoliten och starpom till centralen. De säger ja eller nej efter det besättningen vet: vad ordern och telegrammen säger, om sjunkbomberna är skarpa (sonaren hör bara hur starkt det smäller: en signalladdning nära låter som en skarp långt bort; maskin känner skador och tryckvågor) och om vi kan nå staben. Zampoliten följer ordern och säger ja om vi angrips skarpt; starpom säger utan order från Moskva ja bara om angreppet är säkert, staben avskuren och skrovet skadat, och föreslår annars att gå undan. Ett uttryckligt förbud häver ingen. Har jagarna hållit er nere i timmar med övningsladdningar utan att Moskva hörts kan zampoliten själv ta upp frågan, högst en gång per patrull; starpom svarar, och ni väljer: gå upp, hålla ut eller skjuta. Med tre nycklar är laddningen skarp i tio minuter. Skjuts den slutar spelet. Slutrapporten visar vad rådet trodde och vad som var sant. |
| Torpeder i vattnet | Sonar följer egna torpeder. Torpedrummet rapporterar normal gång, sväng (målsökning), tappad torped, detonation, blindgångare (en smäll mot skrovet utan detonation) och miss. Torpederna är inte perfekta: gyrot lägger dem på kursen med ett litet fel (en rak torped hamnar ~40 m vid sidan på 3 nm, så salvan behövs på långt håll), var tjugonde stridsspets klickar och ungefär var femtionde går av för tidigt. En detonation långt före beräknad tid säger torpedrummet som den är: den har inte nått målet (gått av i förtid, på grund eller tagit något annat). Torpederna går på grund mot land och grund, och de träffar bara på rätt djup: en rak torped går på 5 m över en ubåt på djupet, målsökarna styr ned mot den. `torpeder` ger gångtid, tid till beräknad träff, räckvidd kvar och senaste bäring. |
| Skenmål | Drar jagarens sonar bort från ubåten. Torpedrummet föreslår ett skenmål högst var 20:e minut under jakten och säger hur många som är kvar när två eller färre återstår. |
| Under jakten | Maskin föreslår djupt och fort (turbin, cirka 220 meter eller djupare) och smygmotor först tio minuter efter att jakttecknen tystnat. Sonar föreslår nytt djup efter sjunkbomber eller tät pingtakt, men inte grundare än under skiktet. Upprepade rop (undervattenstelefonen, "pingarna är mycket starka") glesas ut under en lång jakt. Hörs ett fartyg sjunka vet besättningen det: sonar ger inte dess namn åt andras pingar, och sjökortet visar × där det sjönk. Botten föreslås inte när de redan bombar där vi är, och ligger vi på botten när de gör det föreslår maskin att lätta. |

Jagaren pingar, söker kring sin bild av var vi är och fäller
signalsjunkbomber för att tvinga upp oss. Om vi skjuter blir sjunkbomberna
skarpa.

Sjökortet visar bara det besättningen vet: navigatörens beräknade
position med osäkerhetsring, besticket och fixarna, plottlagets lösningar
(läge, fartvektor, avståndsosäkerhet) och bäringar utan lösning, isekolodets
lodningar och öppningar, huvudstabens positioner och egna torpeder. Allt ritas
där besättningen tror att det är, så kortet blir lika fel som besticket tills
nästa fix. Spelet går vidare medan kortet visas, och de senaste rapporterna
syns längst ner.

Order som bryter mot uppdraget eller saknar skäl frågar besättningen om en gång: dykning i fjorden
(övningen), ytläge när plottet har en fiende inom 6 sjömil, nödblåsning utan vatten i båten eller
djupfara. Samma order inom en minut verkställs; ett förslag du sagt ja till frågas aldrig.

Patrullen slutar aldrig för att vi ligger i ytläge. En jagare som ser oss kommer fram. I krig skjuter den med sina
kanoner: de första salvorna missar, så dyk när bryggan varnar. I fred och kris följer den oss och signalerar, utan att skjuta.

Spelet slutar om ubåten förloras, sänker jagaren,
när patrullen är slut kl 08:00 eller när kaptenen skriver `avsluta`. Då visas
en kort rapport: först vad som ledde dit ur facit, sedan starpoms berättelse om patrullen i tre till fem meningar, sedan tid i befäl, order, kontakter, torpeder, sjunkbomber,
skador och radio, och sist patrullen dag för dag: vad ni hörde, vad ni gjorde och de rapporter som betydde mest, med mer av dagens logg under ett tryck
(verkstaden visar de viktigaste händelserna). Resten av rapporten bygger på
loggboken (`sim/logbook.py`), alltså på vad besättningen rapporterat. Under
den står sambandet: hur många sambandstillfällen som fick en rapport, och hur
fel det vi rapporterade var mot sanningen (eget läge, kontakternas läge och
kurs). Felen visas bara här; staben får aldrig veta dem.

## Utveckling

Spelarna spelar i webbläsaren. Det här är för den som ändrar i spelet. Hur klienten är byggd och publiceras står i
`web/README.md`, servern i `docs/SERVER.md`, testerna och Actions i `docs/ARBETSSATT.md`, kalibreringen i `kalibrering/README.md`, varje system i
`docs/system/` och arbetsreglerna i `CLAUDE.md`.

Du behöver [uv](https://docs.astral.sh/uv/) (`brew install uv`), för klienten också Node, och en klon av repot:

```bash
git clone https://github.com/Thohig/silent-service-txt.git
cd silent-service-txt
uv run pytest             # snabba tester
uv run pytest --slow      # alla tester, även hela spel
uv run python web/bygg.py # startsidan till web/dist: klienten (om web/client är installerad), ljudet, ensamspelets paket
uv run python -m server --alla-origin   # serverns lobby, rummen och världens områden på port 8802 (--valj-hav: ?utveckling=1 får välja hav)
cd web/client && npm ci && npm run check && npm run e2e   # klienten: typer, vitest och Playwright
```

**Verkstaden** är terminalversionen i Textual (`ui/`). Den är det snabbaste sättet att prova en ändring i `sim/`, och
testerna och botarna använder den, men den är fryst sedan bytet till klienten (`docs/BYTET.md`): Världen och det som
kommer efter finns bara i klienten. Den är bara provad på macOS.

```bash
uv run main.py                     # huvudmenyn, slumpat frö
uv run main.py --scenario kuba     # hoppa över huvudmenyn (samma scenarier som ovan)
uv run main.py --seed 4            # reproducerbart scenario
uv run main.py --tyst              # utan ljud
uv run python -m server --tcp; uv run main.py --anslut   # ett rum över TCP på samma dator
```

Stäng med `ctrl+q`. I terminalen slår också `ctrl+t` av och på ljudet, talet (`say` på Mac) går genom samma
ljudeffekter som resten (telefon, skott) och sanningen (exakta positioner och TMA-lösningar) loggas till
`logs/truth-*.log`.

## Arkitektur

Spelet är samma `sim/` överallt: på servern för världen, i webbläsarens worker (Pyodide) för de äldre uppdragen och i verkstaden. `Sea` äger världen
(sanningen) och ett `Game` per båt (stationerna, kunskapen, rapporterna). Ett gränssnitt ser bara `GameView`: order in som text, färdiga vyer och rapporter ut.

```
sim/                 ren Python, ingen Textual
  world.py           SANNING: exakta positioner
  sonar.py           sensorn: enda bryggan sanning -> brusiga observationer
  knowledge.py       KUNSKAP: byggs bara från händelser på bussen
  tma.py             bäringsbaserad målrörelseanalys
  events.py          händelsebussen
  orders.py          orderregister (CommandSpec/CommandRegistry)
  reports.py         strukturerade rapporter + rapportfilter
  dispatch.py        KUNSKAP: rapporten till staben (innehåll, grupper, sändningstid)
  headquarters.py    KUNSKAP: huvudstaben, vet bara vad vi sänt
  phrases.py         frasbok: rapportdata -> svensk text
  game.py            tunn samordnare för en båt: tick, order, leverans
  sea.py             havet: världen och ett Game per båt, i samma steg
  protocol.py        snittet mot gränssnittet (GameView); remote.py, wire.py samma sak som JSON
  net.py             rummet: klockan, en plats per båt, sändningarna till klienten
  state.py           att spara: grafen som JSON, versionen och migreringarna
  en/                engelskan: fraserna, orderna och orden, vid gränsen mot spelaren
  environment.py     ljudprofil (språngskikt/arktis), ström, dygnsljus, sjögångens verkan
  war.py             KUNSKAP: krigsbedömningen inför kärnvapenrådet
  patrol_report.py   KUNSKAP: starpoms patrullrapport, först i slutrapporten
  patrullogg.py      KUNSKAP: båtens logg, sparad med båten
  berattelse.py      KUNSKAP: patrullen dag för dag, sist i slutrapporten
  weather.py         SANNING: vädret, sjögången som ändras mot prognosen
  ice.py             SANNING: packis, kölar, råkar, drift, kontakt med isen
  icemap.py          KUNSKAP: iskartan ur isekolodets lodningar
  scenario/          scenarier (en modul per scenario, common) och registret
  arctic.py          SANNING: drivstationen och den amerikanska ubåtens AI
  traffic.py         SANNING: civil trafik, leder och handelsfartygens AI
  air.py             SANNING: ubåtsjaktflyg, sonobojar och MAD
  buoys.py           SANNING: flygets bojfält medan det söker (världen)
  entities.py        fartyg, transienter, emissioner
  ownship.py         egen ubåt: reaktor, batteri, skrov, skador
  enemy.py           jagarens sensorer och beteende
  weapons.py         torpeder, sjunkbomber, skenmål
  firecontrol.py     skjutlösning (ren matematik på kunskap)
  chart.py           sjökortets ritelement; stationerna bidrar via chart_items()
  seabed.py          SANNING: bottentopografi; chart_copy() ger sjökortets bild (kunskap)
  pilotage.py        SANNING: lotsen; andra fartyg girar undan grunt vatten och land
  profile.py         djupprofilens element; stationerna bidrar via profile_items()
  systems.py         systemtavlans element; stationerna bidrar via system_items()
  overview.py        översiktens kontaktrader och lägesrader; stationerna bidrar via overview_items()
  periscope.py       periskopbilden: synlig del, vinkel på bogen, lanternor (kunskap)
  convoy.py          SANNING: konvojens ledpunkt, sicksack, formation och nödgir
  theatre.py         SANNING: krigsskådeplatsen: krigspatrullens uppgifter, telegrammen, hemkallelsen, följderna
  area.py            SANNING: världens områden: platsen, havet, kalendern, beredskapen
  campaign.py        SANNING: krigsskådeplatsen i världen: det som rör sig, stabens order per båt
  uppdrag.py         SANNING: stabens uppdrag i världen (isuppdrag, norska, forsta, samarbete, vilan)
  foljder.py         SANNING: vad en rapport leder till (svaret, lagesbilden, bevis, pejlplatsen)
  epok.py            SANNING: fred, kris och krig, och hur spelarna tippar läget; krisdagar.py dagarna, utbrottet.py kriget som kommer av sig självt
  overfart.py        vägen mellan haven; passteatern.py passen som spelas
  advice.py          rådens ordning: vilket förslag som går först
  rooms.py           avdelningarna: rummet kaptenen är i, som text och ljud
  goals.py           SANNING: uppdragsmålen och utfallen; facit.py vad som hände, efter slutet
  botkapten/         botkaptenen, medbåtarnas kapten: spelar genom GameView, aldrig sanningen
  radiogram.py       ett radiogram från staben: text, flaggor, position (scenarierna och krigsskådeplatsen)
  stations/          ett system ombord per modul
    base.py          Station: COMMANDS, on_order, update, say, suggest
    navigation/      kurs, fart, djup, bestick, fixar (tasks.py), ekolod, is, styruppdrag, väg ut
    engineering.py   maskin; damage_control.py skadekontrollen, trim.py trimmaren
    evasion.py       jaktens samlade råd; alert.py beredskap och stridslarm
    rooms.py         kaptenen går i båten; cabin.py hytten; passage.py överfarten
    sonar_room.py    sonar, transienter, aktiv sonar
    officer.py       radar, radarvarnare, kamera
    starpom.py       starpom har befälet: mandat, väckning, kaptenens väg till centralen
    periscope.py     periskopet i realtid: svep, titt, hålläge
    bridge.py        tornluckan och utkiken på bryggan i ytläge
    council.py       zampoliten och kärnvapenrådet: tre nycklar till kärnladdningen
    lookout.py       händelserna utkiken ser (plask, pelare, träffar), delad av bryggan och periskopet
    radio/           sambandstillfällen, långvåg (reception.py), rapporter och pejlrisk (sending.py), radiospaning
    plot.py          plottlaget
    torpedo_room/    torpedrum, laddning och torpederna i vattnet; eldledningen i firing.py
server/              flerspelets server (se docs/SERVER.md)
  app.py             lobbyn: websocketen, inträdet, rummen med kod (lobby.py)
  omrade.py          en process per öppet hav eller pass, och lobbyns sida av den
  sparande.py        havens sparfiler, kopiorna och arkivet
  varldslaget.py     det haven har gemensamt: datumet, läget, världens nummer
  granser.py         gränserna mot missbruk; sparrar.py, omplacering.py, hemkallade.py
  handelser.py       händelseloggen; statistik.py och admin.py (k114-admin) läser den
ui/                  Textual: verkstaden i terminalen (uv run main.py), fryst sedan bytet
  views.py           vyregistret: vyerna, orden som öppnar dem och Tab-ordningen
  audio.py           tal (talnivån: vad som läses upp), larm och hydrofonljud genom mixern (MixPlayer; reserv say/afplay)
  voices.py          rösterna: språk -> röst, uppläsning och rendering (macOS say)
  ambience.py        bakgrundsljud: mixer och slingor (sounddevice; output() väljer utgången)
  central.py         centralen i helskärm (Tab eller "central")
  central_render.py  centralen som bild (rummet, periskopet, snabbtelefonen; bara egna instrument)
  central_instruments.py centralens mätare: roder, visarnas tröghet, julgranen, braillemätarna
  logdrawer.py       loggboken som lager över vyerna (PageUp)
  overview_render.py sjökort, vattenfall, profil, kontakttabell, uppdrag och tavla på en skärm
  chart.py           sjökortet i helskärm
  chart_render.py    rastrering av sjökortet till tecken
  boat.py            vyn Ubåten i helskärm (djupprofil och systemtavla)
  boat_render.py     vyns layout efter fönstret
  cabin.py           kaptenens hytt medan starpom har befälet
  cabin_render.py    hytten, repeatrarna, Kasjtan-telefonen och dörren
  strips.py          telegramremsor i loggboken (ordern, staben, Radio Moskva, våra rapporter)
  profile_render.py  rastrering av djupprofilen och djupmätaren
  systems_render.py  genomskärning och paneler till tecken
  lookout.py         utsikten: periskopbilden eller bryggans panorama, efter läget
  periscope.py       periskopbilden i utsikten (utkikens senaste svep)
  periscope_render.py remsa, okular och händelser till tecken
  silhouettes.py     fartygens siluetter i braille (profiler i meter, vinkelstorlek), vattenpelaren
  bridge.py          bryggans panorama i utsikten (utkikens bild, varannan sekund)
  bridge_render.py   himmel, sjö, fördäck och kölvatten, föremålen med periskopets siluetter
web/                 webbklienten och dess verktyg (GitHub Pages; se web/README.md)
  bygg.py            bygger startsidan till web/dist: klienten, ljudet, ensamspelets paket, områdenas kort
  kortfiler.py       områdenas fasta kort (land, djupkurvor, fyrar) som filer som klienten hämtar (sim/chartfile.py)
  client/            webbklienten (TypeScript, esbuild): anslutning.ts, skarm.ts, vyer/, tal.ts, fonts/; e2e/ med Playwright
  worker.py          ensamspelet i klientens Web Worker (Pyodide), sim_paket.py packar det
  ljud.py            klientens ljud förrenderade; spela_in_radio.py Radio Moskva; typsnitt.py typsnittet
  typer.py           klientens typer ur dataklasserna (client/src/kontrakt.ts)
  fixturer.py        riktiga sändningar ur ett rum, som klientens tester spelar upp
  exportera.py       klientens ord, talets konstanter och formateringens provvärden (client/src/ord.json)
kalibrering/         botarna, mätningarna, oraklet och proven före och efter en utläggning
tests/               testerna; valj.py och ci.py väljer och kör dem
deploy/              serverns installation och utläggning
.github/workflows/   tester, mätningar och publicering (se docs/ARBETSSATT.md)
```

### Lägga till ett system

1. Skapa `sim/stations/<system>.py` med en klass som ärver `Station`.
2. Definiera ordertyper (`Order`-dataklasser) och `COMMANDS` med
   `CommandSpec(mönster, bygg, hjälptext)`.
3. Hantera dina order i `on_order` och kör löpande logik i `update`.
4. Rapportera med `self.say("system.händelse", {...data...})` och registrera
   fraser med `phrases.register({...})` i stationens modul, och de engelska i
   `sim/en/fras_*.py` (`tests/test_engelska.py` kräver dem). Föreslå åtgärder
   med `self.suggest(nyckel, typ, data, order="…", level=Level.…)` (`sim/advice.py`).
5. Vill stationen ta initiativ när kaptenen är tyst: returnera `Proposal`
   från `idle_proposals()` (prioritet 1 = viktigast). Vakthavande väljer.
5. Ska systemet synas på sjökortet: returnera element (`sim/chart.py`) från
   `chart_items()`, i beräknade koordinater och bara ur kunskap.
5. Ska systemet synas i djupprofilen: returnera element (`sim/profile.py`)
   från `profile_items()`, bara ur kunskap.
5. Har systemet egna instrument ombord: returnera element (`sim/systems.py`) från
   `system_items()`; en ny panel dyker upp i vyn Ubåten av sig själv.
5. Lägg klassen först i `DEFAULT_STATIONS`, och ge den åt sparade spel med en migrering
   (`_add_station` i `sim/state.py`). Game behöver inte ändras.

Stationer pratar med varandra via händelsebussen. Kunskapslagret
registreras före stationerna, så en station ser alltid uppdaterad kunskap.

### Utbyggnadspunkter

Ställen där spelet kan byggas ut utan att `Game` eller kärnan ändras:

- **Ett nytt system:** en ny station i `DEFAULT_STATIONS` (se ovan).
- **Rapporternas innehåll:** rapportfilter i `ReportQueue.filters` ändrar en rapports `data` innan den formuleras,
  och besättningens skicklighet går genom `CrewMember.effective_skill()`.
- **Något som ska reagera på rapporterna:** prenumerera på `ReportDelivered` på händelsebussen. Rapporten bär
  `type`, `data`, sin rang (`rank`, `spoken`) och den ryska repliken (`speech`, som bara verkstaden läser upp).
- **Talet:** i spelet läser webbklienten upp rapporterna med webbläsarens talsyntes (`web/client/src/tal.ts`, efter
  talnivån); i verkstaden i terminalen gör `ui/voices.py` det med macOS `say`.
- **Stabens order och telegram:** en ny uppgiftstyp är en ny gren i `sim/theatre.py`, i världen ett nytt slag i `sim/uppdrag.py`; världens havsområden är klasser i
  `sim/area.py` och `sim/campaign.py`.

## Om spelet

K-114 är en historisk simulering av kalla kriget i oktober 1962. Spelet hyllar inte Sovjetunionen eller dagens ryska stat. Upphovsmannen står på Ukrainas sida.
