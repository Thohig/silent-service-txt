## 2026-12-24 – Sjökortets namn, leder och noter på engelska

- **I spel:** det större sjökortet är helt på engelska för den som spelar på engelska: "Norwegian Sea", "Depths in meters", öst och väst som E och W.
- **Var:** `sim/en/ord_kortnamn.py`; klienten översätter när kortfilen läses (`sjokortsdata.ts`), så att bredden räknas på det som ritas.
- **Tester:** `tests/test_sjokortsfiler.py` kräver engelska, eller ett ja till samma namn (`LIKA`), för varje ord som är tryckt på kortet.
