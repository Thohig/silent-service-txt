## 2026-12-25 – Besättningen säger när tiden för en post har gått ut (UT5)

- **Vad det betyder:** staben räknade en post som missad när klockslaget i ordern passerat, men ombord gällde den tills nästa telegram, och navigatören fortsatte föreslå vägen dit. Nu
  säger vakthavande att tiden är ute, att vi inte hann bevaka posten i en timme och att vi patrullerar till nästa sambandstillfälle. Han vet det ur ordern, inte från staben.
- **Efter en vila** gäller den nya fristen också ombord. Klockslaget i ordern, starpoms besked och stabens avgörande är nu samma tid, också för en post ur en rapport.
- **En post som redan var given** när versionen byttes säger inget (ordern ombord har ingen sluttid), som förut.
- **Var:** `_task_time_watch` i `sim/stations/duel.py`, `task_until` i postens telegram (`sim/uppdrag.py`, `sim/svaret.py`), `DeadlineMoved`, `_due` i `sim/vilan.py`.
  **Tester:** `tests/test_uppdrag.py`, `tests/test_vilouppdrag.py`.
