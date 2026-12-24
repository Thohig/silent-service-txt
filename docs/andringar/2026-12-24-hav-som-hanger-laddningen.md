## 2026-12-24 – Ett hav som hänger: medan det läses in, och när den siste går

- **I spel:** en kapten med sin båt i ett hav som fastnar medan det läses in kan inte längre byta hav och få en båt till; han får "servern
  hann inte svara" och kan försöka igen. Fastnar ett hav som aldrig öppnats kommer de andra ändå in i de andra haven. Ett hav som bara är
  långsamt dödas inte för att dess ende kapten tröttnat och gått: det får spara klart, och inget går förlorat.
- **Var:** `server/omrade.py`: `Areas.unheard`, `boat_of`, `_silent`, `AreaProcess.wind_down` och `gone` (`close` dödar efter 20 s bara när lobbyn
  stänger eller havet startas om från en kopia), `START_TIMEOUT_S` 60 ⇒ 20 s. `server/app.py`: spärren i `Server._new_sea`, prövad igen när
  ordern går. `docs/SERVER.md` § 3. Test: `tests/test_hangt_hav.py`.
- **Mätt** (granskningens skript, en körning var, lokal server): byte av hav medan det gamla hänger i inläsningen två båtar ⇒ nej och en båt.
  Första öppningen av nord3 hänger: Clyde, staben och Norska havet nej efter 60 s ⇒ inne efter 22–24 s. nord3 hänger när den siste går:
  de andra haven inne efter 20–22 s ⇒ 8–9 s. Tyst i 35 s med en ensam kapten: dödad och tillbaka vid havets tid 1 i stället för 14 ⇒ lever,
  och havets tid 51.
- **Kvar:** startas ett hav om från en kopia (`k114-admin starta-om`) och nästa process hänger redan medan den läser in sig, går det inte att
  veta vems båtarna är, och de andra haven väntar tills den dödats (180 s).
