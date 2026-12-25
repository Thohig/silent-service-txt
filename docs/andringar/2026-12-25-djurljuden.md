## 2026-12-25 – Djuren vid bankerna

- **I spel:** i gryningen och skymningen kan sonar höra ett svagt ljud utan propellrar och maskin nära en bank: valar, eller i Karibien räkor som
  knäpper med klorna. Han säger att han lyssnar, och en stund senare vad det är: "Inget fartyg, jag släpper det." Tystnar
  det innan han vet säger han det, och ligger en kontakt åt samma håll säger han att den är något annat. Högst två gånger på en patrull,
  med minst åtta timmar emellan, och aldrig medan de jagar oss eller en fara pågår. Ljudet blir ingen kontakt i plottet och ger aldrig stridslarm,
  råd eller en rad till staben. I vattenfallet står `≈` (djur, i teckenförklaringen) medan han lyssnar, och det hörs i hydrofonen: två nya ljud, syntetiserade som de andra.
- **Gamla frön:** djuren drar ur egna slumpströmmar. Alla 24 scenarier i 30 minuter (ett frö) och sex av dem i tre timmar (två frön) ger samma
  rapporter, lägen och vyer som före, utom djurens egna rader, som kom i ett av de tolv längre spelen.
- **Sparfiler** från före går att läsa. Ett hav som redan pågår får inga djur förrän det byggs om.
- **Struken idé:** stjärnfix i skymningen, som redan finns (`navigation/fixes.py`).
- **Var:** `sim/wildlife.py`, `SonarStation._animal`, `sim/stations/animals.py`, `synth_whale` och `synth_shrimp` i `ui/audio.py`, `web/ljud.py`,
  klientens `klang.ts` och `transienter.ts`. Beskrivet i `docs/system/hav.md`, Djurljuden. Tester: `test_wildlife.py`.
