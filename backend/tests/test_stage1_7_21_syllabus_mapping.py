"""Stage 1.7.21 automated tests: Versioned Syllabus Mapping & Eligibility Enforcement."""

from __future__ import annotations

from backend.app.domain.question_eligibility import (
    QuestionPurpose,
    filter_eligible_questions,
)
from backend.app.domain.syllabus_mapping import (
    CurriculumTopicRef,
    InclusionStatus,
    MappingRelationship,
    SyllabusUnit,
    SyllabusVersion,
    filter_mappings_for_student,
    is_subject_eligible_for_exam,
    map_syllabus_units_to_curriculum,
)


def _sample_curriculum() -> list[CurriculumTopicRef]:
    return [
        CurriculumTopicRef("t_phy_1", 11, "PHY11", "Laws of Motion", "Newton's Laws of Motion"),
        CurriculumTopicRef("t_phy_2", 11, "PHY11", "Thermodynamics", "Carnot Engine"),
        CurriculumTopicRef("t_che_1", 11, "CHE11", "Equilibrium", "Chemical Equilibrium"),
        CurriculumTopicRef("t_mat_1", 12, "MAT12", "Integrals", "Definite Integrals"),
        CurriculumTopicRef("t_bio_1", 11, "BIO11", "Cell", "Cell Division"),
    ]


def test_exam_subject_boundaries_pcm_vs_pcb() -> None:
    assert is_subject_eligible_for_exam("JEE_MAIN", "PHY11") is True
    assert is_subject_eligible_for_exam("JEE_MAIN", "MAT12") is True
    assert is_subject_eligible_for_exam("JEE_MAIN", "BIO11") is False
    assert is_subject_eligible_for_exam("JEE_ADVANCED", "BIO12") is False
    assert is_subject_eligible_for_exam("NEET_UG", "BIO11") is True
    assert is_subject_eligible_for_exam("NEET_UG", "MAT11") is False


def test_version_isolation_exact_partial_unresolved_and_idempotency() -> None:
    v2025 = SyllabusVersion("JEE_MAIN", 2025, "NTA_2025", "asset_1", "NTA")
    v2026 = SyllabusVersion("JEE_MAIN", 2026, "NTA_2026", "asset_2", "NTA")
    assert v2025.version_id != v2026.version_id

    units = [
        SyllabusUnit(v2025.version_id, "Physics", "Mechanics", "Newton's Laws of Motion", 2, "p.2"),
        SyllabusUnit(v2025.version_id, "Physics", "Thermal", "Carnot Heat Engine Cycle", 4, "p.4"),
        SyllabusUnit(v2025.version_id, "Biology", "Cell", "Cell Division", 1, "p.1"),
        SyllabusUnit(v2025.version_id, "Chemistry", "Nuclear", "Unmatched Exotic Unit", 9, "p.9"),
    ]
    curr = _sample_curriculum()

    r1 = map_syllabus_units_to_curriculum(v2025, units, curr)
    r2 = map_syllabus_units_to_curriculum(v2025, units, curr)
    assert r1.accepted_mappings == r2.accepted_mappings
    assert r1.review_queue == r2.review_queue
    assert r1.rejected_cross_subject == 1
    assert len(r1.accepted_mappings) == 1
    assert r1.accepted_mappings[0].relationship == MappingRelationship.EXACT_MATCH
    assert r1.accepted_mappings[0].reviewer_status == "PENDING"
    assert r1.metrics["precision"] == "NOT_EVALUATED"

    # Student-facing filter excludes partial & unresolved
    student_visible = filter_mappings_for_student(r1.accepted_mappings + r1.review_queue)
    assert len(student_visible) == 1
    assert student_visible[0].inclusion_status == InclusionStatus.ACTIVE


def test_filter_eligible_questions_blocks_ineligible_records() -> None:
    records = [
        {
            "id": "q_ok",
            "question_type": "SCQ",
            "exam_paper_id": "ep1",
            "topic_id": "t1",
            "answer_verification_status": "VERIFIED",
            "quarantine_status": "CLEAN",
            "rights_status": "RIGHTS_CLEARED",
            "publish_permission": "APPROVED",
            "scoring_policy_version": "v1",
        },
        {
            "id": "q_pending_rights",
            "question_type": "SCQ",
            "exam_paper_id": "ep1",
            "topic_id": "t1",
            "answer_verification_status": "VERIFIED",
            "quarantine_status": "CLEAN",
            "rights_status": "PENDING_LEGAL_REVIEW",
            "publish_permission": "APPROVED",
            "scoring_policy_version": "v1",
        },
        {
            "id": "q_quarantined",
            "question_type": "SCQ",
            "exam_paper_id": "ep1",
            "topic_id": "t1",
            "answer_verification_status": "VERIFIED",
            "quarantine_status": "QUARANTINED_MIXED_PROVENANCE",
            "rights_status": "RIGHTS_CLEARED",
            "publish_permission": "APPROVED",
            "scoring_policy_version": "v1",
        },
    ]
    assert [r["id"] for r in filter_eligible_questions(records, QuestionPurpose.STUDENT_PRACTICE)] == ["q_ok"]
    assert [r["id"] for r in filter_eligible_questions(records, QuestionPurpose.SCORED_EXAM)] == ["q_ok"]
    assert len(filter_eligible_questions(records, QuestionPurpose.REVIEWER_INSPECTION, reviewer_authorized=True)) == 3
    assert len(filter_eligible_questions(records, QuestionPurpose.REVIEWER_INSPECTION, reviewer_authorized=False)) == 0
