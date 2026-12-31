# EduNavika — Stage 1.7.24 Final Verdict

**Branch:** `feat/isha-curriculum-intelligence` (`HEAD: a60d96e`, uncommitted working tree)
**Workstream:** Isha — Curriculum, Textbook, Exam Data & PYQ Reconstruction Intelligence
**Verdict:** `DATA_ENGINEERING_READY_WITH_LIMITATIONS`

## 1. Mathematical Normalization Collision Reconciliation

Source evidence: `docs/stage1724_collision_and_glyph_evidence.json`

| Metric | Value | Notes |
|---|---:|---|
| Raw PYQ rows | `602` | Existing staging PYQ corpus |
| Unique after aggressive normalization (`agg_unique`) | `494` | Lowercase + punctuation stripped to spaces |
| Unique after math-preserving NFC normalization (`math_unique`) | `497` | Preserves operators, brackets, and Unicode math symbols |
| Delta (`math_unique - agg_unique`) | `+3` | Exactly 3 collision groups (6 rows) separated |
| `JEE_ADV_2025` unresolved attribution rows | `0` | Resolved after punctuation-to-space normalization fix |

### Reconciled Collision Groups (3 Groups, 6 Records)

1. **`JEE_ADV_2023_P1_EN`** (`qnums: [9, 9]`)
   - IDs: `fc8d71a9-68c4-46ca-828b-cf1bc07f9596`, `1b1aa4c3-bb0c-42bb-b392-d94d041389b5`
   - Cause: Piecewise function mathematical symbols (``, ``, ``, ``) collapsed identically by aggressive normalization.
2. **`JEE_ADV_2024_P1_EN`** (`qnums: [8, 8]`)
   - IDs: `447b56ba-a445-4652-9472-455a9711ab26`, `f6f1953f-b425-4152-884c-3f1054311ee8`
   - Cause: Operators and parentheses (`=`, `+`, `( )`) stripped identically by aggressive normalization.
3. **`JEE_ADV_2025_P1_EN`** (`qnums: [14, 27]`)
   - IDs: `b51a8354-d71b-4b92-935b-486783f93f83`, `1f79d0c6-9a00-4fbd-bbd5-2259caf3df97`
   - Cause: Shared electric-dipole List-I stem with distinct question numbers/tails.

### Why Canonical Text-Unique Count Remained 497

Earlier Stage 1.7.22 output reported `497` after the punctuation-to-space normalization update, while pure aggressive stripping yields `494`. Math-preserving NFC hashing (`normalize_math_preserving` + `math_text_digest`) separates the 3 collision groups (`494 + 3 = 497`).

## 2. `/cNN` Glyph-Decoding Feasibility (Read-Only Sample Audit)

5 real corrupted records from `data/ce3b_staging.db` (Std 11 Physics Part 1, pages 49, 54, 59, 71, 72) were tested:

| Record ID | Volume | Page | Tokens Decoded | Sample After Decoding |
|---|---|---:|---:|---|
| `d6f32c22-792d-4fe8-820f-5d9828e029fb` | Std 11 Physics (Part 1) | 49 | 2,561 | `PHYSICS32 Fig. 3.9  (a) Unit vectors   \u0003J/c1/c1, \u0003K and  \u0003L lie along the x-, y-, and z-axes.` |
| `77614c6a-162b-435f-8bdd-f05cd400bec9` | Std 11 Physics (Part 1) | 54 | 1,624 | `MOTION IN A PLANE 37 t Note that in one dimension...` |
| `7be73f5d-2f2f-4273-a152-09b892298a35` | Std 11 Physics (Part 1) | 59 | 2,477 | `PHYSICS42 t a c  =    W 3 § · ̈ ̧© 1 v =  v2/R (3.43)...` |
| `b2a1bc73-5ea3-4359-a180-58f5b152ac16` | Std 11 Physics (Part 1) | 71 | 2,736 | `PHYSICS54 character of momentum has not been evident...` |
| `5bcf04e7-7ed8-4916-988e-16db410da084` | Std 11 Physics (Part 1) | 72 | 3,009 | `LAWS OF MOTION 55 t t component of velocity normal to the force...` |

**Total tokens decoded:** `12,407` across 5 samples.
**Limitation:** Inline control/PUA math characters (e.g., `\u0003J/c1/c1`, `§ · ̈ ̧©`) remain after ASCII `/cNN` decoding. A dedicated, clone-first math-symbol cleanup/OCR stage is required before repairing all 265 `GLYPH_CORRUPTED` rows.

## 3. Protected Database & Handoff Artifact Integrity (SHA-256)

All checksums verified unchanged:

| Database / Artifact | SHA-256 |
|---|---|
| `D:\EduNavika\edunavika.db` | `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` |
| `D:\EduNavika\data\edunavika_runtime.db` | `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A` |
| `D:\EduNavika\data\ce3b_staging.db` | `CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15` |
| `D:\EduNavika\artifacts\handoff\isha_stage1723\ce3b_staging_handoff.db` | `EACBCBE7E0F425C741419E20BB123C8B3D8B49C8625BD50778D1F85FECF4AEC2` |
| `D:\EduNavika\data\demo\edunavika_final_rc.db` | `96307E67DBF545AE0AA8F1E91F6C06CE1B62A0884F42518059063FDF455334C6` |

## 4. Known Limitations

- `0/602` PYQs are currently student-eligible (pending legal/rights review and verification).
- `0` JEE Main PDFs and `0` official syllabus PDFs present locally.
- `265` `GLYPH_CORRUPTED` textbook passages require a dedicated controlled decoding/OCR remediation stage.
- Windows vs macOS Std 11 Physics Part-I PDFs differ in binary hash (`68113b0f...` vs `366982e9...`, both 186 pages).
- Local LLM GGUF file (`models/qwen2.5-0.5b-instruct-q4_k_m.gguf`) is a 1,028-byte stub; Ollama offline.
- `faiss-cpu 1.13.2` imports cleanly, but real Dense/Hybrid embedding evaluation has not yet been executed.
