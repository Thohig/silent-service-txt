# K-114 – idéer och förbättringar som inte är byggda

Samlat 2026-11-15 ur tidigare samtal, genomgånget 2026-11-19. Inget av detta är beställt; varje punkt
väntar på kaptenens (användarens) beslut. Det som redan är byggt står i CLAUDE.md, README.md,
`docs/system/` och `docs/ANDRINGAR.md`; konkreta öppna uppgifter i `docs/TODO.md`; avslagna förslag i
CLAUDE.md.

**Riktlinje (2026-11-19):** ubåtens realism går först, men spelaren ska inte få fler system att sköta.
Realismen ligger hos besättningen: ett nytt system hörs i besättningens rapporter och förslag och märks
när något går fel, ger högst en ny order (helst ingen) och syns i de vyer som finns (inga nya vyer; undantaget är översikten, beställd 2026-11-24, som
samlar det som redan finns).

## Nya system

Inga just nu (döda sektorn i alla scenarier byggd 2026-11-23).

## Spelidéer

Mot dötiden i världen (spånat 2026-12-19). Inga slumpade kriser: allt kommer ur klockan, slitaget, vädret,
området och fienden, och hörs som besättningens rapporter och förslag.

- **Mässen och kortspelet** (kaptenen tyckte om idén 2026-12-19, inskrivet i planens 5.3): ett andra läge i
  hytten (`ui/cabin.py`), ingen ny vy. Kaptenen spelar kort med matroserna (durak) medan tiden går fort;
  telefonen, sonar och larmet avbryter, och kaptenen lägger korten och går till centralen. Senare kanske
  matrosernas prat: skvaller ur `Knowledge` (aldrig sanningen) om det som hänt och det som väntar, utan
  namngivna personligheter och utan moral. Kräver att avslaget "besättningsfigurer" luckras upp för mässen.
- **Skiktet över dygnet:** solen värmer ytan, språngskiktet stiger på eftermiddagen och sjunker på natten;
  sonar föreslår att mäta skiktet ("djup 80") och rapporterar var det står.
- **Torpedernas laddning:** de elektriska torpederna laddas och kontrolleras med jämna mellanrum; torpedrummet
  säger till, tuben är borta några timmar och arbetet slamrar. Något att planera mot sambandstiderna.
- **Under ett handelsfartyg:** när en patrull står i vägen och ett fraktfartyg går åt samma håll föreslår sonar
  att lägga oss i dess ljud.
- **Ett nytt skrammel efter fart:** slitaget (`damage.py`) märks innan det blir ett haveri ("nytt skrammel
  akterut över 12 knop"); undvik farten eller `reparera`.
- **Väderomslag i förväg:** barometern faller; vakthavande säger att periskopdjupet blir svårt i natt och
  föreslår att sända innan.
- **Biologiska ljud:** valar och pistolräkor vid gryning och skymning nära bankerna, kontakter som sonar
  klassar bort.
- **Stjärnfix i skymningen:** navigatören föreslår själv en fix vid nautisk skymning.
- **Sonarbojar från flyget:** plasket hörs, ett tecken på att fienden söker (3.11) innan jagarna kommer.
- **Soporna:** tyngda säckar på natten, en transient och ett spår som fienden kan hitta på dagen.
- **Fraktfartygen mot Kuba:** staben vill veta vilka sovjetiska fartyg som passerat; närma sig, fotografera,
  rapportera.

## Scenarier

Inga just nu (Clyde byggt 2026-11-19, se `docs/system/scenarier.md`).
