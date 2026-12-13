"""
Focused tests for Sprint 2 Batch 7 — Deterministic Question Generation Foundation.
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base
from backend.app.domain.enums import ContentType, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.services.question_generation_service import QuestionGenerationService


def test_deterministic_templates_stage_drafts_with_provenance_and_duplicate_guard(tmp_path):
    db_path = tmp_path / "qgen.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    SessionLocal = sessionmaker(bind=eng)

    with SessionLocal() as db:
        std = Standard(id="std-11", grade_number=11, name="Standard 11", is_active=True)
        subj = Subject(id="sub-11", standard_id=std.id, name="Physics", code="PHY11", is_active=True)
        ch = Chapter(id="ch-1", subject_id=subj.id, chapter_number=1, title="Kinematics", is_active=True)
        top = Topic(id="top-1", chapter_id=ch.id, topic_order=1, title="Motion", is_active=True)
        lc = LearningContent(
            id="lc-src-1",
            topic_id=top.id,
            content_type=ContentType.TEXT,
            title="Kinematic Equations",
            content_text="s = ut + 1/2 a t^2",
        )
        db.add_all([std, subj, ch, top, lc])
        db.commit()

        svc = QuestionGenerationService(db)
        res = svc.generate_and_stage_drafts(
            template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
            topic_id=top.id,
            source_content_id=lc.id,
            params_list=[{"u": 4, "a": 2, "t": 3}, {"u": 6, "a": 4, "t": 2}],
        )
        assert res["created_count"] == 2
        assert res["status_enforced"] == "DRAFT"

        rows = db.query(MCQQuestion).filter(MCQQuestion.id.in_(res["created_draft_ids"])).all()
        assert all(r.status == QuestionStatus.DRAFT for r in rows)
        assert all(r.formal_assessment_eligible is False for r in rows)
        assert all("NUMERICAL_VARIANT" in (r.generation_version or "") for r in rows)

        # Duplicate stem rejected by QuestionQualityValidator
        dup = svc.generate_and_stage_drafts(
            template_id="PHYSICS_KINEMATICS_DISPLACEMENT",
            topic_id=top.id,
            source_content_id=lc.id,
            params_list=[{"u": 4, "a": 2, "t": 3}],
        )
        assert dup["created_count"] == 0
        assert dup["rejected_count"] == 1

        # Reasoning variant (Mathematics) + Chemistry + Biology
        m_res = svc.generate_and_stage_drafts(
            template_id="MATH_QUADRATIC_DISCRIMINANT",
            topic_id=top.id,
            source_content_id=lc.id,
            params_list=[{"a": 1, "b": 5, "c": 6}],
        )
        assert m_res["created_count"] == 1

        c_res = svc.generate_and_stage_drafts(
            template_id="CHEM_MOLARITY",
            topic_id=top.id,
            source_content_id=lc.id,
            params_list=[{"moles": 1.0, "volume_l": 2.0}],
        )
        assert c_res["created_count"] == 1

        b_res = svc.generate_and_stage_drafts(
            template_id="BIO_CONCEPT_CONTRAST",
            topic_id=top.id,
            source_content_id=lc.id,
            params_list=[
                {
                    "concept_name": "Mitochondria",
                    "correct_statement": "Mitochondria generate ATP via oxidative phosphorylation.",
                    "distractors": [
                        "Mitochondria synthesize cellulose cell walls.",
                        "Mitochondria store genetic material exclusively for photosynthesis.",
                        "Mitochondria lack an inner membrane.",
                    ],
                }
            ],
        )
        assert b_res["created_count"] == 1

        # Sprint 3 Batch 3: Template registry + new Physics/Math/Chem templates + exposure-aware ordering
        from backend.app.services.chapter_exam_service import ChapterExamService
        from backend.app.services.question_generation_service import get_template_registry

        reg = get_template_registry()
        assert len(reg) == 14
        assert {r["subject"] for r in reg} == {"Physics", "Mathematics", "Chemistry", "Biology"}

        for tmpl_id, params in [
            ("PHYSICS_OHMS_LAW_CIRCUIT", {"voltage": 12, "r1": 2, "r2": 4}),
            ("PHYSICS_WORK_ENERGY", {"mass": 4, "velocity": 5}),
            ("PHYSICS_NEWTON_SECOND_LAW", {"mass": 5, "accel": 4}),
            ("PHYSICS_GRAVITATION_WEIGHT", {"mass": 10, "g": 9.8}),
            ("PHYSICS_ELECTROSTATICS_COULOMB", {"q1_uc": 2, "q2_uc": 4, "r_m": 1.0}),
            ("MATH_FUNCTION_DERIVATIVE", {"a": 2, "b": 3, "c": -1, "x0": 2}),
            ("MATH_AP_NTH_TERM", {"a": 3, "d": 4, "n": 10}),
            ("MATH_TRIG_IDENTITY_CHECK", {"opp": 3, "hyp": 5}),
            ("CHEM_STOICHIOMETRY_MOLES", {"mass_g": 36.0, "molar_mass": 18.0}),
            ("CHEM_IDEAL_GAS_PRESSURE", {"n": 1.0, "t_k": 300, "v_l": 10.0}),
        ]:
            out = svc.generate_and_stage_drafts(
                template_id=tmpl_id,
                topic_id=top.id,
                source_content_id=lc.id,
                params_list=[params],
            )
            assert out["created_count"] == 1

        ordered = ChapterExamService._compose_exposure_aware_selection(
            [
                {"question_id": "q1", "chapter_id": "chA", "_difficulty_band": "HARD"},
                {"question_id": "q2", "chapter_id": "chA", "_difficulty_band": "EASY"},
                {"question_id": "q3", "chapter_id": "chB", "_difficulty_band": "MEDIUM"},
            ],
            3,
        )
        assert [x["_difficulty_band"] for x in ordered] == ["EASY", "MEDIUM", "HARD"]
