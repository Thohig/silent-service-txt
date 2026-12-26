# K-114 – idéer och förbättringar som inte är byggda

Samlat 2026-11-15 ur tidigare samtal, genomgånget 2026-11-19. Inget av detta är beställt; varje punkt
väntar på kaptenens (användarens) beslut. Det som redan är byggt står i CLAUDE.md, README.sv.md,
`docs/system/` och `docs/ANDRINGAR.md`; konkreta öppna uppgifter i `docs/TODO.md`; avslagna förslag i
CLAUDE.md och de senaste under *Avböjt* nedan.

**Riktlinje (2026-11-19):** ubåtens realism går först, men spelaren ska inte få fler system att sköta.
Realismen ligger hos besättningen: ett nytt system hörs i besättningens rapporter och förslag och märks
när något går fel, ger högst en ny order (helst ingen) och syns i de vyer som finns (inga nya vyer; undantaget är översikten, beställd 2026-11-24, som
samlar det som redan finns).

## Nya system

Inga just nu (döda sektorn i alla scenarier byggd 2026-11-23).

## Spelidéer

Mot dötiden i världen (spånat 2026-12-19). Inga slumpade kriser: allt kommer ur klockan, slitaget, vädret,
området och fienden, och hörs som besättningens rapporter och förslag.

- **Mässen och kortspelet**: byggd i planens 5.3 (2026-12-20) och borttagen med kaptenens hytt (H4, 2026-12-23).
- **Väderomslaget och sonarbojarna**: byggda i D1 (2026-12-22; `docs/system/hav.md`, Barometern, och
  `docs/system/scenarier.md`, Bojfältet).
- **Skiktet över dygnet**: byggt i UT4 (2026-12-25; `docs/system/hav.md`, Språngskiktet över dygnet).
- **Torpedernas laddning:** de elektriska torpederna laddas och kontrolleras med jämna mellanrum; torpedrummet
  säger till, tuben är borta några timmar och arbetet slamrar. Något att planera mot sambandstiderna.
- **Under ett handelsfartyg:** när en patrull står i vägen och ett fraktfartyg går åt samma håll föreslår sonar
  att lägga oss i dess ljud.
- **Ett nytt skrammel efter fart:** slitaget (`damage.py`) märks innan det blir ett haveri ("nytt skrammel
  akterut över 12 knop"); undvik farten eller `reparera`.
- **Soporna:** tyngda säckar på natten, en transient och ett spår som fienden kan hitta på dagen.

## Skjutet på framtiden i planerna

- **Sonarens brus:** ett vattenfall med bredbandsbrus, som kräver ny kunskap i `sim/` och en egen kalibrering (`docs/historik/PLAN_VARLDEN_D3.md`, beslut 12).
- **Danmarkssundet** som eget hav (samma plan, beslut 13: inte före de fyra hav som finns).
- **Grafik som en terminal**, reserven om instrumenten inte håller: `docs/GRAFIK_GAMLA.md`.

## Avböjt

Kaptenen har sagt nej; föreslå det inte igen.

- **Anseende för kaptenerna** (förslag 5 om vad rapporterna leder till, 2026-12-24): valdes inte.
- **Ett körstycke i startmenyn** (MM1, 2026-12-25): byggt och avböjt efter lyssning; menymusiken är kvar som den var.

## Scenarier

Inga just nu (Clyde byggt 2026-11-19, se `docs/system/scenarier.md`).
