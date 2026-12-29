## 2026-12-29 – "Fler skador" ropas högst tre gånger i minuten

- **I spelet:** under ett sjunkbombsanfall säger maskin skadorna efter haverilarmet som "Fler skador!", en läcka eller en svår skada redan 10 sekunder
  efter raden före. Efter tre sådana rader väntar den fjärde tills en dryg minut gått sedan den första av dem (65 s), också när den bär en läcka, och
  säger då allt som kommit under tiden på en rad. Ingen skada blir osagd, de två första läckorna i ett anfall sägs lika fort som förut, och ingen ny
  fras.
- **Felet:** sedan haverilarmet ropas en gång per anfall och läckan fick den korta väntan (2026-12-28) kunde raden komma var 10:e sekund så länge
  bomberna föll. I Clyde i krig (två båtar, frö 1) ropades "Fler skador!" 21:49:08, 21:49:17, 21:49:49 och 21:49:59: fyra larm på 51 sekunder, det
  sista 10 sekunder efter det tredje. Varje rad bar nya skador, men det fjärde ropet på en minut är tjat medan kaptenen undviker, och det han behöver
  av det (vatten kommer in, skotten är stängda) har han då redan hört två gånger.
- **Valet:** raderna glesas i stället för att oraklets `upprepar` lärs att rader med olika innehåll inte är upprepning. Larmet mäter rop per minut,
  och raden är ett larm med ljud (`alarm=True`): ett undantag hade gömt just det handprovet 2026-12-20 klagade på (12 skadelarm på en minut). Kostnaden
  är att en läcka efter den tredje raden kan vänta längre än de ~12 s granskningen krävde (se Mätt).
- **Var:** `EngineeringStation.update` och `_say_damage_batch` (`sim/stations/engineering.py`): `damage_more_ts` minns de tre senaste raderna,
  `DAMAGE_MORE_N` 3 och `DAMAGE_MORE_PER_S` 65 (65 och inte 60 för att raderna sägs 0–2 s olika fort, `CrewMember.report_delay`). Klassvärde, så
  äldre sparfiler läses utan migrering. `tests/test_damage.py` (ett nytt test, som faller utan rättningen). Regeln står i `docs/system/besattning.md`
  och siffrorna i `kalibrering/README.md`. `Game`, `World` och oraklet är orörda.
- **Fyndet:** provköraren 2026-12-28 på grenen (`skytt.py haven läge=fullt`, "clyde krig borta 1"): `upprepar` (damage.more 4 gånger på 51 s).
- **Mätt** (molnsession, Linux, samma frön före och efter, sanningens skador antecknade ur `OwnShip.alert`): fyndets spel (6 h): larmet borta och
  inget nytt, 3 haverilarm och 5 "Fler skador" före och efter, 10 av 10 skador sagda, den fjärde raden sagd 21:50:10 i stället för 21:49:55 (läckan på den
  väntade 15 s mot 0, en lätt skada 21 s mot 6), ingen båt förlorad. Clyde krig frö 18–31 (två båtar, ja-boten, 3 h): alla 14 spelen lika i allt
  (utfall, oraklets tre larm, och alla 54 skaderaderna på samma sekund): haverilarm 29, "Fler skador" 25, 57 sagda av 62 sanna, tre båtar förlorade,
  längsta väntan för en läcka 10 s, tätast 3 rader på 60 s. Jagad med nej-boten frö 40–55 (`skytt.run_pair`, 4 h, 16 spel): också lika i allt, alla 154 skaderaderna på samma sekund: haverilarm 105, "Fler skador" 49, 175 sagda av 176 sanna, sex båtar förlorade, längsta väntan för en läcka 10 s, tätast 2 rader på 60 s, ett larm av oraklet (samma).
- **Inte mätt:** inget av de 30 andra spelen hade ett anfall med fyra rader inom 65 s, så väntan för en läcka efter den tredje raden är bara sedd i
  fyndets spel (15 s); i värsta fall är den 47 s till dess raden sägs (tre rader på 20 s och en läcka strax efter den tredje: regeln räknar från
  när raderna sägs, 45 s, och besättningens 0–2 s kommer ovanpå).
- **Motgranskat (samma dag, på Mac; rättningen höll, inget rättat):** i konstruerade mönster på den riktiga stationen sägs aldrig fler än tre rader
  på 60 s (150 slumpade mönster, 1 214 läckor och svåra skador: tätast 3, förut 6), ingen skada blir osagd medan båten lever, och sparning mitt i en
  serie ger samma rader på samma sekund. Värsta väntan för en läcka eller svår skada är 47 s (förut 13–14 s; 995 av de 1 214 väntade under 10 s, 7 mer
  än 40 s). I 88 nya spel (Clyde krig frö 100–131 och 200–213, Karibien krig frö 200–205, jagad med nej-boten frö 100–135) höll regeln aldrig en
  rad: längsta väntan för en läcka 10 s, tätast 3 rader på 60 s, så hur ofta en läcka får vänta i ett verkligt spel är fortfarande inte mätt.
  Priset som inte stod här förut: sänks båten medan raden väntar sägs den aldrig, och det fönstret är nu upp till 47 s mot cirka 13 (läcka 31 s
  efter haverilarmet, sänkt 39 s senare: osagd nu, sagd förut). Under ihållande beskjutning blir rytmen tre rader med 10 s mellan och sedan cirka
  44 s tystnad, om och om. Båda står i `docs/TODO.md`.
