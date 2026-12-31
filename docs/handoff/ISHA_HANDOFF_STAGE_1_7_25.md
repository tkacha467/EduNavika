# Isha → Tushar Handoff Report — Stage 1.7.25

**From:** Isha (`feat/isha-curriculum-intelligence`, Windows, `HEAD: a60d96e`)
**To:** Tushar (`feat/pr05-macos-integration` / `feat/knowledge-intelligence-validation`, macOS)
**Verdict:** `CORPUS_REMEDIATION_READY_WITH_LIMITATIONS`

## Key Verified Results
1. **Stage 1.7.23 Handoff Artifact (Unchanged, Exact 64-char SHA-256):**
   - Path: `artifacts/handoff/isha_stage1723/ce3b_staging_handoff.db` (`33,206,272` B)
   - SHA-256: `EACBCBE7E0F425C741419E20BB123C8B3D8B49C8625BD50778D1F85FECF4AEC2`
2. **Controlled Glyph Remediation (`scratch/stage1725_glyph_recovery_candidate.db` only):**
   - `265` corrupted records inventoried (`302/314` = 96.2% fonts missing `/ToUnicode` CMaps).
   - `29` `RECOVERED_PENDING_REVIEW`, `222` `PARTIALLY_RECOVERED`, `14` `UNRECOVERABLE_WITH_CURRENT_TOOLS`.
   - `405,644` ASCII tokens decoded; `4,683` non-ASCII tokens preserved unresolved.
   - `VERIFIED+BODY` unchanged at `1,701` (fail-closed, zero auto-promotion).
3. **6 `UNKNOWN` Section Roles Closed on Candidate:** `5 → NOTES`, `1 → ANSWERS`, `0 → BODY`.
4. **Windows Std 11 Physics Part-I Structure:** `7` chapters, `59` topics, `186` pages (`68113B0FDFECF722617ED1B74E4BAE6EBB5F63CB8C04492A9BB0927D142DCF72`).
5. **Real Scoped BM25:** `30/30` top-1, `0/150` contamination, `0` leaks.
6. **Tests & Lint:** `22 passed, 4 warnings in 9.12s`; Ruff `All checks passed!`.
