## 2026-12-24 – Håll undan ger fart, och att backa en utläggning

- **För spelarna:** `direktiv håll undan` gav en kurs bort från fienden men ingen fart, så en båt som låg nästan stilla blev kvar. Nu går den undan i
  8 kn (5 på smygmotorn) eller den fart `tyst`, `normal` och `snabb` säger, aldrig så fort att propellern kaviterar, och bara när plottet har någon
  att hålla undan från. Har ni själv beordrat `fart 0` eller `ligg still` ligger båten kvar, och en lapp på skrivbordet säger det. I väntläget och på
  botten ligger den också kvar, och det som räddar båten går före.
- **Var:** `_away`, `_away_speed` och `stopped_t` i `sim/stations/directives.py`. **Tester:** `tests/test_hytten.py`, ett per regel.
- **Mätt:** Clyde och Norska havet, kris och krig, 16 nya frön var (`kalibrering/README.md`, Direktiven). Båten går i 5 kn när direktivet får styra, men
  avståndet till fienden och tiden under jakt ändras inte säkert: det mesta av stillaliggandet i Clyde är väntläget och botten.
- **Att backa en utläggning** (`docs/SERVER.md`): prövat vad version 6 gör med havsfiler i format 7. Servern startar, tar en äldre kopia om det finns en och
  börjar annars om havet. Därför: stoppa, lägg tillbaka hela mappen från kopian före utläggningen, byt version, starta. `tests/test_deploy.py` vaktar
  att bytet inte går fram igen av sig självt.
- **Jobbloggarna:** nya `gh` vägrar skriva ut en logg med styrkoder. `ci_rapport.gh_log` ber om den med flaggan, utan den när `gh` är äldre, och tar bort
  koderna. `tests/ci.py` skriver de fallna jobbens logg genom den; `matning_ci.py` hämtar ingen jobblogg själv.
