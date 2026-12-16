"""
Sprint 5 Batch 5: Research Pilot Readiness, Representative Candidate Bank,
Form Disjointness, Consent/ML Training Gates, and Historical DB Preservation Tests.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import uuid

from backend.app.domain.enums import ContentType, QuestionStatus
from backend.app.domain.prediction.longitudinal_pipeline import LongitudinalObservationBuilder
from backend.app.models.curriculum_models import LearningContent
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector
from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService


REPO_ROOT = Path(__file__).resolve().parents[2]
RESTORED_HISTORICAL_SHA256 = "993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C"


def test_pilot_question_bank_inventory_and_representative_draft_preparation(db_session, seed_data):
    svc = ResearchPilotReadinessService(db_session)
    inv = svc.audit_pilot_question_bank()
    assert inv["total_target_items"] == 330
    assert inv["pilot_question_bank_status"] == "NOT_READY"
    assert len(inv["topics"]) == 5

    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Chemical Reactions & Ratios",
        content_text="Stoichiometric ratios and reaction trials.",
        source_document="Std-10_Science_English Medium.pdf",
        source_page=4,
        source_reference="Ch. 1",
    )
    db_session.add(lc)
    db_session.commit()

    prep = svc.prepare_representative_pilot_candidate_bank(
        topic_id=seed_data["topic"].id,
        source_content_id=lc.id,
        language="en",
    )
    assert prep["total_staged_drafts"] == 66
    assert prep["slot_counts"] == {
        "R1_DIAGNOSTIC": 10,
        "R2_GUIDED_PRACTICE": 15,
        "R3_IMMEDIATE": 10,
        "R4_DELAYED": 10,
        "R5_CONSOLIDATION": 10,
        "RESERVE": 11,
    }
    assert prep["formal_assessment_eligible"] is False
    assert prep["status_enforced"] == QuestionStatus.DRAFT.value

    quality = svc.audit_assessment_form_quality(topic_id=seed_data["topic"].id)
    assert quality["total_questions"] == 66
    assert quality["duplicate_stems"] == 0
    assert quality["r2_practice_overlap_with_formal"] == 0
    assert quality["missing_source_provenance"] == 0
    assert quality["missing_language"] == 0
    assert quality["formal_assessment_eligible"] == 0
    assert quality["difficulty_calibration_status"] == "AUTHOR_ESTIMATED_NOT_EMPIRICALLY_CALIBRATED"
    assert quality["form_equivalence_status"] == "UNESTABLISHED_PROVISIONAL_BLUEPRINT"

    # STRICT_RESEARCH question selector must NOT expose DRAFT / unreviewed candidates
    strict_pool = LongitudinalQuestionSelector.get_eligible_topic_pool(
        db_session,
        seed_data["topic"].id,
        strict_research=True,
    )
    assert len(strict_pool) == 0


def test_pilot_readiness_report_ml_gate_and_historical_checksum(db_session):
    svc = ResearchPilotReadinessService(db_session)
    report = svc.get_pilot_readiness_report()

    assert report["pilot_question_bank"]["pilot_question_bank_status"] == "NOT_READY"
    assert report["research_participation"]["institutional_approval_obtained"] is False
    assert report["research_participation"]["ordinary_learning_independent_of_consent"] is True
    assert report["ml_scientific_training_gate"]["authorized_observations"] == 0
    assert report["ml_scientific_training_gate"]["synthetic_models_blocked_from_production"] is True
    assert report["ml_scientific_training_gate"]["scientific_model_training"] == "NOT_READY"

    # Empty DB produces zero eligible longitudinal observations
    obs_list = LongitudinalObservationBuilder().build_observations(db_session)
    assert obs_list == []

    # Historical edunavika.db remains untouched
    hist_db = REPO_ROOT / "edunavika.db"
    if hist_db.exists():
        actual_sha = hashlib.sha256(hist_db.read_bytes()).hexdigest().upper()
        assert actual_sha == RESTORED_HISTORICAL_SHA256
