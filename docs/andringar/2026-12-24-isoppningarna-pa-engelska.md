## 2026-12-24 – Isens öppningar heter O1 och O2 på det engelska kortet

- **För spelaren:** det engelska kortet och teckenförklaringen visade "Ö2" medan navigatören sade "opening 2". Nu står det O2, och
  `opening 2`, `O2` och `go to O2` är order. Finns numret inte på kortet säger navigatören det. Kortet på svenska är som förut (Ö2), och
  `vak 2` (eller `ö2`) går till öppning 2, också när den är för liten; `vak` utan nummer väljer navigatören som förut.
- **Var:** `sim/en/ord_navigation.py`, `sim/en/order.py`, `GoToOpening.no`, `IceMixin._go_to_opening`. Test: `tests/test_icemap.py`,
  `tests/test_engelska.py`.
