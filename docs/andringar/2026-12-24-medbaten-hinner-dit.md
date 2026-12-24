## 2026-12-24 – Medbåten skickas bara mot det hon hinner, och två råd som krockade

- **I spel:** rapporterar ni en jagare eller en patrullbåt i fart skickar staben ingen medbåt efter den längre: hon går i 8 knop. Hon skickas mot konvojer,
  tankfartyg och transportfartyg, till posten på en ubåts väg, och mot annat som går i högst 8 knop. En annan kapten skickas som förut, och är ni lediga kan
  ni få målet själva. Går ingen säger staben det: "INGEN ANNAN BÅT I NÄRHETEN KAN GÅ DIT". Högst en gång i timmen och en gång om samma mål, och bara om
  rapporten inte lett till något annat (ett bevis räknas före, liksom stabens svar i duellen och det första uppdraget) och ingen annan har order om målet.
- **Mätt** (`kalibrering/rapportens_vag.py`, Karibien och Norska havet, fred och krig, frön 1–4): medbåten fann målet i 1 av 16 spel, både före och
  efter. Jagarna är borta ur uppdragen, men transportfartygen går i 10–16 knop, också fortare än hon. Siffrorna i `kalibrering/README.md`.
- **Råden:** plottet ber inte om ett nytt ben medan sonars gir för att lyssna akterut väntar på svar, högst 2 min (Norska havet: "kurs 065, fart 4", och 17 s
  senare "kurs 185").
- **Provköraren:** `låg_fart_kvar` räknar bara den låga fart besättningen föreslagit och kaptenen följt. Larmet i Karibien kom av att boten själv
  beordrat fart 3, en halv minut före sonars råd om fart 4.
- **Slutrapporten:** `KeyError: 'own_err_nm'` kom av rapporter som ett prov skrev för hand, aldrig av radion. Ett test vaktar varje slags rapport.
- **Var:** `sim/svaret.py` (`_staff_can`, `_nobody`, `_say_nobody`, `_place_has`), `stations/plot.py` (`_sonar_turns`), `stations/baffles.py` (`turn_pending`),
  `kalibrering/orakel.py` (`_slowed_by_advice`). Tester: `test_svaret.py`, `test_rad_krockar.py`, `test_orakel.py`.
