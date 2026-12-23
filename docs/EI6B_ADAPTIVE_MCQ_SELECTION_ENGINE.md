# EI-6B — Explainable Adaptive MCQ Selection Engine

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Policy Version:** `ei6b-adaptive-v1.0`
**Scope:** Stateless, read-only `AdaptiveMCQSelectorService` and `POST /api/v1/students/me/adaptive-mcq/next` composing existing `StudentLearningProfileService`, `RecommendationEngineService`, and `LongitudinalQuestionSelector`. No runtime writes, migrations, automatic approvals, model training, new dependencies, full regression, commit, or push.

## 1. Implementation Summary

- **[adaptive_mcq_selector_service.py](file:///D:/EduNavika/backend/app/services/adaptive_mcq_selector_service.py)** (new, stateless, read-only):
  - **Cold-start:** `NO_EVIDENCE`/`LOW` (`< 3` evaluative events) → `EASY` (`FOUNDATIONAL`), exploration disabled.
  - **Evidence-aware progression & anti-escalation:** reads `last_verified_tier` from the most recent evaluative `LearningEvent` metadata; advances `+1` tier max only when supported by sufficient accuracy & hint telemetry. Repeated requests without new evaluative evidence return the exact same deterministic SHA-256 selection (never escalates).
  - **Regression precedence:** declining trend, `recent_accuracy < 50%`, `HIGH` retention risk, `>= 2` repeated mistakes, or `hint_rate >= 0.50` (when telemetry is available) steps down `-1` tier and **strictly overrides progression and exploration**.
  - **Exploration cap (`<= 1 in 5`):** enabled only when `skill_evidence_tier == "SUFFICIENT"` (`>= 5` completed evaluative events), no regression trigger, `base_tier < HARD`, **no exploration in the last 4 completed events**, and `len(eval_events) % 5 == 4`. Disabled when reliable history is unavailable.
  - **Governance & research isolation:** enforces `status in (APPROVED, PUBLISHED)`, `RecommendationEngineService.is_eligible_curriculum_topic(...)`, active-exam `exam_code` filter, blocks selection while a formal longitudinal round (`R1`/`R3`/`R4`/`R5`) is `IN_PROGRESS` (`BLOCKED_ACTIVE_FORMAL_ASSESSMENT`), and excludes all `LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(...)` items.
  - **Safe fallback:** unseen matching tier → unseen adjacent tier → any unseen → least-exposed repeated item → structured **`INSUFFICIENT_QUESTION_BANK`** (`selected_question=None`).
  - **Zero answer leakage:** `_serialize_question_safe(...)` omits `correct_option`, `correct_answer`, `explanation`, and solution metadata before submission.
- **[students.py](file:///D:/EduNavika/backend/app/api/v1/endpoints/students.py)**:
  - Exposes **`POST /api/v1/students/me/adaptive-mcq/next`** (`get_current_student` self-isolation, `403` out-of-standard, `401` unauthenticated, `404` unknown topic).
- **[test_ei6b_adaptive_mcq_selector.py](file:///D:/EduNavika/backend/tests/test_ei6b_adaptive_mcq_selector.py)**:
  - Covers cold-start, repeated-request stability, zero answer leakage, authorization (`403`/`401`), progression (`EASY -> MEDIUM`), regression precedence (`high hint rate -> EASY`), `DRAFT`-only bank (`INSUFFICIENT_QUESTION_BANK`), active formal round block, and reserved R1–R5 exclusion (`0` leakage).

## 2. Audit of `AdaptivePracticeService._ACTIVE_QUESTIONS`

In [adaptive_practice.py](file:///D:/EduNavika/backend/app/services/adaptive_practice.py) (line 51), `_ACTIVE_QUESTIONS: Dict[str, Dict[str, Any]] = {}` is a **process-local in-memory dictionary** used to hold generated questions and their hidden `correct_answer` values:
- **Not durable:** lost on process restart or rolling deploy.
- **Not multi-worker safe:** a submission routed to a different Gunicorn/Uvicorn worker cannot find the session key.
- **Unbounded memory:** no TTL or eviction cap documented on the dictionary.
- **EI-6B mitigation:** `AdaptiveMCQSelectorService` intentionally avoids `_ACTIVE_QUESTIONS` completely, querying persisted `APPROVED`/`PUBLISHED` `MCQQuestion` rows directly with stateless SHA-256 tie-breaking.

## 3. Verification Evidence

- **Focused pytest** (`.venv\Scripts\python.exe -m pytest backend/tests/test_ei6b_adaptive_mcq_selector.py --tb=short -v`):
  - **3 passed, 0 failed, 4 warnings** in `4.00s` (exit code `0`).
- **Ruff** on `adaptive_mcq_selector_service.py`, `students.py`, `test_ei6b_adaptive_mcq_selector.py`:
  - **`All checks passed!`** (exit code `0`).
- **Protected historical DB (`D:\EduNavika\edunavika.db`) SHA-256:**
  - `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C` (**unchanged**).

## 4. Remaining Limitations

- All `146` `mcq_questions` in `data/edunavika_runtime.db` are currently `DRAFT`; calling `POST /api/v1/students/me/adaptive-mcq/next` on the runtime DB will honestly return `INSUFFICIENT_QUESTION_BANK` until human academic reviewers approve items.
- Item difficulty remains intended metadata (`is_empirically_calibrated=False`); BKT/IRT calibration requires real pilot response data.
- `AdaptivePracticeService._ACTIVE_QUESTIONS` remains a legacy in-memory store for SLM-generated ad-hoc practice outside the persisted `MCQQuestion` selector.
