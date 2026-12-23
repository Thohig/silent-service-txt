# Uppdrag: spelarnas text, flytta båten, fullt hav (SP1–SP3; kaptenen: ja, 2026-12-23), i molnet efter utläggning 6

- **SP1 Spelarnas text och händelseloggen.** Journalen (`Room.journal`) håller orderna ordagrant bara så länge havets uppspelning behöver dem.
  Epokernas arkiv sparas utan journalens text och utan texten i `fel`; `fel`-texten kortas i den levande filen. Text som inte går att tolka som en order
  behålls bara om uppspelningen kräver den (mät: samma rapporter efter en omstart). Säkerhetskopiorna följer den levande filen och åldras ut. Händelseloggen (A2) gallras
  efter 30 dygn, utöver storleksgränsen. Skriv det för spelarna i klarspråk (menyn/Spela, README på båda språken) och i `docs/FLERSPEL.md` § 4
  och `docs/SERVER.md`. Redan sparade arkiv på servern rensas inte av koden utan att kaptenen frågas.
- **SP2 Flytta båten till en annan webbläsare.** Menyn visar på begäran en kod som klistras in på den andra enheten. Koden är en engångskod från
  servern (gäller 10 minuter, minst 80 bitar, försök begränsas per adress), aldrig själva nyckeln. Efter flytten följer båten den nya enheten, och den
  gamla får veta det. Ingen inloggning och inga personuppgifter. Koden loggas aldrig. En säkerhetsgranskning för sig.
- **SP3 Fullt hav i menyn.** Hör platserna till frånvarande kaptener säger menyn det före inträdet, och när nästa plats tidigast blir ledig
  (`Area.place_from`), i lokal tid. Aldrig vem.
- Uppdrag ur menyn byggs INTE (kaptenens beslut): radion räcker.
Datorn och mobilvyn, `sparprov.py` mot den utlagda versionen, hela sviten, texterna på engelska med E6.
