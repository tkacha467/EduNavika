# EduNavika — Stage 1.7.23: Mathematical Normalization Report

Implemented `normalize_math_preserving()` and `detect_normalization_collisions()` in `backend/app/ingestion/pyq_reconstruction.py`:
- Uses **Unicode NFC** (never NFKC) so `²`, `³`, `⁺`, `⁻`, `+`, `-`, `−`, `×`, `÷`, `=`, `≠`, `√`, `∫`, decimals, Greek symbols, and chemical charges remain distinct.
- **Real findings across `602` runtime questions:**
  - `math_unique`: **`497`** | `confirmed_exact_dup_excess`: **`105`**
  - **`normalization_collision_groups`: `3`** (`6` rows — `1` in `JEE_ADV_2023`, `1` in `JEE_ADV_2024`, `1` in `JEE_ADV_2025`, `0` in `NEET_2021_M4`)!
