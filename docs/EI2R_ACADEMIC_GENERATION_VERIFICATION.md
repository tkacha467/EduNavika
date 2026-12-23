# EI-2R — Academic Grounding & Scientific MCQ Generation Verification

**Date:** 2026-12-21  
**Branch:** `feat/longitudinal-assessment-engine`  
**Scope:** Extended existing `backend/app/services/textbook_rag_service.py` (no duplicate services, no new downloads, no persistent DB writes, no auto-approval).

---

## 1. Hardening Implemented (`backend/app/services/textbook_rag_service.py`)
- **Academic Eligibility Filter (`is_academically_eligible_chunk`):** Fails closed on unknown eligibility, unmapped `chapter_id`/`topic_id`, `NATIONAL_PLEDGE`, `COPYRIGHT_OR_ISBN`, `PREFACE_OR_FOREWORD`, `TABLE_OF_CONTENTS`, and uncontextualized exercise blocks.
- **Strict Curriculum Enforcement:** Preserves `standard_grade`, `subject_code`, `chapter_id`, `topic_id`, `language`, and `edition` filters through retrieval and prompt generation.
- **Structured Difficulty Controls (`DIFFICULTY_LEVELS`):** `FOUNDATION` (conceptual recall → `EASY`), `DEVELOPING` (conceptual application → `MEDIUM`), `PROFICIENT` (analytical/numerical → `HARD`), `ADVANCED` (multi-concept → `HARD`). Every draft explicitly sets `difficulty_is_empirically_calibrated: False`.
- **Strengthened Validation:** Rejects duplicate options (`DUPLICATE_OPTIONS`), ambiguous catch-all options (`AMBIGUOUS_OPTION`, e.g., `"All of the above"`), unsupported/insufficient claims (`UNSUPPORTED_CLAIM_OR_INSUFFICIENT_SOURCE`), low source relevance (`SOURCE_RELEVANCE_TOO_LOW`), unsupported correct answers (`UNSUPPORTED_CORRECT_ANSWER`), and unsafe SymPy tokens (`UNSAFE_EXPRESSION_BLOCKED`).

---

## 2. Focused Tests & Static Analysis
- **Pytest (`backend/tests/test_ei2_textbook_rag.py`):** **`4 passed, 7 warnings in 9.50s`** (exit code `0`; FastAPI `on_event` & SwigPy deprecation warnings).
- **Ruff Check:** **`All checks passed!`** on `backend/app/services/textbook_rag_service.py` and `backend/tests/test_ei2_textbook_rag.py`.
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

---

## 3. Bounded Live Gemma 3 4B Generation Tests (Read-Only `ce3b_staging.db`)

| Subject | Intended Difficulty | Latency | Status | Source Citation | Notes / Findings |
|---|---|---|---|---|---|
| **Physics (`PHY11`)** | `FOUNDATION` | **`70.31s`** | **`DRAFT_READY_FOR_HUMAN_REVIEW`** | `Std 11 Physics (Part 1)` (`GSEB/NCERT (2025)`), `UNITS AND MEASUREMENTS`, `pdf_p=18`, `fp=87126d454aa6...` | Valid conceptual MCQ on *derived units* (`correct_option: "B"`). `DRAFT` only; `formal_assessment_eligible: false`; `difficulty_is_empirically_calibrated: false`. |
| **Chemistry (`CHE11`)** | `DEVELOPING` | **`50.11s`** | **`MODEL_ERROR` (Rejected)** | `Std 11 Chemistry (Part 2)` (`NCERT (2020)`), `Some BaSic conceptS of chemiStry`, `pdf_p=12`, `fp=a6e65cefb303...` | Rejected cleanly by `INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT` because `LearningCopilotService._build_ollama_runner` caps `num_predict` at `256` tokens. |
| **Biology (`BIO11`)** | `FOUNDATION` | **`40.75s`** | **`DRAFT_READY_FOR_HUMAN_REVIEW`** | `Std 11 Biology (Combined/Single)` (`NCERT (2020)`), `The Living World` / `1.1 DIVERSITY IN THE LIVING WORLD`, `pdf_p=16`, `fp=2eb685c56211...` | Valid conceptual MCQ on *area of observation & organism variety* (`correct_option: "B"`). `DRAFT` only; `formal_assessment_eligible: false`; `difficulty_is_empirically_calibrated: false`. |

### Exact Generated Drafts (Accepted)
- **Physics (`PHY11`, `FOUNDATION`):** *"According to the passage, what is a ‘derived unit’?"* — A: base unit def; **B: unit obtained for a physical quantity by combining the base units**; C: CGS unit; D: BIPM 1971 unit.
- **Biology (`BIO11`, `FOUNDATION`):** *"According to the passage, what primarily drives the observation of a wide variety of living organisms?"* — A: deliberate selection; **B: the increase in the area of observation**; C: microscopic equipment; D: controlled introduction of species.

---

## 4. Remaining Limitations
1. **Token Budget for Offline MCQ Drafting:** `LearningCopilotService._build_ollama_runner` caps `num_predict` at `EDUNAVIKA_OLLAMA_NUM_PREDICT` (`256`), truncating longer `DEVELOPING`/`PROFICIENT` Chemistry JSON outputs; offline batch drafting should support `num_predict=512` without changing Copilot chat limits.
2. **Staging Page-to-Topic Mapping & Title Casing:** Several `ce3b_staging.db` pages have `topic_id = NULL` (requiring chapter-level fallback in the smoke script) and mixed-case OCR titles (e.g., `"Some BaSic conceptS of chemiStry"`).
3. **Human Academic Review:** All generated drafts remain `DRAFT` (`formal_assessment_eligible: false`) and uncalibrated until human review and real pilot responses exist.
