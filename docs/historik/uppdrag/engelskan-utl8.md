# Uppdrag: engelskan på den nya versionen (E6, första delen)

Översättningen E1–E5 är färdig på grenen `claude/blissful-carson-e34uaj` (uppdraget `docs/historik/uppdrag/engelska.md`, planen `docs/ENGELSKA.md`), men
den bygger på en äldre version. Sedan dess har mycket text kommit till: kaptenens hytt, beredskapen och stridslarmet, rådens ordning, medbåtarna,
krisen dag för dag, slutet ur facit, "Gå in i världen", båtflytten, spelarnas text, världskartan, mobilvyn, passen, 9.5 och 9.6.

1. Lägg din gren på `bygg/varlden` och slå ihop `origin/claude/blissful-carson-e34uaj` i den (cirka 18 filer krockar). Det nya spelets beteende
   gäller alltid; engelskan läggs ovanpå. Läs efteråt igenom de filer som slogs ihop utan krock: samma funktion kan vara ändrad på båda sidor.
2. Översätt det nya. `tests/test_engelska.py` säger vad som saknas; lägg inget i undantagen som spelaren kan se. Marint språk från 1962, kort och
   sakligt, samma siffror och samma kvalitet som på svenska. Orderna ska fungera på båda språken, och en vapenorder gissas aldrig.
   De gamla ordren som togs bort med hytten (`sov`, `gå mässen`, kortspelet) ska bort också på engelska.
3. Medbåtarnas botkapten läser vyernas svenska ord: hans vy ska förbli svensk också när kaptenerna i havet spelar på engelska. Skriv ett test.
4. Engelska texter laddas först när de behövs, så att startsidan håller gränsen. Pröva långsam förbindelse och byte av språk mitt i spelet.
5. `Spela` och hjälpen på engelska. Titta på bilder av alla vyer på engelska, dator och telefon: engelska ord är ofta längre.
6. Engelskan förblir **avstängd för spelarna** (`ENGELSKAN_FOR_ALLA` = false). Beslutet är att den blir standard utom för svenska, norska och
   danska webbläsare; lägg den kopplingen färdig och testad bakom flaggan, så att bara flaggan återstår.

Texterna för gemensamma uppdrag och signaler byggs samtidigt i en annan session (`docs/historik/uppdrag/samarbetet.md`). De översätts sist: rör inte de
delarna av spelet.
Utan `?sprak=en` ska allt vara oförändrat: samma fingeravtryck (`kalibrering/fingeravtryck.py`) och samma svenska skärmar.

## Ramar
- Utgångsläge: `bygg/varlden`, som är hopslagningen till utläggning 7. Den granskas nu och kan få rättelser: hämta `origin/bygg/varlden` på nytt
  innan du lämnar ifrån dig arbetet, och när den ändrats.
- Läs `CLAUDE.md` först. Rör inte `docs/KO.md`. Loggposter läggs som filer i `docs/andringar/`; bygg inte loggen.
- Kör inte hela sviten i Actions förrän den lokala sessionen säger att utläggning 7 är ute (kön). Snabba tester, `npm run check`, berörda långsamma
  tester och mätningar kör du själv. Behöver du mäta i Actions: högst en mätning i taget.
- Pusha bara till din egen gren. Öppna en pull request mot `bygg/varlden`, aldrig mot main. Slå inte ihop något och radera inga grenar.
- Ställ inga frågor till kaptenen: välj det bästa, och skriv valet och skälet i pull requesten.
- Nytt i det som sparas: migrering från sparformatet på `bygg/varlden`. `EPOCH` och `BOATS` rörs aldrig; `kalibrering/sparprov.py` ska ge felkod 0
  (också med `--egen`), så att världarna inte börjar om.
- Startsidan högst 1 000 000 byte.

## Klart
`tests/test_engelska.py` grön utan nya undantag för synlig text, en hel patrull genomspelad på engelska utan svensk text i rapporter, vyer, telegram
och slutrapport (skriv ett prov som letar efter å, ä, ö och svenska ord), och pull requesten listar osäkra översättningar.
