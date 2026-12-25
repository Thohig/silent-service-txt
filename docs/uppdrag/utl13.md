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
