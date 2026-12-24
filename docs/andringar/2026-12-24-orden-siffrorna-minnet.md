## 2026-12-24 – Kaptenens egna ord, siffror ur andra alfabet och en webbläsare utan minne

- **Era egna ord sparas inte i havet (S9):** ett felskrivet `kurs mott <ord>`, och platsen i `kurs mot <ord>` per telefon till starpom, låg kvar i havets fil,
  i kopiorna och i arkivet. Nu minns besättningen bara platsens namn som kortet har det. Känner den inte platsen frågar navigatören
  "Menade ni "kurs mot …"?", och svarar ni ja: "vi har ingen position för den platsen", med platserna han känner till. Ett citat i ett svar som inte hunnit sägas sparas
  inte heller. Orderna i journalen är som förut.
- **De gamla filerna:** ett hav rensas när det öppnas, och arkiven och de äldre kopiorna när texten stryks, också frågan som just ställts
  när filen sparades, frågan som väntar bakom ett larm och starpoms lapp om telefonordern. **Efter utläggningen:** kör
  `k114-admin rensa-arkiv --ja` en gång till, så rensas också arkiven som redan finns.
- **Siffror ur andra alfabet (L2):** `eld s-٣` kopplade bort kaptenen. Nu svarar besättningen "Kapten?", som på allt annat den inte förstår, i alla order med tal.
  Det gäller också det som råkade fungera förut (`kurs ０９０` med breda siffror).
- **Webbläsaren nekar sidan sitt minne (L9, den delen):** sidan stod kvar på "K-114 laddar …". Nu går det att spela, och menyn säger att
  webbläsaren inte minns båten eller valen när sidan stängs. Detsamma när minnet är fullt.
- **Var:** `CommandRegistry.own_words`, `Game.own_words`, `Station.place`, `reports.without_quote`, `sim/own_words.py`, `CommandSpec` (`re.ASCII`),
  `web/client/src/forvaring.ts`. Prov: `tests/test_spelarnas_text.py`, `tests/test_orders.py`, `test/forvaring.test.ts`, `e2e/varlden.spec.ts`.
