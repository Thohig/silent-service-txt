## 2026-12-24 – ÖT: övningstorpeder i övningsduellen i Norska havet

- **I spel:** när staben ger två kaptener en övningsduell sätter torpedrummet övningsspetsar på fyra raka torpeder, två i tuber och två i reserv. En
  övningstorped som går under den andras skrov avgör övningen, utan skada; att först rapportera den andra räknas fortfarande. Beskedet kommer genast på
  långvåg till båda. Mot övningens mål väljer torpedrummet bara övningstorpeder, och en skarp torped frågar det om en gång. De andra tuberna är
  skarpa hela tiden: dyker en fiende upp går det att skjuta på den. När övningen är slut eller ställs in kommer stridsspetsarna på igen.
- **Var:** `sim/stations/torpedo_room/drill.py`, `sim/norska.py` (`_drill_hit`), `TaskReply.urgent` i `sim/uppdrag.py`, `inpassering.LIVE`.
  Testerna i `tests/test_ovningstorpeder.py`.
- **Mätt:** fingeravtrycket är oförändrat: scenarierna har ingen sådan övning.
