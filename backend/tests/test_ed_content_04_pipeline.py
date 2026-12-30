import json
from pathlib import Path

import pytest

from backend.app.domain.content.chapter_authoring_pipeline import (
    build_and_validate_chapter_package,
    import_chapter_package_disposable,
)
from backend.app.domain.enums import QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.local_corpus
def test_ed_content_04_pipeline_validation_and_duplicate_rejection():
    pkg = json.loads((ROOT / "data" / "staging" / "ed_content_03_pcmb_chapters.json").read_text(encoding="utf-8"))
    assert pkg["summary"]["complete_chapters"] == 4
    assert pkg["summary"]["total_learning_contents"] == 23
    assert pkg["summary"]["total_mcq_candidates"] == 46
    assert pkg["summary"]["validation_passed_count"] == 46
    assert pkg["summary"]["human_reviewed_count"] == 0

    dup_spec = [
        {
            "subject": "Physics",
            "grade": 11,
            "chapter_id": "ch1",
            "chapter_title": "Test",
            "topics": [
                {
                    "code": "T1",
                    "topic_id": "t1",
                    "topic_title": "Topic 1",
                    "concept_title": "Concept 1",
                    "definition": "Def 1",
                    "explanation": "Exp 1",
                    "prerequisites": [],
                    "key_principles": ["P1"],
                    "worked_example": "Ex 1",
                    "common_misconception": "Mis 1",
                    "mcqs": [
                        {
                            "difficulty": "EASY",
                            "cognitive": "FOUNDATIONAL",
                            "statement": "This is a duplicate stem test question for validation?",
                            "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                            "correct_answer": "A",
                            "solution": "Sol",
                            "misconception_tags": ["m1"],
                        },
                        {
                            "difficulty": "EASY",
                            "cognitive": "FOUNDATIONAL",
                            "statement": "This is a duplicate stem test question for validation?",
                            "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                            "correct_answer": "A",
                            "solution": "Sol",
                            "misconception_tags": ["m1"],
                        },
                    ],
                }
            ],
        }
    ]
    with pytest.raises(ValueError, match="Duplicate"):
        build_and_validate_chapter_package(dup_spec)


def test_ed_content_04_protected_db_guard_idempotency_and_rollback(
    db_session, active_science_curriculum_factory
):
    curr = active_science_curriculum_factory()
    topic = next(iter(curr["topics"].values()))
    mini_pkg = {
        "learning_contents": [
            {
                "candidate_id": "lc_test_04_01",
                "topic_id": topic.id,
                "concept_title": "Test Concept 04",
                "definition": "Definition text.",
                "explanation": "Explanation text.",
                "worked_example": "Example text.",
                "common_misconception": "Misconception text.",
                "source_reference": "ED-CONTENT-04-TEST",
            }
        ],
        "mcq_candidates": [
            {
                "candidate_id": "mcq_test_04_01",
                "topic_id": topic.id,
                "statement": "Which physical law governs orbital energy conservation in bound systems?",
                "options": {"A": "Energy conservation", "B": "Ohm law", "C": "Snell law", "D": "Boyle law"},
                "correct_answer": "A",
                "explanation": "Mechanical energy is conserved.",
                "difficulty_estimate": "EASY",
                "cognitive_skill_level": "FOUNDATIONAL",
                "version": "1.0.0",
            }
        ],
    }

    with pytest.raises(PermissionError, match="protected database"):
        import_chapter_package_disposable(
            db_session, mini_pkg, db_path=ROOT / "edunavika.db"
        )

    # 1. Rollback dry-run preserves counts
    rb = import_chapter_package_disposable(db_session, mini_pkg, dry_run_rollback=True)
    assert rb["before_lc"] == rb["after_lc"]
    assert rb["before_mcq"] == rb["after_mcq"]

    # 2. Real disposable import preserves DRAFT and formal_assessment_eligible=False
    res1 = import_chapter_package_disposable(db_session, mini_pkg)
    assert res1["imported_lc_count"] == 1
    assert res1["imported_mcq_count"] == 1
    q = db_session.query(MCQQuestion).filter_by(id="mcq_test_04_01").one()
    assert q.status == QuestionStatus.DRAFT
    assert q.formal_assessment_eligible is False
    assert q.reviewer_id is None

    # 3. Idempotent re-import skips duplicates
    res2 = import_chapter_package_disposable(db_session, mini_pkg)
    assert res2["imported_lc_count"] == 0
    assert res2["imported_mcq_count"] == 0
    assert res2["skipped_lc_duplicates"] == 1
    assert res2["skipped_mcq_duplicates"] == 1
    assert db_session.query(LearningContent).filter_by(id="lc_test_04_01").count() == 1
