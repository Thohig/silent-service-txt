# Uppdrag i molnet: resten av utläggning 15 (kaptenen: fortsätt i molnet, 2026-12-26)

Utgångsgren: `test/utl15-moln` (= utläggning 14, dokumentstädningen, Suliko borta, och det ogranskade i AN1 och AN2). Hela uppdraget: `docs/uppdrag/utl15.md`.

## Gäller alla tre delarna

- Lägg din gren på `test/utl15-moln`. Läs `CLAUDE.md` och systemdokumentet för det du ändrar. Committa och pusha efter varje steg.
- Pull request mot `test/utl15-moln`, **aldrig mot main**: en push dit lägger ut spelet hos spelarna. Slå inte ihop något. Aldrig `git push --force`.
- Repot är offentligt: inga hemligheter, inga uppgifter om spelare. `CLAUDE.md` och servern ändras inte.
- Håll dig till din dels filer. Rör du en fil som en annan del äger: så lite som möjligt, och skriv det i pull requesten.
- Mät parat på nya frön, före och efter, med orsaken visad. En ändring som höjer förlusterna tydligt, ändrar svårigheten eller ett tidigare beslut
  byggs inte: lämna den och skriv siffrorna.
- Nya fraser: engelsk och rysk. Tester på flera frön; över 1 s märks `slow`. Loggpost i `docs/andringar/2026-12-26-….md`; `docs/ANDRINGAR.md` rörs inte.
  `docs/TODO.md`: stryk det som är rättat.
- Låt en egen granskare (en underagent som inte byggt det) försöka fälla resultatet på nya frön, och rätta det den hittar.
- Prov: de snabba testerna i din miljö, sedan hela sviten i Actions på slutversionen. Fråga inte om bevakning av pull requesten.
- Beskedet i pull requesten: vad som byggts, siffrorna, valen, vad som inte är provat.
- De avbrutna byggarnas skript ligger i `docs/uppdrag/utl15-skript/` (`REPO` och `ARBETE` är platshållare för sökvägar). De ska bort före
  utläggningen: använd dem, men bygg inget på dem.

## Del 1. Råden (AN1, de åtta larmen, HE1)

Äger `sim/stations/attack_hold.py`, `evasion.py`, `officer.py`, `sim/advice.py` och `kalibrering/anfallsrad.py`.

1. **AN1** är byggt men inte färdigmätt och inte granskat (`55f550b5`, `726ae218`, `519a695f`). Kör `kalibrering/anfallsrad.py` parat mot `0f741c17`: minst 30 anfall på
   nya frön (det avbrutna provet gällde 201–245). Krav: fler skott och lösta anfall, och förlusterna inte tydligt högre. Granskaren prövar särskilt sjunkbomber, torped i vattnet, jagare
   på anfallskurs, fred, den som inte har anfallsorder, och råd som vänds.
2. **"Fara utan råd", 8 larm** från natten: bevakning clyde fred svar vila 360; fyrar krig ja 9; inspelning clyde krig framme vila 360; inspelning clyde krig svar vila 360;
   jagad krig ja 9; linjen krig ja 16; spaning karibien kris svar hytten 360; svansen krig ja 7. De återskapas exakt på `0f741c17` med `kalibrering/skytt.py haven`. Var båten verkligen i fara
   utan råd, och varför? Rätta de riktiga felen, och falsklarmen i oraklet.
3. **HE1** efter AN1: rapporten väntar medan en helikopter pingar nära (`utl15.md`). Mät först.

## Del 2. Sonaren och skiktet (AN2, AN3)

Äger `sim/stations/sonar_room.py`, `sim/stations/layer.py` och `tests/test_pingtakt.py`.

1. **AN2** är rättat men inte färdigmätt och inte granskat (`6116418d`). Visa på många frön: färre falska larm om ökad pingtakt, och inget sant larm (en jagare som verkligen fått kontakt)
   som försvinner eller kommer tydligt senare. Pröva helikoptrar, flera jagare i olika bäring och bäringar som korsas. Sonaren får inte veta mer än den hör.
2. **AN3**: mät marginalen under skiktet (i dag 6–10 m) mot 10, 15 och 20 m: fler hav, natt och dag, krig och fred, parade frön. `skikt_mat.py` spelar armarna, `skikt_ana.py`
   sammanställer, och `skikt_hall.jsonl` är de första raderna. Ändra bara om mätningen visar en vinst utan högre förluster. Annars: skriv resultatet i `kalibrering/README.md` och lämna värdet.

## Del 3. Larmens rättningar (LA1)

Underlaget är `docs/uppdrag/utl15-larm.md`. Äger `sim/campaign.py`, `sim/sea.py`, `sim/ownship.py`, `sim/stations/radio/`, `first_mission.py`, `freighter.py`, `steps.py`, `trim.py`,
`kalibrering/orakel.py` och `varldsorakel.py`.

1. **Rätta, med test:** radions påminnelse medan navigatören mäter öppningen (också `_closing_warning`); fristen för DUEL och DECOY förnyas när telegrammet hörs; det första uppdragets påminnelse
   vänder inte ett nyss följt råd; gamla kvitton efter vilan; fastnat djuproder skriver inte över kaptenens order (granskarens variant, **inte** utredarens).
2. **Mät först, bygg bara vid vinst:** fraktens hysteres och samma villkor ned som upp nära en trolig jagare (andelen lösta fraktuppdrag); sjögångsrådet mot en kort titt (hur länge tornet syns, förlusterna).
3. **Oraklet:** de falsklarm som granskaren bekräftat, så snävt att ett äkta fel fortfarande larmar. Testa båda hållen.
4. Kör nattens fall igen och visa vilka larm som är borta, och `matning_ci.py haven läge=snabbt` före och efter.
