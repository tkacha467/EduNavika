# Academic Review and Publication Protocol (ED-CONTENT-01)

- **Lifecycle States:** `DRAFT` -> `AUTOMATED_VALIDATION_PENDING` -> `AUTOMATED_VALIDATION_PASSED` -> `REVIEW_PENDING` -> (`CHANGES_REQUESTED` | `REJECTED` | `SCIENTIFICALLY_APPROVED`) -> `RIGHTS_PENDING` -> `PUBLICATION_ELIGIBLE`.
- **Separation of Concerns:** `AcademicReviewService` (`backend/app/services/academic_review_service.py`) separates scientific approval from publication rights (`publish_permission`) and restricts decisions (`APPROVE`, `REJECT`, `REQUEST_CORRECTION`) to `REVIEWER` and `ADMIN` roles.
- **Content Protection:** NEET 2021 remains `publish_permission=FORBIDDEN`; GSSTB textbooks remain `RESTRICTED_INTERNAL_PROCESSING_ONLY`; zero unapproved items may be promoted to `data/edunavika_runtime.db`.
