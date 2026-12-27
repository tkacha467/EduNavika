# Knowledge Decay Target Definition (`ED-CORE-02`)

## 1. Operational Target
- **Target (`target_incorrect`):** `1 - correct` on a subsequent interaction for `(learner_research_id, external_skill_id)` **conditional on** `prior_acquisition_eligible == 1` (`prior_skill_correct >= 1`).
- **Eligible Rows (`ASSISTments 2009–2010`):** `265,414` of `346,860` (`81,446` excluded as first interaction or lacking prior success).

## 2. Scientific Limitations & Confounders
- An incorrect subsequent response (`target_incorrect == 1`) is an operational proxy, **not** direct proof of biological forgetting — it can also reflect guessing, item difficulty, inattention, or initial partial understanding.
- **No Wall-Clock Timestamps:** `ASSISTments 2009–2010` records `order_id` sequence and `steps_since_last_skill_practice`, not wall-clock UTC timestamps; wall-clock survival/half-life modeling requires timestamped prospective EduNavika data.
- **Right Censoring:** Learners who stop practicing a skill are unobserved, never labeled as forgotten.
