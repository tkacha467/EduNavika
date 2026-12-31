# EduNavika Student Metric Provenance Register (UI-08)

**Date:** 2026-12-31  
**Scope:** Standards 11–12 Science, GSEB, JEE Main, JEE Advanced, NEET UG  
**Mode:** `HEURISTIC_ONLY` (`ENABLE_RESEARCH_ADAPTIVE_API=False`)

This register documents the exact meaning, calculation authority, numerator/denominator, missing-data behavior, and classification of every student-facing metric in EduNavika. No undocumented formula or unvalidated research prediction may be displayed in the student UI.

---

## Classification Key
- **A — Directly Observed Metric:** Exact count or record directly stored from submitted attempts, examinations, or learning events.
- **B — Derived Descriptive Statistic:** Deterministic ratio or summary computed strictly from directly observed records with explicit sample size and denominator-zero guards.
- **C — Heuristic Estimate:** Rule-based operational status (e.g., mastery tier or revision urgency) computed by backend deterministic rules, never presented as calibrated scientific mastery or retention probability.
- **D — Research-Only (Withheld from Students):** Unvalidated ML predictions (forgetting probability, days until forgetting, learning-rate estimation, rank/percentile forecasts).

---

## 1. Student Progress Overview Metrics (`/api/v1/adaptive/progress/{student_id}`)

| Metric (Student Label) | API Source & Field | Class | Numerator / Denominator | Unit & Window | Missing-Data Behavior |
|---|---|---|---|---|---|
| **Questions Attempted** | `GET /adaptive/progress/{id}` -> `overall.total_attempts` | A | Count of recorded question-attempt events | Count (All time, subject-scoped) | Shows `0` + `"Start practising to see your progress"` |
| **Correct Answers** | `overall.correct_attempts` | A | Count of recorded correct question attempts | Count (All time, subject-scoped) | Shown as `0` when `total_attempts == 0` |
| **Observed Practice Accuracy** | `overall.overall_accuracy` | B | `(correct_attempts / total_attempts) * 100` | `%` (All time, subject-scoped) | Shows `"Not yet assessed"` (`--`) when `total_attempts == 0`; never `0%` |
| **Topics Practised** | `overall.topics_studied` / `overall.total_topics_available` | A | Topics with `>= 1` attempt / Active supported topics in scope | Count ratio | Shows `0 of N topics` |
| **Overall Trend** | `overall.overall_trend` (`IMPROVING`, `DECLINING`, `STABLE`, `INSUFFICIENT_DATA`) | C | Backend rule comparing recent vs baseline accuracy | Categorical | Shows `"Not enough history"` when `INSUFFICIENT_DATA` |

---

## 2. Subject Performance Metrics (`topics[]` grouped by `subject_name`)

| Metric (Student Label) | API Source & Field | Class | Calculation & Guards | Missing-Data Behavior |
|---|---|---|---|---|
| **Subject Questions Attempted** | Sum of `topics[i].total_attempts` per `subject_name` | A | Direct sum across active topics in subject | Shows `0 attempts` |
| **Subject Correct Answers** | Sum of `topics[i].correct_attempts` per `subject_name` | A | Direct sum across active topics in subject | Shows `0` |
| **Subject Practice Accuracy** | `(sum_correct / sum_attempts) * 100` (computed only when `sum_attempts > 0`) | B | Explicit denominator-zero guard; accompanied by sample count (`X/Y correct`) | Shows `"No attempts yet"` when `sum_attempts == 0` |
| **Topics Practised in Subject** | Count of `topics[i]` with `total_attempts > 0` / count of `topics[i]` in subject | A | Direct count; avoids ranking subjects with tiny or zero samples | Shows `0 / N topics` |

---

## 3. Topic Progress & Knowledge Health (`/api/v1/adaptive/progress/{id}` & `/api/v1/chapter-exams/concept-map`)

| Metric (Student Label) | API Source & Field | Class | Semantics & Minimum Evidence | Missing-Data / Low-Evidence Behavior |
|---|---|---|---|---|
| **Topic Attempts & Correct** | `topics[].correct_attempts` / `topics[].total_attempts` or `concepts[].attempted` / `concepts[].correct` | A | Direct count of submitted questions for the topic | Shows `"Not practised yet"` when `0` |
| **Topic Observed Accuracy** | `topics[].accuracy` | B | `(correct_attempts / total_attempts) * 100` | Withheld (`--`) when `total_attempts == 0` |
| **Topic Progress Tier** | `topics[].mastery_level` (`UNASSESSED`, `NOVICE`, `DEVELOPING`, `PROFICIENT`, `MASTERED`) | C | Operational heuristic tier; NOT calibrated scientific mastery | Mapped to plain labels: `Not Studied`, `Needs Practice`, `Developing`, `Doing Well`, `Strong` |
| **Concept Evidence Status** | `concepts[].evidence_status` (`UNASSESSED`, `INSUFFICIENT_EVIDENCE`, `NEEDS_PRACTICE`, `ADEQUATE_OBSERVED_PERFORMANCE`) | C | Requires `>= 3` observed attempts before classifying beyond `INSUFFICIENT_EVIDENCE` | Shows `"Need more practice (<3 Qs)"` when `< 3` attempts |
| **Revision Due / Upcoming** | `GET /adaptive/revision-plan/{id}` -> `due_today_count`, `upcoming_count`, `completed_today_count` | C | Scheduled rule-based revision counts; distinct from retention | Shows `0 due` when plan is empty |

---

## 4. Examination History & Results (`/api/v1/chapter-exams/sessions`, `/sessions/{id}/results`)

| Metric (Student Label) | API Source & Field | Class | Semantics & Guards | Missing-Data / Edge Behavior |
|---|---|---|---|---|
| **Session Status** | `sessions[].status` (`IN_PROGRESS`, `SUBMITTED`, `EXPIRED`) | A | Backend authoritative session lifecycle state | Unfinished (`IN_PROGRESS`) attempts never show a completed score |
| **Authoritative Score** | `results.total_score` / `results.max_possible_score` | A | Backend-computed under the session's `exam_code` marking policy; supports negative scores | Never recalculated in JS; never clamped to `0` if negative |
| **Accuracy (Attempted)** | `results.accuracy` | B | `correct_count / (correct_count + incorrect_count)` (excludes unattempted) | Shows `"N/A"` when `accuracy === null` or `0` attempted |
| **Percentage of Max Marks** | `(total_score / max_possible_score) * 100` (when `max_possible_score > 0`) | B | Distinct from Attempted Accuracy; can be negative if `total_score < 0` | Shows `"N/A"` when `max_possible_score <= 0` |
| **Correct / Incorrect / Skipped** | `results.correct_count`, `results.incorrect_count`, `results.unattempted_count` | A | Backend authoritative counts | Always non-negative integers |
| **Negative Marking Impact** | Sum of `abs(points_awarded)` where `points_awarded < 0` in `results.question_review` | B | Derived strictly from backend-awarded question points | Shows `0.0 marks` when no negative marks deducted |
| **Mistake Entries** | `GET /chapter-exams/mistake-notebook` -> `summary`, `entries[]` | A | Derived from submitted exam responses only; resolved only by subsequent correct attempt | Empty state `"No mistakes recorded yet"` |

---

## 5. Withheld Research-Only Metrics (Class D — Never Shown to Students)
- Calibrated forgetting probabilities
- Estimated days until forgetting
- Learning-rate estimation (`learning_rate`)
- Predicted examination ranks or percentiles
- Guaranteed score improvement claims
- Unverified AI/heuristic "study hours" summed from estimated durations
