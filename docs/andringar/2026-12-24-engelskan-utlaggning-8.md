## 2026-12-24 – Engelskan, E1–E5 (avstängd för spelarna)

- **I spel:** med `?sprak=en` i adressen är hela spelet på engelska: rapporterna, orderna (`course 090`, `depth 60`), menyn,
  handboken, scenarierna, telegrammen, slutrapporten, vyerna och serverns besked. Ryskan är kvar i texten och talet; det som
  lästes på svenska läses av webbläsarens engelska röst. Utan `?sprak=en` märks ingenting (`ENGELSKAN_FOR_ALLA` i `sprak.ts`).
- Två kaptener i samma hav kan ha var sitt språk, och orderraden förstår båda språken.
- **Var:** `sim/en/` (fraser och ordbok), `net.Seat`, `web/client/src/ordbok.ts` och `sprak.ts`. Allt om bygget i `docs/ENGELSKA.md`.
- **Mätt:** fingeravtrycket oförändrat; 23 hela spel med engelsk plats (alla scenarier och haven i världen) utan svensk text.
- **Tester:** `tests/test_engelska.py` faller på varje ny text för spelaren som saknar engelska.
- **Rättat efter granskningen (två varv):** "Menade ni …?" gissar på engelska bara för den som valt engelska (den svenske kaptenen fick
  förslag på "land", "tanken" och "isen"); stympade telegram saknar samma ord på båda språken; starpom ser att `course 090` är hans
  `kurs 090`, och känner nu också igen svenska skrivsätt av samma order (`f 5`, `djup 100 m`, `stopp` mot `fart 0`); text satt ihop av flera värden, versaler och skärmläsarens ord har engelska. Klienten provas på engelska genom alla
  vyer (`web/client/test/engelska.test.ts`).
- **På den nya versionen (utläggning 8, 2026-12-24):** allt som kommit sedan E5 har engelska: hytten, direktiven och tiden till en händelse,
  telefonen och högtalaren, rådens ordning, passen, världskartan, kamraterna, krisen dag för dag, uppdragen i Barents och Norska havet,
  menyn där staben väljer havet, och slutrapportens facit. Orderna för sömnen, mässen och korten svarar att de är borta, också på engelska.
- **Tester:** `tests/test_engelska_text.py` (hela rader som de skrivs) och `tests/engelsk_patrull.py` (en bot spelar patruller på engelska och
  läser allt spelaren ser; `tests/test_engelsk_patrull.py`), `tests/test_engelska_medbatar.py` (medbåtarnas syn är alltid svensk) och
  `web/client/e2e/engelska.spec.ts` (långsam förbindelse, byte av språk mitt i spelet, ingen klippt text).
- **Spela på engelska:** `docs/PLAYING.md`, länkad från README.md; orderna i den prövas.
- **De gemensamma uppdragen och signalerna (KM2, KM3):** stabens fråga och order, avledningen, signalerna med radio och lampa, övningstorpederna och
  knapparna har engelska. Orderraden förstår `signal B-59 hunted`, `signal S-3 thanks`, `signal B-59 off`; orden står i `sim/en/order.py` (`SIGNAL`).
