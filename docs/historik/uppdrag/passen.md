# K-114: spelbara pass (V4)

## Bakgrund

K-114 är en textbaserad ubåtssimulator i realtid (Python 3.12, `sim/`, `server/`; spelarnas klient i TypeScript, `web/client/`), sovjetisk atomubåt i oktober 1962. Repot är Thohig/silent-service-txt. Kaptenen (användaren) har beslutat en sammanhållen värld med fyra hav (väg A, `docs/historik/PLAN_EN_VARLD.md`). Gemensamt läge och datum (V1, V2) samt uppdragen 9.2 och 9.3 är klara och på main. Samtidigt byggs uppdragen 9.4–9.6 på kaptenens dator (mest `sim/uppdrag.py`, `sim/campaign.py`, `sim/radiogram.py`, radion) och världskartan med mobilvyn i en annan molnsession (`web/client/`). Grenarna granskas och slås ihop på kaptenens dator. Servern har 1 GB minnesgräns och 1,5 kärnor, och det höjs inte utan kaptenens ja. En sammanslagning till main lägger ut spelet hos spelarna och får aldrig göras härifrån.

## Uppdrag

Bygg V4 (spelbara pass: Björnöpassagen och GIUK) på en egen gren, delstegen a–f i ordning, med en commit och push efter varje.

Utgångspunkt: grenen `bygg/varlden` på origin (samma commit som main just nu, `8f4df58`). `git fetch origin bygg/varlden` och lägg din gren på den.

Läs först: `CLAUDE.md`, `docs/historik/PLAN_EN_VARLD.md` (avsnittet V4, Riskerna, Kaptenens svar: alla nio förslagen gäller, och uppdraget V4 sist), `docs/SERVER.md`, `docs/system/scenarier.md` (Överfarten), och filerna som uppdraget räknar upp. Planen säger att V4 byggs efter V3; kartan byggs nu samtidigt i en annan session, så hoppa över båten på världskartan och skriv vad kartan behöver.

Följ uppdraget i planen punkt för punkt:
a) hydrofonlinjen med valfritt håll, eget djup och larm per båt
b) området `bjorno`, `sim/passteatern.py` och `kalibrering/passet.py`, med mätningen och minnesprovet
c) resan delad med `PASS_LEGS`
d) servern med två listor och 4 platser i passen
e) `giuk` på samma grund
f) lasten med fyra hav och två pass

Mål och stopp: ja-boten högst 1 av 16 förlorad i ett pass i krig. Barents till Clyde i krig: verktygsboten högst 1 av 16, ja-boten högst 2 av 16. Lasten under 900 MB i värsta omstarten och under 1,2 kärnor med tolv kaptener i tid 10. Nås inte målen i b efter rimliga justeringar: följ planens reservvägar i ordning, och hjälper inte de, rapportera siffrorna och bygg inte servern.

Regler: allt spelaren ser är svenska, med ryska fraser enligt `CLAUDE.md`. Spelaren räknar aldrig själv; sanning och kunskap hålls isär. Scenariernas fingeravtryck är oförändrat, ingen ny slump i `sundet` eller Clyde. `BOATS` är 8 i haven och höjs aldrig. Världarna ska inte behöva börja om: höj inte `sim.state.EPOCH`; skulle det behövas, stanna och fråga. Kärnladdningen är förbjuden också i passen, och krisen tippar aldrig på ett enda skott. Rör så lite som möjligt av `sim/campaign.py`, `sim/uppdrag.py` och `web/client/`, eftersom andra bygger där. Kontrollera de historiska uppgifterna om passens bevakning mot källor innan texterna skrivs, och skriv vad som är osäkert.

Prov: testerna i planen (processen och lobbyn dödade i varje led av resan med alltid exakt en båt, sparat mitt i passet, krigsutbrott i passet, full värld efter första halvan, gammal klientsida), `uv run python tests/valj.py`, `kalibrering/sparprov.py --fran 8f4df58`, långa mätningar i Actions (`kalibrering/matning_ci.py`), och hela sviten i Actions (`tests/ci.py` med `alla=1`). Grenar `test/*` och `matning/*` får pushas; ta bort dina egna efteråt om det går. Rättar du mot vissa frön: bekräfta på nya frön.

Klart: granskat och rättat av dig själv, dokumentationen (`docs/ANDRINGAR.md`, `docs/SERVER.md`, `docs/system/scenarier.md`, `kalibrering/README.md`, `CLAUDE.md`) i takt, och en pull request mot `bygg/varlden`, ALDRIG mot main. Slå inte ihop något och lägg inte ut något. Avsluta med siffrorna, vad som är osäkert och vad som återstår för kartan och mobilvyn.

Kräver något ett nytt beslut av kaptenen: bygg det som går utan det och fråga. Avsluta commits med raden: Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
