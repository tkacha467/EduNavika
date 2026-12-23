# EI-6A — Adaptive Difficulty & Personalized MCQ Selection Architecture Audit

**Date:** December 21, 2026
**Branch:** `feat/longitudinal-assessment-engine` (parent commit `4983da1`)
**Scope:** Read-only architecture audit designing an explainable, safe, versioned adaptive difficulty & MCQ selection policy reusing existing `AdaptivePracticeService`, `KnowledgeModelService`, `RecommendationEngineService`, `StudentLearningProfileService`, and `LongitudinalQuestionSelector`.
**Status:** **`ARCHITECTURE_COMPLETE / ML_CALIBRATION: NOT_READY`**

> **Strict Read-Only Boundaries:** No model training, runtime writes, migrations, new dependencies, live LLM generation, full regression, commit, or push were performed. Response speed alone is **never** treated as mastery or intelligence.

---

## 1. Existing Component Audit & Runtime Question-Bank Reality

### 1.1 Existing Components (Reuse — Do Not Duplicate)
- **`AdaptivePracticeService`** ([adaptive_practice.py](file:///D:/EduNavika/backend/app/services/adaptive_practice.py)):
  - Has deterministic `determine_difficulty(profile, retention_risk, trend, recent_error_notes)` mapping to `FOUNDATIONAL` / `GUIDED` / `APPLICATION` / `CHALLENGE` with explainable reason strings.
  - **Gaps identified:** Does not consume EI-5B `skill_evidence_tier`, `repeated_mistake_count`, `hint_rate` (unknown vs `0`), or `question_exposure` counts; uses an in-memory `_ACTIVE_QUESTIONS` store; lacks explicit policy versioning, exploration logic, and structured `INSUFFICIENT_QUESTION_BANK` responses.
- **`KnowledgeModelService`** ([knowledge_model.py](file:///D:/EduNavika/backend/app/services/knowledge_model.py)):
  - Deterministic 4-tier topic mastery (`UNASSESSED`, `NOVICE`, `DEVELOPING`, `PROFICIENT`, `MASTERED`), split-half `trend` (`>= 4` events), `retention_risk`. Leaves `learning_pace=None` and `current_difficulty=None`.
- **`StudentLearningProfileService`** ([student_learning_profile_service.py](file:///D:/EduNavika/backend/app/services/student_learning_profile_service.py)):
  - Read-only EI-5B/5C aggregator returning point-in-time `observed_behaviour`, provisional `evidence_status` (`NO_EVIDENCE`/`LOW`/`MODERATE`/`SUFFICIENT`), `estimated_mastery`, `longitudinal_state`, and `forgetting_forecast` (`NOT_READY`, `probability=None`).
- **`RecommendationEngineService`** ([recommendation_engine.py](file:///D:/EduNavika/backend/app/services/recommendation_engine.py)):
  - Provides `is_eligible_curriculum_topic(...)` enforcing active topic status, placeholder exclusion, student `standard_id` alignment, and optional `exam_code` links.
- **`LongitudinalQuestionSelector`** ([longitudinal_question_selector.py](file:///D:/EduNavika/backend/app/services/longitudinal_question_selector.py)):
  - Already implements `get_eligible_topic_pool(strict_research=...)`, `get_student_prior_exposure_counts(...)`, and **`get_reserved_question_ids_for_cycle(...)`** so R2 guided practice never exposes future formal R1/R3/R4/R5 items.

### 1.2 Read-Only Runtime MCQ Bank Snapshot (`D:\EduNavika\data\edunavika_runtime.db`)
Measured on December 21, 2026 (`mode=ro`):
- **`mcq_questions` by status:** `DRAFT = 146`, **`APPROVED/PUBLISHED = 0`**
- **`formal_assessment_eligible`:** `0 / 146` (`100%` ineligible)
- **Intended difficulty breakdown (uncalibrated metadata):** `EASY = 73`, `MEDIUM = 54`, `HARD = 19`

**Implication:** Adaptive MCQ selection **must** handle zero/insufficient approved pool capacity gracefully (`INSUFFICIENT_QUESTION_BANK`) rather than relaxing approval guards or serving `DRAFT` items to students.

---

## 2. Comparison of Adaptive Difficulty Approaches

| Approach | Data Required | Complexity | Interpretability | Current EduNavika Readiness |
|---|---|---|---|---|
| **Fixed Difficulty** | Item difficulty labels only | `O(1)` | High | Ready (baseline control only; ignores learner state). |
| **Explainable Rule-Based** | Topic mastery, recent accuracy, trend, hint rate, repeated mistakes, exposure counts | `O(N)` over eligible topic pool | **Highest** (auditable reason codes) | **RECOMMENDED for EI-6B** (zero training data required, fully deterministic). |
| **Bayesian Knowledge Tracing (BKT)** | Per-skill binary response sequences (`100+` learners, `>= 10` items/skill for stable `p_L0`, `p_T`, `p_G`, `p_S`) | `O(T)` per student-skill | High | **NOT_READY** (`0` real telemetry rows, no fine-grained skill-tag matrix). |
| **Item Response Theory (IRT 1PL/2PL/3PL)** | Large sparse student × item matrix (`200–1,000+` responses per item for 2PL discrimination `a_i` & difficulty `b_i`) | `O(I × S × iter)` EM/MLE fitting | High (psychometric standard) | **NOT_READY** (`0` real responses, `0` approved research items). |

---

## 3. Explainable Adaptive Policy Design (`ei6a-adaptive-v1.0`)

### 3.1 Intended vs Calibrated Difficulty (Mandatory Separation)
- **`intended_difficulty`:** Authored/generated label (`EASY` / `MEDIUM` / `HARD` mapped from `FOUNDATIONAL` / `GUIDED` / `APPLICATION` / `CHALLENGE`). **Not** empirically calibrated.
- **`calibrated_difficulty`:** Remains `None` (`is_empirically_calibrated = False`) until real pilot IRT calibration passes statistical gates.
- **Response Speed Rule:** Latency is **never** used alone to raise difficulty or infer mastery. Fast wrong answers may flag impulsivity (`FAST_ERROR_CAUTION`) only as a secondary diagnostic note.

### 3.2 Inputs (Point-in-Time Only `<= t_now`)
- `mastery_level`, `recent_accuracy_percent`, `trend_label`, `retention_risk`
- `skill_evidence_tier` (`NO_EVIDENCE` / `LOW` / `MODERATE` / `SUFFICIENT` — provisional sample-count tier)
- `repeated_mistake_count` & `mistake_resolution_rate`
- `hint_telemetry_available` & `hint_rate` (missing telemetry is treated as **unknown**, never `0.0`)
- `prior_exposure_count` per candidate `question_id`
- `reserved_formal_ids` from `LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(...)`

### 3.3 Cold-Start, Progression, Regression & Exploration Rules
1. **Cold-Start (`NO_EVIDENCE` / `LOW`):** Target `EASY` (`FOUNDATIONAL`). Never jump to `HARD` on `< 3` evaluative observations, even if the first 1–2 answers are correct.
2. **Progression (+1 step max per update):** Advance `EASY -> MEDIUM` when `MODERATE`/`SUFFICIENT` evidence and `recent_accuracy >= 70%` with `hint_rate <= 0.25` (or unknown hints + `recent_accuracy >= 75%`). Advance `MEDIUM -> HARD` when `SUFFICIENT` evidence (`>= 5` eval events), `recent_accuracy >= 85%`, `trend != DECLINING`, `repeated_mistake_count == 0` (or all resolved), and `hint_rate <= 0.15` (or unknown hints + `recent_accuracy >= 90%`).
3. **Regression (-1 step max):** Step down 1 tier on `trend == DECLINING`, `recent_accuracy < 50%`, `retention_risk == HIGH`, **or** `repeated_mistake_count >= 2` (unresolved) **or** `hint_telemetry_available == True` and `hint_rate >= 0.50`.
4. **Controlled Exploration:** Once `SUFFICIENT` evidence is reached at `EASY` or `MEDIUM`, deterministically allocate at most **1 in 5** practice selections (20%, seeded SHA-256) to one tier higher as a low-stakes stretch probe — **never** while `retention_risk == HIGH` or `repeated_mistake_count >= 2`.
5. **Repeated-Question Prevention & Fallback:**
   - **Priority 1:** Unseen (`prior_exposure_count == 0`) approved items matching target difficulty.
   - **Priority 2:** Unseen approved items in adjacent difficulty (`±1` tier), tagged `DIFFICULTY_FALLBACK_ADJACENT`.
   - **Priority 3:** Least-recently-exposed approved items (preferring unresolved repeated mistakes for spaced remediation), tagged `REPEATED_ITEM_FALLBACK`.
   - **Priority 4:** Return structured **`INSUFFICIENT_QUESTION_BANK`** (`selected_question = None`, explicit `reason_codes`) when `0` eligible approved items exist. **Never** fall back to `DRAFT`, `REJECTED`, quarantined, or out-of-standard items.

---

## 4. Non-Negotiable Governance & Research Isolation Guards

Every candidate question **must** pass all five hard gates before selection:
1. **Academic Approval:** `status in (APPROVED, PUBLISHED)` (never `DRAFT`, `REJECTED`, or `QUARANTINED`).
2. **Content-Purpose Eligibility:** `student_learning`/practice eligible; formal-only reserved items excluded.
3. **Curriculum Authorization:** `RecommendationEngineService.is_eligible_curriculum_topic(db, student, topic, exam_code=exam_code)`.
4. **Active-Exam Restrictions:** respects active `exam_code` filter when set.
5. **R1–R5 Research Non-Contamination:** **always** excludes `LongitudinalQuestionSelector.get_reserved_question_ids_for_cycle(...)` for any active longitudinal cycle on `(student_id, topic_id)`, and tags every adaptive selection with `source="ADAPTIVE_PRACTICE"`, `formal_research_eligible=False`, and `policy_version="ei6a-adaptive-v1.0"`.

---

## 5. Policy Versioning, Explainability & Evaluation Metrics

Every selection output must include:
- `policy_version`: `"ei6a-adaptive-v1.0"`
- `target_difficulty` (`FOUNDATIONAL`/`GUIDED`/`APPLICATION`/`CHALLENGE`) + `mapped_item_difficulty` (`EASY`/`MEDIUM`/`HARD`)
- `is_empirically_calibrated`: `False`
- `selection_mode`: `PRIMARY_MATCH` | `EXPLORATION_STRETCH` | `DIFFICULTY_FALLBACK_ADJACENT` | `REPEATED_ITEM_FALLBACK` | `INSUFFICIENT_QUESTION_BANK`
- `reason_codes`: structured list (e.g., `["COLD_START_LOW_EVIDENCE", "STEP_DOWN_HIGH_HINT_RATE", "RESERVED_FORMAL_ITEMS_EXCLUDED"]`)
- `human_readable_reason`: concise explanation suitable for student/teacher transparency
- **Future offline evaluation metrics (once real pilot data exists):** target-zone accuracy band (`60%–80%` productive struggle), unseen-item coverage rate, repeated-item fallback rate, formal-reservation leak count (must always equal **`0`**), and uncalibrated-vs-calibrated Brier/AUC comparison post-pilot.

---

## 6. Bounded EI-6B Implementation Plan

1. **Create `AdaptiveMCQSelectorService`** (new, read-only, zero DB migration) implementing policy **`ei6a-adaptive-v1.0`** by composing `StudentLearningProfileService`, `RecommendationEngineService`, and `LongitudinalQuestionSelector` — without duplicating existing mastery or recommendation services.
2. **Expose `POST /api/v1/students/me/adaptive-mcq/next`** (strict student-self isolation, optional `topic_id`/`subject_id`/`exam_code`, never mutating formal R1–R5 assignments).
3. **Add focused tests** covering: cold-start, progression, regression (hint rate, repeated mistakes, declining trend), controlled exploration, response-speed non-abuse, repeated-question fallback, `INSUFFICIENT_QUESTION_BANK` on `DRAFT`-only pool, out-of-standard `403`, and **zero leakage of reserved R1–R5 formal items**.
4. **Do not** train BKT/IRT models, fabricate difficulty calibrations, alter frozen 39-feature research contracts, or auto-approve `DRAFT` questions.
