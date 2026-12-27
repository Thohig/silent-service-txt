# Uppdrag: utläggning 18 (kaptenen, 2026-12-26: "gör 5, 6, 7, 8" ur en lista med förslag)

Utläggningen kräver kaptenens ja. Utläggning 17 går före.

## RK1. Råd som säger emot varandra
De krockar provköraren känner till: `skytt.KNOWN` och `docs/TODO.md`, *Provkörarens fynd* och *Fynden ur provet av övergångarna*. Reproducera, rätta det som går att belägga
på flera frön, stryk raderna i `KNOWN` och TODO. Det som redan är prövat och förkastat (TODO, *Prövat*) tas inte upp igen utan en ny idé: tio lugna minuter före
rapporten är avgjort. Inte fler förlorade båtar, inte färre lösta uppdrag. Byggs på det hopslagna 17, för filerna är desamma.

## GU1. Den som är klar med sin del får en ny order
Loggar kamraten ut med sin del kvar står uppdraget som pågående, och staben ger den som är klar inget nytt (`samarbete._coop_watch`, villkoret `both`; rättat för dem som valt
att segla ihop). Samma regel för stabens egna par.

## GU2. Staben får inte veta om en förlust i samma sekund
För dem som valt att segla ihop väntar ordet i 15 min (`samarbete._coop_gone`), och spanaren ställs in. Samma sak för stabens egna par.
## GU3. Högst 40 minuter på en kamrat som dröjer (kaptenen, 2026-12-27: "Ja, 40 minuter")
Den som är klar med sin del får en ny order efter 40 minuter också när kamraten är kvar i spelet och dröjer med sin. Samma gräns som för dem som valt att segla ihop.

GU1–GU3: tester på flera frön, sparfiler mitt i ett gemensamt uppdrag, inget om den andra kaptenen som inte får synas, raderna i TODO stryks.

## SB1. Sonarens brus
Ett bredbandsbrus i vattenfallet (`docs/historik/PLAN_VARLDEN_D3.md`, beslut 12): havets brus och vårt eget syns, svaga mål drunknar i det och stiger ur det. I sonarvyn och
instrumenten som finns; ingen ny vy, ingen ny order. Bruset kommer ur det hydrofonerna hör och avslöjar aldrig mer än sonar vet: inga spår av fartyg som sonar inte
kan höra. Spelets utfall ändras inte: samma fingeravtryck. Mät storleken till klienten, serverns processortid och sparfilen. Först ett förslag med
bilder, sedan bygget.

## LB4. Patrullen dag för dag också för den som var utloggad (kaptenen: "Ja, i utläggning 18", 2026-12-26)
Slutar båten medan kaptenen är utloggad får han i dag bara beskedet och facit i menyn. Berättelsen (`sim/berattelse.py`) ska gå att läsa där också. Båtens logg
(~23 kB) följer beskedet till lobbyn och sparas där tills han läst den, med samma gallring och tidsgräns som beskedet i övrigt; inget en kapten skrivit följer med.
`docs/SERVER.md` § 3 och sidan om det servern sparar uppdateras. På spelarens språk, dator och telefon. Äldre besked utan logg visas som i dag. Mät lobbyns fil och minne.
Byggs på det hopslagna 17 (loggboken). Förs in i `docs/uppdrag/utl18.md`.

## FT5. Fyra småfel i det första uppdraget (omgranskningen av utläggning 17)
- Den som svarar nej på starpoms påminnelse om uppdraget får rundturen först efter omkring 22 minuter. Ett nej där är ett nej till uppdraget: rundturen ska komma strax.
- När genomgången gett upp är starpom tyst i upp till 13 minuter. Rundturen eller ett besked ska komma inom någon minut.
- I Clyde håller regeln om jagaren också inne manöverprovet. Rundturen väntar medan sonar hör en jagare (kaptenens ja, 2026-12-27); manöverprovet ska inte försvinna med den.
- I `tid 5` kan ett annat råd tränga undan frågan, så att den tysta kaptenen får vänta 20 minuter på en order.
- Slutordets råd om en bättre bild sägs inte när staben godtagit rapporten och det var det korta uppdraget som gav färre bilder.
