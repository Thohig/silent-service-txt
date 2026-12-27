## 2026-12-27 – Facit och dagarna också när hela världen slutar (VS1)

- **I spelet:** var du utloggad när hela världen slutade (kriget, avtalet) säger menyn nästa gång varför, och visar facit för din egen patrull och patrullen dag för dag, som när bara din båt slutar. En gång,
  på svenska eller engelska. "B-59 kallades hem från Norska havet medan ni var borta: krisen löstes, och världen har börjat om." Förut stod bara varför, i den nya båtens logg.
- **Gäller alla hav**, också båtar som vilade och dem i ett pass. Spelar andra klart i havet lever din båt tills de är färdiga, och du kan gå ombord. En båt på väg mellan haven följer med till den nya världen, som förut.
- **Oförändrat:** den som är inne ser slutet som förut. En ändring som gör att det gamla havet inte går att läsa ger bara varför.
- **Rättat på vägen:** i det hav som självt nådde världens slut fick den som var utloggad inte ens veta varför. Lobbyn läste havets ägare när de redan var strukna (`slut_med_varlden`).
- **Också när något går sönder:** dör servern medan du läser slutet ombord väntar beskedet i menyn; förut fick en ensam kapten en ny båt utan ett ord. Ett gammalt hav som hänger eller fäller processen
  när det läses in hindrar inte den nya världen: det prövas en gång (två om processen dog), och sedan börjar havet om. Går en båts slutrapport inte att bygga får de andra sina ändå.
- **Var:** `Area._world_ends`, `_lost_away`, `_restart` och `Areas.unread` (`server/omrade.py`), `Game.end_with_world`, `Server._taken` och `LostPlace` (`server/app.py`), `varld` i `overgivna.json`. LB4:s väg i övrigt.
  Beskeden för ett stängt hav görs när det öppnas första gången i den nya världen, så slutet kostar inget. `EPOCH` är oförändrad, och ingen migrering behövs.
- **Mätt:** fyra fulla hav, 32 båtar, fulla loggar, öppnade samtidigt: 1,1–2,1 s mot 0,3–1,0 förut, högst 8 MB mer minne som mest, 24 kB per besked. I ett öppet hav 0,8–1,0 s. Lobbyn svarade inom 43 ms.
  Med åtta ombord i ett fullt hav står det still 0,14 s när världen slutar, och 0,1 s per kapten som läst klart (Mac).
- **Prov:** `tests/test_varldens_slut.py`, och en riktig server med 32 båtar som dödades mellan slutet och inloggningen, i två flikar.
