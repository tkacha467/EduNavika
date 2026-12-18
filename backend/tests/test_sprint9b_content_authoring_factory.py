"""
Sprint 9B: Scalable Academic Content Authoring Factory, Canonical Alias Registry,
66-Item Acids/Bases/Salts Batch, Reviewer Integration, and Security Guard Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from fastapi.testclient import TestClient
import pytest

from backend.app.core.security import create_access_token
from backend.app.domain.enums import ContentType, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.main import app
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.auth_models import AuthSession
from backend.app.models.core_models import User
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.academic_review_service import AcademicReviewService
from backend.app.services.content_authoring_factory import (
    CandidateAuthoringSpec,
    ContentAuthoringFactory,
    CurriculumMappingRegistry,
    build_acids_bases_salts_66_specs,
)


def _seed_ch2_env(db_session):
    std = Standard(grade_number=10, name=f"Std 10 9B {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science & Technology", code=f"sci_9b_{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=2, title="Acids, Bases and Salts", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Acids, Bases and Salts", is_active=True)
    db_session.add(top)
    db_session.flush()
    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=top.id,
        title="NCERT Class 10 Ch. 2 — Acids, Bases and Salts",
        content_type=ContentType.TEXT,
        content_text="Acids produce H+(aq) ions, bases produce OH-(aq) ions, and neutralization forms salt and water.",
    )
    db_session.add(lc)
    stu = User(
        id=str(uuid.uuid4()),
        name="Stu 9B",
        email=f"stu9b_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    rev = User(
        id=str(uuid.uuid4()),
        name="Rev 9B",
        email=f"rev9b_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add_all([stu, rev])
    db_session.commit()
    return top, lc, stu, rev


def test_sprint9b_canonical_alias_resolution_non_destructive():
    assert CurriculumMappingRegistry.canonical_subject_id("566dc91d-aef0-4d10-8cd8-9200b7ea7b66") == "3bc01354-0bdc-4b5a-a9cd-dc7213616a5d"
    aliases = CurriculumMappingRegistry.equivalent_topic_ids("5a321a44-bc06-4db4-a50f-5e53f913b612")
    assert "5a321a44-bc06-4db4-a50f-5e53f913b612" in aliases
    assert "f35b0ee4-25e9-428e-b90b-391767cc35c7" in aliases


def test_sprint9b_66_candidate_batch_idempotency_quality_and_reviewer_guards(db_session):
    top, lc, stu, rev = _seed_ch2_env(db_session)
    factory = ContentAuthoringFactory(db_session)
    specs = build_acids_bases_salts_66_specs()
    assert len(specs) == 66

    # 1. Author 66 original DRAFT candidates
    res = factory.author_batch(
        topic_id=top.id,
        source_content_id=lc.id,
        specs=specs,
        batch_version="ch2-pilot-v1",
    )
    db_session.commit()

    assert res["created_count"] == 66
    assert res["reused_count"] == 0
    assert res["rejected_count"] == 0
    assert res["slot_counts"] == {
        "R1_DIAGNOSTIC": 10,
        "R2_GUIDED_PRACTICE": 15,
        "R3_IMMEDIATE": 10,
        "R4_DELAYED": 10,
        "R5_CONSOLIDATION": 10,
        "RESERVE": 11,
    }
    assert res["answer_key_bias_detected"] is False
    assert res["near_duplicate_stem_pairs"] == []
    assert res["all_candidates_draft"] is True
    assert res["certification_status"] == "SCREENING_ONLY_NOT_ACADEMIC_CERTIFICATION"

    # 2. Idempotency: re-running same batch reuses all 66 without duplicating
    res_again = factory.author_batch(
        topic_id=top.id,
        source_content_id=lc.id,
        specs=specs,
        batch_version="ch2-pilot-v1",
    )
    assert res_again["created_count"] == 0
    assert res_again["reused_count"] == 66

    # 3. Invalid answer key rejected
    bad_spec = CandidateAuthoringSpec(
        round_slot="R1_DIAGNOSTIC",
        learning_objective="Test invalid key",
        question_text="Which unique compound tests invalid option keys in Sprint 9B?",
        option_a="A1",
        option_b="B1",
        option_c="C1",
        option_d="D1",
        correct_option="E",
        explanation="Invalid key.",
        difficulty=QuestionDifficulty.EASY,
    )
    with pytest.raises(ValueError, match="INVALID_CORRECT_OPTION"):
        factory.author_batch(
            topic_id=top.id,
            source_content_id=lc.id,
            specs=[bad_spec],
            batch_version="ch2-bad-v1",
        )

    # 4. Semantic / cross-round overlap rejected
    overlap_spec = CandidateAuthoringSpec(
        round_slot="R4_DELAYED",
        learning_objective="Overlap check",
        question_text="Which natural indicator turns reddish-brown when soap solution is applied to a stain?",
        option_a="Turmeric",
        option_b="Litmus",
        option_c="Phenolphthalein",
        option_d="Methyl orange",
        correct_option="A",
        explanation="Duplicate.",
    )
    res_overlap = factory.author_batch(
        topic_id=top.id,
        source_content_id=lc.id,
        specs=[overlap_spec],
        batch_version="ch2-overlap-v1",
    )
    assert res_overlap["created_count"] == 0
    assert res_overlap["rejected_count"] == 1
    assert res_overlap["rejected_items"][0]["reason"] == "SEMANTIC_OR_CROSS_ROUND_OVERLAP"

    # 5. Reviewer queue exposes provenance, explanation, round_slot, quality_flags, fingerprint
    rev_svc = AcademicReviewService(db_session)
    queue = rev_svc.list_mcq_review_queue(topic_id=top.id, status_filter="DRAFT", limit=10)
    assert queue["total"] == 66
    first = queue["items"][0]
    assert first["source_content_id"] == lc.id
    assert first["explanation"]
    assert first["round_slot"] == "R1_DIAGNOSTIC"
    assert first["quality_flags"] == []
    assert first["content_fingerprint"]

    # 6. Stale review fingerprint rejected if item changed after queue load
    q_obj = db_session.query(MCQQuestion).filter(MCQQuestion.id == first["id"]).first()
    q_obj.question_text = q_obj.question_text + " (edited)"
    db_session.commit()
    with pytest.raises(RuntimeError, match="Content fingerprint mismatch"):
        rev_svc.submit_mcq_review_decision(
            question_id=first["id"],
            reviewer_id=rev.id,
            decision="APPROVE",
            expected_content_fingerprint=first["content_fingerprint"],
            formal_assessment_eligible=True,
        )

    # 7. Quarantine marks item REJECTED and ineligible
    q_quar = factory.quarantine_candidate(first["id"], reason="Edited without re-review")
    assert q_quar.status == QuestionStatus.REJECTED
    assert q_quar.formal_assessment_eligible is False

    # 8. Unauthorized publication by STUDENT returns 403
    sid = str(uuid.uuid4())
    db_session.add(
        AuthSession(
            id=sid,
            user_id=stu.id,
            token_digest=f"dig-{sid}",
            family_id=sid,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
    )
    db_session.commit()
    tok = create_access_token(stu.id, session_id=sid, token_version=stu.token_version)
    client = TestClient(app)
    resp = client.post(
        f"/api/v1/academic-review/mcq/{first['id']}/decision",
        json={"decision": "APPROVE", "expected_content_fingerprint": "deadbeef", "formal_assessment_eligible": True},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert resp.status_code == 403
