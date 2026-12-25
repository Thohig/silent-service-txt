## 2026-12-25 – Staben väljer havet, inte spelaren (UT9)

- **I menyn:** "Välj hav själv" och de fyra havsraderna är borta, på dator och telefon. Kvar är "Fortsätt i …" för den som har en båt ute, annars "Gå in i
  världen" med havet och skälet. Världskartan har en egen rad och är bara till att titta på. Texterna som bad spelaren välja hav säger nu att staben ger er en ny
  båt, på båda språken. "Ny båt" efter slutrapporten går också genom staben.
- **Servern avgör:** ber klienten om ett hav (en äldre sida, en egen websocket) kommer spelaren in ändå, dit staben vill, och får veta varför. Den som har en båt
  ute kommer alltid till den, också i ett pass eller på väg mellan två hav. Det klienten säger om sig själv (ny, senaste havet) väger inte mer än det servern vet.
- **Ett undantag, för båten som väntar:** är havet fullt när båten kommer fram kan spelaren lämna den i menyn ("Lämna B-59"), och staben ger en ny i ett
  annat hav. Förut gjorde han det genom att välja ett annat hav, och hytten lovar det.
  En klient från före ändringen får frågan om den väntande båten när den ber om ett annat hav, som förut.
- **Granskat:** en fristående granskare fann att den som lämnade en väntande båt fick två, när havet staben valde först sa nej i sista stund. Rättat,
  och servern minns nu också havet dit spelaren själv tog båten, så att nästa båt inte hamnar där igen.
- **Turordning mellan lika bra hav:** staben hade alltid flest uppdrag i samma två hav, så Clyde och Barents kom nästan aldrig. Nu får haven båtar i tur och
  ordning, i samma mån som staben har uppdrag där. Med tjugo inträden såg en ensam spelare förut aldrig alla fyra haven, nu alltid; med tolv spelare
  73 %. Sällskap går fortfarande först, Barents aldrig första gången, och aldrig samma hav igen när ett annat är lika bra. Tabellen: `kalibrering/README.md`
  (Vart staben skickar båtarna).
- **Proven och verktygen** får välja hav med `python -m server --valj-hav`, som inte går att starta på den riktiga servern. Provet efter utläggningen går in som
  en spelare, dit staben skickar det.
- **Det servern sparar:** en ny fil, `turordning.json`, med ett tal per hav. Inget nytt om spelaren på disk; havet han sist skickades till står bara i minnet.
- **Var:** `server/intradet.py` (`Turns`), `Server._staff_sends`, `_his_sea`, `web/client/src/meny.ts`, `kalibrering/intradet_fordelning.py`. **Tester:**
  `tests/test_staben_valjer.py`, `web/client/test/intradet.test.ts`.
