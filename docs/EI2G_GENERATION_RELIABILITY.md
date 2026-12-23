# EI-2G — Reliable Scientific MCQ Generation Verification

**Date:** 2026-12-21  
**Branch:** `feat/longitudinal-assessment-engine`  
**Scope:** Dedicated offline `DRAFT` MCQ generation configuration, Ollama structured JSON schema output, bounded 1-retry truncation recovery, independent SymPy verification, and 3 targeted live Gemma 3 4B tests.

---

## 1. Configuration Separation & Reliability Changes (`backend/app/services/textbook_rag_service.py`)
- **Offline MCQ Config (Decoupled from Interactive Copilot):**
  - `OFFLINE_MCQ_DEFAULT_NUM_PREDICT = 512` (Copilot stays at `256`)
  - `OFFLINE_MCQ_DEFAULT_NUM_CTX = 2048` (Copilot stays at `1024`)
  - `OFFLINE_MCQ_DEFAULT_TIMEOUT_SECONDS = 120.0` (Copilot stays at `90.0`)
  - `OFFLINE_MCQ_MAX_RETRIES = 1` (at most **one** bounded retry on truncated or malformed JSON output)
- **Structured JSON Schema Output (`MCQ_JSON_SCHEMA`):** Passed via Ollama `/api/chat` `"format": MCQ_JSON_SCHEMA` (`required` fields + `correct_option` enum `["A","B","C","D"]` + nullable `math_check_expression`).
- **Preserved Safeguards:** Reuses shared `_INFERENCE_SEMAPHORE` (concurrency `1`), enforces loopback-only Ollama URLs (`NON_LOCAL_OLLAMA_URL_BLOCKED`), rejects `done_reason == "length"` (`INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT`), and keeps all outputs strictly `DRAFT` with `formal_assessment_eligible: false` and `difficulty_is_empirically_calibrated: false`.

---

## 2. Focused Tests & Static Analysis
- **Pytest (`backend/tests/test_ei2_textbook_rag.py`):** **`5 passed, 7 warnings in 10.48s`** (exit code `0`; FastAPI `on_event` & SwigPy deprecation warnings).
  - Covers offline/Copilot config separation, non-loopback rejection, 1-retry recovery on truncation, and bounded failure after 2 total attempts.
- **Ruff Check:** **`All checks passed!`** on `backend/app/services/textbook_rag_service.py` and `backend/tests/test_ei2_textbook_rag.py`.
- **Protected Historical Database (`D:\EduNavika\edunavika.db`):** SHA-256 unchanged at `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`.

---

## 3. Targeted Live Gemma 3 4B Results (All 3 Completed on Attempt 1)

| Subject | Intended Difficulty | Latency | Attempts | Pipeline Status | Independent Review Verdict |
|---|---|---|---|---|---|
| **Chemistry (`CHE11`)** | `DEVELOPING` | **`37.42s`** | `1` | `DRAFT_READY_FOR_HUMAN_REVIEW` | **HUMAN REVIEW REJECT** — Option C (*dry battery*) selected, but explanation defends Option B (*caustic soda*), and both are redox processes. |
| **Physics (`PHY11`)** | `PROFICIENT` | **`41.25s`** | `1` | `DRAFT_READY_FOR_HUMAN_REVIEW` | **VERIFIED CORRECT** — `v = u + a*t` with `u=0, v=18, t=2` → SymPy `solve(Eq(18, 0 + a*2), a) = [9]` (`9 m/s²`, Option C). Model left `math_check_expression: null`. |
| **Mathematics (`MAT11`)** | `PROFICIENT` | **`49.04s`** | `1` | `DRAFT_READY_FOR_HUMAN_REVIEW` | **HUMAN REVIEW REJECT / REWRITE** — Prompt says *"Prove that P²Rn = Sⁿ"*, leaking Option C directly in the stem. |

### Exact Source Citations
- **Chemistry (`CHE11`):** `Std 11 Chemistry (Part 2)` (`NCERT (2020)`), `Some BaSic conceptS of chemiStry`, `pdf_p=12`, `printed_p=null`, `fp=a6e65cefb303aeaec3c489e30be8d073b9a44d6563b561c390f313a4439b116f`.
- **Physics (`PHY11`):** `Std 11 Physics (Part 1)` (`GSEB/NCERT (2025)`), `MOTION IN A STRAIGHT LINE`, `pdf_p=30`, `printed_p=null`, `fp=7012100a76e1cc0e31b88d94bd5fefa7fefc3cece0954dfa8b86bdc25d79ae4f`.
- **Mathematics (`MAT11`):** `Std 11 Mathematics (Combined/Single)` (`GSEB/NCERT (2025)`), `Sequences and Series`, `pdf_p=163`, `printed_p=150`, `fp=7fe8870493754d35e8e25e182130ceb7391bbd0028f814f25de1787304cb765f`.

---

## 4. Key Takeaways & Next Hardening Candidates
1. **Truncation Resolved:** `num_predict=512` + `num_ctx=2048` + Ollama structured JSON schema eliminated the Chemistry truncation (`3/3` completed on attempt 1 in `37–49s`).
2. **Academic Quality Checks Needed Before Batch Drafting:**
   - **Explanation-to-option consistency check:** Flag when `explanation` matches a *different* option's tokens better than `correct_option` (catches the Chemistry B-vs-C mismatch).
   - **Answer-leak-in-stem check:** Reject stems containing `"prove that"` or repeating the exact `correct_option` formula verbatim (catches the Mathematics G.P. stem leak).
3. **Human Review Remains Mandatory:** All 3 outputs remain strictly `DRAFT`, uncalibrated, and ineligible for student assessment.
