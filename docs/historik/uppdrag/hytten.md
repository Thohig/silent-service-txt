# Uppdrag: kaptenens hytt (H1–H4), startas i en molnsession när utläggning 6 är ute (kaptenen: "och gärna i molnet")

Utgå från main efter utläggning 6 (kontrollera: V4, rådens ordning, rösten utan ryska). Egen gren, PR mot den gren den lokala
sessionen anger, aldrig merge, aldrig main. Fråga inte om miljö, nätåtkomst eller bevakning. Läs CLAUDE.md, stations/rooms.py,
starpom.py, mess.py, mess_talk.py, sim/rooms.py, docs/system/besattning.md (Starpom, Mässen, Kaptenen går i båten, Hytten som utloggning).

Kaptenens beslut: avdelning 2 är kaptenens hytt. Där leder han patrullen; i centralen manövrerar han båten. Kojen, sömnen
(`sov`, `väck mig`), mässen och kortspelet tas bort. Ingen bild av rummet, ingen ny vy, inga figurer.

- **H1 Platsen och tiden.** `gå hytten`/`gå 2` ⇒ starpom har alltid befälet; `gå centralen` ⇒ kaptenen. Tiden går till en vald händelse:
  till sambandstid, till målet, till nästa kontakt, till klockslag. Högst 60×, sänks strax före målet. Fara: 1× och kallad till
  centralen. En fråga: 1× och telefonen. Annat nytt: en lapp på skrivbordet, tiden går vidare. Flera kaptener i havet: lägsta
  takten som i dag, och hytten säger varför det går långsamt.
- **H2 Direktiven till starpom.** Uppgiften (till posten, patrullera här, följ S-x, håll undan), försiktigheten (tyst, normal, snabb), när han
  ringer (varje kontakt, örlogsfartyg, bara fara). Rådens nivåer gäller: rädda båten går alltid före direktivet.
- **H3 Skrivbordet.** Ordern överst, direktiven, lapparna, telefonen; knappar som är samma order som de skrivna. Härifrån: skriva rapporten,
  begära uppdrag, byta hav, läsa telegram, loggbok, sjökort, världskarta. INTE skjuta, periskop, radar eller mätarna; en skriven order rings
  till starpom som i dag. Också i mobilvyn (fliken Hytten).
- **H4 Städa.** Ta bort mess.py, mess_talk.py, durak.py, sömnen, orden, knapparna, hjälpen, handboken, README på båda språken, bilderna. Gamla
  sparfiler: kaptenen i mässen eller kojen hamnar i hytten (sparprov från den utlagda versionen, EPOCH orörd). Utloggningen och vilan som förut.

Mät: starpom med varje direktiv, 16 frön i kris och krig i två hav: inte fler förluster än dagens starpom; direktivet följs; tiden stannar
i tid före målet (aldrig förbi). Hela sviten alla=1. Rapport i slutmeddelandet.
