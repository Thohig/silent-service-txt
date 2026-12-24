## 2026-12-24 – De gemensamma uppdragen och lampan efter granskningen
- **I spel:** i mörker säger vakthavande bara det utkiken ser. Ligger stabens läge för en av våra vid lanternorna säger han att det kan vara hon
  och föreslår anropet; annars inget råd, men `signalera S-3` går ändå, och svarar hon får båda namnet. Frågar staben om ett gemensamt uppdrag
  och en omplacering på en gång gäller ett `ja` till radion alltid uppdraget. Skrivet: `staben ja om uppdraget`, `staben ja om omplaceringen`; bara
  `staben ja` går när en fråga väntar, och väntar två frågar radion vilken. Knapparna säger vilken fråga de svarar på.
  Två ja till avledningen ger nu alltid ett uppdrag: avledaren får gå upp till 15 nm till sin plats, och går avledningen (eller konvojen) ändå inte
  ger staben vakten och säger varför. Förut blev svaret "DET BLIR INGET GEMENSAMT UPPDRAG" i 23 av 24 fall i Norska havet.
  Resten av granskningen: svarstiden till staben räknas för var och en från när den hörde frågan (den som hörde den nio minuter senare fick
  bara en). Avslutar staben frågan för att den andra sagt nej får vi veta det och förslaget försvinner; förut lovade radion en order som aldrig
  kom. Blir avledningen vakten ligger ingen styrka kvar i havet. `signalera` mot en amerikansk ubåt säger att hon är amerikansk. Vid
  signalknapparna på kontakten står vem signalen går till. Torpedrummets varning säger inte längre "ligger nära None" när skottet går på en kurs.
- **Var:** `CoopMixin._coop_begin`, `DECOY_REACH_NM`, `Pair.instead_of` (`sim/samarbete.py`); `LampMixin._lamp_sighted`, `_near_ours` (`sim/stations/lamp.py`); `CoopAnswer`, `MoveAnswer` och `MovesMixin.resolve` (`sim/stations/radio/`);
  `web/client/src/vyer/signalknappar.ts`.
- **Prövat:** granskarens skript (`natten.py`, `omrostning.py`, `blir_det.py`: 0 avslag i alla haven, sex frön) och ett test per fynd. För fynd 4–10: `kvar.py` (0 av 128 med fartyg kvar), `fraga.py`, `polaris.py`.
- **Kvar:** en signal eller ett uppdrag röjer genast att kamraten är sänkt (fynd 7). Det är avsiktligt tills vidare.
