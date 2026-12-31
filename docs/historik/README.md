# Historik: avslutade planer, utredningar och uppdrag

Det som ligger här är genomfört eller avgjort och styr inget längre. Det som gäller står i `CLAUDE.md`, `docs/system/`, `docs/SERVER.md` och
`docs/ARBETSSATT.md`; vad som gjordes och när i `docs/ANDRINGAR.md`; det som återstår i `docs/KO.md` och `docs/TODO.md`. Säger en fil här något annat än de
filerna är det de som gäller. Inget här uppdateras; kommentarer i koden pekar hit för skälen.

**"Planens …" utan filnamn** i kod och dokument är `PLAN_VARLDEN_D3.md`: besluten (§ 2), M-stegen och stegnumren (5.6, 7.5), A1–A4 mot missbruk, och
V3, V4 och V6 om felsökningen (`spela_upp.py`), bildjämförelsen (`web/client/bilder/`) och anslutningsprovet. V1–V4 om världens gemensamma läge, datumet,
världskartan och de spelade passen är `PLAN_EN_VARLD.md`. V1–V5 från 2026-11-19 är sjögången och vädret (`docs/system/hav.md`), ingen av planerna.

**Avsnittet M10.1–M10.3 i `docs/KO.md`**, som `uppdrag/medbatarna.md` hänvisar till, ströks 2026-12-26. Reglerna för medbåtarna står i
`docs/system/scenarier.md` (Botkaptenen och Medbåtarna i haven).

**Äldre mätningar** ur `kalibrering/README.md`, som filerna här hänvisar till (3.8–3.14, lasten i M3.6), står sedan 2026-12-26 i `kalibrering/HISTORIK.md`.

Filerna låg i `docs/`, `docs/uppdrag/` och `docs/skisser/` till 2026-12-26. Ändringsloggen skrevs före flytten och har kvar de gamla sökvägarna: samma
filnamn finns här. Grenar, filer och rader som nämns i texterna kan vara borta.

| Fil | Vad | Blev |
|---|---|---|
| `FLERSPEL.md` | utredningen om en server för flera spelare (2026-12-16) | servern, `docs/SERVER.md` |
| `FLERA_UBATAR.md` | utredningen om flera ubåtar i samma hav (2026-12-16) | `sim/sea.py`, haven och övningsduellen |
| `VARLDEN.md` | utredningen om en bestående gemensam värld (2026-12-16) | världen, `docs/system/varlden.md` |
| `GRAFIK_WEBB.md`, `GRAFIK_VAG_D.md` | grafiken i webbläsaren och en egen klient (2026-12-17) | klienten, `web/README.md` |
| `PLAN_VARLDEN_D3.md` | planen M0–M9 och M7b, med kaptenens beslut i § 2 (2026-12-17) | byggd |
| `PLAN_EN_VARLD.md` | planen V1–V4: ett läge, ett datum, världskartan och passen (2026-12-22) | byggd |
| `skisser/` | knapparna och mobilvyn (KN2–KN3, MV1–MV3) med två skisser i HTML | byggda, `docs/system/vyer.md` |
| `granskning/` | granskningarna av helheten och samarbetet (2026-12-24), rapporterna orörda. Skripten de nämner (`docs/granskning/skript/`) ligger kvar på GitHub: `git fetch origin refs/pull/27/head` (helheten, `21ea57f1`) och `refs/pull/24/head` (samarbetet, `352cbdad`) | rättelserna i utläggning 8 och senare; det som blev kvar står i `docs/TODO.md` |
| `uppdrag/` | uppdragen till dem som byggde och granskade, till och med utläggning 14 | alla ute; det som blev kvar står i `docs/TODO.md` |

Kvar i `docs/`: `BYTET.md` (villkoren för kontrollpunkt C i § 4; hur `tester.yml` kör den står i `web/README.md`), `ENGELSKA.md` och ordlistan (gäller varje ny text) och `GRAFIK_GAMLA.md` (en reserv
som varken är byggd eller avslagen).
