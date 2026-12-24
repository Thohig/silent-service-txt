# Uppdrag: Kennedys tal till nationen (KT1; kaptenen: "Ja, med hans röst", 2026-12-24), utläggning 10
- Ett klipp ~60 s ur originalinspelningen (22 oktober 1962 kl. 19 i Washington = 23.00 UTC): robotarna, karantänen, varningen till Moskva.
  Aldrig en konstgjord röst. Rätten och källan ska stå i web/README.md. Nedladdningen kräver kaptenens ja (fil, källa, storlek).
- Krisens början flyttas från 19.00 till 23.00 UTC (`epok.CRISIS_W` 86400 -> 100800): godkänt. Kontrollera krisdagarna, pågående världar och sparfiler, mätningarna.
- Antennen uppe: radiomannen säger till, klippet hörs genom kortvågsbruset, svensk översättning i loggen (engelsk text i den engelska versionen).
  Spelas igen i radiohytten. På djupet: kort sammanfattning när antennen kommer upp. Tystnar vid larm, väntar när fienden är nära.
  Tid snabbare än 1x: klippet får inte sinka de andra i havet.
- Radio Moskva svarar dagen därpå.
- Sanning/kunskap isär, talnivåerna gäller, svenska och engelska, tester, dokumentation, loggpost.
- KÄLLAN: JFKWHA-142-001, John F. Kennedy Presidential Library, Public Domain (läst på bibliotekets sida av kaptenen)
  sha256 2070f4eaac1d…). Originalet: kaptenens dator (rör det inte). Lägg inte hela filen i repot, bara klippet.
- Macen har varken ffmpeg eller taligenkänning: `afconvert` till wav, hitta ställena genom att rikta in talets text mot pauserna (t.ex. `say` + DTW i numpy),
  klipp i pauserna. Kaptenen lyssnar på klippet och godkänner innan det läggs ut: bygget kan inte höra själv.
