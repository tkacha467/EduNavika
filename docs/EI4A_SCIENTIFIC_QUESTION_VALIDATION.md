# EI-4A — Scientific MCQ Validation & Quality Assurance Engine

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Automated scientific QA checks reusing `QuestionQualityValidator` and `TextbookRAGService` (no duplicate validation architecture, no live LLM generation, no new dependencies, no persistent DB modifications, no commit/push).

> **Academic Integrity Boundary:** Automated validation is **never** equivalent to human academic approval. Every passing draft remains `question_status="DRAFT"` with `formal_assessment_eligible=False` until explicitly approved by an authorized human academic reviewer.

## 1. Changed & Added Files

- [question_quality_service.py](file:///D:/EduNavika/backend/app/services/question_quality_service.py)
  - Added `ScientificValidationResult(outcome, errors, warnings, checks)` separating outcomes into:
    - `VALIDATION_PASSED` — no automated errors or warnings detected
    - `NEEDS_EXPERT_REVIEW` — subject-specific or grounding risk requiring human expert review
    - `VALIDATION_FAILED` — concrete defect (consistency, leakage, equivalence, unit, unsafe/failed SymPy)
  - Added `QuestionQualityValidator.validate_scientific_quality(...)` with:
    - **Answer–explanation consistency:** detects explanations whose content-token overlap favors a distractor over `correct_option` (`EXPLANATION_SUPPORTS_DIFFERENT_OPTION:<opt>`).
    - **Distractor exclusivity:** detects duplicate options (`DUPLICATE_OPTIONS`), ambiguous catch-alls (`AMBIGUOUS_OPTION`), and mathematically equivalent options via safe SymPy evaluation (`MATHEMATICALLY_EQUIVALENT_OPTIONS:<pair>`) with normalized units (handling `²`/`³`/`^`/whitespace).
    - **Answer leakage:** rejects proof-style stems (`PROOF_STYLE_ANSWER_LEAK`) and verbatim `correct_option` embedded in the stem (`ANSWER_LEAKED_IN_STEM`).
    - **Unsupported claims & safe SymPy:** rejects placeholder/unsupported claims (`UNSUPPORTED_CLAIM_OR_INSUFFICIENT_SOURCE`), unsafe expressions (`UNSAFE_EXPRESSION_BLOCKED`), and failing equalities (`SYMPY_VERIFICATION_FAILED:...`).
    - **Subject-specific checks:**
      - Physics (`PHY*`): unit presence and dimensional consistency against `acceleration`, `velocity`/`speed`, `force`, `energy`/`work` (`PHYSICS_INVALID_UNIT`, `PHYSICS_MISSING_UNIT`).
      - Chemistry (`CHE*`): flags multiple options supported by source tokens (`CHEMISTRY_MULTIPLE_CORRECT_RISK`).
      - Mathematics (`MAT*`): flags missing symbolic equality check (`MATHEMATICS_SYMBOLIC_CHECK_NOT_PROVIDED`).
      - Biology (`BIO*`): flags low source-token grounding (`BIOLOGY_LOW_SOURCE_GROUNDING`).
  - **Defects found & fixed during EI-4A verification:**
    - `_normalize_unit()` now strips `^` so `m/s²` and `m/s^2` normalize identically (`m/s2`).
    - `_NUM_UNIT_RE` now permits digits and `-` in the unit group (`[a-zA-ZµΩ°/\^²³\d\s-]*`), so options like `"9 m/s^2"` are parsed and checked for mathematical equivalence.
- [textbook_rag_service.py](file:///D:/EduNavika/backend/app/services/textbook_rag_service.py)
  - Replaced duplicate inline checks in `generate_grounded_draft_mcq()` with a single call to `QuestionQualityValidator.validate_scientific_quality(...)`.
  - Surfaces `validation_outcome` and `warnings`; returns `status="REJECTED_VALIDATION"` on errors, `status="NEEDS_EXPERT_REVIEW"` on warnings, and `status="DRAFT_READY_FOR_HUMAN_REVIEW"` on clean pass (always `DRAFT`, `formal_assessment_eligible=False`).
- [test_ei4a_scientific_validation.py](file:///D:/EduNavika/backend/tests/test_ei4a_scientific_validation.py)
  - Focused regression suite reproducing the exact **EI-2G Chemistry** defect, **EI-2G Mathematics** defect, and **EI-2G Physics** verified positive fixture, plus option equivalence, unsafe SymPy, invalid/missing units, subject-specific review warnings, and `generate_grounded_draft_mcq()` integration.

## 2. Verification Evidence

- **Focused pytest suite** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei4a_scientific_validation.py backend/tests/test_ei2_textbook_rag.py -v`):
  - **13 passed, 0 failed, 7 existing warnings** (FastAPI `on_event` / SwigPy deprecation warnings).
  - Covers all 8 EI-4A tests and all 5 existing EI-2/EI-2R/EI-2G regression tests.
- **Ruff check** on `question_quality_service.py`, `textbook_rag_service.py`, `test_ei4a_scientific_validation.py`, `test_ei2_textbook_rag.py`:
  - `All checks passed!` (exit code 0).
- **Protected historical database (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (unchanged).

## 3. Known Limitations

- Answer–explanation consistency and Biology/Chemistry grounding rely on deterministic content-token overlap heuristics rather than a semantic NLI/entailment model; paraphrases or negation can produce false negatives or false positives.
- Physics unit validation covers four common quantities (`acceleration`, `velocity`/`speed`, `force`, `energy`/`work`); full dimensional analysis (e.g., SI base-unit exponent algebra) is not yet implemented.
- Equivalent-option parsing skips prose expressions containing 4+ consecutive ASCII letters to avoid misinterpreting text options as symbolic variables.
- No empirical item calibration (IRT/difficulty/discrimination) is performed; automated checks only screen structural and rule-based scientific defects.

## 4. Next Bounded Task — EI-4B

**EI-4B — Controlled Batch Drafting & Reviewer QA Queue Integration:**
- Connect `validation_outcome`, `warnings`, `errors`, and `checks` from `ScientificValidationResult` into the academic reviewer queue UI/API so reviewers can inspect automated QA flags alongside textbook citations before human approval.
- Keep batch drafting offline/bounded with strict `DRAFT` persistence and explicit human-approval gating (`formal_assessment_eligible=False`).
