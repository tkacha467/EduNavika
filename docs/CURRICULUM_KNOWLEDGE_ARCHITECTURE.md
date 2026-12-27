# EduNavika — Curriculum & Knowledge Architecture

## 1. Canonical Hierarchy
- **Scope:** Standard 11 and Standard 12 Science (`Physics`, `Chemistry`, `Mathematics`, `Biology`) targeting `JEE Main`, `JEE Advanced`, and `NEET UG`. Standards 9 and 10 are permanently excluded.
- **Canonical Identifiers:** Every `standard`, `subject`, `chapter`, and `topic` uses a deterministic UUID primary key in `data/edunavika_runtime.db`. Downstream tables (`learning_events`, `topic_performances`, `learning_contents`, `mcq_questions`) reference `topics.id` by UUID.
- **Invariant:** Semantic reconstruction updates `topics.title` and `topics.description` **without altering `topics.id`**, preserving referential integrity across all longitudinal learner records and staged content.

## 2. Semantic Provenance States
- `EXISTING_MEANINGFUL_PRESERVED`: Manual canonical overrides (`11` topics) preserved verbatim.
- `SOURCE_SECTION_PROPOSED`: Grounded in numbered GSSTB/NCERT textbook subsection headings (`171` topics) via `SOURCE_POSITION_VERIFIED_MAPPING`.
- `UNMAPPED_PLACEHOLDER_RETAINED`: Retained `<Chapter> - Topic <N>` placeholders (`442` topics) where textbook section headings are missing or ambiguous. No synthetic titles are invented.

## 3. Versioned Migration Layer
- Implemented in `backend/app/domain/curriculum/curriculum_migration.py`.
- Separates read-only dry-run planning (`plan_curriculum_migration`) from disposable execution (`apply_curriculum_migration_disposable`) with `ed_curriculum_version_log` auditability.
