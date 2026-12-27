## 2026-12-26 – Den som inte svarar får det lugna uppdraget ändå (FT3)

- **I spelet:** har starpoms fråga om det första uppdraget stått i en minut (på kaptenens klocka, också i `tid 5`) och kaptenen inte skrivit något alls, ger staben det lugna uppdraget i stället för den vanliga första uppgiften.
  Frågan försvinner utan ett ord, telegrammet kommer, och starpom säger att staben gett oss det, att vi håller kurs och fart tills kaptenen svarar, och att `första uppdraget slut`
  ger lugn och ro. Kurs, fart och djup ändras aldrig utan ett ja.
- **När det inte gäller:** under isen, när kaptenen skrivit något efter frågan (då väntar vi på honom som förut, högst fem minuter), med starpom i befälet, och för den som seglar ihop med
  en annan kapten. Ett larm drar tillbaka frågan, och när den kommer igen börjar minuten om. Ett `ja` eller `nej` som kommer just när frågan försvinner räknas ändå.
- **Var:** `HarborOfficer._no_answer` och `_late_answer` (`UNANSWERED_S`), `FirstMissionOfficer.give_unasked`, `accept`, `decline` och fältet `unasked` (på klassen: äldre hav läses som förut), frasen
  `first.declined`. Boten `stum` i `kalibrering/forsta_uppdraget.py`.
- **Mätt** (Karibien genom serverns egen väg in, `tid 1`, 16 frön i fred, kris och krig, en kapten som inte säger något): uppdraget i alla 48, första kontakten inom tio minuter i 46
  (median 268–347 s). Den som svarar får exakt samma spel som utan steget, i 48 av 48.
- **Känt:** den som bara läser länge får uppdraget, och fartyget går förbi medan han läser. I Clyde går navigatörens grundråd före frågan: där kan uppdraget dröja 5–15 minuter, eller utebli.
