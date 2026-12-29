## 2026-12-29 – En anfallsorder när målet just är tvärs är skjutläget, inte en jakt ikapp

- **I spelet:** ligger vi i skjutläget med konvojen tvärs och kaptenen beordrar `anfall S-x` igen, svarar navigatören "Kapten, vi är i skjutläge.
  Konvojen är tvärs nu, vi ligger 1,8 sjömil om babord om …". Förut räknade han fram ett nytt skjutläge framför konvojen: "I 3 knop hinner vi inte.
  I 14 knop är vi i skjutläge om 57 minuter, kurs 062" och "Föreslår fart 14 för att hinna till skjutläget", en minut efter att kaptenen följt
  hans "fart 3, tyst medan de kommer", och en och en halv minut senare "konvojen har redan passerat oss".
- **Orsaken:** `_attack_step` (`sim/stations/navigation/steering.py`) hade en lucka mellan "i skjutläge" (målet tvärs om 0–8 min) och "passerat"
  (vi mer än 0,3 sjömil bakom, `ATTACK_PASSED_NM`). I luckan, en dryg minut för en konvoj i 16 knop, gick en ny order vidare till `approach`, som
  la skjutläget framför ett mål som redan var förbi tvärs. Rådet om farten är ett följdråd på kaptenens egen order (`Level.ORDER`), så regeln om
  att stå fast (`sim/advice.py`, c) prövade det inte.
- **Regeln:** vid ordern (också ett ja till navigatörens `anfall S-x`) räknas målet som tvärs nu när det är förbi tvärs med mindre än
  `ATTACK_PASSED_NM` och vi ligger inom 2,5 sjömil från dess väg: `nav.attack.arrived` med `abeam`, styruppdraget slutar och anfallet räknas som
  pågående (`attack_pending`), men kortare än de fem minuter som följer på ett vanligt skjutläge: tiden räknas från när målet var tvärs, så i
  16 knop är det upp till 67 s kortare, och mot ett mål under cirka 3,6 knop kan det vara över redan när rapporten sägs (motgranskningen). Då föreslås inte fart 3 ("tyst medan de kommer"), men skjutdjupet om vi
  ligger djupare än torpederna går ut. Stegen var 30:e sekund på väg mot skjutläget är orörda. Ingen ny fras: "tvärs nu" i den som fanns (svenska,
  engelska "abeam now", ryska).
- **Var:** `sim/stations/navigation/steering.py` (`_attack_step`), `sim/stations/navigation/phrases.py`, `sim/en/fras_navigation.py`,
  `tests/test_zigzag.py` (två nya test, fyra fall, alla faller utan rättningen), `docs/system/scenarier.md` (Anfall).
- **Fyndet:** provköraren på grenen `larm-362` (frö 363 i övergångarna), larmet `råd_vänds` i "anfall norska krig framme ut 363", OWN37 20:20:03:
  `nav.suggest.attack_slow` (fart 13 ⇒ 3) och en minut senare `nav.suggest.attack_speed` "fart 14". Verktygsboten beordrar anfallet igen varannan
  minut när navigatören inte styr mot skjutläget, och 20:20:00 föll ordern i luckan.
- **Felet är äldre än grenen:** spelat om i en molnsession (Linux) gav spelet samma rapporter rad för rad och samma larm tre gånger på
  `origin/larm-362` och tre gånger på den utlagda `e2f73192`; ingen av grenens commits rör det. Att den utlagda versionen inte larmade i nattens
  körning (på en Mac) säger alltså inget om grenen. Varför den inte larmade är inte belagt: förklaringen som stod här, att spelet går en annan väg
  på en Mac, stämde inte i motgranskningen, där samma spel på den här Macen gav samma larm på samma sekund som i molnsessionen (övergångarna ut och
  vila går annars inte alltid att spela om lika, `docs/TODO.md`).
- **Mätt** (molnsession, Linux, före är `origin/larm-362`, efter med rättningen, samma frön): spelet där felet hittades ger samma rapporter fram
  till ordern 20:20:00 och sedan "vi är i skjutläge. Konvojen är tvärs nu", inget råd om farten, och larmet är borta (inget nytt). Verktygsboten i
  krig, 9 h, Karibien och Norska havet frö 1–8 (16 spel, 144 h, med `HavsOrakel`): sänkta 0 ⇒ 0, avgjorda anfall 4 missade ⇒ 4 missade, förlorade
  båtar 0 ⇒ 0, jagad 3 544 ⇒ 3 544 min, larm 4 ⇒ samma 4 (`säker_men_fel`); raderna är lika, för ordern föll aldrig i luckan där (ett spel av 16
  nådde ett skjutläge). Anfallets övergångar i Norska havet i krig, frö 1–4 (framme och svar med hytten och ut: 4 stammar, 16 övergångar, 3 skott):
  samma rapporter rad för rad och samma två larm (båda kända). Fingeravtrycket är oförändrat. Rättningen bärs av proven, inte av mätningen:
  läget är sällsynt, och inget av de 36 jämförda spelen utom det hittade kom dit.
- **Kvar:** en order i samma lucka när vi ligger mer än 2,5 sjömil från målets väg räknar fortfarande fram ett skjutläge framför målet (inte sett
  i något spel). Träffar gick inte att mäta: ingen bot sänkte något på någon sida.
- **Motgranskat (samma dag, på Mac; rättningen höll, inget rättat):** fyndets spel spelat om före (41ded1c7) och efter: larmet `råd_vänds`
  20:20:03 finns före och är borta efter, inga nya. Åtta nya frön (364–371, framme och svar med ut och hytten, 32 övergångar per sida): sju lika i
  navigatörens anfallsrapporter, utfall och larm; frö 370 föll i luckan en gång till (före "I 9 knop är vi i skjutläge om 46 minuter, kurs 054.
  Det kräver turbinen" två minuter efter "tvärs om ungefär 2 minuter" och sedan 25 minuter tyst efter konvojen; efter "Konvojen är tvärs nu, vi
  ligger 2,1 sjömil om styrbord"). Tvingad order i 51 lägen: före och efter skiljer bara i luckan. De fyra nya testfallen faller utan rättningen.
  Inte prövat: konvojscenariot, Karibien, skjutboten, ett ensamt mål på TMA-lösning, och om ett skott från "tvärs nu" träffar. Fyra anteckningar
  står i `docs/TODO.md` (Utreda): anfallet pågår kortare i luckan, "tvärs nu" nästan i kölvattnet, den korta framryckningen som föll bort när vi
  är snabbare än målet, och jakten ikapp långt efter passagen när baskursen inte är känd.
