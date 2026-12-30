"""
Sprint 6B: Controlled Grade 10 Read-Only Reference Import, Persistent 66-Item
Representative Research Bank, and Multi-Gate Content Activation Tests.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import sqlite3
import uuid

from backend.app.domain.enums import ContentType, QuestionStatus
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.models.textbook_models import (
    RegionProcessingStatus,
    RegionType,
    TextbookPageRecord,
    TextbookRegionRecord,
    TextbookVolume,
)
from backend.app.services.curriculum_promotion_service import CurriculumPromotionService
from backend.app.services.longitudinal_question_selector import LongitudinalQuestionSelector
from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService


REPO_ROOT = Path(__file__).resolve().parents[2]
KNOWN_HISTORICAL_SHA256S = {
    "993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C",
    "AA32CC3F9CA793CB616A368821ABF470E5F7AB7E25DB20E23AB44ABB53E9BDFB",
}


def test_grade10_readonly_reference_import_excludes_synthetic_and_pii(db_session, tmp_path):
    # Create a disposable historical-like SQLite DB with canonical + synthetic + PII tables
    hist_path = tmp_path / "hist_replica.db"
    c = sqlite3.connect(str(hist_path))
    c.executescript(
        """
        CREATE TABLE standards (id TEXT PRIMARY KEY, grade_number INT, name TEXT, description TEXT);
        CREATE TABLE subjects (id TEXT PRIMARY KEY, standard_id TEXT, name TEXT, code TEXT, description TEXT);
        CREATE TABLE chapters (id TEXT PRIMARY KEY, subject_id TEXT, chapter_number INT, title TEXT, description TEXT, source_reference TEXT);
        CREATE TABLE topics (id TEXT PRIMARY KEY, chapter_id TEXT, topic_order INT, title TEXT, learning_objectives TEXT);
        CREATE TABLE learning_contents (id TEXT PRIMARY KEY, topic_id TEXT, content_type TEXT, title TEXT, content_text TEXT, source_document TEXT, source_page INT, source_reference TEXT, chunk_identifier TEXT);
        CREATE TABLE mcq_questions (id TEXT PRIMARY KEY, topic_id TEXT, question_text TEXT, option_a TEXT, option_b TEXT, option_c TEXT, option_d TEXT, correct_option TEXT, explanation TEXT, difficulty TEXT, status TEXT);
        CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT);

        INSERT INTO standards VALUES ('std-10', 10, 'Standard 10', 'GSEB');
        INSERT INTO subjects VALUES ('sub-sci', 'std-10', 'Science & Technology', 'SCI-10', 'Canonical');
        INSERT INTO subjects VALUES ('sub-syn', 'std-10', 'Science Test 999', 'ST_999', 'Synthetic');
        INSERT INTO chapters VALUES ('ch-1', 'sub-sci', 1, 'Chemical Reactions', 'Desc', 'Std-10.pdf');
        INSERT INTO chapters VALUES ('ch-syn', 'sub-syn', 1, 'Fake Ch', 'Desc', 'Fake.pdf');
        INSERT INTO topics VALUES ('top-1', 'ch-1', 1, 'Balancing', 'Balance equations');
        INSERT INTO topics VALUES ('top-syn', 'ch-syn', 1, 'Fake Top', 'Fake');
        INSERT INTO learning_contents VALUES ('lc-1', 'top-1', 'CONCEPT_EXPLANATION', 'Mass Conservation', 'Atoms are conserved in balanced reactions.', 'Std-10.pdf', 3, 'Sec 1.1', 'c1');
        INSERT INTO mcq_questions VALUES ('m-1', 'top-1', 'Legacy Q1', 'A', 'B', 'C', 'D', 'A', 'Expl', 'EASY', 'PUBLISHED');
        INSERT INTO users VALUES ('u-pii', 'private_student@example.com');
        """
    )
    c.commit()
    c.close()

    rt_url = f"sqlite:///{(tmp_path / 'rt.db').as_posix()}"

    # Dry run must leave DB empty
    dry = CurriculumPromotionService.import_grade10_reference_from_historical(
        historical_db_path=str(hist_path),
        runtime_db=db_session,
        runtime_db_url=rt_url,
        dry_run=True,
    )
    assert dry["subjects_created"] == 1
    assert dry["subjects_excluded_synthetic"] == 1
    assert dry["personal_records_transferred"] == 0
    assert db_session.query(Subject).count() == 0

    # Actual import + idempotency
    imp = CurriculumPromotionService.import_grade10_reference_from_historical(
        historical_db_path=str(hist_path),
        runtime_db=db_session,
        runtime_db_url=rt_url,
        dry_run=False,
    )
    assert imp["learning_contents_imported_pending"] == 1
    assert imp["mcq_candidates_imported_draft"] == 1
    assert db_session.query(Subject).count() == 1

    lc = db_session.query(LearningContent).first()
    assert lc.content_metadata["academic_review"]["status"] == "PENDING_ACADEMIC_REVIEW"
    assert lc.content_metadata["academic_review"]["purpose_eligibility"]["student_learning"] is False

    imp2 = CurriculumPromotionService.import_grade10_reference_from_historical(
        historical_db_path=str(hist_path),
        runtime_db=db_session,
        runtime_db_url=rt_url,
        dry_run=False,
    )
    assert imp2["learning_contents_imported_pending"] == 0
    assert imp2["learning_contents_skipped_existing"] == 1


def test_activate_approved_content_enforces_fingerprint_rights_and_quarantine(db_session, seed_data, tmp_path):
    rt_url = f"sqlite:///{(tmp_path / 'rt_act.db').as_posix()}"
    ch = seed_data["chapter"]
    topic = seed_data["topic"]
    rev_id = seed_data["teacher_user"].id

    # Staged TextbookVolume + Quarantined page 20
    vol = TextbookVolume(
        id=str(uuid.uuid4()),
        subject_id=ch.subject_id,
        title="Std 10 Science",
        edition="2026",
        language="en",
        document_sha256=f"sha-{uuid.uuid4().hex}",
        page_count=30,
    )
    db_session.add(vol)
    db_session.flush()
    pg20 = TextbookPageRecord(
        id=str(uuid.uuid4()),
        textbook_id=vol.id,
        pdf_page_number=20,
        page_classification="MIXED_MATH",
        verification_status="NEEDS_MATH_REVIEW",
        content_sha256=f"pg20-{uuid.uuid4().hex}",
    )
    db_session.add(pg20)
    db_session.flush()
    db_session.add(
        TextbookRegionRecord(
            id=str(uuid.uuid4()),
            textbook_id=vol.id,
            textbook_page_id=pg20.id,
            pdf_page_number=20,
            region_index=0,
            region_type=RegionType.MATHEMATICAL_EXPRESSION,
            original_representation="broken",
            processing_status=RegionProcessingStatus.QUARANTINED,
        )
    )

    good_text = "Valid scientific explanation with sufficient detail."
    good_fp = hashlib.sha256(good_text.encode("utf-8")).hexdigest()

    # 1. Stale fingerprint -> skipped
    lc_stale = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Stale FP",
        content_text=good_text,
        source_document="Std-10.pdf",
        source_page=5,
        content_metadata={
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": rev_id,
                "reviewed_at": "2026-12-16T00:00:00Z",
                "content_fingerprint": "0" * 64,
                "purpose_eligibility": {"student_learning": True},
            }
        },
    )
    # 2. Restricted rights -> skipped
    lc_rights = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Restricted Rights",
        content_text=good_text,
        source_document="Std-10.pdf",
        source_page=6,
        content_metadata={
            "rights_status": "RESTRICTED",
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": rev_id,
                "reviewed_at": "2026-12-16T00:00:00Z",
                "content_fingerprint": good_fp,
                "purpose_eligibility": {"student_learning": True},
            },
        },
    )
    # 3. Quarantined page 20 -> skipped
    lc_quar = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        content_type=list(ContentType)[0],
        title="Quarantined Page",
        content_text=good_text,
        source_document="Std-10.pdf",
        source_page=20,
        content_metadata={
            "rights_status": "CLEARED",
            "academic_review": {
                "status": "HUMAN_APPROVED",
                "reviewer_id": rev_id,
                "reviewed_at": "2026-12-16T00:00:00Z",
                "content_fingerprint": good_fp,
                "purpose_eligibility": {"student_learning": True},
            }
        },
    )
    db_session.add_all([lc_stale, lc_rights, lc_quar])
    db_session.commit()

    res = CurriculumPromotionService.activate_approved_content(
        staging_db=db_session,
        runtime_db=db_session,
        runtime_db_url=rt_url,
    )
    assert res["activated"] == 0
    assert res["skipped_stale_fingerprint"] == 1
    assert res["skipped_restricted_rights"] == 1
    assert res["skipped_quarantined"] == 1


def test_substantive_66_item_bank_and_historical_checksum(db_session, seed_data):
    lc = LearningContent(
        id=str(uuid.uuid4()),
        topic_id=seed_data["topic"].id,
        content_type=list(ContentType)[0],
        title="Chemical Reactions & Equations",
        content_text="Combination, decomposition, displacement, redox, and balancing.",
        source_document="Std-10_Science_English Medium.pdf",
        source_page=1,
    )
    db_session.add(lc)
    db_session.commit()

    svc = ResearchPilotReadinessService(db_session)
    prep = svc.prepare_representative_pilot_candidate_bank(
        topic_id=seed_data["topic"].id,
        source_content_id=lc.id,
        language="en",
    )
    assert prep["total_staged_drafts"] == 66
    assert prep["status_enforced"] == QuestionStatus.DRAFT.value

    # Re-running is idempotent
    prep2 = svc.prepare_representative_pilot_candidate_bank(
        topic_id=seed_data["topic"].id,
        source_content_id=lc.id,
        language="en",
    )
    assert prep2["skipped_existing"] == 66

    # Drafts remain excluded from STRICT_RESEARCH
    assert LongitudinalQuestionSelector.get_eligible_topic_pool(
        db_session, seed_data["topic"].id, strict_research=True
    ) == []

    hist_db = REPO_ROOT / "edunavika.db"
    if hist_db.exists():
        import os

        expected_env = os.getenv("EDUNAVIKA_EXPECTED_HISTORICAL_SHA256", "").strip().upper()
        assert hashlib.sha256(hist_db.read_bytes()).hexdigest().upper() in ({expected_env} if expected_env else KNOWN_HISTORICAL_SHA256S)
