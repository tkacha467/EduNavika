# Isha → Tushar Handoff Report — Stage 1.7.24

**From:** Isha (`feat/isha-curriculum-intelligence`, Windows, `HEAD: a60d96e`)
**To:** Tushar (`feat/pr05-macos-integration` / `feat/knowledge-intelligence-validation`, macOS)
**Verdict:** `DATA_ENGINEERING_READY_WITH_LIMITATIONS`

## 1. Handoff Artifact (Unchanged & Verified)

- **File:** `artifacts/handoff/isha_stage1723/ce3b_staging_handoff.db`
- **SHA-256:** `EACBCBE7E0F425C741419E20BB123C8B3D8B49C8625BD50778D1F85FECF4AEC2`
- **Contents:** PII-free curriculum snapshot (`users=0`, `student_profiles=0`, `auth_sessions=0`, `integrity=ok`, `fk_err=0`).
- **Source Staging DB:** `data/ce3b_staging.db` (`CE1F44B4F5E4908D57F67F57B5AC91443276DB5E6D7EAB933F456A94B4B54B15`) — untouched.

## 2. Stage 1.7.24 Updates

1. **Mathematical PYQ Normalization Collisions Reconciled:**
   - `raw_rows=602`, `agg_unique=494`, `math_unique=497` (`+3` delta).
   - 3 collision groups (6 rows) documented in `docs/stage1724_collision_and_glyph_evidence.json`:
     - `JEE_ADV_2023_P1_EN` (`qnums: [9, 9]`)
     - `JEE_ADV_2024_P1_EN` (`qnums: [8, 8]`)
     - `JEE_ADV_2025_P1_EN` (`qnums: [14, 27]`)
   - Use `normalize_math_preserving` + `math_text_digest` (NFC, never NFKC) for deduplication/fingerprinting.
2. **JEE Advanced 2025 Paper Attribution:**
   - `jee25_unresolved`: `0` rows remaining after punctuation-to-space normalization fix.
3. **Textbook `/cNN` Glyph-Decoding Feasibility:**
   - 5 real corrupted passages decoded `12,407` ASCII escape tokens cleanly.
   - Residual inline control/PUA math glyphs remain; full remediation of the `265` `GLYPH_CORRUPTED` rows is deferred to a dedicated controlled stage.
4. **Cross-Platform Binary Difference Flagged:**
   - Std 11 Physics Part-I PDF differs between Windows (`9,995,349` B, `68113b0f...`) and macOS (`11,967,109` B, `366982e9...`), though both have `186` pages. Use logical `textbook_id` + page number rather than raw PDF hash for cross-OS joins.
5. **Regression & Static Analysis:**
   - `pytest` (6 suites): `15 passed, 4 warnings in 36.55s`
   - `ruff check`: `All checks passed!`

## 3. Integration Constraints for Tushar

- Do **not** surface any of the `602` PYQs to real students yet (`0/602` legally/academically cleared).
- Treat `exam_topics=0` as expected until official syllabus assets are acquired.
- `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` on Windows is a `1,028`-byte stub; do not assume local GGUF parity across OSes.
- Keep `main`, `stash@{0}`, and protected DBs untouched.
