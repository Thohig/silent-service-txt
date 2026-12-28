## 2026-12-28 – Radion föreslår inte långvågsdjupet medan en fara pågår

- **I spelet:** kommer långvågen in stympad medan en fara pågår (de har ekot, jakten, ett nära fartyg) och rådet om djup 40 och fart 3 skulle gå emot
  det som gäller då, säger radion bara beskedet: "Långvågen kom in stympad, farten över 3 knop och djupare än 40 meter. Vi lyssnar vidare på omsändningen."
  Inget förslag och inget att svara ja på. Förut kom "Föreslår djup 40 och fart 3" tolv sekunder efter att kaptenen följt vakthavandes "djup 130" mot pingarna.
- **Oförändrat:** utan fara kommer rådet som förut, också direkt efter ett annat råd (det är nästa steg i lyssnandet, `ANY`). Remsan med de oläsbara
  grupperna, omsändningen och en gång per fönster är som förut. Ingen ny fras: det är den som redan sades när djupet och farten var beordrade.
- **Varför så:** rådet kan inte vänta som andra råd (det sägs en gång per fönster, och omsändningen kommer ändå), och bara råden väntar, aldrig rapporterna
  (Rådens ordning). Under jakt sades förut ingenting alls när rådet gällde djupet: vakthavandes veto (`HUNTED_UP_DEPTH`) tog hela förslaget med beskedet. Nu sägs beskedet.
- **Var:** `ReceptionMixin._garbled_yields` (`sim/stations/radio/reception.py`): `Game.danger_now()` och rådets vanliga prövning utan `ANY`
  (`Game.advice_wait`, reglerna a, c och g). `tests/test_radio_vlf.py`. `Game` och `sim/advice.py` är orörda.
- **Fyndet:** provköraren 2026-12-28, Karibien i kris, två båtar, frö 1: `råd_vänds` och `råd_mot_varandra`. Faran var ekot (`echo`), som inget spärrar,
  så det var de följda rådens regler (c, g) som `ANY` gick förbi, inte (a).
- **Mätt** (`varldsorakel.run`, två båtar, ja-boten, 6 h, två spel åt gången): samma spel utan de två larmen, inga nya, båda båtarna kvar; 78 svar på
  förslag blev 75 och vakthavandes jaktråd 20 blev 19. Tjugo andra spel (Karibien kris frö 2–13, Karibien krig frö 1–4, Norska havet kris frö 1–4) är
  oförändrade: utfall, larm, antal rapporter och svar lika, och de tretton loggar som sparades före är lika till sista tecknet. Inga båtar förlorade
  före eller efter. Ett stympat telegram kom i ett av de tjugo (krig frö 3), utan fara, med rådet som förut: rättningen är alltså bara sedd i spel i det
  enda spelet med fyndet. Fingeravtrycket (scenarierna) är oförändrat.
