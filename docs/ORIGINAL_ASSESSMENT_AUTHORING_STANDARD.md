# Original Assessment Authoring Standard (ED-CONTENT-01)

1. **Scope & Provenance:** Exclusively Std 11–12 Physics, Chemistry, Mathematics, and Biology. Original items must be labeled `ORIGINAL_AUTHORED` and never mislabeled as authentic JEE/NEET PYQs.
2. **Author-Estimated Difficulty:** `EASY`, `MEDIUM`, or `HARD` assigned during authoring is an author estimate, not an empirically calibrated IRT difficulty.
3. **Quality Gates (`backend/app/domain/content/scientific_validator.py`):**
   - Complete stem (`>= 15` chars), non-empty `solution` and `explanation`, canonical `topic_id`.
   - `SCQ`: 4 distinct non-empty options `A..D`, unique `correct_answer`.
   - `MCQ_MULTIPLE`: 4 distinct options, non-empty subset of `A..D`.
   - `NUMERICAL`: numeric `correct_answer` + non-negative `numerical_tolerance` + unit.
   - Near-duplicate stem detection via normalized SHA-256.
   - Subject checks: SymPy symbolic equivalence (Maths), SI unit checks (Physics), stoichiometric atom balance (Chemistry), required terminology (Biology).
