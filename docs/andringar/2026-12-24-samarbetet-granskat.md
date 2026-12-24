## 2026-12-24 – De gemensamma uppdragen och lampan efter granskningen
- **I spel:** i mörker säger vakthavande bara det utkiken ser. Ligger stabens läge för en av våra vid lanternorna säger han att det kan vara hon
  och föreslår anropet; annars inget råd, men `signalera S-3` går ändå, och svarar hon får båda namnet. Frågar staben om ett gemensamt uppdrag
  och en omplacering på en gång gäller ett `ja` till radion alltid uppdraget. Skrivet: `staben ja om uppdraget`, `staben ja om omplaceringen`; bara
  `staben ja` går när en fråga väntar, och väntar två frågar radion vilken. Knapparna säger vilken fråga de svarar på.
  Två ja till avledningen ger nu alltid ett uppdrag: avledaren får gå upp till 15 nm till sin plats, och går avledningen (eller konvojen) ändå inte
  ger staben vakten och säger varför. Förut blev svaret "DET BLIR INGET GEMENSAMT UPPDRAG" i 23 av 24 fall i Norska havet.
- **Var:** `CoopMixin._coop_begin`, `DECOY_REACH_NM`, `Pair.instead_of` (`sim/samarbete.py`); `LampMixin._lamp_sighted`, `_near_ours` (`sim/stations/lamp.py`); `CoopAnswer`, `MoveAnswer` och `MovesMixin.resolve` (`sim/stations/radio/`);
  `web/client/src/vyer/signalknappar.ts`.
- **Prövat:** granskarens skript (`natten.py`, `omrostning.py`, `blir_det.py`: 0 avslag i alla haven, sex frön) och ett test per fynd.
