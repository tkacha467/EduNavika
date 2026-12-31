# EduNavika — SYNC-04A CBT Examination Validation Report

**Classification:** Synthetic policy/contract validation (separate from real PYQ corpus acceptance).

| Policy ID | Correct | Incorrect | 1 Correct + 1 Incorrect | Verified Flag |
|---|---:|---:|---:|---|
| `JEE_MAIN_2025_V1` | `+4.0` | `-1.0` | **`3.0`** | `True` |
| `NEET_UG_2025_V1` | `+4.0` | `-1.0` | **`3.0`** | `True` |
| `JEE_ADV_SCQ_PLUS3_MINUS1_V1` | `+3.0` | `-1.0` | **`2.0`** | `True` |

- Exam-specific marking policies verified non-identical across JEE Main (`+4/-1`), NEET UG (`+4/-1`), and JEE Advanced SCQ (`+3/-1`).
- Unresolved policy IDs fail closed (`UnresolvedMarkingPolicyError`).
- Full real-DB CBT lifecycle test remains explicitly skipped pending `edunavika_release_candidate.db`.
