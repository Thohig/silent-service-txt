## 2026-12-24 – k114-admin tar emot nycklar som börjar med "-"

- **Felet:** var 64:e spelarnyckel börjar med "-", och då läste `k114-admin` den som en flagga ("the following arguments are required: tid").
- **Nu:** `sparra`, `hav`, `sparka` och `logg --vem` tar emot dem som de är. Nyckeln görs om till sin hash före argparse.
- **Var:** `dash_keys` i `server/admin.py`. En ny flagga måste vara kortare än 16 tecken; `tests/test_admin.py` vaktar det.
