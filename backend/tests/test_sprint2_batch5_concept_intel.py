"""
Focused tests for Sprint 2 Batch 5 — PYQ Concept Intelligence & Normalized Historical Stats.
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.models.competitive_models import Examination, ExamPaper, Question
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept
from backend.app.services.pyq_concept_intelligence_service import PYQConceptIntelligenceService


def test_pyq_concept_mapping_excludes_std10_and_normalizes_stats(tmp_path):
    db_path = tmp_path / "concept_intel.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    SessionLocal = sessionmaker(bind=eng)

    with SessionLocal() as db:
        std10 = Standard(id="std-10", grade_number=10, name="Standard 10", is_active=True)
        std11 = Standard(id="std-11", grade_number=11, name="Standard 11", is_active=True)
        s10 = Subject(id="s-10", standard_id=std10.id, name="Mathematics", code="M10", is_active=True)
        s11 = Subject(id="s-11", standard_id=std11.id, name="Physics", code="P11", is_active=True)
        c10 = Chapter(id="c-10", subject_id=s10.id, chapter_number=1, title="Quadratic Equations", is_active=True)
        c11 = Chapter(id="c-11", subject_id=s11.id, chapter_number=3, title="Motion in a Straight Line", is_active=True)
        t10 = Topic(id="t-10", chapter_id=c10.id, topic_order=1, title="Roots", is_active=True)
        t11 = Topic(id="t-11", chapter_id=c11.id, topic_order=1, title="Uniform Acceleration", is_active=True)
        db.add_all([std10, std11, s10, s11, c10, c11, t10, t11])
        db.flush()

        cc10 = CurriculumConcept(
            id="cc-10",
            topic_id=t10.id,
            title="Quadratic Velocity Trap",
            learning_objective="Should never match competitive Std 11/12 PYQ",
        )
        cc11 = CurriculumConcept(
            id="cc-11",
            topic_id=t11.id,
            title="Uniform Acceleration Kinematics",
            learning_objective="Displacement, velocity, and uniform acceleration equations",
            page_reference="NCERT Std 11 Physics p.47",
        )
        db.add_all([cc10, cc11])

        db.add(Examination(code="NEET_UG", name="NEET UG", conducting_body="NTA"))
        db.flush()
        paper = ExamPaper(
            id="p-1",
            paper_identifier="NEET_2021_M4",
            exam_code="NEET_UG",
            exam_year=2021,
            session_or_shift="Booklet M4",
            total_questions=200,
        )
        db.add(paper)
        db.flush()

        q1 = Question(
            id="q-1",
            exam_paper_id=paper.id,
            paper_question_number=1,
            topic_id=t11.id,
            question_type="SCQ",
            question_text="A particle moves with uniform acceleration and initial velocity u. Find displacement.",
            correct_answer_raw="A",
            answer_verification_status="VERIFIED",
            quarantine_status="CLEAN",
            eligibility_for_scoring="ELIGIBLE_FOR_SCORING",
            publish_permission="APPROVED",
            rights_status="CLEARED",
            content_hash="h" * 64,
        )
        db.add(q1)
        db.commit()

        svc = PYQConceptIntelligenceService(db)
        mapping = svc.map_question_to_concepts(q1)
        assert mapping["primary_concept"] is not None
        assert mapping["primary_concept"]["standard_grade"] == 11
        assert mapping["primary_concept"]["concept_id"] == "cc-11"
        assert mapping["mapping_method"] == "EXPLAINABLE_SYLLABUS_TOKEN_OVERLAP_V1"

        stats = svc.compute_historical_concept_stats(exam_code="NEET_UG")
        assert stats["total_verified_papers_covered"] == 1
        assert len(stats["concepts"]) == 1
        assert stats["concepts"][0]["verified_question_count"] == 1
        assert stats["concepts"][0]["normalized_questions_per_verified_paper"] == 1.0
        assert "Does not predict future examination probability" in stats["interpretation_note"]
