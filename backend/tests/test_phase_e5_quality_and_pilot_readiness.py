"""Phase E.5 Tests: Question Quality Contracts, Strict Eligibility & Pilot Protocol."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

import pytest

from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.domain.longitudinal.state_machine import ConsentStatus, GuardianAuthorizationStatus
from backend.app.models.longitudinal_models import ResearchApprovalRecord, ResearchPseudonym
from backend.app.models import (
    Chapter,
    LearningContent,
    MCQQuestion,
    Standard,
    StudentProfile,
    Subject,
    Topic,
    User,
)
from backend.app.services.longitudinal_service import LongitudinalAssessmentService, LongitudinalValidationError
from backend.app.services.question_quality_service import (
    QuestionQualityValidator,
    ensure_pilot_10_item_protocol,
)


def _seed_quality_fixtures(db):
    std10 = Standard(id=str(uuid.uuid4()), grade_number=10, name="Class 10")
    db.add(std10)
    db.flush()
    subj = Subject(id=str(uuid.uuid4()), standard_id=std10.id, name="Science & Technology", code="SCI10")
    db.add(subj)
    db.flush()
    chap = Chapter(id=str(uuid.uuid4()), subject_id=subj.id, chapter_number=1, title="Chemical Reactions")
    db.add(chap)
    db.flush()
    topic = Topic(id=str(uuid.uuid4()), chapter_id=chap.id, topic_order=1, title="Chemical Reactions and Equations")
    db.add(topic)
    db.flush()
    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        title="NCERT/GSEB Ch 1 Source",
        content_type=ContentType.TEXT,
        content_text="Magnesium ribbon burns with a dazzling white flame to form magnesium oxide.",
    )
    db.add(lc)
    u = User(
        id=str(uuid.uuid4()),
        name="E5 Student",
        email="e5@example.test",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    rev = User(
        id=str(uuid.uuid4()),
        name="E5 Reviewer",
        email="e5_rev@example.test",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db.add_all([u, rev])
    db.flush()
    s = StudentProfile(id=str(uuid.uuid4()), user_id=u.id, standard_id=std10.id, preferred_language="en")
    db.add(s)
    db.commit()
    return {"topic": topic, "lc": lc, "student": s, "rev": rev}


def test_published_without_language_or_formal_flag_is_rejected_by_strict_research(db_session):
    seeded = _seed_quality_fixtures(db_session)
    # Seed 8 PUBLISHED items missing language & formal_assessment_eligible=False
    for i in range(8):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=seeded["topic"].id,
                question_text=f"Legacy Published Q{i + 1}",
                option_a="A",
                option_b="B",
                option_c="C",
                option_d="D",
                correct_option=OptionKey.A,
                status=QuestionStatus.PUBLISHED,
                language=None,
                formal_assessment_eligible=False,
            )
        )
    db_session.commit()

    svc = LongitudinalAssessmentService()
    proto = svc.create_protocol(
        db_session,
        version="v-strict-2-e5",
        name="Strict 2 E5",
        r1_item_count=2,
        r3_item_count=2,
        r4_item_count=2,
        r5_item_count=2,
        question_selection_policy="STRICT_RESEARCH",
    )
    now = datetime.now(timezone.utc)
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-E5-STRICT",
            protocol_version=proto.version,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=90),
            verification_status="VERIFIED",
            verified_by_user_id=seeded["rev"].id,
            verified_at=now,
        )
    )
    db_session.add(
        ResearchPseudonym(
            id=str(uuid.uuid4()),
            student_id=seeded["student"].id,
            pseudonym_id=str(uuid.uuid4()),
            consent_status=ConsentStatus.CONSENTED.value,
            consent_version="v1.0",
            consented_at=now,
            guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
            minor_assent_status="VERIFIED",
            institutional_approval_ref="IRB-E5-STRICT",
            authorized_protocol_version=proto.version,
            consent_expires_at=now + timedelta(days=90),
            approval_expires_at=now + timedelta(days=90),
        )
    )
    db_session.flush()
    with pytest.raises(LongitudinalValidationError, match="Insufficient unseen approved items"):
        svc.create_cycle(
            db_session,
            student_id=seeded["student"].id,
            topic_id=seeded["topic"].id,
            protocol_version=proto.version,
        )


def test_question_quality_validator_12_checks_and_draft_creation(db_session):
    seeded = _seed_quality_fixtures(db_session)

    # Invalid candidate triggers structural errors
    bad = QuestionQualityValidator.validate_candidate(
        db_session,
        topic_id="missing-topic",
        question_text="Hi",
        option_a="Same",
        option_b="same",
        option_c="",
        option_d="D",
        correct_option="Z",
        explanation="",
        source_content_id=None,
        language=None,
        generation_version="",
        scoring_policy="BAD_POLICY",
    )
    assert bad.is_structurally_valid is False
    assert {
        "MISSING_OR_SHORT_QUESTION_TEXT",
        "MISSING_OR_EMPTY_OPTIONS",
        "INVALID_CORRECT_OPTION",
        "MISSING_EXPLANATION",
        "MISSING_OR_INVALID_TOPIC",
        "MISSING_SOURCE_PROVENANCE",
        "MISSING_LANGUAGE_METADATA",
        "MISSING_OR_INVALID_VERSION",
        "UNSUPPORTED_SCORING_TYPE",
    }.issubset(set(bad.errors))

    # Valid candidate is stored as DRAFT and formal_assessment_eligible=False (never auto-approved)
    draft = QuestionQualityValidator.create_draft_candidate(
        db_session,
        topic_id=seeded["topic"].id,
        question_text="What white powder is formed when magnesium ribbon burns in air?",
        option_a="Magnesium oxide",
        option_b="Magnesium chloride",
        option_c="Magnesium sulfate",
        option_d="Magnesium carbonate",
        correct_option="A",
        explanation="Magnesium reacts with oxygen on heating to form magnesium oxide (MgO).",
        source_content_id=seeded["lc"].id,
        language="en",
        learning_objective="Identify products of combustion reactions.",
    )
    assert draft.status == QuestionStatus.DRAFT
    assert draft.formal_assessment_eligible is False

    # Duplicate question in same topic is rejected
    dup = QuestionQualityValidator.validate_candidate(
        db_session,
        topic_id=seeded["topic"].id,
        question_text="What white powder is formed when magnesium ribbon burns in air?",
        option_a="Magnesium oxide",
        option_b="Magnesium chloride",
        option_c="Magnesium sulfate",
        option_d="Magnesium carbonate",
        correct_option="A",
        explanation="Duplicate check",
        source_content_id=seeded["lc"].id,
        language="en",
        generation_version="v1.0-draft",
    )
    assert "DUPLICATE_QUESTION_IN_TOPIC" in dup.errors


def test_pilot_10_item_protocol_coexists_with_provisional_v1(db_session):
    svc = LongitudinalAssessmentService()
    p5 = svc.ensure_default_protocol(db_session)
    p10 = ensure_pilot_10_item_protocol(db_session)
    assert p5.id != p10.id
    assert p5.r1_item_count == 5
    assert p10.r1_item_count == 10
    assert p10.r2_min_practice_attempts == 15
    assert p10.question_selection_policy == "STRICT_RESEARCH"
