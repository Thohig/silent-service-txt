# Uppdrag: de första tio minuterna (FT1–FT4; kaptenen, 2026-12-26: "bygg de första tio minuterna")

Mätt samma kväll på 78 spel med det första uppdraget: ingen hann sända en rapport till staben på tio minuter, och den som sade ja till allt fick rundturen och manöverprovet först.

Starpom frågar om det första uppdraget före rundturen och manöverprovet. Vid ja kommer stabens order inom tio sekunder. Fartyget ligger 4–5 sjömil bort, och väntan mellan stegen kortas. Den som inte svarar på en minut får samma lugna uppdrag av staben, men båten rör sig aldrig utan ett ja. Ingen ny order, vy eller system, och inget nytt sparat fält väntas.

Jag har lappat ihop förslaget i minnet och mätt det; arbetskopian är orörd. Karibien, tid 1, ja på allt, fred/kris/krig.

**Svar efter 8 s, 48 spel**
- Uppdraget börjar efter ca 53 s i median.
- Första kontakten kom i alla spel inom 127 s (median 107–114 s).
- Rapporten börjar sändas: median 517–532 s. 42 av 48 hann inom 600 s, den sista kom efter 722 s. I dag hann 0 av 78.
- Alla 48 löstes med starpoms slutord. Ingen båt förlorades inom 20 min.

**Svar efter 20 s, 24 spel**
- Alla sände, median 613–649 s. Bara 6 hann inom 600 s, den sista kom efter 909 s.

**Kaptenen svarar aldrig, 36 spel**
- Kontakt inom 10 min i alla (median 5–6,5 min), men inom 3 min bara i 2.

**Andra haven, ja på allt, 8 frön i fred och 8 i krig, löst i dag mot nytt**
- Clyde 16 mot 16 av 16, Norska havet 14 mot 16 av 16. Uppdraget tar oftast 9–14 min i stället för 18–29.

Kontakten och de första råden ryms alltså i ett besök på tre minuter för den som svarar. Tio minuter till rapporten håller för den som svarar raskt, inte för den som läser i lugn takt.

## Bortvalt, och varför

- **Bara ny ordning:** räcker inte. De tidigare proven gav 14–16 min till rapporten.
- **Fartyget på 4–5,5 eller 5–6 sjömil:** 4–5,5 gav 31 av 48 inom tio minuter, 5–6 gav ojämna tider och två misslyckade genomgångar. De proven hade delvis andra väntetider.
- **Hoppa över giren:** snabbast, men 10 av 30 spel misslyckades, och lärdomen om avståndet försvinner.
- **Bara en titt i periskopet, alltid (LOOKS_N = 1):** ersatt av en smalare regel som kräver en lösning att rapportera.
- **Ändrade NEAR_NM, PAUSE_S och LOOK_S:** behövs inte för resultatet.
- **Hålla inne telegrammen om egna ubåtar:** de säger vilka vi inte får skjuta på. Uppgiften läggs först i stället.
- **Låta rådet om smygmotor vänta:** mitt veto hade ingen verkan i provet, rådet kom ändå omkring tio sekunder före starpoms förklaring. Vinsten är för liten för att röra rådens ordning.
- **Starpom föreslår `tid 5`:** ett nytt råd som ändrar takten, med larm och andra kaptener att ta hänsyn till. Behövs inte för kontakten.
- **Skälet i förslagsrutan:** kräver ändrat kontrakt och nya referensbilder. Bristen syntes i rundturen, där fliken byts på telefonen; den kommer nu efter uppdraget.
- **Kortare inledning, hemlig order och hjälptext:** eget ärende, håller inte kontakten borta.

## Stegen

- **FT1.** Steg 1, ordningen och ordern genast. `OFFERS = (FIRST, TOUR, TRIAL)` i harbor_officer.py och samma ordning i `ERBJUDANDEN` (minbat.ts). Under isen (`first_ice()`) behålls dagens ordning, för där tar uppdraget en timme eller mer. Fyra följder måste med: (a) `_shown_around` är falsk när `FirstMissionOfficer.wanted`, annars håller de andra frågorna inne ordern i upp till 25 min; (b) `_at_sea` flyttar fram `offer_t` medan uppdraget är begärt, pågår eller väntar på svar (`sent_t`), så att ingen rundtur frågas mitt i; (c) `_declined` sätter `offer_t` till 15 s också för FIRST; (d) vid `wanted` blir `orders_t` högst nu + 8 s, medan `ORDERS_S` = 90 s står kvar för alla andra. I `first_orders` läggs telegrammet med uppgiften först; de om egna ubåtar följer direkt efter. `first.offer` kortas och säger att båten visas efteråt. Tester: order inom 15 s från ja fast rundturen är kvar, ingen rundtur mitt i, nej ger rundturen inom 30 s, nej till allt ger en vanlig uppgift, isen som förut. De tester som låser ordningen skrivs om medvetet, och boten i kalibrering/forsta_uppdraget.py ska neka frågorna vid namn, inte `OFFERS[:2]`.
- **FT2.** Steg 2, uppdraget på omkring tio minuter. forsta.py: `FIRST_NM` 6–8 till 4–5 och `FIRST_WIDE_NM` 5–9 till 3,5–6,5. Fart, avstånd till örlogsfartyg och avstånd till andras uppdrag ändras inte. first_mission.py: `FIRST_LEG_S` 180 till 60, `LEG_S`/`LEG_MOST_S` 240/600 till 90/150. Mörkret: såg periskopet inget och har plottet redan en lösning som går att rapportera (`contacts_of`) går vi till rapporten 45 s efter första titten; saknas lösning gäller dagens tre tittar. Tidsuppgiften i frågan blir 'tio till femton minuter' (isen som i dag). Kvaliteten kommer ur datan som nu; starpom lovar aldrig att plottet vet avståndet. Mät alla fyra haven och skedena före och efter i Actions och uppdatera tabellen i kalibrering/README.md.
- **FT3.** Steg 3, den som inte svarar. Har frågan stått 60 s utan svar och utan någon annan order från kaptenen, och `offer()` fortfarande säger att det går, ger staben det lugna uppdraget i stället för den vanliga första uppgiften. Staben ger ändå order oombedd; båten rör sig aldrig utan kaptenens ja, och `nej` leder till de andra frågorna och en vanlig uppgift som i steg 1. Frågan tas bort tyst, utan raden 'Förslaget gäller inte längre'. Gäller inte under isen och aldrig den som seglar ihop med någon (`offer()` ger då None). Egen commit som kan strykas utan att röra resten. Tester: tystnad, en kapten som ger egna order, larm mitt i minuten, par, sparat mitt i minuten.
- **FT4.** Steg 4, vägen in och orden (bara klienten och texter). Datorns meny: ett klick på den rad som redan är markerad går vidare som Enter, och dubbelklick får inte starta två gånger. Fjärrskrivaren: första klicket skriver klart ordern, nästa tar befälet, och klick den första halvsekunden räknas inte. Raden 'Flera båtar i samma hav' visas bara när en annan kapten är inne; finns inte uppgiften i det klienten redan får stryks raden hellre än att kontraktet ändras. Oöversatt på nybörjarens väg: 'INGEN KAPTEN ÄR DÄR NU', steget 'lyssna' i uppdragsrutan och telefonens 'avd'. Tester: vitest, e2e för klick och dubbelklick, test_engelska och test_engelsk_patrull; bildprovet i Actions.

## Mål

- Alla tider räknas från inträdet genom serverns egen väg (Area.enter): Karibien, tid 1, 16 frön i vardera fred, kris och krig. Bot som säger ja till allt efter 8 s om inget annat står.
- Frågan om det första uppdraget: median högst 25 s (provet 23,5 s; i dag 768–898 s för den som säger ja till allt).
- Stabens order: inom 15 s från ja, och uppgiften är det första telegrammet i alla spel (i provet, utan omordningen, var den först i 10 av 48).
- Första kontakten inom 180 s: minst 46 av 48 (provet 48 av 48; i dag 2 av 48).
- Rapporten börjar sändas inom 600 s: minst 38 av 48, och alla inom 800 s (provet 42 av 48, längst 722 s; i dag 0).
- Svar efter 20 s: median högst 680 s i varje skede (provet 613–649 s).
- Löst av staben med starpoms slutord: minst 46 av 48 (provet 48 av 48). Clyde och Norska havet inte sämre än i dag på samma frön.
- Längsta tid mellan två frågor före rapporten: median högst 200 s (provet ca 181 s; i dag 630 s).
- Kaptenen som aldrig svarar: kontakt inom 10 min i minst 90 % (provet 36 av 36; i dag 3 av 48 på 15 min).
- Nej till uppdraget: rundturen erbjuds inom 30 s (provet 26–27 s efter frågan, i 6 av 6 spel).
- Oförändrat: scenariernas fingeravtryck och kontroll.py mot baslinjen; Barents som före ändringen.

## Risker

- Den som läser långsamt hinner oftast inte rapportera på tio minuter: 6 av 24 vid svar efter 20 s. Botarna läser inte, så provet visar att vägen går att klara, inte att någon förstår den eller stannar längre.
- Bilden blir oftare svag eller uteblir. Den togs i 22 av 48 spel: 3 gånger god, 19 gånger osäker. Staben godtar rapporten ändå, men slutordet blir oftast 'vi gick sakta' och ett råd om mörkret eller avståndet. Se om slutordets råd känns rätt när det var uppdraget som var kort.
- Clyde i krig: tre av åtta genomgångar tog 65–71 min i provet, troligen för att jakten höll kvar slutordet. I dag slutade två av åtta med förlorad båt, i provet ingen; det är för få spel för en slutsats. Mät jakten efter sändningen i alla hav innan steg 2 slås ihop.
- Barents är inte provat. Därför behålls dagens ordning där, men `FIRST_LEG_S` och de andra tiderna gäller bara fartyget, inte råken; bekräfta det med ett test.
- Kortad `orders_t` gör att `reading()` slutar tidigare, så brådskande telegram om kris och krig kan komma under starpoms första steg. Sonars samlade pingrapport (110 s) räknar också med 90 s. Pröva ett läge som tippar just efter inträdet.
- Steg 3 kan ge uppdraget åt en kapten som bara läser länge. Han förlorar inget, men fartyget går förbi medan han läser. Som provet är gjort stoppar varje egen order efter frågan automatiken.
- En ny kapten som går inom en minut utan att svara räknas som tillfrågad och får rundturen först nästa gång, som i dag. Ordet `första uppdraget` finns kvar.
- Rundturen kommer sent: i median drygt fyra minuter efter slutordet (57–349 s). Den som går tidigare har aldrig fått vyerna visade.
- Inbjudna kamrater: frågan stryks som i dag för den som seglar ihop, nu först i raden. Den kända luckan i docs/TODO.md består. Kör test_paret.py; det är inte gjort.
- Sparfiler: inga nya fält väntas, och `EPOCH` och `BOATS` rörs inte. Hav sparade mitt i erbjudandena behåller sin gamla ordning, och ett pågående uppdrag får de kortare tiderna. Behöver steg 3 ett fält läggs det på klassen, som `offers`.
- Flera kaptener samtidigt, avtalsläget, webbläsaren och testsviten är inte körda med ändringen. Omordningen av telegrammen, de nya texterna och hela steg 4 är inte provade.
