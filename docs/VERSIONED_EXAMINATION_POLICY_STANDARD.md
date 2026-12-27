# Versioned Examination Policy Standard (`ED-EXAM-01`)

1. **Declarative Policy Registry (`backend/app/domain/marking_policies.py`):** Every examination session binds to an immutable `MarkingPolicy` snapshot (`to_snapshot()`). Future policy updates never retroactively alter completed session scores.
2. **Fail-Closed Verification:** `resolve_marking_policy(..., require_verified=True)` raises `UnresolvedMarkingPolicyError` for any unverified or pending policy (`NEET_UG_2025_2026_PENDING`, unknown IDs).
3. **Official Delivery Mode Truthfulness:**
   - `JEE_MAIN` and `JEE_ADVANCED`: Officially Computer-Based Test (CBT).
   - `NEET_UG` (`NEET_UG_2025_V1`): Officially offline Pen-and-Paper OMR (`180` mandatory SCQs, `+4/-1`, `720` marks, `180` min). Digital practice in EduNavika simulates exam-style timing/scoring without misrepresenting official delivery mode.
