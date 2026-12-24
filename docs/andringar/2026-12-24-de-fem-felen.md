## 2026-12-24 – Fem fel som kunde kosta båten, och starpom som håller undan

- **I spel:**
  - **Nyss uppe från botten** ber navigatören inte om back 2 ("fören ligger an") medan båten stiger, och aldrig under jakt.
  - **Utan fart mitt i uppgiften:** kursen mot fyrplatsen, posten eller väntläget har en fart när båten ligger still. Har maskin stoppat för
    fastnade djuproder ber navigatören om fart när rodren går på handstyrning igen, och vakthavande gör det om de jagar oss.
  - **Bombade i smygfart eller stilla:** vakthavande säger genast "turbin och fart", också där det är för grunt att gå djupare.
  - **Utloggad kapten:** starpom behåller befälet, svarar själv eller skriver en lapp, och lägesrapporten väntar på kaptenen.
  - **Spaningens rapport** gäller fartyget där staben sagt att styrkan är. En annan jagares läge löser inte uppgiften, och radion säger inte att den gör det.
  - **`direktiv håll undan`:** starpom säger nej till rådet om väntläget, och varför.
- **Var:** `navigation/bottom.py` (`_unstick_watch`, `_lifted_watch`), `navigation/station.py` (`_suggest_task_course`), `evasion.py` (`_bombed_slow`),
  `engineering.py` (`slip_away`), `starpom.py` (`logged_out`, `_objection`), `radio/sending.py` (`_of_the_force`).
- **Prov:** `tests/test_spaning.py`, `tests/test_vila.py`, `tests/test_hytten.py`. Siffrorna: `kalibrering/README.md`, Felen till utläggning 8.
