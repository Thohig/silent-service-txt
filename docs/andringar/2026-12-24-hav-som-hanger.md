## 2026-12-24 – Ett hav som hänger stänger inte de andra

- **I spel:** slutar ett havs process svara går det att gå in i de andra haven och att ladda om sidan där, som vanligt. Förut kom ingen in
  någonstans, och det gick inte över av sig självt. Den som har sin båt i det hängda havet känns igen och får aldrig en andra. Efter en minut
  byts processen, och kaptenerna är tillbaka i sina båtar, högst fem spelminuter tidigare (den senaste sparningen).
- **Var:** `server/omrade.py`: ett lås per hav (`Areas._locks`), svaret ur läget bredvid filen (`_silent`), `AreaProcess._watch` (`HUNG_S`,
  `LOAD_HUNG_S`). `server/app.py`: staben prövar nästa hav, och en båt på väg väntar. `docs/SERVER.md` § 3. Test: `tests/test_hangt_hav.py`.
- **Mätt** (`hangt_hav.py`, frö 6, nord3 stoppad): ny kapten till Norska havet nej efter 60 s ⇒ inne efter 7 s, till Clyde inget svar på
  83 s ⇒ inne efter 7 s, Norska havets egen kapten tillbaka nej efter 60 s ⇒ inne efter 8 s; nord3 öppnas igen efter 60 s.
