# EduNavika — PR-05.4 Research Governance Checklist

**Status:** Preparation Complete — **Zero approvals recorded, zero participants enrolled.**

## 1. Institutional & Ethics Review
- [ ] Written ethics/institutional approval obtained for the specific `protocol_version`.
- [ ] Authorized verifier records approval in `research_approval_records` with `approval_ref`, `valid_from`, `valid_until`, `verification_status="VERIFIED"`, `verified_by_user_id`, and `verified_at`.
- [ ] Confirm expired or revoked approvals immediately block `STRICT_RESEARCH` cycle creation and export.

## 2. Participant Consent & Minor Assent
- [ ] Adult participants (18+) sign versioned informed consent (`consent_status`, `consent_version`, `consented_at`, `consent_expires_at`).
- [ ] Minor Std 11–12 participants (< 18) provide **both** verified guardian authorization (`guardian_authorization_status`) **and** age-appropriate minor assent (`minor_assent_status`).
- [ ] Institutional enrollment **never** implies research consent.

## 3. Privacy, Pseudonymization & Data Minimization
- [ ] Assign UUID `pseudonym_id` in `research_pseudonyms` separate from PII tables.
- [ ] Exclude raw names, emails, phones, and raw `student_id` from flat ML training exports (`group_pseudonym_id` only).
- [ ] Collect only fields strictly required for the approved R1–R5 retention protocol.

## 4. Withdrawal & Deletion Procedures
- [ ] Withdrawal sets `withdrawn_at` immediately, blocking new cycles, submissions, and future exports.
- [ ] Documented retention window and deletion verification workflow signed off by supervising faculty.

## 5. Access Control & Researcher Responsibilities
- [ ] Least-privilege RBAC enforced (`STUDENT`, `TEACHER`, `REVIEWER`, `ADMIN`); researchers cannot modify protected runtime/historical databases.
- [ ] `ENABLE_RESEARCH_ADAPTIVE_API=False` and `ALLOW_DEV_DEMO_FIXTURES=False` enforced outside authorized isolated demos.
- [ ] Academic supervisor signs off on protocol deviations, missing-data reporting, and external-vs-domain generalization disclaimers.
