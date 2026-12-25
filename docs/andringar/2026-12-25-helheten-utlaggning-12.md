## 2026-12-25 – Slutgranskningen av utläggning 12 som helhet

- **Posten vid uppdateringen:** hade besättningen redan sagt att bevakningen är klar när servern uppdaterades, och staben inte hunnit avgöra den, blev
  uppdraget missat. Radion antecknar det nu för staben när en äldre båt läses in, och säger inget nytt till kaptenen.
- **Högtalaren i hytten:** hade telefonen redan satt tiden till 1 utan att kaptenen svarat, och högtalaren sedan ropade, gällde en annan kaptens tid 10 medan
  båten var i fara. Nu går havet i tid 1 som utlovat.
- **Starpoms två lappar** med `direktiv posten` säger inte längre emot varandra: när områdets kant hindrar oss lade han först "vi kommer inte närmare
  posten" och fem minuter senare "som närmast 4 sjömil" i samma fart. Nu gäller det han sagt tills farten ändras eller målet har gått förbi.
- **Sparfilens ljud** (`sim/ljudminnet.py`) kommer tillbaka precis som de var, också None, tider med decimaler och `True` för sig från `1`. Filerna är desamma för
  det spelet skriver i dag.
- **Namnen i sjökortets kant** letar bara efter en plats längre in när den intill är upptagen. Förut byggdes alla platser på kortet vid varje ritning: på en
  5K-skärm kastade ritningen fel, och på en stor skärm tog den tiotals millisekunder.
- **Klart till strid för en okänd ubåt** i krig gäller också när det är en kamrat som sonar inte hunnit känna igen (2,5–4 sjömil isär: 10 av 20 frön, förut
  1 av 20). Bara beredskap, aldrig vapenråd. Kaptenens beslut: det behålls.
- **Var:** `RadioStation._note_old_post`, `DirectiveMixin._no_closer` och `_way_said`, `ljudminnet._column`, `Room._judge`, `inat` i
  `vyer/kortritning.ts`. **Tester:** `test_uppdrag.py`, `test_hytten.py`, `test_i_hytten.py`,
  `test_sonar_view.py`, `sjokortsgrund.test.ts`.
