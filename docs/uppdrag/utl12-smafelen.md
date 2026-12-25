# Uppdrag: de kända småfelen (utläggning 12; kaptenen: ja, 2026-12-25)

Alla punkter står utförligare i `docs/TODO.md`. **Pröva först att felet finns kvar** (flera är från 22–23 december), rätta det med ett test som
faller på koden före, och stryk raden i TODO. Finns det inte kvar: stryk raden och skriv det i loggposten. Kräver ett fel ett nytt beslut eller en
större ombyggnad: låt det stå och skriv varför.

## SM1. Det spelaren läser
1. Lutningen i instrumentbandet klipps i breda fönster (1600 och 1920 punkter).
2. Namnen i sjökortets kant skrivs över skalstrecket och rutnätets siffror, och långa namn klipps.
3. "Kaptenen borta, starpom för" sägs också medan havet väntar in den som nyss försvunnit: säg att vi väntar.
4. Loggboken är tom efter en omladdad sida: minst telegrammen ska komma tillbaka (utan ny text från spelare, `docs/SERVER.md` § 3).

## SM2. Sambandet, botten och navigatören
1. Gamla sambandsrader efter vilan, och stabens anmärkning på tider då båten vilade.
2. Kursen kvitteras medan båten ligger på botten.
3. "Fören ligger an, föreslår back 2" när vi just lättat från botten. Går båten akterut under bomber på det rådet är det mer än ett småfel: ta det först.
4. Radions råd med ett djup som en senare order gjort gammalt.
5. Fart 3 för flytkabeln när båten bara passerar 43 m på väg upp.
6. Övningsduellens stabsläge som kan hamna nästan på oss.

## SM3. Råden som krockar, och starpom
1. Paren under "Provkörarens fynd" (`skytt.KNOWN`): kanten och sonar, `sök råk` i nyisen, `fart 4` och marschfarten, skiktet och titten, plottets ben,
   `fart 8` och `fart 3`, upp för rapporten efter helikoptern. Rättat par ⇒ raden bort ur `KNOWN`. Hör ihop med SM2.4–5: samma byggare efter SM2.
2. Samma råd om och om igen fast kaptenen sagt ja, och fart 4 kvar i 30 minuter.
3. Starpoms girar när kaptenen är utloggad i ett anfall: mät, och rätta bara om avståndet till eskorten inte blir sämre (utläggning 11:s siffror).
4. B-36 som hålls nere: staben säger det varje gång. Glesa telegrammen.

5. Två små fynd ur slutgranskningen av utläggning 11 (`sim/stations/report_ascent.py`): `_note_send_question` räknar rådets typ, inte rapporten, så ett nej
   om ett fartyg spärrar också rapporten om nästa; ta med beteckningen, men en rapport som byter mål får inte förlänga tiden utan gräns. Och `_note_no`
   bokför nejet på den senast tillagda rapporten i stället för den kaptenen svarade om.

## SM4. Resten av de kända felen (kaptenen 2026-12-25: "kolla samtliga", rätta dem som kan verifieras)
Varje punkt får ett eget besked: **bekräftat** (frö och klockslag, eller ett test som faller) och rättat, **bekräftat men inte rättat** (varför),
eller **går inte att återskapa** (vad som provats). Rätta aldrig på misstanke.
1. Havet står stilla medan det sparas (S10): mät längden först, sedan TODO:s ordning. En fil som inte går ihop är värre än en paus.
2. Uppdragsråd som kommer och dras undan mellan två jaktlarm.
3. Färre rapporter om fartygen efter rådens ordning (53 av 128 mot 60): fler frön, och orsaken.
4. Torpeder utan beredskap före, från en ubåt sonar inte är säker på (`duell-kort`, 6 av 16).
5. Vraket under jakt: skadar rådet att lägga sig där?
6. `direktiv posten`: starpom hinner sällan ikapp styrkorna i Norska havet. Han ska åtminstone säga det.
7. Packisen: upp och ned för ofta.
8. Staben och radion oense om båten är framme vid posten (5 nm från det sanna läget mot 3,5 nm efter besticket).
9. En jagare 5–6 nm bort vid inträdet i ett hav.
10. Väntläget, `sänd kort rapport` och plottets ben tätt efter kaptenens nej.

Ändrar en rättning spelets svårighet eller ett tidigare beslut av kaptenen: mät, låt bli att ändra och fråga.

## SM5. De två schemalagda körningarna på utläggning 10 som föll (natten till den 25 december)
1. `tester` 51764519450: `e2e/flytt.spec.ts:23` i webkit. Omdirigeringen gick, men ordern i ensamspelet ur adressen kom inte på 180 s, två försök. Samma
   commit var grön vid pushen. Är det provet, runnern eller ett riktigt fel i Safari? Höj inte bara tidsgränsen.
2. `provkorare` 51749441185: 60 larm på 3138 speltimmar (`råd_vänds` 24, `råd_mot_varandra` 13, `fara_utan_råd` 10, `samma_råd` 5, `låg_fart_kvar` 4,
   `stilla` 2, `tjatar` 2). Sortera: riktiga fel, oraklets fel, kända. Hör ihop med SM3. Allvarligast: faror utan råd.

## Inte med
Städningen av de ryska replikerna (inget fel), mobilprovet på en riktig telefon (kräver en telefon), serverns last (tidigast 27 december) och
"Beslut som väntar på kaptenen".

## Klart
Granskat av någon annan än byggaren, inga öppna stora fynd. Hela sviten grön (`alla=1 bilder=1`), `kontroll` som baslinjen, provköraren utan nya
oförklarade larm, sparfilerna från det som är ute går att läsa. Svenska och engelska. Utläggningen kräver kaptenens ja.
